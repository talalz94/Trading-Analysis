"""
NOTEBOOK 26 -- THE GOLD ROUND-NUMBER TRADE: every trade, on a chart, and a place to try ideas
(2026-12-02).

The user: "prepare an easy to follow, to the point, python notebook in our project so I can
visualize and study the trades and work on improving them, make them faster"; and "why do i need
an mt5 bot, i cant be running it all the time on my system. theres got to be an easier/efficient
way to do it?"

THE TRADE (experiments/round_numbers_1m.py, unchanged): gold's round levels (the smallest of 50 /
100 / 500 / 1000 that is at least SPACING x the day's range, DATR = ATR(14) of finished days from
22:00 UTC). When price touches one after being at least AWAY DATR from it, go WITH the move: a stop
order at the level (at the open if the candle opened beyond it), target TARGET DATR past the level,
stop STOP DATR back, out after HOURS. The 1m candle that fills is read by its own path, as MT5's
"1 minute OHLC" tester does. Every result is set beside the same trade at MADE-UP levels (each grid
moved 3/8 and 5/8 of a step): a change helps only if it helps the real levels MORE.

TWO WAYS TO PLACE THE ORDERS (ORDERS):
  "bot"    every touch as it happens -- the research trade; it needs a program watching all day.
           COST_BOT = $0.20 spread + $0.10 slip a round trip (the $0.50 cap's fills on ticks).
  "daily"  ONCE-A-DAY PENDING ORDERS -- no program: at REFRESH_UTC each day, with the DATR known
           then, a BUY STOP at the next round level above the last price and a SELL STOP at the next
           one below, each only if price is at least AWAY DATR from it, the stop and the target
           attached. They wait on the broker's server until the next refresh replaces them, so the
           phone app is enough. An order fills at most once a day, and nothing can refuse a far
           fill, so COST_DAILY = $0.20 + $0.29 (the plain order's slip on ticks). An order that
           fills at an open already past its target is counted at 0R less its cost (the broker
           closes it at once).
  Pending orders cannot skip a trade, so two losses can come in one day: the challenge estimate
  warns when 2 x RISK x 1.1 is over the firm's daily loss limit.

DECISION FOR "daily", fixed before it is run (this commit): once-a-day pending orders can REPLACE
the bot if, at COST_DAILY, they make money after costs AND beat the same orders at made-up levels in
each of 2006-15, Jan 2016 - Jun 2024 and Jul 2024 - Nov 2026. Reported beside the bot: trades a
month, win %, R after costs, the speed score (trades a year x mean^2 / variance), and the FundingPips
1-Step FLEX challenge -- the bot at 2%, the orders at 1.25% (two losses within the 3% daily limit).

RESULT (docs/WHAT_WORKS.md, "ONCE-A-DAY PENDING ORDERS"): by the rule fixed above, once-a-day
orders CAN replace the bot -- they make money after costs and beat made-up levels in all three
periods. But they are 10-50x SLOWER, and the rule did not ask about speed:
  - 3-4 trades a month instead of 7-11 (orders only at the nearest level each side, only if it is
    armed at the refresh, once a day); +0.016 / +0.023 / +0.044R a trade after the plain fill's
    cost instead of +0.070 / +0.049 / +0.080; speed 0.02 / 0.04 / 0.20 against 1.04 / 0.41 / 1.86.
  - The FLEX challenge at 1.25%: 49% pass in 27 months (2006-15 starts), 78% in 51 months (2016-24),
    none finished by Nov 2026 (2024-26); the bot at 2%: 89% / 89% / 99% in 7.2 / 11.4 / 5.8 months.
  - So the trade needs something watching the price all day: the program on an always-on machine
    at home (FundingPips / GFT ban VPS) or on a VPS at a firm that allows one (FTMO, FundedNext).

    Lab(cfg) / lab(cfg): .summary() .equity() .by(what) .table(n) .chart(i) .challenge()
    compare(cfg): one row per COMPARE arm
    python -m experiments.round_numbers_lab      (the daily-vs-bot verdict, ~5 min with the old years)
"""
from __future__ import annotations

import math
from typing import Dict

import numpy as np
import pandas as pd
from numba import njit

from experiments import prop_firm as P
from experiments import prop_firms_2026 as F26
from experiments import round_numbers_1m as G
from experiments import round_numbers_study as R
from experiments.fvg_magnet import daily_atr_on

CONFIG_NAMES = ("START", "END", "STEPS", "SPACING", "AWAY", "TARGET", "STOP", "HOURS", "ORDERS",
                "REFRESH_UTC", "COST_BOT", "COST_DAILY", "SIDES", "UTC_HOURS", "MIN_LEVEL",
                "RISK", "FIRM", "TRADE", "COMPARE")
# the chart's settings (nb26_config.py §8): the market view's own names, read by its figure()
CHART_NAMES = ("TF", "DAYS", "CHART_END", "CHART_TRADE", "TF_WARMUP_BARS", "SHOW_TRENDLINES",
               "LINE_TFS", "FVG_DRAW", "FVG_TFS", "SHOW_SR_ZONES", "SR_TFS", "TRENDLINE",
               "FVG_MITIGATION", "FVG_MIN_SIZE_ATR", "NEWS", "OPEN_WITH", "REWIND",
               "SHOW_ROUND_LEVELS", "SHOW_MADE_UP_LEVELS")
NEW_FROM = G.START                                  # data/xauusd_1m; older in data/xauusd_1m_old
OLD_FROM = G.OLD_START                              # 2006: the years before are thin
PHASES = (0.0,) + tuple(R.FAKE)                     # the real grid, then the two made-up ones
DAY_NS = 86400 * 10**9
MONTH_NS = int(30.4375 * DAY_NS)
OUT = R.OUT / "lab"
PERIODS = {"2006-15": ("2006-01-01", "2016-01-01"), "2016 - Jun 2024": ("2016-01-01", "2024-07-01"),
           "Jul 2024 - Nov 2026": ("2024-07-01", "2026-11-11")}
VERDICT_RISK = {"bot": 2.0, "daily": 1.25}


# ═════════════════════════════════════════════════════════════════════════════════════════════
# CANDLES
# ═════════════════════════════════════════════════════════════════════════════════════════════
_FRAMES: Dict[tuple, pd.DataFrame] = {}


def candles(start: str, end: str) -> pd.DataFrame:
    """Gold 1m from start to end (UTC) from the two 1m folders, with the day's range A."""
    key = (str(start), str(end))
    if key not in _FRAMES:
        a, b = pd.Timestamp(start, tz="UTC"), pd.Timestamp(end, tz="UTC")
        new, old = pd.Timestamp(NEW_FROM, tz="UTC"), pd.Timestamp(OLD_FROM, tz="UTC")
        if a < old:
            raise ValueError(f"START {start}: the 1m gold kept here starts {OLD_FROM}")
        parts = []
        if a < new:
            parts.append(G._cut(G._folder("Gold old"), str(a.date()), str(min(b, new).date())))
        if b > new:
            parts.append(G._cut(G._folder("Gold"), str(max(a, new).date()), str(b.date())))
        df = pd.concat(parts, ignore_index=True)
        df = df.drop_duplicates("open_time").sort_values("open_time").reset_index(drop=True)
        df["A"] = daily_atr_on(df, "Gold")
        _FRAMES[key] = df
    return _FRAMES[key]


# ═════════════════════════════════════════════════════════════════════════════════════════════
# WHERE THE ORDERS GO
# ═════════════════════════════════════════════════════════════════════════════════════════════
def bot_events(df: pd.DataFrame, steps, spacing: float, away: float) -> pd.DataFrame:
    """Every touch of a real or made-up level after price was `away` DATR from it, where the
    level's grid step is >= spacing x DATR (round_numbers_study.events_for, with these settings)."""
    A = df["A"].to_numpy(float)
    lo, hi = float(df["low"].min()), float(df["high"].max())
    parts = []
    for step in sorted(steps):
        for g, phase in enumerate(PHASES):
            ev = R.approaches(df, R.grid(lo, hi, step, phase), 0.0, away=away)
            if ev.empty:
                continue
            ev = ev[step >= spacing * A[ev["k"].to_numpy()]].copy()
            ev["step"], ev["grid"] = float(step), g
            parts.append(ev)
    if not parts:
        return pd.DataFrame(columns=["k", "level", "side", "step", "grid", "A"])
    ev = pd.concat(parts, ignore_index=True)
    cls = np.where(ev["grid"] == 0, R.level_class(ev["level"], steps), 0.0)
    ev = ev[(ev["grid"] > 0) | (cls == ev["step"])].copy()        # a real level once, in its class
    ev["A"] = A[ev["k"].to_numpy()]
    return ev[["k", "level", "side", "step", "grid", "A"]].reset_index(drop=True)


@njit(cache=True)
def _daily(h, l, c, A, starts, ends, steps, spacing, away, phase, out_k, out_L, out_s, out_a,
           out_st):
    """Once-a-day pending orders. Window w runs from candle starts[w] to ends[w] (exclusive): the
    price is the last close before it, the DATR the one known at its first candle, the step the
    smallest >= spacing x DATR. A buy stop at the next level above ((k + phase) x step), a sell
    stop at the next below, each only if price is >= away x DATR from it; each fills at most once,
    on the first candle of the window that reaches it. Writes (candle, level, side: +1 = falling
    into it = a sell, DATR, step); returns the count."""
    cnt = 0
    for w in range(starts.shape[0]):
        i0, i1 = starts[w], ends[w]
        if i0 < 1 or i0 >= i1:
            continue
        a = A[i0]
        if not (a > 0.0):
            continue
        S = -1.0
        for j in range(steps.shape[0]):
            if steps[j] >= spacing * a:
                S = steps[j]
                break
        if S < 0.0:
            continue
        p = c[i0 - 1]
        lo = (math.floor(p / S - phase) + phase) * S
        if lo >= p:
            lo -= S
        up = lo + S
        if up <= p:
            up += S
        buy = up - p >= away * a
        sell = p - lo >= away * a
        kb, ks = -1, -1
        for i in range(i0, i1):
            if buy and kb < 0 and h[i] >= up:
                kb = i
            if sell and ks < 0 and l[i] <= lo:
                ks = i
            if (not buy or kb >= 0) and (not sell or ks >= 0):
                break
        if kb >= 0:
            out_k[cnt], out_L[cnt], out_s[cnt], out_a[cnt], out_st[cnt] = kb, up, -1, a, S
            cnt += 1
        if ks >= 0:
            out_k[cnt], out_L[cnt], out_s[cnt], out_a[cnt], out_st[cnt] = ks, lo, 1, a, S
            cnt += 1
    return cnt


def refresh_windows(t_ns: np.ndarray, hour_utc: float) -> tuple:
    """The first candle at or after hour_utc of every calendar day, and where its window ends (the
    next one): days with no candle before the next refresh fold into it (a weekend)."""
    t0 = pd.Timestamp(int(t_ns[0]), tz="UTC").normalize() - pd.Timedelta(days=1)
    t1 = pd.Timestamp(int(t_ns[-1]), tz="UTC").normalize() + pd.Timedelta(days=1)
    when = pd.date_range(t0, t1, freq="D") + pd.Timedelta(hours=float(hour_utc))
    idx = np.unique(np.searchsorted(t_ns, when.asi8, side="left"))
    idx = idx[(idx > 0) & (idx < len(t_ns))]
    ends = np.r_[idx[1:], len(t_ns)]
    return idx.astype(np.int64), ends.astype(np.int64)


def daily_events(df: pd.DataFrame, steps, spacing: float, away: float, hour_utc: float) -> pd.DataFrame:
    h, l, c = (df[x].to_numpy(float) for x in ("high", "low", "close"))
    starts, ends = refresh_windows(df["open_time"].astype("int64").to_numpy(), hour_utc)
    st = np.array(sorted(steps), float)
    parts = []
    for g, phase in enumerate(PHASES):
        m = 2 * len(starts) + 2
        k, L, s, a, S = (np.zeros(m, np.int64), np.zeros(m), np.zeros(m, np.int64), np.zeros(m),
                         np.zeros(m))
        n = _daily(h, l, c, df["A"].to_numpy(float), starts, ends, st, float(spacing),
                   float(away), float(phase), k, L, s, a, S)
        parts.append(pd.DataFrame({"k": k[:n], "level": L[:n], "side": s[:n], "step": S[:n],
                                   "grid": g, "A": a[:n]}))
    return pd.concat(parts, ignore_index=True)


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE TRADES
# ═════════════════════════════════════════════════════════════════════════════════════════════
def settings(cfg, **over) -> dict:
    """The config's settings (every name in CONFIG_NAMES), with an arm's changes on top."""
    get = cfg.get if isinstance(cfg, dict) else (lambda k, d=None: getattr(cfg, k, d))
    missing = [k for k in CONFIG_NAMES if get(k, KeyError) is KeyError]
    if missing:
        raise KeyError(f"the config has no {', '.join(missing)} -- notebooks/nb26_config.py "
                       "lists every setting")
    s = {k: get(k) for k in CONFIG_NAMES}
    bad = [k for k in over if k not in CONFIG_NAMES]
    if bad:
        raise KeyError(f"not a setting: {', '.join(bad)} (the settings: {', '.join(CONFIG_NAMES)})")
    s.update(over)
    if s["ORDERS"] not in ("bot", "daily"):
        raise ValueError(f"ORDERS = {s['ORDERS']!r}: 'bot' or 'daily'")
    if s["SIDES"] not in ("both", "sell", "buy"):
        raise ValueError(f"SIDES = {s['SIDES']!r}: 'both', 'sell' or 'buy'")
    return s


def _keep(ev: pd.DataFrame, t: np.ndarray, s: dict) -> pd.DataFrame:
    """The filters: which side, which UTC hours, which level sizes."""
    keep = np.ones(len(ev), bool)
    if s["SIDES"] != "both":
        keep &= ev["side"].to_numpy() == (1 if s["SIDES"] == "sell" else -1)
    if s["UTC_HOURS"]:
        a, b = s["UTC_HOURS"]
        hr = pd.DatetimeIndex(pd.to_datetime(t[ev["k"].to_numpy()], utc=True)).hour.to_numpy()
        keep &= ((hr >= a) & (hr < b)) if a < b else ((hr >= a) | (hr < b))
    if s["MIN_LEVEL"]:
        keep &= ev["step"].to_numpy() >= s["MIN_LEVEL"]
    return ev[keep].reset_index(drop=True)


def trades(df: pd.DataFrame, s: dict) -> pd.DataFrame:
    """One row per trade (real and made-up levels): entry, stop, target, exit, R before and after
    the cost, minutes held."""
    t = df["open_time"].astype("int64").to_numpy()
    if s["ORDERS"] == "bot":
        ev = bot_events(df, s["STEPS"], s["SPACING"], s["AWAY"])
        cost = float(s["COST_BOT"])
    else:
        ev = daily_events(df, s["STEPS"], s["SPACING"], s["AWAY"], s["REFRESH_UTC"])
        cost = float(s["COST_DAILY"])
    ev = _keep(ev, t, s)
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    k = ev["k"].to_numpy(np.int64)
    L = ev["level"].to_numpy(float)
    side = ev["side"].to_numpy(np.int64)
    A = ev["A"].to_numpy(float)
    f, r, rk, e, x, px = G._run_read(o, h, l, c, k, L, side, A, float(s["TARGET"]),
                                     float(s["STOP"]), int(round(s["HOURS"] * 60)), 3)
    out = ev.copy()
    out["entry"], out["risk"], out["r"], out["exit"], out["x"] = e, rk, r, px, x
    if s["ORDERS"] == "daily":                       # filled at an open already past its target:
        kk = np.clip(k, 0, len(o) - 1)               # closed at once, ~0R less the cost
        stp = L + side * s["STOP"] * A
        tgt = L - side * s["TARGET"] * A
        past = (~f) & (((side > 0) & (o[kk] <= tgt)) | ((side < 0) & (o[kk] >= tgt)))
        out.loc[past, "entry"] = o[kk][past]
        out.loc[past, "risk"] = np.abs(o[kk] - stp)[past]
        out.loc[past, "r"] = 0.0
        out.loc[past, "exit"] = o[kk][past]
        out.loc[past, "x"] = kk[past]
        f = f | past
    out = out[f].reset_index(drop=True)
    kx = out["k"].to_numpy(np.int64)
    xx = out["x"].to_numpy(np.int64)
    out["t_in"] = t[kx] + P.MIN_NS
    out["t_out"] = t[xx] + P.MIN_NS
    out["time"] = pd.to_datetime(t[kx], utc=True)
    out["minutes"] = (out["t_out"] - out["t_in"]) // P.MIN_NS
    out["stop"] = out["level"] + out["side"] * s["STOP"] * out["A"]
    out["target"] = out["level"] - out["side"] * s["TARGET"] * out["A"]
    out["cost_r"] = cost / out["risk"]
    out["net"] = out["r"] - out["cost_r"]
    out["win"] = out["r"] > 0
    out["kind"] = np.where(out["grid"] == 0, "round", "made-up")
    return out.sort_values(["t_in", "grid"], kind="stable").reset_index(drop=True)


def _stats(x: pd.DataFrame, years: float) -> dict:
    n = len(x)
    if n == 0:
        return {"trades": 0}
    net = x["net"].to_numpy(float)
    var = float(np.var(net, ddof=1)) if n > 2 else np.nan
    mean = float(net.mean())
    return {"trades": n, "trades a month": round(n / (years * 12), 1),
            "win %": round(100 * float(x["win"].mean()), 1),
            "R a trade before costs": round(float(x["r"].mean()), 3),
            "R a trade after costs": round(mean, 3), "total R after costs": round(float(net.sum()), 1),
            "speed": round((n / years) * mean ** 2 / var, 2) if mean > 0 and var == var else 0.0}


def challenge_runs(tr: pd.DataFrame, firm: str, risk: float, every_days: int = 1) -> pd.DataFrame:
    """The firm's challenge (prop_firms_2026.PROGRAMS) started on every weekday of the trades'
    span, run on them at `risk` % a trade (prop_firm._phase: no trade that could break a limit at
    1.1x the open stops). One row per start: passed / failed / undecided, and months."""
    tg, daily, total, trailing, min_days, _, _ = F26.PROGRAMS[firm]
    if tr.empty:
        return pd.DataFrame(columns=["start", "result", "months"])
    t_in = tr["t_in"].to_numpy(np.int64)
    t_out = tr["t_out"].to_numpy(np.int64)
    r = tr["net"].to_numpy(float)
    d_in, d_out = P.server_day(t_in), P.server_day(t_out)
    days = pd.date_range(pd.Timestamp(int(t_in[0]), tz="UTC").normalize(),
                         pd.Timestamp(int(t_in[-1]), tz="UTC"), freq=f"{every_days}D")
    days = days[days.dayofweek < 5]
    rows = []
    for s0 in days.asi8:
        t, res = int(s0), 1
        for target in tg:
            res, _, t_end = P._phase(t_in, t_out, r, d_in, d_out, 0, t, 0, risk / 100, target,
                                     daily, total, trailing, min_days)
            if res != 1:
                break
            t = int(t_end) + 1
        rows.append({"start": pd.Timestamp(int(s0), tz="UTC"),
                     "result": {1: "passed", -1: "failed", 0: "undecided"}[int(res)],
                     "months": (t - int(s0)) / MONTH_NS if res == 1 else np.nan})
    return pd.DataFrame(rows)


def challenge_row(runs: pd.DataFrame) -> dict:
    dec = runs[runs["result"] != "undecided"]
    if dec.empty:
        return {"challenges decided": 0}
    ok = dec["result"] == "passed"
    return {"challenges decided": len(dec), "pass %": round(100 * float(ok.mean()), 1),
            "months to pass (median)": round(float(dec.loc[ok, "months"].median()), 1)
            if ok.any() else np.nan}


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE NOTEBOOK'S OBJECT
# ═════════════════════════════════════════════════════════════════════════════════════════════
class Lab:
    """The trade as the config sets it, on gold 1m from START to END."""

    def __init__(self, cfg, **over):
        self.cfg = cfg
        self.s = settings(cfg, **over)
        self._frames: Dict[str, pd.DataFrame] = {}
        self.df = candles(self.s["START"], self.s["END"])
        self.all = trades(self.df, self.s)
        self.round = self.all[self.all["kind"] == "round"].reset_index(drop=True)
        self.fake = self.all[self.all["kind"] == "made-up"].reset_index(drop=True)
        t = self.df["open_time"]
        self.years = (t.iloc[-1] - t.iloc[0]).total_seconds() / (365.25 * 86400)

    def __repr__(self):
        s = self.s
        return (f"Gold 1m {s['START']} to {s['END']}, orders: {s['ORDERS']}; "
                f"{len(self.round):,} trades at round levels, {len(self.fake):,} at made-up ones")

    # ── what it made ────────────────────────────────────────────────────────────────────────
    def summary(self) -> pd.DataFrame:
        rows = {"round levels": _stats(self.round, self.years),
                "made-up levels (the same trade)": _stats(self.fake, self.years)}
        out = pd.DataFrame(rows).T
        if len(self.round) and len(self.fake):
            out.loc["round minus made-up", "R a trade after costs"] = round(
                float(self.round["net"].mean() - self.fake["net"].mean()), 3)
            out.loc["round minus made-up", "win %"] = round(
                100 * float(self.round["win"].mean() - self.fake["win"].mean()), 1)
        return out

    def equity(self):
        import plotly.graph_objects as go
        fig = go.Figure()
        for x, name, dash, scale in ((self.round, "round levels", "solid", 1.0),
                                     (self.fake, "made-up levels, scaled to as many trades", "dot",
                                      len(self.round) / max(len(self.fake), 1))):
            if x.empty:
                continue
            y = x.sort_values("t_out")
            fig.add_scatter(x=pd.to_datetime(y["t_out"], utc=True), y=y["net"].cumsum() * scale,
                            name=name, line=dict(dash=dash))
        fig.update_layout(title="Total R after costs (1R = what one stop loses)", height=420,
                          yaxis_title="R", hovermode="x unified", margin=dict(t=50, b=30))
        return fig

    def by(self, what: str = "year") -> pd.DataFrame:
        """R a trade and win % by year | month | hour (UTC) | weekday | side | level, beside the
        made-up levels'."""
        def key(x):
            t = x["time"]
            return {"year": t.dt.year, "month": t.dt.strftime("%Y-%m"), "hour": t.dt.hour,
                    "weekday": t.dt.day_name().str[:3],
                    "side": np.where(x["side"] > 0, "sell (falling onto it)", "buy (rising onto it)"),
                    "level": x["step"].astype(int).astype(str) + "s"}[what]
        rows = {}
        for name, x in (("round", self.round), ("made-up", self.fake)):
            if x.empty:
                continue
            g = x.groupby(key(x))
            rows[(name, "trades")] = g.size()
            rows[(name, "win %")] = (100 * g["win"].mean()).round(1)
            rows[(name, "R a trade")] = g["net"].mean().round(3)
        out = pd.DataFrame(rows)
        if what == "weekday":
            out = out.reindex([d for d in ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
                               if d in out.index])
        return out

    def table(self, n: int = 20) -> pd.DataFrame:
        x = self.round.tail(n).copy()
        out = pd.DataFrame({
            "#": x.index, "time (UTC)": x["time"].dt.strftime("%Y-%m-%d %H:%M"),
            "trade": np.where(x["side"] > 0, "SELL", "BUY"), "level": x["level"],
            "entry": x["entry"].round(2), "stop": x["stop"].round(2), "target": x["target"].round(2),
            "exit": x["exit"].round(2), "minutes": x["minutes"],
            "R after costs": x["net"].round(2), "day's range $": x["A"].round(1)})
        return out.set_index("#")

    def chart(self, i=None):
        """One trade on its 1m candles: the level, the stop, the target, in and out."""
        import plotly.graph_objects as go
        if self.round.empty:
            raise ValueError("no trades")
        i = self.s["TRADE"] if i is None else i
        x = self.round.iloc[int(i)]
        k, xx = int(x["k"]), int(x["x"])
        a, b = max(0, k - 90), min(len(self.df), xx + 45)
        if b - a > 600:
            b = a + 600
        d = self.df.iloc[a:b]
        fig = go.Figure(go.Candlestick(x=d["open_time"], open=d["open"], high=d["high"],
                                       low=d["low"], close=d["close"], name="gold 1m"))
        t0, t1 = d["open_time"].iloc[0], d["open_time"].iloc[-1]
        for y, name, color, dash in ((x["level"], "round level", "gray", "dot"),
                                     (x["stop"], "stop", "red", "dash"),
                                     (x["target"], "target", "green", "dash")):
            fig.add_scatter(x=[t0, t1], y=[y, y], mode="lines", name=f"{name} {y:,.2f}",
                            line=dict(color=color, dash=dash, width=1))
        sell = x["side"] > 0
        fig.add_scatter(x=[self.df["open_time"].iloc[k]], y=[x["entry"]], mode="markers",
                        name="in", marker=dict(symbol="triangle-down" if sell else "triangle-up",
                                               size=13, color="black"))
        fig.add_scatter(x=[self.df["open_time"].iloc[xx]], y=[x["exit"]], mode="markers",
                        name="out", marker=dict(symbol="x", size=12,
                                                color="green" if x["r"] > 0 else "red"))
        fig.update_layout(
            title=(f"#{int(i) % len(self.round)}  {'SELL' if sell else 'BUY'} at {x['level']:,.0f} "
                   f"on {x['time']:%Y-%m-%d %H:%M} UTC -> {x['net']:+.2f}R after costs, "
                   f"{int(x['minutes'])} min; day's range ${x['A']:.1f}"),
            height=520, xaxis_rangeslider_visible=False, margin=dict(t=50, b=30))
        return fig

    # ── getting paid ────────────────────────────────────────────────────────────────────────
    def challenge(self) -> pd.DataFrame:
        firm, risk = self.s["FIRM"], float(self.s["RISK"])
        daily = F26.PROGRAMS[firm][1]
        runs = challenge_runs(self.round, firm, risk)
        out = pd.DataFrame({f"{firm} at {risk:g}% a trade": challenge_row(runs)}).T
        note = daily_limit_note(self.s["ORDERS"], risk, daily)
        if note:
            out["warning"] = note
        return out


    # ── the project's chart, in its own browser window ────────────────────────────────────────
    def _tf_frame(self, tf: str) -> pd.DataFrame:
        """The lab's 1m candles at `tf` (resampled once, kept), with the `t` column charts read."""
        from quant.data.timeframe import tf_minutes
        if tf not in self._frames:
            m = tf_minutes(tf)
            d = self.df[["open_time", "open", "high", "low", "close"]]
            if m > 1:
                agg = {"open": "first", "high": "max", "low": "min", "close": "last"}
                d = (d.set_index("open_time").resample(f"{m}min", label="left", closed="left")
                     .agg(agg).dropna(subset=["open"]).reset_index())
            d = d.reset_index(drop=True).copy()
            d["t"] = d["open_time"]
            self._frames[tf] = d
        return self._frames[tf]

    def window(self, cfg=None, trade=None):
        """(first candle shown, the end) of the chart: DAYS of trading counted in TF candles,
        ending at CHART_END (or the last candle), or centred on a trade (CHART_TRADE / `trade`)."""
        from quant.data.timeframe import tf_minutes
        c = _ns(cfg if cfg is not None else self.cfg)
        f = self._tf_frame(c.TF)
        t = f["open_time"]
        n = max(1, int(round(float(c.DAYS) * 1440 / tf_minutes(c.TF))))
        trade = c.CHART_TRADE if trade is None else trade
        if trade is not None:
            if self.round.empty:
                raise ValueError("no trades to centre the chart on")
            k = int(np.searchsorted(t.astype("int64").to_numpy(),
                                    self.round.iloc[int(trade)]["time"].value, side="right"))
            j0 = max(0, k - n // 2)
            j1 = min(len(f), j0 + n)
        else:
            end = (pd.Timestamp(c.CHART_END, tz="UTC") if c.CHART_END else t.iloc[-1]
                   + pd.Timedelta(minutes=tf_minutes(c.TF)))
            j1 = int(np.searchsorted(t.astype("int64").to_numpy(), end.value, side="left"))
            j0 = max(0, j1 - n)
        if j1 <= j0:
            raise ValueError(f"no {c.TF} candles in the chart's window -- check CHART_END / START..END")
        return t.iloc[j0], t.iloc[j1 - 1] + pd.Timedelta(minutes=tf_minutes(c.TF))

    def figure(self, cfg=None, trade=None, **overrides):
        """The market view's chart (quant.research.market_view: candles at TF, trendlines / gaps /
        zones from LINE_TFS / FVG_TFS / SR_TFS, chart patterns, the news strip, the menus, rewind)
        on this gold, with every trade in the window -- entry, stop, target, exit -- and the round
        levels the trade uses. Every layer that is off is not computed at all, and
        ONLY_PRICE_AND_TRADES switches them all off (chart_settings). Past MAX_CANDLES candles the
        chart draws merged ones and brings back every candle as you zoom in (quant.viz.lod).
        `cfg` = the config to read the chart settings from (the notebook passes the reloaded
        module, so a changed §8 counts without rebuilding the lab); `trade` = a number from
        .table() to centre on. `overrides` go to pattern_figure."""
        from quant.data.timeframe import tf_minutes
        from quant.viz.lod import lod_candles
        import importlib
        MV = importlib.import_module("quant.research.market_view")   # the package exports a
        # function of the same name, so `from quant.research import market_view` is not the module
        c = chart_settings(cfg if cfg is not None else self.cfg)
        MV._check(c)
        start, end = self.window(c, trade)
        warm = int(c.TF_WARMUP_BARS)
        need = {c.TF}
        for on, key, _ in MV.FEATURES:
            if getattr(c, on, True):
                need |= set(getattr(c, key, ()) or ())
        frames = {}
        for tf in need:
            f = self._tf_frame(tf)
            t = f["open_time"]
            tn = t.astype("int64").to_numpy()
            j0 = int(np.searchsorted(tn, start.value, side="left"))
            j1 = int(np.searchsorted(tn, end.value, side="left"))
            frames[tf] = f.iloc[max(0, j0 - warm):j1].reset_index(drop=True)
        df = frames.pop(c.TF)
        news = pd.DataFrame()
        if c.NEWS:
            from quant.news import load_events
            news = load_events(start - pd.Timedelta(days=1), end + pd.Timedelta(days=1),
                               coverage=c.NEWS)
        view = MV.MarketView(cfg=c, name="Gold", symbol="XAUUSD", source="dukascopy", df=df,
                             frames=frames, view_start=start, latest=df["open_time"].iloc[-1],
                             now=end, news=news, notes=[])
        x = self.round[(self.round["time"] >= start) & (self.round["time"] < end)]
        tr = chart_trades(x, self.df["open_time"])
        won = int((x["r"] > 0).sum())
        kw = dict(trades=tr if len(tr) and c.TRADES else None,
                  trade_tp_rr=self.s["TARGET"] / self.s["STOP"],
                  start_visible=MV.open_with(c) + ("trades",),
                  title=(f"Gold {c.TF}  ·  {start:%d %b} - {end:%d %b %Y} UTC  ·  {len(x)} trades "
                         f"({won} won, {len(x) - won} lost, {x['net'].sum():+.2f}R after costs)"))
        kw.update(overrides)
        fig = view.figure(**kw)
        if c.SHOW_ROUND_LEVELS or c.SHOW_MADE_UP_LEVELS:
            self._levels(fig, df[df["open_time"] >= start], x, start, end, c)
        return lod_candles(fig, int(c.MAX_CANDLES))

    def _levels(self, fig, d, x, start, end, c):
        """The round levels in the window's price range (the smallest step >= SPACING x the day's
        range at the window's end, plus any level a trade in it used), as dotted lines."""
        if d.empty:
            return
        lo, hi = float(d["low"].min()), float(d["high"].max())
        a = self.df["A"].to_numpy(float)
        k = int(np.searchsorted(self.df["open_time"].astype("int64").to_numpy(), end.value,
                                side="left")) - 1
        A = a[max(0, min(k, len(a) - 1))]
        steps = sorted(self.s["STEPS"])
        S = next((s for s in steps if A == A and s >= self.s["SPACING"] * A), steps[-1])
        for show, phases, name, colr, vis in (
                (c.SHOW_ROUND_LEVELS, (0.0,), f"round levels (every ${S:,.0f})", "#c9a227", True),
                (c.SHOW_MADE_UP_LEVELS, R.FAKE, "made-up levels (the comparison)", "#9e9e9e",
                 "legendonly")):
            if not show:
                continue
            ys = set()
            for ph in phases:
                for i in range(int(np.floor(lo / S)) - 1, int(np.ceil(hi / S)) + 2):
                    y = (i + ph) * S
                    if lo - 0.1 * S <= y <= hi + 0.1 * S:
                        ys.add(round(y, 6))
            if ph == 0.0 and len(phases) == 1:
                ys |= set(np.round(x["level"].to_numpy(float), 6))
            xs, yv = [], []
            for y in sorted(ys):
                xs += [start, end, None]
                yv += [y, y, None]
            fig.add_scatter(x=xs, y=yv, mode="lines", name=name,
                            line=dict(color=colr, dash="dot", width=1.2), visible=vis,
                            hovertemplate="%{y:,.2f}<extra>" + name.split(" (")[0] + "</extra>")


def _ns(cfg):
    """A config module as it is, a dict as attributes (the market view reads settings by name)."""
    import types
    return types.SimpleNamespace(**cfg) if isinstance(cfg, dict) else cfg


# §8 settings added on 3 Dec 2026 (the user: "modular so i should be able to just toggle price
# chart and trade artifacts for fastest, long data-range viewing"). Optional, with these defaults,
# so a config written before them -- or an editor tab saved over them -- still opens the chart.
CHART_DEFAULTS = dict(ONLY_PRICE_AND_TRADES=False, TRADES=True, MAX_CANDLES=6000,
                      CHART_PATTERNS=None)
# what ONLY_PRICE_AND_TRADES switches off: every layer that costs time to compute or to draw
_PRICE_AND_TRADES = dict(SHOW_TRENDLINES=False, FVG_DRAW=False, SHOW_SR_ZONES=False, NEWS=None,
                         CHART_PATTERNS=None, CANDLE_PATTERNS=None, PERIOD_LEVELS=(),
                         SESSIONS=None, REWIND=False, OPEN_WITH={})


def chart_settings(cfg):
    """The chart's settings as the figure uses them. Missing §8 names are refused by name; the
    optional ones take CHART_DEFAULTS. ONLY_PRICE_AND_TRADES switches every layer off. A layer's
    list that leaves out the chart's own TF gets it added: the market view always computes that
    layer, and OPEN_WITH decides whether it shows at open, so ("1h", "4h") on a 5m chart means
    what it says instead of being refused."""
    import types
    from quant.research.market_view import FEATURES
    d = dict(cfg) if isinstance(cfg, dict) else {k: getattr(cfg, k) for k in dir(cfg) if k.isupper()}
    missing = [k for k in CHART_NAMES if k not in d]
    if missing:
        raise KeyError(f"the config has no {', '.join(missing)} -- §8 of notebooks/nb26_config.py "
                       "lists them")
    for k, v in CHART_DEFAULTS.items():
        d.setdefault(k, v)
    if d["ONLY_PRICE_AND_TRADES"]:
        d.update(_PRICE_AND_TRADES)
    else:
        for on, key, _ in FEATURES:
            tfs = tuple(d.get(key) or ())
            if d.get(on, True) and d["TF"] not in tfs:
                d[key] = (d["TF"],) + tfs
    if not isinstance(d["MAX_CANDLES"], int) or d["MAX_CANDLES"] < 100:
        raise ValueError(f"MAX_CANDLES: a whole number from 100, got {d['MAX_CANDLES']!r}")
    return types.SimpleNamespace(**d)


def chart_trades(x: pd.DataFrame, t_open: pd.Series) -> pd.DataFrame:
    """The lab's trades in the columns the project's charts draw (a backtest's trades table):
    side long / short, entry, stop, exit, pnl in price for one unit (so R is pnl / risk), why it
    closed, and its # from Lab.table()."""
    if x.empty:
        return pd.DataFrame(columns=["entry_time", "exit_time", "entry_price", "exit_price",
                                     "stop_price", "side", "pnl", "qty", "close_reason", "tid",
                                     "cause"])
    t = pd.to_datetime(t_open, utc=True).reset_index(drop=True)
    sell = x["side"].to_numpy() > 0                       # +1 = came from above = a sell
    ex, stp, tgt = (x[k].to_numpy(float) for k in ("exit", "stop", "target"))
    why = np.where(np.isclose(ex, tgt), "take_profit",
                   np.where(np.isclose(ex, stp) | (np.where(sell, ex > stp, ex < stp)),
                            "stop_loss", "time_stop"))
    return pd.DataFrame({
        "entry_time": t.iloc[x["k"].to_numpy(np.int64)].to_numpy(),
        "exit_time": t.iloc[x["x"].to_numpy(np.int64)].to_numpy(),
        "entry_price": x["entry"].to_numpy(float), "exit_price": ex, "stop_price": stp,
        "side": np.where(sell, "short", "long"),
        "pnl": (x["net"] * x["risk"]).to_numpy(float), "qty": 1.0, "close_reason": why,
        "tid": [f"#{i}" for i in x.index], "cause": [f"{v:,.0f}" for v in x["level"]]})


def daily_limit_note(orders: str, risk: float, daily: float):
    """Pending orders cannot skip a trade: two losses can come in one day. A warning when two
    stops (x1.1 for slippage) could break the daily loss limit; None when they cannot."""
    if orders != "daily" or 2 * 1.1 * risk / 100 <= daily + 1e-12:
        return None
    return (f"pending orders cannot skip a trade: two losses in a day at {risk:g}% could break "
            f"the {100 * daily:g}% daily limit -- use at most {math.floor(100 * daily / 2.2 * 100) / 100:g}%")


def lab(cfg) -> Lab:
    return Lab(cfg)


def compare(cfg) -> pd.DataFrame:
    """One row per COMPARE arm (+ the settings as they are), each changing only what it names:
    the round levels' trades, what they beat the made-up levels by, the speed against the settings
    as set, and the challenge."""
    arms = {"as set": {}, **settings(cfg)["COMPARE"]}
    rows = {}
    base_speed = None
    for name, over in arms.items():
        L = Lab(cfg, **over)
        st = _stats(L.round, L.years)
        fk = _stats(L.fake, L.years)
        row = {"trades a month": st.get("trades a month"), "win %": st.get("win %"),
               "R a trade after costs": st.get("R a trade after costs"),
               "beats made-up by (R)": round(st.get("R a trade after costs", np.nan)
                                             - fk.get("R a trade after costs", np.nan), 3)
               if st.get("trades") and fk.get("trades") else np.nan,
               "speed": st.get("speed", 0.0)}
        if base_speed is None:
            base_speed = row["speed"] or np.nan
        row["speed vs as set"] = round(row["speed"] / base_speed, 2) if base_speed else np.nan
        row.update(challenge_row(challenge_runs(L.round, L.s["FIRM"], float(L.s["RISK"]))))
        rows[name] = row
    return pd.DataFrame(rows).T


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE VERDICT ON ONCE-A-DAY PENDING ORDERS
# ═════════════════════════════════════════════════════════════════════════════════════════════
VERDICT_CFG = dict(STEPS=(50, 100, 500, 1000), SPACING=1.0, AWAY=0.5, TARGET=0.15, STOP=0.3,
                   HOURS=24, REFRESH_UTC=3, COST_BOT=0.30, COST_DAILY=0.49, SIDES="both",
                   UTC_HOURS=None, MIN_LEVEL=0, FIRM="FundingPips 1-Step FLEX", TRADE=-1,
                   COMPARE={})


def verdict_table() -> pd.DataFrame:
    rows = {}
    for period, (a, b) in PERIODS.items():
        for orders in ("bot", "daily"):
            cfg = dict(VERDICT_CFG, START=a, END=b, ORDERS=orders, RISK=VERDICT_RISK[orders])
            L = Lab(cfg)
            st, fk = _stats(L.round, L.years), _stats(L.fake, L.years)
            row = {**st, "made-up R a trade": fk.get("R a trade after costs"),
                   "beats made-up by": round(st["R a trade after costs"]
                                             - fk["R a trade after costs"], 3)}
            row.update(challenge_row(challenge_runs(L.round, cfg["FIRM"], cfg["RISK"])))
            rows[(period, orders)] = row
    return pd.DataFrame(rows).T


def verdict(t: pd.DataFrame) -> dict:
    ok = True
    for period in PERIODS:
        d = t.loc[(period, "daily")]
        ok &= bool(d["R a trade after costs"] > 0 and d["beats made-up by"] > 0)
    return {"ONCE-A-DAY ORDERS CAN REPLACE THE BOT": ok}


def run(verbose: bool = True) -> dict:
    t = verdict_table()
    OUT.mkdir(parents=True, exist_ok=True)
    t.to_csv(OUT / "daily_vs_bot.csv")
    v = verdict(t)
    if verbose:
        with pd.option_context("display.width", 250, "display.max_columns", 20):
            print(t.to_string())
            print(v)
    return {"table": t, "verdict": v}


if __name__ == "__main__":
    run()
