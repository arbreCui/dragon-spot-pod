"""Draft V2 single-ledger reader. Pure I/O-free; not production admission.

The caller authenticates raw file pins, source/Host identity, actual child exits,
and any manifest loader. Required callbacks are the source-bound, independent
native boundary and peak validators. This reader does not replace either one.
Decoded blocks are visited once; it never constructs all five decoded streams.
"""
import base64
import binascii
import hashlib
import json
import math
import zlib

SCHEMA = 'SPOT_BOUNDARY_SAMPLE_CODEC_V2'
POLICY_ID = 'SPOT_BOUNDARY_POLICY_V2_4096_4M_32M'
SPAN_SCHEMA = 'SPOT_BOUNDARY_RANGE_V2'
STORAGE = 'SPOT_SINGLE_LEDGER_RANGES_V2'
PENDING_PROTOCOL = 'SPOT_PROCESS_PENDING_SETTLEMENT_V1'
STREAMS = ('exit_boundary_evidence', 'repair_records', 'topology_evidence',
           'topology_repair_records', 'pending_rechecks')
MAX_RECORDS = 4096
MAX_LEDGER_BYTES = 4 * 2**20
MAX_DECODED_BYTES = 32 * 2**20
MAX_REPORT_BYTES = 8 * 2**20
MAX_BLOCK_BYTES = 65536
MAX_RSS = 512 * 2**20
LEDGER_KEYS = {'schema', 'policy_id', 'samples', 'stream_counts', 'blocks'}
BLOCK_KEYS = {'sample_index', 'raw_size', 'raw_sha256', 'zlib_base64'}
SPAN_KEYS = {'schema', 'first_sample', 'samples', 'block_count', 'stream_counts',
             'decoded_bytes', 'chain_sha256'}
FLOAT_COUNTERS = {'exit_boundary_yield_seconds', 'pending_requested_yield_seconds',
                  'pending_observed_yield_seconds'}
COUNTERS = {'list_calls', 'task_calls', 'kill0_checks', 'batches', 'instability_retries',
            'gone_retries', 'confirmed_exit_repairs', 'proven_addition_repairs',
            'proven_frontier_repairs', 'exit_boundary_events', 'exit_boundary_pending_rescans',
            'exit_boundary_yield_seconds', 'pending_yield_requests', 'pending_second_checks',
            'pending_settled_exits', 'pending_requested_yield_seconds', 'pending_observed_yield_seconds'}
DERIVED = COUNTERS - {'list_calls', 'task_calls', 'batches', 'gone_retries'}
SUMMARY_KEYS = {'pending_protocol', 'samples', 'first_started_monotonic',
    'last_finished_monotonic', 'maximum_finish_to_next_start_seconds',
    'total_observer_seconds', 'maximum_observer_seconds', 'backend_counters',
    'retries', 'maximum_current_pids', 'maximum_charged_pids', 'peak_rss_bytes',
    'peak_started_monotonic', 'peak_finished_monotonic', 'peak_snapshot',
    'interval_started_monotonic', 'interval_finished_monotonic',
    'first_sample_delay_seconds', 'last_sample_to_close_seconds', 'all_samples_retained',
    'boundary_span', 'peak_sample_index'}
CHAIN_SEED = hashlib.sha256(b'SPOT_BOUNDARY_RANGE_V2\0').hexdigest()
MANIFEST_SCHEMA = 'SPOT_BOUNDARY_SEGMENTS_MANIFEST_V2'
SEGMENT_SCHEMA = 'SPOT_BOUNDARY_SEGMENT_V2'
MAX_SEGMENTS = 32
MAX_MANIFEST_BYTES = 128 * 1024
MAX_SEGMENT_BYTES = MAX_LEDGER_BYTES + 16384


class Refusal(RuntimeError):
    pass


def need(condition, message):
    if not condition:
        raise Refusal(message)


def integer(value, minimum=0):
    return type(value) is int and value >= minimum


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def sha(value):
    return type(value) is str and len(value) == 64 and all(c in '0123456789abcdef' for c in value)


def exact(a, b):
    return canonical(a) == canonical(b)


def close(a, b, tolerance=1e-12):
    return finite(a) and finite(b) and abs(a-b) <= tolerance


def tree(value, depth=0):
    need(depth <= 64, 'bounded JSON depth')
    if type(value) is dict:
        need(all(type(k) is str for k in value), 'string JSON keys')
        for child in value.values():
            tree(child, depth+1)
    elif type(value) is list:
        for child in value:
            tree(child, depth+1)
    else:
        need(value is None or type(value) in (str, int, bool) or
             (type(value) is float and math.isfinite(value)), 'finite exact JSON values')


def canonical(value, limit=None):
    tree(value)
    result = []
    size = 0
    try:
        encoder = json.JSONEncoder(sort_keys=True, ensure_ascii=False, allow_nan=False,
                                   separators=(',', ':'))
        for part in encoder.iterencode(value):
            data = part.encode('utf-8')
            size += len(data)
            need(limit is None or size <= limit, 'canonical encoded byte bound')
            result.append(data)
    except (ValueError, UnicodeError, RecursionError) as error:
        raise Refusal('invalid canonical JSON') from error
    return b''.join(result)


def encoded_stats(value, limit, check):
    """Hash/size without retaining a second whole encoded report."""
    tree(value)
    digest = hashlib.sha256()
    total = 0
    try:
        for part in json.JSONEncoder(sort_keys=True, ensure_ascii=False, allow_nan=False,
                                     separators=(',', ':')).iterencode(value):
            data = part.encode('utf-8')
            total += len(data)
            need(total <= limit, 'encoded report/ledger byte bound')
            digest.update(data)
            if total // 65536 != (total-len(data)) // 65536:
                check()
    except (ValueError, UnicodeError, RecursionError) as error:
        raise Refusal('invalid encoded JSON') from error
    check()
    return dict(size_bytes=total, sha256=digest.hexdigest())


def pairs(values):
    result = {}
    for key, value in values:
        need(key not in result, 'duplicate JSON key')
        result[key] = value
    return result


def decode_json_bytes(data, *, maximum=MAX_REPORT_BYTES):
    """Optional outer loader, after the caller verifies the original file pin."""
    need(type(data) is bytes and len(data) <= maximum <= MAX_REPORT_BYTES,
         'bounded original outer JSON bytes')
    try:
        value = json.loads(data.decode('utf-8'), object_pairs_hook=pairs,
                           parse_constant=lambda _: need(False, 'nonfinite JSON'))
    except (ValueError, UnicodeError, RecursionError) as error:
        raise Refusal('invalid original JSON') from error
    tree(value)
    return value


def decode_block(block):
    need(type(block) is dict and set(block) == BLOCK_KEYS and
         integer(block['sample_index'], 1) and integer(block['raw_size'], 1) and
         block['raw_size'] <= MAX_BLOCK_BYTES and sha(block['raw_sha256']), 'exact bounded block')
    text = block['zlib_base64']
    need(type(text) is str and len(text) <= MAX_LEDGER_BYTES, 'bounded encoded block text')
    try:
        compressed = base64.b64decode(text, validate=True)
        need(base64.b64encode(compressed).decode('ascii') == text, 'canonical base64')
        decoder = zlib.decompressobj()
        data = decoder.decompress(compressed, MAX_BLOCK_BYTES+1)
        need(len(data) <= MAX_BLOCK_BYTES and decoder.eof and
             not decoder.unused_data and not decoder.unconsumed_tail,
             'one complete bounded zlib stream')
    except (ValueError, UnicodeError, binascii.Error, zlib.error) as error:
        raise Refusal('invalid compressed block') from error
    need(len(data) == block['raw_size'] and hashlib.sha256(data).hexdigest() == block['raw_sha256'],
         'decoded original canonical bytes/hash')
    value = decode_json_bytes(data, maximum=MAX_BLOCK_BYTES)
    need(type(value) is dict and set(value) == set(STREAMS) and
         all(type(value[k]) is list and all(type(r) is dict for r in value[k]) for k in STREAMS),
         'exact five native evidence streams')
    need(any(value.values()) and len(value['exit_boundary_evidence']) + len(value['topology_evidence']) <= 16,
         'nonempty block within original shared sixteen-boundary gate')
    need(canonical(value, MAX_BLOCK_BYTES) == data, 'canonical bytes remain exact after decoding')
    return value


class LedgerWire:
    """Independent exact canonical ledger digest without a reconstructed list."""
    def __init__(self, header):
        self.header = header
        self.digest = hashlib.sha256()
        self.bytes = 0
        self.blocks = 0
        self.add(b'{"blocks":[')

    def add(self, data):
        self.bytes += len(data)
        need(self.bytes <= MAX_LEDGER_BYTES, 'complete canonical global ledger byte bound')
        self.digest.update(data)

    def block(self, block):
        value = canonical(block, MAX_LEDGER_BYTES)
        if self.blocks:
            self.add(b',')
        self.add(value)
        self.blocks += 1

    def finish(self):
        self.add(b'],' + canonical(self.header)[1:])
        return dict(size_bytes=self.bytes,sha256=self.digest.hexdigest())


def checked_load(pin, load, maximum, check):
    need(type(pin) is dict and set(pin) == {'path','size_bytes','sha256','identity'} and
         type(pin['path']) is str and pin['path'].startswith('/') and
         integer(pin['size_bytes'],1) and pin['size_bytes'] <= maximum and sha(pin['sha256']) and
         type(pin['identity']) is list and len(pin['identity']) == 7 and
         all(type(v) is int for v in pin['identity']), 'full bounded original persistent pin')
    check()
    data = load(pin)
    need(type(data) is bytes and len(data) == pin['size_bytes'] and
         hashlib.sha256(data).hexdigest() == pin['sha256'], 'loader returns exact original stored bytes')
    result = decode_json_bytes(data,maximum=maximum)
    need(canonical(result,maximum) == data, 'persistent manifest/segment bytes are canonical')
    check()
    return result


def manifest_blocks(report, manifest, load, expected_owner_binding, check, storage_result):
    """Returns header and a one-segment-at-a-time iterator; no I/O authority."""
    need(callable(load) and type(expected_owner_binding) is dict and
         set(expected_owner_binding) == {'owner_pid','owner_started','launch_sha256'} and
         sha(expected_owner_binding['launch_sha256']) and
         exact(expected_owner_binding['owner_pid'],report['owner_pid']) and
         exact(expected_owner_binding['owner_started'],report['owner_started']),
         'caller authenticates exact owner and consumed launch identity')
    manifest_pin = report.get('observation_manifest_pin')
    actual = checked_load(manifest_pin,load,MAX_MANIFEST_BYTES,check)
    if manifest is not None:
        need(exact(actual,manifest), 'supplied manifest equals pinned original')
    manifest = actual
    need(type(manifest) is dict and set(manifest) ==
         {'schema','policy_id','owner_binding','ledger_header','segments'} and
         manifest['schema'] == MANIFEST_SCHEMA and manifest['policy_id'] == POLICY_ID and
         exact(manifest['owner_binding'],expected_owner_binding), 'exact versioned manifest/owner')
    header = manifest['ledger_header']
    need(type(header) is dict and set(header) == LEDGER_KEYS-{'blocks'} and
         header['schema'] == SCHEMA and header['policy_id'] == POLICY_ID and
         integer(header['samples'],1), 'exact manifest ledger header')
    segments = manifest['segments']
    need(type(segments) is list and 1 <= len(segments) <= MAX_SEGMENTS, 'bounded complete segment list')
    first = 1
    seen = set()
    for i,entry in enumerate(segments,1):
        need(type(entry) is dict and set(entry) == {'pin','sequence','first_sample','last_sample',
             'block_count','encoded_block_bytes','decoded_bytes'}, 'exact manifest segment entry')
        need(type(entry['sequence']) is int and entry['sequence'] == i and
             integer(entry['first_sample'],1) and entry['first_sample'] == first and
             integer(entry['last_sample'],first) and entry['last_sample'] <= header['samples'] and
             integer(entry['block_count']) and entry['block_count'] <= entry['last_sample']-first+1 and
             integer(entry['encoded_block_bytes']) and entry['encoded_block_bytes'] <= MAX_LEDGER_BYTES and
             integer(entry['decoded_bytes']) and entry['decoded_bytes'] <= MAX_DECODED_BYTES,
             'serial exact manifest sample ranges')
        path = entry['pin'].get('path') if type(entry['pin']) is dict else None
        need(type(path) is str and path not in seen, 'one immutable artifact per segment')
        seen.add(path)
        first = entry['last_sample']+1
    need(first == header['samples']+1, 'all samples covered by exactly one segment, including empty intervals')
    storage_result.update(manifest_pin=manifest_pin,segments=len(segments),segment_original_bytes=0,
                          manifest_original_bytes=manifest_pin['size_bytes'])

    def iterate():
        for entry in segments:
            value = checked_load(entry['pin'],load,MAX_SEGMENT_BYTES,check)
            need(type(value) is dict and set(value) == {'schema','policy_id','owner_binding','sequence',
                 'first_sample','last_sample','blocks'} and value['schema'] == SEGMENT_SCHEMA and
                 value['policy_id'] == POLICY_ID and exact(value['owner_binding'],expected_owner_binding) and
                 all(exact(value[k],entry[k]) for k in ('sequence','first_sample','last_sample')) and
                 type(value['blocks']) is list, 'exact pinned segment scope/owner')
            sizes = decoded = count = 0
            previous = entry['first_sample']-1
            for block in value['blocks']:
                check()
                need(type(block) is dict and set(block) == BLOCK_KEYS and
                     integer(block['sample_index'],1) and previous < block['sample_index'] <= entry['last_sample'] and
                     integer(block['raw_size'],1) and block['raw_size'] <= MAX_BLOCK_BYTES,
                     'block belongs to exact segment range')
                sizes += len(canonical(block,MAX_LEDGER_BYTES))
                decoded += block['raw_size']
                count += 1
                need(sizes <= entry['encoded_block_bytes'] and decoded <= entry['decoded_bytes'] and
                     count <= entry['block_count'], 'segment declaration cannot undercharge content')
                previous = block['sample_index']
                yield block
            need((count,sizes,decoded) == (entry['block_count'],entry['encoded_block_bytes'],entry['decoded_bytes']),
                 'segment declarations exactly equal original blocks')
            storage_result['segment_original_bytes'] += entry['pin']['size_bytes']
            check()
    return header,iterate()


def new_totals():
    return dict(block_count=0, stream_counts=dict.fromkeys(STREAMS, 0), decoded_bytes=0,
                chain_sha256=CHAIN_SEED, counters=dict.fromkeys(DERIVED, 0))


def native_counts(sample):
    exits = sample['exit_boundary_evidence']
    topology = sample['topology_evidence']
    pending = sample['pending_rechecks']
    need(all(type(e.get('kill0')) is list for e in exits), 'retained actual kill probes')
    for row in pending:
        need(row.get('sleep_started_monotonic') is not None and
             finite(row.get('sleep_started_monotonic')) and finite(row.get('sleep_finished_monotonic')) and
             row['sleep_started_monotonic'] <= row['sleep_finished_monotonic'], 'successful pending wait interval')
    requests = sum(r['sleep_started_monotonic'] is not None for r in pending)
    settled = sum(r.get('outcome') == 'CONFIRMED_GONE' for r in pending)
    unconverted_yields = sum(e.get('decision') == 'PENDING_RESCAN' and e.get('batch', 3) < 3 for e in exits)
    return dict(kill0_checks=sum(len(e['kill0']) for e in exits),
        instability_retries=sum(e.get('decision') == 'UNCERTAIN' for e in topology),
        confirmed_exit_repairs=sum(e.get('decision') == 'CONFIRMED_GONE' for e in exits),
        proven_addition_repairs=sum(e.get('decision') == 'PROVEN_ADDITION' for e in topology),
        proven_frontier_repairs=sum(e.get('decision') == 'PROVEN_FRONTIER' for e in topology),
        exit_boundary_events=len(exits),
        exit_boundary_pending_rescans=sum(e.get('decision') == 'PENDING_RESCAN' for e in exits),
        exit_boundary_yield_seconds=.002*(unconverted_yields+settled),
        pending_yield_requests=requests,
        pending_second_checks=sum(r.get('check_started_monotonic') is not None for r in pending),
        pending_settled_exits=settled, pending_requested_yield_seconds=.002*requests,
        pending_observed_yield_seconds=sum(r['sleep_finished_monotonic']-r['sleep_started_monotonic'] for r in pending))


def update_totals(total, block, sample, counters):
    total['block_count'] += 1
    total['decoded_bytes'] += block['raw_size']
    need(total['decoded_bytes'] <= MAX_DECODED_BYTES, 'cumulative decoded facts bound')
    frame = canonical({k: block[k] for k in ('sample_index', 'raw_size', 'raw_sha256')})
    total['chain_sha256'] = hashlib.sha256(bytes.fromhex(total['chain_sha256'])+frame).hexdigest()
    for key in STREAMS:
        total['stream_counts'][key] += len(sample[key])
        need(total['stream_counts'][key] <= MAX_RECORDS, 'actual per-stream profile limit')
    for key, value in counters.items():
        total['counters'][key] += value


def span_shape(span, first, samples):
    need(type(span) is dict and set(span) == SPAN_KEYS and span['schema'] == SPAN_SCHEMA,
         'exact V2 range schema')
    need(integer(span['first_sample'], 1) and span['first_sample'] == first and
         integer(span['samples']) and span['samples'] == samples, 'exact contiguous global sample range')
    need(integer(span['block_count']) and span['block_count'] <= samples and
         integer(span['decoded_bytes']) and span['decoded_bytes'] <= MAX_DECODED_BYTES and
         sha(span['chain_sha256']), 'bounded range totals/hash')
    counts = span['stream_counts']
    need(type(counts) is dict and set(counts) == set(STREAMS) and
         all(integer(v) and v <= MAX_RECORDS for v in counts.values()), 'exact profile range counts')


def summary_shape(summary, *, first, start, finish, owner_pid, direct_pid, validate_peak):
    need(type(summary) is dict and set(summary) == SUMMARY_KEYS and
         summary['pending_protocol'] == PENDING_PROTOCOL and summary['all_samples_retained'] is False,
         'new exact summary role, no hidden raw five-stream copy')
    count = summary['samples']
    need(integer(count), 'sample count')
    span_shape(summary['boundary_span'], first, count)
    end = summary['interval_finished_monotonic']
    need(exact(summary['interval_started_monotonic'], start) and finite(end) and start <= end <= finish,
         'original observation interval')
    counters = summary['backend_counters']
    need(type(counters) is dict and set(counters) == COUNTERS and
         all(finite(v) and v >= 0 if k in FLOAT_COUNTERS else integer(v) for k, v in counters.items()),
         'complete finite backend counters')
    for key in ('retries', 'maximum_current_pids', 'maximum_charged_pids', 'peak_rss_bytes'):
        need(integer(summary[key]), 'exact nonnegative aggregate '+key)
    need(counters['gone_retries'] == 0 and summary['retries'] == counters['instability_retries'] and
         counters['batches'] == count+summary['retries'] and counters['batches'] <= 3*count and
         counters['confirmed_exit_repairs'] <= 16*count and counters['task_calls'] >= 3*count,
         'original three-batch accounting remains unchanged')
    for key in ('maximum_finish_to_next_start_seconds', 'total_observer_seconds', 'maximum_observer_seconds'):
        need(finite(summary[key]) and 0 <= summary[key] <= finish-start, 'bounded timing '+key)
    if count == 0:
        need(all(v == 0 for v in counters.values()) and all(summary[k] is None for k in
             ('first_started_monotonic', 'last_finished_monotonic', 'peak_started_monotonic',
              'peak_finished_monotonic', 'peak_snapshot', 'peak_sample_index',
              'first_sample_delay_seconds', 'last_sample_to_close_seconds')) and
             all(summary[k] == 0 for k in ('retries', 'maximum_current_pids', 'maximum_charged_pids',
              'peak_rss_bytes', 'maximum_finish_to_next_start_seconds', 'total_observer_seconds',
              'maximum_observer_seconds')), 'empty fast-job summary remains empty')
        return
    a, b = summary['peak_started_monotonic'], summary['peak_finished_monotonic']
    begin, last = summary['first_started_monotonic'], summary['last_finished_monotonic']
    index = summary['peak_sample_index']
    need(all(finite(t) for t in (a,b,begin,last)) and start <= begin <= a <= b <= last <= end and
         integer(index, 1) and first <= index < first+count, 'peak belongs to its exact sample range')
    need(close(summary['first_sample_delay_seconds'], begin-start) and
         close(summary['last_sample_to_close_seconds'], end-last) and
         0 <= summary['maximum_observer_seconds'] <= summary['total_observer_seconds'] <= last-begin+1e-9 and
         b-a <= summary['maximum_observer_seconds']+1e-9 and
         (count != 1 or summary['maximum_finish_to_next_start_seconds'] == 0), 'exact summary timing arithmetic')
    peak = summary['peak_snapshot']
    need(type(peak) is dict and peak.get('owner_pid') == owner_pid, 'peak actual owner identity')
    peak_direct = peak.get('direct_pid') if direct_pid is None else direct_pid
    need(peak.get('direct_pid') == peak_direct, 'peak direct child scope')
    checked = validate_peak(peak, owner_pid=owner_pid, direct_pid=peak_direct)
    need(type(checked) is dict and checked.get('rss_bytes') == summary['peak_rss_bytes'] and
         0 < summary['peak_rss_bytes'] < MAX_RSS and
         len(peak['rows']) <= summary['maximum_current_pids'] <= summary['maximum_charged_pids'] and
         len(peak['charged_rss_rows']) <= summary['maximum_charged_pids'], 'independently checked conservative peak')


def validate_report(report, *, check, validate_sample, validate_peak, manifest=None,
                    load=None, expected_owner_binding=None):
    """Validate a resolved V2 report. Required native callbacks must be pinned upstream.

    `validate_sample(sample, index, scope)` must reject malformed native boundary
    facts, original shared16/64KiB and three-batch violations, and return normally
    only after the independent native semantic checks. `scope` is a read-only
    convention: label/kind/owner_pid/direct_pid/first_sample/samples/start/finish.
    `validate_peak` is the complete original independent snapshot validator.
    No process authentication or authority is produced by this function.
    """
    need(callable(check) and callable(validate_sample) and callable(validate_peak),
         'original deadline/RSS and independent native validators required')
    check()
    original = encoded_stats(report, MAX_REPORT_BYTES, check)
    need(type(report) is dict and report.get('observation_storage') == STORAGE,
         'explicit new storage role, no implicit old PASS upgrade')
    owner = report.get('owner_pid')
    start, finish = report.get('owner_started'), report.get('finished_monotonic')
    need(integer(owner, 1) and finite(start) and finite(finish) and start <= finish and finish-start < 300,
         'bounded original owner identity and clock')
    host=report.get('environment')
    need(type(host) is dict and integer(host.get('uid')) and integer(host.get('euid')),
         'actual Host real/effective owner identity retained')
    storage_result = {}
    if 'observation_ledger' in report:
        need(manifest is None and load is None and expected_owner_binding is None and
             'observation_manifest_pin' not in report, 'one unambiguous in-memory storage form')
        ledger = report['observation_ledger']
        need(type(ledger) is dict and set(ledger) == LEDGER_KEYS and type(ledger['blocks']) is list,
             'exact in-memory ledger')
        header = {k:ledger[k] for k in LEDGER_KEYS-{'blocks'}}
        blocks = iter(ledger['blocks'])
        encoded_stats(ledger,MAX_LEDGER_BYTES,check)
    else:
        header,blocks = manifest_blocks(report,manifest,load,expected_owner_binding,check,storage_result)
    need(header['schema'] == SCHEMA and header['policy_id'] == POLICY_ID and integer(header['samples'],1),
         'explicit V2 ledger/profile')
    counts = header['stream_counts']
    need(type(counts) is dict and set(counts) == set(STREAMS) and
         all(integer(v) and v <= MAX_RECORDS for v in counts.values()), 'bounded exact ledger counts')
    wire = LedgerWire(header)
    commands, workers, timeline = report.get('commands'), report.get('workers'), report.get('timeline')
    need(type(commands) is list and type(workers) is list and type(timeline) is list and
         len(commands)+len(workers) == len(timeline), 'complete serial command/worker list')
    by_key = {}
    for kind, rows in (('command',commands),('worker',workers)):
        for row in rows:
            need(type(row) is dict and type(row.get('label')) is str and
                 (kind,row['label']) not in by_key and integer(row.get('pid'),1), 'unique actual row identity')
            by_key[kind,row['label']] = row
    ordered = []
    seen = set()
    for item in timeline:
        need(type(item) is dict and set(item) == {'kind','label'}, 'exact serial timeline reference')
        key = item['kind'],item['label']
        need(key in by_key and key not in seen, 'no missing duplicate or foreign job reference')
        seen.add(key)
        ordered.append((key,by_key[key]))
    first_job_start = ordered[0][1]['start_monotonic'] if ordered else finish
    initial = report.get('initial_process_observation')
    need(type(initial) is dict and initial.get('samples') == 1, 'one separately retained initial sample')
    scopes = [dict(kind='initial',label='initial',owner_pid=owner,direct_pid=None,first_sample=1,
                   samples=1,start=start,finish=first_job_start)]
    summaries = [initial]
    previous_end = start
    offset = 2
    for (kind,label), row in ordered:
        a,b = row.get('start_monotonic'),row.get('end_monotonic')
        summary = row.get('process_observation')
        need(finite(a) and finite(b) and previous_end <= a <= b <= finish and
             row.get('owner_pid') == owner and row.get('owner_started') == start,
             'serial nonoverlap and original row owner')
        need(type(summary) is dict and integer(summary.get('samples')), 'row samples')
        scopes.append(dict(kind=kind,label=label,owner_pid=owner,direct_pid=row['pid'],first_sample=offset,
                           samples=summary['samples'],start=a,finish=b))
        summaries.append(summary)
        offset += summary['samples']
        previous_end = b
    need(offset == header['samples']+1, 'initial and every row exactly cover complete global sample range')
    global_summary = report.get('process_observation')
    need(type(global_summary) is dict and global_summary.get('samples') == header['samples'], 'complete global summary')
    for scope,summary in zip(scopes,summaries):
        check()
        summary_shape(summary,first=scope['first_sample'],start=scope['start'],finish=scope['finish'],
            owner_pid=owner,direct_pid=scope['direct_pid'],validate_peak=validate_peak)
    summary_shape(global_summary,first=1,start=start,finish=finish,owner_pid=owner,
                  direct_pid=None,validate_peak=validate_peak)
    for summary in summaries+[global_summary]:
        if not summary['samples']:
            continue
        identities=summary['peak_snapshot'].get('observed_identities')
        need(type(identities) is dict and identities and
             all(type(v) is dict and v.get('uid')==host['euid'] and v.get('ruid')==host['uid']
                 for v in identities.values()), 'every charged peak identity belongs to actual Host owner')
    totals = [new_totals() for _ in scopes]
    global_total = new_totals()
    peak_matches = {id(s):False for s in summaries+[global_summary] if s['samples']}
    cursor = 0
    previous_index = 0
    for block in blocks:
        check()
        need(type(block) is dict and set(block) == BLOCK_KEYS and
             integer(block['sample_index'],1) and previous_index < block['sample_index'] <= header['samples'],
             'unique ordered global blocks')
        index = block['sample_index']
        need(integer(block['raw_size'],1) and global_total['decoded_bytes']+block['raw_size'] <= MAX_DECODED_BYTES,
             'cumulative decoded declaration checked before decompression')
        while cursor < len(scopes) and index >= scopes[cursor]['first_sample']+scopes[cursor]['samples']:
            cursor += 1
        need(cursor < len(scopes) and scopes[cursor]['first_sample'] <= index, 'one serial scope owns every event block')
        scope, summary = scopes[cursor], summaries[cursor]
        sample = decode_block(block)
        wire.block(block)
        before = canonical(sample)
        validate_sample(sample,index,dict(scope,summary=summary,started=scope['start'],
                                          finished=scope['finish'],key=scope['label'],environment=host))
        need(canonical(sample) == before, 'native validator cannot rewrite retained facts')
        counters = native_counts(sample)
        for event in sample['exit_boundary_evidence']+sample['topology_evidence']:
            a,b = event.get('started_monotonic'), event.get('finished_monotonic')
            need(finite(a) and finite(b) and scope['start'] <= a <= b <= scope['finish'] and
                 integer(event.get('partial_observed',{}).get('rss_bytes')) and
                 event['partial_observed']['rss_bytes'] <= summary['peak_rss_bytes'],
                 'every nonpeak boundary time and conservative RSS belongs to actual job')
            identities=event['partial_observed'].get('identities')
            need(type(identities) is dict and all(type(v) is dict and type(v.get('identity')) is list and
                 len(v['identity'])==5 and v['identity'][1:3]==[host['euid'],host['uid']]
                 for v in identities.values()), 'all nonpeak identities match actual Host owner')
        for event in sample['exit_boundary_evidence']:
            for identity in (event.get('prior_identity'),event.get('resolution',{}).get('identity')):
                need(identity is None or (type(identity) is list and len(identity)==5 and
                     identity[1:3]==[host['euid'],host['uid']]), 'exited prior/resolved identity belongs to actual Host')
        update_totals(totals[cursor],block,sample,counters)
        update_totals(global_total,block,sample,counters)
        for current in (summary,global_summary):
            if current['peak_sample_index'] == index:
                need(all(exact(sample[k],current['peak_snapshot'][k]) for k in STREAMS),
                     'peak five streams equal the exact globally indexed sample')
                for event in sample['exit_boundary_evidence']+sample['topology_evidence']:
                    need(current['peak_started_monotonic'] <= event['started_monotonic'] <=
                         event['finished_monotonic'] <= current['peak_finished_monotonic'], 'peak block exact time window')
                peak_matches[id(current)] = True
        previous_index = index
        check()
    need(global_total['stream_counts'] == counts, 'declared counts match every decoded record exactly')
    encoded = wire.finish()
    for summary,total in zip(summaries+[global_summary],totals+[global_total]):
        span = summary['boundary_span']
        need(all(exact(span[k],total[k]) for k in ('block_count','stream_counts','decoded_bytes','chain_sha256')),
             'range count/bytes/original-canonical-hash chain exactly replays ledger')
        for key,wanted in total['counters'].items():
            actual = summary['backend_counters'][key]
            need(close(actual,wanted) if key in FLOAT_COUNTERS else actual == wanted,
                 'range native boundary counter recomputed: '+key)
        if summary['samples'] and not peak_matches[id(summary)]:
            need(all(not summary['peak_snapshot'][k] for k in STREAMS), 'peak without a stored block has no boundary facts')
    need(initial['boundary_span']['block_count'] == 0, 'initial observation has no child boundary facts')
    for key,value in global_summary['backend_counters'].items():
        wanted = sum(s['backend_counters'][key] for s in summaries)
        need(close(value,wanted) if key in FLOAT_COUNTERS else value == wanted,
             'global counter exactly equals initial plus ordered jobs: '+key)
    nonempty = [s for s in summaries if s['samples']]
    for key in ('peak_rss_bytes','maximum_current_pids','maximum_charged_pids','maximum_observer_seconds'):
        need(exact(global_summary[key],max(s[key] for s in summaries)), 'global maximum equals actual scopes: '+key)
    need(close(global_summary['total_observer_seconds'],sum(s['total_observer_seconds'] for s in summaries),1e-9),
         'global observer time equals scope times')
    gaps = [s['maximum_finish_to_next_start_seconds'] for s in nonempty]
    gaps += [b['first_started_monotonic']-a['last_finished_monotonic'] for a,b in zip(nonempty,nonempty[1:])]
    need(close(global_summary['maximum_finish_to_next_start_seconds'],max(gaps),1e-9) and
         exact(global_summary['first_started_monotonic'],nonempty[0]['first_started_monotonic']) and
         exact(global_summary['last_finished_monotonic'],nonempty[-1]['last_finished_monotonic']),
         'global first/last/max gap includes inter-job gaps')
    peak_index = global_summary['peak_sample_index']
    peak_scope = next((s for s in summaries if s['boundary_span']['first_sample'] <= peak_index <
                       s['boundary_span']['first_sample']+s['samples']),None)
    need(peak_scope is not None and peak_scope['peak_sample_index'] == peak_index and
         exact(peak_scope['peak_snapshot'],global_summary['peak_snapshot']) and
         exact(peak_scope['peak_started_monotonic'],global_summary['peak_started_monotonic']) and
         exact(peak_scope['peak_finished_monotonic'],global_summary['peak_finished_monotonic']),
         'global peak is exactly one committed scope peak')
    need(report.get('sampled_tree_peak_bytes') == global_summary['peak_rss_bytes'] and
         exact(report.get('sampled_peak_process_rows'),global_summary['peak_snapshot']['charged_rss_rows']),
         'outer sampled RSS and charged rows agree with committed peak')
    check()
    need(encoded_stats(report,MAX_REPORT_BYTES,check) == original, 'entire report unchanged during validation')
    return dict(status='PASS_STREAMED_V2_RANGES_NATIVE_CALLBACKS_REQUIRED',schema=SCHEMA,policy_id=POLICY_ID,
        canonical_report=original,canonical_encoded_ledger=encoded,
        decoded_bytes=global_total['decoded_bytes'],blocks=global_total['block_count'],
        stream_counts=counts,samples=header['samples'],scope_count=len(scopes),storage=storage_result,
        original_facts_chain_sha256=global_total['chain_sha256'],
        original_file_identity_verified=False,native_authentication_granted=False,
        execution_admitted=False,scientific_acceptance='INDETERMINATE',
        all_sampling_history_replayed=False,omitted_native_closures_reconstructed=False,
        decoded_payload_retained='at most one 64KiB event block plus preexisting bounded peaks')


def validate_manifest_ranges(manifest_pin, spans, *, load, expected_owner_binding, check):
    """Worker prefix reader: verify specified native-command spans, allowing gaps.

    This is deliberately not complete Host/native qualification. The caller
    separately verifies raw native exits, commands, claim and same-owner clock.
    Initial/worker scopes omitted by a COMMANDS prefix are NOT invented here.
    """
    need(callable(check) and callable(load) and type(spans) is list, 'bounded loader and explicit requested spans')
    report=dict(owner_pid=expected_owner_binding['owner_pid'],owner_started=expected_owner_binding['owner_started'],
                observation_manifest_pin=manifest_pin)
    storage={}
    header,blocks=manifest_blocks(report,None,load,expected_owner_binding,check,storage)
    counts=header['stream_counts']
    need(type(counts) is dict and set(counts)==set(STREAMS) and
         all(integer(v) and v<=MAX_RECORDS for v in counts.values()), 'profile counts')
    previous=1
    totals=[]
    for span in spans:
        need(type(span) is dict and integer(span.get('first_sample'),1) and integer(span.get('samples')),
             'explicit requested range')
        first,n=span['first_sample'],span['samples']
        span_shape(span,first,n)
        need(previous<=first and first+n<=header['samples']+1,'requested ranges ordered, disjoint and in scope')
        previous=first+n
        totals.append(new_totals())
    global_total=new_totals()
    wire=LedgerWire(header)
    previous_index=cursor=0
    zero_counters=dict.fromkeys(DERIVED,0)
    for block in blocks:
        check()
        need(integer(block['sample_index'],1) and previous_index<block['sample_index']<=header['samples'] and
             integer(block['raw_size'],1) and global_total['decoded_bytes']+block['raw_size']<=MAX_DECODED_BYTES,
             'complete global block order and declared decompression bound')
        index=block['sample_index'];sample=decode_block(block);wire.block(block)
        update_totals(global_total,block,sample,zero_counters)
        while cursor<len(spans) and index>=spans[cursor]['first_sample']+spans[cursor]['samples']:
            cursor+=1
        if cursor<len(spans) and spans[cursor]['first_sample']<=index:
            update_totals(totals[cursor],block,sample,zero_counters)
        previous_index=index
    encoded=wire.finish()
    need(global_total['stream_counts']==counts,'all global ledger counts checked despite partial requested coverage')
    for span,total in zip(spans,totals):
        need(all(exact(span[k],total[k]) for k in ('block_count','stream_counts','decoded_bytes','chain_sha256')),
             'requested range exactly replays pinned ledger facts')
    check()
    return dict(status='PASS_PINNED_COMMAND_RANGES_ONLY',policy_id=POLICY_ID,canonical_encoded_ledger=encoded,
                spans_verified=len(spans),partial_scope_coverage=True,native_semantics_qualified=False,
                full_host_qualification=False,execution_admitted=False,storage=storage)
