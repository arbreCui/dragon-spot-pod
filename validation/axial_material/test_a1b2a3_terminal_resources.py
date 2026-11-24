"""Pure in-memory accounting/identity rejection tests; no fixture files or child."""
from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import a1b2a3_terminal_resources as r


def row(path, size=10):
    return dict(path=str(path), size_bytes=size, sha256='a'*64,
                identity=[1, 2, 33188, 1, size, 3, 3])


def normal_budget(elapsed=1):
    return dict(elapsed_seconds=elapsed, peak_rss_bytes=2**20, host_seconds=300,
                work_seconds=290, rss_bytes=512*r.MIB, threads=1,
                shared_owner_started=123.0)


def base_fixture():
    paths = [str(r.ROOT/('frozen/old%03d.py' % i)) for i in range(260)]
    paths.append(str(r.ROOT/'frozen/solver.f90'))
    sources = {name: row(name) for name in paths}
    values = dict(zip(r.FIELDS, (8196817114, 456130186, 55017136897, 55799283579)))
    values.update(admission_control_current_bytes=1568072, backup_current_bytes=2078075,
        new_output_actual_bytes=39275710, execution_implementation_actual_bytes=276247)
    gates = dict.fromkeys(('fresh', 'source', 'history', 'free', 'output', 'control'), True)
    roots = [str(r.ROOT/('artifacts/old%03d' % i)) for i in range(212)]
    roots += list(map(str, (r.OLD_C, r.OLD_BACKUP, r.OUT)))
    policy = dict(charged_root_count=215, inherited_root_count=213, immutable_root_count=212,
        all_historical_reservations_retained=True, dynamic_source_inventory_not_hidden=True,
        execution_added_output_reserve_bytes=0, existing_output_reserve_bytes=r.OUTPUT_BOUND,
        native_seconds=20, host_seconds=300, rss_bytes=512*r.MIB, threads=1, attempts=1, retries=0)
    budget = dict(elapsed_seconds=1, finalization_only=False, peak_rss_bytes=2**20,
        rss_cap_bytes=512*r.MIB, threads=1, wall_cap_seconds=300, work_cap_seconds=290,
        worker_cap_seconds=None, worker_elapsed_seconds=1)
    return dict(schema=r.previous.SCHEMA, status='MEASURED_NOT_ADMITTED', phase='output-present',
        root_paths=roots, proposed_caps=dict(r.CAPS), source_pins=sources,
        new_source_pins=deepcopy(sources), source_closure_sha256=r.digest(sources),
        values=values, forecast=dict(values=deepcopy(values), gates=deepcopy(gates)),
        gates=gates, budget_blocks=[], policy=policy, read_only=True, budget=budget,
        proposed_caps_authorized=False, execution_admitted=False, transport_authorized=False,
        native_started=False, original_collector=dict(root_snapshot={'old212': 'frozen'}),
        filesystem_free_bytes=60*r.GIB, baseline_open_unlinked_bytes=0,
        control_inventory={}, backup_inventory={}, output_inventory={})


class WithBase(unittest.TestCase):
    def setUp(self):
        self.base = base_fixture()
        self.addCleanup(patch.stopall)
        patch.object(r, 'SOURCE_SHA', self.base['source_closure_sha256']).start()
        # Only replace the former large pure forecast with a fixed independent witness.
        self.replay = patch.object(r.previous, 'forecast', return_value=deepcopy(self.base['forecast'])).start()

    def union(self):
        return dict(self.base['source_pins'], **{str(r.ROOT/n): row(r.ROOT/n) for n in r.NEW_SOURCE_NAMES})


class BaselineTests(WithBase):
    def test_exact_mixed_old_sources_and_complete_ledger(self):
        self.assertIs(r.validate_base(self.base), self.base)
        self.assertTrue(any(p.endswith('.f90') for p in self.base['source_pins']))
        self.replay.assert_called_once()

    def test_modified_numeric_ledger_cannot_pass_unchanged_witness(self):
        self.base['values'][r.FIELDS[0]] -= 1
        with self.assertRaises(ValueError): r.validate_base(self.base)

    def test_repeated_or_missing_root_rejected(self):
        self.base['root_paths'][-1] = self.base['root_paths'][0]
        with self.assertRaises(ValueError): r.validate_base(self.base)

    def test_old_authority_cannot_be_promoted(self):
        for key in ('proposed_caps_authorized', 'execution_admitted', 'transport_authorized', 'native_started'):
            with self.subTest(key=key):
                changed = deepcopy(self.base); changed[key] = True
                with self.assertRaises(ValueError): r.validate_base(changed)

    def test_refund_or_scope_drift_rejected(self):
        for key, value in (('all_historical_reservations_retained', False),
                           ('execution_added_output_reserve_bytes', r.OUTPUT_BOUND),
                           ('charged_root_count', 214), ('threads', 2), ('retries', 1)):
            with self.subTest(key=key):
                changed = deepcopy(self.base); changed['policy'][key] = value
                with self.assertRaises(ValueError): r.validate_base(changed)


class SourceTests(WithBase):
    def test_explicit267_union_preserves_fortran(self):
        sources = self.union()
        modules = [SimpleNamespace(__file__=next(iter(sources))), SimpleNamespace(__file__='/usr/lib/python.py')]
        self.assertIs(r.validate_source_union(self.base, sources, modules=modules), sources)

    def test_missing_extra_old_identity_and_pin_path_rejected(self):
        sources = self.union(); old = next(iter(self.base['source_pins']))
        examples = []
        missing = deepcopy(sources); missing.pop(str(r.ROOT/r.NEW_SOURCE_NAMES[0])); examples.append(missing)
        extra = deepcopy(sources); extra[str(r.ROOT/'extra.py')] = row(r.ROOT/'extra.py'); examples.append(extra)
        altered = deepcopy(sources); altered[old]['identity'][1] += 1; examples.append(altered)
        renamed = deepcopy(sources); renamed[str(r.ROOT/r.NEW_SOURCE_NAMES[0])]['path'] = '/wrong.py'; examples.append(renamed)
        for changed in examples:
            with self.subTest(changed=len(changed)):
                with self.assertRaises(ValueError): r.validate_source_union(self.base, changed, modules=[])

    def test_undeclared_dynamic_import_rejected(self):
        with self.assertRaises(ValueError):
            r.validate_source_union(self.base, self.union(), modules=[SimpleNamespace(__file__=str(r.ROOT/'hidden.py'))])

    def test_current_sources_verifies_every_old_pin_before_union(self):
        with patch.object(r, 'verify') as verify, patch.object(r, 'pin', side_effect=lambda p, c: row(p)), \
                patch.object(r, 'validate_source_union', side_effect=lambda b, s: s):
            sources = r.current_sources(self.base)
        self.assertEqual(len(sources), 267)
        self.assertEqual(verify.call_count, 261)
        self.assertEqual({call.args[0]['path'] for call in verify.call_args_list}, set(self.base['source_pins']))


class PoolTests(unittest.TestCase):
    def setUp(self):
        self.sources = {str(r.ROOT/n): row(r.ROOT/n, 100) for n in r.NEW_SOURCE_NAMES}
        self.files = {str(r.C/'report.json.gz'): row(r.C/'report.json.gz', 236024)}
        self.doc = dict(path=str(r.DOC), size_bytes=r.DOC_BASE_BYTES, sha256=r.DOC_BASE_SHA)

    def usage(self, **kw):
        return r.pool_usage(self.sources, self.files, self.doc, **kw)

    def test_sources_artifacts_document_temp_fd_and_prospective_all_count(self):
        self.doc['size_bytes'] += 22
        out = self.usage(temporary_bytes=23, open_unlinked_bytes=24, prospective_bytes=25)
        self.assertEqual(out['current_bytes'], 600+236024+22+23+24)
        self.assertEqual(out['projected_bytes'], out['current_bytes']+25)
        self.assertTrue(out['all_bytes_also_charged_as_source'])
        self.assertEqual(out['full_pool_bytes'], r.MIB)

    def test_strict_one_mib_and_last_byte(self):
        gap = r.MIB-self.usage()['current_bytes']
        self.assertEqual(self.usage(prospective_bytes=gap-1)['remaining_bytes'], 1)
        with self.assertRaises(ValueError): self.usage(prospective_bytes=gap)

    def test_no_negative_bool_counts_or_missing_source(self):
        for key in ('temporary_bytes', 'open_unlinked_bytes', 'prospective_bytes'):
            for bad in (-1, True, 0.5):
                with self.subTest(key=key, bad=bad):
                    with self.assertRaises(ValueError): self.usage(**{key:bad})
        self.sources.pop(next(iter(self.sources)))
        with self.assertRaises(ValueError): self.usage()

    def test_external_artifact_and_document_shrink_rejected(self):
        self.files = {str(r.OLD_C/'new'): row(r.OLD_C/'new')}
        with self.assertRaises(ValueError): self.usage()
        self.files = {}; self.doc['size_bytes'] -= 1
        with self.assertRaises(ValueError): self.usage()

    def test_unchanged_size_document_cannot_hide_replacement(self):
        self.doc['sha256'] = '0'*64
        with self.assertRaises(ValueError): self.usage()

    def test_default_pool_check_observes_fd_not_assumes_zero(self):
        def fake_pin(path, check):
            return self.doc if Path(path) == r.DOC else self.sources[str(path)]
        with patch.object(r, 'pin', side_effect=fake_pin), patch.object(r, 'inventory', return_value=self.files), \
                patch.object(r.previous, 'owned_open_unlinked', return_value={'bytes':87}) as fd:
            result = r.pool_check()
        fd.assert_called_once()
        self.assertEqual(result['open_unlinked_bytes'], 87)


class ProjectionTests(WithBase):
    def test_full_extra_pool_no_reuse_or_refund(self):
        out = r.projected(self.base, 999)
        self.assertEqual([out['values'][k] for k in r.FIELDS],
                         [8197865690, 457178762, 55018185473, 55798235003])
        self.assertEqual(out['reference_caps']['source_bytes']-out['values'][r.FIELDS[1]], 374)
        self.assertEqual(out['charged_root_count'], 215)
        self.assertEqual(out['additional_output_reserve_bytes'], 0)
        self.assertEqual(out['free_materialization_credit_bytes'], 0)
        self.assertTrue(all(out['gates'].values()))
        self.assertTrue(all(out[k] is False for k in r.NOT_ADMITTED))

    def test_pool_actual_size_does_not_refund_full_reservation(self):
        a, b = r.projected(self.base, 0), r.projected(self.base, r.MIB-1)
        self.assertEqual(a['values'], b['values'])

    def test_live_output_materialization_credited_only_in_old_ledger(self):
        pool = dict(current_bytes=3000, scope_bytes=2000)
        report = r.live_projected(self.base, pool,
            filesystem_free_bytes=self.base['filesystem_free_bytes']-2500, open_unlinked_bytes=5)
        old = r.projected(self.base)['values']
        self.assertEqual(report['values'][r.FIELDS[0]], old[r.FIELDS[0]]+5)
        self.assertEqual(report['values'][r.FIELDS[3]], old[r.FIELDS[3]]-500)
        self.assertEqual(report['new_pool_materialization_credit_bytes'], 0)

    def test_live_free_or_fd_pressure_blocks(self):
        pool = dict(current_bytes=1, scope_bytes=0)
        low = r.live_projected(self.base, pool, filesystem_free_bytes=0, open_unlinked_bytes=0)
        self.assertFalse(low['gates']['free'])
        fd = r.live_projected(self.base, pool,
            filesystem_free_bytes=self.base['filesystem_free_bytes'], open_unlinked_bytes=8*r.MIB)
        self.assertFalse(fd['gates']['fresh'])

    def test_future_native_allowance_is_unmeasured_not_authority(self):
        out = r.future_build(self.base)
        self.assertEqual([out['values'][k] for k in r.FIELDS[:3]], [8982200538, 541064842, 56591049473])
        self.assertEqual(out['charged_root_count'], 220)
        self.assertEqual(out['separate_native_preparation_physical_proposal_bytes'], 16*r.MIB)
        self.assertEqual(out['separate_native_preparation_source_proposal_bytes'], 4*r.MIB)
        self.assertIs(out['native_allowances_measured'], False)
        self.assertIs(out['readonly_host_binding_entry_ready'], False)
        self.assertTrue(all(out[k] is False for k in r.NOT_ADMITTED))

    def test_future_overlap_and_refunded_cap_rejected(self):
        paths = dict(r.PATHS, control=str(r.OLD_C))
        with self.assertRaises(ValueError): r.future_build(self.base, paths=paths)
        caps = dict(r.PROPOSED, source_bytes=r.CAPS['source_bytes']-1)
        with self.assertRaises(ValueError): r.future_build(self.base, caps=caps)


class TerminalTests(unittest.TestCase):
    def setUp(self):
        self.pin = row(r.CLEAN)
        self.report = dict(status='PASS', budget=normal_budget())
        self.end = dict(status='PASS', report_pin=self.pin, budget=normal_budget(2))

    def tool(self, **changes):
        call = dict(exit_code=0, output=json.dumps(self.end)+'\n')
        call.update(changes)
        return dict(calls=[call])

    def test_real_closed_terminal_shape_passes(self):
        self.assertEqual(r.validate_terminal(self.report, self.pin, self.tool(), 'PASS'), self.end)

    def test_bool_exit_open_session_duplicate_json_refused(self):
        for changes in (dict(exit_code=False), dict(session_id=12),
                        dict(output=json.dumps(self.end)+'\n'+json.dumps(self.end))):
            with self.subTest(changes=changes):
                with self.assertRaises((ValueError, KeyError)):
                    r.validate_terminal(self.report, self.pin, self.tool(**changes), 'PASS')

    def test_pin_owner_and_publication_budget_must_match(self):
        for change in ('pin', 'owner', 'elapsed', 'rss'):
            with self.subTest(change=change):
                original = deepcopy(self.end)
                if change == 'pin': self.end['report_pin']['sha256'] = 'b'*64
                elif change == 'owner': self.end['budget']['shared_owner_started'] += 1
                elif change == 'elapsed': self.end['budget']['elapsed_seconds'] = .5
                else: self.end['budget']['peak_rss_bytes'] = 1
                expected_pin = row(r.CLEAN)
                with self.assertRaises(ValueError):
                    r.validate_terminal(self.report, expected_pin, self.tool(), 'PASS')
                self.end = original


class InventoryTests(unittest.TestCase):
    def info(self, mode=16877):
        return SimpleNamespace(st_dev=1, st_ino=2, st_mode=mode, st_nlink=1,
                               st_size=1, st_mtime_ns=3, st_ctime_ns=3)

    def inventory(self, walk, expected, *, exclude=None):
        with patch.object(Path, 'resolve', lambda p:p), patch.object(Path, 'lstat', return_value=self.info()), \
                patch.object(r.os, 'walk', return_value=walk), patch.object(r, 'pin', side_effect=lambda p,c:row(p)):
            return r.inventory(r.OUT, expected=expected, exclude=exclude)

    def test_only_exact_pool_excluded_old_context_still_scanned(self):
        file = r.OUT/'context/input'
        rows = {str(file):row(file)}
        walk = [(str(r.OUT), ['context', r.C.name], []), (str(r.OUT/'context'), [], ['input'])]
        self.assertEqual(self.inventory(walk, rows, exclude=r.C), rows)
        self.assertEqual(walk[0][1], ['context'])

    def test_new_empty_directory_and_changed_file_rejected(self):
        with self.assertRaises(ValueError):
            self.inventory([(str(r.OUT), ['extra'], [])], {})
        with self.assertRaises(ValueError):
            self.inventory([(str(r.OUT), [], ['unexpected'])], {})

    def test_arbitrary_exclusion_and_alias_rejected(self):
        with self.assertRaises(ValueError): self.inventory([], {}, exclude=r.OUT/'context')
        with patch.object(Path, 'resolve', lambda p:p), patch.object(Path, 'lstat', return_value=self.info(41471)):
            with self.assertRaises(ValueError): r.inventory(r.C)

    def test_unreadable_subdirectory_is_not_silently_omitted(self):
        failure = PermissionError('unreadable independent-pool child')
        def failed_walk(root, *, followlinks, onerror):
            self.assertEqual(root, r.C)
            self.assertIs(followlinks, False)
            onerror(failure)
        with patch.object(Path, 'resolve', lambda p:p), patch.object(Path, 'lstat', return_value=self.info()), \
                patch.object(r.os, 'walk', side_effect=failed_walk):
            with self.assertRaises(PermissionError) as raised:
                r.inventory(r.C)
        self.assertIs(raised.exception, failure)


if __name__ == '__main__':
    unittest.main()
