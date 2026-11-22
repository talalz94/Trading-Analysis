"""Round numbers (experiments/round_numbers_study.py, 22 Nov 2026): the levels and their fake twins,
what counts as an APPROACH (within the margin, after price was away; a gap through counts), how
fresh it was (days since price was last within the margin; censored at the start of the data), the
quick bounce trade's fill and exit rules on hand-built candles, placebos that start AFTER the
entry, swing ends and the side they stopped on, the take-profit race's next level and freshness,
and approaches that are causal by truncation."""
import numpy as np
import pandas as pd
import pytest

from experiments import round_numbers_study as R
from experiments.fvg_magnet import daily_atr_on


def _candles(rows, A=10.0, start="2026-01-05 00:00", freq="1h"):
    """rows = (open, high, low, close); a constant day's range A unless A is an array."""
    a = np.array(rows, float)
    t = pd.date_range(start, periods=len(a), freq=freq, tz="UTC")
    df = pd.DataFrame({"open_time": t, "open": a[:, 0], "high": a[:, 1], "low": a[:, 2],
                       "close": a[:, 3]})
    df["A"] = A
    return df


def _flat(p):
    return (p, p, p, p)


def test_the_grids_their_fake_twins_and_each_levels_class():
    assert 3500.0 in R.grid(3400, 3600, 100)
    assert {3437.5, 3537.5} <= set(R.grid(3400, 3600, 100, 0.375))
    assert {3462.5, 3562.5} <= set(R.grid(3400, 3600, 100, 0.625))
    assert {3312.5, 3687.5} <= set(R.grid(3000, 4000, 500, 0.375)) | set(R.grid(3000, 4000, 500, 0.625))
    gold = R.steps_of("Gold")
    np.testing.assert_array_equal(R.level_class([3500, 3000, 3600, 3550, 3537.5], gold),
                                  [500, 1000, 100, 50, 0])
    fx = R.steps_of("EURUSD")
    lv = R.grid(1.08, 1.12, 0.005)                          # floating point: 1.1 is 1.1000000000000001
    cls = dict(zip(np.round(lv, 4), R.level_class(lv, fx)))
    assert cls[1.1] == 0.10 and cls[1.105] == 0.005 and cls[1.11] == 0.01 and cls[1.0] if 1.0 in cls else True
    assert R.level_class([1.15, 1.0], fx).tolist() == [0.05, 0.10]
    assert R.steps_of("USDJPY") == R.JPY and R.steps_of("AUDUSD") == R.FX


def test_an_approach_needs_price_away_first_and_one_per_visit():
    # level 100, day's range 10: margin 0.15 = 1.5, away 0.5 = 5
    rows = [_flat(110), _flat(108), (108, 108, 101.4, 102),       # comes within 1.5: an approach
            (102, 103, 101, 102), (102, 104, 101.2, 103),           # still near: no second one
            (103, 106, 103, 106), (106, 107, 105.5, 106),           # away by >= 5 again
            (106, 106, 101.6, 102),                                 # 101.6: not within 1.5
            (102, 102, 101.5, 101.5)]                               # 101.5: within -> approach
    ev = R.approaches(_candles(rows), np.array([100.0]), 0.15)
    assert ev["k"].tolist() == [2, 8]
    assert ev["side"].tolist() == [1, 1]                            # came from above: a buy
    # from below, the mirror
    rows = [_flat(90), _flat(92), (92, 98.6, 92, 98)]
    ev = R.approaches(_candles(rows), np.array([100.0]), 0.15)
    assert ev["k"].tolist() == [2] and ev["side"].tolist() == [-1]


def test_freshness_counts_days_since_price_was_last_within_the_margin():
    rows = [_flat(110)] * 24 + [(110, 110, 101, 102)]               # first visit: hour 24
    rows += [_flat(110)] * (24 * 40) + [(110, 110, 100.5, 101)]     # back 40 days + 1 h later
    ev = R.approaches(_candles(rows), np.array([100.0]), 0.15)
    assert len(ev) == 2
    assert np.isnan(ev["days"].iat[0]) and ev["lb"].iat[0] == pytest.approx(1.0)  # censored
    assert ev["days"].iat[1] == pytest.approx((24 * 40 + 1) / 24)
    f = R.fresh_flags(ev["days"], ev["lb"])
    assert f["fresh30"].tolist() == [False, True]                   # censored at 1 day: unknown
    assert f["recent"].tolist() == [False, False]
    assert not f["fresh90"].any()
    # a first visit 400 days into the data is fresh at 90 and 365 days: the data says so
    f = R.fresh_flags(np.array([np.nan, 10.0]), np.array([400.0, 400.0]))
    assert f["fresh365"].tolist() == [True, False] and f["recent"].tolist() == [False, True]
    assert R.bucket(np.array([np.nan, 10.0, 45.0, 200.0, 400.0, np.nan]),
                    np.array([400.0, 1, 1, 1, 1, 50.0])).tolist() == [
        "365d+", "<30d", "30-90d", "90-365d", "365d+", "unknown"]


def test_a_gap_through_the_level_is_an_approach():
    rows = [_flat(110), (110, 110, 104, 104),                       # closes 104, above 100 + 1.5
            (97, 98, 96, 97)]                                       # opens BELOW 100: a gap through
    ev = R.approaches(_candles(rows), np.array([100.0]), 0.15)
    assert ev["k"].tolist() == [2] and ev["side"].tolist() == [1]


def _quick(rows, side=1, L=100.0, A=10.0, margin=0.15, stop=0.15, target=0.3, horizon=10):
    a = np.array(rows, float)
    o, h, l, c = a[:, 0], a[:, 1], a[:, 2], a[:, 3]
    f, e, rk, r, x, amb = R._quick(o, h, l, c, np.array([0]), np.array([L]), np.array([side]),
                                   np.array([A]), margin, stop, target, horizon)
    return bool(f[0]), round(float(e[0]), 6), round(float(rk[0]), 6), round(float(r[0]), 6), \
        int(x[0]), bool(amb[0])


def test_the_quick_trade_buys_at_the_margin_edge_and_takes_its_target():
    # level 100, DATR 10: buy 101.5, stop 98.5, target 104.5 (risk 3, reward 3)
    f, e, rk, r, x, amb = _quick([(103, 103, 101.0, 102), (102, 104.6, 101.9, 104)])
    assert (f, e, rk, r, x, amb) == (True, 101.5, 3.0, 1.0, 1, False)
    # not reached: the edge of the margin itself was not traded
    assert _quick([(103, 103, 101.6, 102)])[0] is False
    # opened through the edge (a gap): filled at the open, target from there
    f, e, rk, r, x, _ = _quick([(100.5, 101, 100.2, 100.8), (100.8, 103.6, 100.6, 103.4)])
    assert (f, e, rk, r) == (True, 100.5, 2.0, 1.5)                 # target 100.5 + 3 = 103.5
    # opened through the stop too: no trade
    assert _quick([(98.0, 99, 97.5, 98.5)])[0] is False


def test_on_the_fill_candle_the_stop_counts_and_the_target_needs_a_close():
    assert _quick([(103, 103, 98.0, 102)])[3] == -1.0              # low reached the stop
    # the high passes the target on the fill candle but the close does not: still open
    f, e, rk, r, x, _ = _quick([(103, 105, 101.0, 103), (103, 103.5, 102.5, 103)], horizon=1)
    assert x == 1 and r == pytest.approx((103 - 101.5) / 3)         # out at the horizon's close
    # a close beyond it counts on the fill candle
    assert _quick([(103, 105, 101.0, 104.8)])[3:5] == (1.0, 0)


def test_later_candles_open_beyond_fills_at_the_open_and_both_is_the_stop():
    f, e, rk, r, x, amb = _quick([(103, 103, 101.0, 102), (102, 105, 98.0, 103)])
    assert (r, amb) == (-1.0, True)                                 # both in one candle: the stop
    f, e, rk, r, x, amb = _quick([(103, 103, 101.0, 102), (97.0, 97.5, 96.0, 97)])
    assert r == pytest.approx((97.0 - 101.5) / 3) and not amb       # gapped through: the open
    f, e, rk, r, x, amb = _quick([(103, 103, 101.0, 102), (105.0, 106, 104.9, 105.5)])
    assert r == pytest.approx((105.0 - 101.5) / 3)                  # gapped past the target


def test_the_short_is_the_mirror():
    # level 100 approached from below: sell 98.5, stop 101.5, target 95.5
    f, e, rk, r, x, amb = _quick([(97, 99.0, 97, 98), (98, 98.2, 95.4, 96)], side=-1)
    assert (f, e, rk, r) == (True, 98.5, 3.0, 1.0)
    assert _quick([(97, 102.0, 97, 98)], side=-1)[3] == -1.0
    assert _quick([(97, 98.4, 97, 98)], side=-1)[0] is False


def test_placebos_start_1_to_30_days_after_the_entry():
    t = pd.date_range("2026-01-01", periods=24 * 120, freq="1h", tz="UTC").asi8
    k = np.arange(0, 24 * 60, 37)
    kq = R.placebo_k(t, k, np.random.default_rng(1))
    gap = (t[kq] - t[k]) / R.DAY_NS
    assert (gap >= 1.0).all() and (gap <= 30.0 + 1 / 24).all()


def test_swing_ends_and_the_side_they_stopped_on():
    # DATR 10, swings of 5 (z 0.5): a high at 1,049, a low at 1,000.8, a high at 1,053
    p = [1030, 1040, 1049, 1044, 1030, 1010, 1000.8, 1006, 1030, 1053, 1047, 1040]
    df = _candles([(x, x, x, x) for x in p])
    pi, pp, pt, pc = R._zigzag(df["high"].to_numpy(), df["low"].to_numpy(), df["A"].to_numpy(), 0.5)
    assert pi.tolist() == [2, 6, 9] and pp.tolist() == [1049, 1000.8, 1053]
    assert pt.tolist() == [1, -1, 1] and pc.tolist() == [3, 7, 10]  # confirmed 5 back from it
    tv = R.turns("Gold", df.assign(open_time=pd.date_range("2026-01-05", periods=len(df),
                                                            freq="1D", tz="UTC")))
    z = tv[tv["z"] == 0.5].set_index("k")
    assert z.loc[2, "d0_50"] == pytest.approx(0.1)                   # 1 short of 1,050: BEFORE
    assert z.loc[6, "d0_50"] == pytest.approx(0.08)                  # 0.8 above 1,000: BEFORE
    assert z.loc[9, "d0_50"] == pytest.approx(-0.3)                  # 3 past 1,050: OVERSHOT
    assert z.loc[9, "d0_100"] == pytest.approx(4.7)                  # 47 short of 1,100
    assert z.loc[2, "d1_50"] == pytest.approx(1.975)                 # the fake 1,068.75


def _walk(n=24 * 400, seed=3, start=1000.0):
    rng = np.random.default_rng(seed)
    c = start + np.cumsum(rng.normal(0, 3, n))
    o = np.r_[start, c[:-1]]
    h = np.maximum(o, c) + rng.uniform(0, 2, n)
    l = np.minimum(o, c) - rng.uniform(0, 2, n)
    t = pd.date_range("2024-01-01", periods=n, freq="1h", tz="UTC")
    df = pd.DataFrame({"open_time": t, "open": o, "high": h, "low": l, "close": c})
    df["A"] = daily_atr_on(df, "BTC")
    return df


def test_approaches_are_causal_by_truncation():
    df = _walk()
    lv = R.grid(df["low"].min(), df["high"].max(), 50.0)
    full = R.approaches(df, lv, 0.15)
    for cut in (24 * 60 + 7, 24 * 200 + 13, 24 * 333):
        d = df.iloc[:cut][["open_time", "open", "high", "low", "close"]].copy()
        d["A"] = daily_atr_on(d, "BTC")                             # the day's range re-derived
        part = R.approaches(d, lv, 0.15)
        want = full[full["k"] < cut].sort_values(["level", "k"]).reset_index(drop=True)
        got = part.sort_values(["level", "k"]).reset_index(drop=True)
        pd.testing.assert_frame_equal(got[["level", "k", "side", "days"]],
                                      want[["level", "k", "side", "days"]])


def test_events_keep_each_real_level_once_in_its_own_classes_grid():
    df = _walk(start=1000.0)
    ev = R.events_for("BTC", df.assign(**{c: df[c] * 60 for c in ("open", "high", "low",
                                                                    "close", "A")}), 0.15)
    real = ev[ev["grid"] == 0]
    own = real[real["own"]]
    assert (own["cls"] == own["step"]).all()
    assert (ev.loc[ev["grid"] > 0, "own"]).all() and (ev.loc[ev["grid"] > 0, "cls"] == 0).all()
    assert (ev["step"] >= R.SPACING * ev["A"] - 1e-9).all()          # grids finer than a day: out
    # a level is in every grid it divides, but counted once
    per = own.groupby(["level", "k"]).size()
    assert (per == 1).all()


def test_the_take_profit_race_aims_at_the_next_level_each_way():
    df = _walk(seed=5)
    tp = R.tp_races("BTC", df.assign(**{c: df[c] * 60 for c in ("open", "high", "low",
                                                                 "close", "A")}), "1h")
    assert len(tp) > 0
    c = df["close"].to_numpy() * 60
    p = c[tp["k"].to_numpy()]
    S, ph = tp["step"].to_numpy(), np.array([0.0, 0.375, 0.625])[tp["grid"].to_numpy()]
    up = tp["side"].to_numpy() > 0
    L = tp["level"].to_numpy()
    assert (np.where(up, L > p, L < p)).all()                        # beyond the price
    assert (np.where(up, L - S <= p, L + S >= p)).all()              # the NEXT one
    q = L / S - ph
    assert np.allclose(q, np.round(q))                               # on its own grid
    assert ((tp["d_atr"] >= R.TP_NEAR) & (tp["d_atr"] <= R.TP_FAR)).all()
    # fresh: the level was not within the margin over the past N days (brute force)
    h, l = df["high"].to_numpy() * 60, df["low"].to_numpy() * 60
    A = df["A"].to_numpy() * 60
    t = df["open_time"].astype("int64").to_numpy()
    for i in np.random.default_rng(0).choice(len(tp), 200, replace=False):
        k, Li, s = int(tp["k"].iat[i]), L[i], tp["side"].iat[i]
        w = (t > t[k] - 30 * R.DAY_NS) & (np.arange(len(t)) <= k)
        if t[k] - t[0] < 30 * R.DAY_NS:
            assert not tp["fresh30"].iat[i]
            continue
        want = (h[w].max() < Li - R.TP_MARGIN * A[k]) if s > 0 else (l[w].min() > Li + R.TP_MARGIN * A[k])
        assert bool(tp["fresh30"].iat[i]) == bool(want)


def test_the_main_trade_was_fixed_before_the_run_and_is_in_the_grid():
    assert R.MAIN == dict(margin=0.15, stop=0.15, target=0.3)
    assert R.MAIN["margin"] in R.MARGINS and R.MAIN["stop"] in R.STOPS
    assert R.MAIN["target"] in R.TARGETS
    assert R.FAKE == (0.375, 0.625) and R.SPACING == 1.0 and R.AWAY == 0.5
