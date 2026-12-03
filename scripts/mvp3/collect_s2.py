"""Academic S2 entry point; native Gurobi is imported only by an approved worker."""

# ruff: noqa: E402 -- use the transferred research source under isolated Python
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from cfl_gnn.mvp3.academic import main

if __name__ == "__main__":
    main()
