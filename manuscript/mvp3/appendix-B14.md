## B.14. Current 66-instance preparation results

This section reports the current preparation on its full planned population. NR denotes a measurement not received, rather than zero. Root-event time records the captured relaxation; root-call time covers the complete native invocation. Label-call time measures the primary native search. All displayed times are seconds. An asterisk identifies a qualified final-runtime upper bound where the first observed crossing is unavailable. Such an entry establishes attainment by the final point, not its exact first-crossing time.

|Class|Roots|Rows/model|Columns/model|Nonzeros/model|
|---|---:|---:|---:|---:|
|Easy|30/30|800|160400|320400|
|Medium|30/30|2400|1281600|2561600|
|Hard|0/6|NR|NR|NR|

: Current structural coverage and original matrix sizes. {#tbl-current-structure}

The easy and medium matrices have fixed sizes within class. The counts refer to the original model, before presolve; nonzeros count coefficient occurrences, not variable values. The root values use all original columns as the denominator.

|Class|Zero count|$0<x\leq0.50$ count|$x>0.50$ count|Negative|
|---|---:|---:|---:|---:|
|Easy|4796295|3705|12000|0|
|Medium|38414823|9177|24000|0|

: Disjoint root-value categories across 60 original-variable vectors. {#tbl-current-root-counts}

The intermediate categories include small positive residuals without rounding them into zero. No stored value equals 0.50. These continuous observations remain distinct from the integer label quality reported below.

|ID|Root event|Root call|Label call|10%|5%|1%|0.01%|Gap (%)|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|E0|1.14|2.10|118.74|114.99|116.08|117.50|118.50|0.000000|
|E1|1.17|2.18|111.11|110.85|110.85|110.93|110.93|0.000000|
|E2|1.13|2.23|107.79|104.53|105.40|107.39|107.55|0.000000|
|E3|1.19|2.19|95.67|95.50|95.50|95.55|95.55|0.000000|
|E4|1.14|2.19|75.75|74.50|74.55|75.13|75.63|0.000000|
|E5|1.12|2.11|76.39|76.02|76.02|76.26|76.31|0.000000|
|E6|1.23|2.23|97.41|97.17|97.17|97.22|97.41*|0.000000|
|E7|1.19|2.40|107.83|106.78|106.88|107.83*|107.83*|0.000000|
|E8|1.20|2.15|90.22|89.17|89.17|89.28|90.22*|0.000000|
|E9|1.16|2.14|269.99|163.43|163.82|268.67|269.90|0.000000|
|E10|1.13|2.26|102.57|101.73|101.84|102.34|102.39|0.000000|
|E11|1.16|2.19|99.35|99.13|99.13|99.18|99.18|0.002698|
|E12|1.18|2.15|102.20|100.85|101.07|101.53|102.20*|0.000000|
|E13|1.19|2.16|119.22|117.09|117.80|118.54|119.03|0.000000|
|E14|1.16|2.21|115.31|114.51|114.51|115.15|115.18|0.009649|
|E15|1.16|2.11|205.44|162.58|203.42|205.29|205.29|0.000000|
|E16|1.17|2.19|159.53|119.71|141.95|146.59|159.32|0.009535|
|E17|1.21|2.15|81.00|80.20|80.73|80.79|81.00*|0.000000|
|E18|1.15|2.09|98.82|97.91|98.02|98.60|98.60|0.009272|
|E19|1.19|2.23|92.49|92.10|92.10|92.16|92.49*|0.000000|
|E20|1.15|2.18|293.72|175.56|195.11|287.07|293.62|0.000000|
|E21|1.13|2.13|77.04|76.40|76.52|76.90|76.94|0.008246|
|E22|1.18|2.21|100.46|98.69|99.22|99.90|100.25|0.000000|
|E23|1.17|2.17|99.43|97.84|99.05|99.29|99.29|0.000000|
|E24|1.08|2.03|88.80|87.93|87.99|88.64|88.64|0.000000|
|E25|1.20|2.25|202.83|137.51|145.71|202.27|202.83*|0.000000|
|E26|1.12|2.09|93.89|93.10|93.10|93.73|93.73|0.000175|
|E27|1.10|2.10|219.98|164.63|181.98|219.70|219.82|0.000000|
|E28|1.18|2.27|88.17|87.90|87.90|87.98|87.98|0.000760|
|E29|1.10|2.13|218.62|181.67|200.55|217.59|218.62*|0.000000|
|M0|10.50|19.19|8754.11|5341.73|7812.61|8663.75|8752.32|0.000000|
|M1|10.15|18.54|9662.11|4536.84|9304.19|9654.87|9660.44|0.000000|
|M2|10.16|18.62|16447.12|8128.36|10434.97|NR|NR|1.131800|
|M3|10.05|18.45|28801.26|25303.79|26887.57|NR|NR|1.474796|
|M4|10.06|18.35|7804.90|5713.85|7263.58|7753.06|7803.56|0.000000|
|M5|10.94|19.29|24602.08|10222.91|13259.44|24602.08*|24602.08*|0.000000|
|M6|10.19|18.48|17171.21|13400.82|14775.71|16794.85|17169.96|0.000000|
|M7|10.30|18.79|24946.91|15534.02|18342.12|24946.91*|24946.91*|0.000000|
|M8|10.96|19.58|12635.73|7419.08|12295.96|12602.80|12634.20|0.000000|
|M9|9.79|17.96|28801.22|NR|NR|NR|NR|10.641970|
|M10|10.63|18.88|6525.02|4627.57|6057.98|6516.88|6524.73|0.000000|
|M11|10.33|18.86|8703.10|4016.20|8316.07|8698.00|8702.62|0.001716|
|M12|9.79|17.97|12076.22|5270.60|10298.45|11814.85|12074.95|0.000000|
|M13|10.44|18.77|28470.57|14043.41|22999.36|28470.57*|28470.57*|0.000000|
|M14|10.39|18.70|10835.34|5286.82|10151.86|10750.17|10833.76|0.000000|
|M15|10.14|18.36|14592.23|7151.11|12918.89|14398.24|14590.49|0.000000|
|M16|10.89|19.06|4785.24|3045.22|4171.48|4783.31|4784.05|0.000000|
|M17|10.12|18.39|14073.55|6194.77|13645.78|14050.10|14071.74|0.000000|
|M18|10.16|18.54|9741.22|5517.59|7813.98|9422.90|9739.78|0.000000|
|M19|10.33|18.73|NR|NR|NR|NR|NR|NR|
|M20|10.61|18.96|NR|NR|NR|NR|NR|NR|
|M21|9.77|18.03|NR|NR|NR|NR|NR|NR|
|M22|10.23|18.60|NR|NR|NR|NR|NR|NR|
|M23|10.29|18.57|NR|NR|NR|NR|NR|NR|
|M24|10.54|18.84|NR|NR|NR|NR|NR|NR|
|M25|9.96|17.98|NR|NR|NR|NR|NR|NR|
|M26|10.63|18.80|NR|NR|NR|NR|NR|NR|
|M27|10.23|18.69|NR|NR|NR|NR|NR|NR|
|M28|10.27|18.44|NR|NR|NR|NR|NR|NR|
|M29|10.21|18.93|NR|NR|NR|NR|NR|NR|
|H0|NR|NR|NR|NR|NR|NR|NR|NR|
|H5|NR|NR|NR|NR|NR|NR|NR|NR|
|H10|NR|NR|NR|NR|NR|NR|NR|NR|
|H15|NR|NR|NR|NR|NR|NR|NR|NR|
|H20|NR|NR|NR|NR|NR|NR|NR|NR|
|H25|NR|NR|NR|NR|NR|NR|NR|NR|

: All 66 planned parents: primary preparation times and final reported gap. Times in seconds. {#tbl-current-all66}

The primary ledger preserves the original M9 outcome and every rejected point. The updated extraction supplies the observed callback crossings for M15–M18 as well as native and final-gap measurements. Qualified final-runtime bounds are marked with an asterisk. Tables below identify numerical eligibility and supplementary label provenance so that a reported gap cannot be confused with label acceptance.

|Parent|Native (s)|Gap (%)|Canonical audit|Original accepted|
|---|---:|---:|---:|---:|
|M0|8754.11|0.000000|qualified|yes|
|M1|9662.11|0.000000|qualified|yes|
|M2|16447.12|1.131800|unqualified|no|
|M3|28801.26|1.474796|qualified|no|
|M4|7804.90|0.000000|unqualified|no|
|M5|24602.08|0.000000|qualified|no|
|M6|17171.21|0.000000|unqualified|no|
|M7|24946.91|0.000000|qualified|no|
|M8|12635.73|0.000000|qualified|yes|
|M9|28801.22|10.641970|unqualified|no|
|M10|6525.02|0.000000|qualified|yes|
|M11|8703.10|0.001716|qualified|yes|
|M12|12076.22|0.000000|unqualified|no|
|M13|28470.57|0.000000|qualified|no|
|M14|10835.34|0.000000|qualified|yes|
|M15|14592.23|0.000000|qualified|yes|
|M16|4785.24|0.000000|qualified|yes|
|M17|14073.55|0.000000|qualified|yes|
|M18|9741.22|0.000000|unqualified|no|

: Primary medium label outcomes received by 5 December 2026. {#tbl-current-medium-outcomes}

M5/M7/M13 have gap zero, qualified terminal points and verified artifact seals. Their three points are reused as terminal labels while their original capture-failure dispositions remain intact. M4/M6/M12/M18 require numerical recovery. The original M2/M3 recovery remains separate from these final-point checks.

|Attempt|Native (s)|Job (s)|10% (s)|5% (s)|1% (s)|0.01% (s)|Final gap (%)|
|---|---:|---:|---:|---:|---:|---:|---:|
|M9 supplement|38540.73|38629|28633.71|32298.29|37642.19|38539.54|0.000000|

: Supplementary M9 preparation and observed gap crossings. {#tbl-current-M9-supplement}

M9 uses TimeLimit=43200, a 14 h Slurm reservation, IntegralityFocus=1 and the corrected capture policy. The remaining main solver controls retain Seed=42, Method=-1, Threads=0, ConcurrentMIP=1, Presolve=-1 and MIPGap=0.0001. The final canonical point has zero row, bound and integrality violations, objective residual $8.88\times10^{-16}$ and zero rounded coordinates. The original matrix identity matches its root feature. This label increases usable coverage to 13 medium and 43 overall. Its extra call and actual cost remain separate from the 177 primary calls and the 15 fresh B evaluations.

The retained observations in @fig-current-M9-gap show progress across the four quality thresholds on the native clock.

![Retained gap observations in the supplementary M9 run.](figures/current_M9_gap.pdf){#fig-current-M9-gap width=100%}

For clarity, the scatter displays every tenth retained progress observation; the horizontal lines identify the target levels. The crossing times in the preceding table come from the first retained qualifying events, and the final canonical audit qualifies the resulting label.

### B.14.1. Numerical diagnosis and capture recovery

In the original M9 attempt, coordinate x1280209 changed from $1.29662022135\times10^{-7}$ to zero. Its coefficient in R1009 is -800, so rounding removes approximately $1.03729617708\times10^{-4}$ of capacity and exposes the observed row violation. The variable-order hash verifies the name-to-position mapping. The unchanged model is resolved under the supplementary conditions above; the original point and its failed audit remain preserved.

The CaptureLimit diagnosis concerns the application journal. At its one-million-frame ceiling, the original observer treated an unavailable optional MIPSOL vector as mandatory and could request termination. The corrected observer samples routine progress and preserves first-observed crossings and final evidence without letting optional saturation stop the solver. M2/M3 have separately budgeted 12 h native /14 h Slurm attempts after the original cohort. The full result record retains their original outcomes, all additional attempts and measured resource cost.
