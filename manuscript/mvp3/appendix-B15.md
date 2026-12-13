## B.15. Current matched training trajectories

The preparation closeout supplied 66 root vectors and 60 eligible labels. The learning labels came from 45 accepted primary returns, eight accepted supplemental returns, three audited terminal points recovered from incomplete trajectories, two reconciled primary returns and two audited derivations. The resulting 60 graphs retained the 42 training, nine validation and nine test roles. No hard graph contributed to fitting.

The two training histories each contain 100 ordered epochs. Across each history, the 42 updates and 168 presentations per epoch reconcile to 4,200 updates and 16,800 presentations. The initial parameter and prenormalisation state, schedule and manifest hashes match between arms. Training labels contained 23,679 ones and 27,571,521 zeros, giving the common positive weight 1164.38705.

| Arm | Epoch | Training weighted BCE | Validation weighted BCE |
|:--|--:|--:|--:|
| Serial | 1 | 1.732951 | 1.573213 |
| Serial | 55 | 0.071134 | **0.071186** |
| Serial | 100 | 0.062908 | 0.080318 |
| DDP | 1 | 1.731729 | 1.651442 |
| DDP | 74 | 0.060972 | **0.070715** |
| DDP | 100 | 0.092845 | 0.076146 |

: First epoch, selected epoch and terminal epoch for the current training pair. Bold marks each arm's minimum validation loss. {#tbl-s3-training-landmarks}

![Full training and validation trajectories for the current paired experiment. Curves show the recorded epoch values, and markers locate the minima on the validation panel.](figures/s3_training_curves.pdf){#fig-s3-training-appendix width=96% fig-pos="htbp"}

The minimum of the mean parent validation loss selects epoch 55 for serial and epoch 74 for DDP. DDP's minimum is lower by 0.00047108. The selected DDP checkpoint supplied the validation scores used to freeze the classification cutoff. The [complete epoch table](s3-training-epochs.csv) and [reconciled receipt summary](s3-training-summary.json) give the underlying observations.

### B.15.1. Held-out agreement with audited incumbents

The nine validation graphs yielded a cutoff of 0.9972813129 by maximising pooled F1. Ties favour the cutoff closest to 0.5 and then the lower cutoff. This rule gave pooled validation F1 of 0.591105. The table gives scores from applying the frozen cutoff to the nine held-out easy and medium graphs. Average precision uses the full score ranking. Macro averages weight each instance equally, while pooled metrics concatenate all binary coordinates.

| Instance | Binary variables | Positive labels | Precision | Recall | F1 | Average precision |
|:--|--:|--:|--:|--:|--:|--:|
| E14 | 145,200 | 373 | 0.58 | 0.72 | 0.64 | 0.67 |
| E17 | 143,600 | 368 | 0.49 | 0.57 | 0.53 | 0.62 |
| E27 | 148,800 | 383 | 0.49 | 0.70 | 0.58 | 0.63 |
| E29 | 147,200 | 379 | 0.52 | 0.73 | 0.61 | 0.71 |
| M10 | 1,152,000 | 743 | 0.53 | 0.69 | 0.60 | 0.62 |
| M18 | 1,150,400 | 742 | 0.54 | 0.61 | 0.57 | 0.59 |
| M21 | 1,153,600 | 742 | 0.56 | 0.41 | 0.47 | 0.55 |
| M22 | 1,171,200 | 756 | 0.54 | 0.71 | 0.61 | 0.63 |
| M26 | 1,148,800 | 737 | 0.69 | 0.33 | 0.45 | 0.59 |
| Macro | | | 0.5500 | 0.6072 | 0.5625 | 0.6242 |
| Pooled | 6,360,800 | 5,223 | 0.5435 | 0.5872 | 0.5645 | 0.5958 |

The pooled confusion counts were 3,067 true positives, 2,576 false positives, 2,156 false negatives and 6,353,001 true negatives. Trapezoidal precision–recall AUC was 0.6237 macro and 0.5958 pooled. The [reconciled S3-B receipt](s3b-summary.json) records the unrounded metrics, cutoff and pilot per-parent timings. The S3-B GPU job processed the validation, test and transfer inputs in 1,132.22 seconds of recorded stage time and used peak allocated and reserved device memory of 8.35 and 9.87 GiB. The CPU evaluation records preparation costs separately.
