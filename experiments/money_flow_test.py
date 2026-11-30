"""
THE MONEY FLOW MAP'S IDEA, AS A BIAS AND AS A FILTER (2026-11-30)

The user: "also you can test whether this idea, contained in this app, helps us with our strategy,
bias, filtering" -- the Money Flow Map (a separate app, Desktop/Talal/Money Flow Map). Its read:
each market's move over a window in units of ITS OWN typical move for that window at that clock
time (its z, "sigma"); money "flowing" from a market sold (z <= -0.5) to one bought (z >= +0.5); and
a risk-on / risk-off score built from stocks vs bonds, fear, crypto, the dollar, gold and tech.

EVERYTHING BELOW WAS FIXED BEFORE ANY OF IT WAS MEASURED: the commit that adds this file runs
nothing on real prices (its tests use hand-built candles and, where the app is on this PC, the
app's own functions). The results come in a later commit, and any change is named there.

REBUILT FROM HISTORY (the app keeps 35 days), 5m candles 2019-01 .. 2026-11:
  the app's nodes: the S&P 500 (Dukascopy E_SandP-500), the Nasdaq 100 (E_NQ-100), US bonds
  (USTBOND.TR/USD, the T-bond future, for TLT), fear (VOL.IDX/USD, the VIX, for the UVXY perpetual),
  the dollar (DOLLAR.IDX/USD, the index, for its six-pair formula), BTC and ETH (Binance), gold.
  Not rebuildable: credit (HYG vs IEF, weight 0.10) and the stablecoin share (0.10), left out with
  the weights renormalised -- what the app itself does when an input is missing.
  z, the app's way (moneyflow/stats.py), from candles CLOSED by then:
    1H     log return over the last 60 minutes / sigma; sigma = the app's robust RMS, grouped by day,
           of the 1-hour returns ending at the same New York clock time +-0, 15, 30 minutes on the
           previous comparable days (20; crypto 10; within 34 days back); at least 30 of them.
    TODAY  log return since the last 17:00 New York roll / sigma; sigma = the robust RMS of the moves
           from each previous comparable day's roll to the same clock time (20; crypto 30), the
           window floored at one hour; at least 8 of them.
    robust RMS: a day more than twice the size of any other (in RMS) counts as the next largest.
    comparable day = every day for crypto; Monday to Friday otherwise (a session belongs to the day
    its 17:00 New York close ends, so Sunday evening is Monday). The app also drops NYSE holidays
    for the stock nodes: not here (a handful of days a year). No fallback estimators: a time
    without enough history has no z.
  The risk score at TODAY: the app's [risk] components, each clipped to +-4, their weighted mean S
  over those present, score = round(100 tanh(S / 1.5)); leaning risk-on >= 20, risk-off <= -20.

THE TESTS:
  1. DOES A FLOW CONTINUE?  At every hour's close where the market trades, its z (1H and TODAY)
     against its next 1 and 4 hours (log return / its 1H sigma). The rank correlation, against the
     same correlation with z shuffled WITHIN EACH NEW YORK TRADING DAY (500 times): a flow
     CONTINUES (or REVERSES) when the correlation is above the null's 97.5th (below its 2.5th)
     percentile in BOTH halves (train 2019-2022, forward 2023-2026). Markets: gold, silver, WTI,
     copper, BTC, ETH, the Nasdaq, the S&P 500, EURUSD, USDJPY.
  2. DOES THE RISK SCORE GIVE A BIAS?  The score at every hour's close against the next 1 and 4 hours
     of gold, BTC, the Nasdaq and USDJPY, with the same null and the same rule. Reported beside
     the sign a risk-on score "should" give (gold -, the rest +).
  3. AS A FILTER ON OUR STRATEGIES: the saved trades of experiments/news_effects.py's part D,
     entered 2019-01 .. 2026-11, each tagged at its entry with its market's z (TODAY) and the risk
     score, both at the last 5m close at or before the entry:
       M1 with the flow     keep a trade whose side x z >= +0.5 (bought into a bid, sold into an
                            offer: the app's arrow threshold)
       M2 against the flow  keep side x z <= -0.5
       M3 the risk agrees   gold: longs only in risk-off (score <= -20), shorts only in risk-on
                            (>= +20); BTC, the Nasdaq and USDJPY the other way round; trades in other
                            markets are not judged by M3 (they are left out of its table)
     A filter HELPS when kept - all > 0 in both halves, by more than it does to the strategy's own
     placebo in both, with at least 30 kept trades a half (news_effects.filter_table).
  The verdict: the idea helps if any of 1-3 passes; how many pass is set against chance (tests x
  0.5^2 for 1-2; the filter cells x 0.5^2 for 3).

Run:  python -m experiments.money_flow_test        (the 5m candles in the data cache)
"""
from __future__ import annotations

import sys
import time
import warnings
from pathlib import Path
from typing import Dict, Optional, Sequence

import numpy as np
import pandas as pd

from experiments import news_effects as NE

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "experiments" / "results" / "money_flow"
APP = ROOT.parent / "Money Flow Map"                 # the app, for the parity tests only

START, END, SPLIT = "2019-01-01", "2026-11-28", "2023-01-01"
NY = "America/New_York"
MIN_NS, BAR_NS, H_NS, DAY_NS = 60 * 10**9, 300 * 10**9, 3600 * 10**9, 86400 * 10**9
THETA = 0.5                                  # the app's arrow threshold, in sigma
LEAN = 20                                    # the app's "leaning" bound of the risk score
SHUFFLES = 500
HOUR_OFFSETS_MIN = (-30, -15, 0, 15, 30)     # stats.HOUR_OFFSETS
DAYS_1H = {"all": 10, "weekdays": 20}        # stats.SAME_CLOCK_DAYS_1H
DAYS_TODAY = {"all": 30, "weekdays": 20}     # stats.SAME_CLOCK_DAYS
MIN_1H, MIN_TODAY, MAX_BACK = 30, 8, 34
ONE_OFF = 2.0
HORIZONS = (1, 4)                            # hours ahead (tests 1-2)

# the app's nodes, rebuilt; `market` = one of experiments.news_effects.MARKETS
NODES = {
    "spx":   dict(src="dukascopy", symbol="US500", cal="weekdays"),
    "ndx":   dict(src="dukascopy", symbol="NAS100", cal="weekdays"),
    "bonds": dict(src="dukascopy", symbol="USTBOND.TR/USD", cal="weekdays"),
    "vix":   dict(src="dukascopy", symbol="VOL.IDX/USD", cal="weekdays"),
    "usd":   dict(src="dukascopy", symbol="DOLLAR.IDX/USD", cal="weekdays"),
    "btc":   dict(src="binance", symbol="BTCUSDT", cal="all"),
    "eth":   dict(src="binance", symbol="ETHUSDT", cal="all"),
    "gold":  dict(src="market", market="Gold", cal="weekdays"),
}
# the app's [risk] (moneyflow/default.toml) without credit and the stablecoin share
RISK = (("equities_vs_bonds", "spread", ("spx", "bonds"), 0.25),
        ("fear", "neg", ("vix",), 0.20),
        ("crypto", "mean", ("btc", "eth"), 0.15),
        ("dollar", "neg", ("usd",), 0.10),
        ("gold", "neg", ("gold",), 0.05),
        ("tech_leadership", "spread", ("ndx", "spx"), 0.05))
RISK_SCALE, RISK_CLIP = 1.5, 4.0
TEST_MARKETS = ("Gold", "Silver", "WTI", "Copper", "BTC", "ETH", "NAS100", "US500", "EURUSD",
                "USDJPY")
RISK_SIGN = {"Gold": -1, "BTC": 1, "NAS100": 1, "USDJPY": 1}     # what risk-on "should" do


# ═════════════════════════════════════════════════════════════════════════════════════════════
# CANDLES
# ═════════════════════════════════════════════════════════════════════════════════════════════
def frame(name: str) -> pd.DataFrame:
    """5m candles [open_time, close] of a node id, a test market or one of news_effects' markets."""
    if name in NODES and NODES[name]["src"] == "market":
        name = NODES[name]["market"]
    spec = NODES.get(name) or {"US500": NODES["spx"], "ETH": NODES["eth"],
                               "NAS100": NODES["ndx"]}.get(name)
    if spec is None or spec["src"] == "market":
        df = NE.load_5m(name, START, END)
    else:
        df = pd.read_parquet(NE._cache_file(spec["symbol"], spec["src"]),
                             columns=["open_time", "close"])
        df["open_time"] = pd.to_datetime(df["open_time"], utc=True)
        df = df.dropna().drop_duplicates("open_time").sort_values("open_time")
    t = df["open_time"]
    a = pd.Timestamp(START, tz="UTC") - pd.Timedelta(days=40)
    df = df[(t >= a) & (t < pd.Timestamp(END, tz="UTC"))]
    return df[["open_time", "close"]].reset_index(drop=True)


def calendar_of(name: str) -> str:
    return "all" if name in ("btc", "eth", "BTC", "ETH") else "weekdays"


class Series:
    """A market's closes as an as-of lookup: the close of the last candle ENDING at or before t."""

    def __init__(self, df: pd.DataFrame):
        self.end = df["open_time"].astype("int64").to_numpy() + BAR_NS
        self.c = df["close"].to_numpy(float)

    def at(self, t, max_back: int) -> np.ndarray:
        t = np.asarray(t, np.int64)
        j = np.searchsorted(self.end, t, "right") - 1
        jj = np.clip(j, 0, max(len(self.c) - 1, 0))
        ok = (j >= 0) & (t >= 0) & ((t - self.end[jj]) <= max_back * BAR_NS)
        return np.where(ok, self.c[jj], np.nan)

    def live(self, t0, t1) -> np.ndarray:
        """Some candle ends in (t0, t1]."""
        t0, t1 = np.asarray(t0, np.int64), np.asarray(t1, np.int64)
        return (np.searchsorted(self.end, t1, "right") - np.searchsorted(self.end, t0, "right")) > 0


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE APP'S CLOCK AND ITS SIGMA
# ═════════════════════════════════════════════════════════════════════════════════════════════
def same_clock_before(T, n: int, zone: str = NY) -> np.ndarray:
    """The same New York clock time n days before each T (ns; -1 where it does not exist)."""
    T = np.asarray(T, np.int64)
    loc = pd.DatetimeIndex(pd.to_datetime(T, utc=True)).tz_convert(zone).tz_localize(None)
    back = (loc - pd.Timedelta(days=n)).tz_localize(zone, ambiguous="NaT", nonexistent="NaT")
    v = back.tz_convert("UTC").asi8.copy()
    v[back.isna()] = -1
    return v


def trading_day_ok(cal: str, t) -> np.ndarray:
    """The session t lies in belongs to a comparable day: every day for crypto, else Monday to
    Friday, a session being named by the 17:00 New York close that ends it."""
    t = np.asarray(t, np.int64)
    if cal == "all":
        return t >= 0
    loc = pd.DatetimeIndex(pd.to_datetime(np.where(t >= 0, t, 0), utc=True)).tz_convert(NY)
    day = (loc + pd.Timedelta(hours=7)).dayofweek          # 17:00 -> the next day's 00:00
    return (t >= 0) & (np.asarray(day) < 5)


def last_roll(T) -> np.ndarray:
    """The most recent 17:00 New York at or before each T."""
    T = np.asarray(T, np.int64)
    loc = pd.DatetimeIndex(pd.to_datetime(T, utc=True)).tz_convert(NY)
    d = loc.tz_localize(None).normalize() + pd.Timedelta(hours=17)
    d = d.where(loc.tz_localize(None) >= d, d - pd.Timedelta(days=1))
    return d.tz_localize(NY, ambiguous="NaT", nonexistent="NaT").tz_convert("UTC").asi8


def roll_before(roll, n: int) -> np.ndarray:
    return same_clock_before(roll, n)


def robust_rms_rows(ms: np.ndarray, cnt: np.ndarray) -> np.ndarray:
    """The app's robust_rms, row by row: ms = each day's mean square (NaN = no day), cnt = its
    count of returns. With 5+ days, one more than ONE_OFF times any other's RMS counts as the next."""
    ms = ms.copy()
    valid = np.isfinite(ms)
    k = valid.sum(1)
    srt = np.sort(np.where(valid, ms, -np.inf), axis=1)[:, ::-1]
    top, second = srt[:, 0], srt[:, 1] if ms.shape[1] > 1 else np.full(len(ms), -np.inf)
    cap = (k >= 5) & (second > 0) & (top > ONE_OFF ** 2 * second)
    for r in np.flatnonzero(cap):
        i = int(np.nanargmax(ms[r]))
        ms[r, i] = second[r]
    w = np.where(valid, cnt, 0.0)
    num = np.nansum(np.where(valid, ms * w, 0.0), axis=1)
    den = w.sum(1)
    with np.errstate(all="ignore"):
        return np.where(den > 0, np.sqrt(num / den), np.nan)


def _first_comparable(T: np.ndarray, cal: str, days: int, span_ns: int, shift_ns: int = 0):
    """[n, MAX_BACK] times on the same New York clock 1..MAX_BACK days before (minus span/2 for
    the comparable-day test) and a mask keeping the first `days` comparable ones in each row."""
    cand = np.stack([same_clock_before(T, n) for n in range(1, MAX_BACK + 1)], axis=1)
    ok = (cand >= 0) & trading_day_ok(cal, (cand - span_ns // 2 + shift_ns).ravel()) \
        .reshape(cand.shape)
    ok &= np.cumsum(ok, axis=1) <= days
    return cand, ok


def z_1h(s: Series, T, cal: str) -> np.ndarray:
    """The app's 1H z at each T."""
    T = np.asarray(T, np.int64)
    now = np.log(s.at(T, 2) / s.at(T - H_NS, 2))
    cand, ok = _first_comparable(T, cal, DAYS_1H[cal], H_NS)
    sq, cnt = np.zeros(cand.shape), np.zeros(cand.shape)
    for off in HOUR_OFFSETS_MIN:
        t1 = cand + off * MIN_NS
        t0 = t1 - H_NS
        r = np.log(s.at(t1.ravel(), 2) / s.at(t0.ravel(), 2)).reshape(cand.shape)
        good = ok & np.isfinite(r) & s.live(t0.ravel(), t1.ravel()).reshape(cand.shape)
        sq += np.where(good, r * r, 0.0)
        cnt += good
    with np.errstate(all="ignore"):
        ms = np.where(cnt > 0, sq / cnt, np.nan)
    sig = robust_rms_rows(ms, cnt)
    sig[cnt.sum(1) < MIN_1H] = np.nan
    with np.errstate(all="ignore"):
        return np.where(sig > 0, now / sig, np.nan), sig


def z_today(s: Series, T, cal: str) -> np.ndarray:
    """The app's TODAY z at each T."""
    T = np.asarray(T, np.int64)
    roll = last_roll(T)
    off = np.maximum(T - roll, H_NS)
    now = np.log(s.at(T, 24) / s.at(roll, 24))
    days = DAYS_TODAY[cal]
    vals = np.full((len(T), MAX_BACK), np.nan)
    for n in range(1, MAX_BACK + 1):
        r0 = roll_before(roll, n)
        good = (r0 >= 0) & trading_day_ok(cal, r0 + 1)
        t1 = r0 + off
        good &= s.live(r0, t1 + BAR_NS)
        v = np.log(s.at(t1, 24) / s.at(r0, 24))
        vals[:, n - 1] = np.where(good & np.isfinite(v), v, np.nan)
    keep = np.isfinite(vals) & (np.cumsum(np.isfinite(vals), axis=1) <= days)
    ms = np.where(keep, vals ** 2, np.nan)
    sig = robust_rms_rows(ms, keep.astype(float))
    sig[keep.sum(1) < MIN_TODAY] = np.nan
    with np.errstate(all="ignore"):
        return np.where(sig > 0, now / sig, np.nan)


def risk_score(z: Dict[str, np.ndarray]) -> np.ndarray:
    """The app's risk_composite on arrays: components clipped, weighted mean over those present,
    100 tanh(S / 1.5) rounded; NaN where none is present."""
    n = len(next(iter(z.values())))
    acc, used = np.zeros(n), np.zeros(n)
    for _, kind, inp, w in RISK:
        if kind == "mean":
            vs = np.stack([z[i] for i in inp])
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                v = np.nanmean(vs, axis=0)
        elif kind == "spread":
            v = z[inp[0]] - z[inp[1]]
        elif kind == "neg":
            v = -z[inp[0]]
        else:
            v = z[inp[0]]
        ok = np.isfinite(v)
        acc += np.where(ok, w * np.clip(v, -RISK_CLIP, RISK_CLIP), 0.0)
        used += np.where(ok, w, 0.0)
    with np.errstate(all="ignore"):
        s = np.where(used > 0, acc / used, np.nan)
    return np.where(np.isfinite(s), np.round(100.0 * np.tanh(s / RISK_SCALE)), np.nan)


# ═════════════════════════════════════════════════════════════════════════════════════════════
# TESTS 1 AND 2: CONTINUATION AND BIAS
# ═════════════════════════════════════════════════════════════════════════════════════════════
def hours_of(s: Series) -> np.ndarray:
    """Every whole hour (UTC) at which a candle ends exactly: the market trades then."""
    e = s.end
    return e[(e % H_NS) == 0]


def ny_day(T) -> np.ndarray:
    loc = pd.DatetimeIndex(pd.to_datetime(np.asarray(T, np.int64), utc=True)).tz_convert(NY)
    return np.asarray((loc + pd.Timedelta(hours=7)).normalize().tz_localize(None).asi8)


def forward(s: Series, T, h: int, sig: np.ndarray) -> np.ndarray:
    with np.errstate(all="ignore"):
        return np.log(s.at(np.asarray(T) + h * H_NS, 2) / s.at(T, 2)) / sig


def _ranks_within(x: np.ndarray) -> np.ndarray:
    return pd.Series(x).rank().to_numpy()


def shuffled_null(x: np.ndarray, y: np.ndarray, day: np.ndarray, n: int = SHUFFLES,
                  seed: int = 0) -> np.ndarray:
    """The rank correlation of y with x shuffled within each day, n times."""
    rng = np.random.default_rng(seed)
    rx, ry = _ranks_within(x), _ranks_within(y)
    rx, ry = rx - rx.mean(), ry - ry.mean()
    d = np.sqrt((rx ** 2).sum() * (ry ** 2).sum())
    base = np.argsort(day, kind="stable")      # every position, grouped by day
    out = np.empty(n)
    perm = np.empty_like(rx)
    for k in range(n):
        o = np.lexsort((rng.random(len(day)), day))   # grouped by day, random within it
        perm[base] = rx[o]                     # each position gets a value of its own day
        out[k] = (perm * ry).sum() / d if d > 0 else np.nan
    return out


def judge(x: np.ndarray, y: np.ndarray, day: np.ndarray, half: np.ndarray, seed: int = 0) -> dict:
    """Tests 1-2's rule: beyond the within-day null's 2.5/97.5 percentiles in both halves, the
    same way."""
    out, signs = {}, []
    for hf in ("train", "fwd"):
        k = (half == hf) & np.isfinite(x) & np.isfinite(y)
        out[f"n {hf}"] = int(k.sum())
        if k.sum() < 50:
            out[f"corr {hf}"] = np.nan
            signs.append(0)
            continue
        rho = NE.spearman(x[k], y[k])
        null = shuffled_null(x[k], y[k], day[k], seed=seed)
        lo, hi = np.nanpercentile(null, [2.5, 97.5])
        out[f"corr {hf}"] = round(rho, 4)
        out[f"null {hf}"] = f"{lo:+.4f}..{hi:+.4f}"
        signs.append(1 if rho > hi else -1 if rho < lo else 0)
    out["verdict"] = ("continues" if signs == [1, 1] else "reverses" if signs == [-1, -1]
                      else "nothing")
    return out


# ── ADDED AFTER THE RUN (2026-11-30): the within-day null is biased for these scores ──────────
# A shuffled pair can join a forward hour to a LATER z of the same day, and that z already holds
# the forward hour (TODAY sums the day so far; 1H at t+1h IS the forward hour). So the null sits at
# +0.02..+0.24 and every real correlation "reverses" against it -- all 40 cells of test 1. This
# null shuffles z among the SAME clock hour of OTHER days: no pair can share a window.
def other_day_null(x: np.ndarray, y: np.ndarray, T: np.ndarray, n: int = 200,
                   seed: int = 0) -> np.ndarray:
    """The rank correlation of y with x shuffled among the same UTC clock hour of other days."""
    rng = np.random.default_rng(seed)
    rx, ry = _ranks_within(x), _ranks_within(y)
    rx, ry = rx - rx.mean(), ry - ry.mean()
    d = np.sqrt((rx ** 2).sum() * (ry ** 2).sum())
    hour = (np.asarray(T, np.int64) // H_NS) % 24
    base = np.argsort(hour, kind="stable")
    out = np.empty(n)
    perm = np.empty_like(rx)
    for k in range(n):
        o = np.lexsort((rng.random(len(hour)), hour))
        perm[base] = rx[o]
        out[k] = (perm * ry).sum() / d if d > 0 else np.nan
    return out


def judge_clean(x, y, T, half) -> dict:
    """Test 1-2's rule against the other-day null."""
    out, signs = {}, []
    for hf in ("train", "fwd"):
        k = (half == hf) & np.isfinite(x) & np.isfinite(y)
        if k.sum() < 50:
            out[f"corr {hf}"] = np.nan
            signs.append(0)
            continue
        rho = NE.spearman(x[k], y[k])
        lo, hi = np.nanpercentile(other_day_null(x[k], y[k], T[k]), [2.5, 97.5])
        out[f"corr {hf}"] = round(rho, 4)
        out[f"null {hf}"] = f"{lo:+.4f}..{hi:+.4f}"
        signs.append(1 if rho > hi else -1 if rho < lo else 0)
    out["verdict"] = ("continues" if signs == [1, 1] else "reverses" if signs == [-1, -1]
                      else "nothing")
    return out


def fade_table(markets=("Gold", "Silver", "BTC", "ETH", "EURUSD", "USDJPY", "NAS100")
               ) -> pd.DataFrame:
    """Trading the one-hour reversal: after an hour of |1H z| >= 2 or 3, against it for the next
    hour, at each market's usual cost (news_effects' costs; ETH 3 bp)."""
    split = pd.Timestamp(SPLIT, tz="UTC").value
    rows = []
    for m in markets:
        s = Series(frame(m))
        T = hours_of(s)
        T = T[T >= pd.Timestamp(START, tz="UTC").value]
        z1, _ = z_1h(s, T, calendar_of(m))
        p0, p1 = s.at(T, 2), s.at(T + H_NS, 2)
        ret = np.log(p1 / p0)
        cost = (NE.cost_of(m, p0) / p0) if m in NE.MARKETS else np.full(len(p0), 3e-4)
        for thr in (2.0, 3.0):
            k = np.isfinite(z1) & (np.abs(z1) >= thr) & np.isfinite(ret)
            g = -np.sign(z1[k]) * ret[k]
            net = g - cost[k]
            fw = T[k] >= split
            for name, sel in (("train", ~fw), ("fwd", fw)):
                if sel.sum() < 20:
                    continue
                rows.append({"market": m, "|z| >=": thr, "half": name, "trades": int(sel.sum()),
                             "before costs bp": round(1e4 * float(g[sel].mean()), 2),
                             "after costs bp": round(1e4 * float(net[sel].mean()), 2)})
    return pd.DataFrame(rows)


def clean_check(verbose: bool = True) -> None:
    """Tests 1 and 2 again against the other-day null, and the fade table."""
    board = Board()
    split = pd.Timestamp(SPLIT, tz="UTC").value
    rows1, rows2 = [], []
    for m in TEST_MARKETS:
        s = Series(frame(m))
        T = hours_of(s)
        T = T[(T >= pd.Timestamp(START, tz="UTC").value)]
        cal = calendar_of(m)
        z1, sig = z_1h(s, T, cal)
        zt = z_today(s, T, cal)
        half = np.where(T < split, "train", "fwd")
        rk = board.risk(T) if m in RISK_SIGN else None
        for h in HORIZONS:
            f = forward(s, T, h, sig)
            for name, z in (("1H", z1), ("TODAY", zt)):
                rows1.append({"market": m, "z": name, "ahead h": h, **judge_clean(z, f, T, half)})
            if rk is not None:
                rows2.append({"market": m, "ahead h": h, "risk-on should": RISK_SIGN[m],
                              **judge_clean(rk, f, T, half)})
    pd.DataFrame(rows1).to_csv(OUT / "test1_other_day_null.csv", index=False)
    pd.DataFrame(rows2).to_csv(OUT / "test2_other_day_null.csv", index=False)
    fade_table().to_csv(OUT / "fade_one_hour.csv", index=False)
    if verbose:
        for f in ("test1_other_day_null", "test2_other_day_null", "fade_one_hour"):
            table = pd.read_csv(OUT / f"{f}.csv").to_string()
            print("\n== " + f + "\n" + table)


# ═════════════════════════════════════════════════════════════════════════════════════════════
# TEST 3: AS A FILTER
# ═════════════════════════════════════════════════════════════════════════════════════════════
def _m3(d: pd.DataFrame) -> pd.Series:
    sign = d["market"].map(RISK_SIGN)
    want = sign * d["side"]                     # +1: the trade wants risk-on, -1 risk-off
    return ((want > 0) & (d["risk"] >= LEAN)) | ((want < 0) & (d["risk"] <= -LEAN))


FILTERS = {
    "M1 with the flow": lambda d: d["side"] * d["z_today"] >= THETA,
    "M2 against the flow": lambda d: d["side"] * d["z_today"] <= -THETA,
    "M3 the risk agrees": _m3,
}


class Board:
    """Every node's TODAY z and the risk score at any times (built once from the candles)."""

    def __init__(self, frames: Optional[Dict[str, pd.DataFrame]] = None):
        self.series = {k: Series(frames[k] if frames else frame(k)) for k in NODES}

    def z(self, T) -> Dict[str, np.ndarray]:
        T = np.asarray(T, np.int64)
        out = {}
        for k, s in self.series.items():
            zt = z_today(s, T, NODES[k]["cal"])
            shut = ~s.live(last_roll(T), T)          # shut the whole window: no move, no z
            out[k] = np.where(shut, np.nan, zt)
        return out

    def risk(self, T) -> np.ndarray:
        return risk_score(self.z(T))


def tag_flow(tr: pd.DataFrame, board: Board, frames: Dict[str, pd.DataFrame]) -> pd.DataFrame:
    """z_today of the trade's own market and the risk score, at the last 5m close at or before
    its entry."""
    T = NE.floor5(tr["t_in"].to_numpy(np.int64))
    out = tr.assign(z_today=np.nan, risk=board.risk(T))
    for m, idx in out.groupby("market").groups.items():
        if m not in frames:
            continue
        s = Series(frames[m])
        out.loc[idx, "z_today"] = z_today(s, T[out.index.get_indexer(idx)], calendar_of(m))
    return out


def filter_tables(tr: pd.DataFrame) -> pd.DataFrame:
    m12 = NE.filter_table(tr, {k: FILTERS[k] for k in ("M1 with the flow",
                                                        "M2 against the flow")})
    m3 = NE.filter_table(tr[tr["market"].isin(list(RISK_SIGN))],
                         {"M3 the risk agrees": FILTERS["M3 the risk agrees"]})
    return pd.concat([m12, m3], ignore_index=True)


# ═════════════════════════════════════════════════════════════════════════════════════════════
# RUNNING IT
# ═════════════════════════════════════════════════════════════════════════════════════════════
def run(verbose: bool = True) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    board = Board()
    split = pd.Timestamp(SPLIT, tz="UTC").value
    rows1, rows2 = [], []
    risk_T = None
    for m in TEST_MARKETS:
        s = Series(frame(m))
        T = hours_of(s)
        T = T[(T >= pd.Timestamp(START, tz="UTC").value)]
        cal = calendar_of(m)
        z1, sig = z_1h(s, T, cal)
        zt = z_today(s, T, cal)
        half = np.where(T < split, "train", "fwd")
        day = ny_day(T)
        for h in HORIZONS:
            f = forward(s, T, h, sig)
            for name, z in (("1H", z1), ("TODAY", zt)):
                rows1.append({"market": m, "z": name, "ahead h": h,
                              **judge(z, f, day, half, seed=h)})
            if m in RISK_SIGN:
                rk = board.risk(T)
                rows2.append({"market": m, "ahead h": h, "risk-on should": RISK_SIGN[m],
                              **judge(rk, f, day, half, seed=h)})
        if verbose:
            print(f"  {m}: {len(T):,} hours ({time.perf_counter() - t0:.0f} s)", flush=True)
    pd.DataFrame(rows1).to_csv(OUT / "test1_continuation.csv", index=False)
    pd.DataFrame(rows2).to_csv(OUT / "test2_risk_bias.csv", index=False)
    st = NE.strategy_trades(window=(START, END))
    frames = {}
    for m in st["market"].unique():
        try:
            frames[m] = frame(m)
        except FileNotFoundError:
            pass
    st = NE.with_halves(tag_flow(st, board, frames))
    st.to_parquet(OUT / "strategies.parquet", index=False)
    filter_tables(st).to_csv(OUT / "test3_filters.csv", index=False)
    if verbose:
        report()


def report() -> None:
    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.max_rows", 300):
        for f in ("test1_continuation", "test2_risk_bias", "test3_filters"):
            p = OUT / f"{f}.csv"
            if p.exists():
                print(f"\n== {f}\n{pd.read_csv(p).to_string()}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "report":
        report()
    elif len(sys.argv) > 1 and sys.argv[1] == "clean":
        clean_check()
    else:
        run()
