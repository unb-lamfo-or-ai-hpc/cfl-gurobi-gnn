# Medium label pass

The label operator is additive: the executed medium_roots.py source36c7660,
installed faa99d4 scientific workers, existing environments and all easy/root
results remain unchanged. The author resumed work after receiving27 accepted
medium roots with no retries or scientific problems. Preparing the next pass
does not imply the remaining roots or any labels have already completed.

Transfer medium_labels.py into the dedicated CFL incoming directory. Its six
commands (`--batch 1` through `--batch 6`) cover M0–M4 through M25–M29, with five
original incumbent-label jobs per command. Each starts a detached controller.
The first waits for the root cohort's sixth driver status to be exit0 and for
all30 original medium roots to be accepted. Subsequent controllers wait for
their preceding label batch. The user may enter all six commands together;
only five CFL jobs are queued and one CFL job executes at a time. Agrologistic
must retain its one-session allocation within the shared two-session limit.

The scientific stage is incumbent, using the same S1 native session and audit
as easy labels. Effective sense is MINIMIZE. The frozen profile is Method=-1,
Threads=0,ConcurrentMIP=1,Seed=42,TimeLimit=28800,MIPFocus=0,Presolve=-1,
Heuristics=.05,MIPGap=.0001. Presolve=0 and Heuristics=0 belong to the earlier
root feature stage; they are not silently carried into this label pass.
Resources remain intel-256,192GiB,64 logical CPUs,one exclusive node,zero GPU
and12h Slurm. Existing GRB_LICENSE_FILE routing is reused without reading its
contents or requalifying the environment.

A label requires the existing independent row/bound/integrality/objective
audit, original-model/input/source linkage, gap at most.0001 and terminal
COMPLETED/0:0 accounting. The operator additionally checks that every accepted
label's full model identity matches its corresponding retained root. Missing
incumbents, valid timeouts, above-target gaps and invalid audits stay explicit;
they are not rerun to select a favorable observation. A confirmed GurobiError
permits at most one fresh attempt after all30 primaries, preserving the failed
attempt. afterany chaining lets later cases proceed on worker failure. An
unknown scheduler submission is never replayed.

New output is `runs/s2-academic-faa99d433e70/medium-labels-M0-M29-01/`, with
medium-labels-progress.json, batch collections, preserved attempts and final
driver statuses. Full S2 acceptance remains false because hard coverage is
still outstanding. No hard job, GNN training, guidance or evaluation is part
of these commands. Manual invocation is controlled by the author; the agent
prepares/tests the script and never accesses the HPC or starts the solver.

Offline tests cover30 distinct medium label slots, five-job queue windows,
serial afterany dependencies, predecessor/root closure, preserved one-time
Gurobi retries, unknown-submission refusal and model mismatch rejection.
