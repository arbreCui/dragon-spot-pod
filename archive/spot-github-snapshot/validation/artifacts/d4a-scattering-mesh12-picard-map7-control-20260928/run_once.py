"""Seventh 12-cell Picard map; one 32400/600/120-second attempt approved on 2026-09-28."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import time

CONTROL = Path(__file__).resolve().parent
ART = CONTROL.parent
ROOT = ART.parent.parent
WORK = ART / 'd4a-scattering-mesh12-picard-map7-20260928'
RUNTIME = ART / 'd4a-scattering-mesh12-picard-runtime-20260925'
PARENT = ART / 'd4a-scattering-mesh12-picard-map6-20260927'
RUNNER = ROOT / 'validation/iterative/run_d4a_rank2_picard_map.sh'
TOTAL_LIMIT = 32400 + 600 + 120
POST_LIMIT = 120
APPROVAL = '--approved-32400-600-120'
PINS = {
    PARENT / 'result.sha256': '77c3f6b33cc3d5ccfd72afcef9dc5eca4f3d58dbbe5a16d2ac7a71f2bae40d5b',
    RUNTIME / 'runtime.sha256': 'af7069315a59ae6de9c0bd3edd6f497bf4dcaef1140917b4239c32bcff8da12b',
    RUNNER: '24f72d4e1d7ce45430f4efabbb168f372f695c7fa7db0133c70b4701b4c4b16b',
    CONTROL / 'launch.sh': 'a4fcb962f279c508d8fa7e7842bc820f7e764562351e08f10ec09f7a03c14dfb',
}


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def remaining(deadline):
    seconds = deadline - time.monotonic()
    if seconds <= 0:
        raise TimeoutError('shared deadline exhausted; no retry')
    return seconds


def verify(directory, manifest, deadline):
    subprocess.run(['shasum', '-a', '256', '-c', manifest], cwd=directory,
                   check=True, stdout=subprocess.DEVNULL,
                   timeout=min(30, remaining(deadline)))
    remaining(deadline)


def verify_pins(deadline):
    for path, expected in PINS.items():
        if path.is_symlink() or sha(path) != expected:
            raise RuntimeError(f'input identity changed: {path}')
        remaining(deadline)


def save(status):
    temporary = CONTROL / 'run_status.json.tmp'
    temporary.write_text(json.dumps(status, indent=2) + '\n')
    temporary.replace(CONTROL / 'run_status.json')


def bounded_run(*args):
    sys.path.insert(0, str(RUNTIME))
    from run_bounded_dragon import run
    return run(*args)


def main():
    # The flag is an accident guard, not a substitute for human authorization.
    if sys.argv[1:] != [APPROVAL]:
        raise SystemExit('separate 32400/600/120-second approval required; no map started')
    if WORK.exists() or WORK.is_symlink() or (CONTROL / 'run_status.json').exists():
        raise SystemExit('fresh attempt only; no overwrite or retry')
    started = datetime.now(timezone.utc)
    clock = time.monotonic()
    deadline = clock + TOTAL_LIMIT
    status = {
        'classification': 'CHECKING_ONE_MESH12_PICARD_MAP',
        'started_utc': started.isoformat(),
        'overall_deadline_utc': (started + timedelta(seconds=TOTAL_LIMIT)).isoformat(),
        'supervisor_pid': os.getpid(),
        'radial_limit_seconds': 32400, 'axial_limit_seconds': 600,
        'post_limit_seconds': POST_LIMIT, 'overall_limit_seconds': TOTAL_LIMIT,
        'automatic_retries': 0, 'next_map_authorized': False,
        'work_directory': str(WORK),
        'input_pins': {str(path): value for path, value in PINS.items()},
    }
    save(status)
    awake = None
    previous_guard = os.environ.get('SPOT_MESH12_ONE_SHOT')
    try:
        verify_pins(deadline)
        verify(PARENT, 'result.sha256', deadline)
        verify(RUNTIME, 'runtime.sha256', deadline)
        run_limit = remaining(deadline) - POST_LIMIT
        if run_limit <= 0:
            raise TimeoutError('no map time left after reserved checks')
        awake = subprocess.Popen(['/usr/bin/caffeinate', '-i', '-w', str(os.getpid())])
        os.environ['SPOT_MESH12_ONE_SHOT'] = '32400-600-120'
        status['classification'] = 'RUNNING_ONE_MESH12_PICARD_MAP'
        save(status)
        # Reuse the unchanged group/liveness cap around the one-map shell.
        # Inner radial/axial caps remain separate. Cleanup alone may take seconds.
        bounded_run(Path('/bin/sh'), CONTROL / 'launch.sh',
                    CONTROL / 'controller.log', min(run_limit, remaining(deadline) - POST_LIMIT))
        post_deadline = min(deadline, time.monotonic() + POST_LIMIT)
        for directory, manifest in ((WORK, 'result.sha256'),
                                    (PARENT, 'result.sha256'),
                                    (RUNTIME, 'runtime.sha256')):
            verify(directory, manifest, post_deadline)
        verify_pins(post_deadline)
        for name, marker in (
            ('prepare.log', 'SPOT-R64 B2J CLOSED/6 -> PROJECTED/7'),
            ('close.log', 'SPOT-R64 CLOSED/7 COMPLETE NO-TRANSPORT'),
            ('independent_check.log', 'ONE-MAP-XSM COMPLETE'),
            ('gate.log', 'SPOT-GATE COMPLETE'),
        ):
            if (WORK / name).read_text().splitlines().count(marker) != 1:
                raise RuntimeError(f'missing or ambiguous receipt: {name}')
        gates = [line for line in (WORK / 'gate.log').read_text().splitlines()
                 if line.startswith('CLASSIFICATION=')]
        if len(gates) != 1 or gates[0] not in ('CLASSIFICATION=VALID_MET',
                                               'CLASSIFICATION=VALID_NOT_MET'):
            raise RuntimeError('missing or ambiguous convergence classification')
        status['result_manifest_sha256'] = sha(WORK / 'result.sha256')
        remaining(post_deadline)
        status['classification'] = gates[0].split('=', 1)[1] + '_PENDING_INDEPENDENT_REVIEW'
        status['input_identities_unchanged'] = True
    except BaseException as exc:
        status['classification'] = 'FAILED_NO_AUTOMATIC_RETRY'
        status['failure'] = str(exc)
        raise
    finally:
        if previous_guard is None:
            os.environ.pop('SPOT_MESH12_ONE_SHOT', None)
        else:
            os.environ['SPOT_MESH12_ONE_SHOT'] = previous_guard
        status['elapsed_seconds'] = time.monotonic() - clock
        status['finished_utc'] = datetime.now(timezone.utc).isoformat()
        save(status)
        if awake is not None:
            if awake.poll() is None:
                awake.terminate()
            awake.wait(timeout=5)
        print(json.dumps(status), flush=True)


if __name__ == '__main__':
    main()
