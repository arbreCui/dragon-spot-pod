program inventory
  use GANLIB
  use, intrinsic :: iso_c_binding, only: c_ptr
  use, intrinsic :: iso_fortran_env, only: real32,real64
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  implicit none
  type(c_ptr) :: root,p,q
  character(len=72) :: file,objfile
  character(len=512) :: path
  character(len=12) :: key,first,objname,token
  integer :: i,j,n,t,ios,k,nitem,lenobj,nfinite,firstn,firstt
  integer, allocatable :: iv(:)
  real(real32), allocatable :: r4(:)
  real(real64), allocatable :: r8(:)
  logical :: empty,islcm
  call get_command_argument(1,file)
  call get_command_argument(2,path)
  call LCMOP(root,trim(file),2,2,0)
  p=root
  do while (len_trim(path)>0)
    i=index(path,'/')
    if (i==0) i=len_trim(path)+1
    token=path(:i-1)
    if (token(1:1)=='#') then
      read(token(2:),*,iostat=ios) j
      if (ios/=0) error stop 'bad index'
      p=LCMGIL(p,j)
    else
      p=LCMGID(p,trim(token))
    endif
    path=path(i+1:)
  enddo
  call LCMINF(p,objfile,objname,empty,lenobj,islcm)
  if (empty.or.lenobj/=-1) error stop 'not nonempty directory'
  key=' '
  call LCMNXT(p,key)
  first=key
  do
    call LCMLEN(p,key,n,t)
    write(*,'(A,1X,I0,1X,I0)') trim(key),n,t
    if (t==1.and.n>0.and.(n<=40.or.key=='NZON$MCCG')) then
      allocate(iv(n)); call LCMGET(p,key,iv)
      if (key=='NZON$MCCG') then
        write(*,*) iv(n-11:)
      else
        write(*,*) iv
      endif
      deallocate(iv)
    else if (t==2.and.n>0.and.(n<=18.or.key=='V$MCCG')) then
      allocate(r4(n)); call LCMGET(p,key,r4)
      if (key=='V$MCCG') then
        write(*,*) r4(n-11:)
      else
        write(*,*) r4
      endif
      deallocate(r4)
    else if (t==4.and.n>0.and.n<=2) then
      allocate(r8(n)); call LCMGET(p,key,r8)
      write(*,*) r8
      deallocate(r8)
    else if (t==10.and.(key=='FLUX'.or.key=='FLUX64'.or.key=='SOUR'.or.key=='QFISS')) then
      q=LCMGID(p,key)
      nfinite=0
      do k=1,n
        call LCMLEL(q,k,nitem,j)
        if(k==1) then
          firstn=nitem
          firstt=j
        endif
        if(nitem/=firstn.or.j/=firstt) error stop 'inconsistent list shape/type'
        if(k==1.or.k==n) write(*,'(A,I0,A,I0,A,I0)') ' item ',k,' len=',nitem,' type=',j
        if (j==4) then
          allocate(r8(nitem)); call LCMGDL(q,k,r8)
          if (all(ieee_is_finite(r8))) nfinite=nfinite+1
          deallocate(r8)
        else if (j==2) then
          allocate(r4(nitem)); call LCMGDL(q,k,r4)
          if (all(ieee_is_finite(r4))) nfinite=nfinite+1
          deallocate(r4)
        endif
      enddo
      write(*,'(A,I0,A,I0)') ' finite groups=',nfinite,'/',n
    endif
    call LCMNXT(p,key)
    if (key==first) exit
  enddo
  call LCMCL(root,1)
end program inventory
