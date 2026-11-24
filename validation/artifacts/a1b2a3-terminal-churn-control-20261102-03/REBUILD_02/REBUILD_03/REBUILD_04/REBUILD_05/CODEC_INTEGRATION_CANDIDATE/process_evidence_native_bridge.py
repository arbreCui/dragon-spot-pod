"""Source-bound V2 native semantics, one decoded sample at a time.

No legacy reader limit or qualification is modified. A decoded block is checked
under the original single-sample native protocol; the independent V2 reader
checks the new complete ledger/range bounds. This module grants no authority.
"""
from pathlib import Path
import sys

FROZEN_SOURCE = Path('${SPOT_ROOT}/validation/artifacts/'
    'a1b2a3-terminal-churn-control-20261102-03/REBUILD_02/REBUILD_03/'
    'REBUILD_04/REBUILD_05/SOURCE')
sys.path.insert(0, str(FROZEN_SOURCE))
import a1b2a3_terminal_audit_binding_resources as native
import process_evidence_range_reader as ranges

if Path(native.__file__).resolve() != FROZEN_SOURCE/'a1b2a3_terminal_audit_binding_resources.py':
    raise RuntimeError('native semantic reader must be the exact frozen405 module')

ITEM_KEYS = ('event', 'repair', 'event', 'repair', 'recheck')
Refusal = ranges.Refusal
need = ranges.need


def validate_sample(sample, index, scope):
    """Validate actual boundary facts without reconstructing absent snapshots."""
    need(ranges.integer(index, 1) and type(scope) is dict, 'exact sample scope')
    owner, direct = scope.get('owner_pid'), scope.get('direct_pid')
    start, finish = scope.get('started'), scope.get('finished')
    need(ranges.integer(owner, 1) and (direct is None or ranges.integer(direct, 1)) and
         ranges.finite(start) and ranges.finite(finish) and start <= finish,
         'original owner, direct child, and monotonic scope interval')
    original = ranges.canonical(sample, ranges.MAX_BLOCK_BYTES)
    need(type(sample) is dict and set(sample) == set(ranges.STREAMS) and
         all(type(sample[k]) is list and all(type(row) is dict for row in sample[k])
             for k in ranges.STREAMS), 'exact five sample streams')
    need(len(sample['exit_boundary_evidence'])+len(sample['topology_evidence']) <= 16,
         'unchanged original sixteen native boundary events')
    summary = scope.get('summary')
    need(type(summary) is dict and ranges.integer(summary.get('peak_rss_bytes'), 1) and
         summary['peak_rss_bytes'] < ranges.MAX_RSS, 'original bounded conservative scope peak')
    host = scope.get('environment')
    need(type(host) is dict and ranges.integer(host.get('uid')) and ranges.integer(host.get('euid')),
         'fixed real/effective Host UID')
    for event in sample['exit_boundary_evidence']+sample['topology_evidence']:
        partial = event.get('partial_observed')
        need(type(partial) is dict and ranges.integer(partial.get('rss_bytes')) and
             partial['rss_bytes'] <= summary['peak_rss_bytes'], 'all native partial RSS remains charged')
        identities = partial.get('identities')
        need(type(identities) is dict and all(type(row) is dict and
             type(row.get('identity')) is list and len(row['identity']) == 5 and
             row['identity'][1:3] == [host['euid'], host['uid']] for row in identities.values()),
             'actual identities belong to the exact Host UID')
    counters = dict(list_calls=0, task_calls=0, batches=1, gone_retries=0,
                    **ranges.native_counts(sample))
    counters['batches'] += counters['instability_retries']
    single = dict(pending_protocol=native.observer.PENDING_PROTOCOL, samples=1,
                  peak_rss_bytes=summary['peak_rss_bytes'], backend_counters=counters)
    for key, item_key in zip(ranges.STREAMS, ITEM_KEYS):
        single[key] = [dict(sample_index=1, **{item_key: row}) for row in sample[key]]
    # Original routines independently validate raw wait/kill probes, exact
    # restarts, frontier membership proofs and three uncertain batches. Their
    # old 256KiB summary bound is unchanged and applies to this one <=64KiB block.
    native.validate_pending_summary(single, owner_pid=owner, direct_pid=direct)
    native.validate_exit_summary(single, started=start, finished=finish)
    native.validate_topology_summary(single, owner_pid=owner, direct_pid=direct,
                                     started=start, finished=finish)
    need(ranges.canonical(sample) == original, 'native semantic checks cannot rewrite facts')
    return dict(sample_index=index, complete_single_sample_boundary_semantics=True,
                omitted_final_closures_replayed=False, process_execution_authorized=False)


def validate_peak(snapshot, *, owner_pid, direct_pid):
    """The unchanged independent frozen peak reader, including charged exits."""
    return native.validate_observer_snapshot(snapshot, owner_pid=owner_pid, direct_pid=direct_pid)


def validate_report(report, *, load=None, expected_owner_binding=None, check=lambda: None,
                    manifest=None):
    return ranges.validate_report(report, check=check, validate_sample=validate_sample,
        validate_peak=validate_peak, load=load, expected_owner_binding=expected_owner_binding,
        manifest=manifest)
