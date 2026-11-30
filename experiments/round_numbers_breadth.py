"""
ROUND NUMBERS ON MORE 1-MINUTE MARKETS, AND THE TARGET -- does the gold run-past trade work in
silver, platinum, copper, oil, three more currency pairs, the S&P 500 and EUR/USD's earlier years;
and is a target as far away as the stop (1:1) better than 0.15 DATR? (2026-12-01)

The user (30 Nov): the gold trade "will take too long to be fruitful". At a fixed risk of failing a
prop-firm challenge, its speed goes with trades x mean^2 / variance of R a trade. More markets
add trades; a better target may add edge. This is steps 2 and 3 of the plan.

WHAT WAS SEEN BEFORE, AND WHAT IS NEW. On hourly candles (2010-26, round_numbers_more) price ran
past a touched round number more often than past a made-up price in all 14 commodities, and on 5m
candles (2021-26) in all 7 markets; but on candles that coarse the candle that fills the order
often reaches the stop and the target too, and the trade paid only on gold 5m. On 1m candles the
same trade paid on gold (2024-26, then out of sample 2006-24 in 19 of 19 years) and showed on
EUR/USD 2024-26. THE 1m CANDLES OF EVERY MARKET HERE ARE NEW: none has been traded.

DATA: Dukascopy 1m candles (bid), one parquet a month, downloaded for this test
(experiments/dukascopy_1m.py), to the end of Nov 2026:
    Silver    XAG/USD          data/xagusd_1m     from 2014-07 (Dukascopy's first)
    Platinum  XPT.CMD/USD      data/xptusd_1m     from 2021-11
    Copper    COPPER.CMD/USD   data/copper_1m     from 2012-03
    WTI       E_Light          data/wti_1m        from 2012-01
    GBPUSD, AUDUSD, USDCAD     data/<pair>_1m     from 2012-01
    US500     E_SandP-500      data/us500_1m      from 2012-01 (hourly: data/us500_1h)
    EURUSD    EUR/USD          data/eurusd_1m_old 2012-01 .. 2024-06, the years BEFORE the 1m
              study's (kept apart from data/eurusd_1m, which the 1m study reads from Jul 2024)

EVERYTHING BELOW WAS FIXED BEFORE ANY TRADE WAS RUN ON THESE CANDLES.
  WHICH YEARS, from the data alone (quality(), the gold old years' check): a year is used only if
    (a) its median week holds >= 90% of the candles of the market's own median 2025 week;
    (b) >= 99% of its hours agree with Dukascopy's hourly file: the 1m candles' high and low within
        0.01% of the price of the hour's;
    (c) it has at most 10 one-minute spikes (a high or low 0.5 DATR beyond every close within 5
        candles either side).
    A market's window runs from the first year after its last failing year. THE ANSWER is in
    WINDOWS (filled in from quality() before any trade).
  LEVELS: FX pairs the 1m study's grid (0.005, 0.01, 0.05, 0.10); the others {0.5, 1, 5, 10} x every
    power of ten their prices span (round_numbers_more.round_steps); each grid used where its step
    is >= 1 DATR; made-up levels = each grid moved 3/8 and 5/8 of its step. As before.
  THE TRADE, unchanged: when price first touches a level after being 0.5 DATR away, a stop order AT
    the level in the direction of travel (filled at the open if the candle opened beyond it),
    target 0.15 DATR beyond the level, stop 0.3 DATR back, out at the close 1,440 candles later.
    The fill candle read the five ways of the 1m study; THE CANDLE PATH (MT5's "1 minute OHLC") is
    the headline, best and worst cases the checks.
  COSTS, one round trip, Exness-like as in the earlier studies: EURUSD 0.8 pip, GBPUSD 1.2, AUDUSD
    1.0, USDCAD 1.4 (htf_break_study); silver 8 bp of the price, copper 10, platinum 20, WTI 6
    (round_numbers_more); US500 1 bp (about 0.6 points at 6,000; NAS100's 1.5 points is 0.7 bp).
  PASS, per market -- the gold old years' six tests, on the headline (0.15 beyond, 0.3 back):
      1. pooled, the candle path: round - made-up with t >= 2 (week-clustered standard error);
      2. round - made-up > 0 under the best and the worst reading too;
      3. by year (years with >= 20 round trades): round beats made-up in more years than not, with
         a sign test p < 0.05;
    PASS AS A TRADE if also
      4. pooled round R after costs > 0 under the worst reading;
      5. round R after costs > 0 in more than half of those years (the candle path);
      6. pooled round R after costs > 0 with the best 1% of round trades taken out.
    By luck alone (no effect anywhere) test 1 passes in ~2% of markets: ~0.2 of these nine.
  THE TARGET (step 2): the challenger 1:1 -- 0.3 DATR beyond, stop 0.3 back -- was chosen on gold's
    OLD years, where its speed score was 48.8 against the original's 23.6 (+0.173R a trade against
    +0.081R). On gold 2024-26 it was 3.6 against 5.1 (+0.107R against +0.086R): seen already, so
    not a judge. JUDGED HERE: pooled over the markets that PASS AS A TRADE, 1:1 replaces the
    original if its speed score (trades x mean^2 / variance of R after costs, the candle path) is
    higher in at least 95% of 1,000 resamples of (market, week) clusters. If no market passes, it
    is reported, not judged.
  REPORTED, NOT JUDGED: by side, by step (do the big levels carry more?), the last 24 months
    (Dec 2024 - Nov 2026), round R after costs per year, and the trades a year each market adds.

RESULT (docs/WHAT_WORKS.md, "ROUND NUMBERS ON MORE 1-MINUTE MARKETS"): PASS (real, not a trade) in
3 of 9, all currency pairs -- EUR/USD 2013-24 round - made-up +0.083 (t 4.6, 12 of 12 years),
USD/CAD +0.053 (t 3.1), AUD/USD +0.048 (t 3.0) -- and PASS AS A TRADE in none: a pair's round trip
is 0.04-0.06R of the stop (gold's 0.01R); round R after costs -0.04..+0.02 in the pairs, -0.09..
-0.21 in the metals. GBP/USD, WTI, silver, copper, the S&P 500 and platinum FAIL. THE TARGET: no
market passes as a trade, so 1:1 is reported, not judged. Big levels carry nothing extra here.

    python -m experiments.round_numbers_breadth quality     (the data check, before any trade)
    python -m experiments.round_numbers_breadth             (the test)
    B = Breadth(); B.verdicts() / .markets() / .target() / .recent() / .steps() / .years(name)
"""
from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Dict, Optional

import numpy as np
import pandas as pd

from experiments import round_numbers_1m as G
from experiments import round_numbers_more as M
from experiments import round_numbers_study as R
from experiments.fvg_magnet import daily_atr_on

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "experiments" / "results" / "round_numbers" / "breadth"
END = "2026-12-01"
FX = R.FX                                     # (0.005, 0.01, 0.05, 0.10)
MARKETS: Dict[str, dict] = {
    "Silver":   dict(code="XAG/USD", folder="data/xagusd_1m", hourly="data/xagusd_1h",
                     start="2014-07", cost_bps=8.0),
    "Platinum": dict(code="XPT.CMD/USD", folder="data/xptusd_1m", hourly="data/xptusd_1h",
                     start="2021-11", cost_bps=20.0),
    "Copper":   dict(code="COPPER.CMD/USD", folder="data/copper_1m", hourly="data/copper_1h",
                     start="2012-03", cost_bps=10.0),
    "WTI":      dict(code="E_Light", folder="data/wti_1m", hourly="data/wti_1h",
                     start="2012-01", cost_bps=6.0),
    "GBPUSD":   dict(code="GBP/USD", folder="data/gbpusd_1m", hourly="data/gbpusd_1h",
                     start="2012-01", cost=0.00012, steps=FX),
    "AUDUSD":   dict(code="AUD/USD", folder="data/audusd_1m", hourly="data/audusd_1h",
                     start="2012-01", cost=0.00010, steps=FX),
    "USDCAD":   dict(code="USD/CAD", folder="data/usdcad_1m", hourly="data/usdcad_1h",
                     start="2012-01", cost=0.00014, steps=FX),
    "US500":    dict(code="E_SandP-500", folder="data/us500_1m", hourly="data/us500_1h",
                     start="2012-01", cost_bps=1.0),
    "EURUSD old": dict(code="EUR/USD", folder="data/eurusd_1m_old", hourly="data/eurusd_1h",
                       start="2012-01", cost=0.00008, steps=FX, end="2024-07-01",
                       ref="data/eurusd_1m"),          # its 2025 week: the recent folder's
}
# THE DATA CHECK'S ANSWER: the first day of each market's window (quality(), 1 Dec 2026, run on the
# candles alone before any trade; experiments/results/round_numbers/breadth/quality_*.csv). Why the
# early years fail: copper 2012-17 and 2019 thin (coverage 0.57-0.89; 2016 also 178 spikes); WTI
# 2014 (agreement 99.1%, 21 spikes) and 2017 (coverage 0.87); US500 2012 (agreement 98.8%) and
# 2015-18 thin (0.57-0.84); the FX pairs' 2012 (more candles than 2025, agreement ~97.5%).
WINDOWS: Dict[str, str] = {
    "Silver": "2014-01-01", "Platinum": "2021-01-01", "Copper": "2020-01-01", "WTI": "2018-01-01",
    "GBPUSD": "2013-01-01", "AUDUSD": "2013-01-01", "USDCAD": "2013-01-01", "US500": "2019-01-01",
    "EURUSD old": "2013-01-01",
}
QUALITY = G.QUALITY                           # coverage 0.90, agree 0.99, spikes 10
AGREE_REL = 1e-4                              # 0.01% of the price
RUNS = ((0.15, 0.3), (0.3, 0.3))              # the original, and the 1:1 challenger
HEADLINE_RUN, CHALLENGER = (0.15, 0.3), (0.3, 0.3)
RULES = (3, 1, 2)                             # candle path (headline), best, worst
MIN_YEAR_TRADES = G.MIN_YEAR_TRADES           # 20
RECENT = "2024-12-01"                         # the last 24 months
BOOT = 1000


# ═════════════════════════════════════════════════════════════════════════════════════════════
# CANDLES, COSTS, LEVELS
# ═════════════════════════════════════════════════════════════════════════════════════════════
def raw(name: str) -> pd.DataFrame:
    """Every 1m candle on disk for this market (no window yet)."""
    from experiments.dukascopy_1m import load
    m = MARKETS[name]
    df = load(ROOT / m["folder"])[["open_time", "open", "high", "low", "close"]].copy()
    df["open_time"] = pd.to_datetime(df["open_time"], utc=True)
    df = df.dropna().drop_duplicates("open_time").sort_values("open_time").reset_index(drop=True)
    end = pd.Timestamp(m.get("end", END), tz="UTC")
    return df[df["open_time"] < end].reset_index(drop=True)


def load(name: str, start: Optional[str] = None) -> pd.DataFrame:
    """The market's candles from its window's start (WINDOWS) with the day's range A."""
    df = raw(name)
    start = start or WINDOWS.get(name)
    if start is None:
        raise KeyError(f"{name}: no window yet -- run quality() first")
    df = df[df["open_time"] >= pd.Timestamp(start, tz="UTC")].reset_index(drop=True)
    df["A"] = daily_atr_on(df, name)
    return df


def cost_of(name: str, price: np.ndarray) -> np.ndarray:
    """One round trip in price units: flat for the currency pairs, a share of the price else."""
    m = MARKETS[name]
    price = np.asarray(price, float)
    if "cost" in m:
        return np.full(len(price), m["cost"])
    return price * m["cost_bps"] * 1e-4


def steps_of(name: str, df: pd.DataFrame) -> tuple:
    return MARKETS[name].get("steps") or M.round_steps(df["close"].to_numpy(float))


# ═════════════════════════════════════════════════════════════════════════════════════════════
# WHICH YEARS (the data alone)
# ═════════════════════════════════════════════════════════════════════════════════════════════
def hour_agreement(m1: pd.DataFrame, h1: pd.DataFrame, rel: float = AGREE_REL) -> pd.Series:
    """Per hour both files have: the 1m candles' high and low within `rel` of the price of the
    hourly file's."""
    g = (m1.assign(hour=m1["open_time"].dt.floor("h")).groupby("hour")
         .agg(high=("high", "max"), low=("low", "min")))
    x = g.join(h1.set_index("open_time")[["high", "low"]], rsuffix="_h", how="inner")
    t = rel * x["high_h"].abs()
    return ((x["high"] - x["high_h"]).abs() <= t) & ((x["low"] - x["low_h"]).abs() <= t)


def quality(name: str, m1: Optional[pd.DataFrame] = None, h1: Optional[pd.DataFrame] = None,
            ref: Optional[pd.DataFrame] = None) -> pd.DataFrame:
    """One row per year: coverage (median week against the market's own median 2025 week --
    EUR/USD's earlier years against the recent folder's), agreement with the hourly file, spikes,
    and whether the year passes QUALITY."""
    m1 = raw(name) if m1 is None else m1
    h1 = M._hourly(MARKETS[name]["hourly"]) if h1 is None else h1
    if ref is None:
        ref = m1
        if "ref" in MARKETS.get(name, {}):
            from experiments.dukascopy_1m import load as load_folder
            ref = load_folder(ROOT / MARKETS[name]["ref"])
            ref["open_time"] = pd.to_datetime(ref["open_time"], utc=True)
    ref = ref[ref["open_time"].dt.year == 2025]
    ref_week = float(ref.groupby(G._weeks(ref["open_time"])).size().median())
    sp = G.spikes(m1, daily_atr_on(m1, name))
    agree = hour_agreement(m1, h1)
    yr = m1["open_time"].dt.year.to_numpy()
    rows = {}
    for y in np.unique(yr):
        x = m1[yr == y]
        wk = x.groupby(G._weeks(x["open_time"])).size()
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


def window_start(q: pd.DataFrame) -> Optional[str]:
    """From the first year after the last one that fails (None: the last year fails)."""
    return G.old_window(q)


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE TRADES
# ═════════════════════════════════════════════════════════════════════════════════════════════
def trades_for(name: str, df: pd.DataFrame, ev: pd.DataFrame, runs=RUNS,
               rules=RULES) -> pd.DataFrame:
    """The 1m study's trade (round_numbers_1m._run_read) on every approach, for each (target,
    stop) and reading, with this market's cost."""
    if ev.empty:
        return pd.DataFrame()
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    k = ev["k"].to_numpy(np.int64)
    L = ev["level"].to_numpy(float)
    side = ev["side"].to_numpy(np.int64)
    a = ev["A"].to_numpy(float)
    parts = []
    for run, back in runs:
        for rule in rules:
            f, r, rk, e, x, px = G._run_read(o, h, l, c, k, L, side, a, run, back,
                                             G.HORIZON["1m"], rule)
            y = ev.loc[f, G.KEEP].reset_index(drop=True)
            y["ev"] = np.flatnonzero(f)
            y["run"], y["back"], y["rule"] = run, back, rule
            y["r"], y["risk"], y["entry"], y["x"], y["exit"] = r[f], rk[f], e[f], x[f], px[f]
            y["cost_r"] = cost_of(name, e[f]) / rk[f]
            parts.append(y)
    out = pd.concat(parts, ignore_index=True)
    out["net"] = out["r"] - out["cost_r"]
    out["win"] = out["r"] > 0
    out["placebo_r"] = np.nan
    out["base"] = "1m"
    return out


def market_trades(name: str, start: Optional[str] = None) -> pd.DataFrame:
    df = load(name, start)
    split = M.median_split(df)
    ev = R.events_for(name, df, 0.0, "5m", steps=steps_of(name, df), split=split)
    return trades_for(name, df, ev)


def pick(tr: pd.DataFrame, market: str, rb=HEADLINE_RUN, rule: int = 3) -> pd.DataFrame:
    return tr[(tr["market"] == market) & (tr["run"] == rb[0]) & (tr["back"] == rb[1])
              & (tr["rule"] == rule)]


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE DECISIONS
# ═════════════════════════════════════════════════════════════════════════════════════════════
def verdict(tr: pd.DataFrame, market: str) -> pd.DataFrame:
    """The six pre-registered tests on one market's headline trade (gold's old-years tests)."""
    c3, c1, c2 = (G.compare(pick(tr, market, HEADLINE_RUN, rule)) for rule in (3, 1, 2))
    t = c3["round - fake"] / c3["se"] if c3["se"] else np.nan
    yt = G.year_rows(pick(tr, market, HEADLINE_RUN, 3))
    yt = yt[yt["round trades"] >= MIN_YEAR_TRADES] if len(yt) else yt
    n = len(yt)
    beat = int((yt["round - fake"] > 0).sum()) if n else 0
    pos = int((yt["round R"] > 0).sum()) if n else 0
    p = G.sign_p(beat, n) if n else np.nan
    x = pick(tr, market, HEADLINE_RUN, 3)
    v = np.sort(x[x["own"] & (x["grid"] == 0)]["net"].to_numpy(float))
    k = max(1, len(v) // 100)
    trim = float(v[:-k].mean()) if len(v) > k else np.nan
    rows = [
        ("1. pooled, the candle path: round - made-up, R", c3["round - fake"],
         f"t = {t:.2f}, needs >= 2", bool(t >= 2)),
        ("2. the same, best / worst reading",
         f"{c1['round - fake']:+.3f} / {c2['round - fake']:+.3f}", "both > 0",
         bool(c1["round - fake"] > 0 and c2["round - fake"] > 0)),
        ("3. years where round beats made-up", f"{beat} of {n}",
         f"more than half, sign test p = {p:.3f} < 0.05", bool(n and beat > n / 2 and p < 0.05)),
        ("4. pooled round R after costs, worst reading", c2["round R"], "> 0",
         bool(c2["round R"] > 0)),
        ("5. years where round R after costs > 0", f"{pos} of {n}", "more than half",
         bool(n and pos > n / 2)),
        ("6. pooled round R, best 1% taken out", round(trim, 3), "> 0", bool(trim > 0)),
    ]
    out = pd.DataFrame(rows, columns=["test", "value", "rule", "passes"]).set_index("test")
    real = bool(out["passes"].iloc[:3].all())
    trade = real and bool(out["passes"].iloc[3:].all())
    out.loc["VERDICT"] = ["PASS AS A TRADE" if trade else ("PASS" if real else "FAIL"), "", real]
    return out


def verdict_table(tr: pd.DataFrame) -> pd.DataFrame:
    """One row per market: its six tests and its verdict."""
    rows = {}
    for mk in [m for m in MARKETS if m in set(tr["market"])]:
        v = verdict(tr, mk)
        rows[mk] = {**{t.split(".")[0]: ("yes" if ok else "no") for t, ok in
                       v["passes"].iloc[:6].items()}, "verdict": v.loc["VERDICT", "value"]}
    return pd.DataFrame(rows).T


def passing(tr: pd.DataFrame) -> list:
    return [m for m in MARKETS if m in set(tr["market"])
            and verdict(tr, m).loc["VERDICT", "value"] == "PASS AS A TRADE"]


def _speed(x: np.ndarray) -> float:
    v = float(np.var(x, ddof=1)) if len(x) > 2 else np.nan
    return float(len(x) * np.mean(x) ** 2 / v) if v and v == v else np.nan


def target_test(tr: pd.DataFrame, markets: Optional[list] = None, B: int = BOOT,
                seed: int = 0) -> dict:
    """Pooled over `markets` (default: those that pass as a trade), round trades on the candle
    path: the speed score of the original and of 1:1, and the share of (market, week) resamples
    in which 1:1 is faster. Replaces the original only at >= 95%."""
    markets = passing(tr) if markets is None else markets
    out = {"markets": ", ".join(markets) or "none"}
    if not markets:
        out["decision"] = "no market passes: reported, not judged"
        return out
    vals, cls = {}, {}
    for rb in (HEADLINE_RUN, CHALLENGER):
        x = pd.concat([pick(tr, m, rb, 3) for m in markets])
        x = x[x["own"] & (x["grid"] == 0)]
        vals[rb], cls[rb] = x["net"].to_numpy(float), R._cl(x)
        out[f"{rb[0]:g} beyond: trades"] = len(x)
        out[f"{rb[0]:g} beyond: R after costs"] = round(float(x["net"].mean()), 3)
        out[f"{rb[0]:g} beyond: speed"] = round(_speed(vals[rb]), 1)
    keys = np.unique(np.r_[cls[HEADLINE_RUN], cls[CHALLENGER]])
    C = len(keys)
    rng = np.random.default_rng(seed)
    w = rng.multinomial(C, np.full(C, 1.0 / C), size=B).astype(float)
    sc = {}
    for rb in (HEADLINE_RUN, CHALLENGER):
        i = np.searchsorted(keys, cls[rb])
        n = w @ np.bincount(i, minlength=C).astype(float)
        s1 = w @ np.bincount(i, vals[rb], C)
        s2 = w @ np.bincount(i, vals[rb] ** 2, C)
        with np.errstate(invalid="ignore", divide="ignore"):
            mean = s1 / n
            var = (s2 - n * mean ** 2) / (n - 1)
            sc[rb] = n * mean ** 2 / var
    share = float(np.mean(sc[CHALLENGER] > sc[HEADLINE_RUN]))
    out["1:1 faster in this share of resamples"] = round(share, 3)
    out["decision"] = "1:1 REPLACES the original" if share >= 0.95 else "keep the original"
    return out


# ═════════════════════════════════════════════════════════════════════════════════════════════
# REPORTED, NOT JUDGED
# ═════════════════════════════════════════════════════════════════════════════════════════════
def market_table(tr: pd.DataFrame, rb=HEADLINE_RUN, rule: int = 3,
                 since: Optional[str] = None) -> pd.DataFrame:
    """Round vs made-up per market (and the trades a year it adds)."""
    rows = {}
    for mk in [m for m in MARKETS if m in set(tr["market"])]:
        x = pick(tr, mk, rb, rule)
        if since:
            x = x[x["t_ns"] >= pd.Timestamp(since, tz="UTC").value]
        if not len(x):
            continue
        c = G.compare(x)
        yrs = max((x["t_ns"].max() - x["t_ns"].min()) / (365.25 * 86400e9), 1e-9)
        c["round trades a year"] = round(c["round trades"] / yrs, 1)
        r = x[x["own"] & (x["grid"] == 0)]["net"].to_numpy(float)
        c["speed"] = round(_speed(r), 1)
        rows[mk] = c
    return pd.DataFrame(rows).T


def step_table(tr: pd.DataFrame, rb=HEADLINE_RUN) -> pd.DataFrame:
    """Each market's levels by step: round vs made-up (do the big levels carry more?)."""
    rows = {}
    for mk in [m for m in MARKETS if m in set(tr["market"])]:
        x = pick(tr, mk, rb, 3)
        for S, y in x.groupby("step"):
            if (y["own"] & (y["grid"] == 0)).sum() >= 10:
                rows[(mk, S)] = G.compare(y)
    return pd.DataFrame(rows).T


def side_table(tr: pd.DataFrame, rb=HEADLINE_RUN) -> pd.DataFrame:
    rows = {}
    for mk in [m for m in MARKETS if m in set(tr["market"])]:
        x = pick(tr, mk, rb, 3)
        for s, nm in ((1, "falling into it (a sell)"), (-1, "rising into it (a buy)")):
            rows[(mk, nm)] = G.compare(x[x["side"] == s])
    return pd.DataFrame(rows).T


# ═════════════════════════════════════════════════════════════════════════════════════════════
# RUNNING IT
# ═════════════════════════════════════════════════════════════════════════════════════════════
def run_quality(verbose: bool = True) -> Dict[str, str]:
    OUT.mkdir(parents=True, exist_ok=True)
    found = {}
    for name in MARKETS:
        q = quality(name)
        q.to_csv(OUT / f"quality_{name.replace(' ', '_')}.csv")
        found[name] = window_start(q)
        if verbose:
            print(f"\n== {name}: window from {found[name]}\n{q.to_string()}", flush=True)
    return found


def run(verbose: bool = True) -> pd.DataFrame:
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    parts = []
    for name in MARKETS:
        if WINDOWS.get(name) is None:
            print(f"  {name}: no usable window -- left out", flush=True)
            continue
        parts.append(market_trades(name))
        if verbose:
            print(f"  {name}: {len(parts[-1]):,} trade rows ({time.time() - t0:.0f} s)", flush=True)
    tr = pd.concat(parts, ignore_index=True)
    tr.to_parquet(OUT / "trades.parquet", index=False)
    if verbose:
        report(tr)
    return tr


def report(tr: pd.DataFrame) -> None:
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(f"\n== verdicts\n{verdict_table(tr).to_string()}")
        for mk in [m for m in MARKETS if m in set(tr["market"])]:
            print(f"\n== {mk}\n{verdict(tr, mk).to_string()}")
        print(f"\n== target\n{pd.Series(target_test(tr)).to_string()}")
        print(f"\n== markets, original\n{market_table(tr).to_string()}")
        print(f"\n== markets, 1:1\n{market_table(tr, CHALLENGER).to_string()}")
        print(f"\n== markets, last 24 months\n{market_table(tr, since=RECENT).to_string()}")
        print(f"\n== steps\n{step_table(tr).to_string()}")
        print(f"\n== sides\n{side_table(tr).to_string()}")


class Breadth:
    """The saved run."""
    def __init__(self):
        self.tr = pd.read_parquet(OUT / "trades.parquet")

    def verdicts(self):
        return verdict_table(self.tr)

    def verdict(self, market):
        return verdict(self.tr, market)

    def target(self, markets=None):
        return pd.Series(target_test(self.tr, markets))

    def markets(self, rb=HEADLINE_RUN, rule=3):
        return market_table(self.tr, rb, rule)

    def recent(self, rb=HEADLINE_RUN):
        return market_table(self.tr, rb, since=RECENT)

    def steps(self, rb=HEADLINE_RUN):
        return step_table(self.tr, rb)

    def sides(self, rb=HEADLINE_RUN):
        return side_table(self.tr, rb)

    def years(self, market, rb=HEADLINE_RUN):
        return G.year_rows(pick(self.tr, market, rb, 3))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "quality":
        run_quality()
    else:
        run()
