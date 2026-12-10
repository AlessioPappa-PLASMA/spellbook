# Conservation equations

## Integral form
For a control volume $\Omega$ bounded by $\Sigma$:

$$
\frac{\partial}{\partial t}\iiint_\Omega W\,\mathrm{d}\Omega
= -\oint_\Sigma \left(\vec F_c - \vec F_v\right)\cdot\vec n\,\mathrm{d}\Sigma
+ \iiint_\Omega Q_\Omega\,\mathrm{d}\Omega
$$

accumulation = convective and diffusive fluxes + source terms, with $W = (\rho,\ \rho u,\ \rho v,\ \rho w,\ \rho E)^T$.

## Newtonian fluid
$$
\bar{\bar\tau} = \mu\left(\nabla\vec V + \nabla\vec V^{\,T}\right) - \tfrac{2}{3}\mu\left(\nabla\cdot\vec V\right)\bar{\bar I}
$$
Incompressible flow ($\rho$ = const): $\nabla\cdot\vec V = 0$.

## Local conservative form
$$
\frac{\partial W}{\partial t} + \nabla\cdot\vec F(W) = Q(W)
$$

## Entropy condition
A physical flow satisfies $\mathrm{D}s/\mathrm{D}t \geq 0$: the scheme must not be anti-dissipative. For Euler, artificial dissipation $\epsilon\,\nabla\cdot\vec F_v$ with $0<\epsilon\ll 1$ is added.

!!! spell "Wizard's tip"
    High-order centred schemes (TFV4A in YALES2) have little dissipation, which is ideal for LES, but they oscillate: a $Y_k$ overshooting 1 close to an injection is not necessarily a bug.

## CFL and Fourier numbers
$$ CFL = U\frac{\Delta t}{\Delta x}, \qquad Fo = \nu\frac{\Delta t}{\Delta x^2} $$

| | Solver / case | Recommended value |
|---|---|---|
| CFL | ICS (incompressible) | 0.9 |
| | VDS, tabulated chemistry | 0.9 |
| | VDS, complex chemistry | 0.4 |
| Fo | 2D | 0.15 – 0.2 |
| | 3D | 0.1 – 0.15 |
