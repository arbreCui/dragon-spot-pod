"""Prepared second repaired map; launch only after its separate budget approval."""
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
WORK = ART / 'd4a-scattering-picard-map2-20260924'
RUNTIME = ART / 'd4a-scattering-picard-runtime-20260924'
PARENT = ART / 'd4a-scattering-picard-map1-20260924'
RUNNER = ROOT / 'validation/iterative/run_d4a_rank2_picard_map.sh'
TOTAL_LIMIT = 32400 + 180  # conservative outer cap includes orchestration
PINS = {
    PARENT / 'result.sha256': 'd45a0ff43100b0f9ec9ce5be693650bcf771e30eb9577d56cb7fa309d943f7ed',
    RUNTIME / 'runtime.sha256': '8888d5772c39472fe4d4895120737370fd471200c4ace9e7bf41ed8c7e74db1b',
    RUNNER: 'a00e58ef8ae9d1ee6c13418234d8aaad68df22c194f5631e17327b4f9e25b439',
}


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify(directory, manifest):
    subprocess.run(['shasum', '-a', '256', '-c', manifest], cwd=directory,
                   check=True, stdout=subprocess.DEVNULL, timeout=30)


def save(status):
    temporary = CONTROL / 'run_status.json.tmp'
    temporary.write_text(json.dumps(status, indent=2) + '\n')
    temporary.replace(CONTROL / 'run_status.json')


def main():
    if WORK.exists() or WORK.is_symlink() or (CONTROL / 'run_status.json').exists():
        raise SystemExit('fresh attempt only; no overwrite or retry')
    for path, expected in PINS.items():
        if sha(path) != expected:
            raise SystemExit(f'input identity changed: {path}')
    verify(PARENT, 'result.sha256')
    verify(RUNTIME, 'runtime.sha256')
    sys.path.insert(0, str(RUNTIME))
    from run_bounded_dragon import run
    started = datetime.now(timezone.utc)
    status = {
        'classification': 'RUNNING_ONE_REPAIRED_PICARD_MAP',
        'started_utc': started.isoformat(),
        'overall_deadline_utc': (started + timedelta(seconds=TOTAL_LIMIT)).isoformat(),
        'supervisor_pid': os.getpid(),
        'radial_limit_seconds': 32400, 'axial_limit_seconds': 180,
        'overall_limit_seconds': TOTAL_LIMIT,
        'automatic_retries': 0, 'next_map_authorized': False,
        'work_directory': str(WORK),
        'input_pins': {str(path): value for path, value in PINS.items()},
    }
    save(status)
    clock = time.monotonic()
    awake = None
    try:
        awake = subprocess.Popen(['/usr/bin/caffeinate', '-i', '-w', str(os.getpid())])
        # Reuse the tested subprocess-group cap/liveness cleanup for the shell
        # owner; its existing radial/axial calls retain their separate caps.
        run(Path('/bin/sh'), CONTROL / 'launch.sh', CONTROL / 'controller.log', TOTAL_LIMIT)
        verify(WORK, 'result.sha256')
        verify(PARENT, 'result.sha256')
        verify(RUNTIME, 'runtime.sha256')
        for path, expected in PINS.items():
            if sha(path) != expected:
                raise RuntimeError(f'input identity changed: {path}')
        gates = [line for line in (WORK / 'gate.log').read_text().splitlines()
                 if line.startswith('CLASSIFICATION=')]
        if len(gates) != 1 or gates[0] not in ('CLASSIFICATION=VALID_MET',
                                               'CLASSIFICATION=VALID_NOT_MET'):
            raise RuntimeError('missing or ambiguous convergence classification')
        status['classification'] = gates[0].split('=', 1)[1] + '_PENDING_INDEPENDENT_REVIEW'
        status['result_manifest_sha256'] = sha(WORK / 'result.sha256')
        status['input_identities_unchanged'] = True
    except BaseException as exc:
        status['classification'] = 'FAILED_NO_AUTOMATIC_RETRY'
        status['failure'] = str(exc)
        raise
    finally:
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
