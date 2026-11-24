"""Small pure accounting regressions; no Host, subprocess, or runtime execution."""
import copy
import importlib.util
import pathlib
import tempfile
import unittest
from unittest.mock import patch

PATH=pathlib.Path(__file__).with_name('a1b2a3_upstream276_admission_resources.py')
spec=importlib.util.spec_from_file_location('admission_resources_test_target',PATH)
r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)

class AccountingTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=pathlib.Path(self.tmp.name).resolve()

    def file(self,name,value=b'x'):
        p=self.root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(value);return p

    def counts(self):
        names=('joint','extras','external','old_control','new_control','old_additional_code',
          'new_external_code','old_source','old_outside_source','old_additional_own_source',
          'new_own_source','current_binding_metadata','history','future_output')
        s={n:{'bytes':0} for n in names};s['filesystem']={'free_bytes':100*2**30};return s

    def test_all_original_reserves_and_two_controls_survive(self):
        s=self.counts();v,g=r.compute(s,unlinked=3,fresh_cap=2**31,source_cap=r.SOURCE_BOUND)
        self.assertEqual(v['projected_fresh_bytes'],3+2*r.OUTPUT_BOUND+r.SOURCE_BOUND+r.RECEIPT+2*r.CONTROL_BOUND+r.CLOSING)
        self.assertEqual(v['projected_source_bytes'],r.RECEIPT+2*r.CONTROL_BOUND+r.CLOSING)
        self.assertEqual(v['new_control_full_source_bytes'],r.CONTROL_BOUND)
        self.assertTrue(all(g.values()))

    def test_receipts_consume_reserved_control_without_duplicate_charge(self):
        s=self.counts();before=r.compute(s,unlinked=0,fresh_cap=2**31,source_cap=r.SOURCE_BOUND)[0]
        s['new_control']['bytes']=100;s['extras']['bytes']=100
        after=r.compute(s,unlinked=0,fresh_cap=2**31,source_cap=r.SOURCE_BOUND)[0]
        self.assertEqual(before['projected_fresh_bytes'],after['projected_fresh_bytes'])
        self.assertEqual(before['projected_source_bytes'],after['projected_source_bytes'])

    def test_budget_failures_are_results_not_authorization(self):
        s=self.counts();s['new_own_source']['bytes']=20*r.MIB;s['extras']['bytes']=3*2**30
        v,g=r.compute(s,unlinked=0,fresh_cap=2**31,source_cap=r.SOURCE_BOUND)
        self.assertFalse(g['fresh']);self.assertFalse(g['source'])
        _,equal=r.compute(s,unlinked=0,fresh_cap=v['projected_fresh_bytes'],source_cap=v['projected_source_bytes'])
        self.assertFalse(equal['fresh']);self.assertFalse(equal['source'])

    def test_invalid_control_cannot_be_hidden_in_reserve(self):
        s=self.counts();s['new_control']['bytes']=r.CONTROL_BOUND+1
        with self.assertRaises(r.Refusal):r.compute(s,unlinked=0,fresh_cap=2**31,source_cap=r.SOURCE_BOUND)

    def test_larger_source_cap_reserves_the_entire_extra_disk_amount(self):
        s=self.counts()
        original=r.compute(s,unlinked=0,fresh_cap=2**31,source_cap=r.SOURCE_BOUND)[0]
        expanded=r.compute(s,unlinked=0,fresh_cap=2**31,source_cap=11*r.MIB)[0]
        self.assertEqual(expanded['projected_fresh_bytes']-original['projected_fresh_bytes'],3*r.MIB)
        self.assertEqual(expanded['source_disk_reserve_bytes'],11*r.MIB)
        self.assertEqual(expanded['projected_source_bytes'],original['projected_source_bytes'])

    def test_current_binding_directory_adds_source_without_duplicate_physical_bytes(self):
        s=self.counts();s['extras']['bytes']=319517
        before=r.compute(s,unlinked=0,fresh_cap=2**31,source_cap=r.SOURCE_BOUND)[0]
        s['current_binding_metadata']['bytes']=319517
        after=r.compute(s,unlinked=0,fresh_cap=2**31,source_cap=r.SOURCE_BOUND)[0]
        self.assertEqual(after['projected_source_bytes']-before['projected_source_bytes'],319517)
        self.assertEqual(after['projected_fresh_bytes'],before['projected_fresh_bytes'])
        self.assertEqual(after['projected_history_bytes'],before['projected_history_bytes'])

    def test_duplicate_or_nested_roots_refused(self):
        for paths in ([self.root,self.root],[self.root,self.root/'child']):
            with self.assertRaises(r.Refusal):r.unique_roots(paths)

    def test_each_path_counted_even_same_bytes_and_backup_included(self):
        self.file('backup/package/a',b'123');self.file('backup/package/b',b'123');self.file('code',b'4')
        result=r.scan([self.root],lambda:None)
        self.assertEqual((result['bytes'],result['regular_files']),(7,3))

    def test_unknown_missing_and_symlink_root_refused(self):
        with self.assertRaises(r.Refusal):r.scan([self.root/'missing'],lambda:None)
        target=self.file('real');link=self.root/'link';link.symlink_to(target)
        with self.assertRaises(r.Refusal):r.scan([link],lambda:None)
        self.assertEqual(r.scan([self.root],lambda:None)['ignored_symlinks'],1)

    def test_hash_and_current7_checked(self):
        p=self.file('input',b'original');_,pin=r.read_pin(p,lambda:None)
        p.write_bytes(b'modified')
        with self.assertRaises(r.Refusal):r.read_pin(p,lambda:None,expected=pin)

    def test_only_two_fixed_recoveries_can_replace_missing_paths(self):
        with self.assertRaises(r.Refusal):
            r.external_mapping(['/private/tmp/not-authorized.py'],{'historical_temporary_recovery':{'rows':[]}},lambda:None)
        name=next(iter(r.RECOVERABLE));original=pathlib.Path('/private/tmp/spot-upstream279-saved-recovery-20261024')/name
        target=self.file('recovered/tmp-evidence/spot-upstream279-saved-recovery-20261024/'+name,b'exact')
        _,pin=r.read_pin(target,lambda:None);old=dict(pin,path=str(original),identity=[0]*7)
        row=dict(original_pin=old,recovered_pin=pin,status='EXACT_BYTES_RECOVERED_NEW_IDENTITY',old_path_remains_absent=True)
        data={'historical_temporary_recovery':{'rows':[row]}}
        with patch.object(r,'RECOVERY',self.root),patch.dict(r.RECOVERABLE,{name:(5,pin['sha256'])},clear=True):
            present,mapped=r.external_mapping([str(original)],data,lambda:None)
            self.assertEqual(present,[]);self.assertFalse(mapped[0]['duplicate_external_charge'])
            bad=copy.deepcopy(data);bad['historical_temporary_recovery']['rows'][0]['recovered_pin']['identity'][1]+=1
            with self.assertRaises(r.Refusal):r.external_mapping([str(original)],bad,lambda:None)

    def test_checkpoint_refusal_propagates(self):
        self.file('a')
        def stop():raise RuntimeError('budget')
        with self.assertRaisesRegex(RuntimeError,'budget'):r.scan([self.root],stop)

    def test_noninteger_or_lower_caps_rejected_before_filesystem(self):
        for value in (True,1,2.5):
            with self.assertRaises(r.Refusal):r.collect_evidence(fresh_cap_bytes=value)
        with self.assertRaises(r.Refusal):r.collect_evidence(source_cap_bytes=r.SOURCE_BOUND-1)

if __name__=='__main__':unittest.main()
