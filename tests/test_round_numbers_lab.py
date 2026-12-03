"""experiments/round_numbers_lab.py (notebook 26): the bot's trades are the 1m study's own; once-a-day
pending orders go to the next round level above and below the price, only where price is AWAY from
it, fill once a window on the first candle that reaches them, carry the day's range known at the
refresh, and move with a made-up grid; a pending order filled at an open past its target counts as
0R less its cost; a weekend folds into one window; the filters keep what they say; the settings are
the config's and an arm changes only what it names; pending orders that could break the daily limit
are warned about; and the notebook states no setting and defines no function."""
import ast
import json
import pathlib
import re

import numpy as np
import pandas as pd
import pytest

from experiments import round_numbers_lab as L

ROOT = pathlib.Path(__file__).resolve().parents[1]
NOTEBOOKS = ROOT / "notebooks"


def config() -> dict:
    cfg = {}
    exec((NOTEBOOKS / "nb26_config.py").read_text(encoding="utf-8"), cfg)
    return {k: v for k, v in cfg.items() if k.isupper()}


def test_notebook_26_states_no_setting_and_defines_no_function():
    nb = json.loads((NOTEBOOKS / "26_gold_round_numbers.ipynb").read_text(encoding="utf-8"))
    bad = []
    for c in nb["cells"]:
        if c["cell_type"] != "code":
            continue
        src = "".join(c["source"])
        bad += [l for l in src.splitlines() if re.match(r"\s*[A-Z][A-Z0-9_]*\s*=[^=]", l)]
        bad += [n.name for n in ast.walk(ast.parse(src))
                if isinstance(n, (ast.FunctionDef, ast.ClassDef))]
    assert not bad, bad


def test_notebook_26_config_has_every_setting_at_the_tested_values():
    cfg = config()
    assert set(L.CONFIG_NAMES) <= set(cfg)
    assert (cfg["STEPS"], cfg["SPACING"], cfg["AWAY"], cfg["TARGET"], cfg["STOP"], cfg["HOURS"]) == \
        ((50, 100, 500, 1000), 1.0, 0.5, 0.15, 0.3, 24)
    for arm in cfg["COMPARE"].values():
        assert set(arm) <= set(L.CONFIG_NAMES)


def test_the_bot_trades_are_the_1m_studys_own():
    if not (ROOT / "data" / "xauusd_1m").exists():
        pytest.skip("needs data/xauusd_1m")
    from experiments import round_numbers_1m as G
    cfg = dict(config(), START=G.START, END=G.END, ORDERS="bot", SIDES="both", UTC_HOURS=None,
               MIN_LEVEL=0)
    lab = L.Lab(cfg)
    tr = pd.read_parquet(ROOT / "experiments/results/round_numbers/gold_1m/trades.parquet")
    tr = tr[(tr["rule"] == 3) & (tr["back"] == 0.3) & tr["own"] & (tr["market"] == "Gold")
            & (tr["base"] == "1m")]
    for kind, grid in (("round", tr["grid"] == 0), ("made-up", tr["grid"] > 0)):
        a = lab.all[lab.all["kind"] == kind].sort_values(["k", "level"])
        b = tr[grid].sort_values(["k", "level"])
        assert len(a) == len(b)
        np.testing.assert_array_equal(a["k"].to_numpy(), b["k"].to_numpy())
        np.testing.assert_allclose(a["level"].to_numpy(), b["level"].to_numpy())
        np.testing.assert_allclose(a["r"].to_numpy(), b["r"].to_numpy())


def daily(c, A=10.0, steps=(50, 100), spacing=1.0, away=0.5, phase=0.0, windows=None):
    c = np.asarray(c, float)
    h, l = c + 0.1, c - 0.1
    Av = np.full(len(c), A) if np.isscalar(A) else np.asarray(A, float)
    st, en = windows or (np.array([1]), np.array([len(c)]))
    m = 2 * len(st) + 2
    k, Lv, s, a, S = np.zeros(m, np.int64), np.zeros(m), np.zeros(m, np.int64), np.zeros(m), np.zeros(m)
    n = L._daily(h, l, c, Av, np.asarray(st, np.int64), np.asarray(en, np.int64),
                 np.array(steps, float), spacing, away, phase, k, Lv, s, a, S)
    return [(int(k[i]), float(Lv[i]), int(s[i]), float(a[i]), float(S[i])) for i in range(n)]


def test_pending_orders_go_to_the_next_level_above_and_below_and_fill_once():
    # last close before the refresh 1023 -> a buy stop at 1050, a sell stop at 1000 (step 50 >= DATR 10)
    c = [1023, 1030, 1045, 1050.05, 1040, 1010, 999.95, 1020, 1050.2, 1060]
    ev = daily(c)
    assert ev == [(3, 1050.0, -1, 10.0, 50.0), (6, 1000.0, 1, 10.0, 50.0)]   # 1050 again at 8: no


def test_no_order_where_price_is_not_away_from_the_level():
    c = [1048, 1049, 1050.05, 1046, 1001, 999.9]
    ev = daily(c)                                       # 1050 is 2 away (< 0.5 x 10): no buy stop
    assert ev == [(5, 1000.0, 1, 10.0, 50.0)]


def test_the_days_range_is_the_one_known_at_the_refresh_and_picks_the_step():
    c = [1023, 1030, 1050.05, 1040]
    A = [60.0, 60.0, 5.0, 5.0]                          # 60 at the refresh: the 100 grid
    assert daily(c, A=A) == []                          # 1000 / 1100: neither reached
    assert daily([1023, 1060, 1100.05], A=[60.0, 60.0, 60.0]) == [(2, 1100.0, -1, 60.0, 100.0)]


def test_a_made_up_grid_moves_the_orders():
    ev = daily([1030, 1060, 1068.8, 1000], phase=0.375)
    assert ev[0][:3] == (2, 1068.75, -1)                # (20 + 0.375) x 50 + 50
    assert ev[1][:3] == (3, 1018.75, 1)                 # (20 + 0.375) x 50, 11.25 below 1030
    assert [e[:3] for e in daily([1023, 1060, 1068.8, 1000], phase=0.375)] == [(2, 1068.75, -1)]


def test_each_window_places_its_own_orders():
    c = [1023, 1050.05, 1040, 1050.05, 1060]
    ev = daily(c, windows=(np.array([1, 3]), np.array([3, 5])))
    assert [e[0] for e in ev] == [1, 3]                 # the same level, once in each window


def test_a_weekend_folds_into_one_window():
    t = pd.to_datetime(["2026-10-30 02:00", "2026-10-30 03:00", "2026-10-30 20:00",
                        "2026-11-01 23:00", "2026-11-02 02:00", "2026-11-02 03:00"], utc=True)
    st, en = L.refresh_windows(t.asi8, 3)
    assert list(st) == [1, 3, 5] and list(en) == [3, 5, 6]


def frame(rows, A=10.0):
    t = pd.date_range("2026-11-02 00:00", periods=len(rows), freq="1min", tz="UTC")
    o, h, l, c = (np.array(x, float) for x in zip(*rows))
    return pd.DataFrame({"open_time": t, "open": o, "high": h, "low": l, "close": c, "A": A})


def test_a_pending_order_filled_past_its_target_costs_its_spread_and_nothing_more():
    s = L.settings(dict(config(), ORDERS="daily", REFRESH_UTC=0, COST_DAILY=0.5))
    # the last close before the 00:00 refresh is 1030: a sell stop at 1000, a buy stop at 1050
    rows = [(1030, 1031, 1029, 1030)] * 3 + [(996, 997, 995, 996)] * 6
    df = pd.concat([frame([(1030, 1031, 1029, 1030)]).assign(
        open_time=pd.Timestamp("2026-11-01 23:59", tz="UTC")), frame(rows)], ignore_index=True)
    tr = L.trades(df, s)
    real = tr[tr["kind"] == "round"]
    # sell stop at 1000 (1030 is 30 away), target 1000 - 1.5 = 998.5; candle opens at 996: past it
    assert len(real) == 1 and real["r"].iloc[0] == 0.0
    assert real["entry"].iloc[0] == 996.0
    assert real["net"].iloc[0] == pytest.approx(-0.5 / abs(996.0 - 1003.0))


def test_the_filters_keep_what_they_say():
    ev = pd.DataFrame({"k": [0, 1, 2, 3], "side": [1, -1, 1, -1], "step": [50.0, 100.0, 500.0, 50.0],
                       "level": 0.0, "grid": 0, "A": 1.0})
    t = pd.to_datetime(["2026-11-02 02:00", "2026-11-02 08:00", "2026-11-02 15:00",
                        "2026-11-02 22:00"], utc=True).asi8
    base = dict(SIDES="both", UTC_HOURS=None, MIN_LEVEL=0)
    assert list(L._keep(ev, t, dict(base, SIDES="sell"))["k"]) == [0, 2]
    assert list(L._keep(ev, t, dict(base, SIDES="buy"))["k"]) == [1, 3]
    assert list(L._keep(ev, t, dict(base, UTC_HOURS=(7, 21)))["k"]) == [1, 2]
    assert list(L._keep(ev, t, dict(base, UTC_HOURS=(21, 7)))["k"]) == [0, 3]
    assert list(L._keep(ev, t, dict(base, MIN_LEVEL=100))["k"]) == [1, 2]


def test_the_settings_are_the_configs_and_an_arm_changes_only_what_it_names():
    cfg = config()
    s = L.settings(cfg, TARGET=0.2)
    assert s["TARGET"] == 0.2 and all(s[k] == cfg[k] for k in L.CONFIG_NAMES if k != "TARGET")
    mine = dict(cfg, TARGET=0.12)                       # an edited config keeps its own values
    s = L.settings(mine, STOP=0.25)
    assert s["STOP"] == 0.25 and all(s[k] == mine[k] for k in L.CONFIG_NAMES if k != "STOP")
    with pytest.raises(KeyError, match="TARGTE"):
        L.settings(cfg, TARGTE=0.2)
    with pytest.raises(KeyError, match="RISK"):
        L.settings({k: v for k, v in cfg.items() if k != "RISK"})
    with pytest.raises(ValueError):
        L.settings(cfg, ORDERS="phone")


def test_pending_orders_that_could_break_the_daily_limit_are_warned_about():
    assert L.daily_limit_note("daily", 1.25, 0.03) is None          # 2 x 1.25 x 1.1 = 2.75 < 3
    assert "1.36%" in L.daily_limit_note("daily", 2.0, 0.03)
    assert L.daily_limit_note("bot", 2.0, 0.03) is None             # a bot skips the second


def test_notebook_26_config_has_every_chart_setting_and_the_chart_cell():
    cfg = config()
    assert set(L.CHART_NAMES) <= set(cfg)
    nb = json.loads((NOTEBOOKS / "26_gold_round_numbers.ipynb").read_text(encoding="utf-8"))
    src = "".join("".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code")
    assert "lab.figure(CFG)" in src and "open_in_browser" in src


def test_the_charts_trades_are_the_labs_in_the_charts_columns():
    x = pd.DataFrame({"k": [1, 3], "x": [2, 5], "side": [1, -1], "level": [4000.0, 4100.0],
                      "entry": [4000.0, 4100.0], "stop": [4023.0, 4077.0],
                      "target": [3988.5, 4111.5], "exit": [3988.5, 4077.0], "risk": [23.0, 23.0],
                      "r": [0.5, -1.0], "net": [0.49, -1.01]}, index=[295, 297])
    t = pd.Series(pd.date_range("2026-10-23 01:54", periods=6, freq="1min", tz="UTC"))
    c = L.chart_trades(x, t)
    assert list(c["side"]) == ["short", "long"]                  # +1 came from above = a sell
    assert list(c["close_reason"]) == ["take_profit", "stop_loss"]
    assert list(c["tid"]) == ["#295", "#297"]                    # the trades table's numbers
    np.testing.assert_allclose(c["pnl"] / ((c["entry_price"] - c["stop_price"]).abs() * c["qty"]),
                               [0.49, -1.01])                    # the chart's R is the net R
    assert c["entry_time"].iloc[0] == t.iloc[1] and c["exit_time"].iloc[1] == t.iloc[5]


def test_the_chart_opens_on_its_window_with_its_trades_and_levels():
    if not (ROOT / "data" / "xauusd_1m").exists():
        pytest.skip("needs data/xauusd_1m")
    cfg = dict(config(), START="2026-09-01", END="2026-11-11", TF="15m", DAYS=3,
               LINE_TFS=("15m",), FVG_TFS=("15m",), SR_TFS=("15m",), NEWS=None,
               OPEN_WITH=dict(trendlines=("15m",), gaps=(), zones=()), CHART_END=None,
               SHOW_MADE_UP_LEVELS=True)
    lab = L.Lab(cfg)
    i = int(lab.round.index[-3])
    start, end = lab.window(cfg, trade=i)
    t = lab.round.loc[i, "time"]
    assert start <= t < end
    fig = lab.figure(cfg, trade=i)
    inside = lab.round[(lab.round["time"] >= start) & (lab.round["time"] < end)]
    ents = [d for d in fig.data if d.name and "entries" in d.name]
    assert sum(len(d.x) for d in ents) == len(inside)
    lv = [d for d in fig.data if d.name and d.name.startswith("round levels")][0]
    assert set(inside["level"]) <= {y for y in lv.y if y is not None}
    assert any(d.name and d.name.startswith("made-up") and d.visible == "legendonly" for d in fig.data)


def test_the_chart_switches_mean_what_they_say_and_have_defaults():
    base = config()
    for k in L.CHART_DEFAULTS:                       # a config without the new switches still works
        base.pop(k, None)
    s = L.chart_settings(base)
    assert (s.ONLY_PRICE_AND_TRADES, s.TRADES, s.MAX_CANDLES) == (False, True, 6000)
    # a layer's list without the chart's own TF gets it, instead of the chart refusing to open
    s = L.chart_settings(dict(base, TF="5m", LINE_TFS=("1h", "4h")))
    assert s.LINE_TFS == ("5m", "1h", "4h")
    s = L.chart_settings(dict(base, ONLY_PRICE_AND_TRADES=True))
    assert not (s.SHOW_TRENDLINES or s.FVG_DRAW or s.SHOW_SR_ZONES or s.NEWS or s.REWIND
                or s.CHART_PATTERNS or s.SESSIONS or s.PERIOD_LEVELS)
    assert s.TRADES and s.SHOW_ROUND_LEVELS                       # price, trades, levels stay
    with pytest.raises(ValueError, match="MAX_CANDLES"):
        L.chart_settings(dict(base, MAX_CANDLES=10))
    with pytest.raises(KeyError, match="TF"):
        L.chart_settings({k: v for k, v in base.items() if k != "TF"})


def test_price_and_trades_only_over_a_long_window_draws_no_layer_and_merged_candles():
    if not (ROOT / "data" / "xauusd_1m").exists():
        pytest.skip("needs data/xauusd_1m")
    cfg = dict(config(), START="2026-06-01", END="2026-11-11", TF="5m", DAYS=60,
               CHART_END=None, CHART_TRADE=None, ONLY_PRICE_AND_TRADES=True, MAX_CANDLES=6000)
    lab = L.Lab(cfg)
    fig = lab.figure(cfg)
    names = " | ".join(str(d.name) for d in fig.data)
    for layer in ("trendline", "FVG", "S/R", "news", "Bull", "Bear"):
        assert layer not in names, layer
    candles = [d for d in fig.data if d.type == "candlestick"]
    assert len(candles) == 1 and len(candles[0].x) <= 6000
    start, end = lab.window(cfg)
    lod = fig.layout.meta["lod"]
    shown = lab._tf_frame("5m")
    shown = shown[(shown["open_time"] >= start) & (shown["open_time"] < end)]
    assert len(lod["t"]) == len(shown) > 6000                    # every candle is kept for zooming
    ents = [d for d in fig.data if d.name and "entries" in d.name]
    inside = lab.round[(lab.round["time"] >= start) & (lab.round["time"] < end)]
    assert sum(len(d.x) for d in ents) == len(inside) > 0
    off = lab.figure(dict(cfg, TRADES=False))
    assert not [d for d in off.data if d.name and ("entries" in d.name or "exits" in d.name)]
