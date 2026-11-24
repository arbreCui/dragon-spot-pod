"""Pure source recipe for a witnessed original inner gate, capped at JT60.

No files are exported and no compiler, probe, initialization or transport is
started. The frozen active candidate remains a separate, unchanged identity.
"""
from __future__ import annotations

import copy
import hashlib
from pathlib import Path

import prefix_forward_active_recipe as parent

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ON = 'first-forward-prefix-active-gate60'
MODES = ('disabled', ON)
PARENT_MODES = {'disabled': 'disabled', ON: parent.ON}
FLU = 'src/FLU2DR64.f'
DIAGNOSTIC = 'src/equation_diagnostic.f90'
KERNEL = 'src/prefix_forward_kernel.f90'
SELECTED = (FLU, DIAGNOSTIC, KERNEL)
SCHEMA = 'SPOT_PREFIX_FORWARD_GATE_RECIPE_V1'
DERIVATION_SCHEMA = 'SPOT_PREFIX_FORWARD_GATE_SOURCE_DERIVATION_V1'
PROTOCOL_SCHEMA = 'SPOT_PREFIX_FORWARD_GATE_PROTOCOL_V1'
STATUS = 'PASS_SOURCE_RECIPE_ONLY_NOT_ADMITTED'
FIELD = 'prefix_forward_gate_derivation'
PARENT_FIELD = 'historical_parent_prefix_forward_active_derivation'
STREAM = 'SPOT_INNER_GATE_V1'
LIMITS = dict(parent.s.LIMITS)
QUALIFICATION = dict(parent.s.QUALIFICATION, numeric_equivalence_claimed=False,
    real_inner_gate_witness_compiled=False, real_inner_gate_witness_executed=False)
TOOLS = parent.TOOLS
canonical = parent.canonical
closure_jobs = parent.closure_jobs
need = parent.need
PARENT_FILES = {
    'prefix_forward_active_build.py': '7c232aebc2c8414eb736552c1d00bb98c098774b52fca78c6246fa8b5da93503',
    'prefix_forward_active_recipe.py': '770c711149a0a086505bed3454f87c82bee65f43f124727ed2b39dd8243f6a34',
    'prefix_forward_kernel.f90': '550b9c8ba146db4d20f9192ccee26b2db358eb1baed1686bdba97db1ef17b273',
    'prefix_forward_diagnostic.f90': '2beccf8a5968567312269d869c9742576ecb9c7d1d5b83b4a46b793594e9c130',
}
PARENT_SOURCE_SHA = {
    FLU: 'ea29218841177d4fa6dc7af6f9fab442cf6939988f07caf991959843aac77298',
    DIAGNOSTIC: PARENT_FILES['prefix_forward_diagnostic.f90'],
    KERNEL: PARENT_FILES['prefix_forward_kernel.f90'],
}
GATE_INTS = ('seq', 'it', 'jt', 'active_before', 'active_after', 'groups',
    'loop_solved', 'zero_zero', 'zero_nonzero', 'nonfinite_ratio',
    'nonfinite_einn', 'relative_argmax_group', 'update_argmax_group',
    'flux_argmax_group', 'state', 'maxinr')
GATE_REALS = ('epsilon_actual', 'einn', 'max_group_relative_update',
    'update_inf', 'flux_inf', 'whole_active_relative_update')
STOP_INTS = ('seq', 'it', 'jt', 'gates', 'window_complete',
    'inner_passed', 'scientific_admitted')

WITNESS_STATE = '''  integer, save :: gate_sequence=0,gate_bytes=0,gate_count=0,gate_before=0
  integer, save :: gate_groups=0,gate_ratios=0,gate_zero_zero=0,gate_zero_nonzero=0
  integer, save :: gate_nonfinite=0,gate_finite=0,gate_relative_arg=0
  integer, save :: gate_update_arg=0,gate_flux_arg=0,gate_last_state=0
  double precision, save :: gate_max_relative=-1.0d0,gate_update=0.0d0,gate_flux=0.0d0
  logical, save :: gate_last_pass=.false.,gate_stopped=.false.
  integer, parameter :: GATE_MAX_BYTES=128*1024,GATE_MAX_EVENTS=64
  public :: inner_gate_begin,inner_gate_group,inner_gate_ratio,inner_gate_finish
'''

WITNESS = '''  ! The following scalar witness observes original values and branches.
  ! It never substitutes an epsilon, divides for the original solver, or
  ! changes the original GINN/FINN division and EINN maximum.
  subroutine gate_emit(line)
    character(len=*),intent(in) :: line
    call require(gate_sequence<GATE_MAX_EVENTS-1.and. &
      gate_bytes+len_trim(line)+1+512<=GATE_MAX_BYTES,'inner gate trace bound')
    call require(sequence+pf_sequence+gate_sequence<MAX_EVENTS-1.and. &
      byte_count+pf_bytes+gate_bytes+len_trim(line)+1+512<=MAX_BYTES,'combined trace bound')
    gate_sequence=gate_sequence+1; gate_bytes=gate_bytes+len_trim(line)+1
    write(6,'(A)') trim(line)
    flush(6)
  end subroutine

  subroutine inner_gate_begin(it,jt,first,groups)
    integer,intent(in) :: it,jt,first,groups
    call require(forward_state%enabled.and.ready.and..not.in_sweep,'inner gate lifecycle')
    call require(it==1.and.it==current_it.and.jt==current_jt.and.jt==gate_count+1.and. &
      jt>=1.and.jt<=60.and.end_count==jt.and.begin_count==jt,'inner gate original clock')
    call require(groups==NG.and.first==start_group.and.first>=1.and.first<=279, &
      'inner gate active range')
    call require(all(seen(first:NG)).and.all(seen(279:NG)),'inner gate actual capture coverage')
    gate_before=first; gate_groups=0; gate_ratios=0; gate_zero_zero=0; gate_zero_nonzero=0
    gate_nonfinite=0; gate_finite=0; gate_relative_arg=0
    gate_update_arg=0; gate_flux_arg=0
    gate_max_relative=-1.0d0; gate_update=0.0d0; gate_flux=0.0d0
  end subroutine

  subroutine inner_gate_group(it,jt,g,delta,denominator)
    integer,intent(in) :: it,jt,g
    double precision,intent(in) :: delta,denominator
    call require(it==current_it.and.jt==current_jt.and.g==gate_before+gate_groups.and. &
      g>=gate_before.and.g<=NG.and.gate_ratios==gate_groups,'inner gate original group order')
    call require(ieee_is_finite(delta).and.ieee_is_finite(denominator).and. &
      delta>=0.0d0.and.denominator>=0.0d0,'inner gate original numerator or denominator')
    gate_groups=gate_groups+1
    if(denominator==0.0d0) then
      if(delta==0.0d0) then
        gate_zero_zero=gate_zero_zero+1
      else
        gate_zero_nonzero=gate_zero_nonzero+1
      endif
    endif
    if(gate_groups==1.or.delta>gate_update) then
      gate_update=delta; gate_update_arg=g
    endif
    if(gate_groups==1.or.denominator>gate_flux) then
      gate_flux=denominator; gate_flux_arg=g
    endif
  end subroutine

  subroutine inner_gate_ratio(it,jt,g,original_ratio)
    integer,intent(in) :: it,jt,g
    double precision,intent(in) :: original_ratio
    call require(it==current_it.and.jt==current_jt.and.g==gate_before+gate_ratios.and. &
      gate_groups==gate_ratios+1,'inner gate actual division order')
    gate_ratios=gate_ratios+1
    if(ieee_is_finite(original_ratio)) then
      if(gate_finite==0.or.original_ratio>gate_max_relative) then
        gate_max_relative=original_ratio; gate_relative_arg=g
      endif
      gate_finite=gate_finite+1
    else
      gate_nonfinite=gate_nonfinite+1
    endif
  end subroutine

  subroutine inner_gate_finish(it,jt,first,after,groups,maxinr,state,einn,epsilon,passed)
    integer,intent(in) :: it,jt,first,after,groups,maxinr,state
    double precision,intent(in) :: einn,epsilon
    logical,intent(in) :: passed
    integer :: nonfinite_einn
    double precision :: reported_einn,whole
    character(len=2048) :: line
    character(len=8) :: branch
    call require(it==current_it.and.jt==current_jt.and.it==1.and.jt==gate_count+1.and. &
      .not.in_sweep.and.end_count==jt.and.begin_count==jt,'inner gate completed sweep')
    call require(first==gate_before.and.after>=first.and.after<=279.and.groups==NG.and. &
      gate_groups==NG-first+1.and.gate_ratios==gate_groups.and.maxinr>=60, &
      'inner gate complete original reduction')
    call require(all(seen(279:NG)).and.count(seen(279:NG))==92,'inner gate 92 actual loop solves')
    call require(ieee_is_finite(epsilon).and.epsilon>0.0d0,'inner gate actual epsilon')
    call require(passed.eqv.(einn<epsilon),'inner gate actual branch mismatch')
    call require(state==merge(1,0,passed),'inner gate original convergence state')
    reported_einn=einn; nonfinite_einn=0
    if(.not.ieee_is_finite(einn)) then
      reported_einn=-1.0d0; nonfinite_einn=1
    endif
    whole=ratio(gate_update,gate_flux)
    branch='continue'
    if(passed) branch='pass'
    gate_count=gate_count+1; gate_last_pass=passed; gate_last_state=state
    write(line,'(A,16(A,I0),6(A,ES24.16E3),A,A)') 'SPOT_INNER_GATE_V1 event=GATE', &
      ' seq=',gate_sequence+1,' it=',it,' jt=',jt,' active_before=',first,' active_after=',after, &
      ' groups=',gate_groups,' loop_solved=',count(seen(279:NG)), &
      ' zero_zero=',gate_zero_zero,' zero_nonzero=',gate_zero_nonzero, &
      ' nonfinite_ratio=',gate_nonfinite,' nonfinite_einn=',nonfinite_einn, &
      ' relative_argmax_group=',gate_relative_arg,' update_argmax_group=',gate_update_arg, &
      ' flux_argmax_group=',gate_flux_arg,' state=',state,' maxinr=',maxinr, &
      ' epsilon_actual=',epsilon,' einn=',reported_einn,' max_group_relative_update=',gate_max_relative, &
      ' update_inf=',gate_update,' flux_inf=',gate_flux,' whole_active_relative_update=',whole, &
      ' branch=',trim(branch)
    call gate_emit(line)
    if(jt==60.and..not.passed) then
      call inner_gate_stop(it,jt,'cap')
      stop 0
    endif
  end subroutine

  subroutine inner_gate_stop(it,jt,reason)
    integer,intent(in) :: it,jt
    character(len=*),intent(in) :: reason
    character(len=512) :: line
    call require(.not.gate_stopped.and.it==1.and.jt==gate_count.and.jt==current_jt.and. &
      .not.in_sweep.and.end_count==jt,'inner gate single completed terminal')
    call require((reason=='natural_inner'.and.gate_last_pass.and.gate_last_state==1).or. &
      (reason=='cap'.and.jt==60.and..not.gate_last_pass.and.gate_last_state==0), &
      'inner gate terminal must follow original branch')
    write(line,'(A,7(A,I0),A,A)') 'SPOT_INNER_GATE_V1 event=STOP', &
      ' seq=',gate_sequence+1,' it=',it,' jt=',jt,' gates=',gate_count, &
      ' window_complete=',merge(1,0,jt==60),' inner_passed=',merge(1,0,gate_last_pass), &
      ' scientific_admitted=',0,' reason=',trim(reason)
    call gate_emit(line)
    gate_stopped=.true.
  end subroutine

'''

WRAPPERS = '''
! Candidate-only hooks observe the original reduction and its actual branch.
subroutine SPOT_IG_BEGIN(it,jt,first,groups)
  use SPOT_EQUATION_DIAGNOSTIC_MOD, only: inner_gate_begin
  implicit none
  integer,intent(in) :: it,jt,first,groups
  call inner_gate_begin(it,jt,first,groups)
end subroutine

subroutine SPOT_IG_GROUP(it,jt,g,delta,denominator)
  use SPOT_EQUATION_DIAGNOSTIC_MOD, only: inner_gate_group
  implicit none
  integer,intent(in) :: it,jt,g
  double precision,intent(in) :: delta,denominator
  call inner_gate_group(it,jt,g,delta,denominator)
end subroutine

subroutine SPOT_IG_RATIO(it,jt,g,original_ratio)
  use SPOT_EQUATION_DIAGNOSTIC_MOD, only: inner_gate_ratio
  implicit none
  integer,intent(in) :: it,jt,g
  double precision,intent(in) :: original_ratio
  call inner_gate_ratio(it,jt,g,original_ratio)
end subroutine

subroutine SPOT_IG_GATE(it,jt,first,after,groups,maxinr,state,einn,epsilon,passed)
  use SPOT_EQUATION_DIAGNOSTIC_MOD, only: inner_gate_finish
  implicit none
  integer,intent(in) :: it,jt,first,after,groups,maxinr,state
  double precision,intent(in) :: einn,epsilon
  logical,intent(in) :: passed
  call inner_gate_finish(it,jt,first,after,groups,maxinr,state,einn,epsilon,passed)
end subroutine
'''

OLD_NATURAL = '''  subroutine forward_it1_end(it,jt)
    integer,intent(in) :: it,jt
    integer :: info
    character(len=512) :: line
    if(.not.forward_state%enabled) return
    call PF_IT1_END_STATE(forward_state,it,jt,info)
    if(info/=0.or.in_sweep.or.end_count/=begin_count.or.end_count/=jt) &
      call forward_fail('invalid_or_incomplete_outer_end')
    if(jt>=30) call forward_fail('window_stop_was_bypassed')
    write(line,'(A,3(A,I0),A)') 'SPOT_PREFIX_FORWARD_V1 event=EARLY_NATURAL_END', &
      ' seq=',pf_sequence+1,' it=',it,' jt=',jt, &
      ' window_complete=0 scientific_admitted=0 reason=natural_IT1_exit'
    call forward_emit(line)
    stop 0
  end subroutine
'''
NEW_NATURAL = '''  subroutine forward_it1_end(it,jt)
    integer,intent(in) :: it,jt
    integer :: info
    character(len=512) :: line
    if(.not.forward_state%enabled) return
    call PF_IT1_END_STATE(forward_state,it,jt,info)
    if(info/=0.or.in_sweep.or.end_count/=begin_count.or.end_count/=jt) &
      call forward_fail('invalid_or_incomplete_outer_end')
    if(jt<30) then
      write(line,'(A,3(A,I0),A)') 'SPOT_PREFIX_FORWARD_V1 event=EARLY_NATURAL_END', &
        ' seq=',pf_sequence+1,' it=',it,' jt=',jt, &
        ' window_complete=0 scientific_admitted=0 reason=natural_IT1_exit'
      call forward_emit(line)
    endif
    call inner_gate_stop(it,jt,'natural_inner')
    stop 0
  end subroutine
'''


def sha_bytes(raw):
    return hashlib.sha256(raw).hexdigest()


def mode(value):
    need(type(value) is str and value in MODES, 'explicit gate candidate mode required')
    return value


def protocol(control='disabled'):
    mode(control)
    return dict(schema=PROTOCOL_SCHEMA, mode=control, enabled=control == ON,
        parent_mode=PARENT_MODES[control], original_inner_gate='EINN < EPSINR',
        epsilon='DBLE(original REAL EPSINR), no replacement tolerance',
        original_division_and_maximum_unchanged=True,
        active_window=dict(outer=1, inner_first=1, inner_last=60,
            active_from_maximum=279, actual_loop_solves_per_completed_sweep=92),
        original_checkpoints=[1, 10, 20, 30], original_streams_end_at=30,
        original_streams_through_30_preserved=True,
        post30_original_diagnostic_state_and_calculation_retained=True,
        original_jt30_stop_removed=control == ON, natural_branch_suppressed=False,
        window_cap_after_original_gate=True, second_outer_iteration_forbidden=True,
        stream=STREAM, gate_integer_fields=list(GATE_INTS), gate_real_fields=list(GATE_REALS),
        gate_branches=['pass', 'continue'], stop_integer_fields=list(STOP_INTS),
        stop_reasons=['natural_inner', 'cap'], window_complete='jt == 60',
        nonfinite_einn_sentinel=-1.0, no_finite_ratio_sentinel=-1.0,
        no_finite_ratio_argmax=0, whole_zero_zero=0.0, whole_nonzero_over_zero=-1.0,
        zero_and_nonfinite_counters_do_not_change_original_branch=True,
        scalar_byte_cap=128*1024, scalar_event_cap=64,
        combined_byte_cap=4*1024*1024, combined_event_cap=4096,
        scientific_admission_granted=False, **LIMITS)


def replacements(name):
    """Unique, reversible edits; the actual floating-point gate is retained."""
    if name == FLU:
        edits = [(block, block.replace('30', '60')) for block in
                 (parent.s.ENTRY_CAP, parent.s.DISPATCH_ASSERT, parent.s.FREEZE_IF_NEW)]
        edits.extend([
            ('      IGDEBO=IGDEB\n      DO 260 IG=IGDEBO,NGRP\n',
             '      IGDEBO=IGDEB\n      CALL SPOT_IG_BEGIN(IT,JT,IGDEBO,NGRP)\n      DO 260 IG=IGDEBO,NGRP\n'),
            ('      GINN=GINN/FINN\n'+parent.s.FREEZE_IF_NEW.replace('30', '60'),
             '      CALL SPOT_IG_GROUP(IT,JT,IG,GINN,FINN)\n'
             '      GINN=GINN/FINN\n      CALL SPOT_IG_RATIO(IT,JT,IG,GINN)\n'+parent.s.FREEZE_IF_NEW.replace('30', '60')),
            ('         IINR_STATE=1\n         GOTO 280\n',
             '         IINR_STATE=1\n'
             '         CALL SPOT_IG_GATE(IT,JT,IGDEBO,IGDEB,NGRP,MAXINR,\n'
             '     &    IINR_STATE,EINN,DBLE(EPSINR),.TRUE.)\n         GOTO 280\n'),
            ('      ENDIF\n*     FLU2DR64 is restricted to SPOT TYPE-K.',
             '      ENDIF\n'
             '      CALL SPOT_IG_GATE(IT,JT,IGDEBO,IGDEB,NGRP,MAXINR,\n'
             '     & IINR_STATE,EINN,DBLE(EPSINR),.FALSE.)\n'
             '*     FLU2DR64 is restricted to SPOT TYPE-K.'),
        ])
        return edits
    if name == KERNEL:
        return [(old, old.replace('jt>30', 'jt>60')) for old in (
            '    if(it/=1.or.jt<1.or.jt>30) return\n',
            '    if(it/=1.or.it/=s%it.or.jt/=s%jt.or.jt<1.or.jt>30) return\n')]
    need(name == DIAGNOSTIC, 'selected gate source required')
    emit = '''  subroutine emit(line)
    character(len=*),intent(in) :: line
    character(len=256) :: terminal
'''
    forward_guard = '    if(.not.forward_state%enabled.or..not.diagnostics_enabled) return\n'
    window = '''        call forward_emit(line)
        stop 0
      endif
      diagnostics_enabled=.false.
'''
    end_wrapper = '''subroutine SPOT_PF_IT1_END(it,jt)
  use SPOT_EQUATION_DIAGNOSTIC_MOD, only: forward_it1_end
  implicit none
  integer,intent(in) :: it,jt
  call forward_it1_end(it,jt)
end subroutine
'''
    return [
        ('  public :: forward_configure,forward_stage,forward_it1_end\n',
         WITNESS_STATE+'  public :: forward_configure,forward_stage,forward_it1_end\n'),
        (emit, emit+'    if(current_jt>30) return\n'),
        (forward_guard, forward_guard+'    if(current_jt>30) return\n'),
        (OLD_NATURAL, NEW_NATURAL),
        ('    if(forward_state%enabled.and.(it/=1.or.jt<1.or.jt>30)) &\n',
         '    if(forward_state%enabled.and.(it/=1.or.jt<1.or.jt>60)) &\n'),
        ('    if(it>1.or.jt>30) then\n', '    if(it>1.or.jt>60) then\n'),
        (window, '''        call forward_emit(line)
      endif
      if(.not.forward_state%enabled) diagnostics_enabled=.false.
'''),
        ('  subroutine full_equation_snapshot()\n', WITNESS+'  subroutine full_equation_snapshot()\n'),
        (end_wrapper, end_wrapper+WRAPPERS),
    ]


def _replace(text, before, after):
    need(text.count(before) == 1, 'unique gate source anchor required')
    return text.replace(before, after)


def reverse_gate(name, derived, control=ON):
    mode(control)
    need(control == ON and name in SELECTED and type(derived) is bytes,
         'enabled selected gate source bytes required')
    text = derived.decode('ascii')
    if name == DIAGNOSTIC:
        for before, after in (
            ('sequence+pf_sequence>=MAX_EVENTS-1', 'sequence+pf_sequence+gate_sequence>=MAX_EVENTS-1'),
            ('byte_count+pf_bytes+len_trim(line)+1+256', 'byte_count+pf_bytes+gate_bytes+len_trim(line)+1+256')):
            need(text.count(after) == 2, 'both original stream budgets must include new scalar evidence')
            text = text.replace(after, before)
    for before, after in reversed(replacements(name)):
        text = _replace(text, after, before)
    raw = text.encode('ascii')
    need(sha_bytes(raw) == PARENT_SOURCE_SHA[name], 'exact frozen active source inverse required')
    return raw


def derive_source(name, original, control=ON):
    mode(control)
    need(control == ON and name in SELECTED and type(original) is bytes,
         'enabled selected parent source bytes required')
    need(sha_bytes(original) == PARENT_SOURCE_SHA[name], 'pinned active source required')
    text = original.decode('ascii')
    for before, after in replacements(name):
        if name == FLU:
            need(all(len(line) <= 72 for line in after.splitlines()), 'new fixed-form width')
        text = _replace(text, before, after)
    if name == DIAGNOSTIC:
        for before, after in (
            ('sequence+pf_sequence>=MAX_EVENTS-1', 'sequence+pf_sequence+gate_sequence>=MAX_EVENTS-1'),
            ('byte_count+pf_bytes+len_trim(line)+1+256', 'byte_count+pf_bytes+gate_bytes+len_trim(line)+1+256')):
            need(text.count(before) == 2, 'both original stream budget anchors required')
            text = text.replace(before, after)
    raw = text.encode('ascii')
    need(reverse_gate(name, raw, control) == original, 'exact gate inverse failed')
    return raw, dict(parent_sha256=sha_bytes(original), derived_sha256=sha_bytes(raw),
        inverse_exact_parent=True, original_gate_expression_changed=False,
        compilation_executed=False, numerical_equivalence_claimed=False)


def _parent_pins():
    # Reuse the historical read-only stable pin implementation, not a builder.
    historical = parent.s.parent().legacy()
    pins = {name: historical.pin(HERE/name) for name in PARENT_FILES}
    need(all(p['sha256'] == PARENT_FILES[n] for n, p in pins.items()), 'frozen parent implementation drift')
    return historical, pins


def source_plan(control='disabled'):
    mode(control)
    historical, pins = _parent_pins()
    manifest, changed, _ = parent.s.source_plan(PARENT_MODES[control])
    manifest, changed = copy.deepcopy(manifest), dict(changed)
    before_rows = copy.deepcopy(manifest['sources'])
    proof = {}
    if control == ON:
        for name in SELECTED:
            changed[name], proof[name] = derive_source(name, changed[name], control)
            rows = [r for r in manifest['sources'] if r['path'] == name]
            need(len(rows) == 1, 'unique selected gate manifest source required')
            rows[0].update(size_bytes=len(changed[name]), sha256=sha_bytes(changed[name]))
    need(len(before_rows) == len(manifest['sources']), 'no new native source allowed')
    for before, after in zip(before_rows, manifest['sources']):
        if control == 'disabled' or before['path'] not in SELECTED:
            need(before == after, 'unselected source row changed')
    manifest['summary'].update(source_rows=len(manifest['sources']),
        unique_source_files=len({r['path'] for r in manifest['sources']}),
        source_bytes_counting_rows=sum(r['size_bytes'] for r in manifest['sources']),
        base_source_rows=sum(r['role'] == 'base_src' for r in manifest['sources']))
    manifest[PARENT_FIELD] = manifest.pop('prefix_forward_active_derivation')
    manifest[FIELD] = dict(schema=DERIVATION_SCHEMA, builder=historical.pin(Path(__file__)),
        parent_source_closure=pins, proof=proof, protocol=protocol(control), qualification=QUALIFICATION)
    need(all(historical.pin(HERE/n) == p for n, p in pins.items()), 'parent changed during derivation')
    return manifest, changed, proof


def topology(manifest, changed, control):
    mode(control)
    need(type(manifest) is dict and type(changed) is dict and
         'prefix_forward_active_derivation' not in manifest, 'new and historical identities cannot coexist')
    derivation = manifest.get(FIELD, {})
    need(derivation.get('schema') == DERIVATION_SCHEMA and
         derivation.get('protocol') == protocol(control) and
         derivation.get('qualification') == QUALIFICATION, 'exact unadmitted gate identity required')
    if control == ON:
        need(set(derivation.get('proof', {})) == set(SELECTED), 'complete three-source gate inverse required')
        for name in SELECTED:
            original = reverse_gate(name, changed[name], control)
            expected, proof = derive_source(name, original, control)
            need(expected == changed[name] and derivation['proof'][name] == proof,
                 'actual gate source bytes and complete inverse proof differ')
    else:
        need(derivation.get('proof') == {}, 'disabled candidate cannot carry active edits')
    view = dict(manifest)
    view['prefix_forward_active_derivation'] = view.pop(PARENT_FIELD)
    return parent.topology(view, changed, PARENT_MODES[control])


def plan(tools, build, python, control='disabled'):
    """Describe all actual dependency and compilation jobs; execute none."""
    build = parent.old.context(tools, build, python)
    manifest, changed, _ = source_plan(control)
    graph = topology(manifest, changed, control)
    jobs = parent.old.j
    order = [str(build/'source'/name) for name in graph['overlay_order']]
    compilation = jobs.compilation_jobs(manifest, tools, build, order, python)
    need(len(compilation) == 80, 'unchanged complete native compilation count required')
    return dict(schema=SCHEMA, status=STATUS, mode=control, protocol=protocol(control),
        source_manifest_sha256=sha_bytes(canonical(manifest)), source_summary=manifest['summary'],
        topology=graph, gc_policy=dict(jobs.GC_POLICY), metadata_jobs=jobs.metadata_jobs(tools, build),
        compilation_jobs=compilation,
        runtime_steps=[dict(runtime=name, dependency_job=jobs.dependency_job(tools, build, i),
            conditional_rebind=[0, 1], after_rebind=closure_jobs(tools, build, i,
                str(build/'runtime'/name)+':\n')) for i, name in enumerate(jobs.RUNTIME_ORDER)],
        command_counts=dict(metadata=9, compilation_link_locate=80, dependency_inspection=7,
            signing_verification=14, conditional_rebinding=[0, 7], complete_range=[110, 117], actual_executed=0),
        limits=dict(LIMITS, complete_process_tree=True, compiler_jobs=1), clock='shared 300s',
        execution_admitted=False, compilation_executed=False, transport_started=False,
        resource_admitted=False, identity_binding_created=False)
