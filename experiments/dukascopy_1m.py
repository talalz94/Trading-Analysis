"""
1-MINUTE DUKASCOPY CANDLES, ONE PARQUET PER MONTH -- for experiments that need minutes of history
the incremental cache does not hold (FX and gold 1m back to mid-2024).

The same downloader as experiments/nq_open_reversion.py, for any Dukascopy code: a month already on
disk is skipped, so a stalled run resumes, and each month runs under a timeout (a Dukascopy request
once hung for 20 minutes with no error). Bid side, like the rest of the project.

    python -m experiments.dukascopy_1m EUR/USD data/eurusd_1m 2024-07 2026-09
"""
from __future__ import annotations

import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd


def fetch_month(code: str, month: str) -> pd.DataFrame:
    import dukascopy_python as d
    a = pd.Timestamp(month + "-01", tz="UTC")
    b = a + pd.offsets.MonthBegin(1)
    raw = d.fetch(code, d.INTERVAL_MIN_1, d.OFFER_SIDE_BID,
                  a.to_pydatetime(), b.to_pydatetime(), max_retries=3)
    df = raw.reset_index()
    df.columns = [str(c).lower() for c in df.columns]
    df = df.rename(columns={"timestamp": "open_time"})
    df["open_time"] = pd.to_datetime(df["open_time"], utc=True)
    return df[(df["open_time"] >= a) & (df["open_time"] < b)][
        ["open_time", "open", "high", "low", "close"]]


def download(code: str, folder, start: str, end: str, timeout: float = 300) -> None:
    import logging
    logging.getLogger("DUKASCRIPT").addFilter(lambda r: r.levelno >= logging.WARNING)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    pool = ThreadPoolExecutor(max_workers=1)
    for m in [str(p) for p in pd.period_range(start, end, freq="M")]:
        path = folder / f"{m}.parquet"
        if path.exists():
            continue
        for attempt in range(3):
            t0 = time.perf_counter()
            try:
                df = pool.submit(fetch_month, code, m).result(timeout=timeout)
                df.to_parquet(path, index=False)
                print(f"  {code} {m}: {len(df):,} bars in {time.perf_counter() - t0:.0f}s",
                      flush=True)
                break
            except Exception as e:                      # noqa: BLE001 -- retried, then raised
                print(f"  {code} {m}: attempt {attempt + 1} failed -- {type(e).__name__} {e}",
                      flush=True)
                pool.shutdown(wait=False, cancel_futures=True)
                pool = ThreadPoolExecutor(max_workers=1)
        else:
            raise RuntimeError(f"{code} {m} could not be downloaded")


def load(folder) -> pd.DataFrame:
    files = sorted(Path(folder).glob("*.parquet"))
    if not files:
        raise FileNotFoundError(f"no data in {folder}")
    df = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    return df.drop_duplicates("open_time").sort_values("open_time").reset_index(drop=True)


if __name__ == "__main__":
    download(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4])
