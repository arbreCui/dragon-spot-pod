#!/usr/bin/env python3
"""Build a compact all-group equation diagnostic; no executable is run."""
from __future__ import annotations
import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import stat
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE_BUILDER = HERE / 'build.py'
BASE_MANIFEST = HERE / 'source_manifest.json'
EVIDENCE = ROOT / 'validation/artifacts/a1b2a3-equation-diagnostic-20261027'
EXPORT = Path('/private/tmp/a1b2a3-equation-export-20261027')
OUTPUT = Path('/private/tmp/a1b2a3-equation-build-20261027')
CANDIDATE = ROOT / 'validation/artifacts/a1b2a3-equation-runtime-20261027'
SCHEMA = 'SPOT_A1B2A3_EQUATION_CANDIDATE_V1'
STATUS = 'PASS_EQUATION_DIAGNOSTIC_BUILD_NO_TRANSPORT'
RUNTIME_NAMES = ('Dragon','white_tracking','make_route_contract','white_fixture',
                 'lib/libgfortran.5.dylib','lib/libquadmath.0.dylib','lib/libgcc_s.1.1.dylib')
NEW_SOURCES = ('equation_kernel.f90', 'equation_diagnostic.f90')
COMPILER_GC = ('--param=ggc-min-expand=5', '--param=ggc-min-heapsize=4096')
PROTOCOL = dict(prefix='SPOT_EQUATION_V1', groups=370, split_group=278,
    checkpoints=[1,10,20,30], outer=1, log_cap_bytes=32*2**20,
    diagnostic_last_inner=30, diagnostic_stream_cap_bytes=4*2**20,
    diagnostic_event_cap=4096, diagnostic_persistent_payload_bytes=31_340_104,
    diagnostic_memory_envelope_bytes=40*2**20,
    diagnostic_memory_basis='explicit persistent array payload; scalar state, descriptors and checkpoint scratch use envelope slack; actual transport RSS unmeasured',
    output_cap_bytes=128*2**20, transport_wall_seconds=20, transport_cpu_seconds=20,
    rss_cap_bytes=512*2**20, host_wall_seconds=300, threads=1,
    equations='actual face matrix rows, diamond relation and incident boundary rows',
    solve_rhs='captured native source_m; independent RHS assembly gap is separate',
    source_scale='expanded physical donor/radial/moment absolute terms, not assembled modal matrix backward error',
    frozen='last real capture retained; current equation residual recomputed; not a current solve witness',
    diagnostic_window='outer 1, inner 1 through 30; later hooks do not copy or evaluate',
    trace_limit='disable diagnostic stream, never terminate or alter transport on trace budget exhaustion')
QUALIFICATION = dict(transport_executed=False, execution_admitted=False,
    physics_qualified=False, numerical_equivalence_claimed=False,
    original_sources_modified=False, diagnostic_only=True,
    historical_loggers_preserved=True, new_runtime_uses_compact_stream_only=True)

def need(value, message):
    if not value: raise RuntimeError(message)

def sha_bytes(data): return hashlib.sha256(data).hexdigest()

def pin(path):
    path=Path(path)
    need(not any(p.is_symlink() for p in (path,*path.parents)), 'symlink: '+str(path))
    st=path.stat(); need(stat.S_ISREG(st.st_mode) and st.st_nlink==1,'ordinary single-link file required')
    raw=path.read_bytes(); after=path.stat()
    need((st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)==
         (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),'file changed')
    return dict(path=str(path),size_bytes=len(raw),sha256=sha_bytes(raw))

def load(path, name):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);sys.modules[name]=module;spec.loader.exec_module(module)
    return module

def base(): return load(BASE_BUILDER,'equation_base_builder')
def json_bytes(value): return (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()

def erase_insertions(data):
    lines=[]; dropping=False
    for line in data.splitlines(keepends=True):
        if line.startswith((b'      CALL SPOT_EQ_',b'  call SPOT_EQ_')):dropping=True
        elif dropping and line.startswith((b'     & ',b'    & ')):continue
        else:dropping=False;lines.append(line)
    return b''.join(lines)

def derive_source(name, original):
    text=original.decode('ascii'); inserted=[]
    need('SPOT_EQ_' not in text,'already instrumented')
    def put(anchor, call):
        nonlocal text
        need(text.count(anchor)==1,'nonunique hook: '+anchor.strip())
        if name.endswith('.f'):need(all(len(line)<=72 for line in call.splitlines()),'fixed form width')
        text=text.replace(anchor,call+anchor);inserted.append(call)
    if name=='src/FLU2DR64.f':
        put('      FLUX(:NUNKNO,IGDEB:NGRP,7)=FLUX(:NUNKNO,IGDEB:NGRP,6)\n',
            '      CALL SPOT_EQ_BEGIN(IPMACR,IT,JT,NGRP,NREG,NUNKNO,\n'
            '     & NMAT,NLIN,NFUNL,KEYFLX,MATCOD,IGDEB,INSB,LSCAL,\n'
            '     & ITYPEC,ITPIJ,ILEAK,B2(4),NCPTM,NCTOT,LREBAL,\n'
            '     & FLUX(1,1,6),FLUX(1,1,4))\n')
        put('      IF(LREBAL.AND.(ITYPEC.NE.5)) THEN\n',
            '      CALL SPOT_EQ_END(NUNKNO,NGRP,FLUX(1,1,7))\n')
    elif name=='runtime/a1b2a3/overlay/SPOT1P64.f90':
        put('  flux=0.0\n',
            '  call SPOT_EQ_CAPTURE(igroup,nreg2d,nfloor,ielem,nmat,nsnap, &\n'
            '    & nmode,ischm,npq,nsct,lfixup,translation,mat1d,vol1d,mat, &\n'
            '    & weight,basis,du,opposite,albedo_left,albedo_right, &\n'
            '    & mass_m,total_m,scat_m,radial_m,mn,dn,source_m,cell,face)\n')
    else:raise RuntimeError('unselected source')
    data=text.encode('ascii');need(erase_insertions(data)==original,'mathematical source changed')
    return data,dict(original_sha256=sha_bytes(original),derived_sha256=sha_bytes(data),
                     inserted_calls=len(inserted),erased_insertions_exact_original=True,inserted_blocks=inserted)

def source_plan():
    derived=copy.deepcopy(base().check_sources()); changed={}; proof={}
    for name in ('src/FLU2DR64.f','runtime/a1b2a3/overlay/SPOT1P64.f90'):
        changed[name],proof[name]=derive_source(name,(ROOT/name).read_bytes())
        rows=[r for r in derived['sources'] if r['path']==name];need(len(rows)==1,'selected source not unique')
        row=rows[0]
        if row['role']=='dragon_overlay':
            row['original_source_historical_provenance']={k:row.pop(k) for k in list(row) if k.startswith('historical_') or k=='origin'}
        row.update(size_bytes=len(changed[name]),sha256=sha_bytes(changed[name]))
    for name in NEW_SOURCES:
        data=(HERE/name).read_bytes();key='src/'+name;changed[key]=data
        derived['sources'].append(dict(path=key,destination=key,role='base_src',size_bytes=len(data),sha256=sha_bytes(data)))
    derived['summary'].update(source_rows=len(derived['sources']),unique_source_files=len({r['path'] for r in derived['sources']}),
        source_bytes_counting_rows=sum(r['size_bytes'] for r in derived['sources']),base_source_rows=sum(r['role']=='base_src' for r in derived['sources']),
        overlay_historical_source_content_pins_matched=66,diagnostic_derived_overlay_objects=1)
    derived['diagnostic_derivation']=dict(original_manifest=pin(BASE_MANIFEST),base_builder=pin(BASE_BUILDER),
        changed_sources=proof,new_sources={name:pin(HERE/name) for name in NEW_SOURCES},
        protocol=PROTOCOL,mathematical_statements_changed=False)
    return derived,changed,proof

def export_source(output):
    output=base().fresh_output(str(output));manifest,changed,proof=source_plan();output.mkdir()
    for row in manifest['sources']:
        target=output/row['path'];target.parent.mkdir(parents=True,exist_ok=True)
        data=changed.get(row['path'])
        if data is None:data=(ROOT/row['path']).read_bytes()
        need(sha_bytes(data)==row['sha256'],'source raced')
        if target.exists():need(target.read_bytes()==data,'duplicate source differs')
        else:target.write_bytes(data)
    builder=output/'runtime/a1b2a3/build.py';builder.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(BASE_BUILDER,builder);(builder.parent/'source_manifest.json').write_bytes(json_bytes(manifest))
    base().check_sources(output,builder.parent/'source_manifest.json');return builder

def process_rss():
    """Sample this preparation process and all its descendants, including make."""
    result=subprocess.run(['/bin/ps','-axo','pid=,ppid=,rss='],text=True,capture_output=True,timeout=5,check=True)
    rows=[tuple(map(int,line.split())) for line in result.stdout.splitlines()]
    owned={os.getpid()}
    while True:
        extended=owned|{pid for pid,ppid,rss in rows if ppid in owned}
        if extended==owned:break
        owned=extended
    return sum(rss*1024 for pid,ppid,rss in rows if pid in owned)

def bounded_compiler_argv(label, argv):
    """Change GCC's collection thresholds, never optimization/FP options.

    Shared make opt also reaches Clang: it receives no GCC-specific params.
    Base library debug information is disabled to fit the preparation RSS cap;
    optimization and floating-point options remain byte-for-byte unchanged.
    GCC documents these two collector controls as not affecting code generation.
    """
    result=[str(value) for value in argv]
    if label.startswith('base-'):
        old='opt=-O2 -ffp-contract=off -fno-fast-math -g'
        need(result.count(old)==1,'original base optimization contract')
        result[result.index(old)]='opt=-O2 -ffp-contract=off -fno-fast-math -g0'
        for name in ('FFLAGS=', 'FFLAG77='):
            positions=[i for i,value in enumerate(result) if value.startswith(name)]
            need(len(positions)==1, 'unique Fortran flags required')
            i=positions[0]
            need('--param' not in result[i], 'unexpected prior compiler GC settings')
            result[i]+=' '+' '.join(COMPILER_GC)
    elif label.startswith(('overlay-', 'compile-')):
        need('-c' in result and not any('--param' in value for value in result), 'Fortran compile contract')
        result.extend(COMPILER_GC)
    return result

def run_build(args):
    need(args.jobs==1,'this preparation uses one compilation job')
    started=time.monotonic(); peak=process_rss(); source_pin=pin(Path(__file__))
    builder=export_source(Path(args.export)); module=load(builder,'equation_exported_builder')
    old_commands=module.Commands
    class BoundedCommands(old_commands):
        def run(self,label,argv,cwd=None,timeout=120,data=None,expected=None):
            nonlocal peak
            requested=[str(x) for x in argv]
            argv=bounded_compiler_argv(label,argv)
            need(data is None and expected is None,'compile-only command contract')
            need(time.monotonic()-started<300,'300s preparation deadline')
            log=self.output/'logs'/(label+'.log');then=time.monotonic();timed_out=False
            with log.open('wb') as stream:
                proc=subprocess.Popen([str(x) for x in argv],cwd=cwd or self.output,env=self.env,
                    stdin=subprocess.DEVNULL,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
                try:
                    while True:
                        try:proc.wait(timeout=0.05);break
                        except subprocess.TimeoutExpired:pass
                        peak=max(peak,process_rss())
                        need(peak<512*2**20,f'512MiB preparation process-tree RSS limit; sampled {peak} bytes')
                        need(time.monotonic()-started<300,'300s preparation deadline')
                        need(time.monotonic()-then<timeout,'individual compiler command deadline')
                except BaseException:
                    timed_out=True
                    try:os.killpg(proc.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                    proc.wait();raise
                finally:
                    self.rows.append(dict(label=label,argv=[str(x) for x in argv],cwd=str(cwd or self.output),
                        original_recipe_argv=requested,compiler_gc_parameters=list(COMPILER_GC),
                        sampled_preparation_process_tree_peak_bytes=peak,
                        returncode=proc.returncode,timed_out=timed_out,seconds=time.monotonic()-then,
                        timeout_seconds=min(timeout,300),log=pin(log)))
            peak=max(peak,process_rss())
            need(peak<512*2**20,'512MiB preparation process-tree RSS limit')
            need(proc.returncode==0,'compiler failed: '+label)
            return log.read_text(errors='replace')
    module.Commands=BoundedCommands
    code=module.build(argparse.Namespace(output=args.output,fc=args.fc,cc=args.cc,cpp=args.cpp,jobs=1))
    need(code==0,'full build failed');need(pin(Path(__file__))==source_pin,'builder changed')
    stage(Path(args.output),Path(args.candidate))
    stats=dict(status=STATUS,elapsed_seconds=time.monotonic()-started,sampled_process_tree_peak_bytes=peak,
        wall_cap_seconds=300,rss_cap_bytes=512*2**20,threads=1,transport_executed=False)
    need(stats['elapsed_seconds']<300,'300s preparation deadline')
    EVIDENCE.mkdir(exist_ok=True,parents=True)
    with (EVIDENCE/'BUILD_RESOURCE.json').open('x') as f:json.dump(stats,f,sort_keys=True,indent=2)
    print(json.dumps(stats,sort_keys=True))

def stage(output,destination):
    need(destination.is_absolute() and not destination.exists(),'fresh candidate required')
    need(not any(p.is_symlink() for p in destination.parents),'symlink candidate parent')
    report=json.loads((output/'build_report.json').read_text());derived,changed,proof=source_plan()
    need(report['status']=='PASS_SOURCE_BUILD_NO_TRANSPORT' and report['transport_executed'] is False,'not a compile-only build')
    need(report['source_manifest']['sha256']==sha_bytes(json_bytes(derived)),'wrong build manifest')
    destination.mkdir()
    for name,row in report['runtime_files'].items():
        src=output/'runtime'/name;need(pin(src)==row,'runtime differs');dst=destination/name;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst);dst.chmod(0o755)
    (destination/'build_report.json').write_bytes((output/'build_report.json').read_bytes())
    (destination/'derived_manifest.json').write_bytes(json_bytes(derived))
    for name,data in changed.items():
        p=destination/'derived_sources'/Path(name).name;p.parent.mkdir(exist_ok=True);p.write_bytes(data)
    for command in report['commands']:
        need(command['returncode']==0 and not command['timed_out'],'bad compilation command')
        src=Path(command['log']['path']);need(pin(src)==command['log'],'build log differs')
        dst=destination/'logs'/src.name;dst.parent.mkdir(exist_ok=True);shutil.copyfile(src,dst)
    files={str(p.relative_to(destination)):pin(p) for p in sorted(destination.rglob('*')) if p.is_file()}
    candidate=dict(schema=SCHEMA,status=STATUS,qualification=QUALIFICATION,protocol=PROTOCOL,
        runtime_files={n:files[n] for n in RUNTIME_NAMES},evidence_files={n:r for n,r in files.items() if n not in RUNTIME_NAMES},
        provenance_pins=dict(builder=pin(Path(__file__)),base_builder=pin(BASE_BUILDER),base_manifest=pin(BASE_MANIFEST),
                             **{n:pin(HERE/n) for n in NEW_SOURCES}),source_derivation=proof,
        artifact_paths_in_original_build_report_are_historical=True,validation_requires_temporary_build_tree=False)
    (destination/'candidate_manifest.json').write_bytes(json_bytes(candidate));validate_candidate(destination)

def validate_candidate(path):
    directory=Path(path);candidate=json.loads((directory/'candidate_manifest.json').read_text())
    need(not any(p.is_symlink() for p in (directory,*directory.parents)), 'symlink candidate directory')
    need(not any(p.is_symlink() for p in directory.rglob('*')), 'symlink inside candidate')
    need(candidate['schema']==SCHEMA and candidate['status']==STATUS,'wrong candidate status')
    need(candidate['qualification']==QUALIFICATION and candidate['protocol']==PROTOCOL,'candidate claims changed')
    need(set(candidate['runtime_files'])==set(RUNTIME_NAMES),'runtime closure changed')
    for row in candidate['provenance_pins'].values():need(pin(row['path'])==row,'source provenance changed')
    inventory={**candidate['runtime_files'],**candidate['evidence_files']}
    need({str(p.relative_to(directory)) for p in directory.rglob('*') if p.is_file()}==set(inventory)|{'candidate_manifest.json'},'candidate inventory differs')
    for name,row in inventory.items():need(pin(directory/base().clean_relative(name))==row,'candidate bytes differ')
    derived,changed,proof=source_plan();need(candidate['source_derivation']==proof,'hook proof differs')
    need((directory/'derived_manifest.json').read_bytes()==json_bytes(derived),'derived manifest differs')
    for name,data in changed.items():need((directory/'derived_sources'/Path(name).name).read_bytes()==data,'derived source differs')
    report=json.loads((directory/'build_report.json').read_text())
    need(report['status']=='PASS_SOURCE_BUILD_NO_TRANSPORT' and report['transport_executed'] is False,'build status differs')
    need(report['source_manifest']['sha256']==sha_bytes(json_bytes(derived)) and report['builder']['sha256']==pin(BASE_BUILDER)['sha256'],'build provenance differs')
    for name,row in report['runtime_files'].items():
        live=candidate['runtime_files'][name];need((live['sha256'],live['size_bytes'])==(row['sha256'],row['size_bytes']),'build output differs')
    for row in report['commands']:
        need(row['returncode']==0 and row['timed_out'] is False,'failed build command')
        log=pin(directory/'logs'/Path(row['log']['path']).name)
        need((log['sha256'],log['size_bytes'])==(row['log']['sha256'],row['log']['size_bytes']),'build receipt log differs')
    return candidate

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='action',required=True)
    sub.add_parser('check'); b=sub.add_parser('build')
    b.add_argument('--export',default=str(EXPORT));b.add_argument('--output',default=str(OUTPUT));b.add_argument('--candidate',default=str(CANDIDATE))
    b.add_argument('--fc',default=os.environ.get('FC','gfortran'));b.add_argument('--cc',default='cc');b.add_argument('--cpp',default='/usr/bin/cpp');b.add_argument('--jobs',type=int,choices=[1],default=1)
    v=sub.add_parser('verify');v.add_argument('path');args=p.parse_args()
    if args.action=='check':
        manifest,changed,proof=source_plan();print(json.dumps(dict(status='PASS_EQUATION_SOURCE_DERIVATION',proof=proof,new_source_bytes=sum(map(len,changed.values())),protocol=PROTOCOL,qualification=QUALIFICATION),sort_keys=True))
    elif args.action=='build':
        def deadline(*_):raise TimeoutError('300s compilation preparation deadline')
        previous=signal.signal(signal.SIGALRM,deadline)
        need(signal.getitimer(signal.ITIMER_REAL)==(0.0,0.0),'existing timer cannot be replaced')
        signal.setitimer(signal.ITIMER_REAL,300)
        try:run_build(args)
        finally:
            signal.setitimer(signal.ITIMER_REAL,0)
            signal.signal(signal.SIGALRM,previous)
    else:print(json.dumps(dict(status=validate_candidate(args.path)['status'],transport_executed=False)))

if __name__=='__main__':main()
