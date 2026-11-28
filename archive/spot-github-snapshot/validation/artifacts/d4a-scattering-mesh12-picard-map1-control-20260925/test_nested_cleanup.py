"""Two bounded fake-process checks; never launches Dragon or transport."""
from pathlib import Path
import hashlib
import os
import shlex
import signal
import subprocess
import sys
import tempfile
import time
import unittest


CONTROL = Path(__file__).resolve().parent
HELPER = (CONTROL.parent / 'd4a-scattering-mesh12-picard-runtime-20260925'
          / 'run_bounded_dragon.py')
HELPER_SHA = 'bc4ff7a5dc82ed023b726f2304b6a298954f54d7891414925b7d6d68dd80cf09'


SUPERVISOR = '''\
import importlib.util
from pathlib import Path
import os
import sys
spec = importlib.util.spec_from_file_location('frozen_bounded', sys.argv[1])
bounded = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bounded)
bounded.TERM_GRACE_SECONDS = 0.1
root = Path(sys.argv[2])
role = sys.argv[3]
(root / (role + '.pid')).write_text(str(os.getpid()))
original_watchdog = bounded.start_liveness_watchdog
def record_watchdog(*args):
    process = original_watchdog(*args)
    (root / (role + '.watchdog.pid')).write_text(str(process.pid))
    return process
bounded.start_liveness_watchdog = record_watchdog
if role == 'outer':
    bounded.run(Path('/bin/sh'), root / 'outer.deck', root / 'outer.log',
                float(sys.argv[4]))
else:
    bounded.run(root / 'fake-child', root / 'inner.deck', root / 'inner.log', 5.0)
'''


def exists_group(pgid):
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        # Match the helper: denied observation cannot prove disappearance.
        return True
    return True


class NestedCleanupTest(unittest.TestCase):
    def test_outer_timeout_cleans_nested_child_group(self):
        self.exercise(kill_outer=False)

    def test_outer_sigkill_watchdog_cleans_nested_child_group(self):
        self.exercise(kill_outer=True)

    def exercise(self, kill_outer):
        self.assertEqual(hashlib.sha256(HELPER.read_bytes()).hexdigest(), HELPER_SHA)
        with tempfile.TemporaryDirectory(prefix='spot-nested-fake-') as raw:
            root = Path(raw)
            (root / 'supervisor.py').write_text(SUPERVISOR)
            inner = [sys.executable, str(root / 'supervisor.py'), str(HELPER),
                     str(root), 'inner']
            (root / 'outer.deck').write_text('exec ' + shlex.join(inner) + '\n')
            (root / 'inner.deck').write_text('fake input only\n')
            fake = root / 'fake-child'
            # Both members ignore TERM, so a passing result exercises KILL too.
            fake.write_text(
                '#!/bin/sh\n'
                'trap "" HUP INT TERM\n'
                'printf "%s\\n" "$$" > dragon.pgid\n'
                'sh -c \'trap "" HUP INT TERM; while :; do sleep 1; done\' &\n'
                'printf "%s\\n" "$!" > descendant.pid\n'
                'wait "$!"\n')
            fake.chmod(0o700)
            command = [sys.executable, str(root / 'supervisor.py'), str(HELPER),
                       str(root), 'outer', '5.0' if kill_outer else '1.0']
            with (root / 'supervisor.log').open('wb') as output:
                outer = subprocess.Popen(command, stdout=output,
                                         stderr=subprocess.STDOUT,
                                         start_new_session=True)
                owned_groups = set()
                try:
                    deadline = time.monotonic() + 2.0
                    required = ['dragon.pgid', 'descendant.pid', 'inner.pid',
                                'inner.watchdog.pid', 'outer.watchdog.pid']
                    while not all((root / name).is_file() for name in required):
                        self.assertIsNone(outer.poll(), 'outer stopped before fake child')
                        self.assertLess(time.monotonic(), deadline, 'fake startup timed out')
                        time.sleep(0.01)
                    dragon = int((root / 'dragon.pgid').read_text())
                    descendant = int((root / 'descendant.pid').read_text())
                    inner_pid = int((root / 'inner.pid').read_text())
                    owned_groups.update((dragon, inner_pid))
                    for name in ('inner.watchdog.pid', 'outer.watchdog.pid'):
                        owned_groups.add(int((root / name).read_text()))
                    self.assertEqual(os.getpgid(dragon), dragon)
                    self.assertEqual(os.getpgid(descendant), dragon)
                    self.assertEqual(os.getpgid(inner_pid), inner_pid)
                    if kill_outer:
                        outer.kill()
                    self.assertNotEqual(outer.wait(timeout=3.0), 0)
                    deadline = time.monotonic() + 3.0
                    while any(exists_group(pgid) for pgid in owned_groups):
                        self.assertLess(time.monotonic(), deadline,
                                        'nested fake process group survived cleanup')
                        time.sleep(0.01)
                    if not kill_outer:
                        self.assertIn('timeout after 1 seconds',
                                      (root / 'supervisor.log').read_text())
                finally:
                    # These identities come only from this fresh temporary run.
                    if outer.poll() is None:
                        outer.kill()
                    outer.wait(timeout=2.0)
                    for name in ('dragon.pgid', 'inner.pid',
                                 'inner.watchdog.pid', 'outer.watchdog.pid'):
                        if (root / name).is_file():
                            owned_groups.add(int((root / name).read_text()))
                    for pgid in owned_groups:
                        try:
                            os.killpg(pgid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
        self.assertEqual(hashlib.sha256(HELPER.read_bytes()).hexdigest(), HELPER_SHA)


if __name__ == '__main__':
    unittest.main()
