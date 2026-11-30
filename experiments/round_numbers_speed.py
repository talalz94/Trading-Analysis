"""
MAKING THE GOLD ROUND-NUMBER TRADE FASTER -- a split exit, an active-market filter, and the currency
pairs at twice the size (2026-12-01)

The user, 1 Dec: "so your best strategy is still taking 17.5 months to pass? we need to do better,
this is too long of a wait. Lets strategize what works and build upon it". At the same risk of
failing a challenge, its time goes with 1 / SPEED, where SPEED = trades a year x mean^2 / variance
of R a trade (after costs). This tests three ways to raise it on the trade that works.

THE TRADE (round_numbers_1m, unchanged unless a candidate says otherwise): when price first touches
a round level after being 0.5 DATR away, a stop order AT the level in the direction of travel
(filled at the open if the candle opened beyond it), target 0.15 DATR beyond, stop 0.3 back, out at
the close 1,440 candles later; round levels only; every candle read along its path (MT5's 1m OHLC:
green open-low-high-close, red open-high-low-close; an open beyond a level fills there).
COST, gold: $0.20 + $0.10 a round trip (the capped order's measured slip on the fills it keeps,
round_numbers_capped). Pairs: their round trips as in round_numbers_breadth.
PERIODS, gold: CHOOSE 2006-2015 and JUDGE 1 2016 - Jun 2024 (data/xauusd_1m_old); JUDGE 2 Jul 2024 -
Nov 2026 (data/xauusd_1m). Speed is per year of each period.

EVERYTHING BELOW WAS FIXED BEFORE ANY OF IT WAS MEASURED.
A. THE EXIT. Candidates:
     T15  the trade as it is (target 0.15 DATR, stop 0.3 back)        -- the baseline
     T30  target 0.3, stop 0.3 back
     S30  HALF off at 0.15; the rest's stop moved to the entry, its target 0.3
     S50  the same, the rest's target 0.5
   THE CHOICE: the highest speed in CHOOSE. ADOPT it if its speed beats T15's in JUDGE 1 AND JUDGE 2
   (if T15 is the choice, nothing changes).
B. ACTIVE MARKETS ONLY: take a touch only when gold's DATR as a share of its price (the last
   finished day's, from the hourly candles) is above its median over the 500 trading days before.
   ADOPT if the filtered T15 trade's speed beats the unfiltered one's in CHOOSE, JUDGE 1 and JUDGE 2.
C. THE PAIRS, TWICE THE SIZE: EUR/USD (2013 - Nov 2026: data/eurusd_1m_old, then data/eurusd_1m),
   USD/CAD and AUD/USD (2013 - Nov 2026) -- the three where the run past is real -- with target 0.3
   DATR beyond and stop 0.6 back (each cost then half as large in R). ADOPT a pair if its round R
   after costs > 0 on the candle path before AND from 1 Jan 2020, and pooled round - made-up has
   t >= 2 (week-clustered).
REPORTED, NOT JUDGED: each candidate per period and per year, win rates, the trades a year.

RESULT (docs/WHAT_WORKS.md, "MAKING THE GOLD TRADE FASTER"): A NOT ADOPTED -- the choice T30 (speed
2.88 against 1.04 in 2006-15) was faster in 2016-24 (1.27 / 0.43) but not in 2024-26 (1.31 / 1.82);
S50 beat T15 in all three periods (2.60 / 0.84 / 2.12), a lead only. B NOT ADOPTED: slower in every
period. C: EUR/USD ADOPTED (+0.032R, +0.039 / +0.025, t 3.6, speed 0.39 a year), AUD/USD adopted at
+0.005R (worthless), USD/CAD no. (A run first stopped on a missing placebo_r column, which the
comparison table reads: added, nothing else changed.)

    python -m experiments.round_numbers_speed
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional

import numpy as np
import pandas as pd
from numba import njit

from experiments import round_numbers_1m as G
from experiments import round_numbers_breadth as B
from experiments import round_numbers_more as M
from experiments import round_numbers_study as R
from experiments.fvg_magnet import daily_atr_on

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "experiments" / "results" / "round_numbers" / "speed"
GOLD_COST = 0.30
PERIODS = {"choose 2006-15": ("2006-01-01", "2016-01-01"),
           "judge 2016-24": ("2016-01-01", "2024-07-01"),
           "judge 2024-26": ("2024-07-01", "2026-12-01")}
EXITS = {"T15": (0.15, 0.0, 0.3), "T30": (0.3, 0.0, 0.3), "S30": (0.15, 0.3, 0.3),
         "S50": (0.15, 0.5, 0.3)}                  # (first target, rest's target or 0, stop back)
ACTIVE_DAYS = 500
PAIRS = ("EURUSD", "USDCAD", "AUDUSD")
WIDE = (0.3, 0.6)
PAIR_SPLIT = "2020-01-01"


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE WALK: one or two targets along the candle path
# ═════════════════════════════════════════════════════════════════════════════════════════════
@njit(cache=True)
def _seg(x, y, d, ph, lo_lvl, hi_lvl):
    """One straight piece of the path from x to y. Returns which level is crossed first:
    1 = the level on the trade's losing side (lo_lvl), 2 = the winning side (hi_lvl), 0 = none."""
    if d * (y - x) > 0:
        if d * (y - hi_lvl) >= 0:
            return 2
    elif d * (y - x) < 0:
        if d * (y - lo_lvl) <= 0:
            return 1
    return 0


@njit(cache=True)
def _walk(o, h, l, c, k_ev, L, side, A, t1, t2, back, horizon):
    """Every approach k: the stop order at L (filled at the open if the candle opened beyond),
    stop `back` DATR back. Phase 1: the whole position, target t1 DATR beyond L. With t2 > 0, half
    is booked at the first target, the rest's stop moves to the entry and its target is t2 DATR.
    Every candle along its path; an open beyond a level fills there. R of the original risk."""
    q = k_ev.shape[0]
    n = c.shape[0]
    filled = np.zeros(q, np.bool_)
    r = np.full(q, np.nan)
    risk = np.full(q, np.nan)
    xi = np.full(q, -1, np.int64)
    for i in range(q):
        k = k_ev[i]
        s = side[i]
        d = -s
        a = A[i]
        if k < 0 or k >= n or not (a > 0.0):
            continue
        stp = L[i] + s * back * a
        g1 = L[i] + d * t1 * a
        g2 = L[i] + d * t2 * a
        if s > 0:
            if l[k] > L[i]:
                continue
            gap = o[k] <= L[i]
        else:
            if h[k] < L[i]:
                continue
            gap = o[k] >= L[i]
        e = o[k] if gap else L[i]
        if d * (g1 - e) <= 0.0:
            continue
        rk = abs(e - stp)
        filled[i] = True
        risk[i] = rk
        bull = c[k] >= o[k]
        if gap:
            p1, p2, p3 = (l[k], h[k], c[k]) if bull else (h[k], l[k], c[k])
        elif s > 0:
            p1, p2, p3 = (l[k], h[k], c[k]) if bull else (l[k], c[k], c[k])
        else:
            p1, p2, p3 = (h[k], c[k], c[k]) if bull else (h[k], l[k], c[k])
        split = t2 > 0.0
        ph = 1                                   # 1 = whole position, 2 = the runner, 3 = done
        got = 0.0                                # R booked so far
        size = 1.0
        x = e
        pts = np.empty(4)
        last = k
        for j in range(k, min(n, k + 1 + horizon)):
            last = j
            if j == k:
                m = 3
                pts[0], pts[1], pts[2] = p1, p2, p3
            else:
                # the gap from the last close to this open: beyond a level fills at the open
                y = o[j]
                lo_lvl = stp if ph == 1 else e
                hi_lvl = g1 if ph == 1 else g2
                w = _seg(x, y, d, ph, lo_lvl, hi_lvl)
                if w == 1:
                    got += size * d * (y - e) / rk
                    ph = 3
                    break
                if w == 2:
                    if ph == 1 and split:
                        got += 0.5 * d * (y - e) / rk
                        size = 0.5
                        ph = 2
                        if d * (y - g2) >= 0:
                            got += size * d * (y - e) / rk
                            ph = 3
                            break
                    else:
                        got += size * d * (y - e) / rk
                        ph = 3
                        break
                x = y
                m = 3
                if c[j] >= o[j]:
                    pts[0], pts[1], pts[2] = l[j], h[j], c[j]
                else:
                    pts[0], pts[1], pts[2] = h[j], l[j], c[j]
            for u in range(m):
                y = pts[u]
                while True:
                    lo_lvl = stp if ph == 1 else e
                    hi_lvl = g1 if ph == 1 else g2
                    w = _seg(x, y, d, ph, lo_lvl, hi_lvl)
                    if w == 0:
                        break
                    if w == 1:
                        got += size * d * (lo_lvl - e) / rk
                        ph = 3
                        break
                    # the winning level
                    if ph == 1 and split:
                        got += 0.5 * d * (g1 - e) / rk
                        size = 0.5
                        ph = 2
                        x = g1                   # carry on from the first target
                        continue
                    got += size * d * (hi_lvl - e) / rk
                    ph = 3
                    break
                if ph == 3:
                    break
                x = y
            if ph == 3:
                break
        if ph != 3:
            got += size * d * (c[last] - e) / rk
        r[i] = got
        xi[i] = last
    return filled, r, risk, xi


def walk_trades(df: pd.DataFrame, ev: pd.DataFrame, t1: float, t2: float, back: float,
                cost_fn) -> pd.DataFrame:
    """One row per filled approach: R before and after costs (cost_fn(entry price) in price)."""
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    f, r, rk, xi = _walk(o, h, l, c, ev["k"].to_numpy(np.int64), ev["level"].to_numpy(float),
                         ev["side"].to_numpy(np.int64), ev["A"].to_numpy(float), t1, t2, back,
                         G.HORIZON["1m"])
    y = ev.loc[f, G.KEEP].reset_index(drop=True)
    y["r"], y["risk"] = r[f], rk[f]
    t = df["open_time"].astype("int64").to_numpy()
    y["t_in"] = t[y["k"].to_numpy(np.int64)] + 60 * 10**9     # the touch candle's close
    y["t_out"] = t[xi[f]] + 60 * 10**9                       # the exit candle's close
    y["net"] = y["r"] - cost_fn(y["level"].to_numpy(float)) / y["risk"]
    y["win"] = y["r"] > 0
    y["placebo_r"] = np.nan                       # (the comparison table reads the column)
    return y


# ═════════════════════════════════════════════════════════════════════════════════════════════
# GOLD: THE EXIT AND THE ACTIVE-MARKET FILTER
# ═════════════════════════════════════════════════════════════════════════════════════════════
def gold_events() -> Dict[str, tuple]:
    """(frame, approaches) for the old years and for 2024-26, as the 1m study built them."""
    out = {}
    for base in ("1m old", "1m"):
        df = G.load("Gold", base)
        split = M.median_split(df)
        out[base] = (df, R.events_for("Gold", df, 0.0, "5m", steps=G.STEPS, split=split))
    return out


def speed(x: np.ndarray, years: float) -> float:
    x = np.asarray(x, float)
    if len(x) < 3 or not np.var(x) > 0:
        return np.nan
    return float(len(x) / years * x.mean() ** 2 / x.var(ddof=1))


def _years(a: str, b: str) -> float:
    return (pd.Timestamp(b) - pd.Timestamp(a)).days / 365.25


def by_period(tr: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    out = {}
    for name, (a, b) in PERIODS.items():
        lo, hi = pd.Timestamp(a, tz="UTC").value, pd.Timestamp(b, tz="UTC").value
        out[name] = tr[(tr["t_ns"] >= lo) & (tr["t_ns"] < hi)]
    return out


def round_only(tr: pd.DataFrame) -> pd.DataFrame:
    return tr[tr["own"] & (tr["grid"] == 0)]


def exit_table(trades: Dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Each exit candidate per period: trades, win %, R after costs, speed a year."""
    rows = {}
    for name, tr in trades.items():
        for per, x in by_period(round_only(tr)).items():
            a, b = PERIODS[per]
            rows[(name, per)] = {"trades": len(x), "trades a year": round(len(x) / _years(a, b), 1),
                                 "win %": round(100 * float(x["win"].mean()), 1) if len(x) else np.nan,
                                 "R after costs": round(float(x["net"].mean()), 3) if len(x) else np.nan,
                                 "sd": round(float(x["net"].std()), 3) if len(x) else np.nan,
                                 "speed a year": round(speed(x["net"], _years(a, b)), 2)}
    return pd.DataFrame(rows).T


def exit_verdict(table: pd.DataFrame) -> dict:
    ch = "choose 2006-15"
    s = {n: table.loc[(n, ch), "speed a year"] for n in EXITS}
    pick = max(s, key=lambda n: (s[n] if s[n] == s[n] else -1))
    out = {"choice (fastest 2006-15)": pick}
    wins = []
    for per in ("judge 2016-24", "judge 2024-26"):
        a, b = table.loc[(pick, per), "speed a year"], table.loc[("T15", per), "speed a year"]
        out[f"{per}: {pick} / T15 speed"] = f"{a:.2f} / {b:.2f}"
        wins.append(bool(a > b))
    out["ADOPT"] = bool(pick != "T15" and all(wins))
    return out


def active_flags(tr: pd.DataFrame, h1: Optional[pd.DataFrame] = None) -> np.ndarray:
    """True where gold's last finished day's DATR / price is above its median over the 500 trading
    days before it (from the hourly candles)."""
    if h1 is None:
        h1 = M._hourly("data/xauusd_1h")
    h1 = h1.copy()
    h1["A"] = daily_atr_on(h1, "Gold")
    h1["day"] = h1["open_time"].dt.floor("D")
    d = h1.groupby("day").agg(A=("A", "last"), close=("close", "last"))
    ratio = (d["A"] / d["close"]).astype(float)
    med = ratio.rolling(ACTIVE_DAYS, min_periods=ACTIVE_DAYS).median().shift(2)
    act = (ratio.shift(1) > med)                   # yesterday's finished day against the 500 before
    day = pd.to_datetime(tr["t_ns"], utc=True).dt.floor("D")
    return act.reindex(day).fillna(False).to_numpy(bool)


def active_verdict(tr: pd.DataFrame, flags: np.ndarray) -> dict:
    out, wins = {}, []
    x = tr.assign(active=flags)
    x = round_only(x)
    for per, y in by_period(x).items():
        a, b = PERIODS[per]
        yrs = _years(a, b)
        sa, sf = speed(y["net"], yrs), speed(y.loc[y["active"], "net"], yrs)
        out[f"{per}: trades kept"] = f"{int(y['active'].sum())} of {len(y)}"
        out[f"{per}: R all / active"] = (f"{y['net'].mean():+.3f} / "
                                         f"{y.loc[y['active'], 'net'].mean():+.3f}")
        out[f"{per}: speed all / active"] = f"{sa:.2f} / {sf:.2f}"
        wins.append(bool(sf > sa))
    out["ADOPT"] = bool(all(wins))
    return out


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE PAIRS, TWICE THE SIZE
# ═════════════════════════════════════════════════════════════════════════════════════════════
def pair_frame(name: str) -> pd.DataFrame:
    """2013 - Nov 2026 of 1m candles with the day's range (EUR/USD joins its two folders)."""
    if name == "EURUSD":
        old = B.raw("EURUSD old")
        from experiments.dukascopy_1m import load
        new = load(ROOT / "data" / "eurusd_1m")[["open_time", "open", "high", "low", "close"]]
        new["open_time"] = pd.to_datetime(new["open_time"], utc=True)
        new = new[new["open_time"] >= pd.Timestamp("2024-07-01", tz="UTC")]
        df = pd.concat([old, new], ignore_index=True).dropna()
        df = df.drop_duplicates("open_time").sort_values("open_time").reset_index(drop=True)
    else:
        df = B.raw(name)
    df = df[df["open_time"] >= pd.Timestamp("2013-01-01", tz="UTC")].reset_index(drop=True)
    df["A"] = daily_atr_on(df, name)
    return df


def pair_trades(name: str) -> pd.DataFrame:
    df = pair_frame(name)
    ev = R.events_for(name, df, 0.0, "5m", steps=R.FX, split=PAIR_SPLIT)
    cost = B.MARKETS["EURUSD old" if name == "EURUSD" else name]["cost"]
    tr = walk_trades(df, ev, WIDE[0], 0.0, WIDE[1], lambda p: np.full(len(p), cost))
    tr["market"] = name
    return tr


def pair_verdict(tr: pd.DataFrame) -> dict:
    c = G.compare(tr)
    t = c["round - fake"] / c["se"] if c["se"] else np.nan
    r = round_only(tr)
    s = pd.Timestamp(PAIR_SPLIT, tz="UTC").value
    a, b = r[r["t_ns"] < s]["net"], r[r["t_ns"] >= s]["net"]
    yrs = (r["t_ns"].max() - r["t_ns"].min()) / (365.25 * 86400e9)
    return {"round trades": len(r), "round R after costs": round(float(r["net"].mean()), 3),
            "before 2020": round(float(a.mean()), 3), "from 2020": round(float(b.mean()), 3),
            "round - made-up": round(c["round - fake"], 3), "t": round(t, 2),
            "speed a year": round(speed(r["net"], yrs), 2),
            "ADOPT": bool(a.mean() > 0 and b.mean() > 0 and t >= 2)}


# ═════════════════════════════════════════════════════════════════════════════════════════════
# RUNNING IT
# ═════════════════════════════════════════════════════════════════════════════════════════════
def run(verbose: bool = True) -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    ge = gold_events()
    cost = lambda p: np.full(len(p), GOLD_COST)
    trades = {}
    for name, (t1, t2, back) in EXITS.items():
        trades[name] = pd.concat([walk_trades(df, ev, t1, t2, back, cost)
                                  for df, ev in ge.values()], ignore_index=True)
        trades[name].to_parquet(OUT / f"gold_{name}.parquet", index=False)
    et = exit_table(trades)
    ev_ = exit_verdict(et)
    av = active_verdict(trades["T15"], active_flags(trades["T15"]))
    pv = {}
    for p in PAIRS:
        tr = pair_trades(p)
        tr.to_parquet(OUT / f"pair_{p}.parquet", index=False)
        pv[p] = pair_verdict(tr)
    et.to_csv(OUT / "exits.csv")
    if verbose:
        with pd.option_context("display.width", 250, "display.max_columns", 30):
            print(f"== A. exits\n{et.to_string()}\n{pd.Series(ev_).to_string()}")
            print(f"\n== B. active markets only\n{pd.Series(av).to_string()}")
            print(f"\n== C. the pairs, twice the size\n{pd.DataFrame(pv).T.to_string()}")
    return {"exits": et, "exit verdict": ev_, "active": av, "pairs": pv}


if __name__ == "__main__":
    run()
