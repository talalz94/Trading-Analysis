"""
NOTEBOOK 27 -- THE PROP-FIRM ROUTES FOR THE GOLD ROUND-NUMBER TRADE, best first.

Nothing here is new research. It lists what two studies measured, each with its rules and decision
fixed before it ran:
    experiments/prop_firms_bots.py   13 challenge programs: the challenge, then the funded account
                                     (rules ed31a7c, results 1a2f99f)
    experiments/prop_instant.py      instant funding, no challenge (rules ba7b83e)
Both saved their tables in experiments/results/prop_firm/; RERUN = True runs them again (minutes).

Every number is per $100K account, bought on a weekday of the chosen ERA and followed for 24 months,
with the gold trade at the risk each study chose on 2006-15 purchases (never on the era shown):
    passed %          challenges passed
    months to pass    median
    first payout      median months to the first payout, of the accounts that were paid
    lost in a year %  accounts lost within 12 months: a failed challenge or a breached account
    a month $         net per account over 24 months (payouts less the fee, refunds counted) / 24
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from experiments import prop_firm as P

CONFIG_NAMES = ("ERA", "RUNS_ON", "TOP", "SHOW_INSTANT", "RERUN")
ERAS = ("2006-15", "2016-19", "2020-24")
PLACES = (None, "home", "server")
NET = "net per account, 24 months $"

# where each program lets the trading program run (the studies' reading of the firms' own pages,
# 2 Dec 2026): FundingPips and Goat Funded Trader ban VPS, so their programs run at home
_PLACE = {"bot at home only": "home", "bot + VPS": "server", "bot (VPS not confirmed)": "server"}
_INSTANT_PLACE = {"GFT Instant GOAT": "home", "GFT Instant Premium": "home",
                  "GFT Instant HERO": "home", "FN Stellar Instant": "server"}
_WHERE = {"home": "your own PC, on all day", "server": "a rented server (VPS)"}


def settings(cfg) -> dict:
    """The config's settings, each checked: a name missing, unknown or out of range is refused by
    name. `cfg` is the config module or a dict."""
    d = cfg if isinstance(cfg, dict) else {k: getattr(cfg, k) for k in dir(cfg) if k.isupper()}
    unknown = sorted(k for k in d if k.isupper() and k not in CONFIG_NAMES)
    missing = [k for k in CONFIG_NAMES if k not in d]
    if unknown or missing:
        raise ValueError(f"nb27_config: unknown {unknown}, missing {missing}")
    s = {k: d[k] for k in CONFIG_NAMES}
    if s["ERA"] not in ERAS:
        raise ValueError(f"ERA: one of {ERAS}, got {s['ERA']!r}")
    if s["RUNS_ON"] not in PLACES:
        raise ValueError(f"RUNS_ON: None, 'home' or 'server', got {s['RUNS_ON']!r}")
    if not isinstance(s["TOP"], int) or s["TOP"] < 1:
        raise ValueError(f"TOP: a whole number from 1, got {s['TOP']!r}")
    for k in ("SHOW_INSTANT", "RERUN"):
        if not isinstance(s[k], bool):
            raise ValueError(f"{k}: True or False, got {s[k]!r}")
    return s


def load(rerun: bool = False) -> dict:
    """The two studies' tables: "programs" and "verdict" (prop_firms_bots), "instant" and "bench"
    (prop_instant). Read from experiments/results/prop_firm/, or run again with `rerun`."""
    if rerun:
        from experiments import prop_firms_bots as B
        from experiments import prop_instant as I
        a, b = B.run(verbose=False), I.run(verbose=False)
        return {"programs": a["table"], "verdict": a["verdict"], "instant": b["programs"],
                "bench": b["bench"]}
    f = P.OUT
    need = ("bots_programs.csv", "bots_verdict.csv", "instant.csv", "instant_bench.csv")
    gone = [n for n in need if not (f / n).exists()]
    if gone:
        raise FileNotFoundError(f"{gone} not in {f}: set RERUN = True once")
    t = pd.read_csv(f / "bots_programs.csv", index_col=[0, 1, 2, 3]).sort_index()
    i = pd.read_csv(f / "instant.csv", index_col=[0, 1, 2]).sort_index()
    b = pd.read_csv(f / "instant_bench.csv", index_col=[0, 1]).sort_index()
    v = pd.read_csv(f / "bots_verdict.csv", index_col=0)
    return {"programs": t, "verdict": v, "instant": i, "bench": b}


def _instant_risks(inst: pd.DataFrame) -> dict:
    """Each instant program's risk: the one with the best 2006-15 net, as prop_instant.verdict
    chose it."""
    out = {}
    for prog in inst.index.get_level_values(1).unique():
        x = inst.xs(("2006-15", prog), level=(0, 1))[NET].astype(float)
        out[prog] = float(x.idxmax())
    return out


def routes(cfg, tables: dict | None = None) -> pd.DataFrame:
    """One row per route at its chosen risk, numbers as numbers, best "a month" first in ERA."""
    s = settings(cfg)
    T = tables if tables is not None else load(s["RERUN"])
    t, v, inst = T["programs"], T["verdict"], T["instant"]
    rows = []
    for prog, r in v.iterrows():
        rc, rf = (float(x) for x in str(r["challenge / funded risk %"]).split("/"))
        cell = lambda era: t.loc[(era, prog, rc, rf)]
        x = cell(s["ERA"])
        rows.append({"route": prog, "place": _PLACE[r["access"]], "kind": "challenge",
                     "risk": f"{rc:g} / {rf:g}", "passed %": float(x["challenges passed %"]),
                     "months to pass": float(x["months to pass (median)"]),
                     "first payout": float(x["months to first payout (median of those paid)"]),
                     "lost in a year %": float(x["lost within 12 months %"]),
                     "a month $": float(x["net a month $"]),
                     **{f"a month {e}": float(cell(e)["net a month $"]) for e in ERAS}})
    if s["SHOW_INSTANT"]:
        for prog, q in _instant_risks(inst).items():
            x = inst.loc[(s["ERA"], prog, q)]
            rows.append({"route": prog, "place": _INSTANT_PLACE[prog], "kind": "instant",
                         "risk": f"{q:g}", "passed %": np.nan, "months to pass": np.nan,
                         "first payout": float(x["months to first payout (median of those paid)"]),
                         "lost in a year %": float(x["lost within 12 months %"]),
                         "a month $": float(x["net a month $"]),
                         **{f"a month {e}": float(inst.loc[(e, prog, q), "net a month $"])
                            for e in ERAS}})
    out = pd.DataFrame(rows)
    if s["RUNS_ON"] is not None:
        out = out[out["place"] == s["RUNS_ON"]]
    out = out.sort_values("a month $", ascending=False, kind="stable").head(s["TOP"])
    return out.set_index("route")


def pathways(cfg, tables: dict | None = None) -> pd.DataFrame:
    """routes() written to be read: '94%', '$605', and the three eras side by side."""
    r = routes(cfg, tables)

    def num(v, fmt):
        return "" if pd.isna(v) else fmt.format(v)
    eras = " / ".join(ERAS)
    return pd.DataFrame({
        "runs on": [_WHERE[p] for p in r["place"]],
        "risk % (challenge / funded)": r["risk"],
        "passed": [num(v, "{:.0f}%") if k == "challenge" else "no challenge"
                   for v, k in zip(r["passed %"], r["kind"])],
        "months to pass": [num(v, "{:.1f}") for v in r["months to pass"]],
        "months to first payout": [num(v, "~{:.1f}") for v in r["first payout"]],
        "lost within a year": [num(v, "{:.0f}%") for v in r["lost in a year %"]],
        "a month": [num(v, "${:,.0f}") for v in r["a month $"]],
        f"a month, bought {eras}": [" / ".join(f"${r.loc[i, f'a month {e}']:,.0f}" for e in ERAS)
                                    for i in r.index],
    }, index=r.index)
