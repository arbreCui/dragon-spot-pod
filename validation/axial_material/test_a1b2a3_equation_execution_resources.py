"""Pure ledger and mocked FD coverage; one same-process FD inspection test."""
import ctypes
import errno
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch

import a1b2a3_equation_execution_resources as r


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.base=dict(projected_fresh_bytes=3_600_000_000,projected_source_bytes=10_000_000,
            projected_history_bytes=45_000_000_000,projected_free_after_reserves_bytes=90_000_000_000,
            source_disk_reserve_bytes=16*2**20,additional_source_disk_reserve_bytes=8*2**20)

    def extend(self,output=0,control=1000,inside=0):
        return r.extend_ledger(self.base,equation_root_bytes=3_000_000+output,
            equation_control_bytes=1_000_000,admission_control_bytes=control,
            output_bytes=output,inside_source_bytes=inside)

    def full(self):
        return dict(schema='A1B2A3_EQUATION_EXECUTION_RESOURCE_AUDIT_V1',values=self.extend(),
            filesystem_free_bytes=100_000_000_000,baseline_open_unlinked_bytes=100)

    def test_output_actual_and_remaining_conserve_existing_full_bound(self):
        empty=self.extend(); populated=self.extend(36_524_992)
        for key in ('projected_fresh_bytes','projected_source_bytes','projected_history_bytes'):
            self.assertEqual(empty[key],populated[key])
        self.assertEqual(populated['future_output_bytes']+populated['equation_output_remaining_bytes'],128*2**20)
        self.assertEqual(populated['additional_future_output_bytes'],128*2**20)
        self.assertEqual(populated['execution_added_future_output_bytes'],0)
        self.assertEqual(populated['execution_added_control_reserve_bytes'],0)

    def test_new_control_is_one_existing_complete_envelope(self):
        empty=self.extend(control=0); populated=self.extend(control=1_500_000)
        for key in ('projected_fresh_bytes','projected_source_bytes','projected_history_bytes'):
            self.assertEqual(empty[key],populated[key])
        self.assertEqual(populated['admission_control_current_bytes']+populated['admission_control_remaining_bytes'],2**21)

    def test_initial_equivalent_to_previous_unchanged_accounting(self):
        previous=r.prior.equation.extend_ledger(self.base,3_000_000,1_000_000)
        previous=r.prior.add_admission_control(previous,1000)
        current=self.extend()
        for key in ('projected_fresh_bytes','projected_source_bytes','projected_history_bytes','projected_free_after_reserves_bytes'):
            self.assertEqual(previous[key],current[key])

    def test_original_source_disk_reserve_not_released(self):
        result=self.extend(100000)
        self.assertEqual(result['source_disk_reserve_bytes'],16*2**20)
        self.assertEqual(result['additional_source_disk_reserve_bytes'],8*2**20)
        self.assertEqual(result['projected_source_bytes'],self.base['projected_source_bytes']+2*2**21)

    def test_inside_physical_root_source_still_adds_own_source(self):
        plain=self.extend(); more=self.extend(inside=8192)
        self.assertEqual(plain['projected_fresh_bytes'],more['projected_fresh_bytes'])
        self.assertEqual(more['projected_source_bytes']-plain['projected_source_bytes'],8192)

    def test_bool_negative_and_omitted_output_bytes_refused(self):
        for output in (-1,True,128*2**20+1):
            with self.subTest(output=output),self.assertRaises(RuntimeError): self.extend(output)
        with self.assertRaises(RuntimeError):
            r.extend_ledger(self.base,equation_root_bytes=3,equation_control_bytes=2,
                admission_control_bytes=0,output_bytes=2)

    def test_exact_current_caps_no_implicit_increase(self):
        for fresh,source in ((True,16*2**20),(7*2**29,True),(4*2**30,16*2**20),(7*2**29,17*2**20)):
            with self.subTest(fresh=fresh,source=source),self.assertRaises(RuntimeError): r.exact_caps(fresh,source)

    def test_present_output_strict_bound_and_before_output_zero(self):
        for amount in (0,1,128*2**20-1,128*2**20):
            result=self.extend(amount)
            self.assertEqual(r.gates_for(result,'before-output')['output'],amount==0)
            self.assertEqual(r.gates_for(result,'output-present')['output'],amount<128*2**20)
        with self.assertRaises(RuntimeError): r.gates_for(self.extend(),'anything')

    def test_light_consumed_output_and_control_do_not_add_disk_twice(self):
        full=self.full(); output=36_524_992; control=12000; consumed=output+control-1000
        light=r.light_usage(full,output_bytes=output,control_bytes=control,
            filesystem_free_bytes=full['filesystem_free_bytes']-consumed,open_unlinked_bytes=100,log_bytes=4096)
        for key in ('projected_fresh_bytes','projected_source_bytes','projected_history_bytes','projected_free_after_reserves_bytes'):
            self.assertEqual(light['values'][key],full['values'][key])
        self.assertFalse(light['historical_roots_rescanned']); self.assertFalse(light['source_pins_checked_here'])

    def test_light_open_unlinked_growth_is_charged(self):
        full=self.full()
        light=r.light_usage(full,output_bytes=0,control_bytes=1000,
            filesystem_free_bytes=full['filesystem_free_bytes'],open_unlinked_bytes=4096,log_bytes=0)
        self.assertEqual(light['values']['projected_fresh_bytes'],full['values']['projected_fresh_bytes']+3996)

    def test_light_does_not_default_unlinked_to_zero(self):
        with self.assertRaises(TypeError):
            r.light_usage(self.full(),output_bytes=0,control_bytes=1000,filesystem_free_bytes=100000000000,log_bytes=0)

    def test_light_output_control_log_limits(self):
        full=self.full()
        got=r.light_usage(full,output_bytes=128*2**20,control_bytes=2**21,
            filesystem_free_bytes=100000000000,open_unlinked_bytes=0,log_bytes=32*2**20)
        self.assertFalse(got['gates']['output']);self.assertFalse(got['gates']['control']);self.assertFalse(got['gates']['log'])

    def test_light_external_disk_pressure_still_enforced(self):
        full=self.full()
        got=r.light_usage(full,output_bytes=0,control_bytes=1000,
            filesystem_free_bytes=0,open_unlinked_bytes=100,log_bytes=0)
        self.assertFalse(got['gates']['free'])

    def test_fixed_ten_new_sources_and_missing_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve(); folder=root/'validation/axial_material';folder.mkdir(parents=True)
            for name in r.EXPECTED_NAMES[:-1]: (folder/name).write_text('# fixture\n')
            with patch.object(r,'ROOT',root),patch.object(r.prior,'source_inventory',side_effect=lambda p:(sorted(p),[])):
                sources,missing=r.source_inventory(())
            self.assertEqual(len(sources),9);self.assertEqual(missing,[str(folder/r.EXPECTED_NAMES[-1])])

    def test_before_output_and_output_present_phase(self):
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp).resolve()/'out'
            with patch.object(r,'OUT',output):
                r.output_phase('before-output')
                with self.assertRaises(RuntimeError):r.output_phase('output-present')
                output.mkdir();r.output_phase('output-present')
                with self.assertRaises(RuntimeError):r.output_phase('before-output')


class FakeProc:
    def __init__(self,records=None):
        self.records=records or {101:{5:(10,20,4096,0,stat.S_IFREG|0o600)},102:{8:(10,20,8192,0,stat.S_IFREG|0o600)}}
        self.denied=False;self.changed=False;self.identity_reads={};self.vnode_errno=None;self.uid=None;self.table_bad=False

    def proc_pidinfo(self,pid,flavor,arg,buffer,size):
        if self.denied or pid not in self.records:
            ctypes.set_errno(errno.EPERM);return 0
        if flavor==3:
            data=buffer._obj;data.pid=pid;data.ppid=100;data.uid=os.geteuid() if self.uid is None else self.uid
            data.ruid=os.getuid();data.start_sec=1234
            self.identity_reads[pid]=self.identity_reads.get(pid,0)+1
            data.start_usec=2 if self.changed and self.identity_reads[pid]>1 else 1
            return ctypes.sizeof(data)
        rows=sorted(self.records[pid])
        for i,fd in enumerate(rows):buffer[i].fd=fd;buffer[i].kind=1
        return 7 if self.table_bad else len(rows)*8

    def proc_pidfdinfo(self,pid,fd,flavor,buffer,size):
        if self.vnode_errno is not None:
            ctypes.set_errno(self.vnode_errno);return 0
        dev,ino,size,nlink,mode=self.records[pid][fd]
        data=buffer._obj.vstat;data.dev=dev;data.ino=ino;data.size=size;data.nlink=nlink;data.mode=mode
        return ctypes.sizeof(buffer._obj)


class DescriptorTests(unittest.TestCase):
    def observe(self,fake=None,pids=(101,102)):
        with patch.object(r,'libproc',return_value=fake or FakeProc()):return r.owned_open_unlinked(pids,lambda:None)

    def test_shared_inode_charged_once_at_maximum_size(self):
        result=self.observe();self.assertEqual(result['bytes'],8192);self.assertEqual(result['files'],1)
        self.assertEqual(result['pids'],[101,102]);self.assertTrue(result['permission_verified'])

    def test_distinct_devices_and_inodes_not_deduplicated(self):
        fake=FakeProc({101:{3:(1,7,100,0,stat.S_IFREG),4:(2,7,200,0,stat.S_IFREG),5:(1,8,300,0,stat.S_IFREG)}})
        self.assertEqual(self.observe(fake,(101,))['bytes'],600)

    def test_linked_and_non_regular_files_not_unlinked_debt(self):
        fake=FakeProc({101:{3:(1,7,100,1,stat.S_IFREG),4:(2,7,200,0,stat.S_IFCHR)}})
        self.assertEqual(self.observe(fake,(101,))['bytes'],0)

    def test_unreadable_pid_not_zero(self):
        fake=FakeProc();fake.denied=True
        with self.assertRaises(RuntimeError):self.observe(fake)

    def test_reused_pid_identity_refused(self):
        fake=FakeProc();fake.changed=True
        with self.assertRaises(RuntimeError):self.observe(fake)

    def test_other_uid_refused(self):
        fake=FakeProc();fake.uid=os.geteuid()+1
        with self.assertRaises(RuntimeError):self.observe(fake)

    def test_unreadable_vnode_and_still_present_closed_fd_refused(self):
        for error in (errno.EPERM,errno.EBADF):
            fake=FakeProc();fake.vnode_errno=error
            with self.subTest(error=error),self.assertRaises(RuntimeError):self.observe(fake)

    def test_partial_descriptor_table_refused(self):
        fake=FakeProc();fake.table_bad=True
        with self.assertRaises(RuntimeError):self.observe(fake)

    def test_new_fd_during_observation_is_included_after_stabilization(self):
        fake=FakeProc({101:{5:(1,1,100,0,stat.S_IFREG),6:(1,2,200,0,stat.S_IFREG)}})
        tables=[[(5,1)],[(6,1)],[(6,1)],[(6,1)]]
        with patch.object(r,'libproc',return_value=fake),patch.object(r,'_fds',side_effect=tables):
            result=r.owned_open_unlinked((101,),lambda:None)
        self.assertEqual(result['bytes'],300)

    def test_observed_closed_fd_must_disappear_then_table_stabilize(self):
        fake=FakeProc({101:{5:(1,1,100,0,stat.S_IFREG)}});fake.vnode_errno=errno.EBADF
        tables=[[(5,1)],[],[],[]]
        with patch.object(r,'libproc',return_value=fake),patch.object(r,'_fds',side_effect=tables):
            result=r.owned_open_unlinked((101,),lambda:None)
        self.assertEqual(result['bytes'],0)

    def test_closed_fd_reused_at_same_number_requires_successful_rescan(self):
        fake=FakeProc({101:{5:(1,1,100,0,stat.S_IFREG)}})
        real=fake.proc_pidfdinfo;calls=[]
        def reused(*args):
            calls.append(1)
            if len(calls)==1:ctypes.set_errno(errno.EBADF);return 0
            return real(*args)
        fake.proc_pidfdinfo=reused
        result=self.observe(fake,(101,))
        self.assertEqual(result['bytes'],100);self.assertEqual(len(calls),2)

    def test_continuously_changing_fd_table_refused(self):
        fake=FakeProc({101:{5:(1,1,100,0,stat.S_IFREG),6:(1,2,200,0,stat.S_IFREG)}})
        tables=[[(5,1)],[(6,1)]]*3
        with patch.object(r,'libproc',return_value=fake),patch.object(r,'_fds',side_effect=tables),self.assertRaises(RuntimeError):
            r.owned_open_unlinked((101,),lambda:None)

    def test_negative_regular_size_refused(self):
        fake=FakeProc({101:{5:(1,1,-1,0,stat.S_IFREG)}})
        with self.assertRaises(RuntimeError):self.observe(fake,(101,))

    def test_explicit_pid_set_and_checkpoint_required(self):
        for pids in ((),(True,),(0,),(1,1),tuple(range(1,66))):
            with self.subTest(pids=pids),self.assertRaises(RuntimeError):self.observe(pids=pids)
        with self.assertRaises(RuntimeError):r.owned_open_unlinked((os.getpid(),),None)

    def test_abi_sizes_match_current_sdk(self):
        self.assertEqual(tuple(ctypes.sizeof(t) for t in (r.BSDInfo,r.FDInfo,r.VStat,r.VNodeFD)),(136,8,136,176))

    def test_same_process_real_open_unlinked_file(self):
        with tempfile.TemporaryFile() as stream:
            stream.write(b'x'*12345);stream.flush();s=os.fstat(stream.fileno())
            self.assertEqual(s.st_nlink,0)
            result=r.owned_open_unlinked((os.getpid(),),lambda:None)
            row=next(x for x in result['unlinked'] if (x['device'],x['inode'])==(s.st_dev,s.st_ino))
            self.assertEqual(row['bytes'],12345)


if __name__=='__main__':unittest.main()
