"""experiments/round_numbers_breadth.py: the gold run-past trade on more 1m markets -- costs per
market (flat for currency pairs, a share of the price else), the grids (the 1m study's for pairs,
round steps else), the data check (coverage against the market's own 2025 week, EUR/USD's old
years against the recent folder's; hours agreeing within 0.01% of the price), the trades equal to
the 1m study's on gold, the six tests equal to the gold old years' verdict, and the target test
(1:1 replaces the original only when faster in >= 95% of resamples)."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from experiments import round_numbers_1m as G
from experiments import round_numbers_breadth as B
from experiments import round_numbers_study as R

ROOT = Path(__file__).resolve().parents[1]


def test_costs_are_flat_for_pairs_and_a_share_of_the_price_else():
    assert B.cost_of("GBPUSD", np.array([1.2, 1.3])) == pytest.approx([0.00012, 0.00012])
    assert B.cost_of("Silver", np.array([20.0, 30.0])) == pytest.approx([0.016, 0.024])
    assert B.cost_of("US500", np.array([6000.0])) == pytest.approx([0.6])


def test_pairs_use_the_1m_studys_grid_and_the_rest_round_steps():
    df = pd.DataFrame({"close": np.linspace(1.25, 1.45, 100)})
    assert B.steps_of("USDCAD", df) == R.FX               # round_steps would give 0.05 ... 1
    df = pd.DataFrame({"close": np.linspace(15.0, 45.0, 100)})
    assert B.steps_of("Silver", df) == (0.5, 1.0, 5.0, 10.0)


def _minutes(start, days, per_day=1380, price=1.1):
    t = pd.date_range(start, periods=days * 1440, freq="min", tz="UTC")
    t = t[t.dayofweek < 5]
    keep = np.r_[np.ones(per_day, bool), np.zeros(1440 - per_day, bool)]
    t = t[np.tile(keep, len(t) // 1440 + 1)[:len(t)]]
    p = price + 0.0005 * np.sin(np.arange(len(t)) / 50.0)
    return pd.DataFrame({"open_time": t, "open": p, "high": p + 0.0001, "low": p - 0.0001,
                         "close": p})


def _hours(m1, shift=0.0):
    g = (m1.assign(h=m1["open_time"].dt.floor("h")).groupby("h")
         .agg(high=("high", "max"), low=("low", "min")).reset_index())
    return pd.DataFrame({"open_time": g["h"], "open": g["high"], "high": g["high"] + shift,
                         "low": g["low"], "close": g["low"]})


def test_hours_agree_within_a_hundredth_of_a_percent_of_the_price():
    m1 = _minutes("2025-03-03", 2)
    assert B.hour_agreement(m1, _hours(m1, 0.00009)).all()         # 0.008% at 1.1
    assert not B.hour_agreement(m1, _hours(m1, 0.0003)).any()      # 0.027%


def test_a_thin_year_fails_and_the_window_starts_after_it():
    # 2024 holds half a 2025 day's candles: coverage 0.5; 2025 and 2026 are whole
    m1 = pd.concat([_minutes("2024-03-04", 21, per_day=690), _minutes("2025-03-03", 21),
                    _minutes("2026-03-02", 21)], ignore_index=True)
    q = B.quality("GBPUSD", m1=m1, h1=_hours(m1))
    assert q.loc[2024, "coverage"] == pytest.approx(0.5, abs=0.01)
    assert not q.loc[2024, "passes"] and q.loc[2025, "passes"] and q.loc[2026, "passes"]
    assert B.window_start(q) == "2025-01-01"
    # EUR/USD's old years have no 2025: their reference week is the recent folder's
    old = pd.concat([_minutes("2023-03-06", 21, per_day=690), _minutes("2024-03-04", 21)],
                    ignore_index=True)
    q = B.quality("EURUSD old", m1=old, h1=_hours(old), ref=_minutes("2025-03-03", 21))
    assert not q.loc[2023, "passes"] and q.loc[2024, "passes"]


def test_the_trades_are_the_1m_studys_on_gold(monkeypatch):
    if not (ROOT / "experiments/results/round_numbers/gold_1m/trades.parquet").exists() or \
            not (ROOT / "data/xauusd_1m").exists():
        pytest.skip("needs the 1m study's saved trades and data/xauusd_1m")
    monkeypatch.setitem(B.MARKETS, "Gold", dict(cost=0.20))
    df = G.load("Gold", "1m")
    split = (ROOT / "experiments/results/round_numbers/gold_1m/split.txt").read_text()
    ev = R.events_for("Gold", df, 0.0, "5m", steps=G.STEPS, split=split)
    mine = B.trades_for("Gold", df, ev, runs=(B.HEADLINE_RUN,), rules=(3,))
    saved = G._pick(pd.read_parquet(ROOT / "experiments/results/round_numbers/gold_1m/"
                                    "trades.parquet"), "1m", "Gold", B.HEADLINE_RUN, 3)
    cols = ["t_ns", "level", "grid", "side", "r", "risk", "net", "half", "own"]
    a = mine[cols].sort_values(["t_ns", "level"]).reset_index(drop=True)
    b = saved[cols].sort_values(["t_ns", "level"]).reset_index(drop=True)
    pd.testing.assert_frame_equal(a, b, check_dtype=False)


def test_the_six_tests_are_the_gold_old_years_verdict():
    f = ROOT / "experiments/results/round_numbers/gold_1m/trades_old.parquet"
    if not f.exists():
        pytest.skip("needs the 1m study's saved old-years trades")
    tr = pd.read_parquet(f)
    want = G.verdict(tr, "1m old")
    got = B.verdict(tr[tr["base"] == "1m old"], "Gold")
    assert list(got["passes"]) == list(want["passes"])
    for i in (0, 3, 5):                   # the numbers too: round - made-up, worst R, trimmed R
        assert float(got["value"].iloc[i]) == pytest.approx(float(want["value"].iloc[i]),
                                                            abs=5e-4)
    # (the 1m study writes its verdict in the "rule" column; this one in "value")
    assert got.loc["VERDICT", "value"] == want.loc["VERDICT", "rule"] == "PASS AS A TRADE"


def _two_targets(mean_orig, mean_new, n=600, markets=("A", "B"), seed=1):
    """Round trades of both targets on the same weeks: the original wins half its R, 1:1 all."""
    rng = np.random.default_rng(seed)
    rows = []
    for mk in markets:
        for i in range(n):
            t = pd.Timestamp("2020-01-06", tz="UTC").value + i * 3 * 86400 * 10**9
            for rb, mu, sd in ((B.HEADLINE_RUN, mean_orig, 0.65), (B.CHALLENGER, mean_new, 1.0)):
                rows.append({"market": mk, "run": rb[0], "back": rb[1], "rule": 3, "own": True,
                             "grid": 0, "t_ns": t, "net": rng.normal(mu, sd)})
    return pd.DataFrame(rows)


def test_one_to_one_replaces_the_original_only_when_clearly_faster():
    # speed ~ n x (mean / sd)^2: 0.08 / 0.65 = 0.12 against 0.25 / 1.0 = 0.25
    out = B.target_test(_two_targets(0.08, 0.25), markets=["A", "B"])
    assert out["decision"] == "1:1 REPLACES the original"
    # 0.08 / 0.65 against 0.12 / 1.0: the 1:1 trade makes more a trade but is slower
    out = B.target_test(_two_targets(0.08, 0.12), markets=["A", "B"])
    assert out["decision"] == "keep the original"
    # faster in most resamples but not in 95%: keep the original
    out = B.target_test(_two_targets(0.08, 0.135), markets=["A", "B"])
    assert 0.5 < out["1:1 faster in this share of resamples"] < 0.95
    assert out["decision"] == "keep the original"
    assert B.target_test(_two_targets(0.08, 0.25), markets=[])["decision"].startswith("no market")
