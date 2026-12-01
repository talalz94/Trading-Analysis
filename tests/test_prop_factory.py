"""experiments/prop_factory.py: a funded account is paid 80% of a month's profit when the next month
begins, its balance back to the start, and ends at its loss limit; the factory's cash takes the fee
at the start and the refund at the payout the firm names; Asia wraps midnight; the decisions."""
import numpy as np
import pandas as pd
import pytest

from experiments import prop_factory as F
from experiments import prop_firm as P

DAY = 86400 * 10**9
T0 = pd.Timestamp("2025-01-06 10:00", tz="UTC").value      # a Monday


def _arrays(days, rs):
    t_in = np.array([T0 + d * DAY for d in days], np.int64)
    t_out = t_in + 3600 * 10**9
    return t_in, t_out, np.array(rs, float), P.server_day(t_in), P.server_day(t_out), P.server_month(t_out)


def test_a_funded_month_is_paid_80_percent_in_the_next_and_the_account_ends_at_its_limit():
    # +1R on 6 Jan and 7 Jan at 1% -> +2% in January, paid in February's first trade month
    t_in, t_out, r, d_in, d_out, m_out = _arrays([0, 1, 30, 31], [1.0, 1.0, -1.0, 1.0])
    m0 = int(m_out[0])
    pay, died = F._funded_life(t_in, t_out, r, d_in, d_out, m_out, T0 - 1, T0 + 90 * DAY, 0.01,
                               0.05, 0.10, False, 0.8, 1.1, m0, 6)
    assert not died
    assert pay[1] == pytest.approx(0.8 * 0.02)               # January's 2%, paid in February
    assert pay[2] == pytest.approx(0.0) and pay.sum() == pytest.approx(0.016)   # Feb: -1% +1% = 0
    # five losses of 2.5% on a 10% limit: the fourth puts it at the floor's edge -> ended
    t_in, t_out, r, d_in, d_out, m_out = _arrays([0, 1, 2, 3, 4], [-1.0] * 5)
    pay, died = F._funded_life(t_in, t_out, r, d_in, d_out, m_out, T0 - 1, T0 + 90 * DAY, 0.025,
                               0.05, 0.10, False, 0.8, 1.1, int(m_out[0]), 6)
    assert died and pay.sum() == 0.0


def test_the_cash_takes_the_fee_at_the_start_and_the_refund_at_the_named_payout():
    runs = pd.DataFrame([{"start": T0, "m_start": 100, "passed": True, "decided": True, "pass_t": T0,
                          "m0": 102, "pay": np.array([0.0, 500.0, 0.0, 300.0, 200.0]), "died": False},
                         {"start": T0, "m_start": 100, "passed": False, "decided": True, "pass_t": -1}])
    c = F.cash_by_month(runs, "FTMO 2-Step")                  # refund at the 1st payout
    assert c.loc[100] == pytest.approx(-2 * 590.0)
    assert c.loc[103] == pytest.approx(500.0 + 590.0) and c.loc[105] == pytest.approx(300.0)
    c = F.cash_by_month(runs, "FundedNext 1-Step")            # refund at the 3rd payout
    assert c.loc[103] == pytest.approx(500.0) and c.loc[106] == pytest.approx(200.0 + 570.0)


def test_asia_wraps_midnight():
    h = np.array([21, 22, 23, 0, 6, 7, 12, 13, 20])
    assert F.in_session(h, ("Asia",)).tolist() == [False, True, True, True, True, False, False, False, False]
    # 21:00-22:00 UTC (the rollover hour) is in no session
    assert F.in_session(h, ("London", "New York")).tolist() == [False, False, False, False, False, True, True, True, True]


def test_the_decisions_are_the_ones_fixed():
    idx = pd.MultiIndex.from_tuples([(e, "FTMO 2-Step", 2.0, 1.0, k) for e in F.ERAS for k in ("gold", "placebo")])
    t = pd.DataFrame({"net per challenge $": [100, 50, 80, 20, 60, -10]}, index=idx)
    assert len(F.factory_verdict(t)) == 1
    t.loc[("2016-19", "FTMO 2-Step", 2.0, 1.0, "gold"), "net per challenge $"] = 10   # below placebo
    assert len(F.factory_verdict(t)) == 0
    tt = pd.DataFrame({"speed a year": [1.0, 2.0, 0.5, 1.0, 1.0, 1.5]},
                      index=pd.MultiIndex.from_tuples([(p, s) for p in F.TOD_PERIODS for s in ("all hours", "London")]))
    assert F.tod_verdict(tt)["ADOPT"]
    tt.loc[("judge 2024-26", "London"), "speed a year"] = 0.9
    assert not F.tod_verdict(tt)["ADOPT"]
