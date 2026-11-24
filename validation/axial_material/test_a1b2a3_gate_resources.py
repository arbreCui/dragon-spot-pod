"""Pure proposal/closure tests; no fixtures, subprocesses, build or transport."""
from copy import deepcopy
import gzip
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import a1b2a3_gate_resources as m


def source_pin(path, size=101):
    return dict(path=str(path), size_bytes=size, sha256='a'*64,
                identity=[1, 2, 33188, 1, size, 3, 4])


def new_sources():
    return {str(m.ROOT/name): source_pin(m.ROOT/name) for name in m.NEW_SOURCE_NAMES}


class SavedCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The retained report is test data, never a new execution qualification.
        cls.saved = json.loads(gzip.decompress(m.ANCHOR.read_bytes()))['full_resources']

    def setUp(self):
        self.base = deepcopy(self.saved)


class AccountingTests(SavedCase):
    def test_independent_pool_added_without_old_refund(self):
        before = deepcopy(self.base)
        result = m.projected(self.base, 123456)
        for key, delta in zip(m.FIELDS, (m.MIB, m.MIB, m.MIB, -m.MIB)):
            self.assertEqual(result['values'][key], before['values'][key]+delta)
        self.assertEqual(self.base, before)
        self.assertEqual(result['root_paths'], before['root_paths'])
        self.assertEqual(result['charged_root_count'], 205)
        self.assertEqual(result['additional_output_reserve_bytes'], 0)
        self.assertEqual(result['free_materialization_credit_bytes'], 0)
        self.assertTrue(all(result['gates'].values()))

    def test_materialized_pool_does_not_reduce_full_reserve(self):
        empty = m.projected(self.base)
        used = m.projected(self.base, m.POOL_BYTES-1)
        self.assertEqual(empty['values'], used['values'])

    def test_complete_build_arithmetic_and_five_independent_roots(self):
        result = m.future_build(self.base)
        for key, delta in zip(m.FIELDS, (727, 77, 1367, -1367)):
            self.assertEqual(result['values'][key], self.base['values'][key]+delta*m.MIB)
        self.assertEqual(result['values'][m.FIELDS[0]], 8021704922)
        self.assertEqual(result['values'][m.FIELDS[1]], 440401546)
        self.assertEqual(result['root_paths'][:205], self.base['root_paths'])
        self.assertEqual(len(result['root_paths']), 210)
        self.assertEqual(result['physical_envelopes'], m.PHYSICAL)
        self.assertEqual(result['source_envelopes'], m.SOURCE)
        self.assertEqual(result['external_implementation_and_tests_bytes'], m.MIB)
        self.assertEqual(result['independent_offline_pool_bytes'], m.MIB)
        self.assertTrue(all(result['proposed_gates'].values()))
        self.assertTrue(result['future_plan_and_transport_output_not_in_build_proposal'])

    def test_old_caps_cannot_admit_full_build(self):
        result = m.future_build(self.base, caps=m.CAPS)
        self.assertFalse(result['proposed_gates']['fresh'])
        self.assertFalse(result['proposed_gates']['source'])

    def test_no_proposal_grants_execution_or_build(self):
        for result in (m.projected(self.base), m.future_build(self.base)):
            for key in m.NOT_ADMITTED:
                self.assertIs(result[key], False)
            self.assertEqual(result['limits'], m.LIMITS)
            self.assertEqual(result['limits']['future_transport_attempts_authorized'], 0)

    def test_all_old_roots_required_without_duplicate_or_nested_roots(self):
        for roots in (self.base['root_paths'][:-1],
                      self.base['root_paths'][:-1]+[self.base['root_paths'][0]],
                      self.base['root_paths'][:-1]+[self.base['root_paths'][0]+'/child']):
            bad = deepcopy(self.base)
            bad['root_paths'] = roots
            with self.subTest(roots=len(roots)), self.assertRaises(ValueError):
                m.projected(bad)

    def test_future_slots_cannot_overlap_any_old_or_new_root(self):
        for name in (self.base['root_paths'][0], str(m.OUT/'nested'),
                     m.PATHS['build']+'/nested', '/new/../slot', '//new/slot', 'relative'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                m.future_build(self.base, dict(m.PATHS, export=name))

    def test_future_slots_existence_checked_without_writing(self):
        with patch.object(m.os.path, 'lexists', return_value=False):
            self.assertEqual(m.check_future_paths(), m.PATHS)
        with patch.object(m.os.path, 'lexists', return_value=True):
            with self.assertRaises(ValueError):
                m.check_future_paths()
        with self.assertRaises(ValueError):
            m.check_future_paths({})

    def test_caps_and_actual_pool_integer_boundaries(self):
        for value in (True, -1, 1.5, m.POOL_BYTES):
            with self.subTest(value=value), self.assertRaises(ValueError):
                m.projected(self.base, value)
        for caps in ({}, dict(m.PROPOSED, source_bytes=True),
                     dict(m.PROPOSED, fresh_bytes=m.CAPS['fresh_bytes']-1)):
            with self.subTest(caps=caps), self.assertRaises(ValueError):
                m.future_build(self.base, caps=caps)

    def test_old_failed_or_forged_gates_rejected(self):
        bad = deepcopy(self.base)
        bad['gates']['source'] = False
        with self.assertRaises(ValueError):
            m.projected(bad)
        for key in m.FIELDS[:2]:
            bad = deepcopy(self.base)
            cap = m.CAPS['fresh_bytes' if key == m.FIELDS[0] else 'source_bytes']
            bad['values'][key] = cap
            bad['forecast']['values'] = deepcopy(bad['values'])
            with self.subTest(key=key), self.assertRaises(ValueError):
                m.projected(bad)

    def test_offline_pool_gates_report_block_without_new_authority(self):
        bad = deepcopy(self.base)
        bad['values'][m.FIELDS[0]] = m.CAPS['fresh_bytes']-1
        bad['forecast']['values'] = deepcopy(bad['values'])
        result = m.projected(bad)
        self.assertFalse(result['gates']['fresh'])
        self.assertIn('fresh', result['budget_blocks'])
        with self.assertRaises(ValueError):
            m.future_build(bad)

    def test_full_pool_cannot_escape_existing_output_bound(self):
        bad = deepcopy(self.base)
        bad['values']['new_output_actual_bytes'] = m.OUTPUT_BOUND-m.POOL_BYTES
        bad['forecast']['values'] = deepcopy(bad['values'])
        self.assertFalse(m.projected(bad)['gates']['output'])

    def test_old_reservation_and_limit_policies_required(self):
        changes = dict(all_historical_reservations_retained=False,
                       dynamic_source_inventory_not_hidden=False,
                       execution_added_output_reserve_bytes=128*m.MIB,
                       native_seconds=21, rss_bytes=513*m.MIB, host_seconds=301,
                       threads=2, attempts=2, retries=1)
        for key, value in changes.items():
            bad = deepcopy(self.base)
            bad['policy'][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                m.projected(bad)


class SourceTests(SavedCase):
    def test_explicit_232_closure_preserves_every_old_pin(self):
        sources = {**self.base['source_pins'], **new_sources()}
        self.assertEqual(m.validate_source_union(self.base, sources, modules=[]), sources)
        self.assertEqual(len(sources), 232)
        for old in self.base['source_pins']:
            self.assertEqual(sources[old], self.base['source_pins'][old])

    def test_original_mixed_language_source_union_is_retained(self):
        old = self.base['source_pins']
        self.assertTrue(any(Path(name).suffix != '.py' for name in old))
        sources = {**old, **new_sources()}
        result = m.validate_source_union(self.base, sources, modules=[])
        self.assertEqual({name: result[name] for name in old}, old)

    def test_original_non_python_identity_cannot_change(self):
        old = self.base['source_pins']
        name = next(name for name in old if Path(name).suffix != '.py')
        sources = {**deepcopy(old), **new_sources()}
        sources[name]['identity'][1] += 1
        with self.assertRaises(ValueError):
            m.validate_source_union(self.base, sources, modules=[])

    def test_missing_extra_or_changed_sources_rejected(self):
        sources = {**self.base['source_pins'], **new_sources()}
        bad = deepcopy(sources)
        del bad[next(iter(new_sources()))]
        cases = [bad, dict(sources, **{str(m.ROOT/'unlisted.py'): source_pin(m.ROOT/'unlisted.py')})]
        bad = deepcopy(sources)
        bad[next(iter(self.base['source_pins']))]['size_bytes'] += 1
        cases.append(bad)
        for case in cases:
            with self.subTest(count=len(case)), self.assertRaises(ValueError):
                m.validate_source_union(self.base, case, modules=[])

    def test_undeclared_dynamic_project_import_rejected(self):
        sources = {**self.base['source_pins'], **new_sources()}
        declared = SimpleNamespace(__file__=next(iter(new_sources())))
        m.validate_source_union(self.base, sources, modules=[declared])
        with self.assertRaises(ValueError):
            m.validate_source_union(self.base, sources,
                                    modules=[SimpleNamespace(__file__=str(m.ROOT/'hidden.py'))])
        m.validate_source_union(self.base, sources,
                                modules=[SimpleNamespace(__file__='/usr/lib/example.py')])


class PoolTests(unittest.TestCase):
    def setUp(self):
        self.sources = new_sources()
        self.document = source_pin(m.DOC, m.DOC_BASE_BYTES+123)
        self.rows = {str(m.C/'BACKUP.tar.xz'): source_pin(m.C/'BACKUP.tar.xz', 2345)}

    def call(self, **kwargs):
        return m.pool_usage(self.sources, self.rows, self.document, **kwargs)

    def test_source_backup_document_tools_and_temporaries_counted(self):
        result = self.call(temporary_bytes=400, open_unlinked_bytes=500, prospective_bytes=600)
        self.assertEqual(result['current_bytes'], 6*101+2345+123+400+500)
        self.assertEqual(result['projected_bytes'], result['current_bytes']+600)
        self.assertEqual(result['remaining_bytes'], m.MIB-result['projected_bytes'])

    def test_strict_total_pool_boundary(self):
        remaining = m.MIB-self.call()['current_bytes']
        self.assertEqual(self.call(prospective_bytes=remaining-1)['remaining_bytes'], 1)
        with self.assertRaises(ValueError):
            self.call(prospective_bytes=remaining)

    def test_no_omitted_source_or_outside_evidence(self):
        del self.sources[next(iter(self.sources))]
        with self.assertRaises(ValueError):
            self.call()
        self.sources = new_sources()
        self.rows = {str(m.OUT/'unowned'): source_pin(m.OUT/'unowned')}
        with self.assertRaises(ValueError):
            self.call()

    def test_document_can_change_but_old_allocation_cannot_shrink(self):
        self.document['sha256'] = 'b'*64
        self.assertEqual(self.call()['document_growth_bytes'], 123)
        self.document['size_bytes'] = m.DOC_BASE_BYTES-1
        with self.assertRaises(ValueError):
            self.call()

    def test_no_negative_boolean_or_float_temp_accounting(self):
        for key in ('temporary_bytes', 'open_unlinked_bytes', 'prospective_bytes'):
            for value in (-1, True, 1.5):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    self.call(**{key: value})


if __name__ == '__main__':
    unittest.main()
