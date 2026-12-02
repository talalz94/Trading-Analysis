"""
WHICH PROP FIRM, FOR A BOT ON A RENTED SERVER? -- every firm the user asked about, its rules read from
its own pages on 2 Dec 2026, and the gold trade run through each program's challenge AND its funded
account (2026-12-02).

The user: "have we tested all major reliable prop firms?" ... "yes check those firms now completely to
answer all out questions". Why it matters: the gold trade needs a program watching all day
(experiments/round_numbers_lab.py: once-a-day pending orders are 10-50x slower). FundingPips and Goat
Funded Trader ban VPS, so there the program must run on a machine at home. A firm that allows a
self-written program on a rented server would remove that.

THE FIRMS (official pages, 2 Dec 2026; $100K; prices with the codes on the pages that day):
  BOT + VPS ALLOWED
  - Blue Guardian (help.blueguardian.com, updated 23-30 Nov 2026): "Expert Advisors: allowed, if
    they're your own setup"; "VPNs and VPS are allowed" (not shared VPS). Funded: hold each trade 2+
    minutes; profit within 5 min of high-impact USD news removed; 30 days' inactivity breaches.
      2 Step Standard $347.25: 8% then 4%, 4% daily, 8% STATIC, 3 days of 0.5%; funded 85%, every
        14 days with 3 days of 0.5%; Guardian Shield closes all trades at 2% open loss.
      1 Step Standard $298.50: 9%, 4% daily, 6% TRAILING (closed balance, locks at the start), 3 days.
      1 Step Nano $240: 10%, 4% daily, 6% trailing, 50% consistency (not modelled in the challenge);
        funded every 7 days after 5 days of 0.5%, 50% consistency.
      2 Step Nano $179.25: 8% then 5%, 3% daily, 10% static; funded 50% consistency, at most $2,000
        a payout, every 14 days, 80%.
  - The Trading Pit (support.thetradingpit.com): EAs "Allowed, provided they don't copy signals...";
    "You may use a VPS to run your Expert Advisor". No new trade within 2 min of high-impact news on
    $100K accounts; 21 days without a trade breaches.
      Prime 2-Phase $513: 10% then 5%, 5% daily (balance), 10% static, 3 profitable days; earning 80%
        less a 1% fee, every 14 days, the fee back after the 3rd payout.
      Prime 1-Phase $474: 10%, 3% daily, 10% trailing on the end-of-day balance (locks at the start),
        3 days, 50% consistency, at most 1.5% risk a trade.
  - Audacity Capital (audacity.capital): "Personally developed Expert Advisors are permitted"; "the
    use of a VPS is permitted" (its FAQ also says EAs are not allowed: conflicting); each trade held
    2+ minutes; no trade within 3 min of high-impact news when funded.
      Ability Challenge $357: 10% (7.5% daily, 15% static), then 5% (5% daily, 10% static), 4 days
        each; live 5% daily, 10% static, every 14 days, 75% (85% above 10% profit), fee back with
        the first payout.
  - FTMO (1 Dec): EAs and VPS allowed. 2-Step $590: 10% then 5%, 5% daily, 10% static, 4 days;
    funded 80%, every 14 days, fee back with the first payout.
  - FundedNext (1 Dec): EAs and VPS only with paid add-ons (price not read, not counted).
      Stellar 2-Step $550: 8% then 5%, 5% daily, 10% static, 5 days; funded 80%, every 14 days, fee
        back with the 1st reward. Stellar 1-Step $570: 10%, 3% daily, 6% static, 2 days; funded 80%,
        every 7 days, fee back with the 3rd reward.
  BOT ALLOWED, VPS NOT CONFIRMED
  - FXIFY (fxify.com program pages: "EAs Allowed: Yes"; its FAQ: EAs on 1/2/3 phase only after
    support's pre-approval). 2-Phase Classic $356.85: 5% then 10% (as the page lists the phases), 4%
    daily (previous day's balance), 10% static, 4 days; funded 25% consistency, every 30 days (14
    with an add-on), the fee back with the first payout (75% split assumed: 90% with the add-on).
    2-Phase Pro $389.35: 4% then 8%, 4% daily, 8% static, 3 days; funded 80%, every 10 days.
  - E8 Markets: its EA / VPS articles refused our reader (HTTP 403): not run.
  BOT, BUT ONLY AT HOME (no VPS)
  - FundingPips 1-Step FLEX $666 (1 Dec): 12%, 3% daily, 12% static; funded 2% daily, 80% every 14
    days. THE BENCHMARK. Goat Funded Trader (instant accounts: prop_instant.py).
  - Topstep (futures): bots only through its API and "All trading activity must originate from your
    personal device"; no bots on its Live accounts. Gold futures, not testable on our spot data.
  NO BOTS: Maven ("EAs and automated trading are prohibited"), Apex ("Automation is strictly
    prohibited on all account types"), Take Profit Trader (third-party pages: bots not allowed on PRO;
    its own help center did not load). Lux: own EAs, but each trade's profit capped at 5% of the
    stage target ($500 on $100K) and MatchTrader only: not run.

THE TRADE: the gold capped trade (prop_firm._rn, $0.10 slip; prop_instant.trades with each trade's
best open profit), 2006 - Nov 2026. A challenge phase is prop_firm._phase (daily loss from the day's
starting balance; static or end-of-day trailing; minimum days as trading days). The funded account
here, _funded: the same guards (no trade whose stop x1.1 could reach a limit; risk below an
open-loss limit / 1.1), a payout at a day's end once `cycle` days have passed since the last (the
first: since the first funded trade), with no trade open, at least $100 of profit, the program's
profitable days (0.5%) and consistency (best day <= c x the period's profit); a static limit stays
at the start - total; a trailing one is carried and never reset, and a withdrawal leaves KEEP = 3%
above it; a payout cap leaves the rest in the account. Accounts bought every weekday; each lives 24
months from the purchase. NOT MODELLED: Blue Guardian's / Audacity's 2-minute minimum hold (12% of
the trades close within 2 minutes), the news windows (5.5% of trades open within 5 min of high-impact
US news), consistency during a challenge, the FundedNext EA add-on's price.

RISKS: challenge 1, 1.5, 2, 2.5%; funded 0.75, 1, 1.5% (capped at 1.5% where the firm caps risk).

DECISION, fixed before any of it is measured: each program's (challenge risk, funded risk) is the one
with the highest mean net per account (payouts + refund - fee) over 24 months for accounts bought
2006-15. THE BEST FIRM FOR A BOT ON A RENTED SERVER is the BOT + VPS program with the highest net
for accounts bought 2020 - Jun 2024 at that choice, provided its net is positive for 2016-19
purchases too. It MATCHES the FLEX route if its 2020-24 net is at least 80% of FLEX's and its
2016-19 net at least FLEX's.

RESULT (docs/WHAT_WORKS.md, "WHICH PROP FIRM FOR A BOT"): the best for a bot on a rented server is
AUDACITY CAPITAL's Ability Challenge (2.5% / 1.5%), but it does NOT match the FLEX route.
  - Per $100K bought 2020 - Jun 2024, 24 months: FundingPips FLEX (home machine only) 94% pass in
    5.0 months, +$14,508 ($605 a month); Audacity 75% in 5.7, +$10,534 ($439); FundedNext 2-Step
    +$10,130 ($422, plus its EA/VPS add-ons); The Trading Pit 2-Phase +$9,810 ($409); FTMO 2-Step
    +$9,700 ($404); FXIFY Classic +$9,013 ($376); Blue Guardian 2 Step Standard +$7,749 ($323).
    The one-steps with trailing or 6% limits trail them all ($60-302 a month).
  - Bought 2016-19: everything $45-62 a month (FLEX $59, Audacity $62); 2006-15: FLEX $436,
    Audacity $308, FundedNext $301, FTMO $276.
  - So a VPS costs ~25-35% of the income per account against FLEX on a machine at home, more than
    the server's ~$15 a month. Audacity's own pages conflict on EAs and ask for 2-minute holds.

    python -m experiments.prop_firms_bots
"""
from __future__ import annotations

from typing import Dict

import numpy as np
import pandas as pd
from numba import njit

from experiments import prop_firm as P
from experiments import prop_instant as I

DAY_NS = I.DAY_NS
MONTH_NS = I.MONTH_NS
MONTHS = 24
KEEP = 0.03
BUF = P.SLIP_BUFFER
ERAS = I.ERAS
RC = (1.0, 1.5, 2.0, 2.5)
RF = (0.75, 1.0, 1.5)
SIZE = 100_000.0
BOT_VPS, BOT_ONLY, HOME = "bot + VPS", "bot (VPS not confirmed)", "bot at home only"
# phases: (target, daily, total, trailing, min days); funded: daily, total, trail, floating (open
# loss limit), consistency, min_days, day_min, cycle (days), cap (of the account a payout), split,
# proc (fee on a payout), refund_at (payout number; 0 = never)
PROGRAMS: Dict[str, dict] = {
    "Blue Guardian 2 Step Standard": dict(
        fee=347.25, access=BOT_VPS, phases=((0.08, 0.04, 0.08, False, 3), (0.04, 0.04, 0.08, False, 3)),
        funded=dict(daily=0.04, total=0.08, trail=False, floating=0.02, consistency=0.0, min_days=3,
                    day_min=0.005, cycle=14, cap=0.0, split=0.85, proc=0.0, refund_at=0)),
    "Blue Guardian 1 Step Standard": dict(
        fee=298.50, access=BOT_VPS, phases=((0.09, 0.04, 0.06, True, 3),),
        funded=dict(daily=0.04, total=0.06, trail=True, floating=0.02, consistency=0.0, min_days=3,
                    day_min=0.005, cycle=14, cap=0.0, split=0.85, proc=0.0, refund_at=0)),
    "Blue Guardian 1 Step Nano": dict(
        fee=240.0, access=BOT_VPS, phases=((0.10, 0.04, 0.06, True, 0),),
        funded=dict(daily=0.04, total=0.06, trail=True, floating=0.0, consistency=0.5, min_days=5,
                    day_min=0.005, cycle=7, cap=0.0, split=0.85, proc=0.0, refund_at=0)),
    "Blue Guardian 2 Step Nano": dict(
        fee=179.25, access=BOT_VPS, phases=((0.08, 0.03, 0.10, False, 0), (0.05, 0.03, 0.10, False, 0)),
        funded=dict(daily=0.03, total=0.10, trail=False, floating=0.0, consistency=0.5, min_days=0,
                    day_min=0.0, cycle=14, cap=0.02, split=0.80, proc=0.0, refund_at=0)),
    "The Trading Pit Prime 2-Phase": dict(
        fee=513.0, access=BOT_VPS, phases=((0.10, 0.05, 0.10, False, 3), (0.05, 0.05, 0.10, False, 3)),
        funded=dict(daily=0.05, total=0.10, trail=False, floating=0.0, consistency=0.0, min_days=3,
                    day_min=0.005, cycle=14, cap=0.0, split=0.80, proc=0.01, refund_at=3)),
    "The Trading Pit Prime 1-Phase": dict(
        fee=474.0, access=BOT_VPS, risk_cap=1.5, phases=((0.10, 0.03, 0.10, True, 3),),
        funded=dict(daily=0.03, total=0.10, trail=True, floating=0.0, consistency=0.5, min_days=3,
                    day_min=0.0, cycle=14, cap=0.0, split=0.80, proc=0.01, refund_at=3)),
    "Audacity Ability Challenge": dict(
        fee=357.0, access=BOT_VPS, phases=((0.10, 0.075, 0.15, False, 4), (0.05, 0.05, 0.10, False, 4)),
        funded=dict(daily=0.05, total=0.10, trail=False, floating=0.0, consistency=0.0, min_days=0,
                    day_min=0.0, cycle=14, cap=0.0, split=0.75, proc=0.0, refund_at=1)),
    "FTMO 2-Step": dict(
        fee=590.0, access=BOT_VPS, phases=((0.10, 0.05, 0.10, False, 4), (0.05, 0.05, 0.10, False, 4)),
        funded=dict(daily=0.05, total=0.10, trail=False, floating=0.0, consistency=0.0, min_days=0,
                    day_min=0.0, cycle=14, cap=0.0, split=0.80, proc=0.0, refund_at=1)),
    "FundedNext Stellar 2-Step": dict(
        fee=550.0, access=BOT_VPS, phases=((0.08, 0.05, 0.10, False, 5), (0.05, 0.05, 0.10, False, 5)),
        funded=dict(daily=0.05, total=0.10, trail=False, floating=0.0, consistency=0.0, min_days=0,
                    day_min=0.0, cycle=14, cap=0.0, split=0.80, proc=0.0, refund_at=1)),
    "FundedNext Stellar 1-Step": dict(
        fee=570.0, access=BOT_VPS, phases=((0.10, 0.03, 0.06, False, 2),),
        funded=dict(daily=0.03, total=0.06, trail=False, floating=0.0, consistency=0.0, min_days=0,
                    day_min=0.0, cycle=7, cap=0.0, split=0.80, proc=0.0, refund_at=3)),
    "FXIFY 2-Phase Classic": dict(
        fee=356.85, access=BOT_ONLY, phases=((0.05, 0.04, 0.10, False, 4), (0.10, 0.04, 0.10, False, 4)),
        funded=dict(daily=0.04, total=0.10, trail=False, floating=0.0, consistency=0.25, min_days=0,
                    day_min=0.0, cycle=30, cap=0.0, split=0.75, proc=0.0, refund_at=1)),
    "FXIFY 2-Phase Pro": dict(
        fee=389.35, access=BOT_ONLY, phases=((0.04, 0.04, 0.08, False, 3), (0.08, 0.04, 0.08, False, 3)),
        funded=dict(daily=0.04, total=0.08, trail=False, floating=0.0, consistency=0.0, min_days=0,
                    day_min=0.0, cycle=10, cap=0.0, split=0.80, proc=0.0, refund_at=0)),
    "FundingPips 1-Step FLEX": dict(
        fee=666.0, access=HOME, phases=((0.12, 0.03, 0.12, False, 0),),
        funded=dict(daily=0.02, total=0.12, trail=False, floating=0.0, consistency=0.0, min_days=0,
                    day_min=0.0, cycle=14, cap=0.0, split=0.80, proc=0.0, refund_at=0)),
}
BENCHMARK = "FundingPips 1-Step FLEX"


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE FUNDED ACCOUNT
# ═════════════════════════════════════════════════════════════════════════════════════════════
@njit(cache=True)
def _funded(t_in, t_out, r, mfe, day_in, day_out, t_start, t_stop, q, daily, total, trail,
            floating, consistency, min_days, day_min, cycle_ns, cap, keep, buf, out_t, out_amt):
    """A funded account from t_start to t_stop at risk q (balances in starting balances). Writes each
    payout's time and amount (before the split). -> (payouts, end time, how: 0 ran to t_stop,
    1 breached, 2 stalled, 3 trades ran out)."""
    n = len(t_in)
    i = 0
    while i < n and t_in[i] < t_start:
        i += 1
    bal, floor, peak = 1.0, 1.0 - total, 1.0
    cyc_t, cyc_bal = np.int64(-1), 1.0
    cur_day, day_start, day_pnl = np.int64(-1), 1.0, 0.0
    pdays, max_day = 0, 0.0
    open_t = np.full(16, np.int64(-1))
    open_r = np.zeros(16)
    open_d = np.zeros(16, np.int64)
    n_open = 0
    npay = 0
    while True:
        nxt_in = t_in[i] if (i < n and t_in[i] <= t_stop) else np.int64(2**62)
        k_ex = -1
        best = np.int64(2**62)
        for k in range(n_open):
            if open_t[k] < best:
                best = open_t[k]
                k_ex = k
        if k_ex < 0 and nxt_in == np.int64(2**62):
            return npay, (t_stop if i < n else (t_in[n - 1] if n else t_start)), (0 if i < n else 3)
        is_exit = k_ex >= 0 and best <= nxt_in
        ev_t = best if is_exit else nxt_in
        d = open_d[k_ex] if is_exit else day_in[i]
        if d != cur_day:
            if cur_day >= 0:
                if day_min > 0 and day_pnl >= day_min - 1e-12:
                    pdays += 1
                elif day_min <= 0 and day_pnl != 0.0:
                    pdays += 1                             # a day traded
                if day_pnl > max_day:
                    max_day = day_pnl
            if cyc_t >= 0 and n_open == 0 and npay < len(out_t) and ev_t - cyc_t >= cycle_ns:
                avail = bal - 1.0
                if trail:
                    avail = min(avail, bal - floor - keep)
                period = bal - cyc_bal
                if (avail >= 0.001 - 1e-12 and pdays >= min_days
                        and (consistency <= 0 or max_day <= consistency * period + 1e-12)):
                    w = avail if cap <= 0 else min(avail, cap)
                    out_t[npay] = ev_t
                    out_amt[npay] = w
                    npay += 1
                    bal -= w
                    peak = bal
                    cyc_t, cyc_bal, pdays, max_day = ev_t, bal, 0, 0.0
            cur_day, day_start, day_pnl = d, bal, 0.0
        if is_exit:
            rr = open_r[k_ex]
            open_t[k_ex] = open_t[n_open - 1]
            open_r[k_ex] = open_r[n_open - 1]
            open_d[k_ex] = open_d[n_open - 1]
            n_open -= 1
            if floating > 0 and q * max(-rr, 0.0) >= floating - 1e-12:
                return npay, ev_t, 1
            bal += q * rr
            day_pnl += q * rr
            if trail:
                peak = max(peak, bal)
                floor = max(floor, min(1.0, peak - total))
            if (daily > 0 and bal <= day_start - daily + 1e-12) or bal <= floor + 1e-12:
                return npay, ev_t, 1
            continue
        if cyc_t < 0:
            cyc_t = ev_t
        worst = bal - buf * q * (n_open + 1)
        if worst <= floor + 1e-12 and n_open == 0:
            return npay, ev_t, 2
        ok = (n_open < 16 and worst > floor + 1e-12
              and (daily <= 0 or worst > day_start - daily + 1e-12)
              and (floating <= 0 or buf * q * (n_open + 1) < floating))
        if ok:
            open_t[n_open] = t_out[i]
            open_r[n_open] = r[i]
            open_d[n_open] = day_out[i]
            n_open += 1
        i += 1


# ═════════════════════════════════════════════════════════════════════════════════════════════
# ONE ACCOUNT: CHALLENGE, THEN FUNDED
# ═════════════════════════════════════════════════════════════════════════════════════════════
class Book:
    """The trades as arrays, with both clocks: the firm's server day (Prague) for the challenge,
    5 PM New York for the funded account."""

    def __init__(self, tr: pd.DataFrame):
        self.t_in = tr["t_in"].to_numpy(np.int64)
        self.t_out = tr["t_out"].to_numpy(np.int64)
        self.r = tr["r"].to_numpy(float)
        self.mfe = tr["mfe"].to_numpy(float) if "mfe" in tr else np.maximum(self.r, 0.0)
        self.pd_in, self.pd_out = P.server_day(self.t_in), P.server_day(self.t_out)
        self.ny_in, self.ny_out = I.ny_day(self.t_in), I.ny_day(self.t_out)


def challenge(b: Book, prog: str, rc: float, t0: int):
    """-> (passed?, decided?, the time it ended)."""
    t = int(t0)
    for target, daily, total, trailing, min_days in PROGRAMS[prog]["phases"]:
        res, _, t_end = P._phase(b.t_in, b.t_out, b.r, b.pd_in, b.pd_out, 0, t, 0, rc / 100, target,
                                 daily, total, trailing, min_days)
        if res != 1:
            return False, res != 0, int(t_end) if res == -1 else t
        t = int(t_end) + 1
    return True, True, t


def account(b: Book, prog: str, rc: float, rf: float, t0: int, months: int = MONTHS) -> dict:
    """One $100K account bought at t0: the challenge, then the funded account until t0 + months.
    Payouts to the trader by month since the purchase, the refund, how it ended."""
    p = PROGRAMS[prog]
    f = p["funded"]
    by = np.zeros(months)
    t_stop = int(t0) + months * MONTH_NS
    ok, decided, t = challenge(b, prog, rc, t0)
    if not ok or t >= t_stop:
        return {"by_month": by, "refund": 0.0, "first_month": np.nan,
                "how": 1 if (decided and not ok) else 0,
                "end_months": (t - int(t0)) / MONTH_NS, "passed": ok, "decided": decided}
    out_t, out_a = np.zeros(400, np.int64), np.zeros(400)
    n, end_t, how = _funded(b.t_in, b.t_out, b.r, b.mfe, b.ny_in, b.ny_out, np.int64(t),
                            np.int64(t_stop), rf / 100, f["daily"], f["total"], f["trail"],
                            f["floating"], f["consistency"], f["min_days"], f["day_min"],
                            np.int64(f["cycle"] * DAY_NS), f["cap"], KEEP, BUF, out_t, out_a)
    cash = out_a[:n] * SIZE * f["split"] * (1 - f["proc"])
    month = np.clip((out_t[:n] - int(t0)) // MONTH_NS, 0, months - 1).astype(int)
    np.add.at(by, month, cash)
    refund = p["fee"] if (f["refund_at"] and n >= f["refund_at"]) else 0.0
    return {"by_month": by, "refund": refund, "first_month": float(month[0]) if n else np.nan,
            "how": int(how), "end_months": (int(end_t) - int(t0)) / MONTH_NS, "passed": True,
            "decided": True, "pass_months": (t - int(t0)) / MONTH_NS}


def summary(rows: list, fee: float) -> dict:
    s = I.summary(rows, fee)
    dec = [r for r in rows if r["decided"]]
    s["challenges passed %"] = round(100 * np.mean([r["passed"] for r in dec]), 1) if dec else np.nan
    pm = [r["pass_months"] for r in rows if r.get("pass_months") is not None]
    s["months to pass (median)"] = round(float(np.median(pm)), 1) if pm else np.nan
    return s


def risks(prog: str):
    cap = PROGRAMS[prog].get("risk_cap")
    rcs = [x for x in RC if cap is None or x <= cap]
    rfs = [x for x in RF if cap is None or x <= cap]
    fl = PROGRAMS[prog]["funded"]["floating"]
    rfs = [x for x in rfs if fl <= 0 or BUF * x / 100 < fl]
    return [(a, c) for a in rcs for c in rfs]


def table(tr: pd.DataFrame) -> pd.DataFrame:
    b = Book(tr)
    rows = {}
    for era in ERAS:
        st = I.era_starts(tr, era)
        for prog in PROGRAMS:
            for rc, rf in risks(prog):
                runs = [account(b, prog, rc, rf, s) for s in st]
                rows[(era, prog, rc, rf)] = summary(runs, PROGRAMS[prog]["fee"])
    return pd.DataFrame(rows).T


def verdict(t: pd.DataFrame) -> pd.DataFrame:
    col = "net per account, 24 months $"
    chosen = {}
    for prog in PROGRAMS:
        x = t.xs(("2006-15", prog), level=(0, 1))[col].astype(float)
        chosen[prog] = x.idxmax()
    rows = {}
    for prog, (rc, rf) in chosen.items():
        rows[prog] = {"access": PROGRAMS[prog]["access"], "challenge / funded risk %": f"{rc:g} / {rf:g}",
                      **{f"{era} net $": float(t.loc[(era, prog, rc, rf), col]) for era in ERAS}}
    out = pd.DataFrame(rows).T
    flex = out.loc[BENCHMARK]
    vps = out[(out["access"] == BOT_VPS) & (out["2016-19 net $"] > 0)]
    best = vps["2020-24 net $"].astype(float).idxmax() if len(vps) else None
    out["BEST FOR A BOT ON A RENTED SERVER"] = [p == best for p in out.index]
    out["MATCHES FLEX"] = [(r["2020-24 net $"] >= 0.8 * flex["2020-24 net $"]
                            and r["2016-19 net $"] >= flex["2016-19 net $"])
                           for _, r in out.iterrows()]
    return out


def run(verbose: bool = True) -> dict:
    tr = I.trades()
    t = table(tr)
    v = verdict(t)
    t.to_csv(P.OUT / "bots_programs.csv")
    v.to_csv(P.OUT / "bots_verdict.csv")
    if verbose:
        with pd.option_context("display.width", 260, "display.max_columns", 30):
            print(t.to_string())
            print(v.to_string())
    return {"table": t, "verdict": v}


if __name__ == "__main__":
    run()
