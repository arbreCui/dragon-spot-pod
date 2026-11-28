#!/usr/bin/env python3
"""Restore a verified SPOT Git object/raw-lost-found supplement into a NEW tree.

Offline only. The original bundle is supplied by --bundle without copying it.
All source parts and their concatenated pack are verified before target creation.
Only destination/history.git and destination/raw-lost-found are reconstructed;
no existing repository, ref, worktree, controller or scientific input is modified.
"""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import signal
import stat
import subprocess
import sys
import tarfile
import threading
import time

BLOCK = 4 * 1024 * 1024
SCHEMA = 'SPOT_GIT_RECOVERY_SUPPLEMENT_V1'
SHA = re.compile(r'[0-9a-f]{64}')
OID = re.compile(r'(?:[0-9a-f]{40}|[0-9a-f]{64})')
TYPES = {'blob', 'tree', 'commit', 'tag'}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
            s.st_mtime_ns, s.st_ctime_ns]


@contextlib.contextmanager
def regular(path):
    path = Path(path)
    fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
    with os.fdopen(fd, 'rb') as source:
        before = identity(os.fstat(source.fileno()))
        require(stat.S_ISREG(before[2]), 'Not a regular file: ' + str(path))
        yield source
        require(identity(os.fstat(source.fileno())) == before and
                identity(path.lstat()) == before, 'Input changed during read: ' + str(path))


def read_digest(path, sink=None, combined=None, expected_identity=None):
    h, size = hashlib.sha256(), 0
    with regular(path) as source:
        before = identity(os.fstat(source.fileno()))
        require(expected_identity is None or before == expected_identity,
                'Input identity changed since preflight: ' + str(path))
        for block in iter(lambda: source.read(BLOCK), b''):
            h.update(block); size += len(block)
            if combined is not None:
                combined.update(block)
            if sink is not None:
                sink.write(block)
    return {'size_bytes': size, 'sha256': h.hexdigest(), 'stat7': before}


def matches(actual, expected):
    return (actual['size_bytes'] == expected['size_bytes'] and
            actual['sha256'] == expected['sha256'])


def checked_json(path, limit=16 * 1024 * 1024):
    with regular(path) as source:
        raw = source.read(limit + 1)
    require(len(raw) <= limit, 'JSON control file too large: ' + str(path))
    return json.loads(raw), {'size_bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def relative(text):
    require(isinstance(text, str) and text and '\\' not in text,
            'Invalid relative path')
    p = PurePosixPath(text)
    require(not p.is_absolute() and all(x not in ('', '.', '..') for x in text.split('/')),
            'Unsafe relative path: ' + repr(text))
    return p


def input_record(base, row):
    require(isinstance(row, dict) and isinstance(row.get('size_bytes'), int) and
            row['size_bytes'] >= 0 and isinstance(row.get('sha256'), str) and
            SHA.fullmatch(row['sha256']), 'Malformed file record')
    path = base
    for name in relative(row['path']).parts:
        path = path / name
        require(not path.is_symlink(), 'Symlink input path: ' + str(path))
    return path


def object_rows(path, expected_count):
    result = {}
    with regular(path) as source:
        for number, line in enumerate(source, 1):
            require(len(line) <= 1024 * 1024 and line.strip(), 'Invalid object metadata line')
            row = json.loads(line)
            oid, kind = row.get('oid'), row.get('type')
            size = row.get('size_bytes', row.get('size'))
            require(isinstance(oid, str) and OID.fullmatch(oid) and oid not in result and
                    kind in TYPES and isinstance(size, int) and size >= 0,
                    'Invalid/duplicate object metadata at line ' + str(number))
            if 'size_bytes' in row and 'size' in row:
                require(row['size_bytes'] == row['size'], 'Conflicting object sizes')
            result[oid] = (kind, size)
    require(len(result) == expected_count, 'Object metadata count mismatch')
    return result


def git_env():
    env = os.environ.copy()
    for name in list(env):
        if name.startswith('GIT_'):
            env.pop(name)
    env.update({'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': os.devnull,
                'GIT_TERMINAL_PROMPT': '0', 'GIT_NO_REPLACE_OBJECTS': '1',
                'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1'})
    return env


def git_prefix():
    return ['git', '-c', 'init.templateDir=', '-c', 'core.hooksPath=' + os.devnull,
            '-c', 'pack.threads=1', '-c', 'index.threads=1', '-c', 'gc.auto=0',
            '-c', 'maintenance.auto=false']


def run_git(args, timeout, commands, data=None):
    argv = git_prefix() + [str(x) for x in args]
    start = time.monotonic()
    p = subprocess.run(argv, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       text=True, env=git_env(), timeout=timeout)
    commands.append({'argv': argv, 'returncode': p.returncode, 'stdout': p.stdout,
                     'stderr': p.stderr, 'elapsed_seconds': time.monotonic() - start})
    require(p.returncode == 0, 'Git failed: ' + ' '.join(argv[-4:]) + ': ' + p.stderr[-3000:])
    return p.stdout


def load_plan(manifest_path, bundle_path):
    manifest_path = Path(manifest_path).expanduser().absolute()
    bundle_path = Path(bundle_path).expanduser().absolute()
    manifest, manifest_pin = checked_json(manifest_path)
    require(manifest.get('schema') == SCHEMA, 'Wrong supplement schema')
    base = manifest_path.parent
    bundle_record = manifest['bundle']
    require(isinstance(bundle_record.get('size_bytes'), int) and
            isinstance(bundle_record.get('sha256'), str) and SHA.fullmatch(bundle_record['sha256']),
            'Invalid original bundle binding')
    bundle_pin = read_digest(bundle_path)
    require(matches(bundle_pin, bundle_record), 'Original bundle SHA256/size mismatch')
    parts, names, combined, total = [], set(), hashlib.sha256(), 0
    require(isinstance(manifest.get('parts'), list) and manifest['parts'], 'No recovery pack parts')
    for index, row in enumerate(manifest['parts'], 1):
        require(row.get('index') == index and row.get('path') not in names,
                'Part indices must be continuous and paths unique')
        names.add(row['path']); path = input_record(base, row)
        pin = read_digest(path, combined=combined)
        require(matches(pin, row), 'Recovery pack part SHA256/size mismatch: ' + str(path))
        parts.append((path, row, pin)); total += pin['size_bytes']
    pack = manifest['pack']
    require(total == pack['size_bytes'] and combined.hexdigest() == pack['sha256'],
            'Full concatenated recovery pack SHA256/size mismatch')
    controls = {}
    for name in ['metadata_file', 'raw_manifest_file', 'raw_archive', 'refs_map_file']:
        row = manifest[name]; path = input_record(base, row); pin = read_digest(path)
        require(matches(pin, row), 'Control/raw archive SHA256 mismatch: ' + name)
        controls[name] = (path, row, pin)
    count = manifest['metadata_file'].get('object_count')
    require(isinstance(count, int) and count > 0, 'metadata_file.object_count required')
    objects = object_rows(controls['metadata_file'][0], count)
    raw, _ = checked_json(controls['raw_manifest_file'][0])
    require(raw.get('passed') is True and isinstance(raw.get('files'), list),
            'Raw lost-found source verification not passed')
    require(matches(raw['archive'], manifest['raw_archive']),
            'Raw lost-found proof archive binding differs')
    expected_raw = {}
    for row in raw['files']:
        name = str(relative(row['path']))
        require(name.startswith('.git/lost-found/') and name not in expected_raw and
                isinstance(row.get('size_bytes'), int) and row['size_bytes'] >= 0 and
                isinstance(row.get('sha256'), str) and SHA.fullmatch(row['sha256']),
                'Invalid/duplicate raw lost-found record')
        old = row.get('original_stat7')
        require(isinstance(old, list) and len(old) == 7 and
                all(isinstance(x, int) for x in old) and stat.S_ISREG(old[2]) and
                old[4] == row['size_bytes'], 'Invalid original raw file metadata')
        expected_raw[name] = row
    require(len(expected_raw) == raw['raw_source_files'] and
            sum(x['size_bytes'] for x in expected_raw.values()) == raw['raw_source_bytes'],
            'Raw source summary mismatch')
    refs, _ = checked_json(controls['refs_map_file'][0])
    require(isinstance(refs, (dict, list)), 'refs_map_file must contain valid JSON metadata')
    # Recheck metadata identities to bind parsing to the already verified bytes.
    for path, row, pin in controls.values():
        require(identity(path.lstat()) == pin['stat7'], 'Input changed during plan parsing')
    return {'manifest': manifest, 'manifest_path': manifest_path, 'manifest_pin': manifest_pin,
            'bundle_path': bundle_path, 'bundle_pin': bundle_pin, 'parts': parts,
            'controls': controls, 'objects': objects, 'raw': expected_raw}


def import_parts(plan, target, timeout, commands):
    bare = target / 'history.git'
    argv = git_prefix() + ['--git-dir=' + str(bare), 'index-pack', '--stdin',
                           '--threads=1', '--keep=SPOT-reinstall-recovery']
    stdout_path, stderr_path = target / 'index-pack.stdout.txt', target / 'index-pack.stderr.txt'
    feed_errors, streamed = [], {}
    with stdout_path.open('xb') as stdout, stderr_path.open('xb') as stderr:
        start = time.monotonic()
        process = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=stdout, stderr=stderr,
                                   env=git_env(), start_new_session=True)

        def feed():
            try:
                combined, total = hashlib.sha256(), 0
                for path, row, pin in plan['parts']:
                    actual = read_digest(path, process.stdin, combined, pin['stat7'])
                    require(matches(actual, row), 'Part changed after verified preflight')
                    total += actual['size_bytes']
                require(total == plan['manifest']['pack']['size_bytes'] and
                        combined.hexdigest() == plan['manifest']['pack']['sha256'],
                        'Streamed complete pack differs')
                streamed.update(size_bytes=total, sha256=combined.hexdigest())
            except BaseException as error:
                feed_errors.append(str(error))
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            finally:
                try:
                    process.stdin.close()
                except (BrokenPipeError, OSError):
                    pass

        feeder = threading.Thread(target=feed, daemon=True)
        feeder.start()
        try:
            code = process.wait(timeout=timeout)
        except BaseException:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait(); feeder.join(timeout=10)
            raise
        feeder.join(timeout=10)
        require(not feeder.is_alive(), 'Recovery pack feeder did not close')
    stdout, stderr = stdout_path.read_text(), stderr_path.read_text()
    commands.append({'argv': argv, 'returncode': code, 'stdout': stdout, 'stderr': stderr,
                     'elapsed_seconds': time.monotonic() - start})
    require(code == 0 and not feed_errors,
            'index-pack/stream failed: ' + '; '.join(feed_errors) + stderr[-3000:])
    tokens = re.findall(r'(?<![0-9a-f])(?:[0-9a-f]{64}|[0-9a-f]{40})(?![0-9a-f])', stdout)
    require(len(tokens) == 1, 'Unexpected index-pack result')
    keep = bare / 'objects' / 'pack' / ('pack-' + tokens[0] + '.keep')
    require(keep.is_file() and not keep.is_symlink() and
            'SPOT-reinstall-recovery' in keep.read_text(), 'Recovery pack .keep is missing')
    return streamed, str(keep)


def restore_raw(plan, target):
    root = target / 'raw-lost-found'; root.mkdir(mode=0o700)
    archive_path, _, archive_pin = plan['controls']['raw_archive']
    require(identity(archive_path.lstat()) == archive_pin['stat7'], 'Raw archive identity changed')
    seen, results = set(), []
    with regular(archive_path) as stream, tarfile.open(fileobj=stream, mode='r|gz') as archive:
        for member in archive:
            name = str(relative(member.name))
            require(member.type in (tarfile.REGTYPE, tarfile.AREGTYPE) and
                    name in plan['raw'] and name not in seen,
                    'Unexpected, duplicate, linked or unsafe raw archive entry: ' + name)
            row = plan['raw'][name]
            require(member.size == row['size_bytes'], 'Raw member size mismatch')
            path = root / name; path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            h, count = hashlib.sha256(), 0
            with archive.extractfile(member) as src, path.open('xb') as dest:
                for block in iter(lambda: src.read(BLOCK), b''):
                    h.update(block); count += len(block); dest.write(block)
            require(count == row['size_bytes'] and h.hexdigest() == row['sha256'],
                    'Raw member EOF SHA256 mismatch')
            actual = read_digest(path)
            require(matches(actual, row), 'Independent restored raw file SHA256 mismatch')
            old = row['original_stat7']
            os.chmod(path, stat.S_IMODE(old[2]), follow_symlinks=False)
            os.utime(path, ns=(old[5], old[5]), follow_symlinks=False)
            results.append({'path': str(path), 'size_bytes': count, 'sha256': h.hexdigest()})
            seen.add(name)
        for block in iter(lambda: archive.fileobj.read(BLOCK), b''):
            require(not block.strip(b'\0'), 'Nonzero unexpected tar trailing bytes')
    require(seen == set(plan['raw']), 'Missing raw lost-found files')
    return results


def restore(manifest, bundle, destination, timeout):
    destination = Path(destination).expanduser().absolute()
    require(not os.path.lexists(destination) and destination.parent.is_dir() and
            not destination.parent.is_symlink(), 'A new destination with an existing real parent is required')
    plan = load_plan(manifest, bundle)  # All large input hashes checked before mkdir.
    destination.mkdir(mode=0o700)
    commands, bare = [], destination / 'history.git'
    run_git(['clone', '--mirror', '--', plan['bundle_path'], bare], timeout, commands)
    require(identity(plan['bundle_path'].lstat()) == plan['bundle_pin']['stat7'],
            'Bundle identity changed during clone')
    streamed, keep = import_parts(plan, destination, timeout, commands)
    run_git(['--git-dir=' + str(bare), 'fsck', '--full'], timeout, commands)
    wanted = plan['objects']
    output = run_git(['--git-dir=' + str(bare), 'cat-file',
                      '--batch-check=%(objectname) %(objecttype) %(objectsize)'], timeout, commands,
                     ''.join(oid + '\n' for oid in wanted))
    lines = output.splitlines()
    require(len(lines) == len(wanted), 'Incomplete all-object batch-check output')
    for oid, line in zip(wanted, lines):
        fields = line.split()
        require(len(fields) == 3 and fields[0] == oid and fields[1] == wanted[oid][0] and
                fields[2].isdigit() and int(fields[2]) == wanted[oid][1],
                'Restored object oid/type/size mismatch: ' + oid)
    raw_files = restore_raw(plan, destination)
    metadata = destination / 'recovery-metadata'; metadata.mkdir(mode=0o700)
    for name in ['metadata_file', 'raw_manifest_file', 'refs_map_file']:
        path, row, pin = plan['controls'][name]
        with (metadata / name).open('xb') as dest:
            actual = read_digest(path, dest, expected_identity=pin['stat7'])
        require(matches(actual, row), 'Recovery metadata changed during copy')
    manifest_target = metadata / 'GIT_RECOVERY_SUPPLEMENT_MANIFEST.json'
    with manifest_target.open('xb') as dest:
        copied = read_digest(plan['manifest_path'], dest)
    require(matches(copied, plan['manifest_pin']), 'Manifest changed during restore')
    return {'schema': 'SPOT_GIT_RECOVERY_SUPPLEMENT_RESTORE_V1', 'passed': True,
            'destination': str(destination), 'history_bare_repository': str(bare),
            'supplement_manifest': plan['manifest_pin'], 'bundle': plan['bundle_pin'],
            'all_part_SHA256_and_complete_pack_SHA256_verified_before_mkdir': True,
            'imported_pack_stream': streamed, 'pack_keep_file': keep,
            'full_git_fsck_passed': True, 'all_metadata_objects_oid_type_size_verified': len(wanted),
            'metadata_size_field': 'size_bytes (legacy size accepted)',
            'raw_files_restored_and_independently_rehashed': len(raw_files), 'raw_files': raw_files,
            'refs_map_preserved_verbatim': str(metadata / 'refs_map_file'),
            'original_refs_overwritten': False, 'original_existing_repository_modified': False,
            'network_or_scientific_controller_started': False, 'max_native_workers': 1,
            'scope': 'Bundle mirror plus all supplement pack objects and original raw lost-found files; not a byte-for-byte clone of the original .git database, reflogs, hooks or worktree bookkeeping.',
            'commands': commands}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True)
    parser.add_argument('--bundle', required=True)
    parser.add_argument('--destination', required=True)
    parser.add_argument('--report', help='New JSON report; default: destination/RESTORE_VERIFICATION.json')
    parser.add_argument('--timeout', type=int, default=3600)
    args = parser.parse_args()
    require(1 <= args.timeout <= 3600, 'Timeout outside 1..3600 seconds')
    destination = Path(args.destination).expanduser().absolute()
    report = Path(args.report).expanduser().absolute() if args.report else destination / 'RESTORE_VERIFICATION.json'
    require(report.is_relative_to(destination) and report != destination,
            'Report must be inside the new destination')
    try:
        result = restore(args.manifest, args.bundle, destination, args.timeout)
        report.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with report.open('x', encoding='utf-8') as output:
            json.dump(result, output, ensure_ascii=False, indent=2); output.write('\n')
        print(json.dumps({'passed': True, 'report': str(report),
                          'objects': result['all_metadata_objects_oid_type_size_verified'],
                          'raw_files': result['raw_files_restored_and_independently_rehashed']}), flush=True)
        return 0
    except Exception as error:
        print(json.dumps({'passed': False, 'error': str(error),
                          'partial_new_destination_may_exist': os.path.lexists(destination),
                          'original_existing_repository_modified': False}), flush=True)
        return 2


if __name__ == '__main__':
    sys.exit(main())
