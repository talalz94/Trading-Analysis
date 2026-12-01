"""experiments/prop_instant.py: an instant account pays only after 14 days, with its profitable days and
under its consistency rule, and then starts again from the starting balance (GFT); a small win is not a
profitable day; the limit trails the open profit of a trade that later lost; a gap past the open-loss
limit breaches; after a loss the day is over; FundedNext's limit stays where it was after a
withdrawal; the split, the processing fee and the refund; the day starts at 5 PM New York; the trades
are the factory's; and the decision as fixed."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from experiments import prop_instant as I

ROOT = Path(__file__).resolve().parents[1]
BASE = pd.Timestamp("2021-01-04 14:00", tz="UTC")          # a Monday, 9 AM New York


def frame(rows):
    """rows: (day, r[, mfe[, minute]]) -> trades 10 minutes long, at 14:00 UTC + minute."""
    t_in, t_out, r, m = [], [], [], []
    for row in rows:
        d, rr = row[0], row[1]
        mfe = row[2] if len(row) > 2 and row[2] is not None else max(rr, 0.0)
        minute = row[3] if len(row) > 3 else 0
        t = BASE + pd.Timedelta(days=d, minutes=minute)
        t_in.append(t.value)
        t_out.append((t + pd.Timedelta(minutes=10)).value)
        r.append(rr)
        m.append(mfe)
    out = pd.DataFrame({"t_in": t_in, "t_out": t_out, "r": r, "mfe": m})
    return out.sort_values("t_in", kind="stable").reset_index(drop=True)


def kern(tr, prog="GFT Instant GOAT", q=1.5, months=24, **over):
    p = {**I.PROGRAMS[prog], **over}
    t_in, t_out = tr["t_in"].to_numpy(np.int64), tr["t_out"].to_numpy(np.int64)
    out_t, out_a = np.zeros(50, np.int64), np.zeros(50)
    n, end_t, how, bal = I._life(t_in, t_out, tr["r"].to_numpy(float), tr["mfe"].to_numpy(float),
                                 I.ny_day(t_in), I.ny_day(t_out), np.int64(BASE.value),
                                 np.int64(BASE.value + months * I.MONTH_NS), q / 100, p["daily"],
                                 p["total"], p["trail_eq"], p["reset"], p["floating"],
                                 p["consistency"], p["min_days"], p["day_min"],
                                 np.int64(p["cycle"] * I.DAY_NS), p["on_demand"],
                                 p["min_growth"], I.KEEP, I.BUF, out_t, out_a)
    return n, int(end_t), int(how), float(bal), out_t[:n], out_a[:n]


WEEKDAYS = [0, 1, 2, 3, 4, 7, 8, 9, 10, 11]


def test_gft_pays_after_14_days_then_starts_again_from_the_starting_balance():
    tr = frame([(d, 0.5) for d in WEEKDAYS] + [(12, 0.5)])         # day 12: too early
    n, _, _, bal, _, _ = kern(tr)
    assert n == 0 and bal == pytest.approx(1 + 11 * 0.0075)
    tr = frame([(d, 0.5) for d in WEEKDAYS] + [(15, 0.5)])         # day 15: 15 days on
    n, _, _, bal, t, a = kern(tr)
    assert n == 1 and a[0] == pytest.approx(0.075)
    assert t[0] == tr["t_in"].iloc[-1]                              # paid before the day-15 trade
    assert bal == pytest.approx(1.0075)                             # which starts again at 100%


def test_the_consistency_rule_waits_until_the_best_day_is_15_percent_of_the_profit():
    rows = [(0, 0.5), (0, 0.5, None, 30)] + [(d, 0.5) for d in (1, 2, 3, 4)]   # best day 1.5%
    rows += [(15, 0.5)]                                             # 15 days on: 4.5% + 0.75%
    n, *_ = kern(frame(rows))
    assert n == 0                                                   # 1.5% > 15% of 4.5%
    rows += [(d, 0.5) for d in (16, 17, 18, 21, 22, 23, 24)] + [(25, 0.5)]
    n, _, _, _, t, a = kern(frame(rows))                            # 4.5 + 8 x 0.75 = 10.5% by day 24
    assert n == 1 and a[0] == pytest.approx(0.105)
    assert 1.5 / 100 <= 0.15 * a[0] + 1e-12


def test_a_win_under_half_a_percent_is_not_a_profitable_day():
    rows = [(d, 0.5) for d in WEEKDAYS] + [(15, 0.5)]               # 0.45% a day at 0.9%
    n, *_ = kern(frame(rows), "GFT Instant Premium", 0.9)
    assert n == 0
    two = [(d, 0.5) for d in WEEKDAYS[:5]] + [(d, 0.5, None, 30) for d in WEEKDAYS[:5]]
    n, _, _, _, _, a = kern(frame(two + [(15, 0.5)]), "GFT Instant Premium", 0.9)
    assert n == 1 and a[0] == pytest.approx(0.045)                  # five days of two wins


def test_the_limit_trails_the_open_profit_of_a_trade_that_lost():
    loss_after_open_profit = [(d, -1.0, 0.45) for d in (0, 1, 2, 3)]
    n, end_t, how, *_ = kern(frame(loss_after_open_profit), q=1.75)
    assert how == 2 and end_t == frame(loss_after_open_profit)["t_in"].iloc[2]
    plain = [(d, -1.0) for d in (0, 1, 2, 3)]
    n, end_t, how, *_ = kern(frame(plain), q=1.75)
    assert how == 2 and end_t == frame(plain)["t_in"].iloc[3]       # one more trade without it
    n, end_t, how, *_ = kern(frame(loss_after_open_profit), "GFT Instant GOAT", 1.75,
                             trail_eq=False)
    assert end_t == frame(plain)["t_in"].iloc[3]                    # balance trailing ignores it


def test_a_gap_through_the_stop_past_the_open_loss_limit_breaches():
    assert kern(frame([(0, -1.2)]), q=1.75)[2] == 1                 # 2.1% open loss
    assert kern(frame([(0, -1.1)]), q=1.75)[2] != 1                 # 1.925%


def test_after_a_loss_the_day_is_over():
    tr = frame([(0, -1.0), (0, 0.5, None, 60), (1, 0.5)])
    assert kern(tr, q=1.5)[3] == pytest.approx(1 - 0.015 + 0.0075)  # the 15:00 win not taken
    assert kern(tr, q=1.5, daily=0.0)[3] == pytest.approx(1 - 0.015 + 0.015)


def test_fundednext_leaves_its_limit_where_it_was_after_a_withdrawal():
    rows = [(d, 0.5) for d in WEEKDAYS] + [(14, -1.0), (15, -1.0), (16, -1.0)]
    n, end_t, how, bal, t, a = kern(frame(rows), "FN Stellar Instant", 1.0)
    # +5% at day 11 -> on demand: the limit is at 99%, 3% kept above it -> 3% withdrawn
    assert n == 1 and a[0] == pytest.approx(0.03)
    # 102% -> 101% -> 100%, and then no room for a 1% trade above 99%
    assert how == 2 and end_t == frame(rows)["t_in"].iloc[-1] and bal == pytest.approx(1.0)


def test_the_trader_gets_the_split_less_the_processing_fee_and_the_fee_back_at_the_4th_payout():
    days = [d for w in range(12) for d in (7 * w, 7 * w + 1, 7 * w + 2, 7 * w + 3, 7 * w + 4)]
    tr = frame([(d, 0.5) for d in days])
    n, _, _, _, _, a = kern(tr)
    res = I.life(tr, "GFT Instant GOAT", 1.5, BASE.value)
    assert res["payouts"] == n >= 4 and res["refund"] == 408
    capped = np.minimum(a[:2], 0.06).sum() + a[2:].sum()           # the first two at most 6%
    assert res["by_month"].sum() == pytest.approx(capped * 100_000 * 0.80 * 0.97)
    res3 = I.life(tr[tr["t_in"] < tr["t_in"].iloc[33]], "GFT Instant GOAT", 1.5, BASE.value)
    assert res3["payouts"] < 4 and res3["refund"] == 0


def test_gft_pays_at_most_6_percent_on_each_of_the_first_two_payouts():
    days = [d for w in range(12) for d in (7 * w, 7 * w + 1, 7 * w + 2, 7 * w + 3, 7 * w + 4)]
    tr = frame([(d, 0.5) for d in days])
    n, _, _, _, _, a = kern(tr, q=1.5)
    assert n >= 3 and a[0] > 0.06 and a[1] > 0.06 and a[2] > 0.06
    res = I.life(tr, "GFT Instant GOAT", 1.5, BASE.value)
    paid = (0.06 + 0.06 + a[2:].sum()) * 100_000 * 0.80 * 0.97
    assert res["by_month"].sum() == pytest.approx(paid)             # the 3rd payout is not capped


def test_the_day_starts_at_5_pm_new_york_in_winter_and_summer():
    for date, off in (("2021-01-04", 5), ("2021-07-05", 4)):        # EST, EDT
        t1659 = pd.Timestamp(f"{date} 16:59", tz="UTC") + pd.Timedelta(hours=off)
        t1700 = t1659 + pd.Timedelta(minutes=1)
        d0, d1 = I.ny_day([t1659.value, t1700.value])
        assert d1 == d0 + 1
        assert d0 == pd.Timestamp(date).value // I.DAY_NS


def test_the_trades_are_the_factory_trades_with_their_best_open_profit():
    if not (ROOT / "data" / "xauusd_1m").exists() or not (ROOT / "data" / "xauusd_1m_old").exists():
        pytest.skip("needs the 1m gold folders")
    from experiments import prop_firms_2026 as F26
    a, b = I.trades(), F26.trades()
    assert len(a) == len(b)
    np.testing.assert_array_equal(a["t_in"].to_numpy(), b["t_in"].to_numpy())
    np.testing.assert_array_equal(a["t_out"].to_numpy(), b["t_out"].to_numpy())
    np.testing.assert_allclose(a["r"].to_numpy(), b["r"].to_numpy())
    assert (a["mfe"] >= a["r"] - 1e-12).all()
    assert (a["mfe"] <= np.maximum(0.5, a["r"]) + 1e-12).all()      # a gap past the target: its fill
    win = a["r"] > 0.45
    np.testing.assert_allclose(a.loc[win, "mfe"], a.loc[win, "r"])
    assert (a.loc[a["r"] < 0, "mfe"] > 0).mean() > 0.3              # most losers went our way first


def test_the_decision_is_the_one_fixed():
    col = "net per account, 24 months $"
    idx = pd.MultiIndex.from_tuples([(e, p, q) for e in I.ERAS for p in I.PROGRAMS
                                     for q in I.PROGRAMS[p]["risks"]])
    t = pd.DataFrame({col: 100.0}, index=idx)
    g = "GFT Instant GOAT"
    t.loc[("2006-15", g, 1.25), col] = 900.0                        # chosen on 2006-15
    t.loc[("2016-19", g, 1.25), col] = 600.0
    t.loc[("2020-24", g, 1.25), col] = 700.0
    b = pd.DataFrame({col: 500.0}, index=pd.MultiIndex.from_tuples(
        [(e, n) for e in I.ERAS for n in I.BENCH]))
    v = I.verdict(t, b)
    assert v.loc[g, "risk chosen %"] == 1.25 and v.loc[g, "BEATS FLEX"]
    t.loc[("2016-19", g, 1.25), col] = 400.0                        # below FLEX in one era
    assert not I.verdict(t, b).loc[g, "BEATS FLEX"]
