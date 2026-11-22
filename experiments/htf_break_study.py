"""
DAILY AND WEEKLY TRENDLINES, BROKEN EARLY -- does the early-break lead hold higher up, and over 20
years? (2026-11-22)

The user, after the early-break study (4h lines broken on a 5m close: +0.19R a trade after costs,
2021-26, a lead not an edge): "what daily or weekly timeframes?" -- then "do btc as well".
Gold and 10 currency pairs from Dukascopy, 2005-2026; BTC from Binance, 2017-2026; hourly candles.

    line tf   broken early on   its candles
    4h        a 1h close        UTC 4-hour candles (the old lead, re-checked over 20 years)
    1D        a 1h close        days from 22:00 UTC (17:00 New York, the FX day); BTC: UTC days
    1W        a 4h close        weeks from Sunday 22:00 UTC; BTC: weeks from Monday 00:00 UTC

Everything else is the early-break study's, unchanged (experiments/early_break_study.py): the
alerts' strict lines (3 touches, swing 3.5 ATR, touch 0.3, wick 0.15, dropped 8 ATR away); EARLY
= the first base close beyond a live line, LATE = the line's own candle closing beyond it; the
TRADE = in at that close, stop half the line's ATR back through the line, target 2R, at most 10
line candles. The PLACEBO = the same trade (direction, stop in ATRs, target) begun 1-30 line
candles AFTER the break: what a trader who saw the break could have taken at a random later time.
(The old study also drew placebos BEFORE the break; those trade a direction price had not yet
shown -- it had still to rise to the line -- and are flattered. Kept as `before_*`, an upper bound.)

Added because these trades last days or weeks:
  * an open already beyond the stop or the target fills AT THE OPEN -- a weekend gap through a
    stop is a real loss, and the race kernel the old study used would have filled it at the stop;
  * the nights each trade is held: Exness charges swap once a night (Wednesday three times for FX
    and gold, so seven a week either way). Swaps differ by account, side and year, so the result
    is reported as the swap a night that would WIPE IT OUT -- to compare with your contract specs
    (or zero on a swap-free account).

    python -m experiments.htf_break_study     (after downloading the hourly candles: see MARKETS)
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from numba import njit

from experiments.fvg_magnet import _races, resample

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "experiments" / "results" / "htf_break"

# cost = one round trip: in price units (FX), or in basis points of price (gold, BTC: their price
# moved 10-20x over the years, so a fixed width would be wrong at one end). pip = the unit the
# swap break-even is shown in. Hourly candles: python -m experiments.dukascopy_1m XAU/USD
# data/xauusd_1h 2005 2026 1h (and so on); BTC through the cache (get_ohlcv, Binance)
MARKETS = {
    "Gold":   dict(code="XAU/USD", folder="data/xauusd_1h", cost_bps=2.0, pip=1.0, unit="$/oz"),
    "EURUSD": dict(code="EUR/USD", folder="data/eurusd_1h", cost=0.00008, pip=0.0001),
    "GBPUSD": dict(code="GBP/USD", folder="data/gbpusd_1h", cost=0.00012, pip=0.0001),
    "USDJPY": dict(code="USD/JPY", folder="data/usdjpy_1h", cost=0.010, pip=0.01),
    "AUDUSD": dict(code="AUD/USD", folder="data/audusd_1h", cost=0.00010, pip=0.0001),
    "USDCAD": dict(code="USD/CAD", folder="data/usdcad_1h", cost=0.00014, pip=0.0001),
    "USDCHF": dict(code="USD/CHF", folder="data/usdchf_1h", cost=0.00014, pip=0.0001),
    "NZDUSD": dict(code="NZD/USD", folder="data/nzdusd_1h", cost=0.00016, pip=0.0001),
    "EURJPY": dict(code="EUR/JPY", folder="data/eurjpy_1h", cost=0.015, pip=0.01),
    "GBPJPY": dict(code="GBP/JPY", folder="data/gbpjpy_1h", cost=0.025, pip=0.01),
    "EURGBP": dict(code="EUR/GBP", folder="data/eurgbp_1h", cost=0.00012, pip=0.0001),
    "BTC":    dict(binance="BTCUSDT", cost_bps=5.0, pip=1.0, unit="$/coin"),
}
START, END = "2005-01-01", "2026-11-22"
BTC_START = "2017-08-17"
SPLIT = {"BTC": "2022-01-01", "*": "2016-01-01"}     # train before, forward after: ~half each
LINES = {"4h": (240, 60), "1D": (1440, 60), "1W": (10080, 240)}   # line minutes, base minutes
PLACEBOS = 3
RR, STOP_ATR, HOLD, RACE = 2.0, 0.5, 10, 24          # target R, stop beyond line, hold / race in
                                                      # line candles


# ═════════════════════════════════════════════════════════════════════════════════════════════
# CANDLES
# ═════════════════════════════════════════════════════════════════════════════════════════════
def load_1h(name: str) -> pd.DataFrame:
    m = MARKETS[name]
    if "binance" in m:
        from quant.data import get_ohlcv
        df = get_ohlcv(m["binance"], "1h", start=BTC_START, end=END, source="binance", tz="UTC")
    else:
        from experiments.dukascopy_1m import load
        df = load(ROOT / m["folder"])
    df = df[["open_time", "open", "high", "low", "close"]].copy()
    df["open_time"] = pd.to_datetime(df["open_time"], utc=True)
    df = df[(df["open_time"] >= pd.Timestamp(START, tz="UTC"))
            & (df["open_time"] < pd.Timestamp(END, tz="UTC"))]
    return df.drop_duplicates("open_time").sort_values("open_time").reset_index(drop=True)


def weekly(base: pd.DataFrame, name: str) -> pd.DataFrame:
    """Weeks from Sunday 22:00 UTC (the FX week's open), BTC's from Monday 00:00 UTC."""
    origin = pd.Timestamp("2000-01-03" if name == "BTC" else "2000-01-02 22:00", tz="UTC")
    agg = {"open": "first", "high": "max", "low": "min", "close": "last"}
    return (base.set_index("open_time")[list(agg)]
            .resample("7D", origin=origin, label="left", closed="left").agg(agg)
            .dropna(subset=["open"]).reset_index())


def frames(base1h: pd.DataFrame, name: str) -> Dict[str, tuple]:
    """tf -> (the line's candles, the base candles its early break is judged on)."""
    from quant.data import resample_ohlcv
    h4 = resample_ohlcv(base1h, "240min", time_col="open_time").reset_index(drop=True)
    return {"4h": (h4, base1h), "1D": (resample(base1h, 1440, name), base1h),
            "1W": (weekly(base1h, name), h4)}


def line_atr_on(F: pd.DataFrame, base: pd.DataFrame) -> np.ndarray:
    """The line timeframe's ATR(14) of its last CLOSED candle, on every base candle."""
    from quant.indicators.volatility import atr
    a = atr(F, 14).to_numpy(float)
    opens = F["open_time"].astype("int64").to_numpy()
    t = base["open_time"].astype("int64").to_numpy()
    j = np.searchsorted(opens, t, side="right") - 2
    return np.where(j >= 0, a[np.clip(j, 0, len(a) - 1)], np.nan)


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE TRADE
# ═════════════════════════════════════════════════════════════════════════════════════════════
@njit(cache=True)
def _trade(o, h, l, c, k0, p, side, d_t, d_s, horizon):
    """In at p (candle k0's close); from k0+1 on, the target d_t the trade's way or the stop d_s
    against it, whichever comes first within `horizon` candles. An open already beyond either
    fills AT THE OPEN; a candle reaching both = the stop. Returns the outcome (1 target, -1 stop,
    2 both in one candle, 0 neither), R in units of d_s (marked to market at the horizon) and the
    candle it ended on."""
    m = k0.shape[0]
    n = c.shape[0]
    out = np.zeros(m, np.int64)
    r = np.zeros(m)
    x = np.zeros(m, np.int64)
    for i in range(m):
        s = side[i]
        tgt = p[i] + s * d_t[i]
        stp = p[i] - s * d_s[i]
        end = min(n, k0[i] + 1 + horizon)
        px = np.nan
        res = 0
        last = k0[i]
        for k in range(k0[i] + 1, end):
            last = k
            if (s > 0 and o[k] <= stp) or (s < 0 and o[k] >= stp):
                px = o[k]
                res = -1
                break
            if (s > 0 and o[k] >= tgt) or (s < 0 and o[k] <= tgt):
                px = o[k]
                res = 1
                break
            hs = l[k] <= stp if s > 0 else h[k] >= stp
            ht = h[k] >= tgt if s > 0 else l[k] <= tgt
            if hs:
                px = stp
                res = 2 if ht else -1
                break
            if ht:
                px = tgt
                res = 1
                break
        if px != px:
            px = c[last]
        out[i] = res
        r[i] = s * (px - p[i]) / d_s[i]
        x[i] = last
    return out, r, x


def nights(t0_ns: np.ndarray, t1_ns: np.ndarray) -> np.ndarray:
    """Swap nights between two times: rollovers at 17:00 New York (Exness charges seven a week,
    Wednesday's triple covering the weekend for FX and gold; BTC one every night)."""
    def day(t):
        ny = pd.to_datetime(t, utc=True).tz_convert("America/New_York")
        return ((ny - pd.Timedelta(hours=17)).normalize().tz_localize(None)
                .to_numpy().astype("datetime64[D]").astype(np.int64))
    return np.maximum(day(t1_ns) - day(t0_ns), 0)


def cost_of(name: str, price: np.ndarray) -> np.ndarray:
    m = MARKETS[name]
    return price * m["cost_bps"] * 1e-4 if "cost_bps" in m else np.full(len(price), m["cost"])


def judge(name: str, base: pd.DataFrame, F: pd.DataFrame, ev: pd.DataFrame,
          base_min: int) -> pd.DataFrame:
    """The race, the trade and its placebos, the room and the nights, for one market's breaks on
    one line timeframe."""
    if ev.empty:
        return ev
    o, h, l, c = (base[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    t = base["open_time"].astype("int64").to_numpy()
    t_close = t + base_min * 60 * 10**9
    n_lc = max(1, int(round(len(base) / max(1, len(F)))))     # base candles per line candle
    A_on = line_atr_on(F, base)
    k = ev["k"].to_numpy(np.int64)
    p = c[k]
    side = ev["dir"].to_numpy(np.int64)
    A = ev["atr"].to_numpy(float)
    ok = np.isfinite(A) & (A > 0)
    A = np.where(ok, A, 1.0)
    rng = np.random.default_rng(len(k) + n_lc)
    o_r, _ = _races(h, l, c, k, p, side, A, A, RACE * n_lc)
    ev = ev.assign(race=np.where(ok, o_r, 0))
    stop_d = np.abs(p - (ev["level"].to_numpy() - side * STOP_ATR * A))
    stop_d = np.where(stop_d > 0, stop_d, A)
    out, r, x = _trade(o, h, l, c, k, p, side, RR * stop_d, stop_d, HOLD * n_lc)
    ev = ev.assign(outcome=out, r=np.where(ok, r, np.nan), cost_r=cost_of(name, p) / stop_d,
                   stop_atr=stop_d / A, exit_k=x, nights=nights(t_close[k], t_close[x]),
                   t_ns=t_close[k], p=p, stop_d=stop_d)
    # THE PLACEBOS, 1-30 line candles AFTER the break (placebo_*) -- the same trade a trader could
    # have taken later, knowing the break -- and BEFORE it (before_*), which use a direction not
    # yet known then: price had yet to reach the line, so they are flattered, an upper bound
    for tag, sign in (("placebo", 1), ("before", -1)):
        for q in range(PLACEBOS):
            off = sign * rng.integers(n_lc, 30 * n_lc, len(k))
            kq = np.clip(k + off, 1, len(t) - 2).astype(np.int64)
            oq, _ = _races(h, l, c, kq, c[kq], side, A, A, RACE * n_lc)
            Aq = np.where(np.isfinite(A_on[kq]) & (A_on[kq] > 0), A_on[kq], A)
            sq = stop_d / A * Aq                               # the same stop, in ATRs
            _, rq, xq = _trade(o, h, l, c, kq, c[kq], side, RR * sq, sq, HOLD * n_lc)
            ev[f"{tag}_{q}"] = np.where(ok, oq, 0)
            ev[f"{tag}_r_{q}"] = np.where(ok, rq - cost_of(name, c[kq]) / sq, np.nan)
            ev[f"{tag}_n_{q}"] = nights(t_close[kq], t_close[xq])
            ev[f"{tag}_k_{q}"] = kq
    mfe = np.full(len(k), np.nan)
    for i in range(len(k)):
        seg = slice(k[i] + 1, min(len(c), k[i] + 1 + RACE * n_lc))
        if seg.stop > seg.start:                       # a break on the last candle has no after
            best = h[seg].max() if side[i] > 0 else l[seg].min()
            mfe[i] = side[i] * (best - p[i]) / A[i]
    ev["mfe_atr"] = mfe
    split = pd.Timestamp(SPLIT.get(name, SPLIT["*"]), tz="UTC").value
    ev["half"] = np.where(ev["t_ns"] < split, "train", "fwd")
    return ev


def run(markets: Optional[List[str]] = None, verbose: bool = True) -> pd.DataFrame:
    from experiments.early_break_study import events_for
    OUT.mkdir(parents=True, exist_ok=True)
    parts = []
    for name in markets or list(MARKETS):
        t0 = time.perf_counter()
        base1h = load_1h(name)
        for tfn, (F, base) in frames(base1h, name).items():
            minutes, base_min = LINES[tfn]
            ev = events_for(name, base, tfn, minutes, base_min=base_min, F=F, late_at="last")
            ev = judge(name, base, F, ev, base_min)
            if len(ev):
                parts.append(ev)
            if verbose:
                print(f"  {name} {tfn}: {len(ev):,} breaks  ({time.perf_counter() - t0:.0f}s)",
                      flush=True)
    out = pd.concat(parts, ignore_index=True)
    out.to_parquet(OUT / "events.parquet", index=False)
    return out


def load() -> pd.DataFrame:
    return pd.read_parquet(OUT / "events.parquet")


# ═════════════════════════════════════════════════════════════════════════════════════════════
# READING IT
# ═════════════════════════════════════════════════════════════════════════════════════════════
def _net(x: pd.DataFrame) -> np.ndarray:
    return (x["r"] - x["cost_r"]).to_numpy(float)


def _pl(x: pd.DataFrame, tag: str = "placebo") -> np.ndarray:
    return np.nanmean(np.stack([x[f"{tag}_r_{q}"].to_numpy() for q in range(PLACEBOS)]), 0)


def _rate(o) -> float:
    o = np.asarray(o)
    z = o[np.isin(o, [1, -1])]
    return round(float((z == 1).mean()), 3) if len(z) else np.nan


def _t(v: np.ndarray) -> float:
    v = v[np.isfinite(v)]
    return round(float(v.mean() / v.std(ddof=1) * np.sqrt(len(v))), 2) if len(v) > 2 else np.nan


def _trim(v: np.ndarray, k: int) -> float:
    v = np.sort(v[np.isfinite(v)])
    return round(float(v[:len(v) - k].mean()), 3) if len(v) > k + 2 else np.nan


ORDER = ["4h", "1D", "1W"]


def table(ev: pd.DataFrame, signal: Optional[str] = None) -> pd.DataFrame:
    """Per line timeframe and signal: the race against its placebo, the trade after costs against
    its placebo, each half, the best trades removed, how long it is held."""
    d = ev if signal is None else ev[ev["signal"] == signal]
    rows = {}
    for (tf, sig), x in d.groupby(["tf", "signal"]):
        v, pl = _net(x), _pl(x)
        pr = np.concatenate([x[f"placebo_{q}"].to_numpy() for q in range(PLACEBOS)])
        rows[(tf, sig)] = {
            "breaks": len(x), "a year": round(len(x) / 21.9, 1),
            "1 ATR right way first": _rate(x["race"]), "placebo": _rate(pr),
            "R before costs": round(float(np.nanmean(x["r"])), 3),
            "R after costs": round(float(np.nanmean(v)), 3),
            "placebo R": round(float(np.nanmean(pl)), 3),
            "before-break placebo R": round(float(np.nanmean(_pl(x, "before"))), 3),
            "train R": round(float(np.nanmean(_net(x[x["half"] == "train"]))), 3),
            "fwd R": round(float(np.nanmean(_net(x[x["half"] == "fwd"]))), 3),
            "t": _t(v), "t vs placebo": _t(v - pl),
            "best 10 removed": _trim(v, 10), "best 20 removed": _trim(v, 20),
            "median nights": float(np.median(x["nights"]))}
    t = pd.DataFrame(rows).T
    t.index.names = ["line tf", "signal"]
    return t.reindex(ORDER, level=0)


def by_market(ev: pd.DataFrame, tf: str, signal: str = "early") -> pd.DataFrame:
    rows = {}
    for mk, x in ev[(ev["tf"] == tf) & (ev["signal"] == signal)].groupby("market"):
        v, pl = _net(x), _pl(x)
        rows[mk] = {"breaks": len(x), "R after costs": round(float(np.nanmean(v)), 3),
                    "placebo R": round(float(np.nanmean(pl)), 3),
                    "train R": round(float(np.nanmean(_net(x[x["half"] == "train"]))), 3),
                    "fwd R": round(float(np.nanmean(_net(x[x["half"] == "fwd"]))), 3)}
    return pd.DataFrame(rows).T.reindex([m for m in MARKETS if m in rows])


def by_period(ev: pd.DataFrame, signal: str = "early") -> pd.DataFrame:
    d = ev[ev["signal"] == signal].copy()
    yr = pd.to_datetime(d["t_ns"], utc=True).dt.year
    d["period"] = pd.cut(yr, [2004, 2009, 2014, 2019, 2026],
                         labels=["2005-09", "2010-14", "2015-19", "2020-26"])
    rows = {}
    for (tf, per), x in d.groupby(["tf", "period"], observed=True):
        v, pl = _net(x), _pl(x)
        rows[(tf, per)] = {"breaks": len(x), "R after costs": round(float(np.nanmean(v)), 3),
                           "placebo R": round(float(np.nanmean(pl)), 3)}
    t = pd.DataFrame(rows).T
    return t.reindex(ORDER, level=0)


def swap_breakeven(ev: pd.DataFrame, tf: str, signal: str = "early") -> pd.DataFrame:
    """The swap a night (in pips; $ an ounce for gold, $ a coin for BTC) that would take the
    trade's average to zero: sum of R after costs / sum of nights per unit of risk."""
    rows = {}
    for mk, x in ev[(ev["tf"] == tf) & (ev["signal"] == signal)].groupby("market"):
        v = _net(x)
        per_r = (x["nights"] / x["stop_d"]).to_numpy(float)
        m = np.isfinite(v) & np.isfinite(per_r)
        s_star = v[m].sum() / per_r[m].sum() if per_r[m].sum() > 0 else np.nan
        rows[mk] = {"R after costs": round(float(np.nanmean(v)), 3),
                    "median nights": float(np.median(x["nights"])),
                    "break-even swap a night": round(s_star / MARKETS[mk]["pip"], 2)
                    if s_star > 0 else "already losing",
                    "in": MARKETS[mk].get("unit", "pips")}
    return pd.DataFrame(rows).T.reindex([m for m in MARKETS if m in rows])


class Study:
    def __init__(self, ev: pd.DataFrame):
        self.ev = ev

    def table(self, signal=None):
        return table(self.ev, signal)

    def by_market(self, tf="1D", signal="early"):
        return by_market(self.ev, tf, signal)

    def by_period(self, signal="early"):
        return by_period(self.ev, signal)

    def swap(self, tf="1D", signal="early"):
        return swap_breakeven(self.ev, tf, signal)


if __name__ == "__main__":
    run()
