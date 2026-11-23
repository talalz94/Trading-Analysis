"""experiments/round_numbers_more.py: round steps per market, gold in another currency, the
close THROUGH a level and the trade from it, what lies ahead of a breakout and the two rules,
all on hand-built candles."""
import numpy as np
import pandas as pd
import pytest

from experiments import round_numbers_more as M
from experiments import round_numbers_study as R

H = 3600 * 10**9


def frame(rows, A=10.0, start="2024-01-01"):
    """Hourly candles from (open, high, low, close) rows, with a fixed day's range A."""
    o, h, l, c = (np.array(v, float) for v in zip(*rows))
    t = pd.date_range(start, periods=len(rows), freq="h", tz="UTC")
    return pd.DataFrame({"open_time": t, "open": o, "high": h, "low": l, "close": c, "A": A})


def flat(n, p):
    return [(p, p, p, p)] * n


def test_round_steps_are_half_one_five_and_ten_of_each_power_of_ten_the_prices_span():
    assert M.round_steps(np.linspace(400, 4400, 1000)) == (5, 10, 50, 100, 500, 1000)
    assert M.round_steps(np.linspace(12, 50, 1000)) == (0.5, 1, 5, 10)          # silver
    assert M.round_steps(np.linspace(2, 5, 1000)) == (0.05, 0.1, 0.5, 1)        # copper
    # a stray print far outside (WTI's -37 in April 2020, a bad tick) adds no power of ten
    p = np.r_[np.linspace(20, 110, 1000), [-37.0, 0.01]]
    assert M.round_steps(p) == (0.5, 1, 5, 10, 50, 100)


def test_the_first_studys_events_take_another_markets_steps_and_split():
    rows = flat(30, 105) + [(105, 105, 100.5, 101)] + flat(30, 101) + \
        [(101, 104.5, 101, 104)] + flat(30, 104) + [(104, 104, 100.2, 100.5)] + flat(5, 100.5)
    df = frame(rows, A=4.0)
    ev = R.events_for("Test", df, 0.15, "1h", steps=(4.0,), split="2024-01-03 12:00")
    real = ev[ev["grid"] == 0].sort_values("k")
    assert set(ev["step"]) == {4.0} and set(real["level"]) == {100.0, 104.0}   # the 4-grid only
    assert (real["cls"] == 4.0).all()
    assert list(real["k"]) == [30, 61, 92]
    assert list(real["half"]) == ["train", "fwd", "fwd"]     # split at 2024-01-03 12:00


def test_gold_in_another_currency_is_converted_candle_by_candle():
    t = pd.date_range("2024-01-01", periods=3, freq="h", tz="UTC")
    x = pd.DataFrame({"open_time": t, "open": [2000.0, 2010, 2020], "high": [2015.0, 2025, 2030],
                      "low": [1995.0, 2005, 2010], "close": [2010.0, 2020, 2015]})
    y = pd.DataFrame({"open_time": t[1:], "open": [1.10, 1.12], "high": [1.13, 1.13],
                      "low": [1.09, 1.09], "close": [1.10, 1.10]})
    e = M.convert(x, y, -1)                                  # gold in euros: divided
    assert list(e["open_time"]) == list(t[1:])               # only the hours both have
    assert e["open"].iat[0] == pytest.approx(2010 / 1.10)
    assert e["close"].iat[0] == pytest.approx(2020 / 1.10)
    assert e["high"].iat[0] == pytest.approx(2025 / 1.10)   # at the pair's mid-candle price
    assert e["low"].iat[0] == pytest.approx(2005 / 1.10)
    # the pair fell 2% in the hour: the mid-price high (2030 / 1.11) is below the close
    # (2015 / 1.10), so the high is the close -- never inside the open-close body
    assert e["high"].iat[1] == pytest.approx(2015 / 1.10)
    assert (e["high"] >= e[["open", "close"]].max(axis=1)).all()
    assert (e["low"] <= e[["open", "close"]].min(axis=1)).all()
    j = M.convert(x, y.assign(open=[150.0, 151], close=[150.0, 150]), 1)   # in yen: multiplied
    assert j["open"].iat[1] == pytest.approx(2020 * 151)
    assert j["close"].iat[1] == pytest.approx(2015 * 150)
    assert j["high"].iat[1] == pytest.approx(2030 * 150.5)


def test_the_close_through_is_the_first_close_far_enough_beyond_within_the_wait():
    c = np.array([101.0, 99.0, 98.6, 98.4, 97.0, 96.0])
    k, L, A, s = (np.array([0], np.int64), np.array([100.0]), np.array([10.0]),
                  np.array([1], np.int64))
    assert M._close_through(c, k, L, s, A, 0.15, 24)[0] == 3       # first close <= 98.5
    assert M._close_through(c, k, L, s, A, 0.15, 3)[0] == -1       # not within 3 candles
    up = np.array([99.0, 101.0, 101.5, 103.0])                      # from below: >= 101.5
    assert M._close_through(up, k, L, -s, A, 0.15, 24)[0] == 2
    # a close through on the last candle is never one: nothing after it to trade
    assert M._close_through(np.array([101.0, 99.0, 98.0]), k, L, s, A, 0.15, 24)[0] == -1


def _ev(k, level, side, A=10.0):
    return pd.DataFrame({"k": [k], "level": [level], "side": [side], "A": [A]})


def test_the_through_trade_goes_the_way_of_the_break_with_its_stop_back_over_the_level():
    # from above to 100 (DATR 10): the third candle closes at 98.0, 0.2 DATR through. Short at
    # 98.0, stop 101.5 (0.15 DATR back above the level), risk 3.5, target 94.5: reached next
    rows = [(103, 103.5, 101, 101.5), (101.5, 101.8, 99.5, 99.8), (99.8, 100, 97.8, 98.0),
            (98.0, 98.5, 96, 96.5), (96.5, 97, 94, 94.2)] + flat(40, 94.2)
    df = frame(rows)
    out = M.through_for("Test", df, _ev(0, 100.0, 1), cost=lambda p: np.full(len(p), 0.35))
    assert bool(out["through"].iat[0]) and out["j"].iat[0] == 2
    assert out["r"].iat[0] == pytest.approx(1.0)
    assert out["cost_r"].iat[0] == pytest.approx(0.35 / 3.5)
    # the mirror from below: long at 101.6, stop 98.5, and the next candle reaches the stop
    rows = [(97, 99, 96.5, 98.5), (98.5, 101.8, 98.4, 101.6), (101.6, 102, 98.4, 99)] + \
        flat(40, 99)
    out = M.through_for("Test", frame(rows), _ev(0, 100.0, -1), cost=lambda p: 0 * p)
    assert out["j"].iat[0] == 1 and out["r"].iat[0] == pytest.approx(-1.0)
    # no close through: no trade
    rows = [(103, 103.5, 101, 101.5), (101.5, 101.8, 99.0, 99.2)] + flat(40, 102)
    out = M.through_for("Test", frame(rows), _ev(0, 100.0, 1), cost=lambda p: 0 * p)
    assert not out["through"].iat[0] and np.isnan(out["r"].iat[0])


def _history():
    """Flat at 105 for 130 days, a spike to 120.2 on day 20 and to 117 on day 80, then a close
    at 112 on day 130."""
    rows = flat(130 * 24 + 1, 105.0)
    rows[20 * 24] = (105, 120.2, 105, 105)
    rows[80 * 24] = (105, 117.0, 105, 105)
    rows[130 * 24] = (105, 112, 105, 112)
    return frame(rows), 130 * 24


def test_ahead_finds_the_nearest_level_of_each_kind_and_whether_it_is_fresh():
    df, k = _history()
    k = np.array([k, k], np.int64)
    out = M.ahead(df, k, np.array([112.0, 112.0]), np.array([1, -1]), np.array([9.0, 9.0]),
                  steps=(5.0, 10.0, 100.0))
    assert list(out["step"]) == [10.0, 10.0]           # the finest round step >= 1 DATR
    # long to 121: round 120 (last within 1.5 on day 20 = 110 days: fresh), made-up 113.75 and
    # 116.25 (both reached by the day-80 spike: 50 days, not fresh)
    assert out.loc[0, ["g0_gap", "g1_gap", "g2_gap"]].tolist() == pytest.approx([8, 1.75, 4.25])
    assert out.loc[0, ["g0_fresh", "g1_fresh", "g2_fresh"]].tolist() == [True, False, False]
    # short to 103: 110, 103.75 and 106.25 are all within 1.5 of the entry candle's own range
    # (105-112): none fresh
    assert out.loc[1, ["g0_gap", "g1_gap", "g2_gap"]].tolist() == pytest.approx([2, 8.25, 5.75])
    assert not out.loc[1, ["g0_fresh", "g1_fresh", "g2_fresh"]].any()
    # beyond the target: nothing ahead
    far = M.ahead(df, k[:1], np.array([112.0]), np.array([1]), np.array([7.0]), steps=(10.0,))
    assert np.isnan(far["g0_gap"].iat[0]) and not far["g0_fresh"].iat[0]


def test_a_level_never_visited_is_fresh_only_if_the_data_reaches_back_far_enough():
    rows = flat(130 * 24, 105.0)
    rows[60 * 24] = (105, 108, 105, 108)
    rows[100 * 24] = (105, 108, 105, 108)
    df = frame(rows)
    k = np.array([60 * 24, 100 * 24], np.int64)
    out = M.ahead(df, k, np.array([108.0, 108.0]), np.array([1, 1]), np.array([5.0, 5.0]),
                  steps=(10.0,))
    assert out["g0_gap"].tolist() == pytest.approx([2, 2])      # 110, never within 1.5
    assert out["g0_fresh"].tolist() == [False, True]            # 60 days of data, then 100


def test_ahead_is_causal_by_truncation():
    df, k = _history()
    rows = [tuple(r) for r in df[["open", "high", "low", "close"]].to_numpy()]
    later = frame(rows + [(112, 120.5, 112, 120)] + flat(50, 113.75))   # 120 and 113.75 LATER
    args = (np.array([k], np.int64), np.array([112.0]), np.array([1]), np.array([9.0]))
    full = M.ahead(later, *args, steps=(10.0,))
    cut = M.ahead(later.iloc[:k + 1].copy(), *args, steps=(10.0,))
    pd.testing.assert_frame_equal(full, cut)
    assert full["g0_fresh"].iat[0]


def test_the_cut_rule_takes_profit_before_a_fresh_round_level_and_skips_one_too_close():
    df, k = _history()
    rows = [tuple(r) for r in df[["open", "high", "low", "close"]].to_numpy()]
    # after the long at 112 (stop 4.5 -> 107.5, target 2R = 121): up to 119.2, then down to 107
    rows += [(112, 116, 111.5, 115.5), (115.5, 119.2, 115, 118), (118, 118.2, 107, 107.2)] + \
        flat(60, 107.2)
    df = frame(rows)
    x = pd.DataFrame({"k": [k], "dir": [1], "stop_d": [4.5], "cost_r": [0.02], "tf": ["4h"],
                      "t_ns": [df["open_time"].astype("int64").iat[k]]})
    y = M.tag_frame(df, x, (10.0,), 60)
    assert y["base_r"].iat[0] == pytest.approx(-1.02)           # 121 never reached: stopped
    # fresh round 120 ahead: target 0.15 DATR before it, 118.5 -> +6.5 / 4.5 R
    assert y["cut0_r"].iat[0] == pytest.approx(6.5 / 4.5 - 0.02)
    # the made-up levels ahead were not fresh: their rule leaves the trade as it was
    assert y["cut1_r"].iat[0] == pytest.approx(-1.02) and y["cut2_r"].iat[0] == pytest.approx(-1.02)
    # entered at 117.8 instead: 120 is 2.2 away (still fresh: 117.8 + 1.5 < 120), so the cut
    # target is 0.7 away -- under 0.25R (1.125) -> no trade
    rows2 = [tuple(r) for r in df[["open", "high", "low", "close"]].to_numpy()]
    rows2[k] = (105, 117.8, 105, 117.8)
    y2 = M.tag_frame(frame(rows2), x.assign(stop_d=[4.5]), (10.0,), 60)
    assert y2["g0_fresh"].iat[0] and y2["cut0_r"].iat[0] == 0.0


def test_a_level_reached_inside_the_entry_candle_itself_is_not_fresh():
    df, k = _history()
    rows = [tuple(r) for r in df[["open", "high", "low", "close"]].to_numpy()]
    rows[k] = (105, 118.6, 105, 112)          # its high came within 1.5 of 120, then fell back
    out = M.ahead(frame(rows), np.array([k], np.int64), np.array([112.0]), np.array([1]),
                  np.array([9.0]), steps=(10.0,))
    assert out["g0_gap"].iat[0] == pytest.approx(8) and not out["g0_fresh"].iat[0]


def _runs(rows, side, run=0.15, back=0.3):
    df = frame(rows + flat(30, rows[-1][3]))
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    return M._run(o, h, l, c, np.array([0], np.int64), np.array([100.0]),
                  np.array([side], np.int64), np.array([10.0]), run, back, 24)


def test_the_run_through_trade_goes_with_the_move_from_the_touch():
    # from above to 100 (DATR 10): short at 100, target 98.5 (0.15 beyond), stop 103 (0.3 back)
    f, r, rk = _runs([(102, 102.5, 99.8, 100.4), (100.4, 100.6, 98.2, 98.6)], 1)
    assert f[0] and rk[0] == pytest.approx(3.0) and r[0] == pytest.approx(0.5)
    # opened below the level: in at the open (99), so the risk is 4 and the target 0.125R away
    f, r, rk = _runs([(99, 99.5, 98.9, 99.2), (99.2, 99.3, 98.3, 98.4)], 1)
    assert rk[0] == pytest.approx(4.0) and r[0] == pytest.approx(0.125)
    # opened past the target already: nothing left to win, no trade
    f, _, _ = _runs([(98.4, 98.5, 97, 97.5)], 1)
    assert not f[0]
    # the fill candle: the stop counts if reached ...
    f, r, _ = _runs([(100.5, 103.2, 99.5, 101)], 1)
    assert r[0] == pytest.approx(-1.0)
    # ... the target only on a close beyond it: low 98.0 then a close at 99 -- the next candle
    # decides (here it reaches the stop)
    f, r, _ = _runs([(100.5, 100.8, 98.0, 99.0), (99.0, 103.5, 99.0, 103.2)], 1)
    assert r[0] == pytest.approx(-1.0)
    # the mirror from below: long at 100, target 101.5, stop 97
    f, r, rk = _runs([(98, 100.2, 97.5, 99.6), (99.6, 101.8, 99.4, 101.4)], -1)
    assert rk[0] == pytest.approx(3.0) and r[0] == pytest.approx(0.5)
