"""Source derivation/admission checks; never run a compiler or runtime."""
import tempfile
from pathlib import Path
import unittest
import equation_build as build


class EquationBuildTests(unittest.TestCase):
    def test_originals_recovered_exactly_and_compact_only(self):
        manifest, changed, proof=build.source_plan()
        self.assertEqual(len(proof),2)
        self.assertEqual(sum(row['inserted_calls'] for row in proof.values()),3)
        for name in proof:
            self.assertEqual(build.erase_insertions(changed[name]),(build.ROOT/name).read_bytes())
            self.assertNotIn(b'SPOT_UP276_',changed[name])
        self.assertEqual(len(manifest['sources']),1485)

    def test_hook_before_old_copy_and_before_acceleration(self):
        name='src/FLU2DR64.f';text=build.derive_source(name,(build.ROOT/name).read_bytes())[0].decode()
        self.assertLess(text.index('CALL SPOT_EQ_BEGIN'),text.index('FLUX(:NUNKNO,IGDEB:NGRP,7)='))
        self.assertLess(text.index('CALL SPOT_EQ_END'),text.index('IF(LREBAL.AND.'))
        self.assertLess(text.index('CALL SPOT_EQ_END'),text.index('CALL FLU2AC64'))

    def test_complete_angular_capture_before_state_release(self):
        name='runtime/a1b2a3/overlay/SPOT1P64.f90';text=build.derive_source(name,(build.ROOT/name).read_bytes())[0].decode()
        self.assertLess(text.index('call SPOT_EQ_CAPTURE'),text.index('  flux=0.0\n'))
        self.assertIn('source_m,cell,face)',text)

    def test_missing_and_duplicated_hook_refused(self):
        name='src/FLU2DR64.f';raw=(build.ROOT/name).read_bytes()
        anchor=b'      IF(LREBAL.AND.(ITYPEC.NE.5)) THEN\n'
        for bad in (raw.replace(anchor,b''),raw+anchor):
            with self.assertRaisesRegex(RuntimeError,'nonunique hook'):build.derive_source(name,bad)

    def test_reinstrumentation_refused(self):
        name='src/FLU2DR64.f';derived=build.derive_source(name,(build.ROOT/name).read_bytes())[0]
        with self.assertRaisesRegex(RuntimeError,'already instrumented'):build.derive_source(name,derived)

    def test_erase_does_not_accept_mathematical_change(self):
        name='src/FLU2DR64.f';raw=(build.ROOT/name).read_bytes();derived=build.derive_source(name,raw)[0]
        self.assertNotEqual(build.erase_insertions(derived.replace(b'      ZMU=1.0\n',b'      ZMU=2.0\n')),raw)

    def test_execution_qualification_stays_false(self):
        self.assertFalse(build.QUALIFICATION['execution_admitted'])
        self.assertFalse(build.QUALIFICATION['transport_executed'])
        self.assertFalse(build.QUALIFICATION['numerical_equivalence_claimed'])
        self.assertEqual(build.PROTOCOL['checkpoints'],[1,10,20,30])
        self.assertEqual((build.PROTOCOL['rss_cap_bytes'],build.PROTOCOL['host_wall_seconds'],build.PROTOCOL['threads']),
                         (512*2**20,300,1))

    def test_incomplete_candidate_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp).resolve()/'candidate_manifest.json';p.write_text('{"schema":"old","status":"PASS"}')
            with self.assertRaisesRegex(RuntimeError,'wrong candidate'):build.validate_candidate(p.parent)

    def test_compiler_gc_only_changes_fortran_collection(self):
        original=['make','opt=-O2 -ffp-contract=off -fno-fast-math -g',
                  'FFLAGS=-fPIC','FFLAG77=-fPIC -frecord-marker=4','C=cc']
        got=build.bounded_compiler_argv('base-libTrivac.a',original)
        self.assertEqual(original[1]+'0',got[1]);self.assertEqual(original[-1],got[-1])
        self.assertEqual(got[2],original[2]+' '+' '.join(build.COMPILER_GC))
        self.assertEqual(got[3],original[3]+' '+' '.join(build.COMPILER_GC))
        direct=['gfortran','-O2','-ffp-contract=off','-fno-fast-math','-c','one.f90']
        self.assertEqual(build.bounded_compiler_argv('overlay-one',direct),direct+list(build.COMPILER_GC))
        self.assertEqual(build.bounded_compiler_argv('link-Dragon',direct),direct)

    def test_compiler_gc_rejects_missing_or_duplicate_flag_contract(self):
        for argv in (['make','FFLAGS=-g'],['make','FFLAGS=-g','FFLAGS=-O2','FFLAG77=-g'],
                     ['make','FFLAGS=--param=unexpected','FFLAG77=-g']):
            argv.append('opt=-O2 -ffp-contract=off -fno-fast-math -g')
            with self.assertRaises(RuntimeError):build.bounded_compiler_argv('base-library',argv)


if __name__=='__main__':unittest.main()
