"""
ROUND NUMBERS, THE REAL FILLS -- what the run-past trade's stop order at a round number would
really fill at, from Dukascopy's ticks (2026-11-23)

experiments/round_numbers_1m.py found that once gold touches a round number it runs past it: a
stop order AT the number, target 0.15 DATR beyond, stop 0.3 back, beat made-up levels in 19 of 19
old years and made +0.08R a trade after a flat $0.20 cost. But the edge is thin, and the candles
cannot say what a stop order really fills at: the spread at that moment, and how far price jumps
through the number. The user: "yes start option 2" -- ticks around every touch of 2024-26, round
and made-up (1,267 hours).

TICKS: data/xauusd_ticks/YYYYmmddHH.parquet, every tick of each hour a touch needs (bid, ask and
their volumes; Dukascopy's own quotes), fetched through the alerts' session (a 60 s timeout per
request: a Dukascopy request once hung 20 minutes).
    python -m experiments.round_numbers_ticks fetch        (resumable; 4 hours at a time)
    python -m experiments.round_numbers_ticks              (the measurement, from the saved ticks)

EVERYTHING BELOW WAS FIXED BEFORE ANY TICK WAS MEASURED.
  THE TOUCHES: every 2024-26 approach of the headline trade in round_numbers_1m (target 0.15 DATR
  beyond, stop 0.3 back, the candle path), round and made-up, each real level once -- the same
  trades as 09a6353, with their R.
  PER TOUCH (t = the 1m candle in which the bid first reaches the level):
    - the TRIGGER, as MT5 triggers a stop order: a sell stop (price falling into the level) on
      the first BID at or below it, a buy stop (rising into it) on the first ASK at or above it;
      searched from 2 minutes before the candle to its end (a buy stop's ask can get there first).
    - JUMP = how far past the level that tick is: level - bid for a sell, ask - level for a buy.
    - SLIP = how much worse the trigger tick is than the price the 1m study already filled at (the
      level, or the candle's open when it opened beyond the level): the order fills at the trigger
      tick, so this is the slippage the candles could not see. (A gap the study already filled at
      its open is not charged twice.)
    - SLIP 1 s = the same at the first tick at least 1 second after the trigger: an order that
      takes a second to reach the market (reported, not judged).
    - SPREAD = ask - bid at the trigger tick; also its median over the 2 minutes before the candle.
    - The round trip's cost = one spread + the slip; in R = the cost over the trade's own risk.
      (Conservative for a buy stop: it triggers on the ask, so its fill already includes the
      spread; a sell pays the spread when it buys back.)
    - Left out and counted: no trigger in the window (no ticks), and a buy stop whose ask was
      already at the level at the window's start (it triggered earlier than the window shows).
  THE DECISION -- the edge SURVIVES THE FILLS if, with every trade charged its measured slip plus
  a $0.20 spread (Exness-like, as before) instead of the flat $0.20:
      1. the round-number trade's average R after costs is > 0, and
      2. it is above the made-up levels' average R charged the same way.
  It SURVIVES ON DUKASCOPY'S OWN PRICES if both hold with Dukascopy's measured spread at the
  trigger instead of the $0.20. Reported, not judged: the 1-second slip, by side and by step, the
  shares of jumps over $0.10 / $0.50 / $1, and how often a buy stop triggers before the bid gets
  there. Measured only on the touches the 1m study traded: a buy stop also triggers when the ask
  alone reaches the level, and those extra trades are not in this set.

RESULT (docs/WHAT_WORKS.md, "ROUND NUMBERS, THE REAL FILLS"): SURVIVES THE FILLS, and on
Dukascopy's own prices. 1,194 of 1,226 touches measured (293 round). The round trade makes
+0.063R a trade with the measured slip and a $0.20 spread (+0.076 at the flat $0.20), +0.030R on
Dukascopy's own spread; made-up levels -0.021 / -0.059. Round numbers do not fill worse: the slip
averages $0.29 at both (median jump $0.07; 1 in 10 over $0.50). Dukascopy's spread is $0.61 at the
trigger (median), three times the $0.20 assumed. The download: Dukascopy refuses about a quarter
of the requests made 4 at a time (the library then fails on a non-data answer); three passes (4,
2 and 1 at a time) fetched all 1,267 hours, 1,262 of them whole.
"""
from __future__ import annotations

import sys
import time
from concurrent.futures import ThreadPoolExecutor, wait
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from experiments import round_numbers_1m as G
from experiments import round_numbers_study as R

ROOT = Path(__file__).resolve().parents[1]
TICKS = ROOT / "data" / "xauusd_ticks"          # one parquet per hour: every tick of that hour
OUT = G.OUT.parent / "ticks"                    # experiments/results/round_numbers/ticks
BEFORE_MIN, AFTER_MIN = 2, 10                   # minutes of ticks kept around each touch candle
LATER_S = 1.0                                   # "jump 1 s": the first tick this long after
SPREAD = 0.20                                   # the Exness-like spread of the earlier studies
H_NS, MIN_NS, S_NS = 3600 * 10**9, 60 * 10**9, 10**9
HEADLINE = (0.15, 0.3)


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE TOUCHES AND THEIR TICKS
# ═════════════════════════════════════════════════════════════════════════════════════════════
def touches() -> pd.DataFrame:
    """Every 2024-26 approach of the headline trade, round and made-up, each real level once."""
    g = G.Gold1m()
    x = G._pick(g.tr, "1m", "Gold", HEADLINE, G.HEADLINE)
    return x[x["own"]].reset_index(drop=True)


def hours_needed(tc: pd.DataFrame) -> List[int]:
    """The hours (as hours since 1970) that the touches' windows reach into."""
    a = (tc["t_ns"].to_numpy(np.int64) - BEFORE_MIN * MIN_NS) // H_NS
    b = (tc["t_ns"].to_numpy(np.int64) + AFTER_MIN * MIN_NS) // H_NS
    return sorted(set(a.tolist()) | set(b.tolist()))


def hour_path(h: int) -> Path:
    return TICKS / f"{pd.Timestamp(h * H_NS, tz='UTC'):%Y%m%d%H}.parquet"


def fetch_hour(h: int) -> pd.DataFrame:
    """Every Dukascopy XAU/USD tick of one hour: time, bid, ask and their volumes."""
    import dukascopy_python as d
    from quant.alerts.feeds import _DukascopyRequests
    d.requests = _DukascopyRequests                  # a timeout per request, kept connections
    a = pd.Timestamp(h * H_NS, tz="UTC")
    b = a + pd.Timedelta(hours=1)
    raw = d.fetch("XAU/USD", d.INTERVAL_TICK, d.OFFER_SIDE_BID, a.to_pydatetime(),
                  b.to_pydatetime(), max_retries=3)
    df = raw.reset_index() if raw is not None else pd.DataFrame()
    if df.empty:
        return pd.DataFrame({"t": pd.Series(dtype="datetime64[ns, UTC]"),
                             **{c: pd.Series(dtype=float) for c in ("bid", "ask", "bid_vol",
                                                                    "ask_vol")}})
    df = df.rename(columns={"timestamp": "t", "bidPrice": "bid", "askPrice": "ask",
                            "bidVolume": "bid_vol", "askVolume": "ask_vol"})
    df["t"] = pd.to_datetime(df["t"], utc=True)
    df = df[(df["t"] >= a) & (df["t"] < b)]
    return df[["t", "bid", "ask", "bid_vol", "ask_vol"]].reset_index(drop=True)


def download(hours: Optional[List[int]] = None, workers: int = 4, batch_timeout: float = 600,
             verbose: bool = True) -> int:
    """Fetch every needed hour not yet on disk, `workers` at a time; an hour that fails is not
    written, so a second run fetches it again. Returns how many hours are still missing."""
    hours = hours_needed(touches()) if hours is None else hours
    TICKS.mkdir(parents=True, exist_ok=True)
    todo = [h for h in hours if not hour_path(h).exists()]
    if verbose:
        print(f"{len(hours)} hours needed, {len(todo)} to fetch", flush=True)
    t0 = time.time()
    pool = ThreadPoolExecutor(max_workers=workers)
    done = failed = 0
    for i in range(0, len(todo), 10 * workers):
        batch = {pool.submit(fetch_hour, h): h for h in todo[i:i + 10 * workers]}
        fin, stuck = wait(batch, timeout=batch_timeout)
        for f in fin:
            h = batch[f]
            try:
                f.result().to_parquet(hour_path(h), index=False)
                done += 1
            except Exception as e:                   # noqa: BLE001 -- counted, fetched next run
                failed += 1
                if verbose:
                    print(f"  {hour_path(h).stem}: {type(e).__name__} {e}", flush=True)
        if stuck:                                    # a hung request: start a fresh pool
            failed += len(stuck)
            pool.shutdown(wait=False, cancel_futures=True)
            pool = ThreadPoolExecutor(max_workers=workers)
        if verbose:
            print(f"  {done + failed}/{len(todo)} ({failed} failed, "
                  f"{time.time() - t0:.0f} s)", flush=True)
    pool.shutdown(wait=False)
    missing = sum(not hour_path(h).exists() for h in hours)
    if verbose:
        print(f"done: {missing} hours still missing", flush=True)
    return missing


def check_hours(hours: List[int], tol: float = 0.0015) -> pd.DataFrame:
    """Is every saved hour complete? Dukascopy's 1m bid candles are built from these same ticks,
    so a whole hour's bid ticks must give every minute's high and low (data/xauusd_1m). A fetch
    that stopped early -- the library ends quietly on an empty page -- misses minutes here.
    One row per hour: minutes in the candles, minutes matched, and whether the hour is whole."""
    m1 = G.load("Gold", "1m")[["open_time", "high", "low"]]
    m1 = m1.assign(h=m1["open_time"].astype("int64") // H_NS)
    rows = {}
    for h in hours:
        cand = m1[m1["h"] == h]
        if not hour_path(h).exists():
            rows[h] = {"candles": len(cand), "matched": 0, "whole": False}
            continue
        tk = pd.read_parquet(hour_path(h))
        if tk.empty:
            rows[h] = {"candles": len(cand), "matched": 0, "whole": cand.empty}
            continue
        g = (tk.assign(open_time=pd.to_datetime(tk["t"], utc=True).dt.floor("min"))
             .groupby("open_time")["bid"].agg(["max", "min"]))
        x = cand.set_index("open_time").join(g, how="left")
        ok = ((x["high"] - x["max"]).abs() <= tol) & ((x["low"] - x["min"]).abs() <= tol)
        rows[h] = {"candles": len(cand), "matched": int(ok.sum()),
                   "whole": bool(len(cand) and ok.all())}
    out = pd.DataFrame(rows).T
    out["hour"] = out.index.astype(np.int64)
    out.index = [hour_path(h).stem for h in out.index]
    return out


def not_whole(tc: pd.DataFrame, check: pd.DataFrame) -> np.ndarray:
    """True for a touch whose window reaches an hour that is not whole (check_hours)."""
    bad = set(check.loc[~check["whole"].astype(bool), "hour"].astype(np.int64).tolist())
    a = (tc["t_ns"].to_numpy(np.int64) - BEFORE_MIN * MIN_NS) // H_NS
    b = (tc["t_ns"].to_numpy(np.int64) + AFTER_MIN * MIN_NS) // H_NS
    return np.array([x in bad or y in bad for x, y in zip(a, b)], bool)


def load_ticks(hours: List[int]) -> pd.DataFrame:
    """The saved ticks of these hours, in time order (an hour not on disk is simply absent)."""
    parts = [pd.read_parquet(hour_path(h)) for h in hours if hour_path(h).exists()]
    parts = [x for x in parts if len(x)]
    if not parts:
        return pd.DataFrame(columns=["t", "bid", "ask", "bid_vol", "ask_vol"])
    df = pd.concat(parts, ignore_index=True)
    return df.drop_duplicates("t", keep="last").sort_values("t").reset_index(drop=True)


# ═════════════════════════════════════════════════════════════════════════════════════════════
# THE MEASUREMENT (rules in the module docstring, fixed before any tick was measured)
# ═════════════════════════════════════════════════════════════════════════════════════════════
def measure(tc: pd.DataFrame, ticks: pd.DataFrame) -> pd.DataFrame:
    """One row per touch: status, the trigger's time and lead over the candle, jump, slip, slip
    1 s, spread at the trigger and its median over the 2 minutes before the candle."""
    t = pd.to_datetime(ticks["t"], utc=True).astype("int64").to_numpy() if len(ticks) else \
        np.zeros(0, np.int64)
    bid = ticks["bid"].to_numpy(float) if len(ticks) else np.zeros(0)
    ask = ticks["ask"].to_numpy(float) if len(ticks) else np.zeros(0)
    rows = []
    for t0, L, side, e in zip(tc["t_ns"].to_numpy(np.int64), tc["level"].to_numpy(float),
                              tc["side"].to_numpy(np.int64), tc["entry"].to_numpy(float)):
        w0 = t0 - BEFORE_MIN * MIN_NS
        a = np.searchsorted(t, w0, "left")
        c = np.searchsorted(t, t0, "left")               # the first tick of the touch candle
        b = np.searchsorted(t, t0 + MIN_NS, "left")       # past the touch candle
        row = {"status": "ok", "trigger_ns": np.nan, "lead_s": np.nan, "jump": np.nan,
               "slip": np.nan, "slip_1s": np.nan, "spread": np.nan,
               "spread_before": float(np.median(ask[a:c] - bid[a:c])) if c > a else np.nan}
        if b <= a:
            row["status"] = "no ticks"
            rows.append(row)
            continue
        hit = bid[a:b] <= L if side > 0 else ask[a:b] >= L
        if hit[0] and a == c:                            # no tick before the candle to judge by
            pass
        elif hit[0]:                                     # already beyond at the window's start
            row["status"] = "before window"
            rows.append(row)
            continue
        if not hit.any():
            row["status"] = "no trigger"
            rows.append(row)
            continue
        j = a + int(np.argmax(hit))
        fill = bid[j] if side > 0 else ask[j]
        row["trigger_ns"] = float(t[j])
        row["lead_s"] = max(0.0, (t0 - t[j]) / S_NS)
        row["jump"] = L - fill if side > 0 else fill - L
        row["slip"] = e - fill if side > 0 else fill - e
        row["spread"] = ask[j] - bid[j]
        k = np.searchsorted(t, t[j] + int(LATER_S * S_NS), "left")
        if k < len(t) and t[k] < t0 + AFTER_MIN * MIN_NS:
            later = bid[k] if side > 0 else ask[k]
            row["slip_1s"] = e - later if side > 0 else later - e
        rows.append(row)
    return pd.concat([tc.reset_index(drop=True), pd.DataFrame(rows)], axis=1)


def with_costs(m: pd.DataFrame) -> pd.DataFrame:
    """R after each cost: the flat $0.20 (the 1m study), $0.20 + the slip, Dukascopy's spread +
    the slip, and both with the 1-second slip."""
    m = m.copy()
    r, rk = m["r"].to_numpy(float), m["risk"].to_numpy(float)
    m["R flat 0.20"] = r - G.COSTS["Gold"] / rk
    m["R 0.20 + slip"] = r - (SPREAD + m["slip"]) / rk
    m["R dukascopy"] = r - (m["spread"] + m["slip"]) / rk
    m["R 0.20 + slip 1s"] = r - (SPREAD + m["slip_1s"]) / rk
    m["R dukascopy 1s"] = r - (m["spread"] + m["slip_1s"]) / rk
    return m


COSTS = ("R flat 0.20", "R 0.20 + slip", "R dukascopy", "R 0.20 + slip 1s", "R dukascopy 1s")


def _ok(m: pd.DataFrame) -> pd.DataFrame:
    return m[m["status"] == "ok"]


def status_table(m: pd.DataFrame) -> pd.DataFrame:
    t = m.assign(kind=np.where(m["grid"] == 0, "round", "made-up"))
    return pd.crosstab(t["status"], t["kind"], margins=True)


def fill_table(m: pd.DataFrame) -> pd.DataFrame:
    """The fills, round against made-up, by side: jump, slip, spread."""
    rows = {}
    k = _ok(m)
    for kind, x in (("round", k[k["grid"] == 0]), ("made-up", k[k["grid"] > 0])):
        for sname, y in (("all", x), ("sell stops (falling into it)", x[x["side"] > 0]),
                         ("buy stops (rising into it)", x[x["side"] < 0])):
            if y.empty:
                continue
            rows[(kind, sname)] = {
                "touches": len(y),
                "jump median $": round(float(y["jump"].median()), 3),
                "slip mean $": round(float(y["slip"].mean()), 3),
                "slip p90 $": round(float(y["slip"].quantile(0.9)), 3),
                "slip > $0.10 %": round(100 * float((y["slip"] > 0.10).mean()), 1),
                "slip > $0.50 %": round(100 * float((y["slip"] > 0.50).mean()), 1),
                "slip > $1 %": round(100 * float((y["slip"] > 1.0).mean()), 1),
                "slip 1s mean $": round(float(y["slip_1s"].mean()), 3),
                "spread median $": round(float(y["spread"].median()), 3),
                "spread before median $": round(float(y["spread_before"].median()), 3),
                "triggered before the candle %": round(100 * float((y["lead_s"] > 0).mean()), 1)}
    return pd.DataFrame(rows).T


def cost_table(m: pd.DataFrame) -> pd.DataFrame:
    """The round-number trade against made-up levels under each cost (touches measured only)."""
    k = with_costs(_ok(m))
    r, f = k[k["grid"] == 0], k[k["grid"] > 0]
    rows = {}
    for col in COSTS:
        a, b = r.dropna(subset=[col]), f.dropna(subset=[col])
        se = R._boot_diff(a[col].to_numpy(float), R._cl(a), b[col].to_numpy(float), R._cl(b))
        rows[col] = {"round trades": len(a), "round R": round(float(a[col].mean()), 3),
                     "made-up R": round(float(b[col].mean()), 3),
                     "round - made-up": round(float(a[col].mean() - b[col].mean()), 3),
                     "se": round(se, 3) if se == se else np.nan}
    return pd.DataFrame(rows).T


def step_table(m: pd.DataFrame) -> pd.DataFrame:
    """Each real level in its own class's grid, against its made-up levels: slip and R."""
    k = with_costs(_ok(m))
    rows = {}
    for S, x in k.groupby("step"):
        r, f = x[x["grid"] == 0], x[x["grid"] > 0]
        rows[S] = {"round touches": len(r), "round slip mean $": round(float(r["slip"].mean()), 3),
                   "made-up slip mean $": round(float(f["slip"].mean()), 3),
                   "round R 0.20 + slip": round(float(r["R 0.20 + slip"].mean()), 3),
                   "made-up R 0.20 + slip": round(float(f["R 0.20 + slip"].mean()), 3)}
    return pd.DataFrame(rows).T


def verdict(m: pd.DataFrame) -> pd.DataFrame:
    """The pre-registered decision (module docstring)."""
    c = cost_table(m)
    rows = []
    for name, col in (("the fills ($0.20 spread + the measured slip)", "R 0.20 + slip"),
                      ("Dukascopy's own prices (its spread + the slip)", "R dukascopy")):
        rr, d = c.loc[col, "round R"], c.loc[col, "round - made-up"]
        rows.append((f"{name}: round R after costs", rr, "> 0", bool(rr > 0)))
        rows.append((f"{name}: round - made-up", d, "> 0", bool(d > 0)))
    out = pd.DataFrame(rows, columns=["test", "value", "rule", "passes"]).set_index("test")
    fills = bool(out["passes"].iloc[0:2].all())
    duka = bool(out["passes"].iloc[2:4].all())
    out.loc["VERDICT: survives the fills"] = ["", "", fills]
    out.loc["VERDICT: survives on Dukascopy's own prices"] = ["", "", duka]
    return out


def run(verbose: bool = True) -> pd.DataFrame:
    tc = touches()
    hours = hours_needed(tc)
    missing = [h for h in hours if not hour_path(h).exists()]
    if missing:
        print(f"{len(missing)} of {len(hours)} hours are not on disk: run `fetch` first",
              flush=True)
    m = measure(tc, load_ticks(hours))
    check = check_hours(hours)
    m.loc[not_whole(tc, check), "status"] = "hour not whole"     # the committed rule: an hour
    OUT.mkdir(parents=True, exist_ok=True)                        # counts only if it is whole
    check.to_csv(OUT / "hours_checked.csv")
    m.to_parquet(OUT / "fills.parquet", index=False)
    if verbose:
        with pd.option_context("display.width", 250, "display.max_columns", 30):
            for name, fn in (("status", status_table), ("verdict", verdict),
                             ("costs", cost_table), ("fills", fill_table), ("steps", step_table)):
                print(f"\n== {name}\n{fn(m).to_string()}")
    return m


class Fills:
    """The saved measurement."""
    def __init__(self):
        self.m = pd.read_parquet(OUT / "fills.parquet")

    def status(self):
        return status_table(self.m)

    def verdict(self):
        return verdict(self.m)

    def costs(self):
        return cost_table(self.m)

    def fills(self):
        return fill_table(self.m)

    def steps(self):
        return step_table(self.m)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "fetch":
        download()
    else:
        run()
