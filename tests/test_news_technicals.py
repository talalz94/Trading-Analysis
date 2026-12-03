"""experiments/news_technicals.py and news_technicals_live.py: the rules fixed before the run,
on hand-built candles, ticks and calendars (nothing here reads real prices except the 21 Oct gold
fixture, the alert the monitor really sent)."""
import runpy
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from experiments import news_technicals as N
from experiments import news_technicals_live as L

MIN = 60 * 10**9
BIG = np.iinfo(np.int64).max


def T(s):
    return pd.Timestamp(s, tz="UTC").value


def candles(rows, start="2024-07-02 13:00", minutes=1):
    t0 = pd.Timestamp(start)
    t0 = t0.tz_localize("UTC") if t0.tzinfo is None else t0.tz_convert("UTC")
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"], dtype=float)
    df.insert(0, "open_time", pd.date_range(t0, periods=len(df), freq=f"{minutes}min"))
    return df


def walk(df, k0, k1, pos=0, entry=np.nan, b_at=np.nan, b_stop=np.nan, b_tgt=np.nan,
         s_at=np.nan, s_stop=np.nan, s_tgt=np.nan):
    o, h, l, c = N._arr(df)
    return N._walk(o, h, l, c, k0, k1, pos, entry, b_at, b_stop, b_tgt, s_at, s_stop, s_tgt)


FLAT = (100.0, 100.0, 100.0, 100.0)


# ── the walker: one candle-path rule for every trade ─────────────────────────────────────────
def test_a_race_takes_the_level_reached_first_along_the_candle_path():
    df = candles([FLAT, (100, 100.5, 99.8, 100.2), (100.2, 101.2, 100.1, 101.0)])
    r = walk(df, 1, 3, pos=1, entry=100, b_stop=99, b_tgt=101)
    assert (r[5], r[2], r[4]) == (1, 101, 2)
    green = candles([FLAT, (100, 101.5, 98.5, 100.5)])        # reaches both, closes up: low first
    red = candles([FLAT, (100, 101.5, 98.5, 99.5)])            # closes down: high first
    assert walk(green, 1, 2, pos=1, entry=100, b_stop=99, b_tgt=101)[5] == 2
    assert walk(red, 1, 2, pos=1, entry=100, b_stop=99, b_tgt=101)[5] == 1
    assert walk(green, 1, 2, pos=-1, entry=100, s_stop=101, s_tgt=99)[5] == 1   # the mirror
    assert walk(red, 1, 2, pos=-1, entry=100, s_stop=101, s_tgt=99)[5] == 2


def test_an_open_past_a_level_fills_at_the_open_and_time_ends_at_the_last_close():
    r = walk(candles([FLAT, (98, 98.5, 97.5, 98.2)]), 1, 2, pos=1, entry=100, b_stop=99, b_tgt=101)
    assert (r[5], r[2]) == (2, 98)
    r = walk(candles([FLAT, (102, 102.5, 101.8, 102.2)]), 1, 2, pos=1, entry=100, b_stop=99,
             b_tgt=101)
    assert (r[5], r[2]) == (1, 102)
    quiet = candles([FLAT, (100, 100.5, 99.5, 100.3), (100.3, 100.6, 99.7, 100.4)])
    r = walk(quiet, 1, 3, pos=1, entry=100, b_stop=99, b_tgt=101)
    assert (r[5], r[2], r[4]) == (3, 100.4, 2)


def test_the_first_pending_order_to_fill_cancels_the_other():
    oco = dict(b_at=101, b_stop=99, s_at=99, s_stop=101)
    r = walk(candles([(100, 101.5, 99.9, 101.2)]), 0, 1, **oco)
    assert (r[0], r[1], r[5]) == (1, 101, 3)
    for row in ((100, 101.5, 98.5, 100.6), (100, 101.5, 98.5, 99.4)):   # both levels in a candle
        r = walk(candles([row]), 0, 1, **oco)
        assert r[5] == 2 and r[0] * (r[2] - r[1]) == pytest.approx(-2)  # a whipsaw, either way
    assert walk(candles([(102, 102.5, 101.8, 102.1)]), 0, 1, **oco)[1] == 102
    later = candles([(100, 101.5, 99.9, 101.2), (101.2, 101.3, 98.0, 98.5)])
    r = walk(later, 0, 2, **oco)
    assert (r[0], r[5], r[2]) == (1, 2, 99)          # the fall is the long's stop, not a short
    assert walk(candles([(100, 100.5, 99.5, 100.2)]), 0, 1, **oco)[0] == 0


def test_a_race_starts_after_the_signal_candle():
    df = candles([(100, 105, 95, 100), (100, 100.4, 99.6, 100.1), (100.1, 101.3, 100.0, 101.2)])
    r = N.bracket(df, np.array([0]), np.array([100.0]), np.array([1]), np.array([1.0]),
                  np.array([1.0]), np.array([5]))
    assert r["outcome"].iat[0] == 1 and r["k_out"].iat[0] == 2


# ── the signals are the live config's ───────────────────────────────────────────────────────
def test_the_replay_uses_the_live_configs_settings():
    from experiments.early_break_study import STRICT as EARLY
    from quant.alerts.detectors import REGISTRY
    cfg = runpy.run_path(str(N.ROOT / "alerts" / "alerts_config_trendlines.py"))
    al = {a["name"]: a for a in cfg["ALERTS"]}

    def settings(name):
        a = al[name]
        d = REGISTRY[a["kind"]]
        assert a["on"]
        return d.settings({k: v for k, v in a.items() if k in d.params}), a

    def fit(p):
        return dict(min_touches=p["min_touches"], atr_mult=p["swing_size"], fit=p["fit"],
                    line_tol_atr=p["touch_tol"], wick_tol_atr=p["wick_tol"],
                    max_distance_atr=p["max_distance"])

    p, a = settings("trendline broken")
    assert p["closes"] == 1 and (p["full"], p["colour"], p["confirm"]) == (0, 0, 0)
    assert fit(p) == N.STRICT and (p["prefer_newer"], p["hold"], p["span"]) == (False, 0, 0.5)
    assert set(a["tfs"]) == {"5m", "15m"} | set(N.FAMILIES["S1 1h+4h"][1])
    p, a = settings("trendline broken, 1m")
    assert dict(fit(p), prefer_newer=p["prefer_newer"], break_sustain_bars=p["hold"],
                min_span_frac=p["span"]) == N.STRICT_1M and a["tfs"] == ("1m",)
    for name, fam in (("early break, 15m-4h lines", "S3 early"),
                      ("early break, 5m lines", "S4 early 1m")):
        p, a = settings(name)
        _, tfs, base = N.FAMILIES[fam]
        assert tuple(p["line_tfs"]) == tfs and a["tfs"] == (base,) and fit(p) == N.STRICT
    assert EARLY == N.STRICT
    p, a = settings("wedge / triangle formed")
    assert tuple(p["patterns"]) == N.PATTERNS and set(a["tfs"]) == set(N.FAMILIES["S5 patterns"][1])
    assert dict(sensitivity=p["sensitivity"], fit=p["fit"], wick_tol_atr=p["wick_tol"],
                line_tol_atr=p["touch_tol"]) == N.PATTERN_KW


def test_the_1m_break_the_monitor_sent_on_21_october_is_replayed():
    b = pd.read_csv(Path(__file__).parent / "data" / "gold_1m_2026-10-21.csv", comment="#")
    b["open_time"] = pd.to_datetime(b["open_time"], utc=True)
    s = N.line_signals("Gold", b, 1, "1m", "S2 1m")
    down = s[s["dir"] == -1]
    assert T("2026-10-21 18:51") in set(down["t"])                    # the alert's close
    r = down[down["t"] == T("2026-10-21 18:51")].iloc[0]
    assert r["p"] < r["level"] and r["atr"] > 0
    assert b["close"].iat[int(r["k"])] == r["p"]


def test_a_signal_without_a_base_candle_at_its_close_is_dropped():
    base = candles([FLAT] * 5)
    x = pd.DataFrame({"t": [T("2024-07-02 13:03"), T("2024-07-02 13:30")], "p": [100.0, 100.0],
                      "dir": [1, 1], "atr": [1.0, 1.0], "level": [99.0, 99.0]})
    s = N._finish(x, "Gold", "S2 1m", "1m", 1, base, 1)
    assert list(s["t"]) == [T("2024-07-02 13:03")] and list(s["k"]) == [2]


# ── the news tags ───────────────────────────────────────────────────────────────────────────
def _tag1(t, rel, ranks=None, z=None, med_extra=(), d=1):
    hi = pd.DataFrame({"T": np.array(rel, np.int64), "rank": ranks or [3] * len(rel),
                       "z": z or [np.nan] * len(rel)})
    med = np.sort(np.r_[np.array(rel, np.int64), np.array(med_extra, np.int64)])
    return N.tag(pd.DataFrame({"t": [t], "dir": [d]}), hi, med).iloc[0]


def test_after_before_and_quiet_windows():
    t = T("2024-03-05 15:00")
    assert _tag1(t, [t - 60 * MIN]).after and not _tag1(t, [t - 61 * MIN]).after
    r = _tag1(t, [t])
    assert r.before and not r.after                  # a release at the close comes after it
    assert _tag1(t, [t + 60 * MIN]).before and not _tag1(t, [t + 61 * MIN]).before
    assert _tag1(t, [t - 15 * MIN]).after15 and not _tag1(t, [t - 16 * MIN]).after15
    assert _tag1(t, [t - 15 * MIN]).news_cost and not _tag1(t, [t - 16 * MIN]).news_cost
    assert not _tag1(t, [], med_extra=[t + 120 * MIN]).quiet
    assert not _tag1(t, [], med_extra=[t - 120 * MIN]).quiet
    assert _tag1(t, [], med_extra=[t + 121 * MIN]).quiet


def test_the_lead_release_and_the_surprise_for_the_market():
    t = T("2024-03-05 15:00")
    crit_early = [t - 50 * MIN, t - 20 * MIN]
    r = _tag1(t, crit_early, ranks=[4, 3], z=[-1.5, 2.0])
    assert r.lead_T == t - 50 * MIN and r.tandem == "OPPOSITE"       # the higher level leads
    assert _tag1(t, crit_early, ranks=[4, 3], z=[-1.5, 2.0], d=-1).tandem == "SAME"
    r = _tag1(t, crit_early, ranks=[3, 3], z=[2.0, 0.5])
    assert r.lead_T == t - 20 * MIN and r.tandem == "SMALL"          # then the latest
    assert _tag1(t, [t - 5 * MIN], z=[np.nan]).tandem == "NONE"
    cal = pd.DataFrame({"currency": ["USD"], "T": [t - 30 * MIN], "rank": [3], "lead": [0],
                        "title": ["Non-Farm Employment Change"], "zc": [1.5]})
    gold, _ = N.news_moments(cal, "Gold")
    jpy, _ = N.news_moments(cal, "USDJPY")
    assert gold["z"].iat[0] == -1.5 and jpy["z"].iat[0] == 1.5    # a strong US number


def test_new_york_clock_through_the_clock_change():
    assert list(N.ny_clock(np.array([T("2024-07-05 12:30"), T("2024-01-05 13:30")]))) == [510, 510]


# ── the comparison: the same alerts at the same clock time on quiet days ─────────────────────
def _sig(times, dirs, quiet, win, market="Gold", fam="S1 5m", **extra):
    times = np.array(times, np.int64)
    return pd.DataFrame({"market": market, "family": fam, "tf": "5m", "t": times, "dir": dirs,
                         "clock": N.ny_clock(times), "quiet": quiet, "win": win, **extra})


def test_controls_are_quiet_alerts_of_the_same_side_and_half_at_the_same_clock():
    base = T("2024-01-08 13:30")                     # 08:30 New York
    news = _sig([base], [1], [False], [1.0])
    offs = [-30, -20, -10, 0, 5, 10, 15, 20, 25, 30]
    qt = [base + (i + 1) * N.DAY_NS + o * MIN for i, o in enumerate(offs)]
    q = pd.concat([_sig(qt, [1] * 10, [True] * 10, [1, 1, 1, 1, 0, 0, 0, 0, 0, 0.0]),
                   _sig(qt, [-1] * 10, [True] * 10, [1.0] * 10),               # the other side
                   _sig([x + 120 * MIN for x in qt], [1] * 10, [True] * 10, [1.0] * 10)])  # later
    E, n = N.expectation(news, q, "win", BIG)
    assert (n[0], E[0]) == (10, pytest.approx(0.4))
    wide = pd.concat([q.iloc[:9], _sig([base + 20 * N.DAY_NS + 50 * MIN], [1], [True], [1.0])])
    E, n = N.expectation(news, wide, "win", BIG)
    assert (n[0], E[0]) == (10, pytest.approx(0.5))                     # widened to 60 minutes
    E, _ = N.expectation(news, q.iloc[:9], "win", BIG)
    assert np.isnan(E[0])                                               # fewer than 10 at 60
    E, _ = N.expectation(news, q, "win", base + MIN)                    # the controls: other half
    assert np.isnan(E[0])
    late = _sig([T("2024-01-09 04:50")], [1], [False], [1.0])          # 23:50 New York
    q2 = _sig([T("2024-01-10 05:10") + i * N.DAY_NS for i in range(10)], [1] * 10, [True] * 10,
              [1.0] * 10)                                               # 00:10, across midnight
    assert N.expectation(late, q2, "win", BIG)[1][0] == 10


def test_the_bootstrap_resamples_release_moments_not_signals():
    d = np.r_[np.full(40, 0.5), np.full(20, -0.5)]
    cl = np.r_[np.zeros(40), np.ones(20)]
    assert 0.15 < np.mean(N.cluster_boot(d, cl) <= 0) < 0.35          # two releases prove nothing
    assert np.mean(N.cluster_boot(d, np.arange(60)) <= 0) < 0.05       # 60 independent ones would
    w = np.r_[np.ones(30), np.zeros(30)]
    assert np.mean(N.cluster_boot_diff(w, np.arange(60) < 30, np.arange(60)) <= 0) == 0


def _q1_set(win_news, n_news=80, n_quiet=560):
    tn = pd.date_range("2021-01-04 08:30", periods=n_news, freq="7D", tz=N.NY).tz_convert("UTC").asi8
    tq = pd.date_range("2021-01-05 08:35", periods=n_quiet, freq="1D", tz=N.NY).tz_convert("UTC").asi8
    news = _sig(tn, [1] * n_news, [False] * n_news, win_news, after=True, before=False,
                lead_T=tn - 30 * MIN, before_T=-1, r_a=0.1, r_b=np.nan)
    quiet = _sig(tq, [1] * n_quiet, [True] * n_quiet, (np.arange(n_quiet) % 2).astype(float),
                 after=False, before=False, lead_T=-1, before_T=-1, r_a=0.0, r_b=np.nan)
    return pd.concat([news, quiet], ignore_index=True)


def test_q1_calls_a_family_better_or_worse_only_in_both_halves():
    seventy = (np.arange(80) % 10 < 7).astype(float)
    r = N.judge_q1(_q1_set(seventy), ("S1 5m",), "after", "lead_T")
    assert r["verdict"] == "BETTER" and r["delta"] == pytest.approx(0.2, abs=0.02)
    r = N.judge_q1(_q1_set(1 - seventy), ("S1 5m",), "after", "lead_T")
    assert r["verdict"] == "WORSE"
    split = np.r_[seventy[:40], 1 - seventy[40:]]                       # good, then bad
    assert N.judge_q1(_q1_set(split), ("S1 5m",), "after", "lead_T")["verdict"] == "no difference"
    lopsided = np.r_[(np.arange(40) % 10 < 9), (np.arange(40) % 10 < 4)].astype(float)
    r = N.judge_q1(_q1_set(lopsided), ("S1 5m",), "after", "lead_T")    # +0.4 then -0.1
    assert r["p better"] < N.P_MAX and r["verdict"] == "no difference"  # significant, one half
    assert N.judge_q1(_q1_set(seventy[:50], n_news=50), ("S1 5m",), "after",
                      "lead_T")["verdict"] == "too few"


def _q2_set(win_same=0.8, nm_same=0.5, ra_same=0.3, nm_ra=0.0, n=60, nm_fwd=None):
    t = pd.date_range("2020-01-06 09:00", periods=2 * n, freq="3D", tz=N.NY).tz_convert("UTC").asi8
    same = np.arange(2 * n) % 2 == 0
    pat = lambda p, m: (np.arange(m) % 10 < round(10 * p)).astype(float)   # noqa: E731
    win = np.empty(2 * n)
    win[same], win[~same] = pat(win_same, n), pat(0.4, n)
    nm = np.where(same, nm_same, 0.5)
    if nm_fwd is not None:                                              # the forward half's
        nm[(np.arange(2 * n) >= n) & same] = nm_fwd
    return pd.DataFrame({"family": "S2 1m", "after": True, "t": t, "lead_T": t - 20 * MIN,
                         "tandem": np.where(same, "SAME", "OPPOSITE"), "win": win,
                         "nm_win": nm, "r_a": np.where(same, ra_same, -0.1), "nm_r_a": nm_ra})


def test_tandem_helps_only_when_it_beats_the_opposite_and_the_surprise_alone():
    r = N.judge_q2(_q2_set(), ("S2 1m",))
    assert r["helps"] and r["trade"]
    assert not N.judge_q2(_q2_set(nm_same=0.8), ("S2 1m",))["helps"]    # the surprise does it all
    r = N.judge_q2(_q2_set(nm_same=0.3, nm_fwd=0.85), ("S2 1m",))       # beats it in train only
    assert r["p same > metronome"] < N.P_MAX and not r["helps"]
    assert not N.judge_q2(_q2_set(win_same=0.4), ("S2 1m",))["helps"]
    assert not N.judge_q2(_q2_set(ra_same=-0.05), ("S2 1m",))["trade"]
    assert not N.judge_q2(_q2_set(nm_ra=0.5), ("S2 1m",))["trade"]


# ── the scores ──────────────────────────────────────────────────────────────────────────────
def test_trade_a_pays_twice_the_cost_after_news_and_trade_b_is_the_line_trade():
    df = candles([FLAT, (100, 101.2, 99.9, 101.1)])
    s = pd.DataFrame({"t": 0, "k": [0, 0], "p": [100.0, 100.0], "dir": [1, 1], "atr": [1.0, 1.0],
                      "line_min": [1, 1], "level": [99.0, 99.0], "news_cost": [False, True]})
    r = N.score(s, df, 1, "Gold")
    assert list(r["win"]) == [1.0, 1.0]
    assert r["r_a"].tolist() == pytest.approx([1 - 0.20, 1 - 0.40])
    # stop half an ATR under the line (98.5: 1.5 away), target 2R (103) not reached: out at 101.1
    assert r["r_b"].iat[0] == pytest.approx((1.1 - 0.2) / 1.5)


def test_the_metronome_starts_later_at_the_same_new_york_time_on_quiet_days():
    base = candles([FLAT] * (40 * 288), start="2024-01-01 00:00", minutes=5)
    t = T("2024-01-08 13:30")                                          # 08:30 New York
    med = np.array([t + N.DAY_NS], np.int64)                            # day +1 is not quiet
    ks = N.metronome_starts(base, 5, np.array([t]), med)[0]
    st = base["open_time"].astype("int64").to_numpy()[ks] + 5 * MIN
    assert (ks >= 0).all() and set(N.ny_clock(st)) == {510}
    days = (st - t) // N.DAY_NS
    assert days.min() >= 2 and days.max() <= 30
    late = T("2024-02-01 13:30")                       # 31 days of candles before, 8 after
    st = base["open_time"].astype("int64").to_numpy()[N.metronome_starts(
        base, 5, np.array([late]), np.zeros(0, np.int64))[0]] + 5 * MIN
    assert ((st - late) // N.DAY_NS >= 1).all()         # never a day before the alert


def test_the_news_metronome_uses_other_surprises_at_the_same_delay():
    t0 = T("2023-01-10 13:30")
    rel = {"lead": (t0, 2.0), "ok1": (t0 + 10 * N.DAY_NS, -1.5), "ok2": (t0 + 200 * N.DAY_NS, 1.2),
           "far": (t0 + 400 * N.DAY_NS, 3.0), "same day": (t0 + 120 * MIN, 2.0),
           "small": (t0 + 20 * N.DAY_NS, 0.5)}
    hi = pd.DataFrame({"T": [v[0] for v in rel.values()], "rank": 3,
                       "z": [v[1] for v in rel.values()]})
    n = (t0 + 402 * N.DAY_NS - (t0 - N.DAY_NS)) // (5 * MIN)
    base = candles([FLAT] * int(n), start=pd.Timestamp(t0 - N.DAY_NS, tz="UTC"), minutes=5)
    t_open = base["open_time"].astype("int64").to_numpy()
    o, h, l, c = (base[k].to_numpy().copy() for k in ("open", "high", "low", "close"))
    for lab, (Tx, z) in rel.items():                                    # 10 min after each release
        k = np.searchsorted(t_open, Tx + 10 * MIN)                     # the candle after the start
        up = z > 0 if lab in ("far", "same day", "small") else z < 0    # wrong picks would win
        h[k], l[k], c[k] = (102.0, 99.9, 101.5) if up else (100.1, 98.0, 98.5)
    base["high"], base["low"], base["close"] = h, l, c
    sig = pd.DataFrame({"t": [t0 + 10 * MIN], "lead_T": [t0], "tandem": ["SAME"], "dir": [1],
                        "family": ["S1 5m"], "tf": ["5m"], "line_min": [5], "news_cost": [False]})
    out = N.news_metronome(sig, hi, base, 5, lambda f, tf, x: 1.0, "Gold")
    assert out["nm_win"].iat[0] == 0.0 and out["nm_r_a"].iat[0] < -0.9


# ── T2: the straddle ────────────────────────────────────────────────────────────────────────
def test_ticks_fill_a_buy_on_the_ask_a_sell_on_the_bid_and_stop_from_the_next_tick():
    t0 = 1_000 * MIN
    tt = t0 + np.arange(5) * 10**9
    bid = np.array([100.0, 100.8, 101.2, 99.5, 98.9])
    r = N._tick_trade(tt, bid, bid + 0.4, t0, t0 + MIN, 0, np.nan, 101.0, 99.0)
    assert r[0] == 1 and r[1:] == pytest.approx((101.2, 98.9, 2))
    r = N._tick_trade(tt, bid, bid + 0.4, t0, t0 + int(3.5e9), 0, np.nan, 101.0, 99.0)
    assert r[3] == 3 and r[2] == pytest.approx(99.5)                   # out at the last bid
    bid = np.array([100.0, 99.5, 98.8, 99.2, 101.3])
    r = N._tick_trade(tt, bid, bid + 0.4, t0, t0 + MIN, 0, np.nan, 101.0, 99.0)
    assert r[0] == -1 and r[1:] == pytest.approx((98.8, 101.7, 2))
    wide = np.array([100.0, 98.9, 100.0, 100.0, 100.0])
    ask = np.array([100.4, 101.2, 100.4, 100.4, 100.4])                 # one tick past both
    r = N._tick_trade(tt, wide, ask, t0, t0 + MIN, 0, np.nan, 101.0, 99.0)
    assert r[0] == 1 and r[3] == 3 and r[2] == pytest.approx(100.0)
    flat = np.full(5, 100.0)
    assert N._tick_trade(tt, flat, flat + 0.4, t0, t0 + MIN, 0, np.nan, 101.0, 99.0)[0] == 0


def _straddle_minutes(T0):
    rows = [FLAT] * 70
    df = candles(rows, start=pd.Timestamp(T0 - 65 * MIN, tz="UTC"))
    t = df["open_time"].astype("int64").to_numpy()
    df.loc[t == T0 - 62 * MIN, "high"] = 120.0                           # outside the 60 minutes
    df.loc[t == T0 - 61 * MIN, "high"] = 104.0                           # the first inside
    df.loc[t == T0 - 30 * MIN, "low"] = 97.0
    df.loc[t == T0 - 1 * MIN, "high"] = 110.0                            # the minute before: not range
    df.loc[t == T0 - 2 * MIN, "close"] = 100.5                           # P0
    df["A"] = 10.0
    return df


def test_the_straddle_levels_come_from_before_the_last_minute():
    T0 = T("2024-03-08 13:30")
    lv = N.straddle_levels(_straddle_minutes(T0), np.array([T0])).iloc[0]
    assert lv["P0"] == 100.5 and lv["d1_up"] == pytest.approx(100.8)
    assert lv["d1_dn"] == pytest.approx(100.2)
    assert (lv["d2_up"], lv["d2_dn"]) == (104.0, 97.0)


def test_a_fill_in_the_minute_before_goes_on_on_ticks():
    T0 = T("2024-03-08 13:30")
    m1 = _straddle_minutes(T0)                                          # D2: 104 / 97, not reached
    t = m1["open_time"].astype("int64").to_numpy()
    m1.loc[t == T0 - MIN, ["open", "high", "low", "close"]] = (100.5, 100.9, 100.4, 100.85)
    tk = pd.DataFrame({"t": pd.to_datetime(T0 + np.array([1, 2, 3]) * 10**9, utc=True),
                       "bid": [100.7, 100.1, 100.15], "ask": [100.9, 100.3, 100.35]})
    rel = pd.DataFrame({"T": [T0], "rank": [4]})
    st = N.straddle_ticks(m1, rel, lambda h: tk)
    d1 = st[(st["dist"] == "D1") & (st["exit"] == 1)].iloc[0]
    assert d1["filled"] and d1["pre_release"] and d1["side"] == 1
    assert d1["entry"] == pytest.approx(100.8) and d1["out"] == pytest.approx(100.1)   # its stop
    assert d1["R"] == pytest.approx((100.1 - 100.8 - 0.20) / 0.6)
    assert not st[st["dist"] == "D2"]["filled"].any()


def test_only_whole_tick_hours_are_used(tmp_path, monkeypatch):
    from experiments import round_numbers_ticks as RT
    monkeypatch.setattr(RT, "hour_path", lambda h: tmp_path / f"{h}.parquet")
    h = T("2024-03-08 13:00") // N.H_NS
    m1 = candles([(100, 100.5, 99.5, 100.2), (100.2, 100.8, 100.1, 100.6)],
                 start="2024-03-08 13:00")
    ticks = pd.DataFrame({"t": pd.to_datetime(T("2024-03-08 13:00") + np.array([0, 30, 60, 90])
                                              * 10**9, utc=True),
                          "bid": [100.5, 99.5, 100.8, 100.1], "ask": 0.0})
    ticks.to_parquet(tmp_path / f"{h}.parquet")
    assert N.whole_hours([h], m1) == {h: True}
    ticks.iloc[:2].to_parquet(tmp_path / f"{h}.parquet")              # the second minute missing
    assert N.whole_hours([h], m1) == {h: False}
    assert N.whole_hours([h + 1], m1) == {h + 1: False}                # no file


# ── T3: the first candle's break ────────────────────────────────────────────────────────────
def test_the_first_candle_break_its_target_its_whipsaw_and_its_time_exit():
    T0 = T("2024-01-08 13:30")
    first = (100, 101, 99, 100.2)
    rows = [FLAT] + [first, (100, 101.5, 99.8, 101.3), (101.3, 103.2, 101.2, 103.0)] + [FLAT] * 14
    m5 = candles(rows, start=pd.Timestamp(T0 - 5 * MIN, tz="UTC"), minutes=5)
    r = N.first_candle(m5, np.array([T0]), 5, np.array([0.2])).iloc[0]
    assert r["side"] == 1 and r["how"] == 1 and r["R"] == pytest.approx((2 - 0.2) / 2)
    rows[2] = (100, 101.5, 98.5, 100.6)                                 # both levels: a whipsaw
    m5 = candles(rows, start=pd.Timestamp(T0 - 5 * MIN, tz="UTC"), minutes=5)
    assert N.first_candle(m5, np.array([T0]), 5, np.array([0.0]))["R"].iat[0] == pytest.approx(-1)
    rows[2] = (100, 100.5, 99.5, 100.2)
    rows[3] = (100.2, 101.2, 100.1, 101.1)                              # long at 101, then flat
    m5 = candles(rows, start=pd.Timestamp(T0 - 5 * MIN, tz="UTC"), minutes=5)
    r = N.first_candle(m5, np.array([T0]), 5, np.array([0.0])).iloc[0]
    assert r["how"] == 3 and r["R"] == pytest.approx((100 - 101) / 2)  # out at T+65's close
    r = N.first_candle(m5, np.array([T0]), 15, np.array([0.0])).iloc[0]
    assert r["ok"]                                                      # three candles' range
    assert not N.first_candle(m5, np.array([T0 + 2 * MIN]), 5, np.array([0.0]))["ok"].iat[0]
    gap = m5.drop(index=2).reset_index(drop=True)                       # a candle missing
    assert not N.first_candle(gap, np.array([T0]), 15, np.array([0.0]))["ok"].iat[0]


def test_the_first_candle_placebo_runs_later_at_the_same_clock_on_quiet_days():
    T0 = T("2024-01-08 13:30")
    m5 = candles([FLAT] * (40 * 288), start="2024-01-01 00:00", minutes=5)
    pl = N.first_candle_placebo(m5, np.array([T0]), 5, np.array([0.1]),
                                np.array([T0 + 3 * N.DAY_NS], np.int64))
    assert len(pl) == N.DRAWS and set(N.ny_clock(pl["T"].to_numpy())) == {510}
    days = (pl["T"].to_numpy() - T0) // N.DAY_NS
    assert days.min() >= 1 and days.max() <= 30 and 3 not in set(days)
    assert (pl["T_src"] == T0).all()
    busy = T0 + np.arange(1, 28) * N.DAY_NS                             # news on days 1-27
    pl = N.first_candle_placebo(m5, np.array([T0]), 5, np.array([0.1]), busy)
    assert set((pl["T"].to_numpy() - T0) // N.DAY_NS) == {28, 29, 30}   # only the quiet ones


def test_returns_pass_only_positive_in_both_halves_and_without_the_best_five():
    T_ = np.arange(80) * N.DAY_NS
    good = np.where(np.arange(80) % 2 == 0, 1.0, -0.6)
    assert N.judge_returns(good, T_, 30)["passes"]
    assert not N.judge_returns(np.r_[good[:40], -good[40:]], T_, 30)["passes"]
    lucky = np.r_[good[:40], np.full(35, -0.1), np.full(5, 10.0)]       # forward = five winners
    assert not N.judge_returns(lucky, T_, 30)["passes"]
    assert not N.judge_returns(good, T_, 30, placebo=np.full(80, 1.0), placebo_T=T_)["passes"]
    assert N.judge_returns(good[:50], T_[:50], 30)["verdict"] == "too few"


# ── the live record ─────────────────────────────────────────────────────────────────────────
def _alerts_db(path):
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE events (id TEXT PRIMARY KEY, alert TEXT, category TEXT, "
                "priority TEXT, market TEXT, tf TEXT, bar_time TEXT, close_time TEXT, what TEXT, "
                "side TEXT, price REAL, detail TEXT, created TEXT, late INTEGER DEFAULT 0, "
                "status TEXT DEFAULT 'new', outbox_id INTEGER)")
    rows = [("a", "trendline broken", "15m", "broke a resistance trendline", "bull", "sent"),
            ("b", "early break, 15m-4h lines", "5m", "1h support line: 5m close below", "bear",
             "sent"),
            ("c", "wedge / triangle formed", "1h", "Rising wedge formed", "bear", "sent"),
            ("d", "wedge / triangle formed", "1h", "Rising wedge breakout", "bear", "sent"),
            ("e", "trendline broken, 1m", "1m", "broke a support trendline", "bear", "queued"),
            ("f", "news", "release", "CPI m/m", "", "sent"),
            ("g", "trendline broken", "4h", "broke a support trendline", "bear", "sent")]
    for i, (id_, al, tf, what, side, st) in enumerate(rows):
        con.execute("INSERT INTO events (id, alert, market, tf, close_time, what, side, price, "
                    "status) VALUES (?, ?, 'Gold', ?, ?, ?, ?, 4000.0, ?)",
                    (id_, al, tf, f"2026-11-1{i}T13:30:00+00:00", what, side, st))
    con.commit()
    con.close()


def test_the_live_record_is_read_without_changing_it(tmp_path):
    db = tmp_path / "alerts.db"
    _alerts_db(db)
    before = db.read_bytes()
    al = L.read_alerts(str(db))
    assert db.read_bytes() == before
    got = {(r.family, r.tf, r.dir) for r in al.itertuples()}
    assert got == {("S1 15m", "15m", 1), ("S3 early", "1h", -1), ("S5 patterns", "1h", -1),
                   ("S1 1h+4h", "4h", -1)}                    # not a shape forming, not unsent
    assert list(al.loc[al["family"] == "S5 patterns", "what"]) == ["Rising wedge breakout"]
    copy = L.copy_db(str(db), str(tmp_path / "copy.db"))
    con = sqlite3.connect(copy)
    assert con.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 7
    con.close()
