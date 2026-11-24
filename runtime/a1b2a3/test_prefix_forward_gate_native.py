"""Pure tests for the bounded native-fixture generator and result checker.

No compiler or executable runs in this module. The separately authorized
owner invokes native.run_suite with real bounded callbacks.
"""
from __future__ import annotations

import ast
import copy
import io
from pathlib import Path
import subprocess
import struct
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

import prefix_forward_gate_native as native
import prefix_forward_gate_recipe as recipe

WORK_DIRECTORY = None


def output(rows=1, commits=1):
    text = 'GATE_FIXTURE transport_started=false\nGATE_FIXTURE physics_qualified=false\n'
    for jt in range(1, rows+1):
        text += 'GATE_FIXTURE_PHYSICAL jt='+str(jt)+' bits='+'3FF0000000000000'*370+'\n'
        if jt <= commits:
            text += 'GATE_FIXTURE_COMMIT jt='+str(jt)+'\n'
    return text


class GateNativePureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parent, cls.gate, cls.pins = native.source_states()
        cls.bundle = native.source_bundle(cls.parent, cls.gate)

    def test_complete_diagnostics_and_kernels_are_literal_source_bytes(self):
        for tag, data in (('parent', self.parent), ('gate', self.gate)):
            self.assertEqual(self.bundle[tag+'_diagnostic.f90'], data[recipe.DIAGNOSTIC])
            self.assertEqual(self.bundle[tag+'_kernel.f90'], data[recipe.KERNEL])
        self.assertEqual(self.bundle['equation_kernel.f90'], self.parent['src/equation_kernel.f90'])
        for name in recipe.SELECTED:
            self.assertEqual(recipe.reverse_gate(name, self.gate[name]), self.parent[name])
            self.assertEqual(self.pins[name]['gate_sha256'], native.sha(self.gate[name]))

    def test_actual_complete_dispatcher_identical_in_both_variants(self):
        self.assertEqual(self.bundle['parent_dispatch.f'], self.bundle['gate_dispatch.f'])
        original = self.parent[recipe.FLU].split(b'*DECK FLUSP64\n')[1]
        self.assertEqual(self.bundle['parent_dispatch.f'], original)
        self.assertIn(b'FUN(:NUN,NGIND(JJ))=F2(:NUN,JJ)', original)
        self.assertEqual(original.count(b'CALL SPOF64('), 1)

    def test_original_error_reduction_and_gate_tokens_preserved(self):
        for tag, source in (('parent', self.parent), ('gate', self.gate)):
            actual = native.fragment(source[recipe.FLU].decode('ascii'),
                '      EINN=0.0\n      ICHAR=ICHAR+1\n',
                '  280 CALL SPOT_PF_IT1_END(IT,JT)\n', include_stop=True)
            generated = self.bundle[tag+'_driver.f'].decode('ascii')
            instrumented = native.fragment(generated, '      EINN=0.0\n      ICHAR=ICHAR+1\n',
                '  280 CALL SPOT_PF_IT1_END(IT,JT)\n', include_stop=True)
            added = ('      CALL FIXTURE_COMMIT(JT,FLUX(1,1,5),FLUX(1,1,6),\n'
                     '     & FLUX(1,1,7))\n')
            self.assertEqual(instrumented.replace(added, ''), actual)
            self.assertIn('      GINN=GINN/FINN\n', instrumented)
            self.assertIn('      EINN=MAX(EINN,GINN)\n', instrumented)
            self.assertEqual(instrumented.count('IF(EINN.LT.EPSINR)'), 1)
            self.assertIn('MAXINR=740', generated)
            self.assertIn('EPSINR=5.0E-8', generated)

    def test_proposal_precedes_actual_end_and_writeback_precedes_gate(self):
        source = self.bundle['gate_driver.f'].decode('ascii')
        ordered = ['CALL FIXTURE_PROPOSAL(', 'CALL SPOT_EQ_END(', 'EINN=0.0',
                   'FLUX(:NUNKNO,IG,6)=FLUX(:NUNKNO,IG,7)', 'CALL FIXTURE_COMMIT(',
                   'IF(EINN.LT.EPSINR)', 'IINR_STATE=1', 'CALL SPOT_IG_GATE(',
                   'GOTO 280']
        positions = [source.index(item) for item in ordered]
        self.assertEqual(positions, sorted(positions))
        self.assertIn('CALL XABORT(\'FIXTURE REACHED SECOND OUTER WORK\')', source)

    def test_native_state_lifecycle_and_full_snapshots_are_not_replaced(self):
        text = self.bundle['gate_diagnostic.f90'].decode('ascii')
        for token in ('subroutine equation_begin(', 'subroutine equation_capture(',
                      'subroutine equation_end(', 'subroutine full_equation_snapshot()',
                      'all(seen(start_group:NG))', 'call PF_END_STATE(',
                      'current_jt==[1,10,20,30]', 'subroutine inner_gate_finish('):
            self.assertIn(token, text)
        self.assertNotIn('manufactured', text.lower())
        self.assertIn('call equation_capture(', native.MANUFACTURED)
        self.assertIn('call fixture_field(previous,expected_old)', native.MANUFACTURED)
        self.assertIn('do k=1,1800', native.MANUFACTURED)
        self.assertIn('transfer(field(k,g),0_int64)', native.MANUFACTURED)

    def test_all_source_anchors_reject_drift_or_duplicate(self):
        step = (native.HERE/'prefix_forward_step.f90').read_bytes()
        for before in (b'DO 270 JT=1,MAXINR', b'      EINN=0.0\n',
                       b'*DECK FLUSP64\n', b'  280 CALL SPOT_PF_IT1_END(IT,JT)\n'):
            with self.subTest(anchor=before), self.assertRaises((RuntimeError, ValueError)):
                native.driver(self.gate[recipe.FLU].replace(before, b'CHANGED', 1), step)
        with self.assertRaises(RuntimeError):
            native.driver(self.gate[recipe.FLU], step.replace(b'npsys=0; npsys(g)=g', b'npsys=0'))
        with self.assertRaises(RuntimeError):
            native.fragment('start end start', 'start', 'end')

    def test_manufactured_scattering_and_scope_are_explicit(self):
        self.assertIn('n=0; t=2', native.GANLIB)
        self.assertIn('values=0', native.GANLIB)
        self.assertIn('total=1.0d0; scat=0.0d0', native.MANUFACTURED)
        for tag in ('parent', 'gate'):
            text = self.bundle[tag+'_driver.f']
            self.assertIn(b'transport_started=false', text)
            self.assertIn(b'physics_qualified=false', text)
            self.assertNotIn(b'CALL SPOT_PF_FORWARD(', text)

    def test_manufactured_writeback_reproduces_actual_roundoff_boundary(self):
        # Retained NATIVE_002, JT9/group280: the direct P0 was four ULP below
        # the real 32-angle reconstruction, which correctly triggered STOP17.
        direct = struct.unpack('>d', bytes.fromhex('3FD6909EF9A7B2F9'))[0]
        modal = 0.0
        for _ in range(32):
            modal = modal + (1.0/32.0)*direct
        self.assertEqual(struct.pack('>d', modal).hex().upper(), '3FD6909EF9A7B2FD')
        self.assertNotEqual(struct.pack('>d', direct), struct.pack('>d', modal))
        ordered = ('cell=value; face=value', 'modal=0.0d0', 'do n=1,32',
                   'modal=modal+dn(1,n)*cell(n,1,1)',
                   'expected_new(g)=dble(basis(1,1))*modal',
                   'f2(3*(r-1)+1,j)=dble(basis(1+(r-1)/48,1))*modal')
        positions = [native.MANUFACTURED.index(token) for token in ordered]
        self.assertEqual(positions, sorted(positions))
        self.assertNotIn('expected_new(g)=value', native.MANUFACTURED)
        self.assertIn('new_phi(r,l,g)==radial_basis(i,g)*modal',
                      self.bundle['gate_diagnostic.f90'].decode('ascii'))

    def test_modal_reconstruction_preserves_requested_natural_gate_boundaries(self):
        # Keep all three nontrivial decay factors. Rounding in a manufactured
        # no-decay round remains below the original REAL32 epsilon.
        epsilon = struct.unpack('f', struct.pack('f', 5e-8))[0]
        for stop_at in (1, 30, 31, 60):
            for residue in (0, 1, 2):
                old = 1.0
                for jt in range(1, stop_at+1):
                    cell = old*(.875+residue/64) if jt < stop_at else old
                    modal = 0.0
                    for _ in range(32):
                        modal = modal + (1.0/32.0)*cell
                    passed = abs(old-modal)/abs(modal) < epsilon
                    self.assertEqual(passed, jt == stop_at, (stop_at, residue, jt))
                    old = modal

    def test_new_module_has_no_launch_fallback_or_unbounded_parallelism(self):
        source = Path(native.__file__).read_text()
        tree = ast.parse(source)
        imports = {alias.name.split('.')[0] for node in ast.walk(tree)
                   if isinstance(node, ast.Import) for alias in node.names}
        self.assertFalse(imports & {'subprocess', 'os', 'threading', 'multiprocessing'})
        for item in ('Popen(', 'os.system(', 'shell=True', 'Thread(', 'unlink(', 'rmtree('):
            self.assertNotIn(item, source)
        self.assertEqual(native.FLAGS,
            ('-O0', '-g0', '-ffp-contract=off', '-fno-fast-math', '-fcheck=all'))

    def test_generated_fixed_source_obeys_72_column_limit(self):
        for name, raw in self.bundle.items():
            if not name.endswith('_driver.f'):
                continue
            for number, line in enumerate(raw.decode().splitlines(), 1):
                if not line.startswith('*'):
                    self.assertLessEqual(len(line), 72, (name, number, line))
        self.assertLess(sum(map(len, self.bundle.values())), native.SOURCE_LIMIT)

    def test_local_work_envelope_covers_retained_build_and_rejects_overflow(self):
        # Logical capacities avoid materializing MiB-sized test files. Every
        # linked file is counted, including small owner stdin/stderr artifacts.
        def tree(sizes):
            files = [SimpleNamespace(is_symlink=lambda: False, is_file=lambda: True,
                     stat=lambda size=size: SimpleNamespace(st_size=size)) for size in sizes]
            return SimpleNamespace(rglob=lambda pattern: iter(files))
        self.assertEqual(native.WORK_LIMIT, 3*2**20)
        self.assertEqual(native.SOURCE_LIMIT, 256*1024)
        self.assertEqual(native._work_size(tree([2_098_662])), 2_098_662)
        self.assertEqual(native._work_size(tree([native.WORK_LIMIT-1, 1])), native.WORK_LIMIT)
        with self.assertRaisesRegex(RuntimeError, 'fixture source/object/module/executable cap'):
            native._work_size(tree([native.WORK_LIMIT, 1]))
        self.assertEqual(len(native.CASES), 7)
        self.assertEqual(len(native.CHECKS), 13)

    def test_trace_requires_exact_all_group_bits_and_sequential_commits(self):
        rows, commits = native.trace(output(2, 2))
        self.assertEqual([row[0] for row in rows], [1, 2])
        self.assertEqual(commits, [1, 2])
        for text in (output().replace('bits=3FF', 'bits=3F'),
                     output().replace('jt=1', 'jt=2'),
                     output().replace('transport_started=false', 'transport_started=true'),
                     output().replace('COMMIT jt=1', 'COMMIT jt=2')):
            with self.subTest(text=text[:80]), self.assertRaises(RuntimeError):
                native.trace(text)

    def test_original_stream_comparison_preserves_every_protocol_byte(self):
        text = 'ignored\nSPOT_EQUATION_V1 a=1\nSPOT_INNER_GATE_V1 b=2\nSPOT_PREFIX_FORWARD_V1 c=3\n'
        self.assertEqual(native.original_stream(text), ['SPOT_EQUATION_V1 a=1', 'SPOT_PREFIX_FORWARD_V1 c=3'])

    def test_cases_cover_both_sides_of_old_stop_and_cap_boundary(self):
        self.assertEqual(len(native.CASES), 7)
        self.assertEqual([(c[2], c[3]) for c in native.CASES[1:6]],
            [(60, 'cap'), (1, 'natural_inner'), (30, 'natural_inner'),
             (31, 'natural_inner'), (60, 'natural_inner')])
        self.assertEqual(native.CASES[-1], ('gate', 'missing-capture31', 30, 'refusal'))

    def test_case_validation_reads_exact_native_stdout_and_rejects_bad_branch(self):
        import a1b2a3_gate_readback as readback
        observed = dict(terminal=dict(reason='natural_inner', jt=1),
            finite_gate_qualified=True, gates=[dict(loop_solved=92, branch='pass')],
            actual_inner_passed=True, original_window_complete=False)
        result = SimpleNamespace(returncode=0, stdout=output())
        seen = []
        def read(stream, **kwargs):
            seen.append(stream.read()); return copy.deepcopy(observed)
        with mock.patch.object(readback, 'read_stream', side_effect=read):
            row, physical = native.validate_case('gate', 'natural1', 1, 'natural_inner', result)
        self.assertEqual(seen, [result.stdout.encode('ascii')])
        self.assertEqual(row['stdout_sha256'], native.sha(seen[0]))
        self.assertEqual(len(physical), 1)
        observed['actual_inner_passed'] = False
        with mock.patch.object(readback, 'read_stream', side_effect=read), self.assertRaises(RuntimeError):
            native.validate_case('gate', 'natural1', 1, 'natural_inner', result)

    def test_native_failure_or_unreached_terminal_not_claimed_as_pass(self):
        for result in (SimpleNamespace(returncode=17, stdout=output()),
                       SimpleNamespace(returncode=0, stdout=output()+'FIXTURE REACHED SECOND OUTER WORK')):
            with self.assertRaises(RuntimeError):
                native.validate_case('gate', 'natural1', 1, 'natural_inner', result)

    def test_missing_actual_capture_requires_error_and_strict_reader_rejection(self):
        import a1b2a3_gate_readback as readback
        marker = 'SPOT_EQUATION_V1 event=ERROR reason=missing active group CAPTURE'
        text = output(31, 30)+marker+'\nGATE_FIXTURE_REFUSED reason=missing active group CAPTURE\n'
        result = SimpleNamespace(returncode=17, stdout=text)
        seen = []
        def read(stream, **kwargs):
            raw = stream.read(); seen.append(raw)
            if marker.encode() in raw:
                raise readback.Refusal('actual ERROR')
            return dict(gates=[{}]*30, terminal=None)
        with mock.patch.object(readback, 'read_stream', side_effect=read):
            checked, _ = native.validate_case('gate', 'missing-capture31', 30, 'refusal', result)
        self.assertEqual(checked['original_commits'], 30)
        self.assertEqual(seen, [text.encode(), text[:text.index(marker)].encode()])
        with mock.patch.object(readback, 'read_stream', return_value=dict(gates=[{}]*30, terminal=None)), \
             self.assertRaisesRegex(RuntimeError, 'must refuse'):
            native.validate_case('gate', 'missing-capture31', 30, 'refusal', result)

    def test_no_compile_without_all_callbacks_or_exclusive_work(self):
        with tempfile.TemporaryDirectory(dir=WORK_DIRECTORY) as directory, \
             mock.patch.object(subprocess, 'Popen', side_effect=AssertionError('native forbidden')):
            with self.assertRaisesRegex(RuntimeError, 'callbacks'):
                native.run_suite(None, lambda *a, **k: None, lambda n: None,
                                 directory, compiler='/compiler', read_check=lambda: None,
                                 read_boundary=lambda *args: None)
            (Path(directory)/'existing').write_bytes(b'x')
            with self.assertRaisesRegex(RuntimeError, 'exclusive empty'):
                native.run_suite(lambda *a: None, lambda *a, **k: None, lambda n: None,
                                 directory, compiler='/compiler', read_check=lambda: None,
                                 read_boundary=lambda *args: None)

    def test_orchestration_uses_only_injected_sequential_single_object_commands(self):
        # Small synthetic bundle keeps this pure callback test tiny; source
        # extraction and every real Fortran byte are checked separately above.
        names = self.bundle.keys(); tiny = {name: b'!fixture\n' for name in names}
        calls, writes, registrations = [], [], []
        def run(argv, cwd, **kwargs):
            calls.append((argv, cwd, kwargs))
            if argv[0] == '/compiler':
                Path(argv[argv.index('-o')+1]).write_bytes(b'object')
                return SimpleNamespace(returncode=0, stdout='')
            tag = Path(argv[0]).parent.name
            return SimpleNamespace(returncode=0, stdout=tag)
        def validation(tag, scenario, count, reason, result, **kwargs):
            rows = [(jt, 'same') for jt in range(1, count+1)]
            return dict(tag=tag, scenario=scenario), rows
        with tempfile.TemporaryDirectory(dir=WORK_DIRECTORY) as directory, \
             mock.patch.object(native, 'source_states', return_value=({}, {}, {})), \
             mock.patch.object(native, 'source_bundle', return_value=tiny), \
             mock.patch.object(native, 'validate_case', side_effect=validation), \
             mock.patch.object(native, 'original_stream', return_value=['same']), \
             mock.patch.object(subprocess, 'Popen', side_effect=AssertionError('native forbidden')):
            result = native.run_suite(run, lambda p, **kw: registrations.append((p,kw)),
                writes.append, directory, compiler='/compiler', read_check=lambda: None,
                                 read_boundary=lambda *args: None)
        self.assertEqual(len(calls), 23)
        self.assertEqual(sum('-c' in c[0] for c in calls), 14)
        self.assertEqual(len(registrations), len(tiny))
        self.assertEqual(sum(writes), sum(map(len, tiny.values())))
        self.assertEqual(result['tests']['executed'], list(native.CHECKS))
        self.assertEqual(result['tests']['failures'], 0)
        self.assertFalse(result['native_transport_equivalence_verified'])
        self.assertFalse(result['transport_started'])
        self.assertFalse(calls[-1][2]['expected_success'])

    def test_physical_or_old_stream_difference_refuses_suite(self):
        tiny = {name: b'!fixture\n' for name in self.bundle}
        def run(argv, cwd, **kwargs):
            if argv[0] == '/compiler':
                Path(argv[argv.index('-o')+1]).write_bytes(b'object')
                return SimpleNamespace(returncode=0, stdout='')
            return SimpleNamespace(returncode=0, stdout=Path(argv[0]).parent.name)
        for mismatch in ('physical', 'original'):
            def validation(tag, scenario, count, reason, result, **kwargs):
                rows = [(jt, 'same') for jt in range(1, count+1)]
                if mismatch == 'physical' and tag == 'gate' and scenario == 'cap':
                    rows[29] = (30, 'one_changed_bit')
                return {}, rows
            def original(text):
                return [text if mismatch == 'original' else 'same']
            with self.subTest(mismatch=mismatch), \
                 tempfile.TemporaryDirectory(dir=WORK_DIRECTORY) as directory, \
                 mock.patch.object(native, 'source_states', return_value=({}, {}, {})), \
                 mock.patch.object(native, 'source_bundle', return_value=tiny), \
                 mock.patch.object(native, 'validate_case', side_effect=validation), \
                 mock.patch.object(native, 'original_stream', side_effect=original), \
                 mock.patch.object(subprocess, 'Popen', side_effect=AssertionError('native forbidden')), \
                 self.assertRaisesRegex(RuntimeError, 'differ'):
                native.run_suite(run, lambda *a, **k: None, lambda n: None,
                                 directory, compiler='/compiler', read_check=lambda: None,
                                 read_boundary=lambda *args: None)


class DetachedReaderBoundaryTests(unittest.TestCase):
    def test_every_record_uses_cheap_check_with_only_two_full_boundaries(self):
        events = []
        answer = ({'ok': True}, [('physical', 'bits')])
        def validate(*args, **kwargs):
            for _ in range(4):
                kwargs['check']()
            return answer
        with mock.patch.object(native, 'validate_case', side_effect=validate):
            observed = native.validate_case_bounded('gate', 'cap', 60, 'cap', object(),
                read_check=lambda: events.append('clock'),
                read_boundary=lambda tag, case, phase: events.append((tag, case, phase)))
        self.assertIs(observed, answer)
        self.assertEqual(events, [('gate', 'cap', 'before'), *['clock']*4, ('gate', 'cap', 'after')])

    def test_parser_first_failure_survives_failed_final_boundary(self):
        primary, closing = RuntimeError('parser'), RuntimeError('final full gate')
        events = []
        def boundary(tag, case, phase):
            events.append(phase)
            if phase == 'after':
                raise closing
        with mock.patch.object(native, 'validate_case', side_effect=primary):
            with self.assertRaises(RuntimeError) as observed:
                native.validate_case_bounded('gate', 'cap', 60, 'cap', object(),
                    read_check=lambda: None, read_boundary=boundary)
        self.assertIs(observed.exception, primary)
        self.assertEqual(events, ['before', 'after'])
        self.assertTrue(any('final full gate' in note for note in primary.__notes__))

    def test_final_boundary_refusal_prevents_success(self):
        events = []
        def boundary(tag, case, phase):
            events.append(phase)
            if phase == 'after':
                raise RuntimeError('final full gate')
        with mock.patch.object(native, 'validate_case', return_value=({}, [])), \
             self.assertRaisesRegex(RuntimeError, 'final full gate'):
            native.validate_case_bounded('gate', 'cap', 60, 'cap', object(),
                read_check=lambda: None, read_boundary=boundary)
        self.assertEqual(events, ['before', 'after'])

    def test_no_parse_after_first_boundary_refusal_but_final_boundary_attempted(self):
        events = []
        def boundary(tag, case, phase):
            events.append(phase)
            if phase == 'before':
                raise RuntimeError('initial full gate')
        with mock.patch.object(native, 'validate_case', side_effect=AssertionError('parse forbidden')), \
             self.assertRaisesRegex(RuntimeError, 'initial full gate'):
            native.validate_case_bounded('gate', 'cap', 60, 'cap', object(),
                read_check=lambda: None, read_boundary=boundary)
        self.assertEqual(events, ['before', 'after'])


if __name__ == '__main__':
    unittest.main()
