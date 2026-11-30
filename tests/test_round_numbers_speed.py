"""experiments/round_numbers_speed.py: the walk with one target is the 1m study's own trade (equal on
real gold candles), the split exit books half at the first target and runs the rest with its stop
at the entry, an open beyond a level fills there, the runner is closed at the last close; the
active-market flag uses only finished days before; and the three decisions as fixed."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from experiments import round_numbers_1m as G
from experiments import round_numbers_speed as S

ROOT = Path(__file__).resolve().parents[1]


def walk(rows, side=1, t1=0.15, t2=0.3, back=0.3, L=100.0, A=10.0, horizon=50):
    """Candles (o, h, l, c); the touch is candle 0. Returns R (or None when not filled)."""
    o, h, l, c = (np.array(x, float) for x in zip(*rows))
    f, r, rk, _ = S._walk(o, h, l, c, np.array([0]), np.array([L]), np.array([side]),
                       np.array([A]), t1, t2, back, horizon)
    return float(r[0]) if f[0] else None


# falling into 100 (a short): target 1 at 98.5, target 2 at 97, the stop at 103
def test_the_split_books_half_at_the_first_target_then_runs_the_rest():
    # red touch candle: open 100.5, high 100.6 (before the fill), down to 98.4, close 98.6
    rows = [(100.5, 100.6, 98.4, 98.6), (98.6, 98.7, 96.9, 97.2)]
    assert walk(rows) == pytest.approx(0.5 * 0.5 + 0.5 * 1.0)          # 98.5 then 97
    assert walk(rows, t2=0.0) == pytest.approx(0.5)                    # one target: 98.5


def test_the_rest_is_stopped_at_the_entry_after_the_first_target():
    rows = [(100.5, 100.6, 98.4, 98.6), (98.6, 100.2, 98.55, 100.1)]   # back above 100
    assert walk(rows) == pytest.approx(0.25)


def test_the_stop_first_loses_the_whole_trade():
    rows = [(100.5, 100.6, 99.9, 100.0), (100.0, 103.2, 99.95, 103.1)]
    assert walk(rows) == pytest.approx(-1.0)


def test_an_open_beyond_a_level_fills_at_the_open():
    # after the first target the next candle opens at 96.5, beyond 97: the rest goes at 96.5
    rows = [(100.5, 100.6, 98.4, 98.6), (96.5, 96.8, 96.2, 96.6)]
    assert walk(rows) == pytest.approx(0.25 + 0.5 * (100 - 96.5) / 3.0)
    # an open above the stop: the whole trade at that open
    rows = [(100.5, 100.6, 99.9, 100.0), (103.5, 103.6, 103.1, 103.2)]
    assert walk(rows) == pytest.approx(-(103.5 - 100.0) / 3.0)


def test_the_runner_is_closed_at_the_last_close():
    rows = [(100.5, 100.6, 98.4, 98.6), (98.6, 99.0, 97.8, 98.0), (98.0, 98.4, 97.9, 98.2)]
    assert walk(rows, horizon=2) == pytest.approx(0.25 + 0.5 * (100 - 98.2) / 3.0)


def test_a_buy_is_the_mirror():
    rows = [(99.5, 101.6, 99.4, 101.6), (101.6, 103.1, 101.5, 103.0)]    # rising into 100
    assert walk(rows, side=-1) == pytest.approx(0.25 + 0.5)


def test_one_target_is_the_1m_studys_own_trade_on_real_gold():
    if not (ROOT / "data" / "xauusd_1m").exists():
        pytest.skip("needs data/xauusd_1m")
    df = G.load("Gold", "1m")
    split = (ROOT / "experiments/results/round_numbers/gold_1m/split.txt").read_text()
    from experiments import round_numbers_study as R
    ev = R.events_for("Gold", df, 0.0, "5m", steps=G.STEPS, split=split)
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    args = (o, h, l, c, ev["k"].to_numpy(np.int64), ev["level"].to_numpy(float),
            ev["side"].to_numpy(np.int64), ev["A"].to_numpy(float))
    for t1 in (0.15, 0.3):
        f0, r0, *_ = G._run_read(*args, t1, 0.3, 1440, 3)
        f1, r1, _, _ = S._walk(*args, t1, 0.0, 0.3, 1440)
        assert (f0 == f1).all()
        np.testing.assert_allclose(r1[f1], r0[f0], atol=1e-9)


def test_the_active_flag_uses_finished_days_before_only():
    # hourly candles over 700 days: a quiet range of 1, then from day 650 a range of 3
    t = pd.date_range("2020-01-01", periods=700 * 24, freq="h", tz="UTC")
    day = np.arange(len(t)) // 24
    rng = np.where(day >= 650, 3.0, 1.0)
    h1 = pd.DataFrame({"open_time": t, "open": 100.0, "high": 100.0 + rng / 2,
                       "low": 100.0 - rng / 2, "close": 100.0})
    probe = [pd.Timestamp("2020-01-01", tz="UTC") + pd.Timedelta(days=d, hours=12)
             for d in (640, 650, 680)]
    tr = pd.DataFrame({"t_ns": [p.value for p in probe]})
    flags = S.active_flags(tr, h1)
    assert not flags[0]                     # quiet like the 500 days before
    assert not flags[1]                     # the first wide day is not finished yet
    assert flags[2]                         # weeks into the wider ranges


def test_the_decisions_are_the_ones_fixed():
    idx = pd.MultiIndex.from_product([list(S.EXITS), list(S.PERIODS)])
    t = pd.DataFrame({"speed a year": 1.0}, index=idx)
    t.loc[("S30", "choose 2006-15"), "speed a year"] = 3.0
    t.loc[("S30", "judge 2016-24"), "speed a year"] = 2.0
    t.loc[("S30", "judge 2024-26"), "speed a year"] = 2.0
    assert S.exit_verdict(t)["ADOPT"] and S.exit_verdict(t)["choice (fastest 2006-15)"] == "S30"
    t.loc[("S30", "judge 2024-26"), "speed a year"] = 0.5               # slower in the last period
    assert not S.exit_verdict(t)["ADOPT"]
    t.loc[("T15", "choose 2006-15"), "speed a year"] = 9.0              # the baseline is fastest
    assert not S.exit_verdict(t)["ADOPT"]
