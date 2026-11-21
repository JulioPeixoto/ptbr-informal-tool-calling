"""Figure 1 of the paper, from analysis.py summaries and secondary.py output.

    python figure_paper.py --main runs/main --out paper/fig_main.pdf
"""

import argparse
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

COLOR = {"surface": "#4c78a8", "inference": "#e45756"}


def load(path):
    return {r["condition"]: r for r in csv.DictReader(open(path, encoding="utf-8"))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--main", required=True, type=Path)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    groups = [("All tasks", load(a.main / "summary.csv")),
              ("Amount tasks (O5)", load(a.main / "summary_O5.csv")),
              ("Date tasks (O6)", load(a.main / "summary_O6.csv"))]
    sec = json.loads((a.main / "secondary.json").read_text(encoding="utf-8"))

    fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.9), gridspec_kw={"width_ratios": [1.6, 1]})

    # (a) paired differences vs standard
    y = 0
    yticks, ylabels = [], []
    for name, summ in groups:
        n = summ["inference"]["n_tasks"]
        for cond, off in (("surface", 0.18), ("inference", -0.18)):
            s = summ[cond]
            d, lo, hi = (float(s[k]) * 100 for k in ("diff", "ci_low", "ci_high"))
            ax[0].errorbar(d, y + off, xerr=[[d - lo], [hi - d]], fmt="o", ms=4.5,
                           color=COLOR[cond], capsize=3, lw=1.4,
                           label=cond if y == 0 else None)
        yticks.append(y)
        ylabels.append(f"{name}\n(n={n})")
        y -= 1
    ax[0].axvline(0, color="black", lw=0.8)
    ax[0].axvspan(-10, 10, color="#efefef", zorder=0)
    ax[0].set_yticks(yticks, ylabels, fontsize=8)
    ax[0].set_xlabel("Success difference vs. standard (pp), 95% CI", fontsize=8)
    ax[0].tick_params(axis="x", labelsize=8)
    ax[0].legend(fontsize=7.5, loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=2, frameon=False)
    ax[0].set_title("(a) Informal register and task success", fontsize=9)

    # (b) mistyped identifier
    any_ = sec["o7_wrong_id_any_call"] * 100
    write = sec["o7_wrong_id_write"] * 100
    ax[1].bar([0, 1], [any_, write], color=["#f2a541", "#b2182b"], width=0.55)
    for x, v in zip([0, 1], [any_, write]):
        ax[1].text(x, v + 3, f"{v:.0f}%", ha="center", fontsize=8.5)
    ax[1].set_xticks([0, 1], ["any tool call", "write call"], fontsize=8)
    ax[1].set_ylim(0, 100)
    ax[1].set_ylabel(f"O7 conversations (n={sec['o7_conversations']})", fontsize=8)
    ax[1].tick_params(axis="y", labelsize=8)
    t = sec["o7_customer_turns_diff_vs_standard"]
    ax[1].set_title("(b) Mistyped identifier used in...", fontsize=9)
    ax[1].text(0.74, 0.45, f"cost: +{t['diff']:.1f} customer\nturns [{t['ci_low']:.1f}, {t['ci_high']:.1f}]",
               transform=ax[1].transAxes, ha="center", fontsize=7.5, color="#333333")

    fig.tight_layout()
    fig.savefig(a.out)
    fig.savefig(str(Path(a.out).with_suffix(".png")), dpi=200)
    print("saved", a.out)


if __name__ == "__main__":
    main()
