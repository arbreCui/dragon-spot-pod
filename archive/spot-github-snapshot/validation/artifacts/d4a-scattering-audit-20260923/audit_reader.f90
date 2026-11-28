program audit_scattering
 use GANLIB
 use, intrinsic :: iso_c_binding, only:c_ptr
 use, intrinsic :: iso_fortran_env, only:real32,int32
 use, intrinsic :: ieee_arithmetic, only:ieee_is_finite
 implicit none
 type(c_ptr) :: sys,mac,rad,trk,sg,mg,rs,rg,sp,mp,rp
 character(len=1024) :: dir,out
 character(len=6) :: sigw
 integer :: state(40),ms(40),n,t,g,p,l,ncol,u,j,mis,lr,tr
 real(real32),allocatable :: x(:),y(:),z(:)
 if(command_argument_count()/=2) error stop 'expected short source directory and new CSV'
 call get_command_argument(1,dir); call get_command_argument(2,out)
 if(len_trim(dir)+len('/initial_axial_macrolib.xsm')>72) error stop 'GANLIB path too long'
 call LCMOP(sys,trim(dir)//'/candidate_system.xsm',2,2,0)
 call LCMOP(mac,trim(dir)//'/initial_axial_macrolib.xsm',2,2,0)
 call LCMOP(rad,trim(dir)//'/candidate_radial.xsm',2,2,0)
 call LCMOP(trk,trim(dir)//'/initial_axial_track.xsm',2,2,0)
 call require(mac,'STATE-VECTOR',40,1); call LCMGET(mac,'STATE-VECTOR',ms)
 if(any(ms(1:3)/=[370,18,3])) error stop 'unexpected axial macrolib dimensions'
 call require(trk,'STATE-VECTOR',40,1); call LCMGET(trk,'STATE-VECTOR',state)
 write(*,'(A,40(1X,I0))') 'AXIAL_TRACK_STATE',state
 write(*,'(A,40(1X,I0))') 'AXIAL_MACRO_STATE',ms
 call require(sys,'STATE-VECTOR',40,1); call LCMGET(sys,'STATE-VECTOR',state)
 write(*,'(A,40(1X,I0))') 'CANDIDATE_SYSTEM_STATE',state
 call require(sys,'GROUP',370,10); sg=LCMGID(sys,'GROUP')
 call require(mac,'GROUP',370,10); mg=LCMGID(mac,'GROUP')
 call require(rad,'SYSTEM',3,10); rs=LCMGID(rad,'SYSTEM')
 open(newunit=u,file=trim(out),status='new',action='write')
 write(u,'(A)') 'dataset,plane,group,moment,record_length,column_length,finite_nonzero_count,'// &
 'nonfinite_count,max_abs_finite,macro_bit_mismatch_positive_mix'
 do g=1,370
  sp=LCMGIL(sg,g); mp=LCMGIL(mg,g)
  call LCMLEN(sp,'DRAGON-S0XSC',n,t)
  if(t/=2.or.n<=0.or.mod(n,ms(2)+1)/=0) error stop 'invalid candidate S0XSC'
  ncol=n/(ms(2)+1); allocate(x(n))
  call LCMGET(sp,'DRAGON-S0XSC',x)
  do l=0,ncol-1
   write(sigw,'(A,I2.2)') 'SIGW',l
   call LCMLEN(mp,sigw,lr,tr)
   mis=-1
   if(tr==2.and.lr==ms(2)) then
    allocate(y(lr)); call LCMGET(mp,sigw,y)
    mis=0
    do j=1,ms(2)
     if(transfer(x(l*(ms(2)+1)+j+1),0_int32)/=transfer(y(j),0_int32)) mis=mis+1
    enddo
    call emit('axial_macro',0,g,l,lr,y,-1)
    deallocate(y)
   else
    write(*,'(A,I0,A,I0,A,I0,A,I0)') 'MACRO_MISSING group=',g,' moment=',l,' length=',lr,' type=',tr
   endif
   call emit('candidate_system',0,g,l,n,x(l*(ms(2)+1)+1:(l+1)*(ms(2)+1)),mis)
  enddo
  deallocate(x)
  do p=1,3
   rp=LCMGIL(rs,p)
   call require(rp,'GROUP',370,10); rg=LCMGID(rp,'GROUP'); rp=LCMGIL(rg,g)
   call LCMLEN(rp,'DRAGON-S0XSC',lr,tr)
   if(tr/=2.or.lr<=0) error stop 'invalid radial source S0XSC'
   allocate(z(lr)); call LCMGET(rp,'DRAGON-S0XSC',z)
   call emit('radial_system',p,g,0,lr,z,-1)
   deallocate(z)
  enddo
 enddo
 close(u)
 call LCMCL(sys,1); call LCMCL(mac,1); call LCMCL(rad,1); call LCMCL(trk,1)
 write(*,'(A)') 'READ_ONLY_SCATTERING_INVENTORY_COMPLETE; no correctness claim from zeros'
contains
 subroutine require(ptr,name,expected_n,expected_t)
  type(c_ptr),intent(in)::ptr
  character(len=*),intent(in)::name
  integer,intent(in)::expected_n,expected_t
  integer::an,at
  call LCMLEN(ptr,name,an,at)
  if(an/=expected_n.or.at/=expected_t) error stop 'missing/wrong record'
 end subroutine
 subroutine emit(dataset,plane,group,moment,length,values,mismatch)
  character(len=*),intent(in)::dataset
  integer,intent(in)::plane,group,moment,length,mismatch
  real(real32),intent(in)::values(:)
  integer::idx,nz,nf
  real(real32)::maximum
  nz=0; nf=0; maximum=0
  do idx=1,size(values)
   if(ieee_is_finite(values(idx))) then
    if(values(idx)/=0) nz=nz+1
    maximum=max(maximum,abs(values(idx)))
   else
    nf=nf+1
   endif
  enddo
  write(u,'(A,7(A,I0),A,ES24.15E3,A,I0)') dataset,',',plane,',',group,',',moment,',',length, &
    ',',size(values),',',nz,',',nf,',',maximum,',',mismatch
 end subroutine
end program
