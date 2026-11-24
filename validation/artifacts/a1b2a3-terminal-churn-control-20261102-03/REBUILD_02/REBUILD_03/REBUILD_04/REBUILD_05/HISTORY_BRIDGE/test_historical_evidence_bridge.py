"""Small, childless fixtures for the explicit six-root history disposition."""
from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import historical_evidence_bridge as m


LOST = {
    '/private/tmp/a1b2a3-active-build-20261031-01': (3244, 79097977),
    '/private/tmp/a1b2a3-active-export-20261031-01': (1480, 15205025),
    '/private/tmp/a1b2a3-prefix-forward-build-20261031-01': (3224, 78564501),
    '/private/tmp/a1b2a3-prefix-forward-build-20261031-02': (3244, 79149932),
    '/private/tmp/a1b2a3-prefix-forward-export-20261031-01': (1480, 15195346),
    '/private/tmp/a1b2a3-prefix-forward-export-20261031-02': (1480, 15195346),
}


def row(files=1, size=7, marker='retained'):
    return dict(state='PRESENT', files=files, bytes=size,
                metadata_sha256=m.digest(marker), symlinks={})


def forensic(expected, current):
    return dict(baseline_snapshot_sha256=m.digest(expected), observed_snapshot_sha256=m.digest(current),
        changed_roots=sorted(LOST), changed_root_count=6, unchanged_root_count=199,
        removed_file_count=14152, removed_payload_bytes=282408127,
        root_comparison={name: dict(expected=m.compact(before), current=m.compact(current[name]),
            equal=name not in LOST) for name, before in expected.items()})


def history_fixture():
    expected={str(m.ART/f'unchanged-fixture-{i:03d}'): row(marker=i) for i in range(199)}
    expected.update({name: row(count, size, name) for name, (count, size) in LOST.items()})
    current=deepcopy(expected)
    current.update({name: row(0, 0, 'observed-empty-'+name) for name in LOST})
    return expected, current, forensic(expected, current)


def full_pin(path='/permanent/receipt.json.gz'):
    return dict(path=path, sha256='a'*64, size_bytes=9,
                identity=[1, 2, 33188, 1, 9, 1234567890123456789, 1234567890123456789])


def terminal_fixture():
    pin=full_pin()
    terminal=dict(status=m.STATUS, report_pin=pin, global_admission='FAIL_OLD205_BOUNDARY')
    return dict(calls=[dict(exit_code=0, output=json.dumps(terminal))]), pin, terminal


def science_fixture():
    saved={key: {str(i): full_pin('/saved/'+key+'/'+str(i)) for i in range(count)}
           for key, count in (('original_input_pins', 10), ('staged_input_pins', 10), ('saved_output_pins', 14))}
    active=dict(evidence_pins={str(i): full_pin('/active/'+str(i)) for i in range(7)},
        scientific_acceptance='INDETERMINATE', old_claim_reusable=False,
        original_native_exit_code=None, original_native_exit_code_known=False)
    prior=dict(live_dependencies=2199, scientific_acceptance='INDETERMINATE', old_claim_reusable=False,
        old_authority_transferred=False, consumed_active=active, saved_science=saved)
    gate=dict(evidence_pins={str(i): full_pin('/gate/'+str(i)) for i in range(8)},
        output_context_pins={str(i): full_pin('/gate-context/'+str(i)) for i in range(12)},
        scientific_acceptance='INDETERMINATE', old_claim_reusable=False,
        original_native_exit_code=None, original_native_exit_code_known=False,
        new_transport_started=False, new_attempts_authorized=0, remaining_attempts=0,
        authenticated_gate_decision=dict(terminal_class='COMPLETE_JT60_INNER_NOT_PASSED'))
    return prior, gate


class HistoryTests(unittest.TestCase):
    def test_exact_six_constants_and_positive_disposition_are_not_restoration(self):
        self.assertEqual(m.LOST, LOST)
        self.assertEqual(sum(v[0] for v in LOST.values()), 14152)
        self.assertEqual(sum(v[1] for v in LOST.values()), 282408127)
        arguments=history_fixture(); before=deepcopy(arguments)
        result=m.validate_history(*arguments)
        self.assertEqual(arguments, before)
        self.assertEqual(result['unchanged_roots'], 199)
        self.assertEqual(result['historical_only_roots'], sorted(LOST))
        self.assertEqual(result['lost_files'], 14152)
        self.assertEqual(result['charged_payload_bytes_retained'], 282408127)
        self.assertEqual(result['refund_bytes'], 0)
        self.assertIs(result['original_metadata_restored'], False)
        self.assertIs(result['production_admitted'], False)

    def test_missing_unknown_or_seventh_changed_root_is_refused(self):
        for kind in ('missing', 'unknown', 'seventh', 'different-six', 'all-restored'):
            expected, current, proof=history_fixture()
            ordinary=next(name for name in current if name not in LOST)
            if kind=='missing': current.pop(ordinary)
            elif kind=='unknown': current[str(m.ART/'unknown-fixture-root')]=current.pop(ordinary)
            elif kind=='seventh':
                current[ordinary]['metadata_sha256']='f'*64
                proof=forensic(expected, current)
            elif kind=='different-six':
                lost=next(iter(LOST)); current[lost]=deepcopy(expected[lost])
                current[ordinary]['metadata_sha256']='f'*64; proof=forensic(expected, current)
            else: current=deepcopy(expected); proof=forensic(expected, current)
            with self.subTest(kind=kind), self.assertRaises(m.Refusal):
                m.validate_history(expected, current, proof)

    def test_empty_roots_cannot_reappear_or_gain_aliases_or_special_status(self):
        for kind in ('file', 'bytes', 'alias', 'absent', 'bool-files', 'float-bytes'):
            expected, current, proof=history_fixture(); name=next(iter(LOST)); now=current[name]
            if kind=='file': now['files']=1
            elif kind=='bytes': now['bytes']=1
            elif kind=='alias': now['symlinks']={'elsewhere': {'target_path': '/other/file'}}
            elif kind=='absent': now['state']='ABSENT'
            elif kind=='bool-files': now['files']=False
            else: now['bytes']=0.0
            proof=forensic(expected, current)
            with self.subTest(kind=kind), self.assertRaises(m.Refusal):
                m.validate_history(expected, current, proof)

    def test_directory_identity_drift_does_not_inherit_the_old_empty_tree_receipt(self):
        expected, current, proof=history_fixture()
        current[next(iter(LOST))]['metadata_sha256']='e'*64
        with self.assertRaises(m.Refusal):m.validate_history(expected, current, proof)

    def test_counts_old_hashes_and_forensic_equal_flags_cannot_be_forged(self):
        for kind in ('count', 'bytes', 'changed-count', 'unchanged-count', 'scope', 'old-hash',
                     'current-hash', 'old-row', 'current-row', 'equal', 'missing-row', 'extra-row'):
            expected, current, proof=history_fixture(); name=next(iter(LOST))
            if kind=='count': proof['removed_file_count']-=1
            elif kind=='bytes': proof['removed_payload_bytes']-=1
            elif kind=='changed-count': proof['changed_root_count']=5
            elif kind=='unchanged-count': proof['unchanged_root_count']=200
            elif kind=='scope': proof['changed_roots']=proof['changed_roots'][:-1]
            elif kind=='old-hash': proof['baseline_snapshot_sha256']='f'*64
            elif kind=='current-hash': proof['observed_snapshot_sha256']='f'*64
            elif kind=='old-row': proof['root_comparison'][name]['expected']['bytes']-=1
            elif kind=='current-row': proof['root_comparison'][name]['current']['metadata_sha256']='f'*64
            elif kind=='equal': proof['root_comparison'][name]['equal']=True
            elif kind=='missing-row': proof['root_comparison'].pop(name)
            else: proof['root_comparison']['/unknown']={}
            with self.subTest(kind=kind), self.assertRaises(m.Refusal):
                m.validate_history(expected, current, proof)

    def test_old_loss_sizes_cannot_change_even_with_recomputed_digests(self):
        for field in ('files', 'bytes'):
            expected, current, _=history_fixture(); expected[next(iter(LOST))][field]+=1
            with self.subTest(field=field), self.assertRaises(m.Refusal):
                m.validate_history(expected, current, forensic(expected, current))


class RootAndDependencyTests(unittest.TestCase):
    def test_full_228_membership_returns_23_later_roots_not_rule_admission(self):
        expected, _, _=history_fixture()
        later=[str(m.ART/f'later-fixture-{i:02d}') for i in range(23)]
        roots=list(expected)+later; original=roots[:]
        self.assertEqual(m.validate_root_scope(roots, expected), sorted(later))
        self.assertEqual(roots, original)

    def test_root_count_duplicates_overlap_and_relative_paths_refused(self):
        for kind in ('missing', 'extra', 'duplicate', 'nested', 'relative', 'traversal'):
            expected, _, _=history_fixture()
            roots=list(expected)+[str(m.ART/f'later-fixture-{i:02d}') for i in range(23)]
            if kind=='missing': roots.pop()
            elif kind=='extra': roots.append(str(m.ART/'one-extra-root'))
            elif kind=='duplicate': roots[-1]=roots[0]
            elif kind=='nested': roots[-1]=roots[0]+'/nested'
            elif kind=='relative': roots[-1]='relative/root'
            else: roots[-1]=str(m.ART/'later-fixture/../elsewhere')
            with self.subTest(kind=kind), self.assertRaises(m.Refusal):m.validate_root_scope(roots, expected)

    def test_missing_historical_payload_and_alias_targets_never_become_live(self):
        permanent=str(m.ART/'permanent/runtime')
        self.assertEqual(m.validate_live_path(permanent, resolved=permanent), permanent)
        for path in LOST:
            for tool in (False, True):
                with self.subTest(path=path, tool=tool), self.assertRaises(m.Refusal):
                    m.validate_live_path(path+'/source/object.o', tool=tool)
                with self.subTest(alias=path, tool=tool), self.assertRaises(m.Refusal):
                    m.validate_live_path(permanent, resolved=path+'/source/object.o', tool=tool)

    def test_general_tmp_paths_and_traversal_are_not_new_alias_exemptions(self):
        for name in ('/private/tmp/not-in-six/required.dat', '/tmp/required.dat', '/safe/../private/tmp/file', 'relative'):
            with self.subTest(path=name), self.assertRaises(m.Refusal):m.validate_live_path(name)
        for flag in (1, None, 'tool'):
            with self.subTest(flag=flag), self.assertRaises(m.Refusal):m.validate_live_path('/usr/bin/ps', tool=flag)
        self.assertEqual(m.validate_live_path('/usr/bin/ps', resolved='/bin/ps', tool=True), '/usr/bin/ps')

    def test_mutable_document_cannot_become_a_live_runtime_dependency_via_alias(self):
        with self.assertRaises(m.Refusal):m.validate_live_path(str(m.DOC))
        with self.assertRaises(m.Refusal):m.validate_live_path(str(m.ROOT/'document-alias'), resolved=str(m.DOC))


class AccountingTests(unittest.TestCase):
    def reference(self):
        return dict(projected_fresh_bytes=10312843482, projected_source_bytes=720371338,
                    projected_history_bytes=59258626817, projected_free_after_reserves_bytes=9*2**30)

    def test_removed_storage_free_space_is_offset_without_refunding_F_S_H(self):
        reference=self.reference(); before=deepcopy(reference)
        result=m.preserve_forecast(reference, current_free_delta=282408127)
        self.assertEqual(result['values'], reference)
        self.assertEqual(reference, before)
        self.assertEqual(result['loss_debt_bytes'], 282408127)
        self.assertEqual(result['refund_bytes'], 0)
        self.assertIs(result['full_global_resource_recertified'], False)
        self.assertIs(result['production_admitted'], False)

    def test_already_debited_delta_has_no_second_loss_charge(self):
        reference=self.reference()
        result=m.preserve_forecast(reference, current_free_delta=282408127,
            materialized_delta=-282408127, loss_already_debited=282408127)
        self.assertEqual(result['values'], reference)
        self.assertEqual(result['loss_already_debited_bytes'], 282408127)

    def test_explicit_current_growth_still_uses_complete_conservative_free_equation(self):
        reference=self.reference(); result=m.preserve_forecast(reference, current_free_delta=123, materialized_delta=-456)
        self.assertEqual(result['values']['projected_free_after_reserves_bytes'],
                         reference['projected_free_after_reserves_bytes']+123-456-282408127)
        for key in ('projected_fresh_bytes', 'projected_source_bytes', 'projected_history_bytes'):
            self.assertEqual(result['values'][key], reference[key])

    def test_partial_debt_bool_deltas_incomplete_ledger_and_negative_free_refused(self):
        for kwargs in ({'loss_already_debited': 1}, {'loss_already_debited': 282408128},
                       {'loss_already_debited': True}, {'current_free_delta': False}, {'materialized_delta': 0.5}):
            with self.subTest(kwargs=kwargs), self.assertRaises(m.Refusal):m.preserve_forecast(self.reference(), **kwargs)
        for kind in ('missing', 'extra', 'negative', 'bool'):
            reference=self.reference()
            if kind=='missing': reference.pop('projected_history_bytes')
            elif kind=='extra': reference['refund_bytes']=282408127
            elif kind=='negative': reference['projected_free_after_reserves_bytes']=0
            else: reference['projected_source_bytes']=True
            with self.subTest(kind=kind), self.assertRaises(m.Refusal):m.preserve_forecast(reference)


class TerminalTests(unittest.TestCase):
    def test_single_completed_tool_and_real_poll_sequence_are_accepted(self):
        tool, pin, end=terminal_fixture(); self.assertEqual(m.strict_terminal(tool, pin, m.STATUS), end)
        tool['calls'].insert(0, dict(session_id=1234, output=''))
        before=deepcopy(tool)
        self.assertEqual(m.strict_terminal(tool, pin, m.STATUS), end)
        self.assertEqual(tool, before)

    def test_missing_open_failed_or_boolean_exit_is_not_success(self):
        for kind in ('missing', 'empty', 'open', 'failed', 'bool', 'missing-code', 'early-exit', 'bool-session'):
            tool, pin, _=terminal_fixture()
            if kind=='missing': tool.pop('calls')
            elif kind=='empty': tool['calls']=[]
            elif kind=='open': tool['calls'][-1]['session_id']=1234
            elif kind=='failed': tool['calls'][-1]['exit_code']=1
            elif kind=='bool': tool['calls'][-1]['exit_code']=False
            elif kind=='missing-code': tool['calls'][-1].pop('exit_code')
            elif kind=='early-exit': tool['calls'].insert(0, dict(exit_code=0, session_id=1234))
            else: tool['calls'].insert(0, dict(session_id=True))
            with self.subTest(kind=kind), self.assertRaises(m.Refusal):m.strict_terminal(tool, pin, m.STATUS)

    def test_wrong_pin_status_extra_json_or_non_json_terminal_refused(self):
        for kind in ('hash', 'identity', 'status', 'two-json', 'prefix', 'suffix', 'null'):
            tool, pin, end=terminal_fixture()
            if kind=='hash': end['report_pin']['sha256']='b'*64
            elif kind=='identity': end['report_pin']['identity'][5]+=1
            elif kind=='status': end['status']='PASS_COMPLETE_BUILD_NO_TRANSPORT'
            encoded=json.dumps(end)
            if kind=='two-json': encoded+='\n'+json.dumps(end)
            elif kind=='prefix': encoded='warning\n'+encoded
            elif kind=='suffix': encoded+='\nextra'
            elif kind=='null': encoded='null'
            tool['calls'][-1]['output']=encoded
            # terminal_fixture intentionally shares pin with end; compare an
            # independently retained expected pin to detect all mutations.
            with self.subTest(kind=kind), self.assertRaises(m.Refusal):m.strict_terminal(tool, full_pin(), m.STATUS)


class ScienceTests(unittest.TestCase):
    def test_saved_results_and_unknown_exit_are_preserved_without_new_authority(self):
        prior, gate=science_fixture(); before=deepcopy((prior, gate)); result=m.validate_science(prior, gate)
        self.assertEqual((prior, gate), before)
        self.assertEqual(result['scientific_acceptance'], 'INDETERMINATE')
        self.assertIsNone(result['active_native_exit']); self.assertIsNone(result['gate_native_exit'])
        self.assertIs(result['native_exit_codes_known'], False); self.assertIs(result['production_admitted'], False)
        self.assertEqual(result['saved_scientific_files'], 14)

    def test_omitted_live_closure_or_scientific_role_is_refused(self):
        for kind in ('live', 'input', 'staged', 'output', 'active', 'gate', 'context'):
            prior, gate=science_fixture()
            if kind=='live': prior['live_dependencies']-=1
            elif kind in ('input', 'staged', 'output'):
                key={'input': 'original_input_pins', 'staged': 'staged_input_pins', 'output': 'saved_output_pins'}[kind]
                prior['saved_science'][key].pop('0')
            elif kind=='active': prior['consumed_active']['evidence_pins'].pop('0')
            elif kind=='gate': gate['evidence_pins'].pop('0')
            else: gate['output_context_pins'].pop('0')
            with self.subTest(kind=kind), self.assertRaises(m.Refusal):m.validate_science(prior, gate)

    def test_unknown_exit_cannot_be_promoted_to_known_zero(self):
        for target in ('active', 'gate'):
            for field, value in (('original_native_exit_code', 0), ('original_native_exit_code_known', True)):
                prior, gate=science_fixture(); changed=gate if target=='gate' else prior['consumed_active']
                changed[field]=value
                with self.subTest(target=target, field=field), self.assertRaises(m.Refusal):m.validate_science(prior, gate)

    def test_past_claim_build_or_science_success_cannot_be_transferred(self):
        for kind in ('prior-science', 'active-science', 'gate-science', 'prior-claim', 'active-claim',
                     'gate-claim', 'authority', 'transport', 'attempt', 'remaining', 'converged'):
            prior, gate=science_fixture()
            if kind=='prior-science': prior['scientific_acceptance']='PASS'
            elif kind=='active-science': prior['consumed_active']['scientific_acceptance']='PASS'
            elif kind=='gate-science': gate['scientific_acceptance']='PASS'
            elif kind=='prior-claim': prior['old_claim_reusable']=True
            elif kind=='active-claim': prior['consumed_active']['old_claim_reusable']=True
            elif kind=='gate-claim': gate['old_claim_reusable']=True
            elif kind=='authority': prior['old_authority_transferred']=True
            elif kind=='transport': gate['new_transport_started']=True
            elif kind=='attempt': gate['new_attempts_authorized']=1
            elif kind=='remaining': gate['remaining_attempts']=1
            else: gate['authenticated_gate_decision']['terminal_class']='INNER_GATE_PASSED'
            with self.subTest(kind=kind), self.assertRaises(m.Refusal):m.validate_science(prior, gate)


class AdditionalBoundaryTests(unittest.TestCase):
    def test_duplicate_json_keys_and_nonfinite_constants_refused(self):
        tool,pin,end=terminal_fixture()
        raw=json.dumps(end)
        candidates=['{"status":"bad",'+raw[1:],
            raw[:-1]+',"report_pin":'+json.dumps(pin)+'}',
            raw[:-1]+',"extra":NaN}',raw[:-1]+',"extra":Infinity}']
        for text in candidates:
            with self.subTest(text=text),self.assertRaises(m.Refusal):
                m.strict_terminal(dict(calls=[dict(exit_code=0,output=text)]),pin,m.STATUS)

    def test_explicit_405_union_refuses_unknown_project_modules_and_source_omission(self):
        original={'/frozen/source'+str(i)+'.py':full_pin('/frozen/source'+str(i)+'.py') for i in range(402)}
        names=[m.READER,*(m.HERE/n for n in m.NEW_NAMES)]
        new={str(p):full_pin(str(p)) for p in names}
        union=m.validate_declared_sources(original,new,[])
        self.assertEqual(len(union),405)
        for kind in ('missing','oversize','undeclared'):
            candidate=deepcopy(new);modules=[]
            if kind=='missing':candidate.pop(str(m.READER))
            elif kind=='oversize':candidate[str(m.HERE/m.NEW_NAMES[0])]['size_bytes']=65537
            else:modules=[SimpleNamespace(__file__=str(m.ROOT/'unlisted_fixture.py'))]
            with self.subTest(kind=kind),self.assertRaises(m.Refusal):
                m.validate_declared_sources(original,candidate,modules)

    def test_budget_denies_worker_wall_memory_and_extra_threads(self):
        for elapsed,rss,threads in [(20,1,1),(1,512*2**20,1),(1,1,2)]:
            with self.subTest(elapsed=elapsed,rss=rss,threads=threads), \
                 patch.object(m.time,'monotonic',return_value=m.STARTED+elapsed), \
                 patch.object(m,'peak',return_value=rss), \
                 patch.object(m.threading,'active_count',return_value=threads),self.assertRaises(m.Refusal):
                m.check()


    def test_free_reference_uses_same_clean_epoch_and_never_proposal_free(self):
        old=dict(projected_fresh_bytes=100,projected_source_bytes=30,
            projected_history_bytes=500,projected_free_after_reserves_bytes=1000)
        old['retained_old_control_gate_passed']=True
        proposal=dict(projected_fresh_bytes=108,projected_source_bytes=34,
            projected_history_bytes=508,projected_free_after_reserves_bytes=900000)
        got=m.same_epoch_reference(old,proposal,8,4)
        self.assertEqual(got['projected_free_after_reserves_bytes'],992)
        for key in got:
            if key!='projected_free_after_reserves_bytes':self.assertEqual(got[key],proposal[key])
        proposal['projected_source_bytes']+=1
        with self.assertRaises(m.Refusal):m.same_epoch_reference(old,proposal,8,4)


    def test_later_rules_require_the_same_declared_resource_implementation(self):
        wrong=SimpleNamespace(preparation=SimpleNamespace(proposal=object()))
        with self.assertRaises(m.Refusal):
            m.verify_later23(wrong,object(),{},lambda:None)


class ProductionLifecycleTests(unittest.TestCase):
    def scope(self):
        return SimpleNamespace(ACCOUNTING_PATHS={'build':'/reserved/W','candidate':'/reserved/K'},
            PATHS={'build':'/reserved/W/child','candidate':'/reserved/K'},MUTABLE_RELATIVE='child')

    def test_unmaterialized_default_and_explicit_live_build(self):
        r=self.scope()
        with patch.object(m.os.path,'lexists',return_value=False):
            self.assertTrue(all(m.execution_lifecycle(r,'unmaterialized',lambda:None).values()))
        with patch.object(m.os.path,'lexists',return_value=True), \
             patch.object(m.Path,'is_dir',return_value=True),patch.object(m.Path,'is_symlink',return_value=False), \
             patch.object(m.Path,'resolve',autospec=True,side_effect=lambda p:p):
            self.assertFalse(any(m.execution_lifecycle(r,'live-build',lambda:None).values()))
            with self.assertRaises(m.Refusal):m.execution_lifecycle(r,'unmaterialized',lambda:None)

    def test_unknown_state_wrong_scope_and_alias_refused(self):
        r=self.scope()
        with self.assertRaises(m.Refusal):m.execution_lifecycle(r,'allowed',lambda:None)
        r.PATHS['build']='/unreserved'
        with self.assertRaises(m.Refusal):m.execution_lifecycle(r,'live-build',lambda:None)
        with patch.object(m.os.path,'lexists',return_value=True), \
             patch.object(m.Path,'is_dir',return_value=True),patch.object(m.Path,'is_symlink',return_value=True):
            with self.assertRaises(m.Refusal):m.execution_lifecycle(self.scope(),'live-build',lambda:None)
