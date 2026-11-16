"""
NOTEBOOK 25 — THE BREAK, THEN THE STOP RUN.  THIS FILE IS YOURS.

On 1m a 5m / 15m / 1h / 4h trendline breaks. The breakout trade is NOT taken: an order waits at the
stop that trade would have had, and a trade is taken only if price comes back to it. The rules,
step by step on one break, are in experiments/break_retest.py; the grid (stops, targets, filters)
is there too.

If Jupyter offers "File Changed", pick RELOAD.
"""

# ══ MARKETS — cost = one ROUND TRIP in price units (spread + commission), Exness estimates ══════
# Changing a cost only counts with RERUN = True: the saved results carry the costs they ran with.
MARKETS = {
    "BTC":    dict(source="binance", symbol="BTCUSDT", cost=15.0),           # $15 a coin
    "Gold":   dict(source="folder", folder="data/xauusd_1m", cost=0.20),     # 20 cents an ounce
    "NAS100": dict(source="folder", folder="data/nas100_1m", cost=1.5),      # 1.5 index points
    "EURUSD": dict(source="folder", folder="data/eurusd_1m", cost=0.00008),  # 0.8 pip
    "USDJPY": dict(source="folder", folder="data/usdjpy_1m", cost=0.010),    # 1.0 pip
}

# ══ JUDGING ══════════════════════════════════════════════════════════════════════════════════
TRAIN      = ("2024Q3", "2025Q2")    # settings are CHOSEN on these quarters...
FORWARD    = ("2025Q3", "2026Q4")    # ...and JUDGED on these, which the choice never saw
MIN_TRADES = 40                      # a setting needs this many trades in EACH half to be judged

# ══ RUNNING ══════════════════════════════════════════════════════════════════════════════════
RERUN        = False                 # False = read the saved results; True = run again (minutes)
REUSE_BREAKS = True                  # with RERUN: keep the breaks found last time (the slow part)
