"""
INSTANT FUNDING -- no challenge: is an account funded from day one a faster way to income with the
gold trade than passing a challenge first? (2026-12-02)

The user, 2 Dec: "also check 2 other prop firms, goatfunded and fundednext offers ... there is one
offer that lets you get instant funding, without any tests ... 7 months is still a long time to
wait and see if we will get anything in return and also so how much monthly income can we expect
per account?"

THE OFFERS -- the rules as each firm's own pages stated them on 2 Dec 2026, prices with the codes on
the pages that day:
  GFT = Goat Funded Trader (help.goatfundedtrader.com, model pages updated 24 Nov 2026):
  - Instant GOAT $100K, $408 (list $815): daily loss 3% below the balance at 5 PM New York; overall
    loss 6% below the highest balance OR EQUITY, moved up during the day as soon as it is reached,
    stopping at the starting balance, and set back to 6% below it after each payout (the balance
    goes back to $100K); the open trades' combined loss must never reach 2% of the starting
    balance; a payout needs 14 days since the first trade (or the last payout), 5 profitable days
    in the period (each >= 0.5% of the starting balance after costs), no day above 15% of the
    period's profit, and no open trade; 80% split, less a 3% processing fee on every payout; the
    fee back with the 4th payout.
  - Instant Premium $100K, $740 (list $1,480): as GOAT, but open loss 1% (accounts bought from
    2 Sep 2026) and NO consistency rule.
  - Instant HERO $100K, $328 (list $657): daily 3%, overall 5% trailing as GOAT, open loss 1%,
    6 profitable days, 15% consistency, 90% split (less 3%).
  - Not run: Instant Daily (at most $50K, 30 days, and a payout needs the biggest win at least the
    biggest loss since the last payout -- our wins are half our losses, so after one loss it can
    never pay); Instant PRO (no longer sold).
  - All GFT: only an EA you wrote yourself (proof of ownership on request); NO VPN / VPS / hosting
    from 6 Oct 2026; 30 days without a trade breaches; no hedging between accounts; the profit of
    trades within 5 min of a red-folder release capped at 3% of the account a release (never binds
    here: one win is under 1%).
  FN = FundedNext (fundednext.com/cfds/stellar-instant; help.fundednext.com "Stellar Instant
  Account"):
  - Stellar Instant: $2K-$20K and AT MOST $20K of Stellar Instant per person; $20K costs $359.99
    (list $599.99) plus the EA add-on (price not read, not counted); no daily loss limit; overall
    loss 6% below the highest BALANCE, stopping at the starting balance and NEVER set back: after a
    withdrawal the limit stays where it was, so the room above it shrinks; a reward on demand once
    the cycle has grown 5% (checked at the day's end) or 14 days into a cycle with >= 1% growth;
    70% split (80% from scale-up tier 3: not modelled); no refund; open risk <= 3%; profit inside
    5 min of high-impact news counted at 40% (5.5% of our trades open there: not modelled). VPN /
    VPS allowed.
    OUR PAYOUT POLICY there (fixed here): take the cycle's growth, but never so much that less than
    KEEP = 3% of the starting balance is left above the limit.

THE TRADE: the gold capped trade (experiments/prop_firm._rn with the $0.10 slip, as the factory),
Jan 2006 - Nov 2026, plus each trade's BEST OPEN PROFIT before it closed (mfe, in R after its
costs, from its 1m candles), because GFT trails its limit on equity during the day. A winner's is
its close; a loser's is capped below the target and counted even where its 1m candle cannot say
whether it came before the stop (the cautious side). Days run 5 PM to 5 PM New York. The bot's
guards as in every prop study here: no trade whose stop (x1.1) could reach the day's limit or the
overall limit; the risk kept below the open-loss limit / 1.1, and a loser whose own loss (a gap
through the stop included) reaches that limit breaches the account. A keep-alive trade after 29
quiet days is assumed (no profit or loss). Accounts are bought every weekday; each lives until it
breaches, stalls (no room left for one trade), or 24 months pass. Profit still in the account at
24 months is NOT counted.

RISKS: GFT GOAT 0.75 1 1.25 1.5 1.75% (open loss 2%); Premium and HERO 0.5 0.75 0.9% (1%); FN 0.5
1 1.5 2 2.5% (open risk 3%).

BENCHMARKS: FundingPips 1-Step FLEX (challenge 2%, funded 1% and 1.5%) and FTMO 2-Step (1.5% / 1%)
from experiments/prop_factory.run_starts on the same weekdays, their payouts counted only within 24
months of the purchase, as the instant accounts'.

DECISION, fixed before any of it is measured: each instant program's risk is the one with the
highest mean net per account (payouts + refund - fee) over 24 months for accounts bought 2006-15.
An instant program BEATS the FLEX route if that net beats FLEX 2% / 1%'s for accounts bought
2016-19 AND 2020 - Jun 2024. Reported for every program and risk: any payout within 12 months,
median months to the first payout, payouts in months 1-12 and 1-24, accounts lost within 12
months, net per account and per month over 24 months.

CORRECTION, after the run: GFT pays the FIRST TWO payouts at most 6% of the account (or $10,000)
and deducts the rest (help.goatfundedtrader.com/rewards.html); it was on the page and missed when the
rules above were written. Added (first_cap) and re-run: it cuts GFT's 2020-24 nets by a quarter to
a third (GOAT 1.25% $8,077 -> $6,056); the verdict is the same either way.

RESULT (docs/WHAT_WORKS.md, "INSTANT FUNDING"): NO instant program beats the FLEX route.
  - Per $100K account bought 2020 - Jun 2024, over 24 months (after fees, splits and refunds):
    FLEX 2% / 1.5% +$12,758 ($532 a month), FLEX 2% / 1% +$8,183 ($341); GFT GOAT 1.25% +$6,056
    ($252), GFT Premium 0.75% +$5,733 ($239), GFT HERO 0.75% +$4,885 ($204); FTMO 2-Step +$6,327;
    FundedNext Stellar Instant ($20K, the most it allows) +$350.
  - Faster money only by losing the account: GOAT at 1.25% pays a surviving account in ~4.5 months,
    but 72% of them are lost within a year; Premium at 0.75% loses 4% but first pays in ~8.5 months
    (a win of 0.375% is not a "profitable day": only days with two wins count).
  - 2016-19 purchases: everything near zero ($16-80 a month; the instant ones a little ahead).
  - Why: the trade earns ~0.6R a month; the instant rules (0.5% profitable days, 15% consistency,
    the 6% cap, 1-2% open-loss limits, 5-6% intraday trailing) suit large, quick winners.

    python -m experiments.prop_instant
"""
from __future__ import annotations

from typing import Dict

import numpy as np
import pandas as pd
from numba import njit

from experiments import prop_factory as F
from experiments import prop_firm as P

DAY_NS = 86400 * 10**9
MONTH_NS = int(30.4375 * DAY_NS)
MONTHS = 24
KEEP = 0.03
BUF = P.SLIP_BUFFER                                 # 1.1
ERAS = F.ERAS                                       # 2006-15 / 2016-19 / 2020 - Jun 2024
# name: account $, fee $, list fee $, daily, total, trail on equity, reset after payout, open-loss
# limit, consistency, profitable days, day minimum, cycle days, on-demand growth, minimum growth,
# split, processing fee, refund at payout #, risks %
PROGRAMS = {
    "GFT Instant GOAT": dict(size=100_000, fee=408, list_fee=815, daily=0.03, total=0.06,
                             trail_eq=True, reset=True, floating=0.02, consistency=0.15,
                             min_days=5, day_min=0.005, cycle=14, on_demand=0.0,
                             min_growth=0.001, split=0.80, proc=0.03, refund_at=4,
                             first_cap=0.06, risks=(0.75, 1.0, 1.25, 1.5, 1.75)),
    "GFT Instant Premium": dict(size=100_000, fee=740, list_fee=1480, daily=0.03, total=0.06,
                                trail_eq=True, reset=True, floating=0.01, consistency=0.0,
                                min_days=5, day_min=0.005, cycle=14, on_demand=0.0,
                                min_growth=0.001, split=0.80, proc=0.03, refund_at=4,
                                first_cap=0.06, risks=(0.5, 0.75, 0.9)),
    "GFT Instant HERO": dict(size=100_000, fee=328, list_fee=657, daily=0.03, total=0.05,
                             trail_eq=True, reset=True, floating=0.01, consistency=0.15,
                             min_days=6, day_min=0.005, cycle=14, on_demand=0.0,
                             min_growth=0.001, split=0.90, proc=0.03, refund_at=4,
                             first_cap=0.06, risks=(0.5, 0.75, 0.9)),
    "FN Stellar Instant": dict(size=20_000, fee=359.99, list_fee=599.99, daily=0.0, total=0.06,
                               trail_eq=False, reset=False, floating=0.0, consistency=0.0,
                               min_days=0, day_min=0.0, cycle=14, on_demand=0.05,
                               min_growth=0.01, split=0.70, proc=0.0, refund_at=0,
                               first_cap=0.0, risks=(0.5, 1.0, 1.5, 2.0, 2.5)),
}
# the challenge routes: (factory program, challenge risk %, funded risk %)
BENCH = {"FundingPips FLEX 2% / 1%": ("FundingPips 1-Step FLEX", 2.0, 1.0),
         "FundingPips FLEX 2% / 1.5%": ("FundingPips 1-Step FLEX", 2.0, 1.5),
         "FTMO 2-Step 1.5% / 1%": ("FTMO 2-Step", 1.5, 1.0)}


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE TRADES, WITH THEIR BEST OPEN PROFIT
# ═════════════════════════════════════════════════════════════════════════════════════════════
@njit(cache=True)
def _best_open(h, l, k, x, entry, side):
    """The best price move in the trade's favour over candles k..x (side +1 = came from above =
    a sell: entry - low; -1 = a buy: high - entry), in price."""
    out = np.zeros(len(k))
    for j in range(len(k)):
        b = 0.0
        for i in range(k[j], x[j] + 1):
            v = entry[j] - l[i] if side[j] > 0 else h[i] - entry[j]
            if v > b:
                b = v
        out[j] = b
    return out


def trades(slip: float = 0.10) -> pd.DataFrame:
    """[t_in, t_out, r, mfe] -- the rows of prop_firms_2026.trades() (prop_firm._rn: the headline
    reading, stop 0.3 back, real levels), with mfe = the best open profit in R after costs, capped
    below the target for a loser and equal to the close for a winner; sorted by entry."""
    from experiments import round_numbers_1m as G
    tr = pd.concat([pd.read_parquet(P.RES / "round_numbers" / "gold_1m" / "trades_old.parquet"),
                    pd.read_parquet(P.RES / "round_numbers" / "gold_1m" / "trades.parquet")])
    tr = tr[(tr["rule"] == G.HEADLINE) & (tr["back"] == 0.3) & tr["own"] & (tr["market"] == "Gold")
            & tr["base"].isin(["1m old", "1m"]) & (tr["grid"] == 0)]
    parts = []
    for b, x in tr.groupby("base"):
        df = G.load("Gold", b)
        t = df["open_time"].astype("int64").to_numpy()
        h, l = df["high"].to_numpy(float), df["low"].to_numpy(float)
        k, xx = x["k"].to_numpy(np.int64), x["x"].to_numpy(np.int64)
        risk = x["risk"].to_numpy(float)
        fav = _best_open(h, l, k, xx, x["entry"].to_numpy(float), x["side"].to_numpy(np.int64))
        run_r = x["run"].to_numpy(float) / x["back"].to_numpy(float)       # the target in R: 0.5
        cost = x["cost_r"].to_numpy(float) + slip / risk
        r = x["r"].to_numpy(float) - cost
        mfe = np.minimum(fav / risk, run_r - 1e-9) - cost
        mfe = np.where(x["r"].to_numpy(float) >= run_r - 1e-9, r, np.maximum(mfe, r))
        parts.append(pd.DataFrame({"t_in": t[k] + P.MIN_NS, "t_out": t[xx] + P.MIN_NS, "r": r,
                                   "mfe": np.maximum(mfe, r)}))
    d = pd.concat(parts, ignore_index=True)
    d = d[np.isfinite(d["r"]) & (d["t_out"] >= d["t_in"])]
    return d.sort_values("t_in", kind="stable").reset_index(drop=True)


def ny_day(t) -> np.ndarray:
    """The trading day of each time: 5 PM to 5 PM New York (a day starting Monday 5 PM is
    Tuesday's)."""
    loc = pd.DatetimeIndex(pd.to_datetime(np.asarray(t, np.int64), utc=True)).tz_convert(
        "America/New_York")
    shifted = loc.tz_localize(None) + pd.Timedelta(hours=7)
    return (shifted.normalize().asi8 // DAY_NS).astype(np.int64)


# ═════════════════════════════════════════════════════════════════════════════════════════════
# ONE INSTANT ACCOUNT
# ═════════════════════════════════════════════════════════════════════════════════════════════
@njit(cache=True)
def _life(t_in, t_out, r, mfe, day_in, day_out, t_start, t_stop, q, daily, total, trail_eq,
          reset, floating, consistency, min_days, day_min, cycle_ns, on_demand, min_growth,
          keep, buf, out_t, out_amt):
    """One instant account bought at t_start, traded at risk q until t_stop. Balances are in
    starting balances. Writes each payout's time and the profit withdrawn (before the split) to
    out_t / out_amt. -> (payouts, end time, how, balance): how 0 = ran to t_stop, 1 = breached,
    2 = stalled (no room for one trade), 3 = the trades ran out."""
    n = len(t_in)
    i = 0
    while i < n and t_in[i] < t_start:
        i += 1
    bal, floor, gap, peak = 1.0, 1.0 - total, total, 1.0
    cyc_t, cyc_bal = np.int64(-1), 1.0
    cur_day, day_start, day_pnl = np.int64(-1), 1.0, 0.0
    pdays, max_day = 0, 0.0
    open_t = np.full(16, np.int64(-1))
    open_r = np.zeros(16)
    open_m = np.zeros(16)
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
            return npay, (t_stop if i < n else (t_in[n - 1] if n else t_start)), (0 if i < n else 3), bal
        is_exit = k_ex >= 0 and best <= nxt_in
        ev_t = best if is_exit else nxt_in
        d = open_d[k_ex] if is_exit else day_in[i]
        if d != cur_day:
            # the day that ended: was it a profitable day, the period's best
            if cur_day >= 0:
                if day_pnl >= day_min - 1e-12 and day_min > 0:
                    pdays += 1
                if day_pnl > max_day:
                    max_day = day_pnl
            # a payout at the day's end (no open trade)
            if cyc_t >= 0 and n_open == 0 and npay < len(out_t):
                if reset:
                    prof = bal - 1.0
                    if (ev_t - cyc_t >= cycle_ns and prof >= min_growth and pdays >= min_days
                            and (consistency <= 0 or max_day <= consistency * prof + 1e-12)):
                        out_t[npay] = ev_t
                        out_amt[npay] = prof
                        npay += 1
                        bal, floor, peak = 1.0, 1.0 - total, 1.0
                        cyc_t, pdays, max_day = ev_t, 0, 0.0
                else:
                    grow = bal - cyc_bal
                    if grow >= on_demand - 1e-12 and on_demand > 0 or (
                            ev_t - cyc_t >= cycle_ns and grow >= min_growth - 1e-12):
                        w = min(grow, bal - (floor + keep))
                        if w > 1e-9:
                            out_t[npay] = ev_t
                            out_amt[npay] = w
                            npay += 1
                            bal -= w
                            cyc_bal, gap, peak, cyc_t = bal, bal - floor, bal, ev_t
            cur_day, day_start, day_pnl = d, bal, 0.0
        if is_exit:
            rr, mm = open_r[k_ex], open_m[k_ex]
            open_t[k_ex] = open_t[n_open - 1]
            open_r[k_ex] = open_r[n_open - 1]
            open_m[k_ex] = open_m[n_open - 1]
            open_d[k_ex] = open_d[n_open - 1]
            n_open -= 1
            if floating > 0 and q * max(-rr, 0.0) >= floating - 1e-12:
                return npay, ev_t, 1, bal + q * rr
            if trail_eq:                                  # the equity high while it was open
                peak = max(peak, bal + q * max(mm, 0.0))
                floor = max(floor, min(1.0, peak - gap))
            bal += q * rr
            day_pnl += q * rr
            peak = max(peak, bal)
            floor = max(floor, min(1.0, peak - gap))
            if (daily > 0 and bal <= day_start - daily + 1e-12) or bal <= floor + 1e-12:
                return npay, ev_t, 1, bal
            continue
        # an entry
        if cyc_t < 0:
            cyc_t = ev_t                                   # the cycle starts at the first trade
        worst = bal - buf * q * (n_open + 1)
        if worst <= floor + 1e-12 and n_open == 0:
            return npay, ev_t, 2, bal
        ok = (n_open < 16 and worst > floor + 1e-12
              and (daily <= 0 or worst > day_start - daily + 1e-12)
              and (floating <= 0 or buf * q * (n_open + 1) < floating))
        if ok:
            open_t[n_open] = t_out[i]
            open_r[n_open] = r[i]
            open_m[n_open] = mfe[i]
            open_d[n_open] = day_out[i]
            n_open += 1
        i += 1


def life(tr: pd.DataFrame, prog: str, risk_pct: float, t_start: int, months: int = MONTHS,
         days=None) -> dict:
    """One account: its payouts to the trader by month since the purchase (after the split and
    the processing fee), the refund, how it ended and when."""
    p = PROGRAMS[prog]
    t_in, t_out = tr["t_in"].to_numpy(np.int64), tr["t_out"].to_numpy(np.int64)
    d_in, d_out = days if days is not None else (ny_day(t_in), ny_day(t_out))
    out_t = np.zeros(400, np.int64)
    out_a = np.zeros(400)
    t_stop = int(t_start) + months * MONTH_NS
    n, end_t, how, _ = _life(t_in, t_out, tr["r"].to_numpy(float), tr["mfe"].to_numpy(float),
                          d_in, d_out, np.int64(t_start), np.int64(t_stop), risk_pct / 100,
                          p["daily"], p["total"], p["trail_eq"], p["reset"], p["floating"],
                          p["consistency"], p["min_days"], p["day_min"],
                          np.int64(p["cycle"] * DAY_NS), p["on_demand"], p["min_growth"], KEEP,
                          BUF, out_t, out_a)
    amt = out_a[:n].copy()
    if p.get("first_cap"):                           # GFT: the first two payouts at most 6%,
        amt[:2] = np.minimum(amt[:2], p["first_cap"])  # the rest deducted (CORRECTION, see top)
    cash = amt * p["size"] * p["split"] * (1 - p["proc"])
    month = ((out_t[:n] - int(t_start)) // MONTH_NS).astype(int)
    by_month = np.zeros(months)
    np.add.at(by_month, np.clip(month, 0, months - 1), cash)
    refund = p["fee"] if (p["refund_at"] and n >= p["refund_at"]) else 0.0
    return {"payouts": n, "by_month": by_month, "refund": refund, "how": int(how),
            "end_months": (int(end_t) - int(t_start)) / MONTH_NS,
            "first_month": float(month[0]) if n else np.nan}


# ═════════════════════════════════════════════════════════════════════════════════════════════
# MANY ACCOUNTS
# ═════════════════════════════════════════════════════════════════════════════════════════════
def era_starts(tr: pd.DataFrame, era: str) -> np.ndarray:
    a, b = ERAS[era]
    t0 = int(tr["t_in"].iloc[0])
    return F.weekday_starts(max(t0, pd.Timestamp(a, tz="UTC").value), pd.Timestamp(b, tz="UTC").value)


def summary(rows: list, fee: float, months: int = MONTHS) -> dict:
    """Per account: payouts within 12 / 24 months, net (payouts + refund - fee), when it first
    paid, how often it was lost within 12 months."""
    if not rows:
        return {}
    pay = np.array([r["by_month"] for r in rows])
    refund = np.array([r["refund"] for r in rows])
    first = np.array([r["first_month"] for r in rows])
    lost12 = np.array([r["how"] in (1, 2) and r["end_months"] < 12 for r in rows])
    net = pay.sum(axis=1) + refund - fee
    paid = np.isfinite(first)
    return {"accounts": len(rows),
            "any payout in 12 months %": round(100 * float(np.mean(paid & (first < 12))), 1),
            "months to first payout (median of those paid)":
                round(float(np.median(first[paid])) + 0.5, 1) if paid.any() else np.nan,
            "paid in months 1-12 $": round(float(pay[:, :12].sum(axis=1).mean()), 0),
            "paid in months 1-24 $": round(float(pay.sum(axis=1).mean()), 0),
            "lost within 12 months %": round(100 * float(lost12.mean()), 1),
            "net per account, 24 months $": round(float(net.mean()), 0),
            "net a month $": round(float(net.mean()) / months, 0)}


def program_table(tr: pd.DataFrame) -> pd.DataFrame:
    days = (ny_day(tr["t_in"].to_numpy(np.int64)), ny_day(tr["t_out"].to_numpy(np.int64)))
    rows = {}
    for era in ERAS:
        st = era_starts(tr, era)
        for prog, p in PROGRAMS.items():
            for q in p["risks"]:
                runs = [life(tr, prog, q, s, days=days) for s in st]
                rows[(era, prog, q)] = summary(runs, p["fee"])
    return pd.DataFrame(rows).T


def bench_rows(tr: pd.DataFrame, name: str, starts: np.ndarray, months: int = MONTHS) -> list:
    """A challenge route's accounts in the same form: payouts by month since the purchase, counted
    only within `months` of it."""
    prog, rc, rf = BENCH[name]
    runs = F.run_starts(tr, prog, rc, rf, starts)
    refund_at = F.PROGRAMS[prog][7]
    fee = F.PROGRAMS[prog][6]
    out = []
    for row in runs.itertuples():
        by = np.zeros(months)
        n_paid = 0
        refund = 0.0
        first = np.nan
        if row.passed:
            for j, v in enumerate(row.pay):
                if v <= 0:
                    continue
                off = int(row.m0 + j - row.m_start)
                if off >= months:
                    break
                by[max(off, 0)] += v
                n_paid += 1
                if np.isnan(first):
                    first = float(max(off, 0))
                if refund_at and n_paid == refund_at:
                    refund = fee
        lost = (not row.passed) and row.decided
        end_m = ((row.pass_t if row.passed else row.start) - row.start) / MONTH_NS
        out.append({"by_month": by, "refund": refund, "first_month": first,
                    "how": 1 if lost else 0, "end_months": end_m if not lost else 0.0})
    return out


def bench_table(tr: pd.DataFrame) -> pd.DataFrame:
    rows = {}
    for era in ERAS:
        st = era_starts(tr, era)
        for name, (prog, _, _) in BENCH.items():
            rows[(era, name)] = summary(bench_rows(tr, name, st), F.PROGRAMS[prog][6])
    return pd.DataFrame(rows).T


def verdict(t: pd.DataFrame, b: pd.DataFrame) -> pd.DataFrame:
    """Each instant program at the risk chosen on 2006-15 purchases, against FLEX 2% / 1%."""
    col = "net per account, 24 months $"
    flex = "FundingPips FLEX 2% / 1%"
    out = {}
    for prog in PROGRAMS:
        x = t.xs(("2006-15", prog), level=(0, 1))[col].astype(float)
        q = float(x.idxmax())
        res = {"risk chosen %": q}
        ok = True
        for era in ("2016-19", "2020-24"):
            mine = float(t.loc[(era, prog, q), col])
            theirs = float(b.loc[(era, flex), col])
            res[f"{era}: instant / FLEX $"] = f"{mine:.0f} / {theirs:.0f}"
            ok &= mine > theirs
        res["BEATS FLEX"] = ok
        out[prog] = res
    return pd.DataFrame(out).T


def run(verbose: bool = True) -> Dict[str, pd.DataFrame]:
    tr = trades()
    t = program_table(tr)
    b = bench_table(tr)
    v = verdict(t, b)
    t.to_csv(P.OUT / "instant.csv")
    b.to_csv(P.OUT / "instant_bench.csv")
    if verbose:
        with pd.option_context("display.width", 250, "display.max_columns", 20):
            print(t.to_string())
            print(b.to_string())
            print(v.to_string())
    return {"programs": t, "bench": b, "verdict": v}


if __name__ == "__main__":
    run()
