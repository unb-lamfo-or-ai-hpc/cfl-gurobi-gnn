# S2 production environment and resource qualification preparation

Status, 26 November 2026: prepared for author review and staged CLI execution. No production environment has been qualified by this preparation, no job has been submitted, and no scientific call is released. PR104 and PR105 were approved and integrated into `develop`; PR105 merge is `d50a71b1254afa66f2d60869adc0d8472a95816a`. The local five-cell S1-B qualification at `dab3b99ef8172d320223d05f74155eeeac063768` remains historical evidence with its original scope. Existing S1-A/S1-B files, receipts, sealed contracts and scientific protocol are preserved.

The isolated package `cfl_gnn.mvp3.production`, entry `scripts/mvp3/qualify_production.py`, preparation wrapper `scripts/mvp3/prepare_production.ps1` and current policy `configs/mvp3/production/v3.json` prepare separate, explicit stages. The v1/v2 policies and previous packets remain historical. Importing components does not load gurobipy, create a native environment or contact Slurm. The frozen runtime never calls SSH, SCP, sbatch or scancel; it renders submission proposals. A separate author-owned `scripts/mvp3/submit_production_qualification.py` may issue the bounded scheduler requests described below only during a specifically released author CLI invocation, never through agent HPC access.

## Exact plan review and author CLI release preparation - 30 November 2026

The returned plan0c9737db binds source66f6137 and the reviewed supplementary interpreter. Its canonical plan SHA256 d7aef48a, independent identity digest and both script byte hashes were replayed; every SBATCH directive and complete worker argv matches the two fixed resource profiles. The [sanitized receipt](s2-plan-review-20261130.json) retains identities and budgets without publishing raw account/node inventory. There have been zero test-only checks, submissions and native calls. The proposed maximum remains two synthetic20-binary calls, ten native seconds each, five minutes per job,192/384GiB,32 physical/64 logical CPUs, zero GPU and no retry. Explicit author CLI release is still pending.

The separate submission operator is a prepared author command, not an agent HPC client. Before any scheduler request it requires the explicit release/attestation flag, a specific author reference, exact operator source/hash, unchanged plan/manifest/script hashes, the reviewed interpreter and current dependency metadata. The author must have no other researcher/project Gurobi sessions while these jobs are pending or active. That human statement is not a cluster-wide observation of other users' sessions. A live own-job query must be empty. SBATCH_/SRUN_ option overrides are removed only in child environments; the parent environment is unchanged.

Both `sbatch --test-only` requests must succeed before any submission. The [Slurm22.05.11 manual](https://raw.githubusercontent.com/SchedMD/slurm/slurm-22-05-11-1/doc/man/man1/sbatch.1) describes this validation/estimate mode as non-submitting. The operator then creates an exclusive per-plan submission-intent latch and attempts each reviewed `sbatch --parsable` once. It retains intent before each request, separate stdout/stderr, parsed IDs and partial failures. Client timeouts or ambiguous responses may mean a job was accepted without a returned ID; no retry, resubmission or automatic cancel follows. A failed job does not automatically cancel another already submitted job. Duplicate execution is blocked by the exclusive operator directory/latch.

The old plan's preparation-only approval_reference remains immutable. Actual author release, operator source/hash and job IDs are recorded separately and bound to the exact plan SHA256. A submission receipt records requests/IDs and leaves observed optimize counts unknown; only later closed-job worker evidence can establish those counts and technical qualification. Author submission authority is not scientific release. Operator tests use scheduler doubles only, including denied/pending release, live own jobs, changed scripts, failed test-only requests, uncertain submission, partial success, duplicate execution and child-environment isolation. No Slurm or Gurobi is called by those tests.

## Isolated discovery received - 30 November 2026

The returned source66f6137 discovery confirms isolated metadata14.0.0 and prefix module origin with user site disabled, successful read commands, all 66 names/stored sizes and zero Env/optimise/job/scientific activity. jsonschema/gurobi-logtools are still missing. The [supplement runbook](s2-environment-supplement.md) prepares a new, hash-locked dependency venv inside the existing dedicated run, without replacing original installations. Its standalone author recipe reuses the unchanged source66 runtime after manifest verification and returns fresh discovery for the new interpreter. No install, native call, remote access or merge is executed by the agent. Earlier dated descriptions below remain history.

## Received discovery and strict environment gate - 28 November 2026

The returned source7cc1ecb inventory completed without read-command errors and reports no Env/start/optimise/job activity. All 66 expected stored names/sizes are present; neither byte identity nor scientific input readiness is inferred. The named G14 Python3.13.15 interpreter reports gurobipy distribution metadata13.0.2, and jsonschema/gurobi-logtools are absent. License-path existence is recorded, without license use. The installed historical checkout remains the recorded61ba422c source.

The current generator correctly blocks proposal creation when gurobipy metadata differs from14.0.0. It must not be relaxed to accept13. Environment names are not version proof; duplicate metadata, search-path shadowing or changed installation remain possible explanations until provenance is inspected. The read-only provenance helper records Python prefixes/search paths, selected path environment variables, all visible gurobipy metadata installations and the module specification origin. It does not import the solver, query a native version, create Env or open a license. Native-version evidence remains explicitly unavailable at this stage. An author diagnostic can run that inspection in the already created dedicated run, without package installation or source replacement.

The author's follow-up audit confirms shadowing: the user-site13.0.2 installation precedes the prefix's14.0.0 installation and supplies the module specification. A reinstall or removal is not the first response. Preserve both and use explicit `python -I -B` for production launchers, the Windows preparation child, Slurm jobs and owned probes. The portable entry deliberately inserts its reviewed source directory, so isolation does not require using the old installed CFL checkout. Discovery records isolation/user-site flags; plan admission requires isolated evidence, and native admission/closed-return collection verify that state again. Nonisolated calls or returns are rejected. GRB_LICENSE_FILE is not a Python search-path variable and remains explicitly passed to the worker.

The next author check is metadata-only under -I: confirm the selected14.0.0 distribution/module origin, disabled user site and remaining dependency gaps without importing Gurobi, starting Env, reading a license or installing anything. A successful metadata check is not native DLL/license or compute-node qualification. Python's [isolated-mode documentation](https://docs.python.org/3.13/using/cmdline.html#cmdoption-I) describes the search-path and PYTHON-environment effects; it does not remove installed packages. Tests use real tiny child interpreters with invented user-site/PYTHONPATH shadow modules, never the solver.

The scheduler inventory also shows separate Intel256/512 partitions. The former common-partition interface cannot represent those resources. V3 requires `--intel-256-partition` and `--intel-512-partition`, validates account/QOS/node membership independently for each, binds each slot to its partition and emits the corresponding SBATCH directive. Worker admission compares the actual partition to its own slot. Partition QOS metadata must not be substituted for the user's observed QOS association. Candidate state is a snapshot; actual resource qualification remains a separate compute-node gate.

No environment is changed by this reconciliation. If dependency preparation remains necessary after isolated inspection, any proposed supplementary environment must use a new directory inside the dedicated project, with a concrete author CLI release, explicit dependencies and preserved logs; the original interpreter and user site remain untouched. A corrected invocation/environment then needs fresh exact-source isolated discovery before native proposals. The two technical calls and all 177 scientific calls remain unreleased.

## Dedicated execution directory - author correction, 27 November 2026

Use `/home/vrrcelestino/cfl-gurobi-gnn-mvp30` for all new MVP3 artifacts. Nothing is transferred directly into `/home/vrrcelestino`. `prepare` now generates the author directory-creation command, discovery launcher and `handoff.json` from the same tested source, instead of relying on a separate private script renderer.

First execute the generated creation block in the author's CLI. It creates the project, `incoming`, `runs` and an exclusive `incoming/<source-prefix>` directory. Existing source namespaces are not overwritten. Then manually transfer only the TAR and generated discovery script into that incoming directory. The script verifies its own location, checks the TAR SHA256, creates an exclusive `runs/<source-prefix>`, changes into it and extracts the bundle there. The creation command and discovery script are prepared offline; the agent performs no remote creation or transfer.

The v2 CLI accepts `--execution-root`, defaulting to this project path. Discovery, proposal generation, plan admission, workers and collection reject runtime paths outside its `runs` tree, including sibling-prefix collisions, traversal and symlink escapes. Inputs such as the original dataset, interpreter, license and installed checkout are read-only external references. Source manifests, discovery and plans bind the execution root. The CLI changes into the run directory; Slurm uses an explicit `--chdir` and the child uses its attempt directory. No temporary source or result is staged in the home root.

The 26 November packet and its direct-home transfer command are superseded and preserved only as history. Its CI/manifest receipt does not qualify the changed v2 source; the replacement packet needs its own exact-source CI receipt.

## License and environment routes

On Windows the preparation wrapper sets `GRB_LICENSE_FILE=C:\gurobi1400\gurobi.lic` in the Python child using `ProcessStartInfo.Environment`. It does not change the parent's environment or PowerShell profile. Preparation checks existence only; it never opens, copies or hashes license contents and never starts Gurobi.

The previously recorded NPAD routes are `/home/vrrcelestino/venv313_g14/bin/python` and `/home/vrrcelestino/cfl-gurobi-gnn/secrets/gurobi.lic`. The Linux batch child sets `GRB_LICENSE_FILE` to that existing own-project Linux path. The Windows license is not transferred. The original `/home/vrrcelestino/venv313` and installed home checkout are left intact. Their recorded state is context, not fresh qualification. No package installation or environment mutation is included.

The portable source bundle is built from Git blobs at an exact clean commit with a receipt for nine successful CI jobs. It includes only the MVP3 source, entries and versioned configuration; no data, private returns, license or Git directory. Archive and external manifest SHA256 values bind the transferred bytes. Runtime rechecks the exact file set, sizes and hashes. Use only new private ASCII run directories inside the dedicated project, outside the installed checkout. Outputs must be outside the extracted bundle; Python bytecode generation is disabled. Preserve the original archive, manifest, CI receipt and every stage output.

## Proposed technical budget, separate from 177 scientific calls

| Profile | Prospective family | Allocation | Maximum native work |
| --- | --- | --- | --- |
| intel-256 | easy/medium | One exclusive Intel node, 2 sockets x 16 physical cores x SMT2, 1 task, 64 logical CPUs, 192 GiB, zero GPUs | One synthetic 20-binary root call, 10 native seconds |
| intel-512 | hard | Same CPU topology, 384 GiB, zero GPUs | One synthetic 20-binary root call, 10 native seconds |

There are exactly two prospective slots, at most two jobs and two native sessions within this plan, one call per slot, a 60-second child wall guard and a five-minute Slurm limit per job. The observed raw log guard is 16 MiB; it is not an OS disk quota. All attempts use exclusive new output directories, durable intent before optimize, sealed receipts, no requeue, no retry and no resume that overwrites an attempt. Failed admission can consume zero calls, but still consumes that attempt's output namespace.

The author must confirm that no other Gurobi sessions or unrelated jobs are active before separately releasing submission. Own-job snapshots are checked at discovery and admission; they cannot prove the global absence of other sessions or prevent future activity outside this plan. This limitation is retained in receipts.

The synthetic probe preserves `Threads=0`, `ConcurrentMIP=1`, `Seed=42` and the approved root parameters, changing only the technical TimeLimit to 10 seconds. No primary input path, training or inference is accepted. Native defaults, including typed infinities, and every noncredential effective parameter are retained. The original fixture is independently identified and its captured root vector is replayed against original rows and bounds.

## Author stage 1: read-only discovery

The review handoff supplies a concrete source commit, portable archive, SHA256 values and a single discovery command. Manually transfer the archive using the established author workflow. Verify its supplied SHA256 before extracting into an exclusive new directory. Do not clone over or update the installed home project. The concrete command uses these arguments:

```bash
GRB_LICENSE_FILE=/home/vrrcelestino/cfl-gurobi-gnn/secrets/gurobi.lic \
  /home/vrrcelestino/venv313_g14/bin/python -I -B \
  /home/vrrcelestino/cfl-gurobi-gnn-mvp30/runs/SOURCE/bundle/scripts/mvp3/qualify_production.py \
  --bundle /home/vrrcelestino/cfl-gurobi-gnn-mvp30/runs/SOURCE/bundle \
  --manifest-sha256 MANIFEST_SHA256 \
  --execution-root /home/vrrcelestino/cfl-gurobi-gnn-mvp30 \
  discover --output /home/vrrcelestino/cfl-gurobi-gnn-mvp30/runs/SOURCE/discovery \
  --license-file /home/vrrcelestino/cfl-gurobi-gnn/secrets/gurobi.lic \
  --installed-repo /home/vrrcelestino/cfl-gurobi-gnn \
  --data-root /home/Projeto_LAMFO_LAPPS/data/CFL
```

This stage uses bounded, read-only scontrol, squeue, sacctmgr and installed-Git HEAD reads, plus Python distribution metadata and license-path existence. It creates no Env, makes no optimize call and submits no job. The private `discovery.json` records current Slurm version, selected resource/configuration fields, own account/QOS associations, own jobs, target package metadata, installed source and candidate nodes. It strips unselected scheduler configuration fields; license contents and credential parameters are excluded. A command failure records its missing reason and blocks proposal generation. Do not retry automatically or substitute guessed historical values.

Production data inventory checks only names and stored sizes against the 66-parent catalogue; it never opens, hashes or decompresses inputs. Available output filesystem bytes/inodes are recorded, with quotas explicitly unverified. Neither check establishes scientific input readiness.

Return `discovery.json` for review. Historical compute/preempt defaults and node names are not silently selected. Missing deployment dependencies remain an explicit environment preparation gap even if a later tiny native probe succeeds. Inventory alone does not qualify native license initialization, compute-node resources or scientific S2 readiness.

## Author stage 2: render and review allocation proposals

After reviewing a fresh eligible Gurobi14 discovery, use `plan` with its path, a new output directory, one observed partition and node per profile, the observed account/QOS, pinned Python/license paths and an explicit prospective author approval reference. The parser's `--help` lists every mandatory argument. The reference is external author context, not a machine-generated signature or permission inferred from this document.

`plan` verifies exact source, complete discovery, closed own-job snapshot, Gurobi 14.0.0 metadata, license path and observed account/QOS/node membership. It writes immutable `plan.json`, its SHA256, two `.sbs` files and `proposal.json`. The latter includes exact `sbatch --test-only` and prospective submission strings, but executes neither. `--test-only` itself is an author scheduler interaction and requires the corresponding CLI decision. No guessed account, QOS or node appears in the generated commands.

For the recorded Slurm 22.05.11 interface, the job output represents JOB_SHARED_NONE as OverSubscribe=NO. Admission checks that value together with the complete node CPU allocation; the partition configuration word EXCLUSIVE must not be expected as the only job-output spelling. The old formatter also emits TRES instead of AllocTRES and can fall back to request text. Legacy TRES is admitted only for the RUNNING job with independent actual per-node Nodes/CPU_IDs/Mem corroboration; a request string alone cannot qualify allocation. Newer AllocTRES remains supported. See the [pinned job formatter](https://github.com/SchedMD/slurm/blob/slurm-22-05-11-1/src/api/job_info.c) and [pinned sharing formatter](https://github.com/SchedMD/slurm/blob/slurm-22-05-11-1/src/common/slurm_protocol_defs.c). Fresh discovery still establishes the actual target version.

Review all bytes and budgets before releasing either submission. The reviewed bundle path and manifest are bound into the plan; worker admission rejects another bundle, source, policy, interpreter, node, partition, account or QOS. Preserve proposal scripts and command output. If test-only or submission fails, keep that evidence and request a new concrete decision before another attempt.

## Author stage 3: separately released compute probes

Submit only the two reviewed scripts, after a specific author CLI release. Neither preparing the plan nor a source merge grants that release. The entry uses srun with one task, 64 CPUs, SMT2 and CPU binding. Admission precedes native initialization and records:

- Actual RUNNING job identity, own UID, one reviewed Intel node, exclusive allocation, 64 logical CPUs and the exact CPU/memory AllocTRES reservation, no GPU, five-minute limit and zero restarts.
- Effective process affinity, per-CPU sysfs package/core/sibling topology: 32 physical cores, two packages, 16 cores each, both SMT siblings available.
- PID membership in the exact job memory cgroup, v1 or v2 mount mapping, complete readable ancestor limit chain, requested enforced memory limit and kernel job peak counter. For v1, the kernel's hierarchical_memory_limit must agree with the computed chain; disabled hierarchy cannot imply an enforced ancestor cap. A hidden ancestor hierarchy or unavailable peak is ineligible, with no relaxation to scheduler samples.
- Native Gurobi 14.0.0, fresh original model, original identity before/after optimize, parameter/default snapshot, full root vector, root audit and native automatic-thread header. The expected header is 32 physical cores, 64 logical processors, up to 32 threads.

`Threads=0` has a documented automatic soft ceiling of 32. Allocation, native header and observed activity are separate facts. Task CPU ticks and actual-thread messages are retained with sampling limitations; a tiny model need not use every available thread. The kernel peak is the last live observation before worker exit, not a post-teardown counter. Scheduler MaxRSS is collected separately, including step rows, and must not be relabelled as kernel peak memory.

## Author stage 4: closed-job reconciliation

After both jobs are terminal, invoke `collect` with the exact plan path/SHA256 and a new output directory. Collection verifies source and plan bindings, admission/log/attempt seals, one durable intent and one return per slot, exact tiny-model identity, native parameter profile, independent full-vector replay and actual parent `sacct` COMPLETED / 0:0 accounting at the reviewed node with the required resources. Missing accounting, failed jobs, altered evidence and partial returns stay ineligible; there is no repair, automatic retry or invented result.

Even a successful review sets `scientific_S2_released=false`, `real_CFL_memory_or_performance_qualified=false` and `real_CFL_license_size_capacity_qualified=false`. These probes establish narrow technical compatibility and enforcement of the proposed resource envelopes. A 20-binary model tests license initialization/use but cannot establish license capacity for the much larger CFL models. The probes do not saturate RAM, demonstrate CFL runtime/scalability, verify production input contents, qualify a learned predictor or release the primary 177 calls. Original compressed data and the accepted decoded-equivalence provenance remain untouched; there is no repeated decompression/hash gate. Actual input and license-size admission remain explicit follow-on gates before scientific collection.

The follow-on S2 scientific collection needs its own concrete input/clock/admission plan and author release. Keep failures, raw private logs, scheduler returns and all earlier evidence intact. Main, the installed HPC checkout and original environment remain unchanged throughout this preparation.

## Offline validation and references

The MVP3 test suite uses API doubles and synthetic cgroup/Slurm/Git fixtures. It covers v1/v2 membership and incomplete limits, topology/affinity/resource rejection, source/plan/receipt mutation, exact bounded proposals, native admission before Env, one-call accounting, independent root replay, missing/altered scheduler evidence and continued scientific nonrelease. CI runs on Windows/Linux with Python 3.10/3.13 alongside the historical evidence suite. No native or scheduler execution is part of these checks.

Primary interface references: [Gurobi parameters](https://docs.gurobi.com/projects/optimizer/en/current/reference/parameters.html), [Slurm sbatch](https://slurm.schedmd.com/sbatch.html), [CPU management](https://slurm.schedmd.com/cpu_management.html), [sacct](https://slurm.schedmd.com/sacct.html), [Linux cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html) and [legacy v1 memory documentation](https://docs.kernel.org/admin-guide/cgroup-v1/memory.html). The legacy v1 text flags its age; qualification uses the target's observed interface and does not infer features from a documentation version.
