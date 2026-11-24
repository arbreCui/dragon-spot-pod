"""Offline integration tests; no production/native/build authority is granted."""
from __future__ import annotations
import base64
import contextlib
import copy
from dataclasses import FrozenInstanceError
import gzip
import hashlib
import json
from pathlib import Path
import types
import unittest
from unittest import mock
import zlib

import process_evidence_codec_v2 as c
import process_evidence_range_reader as reader
import test_process_evidence_range_reader as fixtures
import prefix_forward_terminal_codec_supervisor as supervisor
import prefix_forward_terminal_codec_worker as worker

PRESSURE_RESULTS = []
FAIL_GATE = Path('${SPOT_ROOT}/validation/artifacts/'
    'a1b2a3-terminal-churn-control-20261102-03/REBUILD_02/REBUILD_03/REBUILD_04/'
    'REBUILD_05/BUILD_GATE.json.gz')
FAIL_SHA = 'dcc1ffa38f4f60a81f2dc68ee20e448792add229dda003e5df2fa3e1a5342a3d'


def snapshot(direct=None, events=None):
    events = fixtures.five() if events is None else copy.deepcopy(events)
    rows = [[100, 1, 100, 1]] if direct is None else [[100, 1, 100, 1], [direct, 100, direct, 1]]
    metrics = dict.fromkeys(supervisor.new_metadata()['backend_counters'], 0)
    metrics.update(list_calls=1, task_calls=3, batches=1)
    for key in ('exit_boundary_yield_seconds', 'pending_requested_yield_seconds', 'pending_observed_yield_seconds'):
        metrics[key] = 0.
    metrics.update(kill0_checks=sum(len(e.get('kill0', [])) for e in events['exit_boundary_evidence']),
        confirmed_exit_repairs=len(events['repair_records']), exit_boundary_events=len(events['exit_boundary_evidence']))
    return dict(owner_pid=100, direct_pid=direct, active_pgid=direct,
        rows=rows, charged_rss_rows=copy.deepcopy(rows), rss_bytes=len(rows)*1024,
        observed_identities={'100':dict(uid=501, ruid=501)}, retries=0, metrics=metrics, **events)


def accept(value):
    # Deliberately not a native validator. Native bridge tests are separate.
    if value['rss_bytes'] >= 512*1024**2:
        raise c.Refusal('fixture RSS limit')


def observe(state, value, start, finish, check=lambda: None):
    return c.prepare_observation(state, value, start, finish, validate=accept,
                                  snapshot=lambda value:value, check=check)


def initial_state():
    value = c.new_state(0., supervisor.new_metadata)
    value = observe(value, snapshot(), .01, .02)
    return c.seal_initial(value, .5)


def complete_state():
    value = initial_state()
    value = c.start_job(value, 'command:compiler', 1., supervisor.new_metadata)
    value = observe(value, snapshot(101), 1.1, 1.11)
    value = observe(value, snapshot(101, fixtures.event_sample()), 1.99, 2.02)
    value = observe(value, snapshot(101), 2.99, 3.)
    value = c.finish_job(value, 'command:compiler', 4.)
    value = c.start_job(value, 'worker:fast', 5., supervisor.new_metadata)
    value = c.finish_job(value, 'worker:fast', 5.1)
    return c.finish_owner(value, 6.)


def report_from_state(value):
    result = fixtures.report()
    result['observation_ledger'] = c.export_ledger(value.ledger)
    result['process_observation'] = c.observation(value, 'global')
    result['initial_process_observation'] = c.observation(value, 'initial')
    result['commands'][0]['process_observation'] = c.observation(value, 'command:compiler')
    result['workers'][0]['process_observation'] = c.observation(value, 'worker:fast')
    return result


def persisted(value, prior=None, saved=None):
    saved = {} if saved is None else saved
    binding = c.owner_binding(100, 0., 'a'*64)
    previous = c.empty_manifest(binding) if prior is None else prior
    segment, descriptor, raw = c.prepare_segment(value.ledger, previous, binding)
    number = descriptor['sequence']
    path = '/owned/OBS_SEGMENT_%02d.json' % number
    pin = dict(path=path, size_bytes=len(raw), sha256=c.sha(raw), identity=[1, number, 33188, 1, len(raw), 10, 10])
    saved[path] = raw
    manifest = c.append_manifest(value.ledger, previous, binding, descriptor, pin)
    raw = c.canonical(manifest)
    path = '/owned/OBS_MANIFEST_%02d.json' % number
    mp = dict(path=path, size_bytes=len(raw), sha256=c.sha(raw), identity=[1, 100+number, 33188, 1, len(raw), 10, 10])
    saved[path] = raw
    return manifest, mp, saved, binding


class ImmutableHotPathTests(unittest.TestCase):
    def test_candidate_has_no_native_or_build_entry_admission(self):
        self.assertTrue(supervisor.CANDIDATE_ONLY and worker.CANDIDATE_ONLY)
        with self.assertRaises(supervisor.Refusal):
            supervisor.run_build()
        with self.assertRaisesRegex(RuntimeError, 'offline integration candidate'):
            worker.run_worker({}, {})
        self.assertEqual((supervisor.LIMITS['host_seconds'], supervisor.LIMITS['rss_bytes']),
                         (300, 512*1024**2))

    def test_native_collection_and_ps_cleanup_inheritance_are_unchanged(self):
        self.assertIs(supervisor.Supervisor.group, supervisor.shared.Supervisor.group)
        self.assertIs(supervisor.Supervisor.close_active, supervisor.shared.Supervisor.close_active)
        self.assertEqual((supervisor.observer.MAX_BATCHES, supervisor.observer.MAX_EVENTS,
                          supervisor.observer.MAX_EVIDENCE_BYTES), (3, 16, 65536))
        self.assertEqual(supervisor.FINAL_RECEIPT_RESERVE, 262144)

    def test_all_successful_fields_use_one_replacement_and_old_state_is_immutable(self):
        old = c.start_job(initial_state(), 'command:compiler', 1., supervisor.new_metadata)
        original = (old.global_summary.metadata, old.active_summary.metadata, old.ledger, old.generation)
        value = snapshot(101, fixtures.event_sample())
        new = observe(old, value, 1.99, 2.02)
        self.assertEqual((old.global_summary.metadata, old.active_summary.metadata, old.ledger, old.generation), original)
        self.assertEqual(new.ledger.samples, 2)
        self.assertEqual(c.observation(new, 'global')['peak_sample_index'], 2)
        self.assertEqual(c.observation(new, 'command:compiler')['peak_sample_index'], 2)
        value['exit_boundary_evidence'][0]['pid'] = 999
        self.assertNotIn(b'999', new.ledger.blocks[0])
        with self.assertRaises((FrozenInstanceError, AttributeError)):
            new.generation = 900

    def test_failures_before_return_leave_global_job_clocks_counts_peaks_identical(self):
        old = c.start_job(initial_state(), 'command:compiler', 1., supervisor.new_metadata)
        before = (old.global_summary, old.active_summary, old.ledger, old.generation)
        calls = []
        def deadline():
            calls.append(1)
            if len(calls) == 2:
                raise TimeoutError('original owner deadline')
        with self.assertRaises(TimeoutError):
            observe(old, snapshot(101, fixtures.event_sample()), 1.99, 2.02, deadline)
        self.assertEqual((old.global_summary, old.active_summary, old.ledger, old.generation), before)

    def test_empty_samples_do_not_compress_or_decode_old_blocks(self):
        old = c.start_job(initial_state(), 'command:compiler', 1., supervisor.new_metadata)
        old = observe(old, snapshot(101, fixtures.event_sample()), 1.99, 2.02)
        with (mock.patch.object(c.zlib, 'compress', side_effect=AssertionError('empty sample compressed')),
             mock.patch.object(c.zlib, 'decompress', side_effect=AssertionError('old block decoded')),
             mock.patch.object(c.zlib, 'decompressobj', side_effect=AssertionError('old block decoded'))):
            new = observe(old, snapshot(101), 2.99, 3.)
        self.assertIs(old.ledger.blocks, new.ledger.blocks)
        self.assertEqual(new.ledger.samples, old.ledger.samples+1)

    def test_new_sample_is_compressed_once_for_global_and_job_together(self):
        old = c.start_job(initial_state(), 'command:compiler', 1., supervisor.new_metadata)
        original = c.zlib.compress
        with (mock.patch.object(c.zlib, 'compress', wraps=original) as compressed,
             mock.patch.object(c.zlib, 'decompressobj', side_effect=AssertionError('historical decode'))):
            new = observe(old, snapshot(101, fixtures.event_sample()), 1.99, 2.02)
        self.assertEqual(compressed.call_count, 1)
        self.assertEqual(len(new.ledger.blocks), 1)

    def test_cached_wire_size_matches_full_wire_at_index_digit_boundaries(self):
        value = initial_state()
        value = c.start_job(value, 'command:compiler', 1., supervisor.new_metadata)
        for index in range(2, 104):
            value = observe(value, snapshot(101, fixtures.event_sample()), float(index), float(index)+.01)
            if index in (9, 10, 99, 100, 103):
                full = c.export_ledger(value.ledger)
                self.assertEqual(value.ledger.encoded_bytes, len(c.canonical(full)))

    def test_exact_json_rejects_nested_coercions_and_nonfinite_values(self):
        for bad in ((1, 2), {1:'x'}, {True:'x'}, float('nan'), float('inf'), b'bytes'):
            value = fixtures.event_sample()
            value['exit_boundary_evidence'][0]['extra'] = bad
            with self.subTest(value=repr(bad)), self.assertRaises(c.Refusal):
                c.encode_sample(value)

    def test_empty_job_and_initial_ranges_partition_all_samples(self):
        value = complete_state()
        checked = fixtures.validate(report_from_state(value))
        self.assertFalse(checked['native_authentication_granted'])
        self.assertEqual(c.observation(value, 'worker:fast')['boundary_span']['samples'], 0)
        self.assertEqual(c.observation(value, 'worker:fast')['boundary_span']['first_sample'], 5)
        self.assertEqual(c.observation(value, 'initial')['boundary_span']['first_sample'], 1)


class SupervisorAtomicTests(unittest.TestCase):
    def owner(self, value):
        owner = object.__new__(supervisor.Supervisor)
        owner.observation_state = c.start_job(initial_state(), 'command:compiler', 1., supervisor.new_metadata)
        owner.failure_sampled_peak = 0
        owner.failure_peak_rows = b'[]'
        owner.backend = types.SimpleNamespace(snapshot=lambda *args:value)
        owner.active = types.SimpleNamespace(pid=101)
        owner.active_pgid = 101
        owner.check = lambda:None
        return owner

    def test_prepare_rejection_charges_failed_rss_but_never_commits_success_peak(self):
        value = snapshot(101, fixtures.event_sample())
        owner = self.owner(value)
        old = owner.observation_state
        with (mock.patch.object(supervisor, 'measure', return_value=contextlib.nullcontext()),
             mock.patch.object(supervisor.time, 'monotonic', side_effect=[1.99, 2.02]),
             mock.patch.object(supervisor, 'validate_repair_accounting', side_effect=supervisor.Refusal('injected refusal'))):
            with self.assertRaises(supervisor.Refusal) as failure:
                owner.native_table()
        self.assertIs(owner.observation_state, old)
        self.assertEqual(owner.committed_sampled_peak(), 1024)
        self.assertEqual(owner.failure_sampled_peak, 2048)
        self.assertEqual(owner.sampled_peak, 2048)
        evidence = failure.exception.serialization_evidence
        raw = zlib.decompress(base64.b64decode(evidence['zlib_base64']))
        self.assertEqual(c.sha(raw), evidence['raw_sha256'])
        self.assertEqual(json.loads(raw), value)
        self.assertFalse(evidence['committed'] or evidence['qualification'])

    def test_native_table_success_commits_peak_and_all_scopes_together(self):
        value = snapshot(101, fixtures.event_sample())
        owner = self.owner(value)
        old = owner.observation_state
        with (mock.patch.object(supervisor, 'measure', return_value=contextlib.nullcontext()),
             mock.patch.object(supervisor.time, 'monotonic', side_effect=[1.99, 2.02]),
             mock.patch.object(supervisor, 'validate_repair_accounting', side_effect=accept),
             mock.patch.object(supervisor, 'snapshot_evidence', side_effect=lambda value:value)):
            self.assertEqual(owner.native_table(), value['rows'])
        self.assertIsNot(owner.observation_state, old)
        self.assertEqual(owner.committed_sampled_peak(), 2048)
        self.assertEqual(owner.failure_sampled_peak, 0)
        self.assertEqual(owner.peak_rows, value['charged_rss_rows'])
        self.assertEqual(c.observation(owner.observation_state, 'command:compiler')['samples'], 1)

    def test_outside_writer_cannot_raise_successful_owner_peak(self):
        owner = self.owner(snapshot(101))
        owner.sampled_peak = 1024
        with self.assertRaises(supervisor.Refusal):
            owner.sampled_peak = 2048
        with self.assertRaises(supervisor.Refusal):
            owner.peak_rows = [[1, 1, 1, 100]]

    def test_secondary_serialization_failure_preserves_first_refusal_and_rss(self):
        value = snapshot(101, fixtures.event_sample())
        value['too_large'] = 'x' * 70000
        owner = self.owner(value)
        old = owner.observation_state
        first = supervisor.Refusal('first native proof refusal')
        with (mock.patch.object(supervisor, 'measure', return_value=contextlib.nullcontext()),
              mock.patch.object(supervisor.time, 'monotonic', side_effect=[1.99, 2.02]),
              mock.patch.object(supervisor, 'validate_repair_accounting', side_effect=first)):
            with self.assertRaises(supervisor.Refusal) as failure:
                owner.native_table()
        self.assertIs(failure.exception, first)
        self.assertIs(owner.observation_state, old)
        evidence = first.serialization_evidence
        self.assertFalse(evidence['complete'] or evidence['qualification'] or evidence['committed'])
        self.assertEqual(evidence['rss_bytes'], 2048)
        self.assertEqual(owner.failure_sampled_peak, 2048)

    def test_failure_before_first_observation_publishes_no_empty_success_manifest(self):
        owner = types.SimpleNamespace(observation_state=c.new_state(0.,supervisor.new_metadata))
        self.assertIsNone(supervisor.flush_observation_ledger(owner))


class PersistentConsumerTests(unittest.TestCase):
    def test_producer_segments_to_independent_reader_and_worker(self):
        value = complete_state()
        manifest, mp, saved, binding = persisted(initial_state())
        manifest, mp, saved, binding = persisted(value, manifest, saved)
        report = report_from_state(value)
        del report['observation_ledger']
        report['observation_manifest_pin'] = mp
        checked = fixtures.validate(report, load=lambda pin:saved[pin['path']], expected_owner_binding=binding)
        self.assertFalse(checked['native_authentication_granted'])
        envelope = dict(schema='SPOT_CODEC_COMPLETED_COMMANDS_V2', observation_storage=c.STORAGE,
                        observation_manifest_pin=mp, commands=report['commands'])
        commands, returned = worker.read_completed_command_document(envelope,lambda pin:saved[pin['path']],owner_binding=binding)
        self.assertEqual(commands, report['commands'])
        self.assertEqual(returned, mp)

    def test_no_duplicate_block_bytes_in_second_incremental_segment(self):
        value = complete_state()
        manifest, mp, saved, binding = persisted(value)
        # No sampling between publication points: normal supervisor reuses pin.
        segment, descriptor, raw = c.prepare_segment(value.ledger, manifest, binding)
        self.assertEqual(segment['blocks'], [])
        self.assertEqual(descriptor['block_count'], 0)
        self.assertEqual(descriptor['decoded_bytes'], 0)
        self.assertLess(len(raw), 1000)

    def test_worker_rejects_unknown_or_tampered_manifest_before_issuing_commands(self):
        value = complete_state()
        manifest, mp, saved, binding = persisted(value)
        envelope = dict(schema='SPOT_CODEC_COMPLETED_COMMANDS_V2', observation_storage=c.STORAGE,
                        observation_manifest_pin=mp, commands=report_from_state(value)['commands'])
        for mutation in ('hash', 'storage', 'range', 'unknown'):
            bad = copy.deepcopy(envelope)
            if mutation == 'hash':bad['observation_manifest_pin']['sha256'] = '0'*64
            elif mutation == 'storage':bad['observation_storage'] = 'legacy'
            elif mutation == 'range':bad['commands'][0]['process_observation']['boundary_span']['samples'] += 1
            else:bad['extra'] = True
            with self.subTest(mutation=mutation), self.assertRaises(RuntimeError):
                worker.read_completed_command_document(bad,lambda pin:saved[pin['path']],owner_binding=binding)

    def test_permanent_projection_retains_raw_fields_and_manifest_and_hashes_exact_range(self):
        value = complete_state()
        _, mp, _, _ = persisted(value)
        row = dict(label='compile',raw_status=0,returncode=0,log={'sha256':'b'*64},
                   process_observation=c.observation(value,'command:compiler'))
        report = dict(commands=[row],observation_storage=c.STORAGE,observation_manifest_pin=mp)
        before = copy.deepcopy(report)
        permanent = worker.permanent_report(report)
        self.assertEqual(report, before)
        self.assertEqual(permanent['observation_manifest_pin'], mp)
        self.assertEqual(permanent['commands'][0]['raw_status'], 0)
        self.assertEqual(permanent['commands'][0]['log'], row['log'])
        self.assertNotIn('process_observation', permanent['commands'][0])
        self.assertEqual(permanent['commands'][0]['process_observation_sha256'],c.sha(worker.recipe.canonical(row['process_observation'])))


class ActualAndPressureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = FAIL_GATE.read_bytes()
        if c.sha(raw) != FAIL_SHA:
            raise AssertionError('fixed failed405 report changed')
        cls.failed = json.loads(gzip.decompress(raw))

    def test_all_actual354_records_encode_once_without_promoting_failed_build(self):
        summary = self.failed['process_observation']
        groups = {}
        roles = dict(zip(c.STREAMS,('event','repair','event','repair','recheck')))
        for key, role in roles.items():
            for item in summary[key]:
                groups.setdefault(item['sample_index'],fixtures.five())[key].append(item[role])
        state = c.new_state(0., supervisor.new_metadata).ledger
        decoded = dict.fromkeys(c.STREAMS,0)
        for index in range(1, summary['samples']+1):
            sample = groups.get(index,fixtures.five())
            state = c.append_ledger(state,c.encode_sample(sample))
        wire = c.export_ledger(state)
        for block in wire['blocks']:
            sample = json.loads(zlib.decompress(base64.b64decode(block['zlib_base64'])))
            self.assertEqual(c.canonical(sample), c.canonical(groups[block['sample_index']]))
            for key in decoded:decoded[key] += len(sample[key])
        self.assertEqual(sum(decoded.values()),354)
        self.assertEqual(decoded, wire['stream_counts'])
        self.assertEqual(self.failed['status'],'FAIL_BUILD_RETAINED_NO_TRANSPORT')
        self.assertLess(state.encoded_bytes,110000)



def run_pressure(check=lambda:None):
    # Reference full build: 1387 base compile lines + 67 overlays + a
    # deliberately conservative 117 independent commands + 20 workers.
    # This is SERIALIZATION pressure, not a native trace or scheduling bound.
    raw=FAIL_GATE.read_bytes()
    if c.sha(raw)!=FAIL_SHA:raise AssertionError('fixed failed405 evidence changed')
    summary=json.loads(gzip.decompress(raw))['process_observation']
    results=[]
    roles = dict(zip(c.STREAMS,('event','repair','event','repair','recheck')))
    mother = {key:copy.deepcopy(summary[key][0][role]) for key,role in roles.items()}
    for density in (1,2,3):
        ledger = c.new_state(0.,supervisor.new_metadata).ledger
        outcome = 'COMPLETE_SIZE_STRESS'
        before = ledger
        accepted = 0
        for index in range(1387+67+117+20):
            check()
            sample = {key:[dict(copy.deepcopy(mother[key]),SIZE_STRESS_ONLY=True,work_item=index,copy_number=n)
                           for n in range(density)] for key in c.STREAMS}
            before = ledger
            try:
                ledger = c.append_ledger(ledger,c.encode_sample(sample))
            except c.Refusal as error:
                outcome = 'REFUSED_BOUNDED_SIZE_STRESS'
                assert ledger is before
                reason = str(error)
                break
            accepted += 1
        else:
            reason = None
        results.append(dict(density=density,requested_work_items=1591,
            accepted_work_items=accepted,status=outcome,reason=reason,
            encoded_bytes=ledger.encoded_bytes,decoded_bytes=ledger.decoded_bytes,
            stream_counts=dict(zip(c.STREAMS,ledger.counts)),native_qualification=False,
            complete_build_capacity_proved=False))
        assert ledger.encoded_bytes<=c.MAX_ENCODED
        assert ledger.decoded_bytes<=c.MAX_DECODED
        assert all(count<=4096 for count in ledger.counts)
        if density==3:
            assert outcome=='REFUSED_BOUNDED_SIZE_STRESS'
    check()
    return results


if __name__ == '__main__':
    unittest.main()
