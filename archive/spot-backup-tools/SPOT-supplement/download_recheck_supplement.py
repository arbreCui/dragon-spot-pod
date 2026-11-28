#!/usr/bin/env python3
"""Download only the additive SPOT recheck supplement; never upload/overwrite."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile
import time

REPO = 'arbreCui/dragon-reset-backup-20261014'
TAG = 'spot-snapshot-20261016'
RELEASE_ID = 414113775
MANIFEST = 'RECHECK_SUPPLEMENT_MANIFEST_20261016.json'
SCHEMA = 'SPOT_REINSTALL_RECHECK_SUPPLEMENT_DELIVERY_V1'
BLOCK = 4 * 1024 * 1024
ATTEMPTS = 3
API_TIMEOUT = 120
DOWNLOAD_TIMEOUT = 600
SHA = re.compile(r'[0-9a-f]{64}\Z')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def relative(value):
    require(isinstance(value, str) and bool(value) and '\x00' not in value and
            '\\' not in value and not value.startswith('/') and
            all(p not in ('', '.', '..') for p in value.split('/')) and
            PurePosixPath(value).as_posix() == value, 'Unsafe relative backup path')
    return value


def safe(base, name):
    name = relative(name)
    require(base.is_dir() and not base.is_symlink(), 'Destination must be a real directory')
    path = base
    for part in name.split('/'):
        path = path / part
        require(not path.is_symlink(), 'Symlink in destination path')
    return path


def file_digest(path):
    fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
    with os.fdopen(fd, 'rb') as source:
        before = os.fstat(source.fileno())
        require(stat.S_ISREG(before.st_mode), 'Expected a regular file')
        h, size = hashlib.sha256(), 0
        for block in iter(lambda: source.read(BLOCK), b''):
            h.update(block)
            size += len(block)
        after = os.fstat(source.fileno())
        fields = ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
        require(all(getattr(before, k) == getattr(after, k) for k in fields), 'File changed during read')
    return size, h.hexdigest()


def api(endpoint):
    error = None
    for attempt in range(1, ATTEMPTS + 1):
        try:
            run = subprocess.run(['gh', 'api', endpoint], stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, text=True, timeout=API_TIMEOUT)
            require(run.returncode == 0, 'GitHub GET failed: ' + run.stderr[-1500:])
            return json.loads(run.stdout)
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            error = exc
            if attempt < ATTEMPTS:
                time.sleep(2 ** attempt)
    raise RuntimeError('GitHub GET failed after 3 bounded attempts: ' + str(error))


def server_record(server, expected=None):
    require(isinstance(server, dict) and server.get('state') == 'uploaded', 'Asset is not uploaded')
    size, digest = server.get('size'), server.get('digest', '')
    require(type(size) is int and size >= 0, 'Invalid server asset size')
    require(isinstance(digest, str) and digest.startswith('sha256:') and
            SHA.fullmatch(digest[7:]), 'Server SHA256 digest missing/invalid')
    require(type(server.get('id')) is int and server['id'] > 0, 'Invalid server asset ID')
    if expected is not None:
        require(size == expected['size_bytes'] and digest == 'sha256:' + expected['sha256'],
                'Server size/SHA256 differs from supplement manifest')
    return size, digest[7:]


def download(base, relative_path, server, expected=None):
    target = safe(base, relative_path)
    size, digest = server_record(server, expected)
    if os.path.lexists(target):
        require(file_digest(target) == (size, digest), 'Existing file differs; refusing to overwrite: ' + relative_path)
        return {'path': relative_path, 'size_bytes': size, 'sha256': digest, 'reused': True}
    target.parent.mkdir(parents=True, exist_ok=True)
    target = safe(base, relative_path)
    error = None
    for attempt in range(1, ATTEMPTS + 1):
        temporary = None
        try:
            fd, name = tempfile.mkstemp(prefix='.spot-recheck-download-', dir=target.parent)
            temporary = Path(name)
            with os.fdopen(fd, 'wb') as output:
                run = subprocess.run(['gh', 'api', '-H', 'Accept: application/octet-stream',
                                      f'repos/{REPO}/releases/assets/{server["id"]}'],
                                     stdout=output, stderr=subprocess.PIPE, timeout=DOWNLOAD_TIMEOUT)
            require(run.returncode == 0, 'Asset GET failed: ' + run.stderr.decode('utf-8', 'replace')[-1500:])
            require(file_digest(temporary) == (size, digest), 'Downloaded asset EOF SHA256/size mismatch')
            safe(base, relative_path)
            # link() claims the final pathname exclusively. Never replace an
            # existing target, even if it appeared while downloading.
            os.link(temporary, target, follow_symlinks=False)
            temporary.unlink()
            temporary = None
            require(file_digest(target) == (size, digest), 'Final file SHA256 mismatch')
            return {'path': relative_path, 'size_bytes': size, 'sha256': digest, 'reused': False}
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            error = exc
            if os.path.lexists(target):
                raise RuntimeError('Final pathname already exists; refusing to overwrite: ' + relative_path) from exc
            if attempt < ATTEMPTS:
                time.sleep(2 ** attempt)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
    raise RuntimeError('Asset download failed after 3 bounded attempts: ' + str(error))


def validate_manifest(value):
    require(isinstance(value, dict) and value.get('schema') == SCHEMA, 'Unknown supplement schema')
    if 'repository' in value:
        require(value['repository'] == REPO, 'Wrong supplement repository')
    if 'tag' in value:
        require(value['tag'] == TAG, 'Wrong supplement tag')
    if 'release_id' in value:
        require(value['release_id'] == RELEASE_ID, 'Wrong supplement release ID')
    rows = value.get('files')
    require(isinstance(rows, list) and 0 < len(rows) <= 10000, 'Invalid supplement files list')
    paths, names = set(), set()
    for row in rows:
        require(isinstance(row, dict), 'Invalid supplement file record')
        path = relative(row.get('path'))
        name = relative(row.get('asset_name'))
        require('/' not in name, 'Asset name must be flat')
        require(path not in paths and name not in names and name != MANIFEST and path != MANIFEST,
                'Duplicate/self-referencing supplement file')
        paths.add(path)
        names.add(name)
        require(type(row.get('size_bytes')) is int and row['size_bytes'] >= 0, 'Invalid expected file size')
        require(isinstance(row.get('sha256'), str) and SHA.fullmatch(row['sha256']), 'Invalid expected SHA256')
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--destination', required=True, help='Separate supplement directory; correct files may be reused')
    args = parser.parse_args()
    base = Path(args.destination).expanduser().absolute()
    require(not base.is_symlink(), 'Destination cannot be a symlink')
    base.mkdir(parents=True, exist_ok=True)
    require(api('repos/' + REPO).get('private') is True, 'Repository must remain private')
    release = api(f'repos/{REPO}/releases/tags/{TAG}')
    require(release.get('id') == RELEASE_ID and release.get('tag_name') == TAG and
            release.get('draft') is False, 'Wrong release identity/tag, or still a draft')
    assets = {}
    for page in range(1, 21):
        rows = api(f'repos/{REPO}/releases/{RELEASE_ID}/assets?per_page=100&page={page}')
        require(isinstance(rows, list), 'Invalid release assets response')
        for row in rows:
            name = row.get('name')
            require(isinstance(name, str) and name not in assets, 'Duplicate/missing server asset name')
            assets[name] = row
        if len(rows) < 100:
            break
    else:
        raise RuntimeError('Release asset pagination exceeded bounded 20-page limit')
    require(MANIFEST in assets, 'Supplement manifest asset missing')
    require(assets[MANIFEST].get('size', 2**64) <= 16 * 1024**2, 'Supplement manifest is unexpectedly large')
    receipts = [download(base, MANIFEST, assets[MANIFEST])]
    with safe(base, MANIFEST).open(encoding='utf-8') as source:
        manifest = json.load(source)
    for row in validate_manifest(manifest):
        require(row['asset_name'] in assets, 'Supplement asset missing on server: ' + row['asset_name'])
        receipts.append(download(base, row['path'], assets[row['asset_name']], row))
        print(json.dumps(receipts[-1], ensure_ascii=False), flush=True)
    print(json.dumps({'schema': 'SPOT_RECHECK_SUPPLEMENT_DOWNLOAD_VERIFICATION_V1', 'passed': True,
                      'repository': REPO, 'release_id': RELEASE_ID,
                      'all_server_and_local_full_EOF_SHA256_verified': True,
                      'files': receipts, 'original_474_assets_modified': False}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(json.dumps({'passed': False, 'error': str(error), 'existing_files_overwritten': False}), file=sys.stderr)
        sys.exit(2)
