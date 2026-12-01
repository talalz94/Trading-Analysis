"""
THE CHALLENGE FACTORY -- buy challenges continuously, trade them at high risk, harvest the funded
ones, repeat; and the gold trade by time of day (2026-12-01)

The user, 1 Dec: "think and research in terms of probabilities, lets start many accounts and keep
taking accounts and do more risk, like if we have 20 accounts and 10 pass in a week and we get a
certain amount of return to be profitable and then we keep repeating like a factory ... try
different strategies commodities and combinations of TF, patterns, news, time of days etc".

A. THE FACTORY. Cash flows of a steady stream of $100K challenges:
   - each start pays the fee (and gets it back where the firm refunds it, at that payout);
   - a challenge trades the gold round-number trade (capped order, $0.20 + $0.10 a round trip) at
     risk rc a trade until it passes or fails (experiments/prop_firm._phase, unchanged);
   - a passed account trades at risk rf, is paid 80% of each server month's profit (the balance
     back to $100K), and lives until it hits a loss limit or 24 months pass;
   - starts every weekday, so K accounts a week = K/5 a day. ACCOUNTS STARTED ON THE SAME DAY WITH
     THE SAME TRADES AND RISK ARE THE SAME ACCOUNT TWICE: they pass and fail together. Only
     different start days (different trade sequences) spread the risk.
   PROGRAMS (rules read 1 Dec 2026, experiments/prop_firms_2026): FundingPips 1-Step FLEX (12% /
   12% / 3% daily; funded daily 2%; fee $666, no refund assumed), FTMO 2-Step (10% + 5% / 10% /
   5%; €540 ~ $590, refunded with the first payout), FundedNext 1-Step (10% / 6% / 3%; $570,
   refunded at the 3rd payout), FTMO 1-Step (10% / 10% trailing / 3%; fee assumed $590, none
   refunded). rc = 1, 1.5, 2, 2.5, 3, 4%; rf = 0.5, 1, 1.5% (a risk the daily limit cannot carry
   takes no trade: no single trade may be able to break a limit).
   THE PLACEBO: the same factory on the MADE-UP levels' trades (as many, the same costs): what the
   firms' payoff alone gives a trader with no edge.
   DECISION, fixed before any of it is measured: a factory setting is WORTH RUNNING only if its net
   cash (payouts + refunds - fees) per challenge is positive for challenges started 2006-15 AND
   2016-19 AND 2020 - Jun 2024, and above its placebo's in each. Reported for those: net per
   challenge, ROI on fees, the bankroll it needs (the deepest fall of its cumulative cash at 20
   challenges a week), its losing months, and how many of 20 a week pass.
B. TIME OF DAY: the gold trade only in one session or two (UTC hour of the touch): Asia 22-07,
   London 07-13, New York 13-21, and each pair. The one with the highest speed (trades a year x
   mean^2 / variance of R after costs) in 2006-15 is ADOPTED only if faster than all hours in
   2016 - Jun 2024 AND Jul 2024 - Nov 2026. Reported: R by hour and by weekday.
NOT RETESTED (docs/WHAT_WORKS.md): other markets (9 on 1m today: none pays), timeframes (1m is
where the trade is clean; on 5m and 1h the fill candle decides it), chart and candle patterns (no
direction), news (priced within a minute; no filter), the weekly trend and news leans.

    python -m experiments.prop_factory
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from numba import njit

from experiments import prop_firm as P

DAY_NS = 86400 * 10**9
PROGRAMS = {  # targets, daily, total, trailing, min_days, funded daily, fee $, refund at payout #
    "FundingPips 1-Step FLEX": ((0.12,), 0.03, 0.12, False, 0, 0.02, 666.0, 0),
    "FTMO 2-Step":             ((0.10, 0.05), 0.05, 0.10, False, 4, 0.05, 590.0, 1),
    "FundedNext 1-Step":       ((0.10,), 0.03, 0.06, False, 2, 0.03, 570.0, 3),
    "FTMO 1-Step":             ((0.10,), 0.03, 0.10, True, 0, 0.03, 590.0, 0),
}
RC = (1.0, 1.5, 2.0, 2.5, 3.0, 4.0)
RF = (0.5, 1.0, 1.5)
ACCOUNT = 100_000.0
FUNDED_MONTHS = 24
ERAS = {"2006-15": ("2006-01-01", "2015-12-31"), "2016-19": ("2016-01-01", "2019-12-31"),
        "2020-24": ("2020-01-01", "2024-06-30")}
PER_WEEK = 20


@njit(cache=True)
def _funded_life(t_in, t_out, r, day_in, day_out, month_out, t_start, t_stop, risk, daily,
                 total, trailing, split, buf, m0, n_months):
    """prop_firm._funded_pay with each month's payout kept by month (index = server month - m0)
    and the account's end: -> (pay[n_months], died)."""
    pay = np.zeros(n_months)
    n = len(t_in)
    i = 0
    while i < n and t_in[i] < t_start:
        i += 1
    bal, peak_eod, floor = 1.0, 1.0, 1.0 - total
    cur_day, day_start, cur_month = -1, 1.0, -1
    open_t = np.full(16, np.int64(-1))
    open_r = np.zeros(16)
    open_d = np.zeros(16, np.int64)
    open_m = np.zeros(16, np.int64)
    n_open = 0
    while True:
        nxt_in = t_in[i] if i < n else np.int64(2**62)
        k_ex = -1
        best = np.int64(2**62)
        for k in range(n_open):
            if open_t[k] < best:
                best = open_t[k]
                k_ex = k
        if k_ex >= 0 and best <= nxt_in and best <= t_stop:
            d = open_d[k_ex]
            mo = open_m[k_ex]
            if mo != cur_month:
                if cur_month >= 0 and bal > 1.0:
                    w = bal - 1.0
                    j = min(max(mo - m0, 0), n_months - 1)
                    pay[j] += split * w
                    bal = 1.0
                    day_start -= w
                    if trailing:
                        peak_eod = 1.0
                        floor = 1.0 - total
                cur_month = mo
            if d != cur_day:
                if cur_day >= 0 and bal > peak_eod:
                    peak_eod = bal
                if trailing:
                    floor = max(floor, min(1.0, peak_eod - total))
                cur_day = d
                day_start = bal
            bal += risk * open_r[k_ex]
            open_t[k_ex] = open_t[n_open - 1]
            open_r[k_ex] = open_r[n_open - 1]
            open_d[k_ex] = open_d[n_open - 1]
            open_m[k_ex] = open_m[n_open - 1]
            n_open -= 1
            if bal <= day_start - daily + 1e-12 or bal <= floor + 1e-12:
                return pay, True
            continue
        if i >= n or nxt_in > t_stop:
            if bal > 1.0 and cur_month >= 0:
                j = min(max(cur_month + 1 - m0, 0), n_months - 1)
                pay[j] += split * (bal - 1.0)
            return pay, False
        d = day_in[i]
        if d != cur_day:
            if cur_day >= 0 and bal > peak_eod:
                peak_eod = bal
            if trailing:
                floor = max(floor, min(1.0, peak_eod - total))
            cur_day = d
            day_start = bal
        worst = bal - risk * buf * (n_open + 1)
        if worst <= floor + 1e-12 and n_open == 0:
            return pay, True
        if n_open < 16 and worst > day_start - daily + 1e-12 and worst > floor + 1e-12:
            open_t[n_open] = t_out[i]
            open_r[n_open] = r[i]
            open_d[n_open] = day_out[i]
            open_m[n_open] = month_out[i]
            n_open += 1
        i += 1


def weekday_starts(t0: int, t1: int) -> np.ndarray:
    d = pd.date_range(pd.Timestamp(t0, tz="UTC").normalize(), pd.Timestamp(t1, tz="UTC"), freq="D")
    return d[d.dayofweek < 5].asi8


def run_starts(tr: pd.DataFrame, prog: str, rc: float, rf: float, starts: np.ndarray) -> pd.DataFrame:
    """One row per start: passed, the month index of the start, and the cash flow by month."""
    tg, daily, total, trail, days, fdaily, fee, refund_at = PROGRAMS[prog]
    t_in, t_out = tr["t_in"].to_numpy(np.int64), tr["t_out"].to_numpy(np.int64)
    r = tr["r"].to_numpy(float)
    d_in, d_out = P.server_day(t_in), P.server_day(t_out)
    m_out = P.server_month(t_out)
    rows = []
    ms = P.server_month(np.asarray(starts, np.int64))
    for s, m_start in zip(starts, ms):
        t, ok, decided = int(s), True, True
        for tgt in tg:
            res, _, t_end = P._phase(t_in, t_out, r, d_in, d_out, 0, t, 0, rc / 100, tgt, daily,
                                     total, trail, days)
            if res != 1:
                ok, decided = False, res != 0
                break
            t = int(t_end) + 1
        m_start = int(m_start)
        row = {"start": int(s), "m_start": m_start, "passed": ok, "decided": decided,
               "pass_t": t if ok else -1}
        if ok:
            m0 = int(P.server_month(np.array([t]))[0])
            pay, died = _funded_life(t_in, t_out, r, d_in, d_out, m_out, t,
                                     t + FUNDED_MONTHS * 30 * DAY_NS, rf / 100, fdaily, total, trail,
                                     P.SPLIT, P.SLIP_BUFFER, m0, FUNDED_MONTHS + 2)
            row.update(m0=m0, pay=pay * ACCOUNT, died=died)
        rows.append(row)
    return pd.DataFrame(rows)


def cash_by_month(runs: pd.DataFrame, prog: str) -> pd.Series:
    """The factory's cash per server month (one challenge a start): fees out, payouts and refunds in."""
    fee, refund_at = PROGRAMS[prog][6], PROGRAMS[prog][7]
    flows = {}
    for row in runs.itertuples():
        flows[row.m_start] = flows.get(row.m_start, 0.0) - fee
        if row.passed:
            k = 0
            for j, p in enumerate(row.pay):
                if p > 0:
                    k += 1
                    flows[row.m0 + j] = flows.get(row.m0 + j, 0.0) + p
                    if refund_at and k == refund_at:
                        flows[row.m0 + j] = flows.get(row.m0 + j, 0.0) + fee
    return pd.Series(flows).sort_index()


def summary(runs: pd.DataFrame, prog: str, per_week: int = PER_WEEK) -> dict:
    """Net per challenge, ROI on fees, pass %, and (at per_week challenges a week, 1/5 a weekday)
    monthly cash, losing months and the bankroll (the deepest fall of cumulative cash)."""
    runs = runs[runs["decided"]]
    if runs.empty:
        return {}
    fee, refund_at = PROGRAMS[prog][6], PROGRAMS[prog][7]
    paid = np.array([p.sum() if ok else 0.0 for p, ok in zip(runs.get("pay", [np.zeros(1)] * len(runs)),
                                                             runs["passed"])], float)
    refunds = np.array([fee if (ok and refund_at and (p > 0).sum() >= refund_at) else 0.0
                        for p, ok in zip(runs.get("pay", [np.zeros(1)] * len(runs)), runs["passed"])])
    net = paid + refunds - fee
    scale = per_week / 5.0
    cash = cash_by_month(runs, prog) * scale
    cum = cash.cumsum()
    pw = runs.assign(week=(runs["start"] // (7 * DAY_NS))).groupby("week")["passed"].sum() * scale
    return {"challenges": len(runs), "pass %": round(100 * runs["passed"].mean(), 1),
            "paid per pass $": round(float(paid[runs["passed"].to_numpy()].mean()), 0)
            if runs["passed"].any() else 0.0,
            "net per challenge $": round(float(net.mean()), 0),
            "ROI on fees %": round(100 * float(net.mean()) / fee, 0),
            f"cash a month at {per_week}/week $": round(float(cash.mean()), 0),
            "losing months %": round(100 * float((cash < 0).mean()), 0),
            "bankroll needed $": round(float(-min(0.0, cum.min())), 0),
            f"passes a week of {per_week}: mean": round(float(pw.mean()), 1),
            "weeks with none %": round(100 * float((pw == 0).mean()), 0)}


def factory_table(real: pd.DataFrame, plac: pd.DataFrame) -> pd.DataFrame:
    t0, t1 = int(real["t_in"].iloc[0]), int(real["t_in"].iloc[-1])
    rows = {}
    for era, (a, b) in ERAS.items():
        st = weekday_starts(max(t0, pd.Timestamp(a, tz="UTC").value), pd.Timestamp(b, tz="UTC").value)
        for prog in PROGRAMS:
            for rc in RC:
                for rf in RF:
                    for name, tr in (("gold", real), ("placebo", plac)):
                        s = summary(run_starts(tr, prog, rc, rf, st), prog)
                        if s:
                            rows[(era, prog, rc, rf, name)] = s
    return pd.DataFrame(rows).T


def factory_verdict(t: pd.DataFrame) -> pd.DataFrame:
    """Settings worth running: net per challenge > 0 and above the placebo in every era."""
    out = {}
    for (prog, rc, rf) in {(k[1], k[2], k[3]) for k in t.index}:
        ok, nets = True, {}
        for era in ERAS:
            try:
                g = t.loc[(era, prog, rc, rf, "gold"), "net per challenge $"]
                p = t.loc[(era, prog, rc, rf, "placebo"), "net per challenge $"]
            except KeyError:
                ok = False
                break
            nets[era] = (g, p)
            ok &= bool(g > 0 and g > p)
        if ok:
            out[(prog, rc, rf)] = {f"{e}: gold / placebo $": f"{g:.0f} / {p:.0f}"
                                   for e, (g, p) in nets.items()}
    return pd.DataFrame(out).T


# ═════════════════════════════════════════════════════════════════════════════════════════════
# B. TIME OF DAY
# ═════════════════════════════════════════════════════════════════════════════════════════════
SESSIONS = {"Asia": (22, 7), "London": (7, 13), "New York": (13, 21)}
TOD_PERIODS = {"choose 2006-15": ("2006-01-01", "2016-01-01"), "judge 2016-24": ("2016-01-01", "2024-07-01"),
               "judge 2024-26": ("2024-07-01", "2026-12-01")}


def in_session(hour: np.ndarray, names) -> np.ndarray:
    m = np.zeros(len(hour), bool)
    for nme in names:
        a, b = SESSIONS[nme]
        m |= ((hour >= a) | (hour < b)) if a > b else ((hour >= a) & (hour < b))
    return m


def tod_table(tr: pd.DataFrame) -> pd.DataFrame:
    """Speed a year per session subset and period (tr: t_in, r = R after costs)."""
    hour = pd.to_datetime(tr["t_in"], utc=True).dt.hour.to_numpy()
    subsets = [("all hours",)] + [(s,) for s in SESSIONS] + [("Asia", "London"), ("Asia", "New York"),
                                                             ("London", "New York")]
    rows = {}
    for per, (a, b) in TOD_PERIODS.items():
        yrs = (pd.Timestamp(b) - pd.Timestamp(a)).days / 365.25
        lo, hi = pd.Timestamp(a, tz="UTC").value, pd.Timestamp(b, tz="UTC").value
        span = (tr["t_in"] >= lo) & (tr["t_in"] < hi)
        for sub in subsets:
            keep = span & (True if sub == ("all hours",) else in_session(hour, sub))
            x = tr.loc[keep, "r"].to_numpy(float)
            sp = len(x) / yrs * x.mean() ** 2 / x.var(ddof=1) if len(x) > 2 else np.nan
            rows[(per, " + ".join(sub))] = {"trades": len(x), "R": round(float(x.mean()), 3),
                                            "speed a year": round(float(sp), 2)}
    return pd.DataFrame(rows).T


def tod_verdict(t: pd.DataFrame) -> dict:
    ch = t.loc["choose 2006-15"].drop(index="all hours")
    pick = ch["speed a year"].astype(float).idxmax()
    out = {"choice": pick}
    wins = []
    for per in ("judge 2016-24", "judge 2024-26"):
        a, b = t.loc[(per, pick), "speed a year"], t.loc[(per, "all hours"), "speed a year"]
        out[f"{per}: {pick} / all hours"] = f"{a:.2f} / {b:.2f}"
        wins.append(bool(a > b))
    out["ADOPT"] = bool(all(wins))
    return out


def run(verbose: bool = True) -> dict:
    real = _trades(False)
    plac = _trades(True)
    ft = factory_table(real, plac)
    ft.to_csv(P.OUT / "factory.csv")
    fv = factory_verdict(ft)
    tt = tod_table(real)
    tv = tod_verdict(tt)
    tt.to_csv(P.OUT / "time_of_day.csv")
    if verbose:
        with pd.option_context("display.width", 260, "display.max_columns", 30, "display.max_rows", 500):
            print(f"== A. worth running (net > 0 and above the placebo in every era)\n{fv.to_string()}")
            print(f"\n== B. time of day\n{tt.to_string()}\n{pd.Series(tv).to_string()}")
    return {"factory": ft, "worth": fv, "tod": tt, "tod verdict": tv}


def _trades(placebo: bool) -> pd.DataFrame:
    d = P._rn(0.10, placebo)
    d = d[np.isfinite(d["r"]) & (d["t_out"] >= d["t_in"])]
    return d.sort_values("t_in", kind="stable").reset_index(drop=True)


if __name__ == "__main__":
    run()
