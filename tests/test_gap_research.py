"""
experiments/fvg_magnet.py and experiments/early_break_study.py (12 Nov 2026): the fill and race
kernels on hand-built candles, and the early break found by the study is EXACTLY the one the
email alerts send (EarlyBreakDetector) on real USDJPY candles -- the 22 Oct 2026 1h support first
closed below by the 03:05 5m candle -- and it is causal by truncation.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import experiments.early_break_study as eb
import experiments.fvg_magnet as fm

USDJPY_5M = Path(__file__).parent / "data" / "usdjpy_5m_2026-10-22.csv"


def _bars(rows):
    h, l, c = (np.array(x, float) for x in zip(*rows))
    return h, l, c


def test_a_gap_is_reached_at_its_near_edge_then_its_middle_then_its_far_edge():
    # a bearish gap 101-103 above price: highs climb into it over three candles
    h, l, _ = _bars([(100.0, 99.0, 99.5), (101.2, 100.0, 101.0), (102.1, 101.0, 102.0),
                     (103.5, 102.0, 103.0)])
    f = fm._fills(h, l, np.array([0]), np.array([103.0]), np.array([101.0]), np.array([-1]))
    assert f[0].tolist() == [1, 2, 3]                    # touch 101, CE 102, full 103
    # a bullish gap 97-99 below price, reached by lows -- all three in one candle
    h2, l2, _ = _bars([(101.0, 100.0, 100.5), (100.5, 96.5, 97.0)])
    f2 = fm._fills(h2, l2, np.array([0]), np.array([99.0]), np.array([97.0]), np.array([1]))
    assert f2[0].tolist() == [1, 1, 1]
    # never reached: -1
    f3 = fm._fills(h, l, np.array([0]), np.array([110.0]), np.array([108.0]), np.array([-1]))
    assert f3[0].tolist() == [-1, -1, -1]


def test_a_race_is_won_by_whichever_side_comes_first():
    # price 100, the gap's side up: target 101 (d 1), stop 99 (d 1)
    h, l, c = _bars([(100.0, 100.0, 100.0), (100.5, 99.5, 100.2), (101.1, 100.0, 101.0)])
    o, r = fm._races(h, l, c, np.array([0]), np.array([100.0]), np.array([1]),
                     np.array([1.0]), np.array([1.0]), 10)
    assert o[0] == 1 and r[0] == pytest.approx(1.0)
    h, l, c = _bars([(100.0, 100.0, 100.0), (100.5, 98.9, 99.0)])          # the other side
    o, r = fm._races(h, l, c, np.array([0]), np.array([100.0]), np.array([1]),
                     np.array([1.0]), np.array([1.0]), 10)
    assert o[0] == -1 and r[0] == pytest.approx(-1.0)
    h, l, c = _bars([(100.0, 100.0, 100.0), (101.5, 98.5, 100.0)])          # both: a loss
    o, r = fm._races(h, l, c, np.array([0]), np.array([100.0]), np.array([1]),
                     np.array([1.0]), np.array([1.0]), 10)
    assert o[0] == 2 and r[0] == pytest.approx(-1.0)
    # neither within the horizon: marked to market (the gap's side DOWN, so -side x move)
    h, l, c = _bars([(100.0, 100.0, 100.0), (100.4, 99.8, 99.8), (100.3, 99.6, 99.7)])
    o, r = fm._races(h, l, c, np.array([0]), np.array([100.0]), np.array([-1]),
                     np.array([1.0]), np.array([0.5]), 2)
    assert o[0] == 0 and r[0] == pytest.approx((100.0 - 99.7) / 0.5)
    # a 2:1 race pays 2R
    h, l, c = _bars([(100.0, 100.0, 100.0), (102.1, 99.8, 102.0)])
    o, r = fm._races(h, l, c, np.array([0]), np.array([100.0]), np.array([1]),
                     np.array([2.0]), np.array([1.0]), 10)
    assert o[0] == 1 and r[0] == pytest.approx(2.0)


def _usdjpy():
    b = pd.read_csv(USDJPY_5M, comment="#")
    b["open_time"] = pd.to_datetime(b["open_time"], utc=True)
    return b


def test_the_studys_early_break_is_the_alerts_own():
    from quant.alerts.detectors import REGISTRY
    f = _usdjpy()
    ev = eb.events_for("USDJPY", f, "1h", 60)
    early = ev[ev["signal"] == "early"]
    found = sorted((f["open_time"].iat[int(k)] + pd.Timedelta(minutes=5), int(d))
                   for k, d in zip(early["k"], early["dir"]))
    hits = REGISTRY["early_break"].evaluate(
        f, dict(line_tfs=("1h",), fit="strict", touch_tol=0.3, wick_tol=0.15), "5m")
    want = sorted((f["open_time"].iat[h["i"]] + pd.Timedelta(minutes=5),
                   1 if h["side"] == "bull" else -1) for h in hits)
    assert found == want and len(want) >= 1
    assert (pd.Timestamp("2026-10-22 03:05", tz="UTC"), -1) in found      # the case the alerts
                                                                            # were built on


def test_early_breaks_are_causal_by_truncation():
    f = _usdjpy()
    full = eb.events_for("USDJPY", f, "1h", 60)
    first = int(full[full["signal"] == "early"]["k"].min())
    cut = first + 12                                     # an hour after the first early break
    part = eb.events_for("USDJPY", f.iloc[:cut].reset_index(drop=True), "1h", 60)
    a = full[(full["signal"] == "early") & (full["k"] < cut - 1)][["k", "dir", "level"]]
    b = part[(part["signal"] == "early") & (part["k"] < cut - 1)][["k", "dir", "level"]]
    assert len(a) >= 1
    pd.testing.assert_frame_equal(a.reset_index(drop=True), b.reset_index(drop=True))


CACHE = Path(__file__).resolve().parents[1] / "data" / "dukascopy_spot_USDJPY_5m.parquet"


@pytest.mark.parametrize("tf, minutes, start, end", [("1h", 60, "2026-07-06", "2026-08-01"),
                                                      ("4h", 240, "2023-10-02", "2024-02-03")])
def test_every_early_break_over_weeks_is_the_alerts_own(tf, minutes, start, end):
    # weeks of real USDJPY 5m (fewer than the 505 line candles the alerts fit on, so both fit the
    # same candles): every line, every first 5m close through it while it is live
    if not CACHE.exists():
        pytest.skip("needs the USDJPY 5m cache")
    from quant.alerts.detectors import REGISTRY
    f = pd.read_parquet(CACHE)
    f["open_time"] = pd.to_datetime(f["open_time"], utc=True)
    f = f[(f["open_time"] >= start) & (f["open_time"] < end)]
    f = f[["open_time", "open", "high", "low", "close", "volume"]].reset_index(drop=True)
    ev = eb.events_for("USDJPY", f, tf, minutes)
    early = ev[ev["signal"] == "early"]
    found = sorted((int(k), int(d)) for k, d in zip(early["k"], early["dir"]))
    hits = REGISTRY["early_break"].evaluate(
        f, dict(line_tfs=(tf,), fit="strict", touch_tol=0.3, wick_tol=0.15), "5m")
    want = sorted((h["i"], 1 if h["side"] == "bull" else -1) for h in hits)
    assert found == want and len(want) >= 2


def test_no_early_break_comes_before_its_line_is_known():
    # a line is known from the CLOSE of the candle that published it; a 5m close inside that
    # candle cannot break it. Every early break over five years of USDJPY, both timeframes
    if not CACHE.exists():
        pytest.skip("needs the USDJPY 5m cache")
    from quant.indicators import add_trendlines, trendline_table
    f = pd.read_parquet(CACHE)
    f["open_time"] = pd.to_datetime(f["open_time"], utc=True)
    f = f[["open_time", "open", "high", "low", "close", "volume"]].reset_index(drop=True)
    t_close = (f["open_time"].astype("int64") + 5 * 60 * 10**9).to_numpy()
    seen = 0
    for tf, minutes in eb.LINE_TFS.items():
        F = fm.resample(f, minutes, "USDJPY")
        lines = trendline_table(add_trendlines(F[["open", "high", "low", "close"]].copy(),
                                               **eb.STRICT))
        opens = F["open_time"].astype("int64").to_numpy()
        ev = eb.events_for("USDJPY", f, tf, minutes)
        for r in ev[ev["signal"] == "early"].itertuples():
            known = opens[int(lines.loc[r.line, "born_i"])] + minutes * 60 * 10**9
            assert t_close[int(r.k)] > known
            seen += 1
    assert seen >= 50
