"""Figures from per-simulation CSVs (metrics.py) and the paired summary (analysis.py).

    python plot.py --csvs runs/interim/*-t0.csv --summary runs/interim/summary.csv \
        --out runs/interim/figure.png --title "PARTIAL: trial 1 of 3"
"""

import argparse
import csv
import math
from collections import defaultdict
from statistics import mean

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ORDER = ["standard", "surface", "inference"]
LABEL = {"standard": "padrão", "surface": "superfície\n(O1–O4)", "inference": "inferência\n(O5–O7)"}
COLOR = {"standard": "#9aa5b1", "surface": "#4c78a8", "inference": "#e45756"}


def wilson(k, n, z=1.96):
    if n == 0:
        return 0, 0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csvs", nargs="+", required=True)
    ap.add_argument("--summary", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="")
    a = ap.parse_args()

    rows = defaultdict(list)
    for p in a.csvs:
        for r in csv.DictReader(open(p, encoding="utf-8")):
            rows[r["condition"]].append(r)
    summ = {r["condition"]: r for r in csv.DictReader(open(a.summary, encoding="utf-8"))}

    fig, ax = plt.subplots(1, 3, figsize=(13, 4.2))

    # (a) success per condition, Wilson 95% CI over conversations
    for i, c in enumerate(ORDER):
        rs = rows[c]
        k = sum(float(r["reward"]) >= 1 for r in rs)
        lo, hi = wilson(k, len(rs))
        p = k / len(rs)
        ax[0].bar(i, p, color=COLOR[c], width=0.6)
        ax[0].errorbar(i, p, yerr=[[p - lo], [hi - p]], color="black", capsize=5, lw=1.2)
        ax[0].text(i, hi + 0.03, f"{p:.2f} (n={len(rs)})", ha="center", fontsize=9)
    ax[0].set_xticks(range(3), [LABEL[c] for c in ORDER])
    ax[0].set_ylim(0, 1.15)
    ax[0].set_ylabel("taxa de sucesso da tarefa")
    ax[0].set_title("(a) Sucesso por condição")

    # (b) paired difference vs standard, bootstrap 95% CI
    for i, c in enumerate(["surface", "inference"]):
        s = summ[c]
        d, lo, hi = float(s["diff"]), float(s["ci_low"]), float(s["ci_high"])
        ax[1].errorbar(d, i, xerr=[[d - lo], [hi - d]], fmt="o", color=COLOR[c], capsize=6, ms=8, lw=2)
        ax[1].text(d, i + 0.18, f"{d*100:+.0f} pp [{lo*100:+.0f}; {hi*100:+.0f}]", ha="center", fontsize=9)
    ax[1].axvline(0, color="black", lw=1)
    ax[1].axvspan(-0.10, 0.10, color="#eeeeee", zorder=0)
    ax[1].set_yticks([0, 1], ["superfície − padrão", "inferência − padrão"])
    ax[1].set_ylim(-0.6, 1.6)
    ax[1].set_xlim(-0.35, 0.35)
    ax[1].set_xlabel("diferença pareada no sucesso (bootstrap 95%)")
    ax[1].set_title("(b) Efeito da informalidade\n(faixa cinza = ±10 pp, H1)")

    # (c) O7 behaviour and customer turns
    inf = [r for r in rows["inference"] if r["o7_applied"] == "True"]
    n = len(inf)
    any_ = sum(r["o7_wrong_id_any_call"] == "True" for r in inf) / n if n else 0
    write = sum(r["o7_wrong_id_write"] == "True" for r in inf) / n if n else 0
    ax[2].bar([0, 1], [any_, write], color=["#f2a541", "#b2182b"], width=0.6)
    for x, v in zip([0, 1], [any_, write]):
        ax[2].text(x, v + 0.03, f"{v:.0%}", ha="center", fontsize=10)
    ax[2].set_xticks([0, 1], ["ID errado em\nalguma chamada", "ID errado numa\nação de escrita"])
    ax[2].set_ylim(0, 1.1)
    ax[2].set_ylabel(f"conversas com O7 (n={n})")
    turns = {c: mean(int(r["n_user_turns"]) for r in rows[c]) for c in ORDER}
    ax[2].set_title("(c) ID digitado errado (O7)")
    ax[2].text(0.5, 0.97,
               "turnos do cliente por conversa:\n"
               f"padrão {turns['standard']:.1f} · superfície {turns['surface']:.1f} · inferência {turns['inference']:.1f}",
               transform=ax[2].transAxes, ha="center", va="top", fontsize=8.5, color="#333333")

    if a.title:
        fig.suptitle(a.title, fontsize=12, color="#b2182b", fontweight="bold")
    fig.tight_layout()
    fig.savefig(a.out, dpi=160)
    print("saved", a.out)


if __name__ == "__main__":
    main()
