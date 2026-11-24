"""Pure reversible JT80 recipe with one full, directly evaluated terminal snapshot.

The parent gate60 implementation and all old V1 output remain immutable. This
module describes source bytes and jobs only; it never exports or runs them.
"""
from __future__ import annotations
import copy
from pathlib import Path

import prefix_forward_gate_recipe as parent

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ON = 'first-forward-prefix-active-terminal80'
MODES = ('disabled', ON)
PARENT_MODES = {'disabled': 'disabled', ON: parent.ON}
FLU, DIAGNOSTIC, KERNEL = parent.FLU, parent.DIAGNOSTIC, parent.KERNEL
SELECTED = parent.SELECTED
SCHEMA = 'SPOT_PREFIX_FORWARD_TERMINAL_RECIPE_V1'
DERIVATION_SCHEMA = 'SPOT_PREFIX_FORWARD_TERMINAL_SOURCE_DERIVATION_V1'
PROTOCOL_SCHEMA = 'SPOT_PREFIX_FORWARD_TERMINAL_PROTOCOL_V1'
STATUS = 'PASS_SOURCE_RECIPE_ONLY_NOT_ADMITTED'
FIELD = 'prefix_forward_terminal_derivation'
PARENT_FIELD = 'historical_parent_prefix_forward_gate_derivation'
STREAM = 'SPOT_TERMINAL_V1'
BEGIN_FIELDS = ('event', 'seq', 'it', 'jt', 'active_from', 'groups', 'blocks')
END_FIELDS = ('event', 'seq', 'it', 'jt', 'groups', 'blocks', 'records', 'scientific_admitted')
EVENTS = ('BEGIN', 'EQUATION_GROUP', 'FORWARD_GROUP', 'EQUATION_BLOCK', 'FORWARD_BLOCK', 'END')
NEW_REAL_FIELDS = ('mixed_equation_residual_inf', 'mixed_equation_residual_L1',
                   'dual_residual_identity_gap_inf')
LIMITS = dict(parent.LIMITS)
QUALIFICATION = dict(parent.QUALIFICATION, terminal_snapshot_compiled=False,
    terminal_snapshot_executed=False, native_equivalence_claimed=False)
TOOLS, canonical, closure_jobs = parent.TOOLS, parent.canonical, parent.closure_jobs
need, sha_bytes = parent.need, parent.sha_bytes
PARENT_FILES = {'prefix_forward_gate_recipe.py':
    '54c1a582397070e8c25c88b73ff7f2b5f7a6d80f04e49df0c676e15ea6eb3e47'}
PARENT_SOURCE_SHA = {
    FLU: 'b262878757640177543bb9cd3bc0c03c72f01336917a23dbcc94ed326a606d20',
    DIAGNOSTIC: 'c59ad5edd1cac473514a5a0b103b9a18a1e1477afbed848db8e8aac747c42e59',
    KERNEL: 'c88d7cb2b6c45ff46f207284e56efd573994d0dc2e382a9b3511800d51587ee4',
}

TERMINAL_STATE = '''  integer,save :: terminal_sequence=0,terminal_bytes=0
  logical,save :: terminal_active=.false.,terminal_done=.false.
  integer,parameter :: TERMINAL_EVENTS=748
'''

TERMINAL_ROUTINES = '''  subroutine terminal_emit(line)
    character(len=*),intent(in) :: line
    call require(terminal_active.and..not.terminal_done,'terminal emission lifecycle')
    call require(terminal_sequence<TERMINAL_EVENTS,'terminal event count')
    call require(sequence+pf_sequence+gate_sequence+terminal_sequence<MAX_EVENTS-1.and. &
      byte_count+pf_bytes+gate_bytes+terminal_bytes+len_trim(line)+1+512<=MAX_BYTES,'terminal combined trace bound')
    terminal_sequence=terminal_sequence+1
    terminal_bytes=terminal_bytes+len_trim(line)+1
    write(6,'(A)') trim(line)
    flush(6)
  end subroutine

  subroutine terminal_route(line,family)
    character(len=*),intent(in) :: line,family
    integer :: event_at,seq_at,it_at
    character(len=16) :: event
    character(len=4096) :: routed
    event_at=index(line,' event=')+7
    seq_at=index(line,' seq='); it_at=index(line,' it=')
    call require(event_at>7.and.seq_at>event_at.and.it_at>seq_at,'terminal old record layout')
    event=trim(line(event_at:seq_at-1))
    call require(event=='GROUP'.or.event=='BLOCK','terminal record kind')
    call require(family=='EQUATION'.or.family=='FORWARD','terminal record family')
    write(routed,'(A,A,A,A,A,I0,A)') 'SPOT_TERMINAL_V1 event=',trim(family),'_',trim(event), &
      ' seq=',terminal_sequence+1,trim(line(it_at:))
    call terminal_emit(routed)
  end subroutine

  subroutine terminal_snapshot(it,jt)
    integer,intent(in) :: it,jt
    character(len=512) :: line
    call require(.not.terminal_active.and..not.terminal_done.and.terminal_sequence==0, &
      'one terminal snapshot only')
    call require(forward_state%enabled.and.diagnostics_enabled.and.ready.and..not.in_sweep.and. &
      it==1.and.it==current_it.and.jt==current_jt.and.jt==gate_count.and. &
      begin_count==jt.and.end_count==jt.and.jt>=1.and.jt<=80,'terminal completed sweep')
    call require(start_group>=1.and.start_group<=279.and.all(seen(start_group:NG)).and. &
      all(seen(279:NG)),'terminal actual solved range')
    terminal_active=.true.
    write(line,'(A,6(A,I0))') 'SPOT_TERMINAL_V1 event=BEGIN', &
      ' seq=',terminal_sequence+1,' it=',it,' jt=',jt,' active_from=',start_group,' groups=',NG,' blocks=',3
    call terminal_emit(line)
    call full_equation_snapshot()
    call require(terminal_sequence==TERMINAL_EVENTS-1,'terminal all groups and blocks required')
    write(line,'(A,7(A,I0))') 'SPOT_TERMINAL_V1 event=END', &
      ' seq=',terminal_sequence+1,' it=',it,' jt=',jt,' groups=',NG,' blocks=',3, &
      ' records=',TERMINAL_EVENTS,' scientific_admitted=',0
    call terminal_emit(line)
    terminal_active=.false.; terminal_done=.true.
  end subroutine

'''

KERNEL_ROUTINE = '''  pure subroutine PF_TERMINAL_ROW(q,snew,smix,dx,mixed,identity,info)
    double precision,intent(in) :: q,snew,smix,dx
    double precision,intent(out) :: mixed,identity
    integer,intent(out) :: info
    mixed=0.0d0; identity=0.0d0; info=1
    if(.not.all(ieee_is_finite([q,snew,smix,dx]))) return
    ! Both signed equations are evaluated at this row. No norm subtraction.
    mixed=q+smix-dx
    identity=(q+snew-dx)-mixed-(snew-smix)
    info=2
    if(.not.all(ieee_is_finite([mixed,identity]))) return
    info=0
  end subroutine
'''

ROW_ACCUMULATION = '''            if(terminal_active) then
              call PF_TERMINAL_ROW(qr,snr,pf_row(10),dx(n,1,z),pf_mixed,pf_dual,pf_info)
              call require(pf_info==0,'terminal nonfinite direct dual residual')
              pf_stats(13,g)=max(pf_stats(13,g),abs(pf_mixed))
              pf_stats(14,g)=pf_stats(14,g)+abs(pf_mixed)
              pf_stats(15,g)=max(pf_stats(15,g),abs(pf_dual))
            endif
'''


def mode(value):
    need(type(value) is str and value in MODES, 'explicit terminal candidate mode required')
    return value


def protocol(control='disabled'):
    mode(control)
    return dict(schema=PROTOCOL_SCHEMA, mode=control, enabled=control == ON,
        parent_mode=PARENT_MODES[control], stream=STREAM, events=list(EVENTS),
        begin_fields=list(BEGIN_FIELDS), end_fields=list(END_FIELDS),
        forward_added_real_fields=list(NEW_REAL_FIELDS), terminal_event_count=748,
        order='BEGIN,(EQUATION_GROUP,FORWARD_GROUP)*370,(EQUATION_BLOCK,FORWARD_BLOCK)*3,END,gate_STOP',
        group_order=[1,370], block_order=[[1,370],[1,278],[279,370]],
        global_terminal_sequence=[1,748], snapshot_once_before_stop=True,
        early_natural_order='GATE,old_EARLY_NATURAL_END,terminal_BEGIN,...,terminal_END,STOP when jt<30',
        terminal_recomputed_equations=True, direct_mixed_equation='q+S_mix-Dx',
        direct_dual_identity='(q+S_new-Dx)-(q+S_mix-Dx)-(S_new-S_mix)',
        norm_subtraction_forbidden=True, original_pf_dual_row_unchanged=True,
        terminal_only_added_arithmetic=True, frozen_actual_solve_fields_remain_minus_one=True,
        terminal_original_and_mixed_residuals_valid_for_frozen_prefix=True,
        active_window=dict(outer=1,inner_first=1,inner_last=80,active_from_maximum=279,
            actual_loop_solves_per_completed_sweep=92),
        original_checkpoints=[1,10,20,30], original_streams_end_at=30,
        original_streams_through_30_preserved=True, original_sequence_counters_unchanged=True,
        original_division_and_maximum_unchanged=True, natural_branch_suppressed=False,
        epsilon='DBLE(original REAL EPSINR), no replacement tolerance',
        stop_reasons=['natural_inner','cap'], window_complete='jt == 80',
        window_cap_after_original_gate=True, second_outer_iteration_forbidden=True,
        gate_stream=parent.STREAM, scalar_byte_cap=128*1024, scalar_event_cap=84,
        combined_byte_cap=4*1024*1024, combined_event_cap=4096,
        maximum_complete_event_count=3138+80+748+1,
        scientific_admission_granted=False, **LIMITS)


def _replace(text, before, after):
    need(text.count(before) == 1, 'unique terminal source anchor required')
    return text.replace(before, after)


def _forward_routine(kind):
    """The unchanged parent format is the exact inverse anchor, not a serializer."""
    path=HERE/'prefix_forward_diagnostic.f90'
    raw=path.read_bytes()
    need(sha_bytes(raw)==parent.PARENT_FILES[path.name], 'frozen forward diagnostic format drift')
    text=raw.decode('ascii')
    marker='  subroutine forward_'+kind+'_line('
    need(text.count(marker)==1, 'unique frozen forward format')
    start=text.index(marker);end=text.index('  end subroutine\n',start)+len('  end subroutine\n')
    before=text[start:end]
    write_at=before.index('    write(line,');call_at=before.index('    call forward_emit(line)')
    terminal=before[write_at:call_at]
    need(terminal.count('12(A,ES24.16E3)')==1, 'twelve unchanged ordinary forward scalars')
    terminal=terminal.replace('12(A,ES24.16E3)', '15(A,ES24.16E3)')
    tail="      ' reference=first_prefix_new_other_old old_assembly_gate=0'\n"
    terminal=_replace(terminal,tail,
        "      ' mixed_equation_residual_inf=',v(13),' mixed_equation_residual_L1=',v(14), &\n"
        "      ' dual_residual_identity_gap_inf=',v(15), &\n"+tail)
    branch='    if(terminal_active) then\n'+''.join('  '+line+'\n' for line in terminal.splitlines())
    branch+='      call forward_emit(line)\n      return\n    endif\n'
    after=before.replace('double precision,intent(in) :: v(12)', 'double precision,intent(in) :: v(15)')
    after=_replace(after,'    write(line,',branch+'    write(line,')
    return before,after


def replacements(name):
    if name==FLU:
        return [(block.replace('30','60'),block.replace('30','80')) for block in
                (parent.parent.s.ENTRY_CAP,parent.parent.s.DISPATCH_ASSERT,parent.parent.s.FREEZE_IF_NEW)]
    if name==KERNEL:
        return [
            ('    if(it/=1.or.jt<1.or.jt>60) return\n','    if(it/=1.or.jt<1.or.jt>80) return\n'),
            ('    if(it/=1.or.it/=s%it.or.jt/=s%jt.or.jt<1.or.jt>60) return\n',
             '    if(it/=1.or.it/=s%it.or.jt/=s%jt.or.jt<1.or.jt>80) return\n'),
            ('  public :: PF_EDGE_VALID,PF_SOURCE_TERM,PF_DUAL_ROW\n',
             '  public :: PF_EDGE_VALID,PF_SOURCE_TERM,PF_DUAL_ROW\n  public :: PF_TERMINAL_ROW\n'),
            ('end module SPOT_PREFIX_FORWARD_KERNEL_MOD\n',KERNEL_ROUTINE+'end module SPOT_PREFIX_FORWARD_KERNEL_MOD\n'),
        ]
    need(name==DIAGNOSTIC, 'one of the three selected sources required')
    emit='''  subroutine emit(line)
    character(len=*),intent(in) :: line
    character(len=256) :: terminal
'''
    forward=emit.replace('subroutine emit','subroutine forward_emit')
    old_stop="    write(line,'(A,7(A,I0),A,A)') 'SPOT_INNER_GATE_V1 event=STOP', &\n"
    edits=[
        ('  integer, parameter :: GATE_MAX_BYTES=128*1024,GATE_MAX_EVENTS=64\n',
         TERMINAL_STATE+'  integer, parameter :: GATE_MAX_BYTES=128*1024,GATE_MAX_EVENTS=84\n'),
        (emit,emit+"    if(terminal_active) then\n      call terminal_route(line,'EQUATION')\n      return\n    endif\n"),
        (forward,forward+"    if(terminal_active) then\n      call terminal_route(line,'FORWARD')\n      return\n    endif\n"),
        ('    if(forward_state%enabled.and.(it/=1.or.jt<1.or.jt>60)) &\n',
         '    if(forward_state%enabled.and.(it/=1.or.jt<1.or.jt>80)) &\n'),
        ('    if(it>1.or.jt>60) then\n','    if(it>1.or.jt>80) then\n'),
        ('      jt>=1.and.jt<=60.and.end_count==jt.and.begin_count==jt,',
         '      jt>=1.and.jt<=80.and.end_count==jt.and.begin_count==jt,'),
        ('gate_groups==NG-first+1.and.gate_ratios==gate_groups.and.maxinr>=60,',
         'gate_groups==NG-first+1.and.gate_ratios==gate_groups.and.maxinr>=80,'),
        ('    if(jt==60.and..not.passed) then\n','    if(jt==80.and..not.passed) then\n'),
        ("(reason=='cap'.and.jt==60.and..not.gate_last_pass.and.gate_last_state==0)",
         "(reason=='cap'.and.jt==80.and..not.gate_last_pass.and.gate_last_state==0)"),
        ("' window_complete=',merge(1,0,jt==60)","' window_complete=',merge(1,0,jt==80)"),
        (old_stop,'    call terminal_snapshot(it,jt)\n'+old_stop),
        ('  subroutine full_equation_snapshot()\n',TERMINAL_ROUTINES+'  subroutine full_equation_snapshot()\n'),
        ('pf_row(10),pf_stats(12,NG),pf_v(12)\n',
         'pf_row(10),pf_stats(15,NG),pf_v(15)\n    double precision :: pf_mixed,pf_dual\n'),
        ('            pf_stats(12,g)=pf_stats(12,g)+abs(pf_row(2))\n',
         '            pf_stats(12,g)=pf_stats(12,g)+abs(pf_row(2))\n'+ROW_ACCUMULATION),
        ('      if(current_jt==1) initial_scale(g)=cold_rhs_inf(g)\n',
         '      if(current_jt==1.and..not.terminal_active) initial_scale(g)=cold_rhs_inf(g)\n'),
        ('        pf_v(12)=sum(pf_stats(12,slo:shi),mask=seen(slo:shi))\n',
         '        pf_v(12)=sum(pf_stats(12,slo:shi),mask=seen(slo:shi))\n'
         '        if(terminal_active) pf_v(14)=sum(pf_stats(14,slo:shi))\n'),
        _forward_routine('group'),_forward_routine('block'),
    ]
    return edits


def _budgets(text,reverse=False):
    edits=(
        ('sequence+pf_sequence+gate_sequence>=MAX_EVENTS-1',
         'sequence+pf_sequence+gate_sequence+terminal_sequence>=MAX_EVENTS-1',2),
        ('byte_count+pf_bytes+gate_bytes+len_trim(line)+1+256',
         'byte_count+pf_bytes+gate_bytes+terminal_bytes+len_trim(line)+1+256',2),
        ('sequence+pf_sequence+gate_sequence<MAX_EVENTS-1.and.',
         'sequence+pf_sequence+gate_sequence+terminal_sequence<MAX_EVENTS-1.and.',1),
        ('byte_count+pf_bytes+gate_bytes+len_trim(line)+1+512<=MAX_BYTES',
         'byte_count+pf_bytes+gate_bytes+terminal_bytes+len_trim(line)+1+512<=MAX_BYTES',1),
    )
    # New terminal_emit already has the complete bound. Restrict edits to the
    # prefix preceding its declaration so its own checks stay untouched.
    split=text.index('  subroutine terminal_emit(line)\n')
    head,tail=text[:split],text[split:]
    for before,after,count in edits:
        old,new=(after,before) if reverse else (before,after)
        need(head.count(old)==count,'complete old/new stream accounting anchors')
        head=head.replace(old,new)
    return head+tail


def reverse_terminal(name,derived,control=ON):
    mode(control)
    need(control==ON and name in SELECTED and type(derived) is bytes,'selected enabled terminal bytes')
    text=derived.decode('ascii')
    if name==DIAGNOSTIC:text=_budgets(text,True)
    for before,after in reversed(replacements(name)):text=_replace(text,after,before)
    raw=text.encode('ascii')
    need(sha_bytes(raw)==PARENT_SOURCE_SHA[name],'exact frozen gate60 inverse required')
    return raw


def derive_source(name,original,control=ON):
    mode(control)
    need(control==ON and name in SELECTED and type(original) is bytes,'selected enabled gate60 source')
    need(sha_bytes(original)==PARENT_SOURCE_SHA[name],'pinned gate60 bytes required')
    text=original.decode('ascii')
    for before,after in replacements(name):
        if name==FLU:need(all(len(line)<=72 for line in after.splitlines()),'fixed-form width')
        text=_replace(text,before,after)
    if name==DIAGNOSTIC:text=_budgets(text)
    raw=text.encode('ascii')
    need(reverse_terminal(name,raw)==original,'exact terminal source inverse')
    return raw,dict(parent_sha256=sha_bytes(original),derived_sha256=sha_bytes(raw),
        inverse_exact_parent=True,original_gate_expression_changed=False,
        compilation_executed=False,numerical_equivalence_claimed=False)


def _parent_pins():
    historical=parent.parent.s.parent().legacy()
    pins={name:historical.pin(HERE/name) for name in PARENT_FILES}
    need(all(p['sha256']==PARENT_FILES[name] for name,p in pins.items()),'frozen gate recipe drift')
    return historical,pins


def _summary(manifest):
    rows=manifest['sources']
    manifest['summary'].update(source_rows=len(rows),unique_source_files=len({r['path'] for r in rows}),
        source_bytes_counting_rows=sum(r['size_bytes'] for r in rows),base_source_rows=sum(r['role']=='base_src' for r in rows))


def source_plan(control='disabled'):
    mode(control);historical,pins=_parent_pins()
    manifest,changed,_=parent.source_plan(PARENT_MODES[control])
    manifest,changed=copy.deepcopy(manifest),dict(changed);proof={}
    original_rows=copy.deepcopy(manifest['sources'])
    if control==ON:
        for name in SELECTED:
            changed[name],proof[name]=derive_source(name,changed[name])
            rows=[r for r in manifest['sources'] if r['path']==name]
            need(len(rows)==1,'unique terminal manifest source')
            rows[0].update(size_bytes=len(changed[name]),sha256=sha_bytes(changed[name]))
    for before,after in zip(original_rows,manifest['sources']):
        if control=='disabled' or before['path'] not in SELECTED:need(before==after,'unselected source row changed')
    _summary(manifest)
    manifest[PARENT_FIELD]=manifest.pop(parent.FIELD)
    manifest[FIELD]=dict(schema=DERIVATION_SCHEMA,builder=historical.pin(Path(__file__)),
        parent_source_closure=pins,proof=proof,protocol=protocol(control),qualification=QUALIFICATION)
    need(all(historical.pin(HERE/n)==p for n,p in pins.items()),'parent changed during derivation')
    return manifest,changed,proof


def topology(manifest,changed,control):
    mode(control)
    need(type(manifest) is dict and type(changed) is dict and parent.FIELD not in manifest,
         'historical and current terminal identities cannot coexist')
    derivation=manifest.get(FIELD,{})
    historical,pins=_parent_pins()
    need(derivation.get('schema')==DERIVATION_SCHEMA and derivation.get('protocol')==protocol(control) and
         derivation.get('qualification')==QUALIFICATION and derivation.get('parent_source_closure')==pins and
         derivation.get('builder')==historical.pin(Path(__file__)),'exact unadmitted terminal identity')
    view=copy.deepcopy(manifest);view[parent.FIELD]=view.pop(PARENT_FIELD);view.pop(FIELD)
    inverse=dict(changed)
    if control==ON:
        need(set(derivation.get('proof',{}))==set(SELECTED),'complete three-source inverse proof')
        for name in SELECTED:
            inverse[name]=reverse_terminal(name,changed[name])
            expected,proof=derive_source(name,inverse[name])
            need(expected==changed[name] and derivation['proof'][name]==proof,'actual terminal bytes/proof differ')
            rows=[r for r in view['sources'] if r['path']==name]
            need(len(rows)==1 and rows[0]['size_bytes']==len(changed[name]) and
                 rows[0]['sha256']==sha_bytes(changed[name]),'actual terminal manifest bytes')
            rows[0].update(size_bytes=len(inverse[name]),sha256=sha_bytes(inverse[name]))
        _summary(view)
    else:need(derivation.get('proof')=={},'disabled terminal cannot carry edits')
    original_graph=parent.topology(view,inverse,PARENT_MODES[control])
    # In addition to the exact inverse, parse the real candidate bytes through
    # the frozen metadata-only dependency parser. No global is patched.
    actual=copy.deepcopy(manifest)
    actual['prefix_forward_active_derivation']=actual[parent.PARENT_FIELD]
    graph=parent.parent.topology(actual,changed,parent.PARENT_MODES[PARENT_MODES[control]])
    need(graph==original_graph,'terminal arithmetic cannot change native dependency topology')
    return graph


def plan(tools,build,python,control='disabled'):
    build=parent.parent.old.context(tools,build,python)
    manifest,changed,_=source_plan(control);graph=topology(manifest,changed,control)
    jobs=parent.parent.old.j
    order=[str(build/'source'/name) for name in graph['overlay_order']]
    compilation=jobs.compilation_jobs(manifest,tools,build,order,python)
    need(len(compilation)==80,'unchanged native command count')
    return dict(schema=SCHEMA,status=STATUS,mode=control,protocol=protocol(control),
        source_manifest_sha256=sha_bytes(canonical(manifest)),source_summary=manifest['summary'],
        topology=graph,gc_policy=dict(jobs.GC_POLICY),metadata_jobs=jobs.metadata_jobs(tools,build),
        compilation_jobs=compilation,
        runtime_steps=[dict(runtime=name,dependency_job=jobs.dependency_job(tools,build,i),
            conditional_rebind=[0,1],after_rebind=closure_jobs(tools,build,i,str(build/'runtime'/name)+':\n'))
            for i,name in enumerate(jobs.RUNTIME_ORDER)],
        command_counts=dict(metadata=9,compilation_link_locate=80,dependency_inspection=7,
            signing_verification=14,conditional_rebinding=[0,7],complete_range=[110,117],actual_executed=0),
        limits=dict(LIMITS,complete_process_tree=True,compiler_jobs=1),clock='shared 300s',
        execution_admitted=False,compilation_executed=False,transport_started=False,
        resource_admitted=False,identity_binding_created=False)
