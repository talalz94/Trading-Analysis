"""
ROUND NUMBERS ON ONE-MINUTE GOLD -- does price really run PAST a round number once it touches it,
now that the candle filling the order can no longer decide the trade? (2026-11-23)

experiments/round_numbers_more.py found one thing that replicated everywhere: once price touches a
round number, it runs 0.15 of a day's range (DATR) PAST it more often than past a made-up price
(gold 5m: 69.8% of the time against 62.2%, with the stop 0.3 DATR back). But on 5m and hourly
candles the candle that fills the order often reaches both the stop and the target, and nothing in
it says which came first. The earlier studies read it one fixed way (the stop if reached, the target
only on a close beyond it), so their verdict could hang on that reading. The user: "yes run the 1m
gold test".

THE TRADE (round_numbers_more.py's RUN THROUGH, unchanged): when price first touches a level after
being 0.5 DATR away, go WITH the move -- a stop order at the level (filled at the open if the candle
opened beyond it), target RUN DATR beyond the level, stop BACK DATR back on the near side, out at
the close after 24 hours. (RUN, BACK) = (0.15, 0.15) and (0.15, 0.3), as before. The levels as
before: gold's 50 / 100 / 500 / 1000 grids wherever the step is at least 1 DATR; the made-up levels
are each grid moved 3/8 and 5/8 of its step. Cost 0.20 a round trip (the 5m study's), in R of the
trade's own risk.

THE FILL CANDLE, five readings -- experiments/break_retest.py's four fill rules, plus the earlier
studies' own:
  3  the candle's own path, as MT5's "1 minute OHLC" tester draws it: green open -> low -> high ->
     close, red open -> high -> low -> close (THE HEADLINE, as in break_retest)
  1  BEST CASE: whatever the candle leaves uncertain goes the trade's way
  2  WORST CASE: whatever it leaves uncertain goes against it
  0  only what is certain: a stop order is sure to have seen the candle's best price after it
     filled, so the target counts if reached; the stop counts only on a close beyond it (an open
     already beyond the level filled there, and then both count); both = the stop
  4  as the 5m and hourly studies read it: the stop if reached, the target only on a close
A later candle that reaches both counts as the target under 1, the path under 3, the stop otherwise.
If 1 and 2 agree, the reading did not decide the verdict.

THE SAME DATES ON 5m: the 5m candles of the same months -- exactly these 1m candles added up (checked:
168,184 of 168,184 identical) -- under the same five readings. A difference between the 5m and the
1m answer is then the candles, not the period.

CONTROLS: made-up levels; costs; halves (before / after the 1m data's median candle, 4 Sep 2025);
the best 10 trades taken out; the quarters counted (a sign test); cells (market x step x side) that
beat made-up levels in both halves, against the chance count n/4; and three more checks:
  - GOLD IN EUROS AND IN YEN on the same minutes (XAU/USD / EUR/USD and x USD/JPY, 1m candles):
    the same moves, with round numbers in a currency gold traders do not watch.
  - THE OTHER 1m MARKETS, same dates, each with its own cost: BTC, EUR/USD, USD/JPY, Nasdaq 100.
    Gold was the one market of the 5m study where the trade paid, so it may be the luckiest one.
  - THE YEARS BEFORE: the 5m cache from Aug 2021 to Jun 2024 (no 1m candles there), its own halves.
How far price runs past (0.05 ... 0.3 DATR, stop 0.3 back) is DESCRIBED, not tested: only 0.15
was fixed before the run.

RESULT (docs/WHAT_WORKS.md, "ROUND NUMBERS ON 1-MINUTE GOLD"):
  - The reading no longer decides: on 1m it changes 0% of the round-number trades with the stop
    0.3 back and 2% at 1:1 (5m on the same dates: 1.4% and 13%).
  - Round beats made-up under every reading: with the stop 0.3 back, 73.4% won against 67.2%
    (304 / 922 trades), +0.09R (se 0.045); at 1:1, 60.2% against 53.5%, +0.14R (se 0.06). In 9 of
    10 quarters (p 0.01).
  - After costs it makes money on 1m: +0.09R a trade (0.3 back), +0.14-0.18R at 1:1; made-up -0.01
    and +0.04.
  - The years before on 5m: the same gap (+0.09R), but the profit there depends on the reading
    (+0.07R on the candle path, -0.00R in the worst case).
  - Not everywhere: EUR/USD shows it too (+0.11R over made-up); BTC, USD/JPY and Nasdaq do not.
    Gold in euros and yen: +0.03 / +0.04 (se 0.05).
  - A lead, not an edge: the 1m candles are the period the idea came from.
  - THE OLD YEARS (out of sample, Jan 2006 - Jun 2024, rules fixed before the run): PASS AS A TRADE,
    all six tests. Round 74.7% against made-up 67.4% (1,543 / 5,344 trades), +0.11R (t 5.8), in
    19 of 19 years; +0.08R a trade after costs (+0.05 in the worst reading), positive every year.
    Thin: $0.41 an ounce of extra slippage a trade erases it ($0.26 in the worst reading). Bigger
    round numbers show more; levels unseen for 90+ days show nothing.

THE OLD YEARS -- the out-of-sample test. Everything below was FIXED BEFORE THE RUN (23 Nov 2026,
before any trade was run on those years). The user: "yes run it on the older 1m data".
  - Candles: Dukascopy's 1m gold from before Jul 2024, in data/xauusd_1m_old -- NOT data/xauusd_1m,
    because break_retest and level_bounce load gold there from May 2024 to warm up, and May-Jun
    2024 in that folder would change their results:
        python -m experiments.dukascopy_1m XAU/USD data/xauusd_1m_old 2003-01 2024-06
  - WHICH YEARS (quality(), from the data alone). A year is used only if
      (a) its median week holds at least 90% of the candles of a median 2025 week (Dukascopy writes
          no candle for a minute without a tick, so thin data shows as missing minutes);
      (b) at least 99% of its hours agree with Dukascopy's own hourly file (data/xauusd_1h): the 1m
          candles' high and low within $0.05 or 0.01% of the hour's (missing ticks show here too);
      (c) it has at most 10 one-minute spikes: a high (low) more than 0.5 DATR beyond every close
          within 5 candles either side.
    The old years are one stretch: from the first year after the last one that fails, to Jun 2024.
    THE ANSWER (quality(), run on the data alone): 2006 to Jun 2024. 2003-2005 are thin -- a median
    week holds 48% / 60% / 80% of a 2025 week's candles -- and every year from 2006 passes all
    three (coverage 0.95-1.05, agreement >= 99.97%, at most 2 spikes a year).
  - THE TRADE, the levels, the made-up levels, the cost ($0.20) and the five readings exactly as
    above (09a6353). The halves split at the old stretch's own median candle.
  - PASS -- the run past is real -- if ALL of these hold:
      1. pooled, the headline (target 0.15 DATR beyond, stop 0.3 back, the candle path): round
         beats made-up with t >= 2 (the difference over its week-clustered standard error);
      2. round beats made-up under the best and under the worst reading too;
      3. by year (years with at least 20 round trades): round beats made-up in more years than not,
         with a sign test p < 0.05.
    PASS AS A TRADE if these hold too:
      4. pooled round R after the cost > 0 under the worst reading;
      5. round R after the cost > 0 in more than half of those years (the candle path);
      6. pooled round R after the cost > 0 with the best 1% of the round trades taken out.
    Reported, not judged: the 1:1 trade; by period, side and step; the slippage that would erase
    the profit.

    python -m experiments.round_numbers_1m           (~1 min; the 2024-26 test)
    python -m experiments.round_numbers_1m old       (the old years; quality() first)
    G = Gold1m(); G.headline() / .placebo() / .others() / .sides() / .steps() / .quarters()
    / .survivors() / .decided() / .how_far();  example(4000, "2026-10-23 01:00", "2026-10-23 03:00")
"""
from __future__ import annotations

import math
import sys
import time
from pathlib import Path
from typing import Dict, Optional

import numpy as np
import pandas as pd
from numba import njit

from experiments import round_numbers_more as M
from experiments import round_numbers_study as R
from experiments.break_retest import _first
from experiments.fvg_magnet import daily_atr_on

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "experiments" / "results" / "round_numbers" / "gold_1m"
START, END = "2024-07-01", "2026-11-11"     # the 1m folder's span (the 5m cache ends 11 Nov)
STEPS = R.MARKETS["Gold"]["steps"]          # 50 100 500 1000, each used where it is >= 1 DATR
# one round trip in price (the 5m study's; Nasdaq's from experiments/break_retest.py)
COSTS = {"Gold": R.MARKETS["Gold"]["cost"], "BTC": R.MARKETS["BTC"]["cost"],
         "EURUSD": R.MARKETS["EURUSD"]["cost"], "USDJPY": R.MARKETS["USDJPY"]["cost"],
         "NAS100": 1.5}
RUNS = M.RUNS                               # (target beyond, stop back) in DATR, fixed before
RULES = {3: "candle path (MT5)", 1: "best case", 2: "worst case", 0: "certain only",
         4: "as the 5m study"}
HEADLINE = 3
HORIZON = {"1m": 1440, "5m": 288, "5m before": 288, "1m old": 1440}   # 24 hours of candles
BEFORE = ("2021-08-01", START)              # "5m before": the 5m cache's years before the 1m data
FOLDERS = {"Gold": "data/xauusd_1m", "EURUSD": "data/eurusd_1m", "USDJPY": "data/usdjpy_1m",
           "NAS100": "data/nas100_1m", "Gold old": "data/xauusd_1m_old"}
PLACEBO = ("Gold/EUR", "Gold/JPY")          # gold in euros and in yen, the same 1m candles
OTHERS = ("BTC", "EURUSD", "USDJPY", "NAS100")   # the project's other 1m markets, same dates
HOW_FAR = (0.05, 0.1, 0.15, 0.2, 0.3)       # DESCRIBED: targets beyond the level, stop 0.3 back


# ═════════════════════════════════════════════════════════════════════════════════════════════
# CANDLES
# ═════════════════════════════════════════════════════════════════════════════════════════════
def _folder(key: str) -> pd.DataFrame:
    from experiments.dukascopy_1m import load
    df = load(ROOT / FOLDERS[key])[["open_time", "open", "high", "low", "close"]].copy()
    df["open_time"] = pd.to_datetime(df["open_time"], utc=True)
    return df.dropna().drop_duplicates("open_time").sort_values("open_time").reset_index(drop=True)


def _cut(df: pd.DataFrame, start: str = START, end: str = END) -> pd.DataFrame:
    t = df["open_time"]
    df = df[(t >= pd.Timestamp(start, tz="UTC")) & (t < pd.Timestamp(end, tz="UTC"))]
    return df.reset_index(drop=True)


def load(name: str = "Gold", base: str = "1m") -> pd.DataFrame:
    """Candles of START..END with the day's range (A) and fx = what one dollar of cost is in this
    market's prices (1 except for gold in another currency): "Gold" on 1m or 5m (the cache),
    "Gold/EUR" or "Gold/JPY" on 1m, or one of OTHERS on 1m; "Gold" on "5m before" = the 5m
    cache's years BEFORE the 1m data."""
    if name == "Gold" and base in ("5m", "5m before"):
        df = pd.read_parquet(ROOT / "data" / f"{R.MARKETS['Gold']['file']}.parquet",
                             columns=["open_time", "open", "high", "low", "close"])
        df["open_time"] = pd.to_datetime(df["open_time"], utc=True)
        df = df.drop_duplicates("open_time").sort_values("open_time").reset_index(drop=True)
        df = _cut(df) if base == "5m" else _cut(df, *BEFORE)
        df["fx"] = 1.0
    elif name == "Gold" and base == "1m":
        df = _cut(_folder("Gold"))
        df["fx"] = 1.0
    elif name == "Gold" and base == "1m old":
        df = _cut(_folder("Gold old"), OLD_START, OLD_END)
        df["fx"] = 1.0
    elif name in PLACEBO and base == "1m":
        pair, how = M.CURRENCIES[name.split("/")[1]]
        usd = _cut(_folder("Gold"))
        df = M.convert(usd, _cut(_folder(pair)), how)
        df = df.merge(usd[["open_time", "close"]].rename(columns={"close": "usd"}), on="open_time")
        df["fx"] = df["close"] / df["usd"]
        df = df.drop(columns="usd")
    elif name == "BTC" and base == "1m":
        df = pd.read_parquet(ROOT / "data" / "binance_spot_BTCUSDT_1m.parquet",
                             columns=["open_time", "open", "high", "low", "close"])
        df["open_time"] = pd.to_datetime(df["open_time"], utc=True)
        df = _cut(df.drop_duplicates("open_time").sort_values("open_time").reset_index(drop=True))
        df["fx"] = 1.0
    elif name in OTHERS and base == "1m":
        df = _cut(_folder(name))
        df["fx"] = 1.0
    else:
        raise KeyError(f"{name} on {base}")
    df["A"] = daily_atr_on(df, name)
    return df


def steps_for(name: str, df: pd.DataFrame) -> tuple:
    """The 5m study's grids where it had them; the round steps of the prices elsewhere."""
    if name in R.MARKETS:
        return R.MARKETS[name]["steps"]
    return M.round_steps(df["close"])


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE TRADE, UNDER EACH READING OF THE FILL CANDLE
# ═════════════════════════════════════════════════════════════════════════════════════════════
@njit(cache=True)
def _run_read(o, h, l, c, k_ev, L, side, A, run, back, horizon, rule):
    """RUN THROUGH on every approach k (price within 0 of L, coming from side +1 = above): in WITH
    the move at L -- a stop order, filled at the open if the candle opened beyond L -- target
    run x DATR beyond L, stop back x DATR back on the near side, out at the close after `horizon`
    candles. The fill candle and a later candle reaching both are read by `rule` (module
    docstring). Returns filled, R (gross), risk, entry, exit candle, exit price."""
    q = k_ev.shape[0]
    n = c.shape[0]
    filled = np.zeros(q, np.bool_)
    r = np.full(q, np.nan)
    risk = np.full(q, np.nan)
    ent = np.full(q, np.nan)
    ex = np.full(q, -1, np.int64)
    xp = np.full(q, np.nan)
    for i in range(q):
        k = k_ev[i]
        s = side[i]                          # +1: came from above, so the trade is a SHORT
        d = -s
        a = A[i]
        if k < 0 or k >= n or not (a > 0.0):
            continue
        stp = L[i] + s * back * a
        tgt = L[i] + d * run * a
        # an open AT or beyond the level fills there, and then the whole candle follows the fill
        if s > 0:
            if l[k] > L[i]:
                continue
            gap = o[k] <= L[i]
        else:
            if h[k] < L[i]:
                continue
            gap = o[k] >= L[i]
        e = o[k] if gap else L[i]
        if d * (tgt - e) <= 0.0:             # opened past the target already: nothing to win
            continue
        if d * (e - stp) <= 0.0:             # (cannot happen for a stop order; a guard)
            continue
        rk = abs(e - stp)
        filled[i] = True
        risk[i] = rk
        ent[i] = e
        if d < 0:
            adverse, favour = h[k] >= stp, l[k] <= tgt
            c_adv, c_fav = c[k] >= stp, c[k] <= tgt
        else:
            adverse, favour = l[k] <= stp, h[k] >= tgt
            c_adv, c_fav = c[k] <= stp, c[k] >= tgt
        px = np.nan
        if rule == 3:
            # the candle's own path (green open -> low -> high -> close, red open -> high ->
            # low -> close): walk what is left of it after the fill
            bull = c[k] >= o[k]
            if gap:                          # filled at the open: the whole candle follows
                if bull:
                    a1, a2, a3 = l[k], h[k], c[k]
                else:
                    a1, a2, a3 = h[k], l[k], c[k]
            elif s > 0:                      # falling into L: filled on the way down
                if bull:                     # open -> low (the fill on the way) -> high -> close
                    a1, a2, a3 = l[k], h[k], c[k]
                else:                        # open -> high -> low (the fill) -> close
                    a1, a2, a3 = l[k], c[k], c[k]
            else:                            # rising into L: filled on the way up
                if bull:                     # open -> low -> high (the fill) -> close
                    a1, a2, a3 = h[k], c[k], c[k]
                else:                        # open -> high (the fill on the way) -> low -> close
                    a1, a2, a3 = h[k], l[k], c[k]
            w = _first(a1, a2, a3, d, stp, tgt)
            if w == 1:
                px = stp
            elif w == 2:
                px = tgt
        elif rule == 4:                      # the earlier studies' reading
            if adverse:
                px = stp
            elif c_fav:
                px = tgt
        else:
            if gap:                          # the whole candle came after the fill
                a_ok = adverse
            elif rule == 2:
                a_ok = adverse
            else:                            # its high (a short's) may have come BEFORE the fill
                a_ok = c_adv
            f_ok = favour                    # a stop order's best price came after the fill
            if a_ok and f_ok:
                px = tgt if rule == 1 else stp
            elif a_ok:
                px = stp
            elif f_ok:
                px = tgt
        last = k
        if px != px:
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
                if hs and ht:
                    if rule == 1:
                        px = tgt
                    elif rule == 3:          # green: the low came first
                        low_first = c[j] >= o[j]
                        px = stp if low_first == (d > 0) else tgt
                    else:
                        px = stp
                    break
                if hs:
                    px = stp
                    break
                if ht:
                    px = tgt
                    break
            if px != px:
                px = c[last]
        r[i] = d * (px - e) / rk
        ex[i] = last
        xp[i] = px
    return filled, r, risk, ent, ex, xp


KEEP = ["market", "step", "grid", "cls", "own", "side", "bucket", "recent", "fresh90", "fresh365",
        "half", "t_ns", "level", "A", "k"]


def trades_for(name: str, df: pd.DataFrame, ev: pd.DataFrame, base: str,
               runs=RUNS, rules=tuple(RULES)) -> pd.DataFrame:
    """The trade on every approach, for each (target, stop) and each reading of the fill candle.
    `ev` = approaches at margin 0 (round_numbers_study.events_for)."""
    if ev.empty:
        return pd.DataFrame()
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    k = ev["k"].to_numpy(np.int64)
    L = ev["level"].to_numpy(float)
    side = ev["side"].to_numpy(np.int64)
    a = ev["A"].to_numpy(float)
    fx = df["fx"].to_numpy(float)[k] if "fx" in df else np.ones(len(k))
    cost = COSTS[name.split("/")[0]] * fx            # gold in euros pays gold's dollar cost
    parts = []
    for run, back in runs:
        for rule in rules:
            f, r, rk, e, x, px = _run_read(o, h, l, c, k, L, side, a, run, back,
                                           HORIZON[base], rule)
            y = ev.loc[f, KEEP].reset_index(drop=True)
            y["ev"] = np.flatnonzero(f)
            y["run"], y["back"], y["rule"] = run, back, rule
            y["r"], y["risk"], y["entry"], y["x"], y["exit"] = r[f], rk[f], e[f], x[f], px[f]
            y["cost_r"] = cost[f] / rk[f]
            parts.append(y)
    out = pd.concat(parts, ignore_index=True)
    out["net"] = out["r"] - out["cost_r"]
    out["win"] = out["r"] > 0
    out["placebo_r"] = np.nan
    out["base"] = base
    return out


def split_date() -> str:
    """The halves: before / after the 1m gold data's median candle."""
    return M.median_split(load("Gold", "1m"))


def run(verbose: bool = True) -> None:
    """Every market and base: the two fixed trades under all five readings, and the described
    how-far sweep on 1m gold."""
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    split = split_date()
    parts, far = [], []
    for name, base in ([("Gold", "1m"), ("Gold", "5m"), ("Gold", "5m before")]
                       + [(p, "1m") for p in PLACEBO] + [(m, "1m") for m in OTHERS]):
        df = load(name, base)
        # the years before have their own halves: the 1m split falls after all of them
        sp = M.median_split(df) if base == "5m before" else split
        ev = R.events_for(name, df, 0.0, "5m", steps=steps_for(name, df), split=sp)
        parts.append(trades_for(name, df, ev, base))
        if name == "Gold":
            far.append(trades_for(name, df, ev, base, runs=[(x, 0.3) for x in HOW_FAR],
                                  rules=(1, 2, 3)))
        if verbose:
            print(f"  {name} {base}: {len(df):,} candles, {len(ev):,} approaches "
                  f"({time.time() - t0:.0f} s)", flush=True)
    pd.concat(parts, ignore_index=True).to_parquet(OUT / "trades.parquet", index=False)
    pd.concat(far, ignore_index=True).to_parquet(OUT / "how_far.parquet", index=False)
    (OUT / "split.txt").write_text(split)
    if verbose:
        G = Gold1m()
        with pd.option_context("display.width", 250, "display.max_columns", 30):
            for k in ("headline", "placebo", "others", "decided", "quarters", "survivors",
                      "sides", "steps", "how_far"):
                print(f"\n== {k}\n{getattr(G, k)().to_string()}")


# ═════════════════════════════════════════════════════════════════════════════════════════════
# READING IT
# ═════════════════════════════════════════════════════════════════════════════════════════════
def _pick(tr: pd.DataFrame, base: str = "1m", market: str = "Gold", run_back=(0.15, 0.3),
          rule: int = HEADLINE, fresh: Optional[str] = None) -> pd.DataFrame:
    x = tr[(tr["base"] == base) & (tr["market"] == market) & (tr["run"] == run_back[0])
           & (tr["back"] == run_back[1]) & (tr["rule"] == rule)]
    return R._sel(x, fresh)


def compare(x: pd.DataFrame) -> dict:
    """Round levels against made-up ones (round_numbers_study.compare, without a placebo)."""
    c = R.compare(x)
    c.pop("placebo R")
    return c


def _setting(rb) -> str:
    return f"{rb[0]:g} beyond / {rb[1]:g} back"


def headline_table(tr: pd.DataFrame, fresh: Optional[str] = None,
                   rules=(3, 1, 2, 0, 4)) -> pd.DataFrame:
    """Gold, round vs made-up, per setting, base and reading of the fill candle."""
    rows = {}
    for rb in RUNS:
        for base in ("1m", "5m", "5m before"):
            for rule in rules:
                x = _pick(tr, base, "Gold", rb, rule, fresh)
                if len(x):
                    rows[(_setting(rb), base, RULES[rule])] = compare(x)
    return pd.DataFrame(rows).T


def placebo_table(tr: pd.DataFrame, fresh: Optional[str] = None,
                  rules=(3, 1, 2)) -> pd.DataFrame:
    """The same trade on gold in dollars, euros and yen, on the same 1m candles."""
    rows = {}
    for rb in RUNS:
        for mk in ("Gold",) + PLACEBO:
            for rule in rules:
                x = _pick(tr, "1m", mk, rb, rule, fresh)
                if len(x):
                    rows[(_setting(rb), mk, RULES[rule])] = compare(x)
    return pd.DataFrame(rows).T


def others_table(tr: pd.DataFrame, fresh: Optional[str] = None,
                 rules=(3, 1, 2)) -> pd.DataFrame:
    """The same trade on the project's other 1m markets, same dates, each with its own costs."""
    rows = {}
    for rb in RUNS:
        for mk in ("Gold",) + OTHERS:
            for rule in rules:
                x = _pick(tr, "1m", mk, rb, rule, fresh)
                if len(x):
                    rows[(_setting(rb), mk, RULES[rule])] = compare(x)
    return pd.DataFrame(rows).T


def side_table(tr: pd.DataFrame, rb=(0.15, 0.3), rules=(3, 1, 2)) -> pd.DataFrame:
    rows = {}
    for rule in rules:
        for sname, s in (("falling into it (a sell)", 1), ("rising into it (a buy)", -1)):
            x = _pick(tr, "1m", "Gold", rb, rule)
            rows[(RULES[rule], sname)] = compare(x[x["side"] == s])
    return pd.DataFrame(rows).T


def step_table(tr: pd.DataFrame, rb=(0.15, 0.3), rules=(3, 1, 2)) -> pd.DataFrame:
    """Each real level in its own class's grid, against that grid's made-up levels."""
    rows = {}
    for rule in rules:
        x = _pick(tr, "1m", "Gold", rb, rule)
        for S, y in x.groupby("step"):
            rows[(RULES[rule], S)] = compare(y)
    return pd.DataFrame(rows).T


def sign_p(k: int, n: int) -> float:
    """P(at least k of n coin flips come up heads)."""
    return sum(math.comb(n, i) for i in range(k, n + 1)) / 2.0 ** n


def quarter_rows(x: pd.DataFrame) -> pd.DataFrame:
    """Round vs made-up in each calendar quarter."""
    x = x[x["own"]]
    q = pd.to_datetime(x["t_ns"], utc=True).dt.tz_convert(None).dt.to_period("Q").astype(str)
    rows = {}
    for qn, y in x.groupby(q):
        r, f = y[y["grid"] == 0], y[y["grid"] > 0]
        rows[qn] = {"round trades": len(r), "fake trades": len(f),
                    "round win %": round(100 * r["win"].mean(), 1) if len(r) else np.nan,
                    "fake win %": round(100 * f["win"].mean(), 1) if len(f) else np.nan,
                    "round R": round(r["net"].mean(), 3) if len(r) else np.nan,
                    "fake R": round(f["net"].mean(), 3) if len(f) else np.nan}
        rows[qn]["round - fake"] = round(rows[qn]["round R"] - rows[qn]["fake R"], 3)
    return pd.DataFrame(rows).T


def quarter_table(tr: pd.DataFrame, rules=(3, 1, 2), min_n: int = 5,
                  bases=("1m", "5m before")) -> pd.DataFrame:
    """Per setting and reading: in how many quarters round beat made-up, and made money, with the
    chance of that many or more from coin flips (1m gold, and the 5m years before it)."""
    rows = {}
    for base, rb, rule in [(b, x, y) for b in bases for x in RUNS for y in rules]:
        qt = quarter_rows(_pick(tr, base, "Gold", rb, rule))
        if qt.empty:
            continue
        qt = qt[(qt["round trades"] >= min_n) & (qt["fake trades"] >= min_n)]
        n = len(qt)
        beat = int((qt["round - fake"] > 0).sum())
        pos = int((qt["round R"] > 0).sum())
        rows[(base, _setting(rb), RULES[rule])] = {
            "quarters": n, "round beats made-up": beat, "p (sign test)": round(sign_p(beat, n), 3),
            "round makes money": pos, "made-up makes money": int((qt["fake R"] > 0).sum())}
    return pd.DataFrame(rows).T


SCOPES = {"1m gold": ("1m", ("Gold",)), "5m gold, same dates": ("5m", ("Gold",)),
          "5m gold, the years before": ("5m before", ("Gold",)),
          "1m gold, the old years": ("1m old", ("Gold",)),
          "1m, gold + the other four": ("1m", ("Gold",) + OTHERS)}


def survivor_table(tr: pd.DataFrame, rules=(3, 1, 2), min_n: int = 5) -> pd.DataFrame:
    """Cells (market x step x side) where round beats made-up in BOTH halves -- by chance n/4 of
    them -- and where round also makes money after costs in both."""
    rows = {}
    for scope, (base, markets) in SCOPES.items():
        for rb in RUNS:
            for rule in rules:
                x = pd.concat([_pick(tr, base, mk, rb, rule) for mk in markets])
                x = x[x["own"]]
                n = beat = paid = 0
                for _, y in x.groupby(["market", "step", "side"]):
                    ok, ok2 = True, True
                    for hh in ("train", "fwd"):
                        r = y[(y["grid"] == 0) & (y["half"] == hh)]
                        f = y[(y["grid"] > 0) & (y["half"] == hh)]
                        if len(r) < min_n or len(f) < min_n:
                            ok = None
                            break
                        ok &= r["net"].mean() > f["net"].mean()
                        ok2 &= ok and r["net"].mean() > 0
                    if ok is None:
                        continue
                    n += 1
                    beat += bool(ok)
                    paid += bool(ok2)
                rows[(scope, _setting(rb), RULES[rule])] = {
                    "cells": n, "round beats made-up in both halves": beat,
                    "chance": round(n / 4, 1), "...and makes money in both": paid}
    return pd.DataFrame(rows).T


def decided_table(tr: pd.DataFrame) -> pd.DataFrame:
    """How many trades the reading of the candles DECIDES: R differs between best and worst."""
    rows = {}
    for base in ("1m", "5m", "5m before", "1m old"):
        for rb in RUNS:
            x = tr[(tr["base"] == base) & (tr["market"] == "Gold") & (tr["run"] == rb[0])
                   & (tr["back"] == rb[1]) & tr["own"]]
            b = x[x["rule"] == 1].set_index("ev")
            if b.empty:
                continue
            w = x[x["rule"] == 2].set_index("ev").reindex(b.index)
            diff = ~np.isclose(b["r"].to_numpy(), w["r"].to_numpy())
            rnd = (b["grid"] == 0).to_numpy()
            rows[(base, _setting(rb))] = {
                "trades": len(b),
                "decided by the reading, round %": round(100 * diff[rnd].mean(), 1),
                "made-up %": round(100 * diff[~rnd].mean(), 1)}
    return pd.DataFrame(rows).T


def how_far_table(hf: pd.DataFrame, rules=(3, 1, 2), bases=("1m", "5m")) -> pd.DataFrame:
    """DESCRIBED, not tested: how often price runs X DATR past the level before coming 0.3 back,
    at round and at made-up levels (any visit)."""
    rows = {}
    for base in bases:
        for rule in rules:
            for run in HOW_FAR:
                x = hf[(hf["base"] == base) & (hf["run"] == run) & (hf["rule"] == rule)
                       & hf["own"]]
                r, f = x[x["grid"] == 0], x[x["grid"] > 0]
                se = R._boot_diff(r["win"].to_numpy(float), R._cl(r), f["win"].to_numpy(float),
                                  R._cl(f))
                rows[(base, RULES[rule], run)] = {
                    "round %": round(100 * r["win"].mean(), 1),
                    "made-up %": round(100 * f["win"].mean(), 1),
                    "difference (pts)": round(100 * (r["win"].mean() - f["win"].mean()), 1),
                    "se (pts)": round(100 * se, 1) if se == se else np.nan,
                    "a coin flip %": round(100 * 0.3 / (run + 0.3), 1)}
    t = pd.DataFrame(rows).T
    t.index.names = ["candles", "reading", "DATR past"]
    return t


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE OLD YEARS (out of sample: the rules in the module docstring were fixed before the run)
# ═════════════════════════════════════════════════════════════════════════════════════════════
OLD_END = START                       # the old years end where the first test began
QUALITY = dict(coverage=0.90, agree=0.99, spikes=10)   # a year's data is used only if all hold
SPIKE_ATR, SPIKE_SPAN = 0.5, 5        # a spike: this many DATR beyond every close this many either side
AGREE_TOL = (0.05, 1e-4)              # dollars, or this share of the price, whichever is larger
MIN_YEAR_TRADES = 20                  # a year counts in the by-year tests with this many round trades
# five-year blocks (a label only: 2003-05 hold no candles the data check let through)
PERIODS = {"2006-09": (2003, 2009), "2010-14": (2010, 2014), "2015-19": (2015, 2019),
           "2020-24": (2020, 2024)}
# THE DATA CHECK'S ANSWER (quality(), 23 Nov 2026, before any trade was run on the old years):
# 2003-2005 are thin -- a median week holds 48% / 60% / 80% of a 2025 week's candles -- and every
# year from 2006 passes all three tests (coverage 0.95-1.05, agreement >= 99.97%, <= 2 spikes)
OLD_START = "2006-01-01"


def _weeks(t: pd.Series) -> pd.Series:
    return t.dt.tz_convert(None).dt.to_period("W")


def spikes(df: pd.DataFrame, A: np.ndarray, span: int = SPIKE_SPAN,
           k: float = SPIKE_ATR) -> np.ndarray:
    """True where a candle's high (low) is more than k DATR beyond every close within `span`
    candles either side: a price nothing near it confirms."""
    c = df["close"].reset_index(drop=True)
    r = c[::-1].reset_index(drop=True)
    hi = np.fmax(c.shift(1).rolling(span, min_periods=1).max().to_numpy(),
                 r.shift(1).rolling(span, min_periods=1).max().to_numpy()[::-1])
    lo = np.fmin(c.shift(1).rolling(span, min_periods=1).min().to_numpy(),
                 r.shift(1).rolling(span, min_periods=1).min().to_numpy()[::-1])
    A = np.asarray(A, float)
    with np.errstate(invalid="ignore"):
        return (df["high"].to_numpy(float) - hi > k * A) | (lo - df["low"].to_numpy(float) > k * A)


def hour_agreement(m1: pd.DataFrame, h1: pd.DataFrame, tol=AGREE_TOL) -> pd.Series:
    """Per hour both files have: are the 1m candles' high and low the hourly file's?"""
    g = (m1.assign(hour=m1["open_time"].dt.floor("h")).groupby("hour")
         .agg(high=("high", "max"), low=("low", "min")))
    x = g.join(h1.set_index("open_time")[["high", "low"]], rsuffix="_h", how="inner")
    t = np.maximum(tol[0], tol[1] * x["high_h"])
    return ((x["high"] - x["high_h"]).abs() <= t) & ((x["low"] - x["low_h"]).abs() <= t)


def quality(m1: Optional[pd.DataFrame] = None, h1: Optional[pd.DataFrame] = None,
            ref_week: Optional[float] = None) -> pd.DataFrame:
    """One row per year of the old 1m candles: coverage (its median week against a median 2025
    week), agreement with the hourly file, spikes, and whether the year passes QUALITY."""
    if m1 is None:
        m1 = _folder("Gold old")
    if h1 is None:
        h1 = M._hourly("data/xauusd_1h")
    if ref_week is None:
        ref = _folder("Gold")
        ref = ref[ref["open_time"].dt.year == 2025]
        ref_week = float(ref.groupby(_weeks(ref["open_time"])).size().median())
    sp = spikes(m1, daily_atr_on(m1, "Gold"))
    agree = hour_agreement(m1, h1)
    yr = m1["open_time"].dt.year.to_numpy()
    rows = {}
    for y in np.unique(yr):
        x = m1[yr == y]
        wk = x.groupby(_weeks(x["open_time"])).size()
        ag = agree[agree.index.year == y]
        rows[int(y)] = {"candles": len(x), "median week": int(wk.median()),
                        "coverage": round(float(wk.median()) / ref_week, 3),
                        "hours checked": len(ag),
                        "agree": round(float(ag.mean()), 4) if len(ag) else np.nan,
                        "spikes": int(sp[yr == y].sum())}
    q = pd.DataFrame(rows).T
    q["passes"] = ((q["coverage"] >= QUALITY["coverage"]) & (q["agree"] >= QUALITY["agree"])
                   & (q["spikes"] <= QUALITY["spikes"]))
    return q


def old_window(q: pd.DataFrame) -> Optional[str]:
    """The old stretch: from the first year after the last one that fails, to OLD_END."""
    bad = [y for y, ok in q["passes"].items() if not ok]
    ys = [y for y in q.index if not bad or y > max(bad)]
    return f"{min(ys)}-01-01" if ys else None


def run_old(verbose: bool = True) -> None:
    """The old years: the two fixed trades under all five readings, and the described how-far
    sweep, exactly as run() does for 2024-26."""
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    df = load("Gold", "1m old")
    split = M.median_split(df)
    ev = R.events_for("Gold", df, 0.0, "5m", steps=STEPS, split=split)
    tr = trades_for("Gold", df, ev, "1m old")
    hf = trades_for("Gold", df, ev, "1m old", runs=[(x, 0.3) for x in HOW_FAR], rules=(1, 2, 3))
    tr.to_parquet(OUT / "trades_old.parquet", index=False)
    hf.to_parquet(OUT / "how_far_old.parquet", index=False)
    (OUT / "split_old.txt").write_text(split)
    if verbose:
        print(f"  Gold 1m {OLD_START[:4]}-{OLD_END[:7]}: {len(df):,} candles, {len(ev):,} "
              f"approaches, split {split} ({time.time() - t0:.0f} s)", flush=True)
        G = Gold1m()
        with pd.option_context("display.width", 250, "display.max_columns", 30):
            for k in ("old_verdict", "old_years", "old_periods", "old_slippage", "old_decided",
                      "old_how_far"):
                print(f"\n== {k}\n{getattr(G, k)().to_string()}")


def year_rows(x: pd.DataFrame) -> pd.DataFrame:
    """Round vs made-up in each calendar year."""
    x = x[x["own"]]
    y = pd.to_datetime(x["t_ns"], utc=True).dt.year
    rows = {}
    for yy, z in x.groupby(y):
        r, f = z[z["grid"] == 0], z[z["grid"] > 0]
        rows[int(yy)] = {"round trades": len(r), "fake trades": len(f),
                         "round win %": round(100 * r["win"].mean(), 1) if len(r) else np.nan,
                         "fake win %": round(100 * f["win"].mean(), 1) if len(f) else np.nan,
                         "round R": round(r["net"].mean(), 3) if len(r) else np.nan,
                         "fake R": round(f["net"].mean(), 3) if len(f) else np.nan,
                         "DATR $": round(float(z["A"].median()), 1)}
        rows[int(yy)]["round - fake"] = round(rows[int(yy)]["round R"] - rows[int(yy)]["fake R"], 3)
    return pd.DataFrame(rows).T


def old_year_table(tr: pd.DataFrame, rb=(0.15, 0.3)) -> pd.DataFrame:
    """One row per old year: trades and win rates on the candle path, round - made-up under the
    path, best and worst readings, and round R after costs under the path and worst readings."""
    path = year_rows(_pick(tr, "1m old", "Gold", rb, 3))
    if path.empty:
        return path
    best = year_rows(_pick(tr, "1m old", "Gold", rb, 1))
    worst = year_rows(_pick(tr, "1m old", "Gold", rb, 2))
    out = path[["round trades", "fake trades", "round win %", "fake win %", "DATR $"]].copy()
    out["round - fake (path)"] = path["round - fake"]
    out["(best)"] = best["round - fake"]
    out["(worst)"] = worst["round - fake"]
    out["round R (path)"] = path["round R"]
    out["round R (worst)"] = worst["round R"]
    return out


def old_period_table(tr: pd.DataFrame, rules=(3, 1, 2)) -> pd.DataFrame:
    """Round vs made-up per period of years, per setting and reading."""
    rows = {}
    for rb in RUNS:
        for name, (a, b) in PERIODS.items():
            for rule in rules:
                x = _pick(tr, "1m old", "Gold", rb, rule)
                y = pd.to_datetime(x["t_ns"], utc=True).dt.year
                x = x[(y >= a) & (y <= b)]
                if (x["own"] & (x["grid"] == 0)).sum() >= 3:
                    rows[(_setting(rb), name, RULES[rule])] = compare(x)
        for rule in rules:
            x = _pick(tr, "1m old", "Gold", rb, rule)
            if len(x):
                rows[(_setting(rb), "all old years", RULES[rule])] = compare(x)
    return pd.DataFrame(rows).T


def slippage(x: pd.DataFrame) -> dict:
    """The extra slippage per trade, beyond the cost already counted, that would bring the
    round-number trade to zero -- and to the made-up level's R -- in dollars and in DATR."""
    x = x[x["own"]]
    r, f = x[x["grid"] == 0], x[x["grid"] > 0]
    if r.empty:
        return {}
    inv = (1.0 / r["risk"]).mean()
    inv_a = (r["A"] / r["risk"]).mean()
    to0 = r["net"].mean()
    gap = r["net"].mean() - f["net"].mean() if len(f) else np.nan
    return {"round trades": len(r), "round R": round(to0, 3),
            "to zero, $": round(to0 / inv, 2), "to zero, DATR": round(to0 / inv_a, 3),
            "to made-up, $": round(gap / inv, 2), "median risk $": round(float(r["risk"].median()), 2)}


def old_slippage_table(tr: pd.DataFrame, rules=(3, 2)) -> pd.DataFrame:
    rows = {}
    for rb in RUNS:
        for rule in rules:
            x = _pick(tr, "1m old", "Gold", rb, rule)
            if x.empty:
                continue
            rows[(_setting(rb), RULES[rule], "all old years")] = slippage(x)
            y = pd.to_datetime(x["t_ns"], utc=True).dt.year
            for yy in sorted(y.unique()):
                rows[(_setting(rb), RULES[rule], int(yy))] = slippage(x[y == yy])
    return pd.DataFrame(rows).T


def verdict(tr: pd.DataFrame, base: str = "1m old") -> pd.DataFrame:
    """The six pre-registered criteria (module docstring) on the headline trade."""
    hb = (0.15, 0.3)
    c3, c1, c2 = (compare(_pick(tr, base, "Gold", hb, rule)) for rule in (3, 1, 2))
    t = c3["round - fake"] / c3["se"] if c3["se"] else np.nan
    yt = year_rows(_pick(tr, base, "Gold", hb, 3))
    yt = yt[yt["round trades"] >= MIN_YEAR_TRADES]
    n = len(yt)
    beat = int((yt["round - fake"] > 0).sum())
    pos = int((yt["round R"] > 0).sum())
    p = sign_p(beat, n) if n else np.nan
    x = _pick(tr, base, "Gold", hb, 3)
    v = np.sort(x[x["own"] & (x["grid"] == 0)]["net"].to_numpy(float))
    k = max(1, len(v) // 100)
    trim = float(v[:-k].mean()) if len(v) > k else np.nan
    rows = [
        ("1. pooled, the candle path: round - made-up, R", round(c3["round - fake"], 3),
         f"t = {t:.2f}, needs >= 2", bool(t >= 2)),
        ("2. the same, best / worst reading", f"{c1['round - fake']:+.3f} / {c2['round - fake']:+.3f}",
         "both > 0", bool(c1["round - fake"] > 0 and c2["round - fake"] > 0)),
        ("3. years where round beats made-up", f"{beat} of {n}",
         f"more than half, sign test p = {p:.3f} < 0.05", bool(n and beat > n / 2 and p < 0.05)),
        ("4. pooled round R after costs, worst reading", round(c2["round R"], 3), "> 0",
         bool(c2["round R"] > 0)),
        ("5. years where round R after costs > 0", f"{pos} of {n}", "more than half",
         bool(n and pos > n / 2)),
        ("6. pooled round R, best 1% taken out", round(trim, 3), "> 0", bool(trim > 0)),
    ]
    out = pd.DataFrame(rows, columns=["test", "value", "rule", "passes"]).set_index("test")
    real = bool(out["passes"].iloc[:3].all())
    trade = real and bool(out["passes"].iloc[3:].all())
    out.loc["VERDICT"] = ["", "PASS AS A TRADE" if trade else ("PASS" if real else "FAIL"), real]
    return out


class Gold1m:
    """Everything above on the saved run."""
    def __init__(self):
        self.tr = pd.read_parquet(OUT / "trades.parquet")
        self.hf = pd.read_parquet(OUT / "how_far.parquet")
        f = OUT / "trades_old.parquet"
        self.old = pd.read_parquet(f) if f.exists() else pd.DataFrame()
        f = OUT / "how_far_old.parquet"
        self.old_hf = pd.read_parquet(f) if f.exists() else pd.DataFrame()

    def old_verdict(self):
        return verdict(self.old)

    def old_years(self, rb=(0.15, 0.3)):
        return old_year_table(self.old, rb)

    def old_periods(self):
        return old_period_table(self.old)

    def old_slippage(self):
        return old_slippage_table(self.old)

    def old_decided(self):
        return decided_table(self.old)

    def old_survivors(self):
        return survivor_table(self.old).loc[["1m gold, the old years"]]

    def old_how_far(self):
        return how_far_table(self.old_hf, bases=("1m old",))

    def headline(self, fresh=None):
        return headline_table(self.tr, fresh)

    def placebo(self, fresh=None):
        return placebo_table(self.tr, fresh)

    def others(self, fresh=None):
        return others_table(self.tr, fresh)

    def sides(self):
        return side_table(self.tr)

    def steps(self):
        return step_table(self.tr)

    def quarters(self):
        return quarter_table(self.tr)

    def quarter_detail(self, rb=(0.15, 0.3), rule=HEADLINE, base="1m"):
        return quarter_rows(_pick(self.tr, base, "Gold", rb, rule))

    def survivors(self):
        return survivor_table(self.tr)

    def decided(self):
        return decided_table(self.tr)

    def how_far(self):
        return how_far_table(self.hf)


def example(level: float, start: str, end: str, rb=(0.15, 0.3), base: str = "1m"
            ) -> Dict[str, object]:
    """One round-number touch on 1m gold between start and end: the trade under each reading and
    the candles from the touch to its exit (base "1m old" for the old years)."""
    df = load("Gold", base)
    split = M.median_split(df)
    t = df["open_time"]
    w = df[(t >= pd.Timestamp(start, tz="UTC")) & (t < pd.Timestamp(end, tz="UTC"))]
    ev = R.events_for("Gold", df, 0.0, "5m", steps=STEPS, split=split)
    ev = ev[ev["own"] & (ev["level"] == level) & ev["k"].between(w.index.min(), w.index.max())]
    tr = trades_for("Gold", df, ev.reset_index(drop=True), base, runs=[rb])
    if tr.empty:
        return {"trade": tr}
    k = int(tr["k"].iloc[0])
    x = int(tr["x"].max())
    cols = ["open_time", "open", "high", "low", "close"]
    return {"trade": tr[["rule", "level", "side", "A", "entry", "risk", "r", "net", "x", "exit"]]
            .assign(rule=lambda d: d["rule"].map(RULES)),
            "candles": df.loc[max(k - 3, 0):x + 1, cols]}


if __name__ == "__main__":
    if "old" in sys.argv:
        run_old(verbose="-q" not in sys.argv)
    elif "quality" in sys.argv:
        q = quality()
        print(q.to_string())
        print("old window from:", old_window(q))
    else:
        run(verbose="-q" not in sys.argv)
