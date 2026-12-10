#!/usr/bin/env python3
"""Pure Python build-entry regressions: no compiler or solver is launched."""
from contextlib import ExitStack, redirect_stderr, redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import build

# The fixture follows the real manifest, so adding an overlay does not leave it behind.
OVERLAYS = sum(row['role'] == 'dragon_overlay'
               for row in json.loads(build.MANIFEST.read_text())['sources'])


class BuildEntryTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(subprocess, 'Popen',
            side_effect=AssertionError('unit tests must not start children')))
        self.stack.enter_context(patch.object(os, 'system',
            side_effect=AssertionError('unit tests must not start native code')))
        self.temp = Path(self.stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.root = self.temp / 'checkout'
        self.root.mkdir()
        self.source = self.root / 'source.f90'
        self.source.write_bytes(b'source fixture\n')
        self.manifest = self.root / 'manifest.json'
        self.data = dict(schema=build.SCHEMA, sources=[dict(path='source.f90',
            destination=f'overlay/source{i}.f90', role='dragon_overlay',
            object=f'source{i}.o',
            size_bytes=self.source.stat().st_size,
            sha256=hashlib.sha256(self.source.read_bytes()).hexdigest()) for i in range(OVERLAYS)])
        self.data['dragon_link_order'] = [f'overlay/source{i}.o' for i in range(OVERLAYS)] + [
            'src/libDragon.a', 'Trivac/src/libTrivac.a', 'Utilib/src/libUtilib.a', 'Ganlib/src/libGanlib.a']
        self.seal()

    def seal(self):
        self.manifest.write_text(json.dumps(self.data))

    def test_source_manifest_and_same_size_corruption(self):
        build.check_sources(self.root, self.manifest)
        self.source.write_bytes(b'Source fixture\n')
        with self.assertRaisesRegex(build.Refusal, 'content changed'):
            build.check_sources(self.root, self.manifest)

    def test_missing_source_and_symlink_rejected(self):
        self.source.unlink()
        with self.assertRaisesRegex(build.Refusal, 'missing regular source'):
            build.check_sources(self.root, self.manifest)
        actual = self.temp / 'actual.f90'
        actual.write_bytes(b'source fixture\n')
        self.source.symlink_to(actual)
        with self.assertRaisesRegex(build.Refusal, 'symlink'):
            build.check_sources(self.root, self.manifest)

    def test_binary_input_and_duplicate_destination_rejected(self):
        binary = self.root / 'old.o'
        binary.write_bytes(self.source.read_bytes())
        self.data['sources'][0]['path'] = 'old.o'
        self.seal()
        with self.assertRaisesRegex(build.Refusal, 'binary build input'):
            build.check_sources(self.root, self.manifest)

        self.data['sources'][0]['path'] = 'source.f90'
        self.data['sources'][1]['destination'] = self.data['sources'][0]['destination']
        self.seal()
        with self.assertRaisesRegex(build.Refusal, 'duplicate staged source'):
            build.check_sources(self.root, self.manifest)

    def test_link_cannot_consume_an_external_old_archive(self):
        self.data['dragon_link_order'][-1] = '/old/libGanlib.a'
        self.seal()
        with self.assertRaisesRegex(build.Refusal, 'unsafe relative source'):
            build.check_sources(self.root, self.manifest)

    def test_output_is_exclusive_external_and_no_symlinks(self):
        fresh = self.temp / 'fresh'
        self.assertEqual(build.fresh_output(str(fresh), self.root), fresh)
        self.assertFalse(fresh.exists())
        for candidate in (self.root, self.root/'runtime', self.temp):
            with self.subTest(path=candidate), self.assertRaises(build.Refusal):
                build.fresh_output(str(candidate), self.root)
        fresh.mkdir()
        (fresh/'Dragon').write_bytes(b'active runtime')
        with self.assertRaisesRegex(build.Refusal, 'must not exist'):
            build.fresh_output(str(fresh), self.root)
        self.assertEqual((fresh/'Dragon').read_bytes(), b'active runtime')
        link = self.temp/'alias'
        link.symlink_to(fresh, target_is_directory=True)
        with self.assertRaisesRegex(build.Refusal, 'symlink'):
            build.fresh_output(str(link/'child'), self.root)

    def test_default_check_never_builds_or_smokes(self):
        with patch.object(build, 'check_sources', return_value={'summary': {}}) as check, \
             patch.object(build, 'build') as compile_action, patch.object(build, 'smoke') as smoke, \
             redirect_stdout(io.StringIO()):
            self.assertEqual(build.main([]), 0)
            check.assert_called_once()
            compile_action.assert_not_called()
            smoke.assert_not_called()

    def test_cli_rejects_run_abbreviations_and_missing_output(self):
        for args in (['run'], ['build'], ['build','--out','/private/tmp/x'],
                     ['build','--output','/private/tmp/x','--jobs','5'], ['smoke','--run']):
            with self.subTest(args=args), redirect_stderr(io.StringIO()), \
                 self.assertRaises(SystemExit) as caught:
                build.main(args)
            self.assertEqual(caught.exception.code, 2)

    def test_build_does_not_implicitly_smoke(self):
        with patch.object(build, 'build', return_value=7) as compile_action, \
             patch.object(build, 'smoke') as smoke:
            self.assertEqual(build.main(['build','--output','/private/tmp/fresh']), 7)
            compile_action.assert_called_once()
            smoke.assert_not_called()

    def test_tool_lookup_preserves_cpp_symlink_invocation_name(self):
        driver = self.temp / 'clang-23'
        driver.write_bytes(b'synthetic executable; never launched\n')
        driver.chmod(0o700)
        cpp = self.temp / 'cpp'
        cpp.symlink_to(driver)
        with patch.object(build.shutil, 'which', return_value=str(cpp)):
            selected = build.executable('cpp')
        self.assertEqual(selected, cpp)
        self.assertNotEqual(selected, driver)
        self.assertEqual(selected.resolve(), driver)
        self.assertEqual(build.pin(selected)['sha256'], build.pin(driver)['sha256'])

    def test_cli_cpp_default_is_independent_of_activated_path(self):
        with patch.object(build, 'build', return_value=0) as compile_action:
            self.assertEqual(build.main(['build','--output','/private/tmp/fresh']), 0)
            self.assertEqual(compile_action.call_args.args[0].cpp, '/usr/bin/cpp')
            self.assertEqual(build.main(['build','--output','/private/tmp/fresh',
                                        '--cpp','/custom/bin/cpp']), 0)
            self.assertEqual(compile_action.call_args.args[0].cpp, '/custom/bin/cpp')

    def test_failed_command_is_not_reported_as_success(self):
        (self.temp/'logs').mkdir()
        child = SimpleNamespace(returncode=23, pid=12345, communicate=Mock(return_value=(None,None)))
        commands = build.Commands(self.temp, {})
        with patch.object(subprocess, 'Popen', return_value=child), \
             self.assertRaisesRegex(build.Refusal, 'exit 23'):
            commands.run('fake-failure', ['compiler-fixture'])
        self.assertEqual(commands.rows[0]['returncode'], 23)

    def test_timeout_kills_only_created_process_group_and_fails(self):
        (self.temp/'logs').mkdir()
        child = SimpleNamespace(returncode=-9, pid=12345, communicate=Mock(
            side_effect=[subprocess.TimeoutExpired(['fixture'], 1), (None,None)]))
        commands = build.Commands(self.temp, {})
        with patch.object(subprocess, 'Popen', return_value=child), \
             patch.object(os, 'killpg') as kill, self.assertRaisesRegex(build.Refusal, 'timeout'):
            commands.run('fake-timeout', ['compiler-fixture'], timeout=1)
        kill.assert_called_once_with(12345, build.signal.SIGKILL)
        self.assertTrue(commands.rows[0]['timed_out'])

    def test_build_environment_removes_hidden_compile_injection(self):
        with patch.dict(os.environ, dict(MAKEFLAGS='-f unwanted', MAKEFILES='/old/Makefile', CPATH='/old/headers',
                LIBRARY_PATH='/old/archive', DYLD_LIBRARY_PATH='/old/runtime')):
            env = build.clean_environment(self.temp)
        for key in ('MAKEFLAGS', 'MAKEFILES', 'CPATH', 'LIBRARY_PATH', 'DYLD_LIBRARY_PATH'):
            self.assertNotIn(key, env)
        self.assertTrue(all(env[key]=='1' for key in build.THREADS))

    def test_interrupt_reaps_the_owned_build_process_group(self):
        (self.temp/'logs').mkdir()
        child = SimpleNamespace(returncode=-9, pid=12345, communicate=Mock(
            side_effect=[KeyboardInterrupt(), (None,None)]))
        with patch.object(subprocess, 'Popen', return_value=child), \
             patch.object(os, 'killpg') as kill, self.assertRaises(KeyboardInterrupt):
            build.Commands(self.temp, {}).run('fake-interrupt', ['compiler-fixture'])
        kill.assert_called_once_with(12345, build.signal.SIGKILL)
        self.assertEqual(child.communicate.call_count, 2)


if __name__ == '__main__':
    unittest.main()
