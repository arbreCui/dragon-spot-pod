"""Source-only tests: no compiler, native program, initialization or transport."""
import ast
import copy
from pathlib import Path
import tempfile
import types
import unittest
from unittest import mock

import prefix_forward_build as build


class PrefixForwardBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = build.legacy()
        cls.v1 = {name: cls.old.derive_source(name, (build.ROOT/name).read_bytes())[0]
                  for name in (build.FLU, build.SPOT)}
        cls.plan = cls.old.source_plan()
        cls.step = (build.HERE/'prefix_forward_step.f90').read_text()

    def test_default_is_exact_v1_without_added_calls(self):
        for name, raw in self.v1.items():
            got, proof = build.derive_source(name, raw)
            self.assertEqual(got, raw)
            self.assertNotIn(b'SPOT_PF_', got)
            self.assertTrue(proof['disabled_exact_v1'])
            self.assertFalse(proof['additional_physical_calls_enabled'])

    def test_enabled_has_exact_inverse_to_original_solver(self):
        for name, raw in self.v1.items():
            got, proof = build.derive_source(name, raw, 'first-forward-prefix')
            self.assertEqual(build.reverse_forward(name, got, 'first-forward-prefix'), raw)
            self.assertEqual(self.old.erase_insertions(build.reverse_forward(name, got,
                             'first-forward-prefix')), (build.ROOT/name).read_bytes())
            self.assertTrue(proof['original_v1_hooks_unchanged'])
        self.assertEqual(build.derive_source(build.SPOT, self.v1[build.SPOT],
                         'first-forward-prefix')[0], self.v1[build.SPOT])

    def test_old_rhs_and_system_precede_forward_and_loop_dispatch(self):
        text = build.derive_source(build.FLU, self.v1[build.FLU], 'first-forward-prefix')[0].decode()
        sequence = ['CALL SPOT_PF_CONFIGURE()', 'CALL SPOT_EQ_BEGIN(',
                    'FLUX(:NUNKNO,IGDEB:NGRP,7)=', '  140 CONTINUE\n',
                    "JPSYS=LCMGID(IPSYS,'GROUP')", 'CALL SPOT_PF_STAGE(IT,JT,1)',
                    'CALL SPOT_PF_FORWARD(', 'CALL SPOT_PF_STAGE(IT,JT,2)',
                    build.DISPATCH_ANCHOR, 'CALL SPOT_EQ_END(']
        indices = [text.index(value) for value in sequence]
        self.assertEqual(indices, sorted(indices))
        self.assertEqual(text.count('CALL SPOT_PF_FORWARD('), 1)
        # The new block is within the existing inner loop, but its condition
        # permits only the first sweep of the first outer iteration.
        self.assertTrue(build.FORWARD.startswith('      IF((IT.EQ.1).AND.(JT.EQ.1)) THEN\n'))
        self.assertTrue(build.CONFIGURE.startswith('      IF((IT.EQ.1).AND.(JT.EQ.1)) THEN\n'))

    def test_new_fixed_form_lines_fit_and_v1_hooks_are_verbatim(self):
        for block in (build.CONFIGURE, build.FORWARD, build.END_FORWARD):
            self.assertTrue(all(len(line) <= 72 for line in block.splitlines()))
        derived = build.derive_source(build.FLU, self.v1[build.FLU], 'first-forward-prefix')[0]
        self.assertEqual(derived.count(b'CALL SPOT_EQ_'), self.v1[build.FLU].count(b'CALL SPOT_EQ_'))
        self.assertEqual(derived.replace(build.CONFIGURE.encode(), b'').replace(build.FORWARD.encode(), b'').replace(
                         build.END_FORWARD.encode(), build.END_LABEL.encode()),
                         self.v1[build.FLU])

    def test_common_inner_exit_retains_label_and_stops_before_outer_promotion(self):
        text = build.derive_source(build.FLU, self.v1[build.FLU], 'first-forward-prefix')[0].decode()
        self.assertIn(build.END_FORWARD, text)
        self.assertLess(text.index('  270 CONTINUE'), text.index(build.END_FORWARD))
        self.assertLess(text.index(build.END_FORWARD), text.index('FLUX(:NUNKNO,:NGRP,3)=FLUX('))
        self.assertEqual(text.count('GOTO 280'), self.v1[build.FLU].decode().count('GOTO 280'))

    def test_unknown_mode_name_type_source_and_nonbytes_refused(self):
        for value in (None, True, 1, [], {}, 'hold-prefix', 'FIRST-FORWARD-PREFIX'):
            with self.subTest(value=value), self.assertRaises(RuntimeError):
                build.derive_source(build.FLU, self.v1[build.FLU], value)
        with self.assertRaises(RuntimeError):
            build.derive_source('src/other.f', b'')
        with self.assertRaises(RuntimeError):
            build.derive_source(build.FLU, self.v1[build.FLU].decode())

    def test_changed_missing_and_duplicate_v1_anchors_refused(self):
        raw = self.v1[build.FLU]
        anchor = build.DISPATCH_ANCHOR.encode()
        for value in (raw.replace(anchor, b''), raw+anchor,
                      raw.replace(b'      ZMU=1.0\n', b'      ZMU=2.0\n')):
            with self.assertRaisesRegex(RuntimeError, 'pinned V1'):
                build.derive_source(build.FLU, value, 'first-forward-prefix')

    def test_hold_control_and_double_instrumentation_refused(self):
        for mode in build.MODES:
            with self.assertRaisesRegex(RuntimeError, 'hold-prefix'):
                build.derive_source(build.FLU, self.v1[build.FLU]+b'CALL SPOT_PC_INJECT()\n', mode)
        derived = build.derive_source(build.FLU, self.v1[build.FLU], 'first-forward-prefix')[0]
        with self.assertRaisesRegex(RuntimeError, 'already prefix-forward'):
            build.derive_source(build.FLU, derived, 'first-forward-prefix')

    def test_inverse_rejects_missing_duplicate_extra_or_modified_calls(self):
        raw = build.derive_source(build.FLU, self.v1[build.FLU], 'first-forward-prefix')[0]
        for bad in (raw.replace(build.CONFIGURE.encode(), b''), raw+build.FORWARD.encode(),
                    raw+b'      CALL SPOT_PF_OTHER()\n',
                    raw.replace(b'      ZMU=1.0\n', b'      ZMU=2.0\n')):
            with self.assertRaises(RuntimeError):
                build.reverse_forward(build.FLU, bad, 'first-forward-prefix')
        with self.assertRaises(RuntimeError):
            build.reverse_forward(build.FLU, raw, 'disabled')

    def test_disabled_source_closure_is_the_unmodified_v1_closure(self):
        manifest, changed, _ = build.source_plan()
        original, old_changed, _ = self.plan
        self.assertEqual(manifest['sources'], original['sources'])
        self.assertEqual(manifest['summary'], original['summary'])
        self.assertEqual(changed, old_changed)
        self.assertFalse(manifest['prefix_forward_derivation']['new_sources'])

    def fake_legacy(self, plan=None):
        return types.SimpleNamespace(source_plan=lambda: copy.deepcopy(self.plan if plan is None else plan),
            pin=self.old.pin, erase_insertions=self.old.erase_insertions)

    def new_sources(self, root, *, hold=False):
        for name in build.NEW_SOURCES:
            raw = (build.HERE/name).read_bytes() if (build.HERE/name).exists() else b'! staged fixture\n'
            if hold and name == 'prefix_forward_step.f90':
                raw += b'CALL SPOT_PC_INJECT()\n'
            (root/name).write_bytes(raw)

    def test_enabled_source_manifest_has_one_replacement_and_two_additions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            self.new_sources(root)
            with mock.patch.object(build, 'HERE', root), mock.patch.object(build, 'legacy', return_value=self.fake_legacy()):
                manifest, changed, _ = build.source_plan('first-forward-prefix')
        paths = [row['path'] for row in manifest['sources']]
        self.assertEqual(paths.count('src/equation_diagnostic.f90'), 1)
        self.assertEqual(paths.count('src/prefix_forward_step.f90'), 1)
        self.assertEqual(paths.count('src/prefix_forward_kernel.f90'), 1)
        self.assertNotIn('src/prefix_forward_diagnostic.f90', paths)
        self.assertLess(paths.index('src/prefix_forward_kernel.f90'), paths.index('src/equation_diagnostic.f90'))
        self.assertEqual(len(paths), len(self.plan[0]['sources'])+2)
        for row in manifest['sources']:
            if row['path'] in changed:
                self.assertEqual(row['sha256'], build.sha_bytes(changed[row['path']]))

    def test_enabled_manifest_rejects_hold_in_a_new_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            self.new_sources(root, hold=True)
            with mock.patch.object(build, 'HERE', root), mock.patch.object(build, 'legacy', return_value=self.fake_legacy()):
                with self.assertRaisesRegex(RuntimeError, 'hold-prefix source'):
                    build.source_plan('first-forward-prefix')

    def test_new_source_link_contract_requires_each_external_hook_once(self):
        names = ('SPOT_EQ_BEGIN', 'SPOT_EQ_CAPTURE', 'SPOT_EQ_END', 'SPOT_PF_CONFIGURE',
                 'SPOT_PF_STAGE', 'SPOT_PF_IT1_END')
        raw = ''.join('subroutine '+name+'()\nend subroutine\n' for name in names).encode()
        build.check_new_source('prefix_forward_diagnostic.f90', raw)
        for name in names:
            with self.assertRaisesRegex(RuntimeError, 'unique external candidate hook'):
                build.check_new_source('prefix_forward_diagnostic.f90', raw.replace(
                    ('subroutine '+name+'()\n').encode(), b''))
        with self.assertRaisesRegex(RuntimeError, 'unique external candidate hook'):
            build.check_new_source('prefix_forward_diagnostic.f90', raw+b'subroutine SPOT_PF_STAGE()\n')
        with self.assertRaisesRegex(RuntimeError, 'hold-prefix'):
            build.check_new_source('prefix_forward_diagnostic.f90', raw+b'call spot_pc_inject()\n')

    def test_enabled_manifest_rejects_missing_replacement_or_duplicate_kernel(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            self.new_sources(root)
            for extra in (False, True):
                plan = copy.deepcopy(self.plan)
                if extra:
                    plan[0]['sources'].append(dict(path='src/prefix_forward_kernel.f90',
                        destination='src/prefix_forward_kernel.f90', role='base_src', size_bytes=0, sha256=''))
                else:
                    plan[0]['sources'] = [r for r in plan[0]['sources'] if r['path'] != 'src/equation_diagnostic.f90']
                with mock.patch.object(build, 'HERE', root), mock.patch.object(build, 'legacy', return_value=self.fake_legacy(plan)):
                    with self.assertRaises(RuntimeError):
                        build.source_plan('first-forward-prefix')

    def test_step_guards_actual_supported_branch_and_is_one_shot(self):
        for expected in ('.not.used', 'it==1.and.jt==1.and.igdeb==1',
                         "cxdoor=='SPOT'.and.insb==1.and..not.lscal",
                         'itypec==3.and.itpij==1.and.ileak==3.and.b2(4)==0.0',
                         '.not.lrebal.and.nctot>0.and.ncptm>=nctot',
                         'ndim==1.and.nlin==1.and.nfunl==3.and.min(nlf-1,nanis)==2',
                         'all(work==old)', 'used=.true.'):
            self.assertIn(expected, self.step)
        self.assertNotIn('SPOT_PC_', self.step)

    def test_full_topology_validation_precedes_any_prefix_mutation_or_solve(self):
        self.assertIn('do pass=1,2', self.step)
        self.assertIn('if(pass==2) rhs(:,g)=fixed(:,g)', self.step)
        self.assertIn("if(d>g) call require(xs(ipos(m)+j-1)==0.0,'nontriangular prefix donor')", self.step)
        self.assertIn('if(pass==2) then\n        call require(all(ieee_is_finite(rhs(:,g)))', self.step)
        self.assertEqual(self.step.count('call FLUSP64('), 1)
        for expected in ('n==nmat.and.t==1', 'n<=nmat*ngrp.and.t==2',
                         'd>=1.and.d<=ngrp', 'ipos(m)+j-1<=n', 'all(ieee_is_finite(xs))'):
            self.assertIn(expected, self.step)

    def test_step_preserves_old_fixed_and_loop_rhs_and_restores_loop_mask(self):
        # Write ownership is small enough to check exhaustively at source level.
        statements = [line.strip() for line in self.step.splitlines() if not line.lstrip().startswith('!')]
        rhs_writes = [line for line in statements if 'rhs(' in line and '=' in line and 'require(' not in line]
        self.assertEqual(rhs_writes, ['if(pass==2) rhs(:,g)=fixed(:,g)',
            'if(d/=g) rhs(ind,g)=rhs(ind,g)+xs(ipos(m)+j-1)*work(ind,d)'])
        self.assertIn('do g=1,278', self.step)
        self.assertIn('npsys=0; npsys(g)=g', self.step)
        self.assertIn('npsys=0\n  do g=279,ngrp\n    npsys(g)=g\n  enddo', self.step)
        self.assertIn('double precision,intent(in) :: external(nun,ngrp),fixed(nun,ngrp),old(nun,ngrp)', self.step)
        for line in statements:
            self.assertFalse(line.startswith(('old(', 'fixed(', 'external(', 'work(')))

    def test_protocol_keeps_loop_old_and_does_not_claim_residual_identity(self):
        value = build.protocol('first-forward-prefix')
        self.assertIn('old prefix', value['intervention']['loop_rhs'])
        self.assertEqual(value['intervention']['extra_group_solves'], 0)
        self.assertEqual(value['intervention']['extra_prefix_source_assemblies'], 1)
        self.assertFalse(value['loop_jt1_new_equation_residual_identity_required'])
        self.assertEqual(value['future_attempts_authorized'], 0)
        self.assertEqual((value['host_seconds'], value['rss_bytes'], value['threads']), (300, 512*2**20, 1))
        for name in ('transport_executed', 'initialization_executed', 'compilation_executed',
                     'execution_admitted', 'native_equivalence_verified'):
            self.assertFalse(build.QUALIFICATION[name])

    def test_source_builder_has_no_export_compile_or_process_entry_point(self):
        tree = ast.parse(Path(build.__file__).read_text())
        definitions = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
        self.assertFalse(definitions & {'export_source', 'run_build', 'build', 'stage', 'execute'})
        imports = {name.name for node in ast.walk(tree) if isinstance(node, ast.Import) for name in node.names}
        self.assertFalse(imports & {'subprocess', 'os', 'signal', 'shutil'})
        self.assertNotIn('write_bytes', Path(build.__file__).read_text())


if __name__ == '__main__':
    unittest.main()
