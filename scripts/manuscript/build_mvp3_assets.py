"""Render current preparation observations without solver, training or inference."""

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "manuscript/mvp3"
OUT = DATA / "figures"
OUT.mkdir(exist_ok=True)
np.random.seed(42)
sns.set_theme(style="whitegrid", context="paper", font="DejaVu Sans", font_scale=1.3)
plt.rcParams.update(
    {
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "axes.titleweight": "normal",
        "axes.edgecolor": "0.3",
        "svg.hashsalt": "cfl-mvp3-preparation",
    }
)
with (DATA / "instances66.csv").open(encoding="utf-8", newline="") as stream:
    records = list(csv.DictReader(stream))
rows = []
for record in records:
    if not record["root_capture_s"]:
        continue
    family = "Easy" if record["instance"].startswith("E") else "Medium"
    for measure, field in [
        ("Root observation", "root_capture_s"),
        ("Complete native call", "root_native_s"),
    ]:
        rows.append(
            {"difficulty": family, "seconds": float(record[field]), "measure": measure}
        )
data = pd.DataFrame(rows)
fig, axes = plt.subplots(
    1, 2, figsize=(7.1, 3.2), sharey=False, constrained_layout=True
)
for ax, measure in zip(axes, ["Root observation", "Complete native call"]):
    part = data[data["measure"] == measure]
    sns.boxplot(
        data=part,
        x="difficulty",
        y="seconds",
        hue="difficulty",
        palette=["0.78", "0.45"],
        legend=False,
        ax=ax,
        width=0.45,
        showfliers=False,
    )
    sns.stripplot(
        data=part,
        x="difficulty",
        y="seconds",
        ax=ax,
        color="0.1",
        size=2.4,
        jitter=0.10,
        alpha=0.65,
    )
    ax.set(
        xlabel="Instance class (30 parents each)",
        ylabel="Native time (s)",
        title=measure,
    )
    ax.set_ylim(bottom=0)
    for i, group in enumerate(["Easy", "Medium"]):
        median = part[part["difficulty"] == group]["seconds"].median()
        ax.annotate(
            f"Median {median:.2f} s",
            (i, median),
            xytext=(0, 13),
            textcoords="offset points",
            ha="center",
            fontsize=8,
            bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.85},
        )
    sns.despine(ax=ax)
for ext in ["pdf", "svg", "png"]:
    fig.savefig(
        OUT / f"current_root_times.{ext}",
        dpi=220,
        metadata={"CreationDate": None, "ModDate": None}
        if ext == "pdf"
        else {"Date": None}
        if ext == "svg"
        else None,
    )
plt.close(fig)

observations = pd.read_csv(DATA / "M9-supplement-gap.csv")
fig, ax = plt.subplots(figsize=(7.1, 3.1), layout="constrained")
sns.scatterplot(
    data=observations,
    x="seconds",
    y="gap",
    color="0.25",
    s=7,
    alpha=0.55,
    linewidth=0,
    ax=ax,
)
for value, style in [(10, "-"), (5, "--"), (1, ":"), (0.01, "-.")]:
    ax.axhline(value, color="0.5", linestyle=style, lw=0.8)
    ax.text(
        38600,
        value,
        f"{value:g}%",
        ha="right",
        va="bottom",
        fontsize=8,
        bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.8},
    )
ax.set(
    yscale="log",
    xlabel="Native Runtime (s)",
    ylabel="Reported relative gap (%)",
    title="M9 supplementary run: retained observations",
)
sns.despine(ax=ax)
for ext in ["pdf", "svg", "png"]:
    fig.savefig(
        OUT / f"current_M9_gap.{ext}",
        dpi=220,
        metadata={"CreationDate": None, "ModDate": None}
        if ext == "pdf"
        else {"Date": None}
        if ext == "svg"
        else None,
    )
plt.close(fig)
print("MVP3_STATIC_FIGURES_OK")

resources = pd.read_csv(DATA / "resources-by-phase.csv")
labels = resources[resources["phase"] == "incumbent"].copy()
labels["group"] = labels.apply(
    lambda row: (
        "M9 supplement (n=1)"
        if row["attempt"] == "supplementary"
        else "Easy (n=30)"
        if row["instance"].startswith("E")
        else "Medium (n=19)"
    ),
    axis=1,
)
order = ["Easy (n=30)", "Medium (n=19)", "M9 supplement (n=1)"]
fig, ax = plt.subplots(figsize=(7.1, 3.4), layout="constrained")
sns.boxplot(
    data=labels,
    x="group",
    y="worker_MaxRSS_GiB",
    hue="group",
    order=order,
    palette=["0.80", "0.50", "0.25"],
    legend=False,
    showfliers=False,
    width=0.42,
    ax=ax,
)
sns.stripplot(
    data=labels,
    x="group",
    y="worker_MaxRSS_GiB",
    order=order,
    color="0.12",
    size=3,
    jitter=0.09,
    alpha=0.7,
    ax=ax,
)
ax.axhline(64, color="0.4", ls="--", lw=0.8)
ax.text(
    0.02,
    64.5,
    "Earlier user allocation: 64 GiB",
    transform=ax.get_yaxis_transform(),
    fontsize=9,
)
ax.set(xlabel="Incumbent-preparation calls", ylabel="Python-step sampled MaxRSS (GiB)")
ax.set_ylim(0, 75)
sns.despine(ax=ax)
for ext in ["pdf", "svg", "png"]:
    fig.savefig(
        OUT / f"current_label_memory.{ext}",
        dpi=220,
        metadata={"CreationDate": None, "ModDate": None}
        if ext == "pdf"
        else {"Date": None}
        if ext == "svg"
        else None,
    )
plt.close(fig)
print("MVP3_PHASE_MEMORY_FIGURE_OK")
