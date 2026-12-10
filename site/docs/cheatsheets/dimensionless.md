# Dimensionless numbers

| Number | Definition | Meaning | Useful values |
|---|---|---|---|
| **Reynolds** | $Re = \frac{U L}{\nu} = \frac{\dot m\, D}{A\,\mu}$ | inertia / viscosity | pipe flow: laminar if $Re < 2300$; T100 main injectors: $Re \approx 2$--$3\times10^4$ |
| **turbulent Reynolds** | $Re_t = \frac{u^\prime l_t}{\nu},\qquad \frac{l_t}{\eta} \approx Re_t^{3/4}$ | range of turbulent scales | DNS cost $\propto Re_t^{3}$ (number of points $\propto Re_t^{9/4}$) |
| **Mach** | $Ma = \frac{U}{c},\quad c = \sqrt{\gamma r T}$ | flow speed / speed of sound | low-Mach solvers (VDS) are valid for $Ma \lesssim 0.3$; T100 combustor peak $\approx 0.36$ |
| **Prandtl** | $Pr = \frac{\nu}{a} = \frac{\mu c_p}{\lambda},\quad a=\frac{\lambda}{\rho c_p}$ | momentum diffusion / thermal diffusion | air: 0.7; $Pr<1$: heat diffuses faster than momentum |
| **Péclet** | $Pe = \frac{U L}{a} = Re\,Pr \quad(\text{mass: } Re\,Sc)$ | advection / diffusion | cell Péclet $U\Delta x/\nu > 2$: centred schemes oscillate |
| **Grashof** | $Gr = \frac{\beta g \Delta T d^3}{\nu^2},\quad \beta = 1/T_{film}$ | buoyancy / viscosity | negligible in gas-turbine combustors |
| **Nusselt** | $Nu = \frac{h\, d}{\lambda}$ | convective / conductive heat transfer |  |
| **wall distance in wall units** | $y^+ = \frac{u_\tau\, y}{\nu},\quad u_\tau = \sqrt{\tau_w/\rho},\quad u^+ = \frac{u}{u_\tau}$ | position within the boundary layer | $y^+<5$: $u^+=y^+$; $5<y^+<30$: buffer; $30<y^+<300$: $u^+=\frac{1}{\kappa}\ln y^+ + B$ ($\kappa=0.41$, $B\approx5.1$). Wall-resolved LES: $y^+\approx1$; wall model: $y^+>30$ |
| **Courant (CFL)** | $CFL = \frac{U \Delta t}{\Delta x}$ | stability of explicit convection | YALES2: 0.9 (ICS); 0.9 (VDS, tabulated chemistry); 0.4 (VDS, complex chemistry) |
| **Fourier** | $Fo = \frac{\nu \Delta t}{\Delta x^2}$ | stability of explicit diffusion | 2D: 0.15--0.2; 3D: 0.1--0.15 |
| **Lewis** | $Le_k = \frac{a}{D_k} = \frac{\lambda}{\rho c_p D_{k,m}} = \frac{Sc_k}{Pr}$ | thermal diffusion / molecular diffusion of species $k$ | lean H$_2$/air: $\approx 0.3$ (TDI); CH$_4$/air: $\approx 1$; $Le_k<1$: species $k$ diffuses faster than heat |
| **Schmidt** | $Sc_k = \frac{\nu}{D_k} = Le_k\,Pr$ | momentum / molecular diffusion | turbulent $Sc_t = Pr_t \approx 0.7$--1 |
| **Damköhler** | $Da = \frac{\tau_t}{\tau_c},\qquad Da_{sgs} = \frac{\tau_{sgs}}{\tau_c}$ | turbulent (or mixing) time / chemical time | $Da \gg 1$: flamelets; check $Da_{sgs}<1$ before using no TCI model |
| **Karlovitz** | $Ka = \frac{\tau_c}{\tau_\eta} = \left(\frac{\delta}{\eta}\right)^2 = \left(\frac{l_t}{\delta}\right)^{-1/2}\left(\frac{u^\prime}{S_L}\right)^{3/2}$ | chemical time / Kolmogorov time | $Ka<1$: wrinkled/corrugated flamelets; $1<Ka<100$: thin reaction zones; $Ka>100$: broken reaction zones |
| **Zeldovich** | $\beta = \frac{E_a}{R}\,\frac{T_b - T_u}{T_b^2},\quad \frac{E_a}{R} = -2\,\frac{\mathrm{d}\ln(\rho_u S_L)}{\mathrm{d}(1/T_b)}$ | temperature sensitivity of the reaction rate | $\approx 5$--15; higher $\beta$ means more unstable lean H$_2$ flames |
| **expansion ratio** | $\sigma = \frac{\rho_u}{\rho_b} \approx \frac{T_b}{T_u}$ | thermal expansion (Darrieus--Landau) | 5--8 at ambient conditions; 2--3 with 865 K preheated air |
| **Markstein** | $S_L = S_L^0 - S_L^0\mathcal{L}\,\kappa - \mathcal{L}\,S,\quad Ma = \frac{\mathcal{L}}{\delta_L}$ | flame response to curvature $\kappa$ and strain $S$ | $\mathcal{L}<0$: unstable front (lean H$_2$) |
