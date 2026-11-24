"""Small pure entry/native-evidence fixtures; no subprocess or disk fixtures."""
import copy
import errno
import hashlib
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import process_exit_observer as observer
import process_exit_native_validation as native
import prefix_forward_terminal_retry_supervisor as supervisor
import prefix_forward_terminal_retry_worker as worker
import test_process_exit_observer as fixtures
import a1b2a3_terminal_retry_preparation as preparation


def pin(path, data=b'x'):
    return dict(path=str(path),size_bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),
                identity=[1,2,33188,1,len(data),6,7])


def receipt_fixture():
    sources={str(supervisor.ROOT/f'fake-source-{i}.py'):pin(supervisor.ROOT/f'fake-source-{i}.py')
             for i in range(333)}
    source=pin(supervisor.OBSERVER_SOURCE);sources[source['path']]=source
    value=dict(schema='SPOT_PREFIX_FORWARD_TERMINAL_RETRY_PREPARATION_V1',status='PASS_PREPARATION_ONLY',
        operation='build',paths=dict(supervisor.PATHS),limits=dict(supervisor.LIMITS),
        resource_caps=dict(supervisor.CAPS),source_pins=sources,
        source_closure_sha256=hashlib.sha256(supervisor.raw_json(sources)).hexdigest(),
        observer_policy=dict(observer.POLICY),observer_source_pin=source,
        observer_qualification_pin=pin(native.RESULT),
        observer_qualification_tool_pin=pin(native.R/'EXIT_NATIVE_RESULT_TOOL_RETURN.json'),
        environment=dict(threads={name:'1' for name in supervisor.THREADS}),
        accounting_paths={**supervisor.ACCOUNTING_PATHS,'backup':str(native.resources.BACKUP)},
        failure_boundary_pin=pin(native.R/'RETRY_BASELINE.json.gz'),
        readonly_export_pin=pin(Path(worker.PATHS['export'])/'runtime/a1b2a3/source_manifest.json'),
        source_envelopes=dict(supervisor.SOURCE_ENVELOPES),
        execution_envelopes=dict(physical=dict(supervisor.ENVELOPES),source=dict(supervisor.SOURCE_ENVELOPES)),
        transport_authorized=False,initialization_authorized=False,execution_admitted=False)
    return value


def launch_fixture():
    receipt=receipt_fixture();claim=pin(worker.C/'BUILD_LAUNCH.json.gz');preparation=pin(worker.C/'PREPARATION_BUILD.json.gz')
    request=dict(build_claim_pin=claim,owner_start=1000.,preparation_pin=preparation)
    launch=dict(schema=worker.LAUNCH_SCHEMA,operation='build',owner_started=1000.,owner_pid=777,
        preparation_pin=preparation,limits=receipt['limits'],paths=dict(worker.PATHS),
        transport_started=False,environment=receipt['environment'],
        source_closure_sha256=receipt['source_closure_sha256'],**worker.observer_fields(receipt),
        **{key:receipt[key] for key in worker.LAUNCH_ADDITIONAL_FIELDS})
    return receipt,request,launch


class EntryTests(unittest.TestCase):
    def test_exact_source_scope_caps_and_five_new_claim_fields(self):
        self.assertEqual(supervisor.SOURCE_COUNT,334)
        self.assertEqual(supervisor.PATHS,worker.PATHS)
        self.assertEqual(supervisor.C,worker.C)
        self.assertEqual(supervisor.C,native.C/'REBUILD_02')
        self.assertEqual(supervisor.CAPS,dict(fresh_bytes=9*2**30,source_bytes=591*2**20))
        self.assertEqual(supervisor.OBSERVER_POLICY,observer.POLICY)
        self.assertEqual(worker.OBSERVER_POLICY,observer.POLICY)
        self.assertEqual(supervisor.LAUNCH_ADDITIONAL_FIELDS,worker.LAUNCH_ADDITIONAL_FIELDS)
        self.assertEqual(set(worker.LAUNCH_ADDITIONAL_FIELDS),{'accounting_paths','failure_boundary_pin',
                         'readonly_export_pin','source_envelopes','execution_envelopes'})
        self.assertEqual(len(supervisor.STAGE_SEQUENCE),18)
        self.assertEqual(len(supervisor.RUNTIME_NAMES),7)
        self.assertEqual(worker.GC_POLICY,worker.shared.GC_POLICY)

    def test_new_scope_identity_and_310_source_are_required(self):
        receipt=receipt_fixture();self.assertIs(supervisor.validate_scope(receipt),receipt)
        for mutate in (lambda v:v.update(schema='SPOT_PREFIX_FORWARD_TERMINAL_LIBPROC_PREPARATION_V1'),
                       lambda v:v['source_pins'].pop(next(iter(v['source_pins']))),
                       lambda v:v.update(transport_authorized=True),
                       lambda v:v['accounting_paths'].update(control=str(supervisor.C))):
            value=copy.deepcopy(receipt);mutate(value)
            with self.assertRaises(supervisor.Refusal):supervisor.validate_scope(value)

    def test_launch_exact_five_fields_round_trip(self):
        receipt,request,launch=launch_fixture()
        with patch.object(worker.old,'read_pin',return_value=launch),patch.object(worker.os,'getppid',return_value=777):
            self.assertEqual(worker.validate_launch(request,receipt),launch)
        for key in worker.LAUNCH_ADDITIONAL_FIELDS:
            with self.subTest(key=key):
                altered=copy.deepcopy(launch);altered[key]={'wrong':True}
                with patch.object(worker.old,'read_pin',return_value=altered),patch.object(worker.os,'getppid',return_value=777):
                    with self.assertRaises(RuntimeError):worker.validate_launch(request,receipt)

    def test_launch_missing_field_owner_clock_or_transport_refused(self):
        receipt,request,launch=launch_fixture()
        for mutate in (lambda v:v.pop('readonly_export_pin'),lambda v:v.update(owner_started=1001.),
                       lambda v:v.update(owner_pid=778),lambda v:v.update(transport_started=True)):
            value=copy.deepcopy(launch);mutate(value)
            with patch.object(worker.old,'read_pin',return_value=value),patch.object(worker.os,'getppid',return_value=777):
                with self.assertRaises(RuntimeError):worker.validate_launch(request,receipt)

    def test_retained_export_write_is_refused_before_old_gate(self):
        gate=object.__new__(worker.ReadonlyExportWriteGate)
        gate.paths={key:Path(value) for key,value in worker.PATHS.items()}
        with patch.object(worker.old.WriteGate,'before_write',return_value='accepted') as base:
            for target in (gate.paths['export'],gate.paths['export']/'source.f'):
                with self.assertRaises(RuntimeError):gate.before_write(target,1,'export')
            base.assert_not_called()
            self.assertEqual(gate.before_write(gate.paths['build']/'source.f',1,'build'),'accepted')

    def test_scan_owned_keeps_full_parent_accounting_paths(self):
        with patch.object(supervisor,'scan_roots',return_value={'ok':True}) as scan:
            self.assertEqual(supervisor.scan_owned(),{'ok':True})
        self.assertEqual(scan.call_args.args[0],supervisor.ACCOUNTING_PATHS)
        self.assertEqual(supervisor.ACCOUNTING_PATHS['control'],str(native.C))
        self.assertEqual(supervisor.ACCOUNTING_PATHS['build'],str(Path(supervisor.PATHS['build']).parent))

    def test_failed_old_objects_are_source_even_when_new_binary_is_eligible(self):
        resource=native.resources
        self.assertFalse(resource.binary_eligible('build','source/Ganlib/src/old.o'))
        self.assertTrue(resource.binary_eligible('build','REBUILD_02/source/Ganlib/src/new.o'))
        self.assertFalse(resource.binary_eligible('build','REBUILD_02evil/new.o'))
        self.assertFalse(resource.binary_eligible('control','REBUILD_02/new.o'))

    def test_nonpeak_exit_evidence_survives_observation_summary(self):
        first=fixtures.Fixture().snapshot()
        f=fixtures.Fixture();f.api.tasks[102]=[OSError(errno.ESRCH,'transition')]
        second=f.snapshot()
        # Give first snapshot a higher valid sampled tree to preserve its peak.
        fhigh=fixtures.Fixture();fhigh.api.rows[102]['resident_bytes']=2**20
        first=fhigh.snapshot()
        summary=supervisor.new_observation(1000.)
        supervisor.record_observation(summary,first,1000.1,1000.2)
        supervisor.record_observation(summary,second,1000.3,1000.4)
        self.assertEqual(summary['peak_snapshot']['rss_bytes'],first['rss_bytes'])
        self.assertEqual(summary['exit_boundary_evidence'],[
            dict(sample_index=2,event=second['exit_boundary_evidence'][0])])
        self.assertEqual(summary['backend_counters']['exit_boundary_events'],1)
        self.assertEqual(summary['backend_counters']['exit_boundary_yield_seconds'],.002)

    def test_failure_exception_keeps_partial_rss_evidence(self):
        f=fixtures.Fixture();f.api.tasks[102]=([fixtures.row(102,101,101,128*2**20)]+
            [OSError(errno.ESRCH,'persistent') for _ in range(3)])
        with self.assertRaises(observer.Refusal) as caught:f.snapshot()
        record=supervisor.error_record(caught.exception)
        self.assertEqual(record['observation_evidence']['partial_observed']['rss_bytes'],128*2**20+2048)
        self.assertEqual(len(record['observation_evidence']['exit_boundary_evidence']),3)


def qualification_fixture():
    sources={f'/fake/source-{i}.py':pin(f'/fake/source-{i}.py') for i in range(334)}
    report=dict(schema=native.SCHEMA,status=native.STATUS,failure=None,source_count=334,source_pins=sources,
        source_closure_sha256=native.resources.digest(sources),limits=dict(native.LIMITS),caps=dict(native.CAPS),
        observer_policy=dict(observer.POLICY),all_children_reaped=True,zero_rss_fallback_used=False,
        group_cleanup_modified=False,qualification_is_not_full_build=True,owner_pid=100,owner_started=999.,
        elapsed_seconds=6.,peak_process_tree_bytes=64*2**20,tool_aliases=dict(python='/fixed/python'),
        budget=dict(elapsed_seconds=6.1,worker_elapsed_seconds=6.1,peak_rss_bytes=64*2**20,
                    wall_cap_seconds=300,work_cap_seconds=290,rss_cap_bytes=512*2**20,threads=1,
                    worker_cap_seconds=None,finalization_only=False),commands=[],**dict.fromkeys(native.FALSE_FIELDS,False))
    for index,job in enumerate(native.expected_jobs('/fixed/python')):
        case=job['case'];start=1000.+index
        ready=dict(schema='SPOT_EXIT_NATIVE_READY_V1',case=case,parent_pid=101,
                   target_pid=102 if case=='indirect-held-zombie' else 101,pgid=101)
        child=dict(fixtures.raw(101,True),ownership_valid=False)
        command=dict(job,owner_pid=100,owner_started=999.,start_monotonic=start,end_monotonic=start+.5,
            seconds=.5,launch_attempts=1,error=None,pid=101,raw_status=0,returncode=0,exit_status_observed=True,
            ready=ready,cleanup=dict(cleanup_complete=True,group_observations=dict(native=dict(state='ABSENT',members=[])),
                native=child,issues=[],deadline_exceeded=False),expected_refusal=None,
            observer_samples=[dict(started=start+.1,finished=start+.2,snapshot=fixtures.Fixture().snapshot())],
            live_fd_before=True,live_fd_after=True)
        if case=='indirect-held-zombie':
            f=fixtures.Fixture();f.api.tasks[102]=[OSError(errno.ESRCH,'held') for _ in range(3)]
            try:f.snapshot()
            except observer.Refusal as error:command['expected_refusal']=native.error_record(error)
            command['held']=dict(schema='SPOT_EXIT_NATIVE_HELD_V1',parent_pid=101,target_pid=102,
                                 pipe_eof=True,waitpid_called=False)
            command['negative_window']=dict(seconds=.02,raw_wait_deliberately_delayed=True)
        if case=='direct-raw-reap':
            f=fixtures.Fixture();del f.api.rows[102]
            f.api.tasks[101]=[OSError(errno.ESRCH,'direct exit')]
            f.kill_scripts[101]=[None,OSError(errno.ESRCH,'reaped')]
            def reap(pid):
                del f.api.rows[101]
                return fixtures.raw(pid,True)
            command['observer_samples'].append(dict(started=start+.21,finished=start+.22,snapshot=f.snapshot(gone=reap)))
            text=''
        else:
            ids=range(200,216) if case=='rapid-normal-exit' else [102]
            helper=dict(schema='SPOT_EXIT_NATIVE_HELPER_REAP_V1',case=case,parent_pid=101,
                reaps=[dict(pid=pid,wait_pid=pid,raw_status=0,returncode=0) for pid in ids])
            command['helper_reap']=helper;text=json.dumps(helper,sort_keys=True)+'\n'
        command.update(stdout_text=text,log_pin=pin(native.paths(case)['log'],text.encode()))
        report['commands'].append(command)
    return report


class NativeQualificationTests(unittest.TestCase):
    def test_complete_three_case_pure_evidence(self):
        report=qualification_fixture()
        self.assertIs(native.validate_qualification(report),report)
        self.assertEqual([row['case'] for row in report['commands']],list(native.CASES))

    def test_each_command_requires_actual_zero_raw_exit_and_full_cleanup(self):
        for index in range(3):
            for mutate in (lambda c:c.update(raw_status=9),lambda c:c.update(returncode=-9),
                           lambda c:c['cleanup']['native'].update(raw_status=9),
                           lambda c:c['cleanup']['group_observations']['native'].update(state='PRESENT'),
                           lambda c:c.update(live_fd_after=False)):
                report=qualification_fixture();mutate(report['commands'][index])
                with self.assertRaises((native.Refusal,observer.Refusal)):native.validate_qualification(report)

    def test_held_refusal_must_be_three_real_unresolved_esrch_observations(self):
        for mutate in (lambda c:c['held'].update(waitpid_called=True),
                       lambda c:c.update(expected_refusal=None),
                       lambda c:c['expected_refusal']['observation_evidence'].update(pending_pids=[]),
                       lambda c:c['expected_refusal']['observation_evidence']['exit_boundary_evidence'].pop(),
                       lambda c:c['negative_window'].update(seconds=2.)):
            report=qualification_fixture();mutate(report['commands'][1])
            with self.assertRaises((native.Refusal,observer.Refusal)):native.validate_qualification(report)

    def test_direct_reap_cannot_be_inferred_from_exit_code_alone(self):
        report=qualification_fixture();report['commands'][2]['observer_samples'].pop()
        with self.assertRaises(native.Refusal):native.validate_qualification(report)

    def test_helper_waits_cannot_be_replaced_by_summary_count(self):
        report=qualification_fixture();command=report['commands'][0]
        command['helper_reap']['reaps'][5]['raw_status']=9
        text=json.dumps(command['helper_reap'],sort_keys=True)+'\n'
        command.update(stdout_text=text,log_pin=pin(native.paths(command['case'])['log'],text.encode()))
        with self.assertRaises(native.Refusal):native.validate_qualification(report)

    def test_scientific_or_build_upgrade_and_resource_drift_refused(self):
        for mutate in (lambda r:r.update(full_build_started=True),lambda r:r.update(transport_started=True),
                       lambda r:r.update(zero_rss_fallback_used=True),
                       lambda r:r['limits'].update(child_seconds=21),
                       lambda r:r['budget'].update(peak_rss_bytes=512*2**20)):
            report=qualification_fixture();mutate(report)
            with self.assertRaises((RuntimeError,ValueError)):
                native.validate_qualification(report)

    def test_helper_source_and_paths_are_literal_no_build(self):
        jobs=native.expected_jobs('/fixed/python')
        self.assertEqual(len(jobs),3)
        self.assertTrue(all(job['cwd']==str(native.R) and job['timeout_seconds']==20 for job in jobs))
        self.assertIn('data=os.read(read_fd,1)',native.CHILD)
        self.assertIn('waitpid_called=False',native.CHILD)
        self.assertLess(native.CHILD.index('waitpid_called=False'),native.CHILD.index('barrier(done)'))
        self.assertNotIn('gfortran',native.CHILD)
        self.assertNotIn('SZOMB',native.CHILD)


def resource_evidence_fixture():
    qualified=qualification_fixture();sources=qualified['source_pins'];budget=qualified['budget']
    values=dict(projected_fresh_bytes=9*2**30-1,projected_source_bytes=591*2**20-1,
                projected_history_bytes=0,projected_free_after_reserves_bytes=9*2**30)
    report_pin=pin(native.R/'EXIT_NATIVE_RESOURCES.json.gz')
    plan=dict(resource_pin=report_pin,source_pins=sources,
        source_closure_sha256=native.resources.digest(sources),resource_values=values,filesystem_free_bytes=10*2**30)
    recorded=dict(schema=native.resources.SCHEMA,status=native.resources.STATUS,
        source_count=334,root_count=225,source_pins=sources,source_closure_sha256=plan['source_closure_sha256'],
        budget=copy.deepcopy(budget),forecast=dict(values=values,gates=dict(all_complete=True)),
        filesystem_free_bytes=plan['filesystem_free_bytes'],complete_build_admitted=False,
        **dict.fromkeys(native.resources.NOT_ADMITTED,False))
    end=dict(status=native.resources.STATUS,report_pin=report_pin,source_count=334,root_count=225,
             budget=dict(budget,elapsed_seconds=6.2,peak_rss_bytes=budget['peak_rss_bytes']+1))
    return plan,recorded,end


class NativeResourceEvidenceTests(unittest.TestCase):
    def test_exact_actual_terminal_covers_complete_report(self):
        plan,recorded,end=resource_evidence_fixture()
        self.assertIs(native.validate_resource_evidence(plan,recorded,end),end)

    def test_terminal_count_pin_time_rss_and_status_must_match(self):
        changes=(lambda e:e.update(source_count=333),lambda e:e.update(root_count=224),
                 lambda e:e.update(status='OTHER'),lambda e:e['report_pin'].update(sha256='f'*64),
                 lambda e:e['budget'].update(elapsed_seconds=6.),
                 lambda e:e['budget'].update(peak_rss_bytes=64*2**20-1),
                 lambda e:e['budget'].update(threads=2))
        for change in changes:
            plan,recorded,end=copy.deepcopy(resource_evidence_fixture())
            # Break shared fixture aliases so a terminal mutation cannot change the plan.
            end=copy.deepcopy(end);change(end)
            with self.assertRaises((RuntimeError,ValueError)):
                native.validate_resource_evidence(plan,recorded,end)

    def test_resource_free_source_budget_and_nonadmission_are_fixed(self):
        changes=(lambda r:r.update(source_count=333),lambda r:r.update(root_count=224),
                 lambda r:r.update(filesystem_free_bytes=r['filesystem_free_bytes']+1),
                 lambda r:r.update(source_closure_sha256='f'*64),
                 lambda r:r['source_pins'].pop(next(iter(r['source_pins']))),
                 lambda r:r['forecast']['values'].update(projected_source_bytes=0),
                 lambda r:r['forecast']['gates'].update(all_complete=False),
                 lambda r:r.update(complete_build_admitted=True))
        for change in changes:
            plan,recorded,end=resource_evidence_fixture();recorded=copy.deepcopy(recorded);change(recorded)
            with self.assertRaises((RuntimeError,ValueError)):
                native.validate_resource_evidence(plan,recorded,end)


def document_archive_fixture():
    raw=b'original native document\n';document=pin(preparation.proposal.DOC,raw)
    archive=pin(preparation.NATIVE_DOCUMENT_ARCHIVE,b'compressed archive')
    record=dict(schema=preparation.NATIVE_DOCUMENT_SCHEMA,status=preparation.NATIVE_DOCUMENT_STATUS,
        compression='gzip',document_pin=document,archive_pin=archive,original_bytes=len(raw),
        original_sha256=hashlib.sha256(raw).hexdigest())
    return raw,document,record


def historical_reader_fixture():
    _,document,_=document_archive_fixture()
    archived=dict(document_pin=pin(preparation.proposal.DOC,b'older archived version'),
        retention_pin=pin('/fixed/retention.json.gz'),archive_pin=pin('/fixed/delta.tar.xz'),
        base_archive_pin=pin('/fixed/base.tar.xz'),all_original_bytes_verified=True)
    tools={name:pin('/tools/'+name) for name in preparation.TOOL_ROLES}
    aliases={name:'/tools/'+name for name in preparation.TOOL_ROLES}
    retained=dict(old215=dict(archived_document=archived),old_root_count=221)
    clean=dict(resources=dict(tool_pins=tools,tool_aliases=aliases,retained=retained))
    after=dict(document_pin=document,tool_pins=copy.deepcopy(tools),tool_aliases=copy.deepcopy(aliases),
        retained=dict(original_retained=copy.deepcopy(retained),failed_boundary_sha256='a'*64,old_root_count=225,
            all_original_roots_and_reserves_retained=True,readonly_export_unchanged=True))
    value=dict(resource_after=after,tool_pins=copy.deepcopy(tools),tool_aliases=copy.deepcopy(aliases),
        resource_before_pin=pin(preparation.HERE/'EXIT_NATIVE_RESOURCES.json.gz'),
        source_pins={'/source/live.py':pin('/source/live.py')})
    return value,dict(clean_report=copy.deepcopy(clean)),copy.deepcopy(after),clean


class NativeHistoricalDocumentTests(unittest.TestCase):
    def test_fixed_archive_record_and_exact_original_bytes(self):
        raw,document,record=document_archive_fixture()
        self.assertIs(preparation.validate_document_archive_record(record,document),record)
        self.assertEqual(preparation.validate_document_archive_bytes(record,raw),raw)

    def test_archive_role_extra_fields_hash_size_and_compression_refused(self):
        changes=(lambda r:r.update(schema='OTHER'),lambda r:r.update(compression='plain'),
            lambda r:r.update(unrelated_pin=pin('/elsewhere')),
            lambda r:r['archive_pin'].update(path='/wrong/archive.gz'),
            lambda r:r.update(original_bytes=r['original_bytes']+1),
            lambda r:r['document_pin'].update(sha256='f'*64))
        for change in changes:
            _,document,record=document_archive_fixture();record=copy.deepcopy(record);change(record)
            with self.assertRaises((RuntimeError,ValueError)):
                preparation.validate_document_archive_record(record,document)

    def test_bytes_are_not_replaced_by_a_trusted_restore_boolean(self):
        raw,_,record=document_archive_fixture()
        for broken in (raw+b'!',raw[:-1],b'x'*len(raw)):
            with self.assertRaises((RuntimeError,ValueError)):
                preparation.validate_document_archive_bytes(record,broken)

    def test_live_archive_and_retention_verified_but_current_doc_not_read(self):
        raw,document,record=document_archive_fixture();rp=pin(preparation.NATIVE_DOCUMENT_RETENTION)
        seen=[]
        with patch.object(preparation,'read',return_value=(record,rp)), \
             patch.object(preparation,'verify',side_effect=lambda p,*a,**k:seen.append(p['path'])), \
             patch.object(preparation.gzip,'open',return_value=io.BytesIO(raw)) as opened:
            result=preparation.validate_native_document_archive(document)
        self.assertEqual(result,dict(document_pin=document,retention_pin=rp,archive_pin=record['archive_pin']))
        self.assertEqual(seen,[str(preparation.NATIVE_DOCUMENT_ARCHIVE)]*2+[str(preparation.NATIVE_DOCUMENT_RETENTION)])
        opened.assert_called_once_with(str(preparation.NATIVE_DOCUMENT_ARCHIVE),'rb')
        self.assertNotIn(str(preparation.proposal.DOC),seen)

    def test_inherited_archive_must_be_exact_clean_record_and_reconstructed(self):
        value,_,_,clean=historical_reader_fixture()
        record=value['resource_after']['retained']['original_retained']['old215']['archived_document']
        expected=clean['resources']['retained']['old215']['archived_document']
        with patch.object(preparation.proposal.old.old,'archived_document',return_value=copy.deepcopy(record)) as restore:
            self.assertEqual(preparation.validate_archived_document_record(record,expected),record['document_pin'])
            restore.assert_called_once()
            self.assertEqual(restore.call_args.args[0],dict(document_pin=record['document_pin'],
                closeout_retention_pin=record['retention_pin']))
        for key in ('archive_pin','base_archive_pin','retention_pin','document_pin'):
            wrong=copy.deepcopy(record);wrong[key]['sha256']='f'*64
            with self.assertRaises((RuntimeError,ValueError)):
                preparation.validate_archived_document_record(wrong,expected)
        with patch.object(preparation.proposal.old.old,'archived_document',return_value=dict(record,all_original_bytes_verified=False)):
            with self.assertRaises((RuntimeError,ValueError)):
                preparation.validate_archived_document_record(record,expected)

    def run_reader(self,value,base,before,clean,seen):
        with patch.object(preparation.proposal,'validate_collected') as validate, \
             patch.object(preparation,'read',return_value=(before,value['resource_before_pin'])), \
             patch.object(preparation,'validate_native_document_archive'), \
             patch.object(preparation,'validate_archived_document_record'), \
             patch.object(preparation,'verify',side_effect=lambda p,*a,**k:seen.append((p['path'],k.get('tool',False)))):
            result=preparation.verify_native_qualification_pins(value,base=base,clean_report=clean)
        self.assertEqual(validate.call_count,2)
        return result

    def test_both_exact_historical_roles_and_all_other_live_pin_locations(self):
        value,base,before,clean=historical_reader_fixture();seen=[]
        self.assertEqual(self.run_reader(value,base,before,clean,seen),value['resource_after']['document_pin'])
        self.assertEqual(sum(tool for _,tool in seen),22)
        self.assertFalse(any(path==str(preparation.proposal.DOC) for path,_ in seen))
        for path in ('/source/live.py','/fixed/retention.json.gz','/fixed/delta.tar.xz','/fixed/base.tar.xz',
                     str(preparation.HERE/'EXIT_NATIVE_RESOURCES.json.gz')):
            self.assertIn((path,False),seen)

    def test_an_unknown_location_never_gets_a_document_path_exemption(self):
        for role in ('extra', 'commands'):
            value,base,before,clean=historical_reader_fixture()
            value[role]=[dict(unrecognized_document=copy.deepcopy(value['resource_after']['document_pin']))]
            with self.assertRaises((RuntimeError,ValueError)):
                self.run_reader(value,base,before,clean,[])

    def test_retained_mutation_and_before_after_document_drift_refused(self):
        value,base,before,clean=historical_reader_fixture()
        value['resource_after']['retained']['original_retained']['old215']['archived_document']['document_pin']['sha256']='f'*64
        with self.assertRaises((RuntimeError,ValueError)):
            self.run_reader(value,base,before,clean,[])
        value,base,before,clean=historical_reader_fixture();before['document_pin']['sha256']='f'*64
        with self.assertRaises((RuntimeError,ValueError)):
            self.run_reader(value,base,before,clean,[])

    def test_unknown_tool_alias_cannot_gain_the_special_tool_rule(self):
        value,base,before,clean=historical_reader_fixture()
        value['tool_pins']['unexpected']=pin('/tools/unexpected')
        with self.assertRaises((RuntimeError,ValueError)):
            self.run_reader(value,base,before,clean,[])

    def test_parent_final_slot_and_native_own_evidence_are_distinct(self):
        self.assertEqual(supervisor.FINAL_RECEIPT_RESERVE,256*1024)
        self.assertEqual(native.resources.FINAL_RECEIPT_RESERVE_BYTES,256*1024)
        self.assertEqual(native.LIMITS['evidence_bytes'],128*1024)
        self.assertEqual(supervisor.ENVELOPES['control'],7*2**20)
        self.assertEqual(native.CAPS,dict(fresh_bytes=9*2**30,source_bytes=591*2**20))


if __name__=='__main__':unittest.main()
