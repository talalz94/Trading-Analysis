"""experiments/money_flow_test.py: the Money Flow Map's sigma, z and risk score rebuilt for history,
checked on hand-built candles and, where the app is on this PC, against the app's own functions."""
import sys

import numpy as np
import pandas as pd
import pytest

from experiments import money_flow_test as M

H = M.H_NS
MIN = M.MIN_NS


def ts(s, tz="UTC"):
    t = pd.Timestamp(s)
    t = t.tz_localize(tz) if t.tzinfo is None else t
    return t.tz_convert("UTC").value


def app():
    """The app's own stats / flow modules, or skip."""
    if not (M.APP / "moneyflow" / "stats.py").exists():
        pytest.skip("the Money Flow Map app is not on this PC")
    if str(M.APP) not in sys.path:
        sys.path.insert(0, str(M.APP))
    import moneyflow.flow as F
    import moneyflow.stats as S
    return S, F


def geometric(start, days, mu=1e-4, step_min=5):
    """A 24/7 5m series rising by `mu` (log) every candle."""
    t = pd.date_range(start, periods=days * 288, freq="5min", tz="UTC")
    return pd.DataFrame({"open_time": t, "close": 100.0 * np.exp(mu * np.arange(1, len(t) + 1))})


# ── the clock ─────────────────────────────────────────────────────────────────────────────────
def test_the_same_new_york_clock_time_before_and_the_day_a_session_belongs_to():
    T = np.array([ts("2024-03-12 09:30", "America/New_York")])     # summer time
    back = pd.to_datetime(M.same_clock_before(T, 3), utc=True)[0]
    assert back == pd.Timestamp("2024-03-09 09:30", tz="America/New_York")   # winter time
    # a session is the day its 17:00 New York close ends: Sunday evening is Monday's
    for when, weekday in (("2024-03-10 18:00", True), ("2024-03-08 17:30", False),
                          ("2024-03-08 16:00", True), ("2024-03-09 12:00", False)):
        assert M.trading_day_ok("weekdays", [ts(when, "America/New_York")])[0] == weekday
        assert M.trading_day_ok("all", [ts(when, "America/New_York")])[0]
    # the last 17:00 New York roll at or before a time
    for when, roll in (("2024-03-12 11:00", "2024-03-11 17:00"),
                       ("2024-03-12 17:00", "2024-03-12 17:00"),
                       ("2024-03-12 16:59", "2024-03-11 17:00")):
        got = pd.to_datetime(M.last_roll([ts(when, "America/New_York")]), utc=True)[0]
        assert got == pd.Timestamp(roll, tz="America/New_York")


# ── sigma and z ───────────────────────────────────────────────────────────────────────────────
def test_the_robust_rms_is_the_app_s_own():
    S, _ = app()
    rng = np.random.default_rng(2)
    for case in range(40):
        n_days = int(rng.integers(1, 12))
        days = [list(rng.normal(0, 0.01, int(rng.integers(1, 6)))) for _ in range(n_days)]
        if case % 3 == 0 and n_days >= 5:
            days[int(rng.integers(n_days))] = [0.2, -0.3]                # a one-off day
        width = max(len(d) for d in days)
        ms = np.full((1, n_days), np.nan)
        cnt = np.zeros((1, n_days))
        for i, d in enumerate(days):
            ms[0, i] = np.mean(np.square(d))
            cnt[0, i] = len(d)
        assert M.robust_rms_rows(ms, cnt)[0] == pytest.approx(S.robust_rms(days), rel=1e-12)
        flat = [x for d in days for x in d]                              # one value per day
        assert M.robust_rms_rows(np.square(np.array([flat])), np.ones((1, len(flat))))[0] == \
            pytest.approx(S.robust_rms(flat), rel=1e-12)


def test_a_steady_market_reads_one_sigma_and_a_faster_hour_more():
    df = geometric("2024-01-01", 40)                  # 5m candles every day, steady rise
    s = M.Series(df)
    T = np.array([ts("2024-02-07 10:00", "America/New_York")])
    z1, sig = M.z_1h(s, T, "weekdays")
    assert sig[0] == pytest.approx(12e-4)            # every hour rose 12 candles x 1e-4
    assert z1[0] == pytest.approx(1.0)
    zt = M.z_today(s, T, "weekdays")
    assert zt[0] == pytest.approx(1.0)               # since 17:00: as on every day before
    fast = df.copy()                                  # the last hour runs three times as fast
    k = int(np.flatnonzero(fast["open_time"] == pd.Timestamp(T[0], tz="UTC") - pd.Timedelta(minutes=5))[0])
    lr = np.log(fast["close"].to_numpy())
    lr[k - 11:] = lr[k - 12] + np.cumsum(np.r_[np.full(12, 3e-4), np.full(len(lr) - k - 1, 1e-4)])
    fast["close"] = np.exp(lr)
    assert M.z_1h(M.Series(fast), T, "weekdays")[0][0] == pytest.approx(3.0)
    # nothing after T is read: the same z with the candles after T cut off
    cut = fast[fast["open_time"] + pd.Timedelta(minutes=5) <= pd.Timestamp(T[0], tz="UTC")]
    assert M.z_1h(M.Series(cut), T, "weekdays")[0][0] == pytest.approx(3.0)
    assert M.z_today(M.Series(cut), T, "weekdays")[0] == \
        pytest.approx(M.z_today(M.Series(fast), T, "weekdays")[0])


def test_today_is_floored_at_an_hour_and_needs_enough_days():
    df = geometric("2024-01-01", 40)
    s = M.Series(df)
    T = np.array([ts("2024-02-07 17:10", "America/New_York")])   # 10 minutes after the roll
    assert M.z_today(s, T, "weekdays")[0] == pytest.approx(2 / 12)   # 10 min vs an hour's move
    young = M.Series(df[df["open_time"] >= pd.Timestamp("2024-02-02", tz="UTC")])
    assert np.isnan(M.z_today(young, np.array([ts("2024-02-07 10:00", "America/New_York")]),
                              "weekdays")[0])                       # under 8 earlier days
    assert np.isnan(M.z_1h(young, np.array([ts("2024-02-07 10:00", "America/New_York")]),
                           "weekdays")[0][0])                       # under 30 earlier hours


# ── the risk score ────────────────────────────────────────────────────────────────────────────
def test_the_risk_score_is_the_app_s_own_composite():
    _, F = app()
    comps = [F.RiskComponent(cid, kind, list(inp), w) for cid, kind, inp, w in M.RISK]
    rng = np.random.default_rng(4)
    n = 300
    z = {k: rng.normal(0, 2, n) for k in M.NODES}
    for k in z:                                      # some inputs missing, as when shut
        z[k][rng.random(n) < 0.15] = np.nan
    z["spx"][:5] = 9.0                               # beyond the clip
    ours = M.risk_score(z)
    for i in range(n):
        zi = {k: float(v[i]) for k, v in z.items() if np.isfinite(v[i])}
        theirs = F.risk_composite(zi, components=comps, scale=M.RISK_SCALE, clip=M.RISK_CLIP)
        if theirs["score"] is None:
            assert np.isnan(ours[i])
        else:
            assert ours[i] == theirs["score"]


# ── tests 1-3 ─────────────────────────────────────────────────────────────────────────────────
def test_a_flow_continues_only_beyond_the_within_day_null_in_both_halves():
    rng = np.random.default_rng(7)
    n = 2000
    day = np.repeat(np.arange(n // 20), 20)
    half = np.where(np.arange(n) < n // 2, "train", "fwd")
    x = rng.normal(size=n)
    assert M.judge(x, 0.3 * x + rng.normal(size=n), day, half)["verdict"] == "continues"
    assert M.judge(x, -0.3 * x + rng.normal(size=n), day, half)["verdict"] == "reverses"
    assert M.judge(x, rng.normal(size=n), day, half)["verdict"] == "nothing"
    y = np.where(np.arange(n) < n // 2, 0.3 * x, -0.3 * x) + rng.normal(size=n)
    assert M.judge(x, y, day, half)["verdict"] == "nothing"           # flips between halves
    # a day-level drift alone is not a flow: z and the move share each day's level only
    lvl = rng.normal(size=n // 20).repeat(20)
    assert M.judge(lvl + 0.1 * rng.normal(size=n), lvl + rng.normal(size=n), day,
                   half)["verdict"] == "nothing"


def test_the_filters_keep_what_they_say():
    d = pd.DataFrame({"market": ["Gold", "Gold", "Gold", "BTC", "BTC", "EURUSD", "Gold"],
                      "side": [1, 1, -1, 1, -1, 1, 1],
                      "z_today": [0.6, -0.6, 0.7, 0.4, -0.5, 2.0, 0.0],
                      "risk": [-30, 30, 30, 25, 25, -90, -19]})
    keep = {k: f(d).tolist() for k, f in M.FILTERS.items()}
    assert keep["M1 with the flow"] == [True, False, False, False, True, True, False]
    assert keep["M2 against the flow"] == [False, True, True, False, False, False, False]
    # gold long in risk-off yes, in risk-on no; gold short in risk-on yes; BTC long in risk-on
    # yes, BTC short in risk-on no; EURUSD not judged; -19 is not yet leaning risk-off
    assert keep["M3 the risk agrees"] == [True, False, True, True, False, False, False]


def test_the_other_day_null_cannot_pair_a_move_with_a_later_score_that_contains_it():
    # a "TODAY" score is the day's sum so far; the next hour's move is part of every later score
    # that day. The within-day shuffle pairs moves with those later scores and reads a correlation
    # the real (aligned) pairing does not have; shuffling across days at the same hour cannot
    rng = np.random.default_rng(11)
    days, hours = 400, 24
    step = rng.normal(size=(days, hours))
    today = np.cumsum(step, axis=1)                         # the score at each hour's close
    fwd = np.roll(step, -1, axis=1)                         # the next hour's move
    x, y = today[:, :-1].ravel(), fwd[:, :-1].ravel()
    day = np.repeat(np.arange(days), hours - 1)
    T = (day * 24 + np.tile(np.arange(hours - 1), days)) * M.H_NS
    half = np.where(day < days // 2, "train", "fwd")
    assert M.judge(x, y, day, half)["verdict"] == "reverses"           # the biased null
    assert M.judge_clean(x, y, T, half)["verdict"] == "nothing"        # independent steps
    lo, hi = np.percentile(M.other_day_null(x, y, T, n=100), [2.5, 97.5])
    assert -0.03 < lo < hi < 0.03
