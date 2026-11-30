"""
LONG-HORIZON BIAS -- do the news and the money flow say which way a market goes over the next WEEK
(not the next minutes), and does that make a filter for the gold round-number trade? (2026-12-01)

The user (30 Nov): "so news is not accurate info or it doesnt help with our style of trading? im
thinking both, long and short term to form trade biases" -- and the same of the Money Flow Map.
Everything measured so far looked 5 minutes to 4 hours ahead: news is priced within a minute, and an
unusual hour gives a little back. Days to weeks is a different question, and a better-founded one:
a run of strong US data can keep the dollar firm for weeks, and the "money keeps flowing" idea at a
long horizon is time-series momentum (a market up over the past months tends to keep rising),
studied for decades across many markets, weaker since about 2010.

WEEKS: Sunday 22:00 UTC to Sunday 22:00 UTC (the FX week; BTC on the same grid), built from hourly
candles (experiments/htf_break_study.weekly). A week's return = log(its last close / the previous
week's last close). Everything a signal uses is known at the week's START.
MARKETS: gold and ten currency pairs from 2005 (data/<pair>_1h), silver (2014-07), copper (2012),
WTI (2011-11), platinum (2021-11), BTC (2017-08, the cache), the S&P 500 (2012, data/us500_1h); all
to 22 Nov 2026.

EVERYTHING BELOW WAS FIXED BEFORE ANY OF IT WAS MEASURED.
  THE TRADE every signal is judged by: each week, long or short each market by the signal's sign,
    sized to equal risk (1 / the standard deviation of its last 26 weekly returns), held one week;
    the portfolio's weekly result = the average over the markets with a signal, in units of risk.
    Costs: each change of position pays half a round trip on what is traded (FX pairs 0.8-2.5 pips
    as htf_break_study, gold 2 bp, BTC 5, silver 8, copper 10, WTI 6, platinum 20, S&P 500 1 bp).
  A. THE TREND (the money flow's long view): the sign of the market's own return over the L weeks
     before. JUDGED: L = 4 (the Money Flow Map's monthly view) and L = 52 (the classic 12 months).
     Reported: L = 1, 13, 26.
  B. THE NEWS SURPRISE SCORE: per currency, every medium-or-higher release's surprise, signed for
     the currency (surprise_z x its "good for the currency" direction, quant.news), summed with a
     half-life of 4 weeks (JUDGED; 1 and 12 weeks reported). A pair's score = its base currency's
     minus its quote's; a market priced in dollars (gold, silver, copper, WTI, platinum, BTC, the
     S&P 500) = minus the dollar's (the news study found strong US data moves them down in the
     first minutes: gold, silver, the Nasdaq). Releases with forecasts end in Apr 2025, so B runs
     2007-01 to 2025-04.
  PASS, per judged signal (A4, A52, B4w), ALL of:
     1. the portfolio's weekly result after costs has a Newey-West t (4 lags) >= 2;
     2. it is positive in both halves (before / from 1 Jan 2016);
     3. its t beats 95% of 200 PLACEBOS: the same signals moved a random 52+ weeks (circularly,
        the same shift for every market), so each keeps its own statistics and loses its timing.
     By luck alone ~1 in 40 signals passes test 1; three are judged.
  C. AS A FILTER on the gold round-number trade (the run past, 0.15 beyond, 0.3 back, the candle
     path; round levels; R after the $0.20 cost; the saved trades of round_numbers_1m): keep a
     trade only when its direction agrees with the signal on gold that week. ADOPT a filter if
     its speed score (trades x mean^2 / variance) beats the unfiltered trade's in BOTH halves of
     the old years (2006-24, split at their own median) AND in 2024-26. Judged for A4, A52 and B4w
     (B only to Apr 2025: the old years' halves and 2024-26 up to then).
  REPORTED, NOT JUDGED: each market's own result, the other L and half-lives, the rank correlation
    of each signal with the next week's return.

RESULT (docs/WHAT_WORKS.md, "LONG-HORIZON BIAS FROM THE NEWS AND THE TREND"): all three judged
signals FAIL. Trend 4 weeks t 0.43 (+0.027 before 2016, -0.014 from it), trend 52 weeks t 0.87
(+0.025 / +0.002), news 4-week half-life t 0.62 (+0.022 / +0.002), each below its placebos' 95th
(1.66-1.80). Reported: the 1-week trend REVERSES (t -2.21, both halves); the 12-week news score
t 2.29 in both halves -- a lead, one of five reported variants, placebos not run. No filter adopted
on the gold trade (4 weeks helped 2024-26, +0.144R vs +0.086R, and hurt the old second half).

    python -m experiments.long_bias           (~2 min)
    L = LongBias(); L.signals() / .markets(name) / .filters()
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, Optional

import numpy as np
import pandas as pd

from experiments import htf_break_study as HB
from experiments import round_numbers_more as M

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "experiments" / "results" / "long_bias"
END = HB.END                                     # 2026-11-22
SPLIT = "2016-01-01"
NEWS_END = "2025-05-01"                          # releases with forecasts end in Apr 2025
VOL_WEEKS = 26
TREND_L = (4, 52)                                # judged
TREND_REPORTED = (1, 13, 26)
HALF_LIFE = 4                                    # weeks, judged
HALF_LIVES_REPORTED = (1, 12)
NW_LAGS = 4
PLACEBOS, MIN_SHIFT = 200, 52
MEDIUM = 2                                       # quant.news rank of "medium"
FX = ("EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCHF", "NZDUSD", "EURJPY", "GBPJPY",
      "EURGBP")
DOLLAR_PRICED = {"Gold": 2.0, "Silver": 8.0, "Copper": 10.0, "WTI": 6.0, "Platinum": 20.0,
                 "BTC": 5.0, "US500": 1.0}       # round trip, basis points
HOURLY = {"Silver": "data/xagusd_1h", "Copper": "data/copper_1h", "WTI": "data/wti_1h",
          "Platinum": "data/xptusd_1h", "US500": "data/us500_1h"}
MARKETS = ("Gold",) + FX + ("Silver", "Copper", "WTI", "Platinum", "BTC", "US500")


# ═════════════════════════════════════════════════════════════════════════════════════════════
# WEEKS
# ═════════════════════════════════════════════════════════════════════════════════════════════
def hourly(name: str) -> pd.DataFrame:
    if name in HOURLY:
        df = M._hourly(HOURLY[name])
    elif name == "BTC":
        df = pd.read_parquet(ROOT / "data" / "binance_spot_BTCUSDT_1h.parquet",
                             columns=["open_time", "open", "high", "low", "close"])
        df["open_time"] = pd.to_datetime(df["open_time"], utc=True)
        df = df.drop_duplicates("open_time").sort_values("open_time").reset_index(drop=True)
    else:
        df = HB.load_1h(name)
    return df[df["open_time"] < pd.Timestamp(END, tz="UTC")].reset_index(drop=True)


def week_frame(h: pd.DataFrame) -> pd.DataFrame:
    """One row per week (Sunday 22:00 UTC): close, the week's log return, the risk known at its
    start (sd of the 26 weekly returns before it), and the trailing returns (known at its start)."""
    w = HB.weekly(h, "any")[["open_time", "close"]].set_index("open_time")
    w = w[w["close"] > 0]
    w["ret"] = np.log(w["close"]).diff()
    w["vol"] = w["ret"].rolling(VOL_WEEKS, min_periods=VOL_WEEKS).std().shift(1)
    for L in TREND_L + TREND_REPORTED:
        w[f"trend{L}"] = w["ret"].rolling(L, min_periods=L).sum().shift(1)
    return w


def cost_frac(name: str, price: np.ndarray) -> np.ndarray:
    """One round trip as a share of the price."""
    if name in DOLLAR_PRICED:
        return np.full(len(price), DOLLAR_PRICED[name] * 1e-4)
    return HB.cost_of(name, np.asarray(price, float)) / np.asarray(price, float)


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE NEWS SURPRISE SCORE
# ═════════════════════════════════════════════════════════════════════════════════════════════
def legs(name: str):
    return (name[:3], name[3:]) if name in FX else (None, "USD")


def currency_scores(ev: pd.DataFrame, weeks: pd.DatetimeIndex, half_life: float) -> pd.DataFrame:
    """Per currency, at each week's start: the sum of its medium+ releases' signed surprises
    (zc) released BEFORE that moment, each halved every `half_life` weeks."""
    ev = ev[(ev["rank"] >= MEDIUM) & np.isfinite(ev["zc"].astype(float))]
    t_w = weeks.asi8
    out = {}
    lam = np.log(2.0) / (half_life * 7 * 86400 * 10**9)
    for cur, x in ev.groupby("currency"):
        T = x["T"].to_numpy(np.int64)
        z = x["zc"].to_numpy(float)
        o = np.argsort(T)
        T, z = T[o], z[o]
        s = np.zeros(len(t_w))
        acc, last, j = 0.0, None, 0
        for i, t in enumerate(t_w):
            if last is not None:
                acc *= np.exp(-lam * (t - last))
            while j < len(T) and T[j] < t:
                acc += z[j] * np.exp(-lam * (t - T[j]))
                j += 1
            s[i], last = acc, t
        out[cur] = s
    return pd.DataFrame(out, index=weeks)


def market_score(name: str, scores: pd.DataFrame) -> pd.Series:
    base, quote = legs(name)
    q = scores[quote] if quote in scores else pd.Series(0.0, index=scores.index)
    if base is None:
        return -q
    b = scores[base] if base in scores else pd.Series(0.0, index=scores.index)
    return b - q


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE TRADE AND ITS TESTS
# ═════════════════════════════════════════════════════════════════════════════════════════════
def market_pnl(w: pd.DataFrame, signal: pd.Series, name: str) -> pd.DataFrame:
    """One market: each week, sign(signal) x the week's return over its risk, minus the cost of
    changing position (half a round trip on the change, in risk units)."""
    s = np.sign(signal.reindex(w.index)).fillna(0.0)
    ok = w["vol"].gt(0) & np.isfinite(w["ret"]) & s.ne(0)
    pos = np.where(ok, s / w["vol"], 0.0)                     # in units of the price per risk
    prev = np.r_[0.0, pos[:-1]]
    cost = np.abs(pos - prev) * cost_frac(name, w["close"].to_numpy(float)) / 2.0
    pnl = np.where(ok, s * w["ret"] / w["vol"], np.nan) - np.where(ok, cost, 0.0)
    return pd.DataFrame({"pnl": pnl, "active": ok.to_numpy()}, index=w.index)


def portfolio(per_market: Dict[str, pd.DataFrame]) -> pd.Series:
    """Each week: the average over the markets with a signal."""
    m = pd.DataFrame({k: v["pnl"] for k, v in per_market.items()})
    return m.mean(axis=1, skipna=True).dropna()


def nw_t(x: np.ndarray, lags: int = NW_LAGS) -> float:
    """Mean over its Newey-West standard error."""
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    n = len(x)
    if n < 10:
        return np.nan
    e = x - x.mean()
    v = e @ e / n
    for k in range(1, lags + 1):
        v += 2 * (1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / n
    return float(x.mean() / np.sqrt(v / n)) if v > 0 else np.nan


def shifted(signals: Dict[str, pd.Series], k: int, index: pd.DatetimeIndex) -> Dict[str, pd.Series]:
    """Every market's signal moved k weeks along the common calendar, circularly."""
    return {n: pd.Series(np.roll(s.reindex(index).to_numpy(float), k), index=index)
            for n, s in signals.items()}


def judge(weeks: Dict[str, pd.DataFrame], signals: Dict[str, pd.Series], start=None, end=None,
          placebos: int = PLACEBOS, seed: int = 0) -> dict:
    """The three pre-registered tests for one signal, and what is reported beside them."""
    lo = pd.Timestamp(start, tz="UTC") if start else None
    hi = pd.Timestamp(end, tz="UTC") if end else None

    def run(sig):
        p = portfolio({n: market_pnl(weeks[n], sig[n], n) for n in sig})
        if lo is not None:
            p = p[p.index >= lo]
        if hi is not None:
            p = p[p.index < hi]
        return p

    p = run(signals)
    t = nw_t(p.to_numpy())
    sp = pd.Timestamp(SPLIT, tz="UTC")
    a, b = p[p.index < sp], p[p.index >= sp]
    index = pd.DatetimeIndex(sorted(set().union(*[set(w.index) for w in weeks.values()])))
    rng = np.random.default_rng(seed)
    n = len(index)
    pt = [nw_t(run(shifted(signals, int(rng.integers(MIN_SHIFT, n - MIN_SHIFT)), index)).to_numpy())
          for _ in range(placebos)]
    q95 = float(np.nanpercentile(pt, 95)) if placebos else np.nan
    out = {"weeks": len(p), "mean a week (risk units)": round(float(p.mean()), 4),
           "a year (x52)": round(float(p.mean() * 52), 3),
           "Sharpe a year": round(float(p.mean() / p.std() * np.sqrt(52)), 2) if p.std() > 0 else np.nan,
           "NW t": round(t, 2), "before 2016": round(float(a.mean()), 4) if len(a) else np.nan,
           "from 2016": round(float(b.mean()), 4) if len(b) else np.nan,
           "placebo t, 95th": round(q95, 2)}
    out["1. t >= 2"] = bool(t >= 2)
    out["2. both halves > 0"] = bool(len(a) and len(b) and a.mean() > 0 and b.mean() > 0)
    out["3. beats 95% of placebos"] = bool(t > q95) if placebos else False
    out["PASS"] = out["1. t >= 2"] and out["2. both halves > 0"] and out["3. beats 95% of placebos"]
    return out


# ═════════════════════════════════════════════════════════════════════════════════════════════
# C. AS A FILTER ON THE GOLD ROUND-NUMBER TRADE
# ═════════════════════════════════════════════════════════════════════════════════════════════
def gold_trades() -> pd.DataFrame:
    """The saved round-number trades (round levels, the headline setting), old years and 2024-26,
    with the trade's direction d (+1 long) and its period."""
    base = ROOT / "experiments" / "results" / "round_numbers" / "gold_1m"
    parts = []
    for f, b, split in (("trades_old.parquet", "1m old", (base / "split_old.txt")),
                        ("trades.parquet", "1m", None)):
        x = pd.read_parquet(base / f)
        x = x[(x["base"] == b) & (x["market"] == "Gold") & (x["run"] == 0.15) & (x["back"] == 0.3)
              & (x["rule"] == 3) & x["own"] & (x["grid"] == 0)].copy()
        if split is not None:
            s = pd.Timestamp(split.read_text().strip(), tz="UTC").value
            x["period"] = np.where(x["t_ns"] < s, "old, first half", "old, second half")
        else:
            x["period"] = "2024-26"
        parts.append(x)
    tr = pd.concat(parts, ignore_index=True)
    tr["d"] = -tr["side"]
    return tr


def week_of(t_ns: np.ndarray, index: pd.DatetimeIndex) -> np.ndarray:
    """The position of the week each moment falls in (the last week start at or before it)."""
    return np.searchsorted(index.asi8, np.asarray(t_ns, np.int64), "right") - 1


def speed(x: np.ndarray) -> float:
    x = np.asarray(x, float)
    return float(len(x) * x.mean() ** 2 / x.var(ddof=1)) if len(x) > 2 and x.var() > 0 else np.nan


def filter_test(tr: pd.DataFrame, signal: pd.Series, until: Optional[str] = None) -> dict:
    """Keep a trade only when its direction agrees with the signal on gold that week. ADOPT if the
    speed score beats the unfiltered trade's in each period."""
    if until is not None:
        tr = tr[tr["t_ns"] < pd.Timestamp(until, tz="UTC").value]
    i = week_of(tr["t_ns"].to_numpy(np.int64), signal.index)
    s = np.where(i >= 0, signal.to_numpy(float)[np.clip(i, 0, None)], np.nan)
    keep = np.sign(s) == tr["d"].to_numpy()
    out, wins = {}, []
    for per in ("old, first half", "old, second half", "2024-26"):
        m = (tr["period"] == per).to_numpy()
        if not m.any():
            continue
        a, k = tr["net"].to_numpy(float)[m], tr["net"].to_numpy(float)[m & keep]
        out[f"{per}: trades kept"] = f"{len(k)} of {len(a)}"
        out[f"{per}: R all / kept"] = f"{a.mean():+.3f} / {k.mean():+.3f}" if len(k) else "-"
        sa, sk = speed(a), speed(k)
        out[f"{per}: speed all / kept"] = f"{sa:.1f} / {sk:.1f}"
        wins.append(bool(sk > sa))
    out["ADOPT"] = bool(wins and all(wins))
    return out


# ═════════════════════════════════════════════════════════════════════════════════════════════
# RUNNING IT
# ═════════════════════════════════════════════════════════════════════════════════════════════
def load_weeks(markets=MARKETS) -> Dict[str, pd.DataFrame]:
    out = {}
    for n in markets:
        try:
            out[n] = week_frame(hourly(n))
        except FileNotFoundError:
            print(f"  {n}: no hourly candles -- left out", flush=True)
    return out


def trend_signals(weeks: Dict[str, pd.DataFrame], L: int) -> Dict[str, pd.Series]:
    return {n: w[f"trend{L}"] for n, w in weeks.items()}


def news_signals(weeks: Dict[str, pd.DataFrame], ev: pd.DataFrame,
                 half_life: float) -> Dict[str, pd.Series]:
    index = pd.DatetimeIndex(sorted(set().union(*[set(w.index) for w in weeks.values()])))
    sc = currency_scores(ev, index, half_life)
    return {n: market_score(n, sc) for n in weeks}


def rank_corr(weeks, signals, start=None, end=None) -> float:
    xs, ys = [], []
    for n, w in weeks.items():
        s = signals[n].reindex(w.index)
        r = w["ret"] / w["vol"]
        m = np.isfinite(s) & np.isfinite(r) & (s != 0)
        if start:
            m &= w.index >= pd.Timestamp(start, tz="UTC")
        if end:
            m &= w.index < pd.Timestamp(end, tz="UTC")
        xs.append(s[m].rank(pct=True) - 0.5)
        ys.append(r[m].rank(pct=True) - 0.5)
    x, y = pd.concat(xs).to_numpy(), pd.concat(ys).to_numpy()
    return float(np.corrcoef(x, y)[0, 1]) if len(x) > 10 else np.nan


def run(verbose: bool = True) -> dict:
    from experiments.news_effects import calendar
    OUT.mkdir(parents=True, exist_ok=True)
    weeks = load_weeks()
    ev = calendar()
    rows, sigs = {}, {}
    for L in TREND_L + TREND_REPORTED:
        sigs[f"A trend {L}w"] = (trend_signals(weeks, L), None, None)
    for hl in (HALF_LIFE,) + HALF_LIVES_REPORTED:
        sigs[f"B news {hl}w"] = (news_signals(weeks, ev, hl), "2007-01-01", NEWS_END)
    judged = {f"A trend {L}w" for L in TREND_L} | {f"B news {HALF_LIFE}w"}
    for name, (sig, a, b) in sigs.items():
        r = judge(weeks, sig, a, b, placebos=PLACEBOS if name in judged else 0)
        r["rank corr"] = round(rank_corr(weeks, sig, a, b), 4)
        r["judged"] = name in judged
        rows[name] = r
    table = pd.DataFrame(rows).T
    table.to_csv(OUT / "signals.csv")
    tr = gold_trades()
    filt = {}
    for name in sorted(judged):
        sig, a, b = sigs[name]
        filt[name] = filter_test(tr, sig["Gold"], until=b)
    ft = pd.DataFrame(filt).T
    ft.to_csv(OUT / "filters.csv")
    per = {}
    for name in sorted(judged):
        sig, a, b = sigs[name]
        for n in weeks:
            p = market_pnl(weeks[n], sig[n], n)["pnl"]
            if a:
                p = p[p.index >= pd.Timestamp(a, tz="UTC")]
            if b:
                p = p[p.index < pd.Timestamp(b, tz="UTC")]
            p = p.dropna()
            per[(name, n)] = {"weeks": len(p), "mean": round(float(p.mean()), 4),
                              "NW t": round(nw_t(p.to_numpy()), 2)}
    pm = pd.DataFrame(per).T
    pm.to_csv(OUT / "markets.csv")
    if verbose:
        with pd.option_context("display.width", 250, "display.max_columns", 30):
            print(f"\n== signals\n{table.to_string()}\n\n== filters on the gold trade\n"
                  f"{ft.to_string()}\n\n== markets\n{pm.to_string()}")
    return {"signals": table, "filters": ft, "markets": pm}


class LongBias:
    def __init__(self):
        self.s = pd.read_csv(OUT / "signals.csv", index_col=0)
        self.f = pd.read_csv(OUT / "filters.csv", index_col=0)
        self.m = pd.read_csv(OUT / "markets.csv", index_col=[0, 1])

    def signals(self):
        return self.s

    def filters(self):
        return self.f

    def markets(self, name=None):
        return self.m if name is None else self.m.loc[name]


if __name__ == "__main__":
    run()
