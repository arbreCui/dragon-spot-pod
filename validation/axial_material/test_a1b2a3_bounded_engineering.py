"""Pure synthetic refusal/regression tests; never starts a native child."""
from __future__ import annotations
import contextlib
import copy
import errno
import io
import json
import os
import pwd
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

import a1b2a3_bounded_fd as fd
import a1b2a3_bounded_readback as rb
import a1b2a3_bounded_engineering as driver


class NoExecution(unittest.TestCase):
    def setUp(self):
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        for target in ('subprocess.Popen', 'os.system', 'os.execve', 'os.execv', 'os.execvp', 'os.execvpe'):
            self.stack.enter_context(mock.patch(target, side_effect=AssertionError('native/subprocess forbidden in pure test')))


class ReadbackTests(NoExecution):
    def terminal(self):
        return (' FLU2DR-TERM OUTER-GATE=PASS IEXTF= 8 MAXOUT= 500 KEFF= 1.0000000000000000E+00 '
                'EEXT= 1.00000000E-09 EPSOUT= 5.00000006E-08 EUNK= 1.00000000E-09 '
                'EPSUNK= 5.00000006E-08 EUNK-VALID=1\n'
                ' FLU2DR-TERM INNER-TERMINAL ITERF= 5 MAXINR= 740 EINR= 1.00000000E-09 '
                'EPSINR= 5.00000006E-08 IGDEB= 1 STATE=1 NGRP= 370\n')

    def test_real_terminal_fields_accept(self):
        self.assertEqual(rb.terminal_gates(self.terminal())['keff'], 1.0)

    def test_terminal_rejects_listing_caps_relaxed_tolerance_and_nonfinite(self):
        for text in (
            self.terminal().replace(' FLU2DR-', '>|ECHO "FLU2DR-'),
            self.terminal().replace('MAXOUT= 500', 'MAXOUT= 1'),
            self.terminal().replace('5.00000006E-08', '5.00000000E-06'),
            self.terminal().replace('EUNK-VALID=1', 'EUNK-VALID=0'),
            self.terminal().replace('STATE=1', 'STATE=0'),
            self.terminal().replace('EINR= 1.00000000E-09', 'EINR= NaN'),
            self.terminal().replace('EEXT= 1.00000000E-09', 'EEXT= 5.00000006E-08'),
            self.terminal() + self.terminal(),
            self.terminal() + '*** FLU2DR: CONVERGENCE NOT REACHED ***'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                rb.terminal_gates(text)

    def test_typed_values_rejects_nonfinite_and_wrong_shape(self):
        fake = types.SimpleNamespace(read_record=lambda *args: struct.pack('<d', float('nan')))
        with self.assertRaisesRegex(ValueError, 'non-finite'):
            rb.values(fake, None, {'x': (1, 2, 4)}, 'x', 4, 1)
        with self.assertRaisesRegex(ValueError, 'typed extent'):
            rb.values(fake, None, {'x': (1, 1, 2)}, 'x', 4, 1)

    def test_unknown_stage_and_missing_budget_fail_before_io(self):
        for label, check in (('partial_axial', lambda: None), ('axial', None)):
            with self.assertRaises(ValueError):
                rb.verify_stage(label, Path('/unopened'), {}, '', check)

    def test_budget_hook_restored_when_readback_refuses(self):
        old = lambda: None
        parser = types.SimpleNamespace(READ_CHECK=old)
        bindings = {'inputs': {'readonly_fd_inputs': [{'fd': 101, 'role': 'current_complete_PACK', 'pin': {}}]}}
        with mock.patch.object(rb, 'module', return_value=parser), mock.patch.object(rb, 'basis', side_effect=ValueError('bad output')):
            with self.assertRaisesRegex(ValueError, 'bad output'):
                rb.verify_stage('initial', Path('/unopened'), bindings, '', lambda: None)
        self.assertIs(parser.READ_CHECK, old)

    def test_budget_expiry_before_open_is_not_success(self):
        with mock.patch.object(rb, 'module') as loaded:
            with self.assertRaisesRegex(TimeoutError, 'budget'):
                rb.verify_stage('train', Path('/unopened'), {}, '', lambda: (_ for _ in ()).throw(TimeoutError('budget')))
            loaded.assert_not_called()

    def initial_fixture(self):
        def record(kind, seq):
            raw = struct.pack('<'+str(len(seq))+{1: 'i', 2: 'f', 4: 'd'}[kind], *seq)
            return raw, len(raw)//4, kind
        def chars(text):
            raw = text.ljust(12).encode()
            return raw, 3, 3
        group = {'NREG2D': record(1, [8]), 'NSNAP': record(1, [3]), 'POD-NMODE': record(1, [1]),
                 'VOL2D': record(2, [1]*8), 'POD-BASIS': record(2, [1]*8), 'POD-COEFF': record(2, [1]*3),
                 'POD-SIGMA': record(4, [1, .5, 0]), 'POD-REC-ERR': record(4, [0]), 'POD-ORTHO': record(4, [0])}
        base = {'POD-RANK-G': record(1, [1]*370), 'POD-SIGMA-G': record(4, [1, .5, 0]*370)}
        source = types.SimpleNamespace(root=copy.deepcopy(base), group=copy.deepcopy(group))
        state = [0]*40; state[7:9] = [370, 2]
        output = types.SimpleNamespace(root=dict(copy.deepcopy(base), **{
            'SIGNATURE': chars('L_PIJ'), 'SPOT-BTYPE': chars('POD-FIXED'),
            'SPOT-FIXB': record(1, [1]), 'STATE-VECTOR': record(1, state), 'GROUP': (None, 370, 10),
            **{k: record(4, [0]) for k in ('SPOT-RBAL', 'SPOT-Q-L2', 'SPOT-Q-MAX')}}),
            group=dict(copy.deepcopy(group), **{'RADIAL-OP64': record(4, [.25]*24), 'RADIAL-OP': record(2, [.25]*24)}))
        def check_chars(a, d, name, expected):
            rb.need(d[name][2] == 3 and d[name][0].decode().rstrip() == expected, 'character record')
        reader = types.SimpleNamespace(
            _open_xsm=lambda path: contextlib.nullcontext(source if Path(path).name == 'basis.xsm' else output),
            chars=check_chars, read_record=lambda a, d, name: d[name][0],
            node=lambda a, d, parts: a.group, tree_digest=lambda a, d: {'synthetic': True})
        return reader, output, record

    def test_initial_requires_exact_fixed_basis_and_real64_mirror(self):
        reader, output, record = self.initial_fixture()
        self.assertEqual(rb.initial(reader, Path('/synthetic'))['fixed_basis_groups_byte_equal'], 370)
        for key, mutated in (('POD-BASIS', record(2, [2]*8)), ('RADIAL-OP', record(2, [.5]*24)),
                             ('RADIAL-OP64', record(4, [float('nan')]*24))):
            previous = output.group[key]; output.group[key] = mutated
            with self.subTest(key=key), self.assertRaises(ValueError):
                rb.initial(reader, Path('/synthetic'))
            output.group[key] = previous

    def test_flux_list_rejects_missing_groups_wrong_kind_and_nonfinite(self):
        def reader(kind=4, count=2, value=1.):
            item = (b'', count*(2 if kind == 4 else 1), kind)
            array = types.SimpleNamespace(root={'FLUX64': (0, 370, 10)},
                read=lambda offset, words: struct.pack('<i', 1), directory=lambda pointer: {'***HANDLE***': item})
            parser = types.SimpleNamespace(read_record=lambda a, d, key: struct.pack('<'+str(count)+('d' if kind == 4 else 'f'), *([value]*count)))
            return parser, array
        parser, array = reader()
        self.assertEqual(rb.flux_item(parser, array, 'FLUX64', 1, 4, 2), (1., 1.))
        array.root['FLUX64'] = (0, 369, 10)
        with self.assertRaises(ValueError): rb.flux_item(parser, array, 'FLUX64', 1, 4, 2)
        for kind, count, value in ((2, 2, 1.), (4, 1, 1.), (4, 2, float('inf'))):
            parser, array = reader(kind, count, value)
            with self.subTest(kind=kind, count=count, value=value), self.assertRaises(ValueError):
                rb.flux_item(parser, array, 'FLUX64', 1, 4, 2)

    def test_completed_axial_requires_canonical_state_and_flux_mirrors(self):
        reader, output, record = self.initial_fixture()
        root = output.root
        chars = lambda value: (value.ljust(12).encode(), 3, 3)
        state = [0]*40; state[0:2] = [370, 2]; state[10:12] = [740, 500]
        root.update({'SIGNATURE': chars('L_FLUX'), 'STATE-VECTOR': record(1, state),
                     'SPOT-KEFF64': record(4, [1]), 'K-EFFECTIVE': record(2, [1]),
                     'SPOT-X-DIMS': record(1, [1, 370, 3, 1110]), 'SPOT-X-RANK': record(1, [1]*370),
                     'SPOT-X-H': record(4, [50]*3), 'SPOT-X-FIXB': record(1, [1]),
                     'SPOT-X-KEFF': record(4, [1]), 'SPOT-X-RHO': record(4, [1]),
                     'SPOT-X-NORM': record(4, [1]), 'SPOT-X-NID': chars('NUFISS-UNIT'),
                     'SPOT-X-BTYP': chars('POD-FIXED'), 'SPOT-GBAL': record(4, [0])})
        for name, stride in (('SPOT-X-OFF', 3), ('SPOT-X-GOFF', 1), ('SPOT-X-BOFF', 8)):
            root[name] = record(1, [stride*n for n in range(371)])
        for name, kind, count in (('SPOT-X-A', 4, 1110), ('SPOT-X-GRAM', 4, 370), ('SPOT-X-BASIS', 2, 2960),
                                  ('SPOT-X-L', 4, 1110), ('SPOT-X-PERP', 4, 1110), ('SPOT-X-GERR', 4, 1)):
            root[name] = record(kind, [0]*count)
        track = types.SimpleNamespace(root={'STATE-VECTOR': record(1, state), 'MATCOD': record(1, [1]*384), 'KEYFLX': record(1, [1]*384)})
        reader._open_xsm = lambda path: contextlib.nullcontext(track if Path(path).name == 'axial_track.xsm' else output)
        with mock.patch.object(rb, 'flux_item', return_value=(1., 2.)):
            self.assertTrue(rb.axial(reader, Path('/synthetic'), self.terminal())['canonical_state_complete'])
            for name, value in (('SPOT-X-DIMS', record(1, [1, 370, 3, 1111])),
                                ('SPOT-X-RHO', record(4, [.99])), ('SPOT-X-NORM', record(4, [0])),
                                ('SPOT-GBAL', record(4, [float('nan')]))):
                previous = root[name]; root[name] = value
                with self.subTest(name=name), self.assertRaises(ValueError):
                    rb.axial(reader, Path('/synthetic'), self.terminal())
                root[name] = previous
        with mock.patch.object(rb, 'flux_item', side_effect=lambda parser, a, name, group, kind, count: (1., 2.) if kind == 4 else (1., 3.)):
            with self.assertRaisesRegex(ValueError, 'mirror'):
                rb.axial(reader, Path('/synthetic'), self.terminal())
        with mock.patch.object(rb, 'flux_item', return_value=(0., 2.)):
            with self.assertRaisesRegex(ValueError, 'positive active'):
                rb.axial(reader, Path('/synthetic'), self.terminal())


class FDPolicyTests(NoExecution):
    def setUp(self):
        super().setUp()
        temporary = self.stack.enter_context(tempfile.TemporaryDirectory(prefix='spot-bounded-pure-'))
        self.context = Path(temporary)/'context'; self.context.mkdir()
        self.stack.enter_context(mock.patch.object(fd, 'CONTEXT', self.context))
        self.stack.enter_context(mock.patch.dict(os.environ, fd.ENVIRONMENT, clear=True))
        self.stack.enter_context(mock.patch.object(sys, 'dont_write_bytecode', True))
        self.stack.enter_context(mock.patch.object(fd, 'verify'))
        self.stack.enter_context(mock.patch.object(fd, 'clean_path', side_effect=Path))
        self.pin = lambda path, sha='a'*64: {'path': str(path), 'sha256': sha, 'size_bytes': 1, 'identity': [1, 2, 33188, 1, 1, 3, 4]}
        original_plan_pin = self.pin(fd.PREDECESSOR/'PLAN.json', fd.PREDECESSOR_PLAN_SHA)
        admitted_pin = self.pin(fd.PREDECESSOR/'HOST_ADMISSION.json', fd.PREDECESSOR_ADMISSION_SHA)
        binding_pin = self.pin(fd.BINDINGS, fd.BINDING_SHA)
        recheck_pin = self.pin(fd.BUNDLE/'PREDECESSOR_ADMISSION.json')
        tools_pin = self.pin(fd.BUNDLE/'PREDECESSOR_ADMISSION_TOOLS.json')
        self.bindings = {
            'schema': 'A1_B2_A3_REBUILT_BINDINGS_PREFLIGHT_ONLY_V1',
            'environment': {'python': self.pin(Path(sys.executable).resolve())},
            'runtime': {'executable_roles': {'Dragon': self.pin('/bound/Dragon')}, 'files': {}, 'seal': self.pin('/bound/seal')},
            'inputs': {'readonly_fd_inputs': [{'fd': n, 'role': role, 'pin': self.pin('/bound/'+str(n))} for n, role in fd.FD_ROLES]},
            'prepared_inputs': {label+'.x2m': {'prepared': self.pin('/bound/'+label+'.x2m')} for label in fd.CPU_CAPS}}
        self.plan = {
            'schema': 'A1B2A3_BOUNDED_ENGINEERING_PLAN_V1', 'stage_caps': dict(fd.STAGE_CAPS), 'whole_seconds': 300,
            'source_pins': {role: self.pin(fd.ROOT/'validation/axial_material'/name) for role, name in (
                ('driver', 'a1b2a3_bounded_engineering.py'), ('fd', 'a1b2a3_bounded_fd.py'), ('readback', 'a1b2a3_bounded_readback.py'))},
            'support_pins': {}, 'predecessor_plan_pin': original_plan_pin, 'predecessor_admission_pin': admitted_pin,
            'predecessor_recheck_pin': recheck_pin, 'predecessor_recheck_tools_pin': tools_pin, 'binding_manifest_pin': binding_pin,
            'fd_stages': {}}
        for label, cpu in fd.CPU_CAPS.items():
            self.plan['fd_stages'][label] = dict(purpose='bounded_engineering', cwd=str(self.context),
                deck_pin=self.bindings['prepared_inputs'][label+'.x2m']['prepared'],
                runtime_pin=self.bindings['runtime']['executable_roles']['Dragon'],
                readonly_fd_inputs=copy.deepcopy(self.bindings['inputs']['readonly_fd_inputs']),
                exact_environment=dict(fd.ENVIRONMENT), receipt_path=str(self.context/(label+'.FD_before_exec.json')), cpu_seconds=cpu)
        planpin = self.pin(fd.PLAN_PATH)
        self.manifest = {'schema': fd.SCHEMA, 'stage_label': 'train', 'bounded_plan_pin': planpin,
                         'predecessor_admission_pin': admitted_pin, 'stage': self.plan['fd_stages']['train']}
        self.manifest_pin = self.pin(self.context/'train.FD_manifest.json')
        self.admitted = dict(schema='A1B2A3_REBUILT_ENGINEERING_HOST_ADMISSION_V1', status='PASS_LOCAL_ENGINEERING_HOST_ADMISSION',
            host_admission_complete=True, short_tests_completed=True, engineering_run_started=False, physics_qualified=False,
            plan_pin=original_plan_pin, source_pins={})
        self.tools = {'observed_closed': True, 'original_integer_exit_code': 0,
                      'actual_terminal_return': {'exit_code': 0, 'output': json.dumps({'result_pin': recheck_pin})}}
        self.metadata = {self.manifest_pin['path']: self.manifest, planpin['path']: self.plan,
            original_plan_pin['path']: {'source_pins': {}, 'binding_manifest_pin': binding_pin},
            admitted_pin['path']: self.admitted, recheck_pin['path']: copy.deepcopy(self.admitted),
            tools_pin['path']: self.tools, binding_pin['path']: self.bindings}
        self.stack.enter_context(mock.patch.object(fd, 'read_metadata', side_effect=lambda pin: self.metadata[pin['path']]))

    def validate(self):
        return fd.validate_stage(self.manifest_pin)

    def test_exact_policy_accepted_without_native(self):
        self.assertIs(self.validate()[1], self.plan)

    def test_refuses_bool_or_relaxed_caps(self):
        for key, value in (('whole_seconds', True), ('whole_seconds', 301)):
            with self.subTest(key=key, value=value):
                previous = self.plan[key]; self.plan[key] = value
                with self.assertRaises(fd.FDRefusal): self.validate()
                self.plan[key] = previous
        self.plan['stage_caps']['axial'] = 21
        with self.assertRaises(fd.FDRefusal): self.validate()

    def test_refuses_unknown_stage_schema_and_manifest_location(self):
        for key, value in (('stage_label', 'run'), ('schema', 'A1B2A3_LOCAL_FD_STAGE_V1')):
            old = self.manifest[key]; self.manifest[key] = value
            with self.subTest(key=key), self.assertRaises(fd.FDRefusal): self.validate()
            self.manifest[key] = old
        wrong = dict(self.manifest_pin, path=str(self.context/'other.json'))
        self.metadata[wrong['path']] = self.manifest
        with self.assertRaises(fd.FDRefusal): fd.validate_stage(wrong)

    def test_refuses_runtime_deck_role_swap_and_cpu_bool(self):
        original = copy.deepcopy(self.manifest['stage'])
        for mutation in ('runtime', 'deck', 'roles', 'cpu'):
            self.manifest['stage'].clear(); self.manifest['stage'].update(copy.deepcopy(original))
            if mutation == 'runtime': self.manifest['stage']['runtime_pin'] = self.pin('/other/Dragon')
            elif mutation == 'deck': self.manifest['stage']['deck_pin'] = self.pin('/other/train.x2m')
            elif mutation == 'roles': self.manifest['stage']['readonly_fd_inputs'].reverse()
            else: self.manifest['stage']['cpu_seconds'] = True
            with self.subTest(mutation=mutation), self.assertRaises(fd.FDRefusal): self.validate()

    def test_refuses_source_only_admission_and_false_closed_exit(self):
        self.admitted['status'] = 'PASS_LOCAL_HOST_SOURCE_ADMISSION_SHORT_ONLY'
        with self.assertRaises(fd.FDRefusal): self.validate()
        self.admitted['status'] = 'PASS_LOCAL_ENGINEERING_HOST_ADMISSION'
        for patch in ({'exit_code': 1}, {'exit_code': False}, {'session_id': 123}, {'output': json.dumps({'result_pin': self.pin('/wrong')})}):
            original = copy.deepcopy(self.tools['actual_terminal_return'])
            self.tools['actual_terminal_return'].update(patch)
            with self.subTest(patch=patch), self.assertRaises(fd.FDRefusal): self.validate()
            self.tools['actual_terminal_return'] = original

    def test_loader_override_and_existing_receipt_refused(self):
        with mock.patch.dict(os.environ, {'DYLD_INSERT_LIBRARIES': '/any'}):
            with self.assertRaises(fd.FDRefusal): self.validate()
        Path(self.manifest['stage']['receipt_path']).write_text('already used')
        with self.assertRaises(fd.FDRefusal): self.validate()

    def test_changed_pin_is_checked_and_refused(self):
        with mock.patch.object(fd, 'verify', side_effect=fd.FDRefusal('CURRENT7_CHANGED')):
            with self.assertRaisesRegex(fd.FDRefusal, 'CURRENT7_CHANGED'): self.validate()

    def test_launch_refuses_nonisolated_before_fd_operations(self):
        with mock.patch.object(os, 'getpid', return_value=123), mock.patch.object(os, 'getpgrp', return_value=456), mock.patch.object(fd, 'validate_stage') as validation:
            with self.assertRaises(fd.FDRefusal): fd.launch(self.manifest_pin)
            validation.assert_not_called()

    def test_launch_rejects_duplicate_input_inode_before_stdin_or_exec(self):
        calls = 0
        observed = self.context.stat()
        def fstat(descriptor):
            nonlocal calls
            calls += 1
            if calls <= 3:
                raise OSError(errno.EBADF, 'unused synthetic descriptor')
            return observed
        # Fixture pins intentionally share an inode. All OS mutations are fake.
        with mock.patch.object(os, 'getpid', return_value=123), mock.patch.object(os, 'getpgrp', return_value=123), \
             mock.patch.object(fd, 'validate_stage', return_value=(self.manifest, self.plan, self.bindings)), \
             mock.patch.object(fd, 'open_verified', side_effect=[10, 11]), mock.patch.object(fd, 'check_current'), \
             mock.patch.object(os, 'fstat', side_effect=fstat), mock.patch.object(os, 'get_inheritable', return_value=True), \
             mock.patch.object(os, 'dup2') as dup, mock.patch.object(os, 'close'):
            with self.assertRaisesRegex(fd.FDRefusal, 'DUPLICATE_DEVICE_INODE'):
                fd.launch(self.manifest_pin)
            dup.assert_called_once_with(10, 101, inheritable=True)

    def test_cli_rejects_arbitrary_run_or_command(self):
        for args in (['run'], ['--command', '/bin/true'], ['--manifest-pin', '{}', '--stage', 'axial']):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as result:
                fd.main(args)
            self.assertEqual(result.exception.code, 2)


class DriverTests(NoExecution):
    def policy(self):
        bindings = {'prepared_inputs': {label+'.x2m': {'prepared': {'path': '/bound/'+label}} for label in driver.FD_LABELS},
                    'runtime': {'executable_roles': {'Dragon': {'path': '/bound/Dragon'}}},
                    'inputs': {'readonly_fd_inputs': []}}
        plan = dict(schema=driver.SCHEMA, bundle=str(driver.BUNDLE), engineering_output=str(driver.OUT),
            stage_caps=dict(driver.STAGE_CAPS), whole_seconds=300, engineering_stages=list(driver.STAGES),
            caps=copy.deepcopy(driver.pf.CAPS), production_config=copy.deepcopy(driver.pf.CONFIG),
            qualification=copy.deepcopy(driver.QUALIFICATION), resource_policy=copy.deepcopy(driver.RESOURCE_POLICY),
            run_automatically=False, no_retry=True, workload_budget=1, original_guard_classes_unmodified=True,
            mathematical_decks_unchanged=True, source_pins={key: {'path': str(path)} for key, path in driver.SOURCE_FILES.items()},
            fd_stages=driver.expected_fd_stages(bindings), readback_output_names={key: list(value) for key, value in driver.OUTPUT_NAMES.items()})
        return plan, bindings

    def result(self, completed=5):
        return dict(status='STOPPED_NO_RETRY', failure="TimeoutError('axial wall')", no_retry=True,
            stage_caps=dict(driver.STAGE_CAPS), whole_seconds=300, completed_stages=driver.STAGES[:completed],
            stopped_stage=driver.STAGES[completed] if completed < 6 else None,
            actual_stages=[{'label': 'context/'+label} for label in driver.STAGES[:min(6, completed+1)]],
            scientific_readbacks={label: {} for label in driver.STAGES[:completed]},
            stage_evidence={label: {} for label in driver.STAGES[:completed]},
            partial_outputs_are_not_scientific_checkpoints=True, elapsed_seconds=123., cleanup_errors=[], **driver.QUALIFICATION)

    def test_policy_unchanged_decks_and_tight_caps(self):
        plan, bindings = self.policy()
        driver.validate_policy(plan, bindings)
        for mutation in ('caps', 'math', 'retry', 'auto', 'source', 'order', 'qualified'):
            plan, bindings = self.policy()
            if mutation == 'caps': plan['stage_caps']['axial'] = 21
            elif mutation == 'math': plan['production_config']['maxout'] = 1
            elif mutation == 'retry': plan['no_retry'] = False
            elif mutation == 'auto': plan['run_automatically'] = True
            elif mutation == 'source': plan['source_pins']['fd']['path'] = '/other.py'
            elif mutation == 'order': plan['engineering_stages'].reverse()
            else: plan['qualification']['physics_qualified'] = True
            with self.subTest(mutation=mutation), self.assertRaises(driver.pf.Refusal):
                driver.validate_policy(plan, bindings)

    def test_honest_axial_stop_and_full_success_prefix(self):
        stopped = self.result()
        driver.validate_completed_prefix(stopped)
        complete = self.result(6)
        complete.update(status='PASS_BOUNDED_ENGINEERING_SIX_STAGES', failure=None, stopped_stage=None,
                        partial_outputs_are_not_scientific_checkpoints=False)
        driver.validate_completed_prefix(complete)
        for mutation in ('skip', 'retry', 'false_pass', 'whole_time', 'qualified', 'extra_science', 'partial_claim'):
            bad = copy.deepcopy(stopped)
            if mutation == 'skip': bad['completed_stages'].remove('rank')
            elif mutation == 'retry': bad['actual_stages'].append({'label': 'context/axial'})
            elif mutation == 'false_pass': bad['status'] = 'PASS_BOUNDED_ENGINEERING_SIX_STAGES'
            elif mutation == 'whole_time':
                bad = copy.deepcopy(complete); bad['elapsed_seconds'] = 300.
            elif mutation == 'qualified': bad['full_coupled_convergence_claimed'] = True
            elif mutation == 'extra_science': bad['scientific_readbacks']['axial'] = {'status': 'PASS'}
            else: bad['partial_outputs_are_not_scientific_checkpoints'] = False
            with self.subTest(mutation=mutation), self.assertRaises(driver.pf.Refusal):
                driver.validate_completed_prefix(bad)
        for elapsed in (-1, True, float('nan'), float('inf')):
            bad = copy.deepcopy(complete); bad['elapsed_seconds'] = elapsed
            with self.subTest(elapsed=elapsed), self.assertRaises(driver.pf.Refusal):
                driver.validate_completed_prefix(bad)

    def test_inventory_rejects_symlink_and_shared_inode(self):
        with tempfile.TemporaryDirectory(prefix='spot-bounded-inventory-') as root:
            root = Path(root).resolve(); one = root/'one'; one.write_bytes(b'fixed input')
            self.assertEqual(len(driver.inventory(root)), 1)
            second = root/'two'; second.symlink_to('one')
            with self.assertRaises(driver.pf.Refusal): driver.inventory(root)
            second.unlink(); os.link(one, second)
            with self.assertRaises(driver.pf.Refusal): driver.inventory(root)

    def test_saved_output_same_size_edit_is_rejected(self):
        with tempfile.TemporaryDirectory(prefix='spot-bounded-pin-') as root:
            path = Path(root).resolve()/'basis.xsm'; path.write_bytes(b'first')
            pin = driver.pf.stable_pin(path)
            driver.preserved({'basis.xsm': pin})
            path.write_bytes(b'other')
            with self.assertRaises(driver.pf.Refusal): driver.preserved({'basis.xsm': pin})

    def test_readback_budget_each_read_and_expensive_scan_throttled(self):
        with mock.patch.object(driver, 'inventory', return_value={}):
            live = driver.LiveResources(types.SimpleNamespace(started=0))
        with mock.patch.object(driver, 'owner_budget', return_value=(.1, 1)) as budget, \
             mock.patch.object(driver.time, 'monotonic', return_value=.1), mock.patch.object(live, 'check') as scan:
            for _ in range(100): live.checkpoint()
            self.assertEqual(budget.call_count, 100); scan.assert_not_called()
        with mock.patch.object(driver, 'owner_budget', return_value=(.6, 1)), \
             mock.patch.object(driver.time, 'monotonic', return_value=.6), mock.patch.object(live, 'check') as scan:
            live.checkpoint(); live.checkpoint()
            scan.assert_called_once()

    def test_full_resource_scan_cannot_reset_changed_control_baseline(self):
        original = {'/control': [1, 2, 33188, 1, 1, 2, 3]}
        changed = {'/control': [1, 2, 33188, 1, 1, 2, 4]}
        base = types.SimpleNamespace(started=0, check=lambda: {'values': {'own_output_bytes': 0}})
        with mock.patch.object(driver, 'inventory', side_effect=[original, changed]), mock.patch.object(driver, 'future_absent'):
            live = driver.LiveResources(base)
            with self.assertRaisesRegex(driver.pf.Refusal, 'control'):
                live.full('after_train')
            self.assertEqual(live.control, original)

    def test_output_pin_roles_and_partial_input_prefix(self):
        names = list(driver.LOCAL_INPUTS) + list(driver.OUTPUT_NAMES['train'])
        pins = {name: {'path': str(driver.CONTEXT/name), 'identity': [1, n+2, 33188, 1, 5, 6, 7],
                       'sha256': 'a'*64, 'size_bytes': 5} for n, name in enumerate(names)}
        report = {'output_pins': {pin['path']: pin for pin in pins.values()}, 'successful_output_pins': pins,
                  'actual_stages': [{'label': 'context/train'}], 'completed_stages': ['train']}
        entries = {pin['path']: pin['identity'] for pin in pins.values()}
        driver.validate_outputs(report, entries)
        for mutation in ('swapped_path', 'missing_basis', 'partial_as_science', 'wrong_identity', 'missing_input'):
            bad = copy.deepcopy(report)
            if mutation == 'swapped_path': bad['output_pins'][pins['basis.xsm']['path']]['path'] = '/different/path'
            elif mutation == 'missing_basis': del bad['successful_output_pins']['basis.xsm']
            elif mutation == 'partial_as_science': bad['successful_output_pins']['ax_current.xsm'] = pins['basis.xsm']
            elif mutation == 'wrong_identity': bad['output_pins'][pins['basis.xsm']['path']]['identity'][6] += 1
            else: del bad['successful_output_pins'][driver.LOCAL_INPUTS[-1]]
            with self.subTest(mutation=mutation), self.assertRaises(driver.pf.Refusal):
                driver.validate_outputs(bad, entries)
        prefix = {name: pins[name] for name in driver.LOCAL_INPUTS[:2]}
        before_native = {'actual_stages': [], 'completed_stages': [], 'successful_output_pins': prefix,
                         'output_pins': {pin['path']: pin for pin in prefix.values()}}
        driver.validate_outputs(before_native, {pin['path']: pin['identity'] for pin in prefix.values()})
        del before_native['successful_output_pins'][driver.LOCAL_INPUTS[0]]
        with self.assertRaises(driver.pf.Refusal): driver.validate_outputs(before_native, {pin['path']: pin['identity'] for pin in prefix.values()})

    def test_live_output_cap_and_input_identity_rechecked_each_poll(self):
        with tempfile.TemporaryDirectory(prefix='spot-bounded-live-') as temporary:
            path = Path(temporary).resolve()/'input'; path.write_bytes(b'one')
            pin = driver.pf.stable_pin(path)
            base = types.SimpleNamespace(started=0, dependencies=[],
                plan={'source_pins': {}, 'binding_manifest_pin': pin},
                bindings={'history': [], 'runtime': {'files': {}, 'seal': pin}})
            size = 10
            def output_inventory(path, **kwargs):
                return {} if path == driver.BUNDLE else {'/owned-output': [1, 2, 33188, 1, size, 3, 4]}
            with mock.patch.object(driver, 'inventory', side_effect=output_inventory), \
                 mock.patch.object(driver, 'future_absent'), mock.patch.object(driver, 'owner_budget', return_value=(1., 1)):
                live = driver.LiveResources(base)
                live.last_full = {'values': {'fresh_reserved_bytes': 0, 'history_reserved_bytes': 0,
                    'own_source_reserved_bytes': 0, 'free_after_reserves_bytes': driver.pf.CAPS['free_floor_bytes']+2*driver.OUTPUT_BOUND}}
                self.assertTrue(live.check()['checks']['output'])
                size = driver.OUTPUT_BOUND
                with self.assertRaisesRegex(driver.pf.Refusal, 'output growth'): live.check()
                size = 10; path.write_bytes(b'two')
                with self.assertRaisesRegex(driver.pf.Refusal, 'current7'): live.check()

    def run_synthetic_stop(self, *, postcheck=False):
        with tempfile.TemporaryDirectory(prefix='spot-bounded-run-') as temporary:
            out = Path(temporary).resolve()/'run'; context = out/'context'; result = out/'RESULT.json'
            calls = []
            runner = types.SimpleNamespace(records=[])
            def execute(directory, label, command, cap, **kwargs):
                calls.append(label)
                runner.records.append({'label': 'context/'+label, 'status': 'PASS' if label == 'train' else 'FAIL'})
                if label != 'train': raise TimeoutError('synthetic stage timeout')
                return 'synthetic log'
            runner.execute = execute
            def full(label):
                if postcheck and label == 'after_readback_train':
                    raise ValueError('synthetic resource postcheck failed')
            resources = types.SimpleNamespace(full=full, checkpoint=lambda: None, full_records=[], light_count=0, latest=None)
            with contextlib.ExitStack() as stack:
                for name, value in (('OUT', out), ('CONTEXT', context), ('RESULT', result), ('LOCAL_INPUTS', ()),
                                    ('OUTPUT_NAMES', {key: () for key in driver.STAGES})):
                    stack.enter_context(mock.patch.object(driver, name, value))
                stack.enter_context(mock.patch.object(driver, 'validate_plan', return_value=({'predecessor_admission_pin': {}}, {})))
                stack.enter_context(mock.patch.object(driver, 'source_review', return_value=({}, {})))
                stack.enter_context(mock.patch.object(driver, 'make_resources', return_value=resources))
                stack.enter_context(mock.patch.object(driver.guard, 'create_runner', return_value=runner))
                stack.enter_context(mock.patch.object(driver.guard, 'runner_proof', return_value={}))
                stack.enter_context(mock.patch.object(driver, 'stage_command', return_value=['synthetic-never-executed']))
                stack.enter_context(mock.patch.object(driver, 'stage_evidence', return_value=({}, 'synthetic log')))
                stack.enter_context(mock.patch.object(driver.readback, 'verify_stage', return_value={'status': 'synthetic'}))
                result_pin = driver.run({'path': '/synthetic/PLAN.json'})
                report = driver.pf.read_json(result_pin)
                driver.validate_completed_prefix(report)
            return calls, report

    def test_run_records_failure_and_never_attempts_following_stages(self):
        calls, report = self.run_synthetic_stop()
        self.assertEqual(calls, ['train', 'rank'])
        self.assertEqual(report['status'], 'STOPPED_NO_RETRY')
        self.assertEqual(report['completed_stages'], ['train'])
        self.assertEqual(report['stopped_stage'], 'rank')
        self.assertEqual(set(report['scientific_readbacks']), {'train'})

    def test_post_readback_resource_failure_keeps_previous_completed_prefix(self):
        calls, report = self.run_synthetic_stop(postcheck=True)
        self.assertEqual(calls, ['train'])
        self.assertEqual(report['completed_stages'], [])
        self.assertEqual(report['stopped_stage'], 'train')
        self.assertEqual(report['scientific_readbacks'], {})

    def test_group_absence_requires_esrch(self):
        with mock.patch.object(os, 'getpgrp', return_value=10):
            with mock.patch.object(os, 'killpg', side_effect=ProcessLookupError()): self.assertTrue(driver.group_absent(11))
            with mock.patch.object(os, 'killpg', return_value=None): self.assertFalse(driver.group_absent(11))
            with mock.patch.object(os, 'killpg', side_effect=PermissionError()):
                with self.assertRaises(PermissionError): driver.group_absent(11)
            with self.assertRaises(driver.pf.Refusal): driver.group_absent(True)

    def test_prepare_and_verify_cli_do_not_call_run(self):
        with mock.patch.object(driver, 'prepare', return_value={'path': 'synthetic'}), \
             mock.patch.object(driver, 'verify', return_value={'status': 'synthetic'}), \
             mock.patch.object(driver, 'run', side_effect=AssertionError('run must be explicit')), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(driver.main(['prepare']), 0)
            self.assertEqual(driver.main(['verify', '--plan-pin', '{}', '--result-pin', '{}']), 0)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            driver.main(['run', '--plan-pin', '{}', '--extend-seconds', '600'])

    def test_independent_source_review_requires_exact_plan_and_actual_exit(self):
        plan, _ = self.policy()
        planpin = {'path': str(driver.PLAN_PATH), 'sha256': 'a'*64}
        pin = lambda path: {'path': str(path), 'sha256': 'b'*64}
        reviewpin = pin(driver.BUNDLE/'SOURCE_REVIEW.json')
        review = dict(schema='A1B2A3_BOUNDED_SOURCE_REVIEW_V1', status='PASS_SOURCE_ONLY', source_only=True,
            native_started=False, failure=None, plan_pin=planpin,
            **{key: copy.deepcopy(plan[key]) for key in ('source_pins', 'caps', 'resource_policy', 'qualification')})
        tools = dict(schema='A1B2A3_BOUNDED_SOURCE_REVIEW_TOOLS_V1', observed_closed=True, original_integer_exit_code=0,
            actual_terminal_return={'exit_code': 0, 'output': json.dumps({'review_pin': reviewpin})})
        read = lambda value: review if Path(value['path']).name == 'SOURCE_REVIEW.json' else tools
        with mock.patch.object(driver.pf, 'stable_pin', side_effect=pin), mock.patch.object(driver.pf, 'read_json', side_effect=read):
            self.assertEqual(driver.source_review(planpin, plan)[0], reviewpin)
            for mutation in ('plan', 'failure', 'native', 'closed', 'bool_exit', 'session', 'wrong_pin'):
                oldreview, oldtools = copy.deepcopy(review), copy.deepcopy(tools)
                if mutation == 'plan': review['plan_pin'] = {'path': '/other'}
                elif mutation == 'failure': review['failure'] = 'known failure'
                elif mutation == 'native': review['native_started'] = True
                elif mutation == 'closed': tools['observed_closed'] = False
                elif mutation == 'bool_exit': tools['actual_terminal_return']['exit_code'] = False
                elif mutation == 'session': tools['actual_terminal_return']['session_id'] = 4
                else: tools['actual_terminal_return']['output'] = json.dumps({'review_pin': {'path': '/other'}})
                with self.subTest(mutation=mutation), self.assertRaises(driver.pf.Refusal): driver.source_review(planpin, plan)
                review.clear(); review.update(oldreview); tools.clear(); tools.update(oldtools)

    def test_stage_receipt_requires_exact_environment_and_typed_fds(self):
        with tempfile.TemporaryDirectory(prefix='spot-bounded-receipt-') as temporary:
            context = Path(temporary).resolve()
            (context/'train.log').write_text('synthetic actual log')
            pin = lambda path, **kwargs: {'path': str(path), 'identity': [1, 2, 33188, 1, 1, 2, 3], 'sha256': 'a'*64, 'size_bytes': 1}
            planpin = pin(driver.PLAN_PATH)
            stage = dict(runtime_pin=pin('/bound/Dragon'), deck_pin=pin('/bound/train.x2m'),
                         readonly_fd_inputs=[{'fd': n, 'role': role, 'pin': pin('/bound/'+str(n))} for n, role in fd.FD_ROLES])
            plan = {'predecessor_admission_pin': pin('/bound/admission'), 'fd_stages': {'train': stage}}
            watch = dict(command=['synthetic'], returncode=0, rss_cap_mib=512, own_child_only=True,
                         liveness_group_cleanup=True, wall_cap_seconds=60, elapsed_seconds=1., sampled_peak_rss_mib=10., pid=1234, limit_failure=None)
            record = dict(label='context/train', command=['synthetic'], wall_cap_seconds=60, status='PASS')
            receipt = dict(schema='A1B2A3_BOUNDED_FD_BEFORE_EXEC_V1', stage_label='train', PID=1234, process_group=1234,
                new_child_spawned=False, bounded_plan_pin=planpin, predecessor_admission_pin=plan['predecessor_admission_pin'],
                runtime_pin=stage['runtime_pin'], stdin_deck_pin=stage['deck_pin'], stdin_readonly_fd=0,
                stdin_observed_identity=stage['deck_pin']['identity'], cpu_soft_hard_seconds=[60, 60], cwd=str(context),
                exact_native_exec_argv=[stage['runtime_pin']['path']], manifest_pin=pin(context/'train.FD_manifest.json'),
                fixed_fd_proofs=[dict(row, readonly=True, complete_SHA_verified=True, inheritable=True,
                                     observed_identity=row['pin']['identity']) for row in stage['readonly_fd_inputs']],
                native_environment=dict(driver.previous.ENV, PATH='/usr/bin:/bin', HOME=pwd.getpwuid(os.getuid()).pw_dir, LANG='C', LC_ALL='C'))
            read = lambda value: watch if str(value['path']).endswith('.watchdog.json') else receipt
            with mock.patch.object(driver, 'CONTEXT', context), mock.patch.object(driver, 'stage_command', return_value=['synthetic']), \
                 mock.patch.object(driver, 'group_absent', return_value=True), mock.patch.object(driver.pf, 'stable_pin', side_effect=pin), \
                 mock.patch.object(driver.pf, 'read_json', side_effect=read), \
                 mock.patch.object(driver.guard, 'load_guards', return_value=(None, types.SimpleNamespace(check_dragon_log=lambda *args: None), None)):
                self.assertTrue(driver.stage_evidence(plan, {}, planpin, 'train', record, success=True)[0]['own_process_group_absent'])
                for mutation in ('env', 'stdin_bool', 'fd_string', 'not_readonly', 'not_inherit', 'wall_nan', 'rss_inf', 'exit_bool'):
                    oldreceipt, oldwatch = copy.deepcopy(receipt), copy.deepcopy(watch)
                    if mutation == 'env': receipt['native_environment']['DYLD_INSERT_LIBRARIES'] = '/other'
                    elif mutation == 'stdin_bool': receipt['stdin_readonly_fd'] = False
                    elif mutation == 'fd_string': receipt['fixed_fd_proofs'][0]['fd'] = '101'
                    elif mutation == 'not_readonly': receipt['fixed_fd_proofs'][0]['readonly'] = False
                    elif mutation == 'not_inherit': receipt['fixed_fd_proofs'][0]['inheritable'] = False
                    elif mutation == 'wall_nan': watch['elapsed_seconds'] = float('nan')
                    elif mutation == 'rss_inf': watch['sampled_peak_rss_mib'] = float('inf')
                    else: watch['returncode'] = False
                    with self.subTest(mutation=mutation), self.assertRaises(driver.pf.Refusal):
                        driver.stage_evidence(plan, {}, planpin, 'train', record, success=True)
                    receipt.clear(); receipt.update(oldreceipt); watch.clear(); watch.update(oldwatch)


if __name__ == '__main__':
    unittest.main()
