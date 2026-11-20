import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments"))

from analysis import bootstrap_diff, holm  # noqa: E402


def test_bootstrap_detects_known_effect():
    rng = random.Random(0)
    base = [float(rng.random() < 0.7) for _ in range(160)]
    worse = [b if rng.random() > 0.25 else 0.0 for b in base]  # ~ -17 pp
    d, lo, hi, p = bootstrap_diff(worse, base, n_boot=2000)
    assert d < 0 and hi < 0 and p < 0.01


def test_bootstrap_null_contains_zero():
    rng = random.Random(1)
    base = [float(rng.random() < 0.6) for _ in range(160)]
    same = [float(rng.random() < 0.6) for _ in range(160)]
    _, lo, hi, _ = bootstrap_diff(same, base, n_boot=2000)
    assert lo < 0.02 and hi > -0.02  # interval is wide and near zero


def test_holm_monotone_and_bounded():
    pvals = [0.01, 0.04, 0.03, 0.5]
    adj = holm(pvals)
    assert all(0 <= a <= 1 for a in adj)
    assert all(a >= p for a, p in zip(adj, pvals))
    assert adj[0] == 0.04                      # 4 * 0.01
    assert adj[2] == 0.09 and adj[1] == 0.09   # 3 * 0.03, then monotone max(2 * 0.04, 0.09)
