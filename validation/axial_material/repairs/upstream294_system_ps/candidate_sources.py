"""Generate unapplied candidate text in memory from two exact frozen sources.

This module has no write/apply/launch API. Unified hunks must match every context
and removed line, all line counts and both source SHA-256 identities. The patch
names historical files solely to identify its bases; they are never modified.
"""
from __future__ import annotations
import hashlib
import os
from pathlib import Path
import re
import stat

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
BASES = {
    'fd': ('a1b2a3_axial_upstream294_permission_fd.py',
           'cc5fc2bf65f63983800be39ad029c29daba881e65883f14d53fe419a24c191ae'),
    'host': ('a1b2a3_axial_upstream294_permission.py',
             '701ee6e3d23d88d54e220a6c137bb1bdb5764c0ba72d5fbcc7971d3d8f3008e3'),
}
PATCH_SHA256 = '4db4980d8ff37079ac9fe5f9b497959e6a5a17b3d16f16e116f000aedbe0073e'
EXPECTED_CANDIDATES = {
    'fd': '4a64b0c752f6406062e557f46caa8268f699fd6e9e9a66d1cc09b955ae255fd1',
    'host': '4fb4d913ebae6d0312439b10a05260d7a8550d30365239c7cd1098ef2a520db7',
}
HUNK = re.compile(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@\n\Z')


class CandidateRefusal(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise CandidateRefusal(reason)


def identity(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def read_exact(path, expected_sha):
    require(path.is_absolute() and '..' not in path.parts and
            not any(p.is_symlink() for p in (path, *path.parents)), 'ordinary absolute source path required')
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_uid == os.getuid() and
            before.st_nlink == 1 and before.st_size < 2**20, 'small owned single-link source required')
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), 'rb') as stream:
        require(identity(os.fstat(stream.fileno())) == identity(before), 'source open identity changed')
        raw = stream.read(before.st_size + 1)
        require(identity(os.fstat(stream.fileno())) == identity(before), 'source EOF identity changed')
    require(identity(path.lstat()) == identity(before) and len(raw) == before.st_size, 'source pathname changed')
    require(hashlib.sha256(raw).hexdigest() == expected_sha, 'frozen source or patch SHA mismatch')
    return raw.decode('utf-8')


def apply_section(source, rows):
    """Strict pure-string unified-hunk application; reject rather than fuzz."""
    original = source.splitlines(keepends=True)
    output, cursor, at, hunks = [], 0, 0, 0
    while at < len(rows):
        match = HUNK.fullmatch(rows[at])
        require(match is not None, 'unexpected unified patch row')
        old_start, old_count, new_start, new_count = (
            int(value) if value is not None else 1 for value in match.groups())
        require(old_start >= 1 and new_start >= 1, 'unsupported zero-origin hunk')
        start = old_start - 1
        require(cursor <= start <= len(original), 'overlapping or out-of-range hunk')
        output.extend(original[cursor:start])
        require(new_start - 1 == len(output), 'new hunk position mismatch')
        cursor = start
        at += 1
        consumed = produced = 0
        while at < len(rows) and not rows[at].startswith('@@ '):
            row = rows[at]
            require(row and row[0] in ' +-', 'invalid unified patch operation')
            prefix, text = row[0], row[1:]
            if prefix in ' -':
                require(cursor < len(original) and original[cursor] == text, 'hunk context/removal mismatch')
                cursor += 1
                consumed += 1
            if prefix in ' +':
                output.append(text)
                produced += 1
            at += 1
        require(consumed == old_count and produced == new_count, 'hunk line count mismatch')
        hunks += 1
    require(hunks > 0, 'empty patch section')
    output.extend(original[cursor:])
    return ''.join(output)


def sources():
    """Return {'fd': str, 'host': str}; no candidate file is created."""
    patch = read_exact(HERE / 'UNAPPLIED.patch', PATCH_SHA256).splitlines(keepends=True)
    results, at = {}, 0
    for role, (name, digest) in BASES.items():
        path = ROOT / 'validation/axial_material' / name
        # The preserved diff's absolute labels are fixed historical evidence.
        label = '${SPOT_ROOT}/validation/axial_material/' + name
        require(patch[at:at+2] == ['--- ' + label + '\n', '+++ ' + label + '\n'],
                'unexpected target/order: only the two frozen bases are permitted')
        at += 2
        end = at
        while end < len(patch) and not patch[end].startswith('--- '):
            end += 1
        result = apply_section(read_exact(path, digest), patch[at:end])
        require(hashlib.sha256(result.encode()).hexdigest() == EXPECTED_CANDIDATES[role],
                'candidate output differs from reviewed unapplied repair')
        results[role] = result
        at = end
    require(at == len(patch), 'unexpected extra patch target or trailing data')
    return results
