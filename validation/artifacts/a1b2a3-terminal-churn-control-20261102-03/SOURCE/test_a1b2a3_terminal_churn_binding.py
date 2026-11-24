"""Pure libproc binding boundaries; no filesystem fixtures or native calls."""
from __future__ import annotations
import ast
import copy
import errno
import json
from pathlib import Path
import sys
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import a1b2a3_terminal_churn_binding as b
import a1b2a3_terminal_churn_binding_resources as r
import prefix_forward_terminal_churn_supervisor as supervisor
import test_process_churn_evidence as fixture
import process_churn_native_validation as native
import a1b2a3_identity_recertification as identity


def pin(path, sha='a'*64, size=17):
    return dict(path=str(path), sha256=sha, size_bytes=size,
                identity=[1, 2, 0o100644, 1, size, 100, 100])


def sources():
    return {p['path']: p for p in
            (pin('/synthetic/source-'+str(i)+'.py') for i in range(348))}


def candidate_fixture():
    rows = [dict(path='src/source-'+str(i)+'.f') for i in range(1478)]
    manifest = dict(sources=rows+copy.deepcopy(rows[:9]))
    scope, proof = sources(), dict(exact_three_source_inverse=True)
    candidate = dict(schema=b.worker.CANDIDATE_SCHEMA, status=b.worker.CANDIDATE_STATUS,
        protocol=b.recipe.protocol(b.MODE), qualification=copy.deepcopy(b.worker.QUALIFICATION),
        temporary_build_tree_required=False,
        build_report_temporary_paths_are_historical_only=True,
        source_derivation=proof, provenance_pins=scope,
        inventory={name:b.base.compact(pin(b.CANDIDATE/name)) for name in b.worker.RUNTIME_NAMES})
    return candidate, manifest, {'src/one.f':b'one'}, proof, scope


def gate_fixture():
    pins = {role:pin(path,sha) for role,(path,sha) in b.GATE_PINS.items()}
    plan = dict(mode=b.recipe.parent.ON, output_path=str(b.GATE_OUT),
        context_path=str(b.GATE_OUT/'context'), claim_path=str(b.GATE_C/'EXECUTION_CLAIM.json'))
    auth = pin(b.GATE_C/'EXECUTION_AUTHORIZATION.json.gz')
    decision = dict(terminal_class='COMPLETE_JT60_INNER_NOT_PASSED', scientific_acceptance='INDETERMINATE')
    full = dict(status='BOUNDED_TRIAL_CLOSED_NO_RETRY', plan_pin=pins['plan'],
        authorization_pin=auth, claim_created=True, native_attempted=True,
        transport_started=True, retry_performed=False, claim_pin=pins['claim'],
        analysis_pin=pins['analysis'], authenticated_gate_decision=decision)
    result = {key:copy.deepcopy(full[key]) for key in ('status','plan_pin','authorization_pin',
        'claim_created','native_attempted','transport_started','retry_performed')}
    result.update(process_evidence_complete=True, original_initialization_unchanged=True,
                  process_evidence_pin=pins['process'])
    saved = dict(status='PASS_SAVED_GATE_TRIAL_RECHECK_NO_TRANSPORT', execution_admitted=False,
        new_transport_started=False, transport_started=False, native_attempt_authenticated=True,
        saved_transport_started=True, saved_transport_authenticated=True,
        original_initialization_unchanged=True, scientific_acceptance='INDETERMINATE',
        plan_pin=pins['plan'], original_result_pin=pins['result'], original_tool_pin=pins['tool'],
        process_evidence_pin=pins['process'], analysis_pin=pins['analysis'],
        authenticated_gate_decision=copy.deepcopy(decision))
    return plan,result,full,saved,pins


def observation_fixture():
    """A reaped high-RSS child still counts; only live rows are FD targets."""
    observed = {}
    for pid,ppid,pgid,samples,current in (
        (10,1,10,[1025,1024,1024],True),
        (20,10,20,[2049,2048,2048],True),
        (21,20,21,[17*1024,1024],False),
        (30,1,20,[1,1,1],True)):
        row = dict(pid=pid,ppid=ppid,pgid=pgid,uid=501,ruid=501,
            start_sec=100+pid,start_usec=pid,resident_bytes=samples[-1],
            identity=[pid,501,501,100+pid,pid],rss_observed_bytes=samples,
            charged_bytes=max(samples),charged_kib=(max(samples)+1023)//1024,
            current=current,disappearance_independently_confirmed=False)
        observed[str(pid)] = row
    current = {k:copy.deepcopy(v) for k,v in observed.items() if v['current']}
    charged = [[v[k] for k in ('pid','ppid','pgid','charged_kib')] for v in observed.values()]
    rows = [[v[k] for k in ('pid','ppid','pgid','charged_kib')] for v in current.values()]
    return dict(owner_pid=10,direct_pid=20,active_pgid=20,
        two_complete_closures_verified=True,final_identity_membership_verified=True,
        observation_is_not_atomic=True,child_process_started=False,
        group_cleanup_modified=False,execution_admitted=False,
        rss_rounding='ceil_each_process_bytes_to_KiB',observed_identities=observed,
        identities=current,rows=rows,charged_rss_rows=charged,
        rss_bytes=sum(x[3]*1024 for x in charged),
        current_rows_rss_bytes=sum(x[3]*1024 for x in rows),
        rss_raw_max_sum_bytes=sum(x['charged_bytes'] for x in observed.values()),
        group_members=[20,30],children={'10':[20],'20':[],'30':[]},gone_evidence={},
        metrics=dict(list_calls=12,task_calls=12,kill0_checks=0,batches=1,instability_retries=0,gone_retries=0,confirmed_exit_repairs=0,elapsed_seconds=.1,exit_boundary_events=0,exit_boundary_pending_rescans=0,exit_boundary_yield_seconds=0.),
        retries=0,retry_reasons=[],confirmed_gone=[],exit_boundary_evidence=[],repair_records=[])


def sampling_summary(*,empty=False,started=100.,finished=101.):
    summary = supervisor.new_observation(started)
    if not empty: supervisor.record_observation(summary,observation_fixture(),started+.1,started+.2)
    supervisor.close_observation(summary,finished)
    return summary


class PureCase(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(Path,'is_symlink',return_value=False)
        p.start(); self.addCleanup(p.stop)


class IdentityTests(PureCase):
    def test_new_scope_keeps_physics_and_authority_closed(self):
        self.assertEqual((b.SOURCE_COUNT,b.ROOT_COUNT),(348,228))
        self.assertEqual(b.CAPS,dict(fresh_bytes=77*2**27,source_bytes=640*2**20))
        self.assertEqual(b.LIMITS,dict(host_seconds=300,work_seconds=290,rss_bytes=512*2**20,threads=1))
        self.assertEqual(b.MODE,'first-forward-prefix-active-terminal80')
        self.assertIn('CHURN',b.SCHEMA)
        self.assertTrue(b.QUALIFICATION['readonly_admitted'])
        for key in ('transport_authorized','transport_started','compiler_started','execution_admitted',
                    'new_plan_created','terminal_runtime_executed','full_runtime_abi_equivalence_claimed',
                    'current_document_is_runtime_dependency','historical_resource_authority_promoted'):
            self.assertIs(b.QUALIFICATION[key],False,key)
        self.assertEqual(b.QUALIFICATION['new_attempts_authorized'],0)
        self.assertEqual(b.QUALIFICATION['scientific_acceptance'],'INDETERMINATE')

    def test_full_310_source_identity_required(self):
        value = sources(); self.assertIs(b.validate_sources(value),value)
        for kind in ('missing','extra','compact','path','bool-size'):
            bad = copy.deepcopy(value); key = next(iter(bad))
            if kind == 'missing': bad.pop(key)
            elif kind == 'extra': bad['/synthetic/extra.py'] = pin('/synthetic/extra.py')
            elif kind == 'compact': bad[key].pop('identity')
            elif kind == 'path': bad[key]['path'] = '/synthetic/wrong.py'
            else: bad[key]['size_bytes'] = True
            with self.subTest(kind=kind),self.assertRaises(b.Refusal): b.validate_sources(bad)

    def test_runtime_reuses_only_reserved_permanent_destination_with_full_pins(self):
        value = {name:pin(b.CANDIDATE/name) for name in b.worker.RUNTIME_NAMES}
        self.assertIs(b.validate_runtime_inventory(value),value)
        for kind in ('missing','compact','temporary','foreign'):
            bad = copy.deepcopy(value)
            if kind == 'missing': bad.pop('Dragon')
            elif kind == 'compact': bad['Dragon'].pop('identity')
            elif kind == 'temporary': bad['Dragon']['path'] = str(Path(b.worker.PATHS['build'])/'runtime/Dragon')
            else: bad['Dragon']['path'] = '/synthetic/foreign/Dragon'
            with self.subTest(kind=kind),self.assertRaises(b.Refusal): b.validate_runtime_inventory(bad)

    def test_terminal_requires_one_actual_zero_exit_and_one_json(self):
        final = dict(status='PASS',report_pin=pin('/synthetic/report'))
        self.assertEqual(b.strict_terminal(dict(calls=[dict(exit_code=0,output=json.dumps(final))])),final)
        for row in (dict(exit_code=True,output='{}'),dict(exit_code=0,session_id=3,output='{}'),
                    dict(exit_code=0,output='{}\n{}'),dict(exit_code=0,output='{"x":1,"x":2}')):
            with self.subTest(row=row),self.assertRaises(b.Refusal): b.strict_terminal(dict(calls=[row]))


class CandidateTests(PureCase):
    def test_exact_manifest_and_new_provenance_are_accepted(self):
        args = candidate_fixture()
        self.assertIs(b.validate_candidate_shape(*args),args[0]['inventory'])
        self.assertEqual(args[0]['protocol']['terminal_event_count'],748)
        self.assertEqual(args[0]['protocol']['active_window']['inner_last'],80)

    def test_old_schema_source_scope_and_execution_claims_rejected(self):
        for kind in ('schema','mode','sources','physics','temporary','proof'):
            args = list(candidate_fixture()); value = args[0]
            if kind == 'schema': value['schema'] = 'SPOT_A1B2A3_PREFIX_FORWARD_TERMINAL_COMPILED_CANDIDATE_V1'
            elif kind == 'mode': value['protocol'] = b.recipe.parent.protocol(b.recipe.parent.ON)
            elif kind == 'sources': args[-1].pop(next(iter(args[-1])))
            elif kind == 'physics': value['qualification']['terminal_snapshot_executed'] = True
            elif kind == 'temporary': value['temporary_build_tree_required'] = True
            else: value['source_derivation'] = {}
            with self.subTest(kind=kind),self.assertRaises(b.Refusal): b.validate_candidate_shape(*args)

    def test_manifest_count_basename_and_compact_archive_boundary(self):
        for kind in ('rows','unique','basename','full-pin','foreign'):
            args = list(candidate_fixture()); value,manifest,changed,_,_ = args
            if kind == 'rows': manifest['sources'].pop()
            elif kind == 'unique': manifest['sources'][9] = copy.deepcopy(manifest['sources'][10])
            elif kind == 'basename': changed['other/one.f'] = b'different'
            elif kind == 'full-pin': value['inventory']['Dragon'] = pin(b.CANDIDATE/'Dragon')
            else: value['inventory']['Dragon']['path'] = '/synthetic/Dragon'
            with self.subTest(kind=kind),self.assertRaises(b.Refusal): b.validate_candidate_shape(*args)


class SavedHistoryTests(PureCase):
    def test_consumed_gate_claim_is_preserved_and_not_transferred(self):
        self.assertIsNone(b.validate_gate_history_shape(*gate_fixture()))
        for index,key,new in ((0,'mode',b.MODE),(0,'claim_path',str(b.C/'EXECUTION_CLAIM.json')),
            (1,'original_initialization_unchanged',False),(2,'retry_performed',True),
            (2,'native_attempted',False),(3,'execution_admitted',True),
            (3,'scientific_acceptance','CONVERGED')):
            args = list(gate_fixture()); args[index][key] = new
            with self.subTest(index=index,key=key),self.assertRaises(b.Refusal): b.validate_gate_history_shape(*args)

    def test_every_fixed_historical_receipt_still_matters(self):
        for role in b.GATE_PINS:
            args = list(gate_fixture()); args[-1][role]['sha256'] = 'f'*64
            with self.subTest(role=role),self.assertRaises(b.Refusal): b.validate_gate_history_shape(*args)

    def test_saved_context_is_not_substituted_for_original_inputs(self):
        original = {str(i):pin('/synthetic/original/'+str(i),str(i)*64) for i in range(10)}
        staged = {name:dict(p,path='/synthetic/staged/'+name) for name,p in original.items()}
        saved = {p['path']:p for p in staged.values()}
        saved.update({p['path']:p for p in (pin('/synthetic/result/'+str(i)) for i in range(4))})
        b.validate_initialization_maps(original,staged,saved)
        staged['3'] = dict(staged['3'],sha256='f'*64)
        with self.assertRaises(b.Refusal): b.validate_initialization_maps(original,staged,saved)


class ObserverProofTests(unittest.TestCase):
    def validate(self,value):
        return r.validate_observer_snapshot(value,owner_pid=10,direct_pid=value['direct_pid'])

    def test_current_fd_rows_and_conservative_union_are_distinct(self):
        value = observation_fixture(); result = self.validate(value)
        self.assertGreater(result['rss_bytes'],result['current_rss_bytes'])
        self.assertEqual(result['pids'],4)
        self.assertTrue(result['only_retained_peak_recomputed'])
        self.assertFalse(result['all_sampling_history_replayed'])
        self.assertNotIn(21,[row[0] for row in value['rows']])
        self.assertIn(21,[row[0] for row in value['charged_rss_rows']])

    def test_totals_ceil_and_peak_cannot_be_replaced_by_latest_sample(self):
        for kind in ('rss','current','raw','rounding','peak','ceil'):
            value = observation_fixture()
            if kind in ('rss','current','raw'):
                key = {'rss':'rss_bytes','current':'current_rows_rss_bytes','raw':'rss_raw_max_sum_bytes'}[kind]
                value[key] -= 1
            elif kind == 'rounding': value['rss_rounding'] = 'floor'
            elif kind == 'peak': value['observed_identities']['21']['charged_bytes'] = 1024
            else: value['observed_identities']['21']['charged_kib'] += 1
            with self.subTest(kind=kind),self.assertRaises(r.Refusal): self.validate(value)

    def test_missing_current_rows_unknown_uid_and_start_reuse_are_rejected(self):
        for kind in ('row','uid','start','current','owner','child','group'):
            value = observation_fixture()
            if kind == 'row': value['rows'].pop()
            elif kind == 'uid':
                value['observed_identities']['21']['uid'] = 502
                value['observed_identities']['21']['identity'][1] = 502
            elif kind == 'start': value['observed_identities']['21']['start_sec'] += 1
            elif kind == 'current': value['identities']['20']['start_sec'] += 1
            elif kind == 'owner': value['identities'].pop('10')
            elif kind == 'child': value['children']['10'] = []
            else: value['group_members'].pop()
            with self.subTest(kind=kind),self.assertRaises(r.Refusal): self.validate(value)

    def test_consistently_accounted_unrelated_process_still_fails_closure(self):
        value = observation_fixture()
        # Change the orphan's group everywhere: the arithmetic still agrees,
        # but it is no longer a descendant or a member of the active group.
        for mapping in ('observed_identities','identities'): value[mapping]['30']['pgid'] = 99
        for rows in ('rows','charged_rss_rows'): value[rows][-1][2] = 99
        value['group_members'] = [20]
        with self.assertRaises(r.Refusal): self.validate(value)

    def test_512_mib_equality_is_rejected_after_per_pid_ceiling(self):
        value = observation_fixture()
        others = sum(row[3]*1024 for row in value['charged_rss_rows'][1:])
        amount = 512*2**20-others
        p = value['observed_identities']['10']
        p.update(resident_bytes=amount,rss_observed_bytes=[amount],charged_bytes=amount,charged_kib=amount//1024)
        value['identities']['10'] = copy.deepcopy(p)
        value['rows'][0][3] = value['charged_rss_rows'][0][3] = amount//1024
        value['rss_bytes'] = 512*2**20
        value['current_rows_rss_bytes'] = sum(row[3]*1024 for row in value['rows'])
        value['rss_raw_max_sum_bytes'] = sum(p['charged_bytes'] for p in value['observed_identities'].values())
        with self.assertRaises(r.Refusal): self.validate(value)

    def test_missing_direct_child_requires_exact_independent_raw_reap(self):
        value=fixture.snapshot(direct_gone=True)
        r.validate_observer_snapshot(value,owner_pid=100,direct_pid=200)
        for key,new in (('pid',99),('reaped',False),('raw_status',True),('returncode',1),('state','RUNNING')):
            bad=copy.deepcopy(value);bad['gone_evidence']['200'][key]=new
            with self.subTest(key=key),self.assertRaises(r.Refusal):
                r.validate_observer_snapshot(bad,owner_pid=100,direct_pid=200)



class ReadonlyBoundaryTests(PureCase):
    def test_verification_requires_exact_recollection_without_transferring_authority(self):
        value = dict(schema=b.SCHEMA,status=b.STATUS,mode=b.MODE,qualification=copy.deepcopy(b.QUALIFICATION),
                     live_dependency_pins={'/synthetic/data':pin('/synthetic/data')})
        with mock.patch.object(b,'collect',return_value=copy.deepcopy(value)):
            result = b.verify_binding(value)
        self.assertEqual((result['source_files'],result['runtime_files'],result['resource_roots']),(348,7,228))
        self.assertFalse(result['transport_started']); self.assertFalse(result['new_plan_created'])
        changed = copy.deepcopy(value); changed['live_dependency_pins'] = {}
        with mock.patch.object(b,'collect',return_value=changed),self.assertRaises(b.Refusal): b.verify_binding(value)

    def test_cli_clock_and_no_native_or_dynamic_historical_collection(self):
        source = Path(b.__file__).read_text(); tree = ast.parse(source)
        self.assertLess(source.index('STARTED = time.monotonic()'),source.index('import argparse'))
        self.assertIn('legacy.Budget(STARTED)',source)
        for row in ast.walk(tree):
            if isinstance(row,ast.Call) and isinstance(row.func,ast.Attribute):
                self.assertNotIn(row.func.attr,('run_suite','run_worker','preflight_probe','Popen','system','unlink','mkdir'))
        self.assertNotIn("registry.add(ROOT/'INPUTS_AND_RESULTS.md'",source)
        self.assertIn('resources.full_resources(budget.check,owner_started=budget.started)',source)


class ObservationSummaryTests(unittest.TestCase):
    def validate(self,value,*,global_scope=False):
        return r.validate_observation_summary(value,owner_pid=10,started=100.,finished=101.,
                                              direct_pid=20,global_scope=global_scope)

    def test_successful_summary_keeps_peak_but_does_not_claim_all_samples_replayed(self):
        summary = sampling_summary(); result = self.validate(summary)
        self.assertEqual(result['samples'],1)
        self.assertEqual(result['peak_rss_bytes'],observation_fixture()['rss_bytes'])
        self.assertFalse(result['all_sampling_history_replayed'])
        self.validate(summary,global_scope=True)

    def test_zero_sample_short_command_allowed_but_global_start_observation_required(self):
        value = sampling_summary(empty=True); result = self.validate(value)
        self.assertEqual(result['samples'],0)
        self.assertEqual(result['peak_rss_bytes'],0)
        with self.assertRaises(r.Refusal): self.validate(value,global_scope=True)
        for key,new in (('peak_snapshot',{}),('peak_rss_bytes',1),('last_sample_to_close_seconds',0.)):
            bad = copy.deepcopy(value); bad[key] = new
            with self.subTest(key=key),self.assertRaises(r.Refusal): self.validate(bad)

    def test_clock_peak_sample_count_and_backend_counters_are_cross_checked(self):
        for key,new in (('samples',True),('samples',0),('all_samples_retained',True),
            ('interval_started_monotonic',99.),('interval_finished_monotonic',102.),
            ('peak_started_monotonic',99.),('first_sample_delay_seconds',0.),
            ('last_sample_to_close_seconds',0.),('peak_rss_bytes',1),
            ('maximum_current_pids',1),('maximum_charged_pids',1),
            ('maximum_finish_to_next_start_seconds',.1),('total_observer_seconds',float('nan'))):
            bad = sampling_summary(); bad[key] = new
            with self.subTest(key=key),self.assertRaises(r.Refusal): self.validate(bad)
        for key,new in (('batches',2),('instability_retries',1),('task_calls',2),('list_calls',True)):
            bad = sampling_summary(); bad['backend_counters'][key] = new
            with self.subTest(counter=key),self.assertRaises(r.Refusal): self.validate(bad)

    def fixture(self):
        source = pin(supervisor.OBSERVER_SOURCE)
        scope = sources(); scope.pop(next(iter(scope))); scope[source['path']] = source
        prep = dict(source_pins=scope,observer_source_pin=source,
            observer_policy=dict(supervisor.OBSERVER_POLICY),
            observer_qualification_pin=pin(HERE/'EXIT_NATIVE_RESULT.json.gz'),
            observer_qualification_tool_pin=pin(HERE/'EXIT_NATIVE_RESULT_TOOL_RETURN.json'))
        global_summary = sampling_summary()
        row = dict(pid=20,start_monotonic=100.3,end_monotonic=100.4,
                   process_observation=sampling_summary(empty=True,started=100.3,finished=100.4))
        report = dict(owner_pid=10,owner_started=100.,finished_monotonic=101.,environment=dict(uid=501,euid=501),
            commands=[row],workers=[],process_observation=global_summary,
            sampled_tree_peak_bytes=global_summary['peak_rss_bytes'],
            sampled_peak_process_rows=global_summary['peak_snapshot']['charged_rss_rows'],
            **supervisor.observer_fields(prep))
        return report,prep

    def test_report_requires_global_pre_worker_observation_and_separate_raw_closeout(self):
        report,prep = self.fixture(); result = r.validate_observer_report(report,prep)
        self.assertEqual(result['rows'],1)
        self.assertEqual(result['per_row_samples'],0)
        self.assertTrue(result['independent_raw_closeout_validated_separately'])
        self.assertFalse(result['all_sampling_history_replayed'])
        for kind in ('global-empty','peak-total','peak-rows','policy','qualification'):
            bad = copy.deepcopy(report)
            if kind == 'global-empty': bad['process_observation'] = sampling_summary(empty=True)
            elif kind == 'peak-total': bad['sampled_tree_peak_bytes'] -= 1
            elif kind == 'peak-rows': bad['sampled_peak_process_rows'] = []
            elif kind == 'policy': bad['observer_policy']['poll_seconds'] = 1.
            else: bad['observer_qualification_pin']['sha256'] = 'f'*64
            with self.subTest(kind=kind),self.assertRaises((r.Refusal,supervisor.Refusal)):
                r.validate_observer_report(bad,prep)

    def test_report_binds_observed_uid_to_host_and_direct_child_to_active_group(self):
        report,prep = self.fixture()
        bad = copy.deepcopy(report); bad['environment']['euid'] = 502
        # The snapshot remains internally consistent; actual Host identity is
        # a separate report obligation, not inferred from matching PID UIDs.
        r.validate_observer_snapshot(bad['process_observation']['peak_snapshot'],owner_pid=10,direct_pid=20)
        with self.assertRaises(r.Refusal): r.validate_observer_report(bad,prep)
        bad = copy.deepcopy(report); peak = bad['process_observation']['peak_snapshot']
        peak['active_pgid'] = 99
        for mapping in ('identities','observed_identities'):
            for pid in ('20','30'): peak[mapping][pid]['pgid'] = 99
        for field in ('rows','charged_rss_rows'):
            for row in peak[field]:
                if row[0] in (20,30): row[2] = 99
        bad['sampled_peak_process_rows'] = copy.deepcopy(peak['charged_rss_rows'])
        with self.assertRaises(r.Refusal):r.validate_observer_snapshot(peak,owner_pid=10,direct_pid=20)
        with self.assertRaises(r.Refusal): r.validate_observer_report(bad,prep)


def exit_snapshot(*,started=100.11):
    value=observation_fixture();process=value['observed_identities']['30']
    task={key:process[key] for key in ('pid','ppid','pgid','uid','ruid','start_sec','start_usec','resident_bytes')}
    partial=dict(charged_rss_rows=copy.deepcopy(value['charged_rss_rows']),rss_bytes=value['rss_bytes'],
        identities={key:{name:copy.deepcopy(p[name]) for name in ('identity','rss_observed_bytes','charged_bytes')}
                    for key,p in value['observed_identities'].items()})
    event=dict(seq=1,operation=dict(api='task_info',kind=None),pid=30,errno=errno.ESRCH,batch=1,
        started_monotonic=started,finished_monotonic=started+.01,prior_identity=process['identity'],
        kill0=[dict(state='EXISTS',errno=None)],raw_exit=None,partial_observed=partial,
        decision='PENDING_RESCAN',resolution=dict(kind='READABLE_TASK',identity=process['identity'],
            task=task,monotonic=started+.02))
    value['exit_boundary_evidence']=[event]
    value['metrics'].update(batches=2,instability_retries=1,kill0_checks=1,exit_boundary_events=1,
        exit_boundary_pending_rescans=1,exit_boundary_yield_seconds=.002)
    value['retries']=1
    value['retry_reasons']=[dict(kind='membership_instability',message='existing PID remains readable')]
    value['metrics']['elapsed_seconds']=.1
    return value


class ExitEvidenceTests(unittest.TestCase):
    def test_pending_boundary_must_resolve_without_losing_identity_or_partial_rss(self):
        value=exit_snapshot()
        result=r.validate_observer_snapshot(value,owner_pid=10,direct_pid=20)
        self.assertEqual(result['rss_bytes'],value['rss_bytes'])
        for kind in ('unresolved','reused','dropped-rss','counter','yield','refused','direct'):
            bad=copy.deepcopy(value);event=bad['exit_boundary_evidence'][0]
            if kind=='unresolved':event['resolution']=None
            elif kind=='reused':event['resolution']['identity'][3]+=1
            elif kind=='dropped-rss':
                event['partial_observed']['identities']['21']['charged_bytes']+=1024
            elif kind=='counter':bad['metrics']['exit_boundary_events']=0
            elif kind=='yield':bad['metrics']['exit_boundary_yield_seconds']=0.
            elif kind=='refused':event['decision']='REFUSED'
            else:
                event['pid']=20;event['prior_identity']=None
                event['resolution']['task']['pid']=20;event['resolution']['identity'][0]=20
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):
                r.validate_observer_snapshot(bad,owner_pid=10,direct_pid=20)

    def test_nonpeak_events_survive_complete_per_sample_summary(self):
        summary=supervisor.new_observation(100.)
        supervisor.record_observation(summary,observation_fixture(),100.1,100.2)
        supervisor.record_observation(summary,exit_snapshot(started=100.41),100.4,100.5)
        supervisor.close_observation(summary,101.)
        result=r.validate_observation_summary(summary,owner_pid=10,started=100.,finished=101.,direct_pid=20)
        self.assertEqual(result['samples'],2)
        self.assertEqual(summary['peak_snapshot']['exit_boundary_evidence'],[])
        self.assertEqual(summary['exit_boundary_evidence'][0]['sample_index'],2)
        for kind in ('dropped','sample','time','yield','nan'):
            bad=copy.deepcopy(summary)
            if kind=='dropped':bad['exit_boundary_evidence']=[]
            elif kind=='sample':bad['exit_boundary_evidence'][0]['sample_index']=3
            elif kind=='time':bad['exit_boundary_evidence'][0]['event']['resolution']['monotonic']=102.
            elif kind=='yield':bad['backend_counters']['exit_boundary_yield_seconds']+=.002
            else:bad['backend_counters']['exit_boundary_yield_seconds']=float('nan')
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):
                r.validate_observation_summary(bad,owner_pid=10,started=100.,finished=101.,direct_pid=20)

    def test_global_and_command_event_indices_and_host_identity_match(self):
        report,prep=ObservationSummaryTests().fixture()
        value=exit_snapshot(started=100.41)
        child=supervisor.new_observation(100.3)
        supervisor.record_observation(child,value,100.4,100.5);supervisor.close_observation(child,100.8)
        report['commands'][0].update(end_monotonic=100.8,process_observation=child)
        complete=supervisor.new_observation(100.)
        supervisor.record_observation(complete,observation_fixture(),100.1,100.2)
        supervisor.record_observation(complete,value,100.4,100.5);supervisor.close_observation(complete,101.)
        report['process_observation']=complete
        result=r.validate_observer_report(report,prep)
        self.assertEqual(result['per_row_samples'],1)
        for kind in ('global-only','offset','host-uid'):
            bad=copy.deepcopy(report)
            if kind=='global-only':bad['commands'][0]['process_observation']['exit_boundary_evidence']=[]
            elif kind=='offset':bad['process_observation']['exit_boundary_evidence'][0]['sample_index']=1
            else:
                event=bad['process_observation']['exit_boundary_evidence'][0]['event']
                event['prior_identity'][1]=502
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):r.validate_observer_report(bad,prep)


def retry_boundary_fixture():
    source=sources();bridgepin=pin(r.proposal.BASELINE);anchors={bridgepin['path']:bridgepin}
    oldroots=[r.PATHS['export'],r.PATHS['candidate'],*(f'/synthetic/retained-{i}' for i in range(223))]
    exportpin=pin(r.proposal.EXPORT_MANIFEST)
    relative=str(r.proposal.EXPORT_MANIFEST.relative_to(Path(r.PATHS['export'])))
    retained={role:dict(root=r.proposal.inherited.ACCOUNTING_PATHS[role],
        directory_identity=None,files={},directories={},symlinks={},physical_bytes=0,source_bytes=0)
        for role in ('export','build','control','backup')}
    retained['export']['files'][relative]=exportpin
    bridge=dict(clean_report=dict(old_resources=dict(root_paths=oldroots,retained={'all_prior_roots':True}),
                                  retained_snapshots=retained))
    roots=r.proposal.complete_roots(bridge)
    outside=dict(retained_roots=retained,new_scope=dict(r.PATHS),execution_outside_usage=dict(build=0,control=0))
    # A real retained directory inventory is checked independently by resources;
    # this fixture exercises only the pure exact boundary comparison.
    effective=r.proposal.execution_budget_from_usage(outside['execution_outside_usage'])
    prep=dict(paths=dict(r.PATHS),accounting_paths=dict(r.proposal.ACCOUNTING_PATHS),failure_boundary_pin=bridgepin,
        readonly_export_pin=exportpin,authorization_pin=pin(r.C/'RESOURCE_AUTHORIZATION.json.gz'),
        tool_pins={'python':pin('/synthetic/python')},tool_aliases={'python':'/synthetic/python'},
        environment={'current_host':True},**copy.deepcopy(effective))
    value=dict(schema=r.preparation_module.BASELINE_SCHEMA,status=r.preparation_module.BASELINE_STATUS,
        source_pins=source,source_closure_sha256=r.digest(source),root_paths=roots,
        bridge_pins={'bridge_pin':bridgepin},transport_started=False,compiler_started=False,
        execution_outside_snapshot=outside,**copy.deepcopy(prep),budget={},
        retained=dict(old_root_count=225,all_original_roots_and_reserves_retained=True,readonly_export_unchanged=True,
            retained_snapshots_sha256=r.digest(retained),original_retained=bridge['clean_report']['old_resources']['retained']))
    return value,source,bridge,anchors,prep


class RetryScopeTests(PureCase):
    def test_temporary_pin_is_checked_as_archived_bytes_without_live_path_access(self):
        value=pin(r.proposal.EXPORT_MANIFEST)
        with mock.patch.object(Path,'is_symlink',side_effect=AssertionError('live temporary lookup')):
            self.assertIs(r.validate_historical_pin(value),value)
        for kind in ('compact','size','hash','identity','relative'):
            bad=copy.deepcopy(value)
            if kind=='compact':bad.pop('identity')
            elif kind=='size':bad['size_bytes']=True
            elif kind=='hash':bad['sha256']='z'*64
            elif kind=='identity':bad['identity'][4]+=1
            else:bad['path']='relative/manifest'
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):r.validate_historical_pin(bad)

    def test_execution_children_and_parent_debts_match_all_five_prepared_fields(self):
        value,_,_,_,prep=retry_boundary_fixture()
        self.assertIs(r.validate_execution_scope(value,prep),value)
        self.assertEqual(r.PATHS['build'],r.proposal.ACCOUNTING_PATHS['build'])
        self.assertEqual(r.PATHS['control'],r.proposal.ACCOUNTING_PATHS['control'])
        self.assertEqual(value['execution_envelopes']['export'],0)
        for key in ('accounting_paths','failure_boundary_pin','readonly_export_pin','source_envelopes','execution_envelopes'):
            bad=copy.deepcopy(value);bad[key]={}
            with self.subTest(key=key),self.assertRaises(r.Refusal):r.validate_execution_scope(bad,prep)

    def test_frozen_failure_and_original_export_are_historical_not_live_tmp_dependencies(self):
        args=retry_boundary_fixture();args[0]['document_pin']=pin('/synthetic/historical-doc')
        with mock.patch.object(r.preparation_module,'validate_budget'),mock.patch.object(r.proposal,'validate_snapshots_shape',side_effect=lambda x:x):
            self.assertIs(r.validate_frozen_boundary(*args),args[0])
        for kind in ('root','failure','export','debt','authority','source','boundary'):
            bad=list(retry_boundary_fixture());value=bad[0]
            if kind=='root':value['root_paths']=value['root_paths'][:-1]+[r.PATHS['build']]
            elif kind=='failure':value['failure_boundary_pin']=pin(r.C/'old-failure.json.gz')
            elif kind=='export':value['readonly_export_pin']=pin('/synthetic/export')
            elif kind=='debt':value['execution_outside_snapshot']['execution_outside_usage']['build']=1
            elif kind=='authority':value['authorization_pin']=pin('/synthetic/old-auth')
            elif kind=='source':value['source_closure_sha256']='0'*64
            else:value['retained']['retained_snapshots_sha256']='0'*64
            with self.subTest(kind=kind),mock.patch.object(r.preparation_module,'validate_budget'),mock.patch.object(r.proposal,'validate_snapshots_shape',side_effect=lambda x:x),self.assertRaises((r.Refusal,identity.Refusal)):
                r.validate_frozen_boundary(*bad)

    def test_accounting_does_not_add_child_roots_or_refund_old_parent_reservations(self):
        roots=[*r.RESOURCE_PATHS.values(),*(f'/synthetic/retained-{i}' for i in range(223))]
        ledger=dict(root_count=228,root_paths=roots,physical_envelopes=r.proposal.PHYSICAL,
            source_envelopes=r.proposal.SOURCE,external_envelope_bytes=r.proposal.EXTERNAL,
            accounting_paths=r.proposal.ACCOUNTING_PATHS,execution_paths=r.PATHS)
        r.validate_accounting_scope(ledger)
        for key,new in (('root_count',227),('execution_paths',r.proposal.ACCOUNTING_PATHS),
            ('accounting_paths',{}),('external_envelope_bytes',0)):
            bad=copy.deepcopy(ledger);bad[key]=new
            with self.subTest(key=key),self.assertRaises(r.Refusal):r.validate_accounting_scope(bad)
        bad=copy.deepcopy(ledger);bad['root_paths'][-1]=r.PATHS['build']
        with self.assertRaises(r.Refusal):r.validate_accounting_scope(bad)



class SameBatchRepairTests(unittest.TestCase):
    def test_independent_reader_accepts_two_complete_restarts_in_one_batch(self):
        value=fixture.snapshot(2)
        result=r.validate_observer_snapshot(value,owner_pid=100,direct_pid=200)
        self.assertEqual(result['confirmed_exit_repairs'],2)
        self.assertGreater(result['rss_bytes'],result['current_rss_bytes'])
        for kind in ('missing','wrong-start','old-counter','unqualified'):
            bad=copy.deepcopy(value)
            if kind=='missing':bad['repair_records'].pop()
            elif kind=='wrong-start':bad['repair_records'][0]['restart_from']='final_task'
            elif kind=='old-counter':bad['metrics']['gone_retries']=2
            else:bad['final_identity_membership_verified']=False
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):
                r.validate_observer_snapshot(bad,owner_pid=100,direct_pid=200)

    def test_nonpeak_repairs_are_required_and_bound_to_same_sample(self):
        value=fixture.snapshot(2)
        summary=supervisor.new_observation(9.)
        supervisor.record_observation(summary,value,10.,10.5)
        supervisor.close_observation(summary,11.)
        r.validate_observation_summary(summary,owner_pid=100,started=9.,finished=11.,direct_pid=200)
        self.assertEqual(len(summary['repair_records']),2)
        for kind in ('dropped','offset','counter','restart'):
            bad=copy.deepcopy(summary)
            if kind=='dropped':bad['repair_records'].pop()
            elif kind=='offset':bad['repair_records'][0]['sample_index']=2
            elif kind=='counter':bad['backend_counters']['confirmed_exit_repairs']=1
            else:bad['repair_records'][0]['repair']['restart_from']='second_closure'
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):
                r.validate_observation_summary(bad,owner_pid=100,started=9.,finished=11.,direct_pid=200)


def native_driver_fixture():
    snap=fixture.snapshot(2);targets=[400,401];releases=[]
    for index,pid in enumerate(targets):
        proof=snap['observed_identities'][str(pid)]
        task={k:proof[k] for k in ('pid','ppid','pgid','uid','ruid','start_sec','start_usec','resident_bytes')}
        task['resident_bytes']=proof['rss_observed_bytes'][0]
        receipt=dict(pid=pid,wait_pid=pid,raw_status=0,returncode=0)
        raw=(json.dumps(receipt,sort_keys=True)+'\n').encode()
        rp=pin(native.paths('rapid-normal-exit')['reaped'+str(index)],native.hashlib.sha256(raw).hexdigest(),len(raw))
        releases.append(dict(index=index,pid=pid,task_call=2,started_monotonic=9.1+index*.1,
            finished_monotonic=9.15+index*.1,first_task=task,raw_wait=receipt,raw_wait_pin=rp))
    return dict(pid=200,ready=dict(target_pids=targets),
        observer_samples=[dict(started=9.,finished=11.,snapshot=snap)],
        helper_reap=dict(reaps=[x['raw_wait'] for x in releases]),
        timing_driver=dict(kind='two-confirmed-exits-before-second-task-read',
            kernel_results_synthesized=False,production_observer_source_modified=False,targets=targets,releases=releases))


class NativeTimingWitnessTests(unittest.TestCase):
    def test_two_real_waits_and_pre_release_rss_are_required(self):
        value=native_driver_fixture()
        self.assertIs(native.validate_two_exit_driver(value),value['timing_driver'])
        for kind in ('synthesized','modified','missing-release','late-release','bad-wait','zero-rss','missing-rss','wrong-pin','different-stdout','batches'):
            bad=copy.deepcopy(value);driver=bad['timing_driver'];release=driver['releases'][0]
            if kind=='synthesized':driver['kernel_results_synthesized']=True
            elif kind=='modified':driver['production_observer_source_modified']=True
            elif kind=='missing-release':driver['releases'].pop()
            elif kind=='late-release':release['finished_monotonic']=12.
            elif kind=='bad-wait':release['raw_wait']['raw_status']=1
            elif kind=='zero-rss':release['first_task']['resident_bytes']=0
            elif kind=='missing-rss':bad['observer_samples'][0]['snapshot']['observed_identities'].pop('400')
            elif kind=='wrong-pin':release['raw_wait_pin']['path']='/unbound/reap'
            elif kind=='different-stdout':bad['helper_reap']['reaps'][0]['returncode']=7
            else:bad['observer_samples'][0]['snapshot']['metrics']['batches']=2
            with self.subTest(kind=kind),self.assertRaises(RuntimeError):native.validate_two_exit_driver(bad)

    def test_helpers_use_literal_barriers_and_native_limits_not_build_or_transport(self):
        jobs=native.expected_jobs('/synthetic/python')
        self.assertEqual([j['case'] for j in jobs],list(native.CASES))
        self.assertEqual([j['timeout_seconds'] for j in jobs],[20]*3)
        self.assertEqual(native.PARENT_PREPARATION.parent.name,'REBUILD_02')
        self.assertEqual(native.SOURCE_COUNT,348)
        self.assertEqual(native.STATUS,'PASS_CHURN_BOUNDARY_NATIVE_QUALIFICATION_NO_BUILD')
        self.assertNotIn('Dragon',native.CHILD)
        self.assertIn('os.waitpid(pid,0)',native.CHILD)
        self.assertIn("barrier(exit_now+'.'+str(index))",native.CHILD)
        self.assertIn('self.api.task_info(pid)',Path(native.__file__).read_text())


if __name__ == '__main__': unittest.main()

