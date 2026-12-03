"""
NEWS + TECHNICALS (2026-12-03) -- scheduled news as its own strategy strand, tested together with
the technical signals. The user: do the live email alerts' technical signals behave better or worse
around news, and does a news surprise pointing the same way as the signal ("in tandem") help? Plus
the two practitioner ideas the survey (docs/NEWS_TECHNICALS.md) found testable here and untested:
the pending-order STRADDLE placed before a release, and the break of the FIRST CANDLE after it.

EVERYTHING BELOW WAS FIXED BEFORE ANY OF IT WAS MEASURED: the commit that adds this file runs
nothing on real prices (its tests use hand-built candles and ticks). Results come in a later commit,
and any change to these rules is named there.

COMMON
  Markets: Gold (Dukascopy XAU/USD bid: data/xauusd_1m_old + data/xauusd_1m; 5m = its 1m candles
    added up), USDJPY (Dukascopy: 5m cache, 1m in data/usdjpy_1m from 2024-07), BTC (Binance
    BTCUSDT: 5m and 1m caches, 1m from 2022-01). Their news currencies: USD for gold and BTC, USD and
    JPY for USDJPY (experiments/news_effects.currencies).
  The calendar: quant.news through news_effects.calendar(): releases with a known time.
    NEWS   a release of level HIGH or CRITICAL for the market's currencies
    QUIET  no release of MEDIUM or higher for them within 2 hours either side
    The surprise of a release minute: its lead release's (highest level, then catalog.lead_rank)
    surprise_z x direction, signed for the market (news_effects.moments: + for the base currency,
    - for the quote -- a strong US number is +z for USDJPY, -z for gold and BTC).
  Halves: each judged cell is split at its own median entry time: train before, forward from.
  Costs: each market's usual round trip (news_effects.cost_of: gold $0.20, USDJPY 0.010, BTC 3 bp).
  A candle that reaches two of a trade's levels is read along the MT5 1-minute path: a candle
    closing at or above its open goes open, low, high, close; otherwise open, high, low, close
    (break_retest's rule 3). An open beyond a level fills there, at the open. One walker (_walk)
    does every trade below, so they share this rule.
  Windows: MAIN 2019-01-01 .. 2025-05-01, where the calendar is complete (Forex Factory's archive:
    every currency and level, with forecasts, so with surprises). LATER 2025-05-01 .. 2026-11-28
    (the US releases the agencies publish, the Fed, Forex Factory's feed from Oct 2026): a
    replication, reported for every cell, judged in none. MAIN starts in 2019, not 2021: the 5m
    candles of all three markets and gold's 1m reach back that far, and the surprises end in 2025.
    The live record of Nov 2026 is the forward check (experiments/news_technicals_live.py).
  Survivors are counted against chance (rule 3): cells x 0.5^2 are positive in both halves by luck.
  A STRAND'S VERDICT (T1 Q1 better, T1 Q1 worse, T1 Q2, T2, T3, each on its own):
    PASS  at least one cell passes its rule, MORE cells are positive in both halves than chance
          gives (cells x 0.25), and every passing cell has the same sign in LATER (T1 and T3; T2's
          forward half is already its recent years)
    LEAD  a cell passes its rule but one of the other two conditions fails
    FAIL  no cell passes

T1. THE ALERTS AROUND NEWS (the user's question)
  The signals: the alerts the live config sends (alerts/alerts_config_trendlines.py), replayed on
  the whole history with the same settings. Each detector is causal; a whole-history fit equals the
  monitor's window (proved for the early break: early_break_study.events_for == EarlyBreakDetector).
    S1  "trendline broken" 5m 15m 1h 4h: strict (touch 0.3, wick 0.15, 3 touches, swing 3.5, max
        distance 8), closes=1 -- add_trendlines' tl_break_up / tl_break_dn on each timeframe's
        candles (UTC buckets from 5m, as the monitor's tf_bars). Families "S1 5m", "S1 15m",
        "S1 1h+4h" (1h and 4h breaks are few)
    S2  "trendline broken, 1m": STRICT_1M (touch 0.4, wick 0.3, max distance 20, prefer newer,
        hold 1, span 1/3) on 1m candles
    S3  "early break, 15m-4h lines": early_break_study.events_for, its 'early' rows, 15m 1h 4h
        lines on 5m closes
    S4  "early break, 5m lines": the same, 5m lines on 1m closes (base_min=1)
    S5  "wedge / triangle" BREAKOUTS, 15m 1h 4h: rising / falling wedge, ascending / descending /
        symmetrical triangle, strict (touch 0.5, wick 0.15), sensitivity normal; one signal per
        candle and direction. (The "formed" rows carry no entry and are not scored.)
  Each signal: t = the close of the candle it fired on; p = that close; its direction (+1 a break
    up / bullish, -1 down); its ATR = ATR(14) of its own timeframe at that candle (for an early
    break the LINE's, at its last closed candle, as events_for); the line's level (S1-S4).
  Candles: S1 S3 S5 on 5m, 2019-01 .. 2026-11, all three markets; S2 S4 on 1m: gold 2019-01 ..,
    BTC 2022-01 .. 2026-11-11, USDJPY 2024-07 .. (120 days of warm-up loaded before each start).
  Tags (known when the alert is sent; a scheduled release is known in advance):
    AFTER    a NEWS release in [t - 60 min, t)   (AFTER15: in [t - 15 min, t), reported)
    BEFORE   a NEWS release in [t, t + 60 min]
    QUIET    no medium-or-higher release in [t - 120 min, t + 120 min]
    For an AFTER signal the LEAD release is the highest level, then the latest, in its window. Its
    surprise for the market, z: SAME (|z| >= 1, sign z = the signal's direction), OPPOSITE (|z| >= 1,
    against), SMALL (|z| < 1), NONE (no forecast). Signals after one release share it: the
    bootstrap below resamples release moments, not signals.
  Scores:
    RACE     from p, along the base candles (1m for S2 S4, 5m for the rest), from the candle after
             the signal: 1 ATR in the signal's direction before 1 ATR against, within 24 of the
             signal's own (an early break: the line's) candles. WIN = 1, LOSS = 0; neither: left
             out of the win rate.
    TRADE A  the race as a trade: +1 / -1 R (an open past a level: what the open gives), marked to
             market when time runs out, less cost / ATR -- the cost TWICE when a NEWS release lies
             in [t - 15 min, t) (spreads widen)
    TRADE B  (lines, S1-S4) the early-break study's trade: stop half an ATR back through the line,
             target 2R, at most 10 of the line's candles, less cost / the stop distance
  THE COMPARISON (as asked): each AFTER or BEFORE signal against the same alerts at the same New York
    clock time on QUIET days: quiet signals of the same market, family, timeframe and direction,
    in the same half, whose New York time of day lies within 30 minutes of it (60 when fewer than 10;
    with fewer than 10 at 60 the signal is left out). Delta = the mean over the news signals of
    (its result - its controls' mean).
  Q1 BETTER OR WORSE. JUDGED: 7 families (S1 5m, S1 15m, S1 1h+4h, S2, S3, S4, S5) x 2 tags (AFTER,
    BEFORE) = 14 cells, the three markets pooled, MAIN, the RACE. BETTER when Delta > 0 in train AND
    forward, one-sided p < 0.05 (2,000 bootstrap draws resampling whole release moments: alerts
    after the same release move together) and >= 30 news signals in each half. WORSE: the mirror.
    TRADE A and B are reported beside it, also with the best 5 trades removed (rule 4).
  Q2 IN TANDEM. JUDGED in 2 pools: the 1m families (S2 + S4) and the rest (S1 S3 S5), AFTER
    signals of MAIN with |z| >= 1, each pool split at its own median time.
    TANDEM HELPS when win(SAME) - win(OPPOSITE) > 0 in both halves with one-sided p < 0.05 (the same
    bootstrap), >= 20 signals per arm per half, AND SAME beats its NEWS METRONOME in both halves
    with p < 0.05: the same race in the direction the surprise of ANOTHER release points (|z| >= 1,
    the same market, within a year, not the same day), begun as many minutes after that release as
    the signal came after its own, 1 ATR of the signal's timeframe AT THAT MOMENT, 3 draws a signal.
    Without the metronome, an alert in tandem could merely be the surprise's own first minutes --
    which the 30 Nov study showed cannot be traded after costs.
    TANDEM IS A TRADE when SAME's TRADE A after costs is > 0 in both halves and in forward without
    its best 5 trades, and above its news metronome's TRADE A (after the same costs) in both halves.
  Q3 THE METRONOME (rule 2), reported: every signal's race against the same race (direction, the
    signal's ATR in price, horizon) begun at the same New York clock time on 3 random QUIET days
    1-30 days AFTER it (never before: an earlier entry trades a direction not yet shown).
  RULE 1, the within-day-shuffled null: gold's 1m candles shuffled within each UTC day
    (null_control.shuffle_within_day, seeds 0 and 1; its 5m are the shuffled 1m added up), every
    signal re-detected, re-tagged and re-scored, and every Q1 / Q2 cell judged again on gold alone.
    If a shuffled cell passes the same rule, the screen manufactures passes and every T1 verdict is
    void.

T2. THE STRADDLE -- pending orders either side, placed one minute before the release (gold)
  Every US NEWS release, 2015-01-01 .. 2026-11-28. P0 = the close of the 1m candle ending at T - 1 min.
  Two distances: D1 a buy stop at P0 + 0.03 DATR and a sell stop at P0 - 0.03 DATR (DATR = the daily
  range, news_effects' A); D2 at the high and the low of the 60 minutes before (T - 61 .. T - 1 min).
  The first to fill cancels the other; its stop is the other order's level; out at T + 1 min (X1) or
  T + 5 min (X5), or at the stop. Neither filled by then: no trade. R is in units of the distance
  between the two levels (the risk if filled at its level).
  FILLS ON TICKS: Dukascopy's bid and ask for each release hour (data/xauusd_ticks). From T a buy stop
  fills on the first tick whose ASK is at or above its level, at that ask; a sell stop on the first
  BID at or below, at that bid; the stop the same way, from the NEXT tick; at the exit time the last
  tick before it, the bid for a long and the ask for a short. The costs are in these prices; nothing
  is added. The minute before T (spreads normal) is read on the 1m candles with the walker, fills at
  the level less the usual cost; a position still open at T goes on on ticks. Only hours whose bid
  ticks give every 1m candle's high and low (within $0.0015) are used.
  JUDGED: D1 / D2 x X1 / X5 x critical / high+ = 8 cells. A cell PASSES when R > 0 in train AND
  forward with >= 30 fills in each half, > 0 in forward without its best 5, and one-sided p < 0.05
  (a bootstrap over releases).
  Reported: the same straddle on 1m candles for gold, USDJPY and BTC, fills AT the level (no slip
  inside a candle: an upper bound), costs 2.5x the usual; and the METRONOME (rule 2): that 1m
  straddle at the same New York clock time on 3 random quiet days 1-30 days later, usual costs.

T3. THE FIRST CANDLE'S BREAK -- the "second move" after the release
  Every NEWS release minute on the 5-minute grid, per market, 5m candles; MAIN judged, LATER reported.
  The first candle: the K minutes from the release (K = 5 or 15), its high H and low L. From T + K a
  buy stop at H and a sell stop at L, the first to fill cancels the other; stop at the other level
  (R = H - L), target 1R beyond the level filled, out at the close T + K + 60 min. Costs 1.5x the
  usual (spreads still a little wide), in R.
  PLACEBO (the metronome): the same rule at the same New York clock time on 3 random QUIET days 1-30
  days later -- that day's K minutes are its "first candle" -- with the usual costs.
  JUDGED: 3 markets x K 5 / 15 x critical / high+ = 12 cells. A cell PASSES when R after costs > 0
  in train AND forward, above its placebo in both, > 0 in forward without its best 5, and >= 30
  trades in each half.

Run:  python -m experiments.news_technicals all     (or: t1 | t2 | t3 | report; t1-market NAME and
      t1-shuffled SEED run one market / one shuffled-gold seed, to run them side by side)
      ~1 hour: the wedge/triangle detector is the slow part (~3 minutes a market on 15m).
"""
from __future__ import annotations

import sys
import time
import warnings
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
from numba import njit

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "experiments" / "results" / "news_technicals"

MARKETS = ("Gold", "USDJPY", "BTC")
MAIN = ("2019-01-01", "2025-05-01")
LATER = ("2025-05-01", "2026-11-28")
STRADDLE_SPAN = ("2015-01-01", "2026-11-28")
WARMUP_D = 120
ONE_M_FROM = {"Gold": "2019-01-01", "BTC": "2022-01-01", "USDJPY": "2024-07-01"}
NEWS_RANK, QUIET_RANK = 3, 2                 # high (critical = 4), medium
QUIET_PAD, AFTER_MIN, AFTER15_MIN, BEFORE_MIN = 120, 60, 15, 60
Z_MIN = 1.0
HORIZON = 24                                 # the signal's (or line's) candles a race may run
B_STOP_ATR, B_RR, B_HOLD = 0.5, 2.0, 10      # TRADE B
NEWS_COST_X, NEWS_COST_WINDOW = 2.0, 15      # x the cost when NEWS lies in [t - 15 min, t)
MATCH, MATCH_WIDE, MIN_CONTROLS = 30, 60, 10
BOOT, P_MAX, TRIM = 2000, 0.05, 5
MIN_HALF = {"Q1": 30, "Q2": 20, "T2": 30, "T3": 30}
DRAWS, DAY_RANGE, METRO_YEAR = 3, (1, 30), 365
S_D1, S_RANGE_MIN, S_EXITS = 0.03, 60, (1, 5)        # T2
S_BOUND_COST_X = 2.5
T3_KS, T3_HOLD, T3_COST_X = (5, 15), 60, 1.5          # T3
MIN_NS = 60 * 10**9
H_NS, DAY_NS = 60 * MIN_NS, 1440 * MIN_NS
NY = "America/New_York"
TF_MIN = {"1m": 1, "5m": 5, "15m": 15, "1h": 60, "4h": 240}

# THE LIVE CONFIG'S SETTINGS (alerts/alerts_config_trendlines.py; a test holds them equal)
STRICT = dict(min_touches=3, atr_mult=3.5, fit="strict", line_tol_atr=0.3, wick_tol_atr=0.15,
              max_distance_atr=8.0)
STRICT_1M = dict(STRICT, line_tol_atr=0.4, wick_tol_atr=0.3, max_distance_atr=20.0,
                 prefer_newer=True, break_sustain_bars=1, min_span_frac=1 / 3)
PATTERNS = ("rising_wedge", "falling_wedge", "ascending_triangle", "descending_triangle",
            "symmetrical_triangle")
PATTERN_KW = dict(sensitivity="normal", fit="strict", wick_tol_atr=0.15, line_tol_atr=0.5)
# family -> (kind, timeframes, base candles)
FAMILIES = {
    "S1 5m": ("line", ("5m",), "5m"),
    "S1 15m": ("line", ("15m",), "5m"),
    "S1 1h+4h": ("line", ("1h", "4h"), "5m"),
    "S2 1m": ("line", ("1m",), "1m"),
    "S3 early": ("early", ("15m", "1h", "4h"), "5m"),
    "S4 early 1m": ("early", ("5m",), "1m"),
    "S5 patterns": ("pattern", ("15m", "1h", "4h"), "5m"),
}
POOLS = {"1m families": ("S2 1m", "S4 early 1m"),
         "5m-4h families": ("S1 5m", "S1 15m", "S1 1h+4h", "S3 early", "S5 patterns")}
OHLC = ["open", "high", "low", "close"]


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE WALKER: every trade in this file, one candle path rule
# ═════════════════════════════════════════════════════════════════════════════════════════════
@njit(cache=True)
def _walk(o, h, l, c, k0, k1, pos, entry, b_at, b_stop, b_tgt, s_at, s_stop, s_tgt):
    """Walk candles k0 .. k1-1. pos = +1 / -1: already in at `entry`, with the stop and target of
    that side; pos = 0: flat with a buy stop at b_at and a sell stop at s_at (NaN = none) -- the
    first to fill cancels the other and takes its side's stop and target (NaN target = none).
    An open past a level fills there, at the open; inside a candle the MT5 path (closes at or above
    its open: open, low, high, close; else open, high, low, close). Out at the close of k1-1 if
    nothing else. -> (side, entry price, exit price, entry k, exit k, how): how 0 never filled,
    1 target, 2 stop, 3 time."""
    n = c.shape[0]
    side = pos
    px = entry
    k_in = k0 - 1 if pos != 0 else -1
    stp = b_stop if pos > 0 else s_stop
    tgt = b_tgt if pos > 0 else s_tgt
    last = -1
    pts = np.empty(4)
    for k in range(k0, min(k1, n)):
        last = k
        ok = o[k]
        if side == 0:                                       # a gap through an entry level
            if b_at == b_at and ok >= b_at:
                side, px, k_in, stp, tgt = 1, ok, k, b_stop, b_tgt
            elif s_at == s_at and ok <= s_at:
                side, px, k_in, stp, tgt = -1, ok, k, s_stop, s_tgt
        elif side > 0:                                      # a gap through the stop or target
            if ok <= stp:
                return side, px, ok, k_in, k, 2
            if tgt == tgt and ok >= tgt:
                return side, px, ok, k_in, k, 1
        else:
            if ok >= stp:
                return side, px, ok, k_in, k, 2
            if tgt == tgt and ok <= tgt:
                return side, px, ok, k_in, k, 1
        pts[0] = o[k]
        pts[3] = c[k]
        if c[k] >= o[k]:
            pts[1], pts[2] = l[k], h[k]
        else:
            pts[1], pts[2] = h[k], l[k]
        for s in range(3):
            a, b = pts[s], pts[s + 1]
            if b > a:                                       # the price moves up a -> b
                if side == 0:
                    if b_at == b_at and a < b_at <= b:
                        side, px, k_in, stp, tgt = 1, b_at, k, b_stop, b_tgt
                        if tgt == tgt and px < tgt <= b:
                            return side, px, tgt, k_in, k, 1
                elif side > 0:
                    if tgt == tgt and a < tgt <= b:
                        return side, px, tgt, k_in, k, 1
                else:
                    if a < stp <= b:
                        return side, px, stp, k_in, k, 2
            elif b < a:                                     # down a -> b
                if side == 0:
                    if s_at == s_at and b <= s_at < a:
                        side, px, k_in, stp, tgt = -1, s_at, k, s_stop, s_tgt
                        if tgt == tgt and b <= tgt < px:
                            return side, px, tgt, k_in, k, 1
                elif side < 0:
                    if tgt == tgt and b <= tgt < a:
                        return side, px, tgt, k_in, k, 1
                else:
                    if b <= stp < a:
                        return side, px, stp, k_in, k, 2
    if side != 0 and last >= 0:
        return side, px, c[last], k_in, last, 3
    return 0, np.nan, np.nan, -1, -1, 0


@njit(cache=True)
def _walk_many(o, h, l, c, k0, k1, pos, entry, b_at, b_stop, b_tgt, s_at, s_stop, s_tgt):
    m = k0.shape[0]
    side = np.zeros(m, np.int64)
    px_in = np.full(m, np.nan)
    px_out = np.full(m, np.nan)
    k_in = np.full(m, -1, np.int64)
    k_out = np.full(m, -1, np.int64)
    how = np.zeros(m, np.int64)
    for i in range(m):
        if k0[i] < 0:
            continue
        r = _walk(o, h, l, c, k0[i], k1[i], pos[i], entry[i], b_at[i], b_stop[i], b_tgt[i],
                  s_at[i], s_stop[i], s_tgt[i])
        side[i], px_in[i], px_out[i], k_in[i], k_out[i], how[i] = r
    return side, px_in, px_out, k_in, k_out, how


def _arr(df: pd.DataFrame):
    return tuple(np.ascontiguousarray(df[k].to_numpy(float)) for k in OHLC)


def bracket(df: pd.DataFrame, k: np.ndarray, p: np.ndarray, side: np.ndarray, up: np.ndarray,
            dn: np.ndarray, horizon: np.ndarray) -> pd.DataFrame:
    """In at p (the close of candle k) on `side`; target `up` and stop `dn` away (price), from
    candle k+1 for `horizon` candles. -> outcome (+1 target, -1 stop, 0 neither), exit price."""
    o, h, l, c = _arr(df)
    k = np.asarray(k, np.int64)
    side = np.asarray(side, np.int64)
    p = np.asarray(p, float)
    nan = np.full(len(k), np.nan)
    tgt, stp = p + side * np.asarray(up, float), p - side * np.asarray(dn, float)
    ok = (k >= 0) & np.isfinite(p) & (np.asarray(up, float) > 0) & (np.asarray(dn, float) > 0)
    k0 = np.where(ok, k + 1, -1)
    k1 = k + 1 + np.asarray(horizon, np.int64)
    b = side > 0
    r = _walk_many(o, h, l, c, k0, k1, side, p, nan, np.where(b, stp, nan), np.where(b, tgt, nan),
                   nan, np.where(b, nan, stp), np.where(b, nan, tgt))
    how = r[5]
    out = np.where(how == 1, 1, np.where(how == 2, -1, 0))
    return pd.DataFrame({"outcome": np.where(ok, out, 0), "exit": np.where(ok, r[2], np.nan),
                         "how": np.where(ok, how, 0), "k_out": r[4]})


# ═════════════════════════════════════════════════════════════════════════════════════════════
# CANDLES
# ═════════════════════════════════════════════════════════════════════════════════════════════
def _norm(df: pd.DataFrame) -> pd.DataFrame:
    df = df[["open_time"] + OHLC].copy()
    df["open_time"] = pd.to_datetime(df["open_time"], utc=True)
    return (df.dropna().drop_duplicates("open_time").sort_values("open_time")
            .reset_index(drop=True))


def load_base(name: str, base: str, start: str, end: str) -> pd.DataFrame:
    """Candles [start - WARMUP_D days, end) with the daily range A. Read from disk only."""
    from experiments import news_effects as NE
    from experiments.fvg_magnet import daily_atr_on
    a = pd.Timestamp(start, tz="UTC") - pd.Timedelta(days=WARMUP_D)
    b = pd.Timestamp(end, tz="UTC")
    if base == "5m":
        df = NE.load_5m(name, str((a + pd.Timedelta(days=40)).date()), end)[["open_time"] + OHLC]
    elif name == "Gold":
        from experiments.dukascopy_1m import load
        parts = []
        for folder, lo, hi in (("data/xauusd_1m_old", None, "2024-07-01"),
                               ("data/xauusd_1m", "2024-07-01", None)):
            if hi is not None and pd.Timestamp(hi, tz="UTC") <= a:
                continue
            d = _norm(load(ROOT / folder))
            if lo is not None:
                d = d[d["open_time"] >= pd.Timestamp(lo, tz="UTC")]
            if hi is not None:
                d = d[d["open_time"] < pd.Timestamp(hi, tz="UTC")]
            parts.append(d)
        df = pd.concat(parts, ignore_index=True)
    elif name == "USDJPY":
        from experiments.dukascopy_1m import load
        df = load(ROOT / "data" / "usdjpy_1m")
    elif name == "BTC":
        df = pd.read_parquet(ROOT / "data" / "binance_spot_BTCUSDT_1m.parquet",
                             columns=["open_time"] + OHLC)
    else:
        raise KeyError(name)
    df = _norm(df)
    df = df[(df["open_time"] >= a) & (df["open_time"] < b)].reset_index(drop=True)
    df["A"] = daily_atr_on(df, name)
    return df


def frame(base_df: pd.DataFrame, minutes: int, base_min: int) -> pd.DataFrame:
    """`minutes` candles from the base ones, on UTC boundaries (the monitor's tf_bars)."""
    if minutes == base_min:
        return base_df[["open_time"] + OHLC].reset_index(drop=True)
    from quant.data import resample_ohlcv
    return resample_ohlcv(base_df[["open_time"] + OHLC], f"{minutes}min",
                          time_col="open_time").reset_index(drop=True)


def closes_ns(df: pd.DataFrame, minutes: int) -> np.ndarray:
    return df["open_time"].astype("int64").to_numpy() + minutes * MIN_NS


def at_close(close: np.ndarray, t: np.ndarray) -> np.ndarray:
    """Index of the candle closing exactly at t, else -1."""
    t = np.asarray(t, np.int64)
    j = np.searchsorted(close, t, "left")
    jj = np.clip(j, 0, len(close) - 1)
    return np.where((j < len(close)) & (close[jj] == t), j, -1)


def tf_atr(F: pd.DataFrame) -> np.ndarray:
    from quant.indicators.volatility import atr
    return atr(F, 14).to_numpy(float)


def atr_at(F: pd.DataFrame, minutes: int, a: np.ndarray, t: np.ndarray) -> np.ndarray:
    """ATR of the last candle of F closed at or before t."""
    cl = closes_ns(F, minutes)
    j = np.searchsorted(cl, np.asarray(t, np.int64), "right") - 1
    return np.where(j >= 0, a[np.clip(j, 0, None)], np.nan)


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE SIGNALS (the live config's alerts, replayed)
# ═════════════════════════════════════════════════════════════════════════════════════════════
SIG_COLS = ["market", "family", "tf", "line_min", "t", "k", "p", "dir", "atr", "level"]


def line_signals(name: str, base: pd.DataFrame, base_min: int, tf: str, family: str
                 ) -> pd.DataFrame:
    """S1 / S2: every close through a live strict line on its own timeframe."""
    from quant.indicators import add_trendlines
    m = TF_MIN[tf]
    F = frame(base, m, base_min)
    kw = STRICT_1M if tf == "1m" else STRICT
    d = add_trendlines(F[OHLC].copy(), **kw)
    a = tf_atr(F)
    t_cl = closes_ns(F, m)
    rows = []
    for up in (True, False):
        col = "tl_res" if up else "tl_sup"
        idx = np.flatnonzero(d[f"tl_break_{'up' if up else 'dn'}"].to_numpy(bool))
        rows.append(pd.DataFrame({"t": t_cl[idx], "p": F["close"].to_numpy(float)[idx],
                                  "dir": 1 if up else -1, "atr": a[idx],
                                  "level": d[col].to_numpy(float)[idx]}))
    return _finish(pd.concat(rows, ignore_index=True), name, family, tf, m, base, base_min)


def early_signals(name: str, base: pd.DataFrame, base_min: int, tf: str, family: str
                  ) -> pd.DataFrame:
    """S3 / S4: a coarser strict line closed through by a base candle (the alerts' early break)."""
    from experiments.early_break_study import events_for
    ev = events_for(name, base[["open_time"] + OHLC], tf, TF_MIN[tf], base_min=base_min)
    ev = ev[ev["signal"] == "early"]
    t = base["open_time"].astype("int64").to_numpy()[ev["k"].to_numpy(np.int64)] \
        + base_min * MIN_NS
    x = pd.DataFrame({"t": t, "p": base["close"].to_numpy(float)[ev["k"].to_numpy(np.int64)],
                      "dir": ev["dir"].to_numpy(np.int64), "atr": ev["atr"].to_numpy(float),
                      "level": ev["level"].to_numpy(float)})
    return _finish(x, name, family, tf, TF_MIN[tf], base, base_min)


def pattern_signals(name: str, base: pd.DataFrame, base_min: int, tf: str, family: str
                    ) -> pd.DataFrame:
    """S5: wedge / triangle breakouts, one per candle and direction."""
    from quant.indicators import add_chart_patterns
    m = TF_MIN[tf]
    F = frame(base, m, base_min)
    out = add_chart_patterns(F[OHLC].assign(volume=0.0), patterns=PATTERNS, **PATTERN_KW)
    a = tf_atr(F)
    t_cl = closes_ns(F, m)
    pdir = np.sign(out["pat_dir"].to_numpy(float))
    idx = np.unique(np.concatenate([np.flatnonzero(out[f"pat_{p}"].to_numpy(bool))
                                    for p in PATTERNS] or [np.zeros(0, np.int64)]))
    idx = idx[np.isfinite(pdir[idx]) & (pdir[idx] != 0)]
    x = pd.DataFrame({"t": t_cl[idx], "p": F["close"].to_numpy(float)[idx],
                      "dir": pdir[idx].astype(np.int64), "atr": a[idx], "level": np.nan})
    return _finish(x, name, family, tf, m, base, base_min)


def _finish(x: pd.DataFrame, name, family, tf, line_min, base, base_min) -> pd.DataFrame:
    x = x.assign(market=name, family=family, tf=tf, line_min=line_min)
    x["k"] = at_close(closes_ns(base, base_min), x["t"].to_numpy(np.int64))
    x = x[(x["k"] >= 0) & np.isfinite(x["atr"]) & (x["atr"] > 0)]
    return x[SIG_COLS].drop_duplicates(["t", "dir"]).sort_values("t").reset_index(drop=True)


def family_signals(name: str, family: str, bases: Dict[str, pd.DataFrame]) -> pd.DataFrame:
    kind, tfs, base = FAMILIES[family]
    bdf, bmin = bases[base], TF_MIN[base]
    fn = {"line": line_signals, "early": early_signals, "pattern": pattern_signals}[kind]
    parts = [fn(name, bdf, bmin, tf, family) for tf in tfs]
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=SIG_COLS)


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE NEWS TAGS
# ═════════════════════════════════════════════════════════════════════════════════════════════
def news_moments(cal: pd.DataFrame, name: str) -> Tuple[pd.DataFrame, np.ndarray]:
    """(NEWS release minutes for the market: T, rank, z for the market; the sorted minutes of
    every medium-or-higher release, for QUIET)."""
    from experiments import news_effects as NE
    mo = NE.moments(cal, name)
    hi = mo[mo["rank"] >= NEWS_RANK][["T", "rank", "z", "cur", "title"]].reset_index(drop=True)
    med = np.sort(mo.loc[mo["rank"] >= QUIET_RANK, "T"].to_numpy(np.int64))
    return hi, med


def ny_clock(t: np.ndarray) -> np.ndarray:
    """New York minutes after midnight."""
    d = pd.DatetimeIndex(pd.to_datetime(np.asarray(t, np.int64), utc=True)).tz_convert(NY)
    return (d.hour * 60 + d.minute).to_numpy(np.int64)


def tag(sig: pd.DataFrame, hi: pd.DataFrame, med: np.ndarray) -> pd.DataFrame:
    """AFTER / AFTER15 / BEFORE / QUIET, the lead release (T, rank, z) and SAME / OPPOSITE /
    SMALL / NONE, the cluster of each tag, the New York clock."""
    t = sig["t"].to_numpy(np.int64)
    T = hi["T"].to_numpy(np.int64)
    rk = hi["rank"].to_numpy(np.int64)
    z = hi["z"].to_numpy(float)
    order = np.argsort(T, kind="stable")
    T, rk, z = T[order], rk[order], z[order]
    lo = np.searchsorted(T, t - AFTER_MIN * MIN_NS, "left")
    hi_ = np.searchsorted(T, t, "left")                    # [t - 60, t)
    lead_T = np.full(len(t), -1, np.int64)
    lead_rk = np.zeros(len(t), np.int64)
    lead_z = np.full(len(t), np.nan)
    for i in np.flatnonzero(hi_ > lo):
        seg = np.arange(lo[i], hi_[i])
        best = seg[np.lexsort((T[seg], rk[seg]))[-1]]      # highest level, then the latest
        lead_T[i], lead_rk[i], lead_z[i] = T[best], rk[best], z[best]
    lo15 = np.searchsorted(T, t - AFTER15_MIN * MIN_NS, "left")
    b0 = np.searchsorted(T, t, "left")
    b1 = np.searchsorted(T, t + BEFORE_MIN * MIN_NS, "right")      # [t, t + 60]
    q0 = np.searchsorted(med, t - QUIET_PAD * MIN_NS, "left")
    q1 = np.searchsorted(med, t + QUIET_PAD * MIN_NS, "right")
    out = sig.copy()
    out["after"] = lead_T >= 0
    out["after15"] = hi_ > lo15
    out["before"] = b1 > b0
    out["quiet"] = q1 == q0
    out["lead_T"], out["lead_rank"], out["z"] = lead_T, lead_rk, lead_z
    out["before_T"] = np.where(b1 > b0, T[np.clip(b0, 0, max(len(T) - 1, 0))] if len(T) else -1,
                               -1)
    d = out["dir"].to_numpy(np.int64)
    rel = np.where(~np.isfinite(lead_z), "NONE",
                   np.where(np.abs(lead_z) < Z_MIN, "SMALL",
                            np.where(np.sign(lead_z) == d, "SAME", "OPPOSITE")))
    out["tandem"] = np.where(lead_T >= 0, rel, "")
    out["clock"] = ny_clock(t)
    out["news_cost"] = hi_ > lo15                          # a NEWS release in [t - 15, t)
    return out


# ═════════════════════════════════════════════════════════════════════════════════════════════
# SCORES
# ═════════════════════════════════════════════════════════════════════════════════════════════
def score(sig: pd.DataFrame, base: pd.DataFrame, base_min: int, name: str) -> pd.DataFrame:
    """RACE, TRADE A and TRADE B for every signal (columns win, r_a, r_b)."""
    from experiments import news_effects as NE
    if sig.empty:
        return sig.assign(outcome=0, win=np.nan, r_a=np.nan, r_b=np.nan)
    k = sig["k"].to_numpy(np.int64)
    p = sig["p"].to_numpy(float)
    d = sig["dir"].to_numpy(np.int64)
    A = sig["atr"].to_numpy(float)
    per = sig["line_min"].to_numpy(np.int64) // base_min
    cost = NE.cost_of(name, p) * np.where(sig["news_cost"].to_numpy(bool), NEWS_COST_X, 1.0)
    ra = bracket(base, k, p, d, A, A, HORIZON * per)
    out = sig.copy()
    out["outcome"] = ra["outcome"].to_numpy()
    out["win"] = np.where(ra["outcome"] == 1, 1.0, np.where(ra["outcome"] == -1, 0.0, np.nan))
    out["r_a"] = d * (ra["exit"].to_numpy() - p) / A - cost / A
    lvl = sig["level"].to_numpy(float)
    stop_d = np.abs(p - (lvl - d * B_STOP_ATR * A))
    stop_d = np.where(np.isfinite(stop_d) & (stop_d > 0), stop_d, np.nan)
    rb = bracket(base, k, p, d, B_RR * np.nan_to_num(stop_d), np.nan_to_num(stop_d),
                 B_HOLD * per)
    out["r_b"] = np.where(np.isfinite(stop_d),
                          d * (rb["exit"].to_numpy() - p) / stop_d - cost / stop_d, np.nan)
    return out


def _valid_starts(base: pd.DataFrame, base_min: int, t: np.ndarray, med: np.ndarray) -> np.ndarray:
    """The base index of the candle closing at each t, -1 when there is none or t is not QUIET."""
    k = at_close(closes_ns(base, base_min), t)
    q0 = np.searchsorted(med, np.asarray(t, np.int64) - QUIET_PAD * MIN_NS, "left")
    q1 = np.searchsorted(med, np.asarray(t, np.int64) + QUIET_PAD * MIN_NS, "right")
    return np.where(q1 == q0, k, -1)


def same_clock_later(t: np.ndarray, days: Sequence[int]) -> np.ndarray:
    """[n, len(days)]: the same New York clock time `days` later (UTC ns; -1 where that clock time
    does not exist that day)."""
    loc = pd.DatetimeIndex(pd.to_datetime(np.asarray(t, np.int64), utc=True)).tz_convert(NY)
    loc = loc.tz_localize(None)
    out = np.full((len(t), len(days)), -1, np.int64)
    for j, d in enumerate(days):
        v = (loc + pd.Timedelta(days=int(d))).tz_localize(NY, ambiguous="NaT",
                                                          nonexistent="NaT")
        x = v.tz_convert("UTC").asi8.copy()
        x[v.isna()] = -1
        out[:, j] = x
    return out


def metronome_starts(base: pd.DataFrame, base_min: int, t: np.ndarray, med: np.ndarray,
                     seed: int = 0) -> np.ndarray:
    """[n, DRAWS] base indices: the same New York clock time on DRAWS random QUIET days 1-30 days
    AFTER t (a day without a candle at that time does not count); -1 where fewer exist."""
    rng = np.random.default_rng(seed)
    days = np.arange(DAY_RANGE[0], DAY_RANGE[1] + 1)
    cand = same_clock_later(t, days)
    ks = _valid_starts(base, base_min, cand.ravel(), med).reshape(cand.shape)
    ks[cand < 0] = -1
    out = np.full((len(t), DRAWS), -1, np.int64)
    for i in range(len(t)):
        ok = np.flatnonzero(ks[i] >= 0)
        if len(ok):
            pick = rng.choice(ok, size=min(DRAWS, len(ok)), replace=False)
            out[i, :len(pick)] = ks[i, pick]
    return out


def metronome(sig: pd.DataFrame, base: pd.DataFrame, base_min: int, med: np.ndarray,
              seed: int = 0) -> pd.DataFrame:
    """Q3: each signal's race begun at the same New York clock time on random quiet days after
    it, same direction, the signal's ATR in price, same horizon -> metro_win (mean of the draws
    that resolved)."""
    if sig.empty:
        return sig.assign(metro_win=np.nan)
    ks = metronome_starts(base, base_min, sig["t"].to_numpy(np.int64), med, seed)
    c = base["close"].to_numpy(float)
    per = sig["line_min"].to_numpy(np.int64) // base_min
    wins = np.full(ks.shape, np.nan)
    for j in range(ks.shape[1]):
        kj = ks[:, j]
        pj = np.where(kj >= 0, c[np.clip(kj, 0, None)], np.nan)
        r = bracket(base, kj, pj, sig["dir"].to_numpy(np.int64), sig["atr"].to_numpy(float),
                    sig["atr"].to_numpy(float), HORIZON * per)
        o = r["outcome"].to_numpy()
        wins[:, j] = np.where(kj < 0, np.nan, np.where(o == 1, 1.0, np.where(o == -1, 0.0,
                                                                              np.nan)))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        return sig.assign(metro_win=np.nanmean(wins, axis=1))


def news_metronome(sig: pd.DataFrame, hi: pd.DataFrame, base: pd.DataFrame, base_min: int,
                   atr_of, name: str, seed: int = 0) -> pd.DataFrame:
    """Q2: for each AFTER signal with |z| >= 1, the same race begun as many minutes after ANOTHER
    release with |z| >= 1 (same market, within a year, not the same day), in the direction its
    surprise points times the signal's relation to its own (+1 SAME, -1 OPPOSITE), 1 ATR of the
    signal's timeframe at that moment (atr_of(family, tf, t)). -> nm_win, nm_r_a (means of the
    draws)."""
    from experiments import news_effects as NE
    out = sig.assign(nm_win=np.nan, nm_r_a=np.nan)
    use = np.flatnonzero(out["tandem"].isin(["SAME", "OPPOSITE"]).to_numpy())
    if not len(use):
        return out
    rng = np.random.default_rng(seed)
    big = hi[np.isfinite(hi["z"]) & (hi["z"].abs() >= Z_MIN)]
    BT = big["T"].to_numpy(np.int64)
    Bz = big["z"].to_numpy(float)
    cl = closes_ns(base, base_min)
    c = base["close"].to_numpy(float)
    win = np.full((len(out), DRAWS), np.nan)
    ra = np.full((len(out), DRAWS), np.nan)
    for i in use:
        r = out.iloc[i]
        T0 = int(r["lead_T"])
        ok = (np.abs(BT - T0) <= METRO_YEAR * DAY_NS) & (BT // DAY_NS != T0 // DAY_NS)
        cand = np.flatnonzero(ok)
        if not len(cand):
            continue
        pick = rng.choice(cand, size=min(DRAWS, len(cand)), replace=False)
        rel = 1 if r["tandem"] == "SAME" else -1
        ts = BT[pick] + (int(r["t"]) - T0)
        ks = at_close(cl, ts)
        dirs = (np.sign(Bz[pick]) * rel).astype(np.int64)
        A = np.array([atr_of(r["family"], r["tf"], x) for x in ts], float)
        per = int(r["line_min"]) // base_min
        pj = np.where(ks >= 0, c[np.clip(ks, 0, None)], np.nan)
        good = (ks >= 0) & np.isfinite(A) & (A > 0)
        if not good.any():
            continue
        res = bracket(base, np.where(good, ks, -1), pj, dirs, np.where(good, A, 1.0),
                      np.where(good, A, 1.0), np.full(len(ks), HORIZON * per))
        o = res["outcome"].to_numpy()
        # the metronome sits as long after its release as the signal after its own, so it pays the
        # same news cost
        cost = NE.cost_of(name, pj) * (NEWS_COST_X if r["news_cost"] else 1.0)
        rr = dirs * (res["exit"].to_numpy() - pj) / A - cost / A
        win[i, :len(pick)] = np.where(good, np.where(o == 1, 1.0, np.where(o == -1, 0.0, np.nan)),
                                      np.nan)
        ra[i, :len(pick)] = np.where(good, rr, np.nan)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        out["nm_win"] = np.nanmean(win, axis=1)
        out["nm_r_a"] = np.nanmean(ra, axis=1)
    return out


# ═════════════════════════════════════════════════════════════════════════════════════════════
# JUDGING T1
# ═════════════════════════════════════════════════════════════════════════════════════════════
def _circ(a: np.ndarray, b: float) -> np.ndarray:
    d = np.abs(a - b) % 1440
    return np.minimum(d, 1440 - d)


def expectation(news: pd.DataFrame, quiet: pd.DataFrame, col: str, split: int
                ) -> Tuple[np.ndarray, np.ndarray]:
    """Each news signal's controls: QUIET signals of the same market, family, timeframe and
    direction, in the same half, within MATCH (else MATCH_WIDE) New York minutes, with a result
    in `col`. -> (their mean, how many); NaN with fewer than MIN_CONTROLS."""
    E = np.full(len(news), np.nan)
    N = np.zeros(len(news), np.int64)
    if news.empty or quiet.empty:
        return E, N
    q = quiet[np.isfinite(quiet[col])]
    q_half = q["t"].to_numpy(np.int64) >= split
    keys = ["market", "family", "tf", "dir"]
    groups = {kk: g for kk, g in q.assign(_h=q_half).groupby(keys + ["_h"], sort=False)}
    n_half = news["t"].to_numpy(np.int64) >= split
    for i, (r, h_) in enumerate(zip(news[keys + ["clock"]].itertuples(index=False), n_half)):
        g = groups.get((r.market, r.family, r.tf, r.dir, bool(h_)))
        if g is None:
            continue
        dist = _circ(g["clock"].to_numpy(np.int64), r.clock)
        for w in (MATCH, MATCH_WIDE):
            m = dist <= w
            if m.sum() >= MIN_CONTROLS:
                E[i] = float(g.loc[m, col].mean())
                N[i] = int(m.sum())
                break
    return E, N


def cluster_boot(d: np.ndarray, cl: np.ndarray, n: int = BOOT, seed: int = 0) -> np.ndarray:
    """Bootstrap means of d resampling whole clusters (release moments) with replacement."""
    ok = np.isfinite(d)
    d, cl = d[ok], np.asarray(cl)[ok]
    if not len(d):
        return np.full(n, np.nan)
    u, inv = np.unique(cl, return_inverse=True)
    sums = np.bincount(inv, weights=d)
    cnts = np.bincount(inv).astype(float)
    rng = np.random.default_rng(seed)
    pick = rng.integers(0, len(u), size=(n, len(u)))
    return sums[pick].sum(1) / cnts[pick].sum(1)


def cluster_boot_diff(w: np.ndarray, a: np.ndarray, cl: np.ndarray, n: int = BOOT, seed: int = 0
                      ) -> np.ndarray:
    """Bootstrap of mean(w | a) - mean(w | not a), resampling whole clusters."""
    ok = np.isfinite(w)
    w, a, cl = w[ok], np.asarray(a, bool)[ok], np.asarray(cl)[ok]
    u, inv = np.unique(cl, return_inverse=True)
    s1 = np.bincount(inv, weights=np.where(a, w, 0.0), minlength=len(u))
    n1 = np.bincount(inv, weights=a.astype(float), minlength=len(u))
    s0 = np.bincount(inv, weights=np.where(a, 0.0, w), minlength=len(u))
    n0 = np.bincount(inv, weights=(~a).astype(float), minlength=len(u))
    rng = np.random.default_rng(seed)
    pick = rng.integers(0, len(u), size=(n, len(u)))
    with np.errstate(all="ignore"):
        return s1[pick].sum(1) / n1[pick].sum(1) - s0[pick].sum(1) / n0[pick].sum(1)


def _trim(v: np.ndarray, k: int = TRIM) -> float:
    v = np.sort(v[np.isfinite(v)])
    return float(v[:len(v) - k].mean()) if len(v) > k + 2 else np.nan


def judge_q1(sig: pd.DataFrame, families: Sequence[str], tag_col: str, cluster_col: str,
             min_half: int = MIN_HALF["Q1"]) -> dict:
    """One Q1 cell: news signals (tag_col) of these families against their quiet controls."""
    x = sig[sig["family"].isin(families)]
    news, quiet = x[x[tag_col]], x[x["quiet"]]
    news = news[np.isfinite(news["win"])]
    row = {"families": "+".join(families), "tag": tag_col, "news signals": len(news)}
    if len(news) < 2 * min_half:
        row.update(verdict="too few", passes_better=False, passes_worse=False)
        return row
    split = int(np.median(news["t"].to_numpy(np.int64)))
    E, N = expectation(news, quiet, "win", split)
    ok = np.isfinite(E)
    d = news["win"].to_numpy(float) - E
    half = news["t"].to_numpy(np.int64) >= split
    signs = []
    for hf, m in (("train", ~half), ("fwd", half)):
        mm = m & ok
        row[f"n {hf}"] = int(mm.sum())
        row[f"win {hf}"] = round(float(news["win"].to_numpy(float)[mm].mean()), 3) if mm.any() \
            else np.nan
        row[f"quiet same clock {hf}"] = round(float(E[mm].mean()), 3) if mm.any() else np.nan
        row[f"delta {hf}"] = round(float(d[mm].mean()), 3) if mm.any() else np.nan
        signs.append(np.sign(d[mm].mean()) if mm.sum() >= min_half else 0)
    bs = cluster_boot(np.where(ok, d, np.nan), news[cluster_col].to_numpy())
    row["delta"] = round(float(np.nanmean(np.where(ok, d, np.nan))), 3)
    row["p better"] = round(float(np.mean(bs <= 0)), 4)
    row["p worse"] = round(float(np.mean(bs >= 0)), 4)
    for col in ("r_a", "r_b"):
        v = news[col].to_numpy(float)
        Er, _ = expectation(news, quiet, col, split)
        okr = np.isfinite(v) & np.isfinite(Er)
        for hf, m in (("train", ~half), ("fwd", half)):
            mm = m & okr
            row[f"{col} {hf}"] = round(float(v[mm].mean()), 3) if mm.any() else np.nan
            row[f"{col} quiet {hf}"] = round(float(Er[mm].mean()), 3) if mm.any() else np.nan
        row[f"{col} fwd without best {TRIM}"] = round(_trim(v[half & okr]), 3) \
            if (half & okr).sum() > TRIM + 2 else np.nan
    row["passes_better"] = bool(signs == [1, 1] and row["p better"] < P_MAX)
    row["passes_worse"] = bool(signs == [-1, -1] and row["p worse"] < P_MAX)
    row["positive both"] = bool(signs == [1, 1])
    row["negative both"] = bool(signs == [-1, -1])
    row["verdict"] = ("BETTER" if row["passes_better"] else "WORSE" if row["passes_worse"]
                      else "no difference")
    return row


def q1_table(sig: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for fam in FAMILIES:
        for tg, cl in (("after", "lead_T"), ("before", "before_T")):
            rows.append(judge_q1(sig, (fam,), tg, cl))
    return pd.DataFrame(rows)


def judge_q2(sig: pd.DataFrame, families: Sequence[str], min_half: int = MIN_HALF["Q2"]) -> dict:
    """One Q2 pool: SAME against OPPOSITE, and SAME against its news metronome."""
    x = sig[sig["family"].isin(families) & sig["after"]
            & sig["tandem"].isin(["SAME", "OPPOSITE"])]
    x = x[np.isfinite(x["win"])]
    row = {"pool": "+".join(families), "signals": len(x)}
    if len(x) < 4 * min_half:
        row.update(verdict="too few", helps=False, trade=False)
        return row
    split = int(np.median(x["t"].to_numpy(np.int64)))
    half = x["t"].to_numpy(np.int64) >= split
    same = x["tandem"].to_numpy() == "SAME"
    w = x["win"].to_numpy(float)
    ok_so, ok_nm, ok_tr = [], [], []
    for hf, m in (("train", ~half), ("fwd", half)):
        a, b = w[m & same], w[m & ~same]
        row[f"n same {hf}"], row[f"n opposite {hf}"] = len(a), len(b)
        row[f"win same {hf}"] = round(float(a.mean()), 3) if len(a) else np.nan
        row[f"win opposite {hf}"] = round(float(b.mean()), 3) if len(b) else np.nan
        nm = x["nm_win"].to_numpy(float)[m & same]
        row[f"news metronome {hf}"] = round(float(np.nanmean(nm)), 3) if np.isfinite(nm).any() \
            else np.nan
        ra = x["r_a"].to_numpy(float)[m & same]
        nra = x["nm_r_a"].to_numpy(float)[m & same]
        row[f"same r_a {hf}"] = round(float(np.nanmean(ra)), 3) if len(ra) else np.nan
        row[f"metronome r_a {hf}"] = round(float(np.nanmean(nra)), 3) if np.isfinite(nra).any() \
            else np.nan
        enough = len(a) >= min_half and len(b) >= min_half
        ok_so.append(enough and a.mean() > b.mean())
        ok_nm.append(enough and np.isfinite(nm).any() and a.mean() > np.nanmean(nm))
        ok_tr.append(enough and np.nanmean(ra) > 0 and np.isfinite(nra).any()
                     and np.nanmean(ra) > np.nanmean(nra))
    cl = x["lead_T"].to_numpy()
    bs = cluster_boot_diff(w, same, cl)
    row["same - opposite"] = round(float(w[same].mean() - w[~same].mean()), 3)
    row["p same > opposite"] = round(float(np.mean(~(bs > 0))), 4)
    dnm = w - x["nm_win"].to_numpy(float)
    bs2 = cluster_boot(np.where(same, dnm, np.nan), cl)
    row["same - metronome"] = round(float(np.nanmean(np.where(same, dnm, np.nan))), 3)
    row["p same > metronome"] = round(float(np.mean(bs2 <= 0)), 4)
    ra_f = x["r_a"].to_numpy(float)[half & same]
    row[f"same r_a fwd without best {TRIM}"] = round(_trim(ra_f), 3)
    row["helps"] = bool(all(ok_so) and all(ok_nm) and row["p same > opposite"] < P_MAX
                        and row["p same > metronome"] < P_MAX)
    tm = row[f"same r_a fwd without best {TRIM}"]
    row["trade"] = bool(all(ok_tr) and tm == tm and tm > 0)
    row["positive both"] = bool(all(ok_so))
    row["verdict"] = "HELPS" if row["helps"] else "no help"
    return row


def q2_table(sig: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame([judge_q2(sig, fams) for fams in POOLS.values()])


def tandem_table(sig: pd.DataFrame) -> pd.DataFrame:
    """Reported: win rate and TRADE A by family x tandem relation (AFTER signals) next to QUIET."""
    rows = []
    for fam, x in sig.groupby("family", sort=False):
        for lab, y in [("QUIET", x[x["quiet"]])] + [(r, x[x["after"] & (x["tandem"] == r)])
                                                     for r in ("SAME", "OPPOSITE", "SMALL",
                                                               "NONE")]:
            w = y["win"].to_numpy(float)
            rows.append({"family": fam, "signals": lab, "n": int(np.isfinite(w).sum()),
                         "win": round(float(np.nanmean(w)), 3) if np.isfinite(w).any() else np.nan,
                         "r_a": round(float(y["r_a"].mean()), 3) if len(y) else np.nan,
                         "r_b": round(float(y["r_b"].mean()), 3) if y["r_b"].notna().any()
                         else np.nan})
    return pd.DataFrame(rows)


def metronome_table(sig: pd.DataFrame) -> pd.DataFrame:
    """Q3, reported: does the alert beat random timing at the same clock time, quiet and news?"""
    rows = []
    for fam, x in sig.groupby("family", sort=False):
        for lab, y in (("QUIET", x[x["quiet"]]), ("AFTER", x[x["after"]]),
                       ("BEFORE", x[x["before"]])):
            y = y[np.isfinite(y["win"]) & np.isfinite(y["metro_win"])]
            rows.append({"family": fam, "signals": lab, "n": len(y),
                         "win": round(float(y["win"].mean()), 3) if len(y) else np.nan,
                         "metronome": round(float(y["metro_win"].mean()), 3) if len(y) else np.nan,
                         "edge": round(float((y["win"] - y["metro_win"]).mean()), 3) if len(y)
                         else np.nan})
    return pd.DataFrame(rows)


# ═════════════════════════════════════════════════════════════════════════════════════════════
# T1: ONE MARKET
# ═════════════════════════════════════════════════════════════════════════════════════════════
def market_signals(name: str, cal: pd.DataFrame, end: str = LATER[1],
                   bases: Optional[Dict[str, pd.DataFrame]] = None, seed: int = 0,
                   verbose: bool = True) -> pd.DataFrame:
    """Every family's signals for one market, tagged and scored, with both metronomes."""
    t0 = time.perf_counter()
    if bases is None:
        bases = {"5m": load_base(name, "5m", MAIN[0], end),
                 "1m": load_base(name, "1m", ONE_M_FROM[name], end)}
    hi, med = news_moments(cal, name)
    frames_atr: Dict[Tuple[str, int], Tuple[pd.DataFrame, np.ndarray]] = {}

    def atr_of(family, tf, t):
        _, _, base = FAMILIES[family]
        key = (tf, TF_MIN[base])
        if key not in frames_atr:
            F = frame(bases[base], TF_MIN[tf], TF_MIN[base])
            frames_atr[key] = (F, tf_atr(F))
        F, a = frames_atr[key]
        return float(atr_at(F, TF_MIN[tf], a, np.array([t]))[0])

    parts = []
    for fam in FAMILIES:
        _, _, base = FAMILIES[fam]
        bdf, bmin = bases[base], TF_MIN[base]
        s = family_signals(name, fam, bases)
        lo = pd.Timestamp(MAIN[0] if base == "5m" else max(MAIN[0], ONE_M_FROM[name]),
                          tz="UTC").value
        s = s[(s["t"] >= lo) & (s["t"] < pd.Timestamp(end, tz="UTC").value)]
        s = tag(s, hi, med)
        s = score(s, bdf, bmin, name)
        s = metronome(s, bdf, bmin, med, seed)
        s = news_metronome(s, hi, bdf, bmin, atr_of, name, seed)
        parts.append(s)
        if verbose:
            print(f"  {name} {fam}: {len(s):,} signals ({time.perf_counter() - t0:.0f}s)",
                  flush=True)
    out = pd.concat(parts, ignore_index=True)
    out["window"] = np.where(out["t"] < pd.Timestamp(LATER[0], tz="UTC").value, "MAIN", "LATER")
    return out


def shuffled_bases(seed: int) -> Dict[str, pd.DataFrame]:
    """Rule 1: gold's 1m candles shuffled within each UTC day; the 5m are those added up."""
    from experiments.null_control import shuffle_within_day
    from experiments.fvg_magnet import daily_atr_on
    m1 = load_base("Gold", "1m", MAIN[0], LATER[1])
    d = m1[["open_time"] + OHLC].assign(t=m1["open_time"], volume=1.0)
    s = shuffle_within_day(d, seed=seed)[["open_time"] + OHLC]
    s["A"] = daily_atr_on(s, "Gold")
    m5 = frame(s, 5, 1)
    m5["A"] = daily_atr_on(m5, "Gold")
    return {"1m": s, "5m": m5}


# ═════════════════════════════════════════════════════════════════════════════════════════════
# T2: THE STRADDLE
# ═════════════════════════════════════════════════════════════════════════════════════════════
@njit(cache=True)
def _tick_trade(tt, bid, ask, t0, t1, pos, entry, up, dn):
    """From t0 to t1 on ticks: flat (pos 0) -> a buy stop at `up` (first ask >= up, at that ask)
    and a sell stop at `dn` (first bid <= dn, at that bid); in -> the stop at the other level from
    the NEXT tick; at t1 the last tick before it (a long at its bid, a short at its ask).
    -> (side, entry, exit, how: 0 none, 2 stop, 3 time)."""
    n = tt.shape[0]
    i = np.searchsorted(tt, t0)
    side = pos
    px = entry
    start_stop = i
    while i < n and tt[i] < t1:
        if side == 0:
            if ask[i] >= up:
                side, px, start_stop = 1, ask[i], i + 1
            elif bid[i] <= dn:
                side, px, start_stop = -1, bid[i], i + 1
        elif i >= start_stop:
            if side > 0 and bid[i] <= dn:
                return side, px, bid[i], 2
            if side < 0 and ask[i] >= up:
                return side, px, ask[i], 2
        i += 1
    if side == 0:
        return 0, np.nan, np.nan, 0
    j = np.searchsorted(tt, t1) - 1                      # the last tick before t1
    if j < 0:
        return 0, np.nan, np.nan, 0
    return side, px, (bid[j] if side > 0 else ask[j]), 3


def whole_hours(hours: Sequence[int], m1: pd.DataFrame, tol: float = 0.0015) -> Dict[int, bool]:
    """Is each saved hour whole? Its bid ticks must give every 1m candle's high and low
    (round_numbers_ticks.check_hours' rule, against both 1m folders)."""
    from experiments.round_numbers_ticks import hour_path
    t = m1["open_time"].astype("int64").to_numpy()
    out = {}
    for h in hours:
        p = hour_path(h)
        if not p.exists():
            out[h] = False
            continue
        lo, hi = np.searchsorted(t, h * H_NS), np.searchsorted(t, (h + 1) * H_NS)
        cand = m1.iloc[lo:hi]
        tk = pd.read_parquet(p)
        if tk.empty or cand.empty:
            out[h] = bool(cand.empty and tk.empty)
            continue
        g = (tk.assign(open_time=pd.to_datetime(tk["t"], utc=True).dt.floor("min"))
             .groupby("open_time")["bid"].agg(["max", "min"]))
        x = cand.set_index("open_time")[["high", "low"]].join(g, how="left")
        ok = ((x["high"] - x["max"]).abs() <= tol) & ((x["low"] - x["min"]).abs() <= tol)
        out[h] = bool(ok.all())
    return out


def straddle_levels(m1: pd.DataFrame, T: np.ndarray) -> pd.DataFrame:
    """P0, the daily range, D1 and D2 levels, and k_pre (the candle [T-1, T)) per release."""
    t = m1["open_time"].astype("int64").to_numpy()
    k_pre = at_close(t + MIN_NS, np.asarray(T, np.int64))          # closes at T
    k_p0 = at_close(t + MIN_NS, np.asarray(T, np.int64) - MIN_NS)  # closes at T - 1 min
    c, h, l, A = (m1[k].to_numpy(float) for k in ("close", "high", "low", "A"))
    rows = []
    for i, Ti in enumerate(np.asarray(T, np.int64)):
        k0, kp = int(k_p0[i]), int(k_pre[i])
        if k0 < 0 or kp < 0 or not A[k0] > 0:
            rows.append(dict(P0=np.nan, A=np.nan, d1_up=np.nan, d1_dn=np.nan, d2_up=np.nan,
                             d2_dn=np.nan, k_pre=-1))
            continue
        a = np.searchsorted(t, Ti - (S_RANGE_MIN + 1) * MIN_NS)
        w = slice(a, k0 + 1)                                       # T-61 .. T-1 min
        P0 = c[k0]
        rows.append(dict(P0=P0, A=A[k0], d1_up=P0 + S_D1 * A[k0], d1_dn=P0 - S_D1 * A[k0],
                         d2_up=h[w].max(), d2_dn=l[w].min(), k_pre=kp))
    return pd.DataFrame(rows)


def straddle_ticks(m1: pd.DataFrame, rel: pd.DataFrame, ticks_of, usual_cost: float = 0.20
                   ) -> pd.DataFrame:
    """T2 on ticks: per release x distance x exit. rel: T, rank. ticks_of(hour) -> DataFrame
    (t, bid, ask) or None when the hour is not whole."""
    o, h, l, c = _arr(m1)
    lv = straddle_levels(m1, rel["T"].to_numpy(np.int64))
    nan = np.nan
    rows = []
    for i, r in enumerate(rel.itertuples(index=False)):
        L = lv.iloc[i]
        if L["k_pre"] < 0:
            continue
        tk = ticks_of(int(r.T // H_NS))
        if tk is None:
            continue
        tt = pd.to_datetime(tk["t"], utc=True).astype("int64").to_numpy()
        bid, ask = tk["bid"].to_numpy(float), tk["ask"].to_numpy(float)
        for dist in ("D1", "D2"):
            up, dn = float(L[f"{dist.lower()}_up"]), float(L[f"{dist.lower()}_dn"])
            if not (up > dn):
                continue
            kp = int(L["k_pre"])
            # the minute before the release, on its 1m candle (spreads normal)
            pre = _walk(o, h, l, c, kp, kp + 1, 0, nan, up, dn, nan, dn, up, nan)
            for X in S_EXITS:
                t1 = int(r.T) + X * MIN_NS
                if pre[5] == 2:                                   # stopped before the release
                    side, e_in, e_out, how = pre[0], pre[1], pre[2], 2
                    cost = usual_cost
                else:
                    side0 = int(pre[0])
                    res = _tick_trade(tt, bid, ask, int(r.T), t1, side0,
                                      pre[1] if side0 else nan, up, dn)
                    side, e_in, e_out, how = res
                    cost = usual_cost if side0 else 0.0
                if side == 0:
                    rows.append(dict(T=int(r.T), rank=int(r.rank), dist=dist, exit=X, filled=False,
                                     R=np.nan))
                    continue
                R = (side * (e_out - e_in) - cost) / (up - dn)
                rows.append(dict(T=int(r.T), rank=int(r.rank), dist=dist, exit=X, filled=True,
                                 side=int(side), entry=e_in, out=e_out, how=int(how), R=R,
                                 pre_release=bool(pre[0] != 0)))
    return pd.DataFrame(rows)


def straddle_candles(m1: pd.DataFrame, T: np.ndarray, cost: np.ndarray) -> pd.DataFrame:
    """T2 on 1m candles: fills AT the level (or the open past it), the MT5 path; cost in price.
    The upper bound on gold, the only test on USDJPY and BTC, and the metronome's engine."""
    o, h, l, c = _arr(m1)
    lv = straddle_levels(m1, np.asarray(T, np.int64))
    rows = []
    for dist in ("D1", "D2"):
        up, dn = lv[f"{dist.lower()}_up"].to_numpy(float), lv[f"{dist.lower()}_dn"].to_numpy(float)
        ok = (lv["k_pre"].to_numpy() >= 0) & (up > dn)
        k0 = np.where(ok, lv["k_pre"].to_numpy(np.int64), -1)
        nan = np.full(len(k0), np.nan)
        for X in S_EXITS:
            r = _walk_many(o, h, l, c, k0, k0 + 1 + X, np.zeros(len(k0), np.int64), nan,
                           np.where(ok, up, nan), np.where(ok, dn, nan), nan,
                           np.where(ok, dn, nan), np.where(ok, up, nan), nan)
            side = r[0]
            R = np.where(side != 0, (side * (r[2] - r[1]) - cost) / (up - dn), np.nan)
            rows.append(pd.DataFrame({"T": np.asarray(T, np.int64), "dist": dist, "exit": X,
                                      "filled": side != 0, "R": R}))
    return pd.concat(rows, ignore_index=True)


def judge_returns(R: np.ndarray, T: np.ndarray, min_half: int, placebo: Optional[np.ndarray] = None,
                  placebo_T: Optional[np.ndarray] = None) -> dict:
    """T2 / T3 pass rule on per-trade R: > 0 in train and forward (split at the median T), >= min_half
    each, > 0 in forward without the best TRIM, above the placebo in both halves when one is given;
    one-sided bootstrap p (releases resampled) reported, and required for T2 by the caller."""
    ok = np.isfinite(R)
    R, T = R[ok], np.asarray(T, np.int64)[ok]
    row = {"trades": len(R)}
    if len(R) < 2 * min_half:
        row.update(passes=False, verdict="too few")
        return row
    split = int(np.median(T))
    half = T >= split
    good = []
    for hf, m in (("train", ~half), ("fwd", half)):
        row[f"n {hf}"] = int(m.sum())
        row[f"R {hf}"] = round(float(R[m].mean()), 3)
        g = m.sum() >= min_half and R[m].mean() > 0
        if placebo is not None:
            pT = np.asarray(placebo_T, np.int64)
            pm = (pT >= split) if hf == "fwd" else (pT < split)
            pv = placebo[pm & np.isfinite(placebo)]
            row[f"placebo {hf}"] = round(float(pv.mean()), 3) if len(pv) else np.nan
            g = g and len(pv) > 0 and R[m].mean() > pv.mean()
        good.append(g)
    row[f"fwd without best {TRIM}"] = round(_trim(R[half]), 3)
    bs = cluster_boot(R, T)
    row["p"] = round(float(np.mean(bs <= 0)), 4)
    tm = row[f"fwd without best {TRIM}"]
    row["positive both"] = bool(row["R train"] > 0 and row["R fwd"] > 0)
    row["passes"] = bool(all(good) and tm == tm and tm > 0)
    return row


# ═════════════════════════════════════════════════════════════════════════════════════════════
# T3: THE FIRST CANDLE'S BREAK
# ═════════════════════════════════════════════════════════════════════════════════════════════
def first_candle(m5: pd.DataFrame, T: np.ndarray, K: int, cost: np.ndarray) -> pd.DataFrame:
    """For each start T on the 5-minute grid: the K minutes' high H and low L (all K/5 candles
    present), then an OCO buy stop at H / sell stop at L, stop at the other level, target 1R
    beyond the level filled, out at the close T + K + 60 min. R after `cost` (price)."""
    o, h, l, c = _arr(m5)
    cl = closes_ns(m5, 5)
    T = np.asarray(T, np.int64)
    n = len(T)
    k_first = at_close(cl, T + 5 * MIN_NS)                 # the candle opening at T
    ok = (k_first >= 0) & (T % (5 * MIN_NS) == 0)
    m = K // 5
    k_last = np.where(ok, k_first + m - 1, -1)
    kk = np.clip(k_last, 0, len(cl) - 1)
    ok &= (k_last < len(cl)) & (cl[kk] == T + K * MIN_NS)  # every candle of the K minutes there
    H = np.full(n, np.nan)
    L = np.full(n, np.nan)
    for i in np.flatnonzero(ok):
        H[i] = h[k_first[i]:k_last[i] + 1].max()
        L[i] = l[k_first[i]:k_last[i] + 1].min()
    R0 = H - L
    ok &= R0 > 0
    k0 = np.where(ok, k_last + 1, -1)
    k_end = at_close(cl, T + (K + T3_HOLD) * MIN_NS)
    ok &= k_end >= k0
    k0 = np.where(ok, k0, -1)
    nan = np.full(n, np.nan)
    r = _walk_many(o, h, l, c, k0, np.where(ok, k_end + 1, -1), np.zeros(n, np.int64), nan,
                   H, L, H + R0, L, H, L - R0)
    side = r[0]
    R = np.where(ok & (side != 0), (side * (r[2] - r[1]) - cost) / R0, np.nan)
    return pd.DataFrame({"T": T, "ok": ok, "filled": ok & (side != 0), "side": side, "R": R,
                         "how": r[5]})


def quiet_later_starts(T: np.ndarray, med: np.ndarray, have, seed: int = 0
                       ) -> Tuple[np.ndarray, np.ndarray]:
    """The same New York clock time on DRAWS random days 1-30 days after each T that are QUIET
    there and where `have(times)` (a candle) holds. -> (start times, the index of their T)."""
    rng = np.random.default_rng(seed)
    days = np.arange(DAY_RANGE[0], DAY_RANGE[1] + 1)
    cand = same_clock_later(np.asarray(T, np.int64), days)
    flat = cand.ravel()
    q0 = np.searchsorted(med, flat - QUIET_PAD * MIN_NS, "left")
    q1 = np.searchsorted(med, flat + QUIET_PAD * MIN_NS, "right")
    good = ((q1 == q0) & (flat >= 0) & np.asarray(have(flat), bool)).reshape(cand.shape)
    starts, src = [], []
    for i in range(len(T)):
        ok = np.flatnonzero(good[i])
        if len(ok):
            pick = rng.choice(ok, size=min(DRAWS, len(ok)), replace=False)
            starts += list(cand[i, pick])
            src += [i] * len(pick)
    return np.array(starts, np.int64), np.array(src, np.int64)


def first_candle_placebo(m5: pd.DataFrame, T: np.ndarray, K: int, cost: np.ndarray,
                         med: np.ndarray, seed: int = 0) -> pd.DataFrame:
    """The same rule at the same New York clock time on DRAWS random QUIET days 1-30 days later."""
    cl = closes_ns(m5, 5)
    starts, src = quiet_later_starts(T, med, lambda x: at_close(cl, x + 5 * MIN_NS) >= 0, seed)
    if not len(starts):
        return pd.DataFrame(columns=["T", "src", "T_src", "R", "filled"])
    res = first_candle(m5, starts, K, np.asarray(cost, float)[src])
    return res.assign(src=src, T_src=np.asarray(T, np.int64)[src])


# ═════════════════════════════════════════════════════════════════════════════════════════════
# RUNNING IT
# ═════════════════════════════════════════════════════════════════════════════════════════════
def run_t1_market(name: str, verbose: bool = True) -> None:
    from experiments import news_effects as NE
    OUT.mkdir(parents=True, exist_ok=True)
    market_signals(name, NE.calendar(), verbose=verbose).to_parquet(
        OUT / f"signals_{name}.parquet", index=False)


def run_t1_shuffled(seed: int, verbose: bool = True) -> None:
    from experiments import news_effects as NE
    OUT.mkdir(parents=True, exist_ok=True)
    market_signals("Gold", NE.calendar(), bases=shuffled_bases(seed), seed=seed,
                   verbose=verbose).to_parquet(OUT / f"signals_Gold_shuffled{seed}.parquet",
                                               index=False)


def run_t1(markets: Sequence[str] = MARKETS, shuffle_seeds: Sequence[int] = (0, 1),
           verbose: bool = True) -> None:
    for name in markets:
        run_t1_market(name, verbose)
    for s in shuffle_seeds:
        run_t1_shuffled(s, verbose)


def run_t2(verbose: bool = True) -> None:
    from experiments import news_effects as NE
    from experiments.round_numbers_ticks import hour_path
    OUT.mkdir(parents=True, exist_ok=True)
    cal = NE.calendar()
    rows_c, rows_m = [], []
    for name in MARKETS:
        m1 = load_base(name, "1m", STRADDLE_SPAN[0] if name == "Gold" else ONE_M_FROM[name],
                       STRADDLE_SPAN[1])
        hi, med = news_moments(cal, name)
        lo, hi_t = (pd.Timestamp(x, tz="UTC").value for x in STRADDLE_SPAN)
        rel = hi[(hi["T"] >= lo) & (hi["T"] < hi_t)].reset_index(drop=True)
        # only releases this market has 1m candles for (BTC from 2022, USDJPY from 2024-07)
        have = straddle_levels(m1, rel["T"].to_numpy(np.int64))["k_pre"].to_numpy() >= 0
        rel = rel[have].reset_index(drop=True)
        if name == "Gold":
            rel = rel[rel["cur"] == "USD"].reset_index(drop=True)
            hours = sorted(set((rel["T"] // H_NS).astype(np.int64).tolist()))
            whole = whole_hours(hours, m1)

            def ticks_of(hh, _w=whole):
                return pd.read_parquet(hour_path(hh)) if _w.get(hh) else None
            st = straddle_ticks(m1, rel, ticks_of)
            st.to_parquet(OUT / "straddle_ticks.parquet", index=False)
            if verbose:
                print(f"  gold ticks: {sum(whole.values())} whole hours of {len(hours)}; "
                      f"{int(st['filled'].sum()) if len(st) else 0} fills", flush=True)
        p = m1["close"].to_numpy(float)
        k = at_close(m1["open_time"].astype("int64").to_numpy() + MIN_NS,
                     rel["T"].to_numpy(np.int64) - MIN_NS)
        cost = S_BOUND_COST_X * NE.cost_of(name, np.where(k >= 0, p[np.clip(k, 0, None)], np.nan))
        sc = straddle_candles(m1, rel["T"].to_numpy(np.int64), cost)
        rows_c.append(sc.merge(rel[["T", "rank"]], on="T").assign(market=name))
        # the metronome: the same straddle at the same New York time on quiet days, usual costs
        cl1 = m1["open_time"].astype("int64").to_numpy() + MIN_NS
        starts, src = quiet_later_starts(rel["T"].to_numpy(np.int64), med,
                                         lambda x: at_close(cl1, x) >= 0)
        if len(starts):
            km = at_close(cl1, starts - MIN_NS)
            cm = NE.cost_of(name, np.where(km >= 0, p[np.clip(km, 0, None)], np.nan))
            sm = straddle_candles(m1, starts, cm)
            sm["rank"] = np.tile(rel["rank"].to_numpy()[src], len(sm) // len(starts))
            rows_m.append(sm.assign(market=name))
    pd.concat(rows_c, ignore_index=True).to_parquet(OUT / "straddle_candles.parquet", index=False)
    pd.concat(rows_m, ignore_index=True).to_parquet(OUT / "straddle_metronome.parquet", index=False)


def run_t3(verbose: bool = True) -> None:
    from experiments import news_effects as NE
    OUT.mkdir(parents=True, exist_ok=True)
    cal = NE.calendar()
    rows = []
    for name in MARKETS:
        m5 = load_base(name, "5m", MAIN[0], LATER[1])
        hi, med = news_moments(cal, name)
        lo = pd.Timestamp(MAIN[0], tz="UTC").value
        rel = hi[hi["T"] >= lo].reset_index(drop=True)
        T = rel["T"].to_numpy(np.int64)
        p = m5["close"].to_numpy(float)
        k = at_close(closes_ns(m5, 5), T)
        usual = NE.cost_of(name, np.where(k >= 0, p[np.clip(k, 0, None)], np.nan))
        for K in T3_KS:
            r = first_candle(m5, T, K, T3_COST_X * usual)
            rows.append(r.assign(market=name, K=K, rank=rel["rank"].to_numpy(), arm="news"))
            pl = first_candle_placebo(m5, T, K, usual, med)
            if len(pl):
                rows.append(pl.assign(market=name, K=K,
                                      rank=rel["rank"].to_numpy()[pl["src"].to_numpy(np.int64)],
                                      arm="placebo"))
        if verbose:
            print(f"  {name}: {len(T)} releases", flush=True)
    pd.concat(rows, ignore_index=True).to_parquet(OUT / "first_candle.parquet", index=False)


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE TABLES
# ═════════════════════════════════════════════════════════════════════════════════════════════
def load_signals(shuffled: Optional[int] = None) -> pd.DataFrame:
    if shuffled is not None:
        return pd.read_parquet(OUT / f"signals_Gold_shuffled{shuffled}.parquet")
    return pd.concat([pd.read_parquet(OUT / f"signals_{m}.parquet") for m in MARKETS],
                     ignore_index=True)


def t1_tables(sig: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    main = sig[sig["window"] == "MAIN"]
    out = {"q1": q1_table(main), "q2": q2_table(main), "tandem": tandem_table(main),
           "metronome": metronome_table(main), "q1_later": q1_table_later(sig)}
    return out


def q1_table_later(sig: pd.DataFrame) -> pd.DataFrame:
    """LATER: Delta per family and tag in one piece (no halves), as a replication."""
    x = sig[sig["window"] == "LATER"]
    rows = []
    for fam in FAMILIES:
        for tg in ("after", "before"):
            y = x[x["family"] == fam]
            news, quiet = y[y[tg] & np.isfinite(y["win"])], y[y["quiet"]]
            E, _ = expectation(news, quiet, "win", np.iinfo(np.int64).max)
            ok = np.isfinite(E)
            rows.append({"family": fam, "tag": tg, "n": int(ok.sum()),
                         "delta": round(float((news["win"].to_numpy()[ok] - E[ok]).mean()), 3)
                         if ok.any() else np.nan})
    return pd.DataFrame(rows)


def t2_tables() -> Dict[str, pd.DataFrame]:
    st = pd.read_parquet(OUT / "straddle_ticks.parquet")
    rows = []
    for (dist, X), x in st.groupby(["dist", "exit"]):
        for lev, lo in (("critical", 4), ("high+", 3)):
            y = x[x["rank"] >= lo]
            f = y[y["filled"]]
            row = {"dist": dist, "exit": f"T+{X}", "levels": lev, "releases": len(y),
                   "fill rate": round(float(y["filled"].mean()), 3) if len(y) else np.nan}
            j = judge_returns(f["R"].to_numpy(float), f["T"].to_numpy(np.int64), MIN_HALF["T2"])
            row.update(j)
            row["passes"] = bool(j.get("passes") and j.get("p", 1) < P_MAX)
            rows.append(row)
    def by_level(df: pd.DataFrame, what: str) -> pd.DataFrame:
        out = []
        for (m, dist, X), x in df.groupby(["market", "dist", "exit"]):
            for lev, lo in (("critical", 4), ("high+", 3)):
                y = x[x["rank"] >= lo]
                f = y.loc[y["filled"].astype(bool), "R"]
                out.append({"market": m, "dist": dist, "exit": f"T+{X}", "levels": lev,
                            what: len(y),
                            "fill rate": round(float(y["filled"].mean()), 3) if len(y) else np.nan,
                            "R a fill": round(float(f.mean()), 3) if len(f) else np.nan})
        return pd.DataFrame(out)
    return {"ticks": pd.DataFrame(rows),
            "candles": by_level(pd.read_parquet(OUT / "straddle_candles.parquet"), "releases"),
            "metronome": by_level(pd.read_parquet(OUT / "straddle_metronome.parquet"), "starts")}


def t3_tables() -> Dict[str, pd.DataFrame]:
    fc = pd.read_parquet(OUT / "first_candle.parquet")
    split_later = pd.Timestamp(LATER[0], tz="UTC").value
    rows = []
    for (m, K), x in fc.groupby(["market", "K"]):
        for lev, lo in (("critical", 4), ("high+", 3)):
            for win, w in (("MAIN", x["T"] < split_later), ("LATER", x["T"] >= split_later)):
                y = x[w & (x["rank"] >= lo)]
                news = y[(y["arm"] == "news") & y["filled"]]
                pl = x[(x["arm"] == "placebo") & (x["rank"] >= lo) & x["filled"]]
                pl = pl[(pl["T_src"] < split_later) == (win == "MAIN")]
                row = {"market": m, "K": K, "levels": lev, "window": win}
                if win == "MAIN":
                    row.update(judge_returns(news["R"].to_numpy(float),
                                             news["T"].to_numpy(np.int64), MIN_HALF["T3"],
                                             pl["R"].to_numpy(float),
                                             pl["T_src"].to_numpy(np.int64)))
                else:
                    row.update(trades=len(news), R=round(float(news["R"].mean()), 3)
                               if len(news) else np.nan,
                               placebo=round(float(pl["R"].mean()), 3) if len(pl) else np.nan)
                rows.append(row)
    return {"first_candle": pd.DataFrame(rows)}


def screen_check() -> pd.DataFrame:
    """Rule 1: the Q1 and Q2 cells judged on gold alone, real against the shuffled series."""
    rows = []
    real = load_signals()
    sets = {"real": real[real["market"] == "Gold"]}
    for s in (0, 1):
        p = OUT / f"signals_Gold_shuffled{s}.parquet"
        if p.exists():
            sets[f"shuffled {s}"] = pd.read_parquet(p)
    for lab, x in sets.items():
        x = x[x["window"] == "MAIN"]
        q1 = q1_table(x)
        q2 = q2_table(x)
        rows.append({"series": lab, "Q1 BETTER": int(q1["passes_better"].sum()),
                     "Q1 WORSE": int(q1["passes_worse"].sum()),
                     "Q2 HELPS": int(q2.get("helps", pd.Series(dtype=bool)).sum()),
                     "max |delta|": round(float(q1["delta"].abs().max()), 3)
                     if "delta" in q1 else np.nan})
    return pd.DataFrame(rows)


def report() -> None:
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 40)
    sig = load_signals()
    t = t1_tables(sig)
    for k, v in t.items():
        print(f"\n== T1 {k} ==")
        print(v.to_string(index=False))
        v.to_csv(OUT / f"t1_{k}.csv", index=False)
    sc = screen_check()
    print("\n== T1 rule 1: shuffled gold ==")
    print(sc.to_string(index=False))
    sc.to_csv(OUT / "t1_screen_check.csv", index=False)
    for k, v in t2_tables().items():
        print(f"\n== T2 {k} ==")
        print(v.to_string(index=False))
        v.to_csv(OUT / f"t2_{k}.csv", index=False)
    for k, v in t3_tables().items():
        print(f"\n== T3 {k} ==")
        print(v.to_string(index=False))
        v.to_csv(OUT / f"t3_{k}.csv", index=False)


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    if what == "t1-market":                  # one market, so the three can run side by side
        run_t1_market(sys.argv[2])
    elif what == "t1-shuffled":              # rule 1's shuffled gold, one seed
        run_t1_shuffled(int(sys.argv[2]))
    else:
        if what in ("t1", "all"):
            run_t1()
        if what in ("t2", "all"):
            run_t2()
        if what in ("t3", "all"):
            run_t3()
        if what in ("report", "all"):
            report()
