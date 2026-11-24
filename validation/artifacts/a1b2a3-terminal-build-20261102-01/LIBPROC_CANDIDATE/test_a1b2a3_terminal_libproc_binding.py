"""Pure libproc binding boundaries; no filesystem fixtures or native calls."""
from __future__ import annotations
import ast
import copy
import json
from pathlib import Path
import sys
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import a1b2a3_terminal_libproc_binding as b
import a1b2a3_terminal_libproc_binding_resources as r
import prefix_forward_terminal_libproc_supervisor as supervisor


def pin(path, sha='a'*64, size=17):
    return dict(path=str(path), sha256=sha, size_bytes=size,
                identity=[1, 2, 0o100644, 1, size, 100, 100])


def sources():
    return {p['path']: p for p in
            (pin('/synthetic/source-'+str(i)+'.py') for i in range(296))}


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
            current=current,disappearance_independently_confirmed=not current)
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
        metrics=dict(list_calls=12,task_calls=12,kill0_checks=0,batches=1,instability_retries=0,gone_retries=0),
        retries=0,retry_reasons=[],confirmed_gone=[21])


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
        self.assertEqual((b.SOURCE_COUNT,b.ROOT_COUNT),(296,225))
        self.assertEqual(b.CAPS,dict(fresh_bytes=9*2**30,source_bytes=591*2**20))
        self.assertEqual(b.LIMITS,dict(host_seconds=300,work_seconds=290,rss_bytes=512*2**20,threads=1))
        self.assertEqual(b.MODE,'first-forward-prefix-active-terminal80')
        self.assertIn('LIBPROC',b.SCHEMA)
        self.assertTrue(b.QUALIFICATION['readonly_admitted'])
        for key in ('transport_authorized','transport_started','compiler_started','execution_admitted',
                    'new_plan_created','terminal_runtime_executed','full_runtime_abi_equivalence_claimed',
                    'current_document_is_runtime_dependency','historical_resource_authority_promoted'):
            self.assertIs(b.QUALIFICATION[key],False,key)
        self.assertEqual(b.QUALIFICATION['new_attempts_authorized'],0)
        self.assertEqual(b.QUALIFICATION['scientific_acceptance'],'INDETERMINATE')

    def test_full_296_source_identity_required(self):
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
        value = observation_fixture(); value['direct_pid'] = 21
        reap = dict(pid=21,state='REAPED',reaped=True,exit_status_observed=True,raw_status=0,returncode=0)
        value['gone_evidence']['21'] = reap
        self.validate(value)
        for key,new in (('pid',99),('reaped',False),('raw_status',True),('returncode',1),('state','RUNNING')):
            bad = copy.deepcopy(value); bad['gone_evidence']['21'][key] = new
            with self.subTest(key=key),self.assertRaises(r.Refusal): self.validate(bad)


class ReadonlyBoundaryTests(PureCase):
    def test_verification_requires_exact_recollection_without_transferring_authority(self):
        value = dict(schema=b.SCHEMA,status=b.STATUS,mode=b.MODE,qualification=copy.deepcopy(b.QUALIFICATION),
                     live_dependency_pins={'/synthetic/data':pin('/synthetic/data')})
        with mock.patch.object(b,'collect',return_value=copy.deepcopy(value)):
            result = b.verify_binding(value)
        self.assertEqual((result['source_files'],result['runtime_files'],result['resource_roots']),(296,7,225))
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
            observer_qualification_pin=pin(supervisor.OBSERVER_SOURCE.parent/'MONITOR_STUDY_V2_RESULT.json.gz'),
            observer_qualification_tool_pin=pin(supervisor.OBSERVER_SOURCE.parent/'MONITOR_V2_STUDY_TOOL.json.gz'))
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
        r.validate_observer_snapshot(peak,owner_pid=10,direct_pid=20)
        with self.assertRaises(r.Refusal): r.validate_observer_report(bad,prep)


if __name__ == '__main__': unittest.main()
