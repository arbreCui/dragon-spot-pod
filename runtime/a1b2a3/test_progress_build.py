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

import progress_build as p


class ProgressBuildTests(unittest.TestCase):
    def setUp(self):
        self.stack=ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(subprocess,'Popen',side_effect=AssertionError('no native')))
        self.stack.enter_context(patch.object(os,'system',side_effect=AssertionError('no native')))

    def test_every_original_byte_and_order_is_preserved(self):
        manifest,changed,proof=p.source_plan()
        self.assertEqual(set(proof),{'src/FLU.f','src/FLUDRV.f','src/FLU2DR64.f','src/SPOF64.f'})
        self.assertEqual(sum(r['inserted_calls'] for r in proof.values()),26)
        for name in proof:
            recovered=b''.join(line for line in changed[name].splitlines(keepends=True)
                if not line.startswith(b'      CALL SPOT_PROGRESS('))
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
