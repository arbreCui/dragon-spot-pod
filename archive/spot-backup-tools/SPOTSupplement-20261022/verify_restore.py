#!/usr/bin/env python3
"""Verify a SPOT supplement, optionally restoring to a new directory.

Only Python standard-library reads/writes are used. Restored code is never run.
An interrupted or refused restoration is left for inspection, never erased.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import gzip
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import tarfile
import zlib

BLOCK = 1024 * 1024
HEX = re.compile(r'[0-9a-f]{64}\Z')
SCHEMA = 'spot-supplement-v1'


class Refusal(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise Refusal(message)


def integer(value, label, minimum=0):
    require(type(value) is int and value >= minimum, 'invalid integer: ' + label)
    return value


def relative(value):
    require(type(value) is str and bool(value), 'empty/non-string relative path')
    require(not any(ord(c) < 32 or ord(c) == 127 for c in value), 'control character in path')
    require('\\' not in value and not value.startswith('/'), 'absolute/backslash path')
    pieces = value.split('/')
    require(all(piece not in ('', '.', '..') for piece in pieces), 'noncanonical relative path')
    p = PurePosixPath(value)
    require(not p.is_absolute() and p.as_posix() == value, 'unsafe relative path')
    return p


def identity(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size,
            st.st_mtime_ns, st.st_ctime_ns)


def ordinary_parents(path):
    for parent in reversed(path.parents):
        st = parent.lstat()
        require(stat.S_ISDIR(st.st_mode), 'symlink/non-directory parent: ' + str(parent))


@contextmanager
def regular(path):
    path = Path(path).absolute()
    ordinary_parents(path)
    fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode), 'non-regular package file: ' + str(path))
        require(identity(path.lstat()) == identity(before), 'path changed while opening: ' + str(path))
        yield stream, before
        require(identity(os.fstat(stream.fileno())) == identity(before), 'open file changed: ' + str(path))
        require(identity(path.lstat()) == identity(before), 'path replaced while reading: ' + str(path))


def stream_digest(stream):
    digest, total = hashlib.sha256(), 0
    for block in iter(lambda: stream.read(BLOCK), b''):
        digest.update(block)
        total += len(block)
    return total, digest.hexdigest()


def file_digest(path):
    with regular(path) as (stream, before):
        count, checksum = stream_digest(stream)
        require(count == before.st_size, 'file length changed')
        return count, checksum


def load_manifest(package):
    with regular(package / 'MANIFEST.json') as (stream, _):
        # Duplicate keys cannot silently change the selected path/hash.
        def unique(pairs):
            result = {}
            for key, value in pairs:
                require(key not in result, 'duplicate JSON key: ' + key)
                result[key] = value
            return result
        manifest = json.load(stream, object_pairs_hook=unique,
                             parse_constant=lambda s: (_ for _ in ()).throw(Refusal('nonfinite JSON: ' + s)))
    require(type(manifest) is dict and manifest.get('schema') == SCHEMA, 'unsupported manifest schema')
    rows = manifest.get('files')
    require(type(rows) is list, 'manifest files must be an array')
    selected = {}
    for row in rows:
        require(type(row) is dict, 'invalid file row')
        name = relative(row.get('path')).as_posix()
        require(name not in selected, 'duplicate manifest path: ' + name)
        integer(row.get('size'), name + ' size')
        require(type(row.get('sha256')) is str and HEX.fullmatch(row['sha256']), 'invalid file SHA: ' + name)
        integer(row.get('mode'), name + ' mode')
        require(row['mode'] <= 0o7777, 'mode must contain permission bits only')
        integer(row.get('mtime_ns'), name + ' mtime_ns')
        selected[name] = row
    for name in selected:
        require(not any(p.as_posix() in selected for p in PurePosixPath(name).parents
                        if p.as_posix() != '.'), 'file is an ancestor of another file: ' + name)
    require(integer(manifest.get('file_count'), 'file_count') == len(selected), 'file_count differs')
    require(integer(manifest.get('total_bytes'), 'total_bytes') == sum(r['size'] for r in rows), 'total_bytes differs')
    payload = manifest.get('payload')
    require(type(payload) is dict and payload.get('name') == 'payload.tar.gz', 'fixed payload name required')
    integer(payload.get('size'), 'payload size', 1)
    require(type(payload.get('sha256')) is str and HEX.fullmatch(payload['sha256']), 'invalid payload SHA')
    return manifest, selected


def verify_sums(package):
    path = package / 'SHA256SUMS'
    if not os.path.lexists(path):
        return {}
    with regular(path) as (stream, _):
        text = stream.read().decode('utf-8')
    rows = {}
    for line in text.splitlines():
        match = re.fullmatch(r'([0-9a-f]{64}) [ *](.+)', line)
        require(match is not None, 'malformed SHA256SUMS line')
        checksum, name = match.groups()
        name = relative(name).as_posix()
        require(name not in rows, 'duplicate SHA256SUMS path: ' + name)
        size, actual = file_digest(package / name)
        require(actual == checksum, 'SHA256SUMS mismatch: ' + name)
        rows[name] = dict(size=size, sha256=actual)
    require({'MANIFEST.json', 'payload.tar.gz', 'verify_restore.py'} <= rows.keys(),
            'SHA256SUMS omits a required package file')
    return rows


def fresh_destination(value, package):
    if value is None:
        return None
    require(type(value) is str and value.startswith('/'), 'restore destination must be absolute')
    require(all(piece not in ('.', '..') for piece in value.split('/')), 'unsafe restore destination')
    destination = Path(value)
    require(not os.path.lexists(destination), 'restore destination already exists')
    ordinary_parents(destination)
    require(not destination.is_relative_to(package), 'restore destination must be outside the package')
    destination.mkdir(mode=0o700)
    return destination


def create_file(destination, name):
    current = destination
    pieces = relative(name).parts
    for piece in pieces[:-1]:
        current = current / piece
        try:
            current.mkdir(mode=0o700)
        except FileExistsError:
            require(stat.S_ISDIR(current.lstat().st_mode), 'unsafe restoration parent')
    ordinary_parents(current / pieces[-1])
    fd = os.open(current / pieces[-1], os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                 getattr(os, 'O_NOFOLLOW', 0), 0o600)
    return os.fdopen(fd, 'wb')


def restored_inventory(destination):
    files, directories = set(), set()
    for parent, names, leaves in os.walk(destination, followlinks=False):
        for name in names:
            p = Path(parent) / name
            require(stat.S_ISDIR(p.lstat().st_mode), 'unexpected restored link/directory')
            directories.add(p.relative_to(destination).as_posix())
        for name in leaves:
            p = Path(parent) / name
            require(stat.S_ISREG(p.lstat().st_mode), 'unexpected restored non-regular file')
            files.add(p.relative_to(destination).as_posix())
    return files, directories


def final_restore_check(destination, selected):
    expected_dirs = {p.as_posix() for name in selected for p in PurePosixPath(name).parents
                     if p.as_posix() != '.'}
    require(restored_inventory(destination) == (set(selected), expected_dirs), 'restored inventory differs')
    for name, row in selected.items():
        path = destination / name
        ordinary_parents(path)
        fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
        with os.fdopen(fd, 'rb') as stream:
            before = os.fstat(stream.fileno())
            require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, 'unsafe restored file')
            # Open while owner-readable, then apply exact metadata. Even mode
            # 000 files can be fully rehashed through this already-open FD.
            os.fchmod(stream.fileno(), row['mode'])
            os.utime(stream.fileno(), ns=(row['mtime_ns'], row['mtime_ns']))
            expected = os.fstat(stream.fileno())
            require(stat.S_IMODE(expected.st_mode) == row['mode'] and
                    expected.st_mtime_ns == row['mtime_ns'], 'restored metadata differs: ' + name)
            size, checksum = stream_digest(stream)
            require((size, checksum) == (row['size'], row['sha256']), 'restored content differs: ' + name)
            require(identity(os.fstat(stream.fileno())) == identity(expected) and
                    identity(path.lstat()) == identity(expected), 'restored file changed during verification')
    require(restored_inventory(destination) == (set(selected), expected_dirs), 'final restored tree differs')


def verify_package(package_path, restore_to=None):
    package = Path(package_path).absolute()
    ordinary_parents(package)
    require(stat.S_ISDIR(package.lstat().st_mode), 'package is not an ordinary directory')
    sums = verify_sums(package)
    manifest, selected = load_manifest(package)
    payload = manifest['payload']
    destination = None
    seen, byte_count = set(), 0
    with regular(package / payload['name']) as (compressed, before):
        size, checksum = stream_digest(compressed)
        require((size, checksum) == (payload['size'], payload['sha256']), 'payload SHA/size mismatch')
        require(size == before.st_size, 'payload length changed')
        compressed.seek(0)
        destination = fresh_destination(restore_to, package)
        with gzip.GzipFile(fileobj=compressed, mode='rb') as decoded:
            with tarfile.open(fileobj=decoded, mode='r|') as archive:
                for member in archive:
                    name = relative(member.name).as_posix()
                    require(member.type in (tarfile.REGTYPE, tarfile.AREGTYPE), 'non-regular tar member: ' + name)
                    require(name in selected and name not in seen, 'unknown/duplicate tar member: ' + name)
                    require(not member.sparse, 'sparse tar members are not supported')
                    row = selected[name]
                    require(member.size == row['size'], 'tar member size mismatch: ' + name)
                    digest, count = hashlib.sha256(), 0
                    output = create_file(destination, name) if destination is not None else None
                    try:
                        with archive.extractfile(member) as source:
                            for block in iter(lambda: source.read(BLOCK), b''):
                                count += len(block)
                                require(count <= row['size'], 'oversized member')
                                digest.update(block)
                                if output is not None:
                                    output.write(block)
                        require((count, digest.hexdigest()) == (row['size'], row['sha256']),
                                'tar member SHA/size mismatch: ' + name)
                        if output is not None:
                            output.flush()
                            os.fsync(output.fileno())
                    finally:
                        if output is not None:
                            output.close()
                    seen.add(name)
                    byte_count += count
                # Drain tarfile's own buffer, not just the gzip object. Reject
                # hidden extra archives/nonzero trailing data; validate gzip EOF.
                for padding in iter(lambda: archive.fileobj.read(BLOCK), b''):
                    require(not any(padding), 'nonzero trailing tar data')
        require(seen == set(selected), 'missing tar members')
        require(byte_count == manifest['total_bytes'], 'verified total bytes differ')
    if destination is not None:
        final_restore_check(destination, selected)
    # Detect changed package metadata/checksum entries across restoration.
    require(load_manifest(package)[0] == manifest, 'manifest changed during verification')
    require(verify_sums(package) == sums, 'package checksums changed during verification')
    return dict(schema='spot-supplement-verification-v1', status='PASS',
        package=str(package), file_count=len(seen), total_bytes=byte_count,
        payload_size=payload['size'], payload_sha256=payload['sha256'],
        checksum_file_count=len(sums), restored_to=str(destination) if destination else None,
        restored_tree_full_sha256_verified=destination is not None,
        restored_mode_mtime_verified=destination is not None,
        native_process_started=False, restored_code_executed=False)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('package')
    parser.add_argument('--restore-to')
    args = parser.parse_args(argv)
    try:
        result = verify_package(args.package, args.restore_to)
        print(json.dumps(result, sort_keys=True))
        return 0
    except (OSError, ValueError, KeyError, TypeError, EOFError, OverflowError,
            tarfile.TarError, zlib.error) as error:
        print(json.dumps(dict(schema='spot-supplement-verification-v1', status='FAIL',
            error=str(error), native_process_started=False, restored_code_executed=False), sort_keys=True))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
