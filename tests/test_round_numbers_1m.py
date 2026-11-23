"""experiments/round_numbers_1m.py: the run-past trade under each reading of the candle that fills
it, on hand-built candles; the readings ARE experiments/break_retest.py's fill rules and the earlier
studies' own kernel; the counting of quarters, cells and trades the reading decides; the cost in R;
and, on real data (skipped without it), the 5m candles being the 1m ones added up and the example
trade of the docs; and the OLD YEARS' data check, the
window it picks, the by-year tables, the slippage that erases a trade and the six pre-registered
tests of the verdict."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from experiments import break_retest as B
from experiments import round_numbers_1m as G
from experiments import round_numbers_more as M
from experiments import round_numbers_study as R

ROOT = Path(__file__).resolve().parents[1]
L0, A0 = 100.0, 10.0              # the level and the day's range of the hand-built trades


def frame(rows, A=A0, start="2024-01-01"):
    """1m candles from (open, high, low, close) rows, with a fixed day's range A."""
    o, h, l, c = (np.array(v, float) for v in zip(*rows))
    t = pd.date_range(start, periods=len(rows), freq="min", tz="UTC")
    return pd.DataFrame({"open_time": t, "open": o, "high": h, "low": l, "close": c, "A": A})


def flat(n, p):
    return [(p, p, p, p)] * n


def read(rows, side, rule, run=0.15, back=0.15, horizon=24):
    """The trade on the first of `rows`, a touch of 100 from above (side +1, a sell) or below."""
    rows = list(rows) + flat(40, rows[-1][3])
    df = frame(rows)
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    f, r, rk, e, x, px = G._run_read(o, h, l, c, np.array([0], np.int64), np.array([L0]),
                                     np.array([side], np.int64), np.array([A0]), run, back,
                                     horizon, rule)
    return {"filled": bool(f[0]), "r": r[0], "risk": rk[0], "entry": e[0], "x": int(x[0]),
            "exit": px[0]}


def by_rule(rows, side, **kw):
    return {rule: round(read(rows, side, rule, **kw)["r"], 4) for rule in G.RULES}


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE FILL CANDLE (a sell at 100 from above: target 98.5, stop 101.5, DATR 10)
# ═════════════════════════════════════════════════════════════════════════════════════════════
def test_a_fill_candle_reaching_both_is_read_five_ways():
    # red: open 101 -> high 102 -> down through 100 (the fill) -> low 98 -> close 99. Its high
    # may have come before the fill (the path says it did); its low came after for certain
    assert by_rule([(101.0, 102.0, 98.0, 99.0)], 1) == {3: 1.0, 1: 1.0, 2: -1.0, 0: 1.0, 4: -1.0}
    # green, the low short of the target: open -> low (the fill on the way) -> high 102 through
    # the stop -> close 101. The path and the worst case say stopped; best and certain-only carry
    # on to the flat candles after it and close at 101 after 24 of them
    r = by_rule([(100.5, 102.0, 99.5, 101.0)], 1)
    assert r == {3: -1.0, 1: round(-1 / 1.5, 4), 2: -1.0, 0: round(-1 / 1.5, 4), 4: -1.0}
    # a CLOSE beyond the stop is certain under every reading
    assert set(by_rule([(100.5, 102.0, 99.5, 101.8)], 1).values()) == {-1.0}
    # nothing reached on the fill candle: every reading carries on alike
    assert set(by_rule([(100.4, 100.6, 99.9, 100.2), (100.2, 100.3, 98.4, 98.6)], 1).values()) \
        == {1.0}


def test_an_open_at_or_beyond_the_level_fills_there_and_the_whole_candle_follows():
    # opened below the level (from above): in at 99.5, risk 2, target 98.5 = +0.5R
    t = read([(99.5, 102.0, 98.0, 99.0)], 1, 1)
    assert t["entry"] == 99.5 and t["risk"] == pytest.approx(2.0)
    # the whole candle came after the fill: both wicks count, so only the best case takes it,
    # and the path reads a red candle high first, a green one low first
    assert by_rule([(99.5, 102.0, 98.0, 99.0)], 1) == {3: -1.0, 1: 0.5, 2: -1.0, 0: -1.0, 4: -1.0}
    assert by_rule([(99.5, 102.0, 98.0, 99.8)], 1)[3] == 0.5
    # an open exactly AT the level is a fill at the open too: its high counts even in the best
    # case; a cent above it, the high may have come before the fill
    assert read([(100.0, 101.6, 99.0, 99.5)], 1, 1)["r"] == pytest.approx(-1.0)
    assert read([(100.01, 101.6, 99.0, 99.5)], 1, 1)["r"] == pytest.approx((100 - 99.5) / 1.5)
    # opened past the target already: nothing left to win, no trade
    assert not read([(98.0, 98.4, 97.0, 97.5)], 1, 3)["filled"]


def test_a_later_candle_reaching_both_is_the_target_only_in_the_best_case_or_on_its_path():
    quiet = (100.4, 100.6, 99.9, 100.2)                      # the fill, nothing else reached
    red, green = (100.2, 102.0, 98.0, 99.0), (100.2, 102.0, 98.0, 101.0)
    assert by_rule([quiet, red], 1) == {3: -1.0, 1: 1.0, 2: -1.0, 0: -1.0, 4: -1.0}
    assert by_rule([quiet, green], 1) == {3: 1.0, 1: 1.0, 2: -1.0, 0: -1.0, 4: -1.0}
    # a buy at 100 from below (stop 98.5, target 101.5): green goes low first = the stop
    up = (99.6, 100.1, 99.4, 99.8)
    assert by_rule([up, (99.8, 102.0, 98.0, 101.0)], -1)[3] == -1.0
    assert by_rule([up, (99.8, 102.0, 98.0, 99.0)], -1)[3] == 1.0


def test_an_open_beyond_either_exits_there_and_time_closes_at_the_close():
    quiet = (100.4, 100.6, 99.9, 100.2)
    assert set(by_rule([quiet, (102.5, 103.0, 102.0, 102.5)], 1).values()) == {round(-2.5 / 1.5, 4)}
    assert set(by_rule([quiet, (97.0, 97.5, 96.5, 97.0)], 1).values()) == {2.0}
    drift = [(100.3, 100.5, 100.1, 100.4)] * 60              # opens and closes apart
    t = read([quiet] + drift, 1, 3, horizon=24)
    assert t["x"] == 24 and t["r"] == pytest.approx(-0.4 / 1.5)     # the CLOSE 24 candles on


def test_the_buy_from_below_is_the_mirror_of_the_sell_from_above():
    # the red sell candle reflected through 100 is a green buy candle
    assert by_rule([(99.0, 102.0, 98.0, 101.0)], -1) == {3: 1.0, 1: 1.0, 2: -1.0, 0: 1.0, 4: -1.0}
    up = read([(99.6, 100.1, 99.4, 99.8), (99.8, 101.8, 99.7, 101.6)], -1, 3, back=0.3)
    assert up["risk"] == pytest.approx(3.0) and up["r"] == pytest.approx(0.5)


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE READINGS ARE THE ONES ALREADY IN THE PROJECT
# ═════════════════════════════════════════════════════════════════════════════════════════════
def _walk(n=4000, gaps=0.0, seed=1):
    rng = np.random.default_rng(seed)
    c = 1000 + np.cumsum(rng.normal(0, 1.5, n))
    o = np.r_[c[0], c[:-1]] + np.where(rng.random(n) < gaps, rng.normal(0, 4, n), 0.0)
    h = np.maximum(o, c) + rng.exponential(0.8, n)
    l = np.minimum(o, c) - rng.exponential(0.8, n)
    df = frame(list(zip(o, h, l, c)))
    ev = R.events_for("T", df, 0.0, "5m", steps=(20.0,), split="2024-01-02")
    return df, ev


def test_reading_4_is_the_earlier_studies_own_kernel():
    df, ev = _walk(gaps=0.05)
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    k, L = ev["k"].to_numpy(np.int64), ev["level"].to_numpy(float)
    s, a = ev["side"].to_numpy(np.int64), ev["A"].to_numpy(float)
    assert len(ev) > 100 and (o[k] != np.r_[c[0], c[:-1]][k]).any()      # gaps among them
    for run, back in G.RUNS:
        f0, r0, k0 = M._run(o, h, l, c, k, L, s, a, run, back, 24)
        f1, r1, k1, _, _, _ = G._run_read(o, h, l, c, k, L, s, a, run, back, 24, 4)
        assert (f0 == f1).all()
        np.testing.assert_allclose(r1[f1], r0[f0])
        np.testing.assert_allclose(k1[f1], k0[f0])


def _break_retest(o, h, l, c, k, L, s, a, run, back, hold, rule):
    """The same order as break_retest's FADE: a 'break' on the candle before the touch with its
    stop s0 at the level, far enough that it is never cancelled, the order's stop back x DATR."""
    r0 = 1e6
    q = np.zeros(len(c), np.int64)
    rk, rx = np.zeros(1, np.int64), np.zeros(1, np.int64)
    rr, rc = np.zeros(1), np.zeros(1)
    _, nrec = B._run(o, h, l, c, q, 1, np.array([k - 1], np.int64), np.array([s], np.int64),
                     np.array([L + s * r0]), np.array([r0]), np.array([True]), 2,
                     back * a / r0, run / back, 0.0, 0.0, 5, hold, rule, True, rk, rx, rr, rc)
    return nrec == 1, rr[0], rx[0]


def test_readings_0_to_3_are_break_retests_fill_rules():
    # gap-free candles (each opens at the last close): break_retest sets its stop and target from
    # the entry and this study from the level, which differ only when a candle opens beyond it
    df, ev = _walk(gaps=0.0, seed=2)
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    ev = ev[ev["k"] < len(c) - 3]
    k, L = ev["k"].to_numpy(np.int64), ev["level"].to_numpy(float)
    s, a = ev["side"].to_numpy(np.int64), ev["A"].to_numpy(float)
    assert len(ev) > 100
    hits = 0
    for run, back in G.RUNS:
        for rule in (0, 1, 2, 3):
            f, r, _, _, x, _ = G._run_read(o, h, l, c, k, L, s, a, run, back, 24, rule)
            assert f.all()
            for i in range(len(k)):
                ok, rb, xb = _break_retest(o, h, l, c, k[i], L[i], s[i], a[i], run, back, 24, rule)
                assert ok and r[i] == pytest.approx(rb) and x[i] == xb
            hits += len(k)
    assert hits > 800


# ═════════════════════════════════════════════════════════════════════════════════════════════
# COSTS AND COUNTING
# ═════════════════════════════════════════════════════════════════════════════════════════════
def _touch_frame(fx=1.0):
    rows = flat(30, 110.0) + [(110.0, 110.0, 99.5, 100.2)] + flat(30, 100.2)
    df = frame(rows)
    df["fx"] = fx
    ev = R.events_for("T", df, 0.0, "5m", steps=(20.0,), split="2024-01-02")
    return df, ev


def test_the_cost_is_in_r_of_the_trades_own_risk_and_gold_elsewhere_pays_golds_dollar_cost():
    df, ev = _touch_frame()
    assert list(ev["level"]) == [100.0]                      # the only level approached
    gold = G.trades_for("Gold", df, ev, "1m")
    one = gold[(gold["run"] == 0.15) & (gold["back"] == 0.3) & (gold["rule"] == 3)]
    assert one["risk"].iat[0] == pytest.approx(3.0)
    assert one["cost_r"].iat[0] == pytest.approx(G.COSTS["Gold"] / 3.0)
    assert one["net"].iat[0] == pytest.approx(one["r"].iat[0] - G.COSTS["Gold"] / 3.0)
    df, ev = _touch_frame(fx=0.9)                            # gold in euros: 0.20 dollars
    eur = G.trades_for("Gold/EUR", df, ev, "1m")
    assert eur["cost_r"].iat[0] == pytest.approx(G.COSTS["Gold"] * 0.9 / eur["risk"].iat[0])
    btc = G.trades_for("BTC", df.assign(fx=1.0), ev, "1m")
    assert btc["cost_r"].iat[0] == pytest.approx(G.COSTS["BTC"] / btc["risk"].iat[0])
    # every (target, stop) and reading, once each
    assert len(gold) == len(G.RUNS) * len(G.RULES)


def test_the_sign_test():
    assert G.sign_p(10, 10) == pytest.approx(1 / 1024)
    assert G.sign_p(9, 10) == pytest.approx(11 / 1024)
    assert G.sign_p(0, 5) == pytest.approx(1.0)


def _tr(rows, base="1m", market="Gold", run=0.15, back=0.3):
    """A hand-made trade table: (time, grid, half, step, side, net, rule, ev)."""
    t, g, hh, st, sd, net, rule, ev = zip(*rows)
    return pd.DataFrame({"t_ns": pd.to_datetime(list(t), utc=True).astype("int64"),
                         "grid": g, "half": hh, "step": st, "side": sd, "net": net,
                         "r": net, "win": np.array(net) > 0, "rule": rule, "ev": ev,
                         "own": True, "market": market, "base": base, "run": run,
                         "back": back})


def test_quarters_are_counted_against_coin_flips():
    rows = []
    # beats made-up and makes money / beats it at a loss / neither / beats it and makes money
    for i, (qd, rnd, fake) in enumerate([("2025-01-15", 0.3, 0.1), ("2025-04-15", -0.1, -0.3),
                                         ("2025-07-15", -0.2, 0.1), ("2025-10-15", 0.4, 0.0)]):
        for j in range(5):
            for rule in (3, 1, 2):
                rows.append((qd, 0, "train", 100.0, 1, rnd, rule, 10 * i + j))
                rows.append((qd, 1, "train", 100.0, 1, fake, rule, 100 + 10 * i + j))
    # a fifth quarter with too few trades is left out
    rows += [("2026-01-15", 0, "fwd", 100.0, 1, 0.5, 3, 900), ("2026-01-15", 1, "fwd", 100.0, 1,
                                                                -0.5, 3, 901)]
    t = G.quarter_table(_tr(rows))
    row = t.loc[("1m", "0.15 beyond / 0.3 back", "candle path (MT5)")]
    assert row["quarters"] == 4 and row["round beats made-up"] == 3
    assert row["p (sign test)"] == pytest.approx(round(G.sign_p(3, 4), 3))
    assert row["round makes money"] == 2 and row["made-up makes money"] == 2


def test_survivors_need_both_halves_and_are_counted_against_chance():
    rows = []
    # cell (100, sell): round beats made-up and makes money in both halves
    # cell (500, sell): beats it in the first half only
    for hh, a, b in (("train", 0.2, 0.0), ("fwd", 0.1, -0.1)):
        for j in range(5):
            rows += [("2025-03-01", 0, hh, 100.0, 1, a, 3, j), ("2025-03-01", 1, hh, 100.0, 1, b, 3, j)]
    for hh, a, b in (("train", 0.2, 0.0), ("fwd", -0.2, 0.0)):
        for j in range(5):
            rows += [("2025-03-01", 0, hh, 500.0, 1, a, 3, j), ("2025-03-01", 1, hh, 500.0, 1, b, 3, j)]
    t = G.survivor_table(_tr(rows), rules=(3,))
    row = t.loc[("1m gold", "0.15 beyond / 0.3 back", "candle path (MT5)")]
    assert row["cells"] == 2 and row["round beats made-up in both halves"] == 1
    assert row["chance"] == 0.5 and row["...and makes money in both"] == 1


def test_a_trade_is_decided_by_the_reading_when_best_and_worst_differ():
    rows = []
    for ev, grid, best, worst in ((0, 0, 0.5, 0.5), (1, 0, 0.5, -1.0), (2, 1, 0.5, 0.5),
                                  (3, 1, -1.0, -1.0)):
        rows += [("2025-03-01", grid, "train", 100.0, 1, best, 1, ev),
                 ("2025-03-01", grid, "train", 100.0, 1, worst, 2, ev)]
    t = G.decided_table(_tr(rows))
    row = t.loc[("1m", "0.15 beyond / 0.3 back")]
    assert row["trades"] == 4
    assert row["decided by the reading, round %"] == 50.0 and row["made-up %"] == 0.0


# ═════════════════════════════════════════════════════════════════════════════════════════════
# REAL DATA (skipped without it)
# ═════════════════════════════════════════════════════════════════════════════════════════════
HAVE_GOLD = ((ROOT / "data" / "xauusd_1m").exists()
             and (ROOT / "data" / "dukascopy_spot_XAUUSD_5m.parquet").exists())


@pytest.mark.skipif(not HAVE_GOLD, reason="needs data/xauusd_1m and the 5m gold cache")
def test_the_5m_candles_are_the_1m_candles_added_up():
    m1, m5 = G.load("Gold", "1m"), G.load("Gold", "5m")
    agg = {"open": "first", "high": "max", "low": "min", "close": "last"}
    r = m1.set_index("open_time")[list(agg)].resample("5min").agg(agg).dropna().reset_index()
    x = r.merge(m5, on="open_time", suffixes=("_1m", "_5m"))
    assert len(x) >= 0.99 * len(m5)
    for k in agg:
        np.testing.assert_array_equal(x[f"{k}_1m"].to_numpy(), x[f"{k}_5m"].to_numpy())
    # and so the day's range is the same on both
    a = m1[["open_time", "A"]].merge(m5[["open_time", "A"]], on="open_time")
    np.testing.assert_allclose(a["A_x"].to_numpy(), a["A_y"].to_numpy(), equal_nan=True)


@pytest.mark.skipif(not HAVE_GOLD, reason="needs the 5m gold cache")
def test_the_years_before_are_the_5m_cache_up_to_where_the_1m_data_starts():
    m5 = G.load("Gold", "5m before")
    t = m5["open_time"]
    assert t.min() >= pd.Timestamp(G.BEFORE[0], tz="UTC")
    assert t.max() < pd.Timestamp(G.START, tz="UTC") <= t.max() + pd.Timedelta(days=4)
    assert t.min() < pd.Timestamp("2021-08-03", tz="UTC")


@pytest.mark.skipif(not HAVE_GOLD, reason="needs data/xauusd_1m")
def test_the_example_of_the_docs():
    # 23 Oct 2026: gold fell to 4,000 at 01:55 UTC; the sell at 4,000 reached its target
    # 3,988.46 (0.15 x a DATR of $76.92 below) at 02:00, every reading alike
    e = G.example(4000, "2026-10-23 01:00", "2026-10-23 03:00")
    tr = e["trade"]
    assert len(tr) == len(G.RULES) and (tr["entry"] == 4000.0).all()
    assert (tr["r"] == 0.5).all() and tr["A"].iat[0] == pytest.approx(76.92, abs=0.01)
    t = e["candles"].set_index(e["candles"].index)["open_time"]
    assert str(t.loc[int(tr["x"].iat[0])]) == "2026-10-23 02:00:00+00:00"


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE OLD YEARS: the data check, the window, the tables, the verdict
# ═════════════════════════════════════════════════════════════════════════════════════════════
def test_a_spike_is_a_price_nothing_near_it_confirms():
    rows = flat(20, 100.0)
    rows[10] = (100.0, 106.0, 100.0, 100.0)          # 6 above every close near it: DATR 10 -> 5
    rows[14] = (100.0, 104.0, 100.0, 100.0)          # only 4 above: not one
    df = frame(rows)
    sp = G.spikes(df, df["A"].to_numpy())
    assert list(np.flatnonzero(sp)) == [10]
    # a real move: the closes after it go there too
    rows = flat(10, 100.0) + [(100.0, 106.0, 100.0, 105.5)] + flat(10, 105.5)
    assert not G.spikes(frame(rows), np.full(21, 10.0)).any()
    # a low spike, and no spike while the day's range is unknown
    rows = flat(20, 100.0)
    rows[10] = (100.0, 100.0, 94.0, 100.0)
    assert list(np.flatnonzero(G.spikes(frame(rows), np.full(20, 10.0)))) == [10]
    assert not G.spikes(frame(rows), np.full(20, np.nan)).any()


def test_an_hour_agrees_when_its_minutes_reach_the_hourly_high_and_low():
    rows = flat(180, 4000.0)
    rows[30] = (4000.0, 4001.0, 3999.0, 4000.0)      # hour 1: its minutes reach 4001 and 3999
    rows[90] = (4000.0, 4000.5, 3999.0, 4000.0)      # hour 2: a tick missing, 4000.5 not 4001
    rows[150] = (4000.0, 4001.0, 3999.5, 4000.0)     # hour 3: the low missing, 3999.5 not 3999
    m1 = frame(rows)
    t = pd.date_range("2024-01-01", periods=3, freq="h", tz="UTC")
    h1 = pd.DataFrame({"open_time": t, "open": 4000.0, "high": [4001.3, 4001.0, 4001.0],
                       "low": [3999.0, 3999.0, 3999.0], "close": 4000.0})
    ok = G.hour_agreement(m1, h1)
    # 0.01% of 4,001 is $0.40, so 4001.3 against 4001.0 agrees; 4001.0 against 4000.5 does not,
    # and neither does a low $0.50 short
    assert list(ok) == [True, False, False]


def _week_of_minutes(start, n, price=100.0):
    t = pd.date_range(start, periods=n, freq="min", tz="UTC")
    return pd.DataFrame({"open_time": t, "open": price, "high": price + 0.5, "low": price - 0.5,
                         "close": price})


def test_quality_counts_coverage_and_agreement_per_year():
    # a full week (6,000 minutes) in 2006 and 2007, half a week in 2005; the hourly file agrees
    # everywhere except 2007, where every hour's high is $1 higher than its minutes reach
    m1 = pd.concat([_week_of_minutes("2005-03-07", 3000), _week_of_minutes("2006-03-06", 6000),
                    _week_of_minutes("2007-03-05", 6000)], ignore_index=True)
    agg = {"open": "first", "high": "max", "low": "min", "close": "last"}
    h1 = (m1.set_index("open_time")[list(agg)].resample("h").agg(agg).dropna().reset_index())
    h1.loc[h1["open_time"].dt.year == 2007, "high"] += 1.0
    q = G.quality(m1, h1, ref_week=6000.0)
    assert list(q.index) == [2005, 2006, 2007]
    assert list(q["coverage"]) == [0.5, 1.0, 1.0]
    assert list(q["agree"]) == [1.0, 1.0, 0.0]
    assert list(q["spikes"]) == [0, 0, 0]
    assert list(q["passes"]) == [False, True, False]


def test_the_old_window_starts_after_the_last_year_that_fails():
    q = pd.DataFrame({"passes": [False, True, False, True, True]},
                     index=[2005, 2006, 2007, 2008, 2009])
    assert G.old_window(q) == "2008-01-01"
    assert G.old_window(q.assign(passes=True)) == "2005-01-01"
    assert G.old_window(q.assign(passes=[True, True, True, True, False])) is None


def _old(years, round_wins=0.8, fake_wins=0.6, weeks=30, risk=3.0, A=10.0, rules=(3, 1, 2)):
    """A hand-made old-years trade table: each week of each year one round trade and three
    made-up ones; a share of them win +0.5R, the rest lose -1R (net = gross here)."""
    rows = []
    ev = 0
    for y in years:
        rw = round_wins[y] if isinstance(round_wins, dict) else round_wins
        fw = fake_wins[y] if isinstance(fake_wins, dict) else fake_wins
        for w in range(weeks):
            t = pd.Timestamp(f"{y}-01-05", tz="UTC") + pd.Timedelta(weeks=w)
            for grid, share in ((0, rw), (1, fw), (2, fw), (1, fw)):
                net = 0.5 if (w * 7 + grid) % 10 < round(10 * share) else -1.0
                for rule in rules:
                    rows.append({"t_ns": t.value, "grid": grid, "own": True, "market": "Gold",
                                 "base": "1m old", "run": 0.15, "back": 0.3, "rule": rule,
                                 "ev": ev, "net": net, "r": net, "win": net > 0, "risk": risk,
                                 "A": A, "half": "train" if y < years[len(years) // 2] else "fwd",
                                 "step": 100.0, "side": 1, "placebo_r": np.nan})
                ev += 1
    return pd.DataFrame(rows)


def test_the_old_year_table_has_one_row_per_year_and_reading():
    tr = _old([2010, 2011], round_wins={2010: 0.8, 2011: 0.5}, fake_wins=0.6)
    t = G.old_year_table(tr)
    assert list(t.index) == [2010, 2011]
    assert list(t["round trades"]) == [30, 30]
    assert t.loc[2010, "round win %"] == 80.0 and t.loc[2011, "round win %"] == 50.0
    assert t.loc[2010, "round - fake (path)"] > 0 > t.loc[2011, "round - fake (path)"]
    assert t.loc[2010, "(best)"] == t.loc[2010, "round - fake (path)"]


def test_the_slippage_that_erases_a_trade():
    x = pd.DataFrame({"own": True, "grid": [0, 0, 1, 1], "net": [0.2, 0.1, -0.05, -0.05],
                      "risk": [2.0, 4.0, 2.0, 4.0], "A": 10.0})
    s = G.slippage(x)
    # $0.40 more per trade: 0.2 - 0.4/2 = 0 and 0.1 - 0.4/4 = 0
    assert s["to zero, $"] == pytest.approx(0.4) and s["to zero, DATR"] == pytest.approx(0.04)
    assert s["to made-up, $"] == pytest.approx(round(0.2 / 0.375, 2))


def test_the_verdict_applies_the_six_pre_registered_tests():
    years = list(range(2010, 2016))
    v = G.verdict(_old(years))
    assert v["passes"].iloc[:6].all() and v.loc["VERDICT", "rule"] == "PASS AS A TRADE"
    assert v.loc["3. years where round beats made-up", "value"] == "6 of 6"
    # round better than made-up but losing money: the run past is real, the trade is not
    v = G.verdict(_old(years, round_wins=0.6, fake_wins=0.4))
    assert v["passes"].iloc[:3].all() and not v["passes"].iloc[3]
    assert v.loc["VERDICT", "rule"] == "PASS"
    # better in only half the years: FAIL whatever the pooled numbers say
    half = {y: (0.8 if y % 2 else 0.5) for y in years}
    v = G.verdict(_old(years, round_wins=half, fake_wins=0.6))
    assert not v.loc["3. years where round beats made-up", "passes"]
    assert v.loc["VERDICT", "rule"] == "FAIL"
    # too few years for the sign test: FAIL
    v = G.verdict(_old(years[:3]))
    assert v.loc["VERDICT", "rule"] == "FAIL"
    # ahead every year but on too few trades to tell (t 1.8): FAIL on test 1 alone
    v = G.verdict(_old(years[:5], round_wins=0.7, fake_wins=0.6, weeks=20))
    assert not v["passes"].iloc[0] and v["passes"].iloc[1:6].all()
    assert v.loc["VERDICT", "rule"] == "FAIL"
    # the worst reading loses money while the candle path makes it: test 4 reads the WORST one
    tr = _old(years)
    worst_round = (tr["rule"] == 2) & (tr["grid"] == 0)
    tr.loc[worst_round, "net"] = tr.loc[worst_round, "net"] - 0.25
    v = G.verdict(tr)
    assert not v.loc["4. pooled round R after costs, worst reading", "passes"]
    assert v.loc["5. years where round R after costs > 0", "passes"]
    assert v.loc["VERDICT", "rule"] == "PASS"
    # a profit that is one big winner: test 6 takes the BEST 1% out, and then it loses
    tr = _old(years, round_wins=0.65, fake_wins=0.4)
    rnd = tr.index[(tr["grid"] == 0)]
    first = tr.loc[rnd, "ev"].min()
    tr.loc[tr["ev"] == first, "net"] = 30.0
    v = G.verdict(tr)
    assert v.loc["4. pooled round R after costs, worst reading", "passes"]
    assert not v.loc["6. pooled round R, best 1% taken out", "passes"]


def test_the_old_years_stop_where_the_first_test_began(monkeypatch):
    # a stand-in folder running past Jul 2024: the old years must still end there
    t = pd.date_range("2005-06-01", "2025-06-01", freq="7D", tz="UTC")
    fake = pd.DataFrame({"open_time": t, "open": 100.0, "high": 101.0, "low": 99.0,
                         "close": 100.0})
    monkeypatch.setattr(G, "_folder", lambda key: fake.copy())
    m = G.load("Gold", "1m old")
    assert m["open_time"].min() >= pd.Timestamp(G.OLD_START, tz="UTC")
    assert m["open_time"].max() < pd.Timestamp(G.START, tz="UTC")


HAVE_OLD = (ROOT / "data" / "xauusd_1m_old").exists()


@pytest.mark.skipif(not HAVE_OLD, reason="needs data/xauusd_1m_old")
def test_the_old_years_are_the_old_folder_cut_to_where_the_first_test_began():
    m1 = G.load("Gold", "1m old")
    t = m1["open_time"]
    assert t.min() >= pd.Timestamp(G.OLD_START, tz="UTC")
    assert t.max() < pd.Timestamp(G.START, tz="UTC")
    assert t.min() < pd.Timestamp(G.OLD_START, tz="UTC") + pd.Timedelta(days=7)
