"""
ROUND NUMBERS, A CAPPED ORDER -- can the run-past trade be filled more cheaply by refusing a fill
that lands far past the level? (2026-12-01)

experiments/round_numbers_ticks.py measured what the trade's stop order really fills at, on
Dukascopy's ticks around every touch of 2024-26: the slip beyond the level averages $0.29, and most
of it comes from the 1 fill in 10 that lands more than $0.50 past it. The user (30 Nov) wants the
strategy to pay sooner; cost is part of the edge per trade, and a prop-firm challenge's speed goes
with the square of that edge. This asks whether an order that refuses the far fills keeps more of it.

THE ORDERS -- each one a rule a small MT5 script (or an exchange's stop-limit order) can run:
  PLAIN      the stop order as round_numbers_ticks measured it: filled at the trigger tick (a sell
             stop on the first bid at or below the level, a buy stop on the first ask at or above).
  SKIP c     filled at the trigger tick only if that tick is at most c past the level (jump <= c);
             otherwise no trade.
  LIMIT c    as SKIP, but when the trigger tick is more than c past the level, a limit order is left
             c past it -- a sell limit at level - c, a buy limit at level + c. It fills at that price
             if the price comes back to it (the bid up to it for a sell, the ask down to it for a buy)
             before the trade's target is reached and before the tick window ends (10 minutes after
             the touch candle began); otherwise no trade. LIMIT $0 = a limit AT the level, which is
             what MT5's own stop-limit order does with its limit price on the level.
  c = $0.10, $0.25, $0.50, $1.00 (LIMIT also $0). THE HEADLINE IS SKIP $0.50.
  The trade itself is unchanged: target 0.15 DATR beyond the level, stop 0.3 DATR back, out at the
  close 24 hours (1,440 candles) after the touch candle. Stop and target are PRICES fixed from the
  level, so a LIMIT fill later and further past the level has more risk and less room.
COSTS: a fill at the trigger tick pays what round_numbers_ticks charged -- $0.20 (the Exness-like
spread of every earlier study) plus its measured slip, or Dukascopy's own spread at the trigger
plus the slip. A LIMIT fill pays the spread only (a limit fills at its own price): $0.20, or
Dukascopy's spread at the fill tick. Costs in R of each trade's own risk.
A LIMIT TRADE'S EXIT is walked on the ticks from the fill to the end of the tick window, then on the
1m candles the way the 1m study reads them (an open beyond the stop or target exits at the open; a
candle reaching both goes by its colour, green = low first), else at the close of the 1,440th
candle. Exits at the stop or target price exactly, as in the 1m study (it charges no exit slip, for
any order). THE ENGINE IS CHECKED by walking every PLAIN trade the same way from its trigger tick:
reported, the share whose exit agrees with the 1m study's own.
THE TOUCHES: every one round_numbers_ticks measured (status ok), round levels and made-up ones; the
halves are the 1m study's (before / after 4 Sep 2025).

THE DECISION, FIXED BEFORE ANY OF IT IS MEASURED. SKIP $0.50 removes the trades whose fill landed
more than $0.50 past the level. ADOPT it, instead of the plain stop order, if
  1. the trades it removes made LESS after their own costs ($0.20 + their slip) than 0 and less
     than the trades it keeps -- in BOTH halves. Judged on all measured touches, round and made-up
     together: the order cannot know which level is round, and the round touches alone would give
     ~30 removed trades;
  2. on the round touches, its total R after costs (each touch counted, a removed one as 0) is not
     below the plain stop order's.
  The removed trades' cost is known; what 1 asks is whether they were BETTER trades that paid for
  it (a far fill = a fast move). Reported, not judged: every c, SKIP and LIMIT; the same with
  Dukascopy's own spread; the t-statistic of removed against kept; the speed score of each order,
  trades x mean^2 / variance of R after costs, against the plain order's (a prop-firm challenge's
  speed at a fixed risk of failing); the LIMIT orders' fills, cancellations and expiries.

RESULT (docs/WHAT_WORKS.md, "ROUND NUMBERS, A CAPPED ORDER"): ADOPT SKIP $0.50. The 132 trades it
removes (of 1,194 touches) made -0.27R / -0.11R after costs in the two halves, against +0.01 / +0.03
kept (pooled t -2.84), and were worse even before costs (-0.08R against +0.04R). On the 293 round
touches the trade makes +0.086R a trade (262 trades) instead of +0.063R, +0.059R on Dukascopy's own
spread instead of +0.030R; speed score 1.73x. Tighter caps look better (SKIP $0.10: +0.147R on 170
trades, 3.7x) but were not the rule fixed before. LIMIT orders are worse: the late fills lose
(-0.14R at $0.50), and LIMIT $0 (MT5's stop-limit on the level) makes +0.062R. Engine check: 99.8%
of the plain trades walked on the ticks exit where the 1m study's candles say.

    python -m experiments.round_numbers_capped       (from the saved fills and ticks; ~1 min)
    Capped().verdict() / .orders() / .removed() / .limits()
"""
from __future__ import annotations

from functools import lru_cache
from typing import Callable, Dict, Optional, Tuple

import numpy as np
import pandas as pd
from numba import njit

from experiments import round_numbers_1m as G
from experiments import round_numbers_study as R
from experiments import round_numbers_ticks as T

OUT = T.OUT                                   # experiments/results/round_numbers/ticks
SKIPS = (0.10, 0.25, 0.50, 1.00)              # dollars past the level
LIMITS = (0.0, 0.10, 0.25, 0.50, 1.00)
HEADLINE = "SKIP 0.5"
SPREAD = T.SPREAD                             # $0.20
WINDOW_NS = T.AFTER_MIN * T.MIN_NS            # the tick window ends 10 minutes after the touch
HORIZON = G.HORIZON["1m"]                     # 1,440 candles


def order_names(skips=SKIPS, limits=LIMITS) -> list:
    return ["PLAIN"] + [f"SKIP {c:g}" for c in skips] + [f"LIMIT {c:g}" for c in limits]


# ═════════════════════════════════════════════════════════════════════════════════════════════
# A RESTING LIMIT, AND THE WALK TO THE EXIT
# ═════════════════════════════════════════════════════════════════════════════════════════════
@njit(cache=True)
def limit_fill(t, bid, ask, j0, t_end, side, P, tgt):
    """A limit order left at P when the trigger tick j0 jumped past it. side +1 = price fell into
    the level (a sell: fills when the bid is back up to P), -1 = rose into it (a buy: fills when
    the ask is back down to P). Cancelled if the target is reached first (on the bid, the 1m
    study's prices) -- the trigger tick included -- or when the window ends. Returns (fill tick or
    -1, why): why 0 = filled, 1 = target first, 2 = expired."""
    n = t.shape[0]
    for j in range(j0, n):
        if t[j] >= t_end:
            return -1, 2
        if side > 0:
            if bid[j] <= tgt:
                return -1, 1
            if j > j0 and bid[j] >= P:
                return j, 0
        else:
            if bid[j] >= tgt:
                return -1, 1
            if j > j0 and ask[j] <= P:
                return j, 0
    return -1, 2


@njit(cache=True)
def walk(t, bid, j_from, t_end, o, h, l, c, k_from, k_last, d, stp, tgt):
    """A trade's exit from just after tick j_from: on the bid ticks while before t_end, then on the
    1m candles k_from..k_last as the 1m study reads them, else at the close of k_last. d = +1 long,
    -1 short. Returns (exit price, how): 0 stop, 1 target, 2 time."""
    n = t.shape[0]
    for j in range(j_from + 1, n):
        if t[j] >= t_end:
            break
        b = bid[j]
        if d < 0:
            if b >= stp:
                return stp, 0
            if b <= tgt:
                return tgt, 1
        else:
            if b <= stp:
                return stp, 0
            if b >= tgt:
                return tgt, 1
    for k in range(k_from, k_last + 1):
        if d < 0:
            if o[k] >= stp:
                return o[k], 0
            if o[k] <= tgt:
                return o[k], 1
            hs = h[k] >= stp
            ht = l[k] <= tgt
        else:
            if o[k] <= stp:
                return o[k], 0
            if o[k] >= tgt:
                return o[k], 1
            hs = l[k] <= stp
            ht = h[k] >= tgt
        if hs and ht:
            low_first = c[k] >= o[k]
            if low_first == (d > 0):
                return stp, 0
            return tgt, 1
        if hs:
            return stp, 0
        if ht:
            return tgt, 1
    return c[k_last], 2


# ═════════════════════════════════════════════════════════════════════════════════════════════
# EVERY ORDER ON EVERY TOUCH
# ═════════════════════════════════════════════════════════════════════════════════════════════
def _trigger_index(t: np.ndarray, trigger_ns: float) -> int:
    """The trigger tick's index. The saved time is a float (ns lose a few hundred to rounding at
    1.7e18), so the tick is found within a microsecond -- Dukascopy's ticks are milliseconds apart."""
    j = int(np.searchsorted(t, np.int64(round(trigger_ns)) - 1000, "left"))
    if j >= len(t) or abs(int(t[j]) - trigger_ns) > 1000:
        raise ValueError("the trigger tick is not in these ticks")
    return j


def _levels(row) -> Tuple[int, float, float]:
    """d (+1 long, -1 short), stop and target prices, from the level (the 1m study's)."""
    s = int(row["side"])
    d = -s
    stp = float(row["level"]) + s * float(row["back"]) * float(row["A"])
    tgt = float(row["level"]) + d * float(row["run"]) * float(row["A"])
    return d, stp, tgt


def touch_orders(row, t, bid, ask, cand_t, o, h, l, c, skips=SKIPS, limits=LIMITS) -> list:
    """Every order on one measured touch (a row of round_numbers_ticks' fills). Returns one dict
    per order: taken, how, entry, risk, r (before costs), cost and cost_duka (in price)."""
    jump, slip, spread = float(row["jump"]), float(row["slip"]), float(row["spread"])
    plain = {"taken": True, "how": "trigger", "entry": float(row["entry"]),
             "risk": float(row["risk"]), "r": float(row["r"]), "cost": SPREAD + slip,
             "cost_duka": spread + slip}
    none = {"taken": False, "how": "", "entry": np.nan, "risk": np.nan, "r": np.nan,
            "cost": np.nan, "cost_duka": np.nan}
    out = [dict(plain, order="PLAIN")]
    for cap in skips:
        out.append(dict(plain if jump <= cap + 1e-9 else dict(none, how="skipped"),
                        order=f"SKIP {cap:g}"))
    if not limits:
        return out
    d, stp, tgt = _levels(row)
    s, L = int(row["side"]), float(row["level"])
    j0 = _trigger_index(t, float(row["trigger_ns"]))
    t_end = np.int64(row["t_ns"]) + np.int64(WINDOW_NS)
    k_from = int(np.searchsorted(cand_t, t_end, "left"))
    k_last = min(len(c) - 1, int(row["k"]) + HORIZON)
    for cap in limits:
        name = f"LIMIT {cap:g}"
        if jump <= cap + 1e-9:
            out.append(dict(plain, order=name))
            continue
        P = L - cap if s > 0 else L + cap
        j, why = limit_fill(t, bid, ask, j0, t_end, s, P, tgt)
        if j < 0:
            out.append(dict(none, how="target first" if why == 1 else "expired", order=name))
            continue
        px, _ = walk(t, bid, j, t_end, o, h, l, c, k_from, k_last, d, stp, tgt)
        rk = abs(P - stp)
        out.append({"order": name, "taken": True, "how": "limit", "entry": P, "risk": rk,
                    "r": d * (px - P) / rk, "cost": SPREAD, "cost_duka": float(ask[j] - bid[j])})
    return out


def plain_walk(row, t, bid, cand_t, o, h, l, c) -> float:
    """The engine's check: the PLAIN trade walked from its trigger tick (entry as the 1m study)."""
    d, stp, tgt = _levels(row)
    j0 = _trigger_index(t, float(row["trigger_ns"]))
    t_end = np.int64(row["t_ns"]) + np.int64(WINDOW_NS)
    k_from = int(np.searchsorted(cand_t, t_end, "left"))
    k_last = min(len(c) - 1, int(row["k"]) + HORIZON)
    px, _ = walk(t, bid, j0, t_end, o, h, l, c, k_from, k_last, d, stp, tgt)
    return float(px)


def _hours(t_ns: int) -> tuple:
    a = (t_ns - T.BEFORE_MIN * T.MIN_NS) // T.H_NS
    b = (t_ns + T.AFTER_MIN * T.MIN_NS) // T.H_NS
    return tuple(sorted({int(a), int(b)}))


def all_orders(m: pd.DataFrame, frame: pd.DataFrame,
               tick_loader: Optional[Callable] = None) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Every order on every measured touch, long format, and the engine check (one row a touch)."""
    loader = lru_cache(maxsize=64)(tick_loader or (lambda hs: T.load_ticks(list(hs))))
    cand_t = frame["open_time"].astype("int64").to_numpy()
    o, h, l, c = (frame[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    rows, check = [], []
    keep = ["grid", "side", "half", "t_ns", "step", "market"]
    ok = m[m["status"] == "ok"]
    for i, row in ok.iterrows():
        tk = loader(_hours(int(row["t_ns"])))
        t = pd.to_datetime(tk["t"], utc=True).astype("int64").to_numpy()
        bid, ask = tk["bid"].to_numpy(float), tk["ask"].to_numpy(float)
        for x in touch_orders(row, t, bid, ask, cand_t, o, h, l, c):
            rows.append(dict(x, touch=i, **{k: row[k] for k in keep}))
        px = plain_walk(row, t, bid, cand_t, o, h, l, c)
        check.append({"touch": i, "study exit": float(row["exit"]), "walked exit": px,
                      "agree": abs(px - float(row["exit"])) < 1e-6})
    out = pd.DataFrame(rows)
    out["kind"] = np.where(out["grid"] == 0, "round", "made-up")
    out["net"] = out["r"] - out["cost"] / out["risk"]
    out["net_duka"] = out["r"] - out["cost_duka"] / out["risk"]
    return out, pd.DataFrame(check)


# ═════════════════════════════════════════════════════════════════════════════════════════════
# READING IT
# ═════════════════════════════════════════════════════════════════════════════════════════════
def _speed(x: pd.Series) -> float:
    """trades x mean^2 / variance: how fast a challenge passes at a fixed risk of failing."""
    x = x.dropna()
    v = float(x.var())
    return float(len(x) * x.mean() ** 2 / v) if len(x) > 2 and v > 0 else np.nan


def order_table(o: pd.DataFrame, kinds=("round", "made-up")) -> pd.DataFrame:
    """Each order on round and made-up touches: trades, win %, R before and after costs, R per
    touch (a touch not traded = 0) and the speed score against the plain order's."""
    rows = {}
    for kind in kinds:
        x = o[o["kind"] == kind]
        base = _speed(x.loc[(x["order"] == "PLAIN") & x["taken"], "net"])
        for name in order_names():
            y = x[x["order"] == name]
            tk = y[y["taken"]]
            rows[(kind, name)] = {
                "touches": len(y), "trades": len(tk),
                "win %": round(100 * float((tk["r"] > 0).mean()), 1) if len(tk) else np.nan,
                "R before costs": round(float(tk["r"].mean()), 3),
                "R after 0.20 + slip": round(float(tk["net"].mean()), 3),
                "R after Dukascopy": round(float(tk["net_duka"].mean()), 3),
                "R per touch": round(float(tk["net"].sum() / max(len(y), 1)), 4),
                "speed vs PLAIN": round(_speed(tk["net"]) / base, 2) if base == base else np.nan}
    return pd.DataFrame(rows).T


def removed_table(o: pd.DataFrame) -> pd.DataFrame:
    """For each SKIP c: the trades it removes against those it keeps, before and after costs, all
    touches together, by half and by kind, with the week-clustered t of removed - kept."""
    rows = {}
    plain = o[o["order"] == "PLAIN"].set_index("touch")
    for cap in SKIPS:
        name = f"SKIP {cap:g}"
        took = o[o["order"] == name].set_index("touch")["taken"]
        for scope, sel in (("all", slice(None)), ("train", plain["half"] == "train"),
                           ("fwd", plain["half"] == "fwd"), ("round", plain["kind"] == "round"),
                           ("made-up", plain["kind"] == "made-up")):
            p = plain[sel] if scope != "all" else plain
            gone, kept = p[~took.reindex(p.index).astype(bool)], p[took.reindex(p.index).astype(bool)]
            se = R._boot_diff(gone["net"].to_numpy(float), R._cl(gone),
                              kept["net"].to_numpy(float), R._cl(kept))
            dif = float(gone["net"].mean() - kept["net"].mean()) if len(gone) else np.nan
            rows[(name, scope)] = {
                "removed": len(gone), "kept": len(kept),
                "removed R before costs": round(float(gone["r"].mean()), 3) if len(gone) else np.nan,
                "kept R before costs": round(float(kept["r"].mean()), 3),
                "removed R after costs": round(float(gone["net"].mean()), 3) if len(gone) else np.nan,
                "kept R after costs": round(float(kept["net"].mean()), 3),
                "removed - kept": round(dif, 3) if dif == dif else np.nan,
                "t": round(dif / se, 2) if se == se and se > 0 else np.nan}
    return pd.DataFrame(rows).T


def limit_table(o: pd.DataFrame) -> pd.DataFrame:
    """What happened to the LIMIT orders that had to wait: filled later, target first, expired;
    and the late fills' R."""
    rows = {}
    for cap in LIMITS:
        y = o[o["order"] == f"LIMIT {cap:g}"]
        late = y[y["how"] == "limit"]
        for kind in ("round", "made-up"):
            z, lz = y[y["kind"] == kind], late[late["kind"] == kind]
            rows[(f"LIMIT {cap:g}", kind)] = {
                "touches": len(z), "filled at the trigger": int((z["how"] == "trigger").sum()),
                "filled later": len(lz), "target first": int((z["how"] == "target first").sum()),
                "expired": int((z["how"] == "expired").sum()),
                "late fills R before costs": round(float(lz["r"].mean()), 3) if len(lz) else np.nan,
                "late fills R after costs": round(float(lz["net"].mean()), 3) if len(lz) else np.nan}
    return pd.DataFrame(rows).T


def verdict(o: pd.DataFrame) -> pd.DataFrame:
    """The pre-registered decision (module docstring)."""
    rt = removed_table(o)
    rows = []
    for half in ("train", "fwd"):
        x = rt.loc[(HEADLINE, half)]
        rows.append((f"1. {half}: the removed trades' R after costs", x["removed R after costs"],
                     "< 0", bool(x["removed R after costs"] < 0)))
        rows.append((f"1. {half}: removed - kept", x["removed - kept"], "< 0",
                     bool(x["removed - kept"] < 0)))
    ot = order_table(o, kinds=("round",))
    a, b = ot.loc[("round", HEADLINE), "R per touch"], ot.loc[("round", "PLAIN"), "R per touch"]
    rows.append(("2. round: R per touch, SKIP 0.5 - PLAIN", round(a - b, 4), ">= 0",
                 bool(a - b >= -1e-12)))
    out = pd.DataFrame(rows, columns=["test", "value", "rule", "passes"]).set_index("test")
    out.loc["VERDICT: adopt SKIP $0.50"] = ["", "", bool(out["passes"].all())]
    return out


def run(verbose: bool = True) -> Tuple[pd.DataFrame, pd.DataFrame]:
    m = pd.read_parquet(OUT / "fills.parquet")
    frame = G.load("Gold", "1m")
    o, check = all_orders(m, frame)
    o.to_parquet(OUT / "capped.parquet", index=False)
    if verbose:
        with pd.option_context("display.width", 250, "display.max_columns", 30):
            print(f"engine check: {check['agree'].mean():.1%} of {len(check)} plain trades walked "
                  f"on the ticks exit where the 1m study's candles say")
            for name, fn in (("verdict", verdict), ("orders", order_table),
                             ("removed", removed_table), ("limits", limit_table)):
                print(f"\n== {name}\n{fn(o).to_string()}")
    return o, check


class Capped:
    """The saved run."""
    def __init__(self):
        self.o = pd.read_parquet(OUT / "capped.parquet")

    def verdict(self):
        return verdict(self.o)

    def orders(self):
        return order_table(self.o)

    def removed(self):
        return removed_table(self.o)

    def limits(self):
        return limit_table(self.o)




# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE OLD YEARS (2026-12-01, later): does a tighter cap hold on 2006 - Jun 2024's ticks?
# ═════════════════════════════════════════════════════════════════════════════════════════════
# The user, 1 Dec: "17.5 months is too long ... build upon what works". On 2024-26 SKIP $0.10 made
# +0.147R a trade on 170 of 293 round touches (speed 3.7x the plain order's) but was not the rule
# fixed before. FIXED BEFORE ANY OLD TICK IS MEASURED:
#   - the touches: every 2006 - Jun 2024 touch of the headline trade (round_numbers_1m's saved
#     old-years trades), measured exactly as round_numbers_ticks measures 2024-26 (the trigger as
#     MT5 makes it, jump, slip, Dukascopy's spread), ticks in data/xauusd_ticks; a touch whose
#     window reaches an hour whose bid ticks do not give every old 1m candle's high and low is
#     left out;
#   - the orders: PLAIN, SKIP $0.50, $0.25, $0.10 (filled at the trigger tick), R after $0.20 +
#     the slip;
#   - SKIP $0.10 REPLACES SKIP $0.50 if its speed (trades a year x mean^2 / variance) on the ROUND
#     touches is higher in 2006-15 AND in 2016 - Jun 2024. Reported: the same with Dukascopy's
#     spread, PLAIN against SKIP $0.50 per period, the made-up touches, and a cap scaled to the
#     day's range (0.0015 DATR, $0.10 at 2024-26's typical DATR) instead of dollars.
# RESULT (fills_old_round.parquet; docs/WHAT_WORKS.md "ROUND NUMBERS, A CAPPED ORDER"): SKIP $0.10
# does NOT replace SKIP $0.50 -- speed 0.79 / 0.86 in 2006-15, 0.11 / 0.26 in 2016-24; SKIP $0.50 beats
# PLAIN in both (0.86 / 0.67, 0.26 / 0.21). Measured on the round touches as soon as their ticks were
# whole (1,494 of 1,543). With every hour in (fills_old.parquet, 6,689 of 6,887 touches): the same
# verdict; made-up levels -0.058 / -0.050R plain / capped in 2006-15, -0.065 / -0.055 in 2016-24.
OLD_PERIODS = {"2006-15": ("2006-01-01", "2016-01-01"), "2016-24": ("2016-01-01", "2024-07-01")}
OLD_CAPS = (0.50, 0.25, 0.10)
SCALED_CAP = 0.0015


def old_touches() -> pd.DataFrame:
    tr = pd.read_parquet(G.OUT / "trades_old.parquet")
    x = G._pick(tr, "1m old", "Gold", T.HEADLINE, G.HEADLINE)
    return x[x["own"]].reset_index(drop=True)


def check_hours_old(hours, m1: Optional[pd.DataFrame] = None) -> pd.DataFrame:
    """round_numbers_ticks.check_hours against the OLD 1m candles."""
    m1 = G._folder("Gold old") if m1 is None else m1
    orig = G.load
    G.load = lambda *a, **k: m1
    try:
        return T.check_hours(hours)
    finally:
        G.load = orig


def measure_old(tc: pd.DataFrame, verbose: bool = True) -> pd.DataFrame:
    """T.measure year by year (memory), then the whole-hour rule."""
    parts = []
    years = pd.to_datetime(tc["t_ns"], utc=True).dt.year
    for y in sorted(years.unique()):
        x = tc[years == y].reset_index(drop=True)
        parts.append(T.measure(x, T.load_ticks(T.hours_needed(x))))
        if verbose:
            print(f"  {y}: {len(x)} touches", flush=True)
    m = pd.concat(parts, ignore_index=True)
    check = check_hours_old(T.hours_needed(m))
    m.loc[T.not_whole(m, check), "status"] = "hour not whole"
    return m


def _speed_a_year(x: np.ndarray, years: float) -> float:
    x = np.asarray(x, float)
    return float(len(x) / years * x.mean() ** 2 / x.var(ddof=1)) if len(x) > 2 else np.nan


def old_table(m: pd.DataFrame) -> pd.DataFrame:
    """Each order per period and kind: trades, R after $0.20 + slip and on Dukascopy's spread,
    speed a year."""
    k = T.with_costs(m[m["status"] == "ok"])
    rows = {}
    for per, (a, b) in OLD_PERIODS.items():
        yrs = (pd.Timestamp(b) - pd.Timestamp(a)).days / 365.25
        lo, hi = pd.Timestamp(a, tz="UTC").value, pd.Timestamp(b, tz="UTC").value
        z = k[(k["t_ns"] >= lo) & (k["t_ns"] < hi)]
        for kind, x in (("round", z[z["grid"] == 0]), ("made-up", z[z["grid"] > 0])):
            orders = [("PLAIN", np.ones(len(x), bool))]
            orders += [(f"SKIP {c:g}", (x["jump"] <= c + 1e-9).to_numpy()) for c in OLD_CAPS]
            orders += [("SKIP 0.0015 DATR", (x["jump"] <= SCALED_CAP * x["A"] + 1e-9).to_numpy())]
            for name, keep in orders:
                y = x[keep]
                rows[(per, kind, name)] = {
                    "trades": len(y), "of touches": len(x),
                    "R after 0.20 + slip": round(float(y["R 0.20 + slip"].mean()), 3),
                    "R after Dukascopy": round(float(y["R dukascopy"].mean()), 3),
                    "speed a year": round(_speed_a_year(y["R 0.20 + slip"], yrs), 2)}
    return pd.DataFrame(rows).T


def old_verdict(t: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for per in OLD_PERIODS:
        a, b = t.loc[(per, "round", "SKIP 0.1"), "speed a year"], t.loc[(per, "round", "SKIP 0.5"),
                                                                       "speed a year"]
        rows.append((f"{per}: speed SKIP $0.10 / SKIP $0.50", f"{a:.2f} / {b:.2f}", ">", bool(a > b)))
    out = pd.DataFrame(rows, columns=["test", "value", "rule", "passes"]).set_index("test")
    out.loc["VERDICT: SKIP $0.10 replaces SKIP $0.50"] = ["", "", bool(out["passes"].all())]
    return out


def run_old(verbose: bool = True) -> pd.DataFrame:
    m = measure_old(old_touches(), verbose)
    m.to_parquet(OUT / "fills_old.parquet", index=False)
    t = old_table(m)
    if verbose:
        with pd.option_context("display.width", 250, "display.max_columns", 30):
            print(f"\n== status\n{T.status_table(m).to_string()}\n\n== verdict\n"
                  f"{old_verdict(t).to_string()}\n\n== orders\n{t.to_string()}")
    return m


if __name__ == "__main__":
    import sys
    run_old() if len(sys.argv) > 1 and sys.argv[1] == "old" else run()
