"""Independent forensic readback. No old collector, compilation or transport.

Run only after review with the fixed Python -B -s -S. The only write is an
exclusive, bounded report in C5; the caller saves the real tool terminal.
"""
import time
STARTED = time.monotonic()
import datetime
import gzip
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import tarfile
import threading

ROOT = Path('${SPOT_ROOT}')
ART = ROOT/'validation/artifacts'
PARENT = ART/'a1b2a3-terminal-churn-control-20261102-03'
C = PARENT/'REBUILD_02/REBUILD_03/REBUILD_04/REBUILD_05'
OUT = C/'HISTORICAL_205_DRIFT_001.json.gz'
BASELINE = ART/'a1b2a3-gate-plan-20261101/BUILD_RESOURCE_BASELINE.json.gz'
BASELINE_SHA = 'b775676a9a99d16f16fdefa952923a0b618770ee4cf6b9069fb655ec7650c74e'
CLEAN = C/'CLEAN_392_BASE.json.gz'
CLEAN_SHA = 'bf1fa774b1d4d0ec81aee583bdc11718fcf31484fba0d0313b419a598d1dda67'
PURE = C/'SOURCE/PURE_002.json.gz'
PURE_SHA = '1c9504ea2d6f017f8c580e846374e0c9ab50a8c22b29cd197f6f1ad5ef5d1724'
PURE_TOOL = C/'SOURCE/PURE_002_TOOL_RETURN.json.gz'
PURE_TOOL_SHA = 'cbbfc20d7c92a372c3a2ee535fd8bda83c4620422dd460ca52199500fe005e89'
FAILED_TOOL = C/'SOURCE/BRIDGE_FAILED_001_TOOL_RETURN.json.gz'
FAILED_TOOL_SHA = 'aede56384eabf4303f5354ec323411e3c1fc719df3db985577e452764347f97a'
EXPORT_BASE = PARENT/'CLEAN_338_BASE.json.gz'
EXPORT_BASE_SHA = 'fcdd9f12377e898e6fa777a961a420ea14948662e450fd28b01ee5adc6217d96'
PLAN = ART/'a1b2a3-gate-execution-20261101-01/EXECUTION_PLAN.json.gz'
PLAN_SHA = '676fce2b22ab5409f1fbb2fee36de7d57f3c39ab19eb669b42ab8811861fb825'
MIB = 2**20
CAPS = dict(fresh_bytes=77*2**27, source_bytes=688*MIB)
EXPECTED_LOSS = {
 '/private/tmp/a1b2a3-active-build-20261031-01': (3244,79097977),
 '/private/tmp/a1b2a3-active-export-20261031-01': (1480,15205025),
 '/private/tmp/a1b2a3-prefix-forward-build-20261031-01': (3224,78564501),
 '/private/tmp/a1b2a3-prefix-forward-build-20261031-02': (3244,79149932),
 '/private/tmp/a1b2a3-prefix-forward-export-20261031-01': (1480,15195346),
 '/private/tmp/a1b2a3-prefix-forward-export-20261031-02': (1480,15195346),
}
SEEN = {}


def need(value, message):
    if not value: raise RuntimeError(message)


def raw(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()


def digest(value): return hashlib.sha256(raw(value)).hexdigest()


def identity(s):
    return [s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]


def peak():
    return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)*(1 if sys.platform=='darwin' else 1024)


def check(final=False):
    need(time.monotonic()-STARTED < (300 if final else 290),'original Host/work deadline')
    need(peak()<512*MIB and threading.active_count()==1,'512MiB single-thread process limit')


def budget(final=False):
    check(final)
    return dict(elapsed_seconds=time.monotonic()-STARTED,peak_rss_bytes=peak(),wall_cap_seconds=300,
                work_cap_seconds=290,rss_cap_bytes=512*MIB,threads=1,worker_cap_seconds=None,
                worker_elapsed_seconds=time.monotonic()-STARTED,finalization_only=False)


def deny_process(event,args):
    if event.startswith(('subprocess.','os.spawn','os.posix_spawn','os.fork','os.exec')) or event=='os.system':
        raise RuntimeError('childless forensic reader refuses '+event)


def alarm(*_): raise TimeoutError('300-second forensic readback deadline')


def file_pin(path, expected=None):
    check();path=Path(path)
    need(path.is_absolute() and '..' not in path.parts,'absolute canonical file')
    need(not any(p.is_symlink() for p in (path,*path.parents)),'file alias refused: '+str(path))
    s=path.lstat();need(stat.S_ISREG(s.st_mode) and s.st_nlink==1,'ordinary single-link file: '+str(path))
    h=hashlib.sha256()
    with path.open('rb') as stream:
        while True:
            chunk=stream.read(MIB)
            if not chunk:break
            h.update(chunk);check()
    need(identity(path.lstat())==identity(s),'file changed during read: '+str(path))
    p=dict(path=str(path),sha256=h.hexdigest(),size_bytes=s.st_size,identity=identity(s))
    if expected is not None:
        need(expected['path']==str(path) and expected['sha256']==p['sha256'] and
             type(expected['size_bytes']) is int and expected['size_bytes']==p['size_bytes'], 'bytes differ: '+str(path))
        if 'identity' in expected:need(expected['identity']==p['identity'],'identity differs: '+str(path))
    SEEN[str(path)]=p
    return p


def read_json(path, expected_sha=None):
    p=file_pin(path)
    if expected_sha is not None:need(p['sha256']==expected_sha,'fixed evidence digest: '+str(path))
    need(p['size_bytes']<32*MIB,'bounded JSON input')
    data=Path(path).read_bytes()
    if str(path).endswith('.gz'):data=gzip.decompress(data)
    need(len(data)<64*MIB,'bounded decoded JSON input')
    value=json.loads(data)
    need(identity(Path(path).lstat())==p['identity'],'JSON read raced a write')
    return value,p


def terminal(tool, expected_pin=None, success=True):
    calls=tool['calls'];need(type(calls) is list and calls,'actual tool calls')
    last=calls[-1];rc=last.get('exit_code')
    need(type(rc) is int and 'session_id' not in last and (rc==0 if success else rc!=0),'closed actual tool exit')
    if not success:return dict(exit_code=rc,output_sha256=hashlib.sha256(last.get('output','').encode()).hexdigest())
    end=json.loads(last['output'].strip());need(type(end) is dict,'single actual terminal JSON')
    if expected_pin is not None:need(end.get('report_pin')==expected_pin,'actual terminal/report pin')
    return end


def paths_in(root):
    """No silent scandir failures and no following directory symlinks."""
    result=[]
    def error(e):raise e
    for folder,dirs,files in os.walk(root,followlinks=False,onerror=error):
        check();folder=Path(folder)
        for name in dirs+files:result.append(folder/name)
        for name in tuple(dirs):
            if (folder/name).is_symlink():dirs.remove(name)
    return [Path(root),*sorted(result)]


def metadata_snapshot(names):
    charged=[Path(n) for n in names];result={};directory_times={}
    for name in names:
        root=Path(name);check()
        if not os.path.lexists(root):result[name]=dict(state='ABSENT');continue
        need(root.resolve()==root and root.is_dir() and not root.is_symlink(),'canonical old root')
        h=hashlib.sha256();count=total=0;links={};dirs=[]
        for path in paths_in(root):
            info=path.lstat();relative=str(path.relative_to(root));alias=None
            if stat.S_ISLNK(info.st_mode):
                need(info.st_nlink==1,'old alias is single-link')
                text=os.readlink(path);target=path.resolve(strict=True);ts=target.lstat()
                need(any(target.is_relative_to(p) for p in charged) and stat.S_ISREG(ts.st_mode) and ts.st_nlink==1,'original charged alias target')
                alias=dict(link_identity=identity(info),readlink=text,target_path=str(target),target_identity=identity(ts))
                need(os.readlink(path)==text and path.resolve(strict=True)==target and identity(target.lstat())==identity(ts),'alias raced')
                links[relative]=alias
            elif stat.S_ISREG(info.st_mode):
                need(info.st_nlink==1,'old hardlink refused');count+=1;total+=info.st_size
            else:
                need(stat.S_ISDIR(info.st_mode),'old special file refused')
                if name in EXPECTED_LOSS:dirs.append(dict(relative=relative,identity=identity(info)))
            h.update(raw([relative,*identity(info),alias]));h.update(b'\n')
            need(identity(path.lstat())==identity(info),'old entry changed during metadata scan')
        result[name]=dict(state='PRESENT',files=count,bytes=total,symlinks=links,metadata_sha256=h.hexdigest())
        if dirs:directory_times[name]=dirs
    return result,directory_times


def compact(row):
    return {k:v for k,v in row.items() if k!='symlinks'}|({'symlink_count':len(row['symlinks']),'symlinks_sha256':digest(row['symlinks'])} if 'symlinks' in row else {})


def pin_set(rows):
    result={}
    for name,p in rows.items():
        need(name==p['path'],'complete pin map key');result[name]=file_pin(name,p)
    return result


def archive_review(retention_path):
    value,rp=read_json(retention_path);ap=file_pin(value['archive_pin']['path'],value['archive_pin'])
    names=[];sizes=[];types=[]
    with tarfile.open(ap['path'],mode='r|xz') as archive:
        for m in archive:
            check();need(not m.issym() and not m.islnk() and (m.isfile() or m.isdir()),'ordinary archive member')
            need(not Path(m.name).is_absolute() and '..' not in Path(m.name).parts,'safe archived member name')
            names.append(m.name);sizes.append(m.size);types.append('file' if m.isfile() else 'directory')
            need(sum(sizes)<256*MIB and len(names)<10000,'bounded retained archive listing')
    need(len(names)==len(set(names)),'archive names unique')
    listing=[dict(name=n,size_bytes=s,type=t) for n,s,t in zip(names,sizes,types)]
    def tmpname(n):return n.startswith(('/private/tmp/','private/tmp/','tmp/')) or '/private/tmp/' in n
    rows=value.get('all_backup_source_pins',value.get('files',[]))
    if isinstance(rows,dict):rows=list(rows.values())
    if not isinstance(rows,list):rows=[]
    saved=[x['path'] for x in rows if isinstance(x,dict) and 'path' in x]
    need(not any(tmpname(n) for n in names+saved),'archive unexpectedly claims old temporary payload')
    need(identity(Path(ap['path']).lstat())==ap['identity'],'archive changed while listed')
    return dict(retention_pin=rp,archive_pin=ap,member_count=len(names),members=listing,
                listed_original_paths_sha256=digest(saved),temporary_original_paths=[],temporary_archive_members=[],
                archive_bytes_verified=True,full_temporary_tree_backup_proven=False),value


def runtime_review(path, expected):
    manifest,mp=read_json(path);file_pin(path,expected);root=Path(path).parent
    rows=manifest['inventory'];need(len(rows)==132,'exact permanent runtime inventory')
    verified={}
    for name,p in rows.items():
        need(not Path(name).is_absolute() and '..' not in Path(name).parts and p['path']==str(root/name),'runtime member role')
        actual=file_pin(p['path'],p);verified[name]=dict(sha256=actual['sha256'],size_bytes=actual['size_bytes'])
    return dict(manifest_pin=mp,verified_inventory=verified,files=132,bytes=sum(p['size_bytes'] for p in verified.values()),
                every_declared_file_verified=True,temporary_build_tree_read=False)


def publish(value):
    check();data=gzip.compress(raw(value),mtime=0);need(len(data)<=128*1024,'forensic report128KiB cap')
    need(OUT.parent==C and C.is_dir() and not os.path.lexists(OUT),'exclusive C5 report only')
    total=0
    for p in paths_in(PARENT):
        s=p.lstat();need(not stat.S_ISLNK(s.st_mode),'ordinary control tree')
        if stat.S_ISREG(s.st_mode):total+=s.st_size
    need(total+len(data)<25*MIB-256*1024,'local control25MiB final256KiB reserve; not global admission')
    fd=os.open(OUT,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
    p=file_pin(OUT);need(Path(OUT).read_bytes()==data,'published original bytes readback');return p


def main():
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site,'fixed Python -B -s -S')
    sys.addaudithook(deny_process);signal.signal(signal.SIGALRM,alarm)
    signal.setitimer(signal.ITIMER_REAL,max(.001,STARTED+300-time.monotonic()))
    baseline,bp=read_json(BASELINE,BASELINE_SHA);clean,cp=read_json(CLEAN,CLEAN_SHA)
    expected=baseline['snapshot']['old205'];need(len(expected)==205 and digest(expected)==baseline['clean_report']['historical_root_snapshot_sha256'],'original205 sealed digest')
    before,times=metadata_snapshot(expected);changed={k for k in expected if expected[k]!=before[k]}
    need(changed==set(EXPECTED_LOSS),'drift differs from reviewed six-root scope; stop for review')
    for name,(count,size) in EXPECTED_LOSS.items():
        need(expected[name]['files']==count and expected[name]['bytes']==size and before[name]['files']==before[name]['bytes']==0,'exact six-root loss')
    need(sum(v[0] for v in EXPECTED_LOSS.values())==14152 and sum(v[1] for v in EXPECTED_LOSS.values())==282408127,'independent loss arithmetic')
    pure,pp=read_json(PURE,PURE_SHA);puretool,ptp=read_json(PURE_TOOL,PURE_TOOL_SHA);pe=terminal(puretool,pp)
    need(pure['count']==1097 and pure['declared']==pure['executed'] and len(set(pure['declared']))==1097 and
         all(pure[k]==0 for k in ('errors','failures','skipped')) and pure['source_pins_unchanged'] is True,
         'complete prior1097 pure result remains a distinct fact')
    need(len(clean['source_pins'])==392 and len(pure['source_pins'])==402 and
         all(pure['source_pins'][k]==v for k,v in clean['source_pins'].items()),'frozen392 subset of pure402')
    oldsource=pin_set(clean['source_pins']);newsource=pin_set(pure['source_pins'])
    need(digest(oldsource)==clean['source_closure_sha256'] and digest(newsource)==pure['source_closure_sha256'],'source closure unchanged')
    failed,fp=read_json(FAILED_TOOL,FAILED_TOOL_SHA);failure=terminal(failed,success=False)
    need('original205 boundary changed' in failed['calls'][-1].get('output',''),'actual failed old boundary refusal')
    archive_paths=[ART/'a1b2a3-active-build-backup-20261031-01/RETENTION.json.gz',
                   ART/'a1b2a3-prefix-forward-build-20261031/RETENTION.json.gz',
                   ART/'a1b2a3-prefix-forward-build-20261031/FINAL_CLOSURE_RETENTION.json.gz',
                   ART/'a1b2a3-prefix-forward-build-20261031-02/RETENTION.json.gz']
    archives=[];records=[]
    for path in archive_paths:
        reviewed,record=archive_review(path);archives.append(reviewed);records.append(record)
    active=records[0]['candidate_manifest_pin'];prefixname=str(ART/'a1b2a3-prefix-forward-runtime-20261031-02/candidate_manifest.json')
    matches=[x for x in records[3]['files'] if x.get('path')==prefixname];need(len(matches)==1,'archived permanent prefix manifest')
    runtimes=[runtime_review(active['path'],active),runtime_review(prefixname,matches[0])]
    exportbase,ebp=read_json(EXPORT_BASE,EXPORT_BASE_SHA);export=exportbase['retained_snapshots']['export'];eroot=Path(export['root'])
    need(str(eroot)=='/private/tmp/a1b2a3-terminal-libproc-export-20261102-02' and len(export['files'])==1480,'current Nov2 readonly export')
    epins={}
    for name,p in export['files'].items():need(p['path']==str(eroot/name),'export member');epins[p['path']]=file_pin(p['path'],p)
    actual_files={str(p) for p in paths_in(eroot) if p.is_file()}
    need(actual_files==set(epins),'all1480 export files, with no extra or missing payload')
    manifest,emp=read_json(clean['readonly_export_pin']['path']);file_pin(emp['path'],clean['readonly_export_pin'])
    unique={};destinations=set()
    for row in manifest['sources']:
        name=row['path'];dest=row['destination']
        need(not Path(name).is_absolute() and '..' not in Path(name).parts and not Path(dest).is_absolute() and '..' not in Path(dest).parts and dest not in destinations,'manifest source/destination roles')
        destinations.add(dest);actual=epins[str(eroot/name)]
        need(actual['size_bytes']==row['size_bytes'] and actual['sha256']==row['sha256'],'all source manifest row bytes')
        unique[name]=dict(size_bytes=actual['size_bytes'],sha256=actual['sha256'])
    plan,planpin=read_json(PLAN,PLAN_SHA);inputs={}
    for key in ('input_pins','staged_input_pins'):
        need(len(plan[key])==10,'exact ten saved required input objects')
        inputs[key]={name:file_pin(p['path'],p) for name,p in plan[key].items()}
    inputs['deck_pin']=file_pin(plan['deck_pin']['path'],plan['deck_pin'])
    need('initial_system.xsm' in inputs['input_pins'] and inputs['input_pins']['initial_system.xsm']['sha256']==inputs['staged_input_pins']['initial_system.xsm']['sha256'],'saved initialization original and staged bytes match')
    after,_=metadata_snapshot(expected);need(before==after,'old205 stable throughout forensic readback')
    for p in tuple(SEEN.values()):
        check();need(identity(Path(p['path']).lstat())==p['identity'],'observed file changed before terminal: '+p['path'])
    comparison={name:dict(expected=compact(expected[name]),current=compact(before[name]),equal=name not in changed) for name in sorted(expected)}
    # The raw directory timestamps are evidence. The cleaning actor remains unknown.
    event_times=[x['identity'][i] for rows in times.values() for x in rows for i in (5,6) if x['identity'][i]>cp['identity'][5]]
    dates=lambda ns:datetime.datetime.fromtimestamp(ns/1e9,datetime.timezone.utc).isoformat()
    value=dict(schema='SPOT_HISTORICAL_205_DRIFT_READBACK_V1',status='PASS_FORENSIC_READBACK_GLOBAL_ADMISSION_FAILED',
        baseline_pin=bp,clean392_pin=cp,baseline_snapshot_sha256=digest(expected),observed_snapshot_sha256=digest(before),
        root_comparison=comparison,changed_roots=sorted(changed),changed_root_count=6,unchanged_root_count=199,
        removed_file_count=14152,removed_payload_bytes=282408127,remaining_directories=times,
        observed_directory_time_range=dict(min_ns=min(event_times),max_ns=max(event_times),min_utc=dates(min(event_times)),max_utc=dates(max(event_times))),
        attribution=dict(actor='unknown',reason='no process attribution log established',new_W4_outside_old205=True),
        sources=dict(original392_pin=cp,original392_names=sorted(oldsource),original392_sha256=digest(oldsource),
            pure402_pin=pp,pure402_tool_pin=ptp,source_pins=newsource,source_count=402,source_closure_sha256=digest(newsource),all_source_pins_verified=True),
        pure_result=dict(count=1097,status=pure['status'],actual_terminal_status=pe.get('status'),passed=True,does_not_admit_build=True),
        permanent_runtimes=runtimes,retained_archives=archives,
        current_export=dict(baseline_pin=ebp,root=str(eroot),source_manifest_pin=emp,files=1480,all_original_full_pins_verified=True,
            full_pin_map_sha256=digest(epins),manifest_rows=len(manifest['sources']),unique_source_files=len(unique),unique_source_bytes_sha256=digest(unique)),
        required_saved_inputs=dict(plan_pin=planpin,verified_pins=inputs,original_inputs=10,staged_inputs=10,deck_files=1,
            initialization_reexecuted=False,scientific_result_scope='Only listed saved input/init bytes and two permanent runtimes were verified; no claim that every scientific result was audited.'),
        failed_bridge_tool_pin=fp,failed_bridge_terminal=failure,
        recovery=dict(restored_files=0,original_metadata_admission_restored=False,byte_restore_cannot_restore_original_inode_ctime=True,
            full_temporary_backups_proven=False,required_next_step='Explicit persistent evidence/retention migration design; never rewrite historical snapshots or silently waive the failed gate.'),
        admission=dict(global_admission='FAIL_OLD205_BOUNDARY',full_resource_collection_rerun=False,nominal_old_budget_is_new_PASS=False,
            approved_caps=CAPS,old_six_root_charge_bytes_retained=282408127,all_historical_charges_and_reserves_retained=True,refund_bytes=0,
            new_build_admitted=False,new_host_admitted=False,new_plan_admitted=False),
        compiler_started=False,native_started=False,transport_started=False,initialization_started=False,
        budget=budget(),forensic_reader_pin=file_pin(Path(__file__).absolute()),verified_candidate_source_set_is_not_reader_closure=True)
    reportpin=publish(value);check(final=True)
    print(json.dumps(dict(status=value['status'],report_pin=reportpin,changed_roots=6,unchanged_roots=199,
        source_count=402,original_sources=392,global_admission='FAIL_OLD205_BOUNDARY',
        compiler_started=False,transport_started=False,budget=budget(final=True)),sort_keys=True),flush=True)
    check(final=True);signal.setitimer(signal.ITIMER_REAL,0)


if __name__=='__main__':main()
