"""
ROUND NUMBERS -- does price bounce at round numbers, most of all when it reaches one for the first
time in months or years? (2026-11-22)

The user: gold and BTC "behave interestingly at round number prices, most specially when reaching
them after months or years" -- gold at 3,500 now (lows 3,514 and 3,502.69 on 20 Nov 2026, a price
last traded in Sep 2025), BTC at 60,000 in Feb 2026 (low exactly 60,000.00) -- "bounce opportunity
for some quick returns ... not long hold", "you have to leave some margin, like you can expect
10/20ish dollars". Falling into a level after a long time, and the flip side, rising into one.

THE LEVELS, per market; every step is its own grid (the 100 grid holds 3,400, 3,500, 3,600 ...):
    Gold   50 100 500 1000            BTC        1,000 5,000 10,000
    FX     0.005 0.01 0.05 0.10       JPY pairs  0.5 1 5 10
A level's CLASS is the coarsest step that divides it: 3,500 is a "500", 3,000 a "1000", 3,600 a
"100". It answers "which increments matter" with each level counted once.

THE NULL -- FAKE LEVELS. Each grid moved 3/8 and 5/8 of its step: the 500 grid's fakes near 3,500
are 3,312.5 and 3,687.5, the 100 grid's 3,462.5 and 3,537.5 -- halfway between quarter-steps, as
far from round as a price can be. Everything below is measured the SAME way at the fake levels: a
round number is special only if it beats them. A busy falling market bounces somewhere every few
hours; the question is never "was there a bounce at 3,500" but "more often than at 3,537.5?".

THE SCALE is the day's range: DATR = ATR(14) of finished days. On gold in Nov 2026 one DATR is
~$110, so the user's "10/20ish dollars" is ~0.1-0.2 DATR; in 2021, at ~$25, it was ~0.5-0.8.
A grid is used only where its step is at least 1 DATR at that moment (SPACING): finer than that,
a level's margin zone runs into its fakes' and one quick trade spans two levels.

AN APPROACH = the first candle to come within the MARGIN of a level after price had been at least
AWAY (0.5 DATR) from it. Candle ranges are stretched to the previous close, so a gap through a
level still counts. FRESHNESS = days since price was last within the margin (an approach with no
earlier one in the data is censored: "at least" the data's length). SIDE: from above (falling into
it: the bounce is a buy) or from below (rising into it: a sell).

THREE MEASUREMENTS
  1. THE QUICK BOUNCE TRADE  a limit at the margin's edge (buying at level + margin when falling
     into it), stop `stop` beyond the level, target `target` from the entry, out after 24 hours at
     most. The fill candle: the stop counts if reached, the target only if the candle closes beyond
     it; later candles: an open beyond either fills there, one reaching both counts as the stop.
     Against the same trade at fake levels, and against PLACEBOS: the same side and distances
     begun at a random time 1-30 days AFTER the entry -- never before: a placebo before the
     approach trades a move price had not yet made (experiments/htf_break_study.py, 22 Nov).
  2. TURNS  where do quick swings (zigzag 0.3 / 0.5 / 1 DATR) end? The share ending within w of a
     round level against the share ending within w of a fake one: LIFT. By w (the margin), by
     whether the swing was a new 30 / 90 / 365-day extreme, and by whether it stopped SHORT of the
     level or overshot it.
  3. TAKE-PROFIT RACE  every hour, the next level 0.3-1 DATR away; is it reached before a price
     the same distance the other way (the mirror)? A 1:1 trade toward the level. Round against fake
     at the same moments, so a trend helps both alike. Fresh = beyond the 30 / 90 / 365-day high
     or low; the target AT the level or 0.15 DATR before it.

FIXED BEFORE THE RUN: main trade = margin 0.15, stop 0.15 beyond the level, target 0.3 from the
entry -- risk 0.3 DATR, reward 0.3, a coin flip wins half. Fresh = not within the margin for 90+
days, recent = within 30. Halves: before / after SPLIT. Candles: 5 minutes, 2021-08 .. 2026-11-11,
7 markets (read from the cache: nothing is downloaded); the same rules on hourly candles 2005-2026
(gold + 10 pairs + BTC) as a long check.

RESULT (docs/WHAT_WORKS.md, "ROUND NUMBERS"):
  - In general a round number does no better than a made-up price, fresh or not, from either side.
  - On gold, at a round number unseen for 90+ days, the quick counter-trade wins 50-57%, against
    37-39% at fake levels: the move pauses there and runs on through other prices. But the
    round-number trade itself only breaks even after costs.
  - An order AT the exact number does worse than at a fake one: use the margin.
  - As a take-profit, a fresh round number is reached first LESS often than a fake one the same
    distance away.

    python -m experiments.round_numbers_study          (5m; ~1 min)
    python -m experiments.round_numbers_study 1h       (the hourly long check; ~2 min)
    Study("5m").trades() / .markets() / .classes() / .settings() / .turns() / .tp() / .survivors()
    example("Gold", 3500, "2026-11-19 12:00", "2026-11-21", base="1h")
"""
from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from numba import njit

from experiments.fvg_magnet import _races, daily_atr_on

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "experiments" / "results" / "round_numbers"

FX = (0.005, 0.01, 0.05, 0.10)
JPY = (0.5, 1.0, 5.0, 10.0)
# file = the 5m cache, read directly; cost = one round trip in price units (the Exness-like costs
# of the 2021-26 studies, experiments/fvg_magnet.py)
MARKETS = {
    "Gold":   dict(file="dukascopy_spot_XAUUSD_5m", cost=0.20, steps=(50, 100, 500, 1000)),
    "BTC":    dict(file="binance_spot_BTCUSDT_5m", cost=15.0, steps=(1000, 5000, 10000)),
    "EURUSD": dict(file="dukascopy_spot_EURUSD_5m", cost=0.00008, steps=FX),
    "GBPUSD": dict(file="dukascopy_spot_GBPUSD_5m", cost=0.00012, steps=FX),
    "USDJPY": dict(file="dukascopy_spot_USDJPY_5m", cost=0.010, steps=JPY),
    "EURJPY": dict(file="dukascopy_spot_EURJPY_5m", cost=0.015, steps=JPY),
    "GBPJPY": dict(file="dukascopy_spot_GBPJPY_5m", cost=0.025, steps=JPY),
}
# the hourly long check: experiments/htf_break_study.py's 12 markets and costs
HOURLY_STEPS = {"Gold": (50, 100, 500, 1000), "BTC": (1000, 5000, 10000)}

FAKE = (0.375, 0.625)              # the fake grids: the real one moved 3/8 and 5/8 of a step
SPACING = 1.0                      # a grid counts where its step >= this many DATR
AWAY = 0.5                         # DATR price must have been away before an approach counts
MARGINS = (0.0, 0.1, 0.15, 0.2)    # DATR: within this of the level = it was reached
STOPS = (0.1, 0.15, 0.3)           # DATR beyond the level
TARGETS = (0.2, 0.3, 0.5)          # DATR from the entry
MAIN = dict(margin=0.15, stop=0.15, target=0.3)
PLACEBOS = 3
ZIGZAG = (0.3, 0.5, 1.0)           # DATR: the swing sizes whose ends are counted
WIDTHS = (0.05, 0.1, 0.15, 0.2)    # DATR: "ended at the level" = within this of it
FRESH_DAYS = (30, 90, 365)
TP_NEAR, TP_FAR = 0.3, 1.0         # DATR: the take-profit race's distances
TP_MARGIN = 0.15                   # DATR: the target placed this much before the level
SPLIT = {"5m": "2024-03-01", "1h": "2016-01-01", "1h BTC": "2022-01-01"}
DAY_NS = 86400 * 10**9


# ═════════════════════════════════════════════════════════════════════════════════════════════
# CANDLES AND LEVELS
# ═════════════════════════════════════════════════════════════════════════════════════════════
def load(name: str, base: str = "5m") -> pd.DataFrame:
    """Candles with the day's range (DATR) of the last FINISHED day on every one."""
    if base == "5m" or name == "BTC":
        # BTC's hourly candles are read from the cache file too: get_ohlcv asks Binance again for
        # the exchange's own old outages every time, and finds nothing
        f = MARKETS[name]["file"] if base == "5m" else "binance_spot_BTCUSDT_1h"
        df = pd.read_parquet(ROOT / "data" / f"{f}.parquet",
                             columns=["open_time", "open", "high", "low", "close"])
        df["open_time"] = pd.to_datetime(df["open_time"], utc=True)
        df = df.drop_duplicates("open_time").sort_values("open_time").reset_index(drop=True)
    else:
        from experiments.htf_break_study import load_1h
        df = load_1h(name)
    df["A"] = daily_atr_on(df, name)
    return df


def steps_of(name: str) -> tuple:
    if name in MARKETS:
        return MARKETS[name]["steps"]
    if name in HOURLY_STEPS:
        return HOURLY_STEPS[name]
    return JPY if "JPY" in name else FX


def cost_of(name: str, price: np.ndarray, base: str = "5m") -> np.ndarray:
    if base == "5m":
        return np.full(len(price), MARKETS[name]["cost"])
    from experiments.htf_break_study import cost_of as hourly_cost
    return hourly_cost(name, np.asarray(price, float))


def grid(lo: float, hi: float, step: float, phase: float = 0.0) -> np.ndarray:
    """Every level k x step + phase x step between lo and hi (one step of room either side)."""
    k0 = int(np.floor(lo / step)) - 1
    k1 = int(np.ceil(hi / step)) + 1
    lv = np.round((np.arange(k0, k1 + 1) + phase) * step, 10)
    return lv[lv > 0]


def level_class(level: np.ndarray, steps) -> np.ndarray:
    """The coarsest step that divides each level (0 = none: a fake level)."""
    level = np.asarray(level, float)
    out = np.zeros(len(level))
    for s in sorted(steps):
        q = level / s
        out = np.where(np.abs(q - np.round(q)) < 1e-6, s, out)
    return out


def stretched(df: pd.DataFrame) -> tuple:
    """Each candle's range stretched to the previous close: a gap through a level touches it."""
    h, l, c = (df[x].to_numpy(float) for x in ("high", "low", "close"))
    pc = np.r_[c[0], c[:-1]]
    return np.maximum(h, pc), np.minimum(l, pc)


# ═════════════════════════════════════════════════════════════════════════════════════════════
# KERNELS
# ═════════════════════════════════════════════════════════════════════════════════════════════
@njit(cache=True)
def _scan(hx, lx, A, lv, margin, away, write, o_lv, o_k, o_side, o_last):
    """Every APPROACH: the first candle within margin x DATR of a level after price was at least
    away x DATR from it. Writes level index, candle, side (+1 = came from above) and the last
    candle that was within the margin before it (-1 = none in the data). Returns the count."""
    n = hx.shape[0]
    cnt = 0
    for j in range(lv.shape[0]):
        L = lv[j]
        armed = False
        side = 0
        last = -1
        for i in range(n):
            a = A[i]
            if not (a > 0.0):                     # the day's range not known yet: only record
                if lx[i] <= L and L <= hx[i]:     # that price was there
                    last = i
                    armed = False
                continue
            mg = margin * a
            if lx[i] - mg <= L and L <= hx[i] + mg:
                if armed:
                    if write:
                        o_lv[cnt] = j
                        o_k[cnt] = i
                        o_side[cnt] = side
                        o_last[cnt] = last
                    cnt += 1
                armed = False
                last = i
            elif not armed:
                if lx[i] >= L + away * a:
                    armed = True
                    side = 1
                elif hx[i] <= L - away * a:
                    armed = True
                    side = -1
    return cnt


@njit(cache=True)
def _quick(o, h, l, c, k_ev, L, side, A, margin, stop, target, horizon):
    """The quick bounce trade on every approach. Long when side = +1 (came from above): a limit at
    E = L + margin x DATR, filled on the approach candle -- at its open if it opened through E
    (none if it opened through the stop too). Stop L - stop x DATR, target E + target x DATR.
    Fill candle: the stop if reached, the target only on a close beyond it. Later candles: an open
    beyond either exits there, a candle reaching both = the stop. After `horizon` candles, out at
    the close. Short = the mirror. Returns filled, entry, risk (price), R gross, exit candle,
    ambiguous (one candle reached both)."""
    q = k_ev.shape[0]
    n = c.shape[0]
    filled = np.zeros(q, np.bool_)
    ent = np.full(q, np.nan)
    risk = np.full(q, np.nan)
    r = np.full(q, np.nan)
    ex = np.full(q, -1, np.int64)
    amb = np.zeros(q, np.bool_)
    for i in range(q):
        k = k_ev[i]
        s = side[i]
        a = A[i]
        E = L[i] + s * margin * a
        stp = L[i] - s * stop * a
        if s > 0:
            if l[k] > E:
                continue                          # the margin's edge itself not reached
            e = o[k] if o[k] < E else E
            if e <= stp:
                continue
        else:
            if h[k] < E:
                continue
            e = o[k] if o[k] > E else E
            if e >= stp:
                continue
        rk = s * (e - stp)
        tgt = e + s * target * a
        filled[i] = True
        ent[i] = e
        risk[i] = rk
        px = np.nan
        last = k
        both = False
        if (s > 0 and l[k] <= stp) or (s < 0 and h[k] >= stp):
            px = stp
        elif (s > 0 and c[k] >= tgt) or (s < 0 and c[k] <= tgt):
            px = tgt
        else:
            end = min(n, k + 1 + horizon)
            for j in range(k + 1, end):
                last = j
                if (s > 0 and o[j] <= stp) or (s < 0 and o[j] >= stp):
                    px = o[j]
                    break
                if (s > 0 and o[j] >= tgt) or (s < 0 and o[j] <= tgt):
                    px = o[j]
                    break
                hs = l[j] <= stp if s > 0 else h[j] >= stp
                ht = h[j] >= tgt if s > 0 else l[j] <= tgt
                if hs:
                    px = stp
                    both = ht
                    break
                if ht:
                    px = tgt
                    break
            if px != px:
                px = c[last]
        r[i] = s * (px - e) / rk
        ex[i] = last
        amb[i] = both
    return filled, ent, risk, r, ex, amb


@njit(cache=True)
def _zigzag(h, l, A, z):
    """Swings of at least z x DATR: a high is confirmed once price falls z x DATR below it, a low
    once it rises that far above. Returns the extreme's candle, its price, +1 high / -1 low, and
    the candle that confirmed it."""
    n = h.shape[0]
    pi = np.empty(n, np.int64)
    pp = np.empty(n)
    pt = np.empty(n, np.int64)
    pc = np.empty(n, np.int64)
    cnt = 0
    d = 0
    ext = 0.0
    ei = -1
    for i in range(n):
        a = A[i]
        if not (a > 0.0):
            continue
        if d == 0:
            d, ext, ei = 1, h[i], i
            continue
        if d == 1:
            if h[i] >= ext:
                ext, ei = h[i], i
            elif ext - l[i] >= z * a:
                pi[cnt], pp[cnt], pt[cnt], pc[cnt] = ei, ext, 1, i
                cnt += 1
                d, ext, ei = -1, l[i], i
        else:
            if l[i] <= ext:
                ext, ei = l[i], i
            elif h[i] - ext >= z * a:
                pi[cnt], pp[cnt], pt[cnt], pc[cnt] = ei, ext, -1, i
                cnt += 1
                d, ext, ei = 1, h[i], i
    return pi[:cnt], pp[:cnt], pt[:cnt], pc[:cnt]


# ═════════════════════════════════════════════════════════════════════════════════════════════
# 1. APPROACHES AND THE QUICK BOUNCE TRADE
# ═════════════════════════════════════════════════════════════════════════════════════════════
def approaches(df: pd.DataFrame, levels: np.ndarray, margin: float,
               away: float = AWAY) -> pd.DataFrame:
    """Every approach to every level: candle k, side, days since price was last within the margin
    (NaN when there was no earlier visit in the data) and the data's length before it (lb)."""
    hx, lx = stretched(df)
    A = df["A"].to_numpy(float)
    lv = np.asarray(levels, float)
    z = np.zeros(1, np.int64)
    n = _scan(hx, lx, A, lv, margin, away, False, z, z, z, z)
    o_lv, o_k, o_s, o_last = (np.zeros(n, np.int64) for _ in range(4))
    _scan(hx, lx, A, lv, margin, away, True, o_lv, o_k, o_s, o_last)
    t = df["open_time"].astype("int64").to_numpy()
    days = np.where(o_last >= 0, (t[o_k] - t[np.maximum(o_last, 0)]) / DAY_NS, np.nan)
    return pd.DataFrame({"level": lv[o_lv], "k": o_k, "side": o_s, "days": days,
                         "lb": (t[o_k] - t[0]) / DAY_NS})


def fresh_flags(days: np.ndarray, lb: np.ndarray) -> Dict[str, np.ndarray]:
    """recent = within the margin less than 30 days before; fresh90 / fresh365 = not for at least
    that long (a first visit in the data counts only if the data reaches back that far)."""
    days, lb = np.asarray(days, float), np.asarray(lb, float)
    known = np.isfinite(days)
    return {"recent": known & (days < 30),
            "fresh30": np.where(known, days >= 30, lb >= 30),
            "fresh90": np.where(known, days >= 90, lb >= 90),
            "fresh365": np.where(known, days >= 365, lb >= 365)}


def bucket(days: np.ndarray, lb: np.ndarray) -> np.ndarray:
    days, lb = np.asarray(days, float), np.asarray(lb, float)
    known = np.isfinite(days)
    out = np.full(len(days), "unknown", dtype=object)
    out[known & (days < 30)] = "<30d"
    out[known & (days >= 30) & (days < 90)] = "30-90d"
    out[known & (days >= 90) & (days < 365)] = "90-365d"
    out[(known & (days >= 365)) | (~known & (lb >= 365))] = "365d+"
    return out


def placebo_k(t: np.ndarray, k: np.ndarray, rng, lo_days=1.0, hi_days=30.0) -> np.ndarray:
    """A random candle 1-30 days AFTER candle k (clipped to the data)."""
    when = t[k] + (rng.uniform(lo_days, hi_days, len(k)) * DAY_NS).astype(np.int64)
    return np.clip(np.searchsorted(t, when, side="left"), 1, len(t) - 2).astype(np.int64)


def events_for(name: str, df: pd.DataFrame, margin: float, base: str = "5m",
               steps: Optional[tuple] = None, split: Optional[str] = None) -> pd.DataFrame:
    """The approaches to every real and fake level of every grid, where the grid's step is at
    least SPACING DATR. steps / split override the market's own (other markets: see
    experiments/round_numbers_more.py)."""
    steps = steps or steps_of(name)
    A = df["A"].to_numpy(float)
    lo, hi = df["low"].min(), df["high"].max()
    t = df["open_time"].astype("int64").to_numpy()
    parts = []
    for S in steps:
        for g, phase in enumerate((0.0,) + FAKE):
            ev = approaches(df, grid(lo, hi, S, phase), margin)
            if ev.empty:
                continue
            a = A[ev["k"].to_numpy()]
            ev = ev[S >= SPACING * a].copy()
            ev["step"], ev["grid"] = float(S), g
            parts.append(ev)
    if not parts:
        return pd.DataFrame()
    ev = pd.concat(parts, ignore_index=True)
    ev["market"], ev["margin"] = name, margin
    ev["cls"] = np.where(ev["grid"] == 0, level_class(ev["level"], steps), 0.0)
    ev["A"] = A[ev["k"].to_numpy()]
    ev["t_ns"] = t[ev["k"].to_numpy()]
    split = split or (SPLIT["1h BTC"] if (base == "1h" and name == "BTC") else SPLIT[base])
    ev["half"] = np.where(ev["t_ns"] < pd.Timestamp(split, tz="UTC").value, "train", "fwd")
    ev["bucket"] = bucket(ev["days"], ev["lb"])
    for k, v in fresh_flags(ev["days"], ev["lb"]).items():
        ev[k] = v
    # a real level counts once: in the grid of its own class (3,500 in the 500 grid, not the 100)
    ev["own"] = (ev["grid"] > 0) | (ev["cls"] == ev["step"])
    return ev.reset_index(drop=True)


def trades_for(name: str, df: pd.DataFrame, ev: pd.DataFrame, base: str = "5m",
               settings: Optional[List[dict]] = None, seed: int = 0,
               cost=None) -> pd.DataFrame:
    """Every setting's quick bounce trade on every approach of one margin, with its placebos.
    One row per (approach, stop, target) that filled. cost = price -> one round trip in price
    (default: the market's own)."""
    from experiments.htf_break_study import _trade
    if ev.empty:
        return pd.DataFrame()
    cost = cost or (lambda price: cost_of(name, price, base))
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    A = df["A"].to_numpy(float)
    t = df["open_time"].astype("int64").to_numpy()
    horizon = 288 if base == "5m" else 24                  # 24 hours
    margin = float(ev["margin"].iat[0])
    k = ev["k"].to_numpy(np.int64)
    L = ev["level"].to_numpy(float)
    side = ev["side"].to_numpy(np.int64)
    a = ev["A"].to_numpy(float)
    real = ev["grid"].to_numpy() == 0
    rng = np.random.default_rng(seed + int(margin * 1000) + len(ev))
    pks = [placebo_k(t, k, rng) for _ in range(PLACEBOS)]
    rows = []
    for stop in STOPS:
        for target in TARGETS:
            if settings is not None and dict(margin=margin, stop=stop, target=target) not in settings:
                continue
            f, e, rk, r, x, amb = _quick(o, h, l, c, k, L, side, a, margin, stop, target, horizon)
            cost_r = cost(np.where(f, e, c[k])) / np.where(f, rk, 1.0)
            out = pd.DataFrame({"ev": np.where(f)[0], "stop": stop, "target": target,
                                "r": r[f], "cost_r": cost_r[f], "amb": amb[f],
                                "bars": (x - k)[f], "risk": rk[f]})
            # the placebos: the same side, risk and reward in DATR, from a random close 1-30 days
            # after the approach (real levels only: a fake level's placebo is the same thing)
            pl = np.full((PLACEBOS, len(k)), np.nan)
            sel = np.where(f & real)[0]
            for qi, kq in enumerate(pks):
                kk = kq[sel]
                aq = np.where(np.isfinite(A[kk]) & (A[kk] > 0), A[kk], a[sel])
                d_s = (margin + stop) * aq
                d_t = target * aq
                _, rq, _ = _trade(o, h, l, c, kk, c[kk], side[sel], d_t, d_s, horizon)
                pl[qi, sel] = rq - cost(c[kk]) / d_s
            out["placebo_r"] = np.nanmean(pl[:, f], axis=0) if real.any() else np.nan
            rows.append(out)
    tr = pd.concat(rows, ignore_index=True)
    keep = ["market", "margin", "step", "grid", "cls", "own", "side", "bucket", "recent",
            "fresh90", "fresh365", "half", "t_ns", "level", "A"]
    tr = tr.join(ev[keep], on="ev")
    tr["net"] = tr["r"] - tr["cost_r"]
    tr["win"] = tr["r"] > 0
    return tr


# ═════════════════════════════════════════════════════════════════════════════════════════════
# 2. TURNS -- where quick swings end
# ═════════════════════════════════════════════════════════════════════════════════════════════
def turns(name: str, df: pd.DataFrame, base: str = "5m") -> pd.DataFrame:
    """Every zigzag swing end, its distance to the nearest real and fake level of each grid (in
    DATR, signed: + = it turned BEFORE reaching the level, - = it overshot), and whether it was a
    new 30 / 90 / 365-day extreme."""
    h, l = df["high"].to_numpy(float), df["low"].to_numpy(float)
    A = df["A"].to_numpy(float)
    t = df["open_time"].astype("int64").to_numpy()
    idx = pd.DatetimeIndex(df["open_time"])
    roll = {}
    for N in FRESH_DAYS:                                    # the N days BEFORE each candle
        roll[N] = (pd.Series(h, idx).rolling(f"{N}D", closed="left").max().to_numpy(),
                   pd.Series(l, idx).rolling(f"{N}D", closed="left").min().to_numpy())
    split = SPLIT["1h BTC"] if (base == "1h" and name == "BTC") else SPLIT[base]
    parts = []
    for z in ZIGZAG:
        pi, pp, pt, pc = _zigzag(h, l, A, z)
        if len(pi) == 0:
            continue
        a = A[pi]
        d = pd.DataFrame({"market": name, "z": z, "k": pi, "price": pp, "type": pt,
                          "confirm": pc, "A": a, "t_ns": t[pi]})
        for N in FRESH_DAYS:
            hi_n, lo_n = roll[N][0][pi], roll[N][1][pi]
            enough = (t[pi] - t[0]) >= N * DAY_NS
            d[f"new{N}"] = enough & np.where(pt > 0, pp > hi_n, pp < lo_n)
        for S in steps_of(name):
            for g, phase in enumerate((0.0,) + FAKE):
                near = (np.round(pp / S - phase) + phase) * S
                d[f"d{g}_{S:g}"] = -pt * (pp - near) / a    # + = turned before the level
        d["half"] = np.where(d["t_ns"] < pd.Timestamp(split, tz="UTC").value, "train", "fwd")
        parts.append(d)
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


# ═════════════════════════════════════════════════════════════════════════════════════════════
# 3. THE TAKE-PROFIT RACE
# ═════════════════════════════════════════════════════════════════════════════════════════════
def tp_races(name: str, df: pd.DataFrame, base: str = "5m", steps: Optional[tuple] = None,
             split: Optional[str] = None, cost=None) -> pd.DataFrame:
    """Every hour: for each grid and direction, the next level TP_NEAR..TP_FAR DATR away; the 1:1
    race to it (or to TP_MARGIN before it) against the mirror the same distance the other way."""
    steps = steps or steps_of(name)
    cost = cost or (lambda price: cost_of(name, price, base))
    h, l, c = (df[x].to_numpy(float) for x in ("high", "low", "close"))
    A = df["A"].to_numpy(float)
    t = df["open_time"].astype("int64").to_numpy()
    hour = (t // (3600 * 10**9))
    ck = np.where(np.r_[hour[1:] != hour[:-1], True])[0]   # the last candle of each hour
    ck = ck[np.isfinite(A[ck]) & (A[ck] > 0) & (ck < len(t) - 2)]
    if base == "1h":
        ck = ck[::4]                                         # every 4 hours on hourly candles
    horizon = 288 if base == "5m" else 24
    idx = pd.DatetimeIndex(df["open_time"])
    roll = {N: (pd.Series(h, idx).rolling(f"{N}D").max().to_numpy(),
                pd.Series(l, idx).rolling(f"{N}D").min().to_numpy()) for N in FRESH_DAYS}
    p, a = c[ck], A[ck]
    split = split or (SPLIT["1h BTC"] if (base == "1h" and name == "BTC") else SPLIT[base])
    parts = []
    for S in steps:
        ok_s = S >= SPACING * a
        for g, phase in enumerate((0.0,) + FAKE):
            for s in (1, -1):
                q = p / S - phase
                L = ((np.floor(q) + 1 + phase) * S) if s > 0 else ((np.ceil(q) - 1 + phase) * S)
                d = s * (L - p)
                keep = ok_s & (d >= TP_NEAR * a) & (d <= TP_FAR * a)
                if not keep.any():
                    continue
                kk, pk, dk, ak, Lk = ck[keep], p[keep], d[keep], a[keep], L[keep]
                sd = np.full(len(kk), s, np.int64)
                row = pd.DataFrame({"market": name, "step": float(S), "grid": g, "side": s,
                                    "k": kk, "t_ns": t[kk], "level": Lk, "d_atr": dk / ak})
                for N in FRESH_DAYS:
                    hi_n, lo_n = roll[N][0][kk], roll[N][1][kk]
                    enough = (t[kk] - t[0]) >= N * DAY_NS
                    row[f"fresh{N}"] = enough & np.where(
                        s > 0, hi_n < Lk - TP_MARGIN * ak, lo_n > Lk + TP_MARGIN * ak)
                for tag, dd in (("at", dk), ("before", dk - TP_MARGIN * ak)):
                    o_, r_ = _races(h, l, c, kk, pk, sd, dd, dd, horizon)
                    row[f"out_{tag}"] = o_
                    row[f"r_{tag}"] = r_ - cost(pk) / dd
                row["cls"] = level_class(Lk, steps) if g == 0 else 0.0
                row["half"] = np.where(row["t_ns"] < pd.Timestamp(split, tz="UTC").value,
                                       "train", "fwd")
                parts.append(row)
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE RUN
# ═════════════════════════════════════════════════════════════════════════════════════════════
def summarise(tr: pd.DataFrame) -> pd.DataFrame:
    """Sums per cell, so the full setting grid can be read without keeping every trade."""
    keys = ["market", "margin", "stop", "target", "step", "grid", "cls", "own", "side",
            "bucket", "fresh90", "half"]
    g = tr.assign(net2=tr["net"] ** 2, pl=tr["placebo_r"].fillna(0.0),
                  has_pl=tr["placebo_r"].notna()).groupby(keys, observed=True)
    out = g.agg(n=("net", "size"), wins=("win", "sum"), gross=("r", "sum"),
                net=("net", "sum"), net2=("net2", "sum"), pl=("pl", "sum"),
                n_pl=("has_pl", "sum"), amb=("amb", "sum")).reset_index()
    return out


def run(markets: Optional[List[str]] = None, base: str = "5m", verbose: bool = True) -> None:
    from experiments.htf_break_study import MARKETS as HOURLY
    out = OUT / base
    out.mkdir(parents=True, exist_ok=True)
    names = markets or (list(MARKETS) if base == "5m" else list(HOURLY))
    evs, mains, sums, tvs, tps = [], [], [], [], []
    for name in names:
        t0 = time.perf_counter()
        df = load(name, base)
        n_ev = 0
        for m in MARGINS:
            ev = events_for(name, df, m, base)
            if ev.empty:
                continue
            tr = trades_for(name, df, ev, base)
            sums.append(summarise(tr))
            mains.append(tr[(tr["stop"] == MAIN["stop"]) & (tr["target"] == MAIN["target"])]
                         if m == MAIN["margin"] else tr.iloc[:0])
            evs.append(ev)
            n_ev += len(ev)
        tvs.append(turns(name, df, base))
        tps.append(tp_races(name, df, base))
        if verbose:
            print(f"  {name}: {len(df):,} candles, {n_ev:,} approaches over {len(MARGINS)} "
                  f"margins ({time.perf_counter() - t0:.0f}s)", flush=True)
    pd.concat(evs, ignore_index=True).to_parquet(out / "approaches.parquet", index=False)
    pd.concat(mains, ignore_index=True).to_parquet(out / "main_trades.parquet", index=False)
    pd.concat(sums, ignore_index=True).to_parquet(out / "grid.parquet", index=False)
    pd.concat(tvs, ignore_index=True).to_parquet(out / "turns.parquet", index=False)
    pd.concat(tps, ignore_index=True).to_parquet(out / "tp.parquet", index=False)


def load_results(base: str = "5m") -> Dict[str, pd.DataFrame]:
    return {k: pd.read_parquet(OUT / base / f"{k}.parquet")
            for k in ("approaches", "main_trades", "grid", "turns", "tp")}


# ═════════════════════════════════════════════════════════════════════════════════════════════
# READING IT
# ═════════════════════════════════════════════════════════════════════════════════════════════
FRESH = {"all": None, "recent (<30d)": "recent", "30-90d": "30-90d", "90d+": "fresh90",
         "365d+": "fresh365"}
SIDES = {"falling into it (buy)": 1, "rising into it (sell)": -1}


def _week(t_ns) -> np.ndarray:
    return (np.asarray(t_ns, np.int64) // (7 * DAY_NS))


def _boot_diff(a_val, a_cl, b_val, b_cl, B: int = 1000, seed: int = 0) -> float:
    """Standard error of mean(a) - mean(b), resampling WEEKS (market x week clusters), both sides
    together: a week's round and fake trades ride the same move."""
    keys = np.unique(np.r_[a_cl, b_cl])
    if len(keys) < 5 or len(a_val) < 3 or len(b_val) < 3:
        return np.nan
    ia, ib = np.searchsorted(keys, a_cl), np.searchsorted(keys, b_cl)
    C = len(keys)
    sa, na = np.bincount(ia, a_val, C), np.bincount(ia, minlength=C).astype(float)
    sb, nb = np.bincount(ib, b_val, C), np.bincount(ib, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    w = rng.multinomial(C, np.full(C, 1.0 / C), size=B).astype(float)
    with np.errstate(invalid="ignore", divide="ignore"):
        d = (w @ sa) / (w @ na) - (w @ sb) / (w @ nb)
    return float(np.nanstd(d))


def _sel(d: pd.DataFrame, fresh: Optional[str]) -> pd.DataFrame:
    if fresh is None:
        return d
    if fresh in ("recent", "fresh90", "fresh365", "fresh30"):
        return d[d[fresh].astype(bool)]
    return d[d["bucket"] == fresh]


def _cl(d: pd.DataFrame) -> np.ndarray:
    m = pd.factorize(d["market"])[0].astype(np.int64)
    return m * 10**6 + _week(d["t_ns"])


def compare(d: pd.DataFrame, val: str = "net") -> dict:
    """Round levels against fake ones in one cell: trades, wins, R after costs, the difference
    and its standard error, the difference in each half, the placebo, the best 10 removed."""
    d = d[d["own"]]
    r, f = d[d["grid"] == 0], d[d["grid"] > 0]
    out = {"round trades": len(r), "fake trades": len(f),
           "round win %": round(100 * r["win"].mean(), 1) if len(r) else np.nan,
           "fake win %": round(100 * f["win"].mean(), 1) if len(f) else np.nan,
           "round R": round(r[val].mean(), 3) if len(r) else np.nan,
           "fake R": round(f[val].mean(), 3) if len(f) else np.nan}
    out["round - fake"] = round(out["round R"] - out["fake R"], 3) if len(r) and len(f) else np.nan
    se = _boot_diff(r[val].to_numpy(float), _cl(r), f[val].to_numpy(float), _cl(f))
    out["se"] = round(se, 3) if se == se else np.nan
    for h in ("train", "fwd"):
        rh, fh = r[r["half"] == h], f[f["half"] == h]
        out[f"{h} round - fake"] = (round(rh[val].mean() - fh[val].mean(), 3)
                                    if len(rh) >= 3 and len(fh) >= 3 else np.nan)
    out["placebo R"] = round(r["placebo_r"].mean(), 3) if len(r) else np.nan
    v = np.sort(r[val].to_numpy(float))
    out["round R, best 10 out"] = round(v[:-10].mean(), 3) if len(v) > 20 else np.nan
    return out


def trade_table(main: pd.DataFrame, by: str = "fresh") -> pd.DataFrame:
    """The main quick trade (margin 0.15, stop 0.15, target 0.3 DATR), round vs fake: by freshness
    and side, pooled over the markets."""
    rows = {}
    for sname, s in SIDES.items():
        for fname, f in FRESH.items():
            rows[(sname, fname)] = compare(_sel(main[main["side"] == s], f))
    t = pd.DataFrame(rows).T
    t.index.names = ["side", "away for"]
    return t


def market_table(main: pd.DataFrame, fresh: Optional[str] = "fresh90") -> pd.DataFrame:
    rows = {}
    for (mk, s), x in _sel(main, fresh).groupby(["market", "side"]):
        rows[(mk, "buy" if s > 0 else "sell")] = compare(x)
    t = pd.DataFrame(rows).T
    order = [m for m in list(MARKETS) + ["AUDUSD", "USDCAD", "USDCHF", "NZDUSD", "EURGBP"]
             if m in t.index.get_level_values(0)]
    return t.reindex(order, level=0)


def class_table(main: pd.DataFrame, fresh: Optional[str] = "fresh90") -> pd.DataFrame:
    """Which increments: each real level in its own class's grid, against that grid's fakes."""
    rows = {}
    d = _sel(main, fresh)
    for (mk, S), x in d.groupby(["market", "step"]):
        rows[(mk, S)] = compare(x)
    t = pd.DataFrame(rows).T
    t.index.names = ["market", "step"]
    return t


def survivors(main: pd.DataFrame, fresh: Optional[str] = "fresh90", min_n: int = 5) -> dict:
    """Cells (market x step x side) where round beats fake in BOTH halves, against the chance
    count n/4; and where it also beats its placebo and is positive after costs in both."""
    d = _sel(main[main["own"]], fresh)
    n = beat = strict = 0
    for _, x in d.groupby(["market", "step", "side"]):
        ok, ok2 = True, True
        for h in ("train", "fwd"):
            r = x[(x["grid"] == 0) & (x["half"] == h)]
            f = x[(x["grid"] > 0) & (x["half"] == h)]
            if len(r) < min_n or len(f) < min_n:
                ok = ok2 = None
                break
            ok &= r["net"].mean() > f["net"].mean()
            ok2 &= ok and r["net"].mean() > 0 and r["net"].mean() > r["placebo_r"].mean()
        if ok is None:
            continue
        n += 1
        beat += bool(ok)
        strict += bool(ok2)
    return {"cells": n, "round beats fake in both halves": beat, "chance": round(n / 4, 1),
            "...and positive and beats placebo in both": strict,
            "chance (approx)": round(n / 16, 1)}


def setting_table(g: pd.DataFrame, fresh90: Optional[bool] = True) -> pd.DataFrame:
    """Every margin x stop x target, pooled: R after costs at round and fake levels, each half."""
    d = g[g["own"]]
    if fresh90 is not None:
        d = d[d["fresh90"] == fresh90]
    d = d.assign(kind=np.where(d["grid"] == 0, "round", "fake"))
    a = d.groupby(["margin", "stop", "target", "kind", "half"])[["n", "net", "wins"]].sum()
    a["R"] = a["net"] / a["n"]
    R = a["R"].unstack(["kind", "half"])
    N = a["n"].unstack(["kind", "half"])
    out = pd.DataFrame({
        "round trades": N[("round", "train")] + N[("round", "fwd")],
        "round R": (a["net"].unstack(["kind", "half"])[("round", "train")]
                    + a["net"].unstack(["kind", "half"])[("round", "fwd")])
        / (N[("round", "train")] + N[("round", "fwd")]),
        "fake R": (a["net"].unstack(["kind", "half"])[("fake", "train")]
                   + a["net"].unstack(["kind", "half"])[("fake", "fwd")])
        / (N[("fake", "train")] + N[("fake", "fwd")]),
        "train round - fake": R[("round", "train")] - R[("fake", "train")],
        "fwd round - fake": R[("round", "fwd")] - R[("fake", "fwd")]})
    return out.round(3)


def _boot_share(a, b, n, cl, B: int = 1000, seed: int = 0) -> float:
    """Standard error of (sum a - sum b) / sum n, resampling clusters (market x week)."""
    keys, inv = np.unique(cl, return_inverse=True)
    C = len(keys)
    if C < 5:
        return np.nan
    sa, sb, sn = (np.bincount(inv, v, C) for v in (a, b, n))
    w = np.random.default_rng(seed).multinomial(C, np.full(C, 1.0 / C), size=B).astype(float)
    with np.errstate(invalid="ignore", divide="ignore"):
        d = (w @ (sa - sb)) / (w @ sn)
    return float(np.nanstd(d))


def turn_table(tv: pd.DataFrame, by_market: bool = False) -> pd.DataFrame:
    """Where quick swings end: within w of a round level vs within w of a fake one (LIFT = the
    ratio), every grid pooled (each where its step >= SPACING DATR and the round and fake zones
    cannot overlap). By swing size, freshness and w; and turned BEFORE the level vs overshot.
    se = the standard error of the difference in points, resampling market-weeks."""
    rows = {}
    keys = ["market", "z"] if by_market else ["z"]
    steps = sorted({float(c.split("_")[1]) for c in tv.columns if c.startswith("d0_")})
    for key, x in tv.groupby(keys):
        for fresh in ("all", "new90", "new365"):
            y = x if fresh == "all" else x[x[fresh]]
            for w in WIDTHS:
                hr, hf, n = (np.zeros(len(y)) for _ in range(3))
                before = over = 0
                for S in steps:
                    if f"d0_{S:g}" not in y or y[f"d0_{S:g}"].isna().all():
                        continue
                    ok = ((S >= SPACING * y["A"]) & (0.375 * S >= 2 * w * y["A"])).to_numpy()
                    d0 = y[f"d0_{S:g}"].to_numpy()
                    hr += ok & (np.abs(d0) <= w)
                    before += int((ok & (d0 >= 0) & (d0 <= w)).sum())
                    over += int((ok & (d0 < 0) & (d0 >= -w)).sum())
                    hf += ok * 0.5 * ((np.abs(y[f"d1_{S:g}"].to_numpy()) <= w)
                                      + (np.abs(y[f"d2_{S:g}"].to_numpy()) <= w))
                    n += ok
                N = n.sum()
                k = (key if isinstance(key, tuple) else (key,)) + (fresh, w)
                se = _boot_share(hr, hf, n, _cl(y)) if N else np.nan
                rows[k] = {"swing ends x grids": int(N),
                           "at round %": round(100 * hr.sum() / N, 2) if N else np.nan,
                           "at fake %": round(100 * hf.sum() / N, 2) if N else np.nan,
                           "lift": round(hr.sum() / hf.sum(), 2) if hf.sum() else np.nan,
                           "se (pts)": round(100 * se, 2) if se == se else np.nan,
                           "turned before it": before, "overshot": over}
    t = pd.DataFrame(rows).T
    t.index.names = keys + ["swing", "within (DATR)"]
    return t


def tp_table(tp: pd.DataFrame) -> pd.DataFrame:
    """The take-profit race: the next level 0.3-1 DATR away reached before the mirror? Round vs
    fake at the same moments; by direction and freshness; target at the level or 0.15 before."""
    rows = {}
    for s, sname in ((-1, "level below (short, TP there)"), (1, "level above (long, TP there)")):
        for fresh in ("all", "fresh90", "fresh365"):
            x = tp[tp["side"] == s]
            if fresh != "all":
                x = x[x[fresh]]
            for tag in ("at", "before"):
                r = {}
                dec = {}
                for kind, y in (("round", x[x["grid"] == 0]), ("fake", x[x["grid"] > 0])):
                    o = y[f"out_{tag}"].to_numpy()
                    d = np.isin(o, (1, -1, 2))
                    dec[kind] = ((o[d] == 1).astype(float), _cl(y[d]))
                    r[f"{kind} first %"] = round(100 * (o[d] == 1).mean(), 1) if d.any() else np.nan
                    r[f"{kind} R"] = round(y[f"r_{tag}"].mean(), 3) if len(y) else np.nan
                    r[f"{kind} n"] = len(y)
                se = _boot_diff(dec["round"][0], dec["round"][1], dec["fake"][0], dec["fake"][1])
                r["se (pts)"] = round(100 * se, 1) if se == se else np.nan
                r["weeks"] = len(np.unique(dec["round"][1]))
                for h in ("train", "fwd"):
                    yr = x[(x["grid"] == 0) & (x["half"] == h)][f"out_{tag}"].to_numpy()
                    yf = x[(x["grid"] > 0) & (x["half"] == h)][f"out_{tag}"].to_numpy()
                    pr = (yr[np.isin(yr, (1, -1, 2))] == 1).mean() if len(yr) else np.nan
                    pf = (yf[np.isin(yf, (1, -1, 2))] == 1).mean() if len(yf) else np.nan
                    r[f"{h} round - fake (pts)"] = round(100 * (pr - pf), 1)
                rows[(sname, fresh, "at the level" if tag == "at" else "0.15 DATR before")] = r
    t = pd.DataFrame(rows).T
    t.index.names = ["target", "fresh", "placed"]
    return t


def example(name: str, level: float, start: str, end: str, base: str = "1h",
            margin: float = MAIN["margin"], stop: float = MAIN["stop"],
            target: float = MAIN["target"]) -> pd.DataFrame:
    """The main trade at one round level and at its fake twins (the 100 grid's 3/8 and 5/8 and
    the level's own class grid), on the approaches between start and end."""
    df = load(name, base)
    t = df["open_time"]
    S = level_class(np.array([level]), steps_of(name))[0] or min(steps_of(name))
    cand = {f"{level:g} (round)": level}
    for step in sorted({min(s for s in steps_of(name) if s >= S / 5), S}):
        for ph in FAKE:
            lv = (np.floor(level / step) + ph) * step
            cand[f"{lv:g} (fake, {step:g} grid)"] = lv
            cand[f"{lv - step:g} (fake, {step:g} grid)"] = lv - step
    a, b = pd.Timestamp(start, tz="UTC"), pd.Timestamp(end, tz="UTC")
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    A = df["A"].to_numpy(float)
    rows = []
    for tag, lv in cand.items():
        ev = approaches(df, np.array([lv]), margin)
        k = ev["k"].to_numpy(np.int64)
        when = t.iloc[k].reset_index(drop=True)
        ev = ev[((when >= a) & (when < b)).to_numpy()]
        if ev.empty:
            rows.append({"level": tag, "approach": "-", "DATR": np.nan})
            continue
        k = ev["k"].to_numpy(np.int64)
        f, e, rk, r, x, amb = _quick(o, h, l, c, k, ev["level"].to_numpy(float),
                                     ev["side"].to_numpy(np.int64), A[k], margin, stop, target,
                                     288 if base == "5m" else 24)
        for i in range(len(k)):
            rows.append({"level": tag, "approach": t.iat[k[i]].strftime("%Y-%m-%d %H:%M"),
                         "from": "above" if ev["side"].iat[i] > 0 else "below",
                         "days away": round(ev["days"].iat[i], 1) if ev["days"].iat[i] == ev["days"].iat[i] else f">{ev['lb'].iat[i]:.0f}",
                         "DATR": round(A[k[i]], 4), "entry": round(e[i], 4) if f[i] else "no fill",
                         "R": round(r[i], 2) if f[i] else np.nan,
                         "out at": t.iat[x[i]].strftime("%m-%d %H:%M") if f[i] else ""})
    return pd.DataFrame(rows)


class Study:
    """Everything above on one saved run: Study("5m") or Study("1h")."""
    def __init__(self, base: str = "5m"):
        self.base = base
        self.r = load_results(base)

    def trades(self):
        return trade_table(self.r["main_trades"])

    def markets(self, fresh="fresh90"):
        return market_table(self.r["main_trades"], fresh)

    def classes(self, fresh="fresh90"):
        return class_table(self.r["main_trades"], fresh)

    def survivors(self, fresh="fresh90"):
        return survivors(self.r["main_trades"], fresh)

    def settings(self, fresh90=True):
        return setting_table(self.r["grid"], fresh90)

    def turns(self, by_market=False):
        return turn_table(self.r["turns"], by_market)

    def tp(self):
        return tp_table(self.r["tp"])


if __name__ == "__main__":
    run(base=sys.argv[1] if len(sys.argv) > 1 else "5m")
