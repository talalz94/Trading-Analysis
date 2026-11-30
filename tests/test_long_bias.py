"""experiments/long_bias.py: weekly signals known at the week's start -- the trend and the risk use
only weeks before it; the news score counts only releases before the week's start and halves every
half-life; a pair's score is its base currency's minus its quote's, a dollar-priced market's minus
the dollar's; the trade is sign x return over risk minus half a round trip on each change; the three
tests (a lookahead signal passes them, noise does not); the filter on the gold trade."""
import numpy as np
import pandas as pd
import pytest

from experiments import long_bias as LB

W0 = pd.Timestamp("2010-01-03 22:00", tz="UTC")          # a Sunday 22:00: a week's start
WEEK = pd.Timedelta(days=7)


def hourly_from_weekly(closes):
    """Hourly candles whose weeks close at `closes` (one candle a week, 1 hour after the start)."""
    t = [W0 + i * WEEK + pd.Timedelta(hours=1) for i in range(len(closes))]
    c = np.asarray(closes, float)
    return pd.DataFrame({"open_time": pd.DatetimeIndex(t), "open": c, "high": c, "low": c,
                         "close": c})


def test_the_trend_and_the_risk_use_only_the_weeks_before():
    closes = np.r_[np.full(30, 100.0) * np.exp(0.01 * np.sin(np.arange(30))), [150.0]]
    w = LB.week_frame(hourly_from_weekly(closes))
    last = w.iloc[-1]
    # the jump to 150 is the last week's own return: not in its trend or its risk
    assert last["ret"] == pytest.approx(np.log(150.0 / closes[-2]))
    assert last["trend4"] == pytest.approx(np.log(closes[-2] / closes[-6]))
    assert last["vol"] == pytest.approx(np.std(np.diff(np.log(closes[-28:-1])), ddof=1))


def test_the_news_score_counts_releases_before_the_week_and_halves_each_half_life():
    weeks = pd.DatetimeIndex([W0 + i * WEEK for i in range(4)])
    T = (W0 + pd.Timedelta(days=3)).value                  # inside week 0
    ev = pd.DataFrame({"currency": ["USD", "USD", "EUR"], "rank": [3, 1, 2],
                       "T": [T, T, (W0 + WEEK).value], "zc": [2.0, 5.0, 1.0]})
    s = LB.currency_scores(ev, weeks, half_life=1)
    # week 0's start: nothing yet; week 1: the high release, 4 days old; the low one never counts
    assert s.loc[weeks[0], "USD"] == 0.0
    assert s.loc[weeks[1], "USD"] == pytest.approx(2.0 * 0.5 ** (4 / 7))
    assert s.loc[weeks[2], "USD"] == pytest.approx(2.0 * 0.5 ** (11 / 7))
    # a release AT a week's start belongs to the next week
    assert s.loc[weeks[1], "EUR"] == 0.0 and s.loc[weeks[2], "EUR"] == pytest.approx(0.5)
    assert LB.market_score("EURUSD", s).loc[weeks[2]] == pytest.approx(0.5 - 2.0 * 0.5 ** (11 / 7))
    assert LB.market_score("Gold", s).loc[weeks[2]] == pytest.approx(-2.0 * 0.5 ** (11 / 7))


def test_the_trade_is_sign_times_return_over_risk_less_half_a_round_trip_per_change():
    idx = pd.DatetimeIndex([W0 + i * WEEK for i in range(4)])
    w = pd.DataFrame({"close": [100.0, 101.0, 99.0, 100.0], "ret": [0.0, 0.01, -0.02, 0.01],
                      "vol": [np.nan, 0.02, 0.02, 0.02]}, index=idx)
    sig = pd.Series([1.0, 1.0, -1.0, -1.0], index=idx)
    p = LB.market_pnl(w, sig, "Gold")["pnl"]
    c = 2e-4 / 2                                           # gold: 2 bp a round trip, half a side
    assert np.isnan(p.iloc[0])                             # no risk known yet: no trade
    assert p.iloc[1] == pytest.approx(0.5 - (1 / 0.02) * c)           # opened
    assert p.iloc[2] == pytest.approx(1.0 - (2 / 0.02) * c)           # flipped: twice the size
    assert p.iloc[3] == pytest.approx(-0.5)                           # held: no cost


def _weeks(n=600, markets=("Gold", "EURUSD", "USDJPY"), seed=3):
    rng = np.random.default_rng(seed)
    idx = pd.DatetimeIndex([W0 + i * WEEK for i in range(n)])
    out = {}
    for m in markets:
        r = rng.normal(0, 0.02, n)
        out[m] = pd.DataFrame({"close": 100 * np.exp(np.cumsum(r)), "ret": r,
                               "vol": np.full(n, 0.02)}, index=idx)
    return out


def test_a_lookahead_signal_passes_and_noise_does_not():
    wk = _weeks()
    peek = {m: np.sign(w["ret"]) for m, w in wk.items()}             # the week's own return
    r = LB.judge(wk, peek, placebos=40)
    assert r["PASS"] and r["1. t >= 2"] and r["3. beats 95% of placebos"]
    rng = np.random.default_rng(9)
    noise = {m: pd.Series(rng.choice([-1.0, 1.0], len(w)), index=w.index) for m, w in wk.items()}
    assert not LB.judge(wk, noise, placebos=40)["PASS"]
    # right from 2016, wrong on the few weeks it traded before: strong overall, not both halves
    split = pd.Timestamp(LB.SPLIT, tz="UTC")
    half = {}
    for m, w in wk.items():
        x = np.sign(w["ret"]).astype(float)
        before = w.index < split
        x[before] = np.where(np.arange(before.sum()) % 10 == 0, -x[before], np.nan)
        half[m] = x
    r = LB.judge(wk, half, placebos=40)
    assert r["1. t >= 2"] and r["before 2016"] < 0 and not r["PASS"]


def test_newey_west_t():
    rng = np.random.default_rng(0)
    assert abs(LB.nw_t(rng.normal(0, 1, 2000))) < 3
    assert LB.nw_t(rng.normal(0.2, 1, 2000)) > 5


def test_the_filter_keeps_trades_that_agree_and_adopts_only_when_faster_everywhere():
    idx = pd.DatetimeIndex([W0 + i * WEEK for i in range(30)])
    sig = pd.Series(np.where(np.arange(30) % 2 == 0, 1.0, -1.0), index=idx)

    def trades(agree_r, disagree_r):
        rows = []
        for per in ("old, first half", "old, second half", "2024-26"):
            for i in range(30):
                for j in range(3):
                    d = 1 if i % 2 == 0 else -1
                    agree = j < 2
                    rows.append({"period": per, "t_ns": (idx[i] + pd.Timedelta(hours=5 + j)).value,
                                 "d": d if agree else -d,
                                 "net": agree_r[j] if agree else disagree_r})
        return pd.DataFrame(rows)

    good = LB.filter_test(trades((0.3, -0.1), -0.5), sig)
    assert good["ADOPT"] and good["2024-26: trades kept"] == "60 of 90"
    bad = LB.filter_test(trades((0.1, -0.1), 0.6), sig)
    assert not bad["ADOPT"]
