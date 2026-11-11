"""
experiments/level_bounce.py: the limit-at-the-level simulator on hand-built candles (where a fill,
a stop and a target can be read off by eye), and the whole pipeline -- setup candles, levels,
structure, the 1m grid -- CAUSAL BY TRUNCATION on real gold candles: every trade decided before a
cut is the same whether or not the data goes on past it.
"""
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

import experiments.level_bounce as lb

ROOT = Path(__file__).resolve().parents[1]
U = 1.0                                                 # the setup ATR on hand-built candles


def sim(bars, lv_long=np.nan, lv_short=np.nan, *, mode="limit", stop_k=0.5, rr=3.0,
        mgmt="fixed", time_bars=30, away=0.5, cost=0.0, every=1, optimistic=False,
        allow_long=True, allow_short=True, cap=0.0):
    o, h, l, c = (np.array(x, float) for x in zip(*bars))
    n = len(c)
    full = lambda v: v if np.ndim(v) else np.full(n, float(v))
    size = 50
    rec = [np.zeros(size, np.int64), np.zeros(size, np.int64), np.zeros(size, np.int64),
           np.zeros(size), np.zeros(size), np.zeros(size, np.bool_)]
    agg, k = lb._sim(o, h, l, c, np.zeros(n, np.int64), 1, np.full(n, U), full(lv_long),
                     full(lv_short), np.full(n, allow_long), np.full(n, allow_short),
                     lb.MODES.index(mode), stop_k, rr, lb.MGMT.index(mgmt), time_bars, away,
                     cost, 0, every, optimistic, True, *rec, cap)
    return [dict(entry=rec[0][i], exit=rec[1][i], side=rec[2][i], r=rec[3][i], cost=rec[4][i],
                 amb=bool(rec[5][i])) for i in range(k)]


# a support at 100: one candle wholly above it by more than 0.5 ATR arms the order
ARM = (102.0, 102.5, 101.0, 102.0)


def test_a_limit_at_the_level_fills_there_and_reaches_its_target():
    t = sim([ARM, (101.0, 101.2, 99.8, 100.5), (100.5, 101.0, 100.2, 100.9),
             (100.9, 101.6, 100.8, 101.5)], lv_long=100.0, rr=3.0)
    assert len(t) == 1 and t[0]["side"] == 1 and t[0]["entry"] == 1 and t[0]["exit"] == 3
    assert t[0]["r"] == pytest.approx(3.0)                # 100 -> 101.5, risk 0.5


def test_the_fill_candle_stops_out_when_its_low_reaches_the_stop():
    # it came down through 100 (filled) and on to 99.4 (stopped): the order is certain
    t = sim([ARM, (101.0, 101.2, 99.4, 101.0)], lv_long=100.0)
    assert len(t) == 1 and t[0]["exit"] == 1 and t[0]["r"] == pytest.approx(-1.0)


def test_the_fill_candle_reaches_the_target_only_if_it_closes_beyond_it():
    up = sim([ARM, (101.0, 101.8, 99.9, 101.6)], lv_long=100.0)       # closes above 101.5
    assert len(up) == 1 and up[0]["exit"] == 1 and up[0]["r"] == pytest.approx(3.0)
    # its high reached 101.8 too, but maybe BEFORE the fill: not counted, the trade stays open
    stays = sim([ARM, (101.0, 101.8, 99.9, 100.7)], lv_long=100.0)
    assert stays == []                                   # still open when the data ends


def test_a_candle_touching_both_is_the_stop_unless_optimistic():
    bars = [ARM, (101.0, 101.2, 99.9, 100.5), (100.5, 101.6, 99.4, 100.5)]
    assert sim(bars, lv_long=100.0)[0]["r"] == pytest.approx(-1.0)
    t = sim(bars, lv_long=100.0, optimistic=True)
    assert t[0]["r"] == pytest.approx(3.0) and t[0]["amb"]


def test_no_order_until_price_was_away_from_the_level():
    # price sits just above the level: never 0.5 ATR clear of it, so never armed
    assert sim([(100.3, 100.4, 100.1, 100.3), (100.3, 100.4, 99.9, 100.2)], lv_long=100.0) == []


def test_one_trade_per_approach():
    # filled, stopped, and price never left: no second trade at the same level
    bars = [ARM, (101.0, 101.2, 99.4, 99.6), (99.6, 100.3, 99.5, 100.1), (100.1, 100.2, 99.8, 100.0)]
    assert len(sim(bars, lv_long=100.0)) == 1


def test_a_gap_through_the_stop_is_not_traded_and_a_gap_to_the_level_fills_at_the_open():
    assert sim([ARM, (99.3, 99.5, 99.0, 99.2)], lv_long=100.0) == []
    # opened at 99.8, below the level and above the stop (99.5): filled at 99.8, risk 0.3,
    # target 100.7, and the candle closed above it
    t = sim([ARM, (99.8, 101.6, 99.7, 101.6)], lv_long=100.0)
    assert t[0]["r"] == pytest.approx(3.0) and t[0]["exit"] == 1


def test_cost_is_charged_in_r_of_the_trade():
    t = sim([ARM, (101.0, 101.2, 99.8, 100.5), (100.5, 101.6, 100.4, 101.5)], lv_long=100.0,
            cost=0.1)
    assert t[0]["cost"] == pytest.approx(0.1 / 0.5)


def test_no_trade_when_the_cost_is_too_large_a_share_of_the_risk():
    bars = [ARM, (101.0, 101.2, 99.8, 100.5), (100.5, 101.6, 100.4, 101.5)]
    assert sim(bars, lv_long=100.0, cost=0.1, cap=0.1) == []           # 0.1 is 20% of 0.5
    assert len(sim(bars, lv_long=100.0, cost=0.04, cap=0.1)) == 1       # 8%: traded
    met = [(100.0, 100.2, 99.8, 100.0)] * 8
    assert sim(met, mode="metronome", every=4, cost=0.1, cap=0.1, mgmt="time", time_bars=1) == []


def test_breakeven_after_one_r_and_the_trail():
    bars = [ARM, (101.0, 101.2, 99.9, 100.3), (100.3, 100.6, 100.2, 100.5),   # +1R reached
            (100.5, 100.55, 99.95, 100.0)]                                    # back to entry
    assert sim(bars, lv_long=100.0, mgmt="be")[0]["r"] == pytest.approx(0.0)
    assert sim(bars, lv_long=100.0, mgmt="fixed") == []                       # still open
    trail = [ARM, (101.0, 101.2, 99.9, 100.3), (100.3, 101.0, 100.2, 100.9),  # best 101.0
             (100.9, 100.95, 100.4, 100.45)]                                  # stop 100.5 hit
    assert sim(trail, lv_long=100.0, mgmt="trail")[0]["r"] == pytest.approx(1.0)


def test_the_time_rule_closes_at_the_market():
    bars = [ARM, (101.0, 101.2, 99.9, 100.2)] + [(100.2, 100.3, 100.1, 100.2)] * 5
    t = sim(bars, lv_long=100.0, mgmt="time", time_bars=3)
    assert t[0]["exit"] == 4 and t[0]["r"] == pytest.approx(0.4)


def test_shorts_mirror_longs():
    up = sim([ARM, (101.0, 101.2, 99.8, 100.5), (100.5, 101.6, 100.4, 101.5)], lv_long=100.0)
    flip = lambda b: tuple(-x for x in (b[0], b[2], b[1], b[3]))             # o, h, l, c mirrored
    dn = sim([flip(b) for b in [ARM, (101.0, 101.2, 99.8, 100.5), (100.5, 101.6, 100.4, 101.5)]],
             lv_short=-100.0)
    assert dn[0]["side"] == -1 and dn[0]["r"] == pytest.approx(up[0]["r"])


def test_the_filter_blocks_a_side():
    bars = [ARM, (101.0, 101.2, 99.8, 100.5), (100.5, 101.6, 100.4, 101.5)]
    assert sim(bars, lv_long=100.0, allow_long=False) == []


def test_reclaim_enters_on_the_close_back_and_break_trades_the_close_through():
    # through 100 to 99.6 and closed back at 100.4: long there, stop 99.5 under that candle,
    # risk 0.9, target 103.1
    rec = sim([ARM, (100.5, 100.8, 99.6, 100.4), (100.4, 103.2, 100.3, 103.0)], lv_long=100.0,
              mode="reclaim", stop_k=0.1)
    assert rec[0]["entry"] == 1 and rec[0]["side"] == 1 and rec[0]["r"] == pytest.approx(3.0)
    # closed through the support at 99.6: short there, stop 100.5 back over it, risk 0.9,
    # target 96.9
    brk = sim([ARM, (100.5, 100.6, 99.5, 99.6), (99.6, 99.7, 96.8, 97.1)], lv_long=100.0,
              mode="break", stop_k=0.5, rr=3.0)
    assert brk[0]["side"] == -1 and brk[0]["r"] == pytest.approx(3.0)


def test_the_metronome_trades_on_schedule_on_the_allowed_side():
    bars = [(100.0, 100.2, 99.8, 100.0)] * 12
    t = sim(bars, mode="metronome", every=4, mgmt="time", time_bars=2, allow_short=False)
    assert [x["entry"] for x in t] == [0, 4, 8] and all(x["side"] == 1 for x in t)


# ── the whole pipeline, causal by truncation ──────────────────────────────────────────────────
def _cfg():
    return SimpleNamespace(SWING_ATR=3.5, EARLY_LEGS=2, TRADE_FROM="2000-01-01", TIME_BARS=30,
                           AWAY_ATR=0.5)


def _gold():
    path = ROOT / "data" / "xauusd_1m"
    if not path.exists():
        pytest.skip("needs data/xauusd_1m (python -m experiments.dukascopy_1m)")
    from experiments.dukascopy_1m import load
    m1 = load(path)
    return m1[(m1.open_time >= "2026-03-02") & (m1.open_time < "2026-03-21")].reset_index(drop=True)


GOLD = dict(source="folder", folder="data/xauusd_1m", cost=0.2, day_tz="America/New_York",
            day_offset_h=7)


@pytest.mark.parametrize("level", lb.LEVELS)
def test_every_level_and_filter_is_causal_by_truncation(level):
    m1 = _gold()
    cut = len(m1) * 2 // 3
    full = lb.prepare(m1, 5, _cfg(), GOLD)
    part = lb.prepare(m1.iloc[:cut].reset_index(drop=True), 5, _cfg(), GOLD)
    for key in [f"{level}_long", f"{level}_short", "unit", "trend", "legs_up", "legs_dn"]:
        np.testing.assert_array_equal(part.d[key], full.d[key][:cut], err_msg=key)
    seen = 0
    for fi in ("any", "early", "counter"):
        row = dict(level=level, filter=fi, stop_k=0.3, rr=3, mgmt="be", mode="limit", every=1)
        a = lb.trades_of(full, row, _cfg(), 0.2)
        b = lb.trades_of(part, row, _cfg(), 0.2)
        a = a[a.exit_i < cut - 1].reset_index(drop=True)
        b = b[b.exit_i < cut - 1].reset_index(drop=True)
        pd.testing.assert_frame_equal(a, b)
        seen += len(a)
    assert seen > 0                                     # the window actually trades this level


def test_the_grid_equals_one_configuration_at_a_time():
    m1 = _gold()
    p = lb.prepare(m1, 5, _cfg(), GOLD)
    rows = pd.DataFrame([dict(level="sr", filter="with", stop_k=0.3, rr=5, mgmt="trail",
                              every=1, mode="limit", shift=0.0, cap=0.0),
                         dict(level="hl", filter="any", stop_k=0.6, rr=3, mgmt="fixed",
                              every=1, mode="limit", shift=1.5, cap=0.0),
                         dict(level="-", filter="early", stop_k=0.6, rr=3, mgmt="time",
                              every=30, mode="metronome", shift=0.0, cap=0.0),
                         dict(level="fib50", filter="with", stop_k=0.3, rr=5, mgmt="be",
                              every=1, mode="reclaim", shift=0.0, cap=0.1)])
    g = lb.run_prepared(p, rows, _cfg(), 0.2)
    for i, row in rows.iterrows():
        t = lb.trades_of(p, row.to_dict(), _cfg(), 0.2)
        mine = g[(g.level == row.level) & (g["mode"] == row["mode"]) & (g["shift"] == row["shift"])
                 & (g["cap"] == row["cap"])]
        assert mine.trades.sum() == len(t)
        assert mine.net.sum() == pytest.approx(t.r_net.sum())
