# Orders of magnitude

## Turbec T100 micro gas turbine (nominal point, CH4)

| Quantity | Value |
|---|---|
| Net electrical power | 100 kW$_e$ ($\eta_{el}\approx 30\,\%$) |
| Recovered heat (CHP) | 167 kW$_{th}$ ($\eta_{th}\approx 50\,\%$, $\eta_{tot}\approx 80\,\%$) |
| Fuel power | 333 kW$_{th}$ |
| Air mass flow rate | 800 g/s (600--800 g/s with shaft speed) |
| Combustor pressure | 4--4.5 bar |
| Compressor outlet temperature | 150--200 °C |
| Combustor inlet air (after recuperator) | $\approx 590$ °C (865 K) |
| Turbine inlet temperature (TIT) | 950 °C (1220 K) |
| Turbine outlet temperature (TOT) | $\approx 645$ °C |
| Exhaust after recuperator | $\approx 300$ °C |
| Global / main-flame equivalence ratio | 0.14 / 0.41 |
| Air split pilot / main / dilution | 5 / 30 / 65 \% |
| Velocity in main injectors / dilution holes | $\approx 115$--120 / 130 m/s |
| Combustor volume | $5.54\times10^{-3}$ m$^3$ |
| Residence time | $\approx 11$--12 ms |

## Generic mGT chamber (thesis, LES)

| Quantity | Value |
|---|---|
| Length | $3D$ (pilot, main and dilution at 0, $0.75D$, $2D$) |
| Injectors | 12 pilot air + 6 pilot fuel, 30 main, 9 dilution holes |
| Air / fuel (pilot + main) | 400 g/s; 0.7 + 4.2 g/s CH$_4$ (242 kW) |
| Inlet conditions | 4 bar, 865 K air, 288 K fuel |
| Wall heat loss imposed | 6 kW (Neumann) |
| Mesh | 33 M tetrahedra, $\Delta = 250\,\mu$m in main injectors |
| Cost of 16 convective times | $\approx 2.2\times10^{5}$ CPUh |

## Flames (1 atm, 300 K unless stated)

| Quantity | Value |
|---|---|
| CH$_4$/air $S_L^0$ at $\phi=1$ | $\approx 0.37$--0.40 m/s |
| H$_2$/air $S_L^0$ at $\phi=1$ | $\approx 2.1$--2.3 m/s (peak $\approx 3$ m/s at $\phi\approx1.7$) |
| Thermal thickness $\delta_L^0$ CH$_4$/air | $\approx 0.4$--0.5 mm |
| Adiabatic flame temperature at $\phi=1$ | CH$_4$ $\approx 2225$ K; H$_2$ $\approx 2380$ K |
| Stoichiometric $T_{ad}$ with 865 K air at 4 bar | $\approx 2500$ K (CH$_4$) |
| Lower heating value | CH$_4$ 50 MJ/kg; H$_2$ 120 MJ/kg; kerosene 43 MJ/kg |
| Flammability limits in air | H$_2$ 4--75 \%vol; CH$_4$ 5--15 \%vol |
| Minimum ignition energy | H$_2$ 0.017 mJ; CH$_4$ 0.28 mJ |
| Flashback risk in CH$_4$ burners | from $\approx 20$--25 \%vol H$_2$ |

## Hydrogen and energy

| Quantity | Value |
|---|---|
| Electricity to produce 1 kg of H$_2$ by electrolysis | 55--60 kWh |
| Storage volume of liquid H$_2$ vs kerosene (same energy) | 3--4 times larger |
| Liquid H$_2$ storage temperature | $-253$ °C |
| Electricity use of a Belgian household | 3000--3500 kWh/year |
| Belgian electricity consumption (2020) | $\approx 80$ TWh/year ($\times 3$ projected in 2050) |
| Total power per person (all uses) | $\approx 6$ kW |
| One wind turbine | $\approx 1$ MW |

## Meshing and HPC (YALES2 experience)

| Quantity | Value |
|---|---|
| Elements per core (optimum) | $\approx 50\,000$ |
| Cell skewness | $<0.9$ (acceptable up to $\approx 0.95$) |
| Maximum growth rate between neighbours | $\approx 1.1$ |
| Points in the thickened flame front | 3--5 |
| Reduced computational time RCT | $\approx 90\,\mu$s (static mesh) to $\approx 1$ ms (reacting + AMR) |
| Reacting T100 LES | $\approx 17$ s/iteration on 900 cores, $\approx 2$ ms physical per day |

## YALES2 numerics (T100 experience)

| Quantity | Value |
|---|---|
| Time step of a reacting LES at 4 bar | $\approx 3$--$5\times10^{-7}$ s |
| MAX\_DRHODT $\approx (\rho_u-\rho_b)/\Delta t$ | $\approx 2$--$3\times10^{6}$ kg m$^{-3}$ s$^{-1}$ |
| Maximum Mach number in the T100 combustor | $\approx 0.36$ |
| Thickening factor / efficiency (max) | $F \lesssim 45$, $E \lesssim 9$ |
| AMR share of total CPU | 15--30 \% at start, 1--10 \% when established |
