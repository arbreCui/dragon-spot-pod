"""Small PLAN accounting fixtures; no collector, compiler, or transport jobs."""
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

import a1b2a3_gate_plan_resources as m

WORK_DIRECTORY = None
REFUSAL = (RuntimeError,ValueError)


def budget(elapsed=1.,peak=4096):
    return dict(elapsed_seconds=elapsed,peak_rss_bytes=peak,wall_cap_seconds=300,
        work_cap_seconds=290,rss_cap_bytes=512*m.MIB,threads=1,finalization_only=False)


def terminal(value):
    return dict(calls=[dict(exit_code=0,output=json.dumps(value))])


class ResourceContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.closed = json.loads(gzip.decompress((m.previous.C/'HOST_BINDING_CLOSEOUT.json.gz').read_bytes()))
        cls.original = cls.closed['full_resources']['source_pins']
        cls.clean = cls.closed['full_resources']

    def sources(self):
        value = deepcopy(self.original)
        for name in m.NEW_SOURCE_NAMES:
            path = str(m.ROOT/name); value[path] = dict(path=path,size_bytes=10,sha256='a'*64)
        return value

    def base(self):
        return dict(root_paths=self.clean['root_paths'],values={k:self.clean['forecast'][k] for k in m.FIELDS},
            current_open_unlinked_bytes=0,all_existing_reserves_retained=True,old_output_reserves_reused=False)

    def usage(self):
        return dict(control_bytes=0,backup_bytes=0,output_bytes=0)

    def clean_fixture(self):
        report = deepcopy(self.clean)
        bp = deepcopy(self.closed['binding_pin'])
        check = dict(status='PASS_GATE_HOST_BINDING_RECHECK',source_files=247,compiled_source_files=243,
            transport_started=False,execution_admitted=False,new_plan_created=False)
        report.update(clean_binding_pin=bp,clean_binding_check=check,budget=budget())
        rp = dict(path=str(m.CLEAN_REPORT),size_bytes=100,sha256='b'*64)
        end = dict(status=m.CLEAN_STATUS,report_pin=rp,binding_pin=bp,check=check,source_count=247,root_count=210,
                   budget=budget(2.,8192))
        basis = dict(source_pins=self.original,document_pin=report['current_document_pin'])
        return report,rp,end,basis

    def test_explicit_247_plus_six_mixed_language_union(self):
        self.assertTrue(any(Path(n).suffix != '.py' for n in self.original))
        value = self.sources()
        self.assertEqual(m.validate_sources(value,self.original),60)
        self.assertEqual(len(value),253)
        self.assertEqual(set(value)-set(self.original),{str(m.ROOT/n) for n in m.NEW_SOURCE_NAMES})

    def test_old_pin_drift_missing_new_file_and_foreign_file_refused(self):
        for mutation in ('old','missing','foreign','path','size'):
            value = self.sources(); new = str(m.ROOT/m.NEW_SOURCE_NAMES[0])
            if mutation == 'old': value[next(iter(self.original))]['sha256'] = '0'*64
            if mutation == 'missing': del value[new]
            if mutation == 'foreign': value['/foreign.py'] = dict(path='/foreign.py',size_bytes=1)
            if mutation == 'path': value[new]['path'] = '/foreign.py'
            if mutation == 'size': value[new]['size_bytes'] = m.EXTERNAL_SOURCE_BOUND
            with self.subTest(mutation=mutation),self.assertRaises(REFUSAL): m.validate_sources(value,self.original)

    def test_dynamic_imports_are_explicit_and_not_hidden(self):
        sources = self.sources()
        m.dynamic_sources(sources,[SimpleNamespace(__file__=str(m.ROOT/m.NEW_SOURCE_NAMES[0]))])
        with self.assertRaises(REFUSAL):
            m.dynamic_sources(sources,[SimpleNamespace(__file__=str(m.ROOT/'undeclared.py'))])

    def test_210_roots_plus_three_unique_new_roots(self):
        values = m.roots(self.clean['root_paths'])
        self.assertEqual(values[:210],self.clean['root_paths'])
        self.assertEqual(len(values),213)
        self.assertEqual(set(values[210:]),set(m.PATHS.values()))
        for old in (self.clean['root_paths'][:-1],self.clean['root_paths'][:-1]+[self.clean['root_paths'][0]]):
            with self.assertRaises(REFUSAL): m.roots(old)
        with patch.object(m,'PATHS',dict(m.PATHS,backup=self.clean['root_paths'][0]+'/nested')):
            with self.assertRaises(REFUSAL): m.roots(self.clean['root_paths'])

    def test_exact_complete_budget_caps_and_output_reservation(self):
        result = m.forecast(self.base(),self.usage(),60)
        self.assertEqual(result['values']['projected_fresh_bytes'],8184758490)
        self.assertEqual(result['values']['projected_source_bytes'],450363018)
        self.assertEqual(m.CAPS,dict(fresh_bytes=8187281408,source_bytes=450887680))
        self.assertEqual(result['role_physical_reserve_bytes'],139984896)
        self.assertEqual(result['role_source_reserve_bytes'],5767168)
        self.assertEqual(result['additional_source_disk_reserve_bytes'],6*m.MIB)
        self.assertEqual(result['additional_fresh_cap_history_free_reserve_bytes'],128*m.MIB)
        self.assertEqual(result['future_output_reserve_bytes'],128*m.MIB)
        self.assertTrue(all(result['gates'].values()))

    def test_preparation_does_not_refund_future_output_or_old_reserves(self):
        before = m.forecast(self.base(),self.usage(),60,include_future_output=False)
        after = m.forecast(self.base(),self.usage(),60,include_future_output=True)
        self.assertEqual(before['values'],after['values'])
        self.assertEqual(before['future_output_reserve_bytes'],128*m.MIB)
        self.assertFalse(before['old_output_reserves_reused'])
        self.assertFalse(before['old_build_slots_reused'])
        self.assertFalse(before['execution_admitted'])

    def test_free_space_materialization_credit_exactly_once(self):
        base = self.base(); usage = self.usage()
        before = m.forecast(base,usage,60)
        usage['control_bytes'] = 100; base['values'][m.FIELDS[3]] -= 100
        after = m.forecast(base,usage,60)
        self.assertEqual(before['values'],after['values'])
        base['values'][m.FIELDS[0]] += 17; base['current_open_unlinked_bytes'] = 17
        changed = m.forecast(base,usage,60)
        self.assertEqual(changed['values'][m.FIELDS[0]],before['values'][m.FIELDS[0]]+17)

    def test_new_output_or_shrunk_caps_or_external_overflow_refused(self):
        usage = self.usage(); usage['output_bytes'] = 1
        with self.assertRaises(REFUSAL): m.forecast(self.base(),usage,60)
        with self.assertRaises(REFUSAL): m.forecast(self.base(),self.usage(),m.EXTERNAL_SOURCE_BOUND)
        with self.assertRaises(REFUSAL):
            m.forecast(self.base(),self.usage(),60,proposed_caps=dict(m.CAPS,source_bytes=424*m.MIB))
        base = self.base(); base['current_open_unlinked_bytes'] = m.EXTERNAL_SOURCE_BOUND
        with self.assertRaises(REFUSAL): m.forecast(base,self.usage(),60)

    def test_all_current_role_limits_are_strict(self):
        for name,cap in (('control_bytes',m.CONTROL_BOUND),('backup_bytes',m.BACKUP_BOUND)):
            value = self.usage(); value[name] = cap
            with self.subTest(name=name),self.assertRaises(REFUSAL): m.validate_usage(value)
        value = self.usage(); value['control_bytes'] = False
        with self.assertRaises(REFUSAL): m.validate_usage(value)

    def test_clean247_report_and_actual_terminal_match(self):
        report,rp,end,basis = self.clean_fixture()
        self.assertEqual(m.validate_clean_audit(report,rp,terminal(end),basis),end)

    def test_clean_terminal_rejects_wrong_source_binding_status_and_budget(self):
        report,rp,end,basis = self.clean_fixture()
        for mutation in ('source','root','binding','status','budget','check'):
            bad = deepcopy(end)
            if mutation == 'source': bad['source_count'] = 253
            if mutation == 'root': bad['root_count'] = 213
            if mutation == 'binding': bad['binding_pin']['sha256'] = '0'*64
            if mutation == 'status': bad['status'] = 'PASS'
            if mutation == 'budget': bad['budget']['elapsed_seconds'] = .5
            if mutation == 'check': bad['check']['transport_started'] = True
            with self.subTest(mutation=mutation),self.assertRaises(REFUSAL):
                m.validate_clean_audit(report,rp,terminal(bad),basis)

    def test_clean_terminal_false_exit_session_and_duplicate_json_refused(self):
        report,rp,end,basis = self.clean_fixture()
        for mutation in ('false','session','duplicate'):
            actual = terminal(end)
            if mutation == 'false': actual['calls'][0]['exit_code'] = False
            if mutation == 'session': actual['calls'][0]['session_id'] = 1
            if mutation == 'duplicate': actual['calls'][0]['output'] += '\n'+json.dumps(end)
            with self.subTest(mutation=mutation),self.assertRaises(REFUSAL):
                m.validate_clean_audit(report,rp,actual,basis)

    def test_new_document_growth_starts_at_latest_restored_revision(self):
        current = dict(path=str(m.DOC),size_bytes=m.DOC_BASE_BYTES+123,sha256='c'*64)
        with patch.object(m,'pin',return_value=current):
            value = m.document_accounting(); self.assertEqual(value['growth_bytes'],123)
            self.assertTrue(value['old_revision_retained_in_pinned_archive'])
        current['size_bytes'] = m.DOC_BASE_BYTES-1
        with patch.object(m,'pin',return_value=current),self.assertRaises(REFUSAL): m.document_accounting()


class SmallFilesystemTests(unittest.TestCase):
    def test_new_root_links_and_unexpected_output_are_refused(self):
        with tempfile.TemporaryDirectory(dir=WORK_DIRECTORY) as folder:
            root = Path(folder); ordinary = root/'a'; ordinary.write_bytes(b'a')
            self.assertEqual(len(m.inventory(root,1024)),1)
            with self.assertRaises(REFUSAL): m.inventory(root,1024,require_absent=True)
            link = root/'link'; link.symlink_to(ordinary)
            try:
                with self.assertRaises(REFUSAL): m.inventory(root,1024)
            finally:
                link.unlink()

    def delta(self, folder):
        original = b'old paragraph\nretained\n'
        restored = b'new paragraph\nretained\nappended\n'
        archive = Path(folder)/'base.tar.xz'
        with tarfile.open(archive,'w:xz') as stream:
            row = tarfile.TarInfo('INPUTS_AND_RESULTS.md'); row.size = len(original)
            stream.addfile(row,io.BytesIO(original))
        value = dict(base_archive_pin=m.pin(archive),base_archive_member='INPUTS_AND_RESULTS.md',
            old_document_pin=dict(size_bytes=len(original),sha256=hashlib.sha256(original).hexdigest()),
            new_document_pin=dict(size_bytes=len(restored),sha256=hashlib.sha256(restored).hexdigest()),
            algorithm='UTF8 replace old_paragraph exactly once; strip terminal LF only; append LF and append_text; encode UTF8',
            old_paragraph='old paragraph',new_paragraph='new paragraph',append_text='appended\n')
        return value,restored

    def test_original_document_and_exact_delta_restore(self):
        with tempfile.TemporaryDirectory(dir=WORK_DIRECTORY) as folder:
            delta,restored = self.delta(folder)
            with patch.object(m,'DOC_BASE_BYTES',len(restored)),patch.object(m,'DOC_BASE_SHA',hashlib.sha256(restored).hexdigest()):
                self.assertEqual(m.restore_document(delta),delta['new_document_pin'])
                delta['append_text'] = 'wrong\n'
                with self.assertRaises(REFUSAL): m.restore_document(delta)

    def test_document_reconstruction_rejects_missing_old_paragraph(self):
        with tempfile.TemporaryDirectory(dir=WORK_DIRECTORY) as folder:
            delta,_ = self.delta(folder); delta['old_paragraph'] = 'not present'
            with self.assertRaises(REFUSAL): m.restore_document(delta)

    def test_publication_is_exclusive_flat_atomic_and_reserved(self):
        with tempfile.TemporaryDirectory(dir=WORK_DIRECTORY) as folder:
            root = Path(folder)
            with patch.object(m,'C',root),patch.object(m,'draft_pool_check',return_value={}) as gate:
                result = m.publish('RESULT.json.gz',dict(ok=True))
                self.assertEqual(m.read(result['path'])[0],dict(ok=True))
                self.assertEqual(gate.call_count,2)
                with self.assertRaises(REFUSAL): m.publish('RESULT.json.gz',dict(ok=False))
                with self.assertRaises(REFUSAL): m.publish(root/'nested/RESULT.json.gz',{})
            self.assertEqual(m.NORMAL_CONTROL_LIMIT_BYTES,3*m.MIB-128*1024)

    def test_publish_does_not_create_scope(self):
        with tempfile.TemporaryDirectory(dir=WORK_DIRECTORY) as folder:
            missing = Path(folder)/'missing'
            with patch.object(m,'C',missing),self.assertRaises(REFUSAL): m.publish('RESULT.json.gz',{})
            self.assertFalse(missing.exists())


if __name__ == '__main__':
    unittest.main()
