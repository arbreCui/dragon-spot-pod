"""Bounded manufactured-field fixture for the literal gate60 Fortran.

This module has no process-launch fallback. Its owner must inject the bounded
runner, source registrar, write gate and an exclusive work directory. Complete
diagnostic and kernel sources are compiled unchanged; only GANLIB data and the
SPOF64 solve are manufactured. Thus the result concerns diagnostic scheduling
and physical-array writeback, never equivalence of a transport solve.
"""
from __future__ import annotations

import hashlib
import io
from pathlib import Path
import re

import prefix_forward_gate_recipe as recipe

SCHEMA = 'SPOT_PREFIX_FORWARD_GATE_NATIVE_FIXTURE_V1'
STATUS = 'PASS_MANUFACTURED_NATIVE_GATE_ONLY_NOT_ADMITTED'
ROOT = recipe.ROOT
HERE = Path(__file__).resolve().parent
SOURCE_LIMIT = 256 * 1024
# The first complete 16-command build retained 2,098,662 bytes, including
# both binaries, objects, modules and owner stdin/stderr files. This local
# envelope remains subordinate to the owner's complete 16 MiB / 4 MiB pool.
WORK_LIMIT = 3 * 1024 * 1024
FLAGS = ('-O0', '-g0', '-ffp-contract=off', '-fno-fast-math', '-fcheck=all')
CASES = (('parent', 'cap', 30, 'parent_window'),
         ('gate', 'cap', 60, 'cap'),
         ('gate', 'natural1', 1, 'natural_inner'),
         ('gate', 'natural30', 30, 'natural_inner'),
         ('gate', 'natural31', 31, 'natural_inner'),
         ('gate', 'natural60', 60, 'natural_inner'),
         ('gate', 'missing-capture31', 30, 'refusal'))
CHECKS = ('literal_source_provenance', 'parent_window_30', 'gate_continues_to_60',
          'natural_1', 'natural_30', 'natural_31', 'natural_60',
          'missing_capture_31_rejected', 'first_30_physical_bits_equal',
          'first_30_original_streams_equal', 'all_completed_loop_captures_92',
          'original_gate_threshold_and_branch', 'no_second_outer_or_transport')


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def fragment(text, start, stop, *, include_stop=False):
    need(text.count(start) == text.count(stop) == 1, 'unique literal fixture anchors required')
    a = text.index(start); b = text.index(stop, a + len(start))
    return text[a:b + (len(stop) if include_stop else 0)]


def source_states():
    """Read pinned source plans; deriving bytes does not export or compile."""
    manifest, parent, _ = recipe.parent.s.source_plan(recipe.parent.ON)
    parent = dict(parent)
    gate = dict(parent)
    for name in recipe.SELECTED:
        gate[name], _ = recipe.derive_source(name, parent[name], recipe.ON)
    kernel = 'src/equation_kernel.f90'
    need(kernel in parent, 'complete equation kernel source required')
    pins = {}
    for name in (*recipe.SELECTED, kernel):
        rows = [row for row in manifest['sources'] if row['path'] == name]
        need(len(rows) == 1 and rows[0]['sha256'] == sha(parent[name]) and
             rows[0]['size_bytes'] == len(parent[name]), 'parent fixture source identity')
        pins[name] = dict(parent_sha256=sha(parent[name]), gate_sha256=sha(gate[name]))
    return parent, gate, pins


GANLIB = r'''module GANLIB
  use iso_c_binding
  implicit none
  integer :: fixture_jt=0,stop_at=0,observed(370)=0
  logical :: omit_capture=.false.
  double precision :: expected_old(370)=1.0d0,expected_new(370)=1.0d0
  interface LCMGET
    module procedure get_integer,get_real
  end interface
contains
  function LCMGID(object,name) result(value)
    type(c_ptr),intent(in) :: object
    character(len=*),intent(in) :: name
    type(c_ptr) :: value
    if(name/='GROUP') stop 91
    value=c_null_ptr
  end function
  function LCMGIL(object,index) result(value)
    type(c_ptr),intent(in) :: object
    integer,intent(in) :: index
    type(c_ptr) :: value
    if(index<1.or.index>370) stop 92
    value=c_null_ptr
  end function
  subroutine LCMLEN(object,name,n,t)
    type(c_ptr),intent(in) :: object
    character(len=*),intent(in) :: name
    integer,intent(out) :: n,t
    n=24; t=1
    if(name(:4)=='SCAT') then
      n=0; t=2
    else if(name(:4)/='NJJS'.and.name(:4)/='IJJS'.and.name(:4)/='IPOS') then
      stop 93
    endif
  end subroutine
  subroutine get_integer(object,name,values)
    type(c_ptr),intent(in) :: object
    character(len=*),intent(in) :: name
    integer,intent(out) :: values(:)
    if(size(values)/=24) stop 94
    values=1
    if(name(:4)=='NJJS') values=0
  end subroutine
  subroutine get_real(object,name,values)
    type(c_ptr),intent(in) :: object
    character(len=*),intent(in) :: name
    real,intent(out) :: values(:)
    if(name(:4)/='SCAT'.or.size(values)/=0) stop 95
  end subroutine
end module GANLIB

subroutine XABORT(message)
  implicit none
  character(len=*),intent(in) :: message
  write(6,'(A,A)') 'GATE_FIXTURE_REFUSED reason=',trim(message)
  flush(6)
  stop 17
end subroutine
'''


MANUFACTURED = r'''subroutine SPOF64(kpsys,iptrk,impx,ngeff,ngind,nreg,nmat,nun,mat,key,f2,s2,title)
  use GANLIB
  use SPOT_EQUATION_DIAGNOSTIC_MOD, only: equation_capture
  implicit none
  integer :: impx,ngeff,nreg,nmat,nun,ngind(ngeff),mat(nreg),key(nreg)
  type(c_ptr) :: kpsys(ngeff),iptrk
  double precision :: f2(nun,ngeff),s2(nun,ngeff)
  character(len=72) :: title
  integer :: j,g,r,i,z,n,mat1d(48),mat2(48,8),opposite(32)
  real :: vol1d(48),basis(8,1),du(32)
  double precision :: value,modal,weight(8),mass(1,1),total(1,1,48),scat(1,1,3,48)
  double precision :: radial(1,1,48),mn(32,3),dn(3,32),source(3,48,1)
  double precision :: cell(32,1,48),face(32,1,49)
  if(nun/=1800.or.nreg/=384.or.nmat/=24) stop 96
  vol1d=1.0; basis=1.0; weight=0.125d0; mass=1.0d0
  total=1.0d0; scat=0.0d0; radial=0.0d0
  mn=0.0d0; mn(:,1)=1.0d0; dn=0.0d0; dn(1,:)=1.0d0/32.0d0
  source=0.0d0; source(1,:,1)=1.0d0
  du(:16)=0.5; du(17:)=-0.5
  do n=1,16
    opposite(n)=n+16; opposite(n+16)=n
  enddo
  do z=1,48
    mat1d(z)=1+(z-1)/16
    do i=1,8
      mat2(z,i)=3*(i-1)+mat1d(z)
    enddo
  enddo
  do j=1,ngeff
    g=ngind(j)
    if(g<1.or.g>370.or.observed(g)/=0) stop 97
    observed(g)=1
    value=f2(1,j)
    if(g>=279.and.(stop_at==0.or.fixture_jt<stop_at)) &
      value=value*(0.875d0+dble(mod(g,3))/64.0d0)
    cell=value; face=value
    ! Reconstruct physical P0 in the original diagnostic/SPOF order. A
    ! repeated 32-term sum is not bit-identical to directly assigning value.
    modal=0.0d0
    do n=1,32
      modal=modal+dn(1,n)*cell(n,1,1)
    enddo
    expected_new(g)=dble(basis(1,1))*modal
    f2(:,j)=0.0d0
    do r=1,384
      f2(3*(r-1)+1,j)=dble(basis(1+(r-1)/48,1))*modal
    enddo
    if(omit_capture.and.fixture_jt==31.and.g==289) cycle
    call equation_capture(g,8,48,1,24,3,1,1,32,3,.false.,.false., &
      mat1d,vol1d,mat2,weight,basis,du,opposite,1.0d0,1.0d0, &
      mass,total,scat,radial,mn,dn,source,cell,face)
  enddo
end subroutine SPOF64

subroutine fixture_field(field,values)
  use iso_fortran_env, only: int64
  implicit none
  double precision,intent(in) :: field(1800,370),values(370)
  double precision :: expected
  integer :: g,k
  do g=1,370
    do k=1,1800
      expected=0.0d0
      if(k<=1152.and.mod(k-1,3)==0) expected=values(g)
      if(transfer(field(k,g),0_int64)/=transfer(expected,0_int64)) stop 98
    enddo
  enddo
end subroutine fixture_field

subroutine fixture_proposal(jt,old,new)
  use GANLIB
  use iso_fortran_env, only: int64
  implicit none
  integer,intent(in) :: jt
  double precision,intent(in) :: old(1800,370),new(1800,370)
  integer :: g
  call fixture_field(old,expected_old)
  call fixture_field(new,expected_new)
  write(6,'(A,I0,A)',advance='no') 'GATE_FIXTURE_PHYSICAL jt=',jt,' bits='
  do g=1,370
    write(6,'(Z16.16)',advance='no') transfer(new(1,g),0_int64)
  enddo
  write(6,*)
  flush(6)
end subroutine fixture_proposal

subroutine fixture_commit(jt,previous,committed,proposal)
  use GANLIB
  implicit none
  integer,intent(in) :: jt
  double precision,intent(in) :: previous(1800,370),committed(1800,370),proposal(1800,370)
  call fixture_field(committed,expected_new)
  call fixture_field(proposal,expected_new)
  ! Prefix cells freeze after their first unchanged sweep. Their old slot is
  ! already 1, so the full original old-field writeback is still checkable.
  call fixture_field(previous,expected_old)
  expected_old=expected_new
  write(6,'(A,I0)') 'GATE_FIXTURE_COMMIT jt=',jt
  flush(6)
end subroutine fixture_commit
'''

CALL_DISPATCH = '''      CALL FLUSP64(IPMACR,NPSYS,IPMACR,-10,NGRP,NMAT,NREG,
     & NUNKNO,MATCOD,VOL,KEYFLX,TITLE,3,B2,24,IMERG,DIFHET,
     & FLUX(1,1,2),FLUX(1,1,8),FLUX(1,1,7))
'''


def driver(raw, step):
    """Extract actual executable tokens, adding labelled fixture witnesses."""
    text = raw.decode('ascii'); step = step.decode('ascii')
    begin = fragment(text, '      DO 270 JT=1,MAXINR\n',
        '      FLUX(:NUNKNO,IGDEB:NGRP,7)=FLUX(:NUNKNO,IGDEB:NGRP,6)\n')
    begin = begin.replace('      DO 270 JT=1,MAXINR\n',
        '      DO 270 JT=1,MAXINR\n      FIXTURE_JT=JT\n      OBSERVED=0\n', 1)
    mask = recipe.parent.s.NPSYS_BUILD
    need(text.count(mask) == 1, 'actual NPSYS construction required')
    assertion = recipe.parent.s.DISPATCH_ASSERT
    if 'SPOT_IG_GATE' in text:
        assertion = assertion.replace('30', '60')
    need(text.count(assertion) == 1, 'actual active dispatch assertion required')
    error = fragment(text, '      EINN=0.0\n      ICHAR=ICHAR+1\n',
        '  280 CALL SPOT_PF_IT1_END(IT,JT)\n', include_stop=True)
    commit = ('      CALL FIXTURE_COMMIT(JT,FLUX(1,1,5),FLUX(1,1,6),\n'
              '     & FLUX(1,1,7))\n')
    need(error.count('  260 CONTINUE\n') == 1, 'actual complete reduction required')
    error = error.replace('  260 CONTINUE\n', '  260 CONTINUE\n'+commit)
    anchor = '*DECK FLUSP64\n'
    need(text.count(anchor) == 1, 'complete actual dispatcher required')
    dispatch = text.split(anchor)[1]
    need(dispatch.count('      CALL SPOF64(') == 1, 'single actual manufactured solve dispatch')
    solo = '        npsys=0; npsys(g)=g\n'
    restore = '  npsys=0\n  do g=279,ngrp\n    npsys(g)=g\n  enddo\n'
    need(step.count(solo) == step.count(restore) == 1, 'literal prefix mask tokens required')
    fixed = lambda value: ''.join('      '+line.strip()+'\n' for line in value.splitlines())
    first = ('      IF((IT.EQ.1).AND.(JT.EQ.1)) THEN\n'
        '      CALL SPOT_PF_STAGE(IT,JT,1)\n      DO G=1,278\n'+fixed(solo)+
        CALL_DISPATCH+'      ENDDO\n'+fixed(restore)+
        '      CALL SPOT_PF_STAGE(IT,JT,2)\n      ENDIF\n')
    prolog = '''      PROGRAM GATE_MANUFACTURED_WITNESS
      USE GANLIB
      IMPLICIT NONE
      INTEGER NGRP,NREG,NUNKNO,NMAT,NLIN,NFUNL
      PARAMETER(NGRP=370,NREG=384,NUNKNO=1800,NMAT=24)
      PARAMETER(NLIN=1,NFUNL=3)
      INTEGER IT,JT,IG,IGDEB,IGDEBO,G,IR,IND,ICHAR,ICTOT
      INTEGER INSB,ITYPEC,ITPIJ,ILEAK,NCPTM,NCTOT,MAXINR
      INTEGER ITERF,ITERF_LAST,IGDEB_LAST,IINR_STATE,IPRT,I,Z,L
      INTEGER NPSYS(370),MATCOD(384),KEYFLX(384,1,3),IMERG(24)
      REAL EPSINR,B2(4),VOL(384),DIFHET(24,370),ZMU
      DOUBLE PRECISION FLUX(1800,370,8),EINN,GINN,FINN
      DOUBLE PRECISION ERRDEB1,EINR_LAST
      LOGICAL LSCAL,LREBAL,CFLI,CEXE
      TYPE(C_PTR) IPMACR
      CHARACTER TITLE*72,SCENARIO*32,MESSIN*8
      CALL GET_COMMAND_ARGUMENT(1,SCENARIO)
      IF(SCENARIO.EQ.'natural1') STOP_AT=1
      IF(SCENARIO.EQ.'natural30') STOP_AT=30
      IF(SCENARIO.EQ.'natural31') STOP_AT=31
      IF(SCENARIO.EQ.'natural60') STOP_AT=60
      OMIT_CAPTURE=SCENARIO.EQ.'missing-capture31'
      IF(STOP_AT.EQ.0.AND..NOT.OMIT_CAPTURE.AND.
     & SCENARIO.NE.'cap') STOP 90
      IT=1
      IGDEB=1
      MAXINR=740
      EPSINR=5.0E-8
      ICHAR=0
      ICTOT=0
      INSB=1
      ITYPEC=3
      ITPIJ=1
      ILEAK=3
      NCPTM=3
      NCTOT=3
      IINR_STATE=0
      IPRT=0
      LSCAL=.FALSE.
      LREBAL=.FALSE.
      CFLI=.FALSE.
      CEXE=.FALSE.
      B2=0.0
      VOL=1.0
      DIFHET=0.0
      ZMU=1.0
      DO I=1,24
        IMERG(I)=I
      ENDDO
      FLUX=0.0D0
      DO I=1,8
        DO Z=1,48
          IR=(I-1)*48+Z
          MATCOD(IR)=3*(I-1)+1+(Z-1)/16
          DO L=1,3
            KEYFLX(IR,1,L)=L+3*(IR-1)
          ENDDO
          FLUX(KEYFLX(IR,1,1),:,4)=1.0D0
          FLUX(KEYFLX(IR,1,1),:,5)=1.0D0
          FLUX(KEYFLX(IR,1,1),:,6)=1.0D0
        ENDDO
      ENDDO
      IPMACR=C_NULL_PTR
      TITLE='manufactured updates only; transport not executed'
      WRITE(6,'(A)') 'GATE_FIXTURE transport_started=false'
      WRITE(6,'(A)') 'GATE_FIXTURE physics_qualified=false'
'''
    proposal = '''      CALL FIXTURE_PROPOSAL(JT,FLUX(1,1,6),FLUX(1,1,7))
      CALL SPOT_EQ_END(NUNKNO,NGRP,FLUX(1,1,7))
'''
    copies = ('      FLUX(:NUNKNO,IGDEB:NGRP,7)=FLUX(:NUNKNO,IGDEB:NGRP,6)\n'
              '      FLUX(:NUNKNO,IGDEB:NGRP,8)=FLUX(:NUNKNO,IGDEB:NGRP,4)\n')
    need(text.count(copies.splitlines(True)[0]) == 1, 'actual old/new copy required')
    epilog = '''      CALL XABORT('FIXTURE REACHED SECOND OUTER WORK')
 1080 FORMAT(I5,2E24.16,I5,E24.16)
 1082 FORMAT(E24.16)
      END
'''
    return (prolog+begin+copies+mask+first+assertion+CALL_DISPATCH+proposal+error+epilog).encode('ascii'), dispatch.encode('ascii')


def source_bundle(parent, gate):
    step = (HERE/'prefix_forward_step.f90').read_bytes()
    need(sha(step) == recipe.parent.s.PARENT_FILE_SHA256['prefix_forward_step.f90'],
         'pinned prefix helper required')
    result = {'ganlib.f90': GANLIB.encode('ascii'),
              'manufactured.f90': MANUFACTURED.encode('ascii'),
              'equation_kernel.f90': parent['src/equation_kernel.f90']}
    for tag, sources in (('parent', parent), ('gate', gate)):
        driver_bytes, dispatch = driver(sources[recipe.FLU], step)
        result[tag+'_driver.f'] = driver_bytes
        result[tag+'_dispatch.f'] = dispatch
        result[tag+'_diagnostic.f90'] = sources[recipe.DIAGNOSTIC]
        result[tag+'_kernel.f90'] = sources[recipe.KERNEL]
    need(result['parent_dispatch.f'] == result['gate_dispatch.f'], 'dispatcher must be byte-identical')
    need(sum(map(len, result.values())) <= SOURCE_LIMIT, 'fixture generated source bound')
    return result


PHYSICAL = re.compile(r'GATE_FIXTURE_PHYSICAL jt=([1-9][0-9]?) bits=([0-9A-F]{5920})\s*\Z')
COMMIT = re.compile(r'GATE_FIXTURE_COMMIT jt=([1-9][0-9]?)\Z')


def trace(output):
    need(type(output) is str, 'actual native stdout text required')
    rows, commits = [], []
    for line in output.splitlines():
        if line.startswith('GATE_FIXTURE_PHYSICAL'):
            match = PHYSICAL.fullmatch(line)
            need(match is not None, 'complete 370 group bit witness required')
            rows.append((int(match[1]), match[2]))
        elif line.startswith('GATE_FIXTURE_COMMIT'):
            match = COMMIT.fullmatch(line)
            need(match is not None, 'complete original commit witness required')
            commits.append(int(match[1]))
    need([row[0] for row in rows] == list(range(1, len(rows)+1)), 'sequential native physical witnesses')
    need(commits == list(range(1, len(commits)+1)), 'sequential original commits')
    need('GATE_FIXTURE transport_started=false' in output and
         'GATE_FIXTURE physics_qualified=false' in output, 'manufactured scope declarations')
    return rows, commits


def original_stream(output):
    return [line for line in output.splitlines()
            if line.startswith(('SPOT_EQUATION_V1 ', 'SPOT_PREFIX_FORWARD_V1 '))]


def validate_case(tag, scenario, count, reason, result, *, check=lambda: None):
    """Readers receive the native runner's stdout, never a fabricated stream."""
    import a1b2a3_gate_readback as readback
    import a1b2a3_prefix_forward_readback as parent_reader
    rows, commits = trace(result.stdout)
    need('FIXTURE REACHED SECOND OUTER WORK' not in result.stdout, 'first outer stop required')
    if reason == 'refusal':
        need(result.returncode == 17 and 'missing active group CAPTURE' in result.stdout,
             'missing real capture must refuse before gate')
        need(len(rows) == 31 and len(commits) == 30, 'capture refusal must precede JT31 reduction')
        # The original ERROR record correctly makes the strict reader refuse.
        # Replay only the literal stdout prefix before that actual error to
        # inventory the last completed gates, without inventing a terminal.
        marker = 'SPOT_EQUATION_V1 event=ERROR reason=missing active group CAPTURE'
        need(result.stdout.count(marker) == 1, 'actual diagnostic refusal record required')
        try:
            readback.read_stream(io.BytesIO(result.stdout.encode('ascii')),
                                 check=check, require_complete=False)
        except readback.Refusal:
            pass
        else:
            raise RuntimeError('strict reader must refuse the diagnostic ERROR')
        prefix = result.stdout[:result.stdout.index(marker)]
        observed = readback.read_stream(io.BytesIO(prefix.encode('ascii')),
                                        check=check, require_complete=False)
        need(len(observed['gates']) == 30 and observed['terminal'] is None,
             'no invented gate or terminal after incomplete capture')
    else:
        need(result.returncode == 0 and 'GATE_FIXTURE_REFUSED' not in result.stdout,
             'manufactured native fixture must exit normally')
        need(len(rows) == count and len(commits) == count - (tag == 'parent'),
             'all actual physical updates and original commits required')
        if tag == 'parent':
            need('SPOT_INNER_GATE_' not in result.stdout, 'parent cannot emit new protocol')
            observed = parent_reader.read_stream(io.BytesIO(result.stdout.encode('ascii')), check=check)
        else:
            observed = readback.read_stream(io.BytesIO(result.stdout.encode('ascii')), check=check)
            need(observed['terminal']['reason'] == reason and
                 observed['terminal']['jt'] == count, 'native terminal must match prescribed scenario')
            need(observed['finite_gate_qualified'], 'finite manufactured gate must qualify as a witness')
            need(all(row['loop_solved'] == 92 for row in observed['gates']), '92 actual loop captures')
            need(all(row['branch'] == 'continue' for row in observed['gates'][:-1]),
                 'no hidden natural pass before terminal')
            need(observed['actual_inner_passed'] == (reason == 'natural_inner'), 'real natural branch')
            need(observed['original_window_complete'] == (count >= 30), 'preserved old window extent')
    summary = {key: observed[key] for key in ('schema', 'status', 'terminal',
        'finite_gate_qualified', 'finite_gate_pass', 'actual_inner_passed',
        'original_window_complete', 'numerical_flags_clean', 'scientific_acceptance',
        'log_bytes', 'log_sha256', 'gate_bytes', 'combined_events') if key in observed}
    if 'gates' in observed:
        gates = observed['gates']
        summary.update(gate_count=len(gates), first_gate=gates[0] if gates else None,
                       last_gate=gates[-1] if gates else None)
    return dict(tag=tag, scenario=scenario, returncode=result.returncode,
        physical_sweeps=len(rows), original_commits=len(commits),
        stdout_bytes=len(result.stdout.encode('ascii')), stdout_sha256=sha(result.stdout.encode('ascii')),
        observation=summary), rows


def validate_case_bounded(tag, scenario, count, reason, result, *, read_check, read_boundary):
    """Parse in memory under cheap per-record limits and full boundary gates."""
    need(callable(read_check) and callable(read_boundary), 'explicit reader callbacks required')
    primary = None
    try:
        read_boundary(tag, scenario, 'before')
        return validate_case(tag, scenario, count, reason, result, check=read_check)
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            read_boundary(tag, scenario, 'after')
        except BaseException as error:
            if primary is None:
                raise
            # The owner records the boundary exception independently. Never
            # replace a parser's first failure with its final resource check.
            if hasattr(primary, 'add_note'):
                primary.add_note('Final reader boundary also refused: '+str(error))


def _work_size(work):
    total = 0
    for path in work.rglob('*'):
        need(not path.is_symlink(), 'fixture work symlink forbidden')
        if path.is_file():
            total += path.stat().st_size
    need(total <= WORK_LIMIT, 'fixture source/object/module/executable cap')
    return total


def run_suite(run, register, before_write, work, *, compiler, read_check, read_boundary):
    """Run only inside the owner's existing 300s/512MiB/one-thread envelope.

    ``run`` must enforce a 20s limit for each compiler/executable and persist
    real stdout/stderr evidence. Logs live outside ``work`` and remain fully
    charged by the owner; this function neither stores nor deletes them.
    """
    need(all(callable(f) for f in (run, register, before_write, read_check, read_boundary)),
         'bounded owner and detached reader callbacks required')
    work = Path(work)
    need(work.is_absolute() and work.is_dir() and not work.is_symlink() and
         not any(work.iterdir()), 'exclusive empty fixture work directory required')
    need(type(compiler) is str and Path(compiler).is_absolute() and '\x00' not in compiler,
         'explicit pinned compiler path required')
    parent, gate, pins = source_states()
    bundle = source_bundle(parent, gate)
    for name, raw in bundle.items():
        before_write(len(raw)); path = work/name
        with path.open('xb') as stream:
            stream.write(raw)
        register(path, role='manufactured-gate-fixture')
    compiled = []
    objects = {}
    for tag in ('parent', 'gate'):
        folder = work/tag; folder.mkdir()
        names = ('ganlib.f90', 'equation_kernel.f90', tag+'_kernel.f90',
                 tag+'_diagnostic.f90', 'manufactured.f90', tag+'_dispatch.f', tag+'_driver.f')
        tag_objects = []
        for name in names:
            # Each bounded command produces only one object. Distinct module
            # directories prevent a parent/gate .mod identity collision.
            output = folder/(name.rsplit('.', 1)[0]+'.o')
            argv = [compiler, *FLAGS, '-c', str(work/name), '-o', str(output)]
            result = run(argv, folder)
            need(result.returncode == 0 and output.is_file(), 'bounded fixture compilation failed')
            compiled.append(dict(argv=argv, object=str(output), size_bytes=output.stat().st_size))
            _work_size(work); tag_objects.append(output)
        executable = folder/'gate_fixture'
        argv = [compiler, *FLAGS, *map(str, tag_objects), '-o', str(executable)]
        result = run(argv, folder)
        need(result.returncode == 0 and executable.is_file(), 'bounded fixture link failed')
        compiled.append(dict(argv=argv, executable=str(executable), size_bytes=executable.stat().st_size))
        objects[tag] = executable; _work_size(work)
    cases = []; parent_rows = gate_rows = parent_old = gate_old = None
    for tag, scenario, count, reason in CASES:
        exe = objects[tag]
        result = run([str(exe), scenario], exe.parent, expected_success=reason != 'refusal')
        checked, rows = validate_case_bounded(tag, scenario, count, reason, result,
            read_check=read_check, read_boundary=read_boundary)
        cases.append(checked)
        if tag == 'parent':
            parent_rows, parent_old = rows, original_stream(result.stdout)
        elif scenario == 'cap':
            gate_rows, gate_old = rows, original_stream(result.stdout)
        _work_size(work)
    need(parent_rows == gate_rows[:30], 'first thirty physical arrays differ from parent')
    need(parent_old == gate_old, 'preserved original diagnostic streams differ from parent')
    return dict(schema=SCHEMA, status=STATUS, mode=recipe.ON, source_pins=pins,
        generated_sources={n: dict(size_bytes=len(v), sha256=sha(v)) for n,v in bundle.items()},
        commands=compiled, cases=cases, work_bytes=_work_size(work),
        tests=dict(declared=list(CHECKS), executed=list(CHECKS), count=len(CHECKS),
                   failures=0, errors=0, skipped=0),
        comparisons=dict(first_30_physical_bit_patterns_equal=True,
                         first_30_original_streams_byte_equal=True,
                         all_1800_by_370_field_elements_checked=True),
        compilation_executed=True, native_fixture_executed=True,
        transport_started=False, initialization_started=False, execution_admitted=False,
        physics_qualified=False, native_transport_equivalence_verified=False,
        limits=dict(child_seconds=20, host_seconds=300, rss_bytes=512*2**20, threads=1),
        scope='Manufactured P0/angular fields, literal diagnostics, dispatcher and original writeback/gate; no transport solve.')
