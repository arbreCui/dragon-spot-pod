"""Pure protocol and new-runtime continuation regressions; never start native."""
from __future__ import annotations
import contextlib
import copy
import hashlib
import io
import importlib.util
import json
import math
import os
import re
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock

import a1b2a3_axial_residual_readback as residual
import a1b2a3_axial_grouped_readback as grouped
import a1b2a3_axial_grouped as driver
import a1b2a3_axial_grouped_fd as fd


def phase(event, it=0, jt=0, ig=0, **values):
    row = dict(event=event, it=it, jt=jt, ig=ig, igdeb=0, igbeg=0,
               inner_state=0, iunk_eval=0, mask=0,
               **{key: 0. for key in residual.REAL_FIELDS})
    row.update(values)
    return row


def log(events):
    lines, configured = [], False
    for seq, event in enumerate(events, 1):
        if event['event'] == 'SOLVER_CONFIG': configured = True
        row = dict(seq=seq, maxout=500 if configured else 0,
                   maxinr=740 if configured else 0, ngrp=370 if configured else 0, elapsed=(seq-1)*0.001)
        row.update(event)
        parts = []
        for key in residual.FIELDS:
            if key in residual.FLOAT_FIELDS:
                mantissa, exponent = format(row[key], '.16E').split('E')
                value = mantissa+'E'+exponent[0]+exponent[1:].zfill(3)
                parts.append(key+'= '+value)
            else: parts.append(key+'='+str(row[key]))
        lines.append(' SPOT_RESIDUAL_V1 '+' '.join(parts)+'\n')
    return ''.join(lines)


def prefix():
    return [phase(event) for event in residual.PREAMBLE] + [phase('SOLVER_CONFIG', mask=3,
        **{key: residual.EPSILON for key in ('epsinr', 'epsout', 'epsunk')})]


def inner(it, jt, value=None, *, begin=1, end=1):
    value = residual.EPSILON/2 if value is None else value
    rows = [phase('INNER_BEGIN', it, jt, igdeb=begin), phase('SWEEP_BEGIN', it, jt, igdeb=begin)]
    if (it, jt) == (1, 1):
        for ig in residual.GROUP_SAMPLES:
            if ig >= begin: rows += [phase('GROUP_BEGIN', it, jt, ig), phase('GROUP_END', it, jt, ig)]
    rows += [phase('SWEEP_END', it, jt, igdeb=begin), phase('CHECK_BEGIN', it, jt, igdeb=begin)]
    values = dict(mask=1, igdeb=end, igbeg=begin, einn=value, epsinr=residual.EPSILON)
    rows += [phase('INNER_CHECK', it, jt, **values), phase('INNER_PASS' if value < residual.EPSILON else 'INNER_CONTINUE',
             it, jt, inner_state=1 if value < residual.EPSILON else 0, **values), phase('INNER_END', it, jt, igdeb=end)]
    return rows


def outer_end(it, *, passing=False, inner_value=None, inner_state=1, igdeb=1):
    value = residual.EPSILON/2 if inner_value is None else inner_value
    values = dict(mask=2, igdeb=igdeb, inner_state=inner_state,
        einn=value, epsinr=residual.EPSILON, epsout=residual.EPSILON, epsunk=residual.EPSILON,
        eext=residual.EPSILON/2 if passing else residual.EPSILON*2,
        eunk=residual.EPSILON/2 if passing else 0., iunk_eval=int(passing))
    return [phase('OUTER_CHECK', it, **values), phase('OUTER_PASS' if passing else 'OUTER_CONTINUE', it, **values), phase('OUTER_END', it)]


def complete():
    rows = prefix()+[phase('B1_INIT_BEGIN'), phase('B1_INIT_END')]
    for it in (1, 2):
        rows += [phase('OUTER_BEGIN', it)] + inner(it, 1)
        rows += [phase('B1_OUTER_BEGIN', it), phase('B1_OUTER_END', it)] + outer_end(it, passing=it == 2)
    return rows + [phase('TERMINAL_PASS', 2)] + [phase(event) for event in residual.TAIL]


def pin(path, index=1):
    return dict(path=str(path), sha256='%064x' % index, size_bytes=5, identity=[1, index, 33188, 1, 5, 6, 7])


class NoExecution(unittest.TestCase):
    def setUp(self):
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        for name in ('subprocess.Popen', 'os.system', 'os.execve', 'os.execv', 'os.execvp', 'os.execvpe'):
            self.stack.enter_context(mock.patch(name, side_effect=AssertionError('native/subprocess forbidden in residual unit test')))



def group_line(row, seq):
    values = dict(row, seq=seq)
    parts = []
    for key in grouped.FIELDS[row['event']]:
        value = values[key]
        if key in grouped.REAL_FIELDS:
            mantissa, exponent = format(value, '.16E').split('E')
            value = ' '+mantissa+'E'+exponent[0]+exponent[1:].zfill(3)
        parts.append(key+'='+str(value))
    return 'SPOT_GROUPED_V1 '+' '.join(parts)+'\n'


def group_bundle(check, elapsed):
    it, jt, start, value = (check[k] for k in ('it','jt','igbeg','einn'))
    full = it == 1 and jt in grouped.FULL_INNERS
    total = 371-start; selected = total if full else min(3,total)
    rows = [dict(event='BEGIN',it=it,jt=jt,mode='FULL' if full else 'TOP',igbeg=start,igend=370,
                 total=total,selected=selected,nreg=384,nunk=1800)]
    for rank in range(1,selected+1):
        rows.append(dict(event='ROW',it=it,jt=jt,rank=rank,ig=start+rank-1,numer=value,denom=1.,ratio=value,
            diff_region=1,diff_index=1,old=0.,new=value,den_region=2,den_index=4,den_new=1.,
            neg_old=0,neg_new=0,zero_den=0,finite=1,witness_ok=1))
    rows.append(dict(event='END',it=it,jt=jt,count=selected,captured=total,ratio_count=total,
        finite_count=total,zero_den_count=0,max_ig=start,max_ratio=value,einn=value,reduce_ok=1,witnesses_ok=1,
        accel=0,ncptm=4,nctot=3,zmu=1.,after_inner_accel=1,elapsed=elapsed))
    return rows


def group_log(events, mutate=lambda rows: None):
    phase_lines = log(events).splitlines(keepends=True)
    mixed, groups = [], []
    for index, (event, line) in enumerate(zip(events,phase_lines,strict=True)):
        if event['event'] == 'INNER_CHECK':
            block = group_bundle(event,(index-0.5)*0.001)
            groups.extend(block); mixed.extend(block)
        mixed.append(line)
    mutate(groups)
    seq = 0; output = []
    for item in mixed:
        if isinstance(item,str): output.append(item)
        else:
            seq += 1; output.append(group_line(item,seq))
    return ''.join(output)


def continuing(count=2):
    rows = prefix()+[phase('OUTER_BEGIN',1)]
    for jt in range(1,count+1): rows.extend(inner(1,jt,1.))
    return rows


class ParserTests(NoExecution):
    def test_complete_return_has_independent_selected_readback_without_science(self):
        report = grouped.parse(group_log(complete()))
        self.assertEqual(report['status'],'OBSERVED_SOLVER_RETURN')
        self.assertEqual(report['completed_grouped_checks'],2)
        self.assertEqual(len(report['grouped_blocks'][0]['rows']),370)
        self.assertEqual(len(report['grouped_blocks'][1]['rows']),3)
        self.assertFalse(report['scientific_readback_granted'])
        self.assertFalse(report['physics_qualified'])
        self.assertIn('not equation residual',report['quantity'])

    def test_full_snapshot25_38_cover_all_active_groups_and_every_inner_is_continuous(self):
        rows = prefix()+[phase('OUTER_BEGIN',1)]
        for jt in range(1,40): rows.extend(inner(1,jt,1.,begin=jt,end=jt+1))
        report = grouped.parse(group_log(rows))
        self.assertEqual(report['completed_grouped_checks'],39)
        self.assertEqual([b['begin']['jt'] for b in report['grouped_blocks'] if b['begin']['mode']=='FULL'],[1,25,38])
        block = report['grouped_blocks'][37]
        self.assertEqual([r['ig'] for r in block['rows']],list(range(38,371)))
        self.assertEqual(block['inner_check']['igdeb'],39)
        self.assertFalse(report['scientific_readback_granted'])

    def test_exact_witness_ratio_reduction_mapping_and_hidden_group_flags_required(self):
        changes = [('ROW','numer',0.5),('ROW','ratio',math.nextafter(1.,2.)),('ROW','denom',0.),
          ('ROW','diff_region',385),('ROW','diff_index',2),('ROW','den_index',1),('ROW','finite',0),
          ('ROW','zero_den',1),('ROW','witness_ok',0),('ROW','old',-1.),('ROW','new',-1.),
          ('END','max_ratio',0.5),('END','einn',0.5),('END','max_ig',2),('END','reduce_ok',0),
          ('END','witnesses_ok',0),('END','finite_count',369),('END','zero_den_count',1),
          ('END','captured',369),('END','ratio_count',369),('END','accel',1),('END','ncptm',3),
          ('END','nctot',4),('END','zmu',2.),('END','after_inner_accel',0)]
        for event,key,value in changes:
            def change(items): next(r for r in items if r['event']==event and r['jt']==2)[key]=value
            with self.subTest(event=event,key=key), self.assertRaises(grouped.GroupedRefusal):
                grouped.parse(group_log(continuing(),change))

    def test_signed_flux_and_distinct_argmax_witnesses_are_accepted(self):
        def change(items):
            for row in items:
                if row['event']=='ROW':
                    row.update(old=0.,new=-1.,den_new=-1.,neg_new=2)
        report = grouped.parse(group_log(continuing(),change))
        self.assertEqual(report['last_grouped_block']['dominant']['neg_new'],2)
        self.assertNotEqual(report['last_grouped_block']['dominant']['diff_region'],report['last_grouped_block']['dominant']['den_region'])

    def test_top_ties_full_order_scope_and_dimensions_cannot_drift(self):
        changes = [('BEGIN','mode','TOP',1),('BEGIN','mode','FULL',2),('BEGIN','total',369,2),
                   ('BEGIN','selected',2,2),('BEGIN','nreg',3,2),('BEGIN','nunk',1799,2),
                   ('ROW','ig',2,1),('ROW','rank',2,2),('ROW','ig',3,2)]
        for event,key,value,jt in changes:
            def change(items): next(r for r in items if r['event']==event and r['jt']==jt)[key]=value
            with self.subTest(key=key,jt=jt), self.assertRaises(grouped.GroupedRefusal):
                grouped.parse(group_log(continuing(),change))

    def test_group_evidence_cannot_be_missing_duplicate_or_outside_check(self):
        text = group_log(continuing())
        lines = text.splitlines(keepends=True)
        without = ''.join(line for line in lines if 'SPOT_GROUPED_V1' not in line)
        with self.assertRaises(grouped.GroupedRefusal): grouped.parse(without)
        for old,new in (('seq=2 event=ROW','seq=3 event=ROW'),('event=ROW it=1 jt=1','event=ROW it=1 jt=2')):
            with self.assertRaises(grouped.GroupedRefusal): grouped.parse(text.replace(old,new,1))
        idx = next(i for i,s in enumerate(lines) if 'SPOT_GROUPED_V1' in s)
        misplaced = ''.join(lines[:idx-1]+[lines[idx]]+[lines[idx-1]]+lines[idx+1:])
        with self.assertRaises(grouped.GroupedRefusal): grouped.parse(misplaced)

    def test_nonfinite_unknown_protocol_and_false_typed_values_refused(self):
        text=group_log(continuing())
        for replacement in ('NaN','Infinity','-Infinity','1.0000000000000000E+309','true'):
            with self.subTest(value=replacement), self.assertRaises(grouped.GroupedRefusal):
                grouped.parse(text.replace('numer= 1.0000000000000000E+000','numer= '+replacement,1))
        for old,new in (('SPOT_GROUPED_V1','SPOT_GROUPED_V2'),('nreg=384','nreg=True'),('witness_ok=1','witness_ok=2')):
            with self.assertRaises(grouped.GroupedRefusal): grouped.parse(text.replace(old,new,1))

    def test_group_elapsed_must_fit_actual_phase_interval(self):
        for value in (0.,100.,-1.):
            def change(items): next(r for r in items if r['event']=='END')['elapsed']=value
            with self.subTest(value=value), self.assertRaises(grouped.GroupedRefusal):
                grouped.parse(group_log(continuing(),change))

    def test_valid_cut_group_tail_is_only_uncompleted_diagnostic(self):
        text=group_log(continuing())
        lines=text.splitlines(keepends=True)
        index=next(i for i,line in enumerate(lines) if 'event=END it=1 jt=2' in line)
        report=grouped.parse(''.join(lines[:index])+lines[index].rstrip('\n'))
        self.assertEqual(report['completed_grouped_checks'],1)
        self.assertIsNotNone(report['incomplete_grouped_block'])
        self.assertFalse(report['truncated_final_record']['completed_event'])
        self.assertEqual(report['status'],'OBSERVED_PARTIAL_GROUPED')
        with self.assertRaises(grouped.GroupedRefusal): grouped.parse(''.join(lines[:index])+'SPOT_GROUPED_V1 seq=9999')

    def test_old_phase_equality_skip_and_missing_check_cannot_be_bypassed(self):
        rows=prefix()+[phase('OUTER_BEGIN',1)]+inner(1,1,residual.EPSILON)
        report=grouped.parse(group_log(rows))
        self.assertEqual(report['last_grouped_block']['inner_check']['einn'],residual.EPSILON)
        for bad in (rows+inner(1,3,1.),rows+inner(1,1,1.),rows[:-1]+[phase('INNER_BEGIN',1,2,igdeb=1)]):
            with self.assertRaises(residual.ResidualRefusal): grouped.parse(group_log(bad))
        bad=copy.deepcopy(rows);bad[-2]['event']='INNER_PASS';bad[-2]['inner_state']=1
        with self.assertRaises(residual.ResidualRefusal): grouped.parse(group_log(bad))
        badtext=group_log(rows);badtext=''.join(x for x in badtext.splitlines(keepends=True) if 'SPOT_RESIDUAL_V1' not in x or 'event=INNER_CHECK' not in x)
        with self.assertRaises(residual.ResidualRefusal): grouped.parse(badtext)

    def test_listing_cannot_forge_group_execution(self):
        marker=group_line(group_bundle(inner(1,1)[-3],0.)[0],1).strip()
        for text in ('', 'ECHO "'+marker+'" ; 0001\n','<|'+marker+' |<0001\n','"'+marker+'"\n'):
            self.assertEqual(grouped.parse(text)['status'],'NO_GROUPED_MARKERS')

    def test_limits_keep_old_parser_unchanged_and_only_feed_phase_bytes(self):
        self.assertEqual(residual.MAX_BYTES,8*2**20)
        self.assertEqual(grouped.MAX_BYTES,16*2**20)
        for text in (b'bytes','\ud800','x'*(grouped.MAX_LINE_BYTES+1),'\n'*grouped.MAX_LINES):
            with self.assertRaises(grouped.GroupedRefusal): grouped.parse(text)
        with mock.patch.object(grouped,'MAX_BYTES',8), self.assertRaises(grouped.GroupedRefusal): grouped.parse('123456789')
        text=group_log(continuing())
        with mock.patch.object(residual,'parse',wraps=residual.parse) as reader:
            grouped.parse(text)
        passed=reader.call_args.args[0]
        self.assertNotIn('SPOT_GROUPED',passed)
        self.assertEqual(len(passed.splitlines()),len(text.splitlines()))

    def test_source_instrumentation_and_sealed_phase_parser_are_bound(self):
        self.assertEqual(hashlib.sha256(driver.RESIDUAL_READBACK.read_bytes()).hexdigest(),driver.RESIDUAL_READBACK_SHA)
        spec=importlib.util.spec_from_file_location('pure_grouped_builder_contract',driver.SOURCE_FILES['runtime_builder'])
        builder=importlib.util.module_from_spec(spec);spec.loader.exec_module(builder)
        manifest=json.loads(builder.BASE_MANIFEST.read_text())
        with mock.patch.object(builder,'base',return_value=types.SimpleNamespace(check_sources=lambda:copy.deepcopy(manifest))):
            derived,changed,proofs=builder.source_plan()
        calls=0
        for name,proof in proofs.items():
            original=(driver.ROOT/name).read_bytes()
            self.assertEqual(builder.erase_insertions(changed[name]),original)
            self.assertEqual(proof['original_sha256'],hashlib.sha256(original).hexdigest())
            calls+=len(re.findall(rb'CALL SPOT_GROUPED_',changed[name]))
        self.assertEqual(calls,41)
        self.assertEqual(builder.PROTOCOL['phase_max_events'],residual.MAX_EVENTS)
        self.assertEqual(builder.PROTOCOL['group_max_events'],grouped.MAX_EVENTS)
        self.assertEqual(tuple(builder.PROTOCOL['full_snapshots_outer1']),grouped.FULL_INNERS)
        self.assertEqual(builder.PROTOCOL['top_count'],3)
        logger=builder.LOGGER.read_text()
        for key in ('finite_count','zero_den_count','after_inner_accel'):
            self.assertIn("' "+key+"='",logger)
        self.assertIn('flush(6)',logger)


def policy():
    original, corrected = pin('/old/axial.x2m'), pin(driver.BUNDLE/'decks/axial.x2m')
    bindings = {'prepared_inputs': {'axial.x2m': {'prepared': original}},
        'runtime': {'executable_roles': {'Dragon': pin('/old/Dragon')}},
        'inputs': {'readonly_fd_inputs': []}}
    runtime = {'Dragon': pin(driver.DIAGNOSTIC_RUNTIME/'Dragon', 2),
               'candidate_manifest.json': pin(driver.DIAGNOSTIC_RUNTIME/'candidate_manifest.json', 3)}
    plan = dict(schema=driver.SCHEMA, bundle=str(driver.BUNDLE), engineering_output=str(driver.OUT),
        engineering_stages=['axial'], stage_caps={'axial': 20}, whole_seconds=300, no_retry=True,
        run_automatically=False, workload_budget=1, caps=copy.deepcopy(driver.pf.CAPS),
        production_config=copy.deepcopy(driver.pf.CONFIG), qualification=dict(driver.QUALIFICATION),
        resource_policy=dict(driver.RESOURCE_POLICY), diagnostic_runtime_pins=runtime,
        prior_residual_plan_pin=dict(pin(driver.RESIDUAL_CONTROL/'PLAN.json'), sha256=driver.RESIDUAL_PLAN_SHA),
        prior_residual_result_pin=dict(pin(driver.RESIDUAL_OUTPUT/'RESULT.json'), sha256=driver.RESIDUAL_RESULT_SHA),
        support_pins={'residual_readback':dict(pin(driver.RESIDUAL_READBACK),sha256=driver.RESIDUAL_READBACK_SHA)},
        prior_progress_plan_pin=dict(pin(driver.PROGRESS_CONTROL/'PLAN.json'), sha256=driver.PROGRESS_PLAN_SHA),
        prior_progress_result_pin=dict(pin(driver.PROGRESS_OUTPUT/'RESULT.json'), sha256=driver.PROGRESS_RESULT_SHA),
        source_pins={role: pin(path) for role, path in driver.SOURCE_FILES.items()},
        input_pins={name: pin(driver.PREDECESSOR_OUTPUT/'context'/name, i+10) for i, name in enumerate(driver.INPUT_NAMES)},
        original_deck_pin=original, corrected_deck_pin=corrected,
        fd_stages={'axial': driver.expected_stage(bindings, corrected, runtime['Dragon'])})
    return plan, bindings


def result_fixture(success=False):
    plan, _ = policy()
    copied = {name: dict(value, path=str(driver.CONTEXT/name)) for name, value in plan['input_pins'].items()}
    outputs = {value['path']: value for value in copied.values()}
    axial = pin(driver.CONTEXT/'ax_current.xsm', 50)
    if success: outputs[axial['path']] = axial
    result = dict(schema=driver.RESULT_SCHEMA, status='PASS_BOUNDED_AXIAL_GROUPED_READBACK' if success else 'STOPPED_NO_RETRY',
        completed_stages=['axial'] if success else [], no_retry=True, stage_caps={'axial': 20}, whole_seconds=300,
        elapsed_seconds=21., actual_stages=[{'label': 'context/axial'}],
        partial_outputs_are_not_scientific_checkpoints=not success, failure=None if success else 'wall cap', cleanup_errors=[],
        stage_evidence={} if success else None, scientific_readback={} if success else None,
        axial_output_pin=axial if success else None, output_pins=outputs, copied_input_pins=copied,
        grouped_diagnostic=grouped.parse(group_log(complete() if success else prefix())), diagnostic_error=None,
        grouped_is_not_scientific_acceptance=True, **driver.QUALIFICATION)
    return result, plan, {path: value['identity'] for path, value in outputs.items()}


class DriverTests(NoExecution):
    def test_new_runtime_is_separate_from_unchanged_scientific_binding(self):
        plan, bindings = policy()
        before = copy.deepcopy(bindings)
        driver.validate_policy(plan, bindings)
        self.assertEqual(bindings, before)
        self.assertNotEqual(plan['fd_stages']['axial']['runtime_pin'], bindings['runtime']['executable_roles']['Dragon'])
        for key in ('runtime', 'cap', 'stage', 'whole_bool', 'retry', 'auto', 'math', 'source', 'input', 'prior_plan', 'prior_result', 'residual_plan', 'residual_result', 'sealed_reader', 'old_output'):
            bad, bindings = policy()
            if key == 'runtime': bad['fd_stages']['axial']['runtime_pin'] = bindings['runtime']['executable_roles']['Dragon']
            elif key == 'cap': bad['stage_caps']['axial'] = 21
            elif key == 'stage': bad['engineering_stages'] = ['initial', 'axial']
            elif key == 'whole_bool': bad['whole_seconds'] = True
            elif key == 'retry': bad['no_retry'] = False
            elif key == 'auto': bad['run_automatically'] = True
            elif key == 'math': bad['production_config']['eps_axial'] = 5e-6
            elif key == 'source': bad['source_pins']['grouped']['path'] = '/other/parser.py'
            elif key == 'input': bad['input_pins']['initial_system.xsm']['path'] = '/other/initial.xsm'
            elif key == 'prior_plan': bad['prior_progress_plan_pin']['sha256'] = 'f'*64
            elif key == 'prior_result': bad['prior_progress_result_pin']['path'] = '/other/RESULT.json'
            elif key == 'residual_plan': bad['prior_residual_plan_pin']['sha256'] = 'f'*64
            elif key == 'residual_result': bad['prior_residual_result_pin']['path'] = '/other/RESULT.json'
            elif key == 'sealed_reader': bad['support_pins']['residual_readback']['sha256'] = 'f'*64
            else: bad['engineering_output'] = str(driver.ALIAS_OUTPUT)
            with self.subTest(key=key), self.assertRaises(driver.pf.Refusal): driver.validate_policy(bad, bindings)

    def test_stopped_grouped_never_authorizes_scientific_claims(self):
        result, plan, entries = result_fixture()
        driver.validate_result(result, plan, entries)
        for key in ('completed_stages', 'scientific_readback', 'stage_evidence', 'axial_output_pin', 'physics_qualified', 'grouped_is_not_scientific_acceptance'):
            bad = copy.deepcopy(result)
            bad[key] = ['axial'] if key == 'completed_stages' else True if key == 'physics_qualified' else False if key == 'grouped_is_not_scientific_acceptance' else {'status': 'PASS'}
            with self.subTest(key=key), self.assertRaises(driver.pf.Refusal): driver.validate_result(bad, plan, entries)

    def test_claimed_success_requires_actual_return_and_complete_science(self):
        result, plan, entries = result_fixture(True)
        driver.validate_result(result, plan, entries)
        for key in ('grouped', 'diagnostic_error', 'record', 'failure', 'readback', 'whole', 'retry'):
            bad = copy.deepcopy(result)
            if key == 'grouped': bad['grouped_diagnostic'] = grouped.parse(group_log(prefix()))
            elif key == 'diagnostic_error': bad['diagnostic_error'] = 'malformed'
            elif key == 'record': bad['actual_stages'] = []
            elif key == 'failure': bad['failure'] = 'stopped'
            elif key == 'readback': bad['scientific_readback'] = None
            elif key == 'whole': bad['elapsed_seconds'] = 300
            else: bad['actual_stages'].append({'label': 'context/axial'})
            with self.subTest(key=key), self.assertRaises(driver.pf.Refusal): driver.validate_result(bad, plan, entries)

    def test_prepare_verify_and_unknown_extensions_do_not_execute(self):
        with mock.patch.object(driver, 'prepare', return_value={}), mock.patch.object(driver, 'verify', return_value={}), \
             mock.patch.object(driver, 'run', side_effect=AssertionError('must not run')), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(driver.main(['prepare']), 0)
            self.assertEqual(driver.main(['verify', '--plan-pin', '{}', '--result-pin', '{}']), 0)
        for argv in (['train'], ['initial'], ['run', '--plan-pin', '{}', '--extend-seconds', '60']):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit): driver.main(argv)

    def synthetic_run(self, *, after_readback=False, malformed=False):
        with tempfile.TemporaryDirectory(prefix='spot-grouped-pure-') as temporary:
            base = Path(temporary).resolve(); source = base/'old'; source.mkdir()
            inputs = {}
            for name in driver.INPUT_NAMES:
                path = source/name; path.write_bytes(('old scientific input '+name).encode())
                inputs[name] = driver.pf.stable_pin(path)
            out = base/'new'; context = out/'context'; calls = []
            plan = dict(input_pins=inputs, original_deck_pin={}, corrected_deck_pin={}, alias_contract={}, predecessor_result_pin={})
            runner = types.SimpleNamespace(records=[])
            text = group_log(complete() if after_readback else prefix())
            if malformed: text += 'SPOT_GROUPED_V1 seq=999 event=FAKE it=0 jt=0 ig=0\n'
            def execute(directory, label, command, cap, **kwargs):
                calls.append((label, cap)); (context/'axial.log').write_text(text)
                runner.records.append({'label': 'context/'+label, 'status': 'PASS' if after_readback else 'FAILED'})
                if not after_readback: raise TimeoutError('synthetic 20 second stop')
                (context/'ax_current.xsm').write_bytes(b'synthetic output')
                return text
            runner.execute = execute
            def full(label):
                if after_readback and label == 'after_readback_axial': raise ValueError('postreadback resources changed')
            resources = types.SimpleNamespace(full=full, checkpoint=lambda: None, full_records=[], light_count=0)
            with contextlib.ExitStack() as stack:
                for key, value in (('OUT', out), ('CONTEXT', context), ('RESULT', out/'RESULT.json')):
                    stack.enter_context(mock.patch.object(driver, key, value))
                for owner, key, value in ((driver, 'validate_plan', (plan, {})), (driver, 'source_review', ({}, {})),
                    (driver, 'make_resources', resources), (driver.contract, 'validate', {}),
                    (driver.guard, 'create_runner', runner), (driver.guard, 'runner_proof', {}),
                    (driver, 'stage_command', ['never-executed']), (driver, 'stage_evidence', ({}, text)),
                    (driver.readback, 'verify_stage', {'status': 'synthetic'})):
                    stack.enter_context(mock.patch.object(owner, key, return_value=value))
                result = driver.pf.read_json(driver.run({'path': '/synthetic/PLAN.json'}))
                driver.validate_result(result, plan, driver.inventory(out, exclude=(out/'RESULT.json',)))
                driver.preserved(inputs)
            return result, calls

    def test_timeout_keeps_grouped_but_never_retries_or_reruns_initialization(self):
        result, calls = self.synthetic_run()
        self.assertEqual(calls, [('axial', 20)])
        self.assertEqual(result['status'], 'STOPPED_NO_RETRY')
        self.assertEqual(result['grouped_diagnostic']['status'], 'OBSERVED_PARTIAL_GROUPED')
        self.assertIsNone(result['scientific_readback'])
        self.assertEqual(result['completed_stages'], [])

    def test_malformed_grouped_is_preserved_as_error_and_never_science(self):
        result, calls = self.synthetic_run(malformed=True)
        self.assertEqual(calls, [('axial', 20)])
        self.assertIsNone(result['grouped_diagnostic'])
        self.assertIn('GroupedRefusal', result['diagnostic_error'])
        self.assertEqual(result['completed_stages'], [])

    def test_postreadback_resource_failure_discards_every_scientific_claim(self):
        result, calls = self.synthetic_run(after_readback=True)
        self.assertEqual(calls, [('axial', 20)])
        self.assertEqual(result['grouped_diagnostic']['status'], 'OBSERVED_SOLVER_RETURN')
        for key in ('stage_evidence', 'scientific_readback', 'axial_output_pin'): self.assertIsNone(result[key])
        self.assertEqual(result['completed_stages'], [])


class FDTests(NoExecution):
    def setUp(self):
        super().setUp()
        temporary = self.stack.enter_context(tempfile.TemporaryDirectory(prefix='spot-grouped-fd-'))
        self.context = Path(temporary).resolve()/'context'; self.context.mkdir()
        self.stack.enter_context(mock.patch.object(fd, 'CONTEXT', self.context))
        self.stack.enter_context(mock.patch.dict(os.environ, fd.ENVIRONMENT, clear=True))
        self.stack.enter_context(mock.patch.object(sys, 'dont_write_bytecode', True))
        self.stack.enter_context(mock.patch.object(fd, 'verify'))
        self.stack.enter_context(mock.patch.object(fd, 'check_current'))
        pp, rp = pin(fd.PREDECESSOR_CONTROL/'PLAN.json'), pin(fd.PREDECESSOR_OUTPUT/'RESULT.json')
        pp['sha256'], rp['sha256'] = fd.PREDECESSOR_PLAN_SHA, fd.PREDECESSOR_RESULT_SHA
        vp, tp = pin(fd.BUNDLE/'PREDECESSOR_VERIFICATION.json'), pin(fd.BUNDLE/'PREDECESSOR_VERIFICATION_TOOLS.json')
        bp = pin(fd.pins.BINDINGS); bp['sha256'] = fd.pins.BINDING_SHA
        self.plan, self.bindings = policy()
        self.bindings.update(environment={'python': pin(Path(sys.executable).resolve())})
        self.bindings['runtime'].update(files={}, seal=pin('/old/seal'))
        self.bindings['inputs']['readonly_fd_inputs'] = [{'fd': n, 'role': role, 'pin': pin('/input/'+str(n), n)} for n, role in fd.FD_ROLES]
        self.copied = {name: dict(value, path=str(self.context/name)) for name, value in self.plan['input_pins'].items()}
        self.facts = {'status': 'PASS_AXIAL_ALIAS_CONTRACT'}
        self.plan.update(predecessor_plan_pin=pp, predecessor_result_pin=rp,
            predecessor_verification_pin=vp, predecessor_verification_tools_pin=tp, binding_manifest_pin=bp, alias_contract=self.facts)
        stage = driver.expected_stage(self.bindings, self.plan['corrected_deck_pin'], self.plan['diagnostic_runtime_pins']['Dragon'])
        stage.update(cwd=str(self.context), receipt_path=str(self.context/'axial.FD_before_exec.json'))
        self.plan['fd_stages'] = {'axial': stage}; planpin = pin(fd.PLAN_PATH)
        self.manifest = dict(schema='A1B2A3_AXIAL_GROUPED_FD_STAGE_V1', stage_label='axial', grouped_plan_pin=planpin,
            predecessor_result_pin=rp, stage=stage, copied_input_pins=self.copied)
        self.manifest_pin = pin(self.context/'axial.FD_manifest.json')
        old_result = dict(status='STOPPED_NO_RETRY', completed_stages=['train','rank','white_tracking','make_route_contract','initial'],
            stopped_stage='axial', plan_pin=pp, successful_output_pins=self.plan['input_pins'])
        checked = dict(schema='A1B2A3_BOUNDED_ENGINEERING_VERIFICATION_V1', status='PASS_SAVED_BOUNDED_EVIDENCE',
            plan_pin=pp, result_pin=rp, completed_stages=old_result['completed_stages'], execution_status='STOPPED_NO_RETRY', new_native_process_started=False)
        old = {'binding_manifest_pin': bp, 'source_pins': {'driver': pin(fd.ROOT/'validation/axial_material/a1b2a3_bounded_engineering.py')}}
        actual = {'exit_code': 0, 'output': json.dumps(checked)}
        self.tools = dict(schema='A1B2A3_AXIAL_GROUPED_PREDECESSOR_VERIFICATION_TOOLS_V1', observed_closed=True,
            original_integer_exit_code=0, actual_terminal_return=actual, actual_tool_returns=[copy.deepcopy(actual)],
            argv=[self.bindings['environment']['python']['path'], '-B', old['source_pins']['driver']['path'], 'verify',
                '--plan-pin', json.dumps(pp, sort_keys=True, separators=(',', ':')), '--result-pin', json.dumps(rp, sort_keys=True, separators=(',', ':'))])
        reviewpin, reviewtoolpin = pin(fd.BUNDLE/'SOURCE_REVIEW.json'), pin(fd.BUNDLE/'SOURCE_REVIEW_TOOLS.json')
        self.review = dict(schema='A1B2A3_AXIAL_GROUPED_SOURCE_REVIEW_V1', status='PASS_SOURCE_ONLY', source_only=True,
            native_started=False, failure=None, plan_pin=planpin,
            **{key: copy.deepcopy(self.plan[key]) for key in ('source_pins','caps','resource_policy','qualification')})
        self.reviewtools = dict(schema='A1B2A3_AXIAL_GROUPED_SOURCE_REVIEW_TOOLS_V1', observed_closed=True, original_integer_exit_code=0,
            actual_terminal_return={'exit_code': 0, 'output': json.dumps({'review_pin': reviewpin})})
        self.reviewtools['actual_tool_returns'] = [copy.deepcopy(self.reviewtools['actual_terminal_return'])]
        self.metadata = {self.manifest_pin['path']: self.manifest, planpin['path']: self.plan, pp['path']: old,
            rp['path']: old_result, vp['path']: checked, tp['path']: self.tools, bp['path']: self.bindings,
            reviewpin['path']: self.review, reviewtoolpin['path']: self.reviewtools}
        self.stack.enter_context(mock.patch.object(fd, 'read_metadata', side_effect=lambda p: self.metadata[p['path']]))
        self.stack.enter_context(mock.patch.object(fd.pf, 'stable_pin', side_effect=lambda path, expected=None: expected or pin(path)))
        self.stack.enter_context(mock.patch.object(fd.contract, 'validate', return_value=self.facts))
        self.runtime = copy.deepcopy(self.plan['diagnostic_runtime_pins'])
        self.stack.enter_context(mock.patch.object(fd, 'runtime_evidence', side_effect=lambda: self.runtime))

    def check(self): return fd.validate_stage(self.manifest_pin)

    def test_exact_diagnostic_runtime_preserves_original_binding_and_copies(self):
        before = copy.deepcopy(self.bindings)
        self.assertIs(self.check()[0], self.manifest)
        self.assertEqual(self.bindings, before)

    def test_old_runtime_or_changed_diagnostic_current_identity_refused(self):
        self.plan['fd_stages']['axial']['runtime_pin'] = self.bindings['runtime']['executable_roles']['Dragon']
        with self.assertRaises(fd.FDRefusal): self.check()
        self.plan['fd_stages']['axial']['runtime_pin'] = copy.deepcopy(self.runtime['Dragon'])
        self.runtime['Dragon']['identity'][-1] += 1
        with self.assertRaises(fd.FDRefusal): self.check()

    def test_caps_schema_plan_path_and_fd_role_swaps_refused(self):
        original = copy.deepcopy(self.manifest)
        for key in ('schema','path','cpu','roles'):
            self.manifest.clear(); self.manifest.update(copy.deepcopy(original))
            if key == 'schema': self.manifest['schema'] = 'A1B2A3_AXIAL_ALIAS_FD_STAGE_V1'
            elif key == 'path': self.manifest['grouped_plan_pin']['path'] = str(driver.ALIAS_CONTROL/'PLAN.json')
            elif key == 'cpu': self.manifest['stage']['cpu_seconds'] = True
            else: self.manifest['stage']['readonly_fd_inputs'][0]['role'] = 'original_plane1_RCON'
            with self.subTest(key=key), self.assertRaises(fd.FDRefusal): self.check()

    def test_source_review_and_predecessor_actual_closed_tool_required(self):
        for key, bad in (('original_integer_exit_code', True), ('observed_closed', False)):
            old = self.tools[key]; self.tools[key] = bad
            with self.subTest(key=key), self.assertRaises(fd.FDRefusal): self.check()
            self.tools[key] = old
        self.review['native_started'] = True
        with self.assertRaises(fd.FDRefusal): self.check()

    def test_prior_progress_identity_and_actual_review_closure_required(self):
        saved = copy.deepcopy(self.plan['prior_progress_result_pin'])
        self.plan['prior_progress_result_pin']['sha256'] = 'e'*64
        with self.assertRaises(fd.FDRefusal): self.check()
        self.plan['prior_progress_result_pin'] = saved
        for role in ('prior_residual_plan_pin', 'prior_residual_result_pin'):
            saved = copy.deepcopy(self.plan[role])
            self.plan[role]['sha256'] = 'f'*64
            with self.subTest(role=role), self.assertRaises(fd.FDRefusal): self.check()
            self.plan[role] = saved
        saved = copy.deepcopy(self.plan['support_pins']['residual_readback'])
        self.plan['support_pins']['residual_readback']['sha256'] = 'f'*64
        with self.assertRaises(fd.FDRefusal): self.check()
        self.plan['support_pins']['residual_readback'] = saved
        self.reviewtools['actual_tool_returns'][-1]['exit_code'] = 1
        with self.assertRaises(fd.FDRefusal): self.check()

    def test_changed_initial_copy_and_loader_environment_refused(self):
        self.copied['initial_system.xsm']['sha256'] = 'f'*64
        with self.assertRaises(fd.FDRefusal): self.check()
        self.copied['initial_system.xsm']['sha256'] = self.plan['input_pins']['initial_system.xsm']['sha256']
        with mock.patch.dict(os.environ, {'DYLD_INSERT_LIBRARIES': '/unbound.dylib'}), self.assertRaises(fd.FDRefusal): self.check()


if __name__ == '__main__':
    unittest.main()
