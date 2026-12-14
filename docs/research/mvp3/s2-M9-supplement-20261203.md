# M9 supplementary label attempt

One additional M9 call addresses the observed canonical rounding failure and the
unreached label target. Its native ceiling is 43,200 seconds, its Slurm ceiling is
14 hours, and `IntegralityFocus=1`. All other incumbent-profile parameters,
MINIMIZE, the original model identity and the numerical audit thresholds remain
unchanged. This call is outside the 177 primary cells and cannot replace an S4 B
timing. There is no automatic retry, requeue, tolerance relaxation or alteration
of original M9 job2307874 or of its rejected disposition.

Original row R1009 contains `-800*x1280209 <= 0`. The variable-order hash confirms
the changed coordinate's name. Rounding its raw `1.296620221352962e-7` to zero
removes approximately `1.0372961770823695e-4` of capacity, explaining the recorded
canonical row violation to about `1.27e-11`. This row-specific diagnosis does not
certify all raw rows or exact optimality. Native termination was TIME_LIMIT,
with gap10.641970%; observer failure was absent. IntegralityFocus seeks to reduce
rounding-related violations but does not guarantee a valid label or target gap.

## Author CLI handoff

The additive files `native_m9_supplement.py` and `supplement_m9.py` leave all
historical native, observer, audit, controller and sealed configuration bytes
unchanged. Admission accepts M9 only, the exact recorded supplementary policy,
one call and the original input checksum. Optimisation and audit methods retain
the capture-v2 implementation; their AST equivalence is checked offline.

The worker requests intel-256, one exclusive node, one task,64 logical CPUs,
192GiB and14h. The existing isolated Python and Linux license path are reused;
the controller does not import Gurobi. Only the Slurm worker can open a session.

The author launches one controller from a hash-checked, separately transferred
source package under the project's dedicated incoming directory. It creates a
new dedicated run. Launch receipt, logs, plan, submission intent, ID, dependency
list, release intent, accounting and collected result remain there.

The controller waits until fewer than five CFL jobs and fewer than ten total
own jobs are visible. It also waits for complete submission receipts from any
existing CFL group, avoiding insertion while that controller is still filling
its batch. Between unfinished primary groups it lets the existing controller
proceed. It submits one new held job with `afterany` dependencies on the currently
visible CFL IDs. It checks the resulting queue before releasing only that new
job. Queue drift leaves the new job held for inspection; original jobs are not
released, held, cancelled, requeued or modified. An ambiguous submission is never
replayed.

M9 therefore runs after the already queued CFL chain. Future five-job medium
groups wait while this `s2-` job is queued/running, as required by their existing
slot rule. The original M2/M3 repair controller also recognises this job's `s2-`
name. Immediately before any Gurobi session, the worker requires no other CFL
job and at most one potentially active Agrologistic job. These live checks stop
an unexpected overlap before opening the solver; they do not cancel other work.

Success requires a qualified original-model canonical audit and gap at most
0.0001. Missing points, timeouts, failed audits and worker failures retain their
own dispositions. The resulting supplementary `collection.json` is reported
separately; it does not rewrite the primary collector or admit the whole dataset.

## Validation boundary

Offline tests use invented API and scheduler responses. They cover exact profile
and input scope, one-call admission, mandatory post-rounding rejection, admission
limits, queue dependencies, release of only the new job, queue drift and ambiguous
submission. No real model optimisation, license acquisition or HPC operation is
performed by these tests. Exact-source CI precedes delivery of the executable.

References: [IntegralityFocus](https://docs.gurobi.com/projects/optimizer/en/current/reference/parameters.html#integralityfocus),
[Slurm dependencies](https://slurm.schedmd.com/sbatch.html#OPT_dependency).
