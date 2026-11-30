"""
1-MINUTE DUKASCOPY CANDLES, ONE PARQUET PER MONTH -- for experiments that need minutes of history
the incremental cache does not hold (FX and gold 1m back to mid-2024). With interval="1h" and
freq="Y", HOURLY candles one parquet per YEAR (FX and gold back to 2005: ~5 s a year).

The same downloader as experiments/nq_open_reversion.py, for any Dukascopy code: a month already on
disk is skipped, so a stalled run resumes, and each month runs under a timeout (a Dukascopy request
once hung for 20 minutes with no error). Bid side, like the rest of the project.

    python -m experiments.dukascopy_1m EUR/USD data/eurusd_1m 2024-07 2026-09
    python -m experiments.dukascopy_1m EUR/USD data/eurusd_1h 2005 2026 1h      (yearly files)
"""
from __future__ import annotations

import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

INTERVALS = {"1m": "INTERVAL_MIN_1", "1h": "INTERVAL_HOUR_1"}


def fetch_period(code: str, a: pd.Timestamp, b: pd.Timestamp, interval: str = "1m") -> pd.DataFrame:
    import dukascopy_python as d
    from quant.alerts.feeds import _DukascopyRequests
    # kept connections and ONE certificate store (quant/alerts/feeds.py): the library's own
    # requests parse the CA file for every page, ~4 s of CPU each -- most of a month's download
    d.requests = _DukascopyRequests
    raw = d.fetch(code, getattr(d, INTERVALS[interval]), d.OFFER_SIDE_BID,
                  a.to_pydatetime(), b.to_pydatetime(), max_retries=3)
    df = raw.reset_index()
    df.columns = [str(c).lower() for c in df.columns]
    df = df.rename(columns={"timestamp": "open_time"})
    df["open_time"] = pd.to_datetime(df["open_time"], utc=True)
    return df[(df["open_time"] >= a) & (df["open_time"] < b)][
        ["open_time", "open", "high", "low", "close"]]


def fetch_month(code: str, month: str) -> pd.DataFrame:
    a = pd.Timestamp(month + "-01", tz="UTC")
    return fetch_period(code, a, a + pd.offsets.MonthBegin(1))


def download(code: str, folder, start: str, end: str, timeout: float = 300,
             interval: str = "1m") -> None:
    """One file per month of 1m candles, or per YEAR of 1h candles (interval="1h")."""
    import logging
    logging.getLogger("DUKASCRIPT").addFilter(lambda r: r.levelno >= logging.WARNING)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    pool = ThreadPoolExecutor(max_workers=1)
    freq = "M" if interval == "1m" else "Y"
    for per in pd.period_range(start, end, freq=freq):
        m = str(per)
        path = folder / f"{m}.parquet"
        if path.exists():
            continue
        a = per.start_time.tz_localize("UTC")
        b = (per + 1).start_time.tz_localize("UTC")
        for attempt in range(5):
            t0 = time.perf_counter()
            try:
                df = pool.submit(fetch_period, code, a, b, interval).result(timeout=timeout)
                df.to_parquet(path, index=False)
                print(f"  {code} {m}: {len(df):,} bars in {time.perf_counter() - t0:.0f}s",
                      flush=True)
                break
            except Exception as e:                      # noqa: BLE001 -- retried, then raised
                print(f"  {code} {m}: attempt {attempt + 1} failed -- {type(e).__name__} {e}",
                      flush=True)
                pool.shutdown(wait=False, cancel_futures=True)
                pool = ThreadPoolExecutor(max_workers=1)
                time.sleep(3 * (attempt + 1))           # Dukascopy refuses bursts: back off
        else:
            raise RuntimeError(f"{code} {m} could not be downloaded")


def load(folder) -> pd.DataFrame:
    files = sorted(Path(folder).glob("*.parquet"))
    if not files:
        raise FileNotFoundError(f"no data in {folder}")
    df = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    return df.drop_duplicates("open_time").sort_values("open_time").reset_index(drop=True)


if __name__ == "__main__":
    download(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4],
             interval=sys.argv[5] if len(sys.argv) > 5 else "1m")
