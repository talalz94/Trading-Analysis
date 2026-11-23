"""experiments/round_numbers_ticks.py: what a stop order at a round number really fills at, on
hand-built ticks -- the trigger as MT5 makes it (a sell on the bid, a buy on the ask), the jump past
the level and the slip beyond what the 1m study already assumed (a gap is not charged twice), the
spread, the 1-second slip, the touches left out and why, the costs in R, the pre-registered
verdict, the check that an hour's ticks are whole, and the resumable download."""
import numpy as np
import pandas as pd
import pytest

from experiments import round_numbers_ticks as T

T0 = pd.Timestamp("2025-03-03 10:00", tz="UTC")


def ticks(rows):
    """(seconds after T0, bid, ask) rows -> a tick table."""
    s, b, a = zip(*rows)
    return pd.DataFrame({"t": T0 + pd.to_timedelta(s, unit="s"), "bid": b, "ask": a,
                         "bid_vol": 1.0, "ask_vol": 1.0})


def touch(level=100.0, side=1, entry=None, minute=0, grid=0, r=0.5, risk=3.0, step=50.0):
    """One touch: its 1m candle opens `minute` minutes after T0."""
    return pd.DataFrame({"t_ns": [(T0 + pd.Timedelta(minutes=minute)).value], "level": [level],
                         "side": [side], "entry": [level if entry is None else entry],
                         "grid": [grid], "r": [r], "risk": [risk], "step": [step],
                         "own": [True], "market": ["Gold"], "A": [10.0]})


def test_a_sell_stop_triggers_on_the_first_bid_at_or_below_the_level():
    # falling into 100 from above: the 10:01 candle is the touch; the bid reaches 99.93. The
    # spread is 0.20 before the candle and wider inside it
    tk = ticks([(0, 100.6, 100.8), (30, 100.4, 100.6), (60, 100.2, 100.7), (61, 99.93, 100.25),
                (62, 99.9, 100.4), (63, 99.5, 100.0)])
    m = T.measure(touch(minute=1), tk).iloc[0]
    assert m["status"] == "ok" and m["lead_s"] == 0
    assert m["jump"] == pytest.approx(0.07) and m["slip"] == pytest.approx(0.07)
    assert m["spread"] == pytest.approx(0.32)
    assert m["spread_before"] == pytest.approx(0.2)             # the ticks before the candle
    assert m["slip_1s"] == pytest.approx(100 - 99.9)            # the first tick 1 s later


def test_a_buy_stop_triggers_on_the_ask_and_can_get_there_before_the_bid():
    # rising into 100: the ask reaches 100.05 at 10:00:50, the bid only in the 10:01 candle
    tk = ticks([(0, 99.5, 99.8), (50, 99.75, 100.05), (65, 100.01, 100.3), (70, 100.2, 100.5)])
    m = T.measure(touch(side=-1, minute=1), tk).iloc[0]
    assert m["status"] == "ok" and m["lead_s"] == pytest.approx(10.0)
    assert m["jump"] == pytest.approx(0.05) and m["slip"] == pytest.approx(0.05)
    assert m["spread"] == pytest.approx(0.30)


def test_a_gap_the_1m_study_already_filled_at_its_open_is_not_charged_twice():
    # the candle opened at 99.6, already 0.4 below the level: the study entered there
    tk = ticks([(0, 100.6, 100.9), (60, 99.6, 99.9), (61, 99.5, 99.8)])
    m = T.measure(touch(minute=1, entry=99.6), tk).iloc[0]
    assert m["jump"] == pytest.approx(0.4) and m["slip"] == pytest.approx(0.0)


def test_touches_without_a_measurable_trigger_are_left_out_and_counted():
    # the ask already at the level 2 minutes before the candle: the buy stop went off earlier
    tk = ticks([(0, 99.95, 100.25), (90, 100.1, 100.4)])
    assert T.measure(touch(side=-1, minute=2), tk)["status"].iat[0] == "before window"
    # no tick in the window at all, and ticks that never reach the level
    assert T.measure(touch(minute=30), ticks([(0, 100.6, 100.9)]))["status"].iat[0] == "no ticks"
    tk = ticks([(0, 100.6, 100.9), (60, 100.3, 100.6), (90, 100.2, 100.5)])
    assert T.measure(touch(minute=1), tk)["status"].iat[0] == "no trigger"
    # a gap at the candle's open with no tick before it in the window is a trigger, not "before"
    tk = ticks([(120, 99.8, 100.1)])
    assert T.measure(touch(minute=2, entry=99.8), tk)["status"].iat[0] == "ok"


def _measured(round_r, made_r, slip=0.1, spread=0.4, risk=3.0, n=40):
    """A hand-made measured table: n round and 3n made-up touches over n weeks."""
    rows = []
    for w in range(n):
        t = (T0 + pd.Timedelta(weeks=w)).value
        for grid, r in ((0, round_r[w % len(round_r)]),) + tuple((g, made_r[(w + g) % len(made_r)])
                                                               for g in (1, 2, 1)):
            rows.append({"t_ns": t, "grid": grid, "r": r, "risk": risk, "status": "ok",
                         "slip": slip, "slip_1s": slip + 0.1, "spread": spread, "jump": slip,
                         "spread_before": spread, "lead_s": 0.0, "side": 1, "step": 50.0,
                         "own": True, "market": "Gold"})
    return pd.DataFrame(rows)


def test_costs_are_charged_in_r_of_each_trades_own_risk():
    m = T.with_costs(_measured([0.5], [0.5], slip=0.1, spread=0.4, risk=2.0))
    row = m.iloc[0]
    assert row["R flat 0.20"] == pytest.approx(0.5 - 0.20 / 2)
    assert row["R 0.20 + slip"] == pytest.approx(0.5 - 0.30 / 2)
    assert row["R dukascopy"] == pytest.approx(0.5 - 0.50 / 2)
    assert row["R 0.20 + slip 1s"] == pytest.approx(0.5 - 0.40 / 2)


def test_the_verdict_is_the_pre_registered_decision():
    # round wins 0.5R four times in five, made-up three in five: both survive a $0.30 cost
    good = _measured([0.5, 0.5, 0.5, 0.5, -1.0], [0.5, 0.5, 0.5, -1.0, -1.0], slip=0.1,
                     spread=0.25, risk=3.0)
    v = T.verdict(good)
    assert v.loc["VERDICT: survives the fills", "passes"]
    assert v.loc["VERDICT: survives on Dukascopy's own prices", "passes"]
    # a wide spread sinks it on Dukascopy's prices but not with the $0.20 one
    v = T.verdict(good.assign(spread=1.5))
    assert v.loc["VERDICT: survives the fills", "passes"]
    assert not v.loc["VERDICT: survives on Dukascopy's own prices", "passes"]
    # a big slip sinks both
    v = T.verdict(good.assign(slip=0.6))
    assert not v.loc["VERDICT: survives the fills", "passes"]
    # round no better than made-up: not survived, whatever the costs
    v = T.verdict(_measured([0.5, -1.0], [0.5, -1.0], slip=0.0, spread=0.0))
    assert not v.loc["VERDICT: survives the fills", "passes"]
    # in profit but no better than made-up: not survived
    v = T.verdict(_measured([0.5, 0.5, 0.5, -1.0], [0.5], slip=0.0, spread=0.0))
    assert v.iloc[0]["passes"] and not v.loc["VERDICT: survives the fills", "passes"]
    # only measured touches count
    bad = good.copy()
    bad.loc[bad["grid"] == 0, "status"] = "no ticks"
    assert T.cost_table(bad).loc["R flat 0.20", "round trades"] == 0


def test_an_hour_is_whole_only_if_its_ticks_give_every_minutes_high_and_low(tmp_path,
                                                                             monkeypatch):
    monkeypatch.setattr(T, "TICKS", tmp_path)
    h = T0.value // T.H_NS
    t = pd.date_range(T0, periods=3, freq="min", tz="UTC")
    candles = pd.DataFrame({"open_time": t, "high": [100.5, 100.7, 100.9],
                            "low": [100.1, 100.3, 100.4]})
    monkeypatch.setattr(T.G, "load", lambda name, base: candles)
    whole = ticks([(0, 100.1, 100.4), (30, 100.5, 100.8), (60, 100.3, 100.6), (90, 100.7, 101.0),
                   (120, 100.4, 100.7), (150, 100.9, 101.2)])
    whole.to_parquet(T.hour_path(h), index=False)
    assert T.check_hours([h])["whole"].iat[0]
    whole[whole["t"] < T0 + pd.Timedelta(minutes=2)].to_parquet(T.hour_path(h), index=False)
    c = T.check_hours([h]).iloc[0]
    assert not c["whole"] and c["matched"] == 2 and c["candles"] == 3   # the last minute missing
    # a touch whose window reaches that hour is left out -- from its start or its end -- and
    # one an hour later is not
    tc = pd.concat([touch(minute=5), touch(minute=-5), touch(minute=65)], ignore_index=True)
    assert list(T.not_whole(tc, T.check_hours([h]))) == [True, True, False]
    # every minute there, but one minute's low $0.20 short: not whole either
    low = whole.copy()
    low.loc[4, "bid"] = 100.6
    low.to_parquet(T.hour_path(h), index=False)
    assert not T.check_hours([h])["whole"].iat[0]


def test_the_download_writes_only_whole_fetches_and_resumes(tmp_path, monkeypatch):
    monkeypatch.setattr(T, "TICKS", tmp_path)
    hours = [T0.value // T.H_NS + i for i in range(4)]
    calls = []

    def fake(h):
        calls.append(h)
        if h == hours[2] and calls.count(h) == 1:
            raise TypeError("the server sent no data")
        return ticks([(0, 100.0, 100.3)])

    monkeypatch.setattr(T, "fetch_hour", fake)
    assert T.download(hours, workers=2, verbose=False) == 1         # one hour failed
    assert [T.hour_path(h).exists() for h in hours] == [True, True, False, True]
    assert T.download(hours, workers=1, verbose=False) == 0         # a second run fetches it
    assert sorted(calls) == sorted(hours + [hours[2]])              # and nothing else again
