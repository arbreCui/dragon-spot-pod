#!/usr/bin/env python3
"""Derive a logging-only A1B2A3 runtime; building never executes transport."""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import signal
import stat
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE_BUILDER = HERE / 'build.py'
BASE_MANIFEST = HERE / 'source_manifest.json'
LOGGER = HERE / 'progress_logger.f90'
SCHEMA = 'SPOT_A1B2A3_PROGRESS_CANDIDATE_V1'
STATUS = 'PASS_DIAGNOSTIC_BUILD_NO_TRANSPORT'
RUNTIME_NAMES = ('Dragon', 'white_tracking', 'make_route_contract', 'white_fixture',
    'lib/libgfortran.5.dylib', 'lib/libquadmath.0.dylib', 'lib/libgcc_s.1.1.dylib')
OUTERS = [1,2,3,10,25,50,100,200,370,500]
INNERS = [1,2,3,10,25,50,100,200,370,500,740]
QUALIFICATION = dict(transport_executed=False, physics_qualified=False,
    numerical_equivalence_claimed=False, original_sources_modified=False,
    diagnostic_only=True, sampling_lower_bound=True)


def need(value, message):
    if not value:
        raise RuntimeError(message)


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def pin(path):
    path = Path(path)
    need(not any(p.is_symlink() for p in (path, *path.parents)), 'symlink: '+str(path))
    st = path.stat()
    need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1, 'not a single regular file: '+str(path))
    data = path.read_bytes()
    after = path.stat()
    need((st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns) ==
         (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
         'file changed while reading: '+str(path))
    return dict(path=str(path), size_bytes=len(data), sha256=sha_bytes(data))


def base():
    spec = importlib.util.spec_from_file_location('a1b2a3_progress_base_builder', BASE_BUILDER)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def call(event, it='0', jt='0', ig='0'):
    line = "      CALL SPOT_PROGRESS('%s',%s,%s,%s)\n" % (event,it,jt,ig)
    need(len(line.rstrip('\n')) <= 72, 'fixed-form insertion too wide')
    return line


def derive_source(name, original):
    """Insert complete standalone CALL lines; erase them to recover exact bytes."""
    text = original.decode('ascii')
    inserted = []

    def add(anchor, event, *, before=True, it='0', jt='0', ig='0'):
        nonlocal text
        need(text.count(anchor) == 1, name+': nonunique insertion anchor '+event)
        value = call(event,it,jt,ig)
        text = text.replace(anchor, value+anchor if before else anchor+value)
        inserted.append(value)

    if name == 'src/FLU.f':
        add('      IF(NENTRY.LE.1) THEN\n', 'FLU_ENTER')
        add('      CALL FLUGPI(', 'PARAMS_BEGIN')
        add('     3 IMCAUD,LIMERG,IR64MD)\n', 'PARAMS_END', before=False)
        add('        CALL FLUDRV(', 'DRIVER_BEGIN')
        add('     4  MATCOD,KEYFLX,VOL,REFKEF,NMERG,IMERG,IMCAUD,LR64)\n', 'DRIVER_END', before=False)
        add('      DEALLOCATE(KEYFLX,VOL,MATCOD)\n', 'FLU_RETURN', before=False)
    elif name == 'src/FLUDRV.f':
        add("      JPMACR=LCMGID(IPMACR,'GROUP')\n", 'XS_BEGIN')
        add('  110 CONTINUE\n', 'XS_END', before=False)
        add('      CALL FLU2DR64(', 'ITERATOR_BEGIN')
        anchor='     4 KEYFLX,VOL,XSTRC,XSDIA,XSNUF,XSCHI,LREBAL,INITFL,NMERG,IMERG)\n      ELSE\n'
        need(text.count(anchor)==1, 'FLUDRV return anchor')
        text=text.replace(anchor,anchor.replace('      ELSE\n',call('ITERATOR_END')+'      ELSE\n'))
        inserted.append(call('ITERATOR_END'))
    elif name == 'src/FLU2DR64.f':
        add('      ALLOCATE(IJJ(0:NMAT),NJJ(0:NMAT),IPOS(0:NMAT),NPSYS(NGRP))\n', 'SOLVER_ENTER')
        add("            CALL B1HOM64(IPMACR,LEAKSW,NUNKNO,OPTION,'DIFF',NGRP,NREG,\n", 'B1_INIT_BEGIN')
        add('     2      IPRT,DIFHET(1,1),GAMMA,AKEFF,INORM,B2,LEAK1D)\n', 'B1_INIT_END', before=False)
        add('      DO 400 IT=1,MAXOUT\n', 'OUTER_BEGIN', before=False, it='IT')
        add('      DO 270 JT=1,MAXINR\n', 'INNER_BEGIN', before=False, it='IT', jt='JT')
        add('      IF((.NOT.LSCAL).AND.(ILEAK.EQ.0)) THEN\n', 'SWEEP_BEGIN', it='IT', jt='JT')
        add('      IF(LREBAL.AND.(ITYPEC.NE.5)) THEN\n', 'SWEEP_END', it='IT', jt='JT')
        add('      ITERF_LAST=ITERF\n', 'INNER_END', before=False, it='IT', jt='JT')
        add('            CALL B1HOM64(IPMACR,LEAKSW,NUNKNO,OPTION,HTYPE(ITYPEC),\n', 'B1_OUTER_BEGIN', it='IT')
        add('     2      REFKEF,IPRT,DIFHET(1,1),GAMMA,AKEFF,INORM,B2,LEAK1D)\n', 'B1_OUTER_END', before=False, it='IT')
        add('         GO TO 410\n', 'OUTER_END', it='IT')
        add('  400 CONTINUE\n', 'OUTER_END', it='IT')
        add('  410 RKEFF=REAL(AKEFF)\n', 'TERMINAL_PASS', before=False, it='IT')
        add('      DEALLOCATE(NPSYS,IPOS,NJJ,IJJ)\n', 'SOLVER_RETURN', before=False)
    elif name == 'src/SPOF64.f':
        add('      IGR=NGIND(II)\n', 'GROUP_BEGIN', before=False, ig='IGR')
        add('      DEALLOCATE(RADIAL2D64,RADIAL2D,VOL2D,BASIS)\n', 'GROUP_END', before=False, ig='IGR')
    else:
        raise RuntimeError('unapproved diagnostic source')
    # No replacement or deletion is permitted, including whitespace/comments.
    recovered = ''.join(line for line in text.splitlines(keepends=True)
                        if not line.startswith('      CALL SPOT_PROGRESS('))
    need(recovered.encode('ascii') == original, 'diagnostic insertions changed original bytes')
    return text.encode('ascii'), dict(original_sha256=sha_bytes(original),
        derived_sha256=sha_bytes(text.encode('ascii')), inserted_calls=len(inserted),
        erased_insertions_exact_original=True, inserted_lines=inserted)


def source_plan():
    original = base().check_sources()
    derived = copy.deepcopy(original)
    changed, proof = {}, {}
    names = ('src/FLU.f','src/FLUDRV.f','src/FLU2DR64.f','src/SPOF64.f')
    for name in names:
        changed[name], proof[name] = derive_source(name,(ROOT/name).read_bytes())
        matches = [r for r in derived['sources'] if r['path']==name]
        need(len(matches)==1 and matches[0]['role']=='base_src', 'unexpected selected source role')
        matches[0].update(size_bytes=len(changed[name]),sha256=sha_bytes(changed[name]))
    logger = LOGGER.read_bytes()
    changed['src/SPOT_PROGRESS.f90'] = logger
    derived['sources'].append(dict(path='src/SPOT_PROGRESS.f90', destination='src/SPOT_PROGRESS.f90',
        role='base_src',size_bytes=len(logger),sha256=sha_bytes(logger)))
    derived['summary'].update(source_rows=len(derived['sources']),
        unique_source_files=len({r['path'] for r in derived['sources']}),
        source_bytes_counting_rows=sum(r['size_bytes'] for r in derived['sources']),
        base_source_rows=sum(r['role']=='base_src' for r in derived['sources']))
    derived['diagnostic_derivation'] = dict(original_manifest=pin(BASE_MANIFEST),
        unchanged_original_builder=pin(BASE_BUILDER), changed_sources=proof,
        logger=pin(LOGGER), mathematical_statements_changed=False)
    return derived, changed, proof


def json_bytes(value):
    return (json.dumps(value,indent=2,sort_keys=True)+'\n').encode()


def export_source(output):
    output = base().fresh_output(str(output))
    manifest, changed, proof = source_plan()
    output.mkdir()
    for row in manifest['sources']:
        dst=output/row['path']
        dst.parent.mkdir(parents=True,exist_ok=True)
        data=changed.get(row['path'])
        if data is None:
            data=(ROOT/row['path']).read_bytes()
        need(sha_bytes(data)==row['sha256'], 'source raced during export')
        if dst.exists():
            need(dst.read_bytes()==data,'duplicate path content differs')
        else:
            dst.write_bytes(data)
    builder=output/'runtime/a1b2a3/build.py'
    builder.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(BASE_BUILDER,builder)
    (builder.parent/'source_manifest.json').write_bytes(json_bytes(manifest))
    base().check_sources(output,builder.parent/'source_manifest.json')
    return builder


def run_build(args):
    wrapper_pin=pin(Path(__file__))
    builder=export_source(Path(args.export))
    output=base().fresh_output(args.output)
    # The alarm raises inside the unchanged builder's Python process, where
    # Commands.run catches BaseException and closes its owned native group.
    launcher=("import runpy,signal,sys; "
        "signal.signal(signal.SIGALRM,lambda *_: (_ for _ in ()).throw(TimeoutError('diagnostic build 240s deadline'))); "
        "signal.alarm(240); sys.argv=sys.argv[1:]; runpy.run_path(sys.argv[0],run_name='__main__')")
    argv=[sys.executable,'-c',launcher,str(builder),'build','--output',str(output),
        '--fc',args.fc,'--cc',args.cc,'--cpp',args.cpp,'--jobs',str(args.jobs)]
    print('Logging-only derived source checked; compiling fresh libraries.',flush=True)
    proc=subprocess.Popen(argv,start_new_session=True)
    try:
        code=proc.wait(timeout=300)
    except BaseException:
        try: os.killpg(proc.pid,signal.SIGKILL)
        except ProcessLookupError: pass
        proc.wait()
        raise
    need(code==0,'diagnostic source build failed')
    need(wrapper_pin==pin(Path(__file__)),'progress builder changed during compilation')
    stage(output,Path(args.candidate))


def stage(output, destination):
    need(destination.is_absolute() and not destination.exists(), 'candidate must be a fresh absolute path')
    need(destination.parent.is_dir(),'candidate parent missing')
    need(not any(p.is_symlink() for p in (destination,*destination.parents)),'symlink candidate parent')
    report=json.loads((output/'build_report.json').read_text())
    need(report['status']=='PASS_SOURCE_BUILD_NO_TRANSPORT' and report['transport_executed'] is False,'build not successful')
    derived, changed, proof=source_plan()
    derived_bytes=json_bytes(derived)
    need(report['source_manifest']['sha256']==sha_bytes(derived_bytes),'derived build manifest mismatch')
    need(report['builder']['sha256']==pin(BASE_BUILDER)['sha256'],'base builder mismatch')
    need(set(report['runtime_files'])==set(RUNTIME_NAMES),'wrong runtime closure')
    destination.mkdir()
    for name,row in report['runtime_files'].items():
        src=output/'runtime'/name
        need(pin(src)==row,'built runtime changed')
        dst=destination/name; dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,dst); dst.chmod(0o755)
    (destination/'build_report.json').write_bytes((output/'build_report.json').read_bytes())
    (destination/'derived_manifest.json').write_bytes(derived_bytes)
    for name,data in changed.items():
        p=destination/'derived_sources'/Path(name).name
        p.parent.mkdir(exist_ok=True); p.write_bytes(data)
    for command in report['commands']:
        need(command['returncode']==0 and not command['timed_out'],'failed build command')
        src=Path(command['log']['path'])
        need(pin(src)==command['log'],'build log changed')
        dst=destination/'logs'/src.name; dst.parent.mkdir(exist_ok=True)
        shutil.copyfile(src,dst)
    files={str(p.relative_to(destination)):pin(p) for p in sorted(destination.rglob('*')) if p.is_file()}
    candidate=dict(schema=SCHEMA,status=STATUS,qualification=QUALIFICATION,
        runtime_files={n:files[n] for n in RUNTIME_NAMES},
        evidence_files={n:r for n,r in files.items() if n not in RUNTIME_NAMES},
        provenance_pins=dict(progress_builder=pin(Path(__file__)),base_builder=pin(BASE_BUILDER),
            base_manifest=pin(BASE_MANIFEST),logger=pin(LOGGER)),
        source_derivation=proof, sampling=dict(outer=OUTERS,inner=INNERS,
            group_only_outer1_inner1=[1,100,200,370]),
        artifact_paths_in_original_build_report_are_historical=True,
        validation_requires_temporary_build_tree=False)
    (destination/'candidate_manifest.json').write_bytes(json_bytes(candidate))
    validate_candidate(destination)
    print(json.dumps(dict(status=STATUS,candidate_manifest=pin(destination/'candidate_manifest.json'))),flush=True)


def validate_candidate(path):
    """Pure reads only; all deployable evidence survives removal of build scratch."""
    directory=Path(path)
    if directory.name=='candidate_manifest.json': directory=directory.parent
    candidate=json.loads((directory/'candidate_manifest.json').read_text())
    need(candidate['schema']==SCHEMA and candidate['status']==STATUS,'wrong diagnostic candidate')
    need(candidate['qualification']==QUALIFICATION,'diagnostic qualification changed')
    need(set(candidate['runtime_files'])==set(RUNTIME_NAMES),'runtime set changed')
    for key,p in [('progress_builder',Path(__file__)),('base_builder',BASE_BUILDER),
                  ('base_manifest',BASE_MANIFEST),('logger',LOGGER)]:
        need(candidate['provenance_pins'][key]==pin(p),'diagnostic provenance changed: '+key)
    expected=set(candidate['runtime_files'])|set(candidate['evidence_files'])|{'candidate_manifest.json'}
    actual=set()
    for p in directory.rglob('*'):
        need(not p.is_symlink(),'candidate symlink')
        if p.is_file(): actual.add(str(p.relative_to(directory)))
    need(actual==expected,'candidate inventory differs')
    for name,row in {**candidate['runtime_files'],**candidate['evidence_files']}.items():
        rel=base().clean_relative(name)
        need(pin(directory/rel)==row,'candidate content changed: '+name)
    derived,changed,proof=source_plan()
    need(candidate['source_derivation']==proof,'insertion proof differs')
    need((directory/'derived_manifest.json').read_bytes()==json_bytes(derived),'derived manifest differs')
    for name,data in changed.items():
        need((directory/'derived_sources'/Path(name).name).read_bytes()==data,'derived source differs')
    report=json.loads((directory/'build_report.json').read_text())
    need(report['status']=='PASS_SOURCE_BUILD_NO_TRANSPORT' and report['transport_executed'] is False,'build receipt status')
    need(report['builder']['sha256']==pin(BASE_BUILDER)['sha256'],'build receipt builder')
    need(report['source_manifest']['sha256']==sha_bytes(json_bytes(derived)),'build receipt manifest')
    need(set(report['runtime_files'])==set(RUNTIME_NAMES),'build receipt runtime set')
    for name,row in report['runtime_files'].items():
        live=candidate['runtime_files'][name]
        need((row['sha256'],row['size_bytes'])==(live['sha256'],live['size_bytes']),'runtime not from recorded build')
    for command in report['commands']:
        need(command['returncode']==0 and command['timed_out'] is False,'build command failed')
        log=directory/'logs'/Path(command['log']['path']).name
        live=pin(log)
        need((live['sha256'],live['size_bytes'])==(command['log']['sha256'],command['log']['size_bytes']),'build log mismatch')
    need(candidate['sampling']==dict(outer=OUTERS,inner=INNERS,group_only_outer1_inner1=[1,100,200,370]),'sampling differs')
    return candidate


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    sub.add_parser('check')
    p=sub.add_parser('build')
    p.add_argument('--export',required=True); p.add_argument('--output',required=True)
    p.add_argument('--candidate',required=True); p.add_argument('--fc',default='gfortran')
    p.add_argument('--cc',default='cc'); p.add_argument('--cpp',default='/usr/bin/cpp')
    p.add_argument('--jobs',type=int,default=4)
    p=sub.add_parser('verify'); p.add_argument('path')
    args=parser.parse_args()
    if args.action=='check':
        derived,changed,proof=source_plan()
        print(json.dumps(dict(status='PASS_LOGGING_ONLY_SOURCE_DERIVATION',sources=proof,
            source_rows=len(derived['sources']),qualification=QUALIFICATION)))
    elif args.action=='build':
        need(1<=args.jobs<=4,'jobs must be 1..4'); run_build(args)
    else:
        value=validate_candidate(args.path)
        print(json.dumps(dict(status=value['status'],candidate_manifest=pin(Path(args.path)/'candidate_manifest.json'))))
    return 0


if __name__=='__main__':
    try: raise SystemExit(main())
    except (RuntimeError,OSError,ValueError,KeyError) as error:
        print('REFUSED: '+str(error),file=sys.stderr); raise SystemExit(1)
