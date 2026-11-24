"""Actual retained facts exercise the fixed native semantics without processes."""
import copy
import gzip
import hashlib
import json
from pathlib import Path
import unittest

import process_evidence_native_bridge as bridge

GATE = bridge.FROZEN_SOURCE.parent/'BUILD_GATE.json.gz'
SHA = 'dcc1ffa38f4f60a81f2dc68ee20e448792add229dda003e5df2fa3e1a5342a3d'


def actual_samples():
    wire = GATE.read_bytes()
    assert len(wire) == 105734 and hashlib.sha256(wire).hexdigest() == SHA
    gate = json.loads(gzip.decompress(wire))
    grouped = {}
    for key, item_key in zip(bridge.ranges.STREAMS, bridge.ITEM_KEYS):
        for row in gate['process_observation'][key]:
            grouped.setdefault(row['sample_index'], {k: [] for k in bridge.ranges.STREAMS})[key].append(row[item_key])
    rows = gate['commands']+gate['workers']
    result = []
    for index, sample in sorted(grouped.items()):
        events = sample['exit_boundary_evidence']+sample['topology_evidence']
        first = min(e['started_monotonic'] for e in events)
        last = max(e['finished_monotonic'] for e in events)
        matches = [r for r in rows if r['start_monotonic'] <= first <= last <= r['end_monotonic']]
        assert len(matches) == 1, 'real event times select exactly one original child scope'
        row = matches[0]
        scope = dict(owner_pid=row['owner_pid'], direct_pid=row['pid'], started=row['start_monotonic'],
                     finished=row['end_monotonic'], summary=row['process_observation'], environment=gate['environment'])
        result.append((index, sample, scope))
    return gate, result


class NativeBridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gate, cls.samples = actual_samples()

    def test_all_84_actual_samples_keep_all_354_facts(self):
        self.assertEqual(len(self.samples), 84)
        self.assertEqual(sum(len(v) for _, sample, _ in self.samples for v in sample.values()), 354)
        for index, sample, scope in self.samples:
            before = bridge.ranges.canonical(sample)
            proof = bridge.validate_sample(sample, index, scope)
            self.assertEqual(bridge.ranges.canonical(sample), before)
            self.assertFalse(proof['omitted_final_closures_replayed'])
            self.assertFalse(proof['process_execution_authorized'])

    def test_original_failure_and_half_commit_are_not_success(self):
        self.assertEqual(self.gate['status'], 'FAIL_BUILD_RETAINED_NO_TRANSPORT')
        self.assertEqual(self.gate['process_observation']['samples'], 1587)
        self.assertEqual(self.gate['initial_process_observation']['samples']+
                         sum(r['process_observation']['samples'] for r in self.gate['commands']+self.gate['workers']), 1586)
        with self.assertRaises((bridge.Refusal, bridge.native.Refusal)):
            bridge.validate_report(self.gate)

    def test_real_peak_snapshots_use_unchanged_independent_reader(self):
        count = 0
        for row in self.gate['commands']+self.gate['workers']:
            value = row['process_observation']
            if value['peak_snapshot'] is None:
                continue
            proof = bridge.validate_peak(value['peak_snapshot'], owner_pid=row['owner_pid'], direct_pid=row['pid'])
            self.assertEqual(proof['rss_bytes'], value['peak_rss_bytes'])
            count += 1
        self.assertGreater(count, 3)

    def test_bad_host_identity_is_refused(self):
        index, sample, scope = self.samples[0]
        bad = copy.deepcopy(scope); bad['environment']['euid'] += 1
        with self.assertRaises((bridge.Refusal, bridge.native.Refusal)): bridge.validate_sample(sample, index, bad)

    def test_undercharged_actual_rss_is_refused(self):
        index, sample, scope = next(x for x in self.samples if any(e['partial_observed']['rss_bytes'] > 1
            for e in x[1]['exit_boundary_evidence']+x[1]['topology_evidence']))
        bad = copy.deepcopy(scope); bad['summary']['peak_rss_bytes'] = 1
        with self.assertRaises((bridge.Refusal, bridge.native.Refusal)): bridge.validate_sample(sample, index, bad)

    def test_wrong_time_interval_is_refused(self):
        index, sample, scope = self.samples[0]
        bad = copy.deepcopy(scope); bad['started'] = bad['finished']
        with self.assertRaises((bridge.Refusal, bridge.native.Refusal)): bridge.validate_sample(sample, index, bad)

    def test_removed_real_restart_is_refused(self):
        index, sample, scope = next(x for x in self.samples if x[1]['repair_records'])
        bad = copy.deepcopy(sample); bad['repair_records'].pop()
        with self.assertRaises((bridge.Refusal, bridge.native.Refusal)): bridge.validate_sample(bad, index, scope)

    def test_changed_real_syscall_record_is_refused(self):
        index, sample, scope = next(x for x in self.samples if x[1]['exit_boundary_evidence'])
        bad = copy.deepcopy(sample); bad['exit_boundary_evidence'][0]['decision'] = 'FAKE_SUCCESS'
        with self.assertRaises((bridge.Refusal, bridge.native.Refusal)): bridge.validate_sample(bad, index, scope)

    def test_wrong_native_direct_child_scope_is_refused(self):
        index, sample, scope = next(x for x in self.samples if x[1]['topology_evidence'])
        bad = copy.deepcopy(scope); bad['direct_pid'] += 1000000
        with self.assertRaises((bridge.Refusal, bridge.native.Refusal)): bridge.validate_sample(sample, index, bad)

    def test_extra_stream_and_non_json_types_are_refused(self):
        index, sample, scope = self.samples[0]
        for key, value in (('unknown', []), ('exit_boundary_evidence', ()), ('repair_records', float('nan'))):
            bad = copy.deepcopy(sample); bad[key] = value
            with self.subTest(key=key), self.assertRaises((bridge.Refusal, bridge.native.Refusal)): bridge.validate_sample(bad, index, scope)

    def test_frozen_reader_name_is_pinned(self):
        self.assertEqual(Path(bridge.native.__file__).resolve(), bridge.FROZEN_SOURCE/'a1b2a3_terminal_audit_binding_resources.py')

    def test_real_input_bytes_still_exact(self):
        self.assertEqual(hashlib.sha256(GATE.read_bytes()).hexdigest(), SHA)
