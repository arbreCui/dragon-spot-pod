import copy
from pathlib import Path
import unittest
from unittest import mock
import tempfile
import a1b2a3_prefix_forward_resources as adapter
import a1b2a3_prefix_execution_resources as old
from a1b2a3_identity_recertification import Refusal
from a1b2a3_prefix_forward_runner import strict_pin


class NativeAccountingTests(unittest.TestCase):
    def setUp(self):
        self.base = dict(implementation_source_inventory_complete=True,
            root_paths=[str(old.ROOT/'validation/artifacts'/('fixture-'+str(i))) for i in range(182)],
            new_source_pins={}, values=dict(projected_fresh_bytes=1,projected_source_bytes=1,
                projected_history_bytes=1,projected_free_after_reserves_bytes=10**15,
                future_output_bytes=1,admission_control_current_bytes=1))
        self.name = str(old.ROOT/'runtime/a1b2a3/native_fixture.f90')
        self.pin = dict(path=self.name,size_bytes=100,sha256='a'*64)

    def result(self): return adapter.extend(self.base,{self.name:self.pin},root=old.ROOT)
    def test_new_native_source_charged_to_all_payloads(self):
        r=self.result()
        for key in ('projected_fresh_bytes','projected_history_bytes'):
            self.assertEqual(r['values'][key],101)
        self.assertEqual(r['values']['projected_source_bytes'],101+1024*1024+512*1024)
        self.assertEqual(r['values']['projected_free_after_reserves_bytes'],10**15)
        self.assertFalse(r['complete_runtime_build_admitted'])
    def test_existing_native_source_verified_not_double_charged(self):
        self.base['new_source_pins'][self.name]=dict(self.pin)
        self.assertEqual(self.result()['additional_native_source_bytes'],0)
    def test_old_native_identity_change_refused(self):
        self.base['new_source_pins'][self.name]={**self.pin,'sha256':'b'*64}
        with self.assertRaises(Refusal): self.result()
    def test_source_cap_is_checked_after_extension(self):
        self.base['values']['projected_source_bytes']=old.CAPS['source_cap_bytes']-50
        self.assertFalse(self.result()['gates']['source'])
    def test_disk_cap_is_checked_after_extension(self):
        self.base['values']['projected_fresh_bytes']=old.CAPS['fresh_cap_bytes']-50
        self.assertFalse(self.result()['gates']['fresh'])
    def test_missing_historical_root_refused(self):
        self.base['root_paths'].pop()
        with self.assertRaises(Refusal): self.result()
    def test_artifact_envelope_source_refused(self):
        self.name=str(Path(self.base['root_paths'][0])/'unaccounted.f90')
        self.pin['path']=self.name
        with self.assertRaises(Refusal): self.result()
    def test_python_interface_cannot_be_hidden_in_native_extension(self):
        self.name=self.name[:-4]+'.py';self.pin['path']=self.name
        with self.assertRaises(Refusal): self.result()
    def test_extension_does_not_mutate_frozen_base(self):
        saved=copy.deepcopy(self.base);self.result();self.assertEqual(self.base,saved)


class SharedPoolTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(prefix='pf-source-pool-test-')
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.patch=mock.patch.object(old,'OUT',self.root);self.patch.start();self.addCleanup(self.patch.stop)
        self.evidence=self.root/'PREFIX_FORWARD_NATIVE_OLD';self.evidence.mkdir()
        self.old_work=self.root/'PREFIX_FORWARD_NATIVE_OLD_WORK';self.old_work.mkdir()
        self.work=self.root/'PREFIX_FORWARD_NATIVE_CURRENT_WORK';self.work.mkdir()
        (self.evidence/'saved').write_bytes(b'e'*13)
        (self.old_work/'unknown.scratch').write_bytes(b'x'*17)
        (self.work/'driver.f90').write_bytes(b's'*23)
    def test_old_failed_work_and_unknown_scratch_are_counted(self):
        self.assertEqual(adapter.envelope_usage(self.work),
            dict(candidate_evidence_bytes=13,generated_source_bytes=40))
    def test_current_work_is_not_double_counted(self):
        self.assertEqual(adapter.envelope_usage(),adapter.envelope_usage(self.work))
    def test_shared_peak_refuses_even_when_each_component_is_smaller(self):
        with mock.patch.object(adapter,'SOURCE_EVIDENCE_BOUND',53):
            with self.assertRaises(Refusal): adapter.envelope_usage(self.work)
    def test_unknown_open_unlinked_is_source_payload(self):
        self.assertEqual(adapter.envelope_usage(self.work,open_unlinked_bytes=11)['generated_source_bytes'],51)
    def test_only_pinned_binary_products_are_exempt(self):
        binary=self.work/'known.o';binary.write_bytes(b'\xcf\xfa\xed\xfe'+b'x'*20)
        self.assertEqual(adapter.envelope_usage(self.work)['generated_source_bytes'],64)
        self.assertEqual(adapter.envelope_usage(self.work,products={binary:strict_pin(binary)})['generated_source_bytes'],40)
        fake=self.work/'fake.o';fake.write_bytes(b'plain data')
        with self.assertRaises(Refusal): adapter.envelope_usage(self.work,products={fake:strict_pin(fake)})
