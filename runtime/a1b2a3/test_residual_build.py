#!/usr/bin/env python3
"""No native processes: logging-only derivation and candidate guard regressions."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import residual_build as p


class ResidualBuildTests(unittest.TestCase):
    def setUp(self):
        self.stack=ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(subprocess,'Popen',side_effect=AssertionError('no native')))
        self.stack.enter_context(patch.object(os,'system',side_effect=AssertionError('no native')))

    def test_every_original_byte_and_order_is_preserved(self):
        manifest,changed,proof=p.source_plan()
        self.assertEqual(set(proof),{'src/FLU.f','src/FLUDRV.f','src/FLU2DR64.f','src/SPOF64.f'})
        self.assertEqual(sum(r['inserted_calls'] for r in proof.values()),37)
        for name in proof:
            recovered=p.erase_insertions(changed[name])
            self.assertEqual(recovered,(p.ROOT/name).read_bytes())
        original=json.loads(p.BASE_MANIFEST.read_text())
        self.assertEqual(manifest['dragon_link_order'],original['dragon_link_order'])
        self.assertEqual([r for r in manifest['sources'] if r['role']=='dragon_overlay'],
            [r for r in original['sources'] if r['role']=='dragon_overlay'])

    def test_anchor_drift_and_unapproved_file_are_refused(self):
        data=(p.ROOT/'src/FLU.f').read_bytes()
        with self.assertRaisesRegex(RuntimeError,'nonunique insertion anchor'):
            p.derive_source('src/FLU.f',data.replace(b'IF(NENTRY.LE.1)',b'IF(NENTRY.LT.2)'))
        with self.assertRaisesRegex(RuntimeError,'unapproved diagnostic source'):
            p.derive_source('src/OTHER.f',data)

    def test_source_plan_has_only_four_changes_and_one_logger(self):
        manifest,changed,_=p.source_plan()
        original=json.loads(p.BASE_MANIFEST.read_text())
        old={r['destination']:r for r in original['sources']}
        differences=[r for r in manifest['sources'] if r!=old.get(r['destination'])]
        self.assertEqual(len(differences),5)
        self.assertEqual({r['path'] for r in differences},set(changed))

    def test_real_checks_are_after_values_and_actual_decision_branches(self):
        _,changed,_=p.source_plan(); s=changed['src/FLU2DR64.f'].decode()
        self.assertIn("      ITERF_LAST=ITERF\n"+p.inner('INNER_CHECK'),s)
        self.assertIn("         IINR_STATE=1\n"+p.inner('INNER_PASS'),s)
        self.assertIn("      IINR_STATE=3\n"+p.inner('INNER_CAP','ITERF_LAST'),s)
        self.assertIn(p.outer('OUTER_PASS')+p.call('OUTER_END','IT')+'         GO TO 410\n',s)
        self.assertIn('  400 CONTINUE\n'+p.outer('OUTER_CAP','IEXTF'),s)
        self.assertIn("      EINN=0.0\n      ICHAR=ICHAR+1\n",s)

    def test_all_iterations_observed_with_hard_log_cap(self):
        logger=p.LOGGER.read_text()
        self.assertEqual(p.MAX_EVENTS,8192)
        self.assertTrue(p.PROTOCOL['every_outer_and_inner'])
        self.assertIn('if(sequence >= MAX_EVENTS) return',logger)
        self.assertIn("out_event='TRACE_LIMIT'",logger)
        self.assertIn('flush(6)',logger)
        self.assertIn('call system_clock(clock_count,clock_rate)',logger)
        self.assertLess(740*7+32,8192)
        self.assertNotIn('mod(',logger.lower())
        self.assertIn('double precision, intent(in) :: einn,eext,eunk',logger)
        self.assertIn('real, intent(in) :: epsinr,epsout,epsunk',logger)

    def test_candidate_rejects_wrong_status_before_any_process(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d).resolve()
            (path/'candidate_manifest.json').write_text(json.dumps({'schema':p.SCHEMA,'status':'PASS'}))
            with self.assertRaisesRegex(RuntimeError,'wrong diagnostic candidate'):
                p.validate_candidate(path)

    def test_candidate_rejects_physical_claim(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d).resolve()
            (path/'candidate_manifest.json').write_text(json.dumps({'schema':p.SCHEMA,
                'status':p.STATUS,'qualification':dict(p.QUALIFICATION,physics_qualified=True)}))
            with self.assertRaisesRegex(RuntimeError,'qualification changed'):
                p.validate_candidate(path)

    def test_stage_rejects_existing_output(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(RuntimeError,'fresh absolute path'):
                p.stage(Path('/unused'),Path(d).resolve())

    def test_pin_rejects_symlink_and_hardlink(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve(); a=root/'a'; a.write_bytes(b'x')
            b=root/'b'; b.symlink_to(a)
            with self.assertRaisesRegex(RuntimeError,'symlink'): p.pin(b)
            b.unlink(); os.link(a,b)
            with self.assertRaisesRegex(RuntimeError,'single regular'): p.pin(a)


if __name__=='__main__': unittest.main()
