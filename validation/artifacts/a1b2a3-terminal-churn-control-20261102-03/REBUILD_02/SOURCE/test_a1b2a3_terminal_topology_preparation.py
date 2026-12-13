"""Pure conserved parent budget, explicit scope and persistent evidence checks."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import a1b2a3_terminal_topology_resources as r
import a1b2a3_terminal_topology_preparation as p
import process_topology_native_validation as n
from a1b2a3_identity_recertification import Refusal

def pin(path,size=1):
    return dict(path=str(path),size_bytes=size,sha256='a'*64,identity=[1,2,33188,1,size,3,3])
def sources():
    old={str(r.ROOT/'synthetic'/('old-'+str(i)+'.py')):pin(r.ROOT/'synthetic'/('old-'+str(i)+'.py')) for i in range(348)}
    return old,dict(deepcopy(old),**{name:pin(name,2) for name in r.new_source_paths()})
def clean():
    return dict(forecast=dict(values=dict(projected_fresh_bytes=10240491738,
        projected_source_bytes=664796810,projected_history_bytes=59191517953,
        projected_free_after_reserves_bytes=40*2**30),
        gates=dict.fromkeys(('fresh','source','history','free','output','control','log'),True)),
        fd_observation=dict(bytes=0),filesystem_free_bytes=80*2**30)
def debt():
    return dict(build=dict(bytes=18351551,source_bytes=14760751,files=1728),
        control=dict(bytes=3908273,source_bytes=3908273,files=72),
        backup=dict(bytes=397028,source_bytes=397028,files=5))

class ConservedScopeTests(unittest.TestCase):
    def test_supervisor_worker_and_resources_share_complete_parent_caps(self):
        import prefix_forward_terminal_topology_supervisor as supervisor
        self.assertEqual(supervisor.MONITOR_ENVELOPES,r.PHYSICAL)
        self.assertEqual(supervisor.MONITOR_SOURCE_ENVELOPES,r.SOURCE)
        self.assertEqual(p.PHYSICAL_ALL,r.PHYSICAL)
        self.assertEqual(p.SOURCE_ALL,r.SOURCE)
    def forecast(self,**kw):
        return r.forecast(clean(),current_free=kw.get('free',80*2**30),
            materialized_delta=kw.get('materialized',0),open_unlinked_bytes=kw.get('fd',0))
    def test_parent_caps_and_all_reserves_are_kept_once(self):
        v=self.forecast()
        self.assertEqual(v['values']['projected_fresh_bytes'],10240491738+5*2**20)
        self.assertEqual(v['values']['projected_source_bytes'],664796810+5*2**20)
        self.assertEqual(v['values']['projected_history_bytes'],59191517953)
        self.assertEqual(v['values']['projected_free_after_reserves_bytes'],40*2**30-5*2**20)
        self.assertEqual(v['root_count'],228)
        self.assertEqual(r.CAPS,dict(fresh_bytes=10334765056,source_bytes=671088640))
    def test_new_materialization_credit_is_only_free_space_accounting(self):
        self.assertEqual(self.forecast()['values'],self.forecast(free=80*2**30-12345,materialized=12345)['values'])
    def test_open_unlinked_bytes_still_count(self):
        self.assertEqual(self.forecast(fd=8192)['values']['projected_fresh_bytes'],10240491738+5*2**20+8192)
    def test_parent_and_execution_paths_are_explicitly_distinct(self):
        for role in ('build','control'):
            self.assertEqual(Path(r.PATHS[role]).parent,Path(r.ACCOUNTING_PATHS[role]))
            self.assertEqual(Path(r.PATHS[role]).name,'REBUILD_02')
        self.assertEqual(r.FINAL_RECEIPT_RESERVE_BYTES,256*1024)
    def test_exact348_plus14_closure_preserves_all_original_pins(self):
        original,union=sources()
        self.assertEqual(len(r.validate_source_union(original,union,modules=[])),362)
        union[next(iter(original))]['sha256']='b'*64
        with self.assertRaises(Refusal):r.validate_source_union(original,union,modules=[])
    def test_unknown_import_and_missing_source_are_rejected(self):
        original,union=sources()
        with self.assertRaises(Refusal):r.validate_source_union(original,union,modules=[SimpleNamespace(__file__=str(r.ROOT/'unlisted.py'))])
        del union[next(iter(r.new_source_paths()))]
        with self.assertRaises(Refusal):r.validate_source_union(original,union,modules=[])
    def test_original_fortran_sources_remain_explicit(self):
        original,union=sources();name=next(iter(original));item=original.pop(name);union.pop(name)
        name=name[:-3]+'.f';item['path']=name;original[name]=item;union[name]=deepcopy(item)
        self.assertEqual(len(r.validate_source_union(original,union,modules=[])),362)
    def test_every_inherited_gate_is_required(self):
        for gate in clean()['forecast']['gates']:
            for rejected in (False,1):
                value=clean();value['forecast']['gates'][gate]=rejected
                with self.subTest(gate=gate,value=rejected),self.assertRaises(Refusal):
                    r.forecast(value,current_free=80*2**30,materialized_delta=0,open_unlinked_bytes=0)
    def test_booleans_cannot_be_accounting_integers(self):
        for field in ('current_free','materialized_delta','open_unlinked_bytes'):
            kw=dict(current_free=80*2**30,materialized_delta=0,open_unlinked_bytes=0);kw[field]=True
            with self.subTest(field=field),self.assertRaises((Refusal,ValueError)):r.forecast(clean(),**kw)
    def test_child_envelopes_subtract_all_actual_outside_debt(self):
        got=r.execution_budget_from_usage(debt())
        self.assertEqual(got['execution_envelopes']['build'],518519361)
        self.assertEqual(got['source_envelopes']['build'],18793681)
        self.assertEqual(got['execution_envelopes']['control'],3431759+4*2**20)
        self.assertEqual(got['execution_envelopes']['export'],0)
        self.assertEqual(got['execution_envelopes']['candidate'],96*2**20)
        self.assertEqual(got['source_envelopes']['candidate'],2*2**20)
    def test_missing_extra_or_invalid_outside_debts_rejected(self):
        cases=[]
        value=debt();del value['backup'];cases.append(value)
        value=debt();value['newroot']=dict(value['backup']);cases.append(value)
        for key in ('bytes','source_bytes','files'):
            value=debt();value['build'][key]=True;cases.append(value)
        value=debt();value['control']['source_bytes']-=1;cases.append(value)
        value=debt();value['build']['source_bytes']=32*2**20;cases.append(value)
        for bad in cases:
            with self.subTest(bad=bad),self.assertRaises((Refusal,ValueError)):r.execution_budget_from_usage(bad)
    def test_rebuild_binary_eligibility_is_exact_child_scope(self):
        for name in ('REBUILD_02/src/one.o','REBUILD_02/src/lib.a'):
            self.assertTrue(r.binary_eligible('build',name))
        self.assertFalse(r.binary_eligible('control','untrusted.o'))
        self.assertFalse(r.binary_eligible('build','REBUILD_02/source.f'))

class NativeContractTests(unittest.TestCase):
    def test_four_literal_jobs_have_original_limits_and_closed_scope(self):
        jobs=n.expected_jobs('/usr/bin/python')
        self.assertEqual(len(jobs),4)
        self.assertEqual(jobs[-1]['case'],'controlled-birth-chain')
        self.assertTrue(all(x['timeout_seconds']==20 and x['cwd']==str(n.R) for x in jobs))
        self.assertEqual(n.LIMITS['rss_bytes'],512*2**20)
        self.assertEqual(n.LIMITS['host_seconds'],300)
    def test_birth_paths_persist_raw_waits_and_real_process_relations(self):
        files=n.paths('controlled-birth-chain')
        for key in ('born0','born1','reaped0','reaped1'):
            self.assertEqual(files[key].parent,n.R)
        self.assertIn('os.fork()',n.CHILD)
        self.assertIn('os.waitpid(grand,0)',n.CHILD)
        self.assertIn('os.waitpid(born,0)',n.CHILD)
    def test_parent_preparation_is_actual_prior348_scope(self):
        self.assertEqual(n.PARENT_PREPARATION,p.HERE.parent.parent/'PREPARATION_BUILD.json.gz')
        self.assertEqual(n.SOURCE_COUNT,362)


def helper_pin(path,value):
    raw=(json.dumps(value,sort_keys=True)+'\n').encode()
    result=pin(path,len(raw));result['sha256']=hashlib.sha256(raw).hexdigest()
    return result

def birth_command():
    direct,child,grand=101,102,103;files=n.paths('controlled-birth-chain')
    born=[];reaped=[]
    for i,pid in enumerate((child,grand)):
        value=dict(pid=pid,ppid=(direct,child)[i],pgid=direct,index=i)
        born.append(dict(value=value,pin=helper_pin(files['born'+str(i)],value)))
        value=dict(pid=pid,wait_pid=pid,raw_status=0,returncode=0,owner_pid=(direct,child)[i])
        reaped.append(dict(value=value,pin=helper_pin(files['reaped'+str(i)],value)))
    return dict(pid=direct,birth_driver=dict(kind='actual-pgrp-read-then-real-descendant-birth',
        kernel_results_synthesized=False,production_observer_source_modified=False,
        started_monotonic=1.,finished_monotonic=1.2,original_kernel_group_ids=[direct],born=born,reaped=reaped),
        helper_reap=dict(reaps=[x['value'] for x in reaped]),
        observer_samples=[dict(started=.9,finished=1.5,snapshot=dict(metrics=dict(proven_addition_repairs=1,batches=1),
            rows=[[100,1,100,1],[101,100,101,1],[102,101,101,1],[103,102,101,1]],
            topology_evidence=[dict(decision='PROVEN_ADDITION',started_monotonic=1.3,finished_monotonic=1.4,
                before=dict(group=[101]),after=dict(rows={str(pid):dict(pid=pid,ppid=ppid,pgid=101)
                    for pid,ppid in ((102,101),(103,102))}))],
            observed_identities={'102':{},'103':{}}))])

class BirthEvidenceTests(unittest.TestCase):
    def test_birth_relations_and_two_actual_owner_raw_waits_match(self):
        n.validate_birth_driver(birth_command(),100)
        value=birth_command();value['observer_samples'][0]['snapshot']['rows']=[
            tuple(row) for row in value['observer_samples'][0]['snapshot']['rows']]
        n.validate_birth_driver(value,100)
    def test_fabricated_or_changed_birth_evidence_is_rejected(self):
        for kind in ('synthesized','modified','stale-group','parent','raw','owner','pin','partial','batch','missing',
                     'extra','unsorted','disconnected-group','outside-time','kernel-parent','final-parent'):
            value=birth_command();p=value['birth_driver']
            if kind=='synthesized':p['kernel_results_synthesized']=True
            elif kind=='modified':p['production_observer_source_modified']=True
            elif kind=='stale-group':p['original_kernel_group_ids'].append(102)
            elif kind=='parent':p['born'][1]['value']['ppid']=101
            elif kind=='raw':p['reaped'][0]['value']['raw_status']=9
            elif kind=='owner':p['reaped'][1]['value']['owner_pid']=101
            elif kind=='pin':p['born'][0]['pin']['sha256']='b'*64
            elif kind=='partial':value['observer_samples'][0]['snapshot']['rows'].pop()
            elif kind=='batch':value['observer_samples'][0]['snapshot']['metrics']['batches']=2
            elif kind=='missing':p['reaped'].pop()
            elif kind=='extra':p['extra']=True
            elif kind=='unsorted':p['original_kernel_group_ids']=[101,100]
            elif kind=='disconnected-group':p['original_kernel_group_ids']=[100,101]
            elif kind=='outside-time':p['started_monotonic']=.5
            elif kind=='kernel-parent':value['observer_samples'][0]['snapshot']['topology_evidence'][0]['after']['rows']['103']['ppid']=101
            else:value['observer_samples'][0]['snapshot']['rows'][-1][1]=101
            with self.subTest(kind=kind),self.assertRaises(n.Refusal):n.validate_birth_driver(value,100)
    def test_native_timing_adapter_preserves_real_api_answers(self):
        command=birth_command();files=n.paths('controlled-birth-chain');answer=[101]
        calls=[];markers=[]
        class API:
            def list_ids(self,kind,argument):calls.append((kind,argument));return answer
            def task_info(self,pid):return {'actual_pid':pid}
        owner=SimpleNamespace(marker=markers.append,rss_only_transition=lambda:None)
        adapter=n.BirthAPI(API(),owner,command,files,99.)
        def read(path,**unused):
            index=0 if path==files['born0'] else 1
            item=birth_command()['birth_driver']['born'][index]
            return item['value'],item['pin']
        with patch.object(Path,'exists',return_value=True),patch.object(n.shared,'read',side_effect=read),patch.object(n.time,'monotonic',side_effect=[1.,1.1]):
            result=adapter.list_ids(n.observer.old.PGRP_ONLY,101)
        self.assertIs(result,answer)
        self.assertEqual(markers,[files['exit']])
        self.assertEqual(adapter.task_info(103),{'actual_pid':103})
        self.assertEqual(calls,[(n.observer.old.PGRP_ONLY,101)])
        self.assertFalse(command['birth_driver']['kernel_results_synthesized'])

class AuthorizationTests(unittest.TestCase):
    def authority(self):
        _,union=sources()
        return p.authorization_template('approved 9.625 GiB/640 MiB, continue build and read-only admission',union)

    def test_approved_scope_is_build_and_readonly_only(self):
        value=self.authority()
        self.assertEqual(value['approved_caps'],dict(fresh_bytes=10334765056,source_bytes=671088640))
        self.assertFalse(value['transport_authorized'])
        self.assertFalse(value['initialization_authorized'])
        self.assertFalse(value['execution_admitted'])
        self.assertEqual(len(value['source_pins']),362)

    def test_previous_caps_cannot_authorize_new_work(self):
        value=self.authority();value['approved_caps']=dict(fresh_bytes=9*2**30,source_bytes=591*2**20)
        with self.assertRaises(Refusal):p.validate_authorization(value)

    def test_caps_or_time_memory_threads_cannot_drift(self):
        for field in ('host_seconds','rss_bytes','threads'):
            value=self.authority();value['limits'][field]+=1
            with self.subTest(field=field),self.assertRaises(Refusal):p.validate_authorization(value)

    def test_no_transport_initialization_or_hidden_authority_fields(self):
        for field in ('transport_authorized','initialization_authorized','execution_admitted','unknown'):
            value=self.authority();value[field]=True
            with self.subTest(field=field),self.assertRaises(Refusal):p.validate_authorization(value)

    def test_previous_output_directory_or_source_identity_is_not_reusable_authority(self):
        value=self.authority();value['scope']=str(r.ROOT/'validation/artifacts/old-scope')
        with self.assertRaises(Refusal):p.validate_authorization(value)
        value=self.authority();value['source_pins'][next(iter(value['source_pins']))]['sha256']='b'*64
        with self.assertRaises(Refusal):p.validate_authorization(value)

    def test_empty_authorization_or_changed_operation_is_rejected(self):
        _,union=sources()
        with self.assertRaises(Refusal):p.authorization_template('',union)
        value=self.authority();value['allowed_operations']=['transport']
        with self.assertRaises(Refusal):p.validate_authorization(value)


class ArchiveTests(unittest.TestCase):
    def record(self):
        raw='historical document\n'.encode();document=pin(r.DOC,len(raw));document['sha256']=hashlib.sha256(raw).hexdigest()
        return raw,dict(schema=p.NATIVE_DOCUMENT_SCHEMA,status=p.NATIVE_DOCUMENT_STATUS,compression='gzip',
            document_pin=document,archive_pin=pin(p.NATIVE_DOCUMENT_ARCHIVE,20),
            original_bytes=len(raw),original_sha256=document['sha256'])

    def test_historical_document_accepts_exact_saved_bytes(self):
        raw,record=self.record()
        p.validate_document_archive_record(record,record['document_pin'])
        self.assertEqual(p.validate_document_archive_bytes(record,raw),raw)

    def test_current_or_truncated_document_cannot_replace_the_saved_version(self):
        raw,record=self.record()
        for bad in (raw[:-1],raw+b'new'):
            with self.subTest(bad=bad),self.assertRaises(Refusal):p.validate_document_archive_bytes(record,bad)

    def test_archive_role_cannot_move_to_arbitrary_document_path(self):
        _,record=self.record();document=deepcopy(record['document_pin'])
        record['archive_pin']['path']='/tmp/arbitrary.gz'
        with self.assertRaises(Refusal):p.validate_document_archive_record(record,document)

    def test_same_content_with_wrong_original_file_identity_is_rejected(self):
        _,record=self.record();record['document_pin']['identity'][4]+=1
        with self.assertRaises(Refusal):p.validate_document_archive_record(record,record['document_pin'])


if __name__=='__main__':unittest.main()
