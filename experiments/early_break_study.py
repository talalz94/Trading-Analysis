"""
EARLY BREAKS -- is a 5-minute close through a 1h / 4h trendline worth trading? (2026-11-12)

The user's question after USDJPY 4h (11 Nov 2026): "after the price popped out it would have been
too late -- is a lower timeframe breakout of a higher timeframe trendline working?" The email
alerts already send it (EarlyBreakDetector: the first 5m close through a live 15m-4h line). This
measures it on 9 markets, 2021-08 .. 2026-11, with the lines the alerts draw (strict: touch 0.3,
wick 0.15, 3 touches, swing 3.5 ATR, dropped 8 ATR away).

Two signals per line:
  early   the first 5m close beyond the live line (what the "early break" alert sends)
  late    the line's own candle closing beyond it (the 1h / 4h "trendline broken" alert)
Each is judged three ways, in the line's own ATR:
  race    which comes first, 1 ATR in the break's direction or 1 ATR against it. A coin flip wins
          half -- unless the market trends, so each break is set against PLACEBO races: the same
          race, the same direction, begun at random times 1-30 days away.
  trade   stop half an ATR back through the line, target 2R, 10 line candles at most; after costs
  room    how far price went the break's way within 24 line candles (MFE), and how much of that
          the early signal gets ahead of the late one
And tagged: an OLD unfilled 4h/1D gap (experiments/fvg_magnet.py) in the break's direction within
0.3-3 daily ATRs -- the user's setup, where the broken line led price into the gap.

    python -m experiments.early_break_study        (after experiments.fvg_magnet)
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import List

import numpy as np
import pandas as pd

from experiments.fvg_magnet import (MARKETS, OUT as GAPS_OUT, SPLIT, _races, daily_atr_on,
                                    load_5m, resample)

OUT = Path(__file__).resolve().parents[1] / "experiments" / "results" / "early_break"
LINE_TFS = {"1h": 60, "4h": 240}
STRICT = dict(min_touches=3, atr_mult=3.5, fit="strict", line_tol_atr=0.3, wick_tol_atr=0.15,
              max_distance_atr=8.0)
PLACEBOS = 3


def events_for(name: str, m5: pd.DataFrame, tfn: str, minutes: int,
               base_min: int = 5, F: pd.DataFrame = None, late_at: str = "exact") -> pd.DataFrame:
    """Every strict line's early break (first close of the BASE candles -- 5m, or 1m with
    base_min=1 -- beyond it while live) and late break (its own candle's close beyond it), with
    the line's ATR and level there. F = the line's candles ready made (a week starting Sunday
    22:00 UTC, which a fixed-width resample cannot give); minutes is then its NOMINAL length.
    late_at="last" takes the line candle's last base candle as its close when none closes exactly
    at the nominal end (a Friday close, a weekly candle); "exact" (default) is the old rule."""
    from quant.alerts.detectors import _tf_x
    from quant.indicators import add_trendlines, trendline_table
    from quant.indicators.volatility import atr
    F = resample(m5, minutes, name) if F is None else F.reset_index(drop=True)
    d = add_trendlines(F[["open", "high", "low", "close"]].copy(), **STRICT)
    lines = trendline_table(d)
    a = atr(F, 14).to_numpy(float)
    opens = F["open_time"].astype("int64").to_numpy()
    M = minutes * 60 * 10**9
    t5 = m5["open_time"].astype("int64").to_numpy()
    t_close = t5 + base_min * 60 * 10**9
    c = m5["close"].to_numpy(float)
    rows = []
    for r in lines.itertuples():
        up = r.kind > 0                                   # a resistance line, broken upward
        b, e = int(r.born_i), int(r.end_i)
        seen = opens[b] + M
        ended = bool(r.broke) or e < len(F) - 1
        until = opens[e] + M if ended else np.iinfo(np.int64).max
        i0 = int(np.searchsorted(t_close, seen, side="right"))
        i1 = int(np.searchsorted(t_close, until, side="left"))
        atr_b = a[b]
        if i1 > i0:
            x = _tf_x(opens, M, t_close[i0:i1])
            level = r.slope * x + r.intercept
            beyond = (c[i0:i1] > level) if up else (c[i0:i1] < level)
            if beyond.any():
                j = int(np.argmax(beyond))
                k = i0 + j
                jj = int(np.clip(np.searchsorted(opens, t5[k], side="right") - 2, 0, len(a) - 1))
                rows.append(dict(market=name, tf=tfn, line=r.Index, signal="early", k=k,
                                 dir=1 if up else -1, level=float(level[j]), atr=a[jj],
                                 born_ns=seen))
        if bool(r.broke):                                  # its own candle closed through it
            if late_at == "last":                          # its last base candle inside it
                k = int(np.searchsorted(t_close, opens[e] + M, side="right")) - 1
                ok_k = k >= 0 and t_close[k] > opens[e]
            else:
                k = int(np.searchsorted(t_close, opens[e] + M, side="left"))
                ok_k = k < len(t5) and t_close[k] == opens[e] + M
            if ok_k:
                rows.append(dict(market=name, tf=tfn, line=r.Index, signal="late", k=k,
                                 dir=1 if up else -1,
                                 level=float(r.slope * e + r.intercept), atr=a[e],
                                 born_ns=seen))
    return pd.DataFrame(rows, columns=["market", "tf", "line", "signal", "k", "dir", "level", "atr",
                                       "born_ns"])


def judge(name: str, m5: pd.DataFrame, ev: pd.DataFrame, minutes: int,
          gaps: pd.DataFrame) -> pd.DataFrame:
    """Races, trades, room and the gap tag for one market's events on one line timeframe."""
    if ev.empty:
        return ev
    h, l, c = (m5[k].to_numpy(float) for k in ("high", "low", "close"))
    t5 = m5["open_time"].astype("int64").to_numpy()
    k = ev["k"].to_numpy(np.int64)
    p = c[k]
    side = ev["dir"].to_numpy(np.int64)
    A = ev["atr"].to_numpy(float)
    ok = np.isfinite(A) & (A > 0)
    A = np.where(ok, A, 1.0)
    bars = minutes // 5
    o, _ = _races(h, l, c, k, p, side, A, A, 24 * bars)
    ev = ev.assign(race=np.where(ok, o, 0))
    rng = np.random.default_rng(len(k))
    for q in range(PLACEBOS):                               # the same race at random times
        off = rng.integers(288, 30 * 288, len(k)) * rng.choice([-1, 1], len(k))
        kq = np.clip(k + off, 1, len(t5) - 2).astype(np.int64)
        oq, _ = _races(h, l, c, kq, c[kq], side, A, A, 24 * bars)
        ev[f"placebo_{q}"] = np.where(ok, oq, 0)
    # the trade: stop half an ATR back through the line, target 2R, at most 10 line candles
    stop_d = np.abs(p - (ev["level"].to_numpy() - side * 0.5 * A))
    stop_d = np.where(stop_d > 0, stop_d, A)
    _, r = _races(h, l, c, k, p, side, 2 * stop_d, stop_d, 10 * bars)
    cost = MARKETS[name]["cost"]
    ev = ev.assign(r=np.where(ok, r, np.nan), cost_r=cost / stop_d, stop_atr=stop_d / A)
    # THE METRONOME: the same trade -- same direction, same stop distance, 2R -- entered at random
    # times 1-30 days away, no line involved (CLAUDE.md: every entry competes against one)
    for q in range(PLACEBOS):
        off = rng.integers(288, 30 * 288, len(k)) * rng.choice([-1, 1], len(k))
        kq = np.clip(k + off, 1, len(t5) - 2).astype(np.int64)
        _, rq = _races(h, l, c, kq, c[kq], side, 2 * stop_d, stop_d, 10 * bars)
        ev[f"placebo_r_{q}"] = np.where(ok, rq, np.nan)
    # room: the best price the break's way within 24 line candles, in ATR
    mfe = np.zeros(len(k))
    for i in range(len(k)):
        seg = slice(k[i] + 1, min(len(c), k[i] + 1 + 24 * bars))
        best = h[seg].max() if side[i] > 0 else l[seg].min()
        mfe[i] = side[i] * (best - p[i]) / A[i] if seg.stop > seg.start else np.nan
    ev["mfe_atr"] = mfe
    # an old (7+ days) gap, not filled to its CE, ahead in the break's direction 0.3-3 daily ATRs
    datr = daily_atr_on(m5, name)
    ahead = np.zeros(len(k), bool)
    if not gaps.empty:
        g = gaps[gaps["market"] == name]
        born, ce_i, mid = (g["born_ns"].to_numpy(), g["ce_i"].to_numpy(),
                           g["mid"].to_numpy(float))
        gside = np.where(g["kind"].to_numpy() < 0, 1, -1)
        for i in range(len(k)):
            live = (born <= t5[k[i]] - 7 * 86400 * 10**9) & ((ce_i < 0) | (ce_i > k[i])) \
                & (gside == side[i])
            if live.any() and datr[k[i]] > 0:
                dist = side[i] * (mid[live] - p[i]) / datr[k[i]]
                ahead[i] = bool(((dist >= 0.3) & (dist <= 3.0)).any())
    ev["gap_ahead"] = ahead
    ev["t_ns"] = t5[k]
    ev["p"] = p
    return ev


def run(markets: List[str] = None, verbose: bool = True) -> pd.DataFrame:
    OUT.mkdir(parents=True, exist_ok=True)
    gp = GAPS_OUT / "gaps.parquet"
    gaps = pd.read_parquet(gp) if gp.exists() else pd.DataFrame()
    parts = []
    for name in markets or list(MARKETS):
        t0 = time.perf_counter()
        m5 = load_5m(name)
        for tfn, minutes in LINE_TFS.items():
            ev = events_for(name, m5, tfn, minutes)
            parts.append(judge(name, m5, ev, minutes, gaps))
        if verbose:
            print(f"  {name}: {sum(len(x) for x in parts if len(x) and x['market'].iat[0] == name):,}"
                  f" events in {time.perf_counter() - t0:.0f}s", flush=True)
    out = pd.concat([x for x in parts if len(x)], ignore_index=True)
    out.to_parquet(OUT / "events.parquet", index=False)
    return out


def load() -> pd.DataFrame:
    return pd.read_parquet(OUT / "events.parquet")


def _rate(o: pd.Series) -> float:
    z = o[o.isin([1, -1])]
    return round((z == 1).mean(), 3) if len(z) else np.nan


def table(ev: pd.DataFrame) -> pd.DataFrame:
    """Per line timeframe and signal: the race against its placebo, the trade, the room."""
    d = ev.assign(half=np.where(ev["t_ns"] < pd.Timestamp(SPLIT, tz="UTC").value, "train", "fwd"))
    rows = {}
    for (tf, sig), x in d.groupby(["tf", "signal"]):
        pl = np.concatenate([x[f"placebo_{q}"].to_numpy() for q in range(PLACEBOS)])
        rows[(tf, sig)] = {
            "breaks": len(x), "P(1 ATR right way first)": _rate(x["race"]),
            "placebo": _rate(pd.Series(pl)),
            "train": _rate(x[x["half"] == "train"]["race"]),
            "fwd": _rate(x[x["half"] == "fwd"]["race"]),
            "trade R before costs": round(x["r"].mean(), 3),
            "trade R after costs": round((x["r"] - x["cost_r"]).mean(), 3),
            "metronome R after costs": round(np.nanmean(np.concatenate(
                [(x[f"placebo_r_{q}"] - x["cost_r"]).to_numpy() for q in range(PLACEBOS)])), 3),
            "train R": round((x[x["half"] == "train"]["r"]
                              - x[x["half"] == "train"]["cost_r"]).mean(), 3),
            "fwd R": round((x[x["half"] == "fwd"]["r"] - x[x["half"] == "fwd"]["cost_r"]).mean(), 3),
            "median room (ATR)": round(x["mfe_atr"].median(), 2)}
    t = pd.DataFrame(rows).T
    t.index.names = ["line tf", "signal"]
    return t


def early_vs_late(ev: pd.DataFrame) -> pd.DataFrame:
    """Lines with both signals: how much sooner the 5m close comes, and at what price."""
    rows = {}
    for tf, x in ev.groupby("tf"):
        e = x[x["signal"] == "early"].set_index(["market", "line"])
        l_ = x[x["signal"] == "late"].set_index(["market", "line"])
        j = e.join(l_, lsuffix="_e", rsuffix="_l", how="inner")
        if j.empty:
            continue
        lead_min = (j["t_ns_l"] - j["t_ns_e"]) / 6e10
        rows[tf] = {"lines with both": len(j),
                    "same candle": round((lead_min <= 0).mean(), 3),
                    "median lead (minutes)": round(lead_min.median(), 0),
                    "early entry better by (median ATR)":
                        round(float(np.median(j["dir_e"] * (j["p_l"] - j["p_e"]) / j["atr_e"])), 3)}
    return pd.DataFrame(rows).T


def with_gap(ev: pd.DataFrame) -> pd.DataFrame:
    """The same, split by an old unfilled gap ahead in the break's direction."""
    rows = {}
    for (tf, sig, ahead), x in ev.groupby(["tf", "signal", "gap_ahead"]):
        rows[(tf, sig, "gap ahead" if ahead else "no gap")] = {
            "breaks": len(x), "P(1 ATR right way first)": _rate(x["race"]),
            "trade R after costs": round((x["r"] - x["cost_r"]).mean(), 3),
            "median room (ATR)": round(x["mfe_atr"].median(), 2)}
    t = pd.DataFrame(rows).T
    t.index.names = ["line tf", "signal", ""]
    return t


def by_market(ev: pd.DataFrame, signal: str = "early") -> pd.DataFrame:
    rows = {}
    for (mk, tf), x in ev[ev["signal"] == signal].groupby(["market", "tf"]):
        pl = np.concatenate([x[f"placebo_{q}"].to_numpy() for q in range(PLACEBOS)])
        rows[(mk, tf)] = {"breaks": len(x), "P(right way)": _rate(x["race"]),
                          "placebo": _rate(pd.Series(pl)),
                          "R after costs": round((x["r"] - x["cost_r"]).mean(), 3)}
    return pd.DataFrame(rows).T


if __name__ == "__main__":
    run()
