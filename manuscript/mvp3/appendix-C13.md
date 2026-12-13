## C.13. Current training resources and elapsed time

The matched runs used one and four Tesla V100-SXM2 16 GB devices through job-step GPU scoping. Both used Python 3.13.15 and PyTorch 2.7.1 with CUDA 11.8. Slurm recorded successful completion of both jobs. Each job reserved an exclusive node with eight device slots. The training clock sums the 100 logged training intervals. The training-plus-validation clock includes validation, synchronization and checkpoint writing within the epoch loop. Initialisation and training-only prenormalisation use the preparation clock. The serial worker fitted the common state once and the DDP arm loaded the same state.

| Measure | Serial | DDP |
|:--|--:|--:|
| GPUs visible in the step | 1 | 4 |
| GPU slots in the job allocation | 8 | 8 |
| Preparation (s) | 15.46 | 11.12 |
| Training loop (s) | 1764.30 | 759.12 |
| Training and validation (s) | 1819.22 | 813.24 |
| Python worker elapsed (s) | 1839.81 | 824.52 |
| Slurm job elapsed (s) | 1845 | 837 |
| Step GPUs × job elapsed (GPU-h) | 0.5125 | 0.9300 |
| Device slots × job elapsed (slot-h) | 4.1000 | 1.8600 |
| Highest allocated peak on a GPU (GiB) | 5.74 | 5.74 |
| Highest reserved peak on a GPU (GiB) | 7.01 | 7.49 |

: Observed clocks, allocation and PyTorch allocator peaks for the current pair. {#tbl-s3-training-resources}

![Preparation, training and job clocks, with the maximum of the per-device allocator peaks. The time metrics overlap.](figures/s3_training_resources.pdf){#fig-s3-training-resources width=96% fig-pos="htbp"}

The training-loop speedup is 2.324, or 58.1% efficiency relative to four-way scaling. The whole-job speedup is 2.204. Multiplying step GPU count by job duration gives a larger device-time product for DDP, while the exclusive slot-time product falls. These products describe different resource scopes. Per-GPU allocator peaks describe memory attributed to PyTorch. The training receipts provide those peaks for each rank, and the current data cut leaves host peak RSS unreported for the two jobs.
