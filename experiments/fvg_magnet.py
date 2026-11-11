"""
FVG MAGNET -- do OLD higher-timeframe fair value gaps pull price back, more than chance? (2026-11-12)

The user's case: USDJPY 4h. A gap left by the 2 Sep 2026 drop (159.01-159.62) stayed unfilled for
ten weeks -- price touched its lower edge on 24 Sep and turned down -- then a hot US CPI (10 Nov,
0.4% vs 0.3%) broke a falling trendline and price ran through the whole gap on 11 Nov. "These gaps
are often filled to a good extent; hunt them", with and without a news catalyst.

THE TEST. Take a 4h or daily gap still not filled to its midpoint (the CE) A days after it formed.
At that moment price is d away from the CE. Put a FAKE level -- the MIRROR -- the same d away on
the other side of price. A market with no memory of the gap reaches either one first half the
time, whatever d is. So:
  P(gap first) > 0.5          the gap pulls (the idea works)
  P(gap first) = 0.5          price just wanders; the gap is a level like any other
That race IS a trade: toward the gap, target the CE, stop at the mirror (1:1) -- its R before
costs is 2 x P(gap first) - 1. Other target / stop ratios are measured too.

Drift is the trap: in a bull run every gap ABOVE fills first. Bullish gaps (below price) and
bearish ones (above) are reported apart and pooled, per market, and in two halves (before and
after SPLIT), so a trend cannot pass for a magnet.

THE CATALYST. At every US high-impact release the official sources cover (CPI, PPI, payrolls,
retail sales, PCE, GDP, the Fed -- quant.news), the same race, started 15 minutes after the
release: is it won more often when the release's first 15 minutes moved TOWARD the gap? And when
the surprise points that way (a hot CPI lifts USDJPY: a gap above is "in the surprise's
direction")? Baseline: the same clock time a week before and after, with no release.

    python -m experiments.fvg_magnet              (~5 min: 9 markets, 5 years of 5m candles)
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd
from numba import njit

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "experiments" / "results" / "fvg_magnet"

START, END = "2021-08-01", "2026-11-12"
SPLIT = "2024-03-01"                      # train before, forward after: about half each
TFS = {"4h": 240, "1D": 1440}             # the gap timeframes; trades and fills on 5m
AGES = (3, 7, 14, 30)                     # days a gap has stayed unfilled (to its CE)
SIZE_ATR = 0.5                            # a gap at least half its own timeframe's ATR
HORIZON_D = 60                            # days a race may run
NEAR, FAR = 0.3, 3.0                      # trades: CE between these many DAILY ATRs away
RRS = (0.5, 1.0, 2.0)                     # target distance / stop distance
PLACEBOS = 3                              # drift-control races per gap (see market_rows)

# cost = one round trip in price units (Exness-like, as notebooks 22 and 24); usd = the market's
# move when the US dollar strengthens (+1 up, -1 down, 0 = no clear sign: no surprise test)
MARKETS = {
    "USDJPY": dict(symbol="USDJPY", source="dukascopy", cost=0.010, usd=1),
    "EURUSD": dict(symbol="EURUSD", source="dukascopy", cost=0.00008, usd=-1),
    "GBPUSD": dict(symbol="GBPUSD", source="dukascopy", cost=0.00012, usd=-1),
    "EURJPY": dict(symbol="EURJPY", source="dukascopy", cost=0.015, usd=0),
    "GBPJPY": dict(symbol="GBPJPY", source="dukascopy", cost=0.025, usd=0),
    "Gold": dict(symbol="XAUUSD", source="dukascopy", cost=0.20, usd=-1),
    "WTI": dict(symbol="WTI", source="dukascopy", cost=0.03, usd=0),
    "BTC": dict(symbol="BTCUSDT", source="binance", cost=15.0, usd=-1),
    "NAS100": dict(folder="data/nas100_1m", source="folder", cost=1.5, usd=-1),
}


# ═════════════════════════════════════════════════════════════════════════════════════════════
# DATA
# ═════════════════════════════════════════════════════════════════════════════════════════════
def load_5m(name: str) -> pd.DataFrame:
    m = MARKETS[name]
    if m["source"] == "folder":
        from experiments.dukascopy_1m import load
        from quant.data import resample_ohlcv
        df = resample_ohlcv(load(ROOT / m["folder"]), "5min", time_col="open_time")
    else:
        from quant.data import get_ohlcv
        df = get_ohlcv(m["symbol"], "5m", start=START, end=END, source=m["source"], tz="UTC")
    df = df[["open_time", "open", "high", "low", "close"]].copy()
    df["open_time"] = pd.to_datetime(df["open_time"], utc=True)
    a, b = pd.Timestamp(START, tz="UTC"), pd.Timestamp(END, tz="UTC")
    df = df[(df["open_time"] >= a) & (df["open_time"] < b)]
    return df.drop_duplicates("open_time").sort_values("open_time").reset_index(drop=True)


def resample(m5: pd.DataFrame, minutes: int, name: str = "BTC") -> pd.DataFrame:
    """Coarser candles from 5m. A DAY is UTC for BTC and starts at 22:00 UTC elsewhere (about
    17:00 New York, the FX day), so FX and gold get no 2-hour Sunday-evening 'day'."""
    from quant.data import resample_ohlcv
    if minutes == 1440 and name != "BTC":
        agg = {"open": "first", "high": "max", "low": "min", "close": "last"}
        out = (m5.set_index("open_time")[list(agg)].resample("1D", offset="-2h", label="left",
                                                             closed="left").agg(agg)
               .dropna(subset=["open"]).reset_index())
        return out
    rule = "1D" if minutes == 1440 else f"{minutes}min"
    return resample_ohlcv(m5, rule, time_col="open_time").reset_index(drop=True)


def daily_atr_on(m5: pd.DataFrame, name: str = "BTC") -> np.ndarray:
    """ATR(14) of COMPLETED daily candles, on every 5m candle (the day it is in not counted)."""
    from quant.indicators.volatility import atr
    d1 = resample(m5, 1440, name)
    a = atr(d1, 14).to_numpy(float)
    close_ns = (d1["open_time"].astype("int64") + 86400 * 10**9).to_numpy()
    t = m5["open_time"].astype("int64").to_numpy()
    j = np.searchsorted(close_ns, t, side="right") - 1
    return np.where(j >= 0, a[np.clip(j, 0, None)], np.nan)


def gap_table(tf: pd.DataFrame, minutes: int) -> pd.DataFrame:
    """Every gap on that timeframe: when it became known (its third candle's CLOSE), its band."""
    from quant.indicators.fvg import add_fvgs
    g = add_fvgs(tf[["open", "high", "low", "close"]].copy(), min_size_atr=SIZE_ATR,
                 max_age_bars=10**7).attrs["fvg_gaps"]
    g = g[["kind", "born_i", "top", "bot", "mid", "size", "size_atr"]].copy()
    opens = tf["open_time"].astype("int64").to_numpy()
    g["born_ns"] = opens[g["born_i"].to_numpy(int)] + minutes * 60 * 10**9
    return g.sort_values("born_ns").reset_index(drop=True)


# ═════════════════════════════════════════════════════════════════════════════════════════════
# KERNELS (5m candles)
# ═════════════════════════════════════════════════════════════════════════════════════════════
@njit(cache=True)
def _fills(h, l, start, top, bot, kind):
    """First 5m candle at or after `start` that reaches each gap's near edge, CE and far edge.
    A bearish gap (kind -1) sits above price: reached from below by highs. -1 = never."""
    n = h.shape[0]
    m = start.shape[0]
    out = np.full((m, 3), -1, np.int64)
    for g in range(m):
        if kind[g] < 0:
            lv = (bot[g], 0.5 * (bot[g] + top[g]), top[g])
        else:
            lv = (top[g], 0.5 * (bot[g] + top[g]), bot[g])
        stage = 0
        for k in range(start[g], n):
            while stage < 3:
                hit = h[k] >= lv[stage] if kind[g] < 0 else l[k] <= lv[stage]
                if hit:
                    out[g, stage] = k
                    stage += 1
                else:
                    break
            if stage == 3:
                break
    return out


@njit(cache=True)
def _first(h, l, start, end, level, up):
    """First candle in [start, end) whose high reaches `level` (up) or low does (down); -1."""
    for k in range(start, min(end, h.shape[0])):
        if (up and h[k] >= level) or ((not up) and l[k] <= level):
            return k
    return -1


@njit(cache=True)
def _races(h, l, c, k0, p, side, d_up, d_dn, horizon):
    """Per row: from candle k0+1 on, which comes first within `horizon` candles -- price `d_up`
    beyond p on the gap's side (`side` +1 = the gap is above), or `d_dn` beyond on the other.
    Returns outcome (+1 gap side, -1 other side, 2 both in one candle, 0 neither) and the R of a
    trade toward the gap with target d_up and stop d_dn, marked to market at the horizon."""
    m = k0.shape[0]
    outc = np.zeros(m, np.int64)
    r = np.zeros(m)
    n = h.shape[0]
    for i in range(m):
        s = side[i]
        tgt = p[i] + s * d_up[i]
        stp = p[i] - s * d_dn[i]
        end = min(n, k0[i] + 1 + horizon)
        res = 0
        last = k0[i]
        for k in range(k0[i] + 1, end):
            last = k
            hit_t = h[k] >= tgt if s > 0 else l[k] <= tgt
            hit_s = l[k] <= stp if s > 0 else h[k] >= stp
            if hit_t and hit_s:
                res = 2
                break
            if hit_t:
                res = 1
                break
            if hit_s:
                res = -1
                break
        outc[i] = res
        if res == 1:
            r[i] = d_up[i] / d_dn[i]
        elif res == -1 or res == 2:
            r[i] = -1.0
        else:
            r[i] = s * (c[last] - p[i]) / d_dn[i]
    return outc, r


# ═════════════════════════════════════════════════════════════════════════════════════════════
# ONE MARKET
# ═════════════════════════════════════════════════════════════════════════════════════════════
def market_rows(name: str, m5: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    """The checkpoint rows (old gaps, no catalyst) and the release rows (catalyst) for a market."""
    t5 = m5["open_time"].astype("int64").to_numpy()
    h, l, c = (m5[k].to_numpy(float) for k in ("high", "low", "close"))
    datr = daily_atr_on(m5, name)
    bars_day = 288
    H = HORIZON_D * bars_day
    cost = MARKETS[name]["cost"]
    rows, gaps_all = [], []
    for tfn, minutes in TFS.items():
        g = gap_table(resample(m5, minutes, name), minutes)
        if g.empty:
            continue
        start = np.searchsorted(t5, g["born_ns"].to_numpy(), side="left").astype(np.int64)
        ok = start < len(t5)
        g, start = g[ok].reset_index(drop=True), start[ok]
        f = _fills(h, l, start, g["top"].to_numpy(float), g["bot"].to_numpy(float),
                   g["kind"].to_numpy(np.int64))
        g["start"], g["touch_i"], g["ce_i"], g["full_i"] = start, f[:, 0], f[:, 1], f[:, 2]
        g["tf"] = tfn
        gaps_all.append(g)
        for A in AGES:
            k = np.searchsorted(t5, g["born_ns"].to_numpy() + A * 86400 * 10**9, side="left")
            alive = (k < len(t5) - 1) & ((g["ce_i"].to_numpy() < 0) | (g["ce_i"].to_numpy() > k))
            if not alive.any():
                continue
            gg = g[alive].reset_index(drop=True)
            kk = k[alive].astype(np.int64)
            p = c[kk]
            side = np.where(gg["kind"].to_numpy() < 0, 1, -1).astype(np.int64)  # bearish = above
            d = np.abs(gg["mid"].to_numpy(float) - p)
            row = pd.DataFrame({"market": name, "tf": tfn, "age": A, "kind": gg["kind"],
                                "born_ns": gg["born_ns"], "k": kk, "t_ns": t5[kk], "p": p,
                                "side": side, "d": d, "datr": d / datr[kk],
                                "size_atr": gg["size_atr"], "ce_i": gg["ce_i"],
                                "touch_i": gg["touch_i"], "full_i": gg["full_i"],
                                "touched_before": (gg["touch_i"].to_numpy() >= 0)
                                & (gg["touch_i"].to_numpy() <= kk)})
            # the race against the mirror at the same distance (1:1), and the other ratios
            for rr in RRS:
                o, r = _races(h, l, c, kk, p, side, d, d / rr, H)
                row[f"out_{rr:g}"] = o
                row[f"r_{rr:g}"] = r
                row[f"cost_{rr:g}"] = cost / (d / rr)
            # how soon the CE and the mirror were reached (in days, inf = not within the horizon)
            ce_days = np.where(gg["ce_i"].to_numpy() > kk,
                               (gg["ce_i"].to_numpy() - kk) / bars_day, np.inf)
            row["ce_days"] = ce_days
            mir = np.array([_first(h, l, kk[i] + 1, kk[i] + 1 + H, p[i] - side[i] * d[i],
                                   side[i] < 0) for i in range(len(kk))])
            row["mirror_days"] = np.where(mir >= 0, (mir - kk) / bars_day, np.inf)
            # THE DRIFT CONTROL: the same race (same side, the same distance in daily ATRs) begun
            # at random times 1-30 days before or after, with no gap involved. A trending market
            # wins races on its trend's side wherever they start; only a gap that beats ITS OWN
            # placebo is pulling price
            rng = np.random.default_rng(len(kk) + int(kk.sum() % 100003))
            for q in range(PLACEBOS):
                off = rng.integers(bars_day, 30 * bars_day, len(kk)) * rng.choice([-1, 1], len(kk))
                kq = np.clip(kk + off, 1, len(t5) - 2).astype(np.int64)
                dq = row["datr"].to_numpy() * datr[kq]
                good = np.isfinite(dq) & (dq > 0)
                dq = np.where(good, dq, 1.0)
                o, _ = _races(h, l, c, kq, c[kq], side, dq, dq, H)
                row[f"placebo_{q}"] = np.where(good, o, 0)
            rows.append(row)
    cp = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
    gaps = pd.concat(gaps_all, ignore_index=True) if gaps_all else pd.DataFrame()
    return {"checkpoints": cp, "gaps": gaps, "release": release_rows(name, m5, gaps, datr)}


def moments(events: pd.DataFrame) -> pd.DataFrame:
    """US high-impact release moments the official sources cover the whole span: time + the
    dollar's surprise sign (sum of the titles' sentiment: +1 good for the dollar)."""
    import experiments.nq_news_reversion as nr
    ev = events[(events["currency"] == "USD") & events["level"].isin(["high", "critical"])
                & events["time_q"].isin(["exact", "official", "typical"])
                & events["title"].isin(nr._official_titles())].copy()
    ev["t"] = pd.to_datetime(ev["t"], utc=True)
    ev = ev[(ev["t"] >= pd.Timestamp(START, tz="UTC")) & (ev["t"] < pd.Timestamp(END, tz="UTC"))]
    ev["s"] = ev["sentiment"].map({"better": 1.0, "worse": -1.0}).fillna(0.0)  # for the dollar
    g = ev.groupby("t")
    out = pd.DataFrame({"titles": g["title"].agg(lambda s: ", ".join(sorted(set(s)))),
                        "usd": g["s"].sum()}).reset_index()
    out["usd"] = np.sign(out["usd"])
    return out


def release_rows(name: str, m5: pd.DataFrame, gaps: pd.DataFrame, datr: np.ndarray,
                 min_age: int = 7) -> pd.DataFrame:
    """At each release (and, as the baseline, the same clock time 7 days before and after when no
    release is near): the nearest old gap above and below price within NEAR..FAR daily ATRs, and
    the 1:1 race toward it from 15 minutes after the release."""
    from quant.news import load_events
    if gaps.empty:
        return pd.DataFrame()
    mo = moments(load_events())
    t5 = m5["open_time"].astype("int64").to_numpy()
    h, l, c = (m5[k].to_numpy(float) for k in ("high", "low", "close"))
    rel_ns = mo["t"].astype("int64").to_numpy()
    week = 7 * 86400 * 10**9
    cand = [(int(ns), int(u), True) for ns, u in zip(rel_ns, mo["usd"])]
    for ns in rel_ns:                               # baseline: same clock time, a week away
        for b in (ns - week, ns + week):
            if np.min(np.abs(rel_ns - b)) > 12 * 3600 * 10**9:
                cand.append((int(b), 0, False))
    born = gaps["born_ns"].to_numpy()
    ce_i = gaps["ce_i"].to_numpy()
    mid = gaps["mid"].to_numpy(float)
    side_g = np.where(gaps["kind"].to_numpy() < 0, 1, -1)
    rows = []
    for ns, usd, is_rel in cand:
        k0 = int(np.searchsorted(t5, ns, side="left"))      # the candle the release falls in
        if k0 < 1 or k0 + 3 >= len(t5) or t5[k0] - ns > 15 * 60 * 10**9:
            continue                                          # market shut at that time
        k = k0 + 2                                            # 15 minutes after: its close
        pre, p = c[k0 - 1], c[k]
        a = datr[k]
        if not (a > 0):
            continue
        live = (born <= ns - min_age * 86400 * 10**9) & ((ce_i < 0) | (ce_i > k))
        for s in (1, -1):
            sel = np.where(live & (side_g == s))[0]
            if sel.size == 0:
                continue
            dist = np.abs(mid[sel] - p)
            j = sel[int(np.argmin(dist))]
            d = abs(mid[j] - p)
            if not (NEAR * a <= d <= FAR * a) or np.sign(mid[j] - p) != s:
                continue
            o, r = _races(h, l, c, np.array([k], np.int64), np.array([p]),
                          np.array([s], np.int64), np.array([d]), np.array([d]), 288)
            rows.append(dict(market=name, t_ns=ns, release=is_rel, usd=usd, tf=gaps["tf"].iat[j],
                             side=s, d=d, datr=d / a, move=np.sign(p - pre),
                             move_atr=(p - pre) / a, out=int(o[0]), r=float(r[0]),
                             cost=MARKETS[name]["cost"] / d))
    return pd.DataFrame(rows)


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE STUDY
# ═════════════════════════════════════════════════════════════════════════════════════════════
def run(markets: List[str] = None, verbose: bool = True) -> Dict[str, pd.DataFrame]:
    OUT.mkdir(parents=True, exist_ok=True)
    parts = {"checkpoints": [], "gaps": [], "release": []}
    for name in markets or list(MARKETS):
        t0 = time.perf_counter()
        m5 = load_5m(name)
        res = market_rows(name, m5)
        for k in parts:
            if not res[k].empty:
                res[k]["market"] = name
                parts[k].append(res[k])
        if verbose:
            print(f"  {name}: {len(m5):,} candles, {len(res['gaps']):,} gaps, "
                  f"{len(res['checkpoints']):,} old-gap rows, {len(res['release']):,} release rows "
                  f"in {time.perf_counter() - t0:.0f}s", flush=True)
    out = {k: pd.concat(v, ignore_index=True) for k, v in parts.items() if v}
    for k, v in out.items():
        v.to_parquet(OUT / f"{k}.parquet", index=False)
    return out


def load() -> Dict[str, pd.DataFrame]:
    return {k: pd.read_parquet(OUT / f"{k}.parquet") for k in ("checkpoints", "gaps", "release")}


def _half(ns: pd.Series) -> pd.Series:
    return np.where(ns < pd.Timestamp(SPLIT, tz="UTC").value, "train", "fwd")


def _p(x: pd.Series) -> str:
    n = len(x)
    if n == 0:
        return "-"
    m = x.mean()
    return f"{m:.3f} ±{1.96 * np.sqrt(m * (1 - m) / n):.3f}"


def magnet_table(cp: pd.DataFrame, rr: float = 1.0) -> pd.DataFrame:
    """P(gap first) in the race against the mirror, by timeframe and age: all distances, and the
    tradeable band NEAR..FAR daily ATRs; with R per trade toward the gap before and after costs."""
    d = cp.copy()
    d["half"] = _half(d["t_ns"])
    o = d[f"out_{rr:g}"]
    d["decided"] = o.isin([1, -1])
    d["gap_first"] = o == 1
    rows = {}
    for (tf, age), x in d.groupby(["tf", "age"]):
        for band, y in (("all", x), ("near", x[(x["datr"] >= NEAR) & (x["datr"] <= FAR)])):
            z = y[y["decided"]]
            pl = np.concatenate([y[f"placebo_{q}"].to_numpy() for q in range(PLACEBOS)])
            pl = pl[np.isin(pl, (1, -1))]
            rows[(tf, age, band)] = {
                "gaps": len(y), "decided": len(z),
                "P(gap first)": round(z["gap_first"].mean(), 3) if len(z) else np.nan,
                "placebo": round((pl == 1).mean(), 3) if len(pl) else np.nan,
                "train": round(z[z["half"] == "train"]["gap_first"].mean(), 3),
                "fwd": round(z[z["half"] == "fwd"]["gap_first"].mean(), 3),
                "bull (below)": round(z[z["kind"] > 0]["gap_first"].mean(), 3),
                "bear (above)": round(z[z["kind"] < 0]["gap_first"].mean(), 3),
                "R before costs": round(y[f"r_{rr:g}"].mean(), 3),
                "R after costs": round((y[f"r_{rr:g}"] - y[f"cost_{rr:g}"]).mean(), 3),
                "median d (daily ATR)": round(y["datr"].median(), 2)}
    t = pd.DataFrame(rows).T
    t.index.names = ["tf", "age (days)", "distance"]
    return t


def by_market(cp: pd.DataFrame, tf: str = "4h", age: int = 7, rr: float = 1.0) -> pd.DataFrame:
    """The same race per market and half, tradeable distances only."""
    d = cp[(cp["tf"] == tf) & (cp["age"] == age) & (cp["datr"] >= NEAR) & (cp["datr"] <= FAR)]
    d = d.assign(half=_half(d["t_ns"]))
    o = d[f"out_{rr:g}"]
    d = d.assign(decided=o.isin([1, -1]), gap_first=o == 1)
    rows = {}
    for mk, x in d.groupby("market"):
        z = x[x["decided"]]
        pl = np.concatenate([x[f"placebo_{q}"].to_numpy() for q in range(PLACEBOS)])
        pl = pl[np.isin(pl, (1, -1))]
        rows[mk] = {"gaps": len(x),
                    "P(gap first)": round(z["gap_first"].mean(), 3),
                    "placebo": round((pl == 1).mean(), 3) if len(pl) else np.nan,
                    "P(gap first) train": round(z[z["half"] == "train"]["gap_first"].mean(), 3),
                    "P(gap first) fwd": round(z[z["half"] == "fwd"]["gap_first"].mean(), 3),
                    "R/trade after costs": round((x[f"r_{rr:g}"] - x[f"cost_{rr:g}"]).mean(), 3)}
    return pd.DataFrame(rows).T


def reach_table(cp: pd.DataFrame, tf: str = "4h", age: int = 7) -> pd.DataFrame:
    """How often the CE and the mirror (same distance, other side) are reached within N days."""
    d = cp[(cp["tf"] == tf) & (cp["age"] == age)]
    rows = {}
    for lo, hi in ((0, 1), (1, 2), (2, 3), (3, 5), (5, 10), (10, np.inf)):
        x = d[(d["datr"] >= lo) & (d["datr"] < hi)]
        rows[f"{lo}-{hi} daily ATR"] = {
            "gaps": len(x),
            **{f"CE in {n}d": round((x["ce_days"] <= n).mean(), 3) for n in (1, 5, 20, 60)},
            **{f"mirror in {n}d": round((x["mirror_days"] <= n).mean(), 3) for n in (1, 5, 20, 60)}}
    return pd.DataFrame(rows).T


def catalyst_table(rel: pd.DataFrame) -> pd.DataFrame:
    """The 1:1 race from 15 minutes after each US release toward the nearest old gap: by whether
    the first 15 minutes moved toward it, and whether the surprise pointed at it; vs baseline."""
    d = rel.copy()
    d["half"] = _half(d["t_ns"])
    d["decided"] = d["out"].isin([1, -1])
    d["gap_first"] = d["out"] == 1
    usd_sign = d["market"].map({k: v["usd"] for k, v in MARKETS.items()})
    d["surprise_toward"] = np.sign(d["usd"] * usd_sign) == d["side"]
    d["surprise_away"] = np.sign(d["usd"] * usd_sign) == -d["side"]
    d["move_toward"] = d["move"] == d["side"]
    groups = {
        "baseline: same time, no release": d[~d["release"]],
        "release (any)": d[d["release"]],
        "release, first 15 min moved TOWARD the gap": d[d["release"] & d["move_toward"]],
        "release, first 15 min moved AWAY": d[d["release"] & ~d["move_toward"]],
        "release, surprise points TOWARD the gap": d[d["release"] & d["surprise_toward"]],
        "release, surprise points AWAY": d[d["release"] & d["surprise_away"]],
        "baseline, first 15 min moved TOWARD": d[~d["release"] & d["move_toward"]],
    }
    rows = {}
    for name, x in groups.items():
        z = x[x["decided"]]
        rows[name] = {"rows": len(x), "P(gap first)": round(z["gap_first"].mean(), 3),
                      "train": round(z[z["half"] == "train"]["gap_first"].mean(), 3),
                      "fwd": round(z[z["half"] == "fwd"]["gap_first"].mean(), 3),
                      "R after costs": round((x["r"] - x["cost"]).mean(), 3)}
    return pd.DataFrame(rows).T


def depth_table(cp: pd.DataFrame, tf: str = "4h", age: int = 7) -> pd.DataFrame:
    """Once price reaches a gap's near edge, how far in does it go? CE and full fill, given touch
    (gaps not touched before the checkpoint)."""
    d = cp[(cp["tf"] == tf) & (cp["age"] == age) & ~cp["touched_before"]]
    t = d[d["touch_i"] > d["k"]]
    return pd.DataFrame({"touched after": [len(t)],
                         "CE given touch": [round((t["ce_i"] >= 0).mean(), 3)],
                         "full given touch": [round((t["full_i"] >= 0).mean(), 3)],
                         "CE within 1 day of touch": [round(((t["ce_i"] >= 0)
                                                             & (t["ce_i"] - t["touch_i"] <= 288))
                                                            .mean(), 3)]})


if __name__ == "__main__":
    run()
