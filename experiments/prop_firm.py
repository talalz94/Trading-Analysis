"""
THE BEST PROP-FIRM STRATEGY (2026-11-30)

The user: "after that automatically work on the best prop firm trading strategy". A prop firm's
challenge is a different game from trading your own money: a profit target to reach BEFORE a
daily-loss limit or a total-loss limit is touched, then a funded account paying a share of the
profit until a limit is touched. So the question here is not only "which strategy makes money" but
"which strategy, at which size, passes most often and pays most per challenge fee", measured on
the strategies this project has found anything in, with their real trades replayed from every
week of their history.

EVERYTHING BELOW WAS FIXED BEFORE ANY OF IT WAS MEASURED: the commit that adds this file runs
nothing on real trades (its tests use hand-built trades). The results come in a later commit.

THE RULES SIMULATED (common templates, not any one firm's contract -- check your firm's own):
  TWO_STEP   phase 1: +10% target; phase 2: +5%; daily loss 5% of the starting balance, counted
             from the day's starting balance (the day in Prague time, the usual server clock);
             total loss 10% of the starting balance (a fixed floor); at least 4 trading days a
             phase; no time limit. Funded: the same loss limits, 80% of each month's profit paid
             and the balance reset to the start (a withdrawal is not a day's loss; a trailing
             floor starts again from the reset balance).
  ONE_STEP   one phase: +10%; daily loss 3%; total loss 6% TRAILING the highest end-of-day
             balance, locked once it reaches the starting balance; at least 4 trading days.
             Funded as TWO_STEP but with these limits.
  Each also with a 30-DAY LIMIT per phase (the old style), to show what speed is worth.
  The fee: 0.55% of the account (about the usual for a 100k challenge), refunded with the first
  payout. EV per attempt = -fee + what the funded account pays in its first 12 months (+ the refund
  when it paid anything), averaged over every start.

THE TRADER'S OWN RULES (fixed):
  - risk per trade = r% of the STARTING balance, r in 0.25 / 0.5 / 0.75 / 1 / 1.5 / 2;
  - a trade is not opened if all open trades and it hitting their stops (x1.1, for slippage)
    would touch the day's limit or the total-loss floor -- so a limit is touched only by a loss
    beyond its stop (a gap), as in real trading;
  - a trade's result is booked at its exit; open trades' floating losses are not modelled beyond
    that rule;
  - a trade that does not fit above the total-loss floor while nothing is open ends the account
    as FAILED: it could never trade at its size again (left waiting, such a run would read as
    undecided and drop out of the results).

THE STRATEGIES (the saved trades, nothing re-run):
  RN      the gold round-number run past (experiments/round_numbers_1m.py, the headline trade on
          1m: target 0.15 DATR past, stop 0.3 back), 2006-06 .. 2026-11, after the study's $0.20 a
          trade; RN+SLIP the same with the $0.29 measured slip of the tick study added
          (experiments/round_numbers_ticks.py) to every trade.
  TL      the 4h early trendline break on 1h closes (experiments/htf_break_study.py), gold + 11
          pairs 2005-26 and BTC 2017-26, after its costs.
  COMBO   RN+SLIP and TL together, each trade at r%.
  Each has a PLACEBO run the same way: RN's = the same trade at made-up levels (one grid, drawn
  down to RN's number of trades a year), TL's = its later-entry placebo (the same trade 1-30 line
  candles after the break), COMBO's = both. A placebo has no edge by construction, so its pass rate
  is what luck alone gives at that size.

STARTS: every Monday 00:00 UTC from the strategy's first trade to 30 months before its last (so a
run can finish its two phases and a funded year); a run still open when the trades end is counted
as undecided. Halves: starts before 2016 / from 2016.

THE DECISION (fixed now): the best prop-firm strategy is the (strategy, risk) with the highest EV per
attempt under TWO_STEP without a time limit, among those whose EV is above zero AND above their
placebo's EV in BOTH halves. Reported beside it: pass rates, months to pass, what the funded year
pays, how often it is lost, the same under ONE_STEP and the 30-day limit.

Run:  python -m experiments.prop_firm
"""
from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Dict, Optional

import numpy as np
import pandas as pd
from numba import njit

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "experiments" / "results" / "prop_firm"
RES = ROOT / "experiments" / "results"

DAY_NS, MIN_NS = 86400 * 10**9, 60 * 10**9
SERVER_TZ = "Europe/Prague"
RISKS = (0.25, 0.5, 0.75, 1.0, 1.5, 2.0)            # % of the starting balance per trade
SLIP = 0.29                                          # $ an ounce: the tick study's mean slip
FEE = 0.0055                                         # of the account; refunded with a payout
SPLIT = 0.80
SLIP_BUFFER = 1.1                                    # the skip rule's stop allowance
SLIP_BUFFER_NB = SLIP_BUFFER                         # (numba reads module constants)
SPLIT_NB = SPLIT
FUNDED_DAYS = 365
TAIL_MONTHS = 30                                     # starts end this long before the last trade
HALF = "2016-01-01"
TEMPLATES = {
    "TWO_STEP": dict(targets=(0.10, 0.05), daily=0.05, total=0.10, trailing=False, min_days=4),
    "ONE_STEP": dict(targets=(0.10,), daily=0.03, total=0.06, trailing=True, min_days=4),
}
LIMITS = {"no limit": 0, "30 days": 30}


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE TRADES
# ═════════════════════════════════════════════════════════════════════════════════════════════
_TIMES: Dict[str, np.ndarray] = {}


def _gold_times(base: str) -> np.ndarray:
    """The open times of the 1m frame the round-number study indexed its trades by."""
    if base not in _TIMES:
        from experiments import round_numbers_1m as G
        _TIMES[base] = G.load("Gold", base)["open_time"].astype("int64").to_numpy()
    return _TIMES[base]


def _hourly_times(m: str) -> np.ndarray:
    """The open times of the 1h frame the trendline study indexed its trades by (BTC read
    from its cache file as it is: get_ohlcv would first ask Binance about every old gap)."""
    key = "1h:" + m
    if key not in _TIMES:
        from experiments import htf_break_study as HT
        spec = HT.MARKETS[m]
        if "binance" in spec:
            df = pd.read_parquet(ROOT / "data" / f"binance_spot_{spec['binance']}_1h.parquet",
                                 columns=["open_time"])
            df["open_time"] = pd.to_datetime(df["open_time"], utc=True)
            df = df[(df["open_time"] >= pd.Timestamp(HT.BTC_START, tz="UTC"))
                    & (df["open_time"] < pd.Timestamp(HT.END, tz="UTC"))]
            df = df.drop_duplicates("open_time").sort_values("open_time")
        else:
            df = HT.load_1h(m)
        _TIMES[key] = df["open_time"].astype("int64").to_numpy()
    return _TIMES[key]


def _rn(slip: float, placebo: bool, seed: int = 0) -> pd.DataFrame:
    from experiments import round_numbers_1m as G
    tr = pd.concat([pd.read_parquet(RES / "round_numbers" / "gold_1m" / "trades_old.parquet"),
                    pd.read_parquet(RES / "round_numbers" / "gold_1m" / "trades.parquet")])
    tr = tr[(tr["rule"] == G.HEADLINE) & (tr["back"] == 0.3) & tr["own"] & (tr["market"] == "Gold")
            & tr["base"].isin(["1m old", "1m"])]
    parts = []
    for b, x in tr.groupby("base"):
        t = _gold_times(b)
        r = (x["r"] - x["cost_r"] - slip / x["risk"]).to_numpy(float)
        parts.append(pd.DataFrame({"t_in": t[x["k"].to_numpy(np.int64)] + MIN_NS,
                                   "t_out": t[x["x"].to_numpy(np.int64)] + MIN_NS, "r": r,
                                   "grid": x["grid"].to_numpy()}))
    d = pd.concat(parts, ignore_index=True)
    if not placebo:
        return d[d["grid"] == 0].drop(columns="grid").reset_index(drop=True)
    real_n = (d["grid"] == 0).sum()
    p = d[d["grid"] == 1]
    keep = np.random.default_rng(seed).permutation(len(p))[:real_n]
    return p.iloc[np.sort(keep)].drop(columns="grid").reset_index(drop=True)


def _tl(placebo: bool) -> pd.DataFrame:
    from experiments import htf_break_study as HT
    ev = pd.read_parquet(RES / "htf_break" / "events.parquet")
    ev = ev[(ev["tf"] == "4h") & (ev["signal"] == "early")]
    parts = []
    for m, x in ev.groupby("market"):
        t = _hourly_times(m)                          # 4h lines: judged on the 1h frame
        bm = HT.LINES["4h"][1] * MIN_NS
        t_in = x["t_ns"].to_numpy(np.int64)
        t_out = t[np.clip(x["exit_k"].to_numpy(np.int64), 0, len(t) - 1)] + bm
        if not placebo:
            parts.append(pd.DataFrame({"t_in": t_in, "t_out": t_out,
                                       "r": (x["r"] - x["cost_r"]).to_numpy(float)}))
        else:
            kq = np.clip(x["placebo_k_0"].to_numpy(np.int64), 0, len(t) - 1)
            tq = t[kq] + bm
            parts.append(pd.DataFrame({"t_in": tq, "t_out": tq + np.maximum(t_out - t_in, bm),
                                       "r": x["placebo_r_0"].to_numpy(float)}))
    return pd.concat(parts, ignore_index=True)


def strategy(name: str, placebo: bool = False) -> pd.DataFrame:
    """[t_in, t_out, r] in entry order, r in R after costs."""
    if name == "RN":
        d = _rn(0.0, placebo)
    elif name == "RN+SLIP":
        d = _rn(SLIP, placebo)
    elif name == "TL":
        d = _tl(placebo)
    elif name == "COMBO":
        d = pd.concat([_rn(SLIP, placebo), _tl(placebo)], ignore_index=True)
    else:
        raise KeyError(name)
    d = d[np.isfinite(d["r"]) & (d["t_out"] >= d["t_in"])]
    return d.sort_values("t_in", kind="stable").reset_index(drop=True)


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE CLOCK
# ═════════════════════════════════════════════════════════════════════════════════════════════
def server_day(t) -> np.ndarray:
    """The server's day number (Prague midnight to midnight) of each time."""
    loc = pd.DatetimeIndex(pd.to_datetime(np.asarray(t, np.int64), utc=True)).tz_convert(SERVER_TZ)
    return (loc.tz_localize(None).normalize().asi8 // DAY_NS).astype(np.int64)


def server_month(t) -> np.ndarray:
    loc = pd.DatetimeIndex(pd.to_datetime(np.asarray(t, np.int64), utc=True)).tz_convert(SERVER_TZ)
    return (loc.year * 12 + loc.month - 1).to_numpy(np.int64)


def mondays(t_first: int, t_last: int) -> np.ndarray:
    a = pd.Timestamp(t_first, tz="UTC").normalize()
    a = a + pd.Timedelta(days=(7 - a.dayofweek) % 7)
    b = pd.Timestamp(t_last, tz="UTC") - pd.DateOffset(months=TAIL_MONTHS)
    if b <= a:
        return np.zeros(0, np.int64)
    return pd.date_range(a, b, freq="7D").asi8


# ═════════════════════════════════════════════════════════════════════════════════════════════
# ONE PHASE AND A FUNDED YEAR, IN NUMBA
# ═════════════════════════════════════════════════════════════════════════════════════════════
@njit(cache=True)
def _phase(t_in, t_out, r, day_in, day_out, i0, t_start, t_stop, risk, target, daily, total,
           trailing, min_days, room=0.0):
    """Run one phase from the first trade entered at or after t_start (index search from i0).
    -> (outcome: 1 passed, -1 failed, 0 undecided -- the trades ran out --, the index of the next
    trade, the time it ended). t_stop > 0 is a deadline: an event after it fails the phase."""
    n = len(t_in)
    i = i0
    while i < n and t_in[i] < t_start:
        i += 1
    bal, peak_eod, floor = 1.0, 1.0, 1.0 - total
    cur_day, day_start = -1, 1.0
    open_t = np.full(16, np.int64(-1))
    open_r = np.zeros(16)
    open_d = np.zeros(16, np.int64)
    open_q = np.zeros(16)                             # each open trade's risk (room sizing)
    n_open = 0
    days_traded = 0
    last_trade_day = -1

    while True:
        nxt_in = t_in[i] if i < n else np.int64(2**62)
        # the earliest pending exit
        k_ex = -1
        best = np.int64(2**62)
        for k in range(n_open):
            if open_t[k] < best:
                best = open_t[k]
                k_ex = k
        nxt_ev = best if (k_ex >= 0 and best <= nxt_in) else nxt_in
        if t_stop > 0 and nxt_ev > t_stop and (k_ex >= 0 or i < n):
            return -1, i, t_stop                      # out of time
        if k_ex >= 0 and best <= nxt_in:
            ev_t = best
            d = open_d[k_ex]
            if d != cur_day:                          # a new server day: its starting balance
                if cur_day >= 0 and bal > peak_eod:
                    peak_eod = bal
                if trailing:
                    floor = max(floor, min(1.0, peak_eod - total))
                cur_day = d
                day_start = bal
            bal += (open_q[k_ex] if room > 0 else risk) * open_r[k_ex]
            open_t[k_ex] = open_t[n_open - 1]
            open_r[k_ex] = open_r[n_open - 1]
            open_d[k_ex] = open_d[n_open - 1]
            open_q[k_ex] = open_q[n_open - 1]
            n_open -= 1
            if bal <= day_start - daily + 1e-12 or bal <= floor + 1e-12:
                return -1, i, ev_t
            if bal >= 1.0 + target - 1e-12 and days_traded >= min_days:
                return 1, i, ev_t
            continue
        if i >= n:
            return 0, i, np.int64(2**62)
        d = day_in[i]
        if d != cur_day:
            if cur_day >= 0 and bal > peak_eod:
                peak_eod = bal
            if trailing:
                floor = max(floor, min(1.0, peak_eod - total))
            cur_day = d
            day_start = bal
        if room > 0:                                  # a share of the room above the floor
            q = room * (bal - floor)
            held = 0.0
            for k in range(n_open):
                held += open_q[k]
            worst = bal - SLIP_BUFFER_NB * (held + q)
        else:
            q = risk
            worst = bal - risk * SLIP_BUFFER_NB * (n_open + 1)
        if worst <= floor + 1e-12 and n_open == 0 and room <= 0:
            return -1, i, t_in[i]                     # can never trade its size again
        if n_open < 16 and worst > day_start - daily + 1e-12 and worst > floor + 1e-12:
            open_t[n_open] = t_out[i]
            open_r[n_open] = r[i]
            open_d[n_open] = day_out[i]
            open_q[n_open] = q
            n_open += 1
            if d != last_trade_day:
                days_traded += 1
                last_trade_day = d
        i += 1


@njit(cache=True)
def _funded_pay(t_in, t_out, r, day_in, day_out, month_out, i0, t_start, t_stop, risk, daily,
                total, trailing):
    """A funded year: as a phase without a target, plus a payout of SPLIT x the profit at each
    new server month, the balance reset to the start. -> (paid, kept the account)."""
    n = len(t_in)
    i = i0
    while i < n and t_in[i] < t_start:
        i += 1
    bal, peak_eod, floor = 1.0, 1.0, 1.0 - total
    cur_day, day_start, cur_month = -1, 1.0, -1
    open_t = np.full(16, np.int64(-1))
    open_r = np.zeros(16)
    open_d = np.zeros(16, np.int64)
    open_m = np.zeros(16, np.int64)
    n_open = 0
    paid = 0.0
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
            if mo != cur_month:                       # a new month: pay last month's profit
                if cur_month >= 0 and bal > 1.0:
                    w = bal - 1.0                     # withdrawn: not a trading loss, so the
                    paid += SPLIT_NB * w              # day's start moves with it, and a
                    bal = 1.0                         # trailing floor starts again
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
                return paid, False
            continue
        if i >= n or nxt_in > t_stop:
            if bal > 1.0:
                paid += SPLIT_NB * (bal - 1.0)
            return paid, True
        d = day_in[i]
        if d != cur_day:
            if cur_day >= 0 and bal > peak_eod:
                peak_eod = bal
            if trailing:
                floor = max(floor, min(1.0, peak_eod - total))
            cur_day = d
            day_start = bal
        worst = bal - risk * SLIP_BUFFER_NB * (n_open + 1)
        if worst <= floor + 1e-12 and n_open == 0:
            return paid, False                        # can never trade its size again
        if n_open < 16 and worst > day_start - daily + 1e-12 and worst > floor + 1e-12:
            open_t[n_open] = t_out[i]
            open_r[n_open] = r[i]
            open_d[n_open] = day_out[i]
            open_m[n_open] = month_out[i]
            n_open += 1
        i += 1


def simulate(tr: pd.DataFrame, template: str, limit_days: int, risk_pct: float,
             starts: Optional[np.ndarray] = None, room: float = 0.0) -> pd.DataFrame:
    """One row per start: each phase's outcome and time, the funded year's pay and survival."""
    rules = TEMPLATES[template]
    t_in, t_out = tr["t_in"].to_numpy(np.int64), tr["t_out"].to_numpy(np.int64)
    r = tr["r"].to_numpy(float)
    d_in, d_out = server_day(t_in), server_day(t_out)
    m_out = server_month(t_out)
    if starts is None:
        starts = mondays(int(t_in[0]), int(t_in[-1]))
    risk = risk_pct / 100.0
    rows = []
    for s in starts:
        t, i0, ok = int(s), 0, True
        out = {"start": int(s), "decided": True}
        for p, tgt in enumerate(rules["targets"]):
            stop = t + limit_days * DAY_NS if limit_days else 0
            res, i0, t_end = _phase(t_in, t_out, r, d_in, d_out, 0, t, stop, risk, tgt,
                                    rules["daily"], rules["total"], rules["trailing"],
                                    rules["min_days"], room)
            out[f"phase{p + 1}"] = int(res)
            out[f"phase{p + 1}_days"] = (t_end - t) / DAY_NS if res == 1 else np.nan
            if res != 1:
                ok = False
                out["decided"] = res != 0             # the trades ran out: no verdict
                break
            t = int(t_end) + 1
        out["passed"] = ok
        out["days_to_pass"] = (t - int(s)) / DAY_NS if ok else np.nan
        if ok:
            paid, kept = _funded_pay(t_in, t_out, r, d_in, d_out, m_out, 0, t,
                                     t + FUNDED_DAYS * DAY_NS, risk, rules["daily"],
                                     rules["total"], rules["trailing"])
            out["paid"], out["kept"] = paid, kept
            out["decided"] = t + FUNDED_DAYS * DAY_NS <= int(t_in[-1])   # a whole funded year
        else:
            out["paid"], out["kept"] = 0.0, False
        rows.append(out)
    return pd.DataFrame(rows)


def summarise(runs: pd.DataFrame) -> dict:
    """Pass rates, time, the funded year and EV per attempt (in % of the account), over the
    runs that reached a verdict (and, when they passed, a whole funded year)."""
    undecided = int((~runs["decided"]).sum()) if len(runs) else 0
    runs = runs[runs["decided"]] if len(runs) else runs
    if not len(runs):
        return {"starts": 0, "undecided": undecided, "pass phase 1 %": np.nan,
                "pass all %": np.nan, "months to pass": np.nan, "funded kept a year %": np.nan,
                "paid in the year % (if passed)": np.nan, "EV per attempt %": np.nan}
    decided = runs
    passed = runs["passed"]
    paid = runs["paid"]
    ev = -FEE + paid + np.where(paid > 0, FEE, 0.0)
    return {"starts": len(runs), "undecided": undecided,
            "pass phase 1 %": round(100 * float((decided["phase1"] == 1).mean()), 1)
            if len(decided) else np.nan,
            "pass all %": round(100 * float(passed.mean()), 1),
            "months to pass": round(float(np.nanmedian(runs["days_to_pass"])) / 30.44, 1)
            if passed.any() else np.nan,
            "funded kept a year %": round(100 * float(runs.loc[passed, "kept"].mean()), 1)
            if passed.any() else np.nan,
            "paid in the year % (if passed)": round(100 * float(paid[passed].mean()), 2)
            if passed.any() else np.nan,
            "EV per attempt %": round(100 * float(ev.mean()), 2)}


def run(verbose: bool = True) -> pd.DataFrame:
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    rows = []
    for name in ("RN", "RN+SLIP", "TL", "COMBO"):
        for arm in ("real", "placebo"):
            tr = strategy(name, placebo=(arm == "placebo"))
            starts = mondays(int(tr["t_in"].iloc[0]), int(tr["t_in"].iloc[-1]))
            for template in TEMPLATES:
                for lim_name, lim in LIMITS.items():
                    for rk in RISKS:
                        runs = simulate(tr, template, lim, rk, starts)
                        half = np.where(runs["start"] < pd.Timestamp(HALF, tz="UTC").value,
                                        "train", "fwd")
                        row = {"strategy": name, "arm": arm, "template": template,
                               "time limit": lim_name, "risk %": rk, **summarise(runs)}
                        for hf in ("train", "fwd"):
                            s = summarise(runs[half == hf])
                            row[f"EV {hf} %"] = s["EV per attempt %"]
                            row[f"pass all {hf} %"] = s["pass all %"]
                        rows.append(row)
            if verbose:
                print(f"  {name} {arm}: {len(tr):,} trades, {len(starts):,} starts "
                      f"({time.perf_counter() - t0:.0f} s)", flush=True)
    tab = pd.DataFrame(rows)
    tab.to_csv(OUT / "results.csv", index=False)
    if verbose:
        print(decision(tab).to_string())
    return tab


def decision(tab: pd.DataFrame) -> pd.DataFrame:
    """The pre-registered choice: TWO_STEP, no time limit, EV > 0 and > its placebo's in both
    halves, the highest EV."""
    t = tab[(tab["template"] == "TWO_STEP") & (tab["time limit"] == "no limit")]
    real = t[t["arm"] == "real"].set_index(["strategy", "risk %"])
    plac = t[t["arm"] == "placebo"].set_index(["strategy", "risk %"])
    ok = ((real["EV train %"] > 0) & (real["EV fwd %"] > 0)
          & (real["EV train %"] > plac["EV train %"]) & (real["EV fwd %"] > plac["EV fwd %"]))
    out = real.assign(**{"placebo EV %": plac["EV per attempt %"], "qualifies": ok})
    return out.sort_values("EV per attempt %", ascending=False)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "report":
        print(decision(pd.read_csv(OUT / "results.csv")).to_string())
    else:
        run()
