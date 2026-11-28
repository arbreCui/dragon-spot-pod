"""One authorized 600 s import + original-setting material state; no retry."""
import datetime as dt
import json
import os
from pathlib import Path
import runpy
import shutil
import signal
import subprocess as sp
import sys
import time
import traceback

HERE=Path(__file__).resolve().parent
PREP=HERE.with_name('d4a-fe56-actual-temperature-material-prepared-20260930')
PREVIOUS=HERE.with_name('d4a-fe56-ganlib-tone650-run-20260929')
api=runpy.run_path(str(PREVIOUS/'run_once.py'),run_name='read_only')
sha,verify,dump,require,bounded,decode,equal=(api[k] for k in ('sha','verify','dump','require','bounded','decode','equal_records'))

def worker(deadline):
    manifest=PREP/'prepared.sha256'
    require(sha(manifest)=='04d7ecdddc47f48ca2cc3d47e03de6988f0f8b5c1ec15b5b18aa2923a76656da','preparation changed')
    pins={str(manifest):sha(manifest)}
    for line in manifest.read_text().splitlines():
        digest,name=line.split(maxsplit=1);pins[str(PREP/name)]=digest
    info=json.loads((PREP/'preflight.json').read_text());pins.update(info['protected'])
    require(sha(PREVIOUS/'result.sha256')=='26770010b089c335a791499e4353b7443c6c3c8b9ac5e5b70a53403e2e330b5f','old material manifest changed')
    for line in (PREVIOUS/'result.sha256').read_text().splitlines():
        digest,name=line.split(maxsplit=1)
        if name=='material/macro.ascii':pins[str(PREVIOUS/name)]=digest
    oldmeta=api['OLD']/'meta1.ascii'
    require(sha(api['OLD']/'result.sha256')=='eb3dd8a0a26a1f278d8f1ec4117d2adb7253b72343f618081aefd710857bd0cc','old identity manifest changed')
    for line in (api['OLD']/'result.sha256').read_text().splitlines():
        digest,name=line.split(maxsplit=1)
        if name=='meta1.ascii':pins[str(oldmeta)]=digest
    for path in (Path(__file__),HERE/'review_material.py'):
        pins[str(path)]=sha(path)
    for name in ('bounded','nr','adapter','sr'):
        path=Path(api[name].__file__);pins[str(path)]=sha(path)
    verify(pins);dump(HERE/'inputs.json',pins)
    assets={key:Path(value['path']) for key,value in info['assets'].items()}
    staged={}
    def copy(source,target):
        shutil.copyfile(source,target);staged[str(target)]=sha(source)
    def stage(label,deck):
        verify(staged)
        remaining=deadline-time.monotonic()-120
        require(remaining>0,'no native budget remains; 120 s postchecks reserved')
        print('START',label,dt.datetime.now(dt.timezone.utc).isoformat(),flush=True)
        start=time.monotonic()
        bounded.run(assets['Dragon'],deck,deck.parent/(label+'.log'),remaining)
        require('normal end of execution for dragon' in (deck.parent/(label+'.log')).read_text().lower(),'abnormal termination '+label)
        dump(HERE/(label+'_receipt.json'),dict(returncode=0,elapsed_s=time.monotonic()-start))
        print('END',label,flush=True)
    imp=HERE/'import';imp.mkdir()
    copy(assets['candidate_ascii'],imp/'EXPORT');copy(PREP/'import.x2m',imp/'input.x2m')
    stage('import',imp/'input.x2m')
    binary=imp/'DLIB_370_bin'
    with binary.open('rb') as f:require(f.read(4)==b'$XSM','not a Ganlib binary')
    binary_hash=sha(binary)
    exp=HERE/'roundtrip';exp.mkdir()
    copy(binary,exp/'DLIB_370_bin');copy(PREP/'export.x2m',exp/'input.x2m')
    stage('roundtrip',exp/'input.x2m')
    original=decode(assets['candidate_ascii'],True);returned=decode(exp/'roundtrip.ascii')
    equal(original,returned)
    require(sha(binary)==binary_hash and sha(exp/'DLIB_370_bin')==binary_hash,'reopened library changed')
    dump(HERE/'roundtrip_review.json',dict(status='PASS',exact_records=len(original),independent_readers=2,
                                          exact_numerical_bits=True,binary_sha256=binary_hash))
    del original,returned
    mat=HERE/'material';mat.mkdir()
    for name in ('material.x2m','Fe56Tone650.c2m'):copy(PREP/name,mat/name)
    for name in ('rnr_cc.c2m','rnr_interpol.c2m','geometry.dat'):copy(assets[name],mat/name)
    copy(binary,mat/'DLIB_FE56')
    (mat/'DLIB8R1_370').symlink_to(assets['full_library']);staged[str(mat/'DLIB8R1_370')]=sha(assets['full_library'])
    dump(HERE/'staged_inputs.json',staged)
    stage('material',mat/'material.x2m')
    with (HERE/'material_review.log').open('xb') as log:
        check=sp.run([sys.executable,'-B',str(HERE/'review_material.py')],stdout=log,stderr=sp.STDOUT,
                     timeout=max(.001,deadline-time.monotonic()))
    verify(pins);verify(staged)
    require(check.returncode==0,'material check failed; preserve original logs')
    require(time.monotonic()<deadline,'checks exceeded total budget')
    dump(HERE/'completed.json',dict(status='COMPLETE_PENDING_INDEPENDENT_REVIEW',inputs_unchanged=True,
                                   retries=0,transport_solves=0,production_replaced=False))

def controller():
    start=time.monotonic();now=dt.datetime.now(dt.timezone.utc)
    with (HERE/'attempt.lock').open('x') as f:f.write(now.isoformat()+'\n')
    state=dict(status='RUNNING',authorization='User explicitly approved one 600-second Fe56 actual-temperature material validation, including import and checks; no retry, Picard or CE.',
        started_utc=now.isoformat(),deadline_utc=(now+dt.timedelta(seconds=600)).isoformat(),
        total_budget_seconds=600,postcheck_reserve_seconds=120,retries=0,supervisor_pid=os.getpid())
    dump(HERE/'authorization.json',state)
    child=watchdog=None;write_fd=None
    for sig in (signal.SIGTERM,signal.SIGHUP,signal.SIGINT):signal.signal(sig,signal.default_int_handler)
    try:
        env={k:v for k,v in os.environ.items() if not k.startswith('DYLD_')}
        env.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
        with (HERE/'controller.log').open('xb') as log:
            child=sp.Popen([sys.executable,'-B',str(Path(__file__)),'--worker',str(start+600)],cwd=HERE,
                           stdout=log,stderr=sp.STDOUT,start_new_session=True,env=env)
            state['worker_pid']=child.pid
            r,write_fd=os.pipe();watchdog=bounded.start_liveness_watchdog(r,child.pid,5);os.close(r)
            (HERE/'run_status.json').write_text(json.dumps(state,indent=2)+'\n')
            try:
                rc=child.wait(timeout=max(.001,start+600-time.monotonic()))
                state.update(status='COMPLETE_PENDING_INDEPENDENT_REVIEW' if rc==0 else 'FAILED_NO_RETRY',returncode=rc)
            except sp.TimeoutExpired:
                bounded.terminate_group(child);state.update(status='TIMEOUT_NO_RETRY',returncode=child.returncode)
    except BaseException:
        if child is not None:bounded.terminate_group(child)
        state['status']='SUPERVISOR_FAILURE_NO_RETRY';traceback.print_exc()
    finally:
        if watchdog is not None:bounded.finish_liveness_watchdog(write_fd,watchdog)
        state.update(elapsed_s_including_cleanup=time.monotonic()-start,finished_utc=dt.datetime.now(dt.timezone.utc).isoformat())
        (HERE/'run_status.json').write_text(json.dumps(state,indent=2)+'\n')
        with (HERE/'result.sha256').open('x') as f:
            for path in sorted(HERE.rglob('*')):
                if path.is_file() and not path.is_symlink() and path.name!='result.sha256':
                    f.write(f'{sha(path)}  {path.relative_to(HERE)}\n')
    print(json.dumps(state),flush=True)

if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--worker':worker(float(sys.argv[2]))
    else:
        require(len(sys.argv)==1,'unexpected arguments');controller()
