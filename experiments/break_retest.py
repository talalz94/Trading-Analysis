"""
BREAK, THEN THE STOP RUN -- enter only where the breakout trade would have been stopped (16 Nov 2026).

The user's rule: on 1m, a 5m (15m, 1h, 4h) trendline breaks. Do NOT take the breakout. Take a trade
only if price first comes back AGAINST the break and reaches the stop loss that breakout trade would
have had -- and set the new stop from that new entry. Notebook 25; data 1m, 5 markets, 2024-07 ..
2026-10, each market's Exness-like round-trip cost.

ONE BREAK, STEP BY STEP (a resistance line broken upward; a support is the mirror)
  1. The break: the first 1m close above the live line (the alerts' early break, strict lines).
     Call that close p0. The breakout trade we do NOT take: long at p0, stop at s0.
  2. Where s0 is (three ways):  candle  = the break candle's low
                                line25  = the line, minus 0.25 ATR of the line's timeframe
                                line75  = the line, minus 0.75 ATR
     R0 = p0 - s0, the breakout trade's risk.
  3. An order waits at s0 for 6 line candles (30 min for a 5m line, a day for a 4h one). It is
     cancelled if price runs 2 x R0 above p0 first: the breakout left without coming back.
  4. Price reaches s0 -- the breakout trade would have been stopped. Three ways to take it:
       retest   BUY there (the stop run is the entry: a limit order), stop f x R0 below
       fade     SELL there (the break failed: a stop order), stop f x R0 above
       reclaim  wait for a 1m close back ABOVE s0 (the sweep was rejected) inside the same
                window, buy at that close, stop f x R0 below; cancelled if price runs 2 x R0
                below s0 first
     f = 0.5, 1 or 2; target RR x the risk.
  5. Closed at the stop, the target, or after 24 line candles at the market.

THE CANDLE THAT FILLS (and a later candle reaching both the stop and the target) cannot say which
came first. fill_rule says what it counts as:
  3  the candle's own path, as MT5's "1 minute OHLC" tester draws it: a green candle went open ->
     low -> high -> close, a red one open -> high -> low -> close (THE TABLES USE THIS ONE)
  0  only what is certain: a limit is sure to have seen the candle's WORST price after it
     filled, a stop order its BEST; anything else counts only if the candle CLOSED beyond it;
     both on a later candle = the stop. Kind to stop orders, harsh on limits
  1  the trade's way, 2 against it: the two ends. A result that changes sign between them is
     decided by what happened inside one minute, which 1m candles cannot show

FILTERS (each the project's own finding): structure with / against the line timeframe's HH-HL /
LH-LL trend; the cost cap (no trade whose cost is over 10% of its risk -- "stop width in price
terms" was the one lever the regime study found); London + New York hours only (07-20 UTC); calm
(no US high-impact release within 30 minutes of the break).

THE NULLS
  immediate  the breakout trade itself (entry at p0, stop s0, target RR x R0): does waiting help?
  placebo    the same orders at RANDOM times -- the same clock time 1-30 days from each break,
             same direction, same R0 in 1m ATRs, the filters judged at that bar. No line, no
             push: does the trendline break add anything to the order mechanics?

    python -m experiments.break_retest              (~15 min: fits every line)
    python -m experiments.break_retest --reuse      (~3 min: the breaks found last time)

Results: experiments/results/break_retest/ -- breaks.parquet, grid_fill{0,1,2,3}.parquet.
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from numba import njit, prange

from experiments.level_bounce import load_market

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "experiments" / "results" / "break_retest"

MARKETS = {
    "BTC": dict(source="binance", symbol="BTCUSDT", cost=15.0),
    "Gold": dict(source="folder", folder="data/xauusd_1m", cost=0.20),
    "NAS100": dict(source="folder", folder="data/nas100_1m", cost=1.5),
    "EURUSD": dict(source="folder", folder="data/eurusd_1m", cost=0.00008),
    "USDJPY": dict(source="folder", folder="data/usdjpy_1m", cost=0.010),
}
DATA_START, DATA_END = "2024-05-01", "2026-11-01"
TRADE_FROM = "2024-07-01"
LINE_TFS = {"5m": 5, "15m": 15, "1h": 60, "4h": 240}
S0S = ("candle", "line25", "line75")
MODES = ("immediate", "retest", "fade", "reclaim")
FS = (0.5, 1.0, 2.0)
RRS = (1.0, 2.0, 3.0)
STRUCT = ("any", "with", "against")
CAPS = (0.0, 0.1)
SESSIONS = ("all", "ldn_ny")
CALM = ("all", "calm")
WAIT_CANDLES = 6                            # how long the order at s0 waits (line candles); it
                                            # is cancelled at 2 x R0 the other way (in _run)
HOLD_CANDLES = 24                           # a trade is closed after this many line candles
PLACEBOS = 3                                # placebo copies, each as many orders as the real


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE BREAKS
# ═════════════════════════════════════════════════════════════════════════════════════════════
def bar_flags(m1: pd.DataFrame, name: str, minutes: int, release_ns: np.ndarray) -> dict:
    """Per 1m candle: the line timeframe's HH-HL / LH-LL trend (from its last CLOSED candle), the
    London + New York hours, and calm (no US high-impact release within 30 minutes)."""
    from experiments.fvg_magnet import resample
    from quant.indicators.structure import add_zigzag_structure
    F = resample(m1, minutes, name)
    trend = add_zigzag_structure(F[["open", "high", "low", "close"]].copy(),
                                 atr_mult=3.5)["zz_trend"].to_numpy()
    opens = F["open_time"].astype("int64").to_numpy()
    t1 = m1["open_time"].astype("int64").to_numpy()
    jj = np.searchsorted(opens, t1, side="right") - 2
    tr = np.where(jj >= 0, trend[np.clip(jj, 0, len(F) - 1)], 0)
    hour = pd.to_datetime(t1, utc=True).hour
    near = np.full(len(t1), np.inf)
    if len(release_ns):
        pos = np.searchsorted(release_ns, t1)
        for off in (-1, 0):
            p = np.clip(pos + off, 0, len(release_ns) - 1)
            near = np.minimum(near, np.abs(release_ns[p] - t1) / 6e10)
    return {"trend": tr.astype(np.int64), "ldn_ny": np.asarray((hour >= 7) & (hour < 20)),
            "calm": near > 30, "t1": t1}


def breaks(name: str, m1: pd.DataFrame, tfn: str, minutes: int, flags: dict,
           atr1: np.ndarray) -> pd.DataFrame:
    """Every early break of a strict line of that timeframe on 1m closes, with what the variants
    and filters need: p0, R0 for each s0 rule, the 1m ATR and the bar's flags."""
    from experiments.early_break_study import events_for
    ev = events_for(name, m1, tfn, minutes, base_min=1)
    ev = ev[ev["signal"] == "early"].sort_values("k").reset_index(drop=True)
    if ev.empty:
        return ev
    k = ev["k"].to_numpy(np.int64)
    c, h, l = (m1[x].to_numpy(float) for x in ("close", "high", "low"))
    d = ev["dir"].to_numpy(np.int64)
    p0 = c[k]
    A = ev["atr"].to_numpy(float)
    lvl = ev["level"].to_numpy(float)
    out = pd.DataFrame({"k": k, "d": d, "p0": p0, "atr_L": A, "t_ns": flags["t1"][k],
                        "trend": flags["trend"][k] * d,       # +1 = the break goes WITH it
                        "ldn_ny": flags["ldn_ny"][k], "calm": flags["calm"][k],
                        "atr_1m": atr1[k]})
    out["r0_candle"] = np.where(d > 0, p0 - l[k], h[k] - p0)
    out["r0_line25"] = d * (p0 - (lvl - d * 0.25 * A))
    out["r0_line75"] = d * (p0 - (lvl - d * 0.75 * A))
    out["tf"] = tfn
    return out


def placebos(m1: pd.DataFrame, ev: pd.DataFrame, flags: dict, atr1: np.ndarray,
             seed: int) -> pd.DataFrame:
    """The same breaks moved to the candle at the same clock time 1-30 days away: same direction,
    same R0 in 1m ATRs, no trendline -- and the filters judged THERE (that bar's trend, hours and
    news), so a filtered placebo is the filter's own rule without the trendline."""
    if ev.empty:
        return ev
    c = m1["close"].to_numpy(float)
    t1 = flags["t1"]
    n = len(c)
    rng = np.random.default_rng(seed)
    parts = []
    for q in range(PLACEBOS):
        days = rng.integers(1, 31, len(ev)) * rng.choice([-1, 1], len(ev))
        tq = ev["t_ns"].to_numpy() + days * 86400 * 10**9
        kq = np.clip(np.searchsorted(t1, tq, side="left"), 300, n - 2).astype(np.int64)
        d = ev["d"].to_numpy(np.int64)
        p = pd.DataFrame({"k": kq, "d": d, "p0": c[kq], "atr_L": ev["atr_L"].to_numpy(),
                          "t_ns": t1[kq], "trend": flags["trend"][kq] * d,
                          "ldn_ny": flags["ldn_ny"][kq], "calm": flags["calm"][kq],
                          "atr_1m": atr1[kq]})
        scale = atr1[kq] / ev["atr_1m"].to_numpy()
        for s in S0S:
            p[f"r0_{s}"] = ev[f"r0_{s}"].to_numpy() * scale
        p["tf"] = ev["tf"].to_numpy()
        p["placebo"] = q
        parts.append(p)
    return pd.concat(parts, ignore_index=True).sort_values("k").reset_index(drop=True)


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE SIMULATOR -- one order or trade at a time per market
# ═════════════════════════════════════════════════════════════════════════════════════════════
@njit(cache=True, nogil=True)
def _first(a1, a2, a3, dn, stop, target):
    """Price walking a1 -> a2 -> a3 in straight lines: 1 if it crosses the stop first, 2 the
    target, 0 neither."""
    if (dn > 0 and a1 <= stop) or (dn < 0 and a1 >= stop):
        return 1
    if (dn > 0 and a1 >= target) or (dn < 0 and a1 <= target):
        return 2
    if (dn > 0 and a2 <= stop) or (dn < 0 and a2 >= stop):
        return 1
    if (dn > 0 and a2 >= target) or (dn < 0 and a2 <= target):
        return 2
    if (dn > 0 and a3 <= stop) or (dn < 0 and a3 >= stop):
        return 1
    if (dn > 0 and a3 >= target) or (dn < 0 and a3 <= target):
        return 2
    return 0


@njit(cache=True, nogil=True)
def _run(o, h, l, c, q, nq, ev_k, ev_d, ev_p0, ev_r0, ev_ok, mode, f, rr, cap, cost, wait,
         hold, fill_rule, rec, r_k, r_x, r_r, r_c):
    """One variant over a market's breaks. mode 0 immediate / 1 retest / 2 fade / 3 reclaim;
    fill_rule 0 certain only / 1 the trade's way / 2 against it / 3 the candle's own path (module
    docstring). Returns per quarter [breaks considered, trades, gross R, net R, wins], and how
    many trades it recorded."""
    agg = np.zeros((5, nq))
    n = c.shape[0]
    busy = -1
    nrec = 0
    for e in range(ev_k.shape[0]):
        k = ev_k[e]
        if not ev_ok[e] or k <= busy or k >= n - 2:
            continue
        d = ev_d[e]
        p0 = ev_p0[e]
        r0 = ev_r0[e]
        if not (r0 > 0):
            continue
        risk = r0 if mode == 0 else f * r0
        if cap > 0 and cost > cap * risk:
            continue                                   # too tight for the cost: no order at all
        agg[0, q[k]] += 1
        s0 = p0 - d * r0
        dn = d                                         # the breakout trade itself: at the close
        entry = p0
        j0 = k
        j = k + 1
        if mode != 0:
            cancel = p0 + d * 2.0 * r0
            last = min(n, k + 1 + wait)
            fill = -1
            while j < last:
                if (d > 0 and h[j] >= cancel) or (d < 0 and l[j] <= cancel):
                    break                              # the breakout left without coming back
                if (d > 0 and l[j] <= s0) or (d < 0 and h[j] >= s0):
                    fill = j
                    break
                j += 1
            if fill < 0:
                busy = min(j, n - 1)
                continue
            if mode == 3:                              # reclaim: a 1m close back over s0
                deep = s0 - d * 2.0 * r0
                rc = -1
                j = fill
                while j < last:
                    if j > fill and ((d > 0 and l[j] <= deep) or (d < 0 and h[j] >= deep)):
                        break                          # the sweep became a fall: no trade
                    if (d > 0 and c[j] > s0) or (d < 0 and c[j] < s0):
                        rc = j
                        break
                    j += 1
                if rc < 0:
                    busy = min(j, n - 1)
                    continue
                entry = c[rc]
                j0 = rc
                j = rc + 1
            else:
                entry = min(o[fill], s0) if d > 0 else max(o[fill], s0)
                dn = d if mode == 1 else -d
                j0 = fill
                j = fill + 1
        stop = entry - dn * risk
        target = entry + dn * rr * risk
        px = np.nan
        x = j0
        if mode == 1 or mode == 2:
            # THE FILL CANDLE. A limit (retest) filled as price came AGAINST the trade, so the
            # candle's worst price is sure to come after the fill and its best may have come
            # before; a stop order (fade) the other way round. What is not sure counts only if
            # the candle CLOSED beyond it, unless fill_rule says otherwise. An open already past
            # s0 filled there, and then the whole candle came after.
            fl = j0
            adverse = (dn > 0 and l[fl] <= stop) or (dn < 0 and h[fl] >= stop)
            favour = (dn > 0 and h[fl] >= target) or (dn < 0 and l[fl] <= target)
            gap = (d > 0 and o[fl] <= s0) or (d < 0 and o[fl] >= s0)
            if fill_rule == 3:
                # the candle's own path, as MT5's "1 minute OHLC" tester draws it: a green
                # candle went open -> low -> high -> close, a red one open -> high -> low ->
                # close. Walk what is left of it after the fill.
                bull = c[fl] >= o[fl]
                if gap or (d > 0 and bull) or (d < 0 and not bull):
                    if bull:                           # filled at the open or on the way to
                        a1, a2, a3 = l[fl], h[fl], c[fl]   # the low (the high came after)
                    else:
                        a1, a2, a3 = h[fl], l[fl], c[fl]
                elif d > 0:                            # red: open -> high -> low (filled on
                    a1, a2, a3 = l[fl], c[fl], c[fl]       # the way down) -> close
                else:                                  # green: open -> low -> high (filled on
                    a1, a2, a3 = h[fl], c[fl], c[fl]       # the way up) -> close
                w = _first(a1, a2, a3, dn, stop, target)
                if w == 1:
                    px = stop
                elif w == 2:
                    px = target
            else:
                if gap:
                    a_ok = adverse
                    f_ok = favour
                elif mode == 1:
                    a_ok = adverse
                    f_ok = favour if fill_rule == 1 else (
                        (dn > 0 and c[fl] >= target) or (dn < 0 and c[fl] <= target))
                else:
                    a_ok = adverse if fill_rule == 2 else (
                        (dn > 0 and c[fl] <= stop) or (dn < 0 and c[fl] >= stop))
                    f_ok = favour
                if a_ok and f_ok:
                    px = target if fill_rule == 1 else stop
                elif a_ok:
                    px = stop
                elif f_ok:
                    px = target
        if px != px:                                   # manage from candle j on
            end = min(n, j0 + 1 + hold)
            while j < end:
                if (dn > 0 and o[j] <= stop) or (dn < 0 and o[j] >= stop):
                    px = o[j]
                    x = j
                    break
                if (dn > 0 and o[j] >= target) or (dn < 0 and o[j] <= target):
                    px = o[j]
                    x = j
                    break
                hs = (dn > 0 and l[j] <= stop) or (dn < 0 and h[j] >= stop)
                ht = (dn > 0 and h[j] >= target) or (dn < 0 and l[j] <= target)
                if hs and ht:
                    if fill_rule == 3:                 # green: the low came first
                        low_first = c[j] >= o[j]
                        px = stop if low_first == (dn > 0) else target
                    else:
                        px = target if fill_rule == 1 else stop
                    x = j
                    break
                if hs:
                    px = stop
                    x = j
                    break
                if ht:
                    px = target
                    x = j
                    break
                j += 1
            if px != px:
                x = end - 1
                px = c[x]
        g = (px - entry) * dn / risk
        cr = cost / risk
        agg[1, q[j0]] += 1
        agg[2, q[j0]] += g
        agg[3, q[j0]] += g - cr
        if g - cr > 0:
            agg[4, q[j0]] += 1
        if rec and nrec < r_k.shape[0]:
            r_k[nrec] = j0
            r_x[nrec] = x
            r_r[nrec] = g
            r_c[nrec] = cr
            nrec += 1
        busy = x
    return agg, nrec


@njit(cache=True, parallel=True)
def _grid(o, h, l, c, q, nq, ev_k, ev_d, ev_p0, R0, OK, cfg, cost, wait, hold, fill_rule):
    """cfg rows: s0 index, filter index, mode, f, rr, cap."""
    nc = cfg.shape[0]
    out = np.zeros((nc, 5, nq))
    di = np.zeros(1, np.int64)
    df = np.zeros(1)
    for z in prange(nc):
        agg, _ = _run(o, h, l, c, q, nq, ev_k, ev_d, ev_p0, R0[int(cfg[z, 0])],
                      OK[int(cfg[z, 1])], int(cfg[z, 2]), cfg[z, 3], cfg[z, 4], cfg[z, 5], cost,
                      wait, hold, fill_rule, False, di, di, df, df)
        out[z] = agg
    return out


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE GRID
# ═════════════════════════════════════════════════════════════════════════════════════════════
def filters() -> List[tuple]:
    return [(s, cap, se, ca) for s in STRUCT for cap in CAPS for se in SESSIONS for ca in CALM]


def config_rows() -> pd.DataFrame:
    rows = []
    for si, s0 in enumerate(S0S):
        for fi, (st, cap, se, ca) in enumerate(filters()):
            for mi, mode in enumerate(MODES):
                for f in ((1.0,) if mode == "immediate" else FS):
                    for rr in RRS:
                        rows.append(dict(s0=s0, si=si, fi=fi, struct=st, cap=cap, session=se,
                                         calm=ca, mode=mode, mi=mi, f=f, rr=rr))
    return pd.DataFrame(rows)


def _masks(ev: pd.DataFrame) -> np.ndarray:
    """One boolean mask per filter combination (the cap is applied in the simulator)."""
    out = []
    for st, cap, se, ca in filters():
        m = np.ones(len(ev), bool)
        if st == "with":
            m &= ev["trend"].to_numpy() > 0
        elif st == "against":
            m &= ev["trend"].to_numpy() < 0
        if se == "ldn_ny":
            m &= ev["ldn_ny"].to_numpy()
        if ca == "calm":
            m &= ev["calm"].to_numpy()
        out.append(m)
    return np.array(out)


def quarters(m1: pd.DataFrame):
    p = m1["open_time"].dt.tz_convert("UTC").dt.tz_localize(None).dt.to_period("Q").astype(str)
    names = sorted(p.unique())
    idx = {s: i for i, s in enumerate(names)}
    return p.map(idx).to_numpy(np.int64), names


def run_events(m1, ev, rows, cost, minutes, q, qn, fill_rule: int = 0) -> pd.DataFrame:
    o, h, l, c = (m1[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    R0 = np.stack([ev[f"r0_{s}"].to_numpy(float) for s in S0S])
    OK = _masks(ev)
    cfg = rows[["si", "fi", "mi", "f", "rr", "cap"]].to_numpy(float)
    wait = WAIT_CANDLES * minutes
    hold = HOLD_CANDLES * minutes
    out = _grid(o, h, l, c, q, len(qn), ev["k"].to_numpy(np.int64), ev["d"].to_numpy(np.int64),
                ev["p0"].to_numpy(float), R0, OK, cfg, float(cost), int(wait), int(hold),
                int(fill_rule))
    nc, _, nqq = out.shape
    rep = rows.loc[rows.index.repeat(nqq)].reset_index(drop=True)
    rep["quarter"] = np.tile(qn, nc)
    for i, name in enumerate(("breaks", "trades", "gross", "net", "wins")):
        rep[name] = out[:, i, :].reshape(-1)
    return rep


def release_times() -> np.ndarray:
    from quant.news import load_events
    ev = load_events()
    ev = ev[(ev["currency"] == "USD") & ev["level"].isin(["high", "critical"])
            & ev["time_q"].isin(["exact", "official", "typical"])]
    t = pd.to_datetime(ev["t"], utc=True)
    return np.sort(t.astype("int64").to_numpy())


HEADLINE_RULE = 3                           # the tables use the candle-path fill rule


def grid_path(fill_rule: int = HEADLINE_RULE) -> Path:
    return OUT / f"grid_fill{fill_rule}.parquet"


def run(markets: Optional[List[str]] = None, verbose: bool = True, fill_rules=(3, 0, 1, 2),
        reuse: bool = False) -> pd.DataFrame:
    """Every variant on every market and line timeframe, real and placebo, once per fill rule
    (each saved to its own file). reuse=True takes the breaks an earlier run saved instead of
    fitting every line again -- the slow half. Returns the first fill rule's grid."""
    from quant.indicators.volatility import atr
    OUT.mkdir(parents=True, exist_ok=True)
    rows = config_rows()
    rel = release_times()
    saved = pd.read_parquet(OUT / "breaks.parquet") if reuse else None
    parts: Dict[int, list] = {r: [] for r in fill_rules}
    evs = []
    for name in markets or list(MARKETS):
        t0 = time.perf_counter()
        m = MARKETS[name]
        m1 = load_market(m, DATA_START, DATA_END)
        q, qn = quarters(m1)
        start = int((m1["open_time"] < pd.Timestamp(TRADE_FROM, tz="UTC")).sum())
        atr1 = atr(m1, 14).to_numpy()
        for tfn, minutes in LINE_TFS.items():
            flags = bar_flags(m1, name, minutes, rel)
            if saved is not None:
                ev = saved[(saved["market"] == name) & (saved["tf"] == tfn)]
                ev = ev.drop(columns="market").reset_index(drop=True)
                if len(ev) and not np.allclose(m1["close"].to_numpy()[ev["k"].to_numpy()],
                                               ev["p0"].to_numpy()):
                    raise ValueError(f"{name} {tfn}: the saved breaks do not sit on these "
                                     "candles -- run without reuse")
            else:
                ev = breaks(name, m1, tfn, minutes, flags, atr1)
                if not ev.empty:
                    ev = ev[ev["k"] >= start].reset_index(drop=True)
            if ev.empty:
                continue
            ev["market"] = name
            evs.append(ev)
            pl = placebos(m1, ev, flags, atr1, seed=minutes)
            pl = pl[pl["k"] >= start].reset_index(drop=True)
            sets = [("real", ev)] + [
                (f"placebo{i}", pl[pl["placebo"] == i].reset_index(drop=True))
                for i in range(PLACEBOS)]
            for kind, e in sets:
                for r in fill_rules:
                    res = run_events(m1, e, rows, m["cost"], minutes, q, qn, r)
                    res["market"], res["tf"], res["kind"] = name, tfn, kind
                    parts[r].append(res)
            if verbose:
                print(f"  {name} {tfn}: {len(ev):,} breaks  ({time.perf_counter() - t0:.0f}s)",
                      flush=True)
    for r in fill_rules:
        pd.concat(parts[r], ignore_index=True).to_parquet(grid_path(r), index=False)
    if saved is None:
        pd.concat(evs, ignore_index=True).to_parquet(OUT / "breaks.parquet", index=False)
    return load_grid(fill_rules[0])


def load_grid(fill_rule: int = HEADLINE_RULE) -> pd.DataFrame:
    return pd.read_parquet(grid_path(fill_rule))


# ═════════════════════════════════════════════════════════════════════════════════════════════
# READING THE GRID
# ═════════════════════════════════════════════════════════════════════════════════════════════
TRAIN_Q = ("2024Q3", "2025Q2")
FWD_Q = ("2025Q3", "2026Q4")
KEY = ["kind", "market", "tf", "s0", "struct", "cap", "session", "calm", "mode", "f", "rr"]
MIN_TRADES = 40


def summary(grid: pd.DataFrame) -> pd.DataFrame:
    """One row per variant: breaks, trades, R per trade before / after costs in each half, win
    rate, quarters with a positive net. kind = real, placebo0..2 (each copy the size of the real
    breaks) and placebo (the copies together)."""
    pl = grid[grid["kind"].str.startswith("placebo")]
    g = pd.concat([grid, pl.assign(kind="placebo")], ignore_index=True)
    g["half"] = np.where(g["quarter"].between(*TRAIN_Q), "train",
                         np.where(g["quarter"].between(*FWD_Q), "fwd", "-"))
    g = g[g["half"] != "-"]
    a = (g.groupby(KEY + ["half"])[["breaks", "trades", "gross", "net", "wins"]].sum()
         .unstack("half"))
    a.columns = [f"{x}_{y}" for x, y in a.columns]
    for hh in ("train", "fwd"):
        n = a[f"trades_{hh}"].replace(0, np.nan)
        a[f"gross_{hh}"] = a[f"gross_{hh}"] / n
        a[f"net_{hh}"] = a[f"net_{hh}"] / n
        a[f"win_{hh}"] = a[f"wins_{hh}"] / n
    tot = g.groupby(KEY)[["breaks", "trades", "gross", "net"]].sum()
    a["breaks"], a["trades"] = tot["breaks"], tot["trades"]
    a["fill"] = tot["trades"] / tot["breaks"].replace(0, np.nan)
    a["gross_all"] = tot["gross"] / tot["trades"].replace(0, np.nan)
    a["net_all"] = tot["net"] / tot["trades"].replace(0, np.nan)
    qp = (g[g["trades"] > 0].assign(pos=lambda d: d["net"] > 0).groupby(KEY)["pos"]
          .agg(["sum", "count"]))
    a["q_pos"] = qp["sum"].astype(int).astype(str) + "/" + qp["count"].astype(str)
    keep = ["breaks", "trades", "fill", "trades_train", "trades_fwd", "gross_train", "gross_fwd",
            "net_train", "net_fwd", "net_all", "gross_all", "win_fwd", "q_pos"]
    return a[keep].reset_index()


def _w(x: pd.DataFrame, col: str, n: str) -> float:
    m = x[col].notna() & (x[n] > 0)
    return float(np.average(x.loc[m, col], weights=x.loc[m, n])) if m.any() else np.nan


def _plain(s: pd.DataFrame, cap: float = 0.0) -> pd.DataFrame:
    return s[(s["struct"] == "any") & (s["cap"] == cap) & (s["session"] == "all")
             & (s["calm"] == "all")]


def overview(s: pd.DataFrame, cap: float = 0.0) -> pd.DataFrame:
    """No filters (but the cost cap, if given), every s0 / f / target pooled, five markets: per
    line timeframe and way in, the share of breaks that came back to s0, R per trade before and
    after costs, real vs the placebo (same order, random time)."""
    d = _plain(s, cap)
    rows = {}
    for (tf, mode), x in d.groupby(["tf", "mode"]):
        r, p = x[x["kind"] == "real"], x[x["kind"] == "placebo"]
        rows[(tf, mode)] = {
            "breaks": int(r["breaks"].sum() / max(1, r.groupby(["s0", "f", "rr"]).ngroups)),
            "came back to s0": round(r["trades"].sum() / max(1, r["breaks"].sum()), 3),
            "R before costs": round(_w(r, "gross_all", "trades"), 3),
            "R after costs": round(_w(r, "net_all", "trades"), 3),
            "placebo before": round(_w(p, "gross_all", "trades"), 3),
            "placebo after": round(_w(p, "net_all", "trades"), 3),
            "train after": round(_w(r, "net_train", "trades_train"), 3),
            "fwd after": round(_w(r, "net_fwd", "trades_fwd"), 3)}
    t = pd.DataFrame(rows).T
    t.index.names = ["line tf", "way in"]
    return t.reindex(list(LINE_TFS), level=0)


def detail(s: pd.DataFrame, tf: str = "5m") -> pd.DataFrame:
    """One line timeframe, no filters, markets pooled: every s0 / way in / f / target."""
    d = _plain(s)
    d = d[d["tf"] == tf]
    rows = {}
    for key, x in d.groupby(["s0", "mode", "f", "rr"]):
        r, p = x[x["kind"] == "real"], x[x["kind"] == "placebo"]
        rows[key] = {"trades": int(r["trades"].sum()),
                     "before costs": round(_w(r, "gross_all", "trades"), 3),
                     "after costs": round(_w(r, "net_all", "trades"), 3),
                     "train": round(_w(r, "net_train", "trades_train"), 3),
                     "fwd": round(_w(r, "net_fwd", "trades_fwd"), 3),
                     "placebo after": round(_w(p, "net_all", "trades"), 3)}
    t = pd.DataFrame(rows).T
    t.index.names = ["s0", "way in", "f", "target R"]
    return t


def filters_view(s: pd.DataFrame, mode: str = "fade") -> pd.DataFrame:
    """What each filter does to R per trade after costs (real breaks), all else pooled."""
    d = s[(s["kind"] == "real") & (s["mode"] == mode)]
    rows = {}
    for col, vals in (("struct", STRUCT), ("cap", CAPS), ("session", SESSIONS), ("calm", CALM)):
        for v in vals:
            x = d[d[col] == v]
            rows[(col, v)] = {"trades/setting": round(x["trades"].mean(), 1),
                              "train": round(_w(x, "net_train", "trades_train"), 3),
                              "fwd": round(_w(x, "net_fwd", "trades_fwd"), 3)}
    return pd.DataFrame(rows).T


def _copies(s: pd.DataFrame) -> List[str]:
    return sorted(k for k in s["kind"].unique() if k.startswith("placebo") and k != "placebo")


def chance(s: pd.DataFrame) -> pd.DataFrame:
    """Settings with MIN_TRADES+ trades in each half that made money after costs in BOTH: the
    real breaks against each placebo copy (the same number of orders, at random times) -- the
    count luck alone gives this grid."""
    rows = {}
    for mode, x in s.groupby("mode"):
        x = x[(x["trades_train"] >= MIN_TRADES) & (x["trades_fwd"] >= MIN_TRADES)]
        both = (x["net_train"] > 0) & (x["net_fwd"] > 0)
        cp = [(x["kind"] == k) for k in _copies(s)]
        rows[mode] = {"settings": int((x["kind"] == "real").sum()),
                      "positive both": int((both & (x["kind"] == "real")).sum()),
                      "placebo settings": round(np.mean([m.sum() for m in cp]), 1),
                      "placebo positive both": round(np.mean([(both & m).sum() for m in cp]), 1)}
    t = pd.DataFrame(rows).T
    t["share"] = (t["positive both"] / t["settings"].replace(0, np.nan)).round(3)
    t["placebo share"] = (t["placebo positive both"]
                          / t["placebo settings"].replace(0, np.nan)).round(3)
    return t.reindex([m for m in MODES if m in t.index])


def pooled(grid: pd.DataFrame) -> pd.DataFrame:
    """summary() with the five markets added together: each setting as one portfolio."""
    return summary(grid.assign(market="all"))


def picks(s: pd.DataFrame, n: int = 10, kind: str = "real",
          mode: Optional[str] = None) -> pd.DataFrame:
    """The n best settings on TRAIN (after costs, MIN_TRADES+ trades in each half), with what
    they did forward. The placebo's own picks are the luck baseline for picking."""
    d = s[(s["kind"] == kind) & (s["trades_train"] >= MIN_TRADES)
          & (s["trades_fwd"] >= MIN_TRADES)]
    d = d[d["mode"] == mode] if mode else d[d["mode"] != "immediate"]
    cols = ["market", "tf", "s0", "mode", "f", "rr", "struct", "cap", "session", "calm",
            "trades_train", "trades_fwd", "net_train", "net_fwd", "win_fwd", "q_pos"]
    return d.sort_values("net_train", ascending=False).head(n)[cols].round(3)


def selection(s: pd.DataFrame, tops=(1, 5, 20, 100)) -> pd.DataFrame:
    """Pick the best settings on train and hold them forward -- the real breaks against each
    placebo copy picked the same way (their average). Forward R per trade after costs,
    trade-weighted over the picks."""
    rows = {}
    for mode in MODES:
        p = picks(s, max(tops), "real", mode)
        rows[(mode, "real")] = {f"top {t}": round(_w(p.head(t), "net_fwd", "trades_fwd"), 3)
                                for t in tops}
        cps = [picks(s, max(tops), k, mode) for k in _copies(s)]
        rows[(mode, "placebo")] = {
            f"top {t}": round(np.nanmean([_w(p.head(t), "net_fwd", "trades_fwd") for p in cps]), 3)
            for t in tops}
    t = pd.DataFrame(rows).T
    t.index.names = ["way in", "breaks"]
    return t


def fill_bounds(sums: Dict[int, pd.DataFrame]) -> pd.DataFrame:
    """No filters, markets and settings pooled: R per trade after costs under each fill rule
    (0 only what is certain, 1 the trade's way, 2 against it), real and placebo."""
    cols: Dict[tuple, dict] = {}
    for r, s in sums.items():
        for (tf, mode, kind), x in _plain(s).groupby(["tf", "mode", "kind"]):
            cols.setdefault((tf, mode), {})[f"{kind} {r}"] = round(_w(x, "net_all", "trades"), 3)
    t = pd.DataFrame(cols).T
    t.index.names = ["line tf", "way in"]
    order = [f"{k} {r}" for k in ("real", "placebo") for r in sorted(sums)]
    return t[[c for c in order if c in t.columns]].reindex(list(LINE_TFS), level=0)


def by_market(s: pd.DataFrame, mode: str = "retest") -> pd.DataFrame:
    """One way in, no filters, every s0 / f / target pooled: R per trade after costs per market
    and line timeframe, train and forward, and the placebo beside it."""
    d = _plain(s)
    d = d[d["mode"] == mode]
    rows = {}
    for (mk, tf), x in d.groupby(["market", "tf"]):
        r, p = x[x["kind"] == "real"], x[x["kind"] == "placebo"]
        rows[(mk, tf)] = {"trades": int(r["trades"].sum()),
                          "before costs": round(_w(r, "gross_all", "trades"), 3),
                          "train": round(_w(r, "net_train", "trades_train"), 3),
                          "fwd": round(_w(r, "net_fwd", "trades_fwd"), 3),
                          "placebo before": round(_w(p, "gross_all", "trades"), 3),
                          "placebo after": round(_w(p, "net_all", "trades"), 3)}
    t = pd.DataFrame(rows).T
    t.index.names = ["market", "line tf"]
    return t.reindex(list(LINE_TFS), level=1)


_M1: Dict[str, pd.DataFrame] = {}


def trades_of(row: dict, fill_rule: int = 0) -> pd.DataFrame:
    """Every trade of one real setting; market "all" = each market's, together."""
    if row["market"] == "all":
        return pd.concat([trades_of({**row, "market": mk}, fill_rule) for mk in MARKETS],
                         ignore_index=True)
    m = MARKETS[row["market"]]
    if row["market"] not in _M1:
        _M1[row["market"]] = load_market(m, DATA_START, DATA_END)
    m1 = _M1[row["market"]]
    q, qn = quarters(m1)
    minutes = LINE_TFS[row["tf"]]
    ev = pd.read_parquet(OUT / "breaks.parquet")
    ev = ev[(ev["market"] == row["market"]) & (ev["tf"] == row["tf"])].reset_index(drop=True)
    i = filters().index((row["struct"], row["cap"], row["session"], row["calm"]))
    ok = _masks(ev)[i]
    cap = 10**6
    rk, rx = np.zeros(cap, np.int64), np.zeros(cap, np.int64)
    rr_, rc = np.zeros(cap), np.zeros(cap)
    o, h, l, c = (m1[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    _, k = _run(o, h, l, c, q, len(qn), ev["k"].to_numpy(np.int64), ev["d"].to_numpy(np.int64),
                ev["p0"].to_numpy(float), ev[f"r0_{row['s0']}"].to_numpy(float), ok,
                MODES.index(row["mode"]), float(row["f"]), float(row["rr"]), float(row["cap"]),
                float(m["cost"]), WAIT_CANDLES * minutes, HOLD_CANDLES * minutes,
                int(fill_rule), True, rk, rx, rr_, rc)
    t = m1["open_time"].to_numpy()
    out = pd.DataFrame({"entry_i": rk[:k], "exit_i": rx[:k], "r_gross": rr_[:k],
                        "r_cost": rc[:k]})
    out["r_net"] = out["r_gross"] - out["r_cost"]
    out["entry_time"] = t[out["entry_i"]]
    out["quarter"] = np.array(qn)[q[out["entry_i"]]]
    out["market"] = row["market"]
    return out


def trim(t: pd.DataFrame, ks=(0, 5, 10, 20)) -> pd.Series:
    r = np.sort(t["r_net"].to_numpy())
    return pd.Series({f"best {k} removed": round(r[:len(r) - k].mean(), 3) if len(r) > k
                      else np.nan for k in ks})


def trimmed(s: pd.DataFrame, n: int = 5, mode: Optional[str] = None,
            ks=(0, 5, 10, 20)) -> pd.DataFrame:
    """The n best settings on train, FORWARD trades only, with their best k trades removed: a
    result that lives on a handful of big winners is not one."""
    p = picks(s, n, "real", mode)
    rows = []
    for _, row in p.iterrows():
        t = trades_of(row.to_dict())
        t = t[t["quarter"].between(*FWD_Q)]
        rows.append({**{c: row[c] for c in ("market", "tf", "s0", "mode", "f", "rr", "struct",
                                            "cap", "session", "calm")},
                     "fwd trades": len(t), **trim(t, ks).to_dict()})
    return pd.DataFrame(rows)


class Study:
    """Every table notebook 25 shows. s = per market, p = the five markets pooled."""

    def __init__(self, grids: Dict[int, pd.DataFrame]):
        self.grids = grids
        self.s = summary(grids[HEADLINE_RULE])
        self.p = pooled(grids[HEADLINE_RULE])

    def overview(self, cap=0.0):
        return overview(self.s, cap)

    def detail(self, tf="5m"):
        return detail(self.s, tf)

    def filters(self, mode="retest"):
        return filters_view(self.s, mode)

    def chance(self, pooled=False):
        return chance(self.p if pooled else self.s)

    def picks(self, n=10, kind="real", mode=None, pooled=False):
        return picks(self.p if pooled else self.s, n, kind, mode)

    def selection(self, pooled=False):
        return selection(self.p if pooled else self.s)

    def bounds(self):
        return fill_bounds({r: summary(g) for r, g in self.grids.items()})

    def by_market(self, mode="retest"):
        return by_market(self.s, mode)

    def trimmed(self, n=5, mode=None, pooled=True):
        return trimmed(self.p if pooled else self.s, n, mode)


# what notebook 25's config may restate (its name -> this module's)
CONFIG_NAMES = {"MARKETS": "MARKETS", "TRAIN": "TRAIN_Q", "FORWARD": "FWD_Q",
                "MIN_TRADES": "MIN_TRADES"}


def study(cfg) -> Study:
    """Notebook 25. The config's costs only count with RERUN = True: the saved results were
    run with the costs of their day."""
    g = globals()
    for theirs, ours in CONFIG_NAMES.items():
        if hasattr(cfg, theirs):
            g[ours] = getattr(cfg, theirs)
    if cfg.RERUN:
        run(reuse=getattr(cfg, "REUSE_BREAKS", True))
    return Study({r: load_grid(r) for r in (3, 0, 1, 2) if grid_path(r).exists()})


if __name__ == "__main__":
    import sys
    run(reuse="--reuse" in sys.argv)
