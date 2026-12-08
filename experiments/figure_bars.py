"""Leaderboard-style grouped bar chart: task success per agent and condition.

    python figure_bars.py --summary runs/main/summary_run2.csv --out paper/fig_bars.pdf

Bars show mean task success (per-task mean over trials, then mean over tasks);
thin black lines are 95% paired-bootstrap intervals of each condition's
difference from standard, drawn around the condition's bar.
"""

import argparse
import csv
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

AGENTS = {  # tag -> (display name, family colour)
    "glm53flash": ("GLM 5.3 Flash", "#2563eb"),
    "qwen37flash": ("Qwen 3.7 Flash", "#f97316"),
    "gpt5nano": ("GPT-5 nano", "#10a37f"),
    "nemotron3ultra4": ("Nemotron 3 Ultra (free)", "#7c3aed"),
}
CONDITIONS = [  # key -> (label, alpha, hatch)
    ("standard", "standard", 1.00, ""),
    ("surface", "surface", 0.78, ""),
    ("inference", "inference", 0.58, ""),
    ("surface_heavy", "surface (heavy)", 0.40, "///"),
    ("dropout", "dropout control", 0.25, "xxx"),
]


def load(path):
    rows = defaultdict(dict)
    for r in csv.DictReader(open(path, encoding="utf-8")):
        rows[r["model"]][r["condition"]] = r
    return rows


def rounded_bar(ax, x, h, w, color, alpha, hatch):
    ax.add_patch(FancyBboxPatch((x - w / 2, 0), w, h, boxstyle="round,pad=0,rounding_size=0.012",
                                linewidth=0, facecolor=color, alpha=alpha, hatch=hatch,
                                edgecolor="white" if hatch else None, mutation_aspect=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--summary", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="")
    a = ap.parse_args()

    data = load(a.summary)
    agents = [t for t in AGENTS if t in data]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8})
    fig, ax = plt.subplots(figsize=(max(3.2, 2.35 * len(agents)), 2.9))

    width = 0.15
    for gi, tag in enumerate(agents):
        name, color = AGENTS[tag]
        conds = [c for c in CONDITIONS if c[0] == "standard" or c[0] in data[tag]]
        n = len(conds)
        for ci, (key, label, alpha, hatch) in enumerate(conds):
            x = gi + (ci - (n - 1) / 2) * (width + 0.02)
            if key == "standard":
                any_row = next(iter(data[tag].values()))
                h, lo, hi = float(any_row["success_standard"]), None, None
            else:
                r = data[tag][key]
                h = float(r["success_condition"])
                base = float(r["success_standard"])
                lo, hi = base + float(r["ci_low"]), base + float(r["ci_high"])
            rounded_bar(ax, x, h, width, color, alpha, hatch)
            # value inside the bar, so it never collides with the interval lines
            ax.text(x, 0.04, f"{h*100:.1f}%", ha="center", va="bottom", rotation=90,
                    fontsize=7.2, color="white" if alpha >= 0.5 else "#111827", fontweight="bold")
            if lo is not None:
                ax.plot([x, x], [lo, hi], color="#111827", lw=0.9)
                ax.plot([x - 0.03, x + 0.03], [lo, lo], color="#111827", lw=0.9)
                ax.plot([x - 0.03, x + 0.03], [hi, hi], color="#111827", lw=0.9)

    ax.set_xticks(range(len(agents)), [AGENTS[t][0] for t in agents], fontsize=8.5)
    ax.set_xlim(-0.6, len(agents) - 0.4)
    ax.set_ylim(0, 1.12)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0], ["0%", "25%", "50%", "75%", "100%"])
    ax.set_ylabel("task success")
    ax.grid(axis="y", color="#e5e7eb", lw=0.6)
    ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color("#9ca3af")
    ax.tick_params(axis="y", length=0, colors="#4b5563")

    # legend: condition shades in neutral grey
    from matplotlib.patches import Patch
    present = {k for t in agents for k in data[t]} | {"standard"}
    handles = [Patch(facecolor="#374151", alpha=al, hatch=ha, edgecolor="white", label=lb)
               for k, lb, al, ha in CONDITIONS if k in present]
    ax.legend(handles=handles, ncol=len(handles), frameon=False, fontsize=7,
              loc="upper center", bbox_to_anchor=(0.5, 1.13))
    if a.title:
        fig.suptitle(a.title, fontsize=9, color="#b91c1c", y=1.04)
    fig.tight_layout()
    fig.savefig(a.out, bbox_inches="tight")
    fig.savefig(str(Path(a.out).with_suffix(".png")), dpi=220, bbox_inches="tight")
    print("saved", a.out)


if __name__ == "__main__":
    main()
