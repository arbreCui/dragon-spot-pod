"""Offline, lossless five-stream serialization candidate; no process authority.

This module does not replace the frozen observer, native reader, or supervisor.
The 256 KiB gate below charges the complete *encoded* ledger.  The separate
64 KiB block and 4 MiB cumulative decoded gates make that format change explicit.
The original sixteen-event, three-batch, RSS, time, and native evidence checks
remain prerequisites in any future integration.  No production integration is
implemented here.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import json
import math
import zlib

SCHEMA = 'SPOT_BOUNDARY_SAMPLE_CODEC_CANDIDATE_V1'
TRANSACTION_SCHEMA = 'SPOT_BOUNDARY_CODEC_REPLACEMENT_CANDIDATE_V1'
MAX_ENCODED_BYTES = 262144
MAX_BLOCK_BYTES = 65536
MAX_DECODED_BYTES = 4 * 1024 * 1024
MAX_STREAM_RECORDS = 512
MAX_BOUNDARY_EVENTS = 16
MAX_DEPTH = 64
STREAMS = ('exit_boundary_evidence', 'repair_records', 'topology_evidence',
           'topology_repair_records', 'pending_rechecks')
ITEM_KEYS = dict(zip(STREAMS, ('event', 'repair', 'event', 'repair', 'recheck')))
LEDGER_KEYS = {'schema', 'samples', 'stream_counts', 'blocks'}
BLOCK_KEYS = {'sample_index', 'raw_size', 'raw_sha256', 'zlib_base64'}


class Refusal(RuntimeError):
    pass


def need(condition, message):
    if not condition:
        raise Refusal(message)


def _integer(value, minimum=0):
    return type(value) is int and value >= minimum


def _tree(value, depth=0):
    need(depth <= MAX_DEPTH, 'bounded JSON nesting')
    if type(value) is dict:
        need(all(type(key) is str for key in value), 'JSON keys must be strings')
        for child in value.values():
            _tree(child, depth + 1)
    elif type(value) is list:
        for child in value:
            _tree(child, depth + 1)
    else:
        need(value is None or type(value) in (str, int, bool) or
             (type(value) is float and math.isfinite(value)), 'finite exact JSON data types')


def canonical(value, maximum=None):
    """Canonical UTF-8 bytes; stop accumulating as soon as the byte gate fails."""
    _tree(value)
    chunks = []
    size = 0
    encoder = json.JSONEncoder(sort_keys=True, ensure_ascii=False, allow_nan=False,
                               separators=(',', ':'))
    try:
        for part in encoder.iterencode(value):
            raw = part.encode('utf-8')
            size += len(raw)
            need(maximum is None or size <= maximum, 'encoded ledger byte limit')
            chunks.append(raw)
    except (ValueError, UnicodeError, RecursionError) as error:
        raise Refusal('invalid canonical JSON') from error
    return b''.join(chunks)


def _hash(raw):
    return hashlib.sha256(raw).hexdigest()


def _sha(value):
    return type(value) is str and len(value) == 64 and all(c in '0123456789abcdef' for c in value)


def empty_ledger(samples=0):
    need(_integer(samples), 'nonnegative integer sample count')
    return dict(schema=SCHEMA, samples=samples, stream_counts={key: 0 for key in STREAMS}, blocks=[])


def _sample(value):
    need(type(value) is dict and set(value) == set(STREAMS), 'exact five sample streams')
    need(all(type(value[key]) is list and all(type(row) is dict for row in value[key])
             for key in STREAMS), 'sample streams contain complete record objects')
    need(len(value['exit_boundary_evidence']) + len(value['topology_evidence']) <=
         MAX_BOUNDARY_EVENTS, 'original shared sixteen-event sample boundary')
    need(all(len(value[key]) <= MAX_STREAM_RECORDS for key in STREAMS), 'sample stream record limit')
    raw = canonical(value, MAX_BLOCK_BYTES)
    need(len(raw) <= MAX_BLOCK_BYTES, 'decoded block byte limit')
    return raw


def _encode_block(index, sample):
    raw = _sample(sample)
    need(any(sample.values()), 'empty samples have no stored block')
    return dict(sample_index=index, raw_size=len(raw), raw_sha256=_hash(raw),
                zlib_base64=base64.b64encode(zlib.compress(raw, 6)).decode('ascii'))


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, 'duplicate JSON object key')
        result[key] = value
    return result


def _decode_block(block):
    need(type(block) is dict and set(block) == BLOCK_KEYS, 'exact block fields; no foreign references')
    need(_integer(block['sample_index'], 1), 'positive integer sample index')
    need(_integer(block['raw_size'], 1) and block['raw_size'] <= MAX_BLOCK_BYTES,
         'declared decoded block byte limit')
    need(_sha(block['raw_sha256']), 'lowercase SHA256 required')
    need(type(block['zlib_base64']) is str, 'base64 text required')
    try:
        compressed = base64.b64decode(block['zlib_base64'], validate=True)
        need(base64.b64encode(compressed).decode('ascii') == block['zlib_base64'], 'canonical base64 required')
        decoder = zlib.decompressobj()
        raw = decoder.decompress(compressed, MAX_BLOCK_BYTES + 1)
        need(len(raw) <= MAX_BLOCK_BYTES, 'actual decoded block byte limit')
        need(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,
             'one complete zlib stream; no truncation, tail, or concatenation')
    except (ValueError, UnicodeError, binascii.Error, zlib.error) as error:
        raise Refusal('invalid base64 or zlib block') from error
    need(len(raw) == block['raw_size'] and _hash(raw) == block['raw_sha256'], 'original bytes and SHA256 match')
    try:
        value = json.loads(raw.decode('utf-8'), object_pairs_hook=_pairs,
                           parse_constant=lambda value: need(False, 'nonfinite JSON constant'))
    except (ValueError, UnicodeError, RecursionError) as error:
        raise Refusal('invalid decoded JSON') from error
    need(_sample(value) == raw, 'decoded block must be the original canonical bytes')
    need(any(value.values()), 'empty stored block is not an event reference')
    return value


def _read(ledger, check):
    check()
    encoded = canonical(ledger, MAX_ENCODED_BYTES)
    need(type(ledger) is dict and set(ledger) == LEDGER_KEYS and ledger['schema'] == SCHEMA,
         'exact explicitly versioned candidate ledger')
    need(_integer(ledger['samples']), 'nonnegative integer sample count')
    counts = ledger['stream_counts']
    need(type(counts) is dict and set(counts) == set(STREAMS) and
         all(_integer(counts[key]) and counts[key] <= MAX_STREAM_RECORDS for key in STREAMS),
         'exact bounded counts for all five streams')
    need(type(ledger['blocks']) is list and len(ledger['blocks']) <= sum(counts.values()),
         'bounded event-bearing block references')
    totals = dict.fromkeys(STREAMS, 0)
    decoded_bytes = previous = 0
    decoded = []
    for block in ledger['blocks']:
        check()
        need(type(block) is dict and set(block) == BLOCK_KEYS, 'exact block fields; no foreign references')
        index, size = block['sample_index'], block['raw_size']
        need(_integer(index, 1) and previous < index <= ledger['samples'],
             'sample references are unique, ordered, and in scope')
        need(_integer(size, 1) and size <= MAX_BLOCK_BYTES, 'declared decoded block byte limit')
        decoded_bytes += size
        need(decoded_bytes <= MAX_DECODED_BYTES, 'cumulative decoded byte limit')
        value = _decode_block(block)
        for key in STREAMS:
            totals[key] += len(value[key])
            need(totals[key] <= MAX_STREAM_RECORDS, 'actual stream record limit')
        decoded.append((index, value))
        previous = index
    need(totals == counts, 'declared stream counts equal all decoded records')
    check()
    return decoded, dict(encoded_bytes=len(encoded), decoded_bytes=decoded_bytes,
        blocks=len(decoded), stream_counts=totals, samples=ledger['samples'],
        production_integrated=False, process_evidence_qualified=False,
        native_observation_started=False, scientific_acceptance='INDETERMINATE')


def validate_ledger(ledger, check=lambda: None):
    return _read(ledger, check)[1]


def decode_streams(ledger, check=lambda: None):
    decoded, _ = _read(ledger, check)
    streams = {key: [] for key in STREAMS}
    for index, sample in decoded:
        check()
        for key in STREAMS:
            streams[key].extend(dict(sample_index=index, **{ITEM_KEYS[key]: row}) for row in sample[key])
    return streams


def encode_streams(streams, samples, check=lambda: None):
    """Encode existing complete summary streams without changing their facts."""
    check()
    ledger = empty_ledger(samples)
    need(type(streams) is dict and set(streams) == set(STREAMS), 'exact five source streams')
    grouped = {}
    for key in STREAMS:
        need(type(streams[key]) is list and len(streams[key]) <= MAX_STREAM_RECORDS, 'source stream record limit')
        previous = 0
        for row in streams[key]:
            check()
            need(type(row) is dict and set(row) == {'sample_index', ITEM_KEYS[key]}, 'exact source stream reference')
            index = row['sample_index']
            need(_integer(index, 1) and previous <= index <= samples, 'ordered source references in sample scope')
            sample = grouped.setdefault(index, {name: [] for name in STREAMS})
            sample[key].append(row[ITEM_KEYS[key]])
            previous = index
        ledger['stream_counts'][key] = len(streams[key])
    ledger['blocks'] = [_encode_block(index, grouped[index]) for index in sorted(grouped)]
    validate_ledger(ledger, check)
    return ledger


def _state_wire(state, check):
    need(type(state) is dict and set(state) == {'global', 'job'}, 'one complete global/job state')
    for ledger in state.values():
        validate_ledger(ledger, check)
    return canonical(state, 2 * MAX_ENCODED_BYTES + 32)


def _append_ledger(ledger, sample, check):
    # Pure replacement: existing records, counters and dictionaries are never mutated.
    check()
    result = json.loads(canonical(ledger))
    result['samples'] += 1
    for key in STREAMS:
        result['stream_counts'][key] += len(sample[key])
    if any(sample.values()):
        result['blocks'].append(_encode_block(result['samples'], sample))
    validate_ledger(result, check)
    return result


def prepare_atomic_append(state, sample_streams, check=lambda: None):
    """Prepare both replacements, without changing either old ledger."""
    before = _state_wire(state, check)
    _sample(sample_streams)
    replacement = {key: _append_ledger(state[key], sample_streams, check) for key in ('global', 'job')}
    after = _state_wire(replacement, check)
    need(_state_wire(state, check) == before, 'prior whole state changed during preparation')
    return dict(schema=TRANSACTION_SCHEMA, prior_sha256=_hash(before),
                replacement_sha256=_hash(after), replacement=replacement)


def commit_prepared(state, transaction, check=lambda: None):
    """Return a new whole snapshot; this function performs NO in-place commit.

    Future integration must perform exactly one owner-state reference assignment.
    It must include the other sample counters/peaks in that same replacement.
    No claim of atomicity is made for the current frozen production supervisor.
    """
    need(type(transaction) is dict and set(transaction) ==
         {'schema', 'prior_sha256', 'replacement_sha256', 'replacement'} and
         transaction['schema'] == TRANSACTION_SCHEMA, 'exact replacement transaction')
    before = _state_wire(state, check)
    need(_sha(transaction['prior_sha256']) and _hash(before) == transaction['prior_sha256'], 'stale prior state')
    raw = _state_wire(transaction['replacement'], check)
    need(_sha(transaction['replacement_sha256']) and _hash(raw) == transaction['replacement_sha256'],
         'prepared replacement changed')
    result = json.loads(raw)
    appended = []
    for key in ('global', 'job'):
        old, new = state[key], result[key]
        need(new['samples'] == old['samples'] + 1 and
             len(new['blocks']) in (len(old['blocks']), len(old['blocks']) + 1) and
             canonical(new['blocks'][:len(old['blocks'])]) == canonical(old['blocks']),
             'replacement appends exactly one sample without rewriting history')
        sample = {name: [] for name in STREAMS}
        if len(new['blocks']) > len(old['blocks']):
            need(new['blocks'][-1]['sample_index'] == new['samples'], 'new block belongs to the appended sample')
            sample = _decode_block(new['blocks'][-1])
        need(all(new['stream_counts'][name] == old['stream_counts'][name] + len(sample[name])
                 for name in STREAMS), 'replacement count increments equal the appended facts')
        appended.append(canonical(sample))
    need(appended[0] == appended[1], 'global and job receive the identical complete sample')
    check()
    need(_state_wire(state, check) == before, 'prior whole state changed during validation')
    return result
