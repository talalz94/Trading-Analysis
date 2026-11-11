"""
LEVEL BOUNCE -- a resting limit order AT a level, assuming price bounces off it (notebook 24).

The idea, as asked (11 Nov 2026): on 1-minute candles, BUY a support / SELL a resistance -- a swing
low, a role-reversal high, a Fibonacci pullback, an S/R zone, a trendline, yesterday's low -- with
a TIGHT stop just beyond it and a FAR target, so a low win rate can still pay. Optionally only
WITH the higher-timeframe structure (HH + HL for longs, LH + LL for shorts) and only EARLY in it
(the first or second higher low, not the fifth). Five markets, several stops, targets and ways of
managing the trade, with each market's own costs. For MT5 / Exness later: every rule here is
causal and bar-by-bar, so it can be run live as written.

HOW A TRADE WORKS (a long; a short is the mirror)
  1. The level comes from the SETUP timeframe (5m or 15m), known only once that candle has closed.
  2. The order is ARMED once a 1m candle sits wholly above the level by `away` x ATR: price came
     down TO the level rather than already sitting on it.
  3. A buy limit rests at the level. A 1m low at or below it fills it (at the open if the candle
     opened below: a gap).
  4. Stop = level - stop_k x ATR(setup timeframe). Target = entry + RR x risk.
  5. Managed by one of: fixed (stop + target), be (stop to entry once +1R), trail (after +1R the
     stop follows the best price 1R behind), time (closed after `time_bars` minutes).
  6. Re-armed only after price moves `away` above the level again: one trade per approach.

WHAT ONE 1m CANDLE CANNOT TELL: the order of its high and low. On the candle that fills, the stop
is certain if the low reaches it (price passed the level on the way down); the target counts only
if the candle CLOSES beyond it. On later candles, a candle touching both counts as the STOP
(`conservative`); the optimistic reading is a separate run. Tight stops make this matter, so
results report how many trades it decided.

THE TWO NULLS (CLAUDE.md: every entry competes against a metronome; WHAT_WORKS: S/R zones were no
better than the same zone moved 1-3 ATR):
  shifted   the same orders at FAKE levels, `shift` x ATR above and below the real one. If they do
            as well, the level carries no information.
  metronome a market order every `every` minutes on the side the filter allows, the same stop
            distance, target and management. If it does as well, waiting for a level adds nothing.
OUTSIDE THE BOX: `reclaim` (wait for a 1m candle to trade through the level and CLOSE back, stop
under that candle) and `break` (assume NO bounce: trade the close through the level).

    python -m experiments.level_bounce            (the full grid; minutes)
"""
from __future__ import annotations

import time
from pathlib import Path
from types import SimpleNamespace
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from numba import njit, prange

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "experiments" / "results" / "level_bounce"

LEVELS = ("hl", "rr", "fib50", "fib618", "sr", "tl", "pd")
FILTERS = ("any", "with", "early", "late", "counter")
MGMT = ("fixed", "be", "trail", "time")
MODES = ("limit", "reclaim", "break", "metronome")


# ═════════════════════════════════════════════════════════════════════════════════════════════
# DATA
# ═════════════════════════════════════════════════════════════════════════════════════════════
def load_market(m: dict, start: str, end: str) -> pd.DataFrame:
    """1m candles for one market: open_time (UTC) + open/high/low/close, sorted, unique."""
    src = m["source"]
    if src == "binance":
        from quant.data import get_ohlcv
        df = get_ohlcv(m["symbol"], "1m", start=start, end=end, source="binance", tz="UTC")
    elif src == "folder":
        from experiments.dukascopy_1m import load
        df = load(ROOT / m["folder"])
    else:
        raise ValueError(f"unknown source {src!r}")
    df = df[["open_time", "open", "high", "low", "close"]].copy()
    df["open_time"] = pd.to_datetime(df["open_time"], utc=True)
    a, b = pd.Timestamp(start, tz="UTC"), pd.Timestamp(end, tz="UTC")
    df = df[(df["open_time"] >= a) & (df["open_time"] < b)]
    return df.drop_duplicates("open_time").sort_values("open_time").reset_index(drop=True)


# ═════════════════════════════════════════════════════════════════════════════════════════════
# LEVELS ON THE SETUP TIMEFRAME (all causal: known at that candle's close)
# ═════════════════════════════════════════════════════════════════════════════════════════════
@njit(cache=True)
def _zz_levels(high, low, thr):
    """The ATR zigzag of quant.indicators.add_zigzag_structure, plus what a bounce trades against.

    Per bar (from the bar a pivot is CONFIRMED): trend +1 HH+HL / -1 LH+LL / 0, the run of higher
    lows (legs_up) / lower highs (legs_dn) so far, the last swing low / high, the swing high BEFORE
    the last one (a broken high = role-reversal support) and its mirror, and the last leg's two
    ends for Fibonacci pullbacks (long: low -> high when the latest pivot is a high)."""
    n = high.shape[0]
    trend = np.zeros(n, np.int8)
    legs_up = np.zeros(n, np.int32)
    legs_dn = np.zeros(n, np.int32)
    last_low = np.full(n, np.nan)
    last_high = np.full(n, np.nan)
    rr_long = np.full(n, np.nan)
    rr_short = np.full(n, np.nan)
    fib_lo = np.full(n, np.nan)      # long leg: low -> high (latest pivot a high)
    fib_hi = np.full(n, np.nan)
    fibs_hi = np.full(n, np.nan)     # short leg: high -> low (latest pivot a low)
    fibs_lo = np.full(n, np.nan)
    direction = 0
    ext_px, ext_i = np.nan, -1
    prev_high = np.nan
    prev_low = np.nan
    before_high = np.nan             # the high before prev_high
    before_low = np.nan
    hi_state = 0                     # +1 HH, -1 LH
    lo_state = 0                     # +1 HL, -1 LL
    cur = 0
    n_hl = 0
    n_lh = 0
    last_kind = 0                    # +1 the latest pivot was a high, -1 a low
    for i in range(n):
        t = thr[i]
        if t == t and t > 0:
            if direction == 0:
                ext_px, ext_i, direction = high[i], i, 1
            elif direction == 1:
                if high[i] >= ext_px:
                    ext_px, ext_i = high[i], i
                elif ext_px - low[i] >= t:
                    if prev_high == prev_high:
                        hi_state = 1 if ext_px > prev_high else -1
                        if hi_state == -1:
                            n_lh += 1
                        else:
                            n_lh = 0
                    before_high = prev_high
                    prev_high = ext_px
                    last_kind = 1
                    direction, ext_px, ext_i = -1, low[i], i
            else:
                if low[i] <= ext_px:
                    ext_px, ext_i = low[i], i
                elif high[i] - ext_px >= t:
                    if prev_low == prev_low:
                        lo_state = 1 if ext_px > prev_low else -1
                        if lo_state == 1:
                            n_hl += 1
                        else:
                            n_hl = 0
                    before_low = prev_low
                    prev_low = ext_px
                    last_kind = -1
                    direction, ext_px, ext_i = 1, high[i], i
            if hi_state == 1 and lo_state == 1:
                cur = 1
            elif hi_state == -1 and lo_state == -1:
                cur = -1
            else:
                cur = 0
        trend[i] = cur
        legs_up[i] = n_hl if cur == 1 else 0
        legs_dn[i] = n_lh if cur == -1 else 0
        last_low[i] = prev_low
        last_high[i] = prev_high
        if hi_state == 1:
            rr_long[i] = before_high          # the high the latest HH broke
        if lo_state == -1:
            rr_short[i] = before_low          # the low the latest LL broke
        if last_kind == 1 and prev_low == prev_low and prev_high > prev_low:
            fib_lo[i] = prev_low
            fib_hi[i] = prev_high
        if last_kind == -1 and prev_high == prev_high and prev_high > prev_low:
            fibs_hi[i] = prev_high
            fibs_lo[i] = prev_low
    return (trend, legs_up, legs_dn, last_low, last_high, rr_long, rr_short,
            fib_lo, fib_hi, fibs_hi, fibs_lo)


def _prev_day(tf: pd.DataFrame, day_offset_h: float, tz: str) -> tuple:
    """Yesterday's low / high, per candle, on the market's own trading day."""
    t = tf["open_time"].dt.tz_convert(tz) + pd.Timedelta(hours=day_offset_h)
    day = t.dt.floor("D")
    g = tf.groupby(day.values)
    hi, lo = g["high"].max(), g["low"].min()
    prev_hi = hi.shift(1).reindex(day.values).to_numpy()
    prev_lo = lo.shift(1).reindex(day.values).to_numpy()
    return prev_lo, prev_hi


def setup_frame(m1: pd.DataFrame, tf_min: int, *, swing_atr: float, market: dict) -> pd.DataFrame:
    """The setup timeframe's candles with every level family, each known at the candle's close."""
    from quant.data import resample_ohlcv
    from quant.indicators.structure import add_sr_zones, sr_params
    from quant.indicators.trendlines import add_trendlines
    from quant.indicators.volatility import atr

    tf = resample_ohlcv(m1, f"{tf_min}min", time_col="open_time")
    tf = tf[["open_time", "open", "high", "low", "close"]].reset_index(drop=True)
    a = atr(tf, 14).to_numpy()
    (trend, legs_up, legs_dn, last_low, last_high, rr_long, rr_short, fib_lo, fib_hi,
     fibs_hi, fibs_lo) = _zz_levels(tf["high"].to_numpy(float), tf["low"].to_numpy(float),
                                    a * swing_atr)
    out = tf.copy()
    out["atr"] = a
    out["trend"] = trend
    out["legs_up"] = legs_up
    out["legs_dn"] = legs_dn
    out["hl_long"], out["hl_short"] = last_low, last_high
    out["rr_long"], out["rr_short"] = rr_long, rr_short
    out["fib50_long"] = fib_hi - 0.5 * (fib_hi - fib_lo)
    out["fib618_long"] = fib_hi - 0.618 * (fib_hi - fib_lo)
    out["fib50_short"] = fibs_lo + 0.5 * (fibs_hi - fibs_lo)
    out["fib618_short"] = fibs_lo + 0.618 * (fibs_hi - fibs_lo)
    p = sr_params(f"{tf_min}m", "normal")
    sr = add_sr_zones(tf, left=p["left"], right=p["right"], cluster_pct=p["cluster_pct"],
                      break_bars=p["break_bars"], anchor=p["anchor"])
    out["sr_long"], out["sr_short"] = sr["sr_support"].to_numpy(), sr["sr_resistance"].to_numpy()
    tl = add_trendlines(tf, min_touches=3, atr_mult=3.5, fit="strict", line_tol_atr=0.3,
                        wick_tol_atr=0.15, max_distance_atr=8.0)
    out["tl_long"], out["tl_short"] = tl["tl_sup"].to_numpy(), tl["tl_res"].to_numpy()
    out["tl_long_slope"] = tl["tl_sup_slope"].to_numpy()
    out["tl_short_slope"] = tl["tl_res_slope"].to_numpy()
    out["pd_long"], out["pd_short"] = _prev_day(tf, market.get("day_offset_h", 0.0),
                                                market.get("day_tz", "UTC"))
    return out


def on_1m(m1: pd.DataFrame, tf: pd.DataFrame, tf_min: int) -> Dict[str, np.ndarray]:
    """Every setup-timeframe value on the 1m grid, taken from the latest candle CLOSED by each 1m
    candle's open. A trendline moves on along its slope: at a 1m close x = j + (minutes since
    candle j closed) / tf_min, the coordinate the alerts use (quant.alerts.detectors._tf_x)."""
    o1 = m1["open_time"].astype("int64").to_numpy() // 10**9
    otf = tf["open_time"].astype("int64").to_numpy() // 10**9
    ctf = otf + tf_min * 60
    j = np.searchsorted(ctf, o1, side="right") - 1          # latest candle closed by this open
    ok = j >= 0
    jj = np.where(ok, j, 0)

    def take(col):
        v = tf[col].to_numpy(float)[jj]
        return np.where(ok, v, np.nan)
    # x = j at candle j's close, then linearly through the candle the 1m candle is IN (held across
    # a shut market: a Monday 1m candle is measured from Monday's first setup candle, not Friday's)
    nxt = otf[np.minimum(jj + 1, len(otf) - 1)]
    frac = np.where(ok, np.clip((o1 + 60 - nxt) / (tf_min * 60.0), 0.0, 1.0), 0.0)
    d = {"unit": take("atr"), "trend": np.where(ok, tf["trend"].to_numpy()[jj], 0).astype(np.int8),
         "legs_up": np.where(ok, tf["legs_up"].to_numpy()[jj], 0).astype(np.int32),
         "legs_dn": np.where(ok, tf["legs_dn"].to_numpy()[jj], 0).astype(np.int32)}
    for lv in LEVELS:
        for side in ("long", "short"):
            v = take(f"{lv}_{side}")
            if lv == "tl":
                v = v + take(f"tl_{side}_slope") * frac
            d[f"{lv}_{side}"] = v
    return d


def filter_masks(d: Dict[str, np.ndarray], early_legs: int) -> Dict[str, tuple]:
    """Which side each structure filter lets trade, per 1m candle: (longs ok, shorts ok)."""
    up, dn = d["trend"] == 1, d["trend"] == -1
    early_up = up & (d["legs_up"] <= early_legs)
    early_dn = dn & (d["legs_dn"] <= early_legs)
    yes = np.ones_like(up)
    return {"any": (yes, yes), "with": (up, dn), "early": (early_up, early_dn),
            "late": (up & ~early_up, dn & ~early_dn), "counter": (dn, up)}


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE SIMULATOR -- one position at a time, R per trade, per-quarter totals
# ═════════════════════════════════════════════════════════════════════════════════════════════
@njit(cache=True, nogil=True)
def _sim(o, h, l, c, q, nq, unit, lv_l, lv_s, al, ash, mode, stop_k, rr, mgmt, time_bars,
         away_k, cost, start, every, optimistic, rec, r_i, r_x, r_side, r_g, r_c, r_amb,
         max_cost_r=0.0):
    """One configuration. Returns per-quarter (trades, gross R, net R, wins, ambiguous) and the
    number of trades recorded (rec: entry bar, exit bar, side, gross R, cost R, ambiguous).
    max_cost_r > 0: no trade whose round-trip cost would be more than that share of its risk."""
    agg = np.zeros((5, nq))
    n = c.shape[0]
    pos = 0
    entry = 0.0
    stop = 0.0
    target = 0.0
    risk = 0.0
    best = 0.0
    ei = 0
    amb = False
    arm_l = False
    arm_s = False
    k_rec = 0
    flip = 0
    for k in range(start, n):
        u = unit[k]
        # ── manage the open trade ──
        if pos != 0:
            done = False
            px = 0.0
            if pos == 1:
                if o[k] <= stop:
                    done, px = True, o[k]
                elif o[k] >= target:
                    done, px = True, o[k]
                else:
                    hs = l[k] <= stop
                    ht = h[k] >= target
                    if hs and ht:
                        amb = True
                        done, px = True, (target if optimistic else stop)
                    elif hs:
                        done, px = True, stop
                    elif ht:
                        done, px = True, target
            else:
                if o[k] >= stop:
                    done, px = True, o[k]
                elif o[k] <= target:
                    done, px = True, o[k]
                else:
                    hs = h[k] >= stop
                    ht = l[k] <= target
                    if hs and ht:
                        amb = True
                        done, px = True, (target if optimistic else stop)
                    elif hs:
                        done, px = True, stop
                    elif ht:
                        done, px = True, target
            if not done and mgmt == 3 and k - ei >= time_bars:
                done, px = True, c[k]
            if done:
                g = (px - entry) / risk * pos
                cr = cost / risk
                qq = q[ei]
                agg[0, qq] += 1
                agg[1, qq] += g
                agg[2, qq] += g - cr
                if g - cr > 0:
                    agg[3, qq] += 1
                if amb:
                    agg[4, qq] += 1
                if rec and k_rec < r_i.shape[0]:
                    r_i[k_rec] = ei
                    r_x[k_rec] = k
                    r_side[k_rec] = pos
                    r_g[k_rec] = g
                    r_c[k_rec] = cr
                    r_amb[k_rec] = amb
                    k_rec += 1
                pos = 0
                arm_l = False
                arm_s = False
                continue                                   # a new trade from the next candle
            # stop moves, judged on this candle, applied from the next
            if pos == 1:
                if h[k] > best:
                    best = h[k]
                if mgmt == 1 and best >= entry + risk and stop < entry:
                    stop = entry
                elif mgmt == 2 and best >= entry + risk and best - risk > stop:
                    stop = best - risk
            else:
                if l[k] < best:
                    best = l[k]
                if mgmt == 1 and best <= entry - risk and stop > entry:
                    stop = entry
                elif mgmt == 2 and best <= entry - risk and best + risk < stop:
                    stop = best + risk
            continue
        if not (u > 0):
            continue
        # ── flat: look for an entry ──
        if mode == 3:                                      # metronome: a market order on schedule
            if (k - start) % every != 0:
                continue
            side = 0
            if al[k] and ash[k]:
                flip += 1
                side = 1 if flip % 2 == 0 else -1          # both allowed: alternate
            elif al[k]:
                side = 1
            elif ash[k]:
                side = -1
            if side == 0:
                continue
            entry = c[k]
            risk = stop_k * u
            if max_cost_r > 0 and cost > max_cost_r * risk:
                continue
            stop = entry - side * risk
            target = entry + side * rr * risk
            pos, ei, best, amb = side, k, entry, False
            continue
        L = lv_l[k]
        S = lv_s[k]
        # arming: a candle wholly beyond the level by `away` ATR
        if L == L and l[k] > L + away_k * u:
            arm_l = True
        if S == S and h[k] < S - away_k * u:
            arm_s = True
        if L != L:
            arm_l = False
        if S != S:
            arm_s = False
        go_l = False
        go_s = False
        if mode == 0:                                      # limit at the level
            if max_cost_r > 0 and cost > max_cost_r * stop_k * u:
                continue                                   # no order: too tight for the cost
            if arm_l and al[k] and l[k] <= L and o[k] > L - stop_k * u:
                go_l = True
            if arm_s and ash[k] and h[k] >= S and o[k] < S + stop_k * u:
                go_s = True
            if go_l and go_s:
                continue                                   # one candle through both: skip
            if go_l:
                entry = min(o[k], L)
                stop = L - stop_k * u
                risk = entry - stop
                target = entry + rr * risk
                pos, ei, best, amb = 1, k, entry, False
                arm_l = False
                if l[k] <= stop:                           # certain: the level came first
                    pass
                elif c[k] >= target:
                    pass
                else:
                    if c[k] > best:
                        best = c[k]
                    continue
                # the fill candle itself closes the trade
                px = stop if l[k] <= stop else target
                g = (px - entry) / risk
                cr = cost / risk
                qq = q[k]
                agg[0, qq] += 1
                agg[1, qq] += g
                agg[2, qq] += g - cr
                if g - cr > 0:
                    agg[3, qq] += 1
                if rec and k_rec < r_i.shape[0]:
                    r_i[k_rec] = k
                    r_x[k_rec] = k
                    r_side[k_rec] = 1
                    r_g[k_rec] = g
                    r_c[k_rec] = cr
                    r_amb[k_rec] = False
                    k_rec += 1
                pos = 0
                continue
            if go_s:
                entry = max(o[k], S)
                stop = S + stop_k * u
                risk = stop - entry
                target = entry - rr * risk
                pos, ei, best, amb = -1, k, entry, False
                arm_s = False
                if h[k] >= stop:
                    pass
                elif c[k] <= target:
                    pass
                else:
                    if c[k] < best:
                        best = c[k]
                    continue
                px = stop if h[k] >= stop else target
                g = (entry - px) / risk
                cr = cost / risk
                qq = q[k]
                agg[0, qq] += 1
                agg[1, qq] += g
                agg[2, qq] += g - cr
                if g - cr > 0:
                    agg[3, qq] += 1
                if rec and k_rec < r_i.shape[0]:
                    r_i[k_rec] = k
                    r_x[k_rec] = k
                    r_side[k_rec] = -1
                    r_g[k_rec] = g
                    r_c[k_rec] = cr
                    r_amb[k_rec] = False
                    k_rec += 1
                pos = 0
                continue
        elif mode == 1:                                    # reclaim: through and closed back
            if arm_l and al[k] and l[k] < L and c[k] > L:
                go_l = True
            if arm_s and ash[k] and h[k] > S and c[k] < S:
                go_s = True
            if go_l and go_s:
                continue
            if go_l:
                arm_l = False
                entry = c[k]
                stop = l[k] - stop_k * u
                risk = entry - stop
                if not (max_cost_r > 0 and cost > max_cost_r * risk):
                    target = entry + rr * risk
                    pos, ei, best, amb = 1, k, entry, False
            elif go_s:
                arm_s = False
                entry = c[k]
                stop = h[k] + stop_k * u
                risk = stop - entry
                if not (max_cost_r > 0 and cost > max_cost_r * risk):
                    target = entry - rr * risk
                    pos, ei, best, amb = -1, k, entry, False
        else:                                              # break: no bounce, trade the close through
            if arm_l and ash[k] and c[k] < L:              # support broken -> short
                go_s = True
            if arm_s and al[k] and c[k] > S:               # resistance broken -> long
                go_l = True
            if go_l and go_s:
                continue
            if go_s:
                entry = c[k]
                stop = L + stop_k * u
                risk = stop - entry
                if risk > 0 and not (max_cost_r > 0 and cost > max_cost_r * risk):
                    target = entry - rr * risk
                    pos, ei, best, amb = -1, k, entry, False
                arm_l = False
            elif go_l:
                entry = c[k]
                stop = S - stop_k * u
                risk = entry - stop
                if risk > 0 and not (max_cost_r > 0 and cost > max_cost_r * risk):
                    target = entry + rr * risk
                    pos, ei, best, amb = 1, k, entry, False
                arm_s = False
    return agg, k_rec


@njit(cache=True, parallel=True)
def _grid(o, h, l, c, q, nq, unit, LV_L, LV_S, AL, ASH, cfg, start, time_bars, away_k, cost,
          optimistic):
    """Every configuration in parallel. cfg rows: level, filter, mode, stop_k, rr, mgmt, shift,
    every, cost cap. A shift moves the level by shift x ATR TOWARD price (+) or away (-): the
    fake level."""
    nc = cfg.shape[0]
    out = np.zeros((nc, 5, nq))
    d_i = np.zeros(1, np.int64)
    d_f = np.zeros(1)
    d_b = np.zeros(1, np.bool_)
    for z in prange(nc):
        lv = int(cfg[z, 0])
        fi = int(cfg[z, 1])
        sh = cfg[z, 6]
        if sh != 0.0:
            lvl = LV_L[lv] + sh * unit
            lvs = LV_S[lv] - sh * unit
        else:
            lvl = LV_L[lv]
            lvs = LV_S[lv]
        agg, _ = _sim(o, h, l, c, q, nq, unit, lvl, lvs, AL[fi], ASH[fi], int(cfg[z, 2]),
                      cfg[z, 3], cfg[z, 4], int(cfg[z, 5]), time_bars, away_k, cost, start,
                      int(cfg[z, 7]), optimistic, False, d_i, d_i, d_i, d_f, d_f, d_b,
                      cfg[z, 8])
        out[z] = agg
    return out


# ═════════════════════════════════════════════════════════════════════════════════════════════
# ONE MARKET x ONE SETUP TIMEFRAME, PREPARED ONCE
# ═════════════════════════════════════════════════════════════════════════════════════════════
class Prepared(SimpleNamespace):
    pass


def quarters_of(times: pd.Series) -> tuple:
    p = times.dt.tz_convert("UTC").dt.tz_localize(None).dt.to_period("Q")
    names = sorted(p.unique().astype(str))
    idx = {s: i for i, s in enumerate(names)}
    return np.array([idx[s] for s in p.astype(str)], np.int64), names


def prepare(m1: pd.DataFrame, tf_min: int, cfg, market: dict) -> Prepared:
    tf = setup_frame(m1, tf_min, swing_atr=cfg.SWING_ATR, market=market)
    d = on_1m(m1, tf, tf_min)
    masks = filter_masks(d, cfg.EARLY_LEGS)
    q, qnames = quarters_of(m1["open_time"])
    start = int((m1["open_time"] < pd.Timestamp(cfg.TRADE_FROM, tz="UTC")).sum())
    return Prepared(
        m1=m1, tf=tf, tf_min=tf_min, d=d, q=q, qnames=qnames, start=start,
        o=m1["open"].to_numpy(float), h=m1["high"].to_numpy(float),
        l=m1["low"].to_numpy(float), c=m1["close"].to_numpy(float),
        LV_L=np.stack([d[f"{lv}_long"] for lv in LEVELS]),
        LV_S=np.stack([d[f"{lv}_short"] for lv in LEVELS]),
        AL=np.stack([masks[f][0] for f in FILTERS]), ASH=np.stack([masks[f][1] for f in FILTERS]))


def config_rows(cfg) -> pd.DataFrame:
    """The grid: the main limit sweep, its fake-level twins, the metronome, the outside-the-box
    entries. One row per configuration."""
    rows = []
    for lv in cfg.LEVELS:
        for fi in cfg.FILTERS:
            for sk in cfg.STOPS:
                for rr in cfg.RRS:
                    for mg in cfg.MGMT:
                        base = dict(level=lv, filter=fi, stop_k=sk, rr=rr, mgmt=mg, every=1)
                        rows.append({**base, "mode": "limit", "shift": 0.0})
                        for s in cfg.SHIFTS:
                            rows.append({**base, "mode": "limit", "shift": s})
    for fi in cfg.FILTERS:                                  # the metronome needs no level
        for sk in cfg.STOPS:
            for rr in cfg.RRS:
                for mg in cfg.MGMT:
                    rows.append(dict(level="-", filter=fi, stop_k=sk, rr=rr, mgmt=mg,
                                     every=cfg.METRONOME_EVERY, mode="metronome", shift=0.0))
    for mode in cfg.OTHER_MODES:
        for lv in cfg.LEVELS:
            for fi in cfg.FILTERS:
                for sk in cfg.OTHER_STOPS:
                    for rr in cfg.RRS:
                        rows.append(dict(level=lv, filter=fi, stop_k=sk, rr=rr, mgmt="fixed",
                                         every=1, mode=mode, shift=0.0))
    out = pd.DataFrame(rows)
    out["cap"] = 0.0
    capped = []
    for cap in getattr(cfg, "COST_CAPS", ()):             # the same settings, costly trades skipped
        c = out[(out["shift"] == 0) & out["mode"].isin(("limit", "metronome", "reclaim"))].copy()
        c["cap"] = float(cap)
        capped.append(c)
    return pd.concat([out] + capped, ignore_index=True)


def _encode(rows: pd.DataFrame) -> np.ndarray:
    lv = rows["level"].map(lambda s: LEVELS.index(s) if s in LEVELS else 0)
    return np.column_stack([lv, rows["filter"].map(FILTERS.index), rows["mode"].map(MODES.index),
                            rows["stop_k"], rows["rr"], rows["mgmt"].map(MGMT.index),
                            rows["shift"], rows["every"], rows["cap"]]).astype(np.float64)


def run_prepared(p: Prepared, rows: pd.DataFrame, cfg, cost: float,
                 optimistic: bool = False) -> pd.DataFrame:
    """Per configuration and quarter: trades, gross R, net R, wins, ambiguous."""
    out = _grid(p.o, p.h, p.l, p.c, p.q, len(p.qnames), p.d["unit"], p.LV_L, p.LV_S, p.AL,
                p.ASH, _encode(rows), p.start, int(cfg.TIME_BARS), float(cfg.AWAY_ATR),
                float(cost), bool(optimistic))
    nc, _, nq = out.shape
    rep = rows.loc[rows.index.repeat(nq)].reset_index(drop=True)
    rep["quarter"] = np.tile(p.qnames, nc)
    for f, name in enumerate(("trades", "gross", "net", "wins", "ambiguous")):
        rep[name] = out[:, f, :].reshape(-1)
    return rep


def trades_of(p: Prepared, row: dict, cfg, cost: float, optimistic: bool = False) -> pd.DataFrame:
    """Every trade of one configuration, with its times and R."""
    cap = max(1000, len(p.c) // 3)
    r_i = np.zeros(cap, np.int64)
    r_x = np.zeros(cap, np.int64)
    r_side = np.zeros(cap, np.int64)
    r_g = np.zeros(cap)
    r_c = np.zeros(cap)
    r_amb = np.zeros(cap, np.bool_)
    lv = LEVELS.index(row["level"]) if row["level"] in LEVELS else 0
    fi = FILTERS.index(row["filter"])
    lvl = p.LV_L[lv] + row.get("shift", 0.0) * p.d["unit"]
    lvs = p.LV_S[lv] - row.get("shift", 0.0) * p.d["unit"]
    _, k = _sim(p.o, p.h, p.l, p.c, p.q, len(p.qnames), p.d["unit"], lvl, lvs, p.AL[fi],
                p.ASH[fi], MODES.index(row["mode"]), float(row["stop_k"]), float(row["rr"]),
                MGMT.index(row["mgmt"]), int(cfg.TIME_BARS), float(cfg.AWAY_ATR), float(cost),
                p.start, int(row.get("every", 1)), bool(optimistic), True, r_i, r_x, r_side, r_g,
                r_c, r_amb, float(row.get("cap", 0.0)))
    t = p.m1["open_time"].to_numpy()
    df = pd.DataFrame({"entry_i": r_i[:k], "exit_i": r_x[:k], "side": r_side[:k],
                       "r_gross": r_g[:k], "r_cost": r_c[:k], "ambiguous": r_amb[:k]})
    df["r_net"] = df["r_gross"] - df["r_cost"]
    df["entry_time"] = t[df["entry_i"]]
    df["exit_time"] = t[df["exit_i"]]
    df["quarter"] = np.array(p.qnames)[p.q[df["entry_i"]]]
    return df


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE WHOLE STUDY
# ═════════════════════════════════════════════════════════════════════════════════════════════
def run(cfg, markets: Optional[List[str]] = None, verbose: bool = True,
        caps_only: bool = False) -> pd.DataFrame:
    """Every market x setup timeframe x configuration, at its costs and at zero cost; plus the
    optimistic reading of ambiguous candles. Saved to experiments/results/level_bounce/.
    caps_only: run just the cost-capped rows and merge them into the saved grid."""
    OUT.mkdir(parents=True, exist_ok=True)
    rows = config_rows(cfg)
    if caps_only:
        rows = rows[rows["cap"] > 0].reset_index(drop=True)
    parts = []
    for name in (markets or list(cfg.MARKETS)):
        m = cfg.MARKETS[name]
        t0 = time.perf_counter()
        m1 = load_market(m, cfg.DATA_START, cfg.DATA_END)
        for tf_min in cfg.SETUP_TFS:
            p = prepare(m1, tf_min, cfg, m)
            res = run_prepared(p, rows, cfg, m["cost"])
            opt = run_prepared(p, rows, cfg, m["cost"], optimistic=True)
            res["net_opt"] = opt["net"].to_numpy()
            res["gross_opt"] = opt["gross"].to_numpy()
            res["market"] = name
            res["tf"] = f"{tf_min}m"
            res["cost"] = m["cost"]
            parts.append(res)
            if verbose:
                print(f"  {name} {tf_min}m: {len(m1):,} candles, {len(rows):,} configs "
                      f"in {time.perf_counter() - t0:.0f}s", flush=True)
    allr = pd.concat(parts, ignore_index=True)
    if caps_only:
        old = load_grid()
        allr = pd.concat([old[old["cap"] == 0], allr], ignore_index=True)
    allr.to_parquet(OUT / "grid.parquet", index=False)
    return allr


# ═════════════════════════════════════════════════════════════════════════════════════════════
# READING THE GRID
# ═════════════════════════════════════════════════════════════════════════════════════════════
KEY = ["market", "tf", "mode", "level", "filter", "stop_k", "rr", "mgmt", "shift", "every", "cap"]
SETTING = ["tf", "level", "filter", "stop_k", "rr", "mgmt"]


def load_grid() -> pd.DataFrame:
    g = pd.read_parquet(OUT / "grid.parquet")
    if "cap" not in g.columns:
        g["cap"] = 0.0
    return g


def summary(grid: pd.DataFrame, cfg) -> pd.DataFrame:
    """One row per configuration: train / forward -- trades, R per trade before and after costs,
    win rate, the optimistic reading of ambiguous candles, quarters with a positive net."""
    g = grid.copy()
    g["half"] = np.where(g["quarter"].between(*cfg.TRAIN), "train",
                         np.where(g["quarter"].between(*cfg.FORWARD), "fwd", "-"))
    g = g[g["half"] != "-"]
    agg = (g.groupby(KEY + ["half"])[["trades", "gross", "net", "wins", "ambiguous", "net_opt"]]
           .sum().unstack("half"))
    agg.columns = [f"{a}_{b}" for a, b in agg.columns]
    for h in ("train", "fwd"):
        n = agg[f"trades_{h}"].replace(0, np.nan)
        agg[f"gross_{h}"] = agg[f"gross_{h}"] / n
        agg[f"net_{h}"] = agg[f"net_{h}"] / n
        agg[f"win_{h}"] = agg[f"wins_{h}"] / n
        agg[f"amb_{h}"] = agg[f"ambiguous_{h}"] / n
        agg[f"net_opt_{h}"] = agg[f"net_opt_{h}"] / n
    qpos = (g[g["trades"] > 0].assign(pos=lambda d: d["net"] > 0)
            .groupby(KEY)["pos"].agg(["sum", "count"]))
    agg["q_pos"] = qpos["sum"].astype(int).astype(str) + "/" + qpos["count"].astype(str)
    tot = g.groupby(KEY)[["trades", "gross", "net"]].sum()
    agg["trades"] = tot["trades"]
    agg["net_all"] = tot["net"] / tot["trades"].replace(0, np.nan)
    agg["gross_all"] = tot["gross"] / tot["trades"].replace(0, np.nan)
    keep = ["trades", "trades_train", "trades_fwd", "win_train", "win_fwd", "gross_train",
            "gross_fwd", "net_train", "net_fwd", "net_all", "gross_all", "q_pos", "amb_train",
            "net_opt_train", "net_opt_fwd"]
    return agg[keep].reset_index()


def headline(s: pd.DataFrame, cfg, mode: str = "limit", cap: float = 0.0) -> pd.DataFrame:
    """Per market: the setting with the best TRAIN net R per trade (at least MIN_TRADES train
    trades) and what it did FORWARD -- the honest number. Also how many settings made money in
    BOTH halves, against the count expected if train and forward were unrelated."""
    rows = []
    for mk, d in s[(s["mode"] == mode) & (s["shift"] == 0) & (s["cap"] == cap)].groupby("market"):
        ok = d[d["trades_train"] >= cfg.MIN_TRADES]
        best = ok.sort_values("net_train", ascending=False).iloc[0]
        both = ((d["net_train"] > 0) & (d["net_fwd"] > 0)).sum()
        p_t, p_f = (d["net_train"] > 0).mean(), (d["net_fwd"] > 0).mean()
        rows.append(dict(market=mk, settings=len(d),
                         best_on_train=" ".join(f"{best[c]}" for c in SETTING),
                         train_R=round(best["net_train"], 3), fwd_R=round(best["net_fwd"], 3),
                         fwd_trades=int(best["trades_fwd"]), fwd_win=round(best["win_fwd"], 3),
                         pos_train=int((d["net_train"] > 0).sum()), pos_both=int(both),
                         chance=round(len(d) * p_t * p_f, 1)))
    return pd.DataFrame(rows).set_index("market")


def rank_persistence(s: pd.DataFrame) -> pd.DataFrame:
    """Train -> forward rank correlation of R per trade across settings (limit, real levels),
    before and after costs. After costs it is inflated by the stop width alone: a wide stop pays
    less cost per R in both halves."""
    out = {}
    for mk, d in s[(s["mode"] == "limit") & (s["shift"] == 0) & (s["cap"] == 0)].groupby("market"):
        d = d[(d["trades_train"] >= 30) & (d["trades_fwd"] >= 30)]
        out[mk] = {w: d[f"{w}_train"].rank().corr(d[f"{w}_fwd"].rank()) for w in ("gross", "net")}
    return pd.DataFrame(out).T.round(2)


def _wavg(d: pd.DataFrame, col: str, w: str) -> float:
    m = d[col].notna() & (d[w] > 0)
    return float(np.average(d.loc[m, col], weights=d.loc[m, w])) if m.any() else np.nan


def _paired(j: pd.DataFrame, a: str, b: str) -> pd.DataFrame:
    j = j[(j["trades_train"] >= 30) & (j["trades_fwd"] >= 30)].copy()
    j["d_train"] = j[f"gross_train"] - j[f"gross_train{b}"]
    j["d_fwd"] = j[f"gross_fwd"] - j[f"gross_fwd{b}"]
    j["both"] = (j["d_train"] > 0) & (j["d_fwd"] > 0)
    return (j.groupby(["market", "level"]).agg(
        settings=("d_train", "size"), real_R_fwd=("gross_fwd", "median"),
        **{f"{a}_R_fwd": (f"gross_fwd{b}", "median")}, diff_train=("d_train", "median"),
        diff_fwd=("d_fwd", "median"), better_in_both=("both", "mean")).round(3))


def level_vs_fake(s: pd.DataFrame) -> pd.DataFrame:
    """The real level against the same orders at FAKE levels SHIFTS ATR above and below it: R per
    trade BEFORE costs, medians over settings, per market and level family. A positive diff in
    both halves would mean the level itself matters; chance puts `better_in_both` near 0.25."""
    lim = s[(s["mode"] == "limit") & (s["cap"] == 0)]
    real = lim[lim["shift"] == 0].set_index(["market"] + SETTING)
    fake = (lim[lim["shift"] != 0].groupby(["market"] + SETTING)
            [["gross_train", "gross_fwd"]].mean())
    j = real.join(fake, rsuffix="_fake", how="inner").reset_index()
    return _paired(j, "fake", "_fake")


def level_vs_metronome(s: pd.DataFrame) -> pd.DataFrame:
    """Each level family against a market order every METRONOME_EVERY minutes on the same side,
    the same stop distance, target and management: R per trade BEFORE costs."""
    real = s[(s["mode"] == "limit") & (s["shift"] == 0) & (s["cap"] == 0)]
    met = (s[(s["mode"] == "metronome") & (s["cap"] == 0)].set_index(["market", "tf", "filter", "stop_k", "rr",
                                                  "mgmt"])[["gross_train", "gross_fwd"]])
    j = real.join(met, on=["market", "tf", "filter", "stop_k", "rr", "mgmt"], rsuffix="_met")
    return _paired(j, "metronome", "_met")


def by(s: pd.DataFrame, cols: List[str], mode: str = "limit", cap: float = 0.0,
       **where) -> pd.DataFrame:
    """Trade-weighted R per trade (before / after costs), win rate and trades, grouped by `cols`."""
    d = s[(s["mode"] == mode) & (s["shift"] == 0) & (s["cap"] == cap)]
    for k, v in where.items():
        d = d[d[k] == v]
    out = {}
    for key, x in d.groupby(cols):
        key = key[0] if isinstance(key, tuple) and len(key) == 1 else key
        out[key] = dict(settings=len(x), trades_each=round(float(x["trades"].mean())),
                        gross_train=_wavg(x, "gross_train", "trades_train"),
                        gross_fwd=_wavg(x, "gross_fwd", "trades_fwd"),
                        net_train=_wavg(x, "net_train", "trades_train"),
                        net_fwd=_wavg(x, "net_fwd", "trades_fwd"),
                        win_fwd=_wavg(x, "win_fwd", "trades_fwd"))
    r = pd.DataFrame(out).T
    r.index.names = cols
    return r.round(3)


def tight_stops(s: pd.DataFrame, market: Optional[str] = None) -> pd.DataFrame:
    """Stop width x target, fixed management, real levels, FORWARD: the win rate, the win rate
    needed to break even after costs, R per trade before and after costs, what costs take."""
    d = s[(s["mode"] == "limit") & (s["shift"] == 0) & (s["mgmt"] == "fixed") & (s["cap"] == 0)]
    if market:
        d = d[d["market"] == market]
    rows = {}
    for (sk, rr), x in d.groupby(["stop_k", "rr"]):
        win = _wavg(x, "win_fwd", "trades_fwd")
        gross = _wavg(x, "gross_fwd", "trades_fwd")
        net = _wavg(x, "net_fwd", "trades_fwd")
        cost = gross - net
        rows[(sk, rr)] = dict(win=win, needed=(1 + cost) / (1 + rr), gross=gross, net=net,
                              cost=cost, net_if_lucky=_wavg(x, "net_opt_fwd", "trades_fwd"),
                              settings=len(x), trades_each=round(float(x["trades_fwd"].mean())))
    r = pd.DataFrame(rows).T
    r.index.names = ["stop_ATR", "target_R"]
    return r.round(3)


def picks(s: pd.DataFrame, cfg, n: int = 1, mode: str = "limit",
          cap: float = 0.0) -> pd.DataFrame:
    """The n best settings on TRAIN per market (at least MIN_TRADES train trades)."""
    d = s[(s["mode"] == mode) & (s["shift"] == 0) & (s["cap"] == cap)
          & (s["trades_train"] >= cfg.MIN_TRADES)]
    return (d.sort_values("net_train", ascending=False).groupby("market").head(n)
            .reset_index(drop=True))


def trades_for(cfg, chosen: pd.DataFrame) -> Dict[int, pd.DataFrame]:
    """Every trade of each chosen setting (rows of `picks`), each market x timeframe prepared once."""
    out = {}
    for mk, d in chosen.groupby("market"):
        m = cfg.MARKETS[mk]
        m1 = load_market(m, cfg.DATA_START, cfg.DATA_END)
        for tf, dd in d.groupby("tf"):
            p = prepare(m1, int(str(tf).rstrip("m")), cfg, m)
            for i, row in dd.iterrows():
                t = trades_of(p, row.to_dict(), cfg, m["cost"])
                t["market"] = mk
                out[i] = t
    return out


def trim_top(trades: Dict[int, pd.DataFrame], chosen: pd.DataFrame, cfg,
             ks=(0, 5, 10, 20)) -> pd.DataFrame:
    """FORWARD R per trade after deleting the best k trades (CLAUDE.md: trim the top K)."""
    rows = {}
    for i, t in trades.items():
        f = t[t["quarter"].between(*cfg.FORWARD)]
        r = np.sort(f["r_net"].to_numpy())
        rows[chosen.loc[i, "market"]] = {f"best {k} removed": (r[:len(r) - k].mean()
                                                              if len(r) > k else np.nan)
                                        for k in ks}
    return pd.DataFrame(rows).T.round(3)


def figure_equity(trades: Dict[int, pd.DataFrame], chosen: pd.DataFrame, cfg):
    """Cumulative net R of each chosen setting; left of the line chose it, right judges it."""
    import plotly.graph_objects as go
    fig = go.Figure()
    for i, t in trades.items():
        row = chosen.loc[i]
        t = t.sort_values("exit_time")
        name = f"{row['market']}: {' '.join(str(row[c]) for c in SETTING)}"
        fig.add_scatter(x=t["exit_time"], y=t["r_net"].cumsum(), mode="lines", name=name)
    a = pd.Period(cfg.FORWARD[0], "Q").start_time
    fig.add_vline(x=a, line_dash="dot", line_color="grey")
    fig.add_annotation(x=a, y=1, yref="paper", text=" forward", showarrow=False, xanchor="left")
    fig.update_layout(height=480, yaxis_title="R after costs",
                      title="Each market's best TRAIN setting, cumulative R after costs",
                      legend=dict(orientation="h", y=-0.2))
    return fig


def figure_trades(cfg, row: dict):
    """One market, one stretch of 1m candles: the level and every trade, entry to exit."""
    import plotly.graph_objects as go
    m = cfg.MARKETS[row["market"]]
    m1 = load_market(m, cfg.DATA_START, cfg.DATA_END)
    p = prepare(m1, int(str(row["tf"]).rstrip("m")), cfg, m)
    t = trades_of(p, row, cfg, m["cost"])
    if cfg.CHART_FROM:
        a, b = pd.Timestamp(cfg.CHART_FROM, tz="UTC"), pd.Timestamp(cfg.CHART_TO, tz="UTC")
    else:                                   # the forward half's busiest CHART_HOURS
        f = t[t["quarter"].between(*cfg.FORWARD)]
        et = pd.to_datetime(f["entry_time"], utc=True)
        span = pd.Timedelta(hours=cfg.CHART_HOURS)
        n_in = [((et >= x) & (et < x + span)).sum() for x in et]
        a = et.iloc[int(np.argmax(n_in))] - pd.Timedelta(minutes=30)
        b = a + span + pd.Timedelta(minutes=60)
    w = ((m1["open_time"] >= a) & (m1["open_time"] < b)).to_numpy()
    x = m1.loc[w]
    fig = go.Figure(go.Candlestick(x=x["open_time"], open=x["open"], high=x["high"],
                                   low=x["low"], close=x["close"], name="1m"))
    for side, col in (("long", "green"), ("short", "red")):
        fig.add_scatter(x=x["open_time"], y=p.d[f"{row['level']}_{side}"][w], mode="lines",
                        line=dict(color=col, width=1, dash="dot"),
                        name=f"{row['level']} level for {side}s")
    et_all = pd.to_datetime(t["entry_time"], utc=True)
    tt = t[(et_all >= a) & (et_all < b)]
    for _, r in tt.iterrows():
        ei, xi = int(r["entry_i"]), int(r["exit_i"])
        fig.add_scatter(x=[m1["open_time"].iloc[ei], m1["open_time"].iloc[xi]],
                        y=[m1["close"].iloc[ei], m1["close"].iloc[xi]], mode="markers+lines",
                        line=dict(color="green" if r["r_net"] > 0 else "red", width=2),
                        marker=dict(symbol="triangle-up" if r["side"] > 0 else "triangle-down",
                                    size=10), showlegend=False,
                        hovertext=f"{'long' if r['side'] > 0 else 'short'} {r['r_net']:+.2f}R")
    fig.update_layout(height=600, xaxis_rangeslider_visible=False,
                      title=f"{row['market']} 1m, levels from {row['tf']}: {len(tt)} trades "
                            f"({' '.join(str(row[c]) for c in SETTING)})")
    return fig


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE NOTEBOOK'S ONE OBJECT
# ═════════════════════════════════════════════════════════════════════════════════════════════
class Study:
    """The grid read every way notebook 24 shows it. Each method is one table or chart."""

    def __init__(self, cfg, grid: pd.DataFrame):
        self.cfg = cfg
        self.grid = grid
        self.s = summary(grid, cfg)
        self._picked = None
        self._trades = None

    def overview(self) -> pd.DataFrame:
        """R per trade, FORWARD, before and after costs, for each way of entering."""
        cols = {}
        for mode in MODES:
            b = by(self.s, ["market"], mode=mode)
            cols[(mode, "before costs")] = b["gross_fwd"]
            cols[(mode, "after costs")] = b["net_fwd"]
            cols[(mode, "win %")] = (100 * b["win_fwd"]).round(1)
        return pd.DataFrame(cols)

    def headline(self, mode: str = "limit") -> pd.DataFrame:
        return headline(self.s, self.cfg, mode)

    def fake_levels(self) -> pd.DataFrame:
        return level_vs_fake(self.s)

    def metronome(self) -> pd.DataFrame:
        return level_vs_metronome(self.s)

    def structure(self) -> pd.DataFrame:
        t = by(self.s, ["market", "filter"])[["gross_train", "gross_fwd"]].unstack("filter")
        return t.reindex(columns=pd.MultiIndex.from_product([["gross_train", "gross_fwd"],
                                                             FILTERS]))

    def stops(self, market: Optional[str] = None) -> pd.DataFrame:
        return tight_stops(self.s, market)

    def management(self) -> pd.DataFrame:
        return by(self.s, ["market", "mgmt"])[["gross_fwd", "net_fwd"]].unstack("mgmt")

    def persistence(self) -> pd.DataFrame:
        return rank_persistence(self.s)

    def caps(self) -> pd.DataFrame:
        """Every setting with and without skipping trades whose cost is > COST_CAPS of the risk."""
        rows = {}
        for cap in (0.0,) + tuple(getattr(self.cfg, "COST_CAPS", ())):
            for mode in ("limit", "reclaim", "metronome"):
                b = by(self.s, ["market"], mode=mode, cap=cap)
                for mk, r in b.iterrows():
                    rows[(mk, mode, cap)] = r
        t = pd.DataFrame(rows).T
        t.index.names = ["market", "mode", "cost cap"]
        return t[["settings", "trades_each", "gross_fwd", "net_train", "net_fwd", "win_fwd"]]

    def capped_headline(self, mode: str = "limit") -> pd.DataFrame:
        caps = tuple(getattr(self.cfg, "COST_CAPS", ()))
        return headline(self.s, self.cfg, mode, cap=caps[0]) if caps else pd.DataFrame()

    def picked(self) -> pd.DataFrame:
        if self._picked is None:
            self._picked = picks(self.s, self.cfg, n=1)
        return self._picked

    def picked_trades(self) -> Dict[int, pd.DataFrame]:
        if self._trades is None:
            self._trades = trades_for(self.cfg, self.picked())
        return self._trades

    def trim(self) -> pd.DataFrame:
        return trim_top(self.picked_trades(), self.picked(), self.cfg)

    def equity(self):
        return figure_equity(self.picked_trades(), self.picked(), self.cfg)

    def chart(self):
        p = self.picked()
        return figure_trades(self.cfg, p[p["market"] == self.cfg.CHART_MARKET].iloc[0].to_dict())


def study(cfg) -> Study:
    """RERUN = True runs the grid again (minutes); False reads the saved one."""
    return Study(cfg, run(cfg) if cfg.RERUN else load_grid())


if __name__ == "__main__":
    import runpy
    import sys
    cfg = SimpleNamespace(**{k: v for k, v in runpy.run_path(
        str(ROOT / "notebooks" / "nb24_config.py")).items() if k.isupper()})
    run(cfg, caps_only="--caps-only" in sys.argv)
