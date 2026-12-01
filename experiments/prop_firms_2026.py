"""
THE TOP PROP FIRMS' CHALLENGES (read 1 Dec 2026) THROUGH THE GOLD ROUND-NUMBER TRADE -- how long each
takes to pass, and how often it passes.

The user, 1 Dec: "based on your back testing, whats the best commodity or mix of commodity as per
circumstances? ... and what timeframe to pass, you need to fetch latest prop firms criterias pick
top 5 prop firms and their various criterias". The firms: FTMO, FundedNext, The5ers, FundingPips and
Alpha Capital Group (the top tier in every 2026 ranking read; Alpha as the fifth MT5 / gold firm).

THE RULES BELOW are as each firm's own site stated them on 1 Dec 2026 (pages in SOURCES); prop firms
change them often, so check before buying. What the simulation (experiments/prop_firm.py) models:
the profit target of each phase, the daily loss from the day's starting balance, the overall loss
(static, or trailing the best end-of-day balance), the minimum trading days. NOT modelled: best-day
/ consistency rules (FTMO 1-Step 50%; Alpha on-demand payouts 40%), The5ers' "profitable days"
(>= 0.5% each; counted here as trading days), news windows (all evaluations here allow news),
leverage caps (our sizes fit even Alpha One's 1:9 on metals).

THE TRADE: gold, round numbers, the capped order (fills more than $0.50 past the number refused):
the 2006-26 trades of prop_firm's RN with a $0.20 + $0.10 cost. Challenges start every Monday;
"today's market" = challenges started Jan 2020 - Jun 2024 (the later ones cannot finish in the data).

    python -m experiments.prop_firms_2026
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from experiments import prop_firm as P

# name: (targets, daily loss, overall loss, trailing, min days, fee for $100K in USD, split)
PROGRAMS = {
    "FTMO 2-Step":            ((0.10, 0.05), 0.05, 0.10, False, 4, 590, "80-90%, fee refunded"),
    "FTMO 1-Step":            ((0.10,),      0.03, 0.10, True,  0, None, "best day <= 50%"),
    "FundedNext 2-Step":      ((0.08, 0.05), 0.05, 0.10, False, 5, 550, "80% (95% add-on), refunded"),
    "FundedNext Lite":        ((0.08, 0.04), 0.04, 0.08, False, 5, 400, "80%, refunded 3rd reward"),
    "FundedNext 1-Step":      ((0.10,),      0.03, 0.06, False, 2, 570, "80%, refunded 3rd reward"),
    "The5ers High Stakes":    ((0.10, 0.05), 0.05, 0.10, False, 3, None, "80-100%"),
    "The5ers Hyper Growth":   ((0.10,),      0.03, 0.06, False, 0, None, "75-100%"),
    "FundingPips 2-Step":     ((0.08, 0.05), 0.05, 0.10, False, 3, 652, "up to 100%"),
    "FundingPips 2-Step FLEX": ((0.10, 0.08), 0.04, 0.12, False, 1, 555, "up to 100%"),
    "FundingPips 2-Step Pro": ((0.06, 0.06), 0.03, 0.06, False, 0, 466, "up to 100%"),
    "FundingPips 1-Step FLEX": ((0.12,),     0.03, 0.12, False, 0, 666, "up to 100%"),
    "Alpha Pro 8%":           ((0.08, 0.05), 0.04, 0.08, False, 3, None, "80% (90% add-on)"),
    "Alpha Pro 10% / Swing":  ((0.10, 0.05), 0.05, 0.10, False, 3, None, "80%"),
    "Alpha Pro 6%":           ((0.06, 0.06), 0.03, 0.06, False, 3, 397, "80%"),
    "Alpha One 10%":          ((0.10,),      0.04, 0.06, True,  1, 477, "80% (90% add-on)"),
}
SOURCES = {
    "FTMO": "ftmo.com/en/trading-objectives/, ftmo.com/en/ (prices), ftmo.com/en/faq/...",
    "FundedNext": "fundednext.com/cfds/stellar-2-step, -1-step, -lite; general-rules/cfds/*",
    "The5ers": "the5ers.com/high-stakes/, the5ers.com/hyper-growth/, terms-and-conditions",
    "FundingPips": "fundingpips.com (pricing table, The Originals tab, 1 Dec 2026)",
    "Alpha Capital": "alphacapitalgroup.uk/product/alpha-pro, /alpha-one, /2-step, rules guide",
}
RISKS = (0.5, 0.75, 1.0, 1.5, 2.0, 2.5)
TODAY = ("2020-01-01", "2024-06-30")
ALL = ("2006-01-01", "2024-06-30")


def trades() -> pd.DataFrame:
    d = P._rn(0.10, False)
    d = d[np.isfinite(d["r"]) & (d["t_out"] >= d["t_in"])]
    return d.sort_values("t_in", kind="stable").reset_index(drop=True)


def table(d: pd.DataFrame, era=TODAY) -> pd.DataFrame:
    mon = P.mondays(int(d["t_in"].iloc[0]), int(d["t_in"].iloc[-1]))
    st = mon[(mon >= pd.Timestamp(era[0], tz="UTC").value) & (mon <= pd.Timestamp(era[1], tz="UTC").value)]
    rows = {}
    for name, (tg, daily, total, trail, days, fee, split) in PROGRAMS.items():
        P.TEMPLATES[name] = dict(targets=tg, daily=daily, total=total, trailing=trail, min_days=days)
        for risk in RISKS:
            s = P.summarise(P.simulate(d, name, 0, risk, starts=st))
            p = s["pass all %"]
            m = s["months to pass"]
            rows[(name, risk)] = {"pass %": p, "months to pass": m,
                                  "months per pass": round(m / (p / 100), 1) if p and p == p and p > 0 else np.inf}
    return pd.DataFrame(rows).T


def best(t: pd.DataFrame, min_pass: float = 0.0) -> pd.DataFrame:
    """Per program, the risk with the fewest months per pass (among risks passing >= min_pass %)."""
    out = {}
    for name in PROGRAMS:
        x = t.loc[name]
        x = x[x["pass %"].astype(float) >= min_pass]
        if x.empty:
            continue
        r = x["months per pass"].astype(float).idxmin()
        out[name] = {"risk %": r, **x.loc[r].to_dict()}
    return pd.DataFrame(out).T.sort_values("months per pass")


def run(verbose: bool = True) -> dict:
    d = trades()
    today, all_eras = table(d, TODAY), table(d, ALL)
    today.to_csv(P.OUT / "firms_today.csv")
    all_eras.to_csv(P.OUT / "firms_all.csv")
    res = {"fastest today": best(today), "fastest today, pass >= 80%": best(today, 80.0),
           "fastest all eras": best(all_eras)}
    if verbose:
        with pd.option_context("display.width", 200):
            for k, v in res.items():
                print(f"\n== {k}\n{v.to_string()}")
    return res


if __name__ == "__main__":
    run()
