"""experiments/news_effects.py: the rules of the news study, on hand-built candles and calendars."""
import numpy as np
import pandas as pd
import pytest

from experiments import news_effects as N

MIN = N.MIN_NS


def ts(s):
    return pd.Timestamp(s, tz="UTC").value


def frame(start, days, A=10.0, price=100.0):
    """5m candles every day (a 24h market), flat at `price`, daily range A on every candle."""
    t = pd.date_range(start, periods=days * 288, freq="5min", tz="UTC")
    df = pd.DataFrame({"open_time": t, "open": price, "high": price, "low": price,
                       "close": price})
    df["A"] = A
    return df


def put(df, at, close, high=None, low=None):
    """Set the candle OPENING at `at`."""
    at = pd.Timestamp(at)
    at = at.tz_localize("UTC") if at.tzinfo is None else at
    i = int(np.flatnonzero(df["open_time"] == at)[0])
    df.loc[i, "close"] = close
    df.loc[i, "high"] = max(close, df.loc[i, "open"]) if high is None else high
    df.loc[i, "low"] = min(close, df.loc[i, "open"]) if low is None else low
    return i


def events(rows):
    """A calendar: (time, currency, title, level, surprise_z, direction)."""
    return N.calendar(pd.DataFrame(
        [dict(t=pd.Timestamp(t, tz="UTC"), time_q="exact", currency=c, title=ti, level=lv,
              surprise_z=z, direction=d) for t, c, ti, lv, z, d in rows]))


# ── A: the base, the move, the normal ─────────────────────────────────────────────────────────
def test_the_base_is_the_last_close_before_the_release_and_the_move_is_in_daily_ranges():
    df = frame("2024-01-10", 1)
    put(df, "2024-01-10 12:25", 100.0)            # ends 12:30: the last price before 12:30
    put(df, "2024-01-10 12:30", 103.0)            # ends 12:35: five minutes after
    put(df, "2024-01-10 13:25", 95.0)             # ends 13:30: an hour after
    end = N.candle_ends(df)
    for release in ("2024-01-10 12:30", "2024-01-10 12:32"):   # off the grid: rounded down
        b = N.at_end(end, N.floor5([ts(release)]))
        assert df["open_time"].iloc[b[0]] == pd.Timestamp("2024-01-10 12:25", tz="UTC")
        assert N.moves_from(df, b, 5)[0] == pytest.approx(0.3)      # 3 points / A of 10
        assert N.moves_from(df, b, 60)[0] == pytest.approx(-0.5)
    gap = df[df["open_time"] != pd.Timestamp("2024-01-10 12:30", tz="UTC")].reset_index(drop=True)
    b = N.at_end(N.candle_ends(gap), N.floor5([ts("2024-01-10 12:30")]))
    assert np.isnan(N.moves_from(gap, b, 5)[0])            # the candle after is missing


def test_a_release_s_normal_is_the_same_new_york_time_on_quiet_days_before_it():
    # 8:30 New York is 13:30 UTC in winter and 12:30 UTC in summer (from 10 Mar 2024)
    T = np.array([ts("2024-03-15 12:30")])
    c = N.control_times(T, ["America/New_York"], days=12)
    days = pd.to_datetime(c[0], utc=True)
    assert days[0] == pd.Timestamp("2024-03-14 12:30", tz="UTC")       # summer time
    assert days[-1] == pd.Timestamp("2024-03-03 13:30", tz="UTC")      # winter time
    assert (days.tz_convert("America/New_York").strftime("%H:%M") == "08:30").all()
    # quiet = no release for the market's currencies within 2 hours of the window
    rel = np.array([ts("2024-03-14 10:00"), ts("2024-03-14 14:31")])
    t0 = np.array([ts("2024-03-14 12:30")])
    assert not N.quiet(t0, t0 + 5 * MIN, rel)[0]           # 10:00 is 2h30 before: not this one
    assert N.quiet(t0, t0 + 0 * MIN, np.array([ts("2024-03-14 14:31")]))[0]
    assert not N.quiet(t0, t0 + 5 * MIN, np.array([ts("2024-03-14 14:35")]))[0]


def test_the_normal_is_the_median_quiet_move_and_never_uses_a_later_day():
    df = frame("2024-01-01", 40)
    day0 = pd.Timestamp("2024-01-31 13:30", tz="UTC")           # 8:30 New York, winter
    for d in range(1, 31):                                      # each earlier day: +1 point
        put(df, day0 - pd.Timedelta(days=d), 101.0)            # the candle 13:30-13:35
    put(df, day0 - pd.Timedelta(days=3), 109.0)                # one quiet day's big move
    put(df, day0, 104.0)                                       # the release day: +4 points
    rel = np.array([ts("2024-01-29 12:00")])                   # 29 Jan is NOT quiet
    put(df, pd.Timestamp("2024-01-29 13:30", tz="UTC"), 150.0)
    mo = pd.DataFrame({"T": [day0.value], "rank": [4], "cur": ["USD"], "title": ["CPI m/m"],
                       "zone": ["America/New_York"], "z": [1.0], "n": [1]})
    rx = N.reactions(df, mo, rel, hs=(5,))
    assert rx["move"].iloc[0] == pytest.approx(0.4)           # 100 before -> 104 five min after
    assert rx["normal"].iloc[0] == pytest.approx(0.1)         # the median quiet day: 1 point
    assert rx["ratio"].iloc[0] == pytest.approx(4.0)
    assert rx["n_controls"].iloc[0] == 29                     # 30 days, one not quiet
    later = df.copy()                                         # days AFTER the release change
    put(later, day0 + pd.Timedelta(days=2), 190.0)            # nothing
    assert N.reactions(later, mo, rel, hs=(5,))["normal"].iloc[0] == pytest.approx(0.1)
    few = df[df["open_time"] >= day0 - pd.Timedelta(days=10)].reset_index(drop=True)
    assert N.reactions(few, mo, rel, hs=(5,)).empty           # fewer than 15 quiet days


# ── B: the surprise, signed for the market ────────────────────────────────────────────────────
def test_a_surprise_is_signed_for_the_market_by_which_leg_its_currency_is():
    ev = events([("2024-02-01 13:30", "USD", "Non-Farm Employment Change", "critical", 2.0, 1),
                 ("2024-02-01 13:30", "USD", "Unemployment Rate", "critical", 3.0, -1),
                 ("2024-02-01 13:30", "USD", "Average Hourly Earnings m/m", "high", 9.0, 1),
                 ("2024-02-02 10:00", "EUR", "CPI Flash Estimate y/y", "high", 1.5, 1),
                 ("2024-02-05 15:00", "USD", "ISM Services PMI", "high", 1.0, 0)])
    nfp = ts("2024-02-01 13:30")
    for name, want in (("EURUSD", -2.0), ("USDJPY", 2.0), ("Gold", -2.0), ("BTC", -2.0)):
        mo = N.moments(ev, name).set_index("T")
        assert mo.loc[nfp, "title"] == "Non-Farm Employment Change"    # payrolls lead
        assert mo.loc[nfp, "n"] == 3 and mo.loc[nfp, "rank"] == 4
        assert mo.loc[nfp, "z"] == pytest.approx(want)
    eu = N.moments(ev, "EURUSD").set_index("T")
    assert eu.loc[ts("2024-02-02 10:00"), "z"] == pytest.approx(1.5)   # EUR is EURUSD's base
    assert eu.loc[ts("2024-02-02 10:00"), "zone"] == "Europe/Berlin"
    assert ts("2024-02-02 10:00") not in N.moments(ev, "Gold").set_index("T").index
    assert np.isnan(N.moments(ev, "Gold").set_index("T").loc[ts("2024-02-05 15:00"), "z"])
    # a lower-is-better release: a higher jobless rate is BAD for the dollar -> gold up
    ur = events([("2024-03-08 13:30", "USD", "Unemployment Rate", "critical", 3.0, -1)])
    assert N.moments(ur, "Gold")["z"].iloc[0] == pytest.approx(3.0)


def test_the_rank_correlation_and_its_permutation_p():
    rng = np.random.default_rng(1)
    z = rng.normal(size=200)
    assert N.spearman(z, 2 * z + 1) == pytest.approx(1.0)
    assert N.spearman(z, -z ** 3) == pytest.approx(-1.0)
    assert N.perm_p(z, z + rng.normal(size=200) * 0.5, n=500) < 0.01
    assert N.perm_p(z, rng.normal(size=200), n=500) > 0.01


# ── C: the news trades ────────────────────────────────────────────────────────────────────────
def test_the_bracket_takes_the_stop_when_a_candle_reaches_both_and_ends_on_time():
    end = np.arange(1, 9, dtype=np.int64) * N.BAR_NS
    c = np.array([100.0, 100.5, 101.0, 101.0, 101.0, 101.0, 101.0, 101.0])
    h = c.copy()
    l = c.copy()
    e, side, sd, td = (np.array([0]), np.array([1]), np.array([1.5]), np.array([3.0]))
    r, x = N._bracket(h, l, c, end, e, side, sd, td, 100 * N.BAR_NS)
    assert r[0] == pytest.approx(1.0 / 1.5) and x[0] == 7          # no hit: out at the close
    h2, l2 = h.copy(), l.copy()
    h2[2], l2[2] = 103.5, 98.0                                      # both in one candle
    r, x = N._bracket(h2, l2, c, end, e, side, sd, td, 100 * N.BAR_NS)
    assert r[0] == -1.0 and x[0] == 2
    h3 = h.copy()
    h3[3] = 103.2
    r, x = N._bracket(h3, l, c, end, e, side, sd, td, 100 * N.BAR_NS)
    assert r[0] == pytest.approx(2.0) and x[0] == 3
    r, x = N._bracket(h3, l, c, end, e, side, sd, td, 2 * N.BAR_NS)   # out of time first
    assert r[0] == pytest.approx(1.0 / 1.5) and x[0] == 2
    r, _ = N._bracket(h3, l, c, end, e, np.array([-1]), sd, td, 100 * N.BAR_NS)
    assert r[0] == -1.0                                             # a short: the high is its stop


def test_the_news_trades_go_in_five_minutes_after_the_release_and_pay_twice_the_cost():
    df = frame("2024-02-01", 1, A=10.0, price=100.0)
    b = put(df, "2024-02-01 13:25", 100.0)                    # base: ends at 13:30, the release
    e = put(df, "2024-02-01 13:30", 99.0)                     # ends 13:35: the entry, at 99
    for k in range(e + 1, e + 12):                            # a slide: the short's target
        df.loc[k, ["open", "high", "low", "close"]] = 99.0 - 0.3 * (k - e)
    put(df, "2024-02-01 14:30", 96.0)                         # ends 14:35: 60 minutes after it
    pb = put(df, "2024-02-01 03:25", 100.0)                   # a quiet day's base (stand-in)
    T = ts("2024-02-01 13:30")
    rx = pd.DataFrame({"T": [T, T], "h": [5, 240], "rank": [4, 4], "z": [-1.5, -1.5],
                       "base": [b, b], "move": [-0.1, -0.3], "placebo_base": [-1, pb]})
    tr = N.trades_for(df, rx, "Gold", "2030-01-01")
    real = tr[tr["arm"] == "real"].set_index("rule")
    assert (real["side"] == -1).all()                         # z -1.5 / the move down: short
    assert real.loc["surprise", "r_hold"] == pytest.approx(0.3)     # 99 -> 96, A 10
    assert real.loc["surprise", "c_hold"] == pytest.approx(2 * 0.20 / 10)
    assert real.loc["surprise", "r_bracket"] == pytest.approx(2.0)  # 99 - 3.0 = 96 reached
    assert real.loc["surprise", "c_bracket"] == pytest.approx(2 * 0.20 / 1.5)
    assert real.loc["move", "r_hold"] == pytest.approx(0.3)
    pl = tr[tr["arm"] == "placebo"].set_index("rule")
    assert pl.loc["surprise", "side"] == -1                   # the release's own side
    assert "move" not in pl.index or pl.loc["move", "side"] == 0   # nothing moved on the quiet day
    small = rx.assign(move=[-0.04, -0.3], z=[0.9, 0.9])       # under both thresholds: no trade
    assert N.trades_for(df, small, "Gold", "2030-01-01").empty


def test_a_cell_passes_only_positive_in_both_halves_above_its_placebo_and_without_its_best():
    rng = np.random.default_rng(3)

    def cell(mu_tr, mu_fw, n=60, spike=0.0):
        rows = []
        for hf, mu in (("train", mu_tr), ("fwd", mu_fw)):
            v = mu + rng.normal(0, 0.01, n)
            if hf == "fwd" and spike:
                v[:5] += spike
            rows.append(pd.DataFrame({"half": hf, "r_hold": v, "c_hold": 0.01}))
        return pd.concat(rows, ignore_index=True)
    plac = cell(0.0, 0.0)
    assert N.judge_cell(cell(0.1, 0.1), plac, "hold")["passes"]
    assert not N.judge_cell(cell(0.1, -0.05), plac, "hold")["passes"]
    fade = N.judge_cell(cell(-0.1, -0.1), plac, "hold")        # chosen on train: the fade
    assert fade["side"] == "fade" and fade["passes"]
    assert not N.judge_cell(cell(0.1, -0.02, spike=3.0), plac, "hold")["passes"]  # 5 trades' worth
    assert not N.judge_cell(cell(0.1, 0.1, n=20), plac, "hold")["passes"]          # too few
    assert not N.judge_cell(cell(0.1, 0.1), cell(0.2, 0.2), "hold")["passes"]      # placebo better


# ── D: our strategies around news ─────────────────────────────────────────────────────────────
def test_trades_are_tagged_by_the_news_before_and_during_them():
    ev = events([("2024-04-10 12:30", "USD", "CPI m/m", "critical", 1.0, 1),
                 ("2024-04-10 14:00", "USD", "Crude Oil Inventories", "medium", 1.0, -1),
                 ("2024-04-10 12:30", "EUR", "German Prelim CPI m/m", "high", 1.0, 1)])
    tr = pd.DataFrame({"market": ["Gold", "Gold", "Gold", "EURUSD", "Gold", "Gold", "Gold"],
                       "t_in": [ts("2024-04-10 13:00"), ts("2024-04-10 13:31"),
                                ts("2024-04-10 12:30"), ts("2024-04-10 12:59"),
                                ts("2024-04-10 11:00"), ts("2024-04-10 13:15"),
                                ts("2024-04-10 13:30")],
                       "t_out": [ts("2024-04-10 13:30"), ts("2024-04-10 14:00"),
                                 ts("2024-04-10 12:45"), ts("2024-04-10 13:10"),
                                 ts("2024-04-10 12:30"), ts("2024-04-10 13:20"),
                                 ts("2024-04-10 13:40")]})
    tg = N.tag(tr, ev)
    assert tg["before_rank"].tolist() == [4, 0, 4, 4, 0, 4, 4]  # [t_in - 60 min, t_in]: an
    assert tg["near30_rank"].tolist() == [4, 0, 4, 4, 0, 0, 0]  # hour before EXACTLY counts
    assert tg["during_rank"].tolist() == [0, 2, 0, 0, 4, 0, 0]  # (t_in, t_out]
    keep = {f: fn(tg).tolist() for f, fn in N.FILTERS.items()}
    assert keep["F1 skip news"] == [False, True, False, False, False, True, True]
    assert keep["F2 quiet only"] == [False, False, False, False, False, False, False]
    assert keep["F3 news only"] == [True, False, True, True, False, True, True]


def test_a_filter_helps_only_beyond_what_it_does_to_the_placebo_in_both_halves():
    rng = np.random.default_rng(5)
    rows = []
    for placebo in (False, True):
        for hf in ("train", "fwd"):
            n = 200
            news = rng.random(n) < 0.3
            r = np.where(news, -0.3 if not placebo else 0.0, 0.1) + rng.normal(0, 0.01, n)
            rows.append(pd.DataFrame({"set": "s", "placebo": placebo, "half": hf, "r": r,
                                      "near30_rank": np.where(news, 4, 0), "before_rank": 0,
                                      "during_rank": 0}))
    ft = N.filter_table(pd.concat(rows, ignore_index=True)).set_index("filter")
    assert ft.loc["F1 skip news", "helps"]                    # news trades lose, placebo's not
    assert not ft.loc["F3 news only", "helps"]
    flat = pd.concat(rows, ignore_index=True)
    flat.loc[flat["placebo"], "r"] = np.where(flat.loc[flat["placebo"], "near30_rank"] > 0,
                                              -0.6, 0.1)       # the placebo gains MORE
    assert not N.filter_table(flat).set_index("filter").loc["F1 skip news", "helps"]


def test_each_set_is_split_at_its_own_median_entry():
    tr = pd.DataFrame({"set": ["a"] * 8 + ["b"] * 2,
                       "placebo": [False] * 4 + [True] * 4 + [False, True],
                       "t_in": [1, 2, 3, 4, 100, 100, 100, 100, 10, 1]})
    h = N.with_halves(tr)                       # a's split is 2.5 (its real trades), not 52
    assert h["half"].tolist() == ["train", "train", "fwd", "fwd"] + ["fwd"] * 4 + ["fwd", "train"]

def test_a_day_is_quiet_unless_a_medium_or_higher_release_is_near():
    # the first committed rule counted LOW releases too, and at 8:30 New York no day was quiet
    ev = events([("2024-03-14 12:00", "USD", "Mortgage Delinquencies", "low", np.nan, 0),
                 ("2024-03-15 12:00", "USD", "Empire State Manufacturing Index", "medium",
                  np.nan, 1)])
    rel, rk = N.release_times(ev, ("USD",), N.QUIET_FROM)
    assert rk.tolist() == [2]                                  # the low one is not news
    t14, t15 = ts("2024-03-14 12:30"), ts("2024-03-15 12:30")
    assert N.quiet(np.array([t14]), np.array([t14 + 5 * MIN]), rel)[0]
    assert not N.quiet(np.array([t15]), np.array([t15 + 5 * MIN]), rel)[0]
    allrel, _ = N.release_times(ev, ("USD",))                  # tagging still sees every level
    assert len(allrel) == 2


def test_the_speed_rows_measure_distance_and_what_follows_the_first_minute():
    # two releases: one runs on after its first minute, one gives half of it back
    P0 = np.array([100.0, 100.0])
    path = {1: [102.0, 98.0], 2: [102.5, 98.5], 3: [103.0, 99.0], 5: [104.0, 99.0],
            10: [104.0, 99.0], 15: [105.0, 99.0], 30: [105.0, 99.0], 60: [106.0, 99.0]}
    P = {k: np.array(v) for k, v in path.items()}
    A = np.array([10.0, 10.0])
    z = np.array([2.0, np.nan])                       # only the first has a (big) surprise
    r = N.speed_rows(P0, P, A, z)
    assert r["away after 1 min"] == pytest.approx(0.2)            # (2 + 2) / 10 / 2
    assert r["away after 60 min"] == pytest.approx((0.6 + 0.1) / 2)
    # minute 1 -> 5 with the first minute's way: +2 for the first, -1 (back up) for the second
    assert r["1st minute's way, min 1-5"] == pytest.approx((0.2 - 0.1) / 2)
    assert r["surprise's way (|z|>=1), min 1-15"] == pytest.approx(0.3)
    assert r["big surprises"] == 1

