#!/usr/bin/env python3
"""Verify or restore the SPOT content backup using Python 3 and zstd.

No original SPOT tree is read or modified. This program never invokes a scientific
controller. Git history bundles and external libraries are separate dependencies.
"""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import threading
import time

BLOCK = 4 * 1024 * 1024
MAX_PART_BYTES = 1_932_735_283
SCHEMA = 'SPOT_REINSTALL_BACKUP_MANIFEST_V1'
SHA = re.compile(r'[0-9a-f]{64}\Z')
SKIP_ACTIONS = {'git_history_bundle_and_original_config',
                'delete_rebuildable_python_cache_after_backup'}


def fail(message):
    raise ValueError(message)


def integer(value, label, minimum=0):
    if type(value) is not int or value < minimum:
        fail('Invalid integer: ' + label)
    return value


def digest(value, label):
    if not isinstance(value, str) or not SHA.fullmatch(value):
        fail('Invalid SHA256: ' + label)
    return value


def relative(value, root_allowed=False):
    if value == '.' and root_allowed:
        return value
    if (not isinstance(value, str) or not value or '\x00' in value or
            '\\' in value or value.startswith('/') or
            any(part in ('', '.', '..') for part in value.split('/')) or
            PurePosixPath(value).as_posix() != value):
        fail('Unsafe relative path: ' + repr(value))
    return value


def pinned(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size,
            st.st_mtime_ns, st.st_ctime_ns)


def open_regular(path):
    fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            fail('Expected a regular file: ' + str(path))
        return os.fdopen(fd, 'rb')
    except BaseException:
        os.close(fd)
        raise


def asset_path(base, name):
    name = relative(name)
    current = base
    for part in name.split('/'):
        current = current / part
        if current.is_symlink():
            fail('Backup asset path contains a symlink: ' + name)
    return current


def hash_file(path, expected_size=None, expected_sha=None):
    h = hashlib.sha256()
    count = 0
    with open_regular(path) as src:
        before = pinned(os.fstat(src.fileno()))
        for block in iter(lambda: src.read(BLOCK), b''):
            count += len(block)
            h.update(block)
        if pinned(os.fstat(src.fileno())) != before:
            fail('Backup asset changed during read: ' + str(path))
    if expected_size is not None and count != expected_size:
        fail('Backup asset size mismatch: ' + str(path))
    if expected_sha is not None and h.hexdigest() != expected_sha:
        fail('Backup asset SHA256 mismatch: ' + str(path))
    return count, h.hexdigest(), before


def checked_asset(base, record):
    if not isinstance(record, dict):
        fail('Invalid asset record')
    path = asset_path(base, record.get('path'))
    size = integer(record.get('size_bytes'), 'asset size')
    sha = digest(record.get('sha256'), 'asset SHA')
    _, _, identity = hash_file(path, size, sha)
    return path, identity


def json_rows(path, expected_identity=None):
    with open_regular(path) as source:
        before = pinned(os.fstat(source.fileno()))
        if expected_identity is not None and before != expected_identity:
            fail('Manifest changed after SHA preflight: ' + str(path))
        for number, line in enumerate(source, 1):
            if not line.strip():
                fail('Blank manifest row at line ' + str(number))
            row = json.loads(line)
            if not isinstance(row, dict):
                fail('Manifest row is not an object')
            yield row
        if pinned(os.fstat(source.fileno())) != before:
            fail('Manifest changed while parsing: ' + str(path))


def validate_metadata(row):
    path = relative(row.get('path'), root_allowed=True)
    kind = row.get('kind')
    mode = integer(row.get('mode'), 'mode')
    predicates = {'file': stat.S_ISREG, 'dir': stat.S_ISDIR,
                  'symlink': stat.S_ISLNK}
    if kind not in predicates or not predicates[kind](mode):
        fail('Unknown type or mismatched mode for ' + path)
    if path == '.' and kind != 'dir':
        fail('The root row must be a directory')
    for key in ('size', 'blocks', 'mtime_ns', 'ctime_ns', 'dev', 'ino', 'nlink'):
        integer(row.get(key), path + ':' + key)
    if kind == 'symlink':
        target = row.get('target')
        if not isinstance(target, str) or not target or '\x00' in target:
            fail('Invalid symlink target for ' + path)
    return path, kind


def load_plan(manifest_path):
    manifest_path = Path(manifest_path).expanduser().absolute()
    base = manifest_path.parent.resolve()
    with open_regular(manifest_path) as source:
        manifest = json.load(source)
    if not isinstance(manifest, dict) or manifest.get('schema') != SCHEMA:
        fail('Unsupported BACKUP_MANIFEST schema')
    origin = manifest.get('source_root')
    if not isinstance(origin, str) or not origin.startswith('/') or origin.endswith('/'):
        fail('Invalid source_root')
    content_path, content_identity = checked_asset(base, manifest.get('content_manifest'))
    objects_path, objects_identity = checked_asset(base, manifest.get('content_objects'))
    archive = manifest.get('archive')
    if not isinstance(archive, dict) or archive.get('format') != 'tar+zstd-content-objects-v1':
        fail('Unsupported archive format')
    archive_size = integer(archive.get('size_bytes'), 'archive size', 1)
    digest(archive.get('sha256'), 'archive SHA')
    integer(archive.get('unique_objects'), 'archive object count')
    integer(archive.get('unique_bytes'), 'archive object bytes')
    parts = manifest.get('parts')
    if not isinstance(parts, list) or not parts:
        fail('No archive parts')
    names, total, verified_parts = set(), 0, []
    for index, part in enumerate(parts, 1):
        if not isinstance(part, dict) or integer(part.get('index'), 'part index', 1) != index:
            fail('Parts must have consecutive 1-based indices')
        path = relative(part.get('path'))
        if path in names:
            fail('Duplicate archive part path')
        names.add(path)
        size = integer(part.get('size_bytes'), 'part size', 1)
        if size > MAX_PART_BYTES:
            fail('Part exceeds the 1.8 GiB limit')
        actual, identity = checked_asset(base, part)
        verified_parts.append((actual, part, identity))
        total += size
    if total != archive_size:
        fail('Archive part sizes do not sum to archive size')

    all_paths, directories, links, objects, skipped = {}, {}, {}, {}, {}
    origins = {}
    preserved_files = preserved_bytes = 0
    for row in json_rows(content_path, content_identity):
        path, kind = validate_metadata(row)
        if path in all_paths:
            fail('Duplicate content path: ' + path)
        all_paths[path] = row
        action = row.get('action')
        if action in SKIP_ACTIONS:
            if action == 'git_history_bundle_and_original_config' and not (path == '.git' or path.startswith('.git/')):
                fail('Git skip action outside .git')
            if action == 'delete_rebuildable_python_cache_after_backup' and not (kind == 'file' and path.endswith('.pyc') and '/__pycache__/' in '/' + path):
                fail('Cache skip action outside an exact Python cache file')
            skipped[action] = skipped.get(action, 0) + 1
            continue
        if action != 'preserve_in_icloud':
            fail('Unknown content action for ' + path)
        if kind == 'dir':
            directories[path] = row
        elif kind == 'symlink':
            links[path] = row
        else:
            sha = digest(row.get('sha256'), path)
            old = objects.setdefault(sha, {'size': row['size'], 'rows': []})
            if old['size'] != row['size']:
                fail('Object SHA/size conflict')
            origin_key = (row['dev'], row['ino'])
            origin_value = (sha, row['size'], row['mode'], row['mtime_ns'])
            if origin_key in origins and origins[origin_key] != origin_value:
                fail('Original hardlink metadata/content conflict')
            origins[origin_key] = origin_value
            old['rows'].append(row)
            preserved_files += 1
            preserved_bytes += row['size']
    if '.' not in directories:
        fail('Root directory row missing')
    # No restored file or symlink may be an ancestor of any other entry. All
    # parent directories must have been explicitly included in the inventory.
    for path, row in all_paths.items():
        if row.get('action') != 'preserve_in_icloud' or path == '.':
            continue
        parent = PurePosixPath(path).parent
        while parent.as_posix() != '.':
            if parent.as_posix() not in directories:
                fail('Missing/non-directory parent: ' + parent.as_posix())
            parent = parent.parent
    object_names = set()
    for row in json_rows(objects_path, objects_identity):
        path, kind = validate_metadata(row)
        sha = digest(row.get('sha256'), path)
        if kind != 'file' or row.get('action') != 'preserve_in_icloud':
            fail('Unexpected objects-manifest row')
        if sha in object_names or sha not in objects:
            fail('Duplicate/unexpected objects-manifest digest')
        if all_paths.get(path) != row or row['size'] != objects[sha]['size']:
            fail('Objects manifest differs from content manifest')
        object_names.add(sha)
    if object_names != set(objects):
        fail('Incomplete objects manifest')
    unique_bytes = sum(item['size'] for item in objects.values())
    if len(objects) != archive['unique_objects'] or unique_bytes != archive['unique_bytes']:
        fail('Archive summary does not match object manifests')
    return {'manifest': manifest, 'parts': verified_parts, 'directories': directories,
            'links': links, 'objects': objects, 'skipped': skipped,
            'preserved_files': preserved_files, 'preserved_bytes': preserved_bytes}


def clone_or_copy(source, destination):
    if sys.platform == 'darwin':
        library = ctypes.CDLL('/usr/lib/libSystem.B.dylib', use_errno=True)
        clone = getattr(library, 'clonefile', None)
        if clone is not None:
            clone.argtypes = (ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int)
            clone.restype = ctypes.c_int
            if clone(os.fsencode(source), os.fsencode(destination), 0) == 0:
                return 'clone'
            if os.path.lexists(destination):
                fail('Failed clone left an unexpected destination')
    with open_regular(source) as src, open(destination, 'xb') as dest:
        shutil.copyfileobj(src, dest, BLOCK)
    return 'copy'


def restore_or_verify(manifest_path, destination=None, verify_only=False, zstd=None):
    started = time.monotonic()
    if not verify_only:
        if destination is None:
            fail('--destination is required unless --verify-only is used')
        destination = Path(destination).expanduser().absolute()
        if os.path.lexists(destination):
            fail('Destination already exists; refusing to overwrite it')
        if not destination.parent.is_dir():
            fail('Destination parent must already exist')
    plan = load_plan(manifest_path)  # Every part is fully checked before mkdir/decode.
    decoder = zstd or shutil.which('zstd')
    if not decoder:
        fail('zstd is required; install it or supply --zstd /absolute/path')
    if not verify_only:
        destination.mkdir(mode=0o700)
        for path in sorted(plan['directories'], key=lambda p: (p.count('/'), p)):
            if path != '.':
                (destination / path).mkdir(mode=0o700)
    feed_errors = []
    compressed_hash = hashlib.sha256()
    compressed_bytes = 0
    seen, restored_origins = set(), {}
    methods = {'object_writes': 0, 'hardlinks': 0, 'clones': 0, 'copies': 0}
    total = 0
    stderr = tempfile.TemporaryFile()
    process = subprocess.Popen([str(decoder), '-q', '-d', '-c'],
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=stderr)

    def feed():
        nonlocal compressed_bytes
        try:
            for path, record, identity in plan['parts']:
                h, count = hashlib.sha256(), 0
                with open_regular(path) as source:
                    if pinned(os.fstat(source.fileno())) != identity:
                        fail('Archive part changed after preflight')
                    for block in iter(lambda: source.read(BLOCK), b''):
                        h.update(block)
                        compressed_hash.update(block)
                        count += len(block)
                        compressed_bytes += len(block)
                        process.stdin.write(block)
                    if pinned(os.fstat(source.fileno())) != identity:
                        fail('Archive part changed while decoding')
                if count != record['size_bytes'] or h.hexdigest() != record['sha256']:
                    fail('Archive part changed after SHA preflight')
        except BaseException as error:
            feed_errors.append(str(error))
            process.kill()
        finally:
            try:
                process.stdin.close()
            except (BrokenPipeError, OSError):
                pass

    feeder = threading.Thread(target=feed, name='verified-backup-parts', daemon=True)
    feeder.start()
    try:
        with tarfile.open(fileobj=process.stdout, mode='r|', bufsize=512) as archive:
            for entry in archive:
                sha = entry.name[8:] if entry.name.startswith('objects/') else ''
                if (entry.type not in (tarfile.REGTYPE, tarfile.AREGTYPE) or
                        entry.name != 'objects/' + sha or not SHA.fullmatch(sha) or
                        sha not in plan['objects'] or sha in seen or entry.pax_headers):
                    fail('Unexpected, duplicate, linked, or unsafe archive member: ' + repr(entry.name))
                obj = plan['objects'][sha]
                if entry.size != obj['size']:
                    fail('Archive object size mismatch')
                h, count = hashlib.sha256(), 0
                first_path = destination / obj['rows'][0]['path'] if not verify_only else None
                target = open(first_path, 'xb') if first_path is not None else None
                try:
                    with archive.extractfile(entry) as source:
                        for block in iter(lambda: source.read(BLOCK), b''):
                            h.update(block)
                            count += len(block)
                            if target is not None:
                                target.write(block)
                finally:
                    if target is not None:
                        target.close()
                if count != obj['size'] or h.hexdigest() != sha:
                    fail('Full EOF archive-object SHA256 mismatch')
                if not verify_only:
                    methods['object_writes'] += 1
                    first = obj['rows'][0]
                    restored_origins[(first['dev'], first['ino'])] = first_path
                    for row in obj['rows'][1:]:
                        path = destination / row['path']
                        key = (row['dev'], row['ino'])
                        if key in restored_origins:
                            os.link(restored_origins[key], path, follow_symlinks=False)
                            methods['hardlinks'] += 1
                        else:
                            method = clone_or_copy(first_path, path)
                            methods[method + 's'] += 1
                            restored_origins[key] = path
                    for row in obj['rows']:
                        path = destination / row['path']
                        os.chmod(path, stat.S_IMODE(row['mode']), follow_symlinks=False)
                        os.utime(path, ns=(row['mtime_ns'], row['mtime_ns']), follow_symlinks=False)
                seen.add(sha)
                total += count
            # Drain through tarfile's stream, including any buffered bytes. The
            # only permitted trailing decoded bytes are standard zero padding.
            for block in iter(lambda: archive.fileobj.read(BLOCK), b''):
                if block.strip(b'\0'):
                    fail('Unexpected data after the tar end marker')
        process.stdout.close()
        feeder.join()
        code = process.wait()
        stderr.seek(0)
        diagnostic = stderr.read(8192).decode('utf-8', 'replace')
        if feed_errors:
            fail('Archive part reader failed: ' + '; '.join(feed_errors))
        if code:
            fail('zstd decoder failed: ' + str(code) + ': ' + diagnostic)
        expected = plan['manifest']['archive']
        if compressed_bytes != expected['size_bytes'] or compressed_hash.hexdigest() != expected['sha256']:
            fail('Concatenated archive SHA256 mismatch')
        if seen != set(plan['objects']) or total != expected['unique_bytes']:
            fail('Incomplete archive object coverage')
    except BaseException:
        process.kill()
        process.stdout.close()
        feeder.join()
        process.wait()
        raise
    finally:
        stderr.close()

    dependencies, rebased = [], 0
    origin = plan['manifest']['source_root']
    for path, row in sorted(plan['links'].items()):
        target = row['target']
        if target == origin or target.startswith(origin + '/'):
            rebased += 1
            if not verify_only:
                target = str(destination) + target[len(origin):]
        elif target.startswith('/'):
            dependencies.append({'path': path, 'target': target})
        if not verify_only:
            os.symlink(target, destination / path)
            os.utime(destination / path, ns=(row['mtime_ns'], row['mtime_ns']), follow_symlinks=False)
    if not verify_only:
        for path, row in sorted(plan['directories'].items(),
                                key=lambda item: (item[0].count('/'), item[0]), reverse=True):
            actual = destination if path == '.' else destination / path
            os.chmod(actual, stat.S_IMODE(row['mode']), follow_symlinks=False)
            os.utime(actual, ns=(row['mtime_ns'], row['mtime_ns']), follow_symlinks=False)
    return {'schema': 'SPOT_REINSTALL_RESTORE_VERIFICATION_V1', 'passed': True,
            'verify_only': verify_only, 'destination': str(destination) if not verify_only else None,
            'all_parts_SHA256_verified_before_decode': True,
            'concatenated_archive_SHA256_verified': True,
            'all_archive_objects_full_EOF_SHA256_verified': True,
            'unique_objects': len(seen), 'unique_bytes': total,
            'preserved_regular_files': plan['preserved_files'],
            'preserved_logical_bytes': plan['preserved_bytes'],
            'directories': len(plan['directories']), 'symlinks': len(plan['links']),
            'internal_absolute_links_rebased': rebased,
            'external_absolute_link_dependencies': dependencies,
            'skipped_entries_by_action': plan['skipped'], 'restore_methods': methods,
            'historical_text_and_identity_records_modified': False,
            'note': 'ctime/dev/inode are new after restore; original records remain evidence. Git bundle and external libraries require separate restoration.',
            'elapsed_seconds': time.monotonic() - started}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True, help='Path to BACKUP_MANIFEST.json')
    parser.add_argument('--destination', help='New, nonexistent destination directory')
    parser.add_argument('--verify-only', action='store_true', help='Full streaming verification without restoring a tree')
    parser.add_argument('--zstd', help='Path to the zstd decoder; default: zstd on PATH')
    parser.add_argument('--report', help='Write a new JSON report here; must not already exist')
    args = parser.parse_args()
    if args.report and os.path.lexists(args.report):
        parser.error('Report already exists; refusing to overwrite it')
    try:
        result = restore_or_verify(args.manifest, args.destination, args.verify_only, args.zstd)
        code = 0
    except Exception as error:
        result = {'schema': 'SPOT_REINSTALL_RESTORE_VERIFICATION_V1', 'passed': False,
                  'verify_only': args.verify_only, 'error': str(error),
                  'partial_new_destination_may_exist': bool(args.destination and os.path.lexists(args.destination)),
                  'original_tree_modified': False}
        code = 2
    if args.report:
        with open(args.report, 'x', encoding='utf-8') as output:
            json.dump(result, output, ensure_ascii=False, indent=2)
            output.write('\n')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return code


if __name__ == '__main__':
    sys.exit(main())
