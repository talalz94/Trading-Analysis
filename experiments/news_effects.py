"""
NEWS AND THE MARKETS, NEWS AND OUR STRATEGIES (2026-11-29)

The user: "how well the correlation of news has been on different strategies and commodities and
news severity and whats our best dynamic strategy is so far, be through please".

EVERYTHING BELOW WAS FIXED BEFORE ANY OF IT WAS MEASURED: the commit that adds this file runs
nothing on real prices (its tests use hand-built candles). The results come in a later commit,
and any change to these rules is named there.

THE CALENDAR (quant.news.load_events), releases with a known time, levels low and up:
  complete   every currency, every level, 2019-01 .. 2025-04 (Forex Factory's archive ends in
             April 2025). The main scope: train 2019-01 .. 2022-02, forward 2022-03 .. 2025-04.
  official   US only, the titles the official sources carry through the whole span (FRED's CPI,
             PPI, payrolls, retail sales, PCE and GDP days + the Fed's decisions), 2022-01 ..
             2026-10: a look past the archive. It has no forecasts, so no surprises (B, and C's
             surprise rule). Train before 2024-06, forward from it.
  gold, the long run   gold alone, complete scope, 2007-01 .. 2018-12: years the main tables never
             see. Train before 2013, forward from it.
  The LEVEL of a moment is the highest level among the releases for the market's currencies at
  that minute (low < medium < high < critical; critical = Forex Factory's high for the handful
  that move every market: CPI, payrolls, the central bank's decision ...).
  A market's CURRENCIES: USD for every commodity, BTC and the Nasdaq 100; both legs for a pair.
  A day is QUIET for a market at a time when no release of MEDIUM or higher for its currencies
  falls within 2 hours either side of the window measured, judged on the whole calendar (every
  source). CHANGED AFTER THE FIRST RUN (29 Nov 2026), on coverage alone: the rule as first
  committed counted LOW releases too, and at 8:30 New York -- CPI, payrolls, retail sales, PPI --
  no day was quiet: gold kept 0% of its critical 8:30 releases (23% of all critical, mostly the
  Fed's afternoon). Medium is the floor the project already uses for news (catalog.
  DEFAULT_COVERAGE's USD level); with it gold keeps 87% of its critical 8:30 releases at 15
  minutes and 59% at 4 hours. The first run's tables are kept in results/news_effects/first_run.

THE MARKETS: 5m candles 2019-01 .. 2026-11 (Dukascopy's bid; BTC Binance's): gold (its 1m
  candles added up), 14 commodities (silver, platinum, palladium, copper, WTI, Brent, natural gas,
  gasoil, cocoa, coffee, sugar, cotton, soybeans, orange juice), 10 currency pairs, BTC and the
  Nasdaq 100 (from 2021-12). Fetched 29 Nov 2026 into the research cache with get_ohlcv(code,
  "5m", source="dukascopy" | "binance"); platinum starts 2021-11 and palladium 2021-07, where
  Dukascopy's 5m history for them begins.

A. SIZE: how far does each market move after a release?
  For a release at T: the BASE price is the close of the 5m candle ENDING at T (rounded down to
  the 5-minute grid): the last price before it. The MOVE over h = 5, 15, 60, 240 minutes is the
  close of the candle ending at T+h minus the base, in the market's daily range (DATR = ATR(14)
  of completed days, at the base candle). Its NORMAL is the median |move| at the same LOCAL clock
  time in the release's home zone (8:30 New York is 12:30 UTC in summer and 13:30 in winter) on
  the QUIET days among the 90 before T; at least 15 of them, or the release is left out. Per
  market x level x h: the median |move| / normal (1.0 = no effect), the share of releases moving
  more than twice normal, and the same share for a PLACEBO -- one quiet day drawn at random,
  against the median of the others.
  Also: oil and gas around their own weekly reports (Crude Oil Inventories, Natural Gas Storage),
  and which currencies' high and critical news moves gold, silver, copper, oil, BTC, the Nasdaq.

B. SIGN: does the surprise say which way?
  A moment's surprise is its LEAD release's (highest level, then catalog.lead_rank: payrolls
  before the jobless rate): z = surprise_z (actual - forecast over the RMS of that release's
  EARLIER surprises: causal) x direction (+1 when a higher number is good for the currency; a
  release with no direction has no z). For the market: +z when the currency is its base (EUR in
  EURUSD, USD in USDJPY), -z when it is the quote (USD in EURUSD and in every dollar-priced
  commodity, BTC and the Nasdaq). Per market x level x h: the rank correlation of z with the
  signed move (positive = the market moved as the surprise says for the currency), a permutation
  p (2,000 shuffles), each half, and the share of |z| >= 1 releases that moved the way z says.

C. TRADE: can the reaction be traded? Two rules, every market, releases of medium and up:
  FOLLOW THE SURPRISE  |z| >= 1: in at the close of the candle ending T+5 -- five minutes after
                       the release -- the way z says.
  FOLLOW THE MOVE      the first five minutes moved at least 0.05 DATR: in at the same close, the
                       way they moved (needs no forecast).
  Two exits: HOLD 60 minutes (out at the close of the candle ending 60 minutes after entry, the
  result in DATR), or a BRACKET -- stop 0.15 DATR, target 0.30 (2R), out at the close 4 hours
  after entry; a candle reaching both is the stop (the result in R).
  Costs: TWICE each market's usual round trip (spreads widen around a release).
  PLACEBO: the same rule at the same local clock time on one of the release's quiet days (quiet
  through the whole 4 hours), drawn at random; the surprise rule takes the release's own side.
  A cell (market x rule x levels {medium+, high+, critical} x exit) PASSES when: at least 30
  trades in each half; after costs > 0 in train AND forward; above its placebo in both halves;
  and > 0 in forward with its best 5 trades removed. Its side is chosen on TRAIN: a cell whose
  train mean before costs is negative is judged as the FADE (the opposite trade) in both halves.
  Survivors are counted against chance, cells x 0.5^2.

D. STRATEGIES: do our strategies do better or worse near news? The saved trades of earlier
  studies (nothing re-run), entered 2007-01 .. 2025-04 (the complete calendar):
    round numbers, the run past: gold 1m 2007-2025 (the made-up levels' trades = its placebo);
      BTC, the Nasdaq, EURUSD and USDJPY 1m 2024-25; 14 commodities and gold, 1h, 2010-25
    trendline breaks, early and late: 4h, daily and weekly lines, gold + 11 pairs 2007-25 and
      BTC 2017-25 (the placebo: the same trade 1-30 line candles after the break); 1h and 4h
      lines on 5m closes, 9 markets 2021-25 (no placebo saved: judged without one)
    the round-number bounce, 5m, 7 markets 2021-25 (a strategy that does not work)
  Each trade is tagged with the highest level released for its market's currencies in the hour
  BEFORE its entry (from the hour before the entry candle closed to its close) and DURING the
  trade (to its exit; where the exit is not saved, the 4 hours after entry). Three filters,
  judged by R a trade after costs of the trades KEPT against all, each half = before / after the
  set's median entry time:
    F1 skip news     drop a trade with a high or critical release in the 30 minutes before its
                     entry or during it
    F2 quiet only    keep only trades with no medium-or-higher release in the hour before or
                     during
    F3 news only     keep only trades with a high or critical release in the hour before entry
  A filter HELPS a strategy when kept - all > 0 in train AND forward, by more than the same
  filter does to the placebo's trades in both halves, with at least 30 kept trades in each half.

E. THE BEST DYNAMIC STRATEGY: a rule that passes C, or a strategy improved by a filter that
  passes D. If nothing passes, the best stays the best static one (docs/WHAT_WORKS.md).

Run:  python -m experiments.news_effects           (5m candles in the data cache: see MARKETS)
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
OUT = ROOT / "experiments" / "results" / "news_effects"

START, END = "2019-01-01", "2026-11-28"
COMPLETE = ("2019-01-01", "2025-05-01", "2022-03-01")        # start, end, split
OFFICIAL = ("2022-01-01", "2026-11-01", "2024-06-01")
GOLD_LONG = ("2007-01-01", "2019-01-01", "2013-01-01")
STRATEGY_WINDOW = ("2007-01-01", "2025-05-01")
H = (5, 15, 60, 240)                 # minutes after the release
QUIET_PAD = 120                      # minutes either side of a window with no release
QUIET_FROM = 2                       # ... of medium (rank 2) or higher
LOOKBACK_D = 90                      # days a release's normal is drawn from
MIN_CONTROLS = 15
MOVE_MIN = 0.05                      # DATR: the first five minutes' move that "follow the move" needs
Z_MIN = 1.0
STOP, TARGET, MAX_HOLD, HOLD = 0.15, 0.30, 240, 60   # DATR, DATR, minutes, minutes
NEWS_COST = 2.0                      # x a market's usual round trip, around a release
TRIM, MIN_HALF, PERMS = 5, 30, 2000
LEVEL_GROUPS = {"medium+": 2, "high+": 3, "critical": 4}
MIN_NS, BAR_NS = 60 * 10**9, 5 * 60 * 10**9
DAY_NS = 86400 * 10**9

# cost = one usual round trip in price units, or cost_bps of the price (the earlier studies' own,
# Exness-like where Exness has the market); cur = the currencies whose news is the market's news
MARKETS = {
    "Gold":      dict(src="gold", cost=0.20, group="metals"),
    "Silver":    dict(src="dukascopy", symbol="XAGUSD", cost_bps=8, group="metals"),
    "Platinum":  dict(src="dukascopy", symbol="XPT.CMD/USD", cost_bps=20, group="metals"),
    "Palladium": dict(src="dukascopy", symbol="XPD.CMD/USD", cost_bps=30, group="metals"),
    "Copper":    dict(src="dukascopy", symbol="COPPER.CMD/USD", cost_bps=10, group="metals"),
    "WTI":       dict(src="dukascopy", symbol="WTI", cost_bps=6, group="energy"),
    "Brent":     dict(src="dukascopy", symbol="BRENT", cost_bps=6, group="energy"),
    "NatGas":    dict(src="dukascopy", symbol="GAS.CMD/USD", cost_bps=20, group="energy"),
    "Gasoil":    dict(src="dukascopy", symbol="DIESEL.CMD/USD", cost_bps=25, group="energy"),
    "Cocoa":     dict(src="dukascopy", symbol="COCOA.CMD/USD", cost_bps=20, group="softs"),
    "Coffee":    dict(src="dukascopy", symbol="COFFEE.CMD/USX", cost_bps=20, group="softs"),
    "Sugar":     dict(src="dukascopy", symbol="SUGAR.CMD/USD", cost_bps=25, group="softs"),
    "Cotton":    dict(src="dukascopy", symbol="COTTON.CMD/USX", cost_bps=25, group="softs"),
    "Soybeans":  dict(src="dukascopy", symbol="SOYBEAN.CMD/USX", cost_bps=15, group="softs"),
    "OJ":        dict(src="dukascopy", symbol="OJUICE.CMD/USX", cost_bps=35, group="softs"),
    "EURUSD":    dict(src="dukascopy", symbol="EURUSD", cost=0.00008, group="fx"),
    "GBPUSD":    dict(src="dukascopy", symbol="GBPUSD", cost=0.00012, group="fx"),
    "USDJPY":    dict(src="dukascopy", symbol="USDJPY", cost=0.010, group="fx"),
    "EURJPY":    dict(src="dukascopy", symbol="EURJPY", cost=0.015, group="fx"),
    "GBPJPY":    dict(src="dukascopy", symbol="GBPJPY", cost=0.025, group="fx"),
    "AUDUSD":    dict(src="dukascopy", symbol="AUDUSD", cost=0.00010, group="fx"),
    "NZDUSD":    dict(src="dukascopy", symbol="NZDUSD", cost=0.00016, group="fx"),
    "USDCAD":    dict(src="dukascopy", symbol="USDCAD", cost=0.00014, group="fx"),
    "USDCHF":    dict(src="dukascopy", symbol="USDCHF", cost=0.00014, group="fx"),
    "EURGBP":    dict(src="dukascopy", symbol="EURGBP", cost=0.00012, group="fx"),
    "BTC":       dict(src="binance", symbol="BTCUSDT", cost_bps=3, group="crypto"),
    "NAS100":    dict(src="folder", folder="data/nas100_1m", cost=1.5, group="index"),
}
# the markets whose movers are listed by currency (A), and the currencies listed
MOVERS = ("Gold", "Silver", "Copper", "WTI", "Brent", "BTC", "NAS100")
MOVER_CURRENCIES = ("USD", "EUR", "GBP", "JPY", "CNY", "AUD", "CAD", "CHF", "NZD")
OWN_REPORTS = {"WTI": "Crude Oil Inventories", "Brent": "Crude Oil Inventories",
               "Gasoil": "Crude Oil Inventories", "NatGas": "Natural Gas Storage"}


def legs(name: str) -> Tuple[str, str]:
    """(base, quote): a pair's two currencies; a commodity, BTC or the Nasdaq is priced in USD."""
    if MARKETS.get(name, {}).get("group") == "fx":
        return name[:3], name[3:]
    return name, "USD"


def currencies(name: str) -> Tuple[str, ...]:
    b, q = legs(name)
    return (b, q) if MARKETS.get(name, {}).get("group") == "fx" else (q,)


def cost_of(name: str, price) -> np.ndarray:
    m = MARKETS[name]
    p = np.asarray(price, float)
    return p * m["cost_bps"] * 1e-4 if "cost_bps" in m else np.full(p.shape, float(m["cost"]))


# ═════════════════════════════════════════════════════════════════════════════════════════════
# CANDLES
# ═════════════════════════════════════════════════════════════════════════════════════════════
def _cache_file(symbol: str, source: str) -> Path:
    from quant.data.store import cache_path
    p = cache_path(symbol, "5m", source=source, market="spot")
    if p.exists():
        return p
    hits = sorted((ROOT / "data").glob(f"{source}_spot_{symbol.upper().split('/')[0]}*_5m.parquet"))
    if not hits:
        raise FileNotFoundError(f"no 5m candles for {symbol} ({source}) in data/")
    return hits[0]


def load_5m(name: str, start: str = START, end: str = END) -> pd.DataFrame:
    """5m candles [start - 40 days, end) -- the 40 days warm up the daily range -- with the
    daily range (A) on every candle. Read from disk only: nothing is fetched."""
    from experiments.dukascopy_1m import load
    from experiments.fvg_magnet import daily_atr_on
    from quant.data import resample_ohlcv
    m = MARKETS[name]
    a = pd.Timestamp(start, tz="UTC") - pd.Timedelta(days=40)
    b = pd.Timestamp(end, tz="UTC")
    cols = ["open_time", "open", "high", "low", "close"]
    if m["src"] == "gold":
        parts = []
        for folder, lo, hi in (("data/xauusd_1m_old", None, "2024-07-01"),
                               ("data/xauusd_1m", "2024-07-01", None)):
            if hi is not None and pd.Timestamp(hi, tz="UTC") <= a:
                continue
            d = load(ROOT / folder)[cols]
            d["open_time"] = pd.to_datetime(d["open_time"], utc=True)
            if lo is not None:
                d = d[d["open_time"] >= pd.Timestamp(lo, tz="UTC")]
            if hi is not None:
                d = d[d["open_time"] < pd.Timestamp(hi, tz="UTC")]
            parts.append(d[(d["open_time"] >= a) & (d["open_time"] < b)])
        df = pd.concat(parts, ignore_index=True)
        df = resample_ohlcv(df, "5min", time_col="open_time")
    elif m["src"] == "folder":
        d = load(ROOT / m["folder"])[cols]
        d["open_time"] = pd.to_datetime(d["open_time"], utc=True)
        df = resample_ohlcv(d[(d["open_time"] >= a) & (d["open_time"] < b)], "5min",
                            time_col="open_time")
    else:
        df = pd.read_parquet(_cache_file(m["symbol"], m["src"]), columns=cols)
        df["open_time"] = pd.to_datetime(df["open_time"], utc=True)
        df = df[(df["open_time"] >= a) & (df["open_time"] < b)]
    df = df[cols].dropna().drop_duplicates("open_time").sort_values("open_time")
    df = df.reset_index(drop=True)
    df["A"] = daily_atr_on(df, "BTC" if name == "BTC" else name)
    return df


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE CALENDAR
# ═════════════════════════════════════════════════════════════════════════════════════════════
def official_titles() -> set:
    from experiments.nq_news_reversion import _official_titles
    return _official_titles()


def calendar(events: Optional[pd.DataFrame] = None) -> pd.DataFrame:
    """Every timed release of level low and up, with its rank, lead rank and z for the currency
    (surprise_z x direction; NaN without a direction)."""
    from quant.news.catalog import RANK, lead_rank
    if events is None:
        from quant.news.calendar import load_events
        events = load_events(timed_only=True)
    ev = events[events["level"].isin(["low", "medium", "high", "critical"])
                & events["time_q"].isin(["exact", "official", "typical"])].copy()
    ev["T"] = pd.to_datetime(ev["t"], utc=True).astype("int64") // MIN_NS * MIN_NS
    ev["rank"] = ev["level"].map(RANK).astype(int)
    ev["lead"] = [lead_rank(c, t) for c, t in zip(ev["currency"], ev["title"])]
    d = ev["direction"].astype(float)
    ev["zc"] = np.where(d != 0, ev["surprise_z"].astype(float) * d, np.nan)
    return ev.reset_index(drop=True)


def in_scope(ev: pd.DataFrame, scope: str) -> pd.DataFrame:
    t = pd.to_datetime(ev["t"], utc=True)
    lo, hi, _ = {"complete": COMPLETE, "official": OFFICIAL, "gold_long": GOLD_LONG}[scope]
    keep = (t >= pd.Timestamp(lo, tz="UTC")) & (t < pd.Timestamp(hi, tz="UTC"))
    if scope == "official":
        keep &= (ev["currency"] == "USD") & ev["title"].isin(official_titles())
    return ev[keep].reset_index(drop=True)


def moments(ev: pd.DataFrame, name: str, currencies_: Optional[Sequence[str]] = None,
            title: Optional[str] = None) -> pd.DataFrame:
    """One row per release minute for the market: T (ns), its level (highest rank there), the lead
    release's currency, title and zone, z FOR THE MARKET (+z for its base currency, -z for its
    quote) and how many releases share the minute. `title` keeps that release only."""
    from quant.news.catalog import HOME_TZ
    cur = tuple(currencies_) if currencies_ is not None else currencies(name)
    x = ev[ev["currency"].isin(cur)]
    if title is not None:
        x = x[x["title"] == title]
    if x.empty:
        return pd.DataFrame(columns=["T", "rank", "cur", "title", "zone", "z", "n"])
    x = x.sort_values(["T", "rank", "lead"], ascending=[True, False, True], kind="stable")
    g = x.groupby("T", sort=True)
    lead = g.head(1).set_index("T")
    base, quote = legs(name)
    sign = np.where(lead["currency"].to_numpy() == base, 1.0,
                    np.where(lead["currency"].to_numpy() == quote, -1.0, np.nan))
    out = pd.DataFrame({"T": lead.index.to_numpy(np.int64), "rank": lead["rank"].to_numpy(),
                        "cur": lead["currency"].to_numpy(), "title": lead["title"].to_numpy(),
                        "zone": [HOME_TZ.get(c, "UTC") for c in lead["currency"]],
                        "z": lead["zc"].to_numpy(float) * sign,
                        "n": g.size().to_numpy()})
    return out.reset_index(drop=True)


def release_times(ev: pd.DataFrame, cur: Sequence[str], min_rank: int = 1
                  ) -> Tuple[np.ndarray, np.ndarray]:
    """(sorted release minutes, the highest rank at each) for these currencies, levels from
    `min_rank` up."""
    x = ev[ev["currency"].isin(tuple(cur)) & (ev["rank"] >= min_rank)]
    if x.empty:
        return np.zeros(0, np.int64), np.zeros(0, np.int64)
    g = x.groupby("T")["rank"].max().sort_index()
    return g.index.to_numpy(np.int64), g.to_numpy(np.int64)


def quiet(t0: np.ndarray, t1: np.ndarray, rel: np.ndarray, pad_min: int = QUIET_PAD) -> np.ndarray:
    """True where no release lies in [t0 - pad, t1 + pad]."""
    lo = np.searchsorted(rel, np.asarray(t0, np.int64) - pad_min * MIN_NS, "left")
    hi = np.searchsorted(rel, np.asarray(t1, np.int64) + pad_min * MIN_NS, "right")
    return hi == lo


def max_rank_in(t0: np.ndarray, t1: np.ndarray, rel: np.ndarray, rk: np.ndarray,
                left_open: bool = True) -> np.ndarray:
    """The highest rank released in (t0, t1] (left_open) or [t0, t1]; 0 when none."""
    side = "right" if left_open else "left"
    lo = np.searchsorted(rel, np.asarray(t0, np.int64), side)
    hi = np.searchsorted(rel, np.asarray(t1, np.int64), "right")
    out = np.zeros(len(lo), np.int64)
    for i in np.flatnonzero(hi > lo):
        out[i] = rk[lo[i]:hi[i]].max()
    return out


# ═════════════════════════════════════════════════════════════════════════════════════════════
# A + B: THE MOVE AFTER A RELEASE AND ITS NORMAL
# ═════════════════════════════════════════════════════════════════════════════════════════════
def candle_ends(df: pd.DataFrame) -> np.ndarray:
    return df["open_time"].astype("int64").to_numpy() + BAR_NS


def at_end(end: np.ndarray, t: np.ndarray) -> np.ndarray:
    """Index of the candle ending exactly at t (t on the 5-minute grid), else -1."""
    t = np.asarray(t, np.int64)
    j = np.searchsorted(end, t, "left")
    ok = (j < len(end)) & (end[np.clip(j, 0, len(end) - 1)] == t)
    return np.where(ok, j, -1)


def moves_from(df: pd.DataFrame, base_idx: np.ndarray, h: int) -> np.ndarray:
    """(close of the candle ending h minutes after the base candle's end - base close) / DATR at
    the base, NaN when either candle is missing."""
    end = candle_ends(df)
    c, A = df["close"].to_numpy(float), df["A"].to_numpy(float)
    i = np.asarray(base_idx, np.int64)
    ok = i >= 0
    j = np.full(len(i), -1, np.int64)
    j[ok] = at_end(end, end[i[ok]] + h * MIN_NS)
    ok &= j >= 0
    out = np.full(len(i), np.nan)
    out[ok] = (c[j[ok]] - c[i[ok]]) / A[i[ok]]
    out[ok & ~(A[np.clip(i, 0, None)] > 0)] = np.nan
    return out


def floor5(t) -> np.ndarray:
    t = np.asarray(t, np.int64)
    return t - t % BAR_NS


def control_times(T: np.ndarray, zones: Sequence[str], days: int = LOOKBACK_D) -> np.ndarray:
    """[n, days]: the same LOCAL clock time on each of the `days` days before T (UTC ns, on the
    5-minute grid; -1 where the clock time does not exist that day)."""
    T = np.asarray(T, np.int64)
    out = np.full((len(T), days), -1, np.int64)
    zones = np.asarray(zones)
    for z in np.unique(zones):
        rows = np.flatnonzero(zones == z)
        loc = pd.DatetimeIndex(pd.to_datetime(T[rows], utc=True)).tz_convert(z).tz_localize(None)
        for d in range(1, days + 1):
            back = (loc - pd.Timedelta(days=d)).tz_localize(z, ambiguous="NaT",
                                                           nonexistent="NaT")
            v = back.tz_convert("UTC").asi8.copy()
            v[back.isna()] = -1
            out[rows, d - 1] = np.where(v >= 0, floor5(v), -1)
    return out


def reactions(df: pd.DataFrame, mo: pd.DataFrame, rel: np.ndarray, hs: Sequence[int] = H,
              seed: int = 0) -> pd.DataFrame:
    """Part A/B rows: one per release moment x h -- the move, its normal (median |move| on the
    quiet control days), the ratio, a placebo ratio (one quiet control day against the median of
    the others) and the placebo's base candle (for C)."""
    end = candle_ends(df)
    rng = np.random.default_rng(seed)
    T = mo["T"].to_numpy(np.int64)
    base = at_end(end, floor5(T))
    ctl_t = control_times(T, mo["zone"].to_numpy())
    ctl_i = at_end(end, ctl_t.ravel()).reshape(ctl_t.shape)
    ctl_i[ctl_t < 0] = -1
    parts = []
    for h in hs:
        mv = moves_from(df, base, h)
        cm = moves_from(df, ctl_i.ravel(), h).reshape(ctl_i.shape)
        q = quiet(ctl_t.ravel(), ctl_t.ravel() + h * MIN_NS, rel).reshape(ctl_t.shape)
        cm[~q] = np.nan
        a = np.abs(cm)
        n_ok = np.isfinite(a).sum(1)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)       # a row of no quiet days
            normal = np.nanmedian(np.where(np.isfinite(a), a, np.nan), axis=1)
        normal[n_ok < MIN_CONTROLS] = np.nan
        # the placebo: one valid control day at random, against the median of the others
        pl_ratio = np.full(len(T), np.nan)
        pl_base = np.full(len(T), -1, np.int64)
        for r in np.flatnonzero(n_ok >= MIN_CONTROLS + 1):
            ok = np.flatnonzero(np.isfinite(a[r]))
            pick = ok[rng.integers(len(ok))]
            rest = np.median(a[r, ok[ok != pick]])
            pl_ratio[r] = a[r, pick] / rest if rest > 0 else np.nan
            pl_base[r] = ctl_i[r, pick]
        with np.errstate(all="ignore"):
            ratio = np.abs(mv) / normal
        parts.append(pd.DataFrame({"T": T, "h": h, "rank": mo["rank"].to_numpy(),
                                   "cur": mo["cur"].to_numpy(), "title": mo["title"].to_numpy(),
                                   "z": mo["z"].to_numpy(float), "base": base, "move": mv,
                                   "normal": normal, "ratio": ratio, "placebo_ratio": pl_ratio,
                                   "placebo_base": pl_base, "n_controls": n_ok}))
    out = pd.concat(parts, ignore_index=True)
    return out[np.isfinite(out["move"]) & np.isfinite(out["normal"])].reset_index(drop=True)


def _half(T: np.ndarray, split: str) -> np.ndarray:
    return np.where(np.asarray(T, np.int64) < pd.Timestamp(split, tz="UTC").value, "train", "fwd")


def size_rows(rx: pd.DataFrame) -> dict:
    v = rx["ratio"].to_numpy(float)
    p = rx["placebo_ratio"].to_numpy(float)
    p = p[np.isfinite(p)]
    return {"releases": len(rx),
            "move DATR (median |move|)": round(float(np.median(np.abs(rx["move"]))), 4),
            "normal DATR": round(float(np.median(rx["normal"])), 4),
            "x normal (median)": round(float(np.median(v)), 2),
            "> 2x normal %": round(100 * float((v > 2).mean()), 1),
            "placebo > 2x %": round(100 * float((p > 2).mean()), 1) if len(p) else np.nan}


def spearman(x: np.ndarray, y: np.ndarray) -> float:
    if len(x) < 3:
        return np.nan
    rx, ry = pd.Series(x).rank().to_numpy(), pd.Series(y).rank().to_numpy()
    rx, ry = rx - rx.mean(), ry - ry.mean()
    d = np.sqrt((rx ** 2).sum() * (ry ** 2).sum())
    return float((rx * ry).sum() / d) if d > 0 else np.nan


def perm_p(x: np.ndarray, y: np.ndarray, n: int = PERMS, seed: int = 0) -> float:
    """Two-sided permutation p of the rank correlation."""
    if len(x) < 10:
        return np.nan
    rx = pd.Series(x).rank().to_numpy()
    ry = pd.Series(y).rank().to_numpy()
    rx, ry = rx - rx.mean(), ry - ry.mean()
    d = np.sqrt((rx ** 2).sum() * (ry ** 2).sum())
    if d <= 0:
        return np.nan
    obs = abs((rx * ry).sum() / d)
    rng = np.random.default_rng(seed)
    perm = np.argsort(rng.random((n, len(ry))), axis=1)
    sims = np.abs((ry[perm] * rx).sum(1) / d)
    return float((1 + (sims >= obs - 1e-12).sum()) / (n + 1))


def sign_rows(rx: pd.DataFrame, split: str) -> dict:
    x = rx[np.isfinite(rx["z"])]
    z, m = x["z"].to_numpy(float), x["move"].to_numpy(float)
    big = np.abs(z) >= Z_MIN
    half = _half(x["T"].to_numpy(), split)
    out = {"with a surprise": len(x), "rank corr": round(spearman(z, m), 3),
           "p": round(perm_p(z, m), 4) if len(x) >= 10 else np.nan}
    for hf in ("train", "fwd"):
        k = half == hf
        out[f"corr {hf}"] = round(spearman(z[k], m[k]), 3) if k.sum() >= 10 else np.nan
    out["|z|>=1"] = int(big.sum())
    out["moved z's way %"] = (round(100 * float((np.sign(m[big]) == np.sign(z[big])).mean()), 1)
                              if big.sum() else np.nan)
    return out


# ═════════════════════════════════════════════════════════════════════════════════════════════
# C: THE NEWS TRADES
# ═════════════════════════════════════════════════════════════════════════════════════════════
@njit(cache=True)
def _bracket(h, l, c, end, e, side, stop_d, tgt_d, max_ns):
    """In at c[e]; from e+1 the stop or the target; both in one candle = the stop; else out at
    the close of the last candle ending within max_ns of the entry. -> R (in stop units), exit."""
    n = len(e)
    r = np.full(n, np.nan)
    x = np.full(n, -1, np.int64)
    for i in range(n):
        k0 = e[i]
        if k0 < 0 or not (stop_d[i] > 0):
            continue
        p = c[k0]
        s = side[i]
        st = p - s * stop_d[i]
        tg = p + s * tgt_d[i]
        last = k0
        res = np.nan
        k = k0 + 1
        while k < len(c) and end[k] <= end[k0] + max_ns:
            last = k
            hit_s = l[k] <= st if s > 0 else h[k] >= st
            hit_t = h[k] >= tg if s > 0 else l[k] <= tg
            if hit_s:
                res = -1.0
                break
            if hit_t:
                res = tgt_d[i] / stop_d[i]
                break
            k += 1
        if res != res:
            if last == k0:
                continue
            res = s * (c[last] - p) / stop_d[i]
        r[i] = res
        x[i] = last
    return r, x


def trades_for(df: pd.DataFrame, rx: pd.DataFrame, name: str, split: str) -> pd.DataFrame:
    """Both rules on every release of medium and up, and each one's placebo, with both exits.
    Results BEFORE costs (r_*) and the cost of each (c_*), so a cell can be judged either way."""
    end = candle_ends(df)
    h_, l_, c_ = (df[k].to_numpy(float) for k in ("high", "low", "close"))
    A = df["A"].to_numpy(float)
    r5 = rx[(rx["h"] == 5) & (rx["rank"] >= 2)].set_index("T")
    r240 = rx[rx["h"] == 240].set_index("T")
    rows = []
    for rule in ("surprise", "move"):
        if rule == "surprise":
            x = r5[np.isfinite(r5["z"]) & (np.abs(r5["z"]) >= Z_MIN)]
            side = np.sign(x["z"].to_numpy(float))
        else:
            x = r5[np.abs(r5["move"]) >= MOVE_MIN]
            side = np.sign(x["move"].to_numpy(float))
        if x.empty:
            continue
        base = x["base"].to_numpy(np.int64)
        for arm in ("real", "placebo"):
            if arm == "real":
                b, sd = base, side.astype(np.int64)
            else:
                pb = r240.reindex(x.index)["placebo_base"].to_numpy()
                b = np.where(np.isfinite(pb), pb, -1).astype(np.int64)
                if rule == "move":                      # the same rule on the quiet day
                    m5 = moves_from(df, b, 5)
                    trig = np.abs(m5) >= MOVE_MIN
                    b = np.where(trig, b, -1)
                    sd = np.where(trig, np.sign(np.nan_to_num(m5)), 0).astype(np.int64)
                else:
                    sd = side.astype(np.int64)
            e = np.where(b >= 0, at_end(end, np.where(b >= 0, end[np.clip(b, 0, None)], 0)
                                        + 5 * MIN_NS), -1)
            e = np.where(b >= 0, e, -1)
            ok = (e >= 0) & (sd != 0)
            Ab = np.where(b >= 0, A[np.clip(b, 0, None)], np.nan)
            # hold: out at the close of the candle ending HOLD minutes after the entry
            xh = np.where(ok, at_end(end, np.where(ok, end[np.clip(e, 0, None)], 0)
                                     + HOLD * MIN_NS), -1)
            okh = ok & (xh >= 0) & (Ab > 0)
            r_hold = np.full(len(b), np.nan)
            r_hold[okh] = sd[okh] * (c_[xh[okh]] - c_[e[okh]]) / Ab[okh]
            stop_d = STOP * Ab
            r_br, _ = _bracket(h_, l_, c_, end, np.where(ok & (Ab > 0), e, -1), sd,
                               np.nan_to_num(stop_d), np.nan_to_num(TARGET * Ab),
                               MAX_HOLD * MIN_NS)
            cost = NEWS_COST * cost_of(name, np.where(e >= 0, c_[np.clip(e, 0, None)], np.nan))
            rows.append(pd.DataFrame({
                "market": name, "rule": rule, "arm": arm, "T": x.index.to_numpy(np.int64),
                "rank": x["rank"].to_numpy(), "side": sd, "r_hold": r_hold, "c_hold": cost / Ab,
                "r_bracket": r_br, "c_bracket": cost / stop_d,
                "half": _half(x.index.to_numpy(np.int64), split)}))
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


def _trim_mean(v: np.ndarray, k: int = TRIM) -> float:
    v = np.sort(v[np.isfinite(v)])
    return float(v[:len(v) - k].mean()) if len(v) > k + 2 else np.nan


def judge_cell(real: pd.DataFrame, plac: pd.DataFrame, exit_: str) -> dict:
    """C's pass rule for one cell; the side is chosen on train (FADE when train is negative
    before costs)."""
    r, c = f"r_{exit_}", f"c_{exit_}"
    tr = real[real["half"] == "train"]
    flip = 1.0 if np.nanmean(tr[r]) >= 0 else -1.0
    out = {"side": "follow" if flip > 0 else "fade"}
    ok = True
    for hf in ("train", "fwd"):
        x, p = real[real["half"] == hf], plac[plac["half"] == hf]
        v = (flip * x[r] - x[c]).to_numpy(float)
        pv = (flip * p[r] - p[c]).to_numpy(float)
        v, pv = v[np.isfinite(v)], pv[np.isfinite(pv)]
        out[f"n {hf}"] = len(v)
        out[f"R {hf}"] = round(float(v.mean()), 3) if len(v) else np.nan
        out[f"placebo {hf}"] = round(float(pv.mean()), 3) if len(pv) else np.nan
        ok &= len(v) >= MIN_HALF and len(pv) > 0 and v.mean() > 0 and v.mean() > pv.mean()
        if hf == "fwd":
            tm = _trim_mean(v)
            out["fwd without best 5"] = round(tm, 3) if tm == tm else np.nan
            ok &= tm == tm and tm > 0
    out["passes"] = bool(ok)
    return out


def trade_table(tr: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (m, rule), x in tr.groupby(["market", "rule"], sort=False):
        for g, lo in LEVEL_GROUPS.items():
            y = x[x["rank"] >= lo]
            real, plac = y[y["arm"] == "real"], y[y["arm"] == "placebo"]
            if real.empty:
                continue
            for ex in ("hold", "bracket"):
                rows.append({"market": m, "rule": rule, "levels": g, "exit": ex,
                             **judge_cell(real, plac, ex)})
    return pd.DataFrame(rows)


# ═════════════════════════════════════════════════════════════════════════════════════════════
# D: OUR STRATEGIES AROUND NEWS
# ═════════════════════════════════════════════════════════════════════════════════════════════
def tag(tr: pd.DataFrame, ev: pd.DataFrame) -> pd.DataFrame:
    """Adds before_rank (highest level for the market's currencies in [t_in - 60 min, t_in]),
    near30_rank (the same over [t_in - 30 min, t_in]) and during_rank ((t_in, t_out]); 0 = none.
    A release AT the entry moment came before the entry, so it is 'before', not 'during'."""
    out = []
    for m, x in tr.groupby("market", sort=False):
        rel, rk = release_times(ev, currencies(m) if m in MARKETS else ("USD",))
        t_in = x["t_in"].to_numpy(np.int64)
        t_out = x["t_out"].to_numpy(np.int64)
        out.append(x.assign(
            before_rank=max_rank_in(t_in - 60 * MIN_NS, t_in, rel, rk, left_open=False),
            near30_rank=max_rank_in(t_in - 30 * MIN_NS, t_in, rel, rk, left_open=False),
            during_rank=max_rank_in(t_in, t_out, rel, rk)))
    return pd.concat(out).sort_index() if out else tr


FILTERS = {
    "F1 skip news": lambda d: ~((d["near30_rank"] >= 3) | (d["during_rank"] >= 3)),
    "F2 quiet only": lambda d: (d["before_rank"] < 2) & (d["during_rank"] < 2),
    "F3 news only": lambda d: d["before_rank"] >= 3,
}


def with_halves(tr: pd.DataFrame) -> pd.DataFrame:
    """Each set's halves: before / from its median entry time (real trades)."""
    out = []
    for s, x in tr.groupby("set", sort=False):
        mid = np.median(x.loc[~x["placebo"], "t_in"].to_numpy(np.int64))
        out.append(x.assign(half=np.where(x["t_in"] < mid, "train", "fwd")))
    return pd.concat(out).sort_index()


def filter_table(tr: pd.DataFrame, filters=None) -> pd.DataFrame:
    rows = []
    for s, x in tr.groupby("set", sort=False):
        real, plac = x[~x["placebo"]], x[x["placebo"]]
        for f, keep in (filters or FILTERS).items():
            row = {"set": s, "filter": f}
            ok = True
            for hf in ("train", "fwd"):
                a = real[real["half"] == hf]
                k = a[keep(a)]
                d = k["r"].mean() - a["r"].mean() if len(k) else np.nan
                row[f"all {hf}"] = round(float(a["r"].mean()), 3)
                row[f"kept {hf}"] = round(float(k["r"].mean()), 3) if len(k) else np.nan
                row[f"kept n {hf}"] = len(k)
                if len(plac):
                    pa = plac[plac["half"] == hf]
                    pk = pa[keep(pa)]
                    dp = pk["r"].mean() - pa["r"].mean() if len(pk) else np.nan
                    row[f"placebo gain {hf}"] = round(float(dp), 3) if dp == dp else np.nan
                else:
                    dp = 0.0
                    row[f"placebo gain {hf}"] = np.nan
                row[f"gain {hf}"] = round(float(d), 3) if d == d else np.nan
                ok &= len(k) >= MIN_HALF and d == d and d > 0 and dp == dp and d > dp
            row["helps"] = bool(ok)
            rows.append(row)
    return pd.DataFrame(rows)


def by_tag_table(tr: pd.DataFrame) -> pd.DataFrame:
    """R a trade, real and placebo, by the highest level released in the hour before entry and
    during the trade."""
    from quant.news.catalog import LEVELS
    rows = []
    for s, x in tr.groupby("set", sort=False):
        for col, label in (("before_rank", "hour before"), ("during_rank", "during")):
            for rk in range(0, 5):
                y = x[x[col] == rk]
                real, plac = y[~y["placebo"]], y[y["placebo"]]
                if len(real) < 10:
                    continue
                rows.append({"set": s, "when": label, "level": LEVELS[rk] if rk else "none",
                             "trades": len(real), "R": round(float(real["r"].mean()), 3),
                             "placebo R": round(float(plac["r"].mean()), 3) if len(plac)
                             else np.nan})
    return pd.DataFrame(rows)


def _window(x: pd.DataFrame, window=STRATEGY_WINDOW) -> pd.DataFrame:
    a, b = (pd.Timestamp(v, tz="UTC").value for v in window)
    return x[(x["t_in"] >= a) & (x["t_in"] < b)]


def strategy_trades(window=STRATEGY_WINDOW) -> pd.DataFrame:
    """Every saved trade set as [set, market, t_in, t_out, r (after costs), placebo, side] --
    side = the trade's direction, +1 long / -1 short (the run past goes WITH the move into the
    level, so a level reached from above, side +1 in those studies, is a SHORT; the bounce trades
    it, a long; the trendline studies save the direction itself)."""
    R1 = ROOT / "experiments" / "results"
    parts = []
    # round numbers, the run past: gold 1m (old + new), other markets 1m
    from experiments import round_numbers_1m as G
    tr = pd.concat([pd.read_parquet(R1 / "round_numbers" / "gold_1m" / "trades_old.parquet"),
                    pd.read_parquet(R1 / "round_numbers" / "gold_1m" / "trades.parquet")])
    tr = tr[(tr["rule"] == G.HEADLINE) & (tr["back"] == 0.3) & tr["own"]
            & tr["base"].isin(["1m old", "1m"])]
    for (m, b), x in tr.groupby(["market", "base"]):
        if m not in ("Gold", "BTC", "NAS100", "EURUSD", "USDJPY"):
            continue
        t = G.load(m, b)["open_time"].astype("int64").to_numpy()
        k, xx = x["k"].to_numpy(np.int64), x["x"].to_numpy(np.int64)
        parts.append(pd.DataFrame({
            "set": "round numbers 1m: gold" if m == "Gold" else "round numbers 1m: others",
            "market": m, "t_in": t[k] + MIN_NS, "t_out": t[xx] + MIN_NS,
            "r": (x["r"] - x["cost_r"]).to_numpy(float), "placebo": (x["grid"] > 0).to_numpy(),
            "side": -x["side"].to_numpy(np.int64)}))
    # round numbers, the run past on commodities (1h): exit not saved -> 4 hours
    ru = pd.read_parquet(R1 / "round_numbers" / "more" / "runs.parquet")
    ru = ru[(ru["base"] == "1h") & (ru["back"] == 0.3) & ru["own"]
            & ru["market"].isin([m for m in MARKETS if MARKETS[m]["group"] in
                                 ("metals", "energy", "softs")] + ["Gold"])]
    t_in = ru["t_ns"].to_numpy(np.int64) + 60 * MIN_NS
    parts.append(pd.DataFrame({"set": "round numbers 1h: commodities", "market": ru["market"],
                               "t_in": t_in, "t_out": t_in + 240 * MIN_NS,
                               "r": (ru["r"] - ru["cost_r"]).to_numpy(float),
                               "placebo": (ru["grid"] > 0).to_numpy(),
                               "side": -ru["side"].to_numpy(np.int64)}))
    # trendline breaks on 4h / daily / weekly lines (hourly candles)
    parts += _htf_sets(R1)
    # 1h / 4h lines broken on 5m closes: exit not saved -> 4 hours; no placebo times saved
    eb = pd.read_parquet(R1 / "early_break" / "events.parquet")
    t_in = eb["t_ns"].to_numpy(np.int64) + BAR_NS            # saved: the 5m candle's OPEN
    parts.append(pd.DataFrame({"set": "trendline " + eb["tf"] + " " + eb["signal"] + " (5m)",
                               "market": eb["market"], "t_in": t_in,
                               "t_out": t_in + 240 * MIN_NS,
                               "r": (eb["r"] - eb["cost_r"]).to_numpy(float), "placebo": False,
                               "side": eb["dir"].to_numpy(np.int64)}))
    # the round-number bounce (5m): exit = entry + its candles held
    bo = pd.read_parquet(R1 / "round_numbers" / "5m" / "main_trades.parquet")
    bo = bo[bo["own"]]
    t_in = bo["t_ns"].to_numpy(np.int64) + BAR_NS
    parts.append(pd.DataFrame({"set": "round-number bounce 5m", "market": bo["market"],
                               "t_in": t_in,
                               "t_out": t_in + bo["bars"].to_numpy(np.int64) * BAR_NS,
                               "r": (bo["r"] - bo["cost_r"]).to_numpy(float),
                               "placebo": (bo["grid"] > 0).to_numpy(),
                               "side": bo["side"].to_numpy(np.int64)}))
    out = pd.concat(parts, ignore_index=True)
    out = out[np.isfinite(out["r"])]
    return _window(out, window).reset_index(drop=True)


def _htf_sets(R1: Path) -> List[pd.DataFrame]:
    from experiments import htf_break_study as HT
    ev = pd.read_parquet(R1 / "htf_break" / "events.parquet")
    parts = []
    for m, x in ev.groupby("market"):
        base1h = HT.load_1h(m)
        fr = HT.frames(base1h, m)
        for tfn, y in x.groupby("tf"):
            base = fr[tfn][1]
            bm = HT.LINES[tfn][1] * MIN_NS
            t = base["open_time"].astype("int64").to_numpy()
            t_in = y["t_ns"].to_numpy(np.int64)
            t_out = t[np.clip(y["exit_k"].to_numpy(np.int64), 0, len(t) - 1)] + bm
            held = np.maximum(t_out - t_in, bm)
            name = "trendline " + tfn + " " + y["signal"] + " (1h)"
            parts.append(pd.DataFrame({"set": name, "market": m, "t_in": t_in, "t_out": t_out,
                                       "r": (y["r"] - y["cost_r"]).to_numpy(float),
                                       "placebo": False, "side": y["dir"].to_numpy(np.int64)}))
            for q in range(HT.PLACEBOS):
                kq = np.clip(y[f"placebo_k_{q}"].to_numpy(np.int64), 0, len(t) - 1)
                tq = t[kq] + bm
                parts.append(pd.DataFrame({"set": name, "market": m, "t_in": tq,
                                           "t_out": tq + held,
                                           "r": y[f"placebo_r_{q}"].to_numpy(float),
                                           "placebo": True, "side": y["dir"].to_numpy(np.int64)}))
    return parts


# ═════════════════════════════════════════════════════════════════════════════════════════════
# ADDED 2026-11-30: HOW FAST IS IT PRICED IN? (the user: "or are you saying the news at the time
# we receive it, is already factored in the price?") Descriptive: no trade rule is chosen from it.
# ═════════════════════════════════════════════════════════════════════════════════════════════
SPEED_MINUTES = (1, 2, 3, 5, 10, 15, 30, 60)


def speed_rows(P0: np.ndarray, P: Dict[int, np.ndarray], A: np.ndarray, z: np.ndarray) -> dict:
    """For releases with every minute present: the average distance from the last price before
    the release after k minutes, and what the move FROM MINUTE 1 adds with the first minute's
    direction (and, for |z| >= 1, with the surprise's), in daily ranges."""
    out = {"releases": len(P0)}
    for k in SPEED_MINUTES:
        out[f"away after {k} min"] = round(float(np.mean(np.abs(P[k] - P0) / A)), 4)
    first = np.sign(P[1] - P0)
    big = np.isfinite(z) & (np.abs(z) >= Z_MIN)
    for k in (5, 15, 60):
        cont = first * (P[k] - P[1]) / A
        out[f"1st minute's way, min 1-{k}"] = round(float(cont.mean()), 4)
        out[f"  se {k}"] = round(float(cont.std(ddof=1) / np.sqrt(len(cont))), 4)
        cs = np.sign(z[big]) * (P[k][big] - P[1][big]) / A[big]
        out[f"surprise's way (|z|>=1), min 1-{k}"] = round(float(cs.mean()), 4) if len(cs) else np.nan
    out["big surprises"] = int(big.sum())
    return out


def speed_table(start: str = "2007-01-01", end: str = COMPLETE[1]) -> pd.DataFrame:
    """Gold on 1m candles around every high / critical US release of the complete calendar."""
    from experiments.dukascopy_1m import load
    parts = []
    for folder, lo, hi in (("data/xauusd_1m_old", start, "2024-07-01"),
                           ("data/xauusd_1m", "2024-07-01", end)):
        d = load(ROOT / folder)[["open_time", "close"]].copy()
        d["open_time"] = pd.to_datetime(d["open_time"], utc=True)
        parts.append(d[(d["open_time"] >= lo) & (d["open_time"] < hi)])
    g = pd.concat(parts).drop_duplicates("open_time").sort_values("open_time")
    end_1m = g["open_time"].astype("int64").to_numpy() + MIN_NS
    c = g["close"].to_numpy(float)

    def at(t):
        j = np.searchsorted(end_1m, t, "left")
        jj = np.clip(j, 0, len(end_1m) - 1)
        return np.where((j < len(end_1m)) & (end_1m[jj] == t), c[jj], np.nan)
    m5 = load_5m("Gold", start, end)
    cal = calendar()
    t = pd.to_datetime(cal["t"], utc=True)
    ev = cal[(t >= pd.Timestamp(start, tz="UTC")) & (t < pd.Timestamp(end, tz="UTC"))]
    mo = moments(ev, "Gold")
    mo = mo[mo["rank"] >= 3].reset_index(drop=True)
    T = mo["T"].to_numpy(np.int64)
    i5 = at_end(candle_ends(m5), floor5(T))
    A = np.where(i5 >= 0, m5["A"].to_numpy(float)[np.clip(i5, 0, None)], np.nan)
    P0 = at(T)
    P = {k: at(T + k * MIN_NS) for k in SPEED_MINUTES}
    ok = np.isfinite(P0) & np.isfinite(A) & (A > 0)
    for k in SPEED_MINUTES:
        ok &= np.isfinite(P[k])
    rows = {}
    for lvl, rk in (("critical", 4), ("high", 3)):
        s = ok & (mo["rank"].to_numpy() == rk)
        rows[lvl] = speed_rows(P0[s], {k: v[s] for k, v in P.items()}, A[s],
                               mo["z"].to_numpy(float)[s])
    return pd.DataFrame(rows)


def release_spreads() -> pd.DataFrame:
    """Gold's spread (Dukascopy's ticks, 2024-26) around the US high / critical releases that
    fall inside the tick hours we hold: before, the first 10 s, the first minute, minutes 1-5."""
    import glob
    cal = calendar()
    rel = cal[(cal["currency"] == "USD") & (cal["rank"] >= 3)]["T"].to_numpy(np.int64)
    rows = []
    for f in sorted(glob.glob(str(ROOT / "data" / "xauusd_ticks" / "*.parquet"))):
        stem = Path(f).stem[:10]
        h0 = pd.Timestamp(f"{stem[:4]}-{stem[4:6]}-{stem[6:8]} {stem[8:10]}:00", tz="UTC").value
        inside = rel[(rel >= h0 + 10 * MIN_NS) & (rel < h0 + 59 * MIN_NS)]
        if not len(inside):
            continue
        tk = pd.read_parquet(f)
        tt = pd.to_datetime(tk["t"], utc=True).astype("int64").to_numpy()
        sp = (tk["ask"] - tk["bid"]).to_numpy(float)
        for r in inside:
            w = {"before (-10..-1 min)": (r - 10 * MIN_NS, r - MIN_NS),
                 "first 10 s": (r, r + 10 * 10**9), "first minute": (r, r + MIN_NS),
                 "minutes 1-5": (r + MIN_NS, r + 5 * MIN_NS)}
            row = {k: float(np.median(sp[(tt >= a) & (tt < b)])) if ((tt >= a) & (tt < b)).any()
                   else np.nan for k, (a, b) in w.items()}
            m = (tt >= r) & (tt < r + MIN_NS)
            row["widest in the first minute"] = float(sp[m].max()) if m.any() else np.nan
            rows.append(row)
    d = pd.DataFrame(rows)
    return d.median().round(2).to_frame(f"median over {len(d)} releases ($)")


# ═════════════════════════════════════════════════════════════════════════════════════════════
# RUNNING IT
# ═════════════════════════════════════════════════════════════════════════════════════════════
def run_market(name: str, cal: pd.DataFrame, scope: str = "complete") -> Tuple[pd.DataFrame,
                                                                               pd.DataFrame]:
    lo, hi, split = {"complete": COMPLETE, "official": OFFICIAL, "gold_long": GOLD_LONG}[scope]
    df = load_5m(name, start=lo, end=hi)
    ev = in_scope(cal, scope)
    mo = moments(ev, name)
    rel, _ = release_times(cal, currencies(name), QUIET_FROM)
    rx = reactions(df, mo, rel)
    rx.insert(0, "market", name)
    rx["half"] = _half(rx["T"].to_numpy(), split)
    tr = trades_for(df, rx, name, split)
    return rx, tr


def run(markets: Optional[List[str]] = None, verbose: bool = True) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    cal = calendar()
    for scope, names in (("complete", markets or list(MARKETS)),
                         ("official", [m for m in (markets or list(MARKETS))
                                       if "USD" in currencies(m)]),
                         ("gold_long", ["Gold"])):
        rxs, trs = [], []
        for name in names:
            t0 = time.perf_counter()
            try:
                rx, tr = run_market(name, cal, scope)
            except FileNotFoundError as e:
                print(f"  {scope} {name}: skipped ({e})", flush=True)
                continue
            rxs.append(rx)
            trs.append(tr)
            if verbose:
                print(f"  {scope} {name}: {rx['T'].nunique():,} releases, {len(tr):,} trades "
                      f"({time.perf_counter() - t0:.0f} s)", flush=True)
        pd.concat(rxs, ignore_index=True).to_parquet(OUT / f"reactions_{scope}.parquet",
                                                     index=False)
        pd.concat(trs, ignore_index=True).to_parquet(OUT / f"trades_{scope}.parquet",
                                                     index=False)
    own = []
    ev = in_scope(cal, "complete")
    for name, title in list(OWN_REPORTS.items()) + [("Gold", "Crude Oil Inventories")]:
        try:                                     # (gold around oil's report: a control)
            df = load_5m(name, *COMPLETE[:2])
        except FileNotFoundError:
            continue
        mo = moments(ev, name, title=title)
        rel, _ = release_times(cal, currencies(name), QUIET_FROM)
        rx = reactions(df, mo, rel, hs=(5, 15, 60))
        own.append(rx.assign(market=name, report=title))
    if own:
        pd.concat(own, ignore_index=True).to_parquet(OUT / "own_reports.parquet", index=False)
    movers = []
    for name in MOVERS:
        try:
            df = load_5m(name, *COMPLETE[:2])
        except FileNotFoundError:
            continue
        for cur in MOVER_CURRENCIES:
            mo = moments(ev, name, currencies_=(cur,))
            mo = mo[mo["rank"] >= 3]
            if mo.empty:
                continue
            rel, _ = release_times(cal, tuple({"USD", cur}), QUIET_FROM)   # no USD or cur news
            rx = reactions(df, mo, rel, hs=(15, 60))
            movers.append(rx.assign(market=name, currency=cur))
    if movers:
        pd.concat(movers, ignore_index=True).to_parquet(OUT / "movers.parquet", index=False)
    st = with_halves(tag(strategy_trades(), cal))
    st.to_parquet(OUT / "strategies.parquet", index=False)
    if verbose:
        report()


class Results:
    """The saved measurement."""
    def __init__(self):
        self.rx = {s: pd.read_parquet(OUT / f"reactions_{s}.parquet")
                   for s in ("complete", "official", "gold_long")
                   if (OUT / f"reactions_{s}.parquet").exists()}
        self.tr = {s: pd.read_parquet(OUT / f"trades_{s}.parquet")
                   for s in ("complete", "official", "gold_long")
                   if (OUT / f"trades_{s}.parquet").exists()}
        self.st = (pd.read_parquet(OUT / "strategies.parquet")
                   if (OUT / "strategies.parquet").exists() else None)

    def size(self, scope: str = "complete", h: int = 15) -> pd.DataFrame:
        from quant.news.catalog import LEVELS
        rx = self.rx[scope]
        rows = {}
        for (m, rk), x in rx[rx["h"] == h].groupby(["market", "rank"]):
            rows[(m, LEVELS[rk])] = size_rows(x)
        return pd.DataFrame(rows).T

    def sign(self, scope: str = "complete", h: int = 15) -> pd.DataFrame:
        from quant.news.catalog import LEVELS
        split = {"complete": COMPLETE, "official": OFFICIAL, "gold_long": GOLD_LONG}[scope][2]
        rx = self.rx[scope]
        rows = {}
        for (m, rk), x in rx[(rx["h"] == h) & (rx["rank"] >= 2)].groupby(["market", "rank"]):
            if np.isfinite(x["z"]).sum() >= 10:
                rows[(m, LEVELS[rk])] = sign_rows(x, split)
        return pd.DataFrame(rows).T

    def trades(self, scope: str = "complete") -> pd.DataFrame:
        return trade_table(self.tr[scope])

    def survivors(self, scope: str = "complete") -> dict:
        t = self.trades(scope)
        return {"cells": len(t), "pass": int(t["passes"].sum()), "chance": len(t) * 0.25}

    def strategies(self) -> pd.DataFrame:
        return by_tag_table(self.st)

    def filters(self) -> pd.DataFrame:
        return filter_table(self.st)


def report() -> None:
    r = Results()
    with pd.option_context("display.width", 250, "display.max_columns", 40,
                           "display.max_rows", 400):
        for scope in r.rx:
            print(f"\n== A. size, {scope}, 15 min\n{r.size(scope).to_string()}")
            if scope != "official":
                print(f"\n== B. sign, {scope}, 15 min\n{r.sign(scope).to_string()}")
            t = r.trades(scope)
            print(f"\n== C. trades, {scope}: {r.survivors(scope)}\n"
                  f"{t[t['passes']].to_string()}")
        if r.st is not None:
            print(f"\n== D. strategies by news\n{r.strategies().to_string()}")
            print(f"\n== D. filters\n{r.filters().to_string()}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "report":
        report()
    else:
        run()
