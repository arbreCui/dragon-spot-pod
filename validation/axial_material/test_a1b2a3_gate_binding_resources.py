"""Small pure fixtures for conserved Host-binding resources; no native jobs."""
from copy import deepcopy
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import a1b2a3_gate_binding_resources as m

WORK_DIRECTORY = None
REFUSAL = (RuntimeError, ValueError)


def budget(elapsed=1., peak=4096):
    return dict(elapsed_seconds=elapsed, peak_rss_bytes=peak, wall_cap_seconds=300,
                work_cap_seconds=290, rss_cap_bytes=512*m.MIB, threads=1, finalization_only=False)


def tool(value):
    return dict(calls=[dict(exit_code=0, output=json.dumps(value))])


class BindingResourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Read saved JSON only. Do not invoke a former dynamic 243-source gate.
        cls.base = json.loads(gzip.decompress(m.build.BASELINE.read_bytes()))
        cls.original = cls.base['source_pins']

    def sources(self):
        value = deepcopy(self.original)
        for name in m.NEW_SOURCE_NAMES:
            path = str(m.ROOT/name)
            value[path] = dict(path=path, size_bytes=10, sha256='a'*64)
        return value

    def report(self):
        original, sources = deepcopy(self.original), self.sources()
        full = deepcopy(self.base['full_report'])
        usage = m.build.zero_usage()
        fd, free = full['baseline_open_unlinked_bytes'], full['filesystem_free_bytes']
        projected = m.forecast(dict(full_report=full), usage, free, fd)
        document = dict(path=str(m.DOC), size_bytes=570007, sha256='b'*64)
        return dict(schema=m.SCHEMA, status='PASS_GATE_BINDING_RESOURCES_READONLY',
            owner_started=1., caps=dict(m.CAPS), limits=dict(m.LIMITS),
            baseline_pin=dict(path=str(m.build.BASELINE), sha256=m.BASELINE_SHA),
            original_source_pins=original, source_pins=sources,
            source_closure_sha256=m.digest(sources), historical_root_paths=full['root_paths'],
            root_paths=m.build.complete_roots(full['root_paths']), baseline_full_report=full,
            historical_root_snapshot_sha256=m.digest(self.base['root_snapshot']),
            role_usage=usage, current_free_bytes=free, current_open_unlinked_bytes=fd,
            fd_observation=dict(bytes=fd), forecast=projected, gates=projected['gates'],
            preparation_pool=dict(full_pool_bytes=16*m.MIB, full_source_pool_bytes=4*m.MIB,
                current_bytes=100000, current_source_bytes=90000, registered_native_binary_bytes=10000,
                document_growth_bytes=document['size_bytes']-m.build.proposal.DOC_BASE_BYTES),
            current_document_pin=document, historical_document=dict(
                both_original_versions_verified=True, current_document_is_runtime_dependency=False,
                build_closeout_pin=deepcopy(document)), evidence_pins={},
            external_source_bytes=40, external_reserved_bytes=m.MIB, external_added_reserve_bytes=0,
            all_210_roots_scanned=True, all_existing_reserves_retained=True, new_root_count=0,
            transport_started=False, initialization_started=False, production_build_started=False,
            execution_admitted=False, budget=budget())

    def test_exact_mixed_243_plus_four_sources(self):
        self.assertTrue(any(Path(name).suffix != '.py' for name in self.original))
        value = self.sources()
        self.assertEqual(len(m.validate_source_union(self.original, value, modules=[])), 247)
        self.assertEqual(set(value)-set(self.original), {str(m.ROOT/n) for n in m.NEW_SOURCE_NAMES})

    def test_frozen_source_changes_and_missing_or_foreign_source_refused(self):
        original_name = next(iter(self.original))
        for mutation in ('old', 'missing', 'foreign', 'path'):
            value = self.sources()
            if mutation == 'old': value[original_name]['sha256'] = '0'*64
            if mutation == 'missing': del value[str(m.ROOT/m.NEW_SOURCE_NAMES[0])]
            if mutation == 'foreign': value[str(m.ROOT/'extra.py')] = dict(path=str(m.ROOT/'extra.py'))
            if mutation == 'path': value[str(m.ROOT/m.NEW_SOURCE_NAMES[0])]['path'] = '/other.py'
            with self.subTest(mutation=mutation), self.assertRaises(REFUSAL):
                m.validate_source_shape(self.original, value)

    def test_explicit_dynamic_import_union(self):
        value = self.sources()
        known = SimpleNamespace(__file__=str(m.ROOT/m.NEW_SOURCE_NAMES[0]))
        self.assertEqual(m.validate_source_union(self.original, value, modules=[known]), value)
        unknown = SimpleNamespace(__file__=str(m.ROOT/'undeclared.py'))
        with self.assertRaises(REFUSAL): m.validate_source_union(self.original, value, modules=[unknown])

    def test_new_source_external_reserve_never_expands(self):
        value = self.sources(); value[str(m.ROOT/m.NEW_SOURCE_NAMES[0])]['size_bytes'] = m.MIB
        with self.assertRaises(REFUSAL): m.validate_source_shape(self.original, value)

    def test_full_210_root_forecast_and_original_caps(self):
        report = self.report()
        self.assertEqual(m.validate_resources(report), report)
        self.assertEqual(report['forecast']['projected_fresh_bytes'], 8038482138)
        self.assertEqual(report['forecast']['projected_source_bytes'], 444595850)
        self.assertEqual(m.CAPS['source_bytes']-report['forecast']['projected_source_bytes'], 374)
        self.assertEqual(report['root_paths'][:205], self.base['root_paths'])
        self.assertEqual(len(report['root_paths']), 210)
        self.assertEqual(report['forecast']['future_external_implementation_actual_credited_bytes'], 0)

    def test_materialized_roles_credit_free_once_and_fd_is_charged(self):
        full, usage = self.base['full_report'], m.build.zero_usage()
        before = m.forecast(self.base, usage, full['filesystem_free_bytes'], full['baseline_open_unlinked_bytes'])
        usage['backup'] = dict(bytes=100, source_bytes=100, files=1)
        after = m.forecast(self.base, usage, full['filesystem_free_bytes']-100,
                           full['baseline_open_unlinked_bytes'])
        for field in m.build.proposal.FIELDS: self.assertEqual(before[field], after[field])
        changed = m.forecast(self.base, usage, full['filesystem_free_bytes']-100,
                             full['baseline_open_unlinked_bytes']+77)
        self.assertEqual(changed['projected_fresh_bytes'], before['projected_fresh_bytes']+77)

    def test_root_removal_overlap_and_role_omission_refused(self):
        for roots in (self.base['root_paths'][:-1], self.base['root_paths'][:-1]+[self.base['root_paths'][0]]):
            with self.assertRaises(REFUSAL): m.build.complete_roots(roots)
        for role in m.build.RESOURCE_PATHS:
            usage = m.build.zero_usage(); del usage[role]
            with self.subTest(role=role), self.assertRaises(REFUSAL):
                m.forecast(self.base, usage, self.base['full_report']['filesystem_free_bytes'], 0)

    def test_saved_forecast_and_fd_tampering_refused(self):
        for field in ('forecast', 'fd_observation', 'baseline_pin', 'root_paths'):
            report = self.report()
            if field == 'forecast': report[field]['projected_source_bytes'] -= 1
            if field == 'fd_observation': report[field]['bytes'] += 1
            if field == 'baseline_pin': report[field]['sha256'] = '0'*64
            if field == 'root_paths': report[field] = report[field][:-1]
            with self.subTest(field=field), self.assertRaises(REFUSAL): m.validate_resources(report)

    def test_physical_source_and_document_pool_accounting(self):
        for field, value in (('current_source_bytes', 4*m.MIB), ('current_bytes', 16*m.MIB),
                             ('registered_native_binary_bytes', 9999), ('document_growth_bytes', 0)):
            report = self.report(); report['preparation_pool'][field] = value
            with self.subTest(field=field), self.assertRaises(REFUSAL): m.validate_resources(report)

    def test_document_can_grow_without_becoming_runtime_dependency(self):
        report = self.report()
        report['current_document_pin']['size_bytes'] += 100
        report['preparation_pool']['document_growth_bytes'] += 100
        report['preparation_pool']['current_source_bytes'] += 100
        report['preparation_pool']['current_bytes'] += 100
        self.assertEqual(m.validate_resources(report), report)
        report['historical_document']['current_document_is_runtime_dependency'] = True
        with self.assertRaises(REFUSAL): m.validate_resources(report)

    def test_readonly_action_flags_and_source_closure_match(self):
        for field in ('transport_started', 'initialization_started', 'production_build_started', 'execution_admitted'):
            report = self.report(); report[field] = True
            with self.subTest(field=field), self.assertRaises(REFUSAL): m.validate_resources(report)
        with self.assertRaises(REFUSAL): m.validate_resources(self.report(), source_pins={})

    def test_original_time_and_memory_limits_remain(self):
        for field, value in (('elapsed_seconds', 301.), ('peak_rss_bytes', 513*m.MIB), ('threads', 2)):
            report = self.report(); report['budget'][field] = value
            with self.subTest(field=field), self.assertRaises(REFUSAL): m.validate_resources(report)


class TerminalAndArchiveTests(unittest.TestCase):
    def closeout(self):
        report = dict(status='PASS_COMPLETE_BUILD_CANDIDATE_AND_BACKUP_NO_TRANSPORT', budget=budget())
        rp = dict(path=str(m.C/'CLOSEOUT.json.gz'), sha256=m.CLOSEOUT_SHA, size_bytes=20)
        end = dict(status=report['status'], closeout_pin=rp,
            closeout_retention_pin=dict(path=str(m.BACKUP/'CLOSEOUT_RETENTION.json.gz')),
            closeout_archive_pin=dict(path=str(m.BACKUP/'CLOSEOUT_SUPPLEMENT_20261101.tar.xz')),
            budget=budget(2., 8192), transport_started=False)
        return report, rp, end

    def test_real_closeout_named_pin_contract(self):
        report, rp, end = self.closeout()
        self.assertNotIn('report_pin', end)
        self.assertEqual(m.validate_closeout_terminal(tool(end), report, rp), end)
        bad = deepcopy(end); bad['report_pin'] = bad.pop('closeout_pin')
        with self.assertRaises(REFUSAL): m.validate_closeout_terminal(tool(bad), report, rp)

    def test_terminal_false_exit_session_duplicate_json_and_stale_budget_refused(self):
        report, rp, end = self.closeout()
        for kind in ('false', 'session', 'duplicate', 'budget', 'missing', 'transport'):
            value = deepcopy(end); wrapped = tool(value)
            if kind == 'false': wrapped['calls'][0]['exit_code'] = False
            if kind == 'session': wrapped['calls'][0]['session_id'] = 123
            if kind == 'duplicate': wrapped['calls'][0]['output'] += '\n'+json.dumps(value)
            if kind == 'budget': value['budget']['elapsed_seconds'] = .5; wrapped = tool(value)
            if kind == 'missing': del value['closeout_archive_pin']; wrapped = tool(value)
            if kind == 'transport': value['transport_started'] = True; wrapped = tool(value)
            with self.subTest(kind=kind), self.assertRaises(REFUSAL):
                m.validate_closeout_terminal(wrapped, report, rp)

    def archive(self, folder, bodies, *, symlink=False):
        path = Path(folder)/'documents.tar.xz'
        with tarfile.open(path, 'w:xz') as archive:
            for body in bodies:
                row = tarfile.TarInfo('INPUTS_AND_RESULTS.md')
                if symlink: row.type = tarfile.SYMTYPE; row.linkname = '/other'
                else: row.size = len(body)
                archive.addfile(row, None if symlink else io.BytesIO(body))
        return m.pin(path)

    def test_archive_checks_original_bytes_without_live_document_pin(self):
        body = b'old exact document\n'
        expected = dict(path=str(m.DOC), size_bytes=len(body), sha256=hashlib.sha256(body).hexdigest())
        with tempfile.TemporaryDirectory(dir=WORK_DIRECTORY) as folder:
            row = m.archive_document(self.archive(folder, [body]), expected)
        self.assertEqual(row, dict(size_bytes=len(body), sha256=expected['sha256']))

    def test_duplicate_wrong_bytes_and_symlink_archive_members_refused(self):
        body = b'old'; expected = dict(size_bytes=3, sha256=hashlib.sha256(body).hexdigest())
        for bodies, symlink in (([body, body], False), ([b'new'], False), ([body], True)):
            with tempfile.TemporaryDirectory(dir=WORK_DIRECTORY) as folder, self.assertRaises(REFUSAL):
                m.archive_document(self.archive(folder, bodies, symlink=symlink), expected)

    def test_publish_is_flat_new_namespace_and_delegates_reserved_closeout_slot(self):
        with patch.object(m.build, 'publish', return_value={'sentinel': True}) as publish:
            self.assertEqual(m.publish(m.C/'HOST_BINDING_TEST.json.gz', {}), {'sentinel': True})
            publish.assert_called_once()
            self.assertEqual(m.publish(m.C/'HOST_BINDING.json.gz', {}), {'sentinel': True})
            for path in (m.C/'CLOSEOUT.json.gz', m.BACKUP/'HOST_BINDING_TEST.json.gz',
                         m.C/'nested/HOST_BINDING_TEST.json.gz', m.C/'HOST_BINDINGevil.json.gz'):
                with self.subTest(path=path), self.assertRaises(REFUSAL): m.publish(path, {})
        self.assertEqual(m.build.NORMAL_CONTROL_LIMIT_BYTES, 5*m.MIB-m.FINAL_RESERVE_BYTES)


if __name__ == '__main__':
    unittest.main()
