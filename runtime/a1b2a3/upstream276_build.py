#!/usr/bin/env python3
"""Derive a logging-only A1B2A3 runtime; building never executes transport."""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import os
import re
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
LOGGER = HERE / 'upstream276_logger.f90'
PREVIOUS_LOGGER = HERE / 'upstream279_logger.f90'
PREVIOUS_BUILDER = HERE / 'upstream279_build.py'
SCHEMA = 'SPOT_A1B2A3_UPSTREAM276_CANDIDATE_V1'
STATUS = 'PASS_DIAGNOSTIC_BUILD_NO_TRANSPORT'
RUNTIME_NAMES = ('Dragon', 'white_tracking', 'make_route_contract', 'white_fixture',
    'lib/libgfortran.5.dylib', 'lib/libquadmath.0.dylib', 'lib/libgcc_s.1.1.dylib')
MAX_EVENTS = 8192
PROTOCOL = dict(upstream276_prefix="SPOT_UPSTREAM276_V1", upstream276_max_events=4096, upstream276_max_bytes=4194304,
    upstream276_groups=[274,275,276], recipient_groups=[277,278,279],
    feedback_donors=[280,281], feedback_recipients=[274,275,276,277,278,279],
    feedback_included_in_external=True, complete_block_events=23, total_log_bytes=33554432,
    previous_upstream279_prefix="SPOT_UPSTREAM279_V1", previous_upstream279_max_events=4096, previous_upstream279_max_bytes=4194304,
    previous_upstream282_prefix="SPOT_UPSTREAM282_V1", previous_upstream282_max_events=4096, previous_upstream282_max_bytes=4194304,
    previous_upstream285_prefix="SPOT_UPSTREAM285_V1", previous_upstream285_max_events=4096, previous_upstream285_max_bytes=4194304,
    previous_upstream288_prefix="SPOT_UPSTREAM288_V1", previous_upstream288_max_events=4096, previous_upstream288_max_bytes=4194304,
    previous_upstream291_prefix="SPOT_UPSTREAM291_V1", previous_upstream291_max_events=4096, previous_upstream291_max_bytes=4194304,
    previous_upstream294_prefix="SPOT_UPSTREAM294_V1", previous_upstream294_max_events=4096, previous_upstream294_max_bytes=4194304,
    previous_upstream297_prefix="SPOT_UPSTREAM297_V1", previous_upstream297_max_events=4096, previous_upstream297_max_bytes=4194304,
    previous_upstream300_prefix="SPOT_UPSTREAM300_V1", previous_upstream300_max_events=4096, previous_upstream300_max_bytes=4194304,
    previous_upstream303_prefix="SPOT_UPSTREAM303_V1", previous_upstream303_max_events=4096, previous_upstream303_max_bytes=4194304,
    previous_upstream306_prefix="SPOT_UPSTREAM306_V1", previous_upstream306_max_events=4096, previous_upstream306_max_bytes=4194304,
    previous_upstream_prefix="SPOT_UPSTREAM_V1", previous_upstream_max_events=4096, previous_upstream_max_bytes=4194304, external_group_count=367,
    upstream276_sampling="DENSE64_PAIR16: each outer jt<=64 or jt%16 in (0,1)",
    upstream276_next="strict printed-consecutive confirmation only; missing spans explicit",
    donorflow_prefix="SPOT_DONORFLOW_V1", donorflow_max_events=16384,
    network_groups=[310,311,312,313], fixed_ir=58, fixed_floor=10,
    donorflow_next="same-XS potential; actual next input independently checked on next inner",
    donorflow_old_modal="weighted rank-one fit; initial representation error is explicitly measured",
    source_prefix="SPOT_SOURCETERM_V1", source_max_events=16384,
    core_group=313, reference_groups=[95,312,314,370], reference_inner_outer1=[1,25,38],
    locations="fixed IR58 and distinct actual per-group update argmax",
    source_quantity="raw and modal sources; discrete angular component witness is not a scientific gate",
    phase_prefix="SPOT_RESIDUAL_V1", phase_max_events=8192,
    group_prefix="SPOT_GROUPED_V1", group_max_events=8192, top_count=3,
    full_snapshots_outer1=[1,25,38], every_outer_and_inner=True,
    truncation_event="TRACE_LIMIT", group_only_outer1_inner1=[1,100,200,370],
    quantity="scalar-flux update norm, not equation residual",
    group_measurement="actual GINN/FINN before FLUX6 overwrite and actual ratio after division",
    elapsed="SYSTEM_CLOCK wall seconds since first phase marker")
QUALIFICATION = dict(transport_executed=False, physics_qualified=False,
    numerical_equivalence_claimed=False, original_sources_modified=False,
    diagnostic_only=True, iteration_sampling=True, upstream276_iteration_sampling=True,
    preceding_streams_preserved=True, logging_may_truncate=True)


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
    spec = importlib.util.spec_from_file_location('a1b2a3_upstream276_base_builder', BASE_BUILDER)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def block(*lines):
    value='\n'.join(lines)+'\n'
    need(all(len(line)<=72 for line in lines),'fixed-form insertion too wide')
    return value


def call(event, it='0', jt='0', ig='0', igdeb='0'):
    return block("      CALL SPOT_GROUPED_EVENT('%s',%s,%s,"%(event,it,jt),
                 '     & %s,%s)'%(ig,igdeb))


def inner(event, jt='JT'):
    return block("      CALL SPOT_GROUPED_INNER('%s',IT,%s,"%(event,jt),
                 '     & IGDEBO,IGDEB,IINR_STATE,EINR_LAST,EPSINR)')


def outer(event, it='IT'):
    return block("      CALL SPOT_GROUPED_OUTER('%s',%s,0,"%(event,it),
                 '     & IGDEB_LAST,IINR_STATE,IUNK_EVAL,EINR_LAST,EPSINR,',
                 '     & EEXT,EPSOUT,EUNK_LAST,EPSUNK)')


def erase_insertions(data):
    """Erase only dedicated CALL blocks and their immediate continuations."""
    kept=[]; dropping=False
    for line in data.splitlines(keepends=True):
        if line.startswith((b'      CALL SPOT_GROUPED_', b'      CALL SPOT_SOURCE_', b'  call SPOT_SOURCE_',b'      CALL SPOT_DFLOW_',b'  call SPOT_DFLOW_',b'      CALL SPOT_UPSTR_',b'  call SPOT_UPSTR_',b'      CALL SPOT_UP306_',b'  call SPOT_UP306_',b'      CALL SPOT_UP303_',b'  call SPOT_UP303_',b'      CALL SPOT_UP300_',b'  call SPOT_UP300_',b'      CALL SPOT_UP297_',b'  call SPOT_UP297_',b'      CALL SPOT_UP294_',b'  call SPOT_UP294_',b'      CALL SPOT_UP291_',b'  call SPOT_UP291_',b'      CALL SPOT_UP288_',b'  call SPOT_UP288_',b'      CALL SPOT_UP285_',b'  call SPOT_UP285_',b'      CALL SPOT_UP282_',b'  call SPOT_UP282_',b'      CALL SPOT_UP279_',b'  call SPOT_UP279_',b'      CALL SPOT_UP276_',b'  call SPOT_UP276_')):
            dropping=True
        elif dropping and line.startswith((b'     & ', b'    & ')):
            continue
        else:
            dropping=False; kept.append(line)
    return b''.join(kept)


def erase_new_insertions(data):
    """Erase only sixteenth-stream CALLs, retaining all preceding logger calls."""
    pattern=rb'(?m)^(?:      CALL|  call) SPOT_UP276_[^\n]*\n(?:(?:     & |    & )[^\n]*\n)*'
    return re.sub(pattern,b'',data)


def derive_source(name, original):
    """Insert independent complete CALL blocks; erase to recover exact bytes."""
    text=original.decode('ascii'); inserted=[]
    need('CALL SPOT_GROUPED_' not in text,'original already instrumented')
    def put(anchor,value,before=True):
        nonlocal text
        need(text.count(anchor)==1,name+': nonunique insertion anchor '+anchor.strip())
        text=text.replace(anchor,value+anchor if before else anchor+value)
        inserted.append(value)
    def add(anchor,event,*,before=True,it='0',jt='0',ig='0',igdeb='0'):
        put(anchor,call(event,it,jt,ig,igdeb),before)
    if name=='src/FLU.f':
        add('      IF(NENTRY.LE.1) THEN\n','FLU_ENTER')
        add('      CALL FLUGPI(','PARAMS_BEGIN')
        add('     3 IMCAUD,LIMERG,IR64MD)\n','PARAMS_END',before=False)
        add('        CALL FLUDRV(','DRIVER_BEGIN')
        add('     4  MATCOD,KEYFLX,VOL,REFKEF,NMERG,IMERG,IMCAUD,LR64)\n','DRIVER_END',before=False)
        add('      DEALLOCATE(KEYFLX,VOL,MATCOD)\n','FLU_RETURN',before=False)
    elif name=='src/FLUDRV.f':
        add("      JPMACR=LCMGID(IPMACR,'GROUP')\n",'XS_BEGIN')
        add('  110 CONTINUE\n','XS_END',before=False)
        add('      CALL FLU2DR64(','ITERATOR_BEGIN')
        anchor='     4 KEYFLX,VOL,XSTRC,XSDIA,XSNUF,XSCHI,LREBAL,INITFL,NMERG,IMERG)\n      ELSE\n'
        need(text.count(anchor)==1,'FLUDRV return anchor')
        value=call('ITERATOR_END')
        text=text.replace(anchor,anchor.replace('      ELSE\n',value+'      ELSE\n'))
        inserted.append(value)
    elif name=='src/FLU2DR64.f':
        allocation='      ALLOCATE(IJJ(0:NMAT),NJJ(0:NMAT),IPOS(0:NMAT),NPSYS(NGRP))\n'
        add(allocation,'SOLVER_ENTER')
        put(allocation,block('      CALL SPOT_GROUPED_CONFIG(MAXOUT,MAXINR,NGRP,',
                             '     & EPSINR,EPSOUT,EPSUNK)'))
        add("            CALL B1HOM64(IPMACR,LEAKSW,NUNKNO,OPTION,'DIFF',NGRP,NREG,\n",'B1_INIT_BEGIN')
        add('     2      IPRT,DIFHET(1,1),GAMMA,AKEFF,INORM,B2,LEAK1D)\n','B1_INIT_END',before=False)
        add('      DO 400 IT=1,MAXOUT\n','OUTER_BEGIN',before=False,it='IT')
        add('      DO 270 JT=1,MAXINR\n','INNER_BEGIN',before=False,it='IT',jt='JT',igdeb='IGDEB')
        put('      FLUX(:NUNKNO,IGDEB:NGRP,7)=FLUX(:NUNKNO,IGDEB:NGRP,6)\n',block(
            '      CALL SPOT_DFLOW_START(IT,JT,NREG,NUNKNO,NGRP,',
            '     & NLIN,NFUNL,KEYFLX,IGDEB,INSB,LSCAL,',
            '     & FLUX(1,1,7),FLUX(1,1,4))'),False)
        put('*  COMPUTE INNER SOURCES ASSUMING SELF-SCATTERING REDUCTION.\n',block(
            '      CALL SPOT_DFLOW_PRE(IG,NUNKNO,FLUX(1,IG,8))'))
        put('            DO 100 IR=1,NREG\n',block(
            '      CALL SPOT_DFLOW_SCAT(IG,IAL,NREG,NUNKNO,NGRP,',
            '     & NMAT,MATCOD,NJJ,IJJ,IPOS,XSCAT,FLUX(1,1,7))'))
        put('  140 CONTINUE\n',block(
            '      CALL SPOT_DFLOW_POST(NUNKNO,NGRP,FLUX(1,1,8))'),False)
        put('      CALL SPOF64(KPSYS,IPTRK,IMPX,NGEFF,NGIND,NREG,NMAT,NUN,MAT,\n',block(
            '      CALL SPOT_DFLOW_DOOR(NUN,NGEFF,NGIND,S2)'))
        put('      EINN=0.0\n      ICHAR=ICHAR+1\n',block(
            '      CALL SPOT_DFLOW_AFTER(NUNKNO,NGRP,FLUX(1,1,7))'))
        put('      FLUX(:NUNKNO,IGDEB:NGRP,7)=FLUX(:NUNKNO,IGDEB:NGRP,6)\n',block(
            '      CALL SPOT_SOURCE_START(IT,JT,NGRP,NREG,NUNKNO,NLIN,',
            '     & NFUNL,KEYFLX,IGDEB,ITYPEC,ITPIJ,ILEAK,NIFIS,',
            '     & B2(4),AFLNOR,FLUX(1,1,4))'))
        put('*  COMPUTE INNER SOURCES ASSUMING SELF-SCATTERING REDUCTION.\n',block(
            '      CALL SPOT_SOURCE_PRE(IG,NUNKNO,FLUX(1,IG,8))'))
        put('            DO 100 IR=1,NREG\n',block(
            '      CALL SPOT_SOURCE_DONORS(IG,IAL,NREG,NUNKNO,NGRP,',
            '     & NMAT,NLIN,NFUNL,KEYFLX,MATCOD,NJJ,IJJ,IPOS,',
            '     & XSCAT,FLUX(1,1,7))'))
        put('  140 CONTINUE\n',block(
            '      CALL SPOT_SOURCE_POST(NUNKNO,NGRP,FLUX(1,1,8))'),False)
        put('      CALL SPOF64(KPSYS,IPTRK,IMPX,NGEFF,NGIND,NREG,NMAT,NUN,MAT,\n',block(
            '      CALL SPOT_SOURCE_DOOR(NUN,NGRP,NGEFF,NGIND,NREG,',
            '     & NMAT,NMERG,MAT,IMERG,DIFHET,FLUOLD,SUN,S2)'))
        add('      IF((.NOT.LSCAL).AND.(ILEAK.EQ.0)) THEN\n','SWEEP_BEGIN',it='IT',jt='JT',igdeb='IGDEB')
        add('      IF(LREBAL.AND.(ITYPEC.NE.5)) THEN\n','SWEEP_END',it='IT',jt='JT',igdeb='IGDEB')
        add('      EINN=0.0\n      ICHAR=ICHAR+1\n','CHECK_BEGIN',it='IT',jt='JT',igdeb='IGDEB')
        put('      EINN=0.0\n      ICHAR=ICHAR+1\n',block(
            '      CALL SPOT_GROUPED_ACCEL(IT,JT,NCPTM,NCTOT,ZMU,',
            '     & MOD(JT-1,NCTOT).GE.NCPTM)'))
        put('      FLUX(:NUNKNO,IG,5)=FLUX(:NUNKNO,IG,6)\n',block(
            '      CALL SPOT_SOURCE_ARGMAX(IG,NREG,NUNKNO,',
            '     & KEYFLX(1,1,1),FLUX(1,IG,6),FLUX(1,IG,7))'))
        put('      FLUX(:NUNKNO,IG,5)=FLUX(:NUNKNO,IG,6)\n',block(
            '      CALL SPOT_GROUPED_CAPTURE(IT,JT,IG,NGRP,NREG,NUNKNO,',
            '     & KEYFLX(1,1,1),FLUX(1,IG,6),FLUX(1,IG,7),GINN,FINN)'))
        ratio_anchor='      GINN=GINN/FINN\n      IF((GINN.LT.EPSINR).AND.(IGDEB.EQ.IG)) THEN\n'
        need(text.count(ratio_anchor)==1,'ratio insertion anchor')
        value=block('      CALL SPOT_GROUPED_RATIO(IT,JT,IG,GINN)')
        text=text.replace(ratio_anchor,ratio_anchor.replace(
            '      IF(',value+'      IF(',1)); inserted.append(value)
        put('      ITERF_LAST=ITERF\n',block(
            '      CALL SPOT_GROUPED_DUMP(IT,JT,IGDEBO,NGRP,EINR_LAST)',
            '      CALL SPOT_SOURCE_DUMP(IT,JT)',
            '      CALL SPOT_DFLOW_DUMP(IT,JT)')+
            inner('INNER_CHECK'),False)
        put('         IINR_STATE=1\n',inner('INNER_PASS')+call('INNER_END','IT','JT','0','IGDEB'),False)
        put('*     FLU2DR64 is restricted to SPOT TYPE-K.  Its terminal gate requires a\n',
            inner('INNER_CONTINUE')+call('INNER_END','IT','JT','0','IGDEB'))
        put('      IINR_STATE=3\n',inner('INNER_CAP','ITERF_LAST'),False)
        add('            CALL B1HOM64(IPMACR,LEAKSW,NUNKNO,OPTION,HTYPE(ITYPEC),\n','B1_OUTER_BEGIN',it='IT')
        add('     2      REFKEF,IPRT,DIFHET(1,1),GAMMA,AKEFF,INORM,B2,LEAK1D)\n','B1_OUTER_END',before=False,it='IT')
        put('*     Only an unmodified raw Picard image may pass the strict terminal gate.\n',outer('OUTER_CHECK'))
        put('         GO TO 410\n',outer('OUTER_PASS')+call('OUTER_END','IT'))
        put('*  ACCELERATE ONLY A NONTERMINAL OUTER ITERATE.\n',outer('OUTER_CONTINUE'))
        add('  400 CONTINUE\n','OUTER_END',it='IT')
        put('  400 CONTINUE\n',outer('OUTER_CAP','IEXTF'),False)
        add('  410 RKEFF=REAL(AKEFF)\n','TERMINAL_PASS',before=False,it='IT')
        add('      DEALLOCATE(NPSYS,IPOS,NJJ,IJJ)\n','SOLVER_RETURN',before=False)
    elif name=='src/SPOF64.f':
        add('      IGR=NGIND(II)\n','GROUP_BEGIN',before=False,ig='IGR')
        add('      DEALLOCATE(RADIAL2D64,RADIAL2D,VOL2D,BASIS)\n','GROUP_END',before=False,ig='IGR')
    elif name=='runtime/a1b2a3/overlay/SPOT1P64.f90':
        value=('  call SPOT_SOURCE_MODAL(igroup,nreg2d,nfloor,ielem,nmode,npq,nsct, &\n'
               '    & basis,weight,qext,source_m,mass_m,total_m,scat_m,radial_m, &\n'
               '    & mn,dn,face,cell,vol1d,du,w)\n')
        put('  deallocate(opposite,modal_cour,modal_flux,cell,face)\n',value)
        value=('  call SPOT_DFLOW_MODAL(igroup,nreg2d,nfloor,ielem,nmode,npq,nsct, &\n'
               '    & basis,weight,qext,source_m,mass_m,total_m,scat_m,radial_m, &\n'
               '    & mn,dn,face,cell,vol1d,du,w)\n')
        put('  deallocate(opposite,modal_cour,modal_flux,cell,face)\n',value)
    else:
        raise RuntimeError('unapproved diagnostic source')
    # Preserve every preceding logger CALL block and append its new observer.
    pattern=r'(?m)^(?:      CALL|  call) SPOT_DFLOW_[^\n]*\n(?:(?:     & |    & )[^\n]*\n)*'
    for match in list(re.finditer(pattern,text)):
        prior=match.group(0)
        extra=prior.replace('SPOT_DFLOW_','SPOT_UPSTR_')
        need(text.count(prior)==1,'nonunique upstream276 insertion')
        text=text.replace(prior,prior+extra);inserted.append(extra)
    pattern=r'(?m)^(?:      CALL|  call) SPOT_UPSTR_[^\n]*\n(?:(?:     & |    & )[^\n]*\n)*'
    for match in list(re.finditer(pattern,text)):
        prior=match.group(0)
        extra=prior.replace('SPOT_UPSTR_','SPOT_UP306_')
        need(text.count(prior)==1,'nonunique upstream276 insertion')
        text=text.replace(prior,prior+extra);inserted.append(extra)
    pattern=r'(?m)^(?:      CALL|  call) SPOT_UP306_[^\n]*\n(?:(?:     & |    & )[^\n]*\n)*'
    for match in list(re.finditer(pattern,text)):
        prior=match.group(0)
        extra=prior.replace('SPOT_UP306_','SPOT_UP303_')
        need(text.count(prior)==1,'nonunique upstream276 insertion')
        text=text.replace(prior,prior+extra);inserted.append(extra)
    pattern=r'(?m)^(?:      CALL|  call) SPOT_UP303_[^\n]*\n(?:(?:     & |    & )[^\n]*\n)*'
    for match in list(re.finditer(pattern,text)):
        prior=match.group(0)
        extra=prior.replace('SPOT_UP303_','SPOT_UP300_')
        need(text.count(prior)==1,'nonunique upstream276 insertion')
        text=text.replace(prior,prior+extra);inserted.append(extra)
    pattern=r'(?m)^(?:      CALL|  call) SPOT_UP300_[^\n]*\n(?:(?:     & |    & )[^\n]*\n)*'
    for match in list(re.finditer(pattern,text)):
        prior=match.group(0)
        extra=prior.replace('SPOT_UP300_','SPOT_UP297_')
        need(text.count(prior)==1,'nonunique upstream276 insertion')
        text=text.replace(prior,prior+extra);inserted.append(extra)
    pattern=r'(?m)^(?:      CALL|  call) SPOT_UP297_[^\n]*\n(?:(?:     & |    & )[^\n]*\n)*'
    for match in list(re.finditer(pattern,text)):
        prior=match.group(0)
        extra=prior.replace('SPOT_UP297_','SPOT_UP294_')
        need(text.count(prior)==1,'nonunique upstream276 insertion')
        text=text.replace(prior,prior+extra);inserted.append(extra)
    pattern=r'(?m)^(?:      CALL|  call) SPOT_UP294_[^\n]*\n(?:(?:     & |    & )[^\n]*\n)*'
    for match in list(re.finditer(pattern,text)):
        prior=match.group(0)
        extra=prior.replace('SPOT_UP294_','SPOT_UP291_')
        need(text.count(prior)==1,'nonunique upstream276 insertion')
        text=text.replace(prior,prior+extra);inserted.append(extra)
    pattern=r'(?m)^(?:      CALL|  call) SPOT_UP291_[^\n]*\n(?:(?:     & |    & )[^\n]*\n)*'
    for match in list(re.finditer(pattern,text)):
        prior=match.group(0)
        extra=prior.replace('SPOT_UP291_','SPOT_UP288_')
        need(text.count(prior)==1,'nonunique upstream276 insertion')
        text=text.replace(prior,prior+extra);inserted.append(extra)
    pattern=r'(?m)^(?:      CALL|  call) SPOT_UP288_[^\n]*\n(?:(?:     & |    & )[^\n]*\n)*'
    for match in list(re.finditer(pattern,text)):
        prior=match.group(0)
        extra=prior.replace('SPOT_UP288_','SPOT_UP285_')
        need(text.count(prior)==1,'nonunique upstream276 insertion')
        text=text.replace(prior,prior+extra);inserted.append(extra)
    pattern=r'(?m)^(?:      CALL|  call) SPOT_UP285_[^\n]*\n(?:(?:     & |    & )[^\n]*\n)*'
    for match in list(re.finditer(pattern,text)):
        prior=match.group(0)
        extra=prior.replace('SPOT_UP285_','SPOT_UP282_')
        need(text.count(prior)==1,'nonunique upstream276 insertion')
        text=text.replace(prior,prior+extra);inserted.append(extra)
    pattern=r'(?m)^(?:      CALL|  call) SPOT_UP282_[^\n]*\n(?:(?:     & |    & )[^\n]*\n)*'
    for match in list(re.finditer(pattern,text)):
        prior=match.group(0)
        extra=prior.replace('SPOT_UP282_','SPOT_UP279_')
        need(text.count(prior)==1,'nonunique upstream276 insertion')
        text=text.replace(prior,prior+extra);inserted.append(extra)
    previous=text.encode('ascii')
    pattern=r'(?m)^(?:      CALL|  call) SPOT_UP279_[^\n]*\n(?:(?:     & |    & )[^\n]*\n)*'
    for match in list(re.finditer(pattern,text)):
        prior=match.group(0)
        extra=prior.replace('SPOT_UP279_','SPOT_UP276_')
        need(text.count(prior)==1,'nonunique upstream276 insertion')
        text=text.replace(prior,prior+extra);inserted.append(extra)
    data=text.encode('ascii')
    need(erase_new_insertions(data)==previous,'new calls changed preceding fifteen-stream bytes')
    need(erase_insertions(data)==original,'diagnostic insertions changed original bytes')
    return data,dict(original_sha256=sha_bytes(original),derived_sha256=sha_bytes(data),
        inserted_calls=sum(v.count('CALL SPOT_GROUPED_')+v.count('CALL SPOT_SOURCE_')+v.count('call SPOT_SOURCE_')+v.count('CALL SPOT_DFLOW_')+v.count('call SPOT_DFLOW_')+v.count('CALL SPOT_UPSTR_')+v.count('call SPOT_UPSTR_')+v.count('CALL SPOT_UP306_')+v.count('call SPOT_UP306_')+v.count('CALL SPOT_UP303_')+v.count('call SPOT_UP303_')+v.count('CALL SPOT_UP300_')+v.count('call SPOT_UP300_')+v.count('CALL SPOT_UP297_')+v.count('call SPOT_UP297_')+v.count('CALL SPOT_UP294_')+v.count('call SPOT_UP294_')+v.count('CALL SPOT_UP291_')+v.count('call SPOT_UP291_')+v.count('CALL SPOT_UP288_')+v.count('call SPOT_UP288_')+v.count('CALL SPOT_UP285_')+v.count('call SPOT_UP285_')+v.count('CALL SPOT_UP282_')+v.count('call SPOT_UP282_')+v.count('CALL SPOT_UP279_')+v.count('call SPOT_UP279_')+v.count('CALL SPOT_UP276_')+v.count('call SPOT_UP276_') for v in inserted),
        erased_insertions_exact_original=True,previous_derived_sha256=sha_bytes(previous),
        erased_new_insertions_exact_previous=True,inserted_blocks=inserted)


def source_plan():
    original = base().check_sources()
    derived = copy.deepcopy(original)
    changed, proof = {}, {}
    names = ('src/FLU.f','src/FLUDRV.f','src/FLU2DR64.f','src/SPOF64.f',
             'runtime/a1b2a3/overlay/SPOT1P64.f90')
    for name in names:
        changed[name], proof[name] = derive_source(name,(ROOT/name).read_bytes())
        matches = [r for r in derived['sources'] if r['path']==name]
        need(len(matches)==1 and matches[0]['role']==('dragon_overlay' if '/overlay/' in name else 'base_src'), 'unexpected selected source role')
        row=matches[0]
        if row['role']=='dragon_overlay':
            historical={key:row.pop(key) for key in list(row) if key.startswith('historical_') or key=='origin'}
            row['original_source_historical_provenance']=historical
            row['diagnostic_source_provenance']=dict(original_sha256=proof[name]['original_sha256'],
                derivation='only independent CALL insertions; erase restores original bytes',
                historical_pins_apply_to_original_source_only=True)
        row.update(size_bytes=len(changed[name]),sha256=sha_bytes(changed[name]))
    logger = LOGGER.read_bytes()
    need(logger.startswith(PREVIOUS_LOGGER.read_bytes()),'preceding fifteen-stream logger byte prefix changed')
    changed['src/SPOT_UPSTREAM276.f90'] = logger
    derived['sources'].append(dict(path='src/SPOT_UPSTREAM276.f90', destination='src/SPOT_UPSTREAM276.f90',
        role='base_src',size_bytes=len(logger),sha256=sha_bytes(logger)))
    derived['summary'].update(source_rows=len(derived['sources']),
        unique_source_files=len({r['path'] for r in derived['sources']}),
        source_bytes_counting_rows=sum(r['size_bytes'] for r in derived['sources']),
        base_source_rows=sum(r['role']=='base_src' for r in derived['sources']),
        overlay_historical_source_content_pins_matched=66,diagnostic_derived_overlay_objects=1)
    derived['diagnostic_derivation'] = dict(original_manifest=pin(BASE_MANIFEST),
        unchanged_original_builder=pin(BASE_BUILDER), changed_sources=proof,
        logger=pin(LOGGER), preceding_logger=pin(PREVIOUS_LOGGER),
        preceding_builder=pin(PREVIOUS_BUILDER), preceding_fifteen_stream_logger_exact_prefix=True, mathematical_statements_changed=False)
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
    need(wrapper_pin==pin(Path(__file__)),'upstream276 builder changed during compilation')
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
        provenance_pins=dict(upstream276_builder=pin(Path(__file__)),base_builder=pin(BASE_BUILDER),
            base_manifest=pin(BASE_MANIFEST),logger=pin(LOGGER),
            previous_logger=pin(PREVIOUS_LOGGER),previous_builder=pin(PREVIOUS_BUILDER)),
        source_derivation=proof, protocol=PROTOCOL,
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
    for key,p in [('upstream276_builder',Path(__file__)),('base_builder',BASE_BUILDER),
                  ('base_manifest',BASE_MANIFEST),('logger',LOGGER),
                  ('previous_logger',PREVIOUS_LOGGER),('previous_builder',PREVIOUS_BUILDER)]:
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
    need(candidate['protocol']==PROTOCOL,'protocol differs')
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
