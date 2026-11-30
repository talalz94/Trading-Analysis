"""experiments/round_numbers_capped.py: the capped orders on hand-built ticks and candles -- SKIP
keeps a fill within its cap and drops one beyond it; LIMIT leaves an order c past the level that
fills when the price comes back, is cancelled when the target comes first and expires with the
window; the late fill keeps the trade's stop and target prices, so its risk and room change; the
exit is walked on the ticks, then on the 1m candles the way the 1m study reads them; a buy is the
mirror; and the pre-registered decision."""
import numpy as np
import pandas as pd
import pytest

from experiments import round_numbers_capped as C
from experiments import round_numbers_ticks as T

T0 = pd.Timestamp("2025-03-03 10:00", tz="UTC")
NS = 10**9


def ticks(rows):
    """(seconds after T0, bid, ask) -> arrays t (ns), bid, ask."""
    s, b, a = zip(*rows)
    t = (T0 + pd.to_timedelta(s, unit="s")).astype("int64").to_numpy()
    return t, np.array(b, float), np.array(a, float)


def candles(n=40, price=100.0, rows=None):
    """n flat 1m candles from T0; rows = {minute: (o, h, l, c)} overrides."""
    o = np.full(n, price)
    h, l, c = o.copy(), o.copy(), o.copy()
    for k, (a, b, d, e) in (rows or {}).items():
        o[k], h[k], l[k], c[k] = a, b, d, e
    t = (T0 + pd.to_timedelta(np.arange(n), unit="min")).astype("int64").to_numpy()
    return t, o, h, l, c


def row(tk, side=1, level=100.0, minute=1, A=10.0, r=0.5, entry=None):
    """A measured touch (round_numbers_ticks.measure) with the 1m study's fields filled in."""
    t, b, a = tk
    df = pd.DataFrame({"t": pd.to_datetime(t, utc=True), "bid": b, "ask": a})
    e = level if entry is None else entry
    stop = level + side * 0.3 * A
    tc = pd.DataFrame({"t_ns": [(T0 + pd.Timedelta(minutes=minute)).value], "level": [level],
                       "side": [side], "entry": [e], "grid": [0], "r": [r],
                       "risk": [abs(e - stop)], "step": [50.0], "own": [True],
                       "market": ["Gold"], "A": [A], "run": [0.15], "back": [0.3],
                       "k": [minute], "half": ["train"]})
    m = T.measure(tc, df).iloc[0]
    assert m["status"] == "ok"
    return m


def orders(m, tk, cd, **kw):
    t, b, a = tk
    return {x["order"]: x for x in C.touch_orders(m, t, b, a, *cd, **kw)}


def test_skip_keeps_a_fill_within_its_cap_and_drops_one_beyond_it():
    # falling into 100: the first bid at or below it is 99.70, 0.30 past the level
    tk = ticks([(0, 100.5, 100.7), (61, 99.70, 99.90), (62, 99.6, 99.8)])
    m = row(tk)
    x = orders(m, tk, candles(), limits=())
    assert x["PLAIN"]["taken"] and x["PLAIN"]["cost"] == pytest.approx(0.20 + 0.30)
    assert x["SKIP 0.5"]["taken"] and x["SKIP 1"]["taken"]
    assert not x["SKIP 0.25"]["taken"] and not x["SKIP 0.1"]["taken"]
    assert x["SKIP 0.5"]["r"] == x["PLAIN"]["r"] and x["SKIP 0.5"]["cost"] == x["PLAIN"]["cost"]


def test_a_limit_fills_when_the_price_comes_back_and_keeps_the_trades_stop_and_target():
    # the sell stop triggers at 99.30 (0.70 past 100); the bid comes back to 99.50 at 10:01:30,
    # then falls to the target 98.50 (100 - 0.15 x 10). The stop stays at 103 (100 + 0.3 x 10)
    tk = ticks([(0, 100.5, 100.7), (61, 99.30, 99.50), (90, 99.50, 99.75), (120, 98.50, 98.70)])
    x = orders(row(tk), tk, candles())
    lim = x["LIMIT 0.5"]
    assert lim["taken"] and lim["how"] == "limit" and lim["entry"] == pytest.approx(99.5)
    assert lim["risk"] == pytest.approx(3.5)
    assert lim["r"] == pytest.approx(1.0 / 3.5)                 # 99.50 -> 98.50 on a 3.50 risk
    assert lim["cost"] == pytest.approx(0.20)                   # a limit fill: the spread only
    assert lim["cost_duka"] == pytest.approx(0.25)              # the spread at the fill tick
    assert x["LIMIT 1"]["how"] == "trigger"                     # within $1: filled at the trigger
    assert x["LIMIT 0"]["how"] == "target first"                # the bid never came back to 100
    assert x["SKIP 0.5"]["how"] == "skipped"


def test_a_limit_is_cancelled_when_the_target_comes_first_and_expires_with_the_window():
    # the bid runs straight on to the target: the order 0.50 past the level never fills
    tk = ticks([(0, 100.5, 100.7), (61, 99.30, 99.50), (80, 98.40, 98.60), (100, 99.60, 99.8)])
    assert orders(row(tk), tk, candles())["LIMIT 0.5"]["how"] == "target first"
    # the bid comes back only after the window (10 minutes after the touch candle began)
    tk = ticks([(0, 100.5, 100.7), (61, 99.30, 99.50), (60 + 600, 99.60, 99.8)])
    assert orders(row(tk), tk, candles())["LIMIT 0.5"]["how"] == "expired"


def test_the_exit_is_walked_on_the_candles_after_the_tick_window():
    tk = ticks([(0, 100.5, 100.7), (61, 99.30, 99.50), (90, 99.50, 99.75), (200, 99.0, 99.2)])
    m = row(tk)
    # minute 11 is the first candle after the window (it ends 10 minutes after the 10:01 candle)
    # an open above the stop (103) exits at that open; minute 5, inside the tick window, is the
    # ticks' to judge (they never reach the stop), so its candle is not read again
    x = orders(m, tk, candles(rows={5: (100.0, 103.5, 99.9, 100.0),
                                    13: (103.4, 103.6, 103.2, 103.5)}))["LIMIT 0.5"]
    assert x["r"] == pytest.approx(-(103.4 - 99.5) / 3.5)
    # a candle reaching both: red = its high first = the stop; green = its low first = the target
    x = orders(m, tk, candles(rows={13: (100.0, 103.5, 98.0, 99.0)}))["LIMIT 0.5"]
    assert x["r"] == pytest.approx(-1.0)
    x = orders(m, tk, candles(rows={13: (100.0, 103.5, 98.0, 101.0)}))["LIMIT 0.5"]
    assert x["r"] == pytest.approx(1.0 / 3.5)
    # neither by the last candle: out at its close
    x = orders(m, tk, candles(n=20, rows={19: (99.5, 99.6, 99.4, 99.2)}))["LIMIT 0.5"]
    assert x["r"] == pytest.approx((99.5 - 99.2) / 3.5)


def test_a_buy_is_the_mirror():
    # rising into 100: the buy stop triggers on the ask at 100.80 (0.80 past); the ask comes back
    # down to 100.50, then the bid reaches the target 101.50
    tk = ticks([(0, 99.4, 99.6), (61, 100.60, 100.80), (90, 100.30, 100.50),
                (120, 101.50, 101.70)])
    x = orders(row(tk, side=-1), tk, candles())
    lim = x["LIMIT 0.5"]
    assert lim["how"] == "limit" and lim["entry"] == pytest.approx(100.5)
    assert lim["risk"] == pytest.approx(100.5 - 97.0)
    assert lim["r"] == pytest.approx(1.0 / 3.5)
    assert not x["SKIP 0.5"]["taken"] and x["SKIP 1"]["taken"]
    # a buy limit fills on the ASK: the bid back at 100.40 with the ask at 100.60 is no fill,
    # and the price then runs to the target without it
    tk = ticks([(0, 99.4, 99.6), (61, 100.60, 100.80), (90, 100.40, 100.60),
                (120, 101.50, 101.70)])
    assert orders(row(tk, side=-1), tk, candles())["LIMIT 0.5"]["how"] == "target first"


def test_the_plain_trade_walked_on_the_ticks_exits_where_they_say():
    tk = ticks([(0, 100.5, 100.7), (61, 99.95, 100.15), (100, 98.40, 98.6)])
    m = row(tk)
    t, b, a = tk
    assert C.plain_walk(m, t, b, *candles()) == pytest.approx(98.5)


def _o(removed_train, removed_fwd, kept=0.10, round_removed=-0.2):
    """A long table of PLAIN and SKIP 0.5 rows: per half 10 kept trades and 2 removed ones."""
    rows, i = [], 0
    for half, rem in (("train", removed_train), ("fwd", removed_fwd)):
        for j in range(12):
            gone = j >= 10
            kind = "round" if j % 2 == 0 else "made-up"
            net = (round_removed if kind == "round" else rem) if gone else kept
            for order in ("PLAIN", "SKIP 0.5"):
                taken = order == "PLAIN" or not gone
                rows.append({"touch": i, "order": order, "taken": taken, "half": half,
                             "kind": kind, "grid": 0 if kind == "round" else 1,
                             "t_ns": T0.value + i * 7 * 86400 * NS, "market": "Gold",
                             "r": net if taken else np.nan, "net": net if taken else np.nan,
                             "net_duka": net if taken else np.nan})
            i += 1
    return pd.DataFrame(rows)


def test_the_decision_is_the_pre_registered_one(monkeypatch):
    monkeypatch.setattr(C, "SKIPS", (0.5,))
    monkeypatch.setattr(C, "order_names", lambda *a, **k: ["PLAIN", "SKIP 0.5"])
    v = C.verdict(_o(-0.3, -0.3))
    assert v.loc["VERDICT: adopt SKIP $0.50", "passes"]
    # the removed trades made money in one half: keep the plain order
    assert not C.verdict(_o(-0.3, 0.4))["passes"].iloc[-1]
    # they lost, but less than... nothing: removed above kept in a half
    assert not C.verdict(_o(-0.3, -0.3, kept=-0.5, round_removed=-0.6))["passes"].iloc[-1]
    # all touches together the removed trades lost, but on the round ones they were winners
    v = C.verdict(_o(-0.9, -0.9, round_removed=0.4))
    assert v["passes"].iloc[:4].all() and not v["passes"].iloc[4] and not v["passes"].iloc[-1]


def test_the_old_years_decision_is_the_one_fixed():
    idx = pd.MultiIndex.from_product([list(C.OLD_PERIODS), ["round"], ["SKIP 0.5", "SKIP 0.1"]])
    t = pd.DataFrame({"speed a year": [1.0, 2.0, 1.0, 1.5]}, index=idx)
    assert C.old_verdict(t)["passes"].iloc[-1]
    t.loc[("2016-24", "round", "SKIP 0.1"), "speed a year"] = 0.9       # slower in one period
    assert not C.old_verdict(t)["passes"].iloc[-1]


def test_the_old_table_keeps_what_each_cap_says():
    rows = []
    for i, (jump, r) in enumerate([(0.05, 0.5), (0.2, -1.0), (0.6, -1.0), (0.05, 0.5), (0.08, 0.5)]):
        rows.append({"status": "ok", "t_ns": pd.Timestamp("2010-03-01", tz="UTC").value + i * 86400 * NS,
                     "grid": 0, "jump": jump, "slip": 0.0, "spread": 0.3, "r": r, "risk": 5.0,
                     "A": 100.0, "slip_1s": 0.0})
    t = C.old_table(pd.DataFrame(rows))
    assert t.loc[("2006-15", "round", "PLAIN"), "trades"] == 5
    assert t.loc[("2006-15", "round", "SKIP 0.5"), "trades"] == 4
    assert t.loc[("2006-15", "round", "SKIP 0.1"), "trades"] == 3
    assert t.loc[("2006-15", "round", "SKIP 0.0015 DATR"), "trades"] == 3      # 0.15 at a DATR of 100
    assert t.loc[("2006-15", "round", "SKIP 0.1"), "R after 0.20 + slip"] == pytest.approx(0.5 - 0.04)
