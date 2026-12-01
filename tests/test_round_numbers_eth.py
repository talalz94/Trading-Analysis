"""experiments/round_numbers_eth.py: the gold trade unchanged on ETH 5m -- every traded level's grid
is at least one day's range, the day's range is from UTC days, a trade lasts at most 24 hours of 5m
candles, its cost is 0.05% of its entry in R of its own risk, and the trades equal the 1m study's
kernel on the same events."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from experiments import round_numbers_1m as G
from experiments import round_numbers_eth as E
from experiments.fvg_magnet import daily_atr_on

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def eth():
    if not E.FILE.exists():
        pytest.skip("needs the ETH 5m cache")
    df = E.load()
    df = df[df["open_time"] < pd.Timestamp("2019-07-01", tz="UTC")].reset_index(drop=True)
    return df, E.trades(df)


def test_the_days_are_utc_days(eth):
    df, _ = eth
    a = daily_atr_on(df, "BTC")
    np.testing.assert_allclose(df["A"].to_numpy(), a, equal_nan=True)
    i = df.index[df["open_time"] == pd.Timestamp("2019-03-02 00:00", tz="UTC")][0]
    assert df["A"].iat[i] != df["A"].iat[i - 1]                 # a new day's range at midnight UTC


def test_every_trade_is_the_gold_trade_with_its_cost(eth):
    df, tr = eth
    x = tr[tr["own"]]
    assert len(x) > 50 and set(x["rule"]) == {3, 1, 2}
    assert (x["step"] >= x["A"] - 1e-9).all()                   # the grid is >= 1 DATR
    assert ((x["x"] - x["k"]) <= E.HORIZON).all()
    np.testing.assert_allclose(x["cost_r"], E.COST * x["entry"] / x["risk"])
    assert np.allclose(x["risk"], 0.3 * x["A"])                 # stop 0.3 DATR back


def test_the_trades_are_the_1m_studys_kernel(eth):
    df, tr = eth
    from experiments import round_numbers_more as M
    from experiments import round_numbers_study as R
    ev = R.events_for("ETH", df, 0.0, "5m", steps=M.round_steps(df["close"].to_numpy(float)),
                      split=M.median_split(df))
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    f, r, *_ = G._run_read(o, h, l, c, ev["k"].to_numpy(np.int64), ev["level"].to_numpy(float),
                           ev["side"].to_numpy(np.int64), ev["A"].to_numpy(float), 0.15, 0.3,
                           288, 3)
    np.testing.assert_allclose(tr[tr["rule"] == 3]["r"].to_numpy(), r[f])
