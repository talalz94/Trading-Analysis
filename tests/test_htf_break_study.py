"""Daily and weekly trendlines broken early (experiments/htf_break_study.py): the week starts where
the FX week does, swap nights are counted at the 17:00 New York rollover, a gap through the stop
fills at the open, the line timeframe's ATR is the last CLOSED candle's, and the early-break code
gives the same breaks when handed its candles ready made."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from experiments import early_break_study as E
from experiments import htf_break_study as H
from experiments.fvg_magnet import resample

USDJPY_5M = Path(__file__).parent / "data" / "usdjpy_5m_2026-10-22.csv"


def _hours(start, n, name="FX"):
    t = pd.date_range(start, periods=n, freq="1h", tz="UTC")
    c = 100 + np.arange(n) * 0.01
    return pd.DataFrame({"open_time": t, "open": c, "high": c + 0.5, "low": c - 0.5, "close": c})


def test_a_week_opens_sunday_22_utc_and_btcs_on_monday():
    base = _hours("2026-11-01 00:00", 24 * 15)            # Sun 1 Nov .. Sun 15 Nov
    w = H.weekly(base, "EURUSD")
    assert list(w["open_time"].dt.strftime("%a %H:%M"))[1:] == ["Sun 22:00"] * (len(w) - 1)
    first_full = w.iloc[1]                                  # Sun 1 Nov 22:00 .. Sun 8 Nov 22:00
    inside = base[(base["open_time"] >= first_full["open_time"])
                  & (base["open_time"] < first_full["open_time"] + pd.Timedelta(days=7))]
    assert first_full["open"] == inside["open"].iat[0]
    assert first_full["close"] == inside["close"].iat[-1]
    assert first_full["high"] == inside["high"].max() and first_full["low"] == inside["low"].min()
    b = H.weekly(base, "BTC")
    assert set(b["open_time"].dt.strftime("%a %H:%M")[1:]) == {"Mon 00:00"}


def test_an_fx_day_starts_22_utc():
    d = resample(_hours("2026-11-02 00:00", 24 * 4), 1440, "EURUSD")
    assert set(d["open_time"].dt.strftime("%H:%M")[1:]) == {"22:00"}


def test_swap_nights_are_rollovers_at_17_new_york():
    t = lambda s: np.array([pd.Timestamp(s, tz="America/New_York").value])
    assert H.nights(t("2026-11-16 10:00"), t("2026-11-16 16:59"))[0] == 0
    assert H.nights(t("2026-11-16 10:00"), t("2026-11-16 17:00"))[0] == 1
    assert H.nights(t("2026-11-16 18:00"), t("2026-11-17 16:00"))[0] == 0
    assert H.nights(t("2026-11-20 16:00"), t("2026-11-23 10:00"))[0] == 3   # Fri -> Mon
    assert H.nights(t("2026-11-16 10:00"), t("2026-11-23 10:00"))[0] == 7   # a week


def _run(rows, side=1, d_t=2.0, d_s=1.0, horizon=10):
    a = np.array(rows, float)
    o, h, l, c = a[:, 0], a[:, 1], a[:, 2], a[:, 3]
    out, r, x = H._trade(o, h, l, c, np.array([0]), np.array([c[0]]), np.array([side]),
                         np.array([d_t]), np.array([d_s]), horizon)
    return int(out[0]), round(float(r[0]), 6), int(x[0])


def test_the_trade_takes_its_target_its_stop_or_the_close_at_the_end():
    entry = (100, 100, 100, 100)
    assert _run([entry, (100, 101, 99.5, 100.5), (100.5, 102.2, 100, 102)]) == (1, 2.0, 2)
    assert _run([entry, (100, 100.5, 98.9, 99.5)]) == (-1, -1.0, 1)
    assert _run([entry, (100, 102.5, 98.5, 101)]) == (2, -1.0, 1)            # both: the stop
    assert _run([entry, (100, 100.4, 99.6, 100.3), (100.3, 100.6, 99.8, 100.5)],
                horizon=2) == (0, 0.5, 2)                                     # marked to market
    # mirrored for a short
    assert _run([entry, (100, 100.5, 97.8, 98)], side=-1) == (1, 2.0, 1)


def test_a_gap_through_the_stop_fills_at_the_open_not_the_stop():
    entry = (100, 100, 100, 100)
    assert _run([entry, (98.2, 98.5, 98.0, 98.3)]) == (-1, -1.8, 1)           # stop 99, open 98.2
    assert _run([entry, (103, 103.5, 102.8, 103.2)]) == (1, 3.0, 1)           # target 102
    assert _run([entry, (101.5, 101.6, 101.4, 101.5)], side=-1) == (-1, -1.5, 1)


def test_the_line_atr_is_its_last_closed_candles():
    from quant.indicators.volatility import atr
    base = _hours("2026-11-02 00:00", 24 * 30)
    base["high"] += np.sin(np.arange(len(base))) * 0.3
    F = resample(base, 1440, "EURUSD")
    a = atr(F, 14).to_numpy()
    on = H.line_atr_on(F, base)
    opens = F["open_time"]
    for i in (100, 300, 500, 700):
        j = int((opens <= base["open_time"].iat[i]).sum()) - 1     # the candle i is inside
        assert (np.isnan(on[i]) and np.isnan(a[j - 1])) or on[i] == a[j - 1]


def _usdjpy():
    b = pd.read_csv(USDJPY_5M, comment="#")
    b["open_time"] = pd.to_datetime(b["open_time"], utc=True)
    return b


def test_handing_the_early_break_code_its_candles_changes_nothing():
    f = _usdjpy()
    a = E.events_for("USDJPY", f, "1h", 60)
    b = E.events_for("USDJPY", f, "1h", 60, F=resample(f, 60, "USDJPY"))
    pd.testing.assert_frame_equal(a, b)
    c = E.events_for("USDJPY", f, "1h", 60, late_at="last")       # every close exists here
    pd.testing.assert_frame_equal(a, c)
    # and the frame handed over IS the one used: lines fitted on its first 30 candles only
    few = E.events_for("USDJPY", f, "1h", 60, F=resample(f, 60, "USDJPY").iloc[:30])
    assert len(a) >= 1 and not a[["k", "dir"]].equals(few[["k", "dir"]])


def test_a_line_candle_without_its_last_base_candle_still_has_a_late_break_with_last():
    f = _usdjpy()
    ev = E.events_for("USDJPY", f, "1h", 60)
    late = ev[ev["signal"] == "late"]
    assert len(late) >= 1
    k = int(late["k"].iat[0])
    t_late = f["open_time"].iat[k]
    g = f.drop(index=k).reset_index(drop=True)                     # that 5m candle is missing
    exact = E.events_for("USDJPY", g, "1h", 60)
    last = E.events_for("USDJPY", g, "1h", 60, late_at="last")
    line = late["line"].iat[0]
    assert not ((exact["signal"] == "late") & (exact["line"] == line)).any()
    got = last[(last["signal"] == "late") & (last["line"] == line)]
    assert len(got) == 1 and g["open_time"].iat[int(got["k"].iat[0])] == t_late - pd.Timedelta(
        minutes=5)


def test_the_fair_placebo_trades_after_the_break_and_the_flattered_one_before():
    f = _usdjpy()
    F = resample(f, 60, "USDJPY")
    ev = E.events_for("USDJPY", f, "1h", 60, F=F, late_at="last")
    j = H.judge("USDJPY", f, F, ev, 5)
    n_lc = max(1, int(round(len(f) / len(F))))
    for q in range(H.PLACEBOS):
        gap = j[f"placebo_k_{q}"] - j["k"]
        free = j[f"placebo_k_{q}"] < len(f) - 2                    # not clipped at the end
        assert ((gap[free] >= n_lc) & (gap[free] < 30 * n_lc)).all()
        back = j["k"] - j[f"before_k_{q}"]
        free = j[f"before_k_{q}"] > 1
        assert ((back[free] >= n_lc) & (back[free] < 30 * n_lc)).all()
    # the trade itself: in at the break close, stop half an ATR back through the line
    want = np.abs(j["p"] - (j["level"] - j["dir"] * H.STOP_ATR * j["atr"]))
    np.testing.assert_allclose(j["stop_d"], want)


def test_costs_in_basis_points_follow_the_price():
    p = np.array([500.0, 4000.0])
    np.testing.assert_allclose(H.cost_of("Gold", p), p * 2e-4)
    np.testing.assert_allclose(H.cost_of("EURUSD", p), [0.00008, 0.00008])
