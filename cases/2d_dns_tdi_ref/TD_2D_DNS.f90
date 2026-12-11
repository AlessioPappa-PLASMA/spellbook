!=====================================================================================================
! TD_2D_DNS.f90 -- user program of the 2D DNS of a lean premixed H2/air flame (thermo-diffusive instabilities)
! Spellbook test case, Alessio Pappa (UMONS).
!   initialize_data        : velocity field and initial flat flame (fresh mixture below y = 0.02 m, burnt gas above)
!   temporal_loop_postproc : copies a few species into named fields (YH2, YO2, ...) for statistics and
!                            computes the heat release rate OMEGA_T and its integral (printed at each iteration)
!=====================================================================================================
program main
      use yales2_m
      implicit none
      character(len=LEN_MAX) :: inputfile

      inputfile = "TD_2D_DNS.in"
      call init_yales2(inputfile,initmpi=.true.)
      call temporal_loop()
      do while (solver%reset_and_restart)
         call destroy_yales2(destroympi=.false.)
         call init_yales2(inputfile,initmpi=.false.)
         call temporal_loop()
      end do
      if (myrank==master) call print_message("Test passed successfully.",1)
      call destroy_yales2(destroympi=.true.)
end program main

!=====================================================================================================
subroutine initialize_data()
      use yales2_m
      implicit none
      type(grid_t), pointer :: grid
      type(el_grp_t), pointer :: el_grp
      type(data_t), pointer :: u_ptr, yk_ptr, hs_ptr, rho_ptr, t_ptr
      type(scalar_t), pointer :: scalar_ptr
      type(ms_mixture_t), pointer :: ms_mixture
      type(r1_t), pointer :: hs, rho, t, yk_b, yk_f
      type(r2_t), pointer :: u, yk
      integer :: n, i, nspecies
      real(WP) :: x(3), p0, hs_b, t_b, rho_b, hs_f, t_f, rho_f
      real(WP), parameter :: y_flame = 0.02_WP        ! initial position of the flat flame [m]
      real(WP), parameter :: u_inlet = 0.4843_WP      ! inlet velocity [m/s], about S_L
      logical :: found

      grid => solver%first_grid
      call find_data(grid%first_data,"U",u_ptr,found)
      call find_data(grid%first_data,"HS",hs_ptr,found)
      call find_scalar(grid%first_scalar,"YK",scalar_ptr,found)
      call find_data(grid%first_data,"RHO",rho_ptr,found)
      call find_data(grid%first_data,"T",t_ptr,found)
      if (.not.found) call error_and_exit("initialize_data: field not found")
      yk_ptr => scalar_ptr%data
      ms_mixture => scalar_ptr%ms_mixture
      nspecies = ms_mixture%nspecies

      if (.not.solver%restarted_with_solution) then
         call use_r1_buffer(yk_b,nspecies)
         call use_r1_buffer(yk_f,nspecies)

         ! uniform velocity along +y
         do n=1,grid%nel_grps
            el_grp => grid%el_grps(n)%ptr
            u => u_ptr%r2_ptrs(n)%ptr
            do i=1,el_grp%nnode
               u%val(2,i) = u_inlet
            end do
         end do

         ! burnt gas (equilibrium-like composition at 1700 K) and fresh mixture (phi = 0.5, 298 K)
         p0 = 101300.0_WP
         t_b = 1700.0_WP
         call ms_mixture_set_T_P_Yk(t_b,p0,"H2O:0.124 N2:0.756 O2:0.1184 OH:0.0016",ms_mixture)
         hs_b = ms_mixture%Hs
         yk_b%val(1:nspecies) = ms_mixture%Yk%val(1:nspecies)
         rho_b = ms_mixture%rho
         t_f = 298.0_WP
         call ms_mixture_set_T_P_Yk(t_f,p0,"H2:0.014461 N2:0.75599 O2:0.229549",ms_mixture)
         hs_f = ms_mixture%Hs
         yk_f%val(1:nspecies) = ms_mixture%Yk%val(1:nspecies)
         rho_f = ms_mixture%rho

         do n=1,grid%nel_grps
            el_grp => grid%el_grps(n)%ptr
            yk => yk_ptr%r2_ptrs(n)%ptr
            hs => hs_ptr%r1_ptrs(n)%ptr
            rho => rho_ptr%r1_ptrs(n)%ptr
            t => t_ptr%r1_ptrs(n)%ptr
            do i=1,el_grp%nnode
               x(1:grid%ndim) = el_grp%x_node%val(1:grid%ndim,i)
               if (x(2) > y_flame) then
                  yk%val(1:nspecies,i) = yk_b%val(1:nspecies)
                  hs%val(i) = hs_b ; rho%val(i) = rho_b ; t%val(i) = t_b
               else
                  yk%val(1:nspecies,i) = yk_f%val(1:nspecies)
                  hs%val(i) = hs_f ; rho%val(i) = rho_f ; t%val(i) = t_f
               end if
            end do
         end do
         call free_r1_buffer()
         call free_r1_buffer()
      end if
end subroutine initialize_data

!=====================================================================================================
subroutine temporal_loop_preproc()
      use yales2_m
      implicit none
      ! nothing: the inlet is steady (see the burner test case for a time-dependent inlet)
end subroutine temporal_loop_preproc

!=====================================================================================================
subroutine temporal_loop_postproc()
      use yales2_m
      implicit none
      type(grid_t), pointer :: grid
      type(el_grp_t), pointer :: el_grp
      type(data_t), pointer :: yk_ptr, yh2_ptr, yh2o_ptr, yo2_ptr, yn2_ptr, yoh_ptr
      type(scalar_t), pointer :: scalar_ptr
      type(ms_mixture_t), pointer :: ms_mixture
      type(ms_species_t), pointer :: ms_species
      type(r2_t), pointer :: yk
      integer :: n, i, nspecies, id_h2, id_h2o, id_o2, id_n2, id_oh

      grid => solver%first_grid
      call find_data(grid%first_data,"YH2",yh2_ptr)
      call find_data(grid%first_data,"YH2O",yh2o_ptr)
      call find_data(grid%first_data,"YO2",yo2_ptr)
      call find_data(grid%first_data,"YN2",yn2_ptr)
      call find_data(grid%first_data,"YOH",yoh_ptr)
      call find_scalar(grid%first_scalar,"YK",scalar_ptr)

      call compute_omega_T()

      yk_ptr => scalar_ptr%data
      ms_mixture => scalar_ptr%ms_mixture
      nspecies = ms_mixture%nspecies

      ! indices of the species in the mechanism
      id_h2 = 0 ; id_h2o = 0 ; id_o2 = 0 ; id_n2 = 0 ; id_oh = 0
      ms_species => ms_mixture%database%first_species
      do n=1,nspecies
         select case (trim(ms_species%name))
         case ("H2")  ; id_h2  = ms_species%id
         case ("H2O") ; id_h2o = ms_species%id
         case ("O2")  ; id_o2  = ms_species%id
         case ("N2")  ; id_n2  = ms_species%id
         case ("OH")  ; id_oh  = ms_species%id
         end select
         ms_species => ms_species%next
      end do

      do n=1,grid%nel_grps
         el_grp => grid%el_grps(n)%ptr
         yk => yk_ptr%r2_ptrs(n)%ptr
         do i=1,el_grp%nnode
            yh2_ptr%r1_ptrs(n)%ptr%val(i)  = yk%val(id_h2,i)
            yh2o_ptr%r1_ptrs(n)%ptr%val(i) = yk%val(id_h2o,i)
            yo2_ptr%r1_ptrs(n)%ptr%val(i)  = yk%val(id_o2,i)
            yn2_ptr%r1_ptrs(n)%ptr%val(i)  = yk%val(id_n2,i)
            yoh_ptr%r1_ptrs(n)%ptr%val(i)  = yk%val(id_oh,i)
         end do
      end do
end subroutine temporal_loop_postproc

!=====================================================================================================
! Heat release rate OMEGA_T = - sum_k omega_k h_ref,k / W_k [W/m3] and its volume integral (printed)
subroutine compute_omega_T()
      use yales2_m
      implicit none
      type(grid_t), pointer :: grid
      type(el_grp_t), pointer :: el_grp
      type(scalar_t), pointer :: scalar_ptr
      type(data_t), pointer :: omega_T_ptr, hs_res_ptr
      type(r1_t), pointer :: omega_T_r1, hs_res, hs_res_r1
      type(r2_t), pointer :: st
      type(ms_database_t), pointer :: ms_database
      type(ms_species_t), pointer :: ms_species
      real(WP) :: omega_T, my_tot, tot
      integer :: n, ino, ns, nspecies
      logical :: found
      character(len=LEN_MAX) :: msg

      grid => solver%first_grid
      call find_data(grid%first_data,"OMEGA_T",omega_T_ptr,found)
      if (.not.found) then
         call register_grid_data("OMEGA_T",DATATYPE_REAL_NODE_SCALAR,grid,dump=.true.,restart=.true.,&
                                 warning_if_exists=.false.,new_ptr=omega_T_ptr)
      end if
      call register_grid_data("HS_RES",DATATYPE_REAL_NODE_SCALAR,grid,dump=.true.,restart=.false.,&
                              warning_if_exists=.false.,new_ptr=hs_res_ptr)
      call find_scalar(grid%first_scalar,"YK",scalar_ptr)
      nspecies = scalar_ptr%ms_mixture%nspecies
      ms_database => scalar_ptr%ms_database

      my_tot = 0.0_WP
      do n=1,grid%nel_grps
         el_grp => grid%el_grps(n)%ptr
         st => scalar_ptr%source_term%r2_ptrs(n)%ptr
         omega_T_r1 => omega_T_ptr%r1_ptrs(n)%ptr
         hs_res_r1 => hs_res_ptr%r1_ptrs(n)%ptr
         hs_res => scalar_ptr%additional_data_ptrs(2)%ptr%r1_ptrs(n)%ptr
         do ino=1,el_grp%nnode
            omega_T = 0.0_WP
            do ns=1,nspecies
               ms_species => ms_database%species(ns)%ptr
               omega_T = omega_T - st%val(ns,ino)*ms_species%thermo%H_ref_molar*ms_species%oo_W
            end do
            my_tot = my_tot + omega_T*el_grp%nodevol%val(ino)
            omega_T_r1%val(ino) = omega_T
            hs_res_r1%val(ino) = -hs_res%val(ino)*el_grp%oo_abs_nodevol%val(ino)
         end do
      end do
      call Y2_ALLREDUCE(my_tot,tot,1,Y2_REAL_WP,Y2_SUM,mycomm,icommerr)
      if (myrank == master) then
         write(msg,*) ' time, total reaction rate =', solver%total_time, tot
         call print_message(msg)
      end if
end subroutine compute_omega_T
