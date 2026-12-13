## C.12. Current phase-specific settings and resource measurements

The current experiment uses native Gurobi 14.0.0 and independent root/label preparations. Root acquisition sets Presolve=0 and Heuristics=0; label acquisition uses Presolve=-1 and Heuristics=0.05. The common primary profile sets MINIMIZE, Seed=42, Method=-1, Threads=0, ConcurrentMIP=1 and TimeLimit=28800. Label and final optimisation targets use MIPGap=0.0001. Current solver jobs request one exclusive Intel node, one task, 64 logical CPUs with SMT 2, 192 GiB and no GPU. Training has its own serial/four-V100 work and resource profile.

The resource return was queried on 5 December 2026 at 13:21:52 UTC and covers 110 calls. All 110 log headers and terminal summaries report 32 Gurobi threads, with 32 physical cores and 64 logical processors detected. The Threads=0 parameter selects automatic use; the printed observations establish the counts reported here. Job-level and Python-step AllocCPUS are 64 in this return. The complete CSV separately preserves both accounting fields and the detected/used thread counts, which describe distinct quantities.

The table below uses the sampled resident-memory maximum of the Python step, retaining the step identity and raw units. The native and job medians have different clock boundaries. RSS minima, medians and maxima summarize calls rather than independent performance replications.

|Phase|Calls|Native median (s)|Job median (s)|Threads|RSS min / median / max (GiB)|
|---|---:|---:|---:|---:|---:|
|Easy root|30|2.18|12.00|32|0.001183 / 0.002151 / 0.003239|
|Medium root|30|18.66|93.00|32|1.974152 / 2.159849 / 2.504158|
|Easy labels|30|101.33|114.50|32|3.110966 / 4.996016 / 6.235779|
|Medium labels|19|12635.73|12766.00|32|52.906818 / 60.851761 / 67.489803|
|M9 supplement|1|38540.73|38629.00|32|62.240795 / 62.240795 / 62.240795|

: Current preparation: native/job clocks, printed threads and sampled Python-step memory. {#tbl-current-phase-resources}

The easy-root calls last about two native seconds. Their recorded RSS values are only small task-accounting samples and do not reconstruct the solver's true peak. The full per-step records are retained, including batch and extern values, but a launcher value is not substituted for the solver process. Medium root preparation and longer incumbent runs have their own observed Python-step values. The requested 192 GiB is retained as an allocation ceiling. Gurobi environment MemUsed/MaxMemUsed attributes were not exported in these calls; they are not inferred from Slurm RSS.

Root time starts at the native optimise entry and records the qualified event; native Runtime includes solver and callback work. Job elapsed includes process startup and postsolve work. TotalCPU records accumulated CPU time, not wall time. Memory covers the sampled worker process over its step; it cannot be allocated between model loading, search and auditing without measurements at those internal boundaries. Tables below therefore report the actual phase/clock scope rather than attributing the job/native difference entirely to one operation.

### C.12.1. Resource record for every preparation parent

Each row pairs a parent's root and primary label calls. Native times and all four quality thresholds appear in Table @tbl-current-all66. Here, job times are seconds and RSS is the sampled Python-step MaxRSS in GiB. NR denotes a measurement not yet received. T denotes the terminal thread count, which equals the log-header maximum in every received call. The source CSV retains the raw RSS cell, JobID/step, node, requested memory, job and step CPU allocation, native Work and accumulated CPU time.

\begingroup\small

|ID|Root job (s)|Root T|Root RSS (GiB)|Label job (s)|Label T|Label RSS (GiB)|
|---|---:|---:|---:|---:|---:|---:|
|E0|15|32|0.001183|133|32|6.139671|
|E1|15|32|0.003113|125|32|5.853062|
|E2|13|32|0.003239|120|32|5.306793|
|E3|13|32|0.003239|108|32|5.006966|
|E4|17|32|0.001186|89|32|3.580894|
|E5|12|32|0.001183|88|32|3.110966|
|E6|13|32|0.001186|111|32|5.227222|
|E7|12|32|0.003185|122|32|5.737732|
|E8|12|32|0.001190|104|32|5.439579|
|E9|12|32|0.001186|283|32|3.548080|
|E10|13|32|0.001186|116|32|5.293739|
|E11|12|32|0.001183|113|32|4.985065|
|E12|12|32|0.001183|116|32|6.235779|
|E13|12|32|0.003239|132|32|5.154297|
|E14|13|32|0.003235|128|32|4.409561|
|E15|12|32|0.003223|221|32|4.308445|
|E16|12|32|0.001190|172|32|4.450771|
|E17|12|32|0.001186|95|32|5.231136|
|E18|12|32|0.001183|112|32|5.480389|
|E19|12|32|0.003170|106|32|5.306145|
|E20|12|32|0.003181|307|32|3.962482|
|E21|13|32|0.003128|90|32|3.422455|
|E22|13|32|0.003162|113|32|5.509548|
|E23|12|32|0.003235|112|32|4.862801|
|E24|12|32|0.003174|104|32|4.842392|
|E25|12|32|0.003170|216|32|4.817249|
|E26|13|32|0.001183|108|32|4.604912|
|E27|12|32|0.001183|234|32|4.755810|
|E28|12|32|0.003159|102|32|5.271748|
|E29|12|32|0.001186|234|32|4.402714|
|M0|95|32|2.406628|8859|32|60.851761|
|M1|94|32|2.500042|9772|32|57.520973|
|M2|93|32|2.153980|16671|32|65.116638|
|M3|98|32|1.974152|29022|32|63.450100|
|M4|92|32|2.143867|7911|32|62.109325|
|M5|94|32|2.427643|24816|32|64.047836|
|M6|93|32|2.409122|17396|32|60.123737|
|M7|94|32|2.493641|25161|32|59.290058|
|M8|99|32|2.193562|12766|32|58.716507|
|M9|95|32|2.040966|28983|32|58.548973|
|M10|92|32|2.504158|6623|32|62.709240|
|M11|92|32|2.148529|8808|32|56.359882|
|M12|92|32|2.500763|12214|32|60.011120|
|M13|93|32|2.500668|28687|32|67.489803|
|M14|95|32|2.408680|10964|32|62.707054|
|M15|93|32|2.496555|14743|32|52.906818|
|M16|93|32|2.501118|4878|32|66.753895|
|M17|93|32|2.416698|14206|32|56.198032|
|M18|92|32|2.151787|9877|32|62.640892|
|M19|92|32|2.154690|NR|NR|NR|
|M20|98|32|2.052940|NR|NR|NR|
|M21|92|32|2.151447|NR|NR|NR|
|M22|90|32|2.160484|NR|NR|NR|
|M23|100|32|2.022362|NR|NR|NR|
|M24|93|32|2.151001|NR|NR|NR|
|M25|91|32|2.165009|NR|NR|NR|
|M26|92|32|2.156174|NR|NR|NR|
|M27|92|32|2.138653|NR|NR|NR|
|M28|92|32|2.153122|NR|NR|NR|
|M29|93|32|2.159214|NR|NR|NR|
|H0|NR|NR|NR|NR|NR|NR|
|H5|NR|NR|NR|NR|NR|NR|
|H10|NR|NR|NR|NR|NR|NR|
|H15|NR|NR|NR|NR|NR|NR|
|H20|NR|NR|NR|NR|NR|NR|
|H25|NR|NR|NR|NR|NR|NR|

: Per-parent preparation resources; primary attempts retain their original outcome. {#tbl-current-resources66}

\endgroup

The supplemental M9 label has a distinct record: 38,540.73 native seconds, 38,629 job seconds, 32 header and terminal threads and 62.240795 GiB sampled Python-step MaxRSS. Its budget is 12 h native and 14 h Slurm, with IntegralityFocus=1 and the corrected observer. The resource record remains associated with that supplemental attempt, rather than replacing the primary preparation cost.

### C.12.2. Subsequent experimental phases

Graph construction, serial/DDP training, inference, Start construction and the 45 fresh B/R/G optimisations use their own phase records. Graph and inference timing remains distinct from root acquisition. Appendix C.13 reports the current training clocks, ranks, GPU memory and equivalent global work. Each planned B/R/G call records native and job time, first observed crossings, printed threads and process memory under the same measurement policy. The tables above retain the preparation data cut.
