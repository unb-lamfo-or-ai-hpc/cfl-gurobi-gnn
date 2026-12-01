# Five queued jobs, one CFL session

The author permits five submitted CFL jobs within a shared ten-job work budget.
The Gurobi limit is two sessions globally. The author explicitly selected one
session per project while Agrologistic is active. Its DET/STO submissions must
respect that allocation too; this operator does not modify Agrologistic jobs.
The NPAD QOS values MaxJobsPU=10 and MaxSubmitPU=100 are distinct from this work
budget. No QOS or account change is requested.

`scripts/mvp3/continue_easy_queue.py` is an additive author-CLI operator for the
existing easy cohort. It reuses the supplementary isolated interpreter and
scientific source `faa99d433e70b03b00c961345a6f07ca81f60686` already installed
under the dedicated CFL execution directory. The original worker, parameters,
models, resources, license routing and native auditor are unchanged. No source
archive, package installation or synthetic qualification is needed.

The operator creates `easy-E2-E29-01/queue5-serial-20261201`, preserves a copy of
the prior progress, and starts a detached service controller. It verifies the
old shell's command/owner, pauses only that shell and waits for its current pair
to finish and produce its collection. Then it retires only the service shell.
It does not signal a Python scientific worker, cancel a Slurm job or repeat a
submitted cell. If a prior pair lacks its collection or a stable handover cannot
be established, it restores the old shell and reports the condition. Historical
driver-status/log files remain evidence of the retired controller; new status
and logs live in the new operator directory.

Remaining E2–E29 labels are prepared as single-cell batches in new directories.
Confirmed retained label cells are never resubmitted. Up to five CFL jobs may
be pending/running, and up to ten jobs across the user may be pending/running.
Each submission after the first depends on `afterany` of its predecessor, so
only one CFL job can run at a time even while the service controller is asleep
or disconnected. A failed predecessor allows the next job to proceed. No new
concurrent CFL submission controller should be started during this chain.

An explicit `GurobiError` in a worker receipt permits one retry in a fresh batch,
after remaining primary cases. The failed attempt remains in the progress
history and in its original directory. The worker still makes at most one
`optimize` call per attempt. Retries add calls, not distinct primary cells. No
retry is selected for a better gap, a timeout, an invalid audit or an ambiguous
Slurm submission. A second Gurobi failure remains an unresolved result and does
not stop later cells. Unknown sbatch outcomes still stop the dispatcher without
replaying the command; confirmed IDs and intents remain available for review.

Progress retains the familiar counts/cells and adds `attempts`, retry counts,
and scheduling policy under schema `mvp3-s2-easy-cohort-progress-v2`. The first
accepted result per cell is retained. Failed attempts remain visible even if
their retry succeeds. An incomplete native return count is marked incomplete,
never inferred from scheduler completion. Full S2 dataset acceptance remains
false: finishing easy instances does not complete medium/hard coverage or S3.

Transfer only `continue_easy_queue.py` into
`/home/vrrcelestino/cfl-gurobi-gnn-mvp30/incoming/`, then run it with the existing
supplementary Python using `-I -B`. It produces a controller PID and the exact
new status/log paths. It is safe to invoke after the old easy driver finishes:
if all labels are retained, no new scientific jobs are submitted. Repeating
this operator invocation is refused by its existing output directory.

Offline scheduler doubles exercise window limits, dependency chaining across
poll cycles, failure continuation, one retry with distinct evidence, no retry
of other errors, ambiguous submission preservation, model matching, wrong PID
refusal and restoring/retiring only the old shell. POSIX handover cases execute
on Linux CI. No real Gurobi, scheduler or HPC operation is executed by tests.
