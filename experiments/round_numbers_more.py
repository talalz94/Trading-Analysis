"""
ROUND NUMBERS, MORE WAYS -- other commodities, gold priced in other currencies, the break THROUGH a
round number, and round numbers in the way of breakout trades (2026-11-23)

The user, after experiments/round_numbers_study.py (no edge in general; on gold a round number
unseen for 90+ days is where a quick move PAUSES -- the bounce wins 50-57% there against 37-39% at
made-up levels -- but the trade only breaks even): "do more analysis and find more creative ways to
make it work on different commodities", and yes to testing the pause as a filter on breakouts.

FOUR QUESTIONS, each answered against MADE-UP levels (every grid moved 3/8 and 5/8 of its step,
exactly as in the first study):
  1. OTHER COMMODITIES  the first study's quick bounce trade (a limit 0.15 DATR before the level,
     stop 0.15 beyond it, target 0.3 from the entry, 24 hours), the order AT the level, and the
     take-profit race, on 14 more markets: silver, copper, platinum, palladium, WTI, Brent, natural
     gas, gasoil, cocoa, coffee, sugar, cotton, soybeans, orange juice (hourly Dukascopy candles,
     from 2011-2019 to Nov 2026). Gold was picked out of 12 markets, so it must be confirmed on
     markets it was not picked from. THE PREDICTION, fixed before the run: at a round number unseen
     for 90+ days the bounce wins more often than at a made-up level.
  2. GOLD IN OTHER CURRENCIES  gold in euros, pounds, yen, Swiss francs and Australian, Canadian and
     New Zealand dollars (XAU/USD and the pair, candle by candle, 2005-2026). The same moves as gold
     in dollars, but the levels are round in a currency few gold traders watch: if the method made
     gold's pause, it shows up here too.
  3. THROUGH THE LEVEL  the flip side of a pause. Bank order books hold take-profit orders AT round
     numbers and stop orders just BEYOND them (C. Osler, 2003 and 2005), so a break through one
     should run. After an approach, the first hourly CLOSE at least 0.15 DATR through the level
     within 24 hours: in at that close, stop 0.15 DATR back on the near side, target the same
     distance the trade's way (1:1), 24 hours. And how often the close through comes at all.
  4. IN THE WAY OF A BREAKOUT  every trendline EARLY BREAK of the two earlier studies (4h and daily
     lines on 1h closes, 2005-26, experiments/htf_break_study.py -- the best lead so far -- and 1h
     and 4h lines on 5m closes, 2021-26, experiments/early_break_study.py), plus the same breaks on
     the commodities. Each trade (stop half an ATR back through the line, target 2R) is tagged by
     whether a level unseen for 90+ days lies between its entry and its target: a round one (the
     finest round step >= 1 DATR), or a made-up one of the same step. Two rules: SKIP such a
     trade, or take profit 0.15 DATR BEFORE the level. A rule is worth something only if it does
     better at round levels than the same rule at made-up ones.
  5. RUN THROUGH IT  added after 1-4: the one thing that replicated everywhere is that an order
     AT a round number does worse than at a made-up price -- price pushes past the number by more
     (stops sit beyond it). So the opposite trade, fixed before it was run: when price first
     touches the level (margin 0), go WITH the move -- in at the level (a stop order: at the open
     if the candle opened beyond it), target RUN DATR beyond it, stop BACK DATR back on the near
     side; 1:1 at 0.15 / 0.15, and 0.15 / 0.3 as the exact mirror of the order at the level. The
     fill candle: the stop if reached, the target only on a close beyond it (as the first study).
     On the first study's 5m candles (gold, BTC, 5 pairs, 2021-26) and on the 22 hourly markets.

ROUND STEPS for a market are {0.5, 1, 5, 10} x 10^(k-1) for every power of ten k its prices span
(1st to 99th percentile of closes): gold at 400-4,400 -> 5 10 50 100 500 1000, silver at 12-50 ->
0.5 1 5 10, WTI at 20-110 -> 0.5 1 5 10 50 100, copper at 2-5 -> 0.05 0.1 0.5 1, cocoa at
1,800-11,000 -> 50 ... 10,000. Each grid is used only where its step is at least 1 DATR (as before).
Halves = before / after each market's median candle. Costs = rough round trips in basis points of
price (spreads like Exness's; softs are not on Exness): they move R, never round against made-up.

RESULT (docs/WHAT_WORKS.md, "ROUND NUMBERS, MORE WAYS"):
  - Commodities: no bounce. At levels unseen 90+ days 43.8% won against 43.0% at made-up ones, so
    the prediction failed. Metals and energy lean gold's way (46.2 vs 42.3), softs the other way:
    a split made after looking.
  - Gold in other currencies: nothing at their round numbers. So gold's DOLLAR pause is real, but
    it still only breaks even.
  - Everywhere: once touched, price runs 0.15 DATR PAST a round number more often (14 of 14
    commodities, 7 of 7 5m markets; the placebo currencies 3 of 7), and an order AT the number
    loses more often. Going with the touch pays only on gold 5m (+0.03R a trade), so the use is
    where NOT to put a stop.
  - After a close through the number: a coin flip. A fresh round number as a target: reached
    less often.
  - No breakout filter: skipping the trades heading into a fresh round level gains +0.12R
    (se 0.10).

    python -m experiments.round_numbers_more fetch    (hourly candles from Dukascopy, ~15 min)
    python -m experiments.round_numbers_more          (every measurement; ~10 min)
    More().bounce() / .exact() / .tp() / .through() / .survivors() / .breakouts() / .rules()
    / .runs()
"""
from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from numba import njit

from experiments import round_numbers_study as R
from experiments.fvg_magnet import daily_atr_on

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "experiments" / "results" / "round_numbers" / "more"
END = "2026-11-22"

# Dukascopy code, folder of yearly hourly files, first year with data, one round trip in basis
# points of price (rough; softs are not on Exness, so their spreads are Dukascopy-like guesses)
COMMODITIES = {
    "Silver":    dict(code="XAG/USD", folder="data/xagusd_1h", start="2009", cost_bps=8),
    "Copper":    dict(code="COPPER.CMD/USD", folder="data/copper_1h", start="2010", cost_bps=10),
    "Platinum":  dict(code="XPT.CMD/USD", folder="data/xptusd_1h", start="2019", cost_bps=20),
    "Palladium": dict(code="XPD.CMD/USD", folder="data/xpdusd_1h", start="2019", cost_bps=30),
    "WTI":       dict(code="E_Light", folder="data/wti_1h", start="2010", cost_bps=6),
    "Brent":     dict(code="E_Brent", folder="data/brent_1h", start="2010", cost_bps=6),
    "NatGas":    dict(code="GAS.CMD/USD", folder="data/natgas_1h", start="2010", cost_bps=20),
    "Gasoil":    dict(code="DIESEL.CMD/USD", folder="data/gasoil_1h", start="2016", cost_bps=25),
    "Cocoa":     dict(code="COCOA.CMD/USD", folder="data/cocoa_1h", start="2016", cost_bps=20),
    "Coffee":    dict(code="COFFEE.CMD/USX", folder="data/coffee_1h", start="2016", cost_bps=20),
    "Sugar":     dict(code="SUGAR.CMD/USD", folder="data/sugar_1h", start="2016", cost_bps=25),
    "Cotton":    dict(code="COTTON.CMD/USX", folder="data/cotton_1h", start="2016", cost_bps=25),
    "Soybeans":  dict(code="SOYBEAN.CMD/USX", folder="data/soybean_1h", start="2016", cost_bps=15),
    "OJ":        dict(code="OJUICE.CMD/USX", folder="data/ojuice_1h", start="2016", cost_bps=35),
}
# gold in another currency: XAU/USD divided by (-1) or multiplied by (+1) the pair's price
CURRENCIES = {"EUR": ("EURUSD", -1), "GBP": ("GBPUSD", -1), "AUD": ("AUDUSD", -1),
              "NZD": ("NZDUSD", -1), "JPY": ("USDJPY", 1), "CHF": ("USDCHF", 1),
              "CAD": ("USDCAD", 1)}
GOLD_BPS = 2.0                      # gold's round trip (experiments/htf_break_study.py)

MAIN = dict(R.MAIN)                 # margin 0.15, stop 0.15, target 0.3 DATR -- unchanged
EXACT = dict(margin=0.0, stop=0.15, target=0.3)    # the order AT the level
DEPTH = 0.15                        # THROUGH: a close this many DATR beyond the level
BACK = 0.15                         # THROUGH: the stop this many DATR back on the near side
WAIT = 24                           # THROUGH: hours after the approach for the close through
HOLD = 24                           # THROUGH: hours the trade is held at most
AHEAD_FRESH = 90                    # BREAKOUTS: days a level ahead must be unvisited
AHEAD_MARGIN = 0.15                 # BREAKOUTS: "visited" = within this many DATR; the cut target
                                    # sits this far before the level
MIN_CUT_R = 0.25                    # BREAKOUTS: a cut target closer than this (in R) = no trade
RUNS = ((0.15, 0.15), (0.15, 0.3))  # RUN THROUGH: (target beyond, stop back) in DATR
LOOKBACK_DAYS = 400                 # how far back freshness is looked for (>= 365 is all that counts)
MIN_RISK = 0.1                      # BOUNCE: a fill whose risk is under this many DATR (an open
                                    # that gapped to just inside the stop) is left out -- soybeans
                                    # had -132R from costs on a 0.02-cent risk. Round and made-up
                                    # alike, chosen by the trade's own risk, never its result


# ═════════════════════════════════════════════════════════════════════════════════════════════
# CANDLES
# ═════════════════════════════════════════════════════════════════════════════════════════════
def fetch() -> None:
    """Hourly candles for every commodity, one parquet per year (resumable)."""
    from experiments.dukascopy_1m import download
    for name, m in COMMODITIES.items():
        print(f"== {name} ({m['code']})", flush=True)
        download(m["code"], ROOT / m["folder"], m["start"], END[:4], timeout=600, interval="1h")


def _hourly(folder) -> pd.DataFrame:
    from experiments.dukascopy_1m import load
    df = load(ROOT / folder)[["open_time", "open", "high", "low", "close"]].copy()
    df["open_time"] = pd.to_datetime(df["open_time"], utc=True)
    df = df[df["open_time"] < pd.Timestamp(END, tz="UTC")].dropna()
    return df.drop_duplicates("open_time").sort_values("open_time").reset_index(drop=True)


def gold_in(cur: str) -> pd.DataFrame:
    """Gold in another currency (hourly, 2005-2026)."""
    pair, how = CURRENCIES[cur]
    return convert(_hourly("data/xauusd_1h"), _hourly(f"data/{pair.lower()}_1h"), how)


def convert(x: pd.DataFrame, y: pd.DataFrame, how: int) -> pd.DataFrame:
    """x's prices in another unit, candle by candle on the times both have: divided by y's price
    (how -1: XAU/USD / EUR/USD = gold in euros) or multiplied by it (+1: x USD/JPY). Open and
    close exact; the high and low converted at y's mid-candle price (a pair moves ~0.1% in an
    hour, gold ~0.4%), never inside the open-close body."""
    d = x.merge(y, on="open_time", suffixes=("", "_p"))
    f = (lambda v: 1.0 / v) if how < 0 else (lambda v: v)
    mid = f(0.5 * (d["open_p"] + d["close_p"]))
    o, c = d["open"] * f(d["open_p"]), d["close"] * f(d["close_p"])
    out = pd.DataFrame({"open_time": d["open_time"], "open": o,
                        "high": np.maximum(np.maximum(o, c), d["high"] * mid),
                        "low": np.minimum(np.minimum(o, c), d["low"] * mid), "close": c})
    return out.reset_index(drop=True)


def load_market(name: str) -> pd.DataFrame:
    """Hourly candles with the day's range (DATR): a commodity, "Gold" (in dollars) or
    "Gold/EUR" (gold in euros) ..."""
    if name in COMMODITIES:
        df = _hourly(COMMODITIES[name]["folder"])
    elif name == "Gold":
        df = _hourly("data/xauusd_1h")
    elif name.startswith("Gold/"):
        df = gold_in(name.split("/")[1])
    else:
        raise KeyError(name)
    df["A"] = daily_atr_on(df, name)
    return df


def round_steps(prices: np.ndarray) -> tuple:
    """{0.5, 1, 5, 10} x 10^(k-1) for every power of ten k between the 1st and 99th percentile
    of the prices: gold 400-4,400 -> (5, 10, 50, 100, 500, 1000)."""
    p = np.asarray(prices, float)
    p = p[np.isfinite(p) & (p > 0)]
    lo, hi = np.percentile(p, [1, 99])
    out = set()
    for k in range(int(np.floor(np.log10(lo))), int(np.floor(np.log10(hi))) + 1):
        for m in (0.5, 1.0, 5.0, 10.0):
            out.add(round(m * 10.0 ** (k - 1), 10))
    return tuple(sorted(out))


def cost_bps(name: str) -> float:
    return COMMODITIES[name]["cost_bps"] if name in COMMODITIES else GOLD_BPS


def cost_fn(name: str):
    bps = cost_bps(name)
    return lambda price: np.asarray(price, float) * bps * 1e-4


def median_split(df: pd.DataFrame) -> str:
    return df["open_time"].iloc[len(df) // 2].strftime("%Y-%m-%d %H:%M")


# ═════════════════════════════════════════════════════════════════════════════════════════════
# 3. THROUGH THE LEVEL
# ═════════════════════════════════════════════════════════════════════════════════════════════
@njit(cache=True)
def _close_through(c, k_ev, L, side, A, depth, wait):
    """The first candle from the approach candle on (at most `wait` candles) whose CLOSE is at
    least depth x DATR through the level on the far side; -1 = none. side +1 = came from above,
    so through = below. The last candle of the data is never one (nothing after it to trade)."""
    q = k_ev.shape[0]
    n = c.shape[0]
    out = np.full(q, -1, np.int64)
    for i in range(q):
        thr = L[i] - side[i] * depth * A[i]
        end = min(n - 1, k_ev[i] + wait)
        for j in range(k_ev[i], end):
            if (side[i] > 0 and c[j] <= thr) or (side[i] < 0 and c[j] >= thr):
                out[i] = j
                break
    return out


def through_for(name: str, df: pd.DataFrame, ev: pd.DataFrame, cost=None,
                seed: int = 0) -> pd.DataFrame:
    """One row per approach: did a close go DEPTH DATR through the level within WAIT hours, and the
    trade from that close (stop BACK DATR back on the near side, target 1:1, HOLD hours), with its
    placebos (the same side and stop in DATR from a random close 1-30 days later)."""
    from experiments.htf_break_study import _trade
    if ev.empty:
        return pd.DataFrame()
    cost = cost or cost_fn(name)
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    A = df["A"].to_numpy(float)
    t = df["open_time"].astype("int64").to_numpy()
    k = ev["k"].to_numpy(np.int64)
    L = ev["level"].to_numpy(float)
    side = ev["side"].to_numpy(np.int64)
    a = ev["A"].to_numpy(float)
    j = _close_through(c, k, L, side, a, DEPTH, WAIT)
    got = j >= 0
    out = ev.assign(through=got, r=np.nan, cost_r=np.nan, placebo_r=np.nan, j=j, net=np.nan,
                    win=False)
    if not got.any():
        return out
    jj = j[got]
    d = -side[got]                                  # the trade goes the way of the break
    stop = L[got] + side[got] * BACK * a[got]
    d_s = np.abs(c[jj] - stop)
    _, r, _ = _trade(o, h, l, c, jj, c[jj], d, d_s, d_s, HOLD)
    out.loc[got, "r"] = r
    out.loc[got, "cost_r"] = cost(c[jj]) / d_s
    rng = np.random.default_rng(seed + len(ev))
    pl = []
    for _ in range(R.PLACEBOS):
        kq = R.placebo_k(t, jj, rng)
        aq = np.where(np.isfinite(A[kq]) & (A[kq] > 0), A[kq], a[got])
        sq = d_s / a[got] * aq
        _, rq, _ = _trade(o, h, l, c, kq, c[kq], d, sq, sq, HOLD)
        pl.append(rq - cost(c[kq]) / sq)
    out.loc[got, "placebo_r"] = np.mean(pl, axis=0)
    out["net"] = out["r"] - out["cost_r"]
    out["win"] = out["r"] > 0
    return out


@njit(cache=True)
def _run(o, h, l, c, k_ev, L, side, A, run, back, horizon):
    """RUN THROUGH: on the approach candle k (price came within 0 of L from side +1 = above), in
    WITH the move at L -- a stop order, filled at the open if the candle opened beyond L -- target
    run x DATR beyond L, stop back x DATR back on the near side. Fill candle: the stop if reached,
    the target only on a close beyond it. Later candles: an open beyond either exits there, a candle
    reaching both = the stop; out at the close after `horizon` candles. Returns filled, R, risk."""
    q = k_ev.shape[0]
    n = c.shape[0]
    filled = np.zeros(q, np.bool_)
    r = np.full(q, np.nan)
    risk = np.full(q, np.nan)
    for i in range(q):
        k = k_ev[i]
        s = side[i]                         # +1: came from above, so the trade is a SHORT
        d = -s
        a = A[i]
        stp = L[i] + s * back * a
        if s > 0:
            if l[k] > L[i]:
                continue
            e = o[k] if o[k] < L[i] else L[i]
            if e >= stp:
                continue
        else:
            if h[k] < L[i]:
                continue
            e = o[k] if o[k] > L[i] else L[i]
            if e <= stp:
                continue
        tgt = L[i] + d * run * a
        if d * (tgt - e) <= 0:              # opened past the target already: nothing to win
            continue
        rk = abs(stp - e)
        filled[i] = True
        risk[i] = rk
        px = np.nan
        last = k
        if (d < 0 and h[k] >= stp) or (d > 0 and l[k] <= stp):
            px = stp
        elif (d < 0 and c[k] <= tgt) or (d > 0 and c[k] >= tgt):
            px = tgt
        else:
            end = min(n, k + 1 + horizon)
            for j in range(k + 1, end):
                last = j
                if (d < 0 and o[j] >= stp) or (d > 0 and o[j] <= stp):
                    px = o[j]
                    break
                if (d < 0 and o[j] <= tgt) or (d > 0 and o[j] >= tgt):
                    px = o[j]
                    break
                hs = h[j] >= stp if d < 0 else l[j] <= stp
                ht = l[j] <= tgt if d < 0 else h[j] >= tgt
                if hs:
                    px = stp
                    break
                if ht:
                    px = tgt
                    break
            if px != px:
                px = c[last]
        r[i] = d * (px - e) / rk
    return filled, r, risk


def runs_for(name: str, df: pd.DataFrame, ev: pd.DataFrame, horizon: int, cost) -> pd.DataFrame:
    """RUN THROUGH on every margin-0 approach, for each (target, stop) in RUNS."""
    if ev.empty:
        return pd.DataFrame()
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    k = ev["k"].to_numpy(np.int64)
    L = ev["level"].to_numpy(float)
    side = ev["side"].to_numpy(np.int64)
    a = ev["A"].to_numpy(float)
    keep = ["market", "step", "grid", "cls", "own", "side", "bucket", "recent", "fresh90",
            "fresh365", "half", "t_ns", "level", "A"]
    parts = []
    for run, back in RUNS:
        f, r, rk = _run(o, h, l, c, k, L, side, a, run, back, horizon)
        x = ev.loc[f, keep].reset_index(drop=True)
        x["run"], x["back"], x["r"], x["risk"] = run, back, r[f], rk[f]
        x["cost_r"] = cost(L[f]) / rk[f]
        parts.append(x)
    out = pd.concat(parts, ignore_index=True)
    out["net"] = out["r"] - out["cost_r"]
    out["win"] = out["r"] > 0
    out["placebo_r"] = np.nan
    return out


def run_runs(verbose: bool = True) -> None:
    """RUN THROUGH on the first study's 5m markets and this study's hourly ones."""
    parts = []
    for name in R.MARKETS:
        df = R.load(name, "5m")
        ev = R.events_for(name, df, 0.0, "5m")
        x = runs_for(name, df, ev, 288, lambda p, n=name: R.cost_of(n, p, "5m"))
        parts.append(x.assign(base="5m"))
        if verbose:
            print(f"  {name} 5m: {len(x):,} runs", flush=True)
    for name in [n for g in GROUPS.values() for n in g]:
        df = load_market(name)
        ev = R.events_for(name, df, 0.0, "1h", steps=round_steps(df["close"]),
                          split=median_split(df))
        x = runs_for(name, df, ev, 24, cost_fn(name))
        parts.append(x.assign(base="1h"))
        if verbose:
            print(f"  {name} 1h: {len(x):,} runs", flush=True)
    pd.concat(parts, ignore_index=True).to_parquet(OUT / "runs.parquet", index=False)


# ═════════════════════════════════════════════════════════════════════════════════════════════
# 1-3. ONE MARKET
# ═════════════════════════════════════════════════════════════════════════════════════════════
def study_market(name: str, df: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    """The bounce (MAIN and the order AT the level), the close through and the take-profit race
    on one market's hourly candles, with its own round steps, split and costs."""
    steps = round_steps(df["close"])
    split = median_split(df)
    cost = cost_fn(name)
    res = {}
    for tag, s in (("main", MAIN), ("exact", EXACT)):
        ev = R.events_for(name, df, s["margin"], "1h", steps=steps, split=split)
        if ev.empty:
            continue
        tr = R.trades_for(name, df, ev, "1h", settings=[s], cost=cost)
        tr = tr.assign(never=~np.isfinite(ev["days"].to_numpy()[tr["ev"].to_numpy()])
                       & (tr["bucket"] == "365d+"))
        res[tag] = tr
        if tag == "main":
            res["through"] = through_for(name, df, ev, cost)
    res["tp"] = R.tp_races(name, df, "1h", steps=steps, split=split, cost=cost)
    return res


GROUPS = {"commodities": list(COMMODITIES),
          "gold in other currencies": [f"Gold/{c}" for c in CURRENCIES],
          "gold in dollars": ["Gold"]}


def run_markets(names: Optional[List[str]] = None, verbose: bool = True) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    names = names or [n for g in GROUPS.values() for n in g]
    acc: Dict[str, list] = {}
    for name in names:
        t0 = time.perf_counter()
        try:
            df = load_market(name)
        except FileNotFoundError:
            print(f"  {name}: no candles (python -m experiments.round_numbers_more fetch)")
            continue
        res = study_market(name, df)
        for k, v in res.items():
            acc.setdefault(k, []).append(v)
        if verbose:
            n = len(res.get("main", []))
            print(f"  {name}: {len(df):,} candles {df['open_time'].iat[0]:%Y-%m}.."
                  f"{df['open_time'].iat[-1]:%Y-%m}, steps {round_steps(df['close'])}, "
                  f"{n:,} bounce trades ({time.perf_counter() - t0:.0f}s)", flush=True)
    for k, v in acc.items():
        pd.concat(v, ignore_index=True).to_parquet(OUT / f"{k}.parquet", index=False)


# ═════════════════════════════════════════════════════════════════════════════════════════════
# 4. IN THE WAY OF A BREAKOUT
# ═════════════════════════════════════════════════════════════════════════════════════════════
@njit(cache=True)
def _last_touch(hx, lx, k, L, mg, lim):
    """For each (candle, level): the last candle up to and including it (a trade enters at its
    close) within mg of the level (stretched ranges), looking back at most lim candles; -1 =
    none found."""
    q = k.shape[0]
    out = np.full(q, -1, np.int64)
    for i in range(q):
        stop = max(0, k[i] - lim[i])
        for j in range(k[i], stop - 1, -1):
            if lx[j] - mg[i] <= L[i] and L[i] <= hx[j] + mg[i]:
                out[i] = j
                break
    return out


def ahead(df: pd.DataFrame, k: np.ndarray, p: np.ndarray, d: np.ndarray, dist: np.ndarray,
          steps, fresh_days: float = AHEAD_FRESH, margin: float = AHEAD_MARGIN) -> pd.DataFrame:
    """For each trade (entry candle k at price p, direction d, target dist away): on the finest
    round step >= 1 DATR, the NEAREST level of each kind ahead within the target -- round (g0)
    and the two made-up grids (g1 = 3/8, g2 = 5/8 of a step) -- its distance in price, and whether
    price had stayed away from it (within margin x DATR) for fresh_days. A first visit in the data
    counts only if the data reaches back that far."""
    hx, lx = R.stretched(df)
    A = df["A"].to_numpy(float)
    t = df["open_time"].astype("int64").to_numpy()
    per_day = max(1.0, len(t) / max(1.0, (t[-1] - t[0]) / R.DAY_NS))
    a = A[k]
    S = np.full(len(k), np.nan)
    for s in sorted(steps, reverse=True):
        S = np.where(np.isfinite(a) & (s >= R.SPACING * a), s, S)
    out = {}
    for g, phase in enumerate((0.0,) + R.FAKE):
        q = p / S - phase
        L = np.where(d > 0, np.floor(q) + 1 + phase, np.ceil(q) - 1 + phase) * S
        gap = d * (L - p)
        ok = np.isfinite(S) & (gap > 0) & (gap <= dist)
        i = np.where(ok)[0]
        lim = np.full(len(i), int(LOOKBACK_DAYS * per_day * 1.5), np.int64)
        lt = _last_touch(hx, lx, k[i].astype(np.int64), L[i], margin * a[i], lim)
        days = np.where(lt >= 0, (t[k[i]] - t[np.maximum(lt, 0)]) / R.DAY_NS, np.nan)
        lb = (t[k[i]] - t[0]) / R.DAY_NS
        fresh = np.where(np.isfinite(days), days >= fresh_days,
                         np.minimum(lb, LOOKBACK_DAYS) >= fresh_days)
        f = np.zeros(len(k), bool)
        f[i] = fresh
        out[f"g{g}_fresh"] = f
        out[f"g{g}_gap"] = np.where(ok, gap, np.nan)
    out["step"] = S
    return pd.DataFrame(out)


def _frame_5m(name: str) -> pd.DataFrame:
    """The early-break study's 5m candles read from the cache files (no download)."""
    from experiments.fvg_magnet import END as E5, START as S5
    if name == "NAS100":
        from experiments.dukascopy_1m import load
        from quant.data import resample_ohlcv
        df = resample_ohlcv(load(ROOT / "data" / "nas100_1m"), "5min", time_col="open_time")
    else:
        f = {"Gold": "dukascopy_spot_XAUUSD_5m", "BTC": "binance_spot_BTCUSDT_5m",
             "WTI": "dukascopy_spot_WTI_5m"}.get(name, f"dukascopy_spot_{name}_5m")
        df = pd.read_parquet(ROOT / "data" / f"{f}.parquet")
    df = df[["open_time", "open", "high", "low", "close"]].copy()
    df["open_time"] = pd.to_datetime(df["open_time"], utc=True)
    df = df[(df["open_time"] >= pd.Timestamp(S5, tz="UTC"))
            & (df["open_time"] < pd.Timestamp(E5, tz="UTC"))]
    return df.drop_duplicates("open_time").sort_values("open_time").reset_index(drop=True)


def _frame_1h(name: str) -> pd.DataFrame:
    """The hourly study's candles (BTC from its cache file, as experiments/htf_break_study.py
    would get them, but without asking Binance again)."""
    from experiments import htf_break_study as H
    if name in COMMODITIES:
        return _hourly(COMMODITIES[name]["folder"])
    if name == "BTC":
        df = pd.read_parquet(ROOT / "data" / "binance_spot_BTCUSDT_1h.parquet")
        df = df[["open_time", "open", "high", "low", "close"]].copy()
        df["open_time"] = pd.to_datetime(df["open_time"], utc=True)
        df = df[(df["open_time"] >= pd.Timestamp(H.BTC_START, tz="UTC"))
                & (df["open_time"] < pd.Timestamp(H.END, tz="UTC"))]
        return df.drop_duplicates("open_time").sort_values("open_time").reset_index(drop=True)
    return H.load_1h(name)


def commodity_breaks(names: Optional[List[str]] = None, verbose: bool = True) -> pd.DataFrame:
    """experiments/htf_break_study.py's 4h and daily early breaks on the commodities, judged by
    its own judge() (trade, placebos, nights)."""
    from experiments import htf_break_study as H
    from experiments.early_break_study import events_for
    parts = []
    for name in names or list(COMMODITIES):
        try:
            base1h = _frame_1h(name)
        except FileNotFoundError:
            continue
        H.MARKETS.setdefault(name, dict(cost_bps=COMMODITIES[name]["cost_bps"], pip=1.0))
        for tfn, (F, base) in H.frames(base1h, name).items():
            if tfn == "1W":
                continue
            minutes, base_min = H.LINES[tfn]
            ev = events_for(name, base, tfn, minutes, base_min=base_min, F=F, late_at="last")
            ev = H.judge(name, base, F, ev, base_min)
            if len(ev):
                parts.append(ev)
        if verbose:
            print(f"  {name}: breaks done", flush=True)
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


def _steps_for(name: str, df: pd.DataFrame) -> tuple:
    if name in COMMODITIES or name == "NAS100" or name == "WTI":
        return round_steps(df["close"])
    return R.steps_of(name)


def tag_breakouts(ev: pd.DataFrame, base: str) -> pd.DataFrame:
    """Every EARLY break of one study (base "1h" = the hourly study + the commodities, "5m" = the
    5m study), tagged on the study's own candles (checked: each entry price is that candle's
    close)."""
    ev = ev[ev["signal"] == "early"]
    if base == "5m":                              # the 5m study did not keep its stop distance
        ev = ev.assign(stop_d=np.abs(ev["p"] - (ev["level"] - ev["dir"] * 0.5 * ev["atr"])))
        ev["stop_d"] = np.where(ev["stop_d"] > 0, ev["stop_d"], ev["atr"])
    parts = []
    for name, x in ev.groupby("market"):
        df = _frame_5m(name) if base == "5m" else _frame_1h(name)
        k = x["k"].to_numpy(np.int64)
        if not np.allclose(df["close"].to_numpy(float)[k], x["p"].to_numpy(float), rtol=0,
                           atol=1e-9):
            raise ValueError(f"{name} {base}: the candles are not the ones the study used")
        df["A"] = daily_atr_on(df, name)
        y = tag_frame(df, x, _steps_for(name, df), 5 if base == "5m" else 60)
        y["base"] = base
        parts.append(y)
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


LINE_MIN = {"1h": 60, "4h": 240, "1D": 1440}


def tag_frame(df: pd.DataFrame, x: pd.DataFrame, steps, bar_min: int) -> pd.DataFrame:
    """One market's breakout trades (x: k, dir, stop_d, cost_r, tf, t_ns) on its candles (df,
    with the day's range A): the trade re-run (in at candle k's close, stop stop_d, target 2R, at
    most 10 line candles; base_r after costs), what lies ahead of it (ahead()), and the two
    rules' trades for each kind of level: SKIP (no trade) and CUT (cut{g}_r: the target moved
    0.15 DATR before the nearest fresh level of kind g; a cut target under 0.25R = no trade)."""
    from experiments.htf_break_study import _trade
    o, h, l, c = (df[v].to_numpy(float) for v in ("open", "high", "low", "close"))
    a = df["A"].to_numpy(float)
    k = x["k"].to_numpy(np.int64)
    d = x["dir"].to_numpy(np.int64)
    p = c[k]
    sd = x["stop_d"].to_numpy(float)
    hold = np.array([10 * LINE_MIN[tf] // bar_min for tf in x["tf"]], np.int64)
    y = x.reset_index(drop=True).copy()
    y = pd.concat([y, ahead(df, k, p, d, 2.0 * sd, steps)], axis=1)
    y["A"] = a[k]
    cost_r = y["cost_r"].to_numpy(float)
    rb = np.full(len(k), np.nan)
    for hz in np.unique(hold):
        m = hold == hz
        _, rr, _ = _trade(o, h, l, c, k[m], p[m], d[m], 2.0 * sd[m], sd[m], int(hz))
        rb[m] = rr
    y["base_r"] = rb - cost_r
    for g in range(3):
        cut = y[f"g{g}_gap"].to_numpy(float) - AHEAD_MARGIN * a[k]
        use = y[f"g{g}_fresh"].to_numpy(bool) & np.isfinite(cut)
        ok = use & (cut >= MIN_CUT_R * sd)
        rc = rb.copy()
        for hz in np.unique(hold[ok]):
            m = ok & (hold == hz)
            _, rr, _ = _trade(o, h, l, c, k[m], p[m], d[m], cut[m], sd[m], int(hz))
            rc[m] = rr
        y[f"cut{g}_r"] = np.where(use & ~ok, 0.0, rc - cost_r)
    y["half"] = np.where(y["t_ns"] < y["t_ns"].median(), "train", "fwd")
    return y


def run_breakouts(verbose: bool = True) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    cb = commodity_breaks(verbose=verbose)
    cb.to_parquet(OUT / "commodity_breaks.parquet", index=False)
    h1 = pd.read_parquet(ROOT / "experiments" / "results" / "htf_break" / "events.parquet")
    h1 = h1[h1["tf"].isin(["4h", "1D"])]
    m5 = pd.read_parquet(ROOT / "experiments" / "results" / "early_break" / "events.parquet")
    tagged = [tag_breakouts(pd.concat([h1, cb], ignore_index=True), "1h"),
              tag_breakouts(m5, "5m")]
    pd.concat(tagged, ignore_index=True).to_parquet(OUT / "breakouts.parquet", index=False)


def run(verbose: bool = True) -> None:
    run_markets(verbose=verbose)
    run_breakouts(verbose=verbose)
    run_runs(verbose=verbose)


# ═════════════════════════════════════════════════════════════════════════════════════════════
# READING IT
# ═════════════════════════════════════════════════════════════════════════════════════════════
def _load(k: str) -> pd.DataFrame:
    return pd.read_parquet(OUT / f"{k}.parquet")


def _group_rows(d: pd.DataFrame, fresh: Optional[str], fn) -> Dict[str, dict]:
    rows = {}
    for gname, names in GROUPS.items():
        x = d[d["market"].isin(names)]
        if len(x):
            rows[gname] = fn(R._sel(x, fresh))
    for name in [n for g in GROUPS.values() for n in g]:
        x = d[d["market"] == name]
        if len(x):
            rows[f"  {name}"] = fn(R._sel(x, fresh))
    return rows


def sane(tr: pd.DataFrame) -> pd.DataFrame:
    """The bounce trades whose risk is at least MIN_RISK DATR."""
    return tr[tr["risk"] >= MIN_RISK * tr["A"]]


def bounce_table(main: pd.DataFrame, fresh: Optional[str] = "fresh90") -> pd.DataFrame:
    """The quick bounce, round vs made-up, per group and market (both sides)."""
    return pd.DataFrame(_group_rows(sane(main), fresh, R.compare)).T


def side_table(main: pd.DataFrame, fresh: Optional[str] = "fresh90") -> pd.DataFrame:
    rows = {}
    for gname, names in GROUPS.items():
        for sname, s in R.SIDES.items():
            x = sane(main)
            x = x[x["market"].isin(names) & (x["side"] == s)]
            if len(x):
                rows[(gname, sname)] = R.compare(R._sel(x, fresh))
    return pd.DataFrame(rows).T


def never_table(main: pd.DataFrame) -> pd.DataFrame:
    """Levels price had NEVER reached in the data (a first visit after 365+ days of candles)."""
    main = sane(main)
    return pd.DataFrame(_group_rows(main[main["never"]], None, R.compare)).T


def survivor_table(main: pd.DataFrame, fresh: Optional[str] = "fresh90") -> pd.DataFrame:
    main = sane(main)
    rows = {g: R.survivors(main[main["market"].isin(n)], fresh) for g, n in GROUPS.items()}
    return pd.DataFrame(rows).T


def through_compare(d: pd.DataFrame) -> dict:
    """How often a close went through, and the trade from it: round vs made-up."""
    d = d[d["own"]]
    r, f = d[d["grid"] == 0], d[d["grid"] > 0]
    out = {"approaches round": len(r), "approaches fake": len(f),
           "through round %": round(100 * r["through"].mean(), 1) if len(r) else np.nan,
           "through fake %": round(100 * f["through"].mean(), 1) if len(f) else np.nan}
    se = R._boot_diff(r["through"].to_numpy(float), R._cl(r), f["through"].to_numpy(float),
                      R._cl(f))
    out["se (pts)"] = round(100 * se, 1) if se == se else np.nan
    rt, ft = r[r["through"]], f[f["through"]]
    out.update({"trades round": len(rt), "round win %": round(100 * rt["win"].mean(), 1),
                "fake win %": round(100 * ft["win"].mean(), 1),
                "round R": round(rt["net"].mean(), 3), "fake R": round(ft["net"].mean(), 3)})
    out["round - fake"] = round(out["round R"] - out["fake R"], 3)
    se = R._boot_diff(rt["net"].to_numpy(float), R._cl(rt), ft["net"].to_numpy(float), R._cl(ft))
    out["se"] = round(se, 3) if se == se else np.nan
    for hh in ("train", "fwd"):
        a, b = rt[rt["half"] == hh], ft[ft["half"] == hh]
        out[f"{hh} round - fake"] = (round(a["net"].mean() - b["net"].mean(), 3)
                                     if len(a) >= 3 and len(b) >= 3 else np.nan)
    out["placebo R"] = round(rt["placebo_r"].mean(), 3)
    return out


def through_table(th: pd.DataFrame, fresh: Optional[str] = "fresh90") -> pd.DataFrame:
    return pd.DataFrame(_group_rows(th, fresh, through_compare)).T


def tp_tables(tp: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    return {g: R.tp_table(tp[tp["market"].isin(n)]) for g, n in GROUPS.items()
            if tp["market"].isin(n).any()}


BREAKOUT_SETS = {"all breaks": None,
                 "gold": ["Gold"],
                 "metals (gold silver copper platinum palladium)":
                     ["Gold", "Silver", "Copper", "Platinum", "Palladium"],
                 "energy (WTI Brent natgas gasoil)": ["WTI", "Brent", "NatGas", "Gasoil"],
                 "other commodities": ["Cocoa", "Coffee", "Sugar", "Cotton", "Soybeans", "OJ"],
                 "FX, BTC, Nasdaq": ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCHF",
                                     "NZDUSD", "EURJPY", "GBPJPY", "EURGBP", "BTC", "NAS100"]}


def breakout_table(bo: pd.DataFrame) -> pd.DataFrame:
    """Early-break trades by what lies ahead: a fresh round level, a fresh made-up one (3/8 or
    5/8 of a step), or none; R after costs. The round level matters only if its trades differ
    from the made-up ones'."""
    rows = {}
    for sname, names in BREAKOUT_SETS.items():
        x = bo if names is None else bo[bo["market"].isin(names)]
        if x.empty:
            continue
        cl = R._cl(x)
        g0, g1, g2 = (x[f"g{g}_fresh"].to_numpy(bool) for g in range(3))
        fk = g1 | g2
        v = x["base_r"].to_numpy(float)
        row = {"trades": len(x), "R": round(np.nanmean(v), 3),
               "round ahead": int(g0.sum()), "R round ahead": round(np.nanmean(v[g0]), 3),
               "fake ahead": int(fk.sum()),
               "R fake ahead (3/8, 5/8)": f"{np.nanmean(v[g1]):.3f}, {np.nanmean(v[g2]):.3f}",
               "nothing fresh ahead": int((~g0 & ~fk).sum()),
               "R nothing ahead": round(np.nanmean(v[~g0 & ~fk]), 3)}
        se = R._boot_diff(v[g0], cl[g0], np.r_[v[g1], v[g2]], np.r_[cl[g1], cl[g2]])
        row["round - fake"] = round(np.nanmean(v[g0]) - np.nanmean(np.r_[v[g1], v[g2]]), 3)
        row["se"] = round(se, 3) if se == se else np.nan
        rows[sname] = row
    return pd.DataFrame(rows).T


def rule_table(bo: pd.DataFrame) -> pd.DataFrame:
    """The two rules on the trades they touch: SKIP (their R given up) and CUT (R with the target
    0.15 DATR before the fresh level, minus R as traded), at round levels and at made-up ones."""
    rows = {}
    for sname, names in BREAKOUT_SETS.items():
        x = bo if names is None else bo[bo["market"].isin(names)]
        if x.empty:
            continue
        cl = R._cl(x)
        base = x["base_r"].to_numpy(float)
        row = {}
        gains = {}
        for g, kind in ((0, "round"), (1, "fake 3/8"), (2, "fake 5/8")):
            m = x[f"g{g}_fresh"].to_numpy(bool)
            dl = x[f"cut{g}_r"].to_numpy(float)[m] - base[m]
            gains[g] = (dl, cl[m], -base[m])
            row[f"{kind}: trades"] = int(m.sum())
            row[f"{kind}: SKIP gain"] = round(-np.nanmean(base[m]), 3) if m.any() else np.nan
            row[f"{kind}: CUT gain"] = round(np.nanmean(dl), 3) if m.any() else np.nan
        for rule, idx in (("CUT", 0), ("SKIP", 2)):
            a = gains[0][idx]
            b = np.r_[gains[1][idx], gains[2][idx]]
            se = R._boot_diff(a, gains[0][1], b, np.r_[gains[1][1], gains[2][1]])
            row[f"{rule}: round - fake"] = round(np.nanmean(a) - np.nanmean(b), 3)
            row[f"{rule}: se"] = round(se, 3) if se == se else np.nan
        rows[sname] = row
    return pd.DataFrame(rows).T


RUN_SETS = {"5m: gold": ("5m", ["Gold"]),
            "5m: BTC + FX": ("5m", ["BTC", "EURUSD", "GBPUSD", "USDJPY", "EURJPY", "GBPJPY"]),
            "1h: gold": ("1h", ["Gold"]),
            "1h: commodities": ("1h", list(COMMODITIES)),
            "1h: gold in other currencies": ("1h", [f"Gold/{c}" for c in CURRENCIES])}


def run_table(rn: pd.DataFrame, fresh: Optional[str] = None) -> pd.DataFrame:
    """RUN THROUGH, round vs made-up, per (target, stop) and set of markets."""
    rows = {}
    for (run, back), x in rn.groupby(["run", "back"]):
        for sname, (base, names) in RUN_SETS.items():
            y = sane(x[(x["base"] == base) & x["market"].isin(names)])
            if len(y):
                c = R.compare(R._sel(y, fresh))
                c.pop("placebo R")
                rows[(f"{run:g} beyond / {back:g} back", sname)] = c
    return pd.DataFrame(rows).T


def commodity_break_table(cb: pd.DataFrame) -> pd.DataFrame:
    """The 4h and daily early breaks on the commodities (htf_break_study's trade): R after
    costs against its placebo (the same trade 1-30 line candles after the break)."""
    from experiments.htf_break_study import _net, _pl, _t
    rows = {}
    x = cb[cb["signal"] == "early"]
    for (tf, mk), y in list(x.groupby(["tf", "market"])) + [((tf, "ALL"), y) for tf, y in
                                                             x.groupby("tf")]:
        v, pl = _net(y), _pl(y)
        rows[(tf, mk)] = {"breaks": len(y), "R": round(np.nanmean(v), 3),
                          "placebo R": round(np.nanmean(pl), 3),
                          "R - placebo": round(np.nanmean(v) - np.nanmean(pl), 3),
                          "t": round(_t(v - pl), 2)}
    return pd.DataFrame(rows).T


class More:
    """Everything above on the saved run."""
    def __init__(self):
        self.main = _load("main")
        self.ex = _load("exact")
        self.th = _load("through")
        self.tpr = _load("tp")
        f = OUT / "breakouts.parquet"
        self.bo = pd.read_parquet(f) if f.exists() else pd.DataFrame()
        f = OUT / "commodity_breaks.parquet"
        self.cb = pd.read_parquet(f) if f.exists() else pd.DataFrame()

    def bounce(self, fresh="fresh90"):
        return bounce_table(self.main, fresh)

    def sides(self, fresh="fresh90"):
        return side_table(self.main, fresh)

    def never(self):
        return never_table(self.main)

    def exact(self, fresh="fresh90"):
        return bounce_table(self.ex, fresh)

    def survivors(self, fresh="fresh90"):
        return survivor_table(self.main, fresh)

    def through(self, fresh="fresh90"):
        return through_table(self.th, fresh)

    def tp(self):
        return tp_tables(self.tpr)

    def breakouts(self):
        return breakout_table(self.bo)

    def rules(self):
        return rule_table(self.bo)

    def commodity_breaks(self):
        return commodity_break_table(self.cb)

    def runs(self, fresh=None):
        return run_table(_load("runs"), fresh)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "fetch":
        fetch()
    elif len(sys.argv) > 1 and sys.argv[1] == "breakouts":
        run_breakouts()
    elif len(sys.argv) > 1 and sys.argv[1] == "runs":
        run_runs()
    else:
        run()
