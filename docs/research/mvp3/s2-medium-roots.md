# Six commands for thirty medium roots

The author requested six commands of five medium jobs after the easy cohort
completed (30 roots and30 audited labels, driver exit0). The easy-only queue5
operator was explicitly ignored and is retained as historical preparation.

`scripts/mvp3/medium_roots.py --batch N`, for N=1 through6, prepares/submits these
original root-relaxation slots: M0–M4, M5–M9, M10–M14, M15–M19, M20–M24, M25–M29.
These are30 primary calls within the frozen177-cell plan. They do not include
medium labels: a later label pass preserves the scientific/resource separation
already used for easy. Each job remains one original model, one native call,
intel-256/192GiB/64 logical CPUs/one exclusive node/zero GPU,8h native/12h Slurm.
The installed source faa99d433e70b03b00c961345a6f07ca81f60686 and its independent
root auditor are reused unchanged under the existing isolated supplementary
Python. GRB_LICENSE_FILE routes the existing Linux license without reading it.

Transfer only this new script into the dedicated CFL incoming directory. The
six author-CLI commands may be pasted together: each starts a detached service
controller and prints its PID/log/status paths. Batch N waits for the previous
batch's driver-status exit0 before submitting anything. A failed scientific
result is retained and does not make the controller fail; an ambiguous Slurm
submission does. Its later batches then report the previous controller error
without submitting/replaying jobs. Do not repeat a starter command: its existing
batch directory intentionally refuses duplicate execution.

Five original Slurm jobs are submitted by each command. They are chained with
afterany so only one CFL job runs, even if the service controller disconnects.
The next batch starts only after all five jobs are terminal and collected.
There are at most five queued CFL jobs and ten pending/running jobs shared with
Agrologistic. The author chose one Gurobi session per project; its other
controller must also observe its single-session allocation. These limits do not
change the NPAD QOS, scientific parameters, split or Gurobi license.

Confirmed GurobiError failures receive at most one separately recorded retry,
only after all30 primary jobs have been processed. These extra jobs are batched
up to five, chained in the same serial lane, and driven by the sixth controller.
The original attempts remain visible. A valid missing root, scientific audit
failure, timeout or unknown scheduler response does not trigger a retry for a
better outcome. A second GurobiError remains explicit and does not loop.

The dedicated output is under the installed scientific run:
`runs/s2-academic-faa99d433e70/medium-roots-M0-M29-01/`. It contains policy.json,
batch-01-M0-M4 through batch-06-M25-M29, their preserved per-parent plans,
releases, submission IDs, scientific attempts, accounting, collections and
driver status. medium-progress.json reports all returned primary/retry metadata,
unique accepted roots, failures and native-count completeness. Labels and full
S2 acceptance remain false. Easy output and historical environments are intact.

Offline tests exercise six nonoverlapping groups, thirty distinct scientific
cells, five queued jobs, afterany chaining, predecessor status, retry ordering
and preservation, explicit unavailable outcomes, ambiguous submission refusal
and the completed-easy prerequisite. Scheduler/native calls are doubles; no
actual HPC, Gurobi or research input is executed by tests.
