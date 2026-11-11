"""
NOTEBOOK 24 — LEVEL BOUNCE ON 1-MINUTE CANDLES.  THIS FILE IS YOURS.

A resting limit order AT a level, assuming the bounce, with a tight stop and a far target.
The rules are in experiments/level_bounce.py (its docstring walks through one trade).

    §1  MARKETS        what is traded and what a round trip costs there
    §2  PERIOD         the data, and the quarters that choose and judge
    §3  THE SETUP      where levels and structure come from
    §4  THE GRID       stops, targets, trade management
    §5  THE NULLS      fake levels, the metronome, the outside-the-box entries
    §6  THE CHART      one market, a few hours, its trades drawn

If Jupyter offers "File Changed", pick RELOAD.
"""

# ══ §1  MARKETS — cost = one ROUND TRIP in price units (spread + commission), Exness estimates ══
# Check them against your own account's contract specs: the result depends on them more than on
# anything else. Raw Spread figures: the commission ($7 a lot round trip) folded into the spread.
MARKETS = {
    "BTC":    dict(source="binance", symbol="BTCUSDT", cost=15.0,     # $15 a coin
                   day_tz="UTC", day_offset_h=0),
    "Gold":   dict(source="folder", folder="data/xauusd_1m", cost=0.20,     # 20 cents an ounce
                   day_tz="America/New_York", day_offset_h=7),             # day = 17:00 New York
    "NAS100": dict(source="folder", folder="data/nas100_1m", cost=1.5,      # 1.5 index points
                   day_tz="America/New_York", day_offset_h=7),
    "EURUSD": dict(source="folder", folder="data/eurusd_1m", cost=0.00008,  # 0.8 pip
                   day_tz="America/New_York", day_offset_h=7),
    "USDJPY": dict(source="folder", folder="data/usdjpy_1m", cost=0.010,    # 1.0 pip
                   day_tz="America/New_York", day_offset_h=7),
}

# ══ §2  PERIOD ═══════════════════════════════════════════════════════════════════════════════
DATA_START = "2024-06-01"            # loaded from here (the levels need some history first)
DATA_END   = "2026-10-01"            # loaded up to here (Nasdaq's 1m data ends 30 Sep 2026)
TRADE_FROM = "2024-07-15"            # trades from here
TRAIN      = ("2024Q3", "2025Q2")    # settings are CHOSEN on these quarters...
FORWARD    = ("2025Q3", "2026Q3")    # ...and JUDGED on these, which the choice never saw
MIN_TRADES = 100                     # a setting needs this many TRAIN trades to be chosen

# ══ §3  THE SETUP — levels and structure from a higher timeframe, trades on 1m ════════════════
SETUP_TFS  = (5, 15)                 # minutes: the timeframes levels are drawn from
SWING_ATR  = 3.5                     # zigzag swing size in ATR, as the Exness Structure labels
EARLY_LEGS = 2                       # "early" = the 1st or 2nd higher low (lower high) of a trend
AWAY_ATR   = 0.5                     # armed once a 1m candle sits this far (ATR) beyond the level
LEVELS = ("hl", "rr", "fib50", "fib618", "sr", "tl", "pd")
#   hl     the last swing low (longs) / swing high (shorts)
#   rr     the swing high the latest higher high broke (role reversal), and its mirror
#   fib50 / fib618   a 50% / 61.8% pullback of the last swing
#   sr     the nearest S/R zone (the project's tuned "normal" zones)
#   tl     a live trendline (the strict lines on your Exness chart)
#   pd     yesterday's low / high
FILTERS = ("any", "with", "early", "late", "counter")
#   any      both sides, no structure needed
#   with     longs only in HH+HL, shorts only in LH+LL
#   early    "with", and no later than the EARLY_LEGS-th higher low / lower high
#   late     "with", but later than that -- the comparison for "early"
#   counter  against the structure (longs in LH+LL) -- the outside-the-box mirror

# ══ §4  THE GRID ═════════════════════════════════════════════════════════════════════════════
STOPS = (0.15, 0.3, 0.6, 1.2)        # stop beyond the level, in ATR of the setup timeframe
RRS   = (1.5, 3, 5, 10)              # target, in multiples of the risk
MGMT  = ("fixed", "be", "trail", "time")
#   fixed  stop + target only
#   be     stop to the entry price once the trade has been +1R
#   trail  after +1R the stop follows the best price, 1R behind
#   time   closed at the market after TIME_BARS minutes if still open
TIME_BARS = 30

# ══ §5  THE NULLS AND THE OUTSIDE-THE-BOX ENTRIES ═══════════════════════════════════════════
SHIFTS = (1.5, -1.5)                 # fake levels: this many ATR toward price (+) / away (-)
METRONOME_EVERY = 30                 # the no-level null: a market order every this many minutes
OTHER_MODES = ("reclaim", "break")   # reclaim = through the level and closed back; break = no bounce
OTHER_STOPS = (0.15, 0.6)
COST_CAPS = (0.1,)                   # also run every setting skipping trades whose round-trip cost
                                     # is more than this share of the risk (a too-tight stop)

RERUN = False                        # False = read the saved grid; True = run it again (minutes)

# ══ §6  THE CHART ════════════════════════════════════════════════════════════════════════════
CHART_MARKET = "Gold"                # its best TRAIN setting is drawn
CHART_FROM   = None                  # None = the forward half's busiest CHART_HOURS of trades;
CHART_TO     = None                  #   or a UTC time each, e.g. "2026-06-10 12:00"
CHART_HOURS  = 6
