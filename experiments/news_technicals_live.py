"""
THE LIVE RECORD -- the forward check of experiments/news_technicals.py's T1, on the alerts the
monitor actually SENT (the server's alerts/state/alerts.db, kept since ~8 Nov 2026).

READ-ONLY: the database is opened with mode=ro and nothing in it is changed. Never run the alerts
monitor here: the server runs it.

1. ON THE SERVER, in the browser SSH window (the monitor keeps running):
       cd ~/quant && .venv/bin/python -m experiments.news_technicals_live copy
   It writes ~/alerts_copy.db, a consistent copy (SQLite's own backup, safe while the monitor
   writes). Download it: the window's gear menu > "Download file" > ~/alerts_copy.db written out
   in full (/home/<your user>/alerts_copy.db).
2. ON THIS PC, from the project folder:
       python -m experiments.news_technicals_live score --db "C:\\Users\\<you>\\Downloads\\alerts_copy.db"
   It fetches the 1m candles it needs into the research cache (Dukascopy for gold and USDJPY,
   Binance for BTC), tags every alert with the calendar in data/news and scores it exactly as T1
   does: the race (1 ATR its way before 1 ATR against), TRADE A and B after costs, AFTER / BEFORE /
   QUIET and SAME / OPPOSITE. Writes experiments/results/news_technicals/live_alerts.csv and
   live_summary.csv.

The live record is a few weeks, so it can confirm or contradict the history's direction; it cannot
pass anything by itself.
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SYMBOLS = {"Gold": ("XAUUSD", "dukascopy"), "USDJPY": ("USDJPY", "dukascopy"),
           "BTC": ("BTCUSDT", "binance")}
# the live config's alert names (alerts/alerts_config_trendlines.py) -> T1's families
ALERT_FAMILY = {"trendline broken": "S1", "trendline broken, 1m": "S2 1m",
                "early break, 15m-4h lines": "S3 early", "early break, 5m lines": "S4 early 1m",
                "wedge / triangle formed": "S5 patterns"}


def copy_db(src: str = "alerts/state/alerts.db", dst: str = "~/alerts_copy.db") -> Path:
    """A consistent copy of the monitor's database, opened read-only (SQLite's backup API)."""
    d = Path(dst).expanduser()
    s = sqlite3.connect(f"file:{Path(src).resolve().as_posix()}?mode=ro", uri=True)
    t = sqlite3.connect(str(d))
    with t:
        s.backup(t)
    s.close()
    t.close()
    return d


def read_alerts(db: str):
    """The technical alerts that were SENT, as T1's signals: market, family, tf (the LINE's for an
    early break), signal close time t (ns), direction, the price in the email."""
    import numpy as np
    import pandas as pd
    con = sqlite3.connect(f"file:{Path(db).resolve().as_posix()}?mode=ro", uri=True)
    ev = pd.read_sql_query("SELECT alert, market, tf, close_time, what, side, price, status, late "
                           "FROM events WHERE status = 'sent'", con)
    con.close()
    ev = ev[ev["alert"].isin(ALERT_FAMILY) & ev["side"].isin(["bull", "bear"])].copy()
    fam = ev["alert"].map(ALERT_FAMILY)
    s1 = fam == "S1"
    fam[s1] = np.where(ev.loc[s1, "tf"].isin(["1h", "4h"]), "S1 1h+4h", "S1 " + ev.loc[s1, "tf"])
    pat = fam == "S5 patterns"
    keep = ~pat | ev["what"].str.endswith("breakout")             # a shape forming is no entry
    line_tf = ev["what"].str.extract(r"^(\d+[mh]) ", expand=False)
    early = fam.isin(["S3 early", "S4 early 1m"])
    tf = np.where(early, line_tf, ev["tf"])
    out = pd.DataFrame({"market": ev["market"], "family": fam, "tf": tf,
                        "t": pd.to_datetime(ev["close_time"], utc=True).astype("int64"),
                        "dir": np.where(ev["side"] == "bull", 1, -1), "price": ev["price"],
                        "late": ev["late"].astype(int), "what": ev["what"]})[keep.to_numpy()]
    out = out[out["market"].isin(SYMBOLS) & out["tf"].notna()]
    return out.reset_index(drop=True)


def candles(name: str, start, end):
    """1m candles from the research cache, fetched where missing."""
    import pandas as pd
    from quant.data import get_ohlcv
    sym, src = SYMBOLS[name]
    d = get_ohlcv(sym, "1m", start=start, end=end, source=src, tz="UTC")
    d = d[["open_time", "open", "high", "low", "close"]].copy()
    d["open_time"] = pd.to_datetime(d["open_time"], utc=True)
    return d.drop_duplicates("open_time").sort_values("open_time").reset_index(drop=True)


def score_alerts(al, bases_of, cal):
    """Each alert as a T1 signal: tagged, scored (race, TRADE A; TRADE B is not scored: the email
    gives no line level for every kind)."""
    import numpy as np
    import pandas as pd
    from experiments import news_technicals as N
    parts = []
    for (name, fam), x in al.groupby(["market", "family"], sort=False):
        _, _, base = N.FAMILIES[fam]
        b = bases_of(name)
        bdf, bmin = b[base], N.TF_MIN[base]
        hi, med = N.news_moments(cal, name)
        rows = []
        for tf, y in x.groupby("tf"):
            m = N.TF_MIN[tf]
            F = N.frame(b["1m"], m, 1)
            a = N.tf_atr(F)
            k = N.at_close(N.closes_ns(bdf, bmin), y["t"].to_numpy(np.int64))
            atr = N.atr_at(F, m, a, y["t"].to_numpy(np.int64))
            rows.append(y.assign(line_min=m, k=k, atr=atr, level=np.nan,
                                 p=np.where(k >= 0, bdf["close"].to_numpy(float)[np.clip(k, 0,
                                                                                   None)],
                                            np.nan)))
        s = pd.concat(rows, ignore_index=True)
        s = s[(s["k"] >= 0) & np.isfinite(s["atr"]) & (s["atr"] > 0)].reset_index(drop=True)
        s = N.tag(s, hi, med)
        parts.append(N.score(s, bdf, bmin, name))
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


def summary(sc):
    import numpy as np
    import pandas as pd
    rows = []
    for fam, x in sc.groupby("family", sort=False):
        for lab, y in (("QUIET", x[x["quiet"]]), ("AFTER", x[x["after"]]),
                       ("BEFORE", x[x["before"]]), ("SAME", x[x["after"] & (x["tandem"] == "SAME")]),
                       ("OPPOSITE", x[x["after"] & (x["tandem"] == "OPPOSITE")])):
            w = y["win"].to_numpy(float)
            rows.append({"family": fam, "alerts": lab, "n": len(y),
                         "races decided": int(np.isfinite(w).sum()),
                         "win": round(float(np.nanmean(w)), 3) if np.isfinite(w).any() else np.nan,
                         "trade A R": round(float(y["r_a"].mean()), 3) if len(y) else np.nan})
    return pd.DataFrame(rows)


def run(db: str, verbose: bool = True):
    import pandas as pd
    from experiments import news_effects as NE
    from experiments import news_technicals as N
    from experiments.fvg_magnet import daily_atr_on
    al = read_alerts(db)
    if al.empty:
        print("no technical alerts in that database")
        return None
    start = pd.Timestamp(int(al["t"].min()), tz="UTC") - pd.Timedelta(days=10)
    end = pd.Timestamp(int(al["t"].max()), tz="UTC") + pd.Timedelta(days=5)
    cache = {}

    def bases_of(name):
        if name not in cache:
            m1 = candles(name, start, end)
            m1["A"] = daily_atr_on(m1, name)
            m5 = N.frame(m1, 5, 1)
            m5["A"] = daily_atr_on(m5, name)
            cache[name] = {"1m": m1, "5m": m5}
        return cache[name]

    sc = score_alerts(al, bases_of, NE.calendar())
    N.OUT.mkdir(parents=True, exist_ok=True)
    sc.to_csv(N.OUT / "live_alerts.csv", index=False)
    sm = summary(sc)
    sm.to_csv(N.OUT / "live_summary.csv", index=False)
    if verbose:
        pd.set_option("display.width", 200)
        print(f"{len(al)} technical alerts sent, {len(sc)} scored")
        print(sm.to_string(index=False))
    return sm


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "copy":
        print("copied to", copy_db())
    elif cmd == "score" and "--db" in sys.argv:
        run(sys.argv[sys.argv.index("--db") + 1])
    else:
        print(__doc__)
