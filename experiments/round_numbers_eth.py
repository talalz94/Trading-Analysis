"""
ROUND NUMBERS ON ETHEREUM -- the one market the user named that the gold trade was never run on
(2026-12-02). The user: "why are you not suggesting any other commodity like
btc/eth/usdjpy/nasdaq100/oil etc ?" BTC, USD/JPY and the Nasdaq 100 were run on 1m candles (round
levels no better than made-up ones), WTI on 1m 2012-26 (fails), silver, copper, platinum, the S&P
500 and six currency pairs on 1m (none pays after costs), 14 commodities on hourly candles. Not ETH.

FIXED BEFORE THE RUN:
  - THE TRADE, unchanged (round_numbers_1m): when price first touches a round level after being
    0.5 DATR away, a stop order at the level in the direction of travel (at the open if the candle
    opened beyond it), target 0.15 DATR beyond the level, stop 0.3 DATR back, out after 24 hours.
  - THE CANDLES: Binance ETH/USDT 5m from the cache, Jan 2019 - Nov 2026 (no 1m ETH is kept here).
    The day's range from UTC days (crypto trades every day). The 5m candle that fills the order is
    read three ways: its own path (the headline), best case, worst case -- on gold's 5m candles
    that reading changed 1.4% of these trades.
  - THE LEVELS: round_numbers_more.round_steps of its prices (5, 10, 50, 100, 500, 1000 ... where
    the step is >= 1 DATR); made-up levels 3/8 and 5/8 of a step away.
  - COST: 0.05% of the price a round trip (about $1.50 at $3,000 -- a prop firm's CFD spread;
    Binance's own fee is lower). Also reported at no cost, which separates "no effect" from "the
    cost eats it".
  - VERDICT: round_numbers_breadth.verdict's six tests -- the gold old-years tests -- by year.

RESULT (docs/WHAT_WORKS.md, "ROUND NUMBERS ON ETHEREUM"): PASS -- the run past is REAL on ETH --
but NOT AS A TRADE on these candles.
  - Round 74.2% won against made-up 66.2% (1,022 / 3,164 trades, ~130 round trades a year):
    +0.117R (t 4.7); 7 of 8 years (p 0.035); both halves (+0.093 / +0.141); best and worst reading
    +0.113 / +0.146.
  - After the 0.05% cost: +0.078R a trade on the candle path, 7 of 8 years positive, +0.074 without
    the best 1%; but -0.067R in the worst reading (test 4). On 5m the fill candle decides ~10% of
    ETH's trades (win 74.2% -> 64.5%), against 1.4% of gold's: the test that settles it is ETH on
    1m candles, as it was for gold.

    python -m experiments.round_numbers_eth
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from experiments import round_numbers_1m as G
from experiments import round_numbers_breadth as B
from experiments import round_numbers_more as M
from experiments import round_numbers_study as R
from experiments.fvg_magnet import daily_atr_on

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "experiments" / "results" / "round_numbers" / "eth"
FILE = ROOT / "data" / "binance_spot_ETHUSDT_5m.parquet"
START, END = "2019-01-01", "2026-12-01"
COST = 0.0005                                   # of the price, one round trip
HORIZON = 288                                   # 24 hours of 5m candles
RUN = B.HEADLINE_RUN                            # (0.15, 0.3)
RULES = (3, 1, 2)


def load() -> pd.DataFrame:
    df = pd.read_parquet(FILE, columns=["open_time", "open", "high", "low", "close"])
    df["open_time"] = pd.to_datetime(df["open_time"], utc=True)
    df = df.drop_duplicates("open_time").sort_values("open_time")
    df = df[(df["open_time"] >= pd.Timestamp(START, tz="UTC"))
            & (df["open_time"] < pd.Timestamp(END, tz="UTC"))].reset_index(drop=True)
    df["A"] = daily_atr_on(df, "BTC")           # UTC days, as for BTC
    return df


def trades(df: pd.DataFrame, cost: float = COST) -> pd.DataFrame:
    """The gold trade on every approach to a real or made-up level, under the three readings."""
    steps = M.round_steps(df["close"].to_numpy(float))
    ev = R.events_for("ETH", df, 0.0, "5m", steps=steps, split=M.median_split(df))
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    k = ev["k"].to_numpy(np.int64)
    L = ev["level"].to_numpy(float)
    side = ev["side"].to_numpy(np.int64)
    a = ev["A"].to_numpy(float)
    parts = []
    for rule in RULES:
        f, r, rk, e, x, px = G._run_read(o, h, l, c, k, L, side, a, RUN[0], RUN[1], HORIZON, rule)
        y = ev.loc[f, G.KEEP].reset_index(drop=True)
        y["market"] = "ETH"
        y["run"], y["back"], y["rule"] = RUN[0], RUN[1], rule
        y["r"], y["risk"], y["entry"], y["x"], y["exit"] = r[f], rk[f], e[f], x[f], px[f]
        y["cost_r"] = cost * e[f] / rk[f]
        parts.append(y)
    out = pd.concat(parts, ignore_index=True)
    out["net"] = out["r"] - out["cost_r"]
    out["win"] = out["r"] > 0
    out["placebo_r"] = np.nan
    return out


def run(verbose: bool = True) -> dict:
    df = load()
    tr = trades(df)
    gross = trades(df, cost=0.0)
    OUT.mkdir(parents=True, exist_ok=True)
    tr.to_parquet(OUT / "trades.parquet")
    res = {"verdict": B.verdict(tr, "ETH"), "verdict, no cost": B.verdict(gross, "ETH"),
           "years": G.year_rows(B.pick(tr, "ETH", RUN, 3)),
           "headline": pd.DataFrame({G.RULES[rule]: G.compare(B.pick(tr, "ETH", RUN, rule))
                                     for rule in RULES}).T}
    if verbose:
        with pd.option_context("display.width", 200):
            for k, v in res.items():
                print(f"\n== {k}\n{v.to_string()}")
    return res


if __name__ == "__main__":
    run()
