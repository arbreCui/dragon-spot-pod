! Diagnostic state is private. No solver data are modified or returned.
subroutine SPOT_PROGRESS(event, outer, inner, group)
  implicit none
  character(len=*), intent(in) :: event
  integer, intent(in) :: outer, inner, group
  integer, save :: current_outer=0, current_inner=0, sequence=0
  integer :: out_it, out_jt, out_ig
  logical :: selected_outer, selected_inner, emit
  integer, parameter :: outers(10)=[1,2,3,10,25,50,100,200,370,500]
  integer, parameter :: inners(11)=[1,2,3,10,25,50,100,200,370,500,740]
  if(event == 'OUTER_BEGIN') then
    current_outer=outer
    current_inner=0
  else if(event == 'INNER_BEGIN') then
    current_inner=inner
  endif
  selected_outer=any(current_outer == outers)
  selected_inner=any(current_inner == inners)
  out_it=outer
  out_jt=inner
  out_ig=group
  emit=.true.
  select case(event)
  case('OUTER_BEGIN','OUTER_END','B1_OUTER_BEGIN','B1_OUTER_END')
    emit=selected_outer
  case('INNER_BEGIN','INNER_END','SWEEP_BEGIN','SWEEP_END')
    emit=selected_outer .and. selected_inner
  case('GROUP_BEGIN','GROUP_END')
    emit=current_outer == 1 .and. current_inner == 1 .and. &
         any(group == [1,100,200,370])
    out_it=current_outer
    out_jt=current_inner
  end select
  if(.not.emit) return
  sequence=sequence+1
  write(6,'(A,I0,A,A,A,I0,A,I0,A,I0)') 'SPOT_PROGRESS_V1 seq=',sequence, &
      ' event=',trim(event),' it=',out_it,' jt=',out_jt,' ig=',out_ig
  flush(6)
end subroutine SPOT_PROGRESS
