#!/usr/bin/env python3
"""Candidate-copy regressions; no native execution or scientific input."""
from pathlib import Path
import tempfile
import unittest

import stage_runtime as stage


class StageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.source = self.root / 'source'
        self.source.write_bytes(b'synthetic runtime bytes\n')
        self.pin = stage.pf.stable_pin(self.source)

    def test_exact_copy_and_distinct_identity(self):
        copied = stage.copy_verified(self.source, self.root/'output', self.pin)
        self.assertEqual(copied['sha256'], self.pin['sha256'])
        self.assertNotEqual(copied['identity'][:2], self.pin['identity'][:2])
        self.assertEqual(stage.pf.stable_pin(self.source), self.pin)

    def test_existing_destination_is_not_overwritten(self):
        dest = self.root/'output'
        dest.write_bytes(b'keep existing')
        with self.assertRaises(FileExistsError):
            stage.copy_verified(self.source, dest, self.pin)
        self.assertEqual(dest.read_bytes(), b'keep existing')

    def test_corruption_rejected_before_copy(self):
        self.source.write_bytes(b'Synthetic runtime bytes\n')
        with self.assertRaises(stage.pf.Refusal):
            stage.copy_verified(self.source, self.root/'output', self.pin)
        self.assertFalse((self.root/'output').exists())

    def test_symlink_destination_is_refused(self):
        dest = self.root/'output'
        dest.symlink_to(self.source)
        with self.assertRaises(stage.pf.Refusal):
            stage.copy_verified(self.source, dest, self.pin)

    def test_stage_refuses_existing_destination_before_reading_build(self):
        with self.assertRaises(stage.pf.Refusal):
            stage.stage(self.root, self.root)


if __name__ == '__main__':
    unittest.main()
