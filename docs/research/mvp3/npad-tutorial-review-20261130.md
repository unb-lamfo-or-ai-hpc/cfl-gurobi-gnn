# NPAD tutorial review before S2 submission — 30 November 2026

The researcher requested review of the complete [NPAD tutorial index](https://npad.ufrn.br/tutorials/) before submission. The index and its 20 linked tutorial articles were fetched from the public website and their textual content reviewed. Private local snapshots and URL/content hashes preserve the consulted material. No SSH connection, NPAD account access, tutorial example execution, scheduler request or native Gurobi call was performed during this review. No submission has been released.

The review does not change the received plan 0c9737db, SHA256 `d7aef48a88580363651a02ff9b6a74f3f78330948da933bbc2c4b40be200f1fe`, its source 66 workers, the operator at source 27fe986 or the approved scientific/resource contract. The prepared command remains blocked pending specific author CLI release and the no-other-project-Gurobi-session attestation.

## Submission directives, tasks and hardware threads

The [multithreading/multiple-node tutorial](https://npad.ufrn.br/tutorials/intermediate/introduction_part_3/) distinguishes CPUs assigned to a task from tasks distributed over nodes. The reviewed job files already contain:

```bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=64
#SBATCH --threads-per-core=2
#SBATCH --exclusive
```

These describe one task in one node for each technical job. The [MPI tutorial](https://npad.ufrn.br/tutorials/advanced/mpi/) explains that nodes 2 with tasks-per-node 2 starts four processes. That example must not be copied into this one-call-per-profile qualification. There is no MPI/distributed-Gurobi or job-array release.

The [OpenMP tutorial](https://npad.ufrn.br/tutorials/advanced/openmp/) explicitly distinguishes physical cores from their two hardware threads. For the observed target topology, two sockets × 16 physical cores × SMT2 yields 32 physical cores and 64 logical CPUs. Thus 64 CPUs per task is the deliberate request for this profile; the tutorial's generic 32-CPU example does not establish 32 physical cores under default SMT. Adding compute_bound would change affinity/SMT semantics and the current admission contract, so it is not silently added. Gurobi remains governed by its frozen native Threads=0 setting; OpenMP environment examples are not substituted for that parameter.

`NumNodes=1-1` is not an SBATCH directive in either received script. In the [pinned Slurm 22.05.11 job formatter](https://github.com/SchedMD/slurm/blob/slurm-22-05-11-1/src/api/job_info.c), pending jobs can display minimum/maximum node bounds as a range, including 1-1. The running-job branch prints the actual count. Existing admission requires RUNNING plus one observed node, actual CPU/TRES/affinity and memory enforcement; a pending request is not accepted as allocation proof. The valid request syntax is `#SBATCH --nodes=1` for the reviewed one-node jobs.

## GPUs and separate GNN qualification

The [GPU tutorial](https://npad.ufrn.br/tutorials/intermediate/gpu/) requests devices explicitly through `--gpus-per-node` in a GPU partition and configures host CPUs separately. Its PyTorch examples do not make a multi-GPU allocation automatically execute distributed training. The current qualification is explicitly CPU-only and requests zero GPUs. A future GNN GPU qualification requires its own budget, current authorized partition/device inventory and compute-node driver/CUDA/framework/device evidence. It is not released by reading the tutorial or by metadata showing a CUDA-enabled PyTorch package. The shared conda gpu environment and example CUDA versions are not substituted for the reviewed private environment.

## Other operational conclusions

| Tutorial area | Application to this handoff |
| --- | --- |
| [Introduction 1](https://npad.ufrn.br/tutorials/beginner/introduction_part_1/), MobaXterm, PuTTY and file-transfer tutorials | Keep the researcher's manual authenticated workflow. Do not regenerate/read private keys, change login configuration or make agent SSH/SCP connections. Explicit project incoming destinations replace example home-root destinations. |
| [Introduction 2](https://npad.ufrn.br/tutorials/beginner/introduction_part_2/) | Scheduler/client preparation is separate from compute work. The two Gurobi job files are passed to sbatch; their SBATCH comments are not resource allocation when a script is run directly with bash. The Bash operator only submits the verified scripts after release. |
| Introduction 3: sharing, memory and time | Keep exclusive allocation, explicit 192/384 GiB total-memory requests, five-minute limits, exact partitions and account/QOS from observed associations. Tutorial defaults/availability examples are not live admission evidence. No restart/requeue is introduced. |
| Introduction 3: home and scratch | Preserve the dedicated project paths, explicit chdir and absolute log/output paths. The tutorial's shared/temporary scratch examples do not authorize moving/deleting historical data or writing into the home root. Quotas remain unverified; future large scientific I/O needs its own storage plan. |
| [Slurm commands](https://npad.ufrn.br/tutorials/intermediate/slurm_commands/) | Use queue information for pending/running state. A successful submission or disappearance from squeue is not technical success; closed sacct records and worker seals are required. No automatic scancel follows an error. |
| [Conda](https://npad.ufrn.br/tutorials/intermediate/conda/) and [installation](https://npad.ufrn.br/tutorials/intermediate/install_apps/) | Preserve current pins and prefix/user site. Use the reviewed absolute interpreter with -I -B. Do not switch environments, modify profiles, add modules or perform new installations from examples. |
| [OpenMP](https://npad.ufrn.br/tutorials/advanced/openmp/), MPI and [job arrays](https://npad.ufrn.br/tutorials/advanced/job_array/) | Distinguish threads, total tasks and tasks per node. No arrays or extra processes may multiply the two-slot native budget. |
| [Singularity](https://npad.ufrn.br/tutorials/advanced/singularity/), [Jupyter](https://npad.ufrn.br/tutorials/advanced/jupyter/) and [tch-rs](https://npad.ufrn.br/tutorials/advanced/tch-rs/) | Review as optional workflows; do not start containers, notebooks, tunnels, compilation or example training. Example datasets, epochs and test-set evaluation do not replace the frozen CFL protocol. |
| [Requesting help](https://npad.ufrn.br/tutorials/beginner/pedindo-ajuda/) | Preserve script paths, exact attempted commands and text logs. No message to NPAD staff is sent without the researcher's instruction. |

The existing scripts conform to the applicable one-process/multithreading directives. This review calls for clearer operator instructions and provenance, not mutation of the frozen request. Two scheduler validations and up to two technical submissions remain proposed only. Native DLL/license/allocation qualification and all 177 primary scientific calls remain pending their respective author decisions and evidence.
