"""New current bindings for historical evidence; never an old Host acceptance.

Historical pins are inputs, not rewritten identities.  A same-path transition
may change only st_dev.  A missing file may instead be copied from an explicitly
identified, byte-identical canonical source to a NEW durable path.  Callers must
bind the historical scope to their authentic, unchanged receipt/manifest.

No project modules, processes, worker threads, or transport are used.  Use one
Budget().checkpoint across a batch to retain the 300 s / 512 MiB process limits.
"""

import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import sys
import time

SCHEMA = 'A1B2A3_CURRENT_IDENTITY_RECERTIFICATION_V1'
PIN_KEYS = {'path', 'sha256', 'size_bytes', 'identity'}
CHUNK_BYTES = 2**20
# Same fixed exceptions as a1b2a3_rebuilt_preflight.verify_pins; no project import.
APPROVED_SYSTEM_TOOLS = frozenset({
    '/Library/Developer/CommandLineTools/usr/bin/llvm-nm',
    '/Library/Developer/CommandLineTools/usr/bin/llvm-otool', '/bin/ps',
    str(Path('${HOME}/Projects/_tools/envs/openmc-dev/bin/python3.12').resolve()),
})


class Refusal(ValueError):
    pass


def need(condition, message):
    if not condition:
        raise Refusal(message)


class Budget:
    """Same-process peak RSS; no resetting its high-water mark between rows."""
    def __init__(self):
        self.started = time.monotonic()

    def checkpoint(self):
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        peak = int(peak if sys.platform == 'darwin' else peak * 1024)
        need(time.monotonic() - self.started < 300, '300 second budget exceeded')
        need(peak < 512 * 2**20, '512 MiB process peak exceeded')


def _guard(checkpoint):
    local = Budget()
    def check():
        local.checkpoint()
        if checkpoint is not None:
            checkpoint()
    check()
    return check


def _identity(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
            s.st_mtime_ns, s.st_ctime_ns]


def _path(value):
    need(type(value) is str, 'path must be a string')
    p = Path(value)
    need(p.is_absolute() and '..' not in p.parts and str(p) == value,
         'absolute normalized path required')
    return p


def _no_links(p):
    for part in (p, *p.parents):
        try:
            s = part.lstat()
        except FileNotFoundError:
            continue
        need(not stat.S_ISLNK(s.st_mode), f'symlink refused: {part}')


def _pin(value, *, allow_tool_hardlink=False):
    need(type(value) is dict and set(value) == PIN_KEYS, 'invalid full pin shape')
    _path(value['path'])
    sha = value['sha256']
    need(type(sha) is str and len(sha) == 64 and
         all(c in '0123456789abcdef' for c in sha), 'invalid SHA256')
    n, ident = value['size_bytes'], value['identity']
    need(type(n) is int and n >= 0, 'invalid size')
    need(type(ident) is list and len(ident) == 7 and
         all(type(x) is int and x >= 0 for x in ident), 'invalid identity7')
    need(type(allow_tool_hardlink) is bool, 'hardlink authorization must be boolean')
    need(not allow_tool_hardlink or value['path'] in APPROVED_SYSTEM_TOOLS,
         'not an approved system-tool pathname')
    need(ident[4] == n and stat.S_ISREG(ident[2]) and
         (ident[3] == 1 or allow_tool_hardlink and ident[3] == 2),
         'regular-file/hardlink historical contract violated')
    return value


def _copy(value):
    return json.loads(json.dumps(value, allow_nan=False))


def _regular(s, allow_tool_hardlink):
    need(stat.S_ISREG(s.st_mode) and
         (s.st_nlink == 1 or allow_tool_hardlink and s.st_nlink == 2),
         'regular-file/hardlink current contract violated')
    need(s.st_uid in (os.getuid(), 0), 'foreign owner')


def stable_current_pin(path, *, checkpoint=None, allow_tool_hardlink=False):
    """Full streaming SHA, stable O_NOFOLLOW FD and pathname, exact int64 times."""
    check = _guard(checkpoint)
    p = _path(str(path))
    need(type(allow_tool_hardlink) is bool and
         (not allow_tool_hardlink or str(p) in APPROVED_SYSTEM_TOOLS),
         'unapproved hardlink exception')
    _no_links(p)
    before = p.lstat()
    _regular(before, allow_tool_hardlink)
    digest, total = hashlib.sha256(), 0
    with os.fdopen(os.open(p, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
        need(_identity(before) == _identity(os.fstat(stream.fileno())), 'open race')
        while block := stream.read(CHUNK_BYTES):
            check()
            digest.update(block)
            total += len(block)
        check()
        need(_identity(before) == _identity(os.fstat(stream.fileno())), 'FD changed')
    _no_links(p)
    need(_identity(before) == _identity(p.lstat()) and total == before.st_size,
         'pathname changed')
    return dict(path=str(p), sha256=digest.hexdigest(), size_bytes=total,
                identity=_identity(before))


def _current(expected, check):
    _pin(expected)
    got = stable_current_pin(expected['path'], checkpoint=check)
    need(got == expected, 'current full pin changed')
    return got


def _row(kind, historical, current, *, approved_system_tool_hardlink=False, **extra):
    return dict(kind=kind, historical_pin=_copy(historical), current_pin=current,
                historical_identity_rewritten=False, original_host_verified=False,
                scientific_acceptance=False,
                approved_system_tool_hardlink=approved_system_tool_hardlink, **extra)


def recertify(historical_pin, *, checkpoint=None, allow_tool_hardlink=False):
    """Authorize no arbitrary inode, mode, timestamp, hardlink or content drift."""
    historical = _pin(historical_pin, allow_tool_hardlink=allow_tool_hardlink)
    current = stable_current_pin(historical['path'], checkpoint=checkpoint,
                                 allow_tool_hardlink=allow_tool_hardlink)
    need(current['size_bytes'] == historical['size_bytes'] and
         current['sha256'] == historical['sha256'], 'historical content differs')
    need(current['identity'][1:] == historical['identity'][1:],
         'identity drift beyond st_dev')
    kind = 'unchanged' if current == historical else 'device_only_transition'
    return _row(kind, historical, current,
                approved_system_tool_hardlink=allow_tool_hardlink)


def _missing(historical):
    p = _path(historical['path'])
    _no_links(p)
    try:
        p.lstat()
    except FileNotFoundError:
        return
    raise Refusal('historical path still exists')


def restore_missing(historical_pin, canonical_pin, durable_path, *, checkpoint=None):
    """Create a new identity, never recreate/overwrite the historical pathname.

    Destination must have an existing real parent.  A failed copy is left as an
    unaccepted artifact (no positive row); this routine never deletes evidence.
    The caller chooses the authorized durable destination and accounts its bytes.
    """
    check = _guard(checkpoint)
    historical, canonical = _pin(historical_pin), _pin(canonical_pin)
    _missing(historical)
    need(canonical['sha256'] == historical['sha256'] and
         canonical['size_bytes'] == historical['size_bytes'], 'canonical bytes differ')
    source = _current(canonical, check)
    target = _path(str(durable_path))
    need(str(target) not in (historical['path'], source['path']),
         'destination must be a new pathname')
    _no_links(target)
    parent = target.parent.lstat()
    need(stat.S_ISDIR(parent.st_mode) and parent.st_uid == os.getuid(),
         'destination parent must be an owned directory')
    digest, total = hashlib.sha256(), 0
    with os.fdopen(os.open(source['path'], os.O_RDONLY | os.O_NOFOLLOW), 'rb') as src:
        need(_identity(os.fstat(src.fileno())) == source['identity'], 'source open race')
        with os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                              os.O_NOFOLLOW, 0o600), 'wb') as dst:
            created = _identity(os.fstat(dst.fileno()))
            while block := src.read(CHUNK_BYTES):
                check()
                need(dst.write(block) == len(block), 'short write')
                digest.update(block)
                total += len(block)
            dst.flush()
            os.fsync(dst.fileno())
            written = _identity(os.fstat(dst.fileno()))
            need(created[:2] == written[:2], 'destination FD changed')
        check()
        need(_identity(os.fstat(src.fileno())) == source['identity'], 'source FD changed')
    need(total == historical['size_bytes'] and digest.hexdigest() == historical['sha256'],
         'copy content mismatch')
    _current(source, check)
    _missing(historical)
    current = stable_current_pin(target, checkpoint=check)
    need(current['identity'] == written and current['sha256'] == historical['sha256'],
         'destination verification failed')
    parent_fd = os.open(target.parent, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        need(_identity(os.fstat(parent_fd))[:2] == _identity(parent)[:2],
             'destination directory changed')
        os.fsync(parent_fd)
    finally:
        os.close(parent_fd)
    check()
    return _row('restored_to_new_path', historical, current, canonical_pin=source)


def unresolved(historical_pin, reason):
    """An explicit missing row remains incomplete even when every other row passes."""
    historical = _pin(historical_pin)
    _missing(historical)
    need(type(reason) is str and bool(reason.strip()), 'missing reason required')
    return _row('unresolved_missing', historical, None, reason=reason)


def validate_bindings(expected_historical_pins, rows, *, checkpoint=None,
                      approved_system_tools=()):
    """Recheck all current bytes; preserve the exact historical scope and gaps.

    This is a current-file certificate only.  It cannot authorize transport or
    substitute for historical scientific checks, a new PLAN, or its source gate.
    """
    check = _guard(checkpoint)
    allowed = frozenset(approved_system_tools)
    need(allowed <= APPROVED_SYSTEM_TOOLS, 'unapproved system-tool allowlist')
    need(type(expected_historical_pins) is list and expected_historical_pins,
         'nonempty explicit historical scope required')
    need(type(rows) is list, 'rows must be a list')
    expected = {}
    for item in expected_historical_pins:
        check()
        need(type(item) is dict, 'invalid historical pin')
        _pin(item, allow_tool_hardlink=item.get('path') in allowed)
        need(item['path'] not in expected, 'duplicate historical pathname')
        expected[item['path']] = item
    found, targets, complete = {}, set(), True
    common = {'kind', 'historical_pin', 'current_pin', 'historical_identity_rewritten',
              'original_host_verified', 'scientific_acceptance',
              'approved_system_tool_hardlink'}
    for row in rows:
        check()
        need(type(row) is dict, 'invalid row')
        tool = row.get('approved_system_tool_hardlink')
        need(type(tool) is bool, 'missing typed hardlink contract')
        historical = _pin(row.get('historical_pin'), allow_tool_hardlink=tool)
        name = historical['path']
        need(not tool or name in allowed, 'system-tool exception not authorized for batch')
        need(name in expected and historical == expected[name] and name not in found,
             'row scope/pin mismatch or duplicate')
        need(all(row.get(k) is False for k in ('historical_identity_rewritten',
                 'original_host_verified', 'scientific_acceptance')), 'false qualification required')
        kind = row.get('kind')
        if kind in ('unchanged', 'device_only_transition'):
            need(set(row) == common, 'unexpected transition fields')
            _pin(row.get('current_pin'), allow_tool_hardlink=tool)
            need(row == recertify(historical, checkpoint=check, allow_tool_hardlink=tool),
                 'transition changed')
        elif kind == 'restored_to_new_path':
            need(set(row) == common | {'canonical_pin'}, 'unexpected restoration fields')
            need(tool is False, 'hardlink exception forbidden for restored copies')
            _missing(historical)
            source = _current(row['canonical_pin'], check)
            current = _current(row['current_pin'], check)
            need(current['path'] not in (name, source['path']), 'invalid restored destination')
            need(source['sha256'] == current['sha256'] == historical['sha256'] and
                 source['size_bytes'] == current['size_bytes'] == historical['size_bytes'],
                 'restoration content differs')
        elif kind == 'unresolved_missing':
            need(set(row) == common | {'reason'} and row['current_pin'] is None,
                 'unexpected unresolved fields')
            need(tool is False, 'hardlink exception forbidden for missing rows')
            need(row == unresolved(historical, row['reason']), 'unresolved row changed')
            complete = False
        else:
            raise Refusal('unknown transition kind')
        if row['current_pin'] is not None:
            target = row['current_pin']['path']
            need(target not in targets, 'multiple histories mapped to one destination')
            targets.add(target)
        found[name] = _copy(row)
    need(set(found) == set(expected), 'historical scope incomplete')
    scope = json.dumps([expected[k] for k in sorted(expected)], sort_keys=True,
                       separators=(',', ':'), allow_nan=False).encode()
    check()
    return dict(schema=SCHEMA, status=('PASS_CURRENT_BINDINGS_COMPLETE' if complete else
                'PARTIAL_CURRENT_BINDINGS_UNRESOLVED'), complete=complete,
                historical_scope_sha256=hashlib.sha256(scope).hexdigest(),
                historical_count=len(expected), current_count=len(targets),
                bindings=[found[k] for k in sorted(found)],
                original_host_verified=False, scientific_acceptance=False,
                transport_authorized=False, new_plan_required=True,
                approved_system_tools=sorted(allowed),
                limits=dict(elapsed_seconds=300, rss_bytes=512 * 2**20, worker_threads=0))
