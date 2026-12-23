# Exploratory trajectory integrals for the original 45 S4 runs

This table covers 15 instances with the original B, R and G policies. It uses the preserved NPAD export with SHA-256 `295e915c8d2a2bbfadb78dd02da590c9a93ab71c3c9c9bf497925ff9fa67ce7a`. The archived export is kept separately from this derived table.

Each instance uses a common horizon of up to eight hours, limited by the shortest native runtime of its three runs. The primal reference is the best audited final objective of the trio. The dual reference is the best compatible reported lower bound of the trio. The primal-dual loss measures the separation between a run's own reported bounds. Areas in gap-seconds are also given as fractions of the common horizon. M26 has no qualified final primal reference.

The replay uses retained callbacks, carries the most recent compatible reported primal and dual bounds between observations and assigns unit loss until the first required bound is observed. It records intervals without observations, conflicting bound updates and the duration of reported primal values beyond the final audited reference. The terminal audits support the reference and remain distinct from the feasibility of intermediate incumbents. These estimates supplement the protocol's quality targets and terminal comparisons. [Berthold (2013)](https://doi.org/10.1016/j.orl.2013.08.007) · [Dual and primal-dual variants](https://www.zib.de/userpage/berthold/Berthold2014.pdf#page=49)

To reproduce the table with an authorized copy of the preserved export, run the replay from the repository root.

```bash
python -I -B docs/evidence/mvp3/s5-exploratory-integrals/integrals_offline.py /path/to/evidence.received.zip /path/to/new-integrals.csv
```

The replay verifies the input hash and writes a new CSV. It requires only the Python standard library.
