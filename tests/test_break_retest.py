"""Notebook 25 -- the break, then the stop run (experiments/break_retest.py).

Every rule of the simulator on hand-built candles: where each way in fills, what the candle that
fills may count, the cancel and the wait, the reclaim, the cost cap, one trade at a time, and the
placebo keeping the clock time, the direction and the stop in ATRs."""
import ast
import json
import pathlib
import re

import numpy as np
import pandas as pd
import pytest

from experiments import break_retest as B

NOTEBOOKS = pathlib.Path(__file__).resolve().parents[1] / "notebooks"


def test_notebook_25_states_no_setting_and_defines_no_function():
    nb = json.loads((NOTEBOOKS / "25_break_retest.ipynb").read_text(encoding="utf-8"))
    bad = []
    for c in nb["cells"]:
        if c["cell_type"] != "code":
            continue
        src = "".join(c["source"])
        bad += [l for l in src.splitlines() if re.match(r"\s*[A-Z][A-Z0-9_]*\s*=[^=]", l)]
        bad += [n.name for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef)]
    assert not bad, bad


def test_notebook_25_config_has_what_the_study_reads():
    cfg = {}
    exec((NOTEBOOKS / "nb25_config.py").read_text(encoding="utf-8"), cfg)
    for name in ("RERUN", "REUSE_BREAKS", *B.CONFIG_NAMES):
        assert name in cfg, name
    assert set(cfg["MARKETS"]) == set(B.MARKETS)

# An upward break at candle 2: p0 = 100, the breakout trade's stop s0 = 98 (R0 = 2).
BASE = [
    (99.0, 99.5, 98.5, 99.0),
    (99.0, 99.8, 98.8, 99.5),
    (99.5, 100.2, 99.4, 100.0),   # 2: the break, closes at p0
    (100.0, 100.5, 99.5, 99.6),
    (99.6, 99.7, 98.5, 98.6),     # 4: not down to s0 yet
    (98.6, 98.7, 97.8, 98.2),     # 5: reaches s0 = 98
    (98.2, 99.0, 98.0, 98.8),
    (98.8, 102.5, 98.7, 102.0),   # 7: up through 102
    (102.0, 102.1, 101.0, 101.5),
    (101.5, 101.6, 100.5, 101.0),
]


def sim(rows, mode, f=1.0, rr=2.0, cap=0.0, cost=0.0, wait=10, hold=50, fill_rule=0,
        ks=(2,), ds=(1,), p0s=(100.0,), r0s=(2.0,)):
    a = np.array(rows, float)
    o, h, l, c = a[:, 0], a[:, 1], a[:, 2], a[:, 3]
    n = len(c)
    rk, rx = np.zeros(20, np.int64), np.zeros(20, np.int64)
    rg, rc = np.zeros(20), np.zeros(20)
    agg, m = B._run(o, h, l, c, np.zeros(n, np.int64), 1, np.array(ks, np.int64),
                    np.array(ds, np.int64), np.array(p0s, float), np.array(r0s, float),
                    np.ones(len(ks), bool), B.MODES.index(mode), float(f), float(rr),
                    float(cap), float(cost), int(wait), int(hold), int(fill_rule), True,
                    rk, rx, rg, rc)
    return agg[:, 0], [(int(rk[i]), int(rx[i]), round(float(rg[i]), 6), round(float(rc[i]), 6))
                       for i in range(m)]


def put(rows, i, candle):
    rows = list(rows)
    rows[i] = candle
    return rows


def test_the_breakout_trade_itself_enters_at_the_break_close_with_its_stop_at_s0():
    agg, t = sim(BASE, "immediate")
    assert t == [(2, 5, -1.0, 0.0)]                   # candle 5 reaches 98: the stop
    assert list(agg[:2]) == [1, 1]


def test_retest_buys_at_s0_and_its_target_is_rr_times_the_new_risk():
    # entry 98, stop 96 (f = 1), target 98 + 2 x 2 = 102, reached on candle 7
    assert sim(BASE, "retest")[1] == [(5, 7, 2.0, 0.0)]
    # f = 0.5: stop 97, target 100, reached on candle 7 too
    assert sim(BASE, "retest", f=0.5)[1] == [(5, 7, 2.0, 0.0)]


def test_fade_sells_at_s0_and_is_stopped_when_price_goes_back_up():
    # short 98, stop 100, target 94: candle 7 reaches 100
    assert sim(BASE, "fade")[1] == [(5, 7, -1.0, 0.0)]


def test_reclaim_buys_the_close_back_over_s0_and_stops_from_there():
    # candle 5 dips to 97.8 and closes 98.2 over s0: entry 98.2, target 98.2 + 4 = 102.2
    assert sim(BASE, "reclaim")[1] == [(5, 7, 2.0, 0.0)]
    # a close below s0 first, then one back over it two candles later
    rows = put(put(BASE, 5, (98.6, 98.7, 97.5, 97.6)), 6, (97.6, 98.5, 97.5, 98.3))
    rows = put(rows, 7, (98.3, 102.4, 98.2, 102.0))
    assert sim(rows, "reclaim")[1] == [(6, 7, 2.0, 0.0)]


def test_reclaim_is_cancelled_when_the_sweep_becomes_a_fall():
    rows = put(put(BASE, 5, (98.6, 98.7, 97.5, 97.6)), 6, (97.6, 97.7, 93.9, 94.5))
    rows = put(rows, 7, (94.5, 99.0, 94.0, 98.5))     # a close back over s0, too late
    agg, t = sim(rows, "reclaim")
    assert t == [] and list(agg[:2]) == [1, 0]


def test_the_order_is_cancelled_when_the_breakout_runs_two_r0_first():
    rows = put(BASE, 3, (100.0, 104.1, 99.5, 103.0))  # 104 = p0 + 2 x R0
    for mode in ("retest", "fade", "reclaim"):
        agg, t = sim(rows, mode)
        assert t == [] and list(agg[:2]) == [1, 0], mode
    assert sim(rows, "immediate")[1] == [(2, 3, 2.0, 0.0)]   # its target is 104


def test_the_order_waits_only_its_window():
    assert sim(BASE, "retest", wait=2)[1] == []           # candles 3 and 4 only
    assert sim(BASE, "retest", wait=3)[1] == [(5, 7, 2.0, 0.0)]


def test_a_retest_fill_candle_that_reaches_the_stop_is_a_loss():
    rows = put(BASE, 5, (98.6, 98.7, 95.9, 96.5))         # stop 96 for f = 1
    assert sim(rows, "retest")[1] == [(5, 5, -1.0, 0.0)]


def test_a_retest_fill_candle_reaching_the_target_counts_only_if_it_closed_beyond():
    rows = put(BASE, 5, (98.6, 102.3, 97.9, 98.5))        # 102.3 may have come BEFORE the fill
    rows = put(rows, 6, (98.5, 98.9, 97.95, 98.0))
    rows = put(rows, 7, (98.0, 98.1, 95.5, 95.8))         # then the stop
    assert sim(rows, "retest", fill_rule=0)[1] == [(5, 7, -1.0, 0.0)]
    assert sim(rows, "retest", fill_rule=2)[1] == [(5, 7, -1.0, 0.0)]
    assert sim(rows, "retest", fill_rule=1)[1] == [(5, 5, 2.0, 0.0)]
    closed = put(rows, 5, (98.6, 102.3, 97.9, 102.1))     # closed beyond: certain
    assert sim(closed, "retest", fill_rule=0)[1] == [(5, 5, 2.0, 0.0)]


def test_a_fade_fill_candle_reaching_the_target_counts_and_its_stop_needs_a_close():
    # short 98, stop 100, target 94: the candle went to 100.5 and to 93.5, closed at 99
    rows = put(BASE, 5, (98.6, 100.5, 93.5, 99.0))
    assert sim(rows, "fade", fill_rule=0)[1] == [(5, 5, 2.0, 0.0)]
    assert sim(rows, "fade", fill_rule=1)[1] == [(5, 5, 2.0, 0.0)]
    assert sim(rows, "fade", fill_rule=2)[1] == [(5, 5, -1.0, 0.0)]   # 100.5 may come after
    closed = put(BASE, 5, (98.6, 100.5, 97.5, 100.2))     # closed over the stop: certain
    assert sim(closed, "fade", fill_rule=0)[1] == [(5, 5, -1.0, 0.0)]


def test_the_candle_path_rule_walks_a_green_candle_low_first_and_a_red_one_high_first():
    # retest long at 98, stop 96, target 102. GREEN fill candle: open -> low (the fill) -> high
    green = put(BASE, 5, (98.6, 102.3, 97.9, 99.0))
    assert sim(green, "retest", fill_rule=3)[1] == [(5, 5, 2.0, 0.0)]
    # RED: open -> high (before the fill) -> low (the fill) -> close: the high does not count
    red = put(put(BASE, 5, (98.6, 102.3, 97.9, 98.5)), 7, (98.0, 98.1, 95.5, 95.8))
    assert sim(red, "retest", fill_rule=3)[1] == [(5, 7, -1.0, 0.0)]
    # fade short at 98, stop 100: a GREEN fill candle reached 100.5 after its low -> stopped
    assert sim(put(BASE, 5, (98.6, 100.5, 97.5, 99.0)), "fade", fill_rule=3)[1] == [
        (5, 5, -1.0, 0.0)]
    # ... a RED one reached 100.5 before it fell through 98: still open
    red_fade = put(BASE, 5, (98.6, 100.5, 97.5, 98.0))
    assert sim(red_fade, "fade", fill_rule=3)[1] == [(5, 7, -1.0, 0.0)]
    # a later candle reaching both: green = the low first, red = the high first
    both_g = put(BASE, 7, (98.8, 102.5, 95.5, 99.0))
    both_r = put(BASE, 7, (98.8, 102.5, 95.5, 98.0))
    assert sim(both_g, "retest", fill_rule=3)[1] == [(5, 7, -1.0, 0.0)]
    assert sim(both_r, "retest", fill_rule=3)[1] == [(5, 7, 2.0, 0.0)]
    # upside down the green candle is red and the long a short: the high (its stop) came first
    m = [(200 - o, 200 - lo, 200 - hi, 200 - c) for o, hi, lo, c in both_g]
    assert sim(m, "retest", fill_rule=3, ds=(-1,))[1] == [(5, 7, -1.0, 0.0)]


def test_an_open_already_past_s0_fills_there_and_the_whole_candle_counts():
    rows = put(BASE, 5, (97.5, 101.6, 97.4, 98.0))        # entry 97.5, target 101.5
    assert sim(rows, "retest")[1] == [(5, 5, 2.0, 0.0)]


def test_a_later_candle_reaching_both_is_the_stop_unless_the_rule_says_otherwise():
    rows = put(BASE, 7, (98.8, 102.5, 95.5, 99.0))        # retest: stop 96 and target 102
    assert sim(rows, "retest", fill_rule=0)[1] == [(5, 7, -1.0, 0.0)]
    assert sim(rows, "retest", fill_rule=2)[1] == [(5, 7, -1.0, 0.0)]
    assert sim(rows, "retest", fill_rule=1)[1] == [(5, 7, 2.0, 0.0)]


def test_an_open_beyond_the_stop_exits_at_the_open():
    rows = put(BASE, 6, (95.0, 95.5, 94.5, 95.2))         # retest stop 96
    assert sim(rows, "retest")[1] == [(5, 6, -1.5, 0.0)]


def test_a_trade_still_open_after_its_hold_is_closed_at_the_close():
    # hold 2: candles 6 and 7 after the fill on 5; target 106 (rr 4) never reached
    assert sim(BASE, "retest", rr=4.0, hold=2)[1] == [(5, 7, 2.0, 0.0)]
    assert sim(BASE, "retest", rr=4.0, hold=1)[1] == [(5, 6, 0.4, 0.0)]


def test_costs_are_taken_in_r_of_the_trade_and_the_cap_refuses_a_tight_one():
    agg, t = sim(BASE, "retest", cost=0.15)
    assert t == [(5, 7, 2.0, 0.075)]                      # 0.15 / risk 2
    assert agg[3] == pytest.approx(2.0 - 0.075)
    agg, t = sim(BASE, "retest", cost=0.15, cap=0.1)      # 0.15 <= 10% of 2: allowed
    assert len(t) == 1
    agg, t = sim(BASE, "retest", cost=0.25, cap=0.1)      # 0.25 > 0.2: no order at all
    assert t == [] and agg[0] == 0
    agg, t = sim(BASE, "retest", f=0.5, cost=0.15, cap=0.1)   # risk 1: refused
    assert t == []


def test_one_trade_at_a_time():
    # a second break at candle 3 while the breakout trade (2 -> 5) is open is skipped; a third
    # at candle 7, after it closed, is taken (short 102, stop 103, target 100: closed at the end)
    agg, t = sim(BASE, "immediate", ks=(2, 3, 7), ds=(1, 1, -1), p0s=(100.0, 99.6, 102.0),
                 r0s=(2.0, 2.0, 1.0))
    assert t == [(2, 5, -1.0, 0.0), (7, 9, 1.0, 0.0)]
    assert agg[0] == 2


@pytest.mark.parametrize("rule", [0, 1, 2, 3])
def test_a_downward_break_is_the_mirror(rule):
    m = [(200 - o, 200 - lo, 200 - hi, 200 - c) for o, hi, lo, c in BASE]
    for mode in ("immediate", "retest", "fade", "reclaim"):
        up = sim(BASE, mode, fill_rule=rule)[1]
        dn = sim(m, mode, ds=(-1,), p0s=(100.0,), fill_rule=rule)[1]
        assert up == dn, mode


def test_config_rows_give_the_breakout_trade_one_stop_size():
    rows = B.config_rows()
    assert set(rows.loc[rows["mode"] == "immediate", "f"]) == {1.0}
    assert set(rows.loc[rows["mode"] == "retest", "f"]) == set(B.FS)
    assert len(rows) == len(B.S0S) * len(B.filters()) * (len(B.RRS) * (1 + 3 * len(B.FS)))


def test_masks_keep_only_the_breaks_each_filter_allows():
    ev = pd.DataFrame({"trend": [1, -1, 0, 1], "ldn_ny": [True, True, False, False],
                       "calm": [True, False, True, False]})
    m = B._masks(ev)
    f = B.filters()
    assert list(m[f.index(("any", 0.0, "all", "all"))]) == [True] * 4
    assert list(m[f.index(("with", 0.0, "all", "all"))]) == [True, False, False, True]
    assert list(m[f.index(("against", 0.1, "ldn_ny", "all"))]) == [False, True, False, False]
    assert list(m[f.index(("any", 0.0, "all", "calm"))]) == [True, False, True, False]


GOLD_1M = pathlib.Path(__file__).resolve().parents[1] / "data" / "xauusd_1m" / "2026-06.parquet"


def test_the_breaks_on_1m_closes_are_the_alerts_own_early_breaks():
    # 5m lines broken by a 1m close, exactly as the email alerts find them: 42 hours of real gold
    # 1m (under the 505 5m candles the alert fits on, so both fit the same candles)
    if not GOLD_1M.exists():
        pytest.skip("needs data/xauusd_1m")
    from experiments import early_break_study as E
    from quant.alerts.detectors import REGISTRY
    f = pd.read_parquet(GOLD_1M)
    f["open_time"] = pd.to_datetime(f["open_time"], utc=True)
    f = f[(f["open_time"] >= "2026-06-11") & (f["open_time"] < "2026-06-12 18:00")]
    f = f[["open_time", "open", "high", "low", "close"]].assign(volume=0.0).reset_index(drop=True)
    ev = E.events_for("Gold", f, "5m", 5, base_min=1)
    early = ev[ev["signal"] == "early"]
    found = sorted((int(k), int(d)) for k, d in zip(early["k"], early["dir"]))
    hits = REGISTRY["early_break"].evaluate(
        f, dict(line_tfs=("5m",), fit="strict", touch_tol=0.3, wick_tol=0.15), "1m")
    want = sorted((h["i"], 1 if h["side"] == "bull" else -1) for h in hits)
    assert found == want and len(want) >= 2


def _m1(minutes):
    t = pd.date_range("2025-03-03", periods=minutes, freq="1min", tz="UTC")
    rng = np.random.default_rng(1)
    c = 100 + np.cumsum(rng.normal(0, 0.1, minutes))
    return pd.DataFrame({"open_time": t, "open": c, "high": c + 0.05, "low": c - 0.05,
                         "close": c, "volume": 1.0})


def test_the_trend_filter_reads_only_the_last_closed_line_candle(monkeypatch):
    import quant.indicators.structure as S
    m1 = _m1(180)

    def fake(df, atr_mult=3.5):
        return df.assign(zz_trend=np.array([1, -1, 1][:len(df)]))
    monkeypatch.setattr(S, "add_zigzag_structure", fake)
    rel = np.array([pd.Timestamp("2025-03-03 02:20", tz="UTC").value])
    fl = B.bar_flags(m1, "Gold", 60, rel)
    assert (fl["trend"][:60] == 0).all()            # no hour closed yet
    assert (fl["trend"][60:120] == 1).all()          # the 00:00 hour, closed at 01:00
    assert (fl["trend"][120:] == -1).all()           # the 01:00 hour
    calm = fl["calm"]
    assert not calm[110] and calm[109]               # 01:50 is 30 min before 02:20
    assert not calm[170] and calm[171]               # 02:50 is 30 min after


def test_breaks_put_s0_where_each_rule_says(monkeypatch):
    import experiments.early_break_study as E
    m1 = _m1(120)
    ev = pd.DataFrame({"signal": ["early", "early", "late"], "k": [30, 60, 90],
                       "dir": [1, -1, 1], "atr": [0.4, 0.5, 0.4],
                       "level": [m1["close"][30] - 0.1, m1["close"][60] + 0.2, 0.0]})
    monkeypatch.setattr(E, "events_for", lambda *a, **k: ev)
    flags = {"trend": np.zeros(120, np.int64), "ldn_ny": np.ones(120, bool),
             "calm": np.ones(120, bool), "t1": m1["open_time"].astype("int64").to_numpy()}
    out = B.breaks("Gold", m1, "5m", 5, flags, np.full(120, 0.2))
    assert list(out["k"]) == [30, 60]                # only the early ones
    c, h, l = m1["close"], m1["high"], m1["low"]
    assert out["r0_candle"][0] == pytest.approx(c[30] - l[30])
    assert out["r0_candle"][1] == pytest.approx(h[60] - c[60])
    assert out["r0_line25"][0] == pytest.approx(0.1 + 0.25 * 0.4)
    assert out["r0_line75"][1] == pytest.approx(0.2 + 0.75 * 0.5)


def test_placebos_keep_the_clock_time_the_direction_and_the_stop_in_atrs():
    m1 = _m1(60 * 24 * 80)
    t1 = m1["open_time"].astype("int64").to_numpy()
    atr1 = np.linspace(0.1, 0.3, len(m1))
    k = np.array([60 * 24 * 35 + 600, 60 * 24 * 40 + 61])
    ev = pd.DataFrame({"k": k, "d": [1, -1], "p0": m1["close"].to_numpy()[k], "atr_L": 1.0,
                       "t_ns": t1[k], "atr_1m": atr1[k], "r0_candle": [0.2, 0.3],
                       "r0_line25": 0.4, "r0_line75": 0.6, "tf": "5m"})
    flags = {"trend": np.ones(len(m1), np.int64), "ldn_ny": np.ones(len(m1), bool),
             "calm": np.ones(len(m1), bool), "t1": t1}
    pl = B.placebos(m1, ev, flags, atr1, seed=5)
    assert len(pl) == B.PLACEBOS * 2
    src = ev.set_index("d").loc[pl["d"].to_numpy()]            # each placebo's own break
    days = (pl["t_ns"].to_numpy() - src["t_ns"].to_numpy()) / (86400 * 10**9)
    assert np.all(days == np.round(days))                      # whole days: same clock time
    assert np.all((np.abs(days) >= 1) & (np.abs(days) <= 30))
    np.testing.assert_allclose(pl["r0_candle"].to_numpy() / atr1[pl["k"].to_numpy()],
                               src["r0_candle"].to_numpy() / src["atr_1m"].to_numpy())
