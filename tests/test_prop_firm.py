"""experiments/prop_firm.py: the challenge rules, on hand-built trade lists."""
import numpy as np
import pandas as pd
import pytest

from experiments import prop_firm as P

DAY = P.DAY_NS
H = 3600 * 10**9


def ts(s):
    return pd.Timestamp(s, tz="UTC").value


def trades(rows):
    """(entry 'YYYY-mm-dd HH:MM', hours held, R)."""
    t_in = np.array([ts(a) for a, _, _ in rows], np.int64)
    t_out = t_in + np.array([int(h * H) for _, h, _ in rows], np.int64)
    return pd.DataFrame({"t_in": t_in, "t_out": t_out, "r": [r for _, _, r in rows]})


def phase(tr, risk_pct, template="TWO_STEP", target=0.10, start="2024-01-01", limit_days=0):
    rules = P.TEMPLATES[template]
    t_in, t_out = tr["t_in"].to_numpy(np.int64), tr["t_out"].to_numpy(np.int64)
    s = ts(start)
    stop = s + limit_days * DAY if limit_days else 0
    return P._phase(t_in, t_out, tr["r"].to_numpy(float), P.server_day(t_in), P.server_day(t_out),
                    0, s, stop, risk_pct / 100, target, rules["daily"], rules["total"],
                    rules["trailing"], rules["min_days"])


def weekdays(n, start="2024-01-02", hour=10, r=1.0, held=1.0):
    days = pd.bdate_range(start, periods=n)
    return [(f"{d:%Y-%m-%d} {hour:02d}:00", held, r) for d in days]


def test_the_server_day_is_prague_midnight_to_midnight_through_its_clock_change():
    d = P.server_day([ts("2024-03-30 22:30"), ts("2024-03-30 23:30"), ts("2024-03-31 21:30"),
                      ts("2024-03-31 22:30")])
    assert d[0] == d[1] - 1 == d[2] - 1 == d[3] - 2     # CET 23:30 / 00:30; CEST 23:30 / 00:30


def test_a_phase_passes_at_the_target_once_four_days_have_been_traded():
    res, _, t_end = phase(trades(weekdays(12)), 1.0)          # +1% a day
    assert res == 1 and t_end == ts("2024-01-15 11:00")       # the 10th win, the 10th day
    burst = trades([("2024-01-02 10:00", 0.5, 1.0)] * 1 + [(f"2024-01-02 {10 + k}:30", 0.5, 1.0)
                                                          for k in range(9)]
                   + weekdays(5, start="2024-01-03"))
    res, _, t_end = phase(burst, 1.0)                         # +10% on day one: not yet 4 days
    assert res == 1 and t_end == ts("2024-01-05 11:00")       # passes on the 4th day traded


def test_a_day_s_loss_from_its_starting_balance_fails_and_the_skip_rule_prevents_most():
    gap = trades(weekdays(3, r=1.0) + [("2024-01-05 10:00", 1.0, -3.0)])
    assert phase(gap, 2.0)[0] == -1                           # a -3R gap at 2%: -6% in a day
    assert phase(gap, 1.0)[0] == 0                            # at 1%: -3%, survives, undecided
    # two -1R losses at 2% (-4%): the third would risk 2.2% more, past -5%, so it is not taken
    day = trades([("2024-01-02 10:00", 0.5, -1.0), ("2024-01-02 11:00", 0.5, -1.0),
                  ("2024-01-02 12:00", 0.5, -1.0)] + weekdays(30, start="2024-01-03"))
    res, _, t_end = phase(day, 2.0)
    assert res == 1                                           # never broke a limit
    assert t_end == ts("2024-01-11 11:00")                    # -4%, then 7 wins of +2%


def test_the_total_floor_and_the_one_step_trailing_floor():
    # four -2% days: 0.92; a full 2% trade no longer fits above 0.90 and nothing is open, so the
    # account can never trade at its size again: failed, not left waiting as "undecided"
    down = trades(weekdays(4, r=-1.0) + weekdays(10, start="2024-01-08", r=1.0))
    res, _, t_end = phase(down, 2.0)
    assert res == -1 and t_end == ts("2024-01-08 10:00")
    gap = trades(weekdays(4, r=-1.0) + [("2024-01-08 10:00", 1.0, -3.0)])
    assert phase(gap, 1.5)[0] == -1                           # 0.94 -> 0.895: under the floor
    soft = trades(weekdays(4, r=-1.0) + [("2024-01-08 10:00", 1.0, -2.0)])
    assert phase(soft, 1.5)[0] == 0                           # 0.94 -> 0.91: still above it
    # ONE_STEP: the floor trails the best end-of-day balance by 6%, stopping at the start
    up = trades(weekdays(4, r=1.0) + [("2024-01-08 10:00", 1.0, -1.0),
                                      ("2024-01-08 12:00", 1.0, -1.0),
                                      ("2024-01-08 14:00", 1.0, -1.0)])
    assert phase(up, 1.0, template="ONE_STEP")[0] == 0        # the 3rd would pass the 3% day
    slide = trades(weekdays(5, r=1.0) + weekdays(6, start="2024-01-09", r=-1.0))
    assert phase(slide, 1.0, template="TWO_STEP")[0] == 0     # 1.05 -> 0.99: a fixed 0.90 floor
    assert phase(slide, 1.0, template="ONE_STEP")[0] == -1    # the floor trailed up to 0.99


def test_a_deadline_fails_a_phase_and_a_late_exit_does_not_count():
    slow = trades(weekdays(30, r=0.3))
    assert phase(slow, 1.0, limit_days=30)[0] == -1           # +0.3% a day: not in 30 days
    late = trades([("2024-01-02 10:00", 1.0, 1.0), ("2024-01-03 10:00", 1.0, 1.0),
                   ("2024-01-04 10:00", 1.0, 1.0), ("2024-01-30 10:00", 72.0, 8.0)])
    assert phase(late, 1.0, limit_days=30)[0] == -1           # its exit lands after day 30
    assert phase(late, 1.0)[0] == 1                           # without a deadline it passes


def test_two_phases_run_in_turn_and_a_funded_year_pays_monthly():
    tr = trades(weekdays(160, r=1.0))
    runs = P.simulate(tr, "TWO_STEP", 0, 1.0, starts=np.array([ts("2024-01-01")]))
    row = runs.iloc[0]
    assert row["phase1"] == 1 and row["phase2"] == 1 and row["passed"]
    assert row["phase1_days"] == pytest.approx((ts("2024-01-15 11:00") - ts("2024-01-01")) / DAY)
    # phase 2 starts with the next trade: +5% after 5 more days
    assert row["days_to_pass"] == pytest.approx((ts("2024-01-22 11:00") + 1 - ts("2024-01-01"))
                                                / DAY, abs=1e-6)
    assert not row["decided"]                                 # 160 weekdays: no funded year
    paid, kept = P._funded_pay(tr["t_in"].to_numpy(np.int64), tr["t_out"].to_numpy(np.int64),
                               tr["r"].to_numpy(float), P.server_day(tr["t_in"]),
                               P.server_day(tr["t_out"]), P.server_month(tr["t_out"]), 0,
                               ts("2024-02-01"), ts("2024-04-01"), 0.01, 0.05, 0.10, False)
    assert kept and paid == pytest.approx(0.8 * (21 + 21) * 0.01)   # Feb + Mar, 80% each


def test_ev_counts_the_fee_and_its_refund_over_decided_runs():
    runs = pd.DataFrame({"start": [1, 2, 3, 4], "decided": [True, True, True, False],
                         "phase1": [1, -1, 1, 0], "phase1_days": [10, np.nan, 20, np.nan],
                         "passed": [True, False, True, False],
                         "days_to_pass": [30.0, np.nan, 60.0, np.nan],
                         "paid": [0.05, 0.0, 0.0, 0.0], "kept": [True, False, False, False]})
    s = P.summarise(runs)
    assert s["starts"] == 3 and s["undecided"] == 1
    assert s["pass all %"] == pytest.approx(66.7, abs=0.05)
    want = (-P.FEE + 0.05 + P.FEE) + (-P.FEE) + (-P.FEE)       # the refund only with a payout
    assert s["EV per attempt %"] == pytest.approx(round(100 * want / 3, 2))


def test_the_trailing_floor_trails_whichever_event_starts_the_day():
    # a trade every evening, held overnight: from the second, each server day begins with an
    # EXIT (a weekend would hand the day to an entry, which updates the floor its own way)
    days = pd.date_range("2024-01-02", periods=11, freq="D")
    slide = trades([(f"{d:%Y-%m-%d} 21:00", 8.0, 1.0 if k < 5 else -1.0)
                    for k, d in enumerate(days)])
    assert phase(slide, 1.0, template="ONE_STEP")[0] == -1    # peak 1.05: floor 0.99
    assert phase(slide, 1.0, template="TWO_STEP")[0] == 0


def test_room_sizing_bets_a_share_of_the_room_and_never_reaches_the_floor():
    import numpy as np
    from experiments import prop_firm as P
    day = 86400 * 10**9
    t_in = np.arange(1, 21, dtype=np.int64) * day
    t_out = t_in + 3600 * 10**9
    d_in = (t_in // day).astype(np.int64)
    # two wins at f = 0.2: 0.2 x 0.10 = 2%, then 0.2 x 0.12 = 2.4% -> +4.4% passes a 4% target
    r = np.ones(20)
    res, _, t_end = P._phase(t_in, t_out, r, d_in, d_in, 0, 0, 0, 0.01, 0.04, 0.05, 0.10, False, 0, 0.2)
    assert res == 1 and t_end == t_out[1]
    # with the fixed 1% bet the same target takes four wins
    res, _, t_end = P._phase(t_in, t_out, r, d_in, d_in, 0, 0, 0, 0.01, 0.04, 0.05, 0.10, False, 0)
    assert res == 1 and t_end == t_out[3]
    # twenty losses: each bet 20% of what is left above the floor -- never failed, still open
    res, _, _ = P._phase(t_in, t_out, -r, d_in, d_in, 0, 0, 0, 0.01, 0.04, 0.05, 0.10, False, 0, 0.2)
    assert res == 0
