"""
HOW MUCH TO RISK A TRADE IN A CHALLENGE -- a fixed share of the starting balance, or a share of the
ROOM left above the loss floor? (2026-12-01)

The user, 1 Dec: "17.5 months is too long ... build upon what works". Every trade change tested
today either failed or helped little; this changes no trade, only the bet. A fixed bet (prop_firm:
risk % of the starting balance) bets the same near the floor as far above it. ROOM SIZING bets
f x (balance - floor) on each entry: smaller after losses, larger after wins, so the floor is
approached ever more slowly and the target ever faster.

EVERYTHING BELOW WAS FIXED BEFORE ANY OF IT WAS MEASURED.
  THE TRADES: the gold round-number trade as prop_firm's RN, with the capped order's cost ($0.20
    + $0.10 slip); TWO_STEP (+10% then +5%, 5% daily from the day's start, 10% total, 4 days),
    no time limit, a challenge started every Monday; prop_firm's rules otherwise (no trade that
    could touch a limit at 1.1x every open stop).
  THE SCORE: months per pass = median months to pass both phases / the share that pass (about the
    months to get funded when a failed challenge is restarted). Lower is better.
  CANDIDATES: fixed 1, 1.5, 2, 2.5% and room f = 0.10, 0.15, 0.20, 0.25, 0.30.
  THE CHOICE: within each kind, the lowest months per pass for challenges started 2006-2015.
  ADOPT ROOM SIZING if the chosen room beats the chosen fixed bet for challenges started 2016-2019
  AND 2020 - Jun 2024.

    python -m experiments.prop_sizing
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from experiments import prop_firm as P

FIXED = (1.0, 1.5, 2.0, 2.5)
ROOMS = (0.10, 0.15, 0.20, 0.25, 0.30)
ERAS = {"choose 2006-15": ("2006-01-01", "2015-12-31"), "judge 2016-19": ("2016-01-01", "2019-12-31"),
        "judge 2020-24": ("2020-01-01", "2024-06-30")}


def trades() -> pd.DataFrame:
    d = P._rn(0.10, False)
    d = d[np.isfinite(d["r"]) & (d["t_out"] >= d["t_in"])]
    return d.sort_values("t_in", kind="stable").reset_index(drop=True)


def score(runs: pd.DataFrame) -> dict:
    s = P.summarise(runs)
    p = s["pass all %"]
    mpp = s["months to pass"] / (p / 100) if p and p == p and p > 0 else np.inf
    return {"pass %": p, "months to pass": s["months to pass"], "months per pass": round(mpp, 1)}


def table(d: pd.DataFrame) -> pd.DataFrame:
    mon = P.mondays(int(d["t_in"].iloc[0]), int(d["t_in"].iloc[-1]))
    rows = {}
    for era, (a, b) in ERAS.items():
        st = mon[(mon >= pd.Timestamp(a, tz="UTC").value) & (mon <= pd.Timestamp(b, tz="UTC").value)]
        for x in FIXED:
            rows[(era, "fixed", x)] = score(P.simulate(d, "TWO_STEP", 0, x, starts=st))
        for f in ROOMS:
            rows[(era, "room", f)] = score(P.simulate(d, "TWO_STEP", 0, 1.0, starts=st, room=f))
    return pd.DataFrame(rows).T


def verdict(t: pd.DataFrame) -> dict:
    ch = t.loc["choose 2006-15"]
    best_fixed = ch.loc["fixed"]["months per pass"].astype(float).idxmin()
    best_room = ch.loc["room"]["months per pass"].astype(float).idxmin()
    out = {"fixed chosen": f"{best_fixed:g}%", "room chosen": f"f = {best_room:g}"}
    wins = []
    for era in ("judge 2016-19", "judge 2020-24"):
        a = float(t.loc[(era, "room", best_room), "months per pass"])
        b = float(t.loc[(era, "fixed", best_fixed), "months per pass"])
        out[f"{era}: room / fixed months per pass"] = f"{a:.1f} / {b:.1f}"
        wins.append(a < b)
    out["ADOPT room sizing"] = bool(all(wins))
    return out


def run(verbose: bool = True) -> pd.DataFrame:
    t = table(trades())
    t.to_csv(P.OUT / "sizing.csv")
    if verbose:
        with pd.option_context("display.width", 200):
            print(t.to_string())
            print(pd.Series(verdict(t)).to_string())
    return t


if __name__ == "__main__":
    run()
