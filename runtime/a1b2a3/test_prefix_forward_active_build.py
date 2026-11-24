"""Offline activity-window regression from the actual derived Fortran.

The compiler fixture extracts the BEGIN call, NPSYS assignment, error/freeze
loop and complete FLUSP64 dispatcher from the candidate source.  GANLIB and
SPOF64 only record group selection; they never solve transport or a system.
Prescribed P0 updates reproduce the historical JT24/JT30 boundary crossings.
This establishes scheduling, not native numerical equivalence or convergence.
Compilation/execution require the owner's bounded callbacks; no subprocess
fallback is provided, and importing this module cannot compile anything.
"""
from __future__ import annotations

import ast
import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import prefix_forward_active_build as build
import prefix_forward_build as parent

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUN_COMMAND = None
REGISTER_SOURCE = None
BEFORE_WRITE = None
WORK_DIRECTORY = None
NATIVE_INPUTS = (ROOT / 'src/FLU2DR64.f', HERE / 'prefix_forward_step.f90')
MODE = 'first-forward-prefix-active-loop'
OLD_MODE = 'first-forward-prefix'


def source_states():
    old = parent.legacy()
    v1 = {name: old.derive_source(name, (ROOT / name).read_bytes())[0]
          for name in (parent.FLU, parent.SPOT)}
    forward = {name: parent.derive_source(name, raw, OLD_MODE)[0]
               for name, raw in v1.items()}
    active = {name: build.derive_source(name, raw, MODE)[0]
              for name, raw in forward.items()}
    disabled = {name: build.derive_source(name, raw, 'disabled')[0]
                for name, raw in v1.items()}
    return v1, forward, active, disabled


def between(text, start, stop, *, include_start=False, unique=True):
    """Extract literal source, rejecting changed/missing/duplicate anchors."""
    if unique and (text.count(start) != 1 or text.count(stop) != 1):
        raise RuntimeError('unique actual-source fixture anchors required')
    a = text.index(start)
    b = text.index(stop, a + len(start))
    return text[a if include_start else a + len(start):b]


def scheduler_fragments(raw, *, forward):
    text = raw.decode('ascii')
    begin = between(text, '      DO 270 JT=1,MAXINR\n',
                    '      FLUX(:NUNKNO,IGDEB:NGRP,7)=FLUX(:NUNKNO,IGDEB:NGRP,6)\n')
    mask = between(text, '      NPSYS(:NGRP)=0\n', '      JPSTR=C_NULL_PTR\n',
                   include_start=True, unique=False)
    expected_mask = ('      NPSYS(:NGRP)=0\n      DO 150 IG=IGDEB,NGRP\n'
                     '      NPSYS(IG)=IG\n  150 CONTINUE\n')
    if mask != expected_mask:
        raise RuntimeError('actual NPSYS construction differs')
    error = between(text, '      EINN=0.0\n      ICHAR=ICHAR+1\n',
                    '  260 CONTINUE\n', include_start=True) + '  260 CONTINUE\n'
    dispatch = text[text.index('*DECK FLUSP64\n') + len('*DECK FLUSP64\n'):]
    if dispatch.count('      SUBROUTINE FLUSP64(') != 1 or dispatch.count('      CALL SPOF64(') != 1:
        raise RuntimeError('complete actual FLUSP64 dispatcher required')
    assertions = ''
    if forward:
        assertions = between(text, parent.FORWARD, parent.DISPATCH_ANCHOR)
    elif 'SPOT_PF_' in text:
        raise RuntimeError('disabled fixture unexpectedly contains PF hooks')
    step = (HERE / 'prefix_forward_step.f90').read_text(encoding='ascii')
    solo = '        npsys=0; npsys(g)=g\n'
    restore = '  npsys=0\n  do g=279,ngrp\n    npsys(g)=g\n  enddo\n'
    if step.count(solo) != 1 or step.count(restore) != 1:
        raise RuntimeError('actual prefix-helper mask anchors differ')
    # Free-form indentation is converted only for inclusion in a fixed-form
    # driver.  Every executable token remains the actual helper's token.
    fixed_solo = ''.join('      ' + line.strip() + '\n' for line in solo.splitlines())
    fixed_restore = ''.join('      ' + line.strip() + '\n' for line in restore.splitlines())
    return dict(begin=begin, mask=mask, error=error, assertions=assertions,
                dispatch=dispatch, solo=fixed_solo, restore=fixed_restore)


STUB = r'''module GANLIB
  use iso_c_binding
  implicit none
  integer :: observed(370)=0,last_groups(370)=0,last_count=0
  integer :: begin_from=-1,begin_calls=0,configure_calls=0,spof_calls=0
contains
  function LCMGIL(object,index) result(value)
    type(c_ptr),intent(in) :: object
    integer,intent(in) :: index
    type(c_ptr) :: value
    value=c_null_ptr
  end function
end module

subroutine XABORT(message)
  use GANLIB
  implicit none
  character(len=*),intent(in) :: message
  write(*,'(A,I0,2A)') 'ACTIVE_SCHEDULE_REFUSED spof_calls=',spof_calls,' reason=',trim(message)
  flush(6)
  stop 17
end subroutine

subroutine SPOT_PF_CONFIGURE()
  use GANLIB
  implicit none
  configure_calls=configure_calls+1
end subroutine

subroutine SPOT_EQ_BEGIN(ipmacr,it,jt,ngrp,nreg,nun,nmat,nlin,nfunl,key,mat, &
    igdeb,insb,lscal,itypec,itpij,ileak,b2,ncptm,nctot,lrebal,old,fixed)
  use GANLIB
  implicit none
  type(c_ptr) :: ipmacr
  integer :: it,jt,ngrp,nreg,nun,nmat,nlin,nfunl,key(nreg,nlin,nfunl),mat(nreg)
  integer :: igdeb,insb,itypec,itpij,ileak,ncptm,nctot
  logical :: lscal,lrebal
  real :: b2
  real(8) :: old(nun,ngrp),fixed(nun,ngrp)
  begin_from=igdeb; begin_calls=begin_calls+1
end subroutine

subroutine SPOF64(kpsys,iptrk,impx,ngeff,ngind,nreg,nmat,nun,mat,key,f2,s2,title)
  use GANLIB
  implicit none
  integer :: impx,ngeff,nreg,nmat,nun,ngind(ngeff),mat(nreg),key(nreg)
  type(c_ptr) :: kpsys(ngeff),iptrk
  real(8) :: f2(nun,ngeff),s2(nun,ngeff)
  character(len=72) :: title
  integer :: i,g
  spof_calls=spof_calls+1; last_count=ngeff; last_groups=0
  do i=1,ngeff
    g=ngind(i)
    if(g<1.or.g>370) stop 81
    if(i>1) then
      if(ngind(i)<=ngind(i-1)) stop 82
    endif
    observed(g)=observed(g)+1; last_groups(i)=g
  enddo
end subroutine
'''


CALL_DISPATCH = '''      CALL FLUSP64(IPMACR,NPSYS,IPMACR,-10,NGRP,NMAT,NREG,
     & NUNKNO,MATCOD,VOL,KEYFLX,TITLE,3,B2,1,IMERG,DIFHET,
     & FLUX(1,1,2),FLUX(1,1,8),FLUX(1,1,7))
'''


def native_driver(raw, *, forward):
    parts = scheduler_fragments(raw, forward=forward)
    first_helper = ''
    if forward:
        # Prefix physical solves are represented solely as selection witnesses.
        # The actual full helper has separate manufactured dispatch tests.
        first_helper = ('      IF((IT.EQ.1).AND.(JT.EQ.1)) THEN\n'
                        '      DO G=1,278\n' + parts['solo'] + CALL_DISPATCH +
                        '      ENDDO\n' + parts['restore'] + '      ENDIF\n')
    prolog = '''      PROGRAM ACTIVITY_WITNESS
      USE GANLIB
      IMPLICIT NONE
      INTEGER NGRP,NREG,NUNKNO,NMAT,NLIN,NFUNL
      INTEGER IT,JT,FIRST,LAST,IG,IGDEB,IGDEBO,G,IR,IND,ICHAR,ICTOT
      INTEGER INSB,ITYPEC,ITPIJ,ILEAK,NCPTM,NCTOT
      INTEGER NPSYS(370),MATCOD(1),KEYFLX(1,1,1),IMERG(1)
      INTEGER ACTUAL,FIRST_SELECTED,LAST_SELECTED,LOOP_COUNT
      REAL EPSINR,B2(4),VOL(1),DIFHET(1,370)
      DOUBLE PRECISION FLUX(1,370,8),EINN,GINN,FINN,ERRDEB1
      LOGICAL LSCAL,LREBAL
      TYPE(C_PTR) IPMACR
      CHARACTER TITLE*72,SCENARIO*32
      CALL GET_COMMAND_ARGUMENT(1,SCENARIO)
      NGRP=370
      NREG=1
      NUNKNO=1
      NMAT=1
      NLIN=1
      NFUNL=1
      IT=1
      FIRST=1
      LAST=30
      IGDEB=1
      EPSINR=1.0E-6
      ICHAR=0
      ICTOT=0
      INSB=1
      ITYPEC=3
      ITPIJ=1
      ILEAK=3
      NCPTM=3
      NCTOT=3
      LSCAL=.FALSE.
      LREBAL=.FALSE.
      B2=0.0
      VOL=1.0
      DIFHET=0.0
      MATCOD=1
      KEYFLX=1
      IMERG=1
      IPMACR=C_NULL_PTR
      TITLE='manufactured activity only; no physical solves'
      IF(SCENARIO.EQ.'boundary31') THEN
         FIRST=31
         LAST=31
         IGDEB=280
      ELSEIF(SCENARIO.EQ.'boundaryouter') THEN
         IT=2
         FIRST=1
         LAST=1
         IGDEB=280
      ELSEIF(SCENARIO.EQ.'reset') THEN
         FIRST=2
         LAST=2
         IGDEB=371
      ELSEIF(SCENARIO.EQ.'bad-mask'.OR.
     &       SCENARIO.EQ.'wrong-map') THEN
         FIRST=2
         LAST=2
         IGDEB=279
      ELSEIF(SCENARIO.EQ.'bad-low') THEN
         FIRST=2
         LAST=2
         IGDEB=0
      ELSEIF(SCENARIO.EQ.'bad-high') THEN
         FIRST=2
         LAST=2
         IGDEB=372
      ELSEIF(SCENARIO.EQ.'bad-shape') THEN
         FIRST=2
         LAST=2
         NGRP=369
      ELSEIF(SCENARIO.EQ.'all-converged') THEN
         FIRST=2
         LAST=3
         IGDEB=279
      ENDIF
      DO JT=FIRST,LAST
      OBSERVED=0
      LAST_GROUPS=0
      LAST_COUNT=0
      BEGIN_FROM=-1
      BEGIN_CALLS=0
      FLUX=1.0D0
'''
    before_dispatch = '''      IF(SCENARIO.EQ.'bad-mask') NPSYS(289)=0
      IF(SCENARIO.EQ.'wrong-map') NPSYS(289)=290
'''
    after_dispatch = '''      IF(BEGIN_CALLS.NE.1) STOP 83
      ACTUAL=COUNT(OBSERVED.NE.0)
      IF(ACTUAL.NE.MAX(0,NGRP-BEGIN_FROM+1)) STOP 84
      DO G=1,370
        IF(G.GE.BEGIN_FROM) THEN
          IF(OBSERVED(G).NE.1) STOP 85
        ELSE
          IF(OBSERVED(G).NE.0) STOP 86
        ENDIF
      ENDDO
      LOOP_COUNT=COUNT(OBSERVED(279:370).NE.0)
      IF((SCENARIO.EQ.'strict').AND.(LOOP_COUNT.NE.92)) THEN
         WRITE(*,901) JT,LOOP_COUNT
         STOP 18
      ENDIF
      FIRST_SELECTED=0
      LAST_SELECTED=0
      IF(LAST_COUNT.GT.0) THEN
         FIRST_SELECTED=LAST_GROUPS(1)
         LAST_SELECTED=LAST_GROUPS(LAST_COUNT)
      ENDIF
      FLUX(:,:,7)=1.0D0
      FLUX(:,:,6)=1.125D0
      IF(JT.GE.2) FLUX(:,:278,6)=1.0D0
      IF(JT.GE.23) FLUX(:,279,6)=1.0D0
      IF(JT.GE.29) FLUX(:,280,6)=1.0D0
      IF(SCENARIO.EQ.'boundaryouter') FLUX(:,280,6)=1.0D0
      IF(SCENARIO.EQ.'all-converged') FLUX(:,:,6)=1.0D0
'''
    epilog = '''      WRITE(*,900) IT,JT,BEGIN_FROM,ACTUAL,LOOP_COUNT,
     & LAST_COUNT,FIRST_SELECTED,LAST_SELECTED,IGDEB
      ENDDO
      WRITE(*,'(A)') 'ACTIVITY_WITNESS transport_executed=false'
      WRITE(*,'(A)') 'ACTIVITY_WITNESS physical_qualified=false'
  900 FORMAT('TRACE ',9(I0,1X))
  901 FORMAT('ACTIVITY_CRITERION_REJECT jt=',I0,' loop=',I0)
      END
'''
    return (prolog + parts['begin'] + parts['mask'] + first_helper + before_dispatch +
            parts['assertions'] + CALL_DISPATCH + after_dispatch + parts['error'] + epilog,
            parts['dispatch'])


def traces(output):
    rows = []
    for line in output.splitlines():
        if line.startswith('TRACE '):
            values = tuple(map(int, line.split()[1:]))
            if len(values) != 9:
                raise AssertionError('malformed native scheduling trace')
            rows.append(values)
    return rows


class ActiveSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.v1, cls.forward, cls.active, cls.disabled = source_states()

    def test_disabled_recovers_exact_parent_disabled_source(self):
        self.assertEqual(self.disabled, self.v1)
        self.assertNotIn(b'SPOT_PF_', self.disabled[parent.FLU])

    def test_active_inverse_retains_every_original_parent_byte(self):
        for name, raw in self.forward.items():
            with self.subTest(name=name):
                recovered = build.reverse_active(name, self.active[name], MODE)
                self.assertEqual(recovered, raw)
                self.assertEqual(parent.reverse_forward(name, recovered, OLD_MODE), self.v1[name])
        self.assertEqual(self.active[parent.SPOT], self.forward[parent.SPOT])

    def test_activity_entry_precedes_actual_begin_and_rhs(self):
        text = self.active[parent.FLU].decode('ascii')
        sequence = ('      DO 270 JT=1,MAXINR\n', build.ENTRY_CAP,
                    parent.CONFIGURE, parent.BEGIN_ANCHOR,
                    '      FLUX(:NUNKNO,IGDEB:NGRP,7)=')
        positions = [text.index(value) for value in sequence]
        self.assertEqual(positions, sorted(positions))
        self.assertEqual(text.count(build.ENTRY_CAP), 1)

    def test_dispatch_assertion_checks_real_post_helper_mask(self):
        text = self.active[parent.FLU].decode('ascii')
        positions = [text.index(value) for value in
                     (parent.FORWARD, build.DISPATCH_ASSERT, parent.DISPATCH_ANCHOR)]
        self.assertEqual(positions, sorted(positions))
        self.assertEqual(text.count(build.DISPATCH_ASSERT), 1)
        self.assertIn('NPSYS(IG)', build.DISPATCH_ASSERT)

    def test_only_scheduler_blocks_differ_from_enabled_parent(self):
        text = self.active[parent.FLU].decode('ascii')
        restored = text.replace(build.ENTRY_CAP, '').replace(build.DISPATCH_ASSERT, '')
        restored = restored.replace(build.FREEZE_IF_NEW, build.FREEZE_IF_OLD)
        self.assertEqual(restored.encode('ascii'), self.forward[parent.FLU])
        self.assertEqual(text.count('CALL SPOT_EQ_BEGIN('), 1)
        self.assertEqual(text.count('CALL SPOT_EQ_END('), 1)
        self.assertEqual(text.count('CALL SPOT_PF_FORWARD('), 1)

    def test_new_fixed_form_lines_fit(self):
        for block in (build.ENTRY_CAP, build.DISPATCH_ASSERT, build.FREEZE_IF_NEW):
            self.assertTrue(all(len(line) <= 72 for line in block.splitlines()))

    def test_missing_duplicate_and_drifted_parent_anchors_are_rejected(self):
        raw = self.forward[parent.FLU]
        for anchor in (build.INNER_ANCHOR, build.FREEZE_IF_OLD, parent.DISPATCH_ANCHOR):
            for bad in (raw.replace(anchor.encode(), b''), raw + anchor.encode(),
                        raw.replace(anchor.encode(), (anchor + '* drift\n').encode())):
                with self.subTest(anchor=anchor, size=len(bad)), self.assertRaises(RuntimeError):
                    build.derive_source(parent.FLU, bad, MODE)

    def test_anchor_uniqueness_is_checked_beyond_the_input_hash(self):
        raw = self.forward[parent.FLU]
        for anchor in (build.INNER_ANCHOR, build.FREEZE_IF_OLD, parent.DISPATCH_ANCHOR):
            for bad in (raw.replace(anchor.encode(), b''), raw + anchor.encode()):
                pins = dict(build.PARENT_SHA256[MODE], **{parent.FLU: hashlib.sha256(bad).hexdigest()})
                with self.subTest(anchor=anchor), mock.patch.dict(build.PARENT_SHA256, {MODE: pins}):
                    with self.assertRaisesRegex(RuntimeError, 'nonunique active-loop anchor'):
                        build.derive_source(parent.FLU, bad, MODE)

    def test_wrong_types_modes_and_source_are_rejected(self):
        for mode in (None, True, 1, [], {}, OLD_MODE, 'FIRST-FORWARD-PREFIX-ACTIVE-LOOP'):
            with self.subTest(mode=mode), self.assertRaises(RuntimeError):
                build.derive_source(parent.FLU, self.forward[parent.FLU], mode)
        with self.assertRaises(RuntimeError):
            build.derive_source('src/OTHER.f', b'', MODE)
        with self.assertRaises(RuntimeError):
            build.derive_source(parent.FLU, self.forward[parent.FLU].decode(), MODE)

    def test_double_application_and_tampered_inverse_are_rejected(self):
        raw = self.active[parent.FLU]
        with self.assertRaises(RuntimeError):
            build.derive_source(parent.FLU, raw, MODE)
        for bad in (raw.replace(build.ENTRY_CAP.encode(), b''),
                    raw + build.DISPATCH_ASSERT.encode(),
                    raw.replace(build.FREEZE_IF_NEW.encode(), build.FREEZE_IF_OLD.encode()),
                    raw + b'* unrelated drift\n'):
            with self.subTest(size=len(bad)), self.assertRaises(RuntimeError):
                build.reverse_active(parent.FLU, bad, MODE)

    def test_fixture_uses_actual_complete_dispatch_and_error_loop(self):
        parts = scheduler_fragments(self.active[parent.FLU], forward=True)
        self.assertIn('NGIND(JJ)=IG', parts['dispatch'])
        self.assertIn('KPSYS(JJ)=LCMGIL(JPSYS,NPSYS(IG))', parts['dispatch'])
        self.assertIn('GINN=GINN/FINN', parts['error'])
        self.assertIn('FLUX(:NUNKNO,IG,6)=FLUX(:NUNKNO,IG,7)', parts['error'])
        self.assertEqual(parts['assertions'], build.DISPATCH_ASSERT)
        self.assertEqual(parts['dispatch'], scheduler_fragments(
            self.forward[parent.FLU], forward=True)['dispatch'])

    def test_fixture_rejects_dispatch_or_mask_extraction_drift(self):
        raw = self.active[parent.FLU]
        for bad in (raw.replace(b'      NPSYS(IG)=IG\n', b'      NPSYS(IG)=IG+1\n', 1),
                    raw.replace(b'*DECK FLUSP64\n', b'*DECK CHANGED\n')):
            with self.subTest(size=len(bad)), self.assertRaises((RuntimeError, ValueError)):
                scheduler_fragments(bad, forward=True)

    def test_manifest_preserves_nonflu_source_rows_and_all_other_changed_bytes(self):
        old_manifest, old_changed, _ = parent.source_plan(OLD_MODE)
        new_manifest, new_changed, _ = build.source_plan(MODE)
        old_rows = {row['path']: row for row in old_manifest['sources']}
        new_rows = {row['path']: row for row in new_manifest['sources']}
        self.assertEqual(set(old_rows), set(new_rows))
        self.assertEqual(set(old_changed), set(new_changed))
        for path in old_rows:
            if path != parent.FLU:
                self.assertEqual(old_rows[path], new_rows[path])
        for path in old_changed:
            if path != parent.FLU:
                self.assertEqual(old_changed[path], new_changed[path])
        self.assertEqual(new_changed[parent.FLU], self.active[parent.FLU])
        self.assertEqual(new_rows[parent.FLU]['sha256'], hashlib.sha256(self.active[parent.FLU]).hexdigest())

    def test_builder_has_no_process_export_or_write_entrypoint(self):
        source = Path(build.__file__).read_text()
        tree = ast.parse(source)
        imports = {name.name for node in ast.walk(tree) if isinstance(node, ast.Import) for name in node.names}
        self.assertFalse(imports & {'subprocess', 'os', 'signal', 'shutil'})
        self.assertNotIn('write_bytes', source)
        self.assertNotIn('write_text', source)
        self.assertNotIn('subprocess', source)

    def test_protocol_explicitly_limits_activity_and_does_not_grant_execution(self):
        value = build.protocol(MODE)
        self.assertEqual(value['active_window']['outer'], 1)
        self.assertEqual(value['active_window']['inner_first'], 1)
        self.assertEqual(value['active_window']['inner_last'], 30)
        self.assertEqual(value['active_window']['loop_solve_count_per_completed_sweep'], 92)
        self.assertEqual(value['future_attempts_authorized'], 0)
        self.assertEqual((value['host_seconds'], value['rss_bytes'], value['threads']),
                         (300, 512 * 2**20, 1))
        self.assertFalse(value['stop_is_physical_convergence'])
        self.assertTrue(value['native_behavior_unverified'])
        for key in ('execution_admitted', 'physics_qualified', 'transport_executed',
                    'compilation_executed', 'native_equivalence_verified'):
            self.assertFalse(build.QUALIFICATION[key])


class ActiveNativeScheduleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not all(callable(value) for value in (RUN_COMMAND, REGISTER_SOURCE, BEFORE_WRITE)):
            raise RuntimeError('bounded compiler/registration callbacks are mandatory')
        cls.tmp = tempfile.TemporaryDirectory(prefix='prefix-active-schedule-', dir=WORK_DIRECTORY)
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.directory = Path(cls.tmp.name)
        cls.v1, cls.forward, cls.active, cls.disabled = source_states()
        cls.executables = {}
        for tag, source, enabled in (('old', cls.forward[parent.FLU], True),
                                     ('active', cls.active[parent.FLU], True),
                                     ('disabled', cls.disabled[parent.FLU], False)):
            folder = cls.directory / tag
            folder.mkdir()
            driver, dispatch = native_driver(source, forward=enabled)
            for name, text in (('recording_stubs.f90', STUB), ('schedule.f', driver), ('dispatch.f', dispatch)):
                path = folder / name
                BEFORE_WRITE(len(text.encode('ascii')))
                path.write_text(text, encoding='ascii')
                REGISTER_SOURCE(path, role='manufactured-active-schedule')
            executable = folder / 'schedule_witness'
            RUN_COMMAND([os.environ['FC'], '-O0', '-g0', '-ffp-contract=off', '-fno-fast-math',
                         '-fcheck=all', str(folder / 'recording_stubs.f90'),
                         str(folder / 'schedule.f'), str(folder / 'dispatch.f'), '-o', str(executable)], folder)
            cls.executables[tag] = executable

    def accepted(self, tag, scenario='normal'):
        exe = self.executables[tag]
        result = RUN_COMMAND([str(exe), scenario], exe.parent)
        self.assertEqual(result.returncode, 0)
        self.assertIn('ACTIVITY_WITNESS transport_executed=false', result.stdout)
        self.assertIn('ACTIVITY_WITNESS physical_qualified=false', result.stdout)
        self.assertNotIn('ACTIVE_SCHEDULE_REFUSED', result.stdout)
        rows = traces(result.stdout)
        self.assertTrue(rows)
        return rows

    def test_actual_old_scheduler_reproduces_jt24_and_jt30_freezing(self):
        rows = self.accepted('old')
        self.assertEqual(len(rows), 30)
        self.assertEqual(rows[0][2:8], (1, 370, 92, 92, 279, 370))
        self.assertEqual(rows[2][2:8], (279, 92, 92, 92, 279, 370))
        self.assertEqual(rows[22][2:8], (279, 92, 92, 92, 279, 370))
        self.assertEqual(rows[23][2:8], (280, 91, 91, 91, 280, 370))
        self.assertEqual(rows[29][2:8], (281, 90, 90, 90, 281, 370))

    def test_all_thirty_rounds_keep_all_92_loop_groups_selected_once(self):
        rows = self.accepted('active')
        self.assertEqual([r[1] for r in rows], list(range(1, 31)))
        for row in rows:
            with self.subTest(jt=row[1]):
                self.assertEqual(row[4], 92)
                self.assertLessEqual(row[2], 279)
                self.assertLessEqual(row[8], 279)
                self.assertEqual(row[7], 370)
        self.assertEqual(rows[0][2:8], (1, 370, 92, 92, 279, 370))
        self.assertEqual(rows[1][2:8], (1, 370, 92, 370, 1, 370))
        self.assertTrue(all(row[2:8] == (279, 92, 92, 92, 279, 370) for row in rows[2:]))
        self.assertEqual(sum(row[4] for row in rows), 2760)

    def test_fixed_92_group_condition_rejects_original_and_accepts_candidate(self):
        old = self.executables['old']
        result = RUN_COMMAND([str(old), 'strict'], old.parent, expected_success=False)
        self.assertEqual(result.returncode, 18)
        self.assertIn('ACTIVITY_CRITERION_REJECT jt=24 loop=91', result.stdout)
        self.assertEqual([r[1] for r in traces(result.stdout)], list(range(1, 24)))
        self.assertNotIn('ACTIVITY_WITNESS transport_executed=false', result.stdout)
        rows = self.accepted('active', 'strict')
        self.assertEqual([row[1] for row in rows], list(range(1, 31)))
        self.assertEqual(sum(row[4] for row in rows), 2760)

    def test_begin_range_matches_full_actual_ngind_capture_union(self):
        for tag in ('old', 'active', 'disabled'):
            for row in self.accepted(tag):
                with self.subTest(tag=tag, jt=row[1]):
                    self.assertEqual(row[3], 371 - row[2])
                    self.assertEqual(row[4], 371 - max(279, row[2]))

    def test_jt31_is_unmodified_parent_behavior(self):
        expected = [(1, 31, 280, 91, 91, 91, 280, 370, 281)]
        self.assertEqual(self.accepted('old', 'boundary31'), expected)
        self.assertEqual(self.accepted('active', 'boundary31'), expected)

    def test_it2_is_unmodified_parent_behavior(self):
        expected = [(2, 1, 280, 91, 91, 91, 280, 370, 281)]
        self.assertEqual(self.accepted('old', 'boundaryouter'), expected)
        self.assertEqual(self.accepted('active', 'boundaryouter'), expected)

    def test_disabled_preserves_native_freeze_and_no_first_helper(self):
        rows = self.accepted('disabled')
        self.assertEqual(rows[0][2:8], (1, 370, 92, 370, 1, 370))
        self.assertEqual(rows[23][2:8], (280, 91, 91, 91, 280, 370))
        self.assertEqual(rows[29][2:8], (281, 90, 90, 90, 281, 370))

    def test_entry_cap_restores_loop_before_begin_and_source_work(self):
        self.assertEqual(self.accepted('active', 'reset'), [(1, 2, 279, 92, 92, 92, 279, 370, 279)])
        self.assertEqual(self.accepted('old', 'reset'), [(1, 2, 371, 0, 0, 0, 0, 0, 371)])

    def test_even_all_small_updates_do_not_freeze_loop_during_window(self):
        rows = self.accepted('active', 'all-converged')
        self.assertEqual([r[1] for r in rows], [2, 3])
        self.assertTrue(all(r[2:9] == (279, 92, 92, 92, 279, 370, 279) for r in rows))
        # The fixture deliberately does not test the solver's natural-exit
        # policy; it invokes two schedule entries to exercise the mask rule.

    def test_bad_activity_or_mask_is_refused_before_any_spof(self):
        exe = self.executables['active']
        for scenario in ('bad-low', 'bad-high', 'bad-shape', 'bad-mask', 'wrong-map'):
            with self.subTest(scenario=scenario):
                result = RUN_COMMAND([str(exe), scenario], exe.parent, expected_success=False)
                self.assertEqual(result.returncode, 17)
                self.assertIn('ACTIVE_SCHEDULE_REFUSED spof_calls=0', result.stdout)
                self.assertNotIn('TRACE ', result.stdout)
                self.assertNotIn('ACTIVITY_WITNESS transport_executed=false', result.stdout)


class FrozenReadbackTests(unittest.TestCase):
    def test_original_actual_failure_still_rejected_without_rule_change(self):
        # A saved native log is read, never replayed through Dragon.  Its pin
        # anchors the regression to the actual failed experiment, not a model.
        import a1b2a3_prefix_forward_readback as readback
        path = ROOT / 'validation/artifacts/a1b2a3-prefix-forward-test-20261031/axial.log'
        expected = '4c594f5c540524df1e928fd46b119b8c3bfa86752622f45ed1b02cdbd2d2cb06'
        digest = hashlib.sha256()
        with path.open('rb') as stream:
            for chunk in iter(lambda: stream.read(65536), b''):
                digest.update(chunk)
        self.assertEqual(digest.hexdigest(), expected)
        with path.open('rb') as stream:
            with self.assertRaisesRegex(readback.Refusal, 'loop freeze during forward window'):
                readback.read_stream(stream)


if __name__ == '__main__':
    unittest.main()
