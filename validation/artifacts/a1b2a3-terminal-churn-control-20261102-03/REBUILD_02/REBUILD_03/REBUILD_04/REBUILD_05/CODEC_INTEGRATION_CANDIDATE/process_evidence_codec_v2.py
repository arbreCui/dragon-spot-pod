"""Offline production-integration candidate: one immutable ledger, exact ranges.

V2 is an explicit proposed profile, not an authorization to run a new build.
It does not replace the frozen V1 codec or any kernel/process admission check.
The hot path never decodes, re-compresses, or serializes prior event blocks.
"""
from __future__ import annotations
import base64
from dataclasses import dataclass, replace
import hashlib
import json
import math
import zlib

SCHEMA = 'SPOT_BOUNDARY_SAMPLE_CODEC_V2'
POLICY_ID = 'SPOT_BOUNDARY_POLICY_V2_4096_4M_32M'
STORAGE = 'SPOT_SINGLE_LEDGER_RANGES_V2'
SPAN_SCHEMA = 'SPOT_BOUNDARY_RANGE_V2'
MANIFEST_SCHEMA = 'SPOT_BOUNDARY_SEGMENTS_MANIFEST_V2'
SEGMENT_SCHEMA = 'SPOT_BOUNDARY_SEGMENT_V2'
MAX_RECORDS = 4096
MAX_ENCODED = 4 * 1024**2
MAX_DECODED = 32 * 1024**2
MAX_BLOCK = 65536
MAX_REPORT = 8 * 1024**2
MAX_MANIFEST = 128 * 1024
MAX_SEGMENTS = 32
MAX_SEGMENT = MAX_ENCODED + 16384
STREAMS = ('exit_boundary_evidence', 'repair_records', 'topology_evidence',
           'topology_repair_records', 'pending_rechecks')
CHAIN_SEED = hashlib.sha256(b'SPOT_BOUNDARY_RANGE_V2\0').hexdigest()
PROPOSED_POLICY = dict(id=POLICY_ID, per_stream_records=MAX_RECORDS,
    encoded_ledger_bytes=MAX_ENCODED, cumulative_decoded_bytes=MAX_DECODED,
    decoded_block_bytes=MAX_BLOCK, report_bytes=MAX_REPORT,
    existing_native_event_limit=16, existing_uncertain_batches=3,
    production_admitted=False)
_TOKEN = object()


class Refusal(RuntimeError):
    pass


def need(ok, message):
    if not ok:
        raise Refusal(message)


def canonical(value, maximum=None):
    def tree(item, depth=0):
        need(depth <= 64, 'bounded exact JSON nesting')
        if type(item) is dict:
            need(all(type(key) is str for key in item), 'JSON keys are exact strings')
            for child in item.values():
                tree(child, depth+1)
        elif type(item) is list:
            for child in item:
                tree(child, depth+1)
        else:
            need(item is None or type(item) in (str,int,bool) or
                 (type(item) is float and math.isfinite(item)), 'finite exact JSON types')
    tree(value)
    out = []
    size = 0
    encoder = json.JSONEncoder(sort_keys=True, ensure_ascii=False, allow_nan=False,
                               separators=(',', ':'))
    try:
        for part in encoder.iterencode(value):
            raw = part.encode('utf-8')
            size += len(raw)
            need(maximum is None or size <= maximum, 'serialized byte limit')
            out.append(raw)
    except (ValueError, TypeError, UnicodeError, RecursionError) as error:
        raise Refusal('finite canonical JSON required') from error
    return b''.join(out)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def integer(value, minimum=0):
    return type(value) is int and value >= minimum


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def _counts(values):
    need(type(values) is tuple and len(values) == len(STREAMS) and
         all(integer(v) and v <= MAX_RECORDS for v in values), 'exact V2 per-stream counts')
    return dict(zip(STREAMS, values))


@dataclass(frozen=True, slots=True, init=False)
class _Payload:
    counts: tuple
    raw_size: int
    raw_sha256: str
    zlib_base64: str
    token: object


@dataclass(frozen=True, slots=True, init=False)
class _Ledger:
    samples: int
    counts: tuple
    blocks: tuple
    block_bytes: int
    decoded_bytes: int
    encoded_bytes: int
    token: object


@dataclass(frozen=True, slots=True, init=False)
class _Span:
    first_sample: int
    samples: int
    block_count: int
    counts: tuple
    decoded_bytes: int
    chain_sha256: str
    token: object


@dataclass(frozen=True, slots=True, init=False)
class _Summary:
    metadata: bytes
    peak_snapshot: bytes | None
    span: _Span
    token: object


@dataclass(frozen=True, slots=True, init=False)
class OwnerState:
    ledger: _Ledger
    global_summary: _Summary
    initial_summary: _Summary | None
    active_key: str | None
    active_summary: _Summary | None
    closed: tuple
    generation: int
    token: object


def _new(cls, **fields):
    value = object.__new__(cls)
    for key, item in dict(fields, token=_TOKEN).items():
        object.__setattr__(value, key, item)
    return value


def _trusted(value, cls):
    need(type(value) is cls and value.token is _TOKEN, 'internal immutable validated state required')


def header(ledger):
    _trusted(ledger, _Ledger)
    return dict(schema=SCHEMA, policy_id=POLICY_ID, samples=ledger.samples,
                stream_counts=_counts(ledger.counts))


def _ledger(samples, counts, blocks, block_bytes, decoded_bytes):
    need(integer(samples), 'exact sample count')
    counts_dict = _counts(counts)
    need(type(blocks) is tuple and all(type(b) is bytes for b in blocks), 'immutable encoded blocks')
    need(integer(block_bytes) and integer(decoded_bytes) and decoded_bytes <= MAX_DECODED,
         'V2 cumulative decoded memory bound')
    empty = dict(schema=SCHEMA, policy_id=POLICY_ID, samples=samples,
                 stream_counts=counts_dict, blocks=[])
    size = len(canonical(empty)) + block_bytes + max(0, len(blocks) - 1)
    need(size <= MAX_ENCODED, 'V2 complete encoded ledger bound')
    return _new(_Ledger, samples=samples, counts=counts, blocks=blocks,
                block_bytes=block_bytes, decoded_bytes=decoded_bytes, encoded_bytes=size)


def encode_sample(sample):
    need(type(sample) is dict and set(sample) == set(STREAMS) and
         all(type(sample[k]) is list and all(type(row) is dict for row in sample[k]) for k in STREAMS),
         'exact complete five streams')
    counts = tuple(len(sample[k]) for k in STREAMS)
    _counts(counts)
    # Repair and pending references are not additional native boundary events.
    need(counts[0] + counts[2] <= 16, 'original native boundary-event count')
    if not any(counts):
        return None
    raw = canonical(sample, MAX_BLOCK)
    # Reject non-JSON types that json would silently coerce or change.
    need(canonical(json.loads(raw)) == raw and all(type(k) is str for k in sample), 'canonical sample round trip')
    return _new(_Payload, counts=counts, raw_size=len(raw), raw_sha256=sha(raw),
                zlib_base64=base64.b64encode(zlib.compress(raw, 6)).decode('ascii'))


def append_ledger(ledger, payload):
    _trusted(ledger, _Ledger)
    index = ledger.samples + 1
    if payload is None:
        return _ledger(index, ledger.counts, ledger.blocks, ledger.block_bytes, ledger.decoded_bytes)
    _trusted(payload, _Payload)
    block = dict(sample_index=index, raw_size=payload.raw_size,
                 raw_sha256=payload.raw_sha256, zlib_base64=payload.zlib_base64)
    wire = canonical(block)
    return _ledger(index, tuple(a+b for a, b in zip(ledger.counts, payload.counts)),
                   ledger.blocks + (wire,), ledger.block_bytes + len(wire),
                   ledger.decoded_bytes + payload.raw_size)


def export_ledger(ledger):
    """Cold publication/testing operation. No decoding of raw observation data."""
    _trusted(ledger, _Ledger)
    value = dict(header(ledger), blocks=[json.loads(raw) for raw in ledger.blocks])
    need(len(canonical(value, MAX_ENCODED)) == ledger.encoded_bytes,
         'cached encoded bytes equal complete canonical ledger')
    return value


def empty_span(first_sample):
    need(integer(first_sample, 1), 'positive global start index')
    return _new(_Span, first_sample=first_sample, samples=0, block_count=0,
                counts=(0,)*len(STREAMS), decoded_bytes=0, chain_sha256=CHAIN_SEED)


def append_span(span, index, payload):
    _trusted(span, _Span)
    need(index == span.first_sample + span.samples, 'contiguous exact range')
    if payload is None:
        return _new(_Span, first_sample=span.first_sample, samples=span.samples+1,
            block_count=span.block_count, counts=span.counts, decoded_bytes=span.decoded_bytes,
            chain_sha256=span.chain_sha256)
    _trusted(payload, _Payload)
    frame = canonical(dict(sample_index=index, raw_size=payload.raw_size, raw_sha256=payload.raw_sha256))
    counts = tuple(a+b for a, b in zip(span.counts, payload.counts))
    _counts(counts)
    return _new(_Span, first_sample=span.first_sample, samples=span.samples+1,
        block_count=span.block_count+1, counts=counts, decoded_bytes=span.decoded_bytes+payload.raw_size,
        chain_sha256=sha(bytes.fromhex(span.chain_sha256)+frame))


def span_wire(span):
    _trusted(span, _Span)
    return dict(schema=SPAN_SCHEMA, first_sample=span.first_sample, samples=span.samples,
                block_count=span.block_count, stream_counts=_counts(span.counts),
                decoded_bytes=span.decoded_bytes, chain_sha256=span.chain_sha256)


def _summary(metadata, span, peak=None):
    # No nested mutable alias escapes an OwnerState.
    need(type(metadata) is dict and metadata.get('peak_snapshot') is None,
         'peak snapshot stored separately as immutable canonical bytes')
    return _new(_Summary, metadata=canonical(metadata, MAX_BLOCK), peak_snapshot=peak, span=span)


def new_state(started, metadata_factory):
    global_summary = _summary(metadata_factory(started), empty_span(1))
    return _new(OwnerState, ledger=_ledger(0, (0,)*len(STREAMS), (), 0, 0),
        global_summary=global_summary, initial_summary=None, active_key=None, active_summary=None,
        closed=(), generation=0)


def start_job(state, key, started, metadata_factory):
    _trusted(state, OwnerState)
    need(state.active_key is None and state.initial_summary is not None, 'initial scope sealed before serial job')
    need(type(key) is str and key and key not in {key for key, _ in state.closed}, 'unique job scope')
    summary = _summary(metadata_factory(started), empty_span(state.ledger.samples+1))
    return _new(OwnerState, **{name:getattr(state,name) for name in
        ('ledger','global_summary','initial_summary','closed')}, active_key=key, active_summary=summary,
        generation=state.generation+1)


def _observe(summary, value, started, finished, index, payload, snapshot):
    _trusted(summary, _Summary)
    data = json.loads(summary.metadata)
    need(finite(started) and finite(finished) and started <= finished, 'finite sample interval')
    previous = data['last_finished_monotonic']
    if previous is None:
        need(started >= data['interval_started_monotonic'], 'sample follows original scope start')
        data['first_started_monotonic'] = started
        data['first_sample_delay_seconds'] = started - data['interval_started_monotonic']
    else:
        need(started >= previous, 'monotone sample interval')
        data['maximum_finish_to_next_start_seconds'] = max(data['maximum_finish_to_next_start_seconds'], started-previous)
    data['samples'] += 1
    data['last_finished_monotonic'] = finished
    data['total_observer_seconds'] += finished-started
    data['maximum_observer_seconds'] = max(data['maximum_observer_seconds'], finished-started)
    for key in data['backend_counters']:
        data['backend_counters'][key] += value['metrics'][key]
    data['retries'] += value['retries']
    data['maximum_current_pids'] = max(data['maximum_current_pids'], len(value['rows']))
    data['maximum_charged_pids'] = max(data['maximum_charged_pids'], len(value['charged_rss_rows']))
    peak = summary.peak_snapshot
    if peak is None or value['rss_bytes'] > data['peak_rss_bytes']:
        need(type(snapshot) is bytes, 'new peak retains complete immutable snapshot')
        peak = snapshot
        data.update(peak_rss_bytes=value['rss_bytes'], peak_started_monotonic=started,
                    peak_finished_monotonic=finished, peak_sample_index=index)
    return _summary(data, append_span(summary.span, index, payload), peak)


def prepare_observation(state, value, started, finished, *, validate, snapshot, check=lambda: None):
    """Return ONE replacement. Caller performs exactly one owner-reference store."""
    _trusted(state, OwnerState)
    check()
    validate(value)  # Unchanged native proof semantics, once for this actual sample.
    need(state.active_key is not None or
         (state.initial_summary is None and state.ledger.samples == 0), 'no unassigned noninitial samples')
    payload = encode_sample({key:value[key] for key in STREAMS})
    next_ledger = append_ledger(state.ledger, payload)
    scopes = (state.global_summary, state.active_summary)
    has_peak = any(s is not None and
                   (s.peak_snapshot is None or value['rss_bytes'] > json.loads(s.metadata)['peak_rss_bytes'])
                   for s in scopes)
    raw_peak = canonical(snapshot(value), MAX_BLOCK) if has_peak else None
    global_summary = _observe(state.global_summary, value, started, finished,
                              next_ledger.samples, payload, raw_peak)
    active = None if state.active_summary is None else _observe(state.active_summary, value,
        started, finished, next_ledger.samples, payload, raw_peak)
    check()
    return _new(OwnerState, ledger=next_ledger, global_summary=global_summary,
        initial_summary=state.initial_summary, active_key=state.active_key, active_summary=active,
        closed=state.closed, generation=state.generation+1)


def _close(summary, finished):
    data = json.loads(summary.metadata)
    need(finite(finished) and finished >= data['interval_started_monotonic'], 'finite scope close')
    data['interval_finished_monotonic'] = finished
    last = data['last_finished_monotonic']
    if last is not None:
        need(finished >= last, 'close follows final sample')
        data['last_sample_to_close_seconds'] = finished-last
    return _summary(data, summary.span, summary.peak_snapshot)


def seal_initial(state, finished):
    _trusted(state, OwnerState)
    need(state.active_key is None and state.initial_summary is None and state.ledger.samples == 1,
         'exactly one preworker sample')
    return _new(OwnerState, ledger=state.ledger, global_summary=state.global_summary,
        initial_summary=_close(state.global_summary, finished), active_key=None, active_summary=None,
        closed=state.closed, generation=state.generation+1)


def finish_job(state, key, finished):
    _trusted(state, OwnerState)
    need(state.active_key == key and state.active_summary is not None, 'close exact active job')
    return _new(OwnerState, ledger=state.ledger, global_summary=state.global_summary,
        initial_summary=state.initial_summary, active_key=None, active_summary=None,
        closed=state.closed+((key,_close(state.active_summary,finished)),), generation=state.generation+1)


def finish_owner(state, finished):
    _trusted(state, OwnerState)
    return _new(OwnerState, ledger=state.ledger, global_summary=_close(state.global_summary,finished),
        initial_summary=state.initial_summary, active_key=state.active_key, active_summary=state.active_summary,
        closed=state.closed, generation=state.generation+1)


def summary_wire(summary):
    _trusted(summary, _Summary)
    data = json.loads(summary.metadata)
    data['peak_snapshot'] = None if summary.peak_snapshot is None else json.loads(summary.peak_snapshot)
    return dict(data, boundary_span=span_wire(summary.span))


def observation(state, key):
    _trusted(state, OwnerState)
    if key == 'global':
        return summary_wire(state.global_summary)
    if key == 'initial':
        return None if state.initial_summary is None else summary_wire(state.initial_summary)
    if key == state.active_key:
        return summary_wire(state.active_summary)
    for stored_key, summary in state.closed:
        if key == stored_key:
            return summary_wire(summary)
    raise Refusal('unknown observation scope')


def rejected_sample(state, value, started, finished):
    """Keep the triggering observation separately; never partially commit it."""
    raw = canonical(value, MAX_BLOCK)
    return dict(schema='SPOT_UNCOMMITTED_OBSERVATION_V2', policy_id=POLICY_ID,
        prior_generation=state.generation, sample_index=state.ledger.samples+1,
        active_scope=state.active_key, started=started, finished=finished,
        raw_size=len(raw), raw_sha256=sha(raw),
        zlib_base64=base64.b64encode(zlib.compress(raw,6)).decode('ascii'),
        rss_bytes=value.get('rss_bytes'), committed=False, qualification=False)


def incomplete_rejection(state,value,original_error,serialization_error):
    """Bounded failure accounting when the original observation cannot serialize.

    This explicitly does NOT assert that complete facts were preserved. The
    first refusal remains the thrown exception, and no successful evidence or
    resource admission can be derived from this fallback.
    """
    counts={key:len(value[key]) if type(value.get(key)) is list else None for key in STREAMS}
    rss=value.get('rss_bytes')
    return dict(schema='SPOT_UNCOMMITTED_OBSERVATION_INCOMPLETE_V2',policy_id=POLICY_ID,
        prior_generation=state.generation,sample_index=state.ledger.samples+1,
        active_scope=state.active_key,stream_counts=counts,
        rss_bytes=rss if integer(rss) else None,complete=False,committed=False,
        qualification=False,raw_value_sha256=None,
        digest_unavailable_reason='original observation was not completely bounded/canonical',
        original_error=dict(type=type(original_error).__name__,message=str(original_error)[:512]),
        serialization_error=dict(type=type(serialization_error).__name__,message=str(serialization_error)[:512]))


def owner_binding(owner_pid, owner_started, launch_sha256):
    need(integer(owner_pid,1) and finite(owner_started) and type(launch_sha256) is str and
         len(launch_sha256)==64 and all(c in '0123456789abcdef' for c in launch_sha256),
         'original owner and frozen launch identity')
    return dict(owner_pid=owner_pid, owner_started=owner_started, launch_sha256=launch_sha256)


def empty_manifest(binding):
    return dict(schema=MANIFEST_SCHEMA, policy_id=POLICY_ID, owner_binding=dict(binding),
        ledger_header=dict(schema=SCHEMA,policy_id=POLICY_ID,samples=0,
                           stream_counts=dict.fromkeys(STREAMS,0)), segments=[])


def prepare_segment(ledger, previous, binding):
    """Pure publication plan. Publisher must charge bytes and pin exclusive files."""
    _trusted(ledger,_Ledger)
    need(type(previous) is dict and set(previous)==
         {'schema','policy_id','owner_binding','ledger_header','segments'} and
         previous['schema']==MANIFEST_SCHEMA and previous['policy_id']==POLICY_ID and
         previous['owner_binding']==binding,'exact same-owner manifest prefix')
    need(type(previous['segments']) is list and len(previous['segments'])<MAX_SEGMENTS,
         'bounded immutable segment sequence')
    prior_samples=previous['ledger_header']['samples']
    need(integer(prior_samples) and prior_samples<=ledger.samples,'manifest cannot exceed live immutable ledger')
    prior_count=sum(row['block_count'] for row in previous['segments'])
    need(prior_count<=len(ledger.blocks),'manifest block prefix remains present')
    blocks=[json.loads(raw) for raw in ledger.blocks[prior_count:]]
    need(all(prior_samples < row['sample_index'] <= ledger.samples for row in blocks),
         'new segment contains only unpersisted sample facts')
    sequence=len(previous['segments'])+1
    segment=dict(schema=SEGMENT_SCHEMA,policy_id=POLICY_ID,owner_binding=dict(binding),
        sequence=sequence,first_sample=prior_samples+1,last_sample=ledger.samples,blocks=blocks)
    raw=canonical(segment,MAX_SEGMENT)
    descriptor=dict(sequence=sequence,first_sample=prior_samples+1,last_sample=ledger.samples,
        block_count=len(blocks),encoded_block_bytes=sum(len(canonical(row)) for row in blocks),
        decoded_bytes=sum(row['raw_size'] for row in blocks))
    return segment,descriptor,raw


def append_manifest(ledger,previous,binding,descriptor,pin):
    segment,wanted,_=prepare_segment(ledger,previous,binding)
    need(canonical(descriptor)==canonical(wanted),'published segment description exact')
    need(type(pin) is dict and {'path','size_bytes','sha256','identity'}<=set(pin),'complete immutable segment pin')
    value=dict(schema=MANIFEST_SCHEMA,policy_id=POLICY_ID,owner_binding=dict(binding),
               ledger_header=header(ledger),segments=previous['segments']+[dict(descriptor,pin=pin)])
    canonical(value,MAX_MANIFEST)
    return value
