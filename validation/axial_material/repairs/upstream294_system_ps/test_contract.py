"""Real OS stat/read-only FD regression tests; no process or native execution."""
import ast
import copy
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT/'validation/axial_material'))
import a1b2a3_axial_upstream294_permission_fd as original
import contract as repair
import candidate_sources

C = ROOT/'validation/artifacts/a1b2a3-axial-upstream294-permission-plan-20261023'


def pin(path):
    path=Path(path)
    return dict(path=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                size_bytes=path.stat().st_size,identity=original.identity(path.lstat()))


class RealOSToolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.actual_pin=json.loads((C/'PLAN.json').read_text())['support_pins']['rss_ps']
        assert os.getuid()!=0, 'regression must run as the real non-root project user'
        assert os.lstat('/bin/ps').st_uid==0

    def setUp(self):
        self.stack=[]
        for obj,name in [(subprocess,'Popen'),(os,'system'),(os,'execve'),(os,'execv'),(os,'posix_spawn')]:
            patch=mock.patch.object(obj,name,side_effect=AssertionError('NO_PROCESS_OR_NATIVE'))
            patch.start();self.stack.append(patch)

    def tearDown(self):
        for patch in reversed(self.stack):patch.stop()

    def test_original_real_verifier_reproduces_owned_refusal(self):
        with self.assertRaisesRegex(original.FDRefusal,'OWNED_REGULAR_FILE_REQUIRED'):
            original.verify(self.actual_pin)

    def test_same_frozen_ps_pin_passes_full_readonly_hash_and_both_gates(self):
        repair.verify_support('rss_ps',self.actual_pin)
        repair.check_support('rss_ps',self.actual_pin)
        fd=os.open('/bin/ps',os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
        try:
            self.assertEqual(fcntl.fcntl(fd,fcntl.F_GETFL)&os.O_ACCMODE,os.O_RDONLY)
            repair.check_ps_current(self.actual_pin,fd)
        finally:os.close(fd)

    def test_wrong_role_does_not_allow_root_owned_data(self):
        for role in ('runtime','source','scientific_input','RSS_PS','rss_ps_extra'):
            with self.subTest(role=role):
                with self.assertRaisesRegex(original.FDRefusal,'OWNED_REGULAR_FILE_REQUIRED'):
                    repair.verify_support(role,self.actual_pin)
                with self.assertRaisesRegex(original.FDRefusal,'OWNED_REGULAR_FILE_REQUIRED'):
                    repair.check_support(role,self.actual_pin)

    def test_other_system_path_and_user_copy_refused(self):
        with tempfile.TemporaryDirectory(dir='/private/tmp') as tmp:
            path=Path(tmp)/'ps';path.write_bytes(Path('/bin/ps').read_bytes());path.chmod(0o755)
            for value in (pin(path),pin('/bin/ls')):
                with self.assertRaisesRegex(original.FDRefusal,'EXACT_SYSTEM_PS_PATH_REQUIRED'):
                    repair.verify_support('rss_ps',value)

    def test_bad_hash_current7_size_and_types_refused(self):
        for field,value in [('sha256','0'*64),('size_bytes',self.actual_pin['size_bytes']+1),
                            ('size_bytes',True),('identity',[True]*7)]:
            changed=copy.deepcopy(self.actual_pin);changed[field]=value
            with self.subTest(field=field,value=value),self.assertRaises(original.FDRefusal):
                repair.verify_support('rss_ps',changed)
        changed=copy.deepcopy(self.actual_pin);changed['identity'][1]+=1
        with self.assertRaisesRegex(original.FDRefusal,'CURRENT7_MISMATCH'):repair.check_support('rss_ps',changed)

    def test_real_nonroot_stat_rejected_even_for_executable(self):
        with tempfile.TemporaryDirectory(dir='/private/tmp') as tmp:
            path=Path(tmp)/'executable';path.write_bytes(b'input');path.chmod(0o755)
            self.assertEqual(path.stat().st_uid,os.getuid())
            with self.assertRaisesRegex(original.FDRefusal,'ROOT_OWNED_SYSTEM_PS_REQUIRED'):
                repair.require_system_ps_stat(path.stat())
            path.chmod(0o777)
            with self.assertRaises(original.FDRefusal):repair.require_system_ps_stat(path.stat())

    def test_root_writable_or_nonexecutable_stat_policy_refused(self):
        # Cannot chmod a protected system executable; retain actual OS stat except
        # isolated mode mutation to exercise this additional predicate branch.
        actual=os.stat('/bin/ps')
        for mode in (actual.st_mode|0o020,actual.st_mode|0o002,actual.st_mode&~0o111):
            value=types.SimpleNamespace(st_mode=mode,st_uid=actual.st_uid,st_nlink=actual.st_nlink)
            with self.assertRaisesRegex(original.FDRefusal,'NOT_GROUP_OTHER_WRITABLE'):
                repair.require_system_ps_stat(value)

    def test_symlink_to_actual_ps_refused(self):
        with tempfile.TemporaryDirectory(dir='/private/tmp') as tmp:
            path=Path(tmp)/'ps';path.symlink_to('/bin/ps')
            value=copy.deepcopy(self.actual_pin);value['path']=str(path)
            with self.assertRaises(original.FDRefusal):repair.verify_support('rss_ps',value)

    def test_ordinary_user_file_still_uses_unchanged_owned_checks(self):
        with tempfile.TemporaryDirectory(dir='/private/tmp') as tmp:
            path=Path(tmp)/'data';path.write_bytes(b'exact input');value=pin(path)
            repair.verify_support('input',value);repair.check_support('input',value)
            path.write_bytes(b'wrong input')
            with self.assertRaises(original.FDRefusal):repair.verify_support('input',value)

    def test_fd_for_another_real_file_rejected(self):
        with tempfile.TemporaryDirectory(dir='/private/tmp') as tmp:
            path=Path(tmp)/'data';path.write_bytes(b'input')
            fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
            try:
                with self.assertRaises(original.FDRefusal):repair.check_ps_current(self.actual_pin,fd)
            finally:os.close(fd)

    def test_real_plan_all_source_and_support_both_gates(self):
        plan=json.loads((C/'PLAN.json').read_text())
        for value in plan['source_pins'].values():
            original.verify(value);original.check_current(value)
        for role,value in plan['support_pins'].items():
            repair.verify_support(role,value);repair.check_support(role,value)

    def test_candidate_inlines_identical_helper_and_uses_both_role_gates(self):
        candidate=ast.parse(candidate_sources.sources()['fd'])
        helper=ast.parse(Path(repair.__file__).read_text().replace('owned.','pins.'))
        nodes={x.name:x for x in candidate.body if isinstance(x,ast.FunctionDef)}
        for node in helper.body:
            if isinstance(node,ast.FunctionDef):
                self.assertEqual(ast.dump(node,include_attributes=False),
                                 ast.dump(nodes[node.name],include_attributes=False))
        stage=ast.unparse(nodes['validate_stage']);launch=ast.unparse(nodes['launch'])
        self.assertIn('verify_support(role, pin)',stage)
        self.assertIn('check_support(role, pin)',launch)
        self.assertNotIn("*plan['support_pins'].values()",stage)
        self.assertNotIn("*plan['support_pins'].values()",launch)

    def test_strict_hunk_parser_rejects_context_counts_positions_and_operations(self):
        base='first\nsecond\nthird\n'
        good=['@@ -1,3 +1,3 @@\n',' first\n','-second\n','+new\n',' third\n']
        self.assertEqual(candidate_sources.apply_section(base,good),'first\nnew\nthird\n')
        bad_rows=[
            ['@@ -1,3 +1,3 @@\n',' wrong\n','-second\n','+new\n',' third\n'],
            ['@@ -1,2 +1,3 @@\n',*good[1:]],
            ['@@ -1,3 +2,3 @@\n',*good[1:]],
            ['@@ -1,3 +1,3 @@\n','!first\n',*good[2:]],
            [*good,'@@ -1,1 +4,1 @@\n',' first\n'],
        ]
        for rows in bad_rows:
            with self.subTest(rows=rows),self.assertRaises(candidate_sources.CandidateRefusal):
                candidate_sources.apply_section(base,rows)

    def test_source_digest_must_match_and_generator_does_not_write_bases(self):
        paths=[ROOT/'validation/axial_material'/row[0] for row in candidate_sources.BASES.values()]
        before=[pin(path) for path in paths]
        candidate_sources.sources()
        self.assertEqual(before,[pin(path) for path in paths])
        with self.assertRaisesRegex(candidate_sources.CandidateRefusal,'SHA mismatch'):
            candidate_sources.read_exact(paths[0],'0'*64)


if __name__=='__main__':unittest.main()
