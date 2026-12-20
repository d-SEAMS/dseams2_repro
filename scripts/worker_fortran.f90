! Time CHILL and compare the published CHILL+ labels across bindings.
program worker_fortran
  use, intrinsic :: iso_fortran_env, only: int64, real64
  use seams
  implicit none

  character(len=1024) :: fixture, argbuf
  integer :: nframes, atom_type, reps, nthreads, f, r, i, j, stat
  integer(int64) :: t0, t1, rate, h1, h2, total_atoms
  integer(int64) :: ref_h1, ref_h2, ref_counts(9), agg_counts(9)
  real(real64), allocatable :: times(:), sorted(:)
  real(real64) :: median_ms, mean_ms, tmp
  type(seams_frame), allocatable :: frames(:)
  integer(seams_int), allocatable :: published(:)
  character(len=:), allocatable :: err, ver
  character(len=16), parameter :: lnames(9) = [ &
    'cubic           ', 'hexagonal       ', 'water           ', &
    'interfacial     ', 'clathrate       ', 'interClathrate  ', &
    'unclassified    ', 'reCubic         ', 'reHex           ' ]
  logical :: first_entry

  if (command_argument_count() /= 5) then
    error stop 'usage: worker_fortran <fixture> <nframes> <atom_type> <reps> <threads>'
  end if
  call get_command_argument(1, fixture)
  call get_command_argument(2, argbuf); read(argbuf, *) nframes
  call get_command_argument(3, argbuf); read(argbuf, *) atom_type
  call get_command_argument(4, argbuf); read(argbuf, *) reps
  call get_command_argument(5, argbuf); read(argbuf, *) nthreads

  call set_num_threads(int(nthreads, seams_int), stat=stat, errmsg=err)
  if (stat /= SEAMS_OK) error stop 'set_num_threads failed'
  ver = version_text()

  allocate(frames(nframes))
  do f = 1, nframes
    frames(f) = new_frame(stat=stat, errmsg=err)
    if (stat /= SEAMS_OK) error stop 'new_frame failed'
    call frames(f)%read(trim(fixture), frame=int(f, seams_int), &
      type_filter=int(atom_type, seams_int), stat=stat, errmsg=err)
    if (stat /= SEAMS_OK) error stop 'frame%read failed'
  end do

  ! Untimed warmup
  call run_once(frames, nframes, atom_type, ref_h1, ref_h2, ref_counts, total_atoms)

  allocate(times(reps), sorted(reps))
  call system_clock(count_rate=rate)
  do r = 1, reps
    call system_clock(t0)
    call run_once(frames, nframes, atom_type, h1, h2, agg_counts, total_atoms)
    call system_clock(t1)
    if (h1 /= ref_h1 .or. h2 /= ref_h2) error stop 'Non-deterministic Fortran CHILL+ output'
    times(r) = real(t1 - t0, real64) * 1000.0_real64 / real(rate, real64)
  end do

  sorted = times
  do i = 1, reps - 1
    do j = i + 1, reps
      if (sorted(j) < sorted(i)) then
        tmp = sorted(i); sorted(i) = sorted(j); sorted(j) = tmp
      end if
    end do
  end do
  median_ms = sorted(reps / 2 + 1)
  mean_ms = sum(times) / real(reps, real64)

  do f = 1, nframes
    call frames(f)%chill_plus(published, cutoff=3.5_seams_real, &
      typ=int(atom_type, seams_int), graph=SEAMS_GRAPH_CUTOFF, &
      rule=SEAMS_CHILL_PUBLISHED, stat=stat, errmsg=err)
    if (stat /= SEAMS_OK) error stop 'frame%chill_plus failed'
    write(*, '(a,*(i0))') 'PUBLISHED_CHILL_PLUS ', published
  end do

  write(*, '(a,f0.6,a,f0.6,a)', advance='no') &
    '{"median_ms":', median_ms, ',"mean_ms":', mean_ms, ',"times_ms":['
  do r = 1, reps
    if (r > 1) write(*, '(a)', advance='no') ','
    write(*, '(f0.6)', advance='no') times(r)
  end do
  write(*, '(a,i0,a)', advance='no') '],"total_atoms":', total_atoms, ',"counts":{'
  first_entry = .true.
  do i = 1, 9
    if (ref_counts(i) > 0) then
      if (.not. first_entry) write(*, '(a)', advance='no') ','
      write(*, '(a,a,a,i0)', advance='no') '"', trim(lnames(i)), '":', ref_counts(i)
      first_entry = .false.
    end if
  end do
  write(*, '(a,z8.8,z8.8,a,a,a)') &
    '},"labels_sha256":"poly62:', ref_h1, ref_h2, &
    '","extra":{"seams_version":"', trim(ver), '"}}'

contains

  subroutine run_once(farr, nf, atype, d1, d2, cnts, natoms)
    type(seams_frame), intent(inout) :: farr(:)
    integer, intent(in) :: nf, atype
    integer(int64), intent(out) :: d1, d2, cnts(9), natoms
    integer :: idx, k, st
    integer(int64), parameter :: m1 = 1000000007_int64
    integer(int64), parameter :: m2 = 1000000009_int64
    integer(seams_int), allocatable :: lab(:), c(:)
    character(len=:), allocatable :: emsg

    d1 = 17_int64
    d2 = 31_int64
    cnts = 0_int64
    natoms = 0_int64
    ! Keep the OVITO rule fixed across arithmetic modes.
    do idx = 1, nf
      call farr(idx)%chill(lab, counts=c, cutoff=3.5_seams_real, &
        typ=int(atype, seams_int), graph=SEAMS_GRAPH_CUTOFF, &
        rule=SEAMS_CHILL_OVITO, stat=st, errmsg=emsg)
      if (st /= SEAMS_OK) error stop 'frame%chill failed'
      natoms = natoms + int(size(lab), int64)
      do k = 1, 9
        cnts(k) = cnts(k) + int(c(k), int64)
      end do
      do k = 1, size(lab)
        d1 = mod(d1 * 131_int64 + int(lab(k) + 17, int64), m1)
        d2 = mod(d2 * 137_int64 + int(lab(k) + 31, int64), m2)
      end do
    end do
  end subroutine run_once

end program worker_fortran
