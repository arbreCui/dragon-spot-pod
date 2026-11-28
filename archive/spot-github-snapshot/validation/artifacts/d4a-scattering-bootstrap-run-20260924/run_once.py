"""One approved 10800-second radial refresh, then B2I/B2J; no next map."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

OUT = Path(__file__).resolve().parent
PREPARED = OUT.parent/'d4a-scattering-bootstrap-prepared-20260924'
LIMIT = 10800

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def save(status):
    (OUT/'run_status.json').write_text(json.dumps(status, indent=2)+'\n')

def host(name, args):
    with (OUT/(name+'.log')).open('x') as log:
        subprocess.run([str(OUT/name),*args], cwd=OUT, stdout=log,
                       stderr=subprocess.STDOUT, check=True, timeout=30)

def main():
    if (OUT/'run_status.json').exists() or (OUT/'Dragon').exists():
        raise SystemExit('fresh run only; no overwrite or retry')
    subprocess.run(['shasum','-a','256','-c','prepared_inputs.sha256'],
                   cwd=PREPARED, check=True, stdout=subprocess.DEVNULL, timeout=10)
    identities = {}
    for line in (PREPARED/'prepared_inputs.sha256').read_text().splitlines():
        expected,name=line.split()
        if Path(name).name!=name:
            raise SystemExit('nonlocal manifest path')
        source=PREPARED/name
        assert sha(source)==expected
        shutil.copy2(source,OUT/name)
        assert sha(OUT/name)==expected and not os.path.samefile(source,OUT/name)
        identities[name]=expected
    shutil.copyfile(PREPARED/'prepared_inputs.sha256',OUT/'input_manifest.sha256')
    sys.path.insert(0,str(OUT))
    from run_bounded_dragon import run
    os.environ['OMP_NUM_THREADS']='1'
    os.environ['GFORTRAN_UNBUFFERED_ALL']='y'
    started=datetime.now(timezone.utc)
    status={'classification':'RUNNING_RADIAL','wall_limit_seconds':LIMIT,
            'started_utc':started.isoformat(),
            'radial_deadline_utc':(started+timedelta(seconds=LIMIT)).isoformat(),
            'supervisor_pid':os.getpid(),'automatic_retries':0,
            'next_coupled_map_authorized':False}
    save(status)
    awake=subprocess.Popen(['/usr/bin/caffeinate','-i','-w',str(os.getpid())])
    clock=time.monotonic()
    try:
        run(OUT/'Dragon',OUT/'d4a_refresh_r64.x2m',OUT/'radial.log',LIMIT)
        status['radial_elapsed_seconds']=time.monotonic()-clock
        log=(OUT/'radial.log').read_text(errors='replace')
        planes=re.findall(r'^>\|SPOT-REFRESH-R64-RESULT\s+(\d+)\b',log,re.M)
        assert planes==['1','2','3'], 'missing/duplicate/out-of-order plane results'
        assert len(re.findall(r'^>\|D4A-R64-REFRESH-COMPLETE\b',log,re.M))==1
        assert 'normal end of execution for dragon' in log
        assert not re.search(r'CONVERGENCE NOT REACHED|XABORT|ABORT:|FATAL|SIG(SEGV|FPE|BUS|ILL|ABRT)|fortran runtime error',log,re.I)
        assert all(sha(OUT/name)==expected and sha(PREPARED/name)==expected
                   for name,expected in identities.items())
        status['classification']='RADIAL_COMPLETE_SEALING';save(status)
        host('b2i_seal_bootstrap',['d4a_seed_axial.xsm','initial_axial_track.xsm',
             'd4a_refreshed_snapshots.xsm','route_contract.xsm',
             'closed_axial.xsm','closed_snapshots.xsm'])
        assert 'SPOT-R64 B2I BOOTSTRAP COMMITTED CLOSED/0' in (OUT/'b2i_seal_bootstrap.log').read_text()
        host('prepare_r64_next_projected',['closed_axial.xsm','closed_snapshots.xsm',
             'initial_axial_track.xsm','route_contract.xsm','projected_check_only.xsm'])
        assert 'SPOT-R64 B2J CLOSED/0 -> PROJECTED/1' in (OUT/'prepare_r64_next_projected.log').read_text()
        assert all(sha(OUT/name)==expected and sha(PREPARED/name)==expected
                   for name,expected in identities.items())
        status['classification']='CLOSED0_SEALED_PROJECTABLE_NOT_FIXED_POINT'
        status['input_identities_unchanged']=True
    except BaseException as exc:
        status['classification']='FAILED_NO_AUTOMATIC_RETRY'
        status['failure']=str(exc)
        raise
    finally:
        status['elapsed_seconds']=time.monotonic()-clock
        status['finished_utc']=datetime.now(timezone.utc).isoformat()
        save(status)
        if awake.poll() is None:
            awake.terminate()
        awake.wait(timeout=5)
        print(json.dumps(status),flush=True)
    with (OUT/'result.sha256').open('x') as manifest:
        for path in sorted(OUT.iterdir()):
            if path.is_file() and path.name!='result.sha256':
                manifest.write(f'{sha(path)}  {path.name}\n')

if __name__=='__main__':
    main()
