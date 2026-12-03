"""
NOTEBOOK 26 — THE GOLD ROUND-NUMBER TRADE.  THIS FILE IS YOURS.

    §1  WHEN       the dates
    §2  THE TRADE  which levels, how far away first, the target, the stop
    §3  ORDERS     a program watching all day ("bot"), or pending orders set once a day ("daily")
    §4  FILTERS    which side, which hours, which levels
    §5  MONEY      risk a trade, and the challenge it is judged in
    §6  VIEW       which trade to draw
    §7  IDEAS      COMPARE: each line changes one thing; the notebook's last table judges them

Change a value, then Run All. If Jupyter offers "File Changed", pick RELOAD.
The trade, step by step, and how every number is worked out: experiments/round_numbers_lab.py.
"""

# ══ §1 WHEN ══════════════════════════════════════════════════════════════════════════════════
START = "2024-07-01"    # 1m gold from here (UTC); "2006-01-01" = 20 years (slower, about a minute)
END = "2026-11-11"      # up to here (the last 1m candle kept here is 10 Nov 2026)

# ══ §2 THE TRADE (the values the 20-year test fixed) ═══════════════════════════════════════════
STEPS = (50, 100, 500, 1000)    # round levels in $: the smallest that is at least SPACING times
SPACING = 1.0                   #   the day's range is used (~$85 a day now -> every $100)
AWAY = 0.5                      # price must first be this many day's ranges away from the level
TARGET = 0.15                   # take profit this many day's ranges past the level (~$13 now)
STOP = 0.3                      # stop loss this many day's ranges back on the other side (~$26)
HOURS = 24                      # close a trade still open after this many hours

# ══ §3 ORDERS ════════════════════════════════════════════════════════════════════════════════
ORDERS = "bot"          # "bot" = every touch as it happens (a program watching prices all day)
                        # "daily" = pending orders set once a day, e.g. from the phone app
REFRESH_UTC = 3         # "daily": the hour (UTC) the day's orders are set; 3 = 8 AM in Pakistan
COST_BOT = 0.30         # $ an ounce a round trip: $0.20 spread + $0.10 slip (measured on ticks)
COST_DAILY = 0.49       # a pending order cannot refuse a far fill: $0.20 + $0.29 slip (ticks)

# ══ §4 FILTERS ═══════════════════════════════════════════════════════════════════════════════
SIDES = "both"          # "both", "sell" (falling onto the level) or "buy" (rising onto it)
UTC_HOURS = None        # None = all day; (7, 21) = only touches from 07:00 to 21:00 UTC
MIN_LEVEL = 0           # 0 = every level; 100 = not the $50 ones; 500 = only 500s and 1000s

# ══ §5 MONEY ═════════════════════════════════════════════════════════════════════════════════
RISK = 2.0                          # % of the account a stop loses
FIRM = "FundingPips 1-Step FLEX"    # the challenge: any name in experiments/prop_firms_2026.py

# ══ §6 VIEW ══════════════════════════════════════════════════════════════════════════════════
TRADE = -1              # the trade lab.chart() draws: -1 = the latest; the # in the trades table

# ══ §7 IDEAS — each arm changes only what it names ═══════════════════════════════════════════
COMPARE = {
    "pending orders, once a day": dict(ORDERS="daily", RISK=1.25),  # 2 losses fit a 3% day
    "target 0.10": dict(TARGET=0.10),
    "target 0.20": dict(TARGET=0.20),
    "stop 0.25": dict(STOP=0.25),
    "away 0.3": dict(AWAY=0.3),
    "no $50 levels": dict(MIN_LEVEL=100),
}

# ══ §8 THE CHART — the last cell opens it in its own browser window ═══════════════════════════
# The market view's chart (notebooks/market_view_config.py has the same settings): trendlines, gaps
# and zones from several timeframes, the news strip, the menus and rewind -- plus every gold trade
# in the window (entry, stop, target, exit) and the round levels. Change this section and run only
# the last cell; change §1-§7 and Run All.
TF = "5m"               # the chart's candles: "1m", "5m", "15m", "1h", "4h"
DAYS = 5                # how many days of trading it shows (counted in candles, so no empty weekends)
CHART_END = None        # the window ends here (UTC, e.g. "2026-10-24"); None = the last candle
CHART_TRADE = None      # or a # from the trades table: the window is centred on that trade
TF_WARMUP_BARS = 800    # history before the window in each timeframe's own candles (computed only)

SHOW_TRENDLINES = True
LINE_TFS = ("5m", "15m", "1h", "4h")    # each list must include TF while its feature is on
FVG_DRAW = True
FVG_TFS = ("5m", "15m", "1h", "4h")
SHOW_SR_ZONES = True
SR_TFS = ("5m", "15m", "1h", "4h")
OPEN_WITH = dict(trendlines=("1h", "4h"), gaps=("1h", "4h"), zones=("1h", "4h"))   # on at open

TRENDLINE = dict(atr_mult=3.5, min_touches=3, lookback_pivots=16, line_tol_atr=0.3,
                 min_span_bars=40, max_age_bars=500, break_buffer_atr=0.0,
                 break_sustain_bars=1, fit="strict", wick_tol_atr=0.15)   # the alerts' strict lines
FVG_MITIGATION = "ce"   # a gap dies at its midpoint
FVG_MIN_SIZE_ATR = 0.50
SR_SENSITIVITY = "normal"

NEWS = {"USD": "medium", "EUR": "high", "GBP": "high", "JPY": "high"}   # None = no news strip
NEWS_SHOW = "high"
NEWS_TZ = "Asia/Karachi"

SHOW_ROUND_LEVELS = True        # the round levels the trade uses, dotted gold
SHOW_MADE_UP_LEVELS = False     # the made-up levels it is compared with (in the legend when True)
REWIND = True                   # click a candle in the browser: everything clips to that moment
HEIGHT = 900

# ── switches: a layer that is off is not computed at all, so it costs nothing ─────────────────
ONLY_PRICE_AND_TRADES = False   # True = candles + trades + round levels only: opens in seconds even
                                #   for months of candles (every layer above is skipped)
TRADES = True                   # entries, stops, targets, exits and the trade menus
CHART_PATTERNS = None           # wedges, triangles ... on every LINE_TFS timeframe (SHOW_TRENDLINES
                                #   on; OPEN_WITH can still hide the lines): None, "all", or names
                                #   such as ["rising_wedge", "falling_wedge"]
MAX_CANDLES = 6000              # past this many, merged candles are drawn and every one comes back
                                #   as you zoom in (a long window stays smooth)
