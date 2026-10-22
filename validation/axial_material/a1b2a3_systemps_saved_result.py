"""Saved-only recovery for one exact oversized upstream294-systemps RESULT.

The original live 32 MiB reader, its exit status, all other metadata bounds and
the 128 MiB output cap are unchanged. This module neither creates processes nor
offers an execution/admission API. It returns the original JSON object after
removing only JSON whitespace outside strings from the verified saved bytes.
"""
from __future__ import annotations
import fcntl
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import sys

EXPECTED_PIN = {
    'path': '${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream294-systemps-test-20261023/RESULT.json',
    'sha256': 'c8f2bd211fb286ee55a5ec8629a857cc6d8dcd11284b068333b29134ae2d4543',
    'size_bytes': 33603523,
    'identity': [16777229, 7686106, 33188, 1, 33603523,
                 1792701024763817208, 1792701024763817208],
}
CHUNK_BYTES = 64 * 1024
COMPACT_BOUND = 32 * 2**20
RSS_BOUND = 512 * 2**20


class SavedResultRefusal(ValueError):
    pass


def need(condition, reason):
    if not condition:
        raise SavedResultRefusal(reason)


def identity(info):
    return [info.st_dev, info.st_ino, info.st_mode, info.st_nlink, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns]


def validate_pin(pin):
    need(isinstance(pin, dict) and set(pin) == set(EXPECTED_PIN), 'exact saved-result pin fields required')
    need(type(pin['path']) is str and type(pin['sha256']) is str and
         type(pin['size_bytes']) is int and isinstance(pin['identity'], list) and
         len(pin['identity']) == 7 and all(type(x) is int for x in pin['identity']),
         'strict saved-result pin types required')
    need(pin == EXPECTED_PIN, 'only the exact already-saved RESULT is authorized')


def _memory_check():
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    peak *= 1 if sys.platform == 'darwin' else 1024
    need(peak < RSS_BOUND, 'saved-reader process RSS ceiling exceeded')


def _check_path(pin, fd=None):
    validate_pin(pin)
    path = Path(pin['path'])
    need(not any(p.is_symlink() for p in (path, *path.parents)), 'saved-result symlink refused')
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and info.st_nlink == 1,
         'owned single-link saved-result required')
    need(identity(info) == pin['identity'] and info.st_size == pin['size_bytes'],
         'saved-result pathname current7 changed')
    if fd is not None:
        opened = os.fstat(fd)
        need(opened.st_uid == os.getuid() and identity(opened) == pin['identity'],
             'saved-result open FD identity changed')
        need(fcntl.fcntl(fd, fcntl.F_GETFL) & os.O_ACCMODE == os.O_RDONLY,
             'saved-result descriptor must be read-only')
    return path


class _WhitespaceCompactor:
    """Byte-state machine; UTF-8, strings, escapes and number spelling are kept."""
    def __init__(self):
        self.output = bytearray()
        self.in_string = False
        self.escaped = False
        self.previous = None
        self.had_space = False

    def feed(self, chunk):
        need(type(chunk) is bytes and len(chunk) <= CHUNK_BYTES, 'small byte chunks required')
        compact = bytearray()
        for value in chunk:
            if self.in_string:
                compact.append(value)
                if self.escaped:
                    self.escaped = False
                elif value == 92:
                    self.escaped = True
                elif value == 34:
                    self.in_string = False
                    self.previous = 34
                    self.had_space = False
            elif value not in (9, 10, 13, 32):
                scalar = b'-+0123456789.eEtruefalsn'
                need(not (self.had_space and self.previous is not None and
                          self.previous in scalar and value in scalar),
                     'whitespace cannot join scalar token fragments')
                compact.append(value)
                self.previous = value
                self.had_space = False
                if value == 34:
                    self.in_string = True
            else:
                self.had_space = True
        need(len(self.output) + len(compact) < COMPACT_BOUND, 'compacted payload must remain below original 32 MiB bound')
        self.output.extend(compact)

    def finish(self):
        need(not self.in_string and not self.escaped, 'truncated JSON string or escape')
        return self.output


def _json_object(pairs):
    value = {}
    for key, item in pairs:
        need(key not in value, 'duplicate JSON key refused')
        value[key] = item
    return value


def _invalid_constant(value):
    raise SavedResultRefusal('nonfinite JSON value refused: ' + value)


def _decode_object(compact):
    value = json.loads(compact, object_pairs_hook=_json_object, parse_constant=_invalid_constant)
    need(isinstance(value, dict), 'saved RESULT must be a JSON object')
    return value


def load_saved_result_bytes(pin):
    """Return (compact UTF-8 bytes, facts) for the one exact saved RESULT.

    This avoids object re-serialization in existing saved-analysis readers.
    Their original JSON parser remains responsible for decoding the bytes.
    """
    validate_pin(pin)
    _memory_check()
    path = _check_path(pin)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    compactor, digest, consumed = _WhitespaceCompactor(), hashlib.sha256(), 0
    try:
        _check_path(pin, descriptor)
        while consumed < pin['size_bytes']:
            block = os.read(descriptor, min(CHUNK_BYTES, pin['size_bytes'] - consumed))
            need(bool(block), 'saved-result truncated before its exact bound')
            digest.update(block)
            consumed += len(block)
            compactor.feed(block)
            _memory_check()
        # No extra byte is requested: exact fstat size/current7 before and after
        # proves EOF while limiting the read to the one authorized byte count.
        _check_path(pin, descriptor)
        need(consumed == pin['size_bytes'] and digest.hexdigest() == pin['sha256'],
             'complete saved-result byte count or SHA mismatch')
    finally:
        os.close(descriptor)
    compact = bytes(compactor.finish())
    del compactor
    _memory_check()
    _check_path(pin)
    facts = dict(schema='A1B2A3_SYSTEMPS_EXACT_SAVED_RESULT_RECOVERY_V1',
        input_pin=dict(pin, identity=list(pin['identity'])), raw_bytes_read=consumed,
        raw_sha256=digest.hexdigest(), compact_bytes=len(compact),
        compact_sha256=hashlib.sha256(compact).hexdigest(),
        transformation='remove only ASCII JSON whitespace outside strings',
        original_live_reader_bound_bytes=COMPACT_BOUND, original_cli_exit_code=1,
        original_live_reader_changed=False, other_file_bounds_changed=False,
        output_cap_bytes=128*2**20, rss_bound_bytes=RSS_BOUND,
        native_started=False, execution_authorized=False, scientific_success_granted=False)
    return compact, facts


def load_saved_result(pin):
    """Return (original_object, read_facts); only EXPECTED_PIN is accepted."""
    compact, facts = load_saved_result_bytes(pin)
    value = _decode_object(compact)
    del compact
    _memory_check()
    _check_path(pin)
    return value, facts


def read_saved_result(pin):
    """Signature-compatible saved-only reader for a scoped verification wrapper."""
    return load_saved_result(pin)[0]
