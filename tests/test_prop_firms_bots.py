"""experiments/prop_firms_bots.py: the funded account pays once a cycle with no trade open, at least
$100, with its profitable (or traded) days and its consistency rule; a static limit never moves; a
trailing one is carried after a payout, which leaves 3% above it; a payout cap leaves the rest in the
account; an open loss past the limit breaches; the challenge decides first and a failed one costs the
fee; the refund comes with the right payout; risk caps and open-loss limits bound the risks tried;
and the decision as fixed."""
import numpy as np
import pandas as pd
import pytest

from experiments import prop_firms_bots as B

BASE = pd.Timestamp("2021-01-04 14:00", tz="UTC")        # a Monday, 9 AM New York


def frame(rows):
    """rows: (day, r[, minute[, minutes held]]) at 14:00 UTC + minute."""
    t_in, t_out, r = [], [], []
    for d, rr, *rest in rows:
        t = BASE + pd.Timedelta(days=d, minutes=rest[0] if rest else 0)
        t_in.append(t.value)
        t_out.append((t + pd.Timedelta(minutes=rest[1] if len(rest) > 1 else 10)).value)
        r.append(rr)
    x = pd.DataFrame({"t_in": t_in, "t_out": t_out, "r": r})
    x["mfe"] = np.maximum(x["r"], 0.0)
    return x.sort_values("t_in", kind="stable").reset_index(drop=True)


def funded(tr, q=1.0, daily=0.05, total=0.10, trail=False, floating=0.0, consistency=0.0,
           min_days=0, day_min=0.0, cycle=14, cap=0.0, months=12):
    b = B.Book(tr)
    out_t, out_a = np.zeros(50, np.int64), np.zeros(50)
    n, end_t, how = B._funded(b.t_in, b.t_out, b.r, b.mfe, b.ny_in, b.ny_out, np.int64(BASE.value),
                              np.int64(BASE.value + months * B.MONTH_NS), q / 100, daily, total,
                              trail, floating, consistency, min_days, day_min,
                              np.int64(cycle * B.DAY_NS), cap, B.KEEP, B.BUF, out_t, out_a)
    return n, int(end_t), int(how), out_t[:n], out_a[:n]


WEEKS2 = [0, 1, 2, 3, 4, 7, 8, 9, 10, 11]


def test_a_payout_comes_once_a_cycle_with_nothing_open_and_takes_the_profit():
    n, _, _, t, a = funded(frame([(d, 0.5) for d in WEEKS2] + [(14, 0.5)]))
    assert n == 1 and a[0] == pytest.approx(0.05)                 # 10 x 0.5% by day 11
    n, *_ = funded(frame([(d, 0.5) for d in WEEKS2] + [(13, 0.5)]))
    assert n == 0                                                  # 13 days after the first trade


def test_profitable_days_and_traded_days():
    rows = [(d, 0.5) for d in WEEKS2] + [(14, 0.5)]
    assert funded(frame(rows), q=0.9, min_days=3, day_min=0.005)[0] == 0     # 0.45% days
    assert funded(frame(rows), q=1.0, min_days=3, day_min=0.005)[0] == 1     # 0.5% days
    assert funded(frame(rows[:2] + [(14, 0.5)]), min_days=3)[0] == 0          # 2 days traded
    assert funded(frame(rows[:3] + [(14, 0.5)]), min_days=3)[0] == 1


def test_the_consistency_rule_needs_a_spread_out_period():
    rows = [(0, 0.5), (0, 0.5, 30), (1, 0.5), (14, 0.5)]            # best day 1% of 1.5%
    assert funded(frame(rows), consistency=0.5)[0] == 0
    rows = [(0, 0.5), (1, 0.5), (2, 0.5), (14, 0.5)]
    assert funded(frame(rows), consistency=0.5)[0] == 1


def test_a_cap_leaves_the_rest_in_the_account_for_the_next_payout():
    rows = [(d, 0.5) for d in WEEKS2] + [(14, 0.0), (28, 0.0)]
    n, _, _, _, a = funded(frame(rows), cap=0.02)
    assert n == 2 and a[0] == pytest.approx(0.02) and a[1] == pytest.approx(0.02)


def test_a_static_limit_never_moves_and_a_trailing_one_is_carried():
    win = [(d, 0.5) for d in WEEKS2] + [(14, -1.0)]               # +5%, paid, then losses
    loss = [(14 + k, -1.0) for k in range(1, 10)]
    tr = frame(win + loss)
    # static 10%: the whole 5% is paid, the balance is back at 100% and the limit still at 90%:
    # nine 1% losses fit, the tenth (day 23) has no room
    n, end_t, how, _, a = funded(tr)
    assert n == 1 and a[0] == pytest.approx(0.05) and how == 2
    assert end_t == tr["t_in"].iloc[-1]
    # trailing 6%: +5% lifted the limit to 99%, where it stays; 3% must stay above it, so 3% is paid
    # (102%); two 1% losses fit, the third (day 16) has no room
    n, end_t, how, _, a = funded(tr, total=0.06, trail=True)
    assert n == 1 and a[0] == pytest.approx(0.03) and how == 2
    assert end_t == tr["t_in"].iloc[12]


def test_an_open_loss_past_the_limit_breaches():
    assert funded(frame([(0, -1.2)]), q=1.75, floating=0.02)[2] == 1
    assert funded(frame([(0, -1.1)]), q=1.75, floating=0.02)[2] != 1


def test_a_failed_challenge_costs_the_fee_and_a_passed_one_pays_later(monkeypatch):
    rows = [(d, -1.0) for d in range(0, 40)]
    b = B.Book(frame(rows))
    res = B.account(b, "FTMO 2-Step", 2.0, 1.0, BASE.value)
    assert not res["passed"] and res["decided"] and res["by_month"].sum() == 0 and res["refund"] == 0
    rows = [(d, 0.5) for d in range(0, 400) if (d % 7) < 5]        # wins every weekday
    b = B.Book(frame(rows))
    res = B.account(b, "FTMO 2-Step", 2.0, 1.0, BASE.value)
    assert res["passed"] and res["by_month"].sum() > 0
    assert res["refund"] == B.PROGRAMS["FTMO 2-Step"]["fee"]      # back with the 1st payout


def test_the_risks_tried_respect_caps_and_open_loss_limits():
    assert all(rc <= 1.5 and rf <= 1.5 for rc, rf in B.risks("The Trading Pit Prime 1-Phase"))
    assert all(1.1 * rf / 100 < 0.02 for _, rf in B.risks("Blue Guardian 2 Step Standard"))
    assert (2.5, 1.5) in B.risks("FTMO 2-Step")


def test_the_decision_is_the_one_fixed():
    col = "net per account, 24 months $"
    idx = pd.MultiIndex.from_tuples([(e, p, rc, rf) for e in B.ERAS for p in B.PROGRAMS
                                     for rc, rf in B.risks(p)])
    t = pd.DataFrame({col: 100.0}, index=idx)
    for e, v in (("2006-15", 5000.0), ("2016-19", 500.0), ("2020-24", 9000.0)):
        t.loc[(e, B.BENCHMARK, 2.0, 1.5), col] = v
        t.loc[(e, "FTMO 2-Step", 1.5, 1.0), col] = v * 0.9
    t.loc[("2016-19", "FTMO 2-Step", 1.5, 1.0), col] = 600.0
    v = B.verdict(t)
    assert v.loc["FTMO 2-Step", "BEST FOR A BOT ON A RENTED SERVER"]
    assert v.loc["FTMO 2-Step", "challenge / funded risk %"] == "1.5 / 1"
    assert v.loc["FTMO 2-Step", "MATCHES FLEX"]                    # 8,100 >= 7,200; 600 >= 500
    t.loc[("2020-24", "FTMO 2-Step", 1.5, 1.0), col] = 7000.0
    assert not B.verdict(t).loc["FTMO 2-Step", "MATCHES FLEX"]


def test_no_payout_while_a_trade_is_open():
    rows = [(d, 0.5) for d in WEEKS2] + [(13, 0.5, 0, 2 * 1440)]   # open from day 13 to day 15
    assert funded(frame(rows))[0] == 0


def test_the_refund_comes_only_with_the_payout_that_earns_it():
    b = B.Book(frame([(d, 0.5) for d in range(0, 400) if (d % 7) < 5]))
    ok = B.account(b, "The Trading Pit Prime 2-Phase", 2.0, 1.0, BASE.value, months=24)
    assert ok["refund"] == B.PROGRAMS["The Trading Pit Prime 2-Phase"]["fee"]
    # the same account stopped two payouts after it is funded: no refund (it comes with the 3rd)
    t_fund = int(BASE.value + ok["pass_months"] * B.MONTH_NS)
    paid_by = t_fund + int(29 * B.DAY_NS)                           # 14-day cycles: 2 payouts
    months = (paid_by - BASE.value) / B.MONTH_NS
    short = B.account(b, "The Trading Pit Prime 2-Phase", 2.0, 1.0, BASE.value, months=int(months) + 1)
    n_paid = int((short["by_month"] > 0).sum())
    if n_paid < 3:
        assert short["refund"] == 0.0
    # a passed account that never pays gets nothing back
    flat = B.Book(frame([(d, 0.5) for d in range(0, 120) if (d % 7) < 5]
                        + [(d, -0.0001) for d in range(120, 400) if (d % 7) < 5]))
    res = B.account(flat, "FTMO 2-Step", 2.0, 1.0, BASE.value)
    if res["passed"] and res["by_month"].sum() == 0:
        assert res["refund"] == 0.0
