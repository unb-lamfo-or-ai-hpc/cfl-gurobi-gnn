# S2 callback capture limit and separate label repair

M2 and M3 filled the application's one-million-frame journal. The old observer
treated the presence of a `candidate_vector` key as mandatory evidence even when
its descriptor said that the intermediate-vector quota was exhausted. A later
MIPSOL callback could therefore request solver termination for optional telemetry.
The name `CaptureLimit` belongs to this Python implementation, not Gurobi.

## Received observations

The author supplied a new `informe66.json` snapshot dated 2 December 2026,
11:47:11 UTC, with 60 summarized root vectors, 32 accepted labels and no extractor
errors. The accompanying M2/M3 diagnostic agrees with the collected runtime,
status and gap. M0/M1 accepted labels and all easy/root artifacts remain valid
within their prior scopes; the full S2 dataset is still incomplete.

| Parent | Native status | Native runtime, s | Final gap, fraction | Frames retained | Events dropped | Final audit |
|---|---:|---:|---:|---:|---:|---|
| M2 | 11 | 16447.117425 | 0.011318004671 | 1000000 | 106888 | unqualified |
| M3 | 9 | 28801.255423 | 0.014747958461 | 1000000 | 7646 | qualified |

Both observer receipts report `CaptureLimit/mandatory_point_event_limit`.
For M2 the application called `terminate` before its eight-hour limit. M3 also
returned TIME_LIMIT at eight hours; its final status alone does not order the
capture-failure and time-limit requests. COMPLETED/0:0 accounting does not make
either point an accepted terminal-target label.

M2 has a separate numerical issue. Canonicalization changed one integer variable
by about 2.609819e-7; the resulting point violated an original row by
2.087856e-4, exceeding the 1e-6 row tolerance. This does not establish that the
stored raw point is exactly infeasible. It establishes that the audited canonical
point is unqualified. No tolerance, bound or constraint is relaxed to accept it.

## Application repair

Historical `observer.py`, `native.py`, the executed academic worker and the sealed
v1 bundle remain unchanged. Additive `observer_v2.py` and `native_capture_v2.py`
provide a separately identified implementation. The latter retains the original
native admission/audit implementation and adds only the new observer and a
bounded supplementary-label admission mode.

The v2 observer samples routine progress at one native second per callback type.
It still checks every eligible observation for the four target gaps, retaining
first-observed crossings outside the periodic sampling rule. MIPSOL scalar
events are retained, while a full intermediate vector is copied only when its
declared quota is available. The final vector and its independent audit remain
separate mandatory artifacts after the sole optimize call.

Saturating optional progress now sets an explicit saturation indicator and drop
counts instead of terminating incumbent-label search. Small threshold summaries
also persist in the final native receipt. A required root-vector event still
cannot be silently discarded. File/I/O or other callback exceptions remain
failures, rather than being reclassified as successful complete capture.

Sampling persisted progress does not make the continuous crossing time exact.
Intermediate incumbents are not independently audited by scalar threshold
tracking. The full telemetry stream is not claimed when records were suppressed
or dropped. Changing callback overhead can affect measured runtime, so it is not
evidence of an algorithmic MILP speedup across logger versions.

## Bounded supplementary proposal

The author requested considering longer attempts. Prepare one fresh call each
for M2/M3, specifically because of their confirmed capture failures, using the
corrected implementation, TimeLimit=43200 seconds and 14 hours Slurm per job.
All other solver parameters, seed42, original models, MINIMIZE, model identities,
audits and resource class remain unchanged. No Start or prior solver state is
reused. The increase from eight to twelve hours does not guarantee the target
gap or an audited label.

`scripts/mvp3/repair_medium_capture.py` admits only these two parents. It starts
from a new dedicated directory, waits for the existing sixth medium-label
controller to close, and executes the two supplementary jobs serially within
the shared work budget. It neither replaces the running source nor cancels,
holds or resubmits existing jobs. It refuses a second launch into the same
attempt directory, preserves an uncertain submission intent, and never retries
its own supplementary attempt automatically.

The maximum addition is two optimize calls, 24 solver-hours and 28 reserved
job-hours. These are additional attempts, not two new distinct cells within the
177-cell primary plan. Original failures stay in the data. Supplementary times
must not replace primary times in equal-budget comparisons or be selected as
the fastest/best retrospective repeat. Successful labels require the unchanged
independent audit, target gap and identity match to the retained root.

This proposal does not change the existing medium campaign, the other project's
single Gurobi session, the hard cohort, training or B/R/G evaluation. Manual
execution is owned by the author; no HPC/native activity is performed by the
agent. Offline tests are implementation evidence, not native qualification.

## Gurobot assessment and official documentation

The supplied Gurobot response correctly locates the event cap in application
code and correctly separates it from TimeLimit. Some suggestions need adapting:

* The existing journal already streams to disk with flush/fsync; replacing a
  hypothetical in-memory list does not remove its explicit event-count gate.
* DisplayInterval controls log-line frequency. It does not replace the custom
  journal policy, the root vector, the final-vector audit or the four callback
  threshold measurements. Existing Slurm stdout already preserves native logs.
* Callback count is not node count. MIPNODE can occur once per root cut pass,
  and this journal also receives other callback types.
* Periodic sampling must not suppress the separately tracked gap crossings.
* The additional twelve-hour budget and M2's numerical audit need separate
  treatment; neither is solved merely by removing a logging cap.

Official sources checked on 2 December 2026:

* [Python callbacks](https://docs.gurobi.com/projects/optimizer/en/current/reference/python/callback.html).
* [Callback codes and root cut-pass behavior](https://docs.gurobi.com/projects/optimizer/en/current/reference/numericcodes/callbacks.html).
* [Status codes: TIME_LIMIT=9 and INTERRUPTED=11](https://docs.gurobi.com/projects/optimizer/en/current/reference/numericcodes/statuscodes.html).
* [DisplayInterval and TimeLimit](https://docs.gurobi.com/projects/optimizer/en/current/reference/parameters.html).

## Required later integration into article and appendices

The author explicitly requested that this analysis and its outcomes be documented
in the article and appendices after the results arrive. Keep this requirement in
the continuity checkpoint; do not claim that the manuscript has already changed.

1. Methods: explain original and corrected instrumentation, their version/date,
   callback sampling, mandatory vs optional evidence, measurement clocks and
   limits. Identify the correction as a post-observation software repair.
2. Results: retain both original failures with statuses, gaps, frame/drop counts,
   M2 canonical audit limitations, eligibility and denominators. Distinguish the
   requested termination from a valid time-limit result.
3. Supplementary attempts: report each new source/configuration, fresh model,
   job ID, audit, actual outcome and additional call budget. Report failures and
   unavailability too; do not retroactively replace the primary observations.
4. Computational costs: include failed and supplementary calls, callback/I/O
   overhead when measured, and preparation/audit time under their proper clocks.
   Do not infer a logging-overhead speedup or restart benefit without measurement.
5. Reproducibility appendix: record parameters, source differences, policies,
   code pointers, input/model/root-label identities and retained attempt paths or
   sanitized references. Explain threshold observations vs final upper bounds.
6. Limitations: explain incomplete trajectories, numerical feasibility and any
   effect of longer label-generation budgets on coverage. Keep a common declared
   instrumentation version and solver budget within future paired B/R/G tests.

The presentation changes remain deferred until medium consolidation; the final
Informe_66 PDF/CSV revision remains deferred until all requested returns arrive.
