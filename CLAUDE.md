# CLAUDE.md — Project Orientation (full context for a fresh session)

> Read this first. It is the single source of truth for picking up this project cold — no prior
> conversation needed. Keep it current when the architecture changes.
> **Companion docs:** [`README.md`](README.md) (user guide) · [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
> (design + roadmap) · [`docs/INDICATOR_GUIDE.md`](docs/INDICATOR_GUIDE.md) · [`docs/EXPERIMENT_GUIDE.md`](docs/EXPERIMENT_GUIDE.md)
> · [`experiments/README.md`](experiments/README.md) · **[`docs/NOTEBOOK_GUIDE.md`](docs/NOTEBOOK_GUIDE.md)
> (where notebook / config / helper code belongs — read before touching a notebook)** ·
> **[`docs/SESSION_NOTES.md`](docs/SESSION_NOTES.md)
> (research findings, gotchas, next steps — read this for running context).** ·
> [`docs/ALERTS.md`](docs/ALERTS.md) (the email alerts monitor — setup, config, robustness) ·
> [`docs/ALERTS_CATALOGUE.md`](docs/ALERTS_CATALOGUE.md) (GENERATED: every instrument, timeframe,
> pattern, alert kind and setup an alert can use) · [`docs/ALERTS_CLOUD.md`](docs/ALERTS_CLOUD.md)
> (running the alerts on Google Cloud's free tier, step by step) · [`docs/NEWS.md`](docs/NEWS.md)
> (the economic calendar: sources and their faults, criticality, sentiment, alerts, the chart strip) ·
> [`docs/CHART_GUIDE.md`](docs/CHART_GUIDE.md) (every chart layer, every chart and candlestick pattern
> name, and the setting behind each) · [`docs/EXNESS.md`](docs/EXNESS.md) (the indicators ported to
> the Exness web terminal: what each shows, paste order, how "safe" is guaranteed, Exness's limits) ·
> **[`docs/NEW_MACHINE.md`](docs/NEW_MACHINE.md) (continuing on a new computer: clone, packages,
> `.env`, data, the live pieces, what is open).**
>
> **Strategy search:** [`docs/WHAT_WORKS.md`](docs/WHAT_WORKS.md) is the short verdict — read it
> before proposing any new strategy idea, because most of them have already been tested and killed.
> [`docs/SEARCH_PLAN.md`](docs/SEARCH_PLAN.md) is the plan that was executed and
> [`docs/STRATEGY_SEARCH_LOG.md`](docs/STRATEGY_SEARCH_LOG.md) the full phase-by-phase evidence.
> **Four methodology rules now bind all research here:** difference every forward-return screen
> against a within-day-shuffled null (`experiments/null_control.py`) -- EXCEPT for a score that sums
> the day so far or overlaps the forward window: there the shuffle pairs a move with a later score
> that already holds it, and the null is biased (shuffle across days at the same clock hour instead,
> `experiments/money_flow_test.other_day_null`); make every entry compete
> against the `time_entry` metronome; count survivors against `n_configs x 0.5^n_windows`; and trim
> the top K trades, not just the top one, before believing a fat-tailed result.

---

## 1. What this is

`quant` — a Python **quantitative research & backtesting platform**. Purpose: **fast strategy
research and backtesting**, testing thousands→millions of parameter combinations over years of
1-minute data. **Not for live trading.** Focus asset: **gold** (Binance PAXGUSDT/XAUTUSDT proxies,
and **true spot XAU/USD via Dukascopy**); the data layer is source-agnostic for other assets.
The one LIVE piece is `quant.alerts`: it watches closed candles and EMAILS when a configured
pattern forms (`alerts/alerts_config.py`, docs/ALERTS.md), plus economic-calendar notices from
`quant.news` (reminders, previews, results). It never places a trade.

Design in one line: **vectorized signal generation + a numba-JIT position/PnL engine**. Signals are
whole-series boolean numpy arrays computed once; execution runs in a compiled kernel. Result: a
1-year 1-minute backtest runs in ~0.05–0.25 s (kernel ~6–48 ms); sweeps are ~200× faster than the
original per-bar simulator (which has been removed).

History: refactored from an organically-grown notebook codebase (now deleted; the user keeps an
external backup). Everything lives in `quant/` + `experiments/`.

## 2. Repo / project status

- **GitHub:** https://github.com/talalz94/Trading-Analysis · default branch **`main`**. The repo is
  **PUBLIC**: never put a secret or the server's details in it.
- **Branch:** all work happens on **`research/scenario-framework-2026-07-30`**, and the alerts server
  pulls it. `main` was brought level with it on 11 Nov 2026. A new computer: docs/NEW_MACHINE.md.
- Git user: **Talal <talalz994@gmail.com>** (the personal GitHub account talalz94), set in this repo's
  own config. On 11 Nov 2026 every commit's email was rewritten to it from an old work address, so
  every commit ID changed; the IDs the docs cite were updated to match. A copy cloned before that
  re-syncs once with `git fetch origin && git reset --keep origin/<branch>`, not `git pull`.
  Commit trailer used: `Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>`.
- **Secrets:** only from `.env` (git-ignored). `config.py`/`quant/config.py` load it. History is
  clean of keys. The user was advised to **rotate the old Binance keys** (read-only market keys;
  not needed for data — the public API is used).
- **Not committed (git-ignored):** `.env`, `data/` (parquet cache), `**/reports/`,
  `**/experiments/results/`, `__pycache__`, notebooks' checkpoints.
- **Tests:** `python -m pytest tests/` → **1657 passing** (9 skipped: the FVG rows of the Exness sweep). Keep them green.

## 3. Architecture & data flow

```
quant.data.get_ohlcv(symbol, tf, start, end, source, market, tz)      # cached, incremental, pushdown
   -> pandas OHLCV (open_time tz-aware UTC + 't' display-tz column)
strategy.prepare(df)          # add vectorized indicator columns
strategy.signals(df)          # -> Signals(entry/exit bool arrays); base applies time filters
run_backtest(df, signals, cfg)  # @njit kernel: SL/TP/trailing/partials/sizing/margin/costs -> SimResult
   -> SimResult(trades, equity_curve, stats)   # stats incl Sharpe/Sortino/Calmar/…
quant.viz.ResearchChart / quant.optimize.run_grid / experiments.Experiment
```

## 4. Package layout (complete, current)

```
quant/
├── config.py            # Settings + .env loading (secrets from env only)
├── logging_utils.py     # logger + tqdm helpers; redact() blanks api_key= / token= in any text
│                        #   and RedactFilter does it to a log handler (message AND traceback):
│                        #   a failed FRED call's error carries its URL, key and all (2 Nov 2026)
├── cli.py               # `quant fetch|backtest|report` (entry point: quant = quant.cli:main)
├── data/
│   ├── base.py          #   DataSource protocol + OHLCV contract + validate_ohlcv
│   ├── binance.py       #   BinanceSource + get_source registry (binance, dukascopy)
│   ├── _binance_fetch.py#   proven incremental Binance klines fetcher (retries, partial checkpoints)
│   ├── dukascopy.py     #   DukascopySource — true spot XAU/USD + FX (needs dukascopy-python);
│   │                    #     crude oil as "WTI" / "BRENT" (Dukascopy's E_Light / E_Brent), short
│   │                    #     names for metals/indices (US500, GER40, NAS100, DXY ...), and ANY of the
│   │                    #     library's 1,380 codes as given (COCOA.CMD/USD, AAPL.US/USD);
│   │                    #     dukascopy_instruments() = code -> group
│   ├── cache.py         #   generic incremental Parquet cache for range-based providers
│   ├── store.py         #   pushdown load (column projection + date range) via polars/pyarrow
│   ├── loader.py        #   get_ohlcv(): fast cache path OR incremental fetch
│   └── timeframe.py     #   resample_ohlcv + align_timeframes + build_mtf (anti-lookahead) +
│                        #     tf_frames() = one FRAME per timeframe with equal history IN BARS
│                        #     (build_mtf gives multi-timeframe COLUMNS; drawing a 4h shape needs
│                        #     the 4h FRAME, because its slopes are per-4h-bar), tf_minutes(),
│                        #     bar_interval() = a bar's duration read off the frame, not a label
├── indicators/          # vectorized compute ONLY (no plotting); recursive parts in numba
│   ├── overlays.py      #   ema, sma, add_emas, add_smas + add_mtf_emas(base, frames, {tf:[periods]})
│   │                    #     -> {tf}__ema_{p} on the base grid, shift_bars=1 so a 15m EMA is
│   │                    #     invisible until its bar closed. Takes the LOADED frames rather than
│   │                    #     resampling like build_mtf: an EMA200 wants 200 bars of its own
│   │                    #     timeframe, and a short base frame silently yields NaN
│   ├── oscillators.py   #   add_rsi (Wilder), add_macd, add_stochastic, add_rsi_divergence
│   │                    #     (+ rsi_divergence_table; lag == `right` bars exactly, `left` is free)
│   │                    #     and add_rsi_divergence_realtime (zero-lag but PROVISIONAL, ~53% ratified)
│   ├── candles.py       #   add_heikin_ashi (recursive ha_open in numba) + add_candle_runs ->
│   │                    #     up_run/dn_run = consecutive green/red candles ending here (a doji
│   │                    #     ends both). The COUNT, not a fixed-n predicate, so one column serves
│   │                    #     every n AND a 15m run can be merged onto a 5m grid -- where
│   │                    #     consecutive_green() would count 5m candles whoever's line it was
│   ├── candle_patterns.py #  62 CANDLESTICK PATTERNS as bool cols `cdl_<name>`, flagged on the bar
│   │                    #     the pattern COMPLETES. Scale-free (ratios + a rolling avg body), with
│   │                    #     trend context so hammer/hanging-man and inv-hammer/shooting-star are
│   │                    #     separated. `gap_mode='none'` default: BTC has 0.000% true gaps, so the
│   │                    #     textbook gap tests can never fire (7 patterns stay dead by design).
│   │                    #     Adds cdl_bull_n / cdl_bear_n / cdl_score to use the whole set at once.
│   ├── chart_patterns.py #   22 CHART PATTERNS (double/triple top+bottom, H&S + inverse, wedges,
│   │                    #     triangles, rectangles, flags, pennants, broadening) over ZIGZAG pivots.
│   │                    #     Two-stage and strictly causal: a shape is registered when its pivots
│   │                    #     confirm, and fires only when price CLOSES through its boundary (which
│   │                    #     may SLOPE - a triangle breaks its rising line, not a flat proxy). Each
│   │                    #     hit publishes pat_entry / pat_stop / pat_target (measured move) plus
│   │                    #     forward-filled `_ff` copies for sl_mode='ref_col' and signal TPs.
│   │                    #     TRENDLINES ARE FITTED, not assumed: _best_line runs RANSAC over pivot
│   │                    #     pairs, counts pivots within line_tol_atr as TOUCHES, and requires an
│   │                    #     ENVELOPE (nothing pokes through). A line through 2 points is not a
│   │                    #     trendline - two points always fit - and that was the original bug.
│   │                    #     PatternSpec + resolve_specs give PER-PATTERN strictness, with
│   │                    #     sensitivity='major'|'normal'|'minor' as the coarse dial.
│   │                    #     chart_pattern_shapes() returns the fitted boundaries for drawing;
│   │                    #     TUNED_SPECS / tuned_specs() are the Phase-15 per-pattern calibration and
│   │                    #     chart_pattern_shapes_tuned() merges the passes they need (atr_mult sizes
│   │                    #     the zigzag per PASS, so differing values cannot share one call).
│   │                    #     `_formed=[]` (opt-in, changes nothing else -- tested) receives every
│   │                    #     shape on the bar it is REGISTERED, broken out later or not: the only
│   │                    #     honest "has formed", since the breakout rows are known only later.
│   │                    #     fit="strict" (opt-in; default "ransac" byte-identical) = the strict
│   │                    #     trendline fit for each BOUNDARY (_Bars passed into _best_line through
│   │                    #     _detect/_shapes_from_window): no close beyond, wick ≤ wick_tol_atr, from
│   │                    #     its first touch to the registration bar; line_tol_atr= overrides every
│   │                    #     spec's touch tolerance. _formed records carry upper/lower_touches.
│   │                    #     Gold+USDJPY+BTC wedges/triangles/day: 3.7 default, 1.9 strict, 0.7 at 0.5
│   │                    #     They are tuned for WELL-FORMED, FREQUENT shapes, NOT for direction:
│   │                    #     hit rate 0.48, below a coin flip. See docs/WHAT_WORKS.md.
│   │                    #     CHANNELS (channel_up/down/flat) = two PARALLEL boundaries holding a
│   │                    #     constant width; width_tol_frac IS the parallelism test and
│   │                    #     converge_min_frac makes channels and wedges mutually exclusive (a
│   │                    #     parallel channel that narrowed by a hair used to be called a wedge).
│   │                    #     slope_sym_max stops a near-flat line paired with a steep one being
│   │                    #     called SYMMETRICAL (measured ratios reached 17:1). Flags/pennants are
│   │                    #     renamed from channels/rectangles/symmetrical triangles after a pole.
│   ├── fvg.py           #   FAIR VALUE GAPS -- the three-candle imbalance. add_fvgs() flags
│   │                    #     bullish `low[i] > high[i-2]` and bearish `high[i] < low[i-2]`,
│   │                    #     PUBLISHED FROM BAR i (the third candle), never from the middle
│   │                    #     one where it visually sits -- that would be a two-bar lookahead
│   │                    #     drawn on the chart. `top` is always the HIGHER edge; writing the
│   │                    #     bearish band in candle order instead inverted every one of them.
│   │                    #     THREE mitigation thresholds, all recorded for every gap and
│   │                    #     `mitigation=` picking which retires it: touch / ce (the midpoint,
│   │                    #     default) / full. Gates are ATR-relative (min_size_atr,
│   │                    #     min_disp_atr on the MIDDLE candle's body). COLUMNS are counts and
│   │                    #     distances -- fvg_bull_n/_bear_n live now, plus the nearest one's
│   │                    #     top/bot/age/size_atr/dist_atr -- not a level, for the reason
│   │                    #     add_candle_runs gives: one column then serves every threshold and
│   │                    #     a 1h count can ride onto a 5m grid. mtf_fvgs() merges layers with
│   │                    #     the usual shift_bars=1; fvg_table() is one row per gap for drawing.
│   │                    #     Cost: 230k 1m bars -> 58,776 gaps in 270 ms (mitigation is a numba
│   │                    #     scan bounded by max_age_bars). end_i + end_reason (filled | expired |
│   │                    #     open) record where a gap STOPPED BEING LIVE for either reason; dead_i
│   │                    #     still means mitigation only. Before this an unfilled gap that outlived
│   │                    #     max_age_bars was retired from the counts but kept dead_i = -1, so the
│   │                    #     chart drew it to the right edge as 'still open' -- 75 of 80 'open' 5m
│   │                    #     gaps on a 20-day window had expired. NO EDGE as a trade filter -- see
│   │                    #     docs/WHAT_WORKS.md
│   │                    #     fvg_on_grid(base, frames, **fvg_kwargs) = every timeframe's gaps with
│   │                    #     the span they are LIVE on the base grid: from the third candle's
│   │                    #     CLOSE, mitigation re-checked on the BASE bars (a 4h gap filled at
│   │                    #     13:20 is dead from 13:20, not "some time in the 12:00 bar"), expiry
│   │                    #     in the gap's own bars. What the FVG exit reads
│   ├── trendlines.py    #   STANDALONE TRENDLINES — add_trendlines() fits the live support and
│   │                    #     resistance line bar by bar (same RANSAC + envelope, same causality:
│   │                    #     published only from the bar its last pivot CONFIRMED) and flags
│   │                    #     tl_break_up / tl_break_dn on the close through it. A broken line is
│   │                    #     retired -- but only once the break STICKS: break_sustain_bars is
│   │                    #     how many consecutive closes beyond it are needed, a close back on
│   │                    #     the original side RESETS the count, and 0 (default) is the old
│   │                    #     retire-on-first-close-through. 0 is wrong for any strategy that
│   │                    #     asks a break to prove itself: the break fails its confirmation,
│   │                    #     no trade is taken, and the LINE DIES ANYWAY -- 15m S5 retired
│   │                    #     06-02 07:15 on a break nothing confirmed, while price closed back
│   │                    #     under the same line at 08:30 and stayed 55 bars. The level is
│   │                    #     still published while the count runs, so it is there to trade
│   │                    #     against; max_distance_atr still retires a line price walked away
│   │                    #     from, which the counter cannot catch.
│   │                    #     trendline_table() gives one row per line for drawing.
│   │                    #     mtf_trendlines(df_1m, frames) fits lines on EVERY timeframe and
│   │                    #     merges them onto the base grid (align_timeframes shift_bars=1, so a
│   │                    #     1h line is invisible until its bar closed) -> tl_res/5m__tl_res/...;
│   │                    #     each frame's own up_run/dn_run ride along, so "three red 15m candles"
│   │                    #     is answerable on a 5m grid; trendline_level_cols() names the levels,
│   │                    #     base first then coarsest;
│   │                    #     add_trendline_ids() -> tl_res_n/tl_sup_n = WHICH line is live per bar,
│   │                    #     so a trade can name the exact line it broke, not just its timeframe.
│   │                    #     fit="strict" (opt-in; the default "ransac" is byte-identical) keeps
│   │                    #     the PAIR's own line, exactly through two real swing extremes, and
│   │                    #     accepts it only if every CANDLE from its first touch to the bar it
│   │                    #     is published on is clear: no close beyond, no wick beyond by more
│   │                    #     than wick_tol_atr. The default tests PIVOTS only and refits by least
│   │                    #     squares: BTC 15m S15 (Sep 2026) had an outside bar's wick 2.2 ATR
│   │                    #     through it and touches at -0.40..+0.46 ATR, and 17 of 55 15m lines
│   │                    #     had a CLOSE through them before they were drawn. Strict + line_tol
│   │                    #     0.3: 34 lines, all clean; 19 quarters of nb21 -0.02R/trade, t -1.0 --
│   │                    #     a cleaner chart, not an edge. nb23 + the market view use it
│   │                    #     fit="bestfit" (opt-in) = least squares through the touches, each within
│   │                    #     line_tol_atr, <= closes_through closes beyond; prefer_newer=True (opt-in)
│   │                    #     lets an equal-touch fit with a LATER last touch take the one live slot.
│   │                    #     Researched on Gold 1m 22 Oct (docs/SESSION_NOTES.md): newer-wins is what
│   │                    #     catches a line drawn under price while an older one holds the slot
│   │                    #     min_span_frac (0.5 = byte-identical; _best_line's min_span) = the share
│   │                    #     of the last lookback_pivots swing points' stretch a line's touches must
│   │                    #     span. After big swings that stretch is hours: BTC 1m 24 Oct, 75 min of
│   │                    #     touches vs 111 needed, refused. 1/3 on the 1m alerts (29 -> 38 lines/day,
│   │                    #     3 markets); swing_size 2.5 instead doubled them and LOST Gold 22 Oct
│   │                    #     (more pivots = the 16 remembered cover less time = long lines forgotten)
│   ├── volatility.py    #   atr, add_atr, add_supertrend (recursive part in numba)
│   ├── levels.py        #   prev-day/week/session levels (per-bar columns), VWAP, round numbers,
│   │                    #     level_events; period_levels(frame, "D"|"W"|"M"|"Y", tz) = the PREVIOUS
│   │                    #     period's high/low as the stretch they apply to (equal to the per-bar
│   │                    #     helpers on 100% of bars; a partly-loaded period is never a source;
│   │                    #     Monday's previous day is Friday); session_windows({name: (tz, open,
│   │                    #     close)}) = each market's hours in UTC in ITS OWN clock (DST included)
│   ├── bias.py          #   add_bias(df, fast=50, slow=200, atr_mult=3.5) = zz_trend (+1 HH+HL /
│   │                    #     -1 LH+LL / 0) + EMA stack (+1 close>50>200 / -1 / 0) -> -2..+2 and
│   │                    #     BIAS_LABELS (strongly bearish .. strongly bullish). DESCRIPTIVE: an EMA
│   │                    #     bias and HH/HL added nothing as a trade filter (WHAT_WORKS). The
│   │                    #     reference exness/bias.py is held to, to the last digit
│   └── structure.py     #   add_swings (swing_last_low/high = ref_col stop sources), add_pivot_points,
│                        #     add_trend_structure (HH/HL/LH/LL from fixed fractals) +
│                        #     add_zigzag_structure (ATR-adaptive swings; ~1/3 the lag — preferred),
│                        #     add_sr_zones (nearest S/R per bar) + sr_zone_table (causal S/R zone timeline for plotting)
│                        #     BOTH ARE ONE ENGINE (_sr_core) since 2026-09-27, with THREE CORRECTIONS the legacy
│                        #     scans lacked -- each found on a real chart, each opt-in by keyword so strategies and
│                        #     scenarios whose results are recorded in docs/ stay byte-identical on the ORIGINAL path:
│                        #       anchor=True   a zone's whole band (min-max of its pivots) must fit cluster_pct.
│                        #                     The legacy test compared against the RUNNING MEAN, which moves as
│                        #                     pivots join, so zones crept: BTC 5m at 63k, 0.15% = 94 pts, zones
│                        #                     spanned 149-157
│                        #       break_bars=N  N consecutive closes on the far side RETIRE the zone; a close back
│                        #                     resets the count. Legacy never looked at crossings: 48 of 54 zones on
│                        #                     one chart had been broken and held beyond
│                        #       eviction      drops the zone FARTHEST FROM PRICE, not the least-touched. Legacy kept
│                        #                     old strong levels and evicted each new one as it formed: BTC 4h
│                        #                     2022-26 ended with 40 zones a median 67% from price, 1 within 5%
│                        #     Also fixed on the new path: stable zone ids (legacy reused the SLOT index, so an evicted
│                        #     zone and its replacement shared an id and the chart dropped one) and ONE eviction rule
│                        #     (the legacy 'mirrors' used different tie-breaks). sr_params(tf, sensitivity) is THE
│                        #     KNOB: tight|normal|loose per timeframe from SR_TUNED, filled by
│                        #     experiments/sr_zone_search.py; None = legacy, byte-identical to the pre-change code
│                        #     (proved against it in a worktree); an explicit value always wins over the table
│                        #     zigzag also exposes zz_last_high/zz_last_low (running confirmed pivots -> BOS)
├── signals/
│   ├── primitives.py    #   numpy-native bool predicates (cross_up, last_all_above, consecutive_*,
│   │                    #     refs_ordered, rising/falling, becomes_true (rising edge), all_of/…)
│   └── time_filters.py  #   in_session, hour_between, between_times, weekday_in, not_weekend
├── engine/
│   ├── kernel.py        #   @njit run_kernel (the hot core) + equity_stats reducer + _fill_px/_costs
│   ├── config.py        #   BacktestConfig (fully documented), TakeProfit, Signals
│   └── run.py           #   run_backtest(df, signals, cfg) -> SimResult ; invoke_kernel helper
├── strategies/
│   ├── base.py          #   Strategy ABC (prepare + build_signals; signals() adds time filters)
│   ├── ema_cross.py     #   configurable price-vs-EMA (cross/close/full_candle, confirm_n, HA, HTF
│   │                    #     bias, exit_mode opposite/none/ha_flip/below_ema, one_entry_per_cross
│   │                    #     = one entry per EMA-cross episode) — the variant explorer
│   ├── indicators.py    #   TAGGED indicator handles: MA/EMA/SMA/RSI/ATR/HeikinAshi/Swings/SRZones
│   │                    #     — tag IS the column name (no collisions), `tf=` for higher-timeframe,
│   │                    #     multi-column handles expose sub-cols (sw.last_low, sr.support)
│   ├── conditions.py    #   composable Cond algebra (& | ~) + builders (above/full_above/full_below/
│   │                    #     green/red/ha_red/big_candle/near_support/bounce_off_support…) +
│   │                    #     indicator specs (ema[+smooth]/ma/mtf_ema/sr_zones/heikin_ashi/swings/
│   │                    #     atr) + StopSpec builders (pct_stop/ref_col_stop/price_abs_stop)
│   │                    #     candle(name) · candle_any(...) · candle_bias('bull', min_n, net=)
│   │                    #     chart_pattern(name) · chart_pattern_any('bull'|'bear')
│   │                    #     + candle_patterns()/chart_patterns() Indicator specs (auto-prepared)
│   ├── regimes.py       #   REGIME CONDITIONERS as Conds (AND onto any entry via entry_filter=):
│   │                    #     vol_regime(high/mid/low) · trendiness(trending/choppy, Kaufman ER) ·
│   │                    #     vol_shock(within=N) = ANNOUNCEMENT PROXY · range_position · CONDITIONERS dict.
│   │                    #     Thresholds are ROLLING QUANTILES of the instrument's own history (shifted
│   │                    #     one bar), never absolute numbers — an absolute cut becomes a date filter.
│   ├── rulespec.py      #   A ONE-LINE RULE LANGUAGE for notebook configs:
│   │                    #     "2 candles EMA_5m_200 close above" · "long: 3 EMA_15m_50 formed
│   │                    #     fully below red" · "1 SUP_15m touched". The Cond algebra can express
│   │                    #     all of these, but only as code, and a config is not the place for it.
│   │                    #     <n> <ref> <close|full|touch> [above|below] [red|green|NA], order-free,
│   │                    #     filler words ignored; `long:`/`short:` scopes a rule to one side.
│   │                    #     refs: EMA_<tf>_<period> · RES_/SUP_<tf> · any column on the frame.
│   │                    #     resolve_ref() maps a ref to its column (the chart's own tf is
│   │                    #     unprefixed), required_emas() says which columns to add first,
│   │                    #     describe_rules() shows what each sentence became, build_rules(side)
│   │                    #     returns None when no rule applies -- NOT an empty all/any, because
│   │                    #     guessing would turn "no short rules" into "no short may trade".
│   ├── fvg_veto.py      #   "there is an unfilled gap behind this move" as a Cond, for
│   │                    #     entry_filter=. fvg_blocks(side) is TRUE where a trade should be
│   │                    #     skipped, fvg_clear(side) its negation -- entry_filter is a MAY-ENTER
│   │                    #     condition, so handing it the veto itself would trade exactly the
│   │                    #     setups it was built to avoid and nothing would look wrong. TWO
│   │                    #     MODES, both built because they are exact mirrors and only
│   │                    #     measurement separates them: "retrace" (a bullish gap BELOW blocks a
│   │                    #     long -- price returns to sweep it) and "barrier" (a bearish gap
│   │                    #     ABOVE blocks a long -- buying into a seller's zone). Gates:
│   │                    #     max_age_bars (in the gap's OWN timeframe's bars), min_size_atr,
│   │                    #     max_dist_atr, timeframes. They describe the NEAREST live gap, so
│   │                    #     filter the population at DETECTION instead.
│   │                    #     A ONE-LINE LANGUAGE sits on top, for configs: "short: opposite FVG
│   │                    #     15m+1h within 20 candles min 0.8 ATR near 3 ATR" -- parse_fvg_rule /
│   │                    #     build_fvg_rules / describe_fvg_rules, order-free and filler-tolerant
│   │                    #     like rulespec. "OPPOSITE" IS THE WORD THAT READS TWO WAYS, and taking
│   │                    #     it backwards inverts the filter: it means the gap whose FILL moves
│   │                    #     price AGAINST the trade, so for a SHORT it is a BEARISH gap above,
│   │                    #     not a bullish one. describe_fvg_rules() prints the resolved direction
│   │                    #     per side rather than leaving it to a docstring
│   ├── fvg_target.py    #   fvg_target(df, gaps, side, stop_ref, stop_buffer_pct, tp_rr, near_r, at)
│   │                    #     -> per bar, the exit level of the live gap a trade opened THERE would
│   │                    #     aim at: for a short a BULLISH gap below the entry within near_r R of
│   │                    #     its target (nearest the entry wins), at its touch / ce / full. A
│   │                    #     column, not a signal, because the target is R multiples of THAT
│   │                    #     trade's stop; the engine reads it once at entry (tp_ref_*_col)
│   ├── builder.py       #   RuleStrategy + Rule: declarative entry->exit(->stop) rules with `once`
│   │                    #     (one per episode), `rearm`, `after` sequencing, per-rule exits+stops
│   └── ema_ribbon, rsi, macd, heikin_ashi, supertrend, mtf, key_level  (+ REGISTRY)
├── analytics/
│   ├── metrics.py       #   compute_stats (return, win/loss, PF, expectancy, Sharpe/Sortino/Calmar,
│   │                    #     drawdown, recovery, side splits)
│   ├── attribution.py   #   by_hour/weekday/month/session/regime + monthly_returns
│   └── fast.py          #   array-native stats for sweeps (no DataFrame build) + equity_stats use
├── viz/
│   ├── export.py        #   open_in_browser(fig), heikin_ashi_candles(df) — keeps notebooks helper-free
│   │                    #     plotly.js is SHARED (3 Dec 2026): plotlyjs_bundle() writes it ONCE per folder as
│   │                    #     plotly-<version>.min.js and each chart references it; the page is written once,
│   │                    #     scripts included. Every ~5 MB write costs ~4 s on this PC (the antivirus reads
│   │                    #     it) and a chart wrote twice: 21 s to open a 20-day chart. plotlyjs="inline" =
│   │                    #     the old self-contained file. A figure with meta.lod gets LOD_JS by itself
│   ├── lod.py           #   FAST CANDLES (3 Dec 2026): lod_candles(fig, max_candles) keeps the candlestick
│   │                    #     trace <= max (merged: first open, highest high, lowest low, last close) and
│   │                    #     stores every candle in layout.meta.lod; LOD_JS redraws on each zoom/pan the
│   │                    #     candles on screen + one span either side, merged only as far as needed (every
│   │                    #     candle when <= max are on screen), and fits the price axis to them unless the
│   │                    #     user set it (a box zoom). Under max = untouched. JS tested in node (busy flag,
│   │                    #     price-axis-only events ignored)
│   ├── responsive.py    #   ResearchChart / price_chart / equity_chart (plotly-resampler; millions of pts)
│   ├── charts.py        #   static price+trades, equity+drawdown (HTML-export safe)
│   ├── asof.py          #   REWIND — AS_OF_JS, injected by open_in_browser(extra_js=). Arm the
│   │                    #     button, click a candle, and every gap, level, trendline and trade
│   │                    #     snaps back to what was knowable THERE. No kernel, no round trip.
│   │                    #     THE WHOLE TOOL IS ONE CLIP: every rewindable trace is None-separated
│   │                    #     segments, so "drop segments starting after k, clip the rest at k with
│   │                    #     y interpolated" handles every shape without special-casing -- a gap
│   │                    #     box ends at k (so one MITIGATED LATER still reads open, which is the
│   │                    #     point), a trendline keeps its slope, a later trade disappears.
│   │                    #     Candles and EMAs are deliberately left running: you study a bar to
│   │                    #     see what happened NEXT. Reads gd.layout.meta.rewind, so it carries no
│   │                    #     second copy of the data and is inert on a figure built without
│   │                    #     rewind=True. TWO BROWSER TRAPS, both found by clicking a real
│   │                    #     chart: plotly.py 6 base64-encodes numeric columns, so it reads
│   │                    #     through gd._fullData (gd.data[i].y is not always an array); and a
│   │                    #     CLICK returns a timezone-NAIVE string, which new Date() parses as
│   │                    #     LOCAL -- on a UTC+5 machine that cut the chart five hours early, so
│   │                    #     the cut is taken from the point's stored x instead. TWO CLIPS, not
│   │                    #     one: a LINE is truncated with y interpolated (moving x alone tilts a
│   │                    #     trendline), a BOX is CLAMPED -- a gap is a closed polygon and
│   │                    #     truncating it kept only the bottom edge, so every rewound gap
│   │                    #     collapsed into a flat line. Clamped, its height is always the gap's
│   │                    #     real height and only its length follows the click.
│   │                    #     IT READS gd.data, THE SPEC -- and decodes plotly.py's base64 itself.
│   │                    #     plotly expands _fullData, and attaches a decoded _inputArray to a b64
│   │                    #     column, only for traces it has DRAWN; every isolatable gap and every
│   │                    #     per-trade group is built visible:false, so for exactly the traces the
│   │                    #     pickers exist to show there is no readable geometry in either. The
│   │                    #     snapshot stored EMPTY arrays for them and `live`, which restores from
│   │                    #     the snapshot, wrote that emptiness back for good -- one rewind and no
│   │                    #     trade the dropdown offered ever drew again. A trace it cannot read is
│   │                    #     now left alone rather than blanked.
│   │                    #     IT WRITES A STRING AT THE CUT, NEVER A Date -- plotly formats a Date in
│   │                    #     the BROWSER'S zone while the column around it carries "+00:00", so on a
│   │                    #     UTC+5 machine every clamped edge landed five hours right of the cut and a
│   │                    #     gap clipped at 07:15 was painted out to 12:15, past the marker and past
│   │                    #     its own real end. The DATA was correct throughout, so only the rendered
│   │                    #     chart could show it -- measure the picture, not the arrays. And ms()
│   │                    #     reads a NAIVE string as UTC the way plotly.js does, not as local the way
│   │                    #     new Date() does: the columns are not all in one format (candles carry an
│   │                    #     offset, trade markers do not), and an 08:25 entry compared as 03:25 kept
│   │                    #     a trade that had not happened yet. A MARKER IS TRUNCATED, NEVER
│   │                    #     INTERPOLATED: all the entries share one trace, so the line clip drew a
│   │                    #     path between two of them and INVENTED a trade on the cut at a price
│   │                    #     nothing traded at.
│   ├── studies.py       #   pattern_figure (candles + chart-pattern SHAPES: pivots, both trendlines,
│   │                    #     neckline and measured-move target, one legend toggle each).
│   │                    #     rewind=True names the clippable traces in layout.meta (everything
│   │                    #     except the candles and the EMAs) and draws S/R as ONE SEGMENT PER
│   │                    #     PRICE REVISION instead of one line at its final level -- the normal
│   │                    #     chart paints today's level across the whole window, which is a quiet
│   │                    #     lookahead when the point is to see what was known earlier.
│   │                    #     S/R ZONES ARE PER TIMEFRAME: sr_frames={"1h": df_1h} clusters
│   │                    #     levels on each frame IN ITS OWN BAR SPACE -- a level fitted on
│   │                    #     1h pivots is not the same level as one fitted on 5m pivots --
│   │                    #     and each layer gets a legend row, a cascade entry and a zone id
│   │                    #     (`4h·Z8`). WEIGHT and brightness carry the timeframe, coarsest
│   │                    #     heaviest, the same convention the trendlines use; the shade is
│   │                    #     ANCHORED on the chart's own layer so that layer looks identical
│   │                    #     whatever else is loaded (indexing by position made the same
│   │                    #     levels change colour when a 4h frame was added). An `S/R:`
│   │                    #     BUTTON ROW isolates one timeframe, like the gaps have,
│   │                    #     pattern_figure(trendlines=True) adds the standalone trendlines with an
│   │                    #     X at each break, on their own legend toggles; emas=, view_start=
│   │                    #     (warm-up is COMPUTED but not DRAWN), line_picker= (CASCADING dropdowns:
│   │                    #     the family menu rewrites the instance menu via the layout patch),
│   │                    #     tf_frames={"1h": df_1h} draws OTHER TIMEFRAMES' patterns and
│   │                    #     trendlines on one chart -- each layer detected in its OWN bar space
│   │                    #     and placed by TIMESTAMP, the only coordinate the frames share, so no
│   │                    #     index remapping. HTF EVENTS are stamped at the bar CLOSE (bars carry
│   │                    #     their open, so a 4h star at the open is a 4h lookahead); geometry
│   │                    #     stays at the open. WEIGHT encodes timeframe, colour still means
│   │                    #     direction, only the chart's own timeframe is visible at open. The
│   │                    #     THREE cascading menus: timeframe -> pattern -> occurrence, each
│   │                    #     narrowing the next (plotly menus do NOT scroll -- they clip, so a
│   │                    #     51-row list had unreachable entries). MULTI-SELECT is the LEGEND:
│   │                    #     choosing a family promotes its occurrences to their own entries, so
│   │                    #     you can keep 2 of 5. ACROSS families needs legend_instances=[...],
│   │                    #     which pins a family so every occurrence is a permanent, independent
│   │                    #     legend entry -- menu buttons are STATELESS, so a press replaces the
│   │                    #     selection and cannot accumulate ("name"=chart tf, "5m::name",
│   │                    #     "*::name", "5m", "all"). Caps bound DRAWN and LISTED together -- trimming
│   │                    #     only the menu left a legend saying (11) beside a dropdown of 9.
│   │                    #     max_picker_
│   │                    #     instances= / max_shapes_per_tf= bound it; mtf_emas=("1h",50,100,200)
│   │                    #     draws OTHER TIMEFRAMES' EMAs as STEPS that change only at their own
│   │                    #     bar close (an interpolated 1h EMA shows a number nobody could read);
│   │                    #     reuses a tf_frames frame for the history, warns when it cannot warm
│   │                    #     up rather than drawing an all-NaN line, hue=timeframe weight=period.
│   │                    #     A timeframe FINER than the chart is REFUSED unless you hand it a real
│   │                    #     frame (`ema_frames={"1m": df_1m}`): resample_ohlcv only works DOWNWARD,
│   │                    #     so a 1m EMA taken off a 5m chart was the 5m EMA under another name --
│   │                    #     identical on 100% of bars and 310 points out, with nothing saying so.
│   │                    #     mtf_ema_timeframes() names the frames a spec needs; emas_on=False starts
│   │                    #     them all `legendonly` (still listed, still individually clickable) and an
│   │                    #     "EMAs on/off" button pair does it live. legend.itemdoubleclick="toggle",
│   │                    #     because plotly's default ISOLATES the entry -- double-clicking an EMA
│   │                    #     used to take the isolated trade and its trendline off the chart with it;
│   │                    #     EVERYTHING IS NAMED: a line is `5m·S7` (trendline_table's `id`, one
│   │                    #     source so hover/legend/menu/trade all agree), a pattern `1h·wedge#2`,
│   │                    #     a trade `#12`; the id leads every hover, so a stop line says which
│   │                    #     trade owns it. Two more menus pick longs/shorts/winners/losers then
│   │                    #     ONE trade, showing that trade AND the line it broke and nothing else;
│   │                    #     a traded line is never dropped by the caps.
│   │                    #     The isolated trade draws entry/stop/target as THREE traces in the
│   │                    #     grouped view's colours (grey/red/green) -- one trace meant one colour,
│   │                    #     so a losing trade showed two red lines and the stop looked wrong-sided.
│   │                    #     A stop that walked to breakeven before being hit is tagged `sl@be`,
│   │                    #     because its exit sits at entry, nowhere near the stop drawn at entry.
│   │                    #     trades=/trade_tp_rr= overlay a backtest -- entry marker (side, R,
│   │                    #     close reason, trigger), entry level, stop and target running to the
│   │                    #     exit, and an exit marker coloured by outcome; y_from_price= scales the
│   │                    #     y-axis to the CANDLES, not to geometry that may be far taller.
│   │                    #     xaxis.autorangeoptions.minallowed is EPOCH MILLISECONDS, never a
│   │                    #     date string: plotly.js cannot compare a string there, autorange
│   │                    #     yielded NOTHING and the axis fell back to its empty default of
│   │                    #     2000-01-01..2001-01-01, so Autoscale threw the chart 26 years back.
│   │                    #     The `FVGs:`/`S/R:` rows open on the button that is actually TRUE
│   │                    #     (`none` when the layers start legendonly, -1 when mixed),
│   │                    #     zone_lookback_bars= (S/R zones from BOUNDED history, IN EACH
│   │                    #     LAYER'S OWN BARS -- warm-up makes them stale in a trend: 1 of 40
│   │                    #     near price vs 38 at a 2000-bar lookback), max_sr_picker=,
│   │                    #     and a STAR at each pattern's confirmation bar),
│   │                    #     add_pattern_overlays (candlestick + chart-pattern markers and their
│   │                    #     entry/stop/target levels; one legend group per pattern, default OFF),
│   │                    #     studies_figure (SQZMOM+WaveTrend), scenario_figure (fully-annotated setup
│   │                    #     chart: candles+EMA line+S/R zones+entries/stops/exits+gradient pane,
│   │                    #     ATR bands, HH/HL structure, RSI+divergence, HIGHER-TF EMA line+pane),
│   │                    #     fvgs=True draws FAIR VALUE GAPS as filled boxes, ONE TRACE PAIR
│   │                    #     PER LAYER however many boxes (a fill="toself" Scattergl takes any
│   │                    #     number of None-separated polygons) -- trace count is what decides
│   │                    #     whether the chart opens, since every picker button carries a
│   │                    #     visibility vector as long as the trace list. Drawn BEFORE every
│   │                    #     other layer so the boxes sit behind the lines, and tagged
│   │                    #     meta="fvg". Hover lives on an invisible centroid marker, because a
│   │                    #     filled polygon only reports its outline. fvg_frames= is for
│   │                    #     timeframes you want GAPS from but not patterns or trendlines --
│   │                    #     kept out of tf_frames on purpose, since that is what gets fitted
│   │                    #     and traded. max_fvg_picker= isolatable gaps PER TIMEFRAME PER
│   │                    #     DIRECTION (one shared pool was drained by the coarsest layer),
│   │                    #     biggest-first, capped before drawing so legend and menu agree.
│   │                    #     An `FVGs: all | 4h | 1h | 15m | 5m | 1m | none` BUTTON ROW
│   │                    #     isolates one timeframe's gaps in a single press -- `restyle`
│   │                    #     takes a LIST of visibilities beside a list of trace indices, so
│   │                    #     one button shows one layer and hides the rest, which a single
│   │                    #     style value cannot express. Gap timeframes may be FINER than the
│   │                    #     chart (1m gaps on a 5m chart): each layer is detected on its own
│   │                    #     real bars, so nothing is resampled and the EMA trap cannot recur;
│   │                    #     zoom_to_trade, CROSSHAIR_JS (full-height cross-pane cursor)
│   ├── news.py          #   add_news_strip(): releases pinned to the chart's BOTTOM on an overlay
│   │                    #     axis fixed at [0,1], one trace per level (+ dotted lines for critical/
│   │                    #     high), a `News: critical | high+ | medium+ | all | off` dropdown
│   │                    #     APPENDED LAST to updatemenus (the cascades address [1]/[2]/[4] by
│   │                    #     index) addressing only news traces. Rewind keeps the schedule and
│   │                    #     clips only the ACTUALS, which sit on invisible markers of their own.
│   │                    #     pattern_figure(news=, news_show=, news_tz=); lab: NEWS / NEWS_SHOW
│   ├── markets.py       #   add_period_levels (dotted steps, a PDH/PDL label on the CURRENT period
│   │                    #     only), add_sessions (a ribbon per market along the TOP on an overlay
│   │                    #     axis, hover on the opens, dotted open lines that start hidden on a chart
│   │                    #     longer than 7 days), add_candle_markers; `Levels:` / `Sessions:` footer
│   │                    #     dropdowns on the row UNDER News (one row of three overlapped below
│   │                    #     ~1,400 px; two fit to ~1,100). Appended after everything, menus by index
│   │                    #     to their own traces only; levels + candles rewind, the timetable not
│   └── heatmaps.py      #   monthly-returns, hour×weekday, parameter-sweep heatmaps
├── scenarios/           # VERSIONED, COMPOSABLE setups: Scenario × Stop × TP × Secondary × params
│   ├── base.py          #   Scenario/StopMethod/TPMethod/SecondaryMethod ABCs + registries +
│   │                    #     Preset (JSON I/O) + compose()/run()/run_pieces() -> ScenarioRun
│   ├── entries.py       #   ENTRY FAMILIES as primary triggers, each registered long AND short:
│   │                    #     level_event (break/fade/sweep/retest of any level) · bos/choch (zigzag) ·
│   │                    #     vol_thrust · squeeze · wt_cross · rsi_div · vwap_rev · grad_extreme ·
│   │                    #     time_entry = NULL BENCHMARK (enter every N bars, no signal — any entry
│   │                    #     that can't beat a metronome on the same exits contributed nothing) ·
│   │                    #     candle_pattern (named subset or the whole library via its score) ·
│   │                    #     chart_pattern (fires on the neckline break, not on shape completion) ·
│   │                    #     mtf_trendline = a FITTED trendline from ANY timeframe giving way
│   │                    #     (long through resistance, short through support). Three combinable
│   │                    #     conditions: tl_close_n closes beyond / tl_full_m whole candles beyond
│   │                    #     / tl_touch_k prior touches / tl_dir_n candles of the TRADE'S OWN
│   │                    #     COLOUR (red for a short, green for a long -- NOT the same test, a
│   │                    #     candle can close through a support and still be green; tl_dir_src =
│   │                    #     "chart" the execution frame or "line" the line's own timeframe) /
│   │                    #     tl_dir_full_n n candles BOTH the right colour AND wholly clear of the
│   │                    #     line (== tl_full_m + tl_dir_n under "all", but survives "any"),
│   │                    #     joined by tl_combine all|any. EACH takes
│   │                    #     a DICT keyed by timeframe ({"5m":4,"15m":5,"*":2}) via tl_per_tf(),
│   │                    #     because two 15m closes is half an hour and two 1m closes is two
│   │                    #     minutes; experiments/trendline_wait_search.py sweeps it. The level
│   │                    #     is HELD for the confirmation window because add_trendlines retires a
│   │                    #     line the moment it breaks, and tl_extend (default True) carries it
│   │                    #     along its OWN SLOPE rather than flat -- a rising support keeps rising,
│   │                    #     line the moment it breaks -- without that, n>1 fired ZERO times on
│   │                    #     the base timeframe. trendline_trigger() labels each trade with WHICH
│   │                    #     timeframe fired, since the entry is an OR across them.
│   │                    #     tl_confirm_n MOVES THE ENTRY OFF THE BREAK CANDLE: a break bar that is
│   │                    #     huge next to its neighbours and closes a whole new body beyond the
│   │                    #     line looks decisive and is the shape that gets swept, so its close is
│   │                    #     the worst price of the move. Within n CHART candles one of the trade's
│   │                    #     OWN COLOUR must close beyond the WHOLE trigger candle (below its low
│   │                    #     for a short); the entry is on that close, and no confirmation means no
│   │                    #     trade. It is also the ONLY way an entry can happen later than the
│   │                    #     break -- tl_close_n asks for n CONSECUTIVE closes, a different
│   │                    #     condition. The line's ID is held for the trigger window PLUS the wait,
│   │                    #     or a delayed entry lands where the id is gone and every trade reads `?`.
│   │                    #     IT MEASURES AGAINST rs, THE TRIGGER CANDLE, not the line -- the only
│   │                    #     way to ask whether the move HELD below the bar that fired it, since a
│   │                    #     sweep closes back inside rs while still sitting beyond the line. Per
│   │                    #     LINE timeframe like the rest ({"1h": 2}), and three separable
│   │                    #     questions: tl_confirm_all (ALL n consecutive from rs+1, or ONE within
│   │                    #     the window), tl_confirm_mode close|full (the close beyond rs, or the
│   │                    #     WHOLE candle), tl_confirm_colour. Applied per prefix AFTER
│   │                    #     tl_once_per_line, never before -- that filter spends a line on its
│   │                    #     first BREAK, and confirmation moves the entry to a later bar where the
│   │                    #     id may be gone. CAREFUL: a 1h line reads BROKEN on several consecutive
│   │                    #     chart bars, so every one of them is an rs with its own window; "the
│   │                    #     first break is the only rs" is tl_once_per_line=True, not this setting.
│   │                    #     tl_confirm_cancel RETIRES rs when price CLOSES BACK OVER IT
│   │                    #     (above rs's high for a short): without it the window keeps scanning
│   │                    #     after the break has been undone, hunting for a confirmation that
│   │                    #     would now mean something else. Exact mirror of the confirmation.
│   │                    #     tl_confirm_from = "first"|"every" PICKS WHICH BAR IS rs, and the
│   │                    #     default was quietly gutting the rule: the break condition is a STATE,
│   │                    #     not an event, so a 1h line reads broken across a RUN of chart bars and
│   │                    #     each was its own rs. That hands the rule the EASIEST reference in the
│   │                    #     run -- the real break candle is large and its low far away, the chop
│   │                    #     candles behind it sit a hundred points higher -- so the trade it exists
│   │                    #     to stop was confirmed against a bar nobody would call the break.
│   │                    #     "first" keeps only the bar the break STARTED on; narrower than
│   │                    #     tl_once_per_line, which spends the line for good
│   ├── support_break.py #   support_break_short v1.0 core / v1.1 +HH-HL structure / v1.2 no-structure
│   │                    #     / v1.3 nearest-trough — short below a down-sloping smoothed 200-EMA on a
│   │                    #     support break; entry_mode = break_close|wait_n|n_red|pullback (Q2);
│   │                    #     LEVEL B exposed as `break_level` (latched per episode) + break_mode =
│   │                    #     close_below|full_below; candle_src = real|ha for every candle test
│   ├── stops.py         #   pct / swing_high / prev_high / leg_high / high_of_n / zone_top / atr /
│   │                    #     pattern_stop (the chart pattern's own invalidation level)
│   │                    #     (Q1: where the stop goes — see the LAG note in §12)
│   ├── takeprofits.py   #   rr / fixed_pct / trailing / opposite_candle / n_green_exit /
│   │                    #     back_above_ema / next_zone / rr_partials / be_ladder (breakeven and/or
│   │                    #     partial at N R, then a target and/or a trail) / pattern_target
│   │                    #     (the chart pattern's measured move)  (Q3; signal- or cfg-based)
│   └── secondaries.py   #   POST-ENTRY rules: shaky_trend_bail@v1 (arm when price closes above/touches
│                        #     the EMA, then bail on the first opposite candle IF in profit) ·
│                        #     entry_retest_bail@v1 = arm from the trade's OWN path: sec_touch_n bars
│                        #     that traded back THROUGH its entry price, or sec_wrong_m candles
│                        #     formed WHOLLY on its losing side. Neither is expressible as a global
│                        #     signal array (the level is that trade's entry), so the KERNEL counts
│                        #     them per trade -- o_touch/o_wrong beside o_armed. sec_min_pct is the
│                        #     move the exit must clear: the engine's gate is "any favourable move",
│                        #     which on 5m exited BELOW COST on 3 of 10 bail-outs.
├── research/            # NOTEBOOK-FACING ORCHESTRATION — the wiring a notebook would
│                        #   otherwise spell out in a cell. A notebook here reads as
│                        #   SETTINGS -> ONE CALL -> A CHART, so the loading, the column
│                        #   assembly and the scenario plumbing live here where they are
│                        #   imported, tested and versioned. It CALLS indicators, scenarios
│                        #   and viz; it holds no strategy logic, no indicator maths, no
│                        #   drawing, and NO DEFAULT for any setting a config owns — a value
│                        #   stated in two places is the 47b252d bug. Settings arrive as the
│                        #   config MODULE, read through _get(cfg, name, default) so a config
│                        #   predating a setting degrades instead of raising.
│   └── fvg_lab.py       #   fvg_lab(CFG) -> FvgLab: loads, detects gaps on every timeframe,
│                        #     and runs the sim TWICE (with the veto and without, same frame
│                        #     and params) because a veto-only run cannot distinguish a filter
│                        #     that removed losers from one that removed trades at random.
│                        #     FOUR frame sets, kept apart on purpose: LINE frames are fitted
│                        #     and TRADED, GAP frames are drawn and may veto, S/R frames are
│                        #     clustered and drawn, EMA frames feed mtf_emas. One setting per
│                        #     job, so adding 4h to see its levels cannot start trading its
│                        #     trendlines -- and MTF_EMAS naming a timeframe none of the others
│                        #     mention makes the lab LOAD it, rather than the user having to add
│                        #     "1m" to an unrelated setting to satisfy the finer-than-chart
│                        #     refusal.
│                        #     AS_OF is JUST AN EARLIER END: every detector here is already
│                        #     causal, so stopping the data at a bar gives the exact
│                        #     point-in-time answer with no new logic. `.end` reports what was
│                        #     actually used. Slower than the browser tool and not clickable,
│                        #     but nothing is filtered and it works inline.
│                        #     .trades/.all/.blocked/.gaps/.end/.rejected/.census()/.summary()/.figure()
│                        #     .retrade(**settings) re-runs ONLY the sim for a change to
│                        #     RETRADE_KEYS -- every setting read only when TRADING: the six exit
│                        #     strategies in EXIT_KEYS (USE_TP_MOVE, USE_FVG_EXIT, USE_TP_DECAY,
│                        #     USE_STOP_STEPS, USE_STOP_TIME, USE_HARD_CLOSE + their settings), the
│                        #     confirmation, stops and costs -- reusing every frame, line and gap;
│                        #     proved equal to a full rebuild. Anything else raises, since it could
│                        #     change what is loaded or fitted (a test parses the loader's source).
│                        #     TRADE_TFS = which FITTED timeframes may TRADE (the rest are still
│                        #     fitted and drawn); None = all of them, the chart's own TF included --
│                        #     before it there was no way to leave the chart's TF out. A name that is
│                        #     not TF or in LINE_TFS raises. A trade labelled "5m+15m" is ONE trade
│                        #     whose entry bar satisfied the rule on BOTH timeframes' lines.
│                        #     USE_TP_DECAY / USE_STOP_STEPS / USE_STOP_TIME / USE_HARD_CLOSE: hours
│                        #     per LINE timeframe (dicts with "*"), resolved per bar to the COARSEST
│                        #     line that fired there and written as per-trade columns the engine
│                        #     reads at entry. per_tf() reads a value-or-dict setting. LINE_TFS
│                        #     naming the chart's own TF is ignored (it is always fitted).
│                        #     NEWS_BLACKOUT = dict(before, after, coverage) -> news_clear_mask(): no
│                        #     new entry within the window of a covered release, measured from the bar
│                        #     CLOSE; a re-trade key; None = byte-identical; warns when the calendar
│                        #     covers nothing in the window (unknown is not news-free). Measured on
│                        #     tl_break_confirm: 11 of 1,194 trades, t/trade 0.93 -- stays OFF
│                        #     USE_TP_MOVE -> BacktestConfig.tp_move_*; USE_FVG_EXIT -> fvg_on_grid +
│                        #     fvg_target on the lab's own gap frames -> tp_ref_*_col, and the
│                        #     trades table calls that exit `fvg_exit`
│   ├── rejected.py    #   rejected_setups(lab) -> every trendline break that did NOT trade,
│   │                  #     labelled: entry rule / cancelled / not confirmed / already open.
│   │                  #     A filter is only judgeable against what it REMOVED, and the chart
│   │                  #     shows only survivors -- so a rule that deletes a good setup looks
│   │                  #     identical to one that deletes nothing. Drawn by pattern_figure
│   │                  #     (rejected=), one legend entry per reason, ALWAYS legendonly and
│   │                  #     APPENDED AFTER THE MENUS: every button row's visibility payload is
│   │                  #     built against the trace list as it stood when the menu was made, so
│   │                  #     a layer added afterwards is in no payload and no control can touch
│   │                  #     it. SHOW_REJECTED opts in; it costs a re-run of the conditions
│   │                  #     Each one is ALSO pickable on its own -- line + break marker, hidden
│   │                  #     until asked -- and the executed/missed toggle folds into the EXISTING
│   │                  #     group menu rather than adding a third dropdown, because every cascade
│   │                  #     payload addresses the list as `updatemenus[4]` BY INDEX and a new menu
│   │                  #     would retarget them. Five dropdowns is ~1,050px of header in a 890px
│   │                  #     plot and plotly does not wrap, so with a missed half they spread over
│   │                  #     the three rows the layer buttons already use, and the top margin grows
│   │                  #     66px to keep them off the centred title. All of it gated on there
│   │                  #     BEING missed setups: notebooks 18-20 keep their exact layout
│   ├── exit_labels.py #   label_exits(trades, D, cfg, gaps, picks) -> exit_tag (TP / SL / BE /
│   │                  #     TP·MOVED / TP·FVG, the rules' tags from their own settings) and exit_why
│   │                  #     (which trigger moved the target, from where to where; which gap filled).
│   │                  #     Used by fvg_lab when EXIT_LABELS; pattern_figure(exit_labels=True) draws
│   │                  #     the tag via texttemplate from CUSTOMDATA -- rewind filters customdata but
│   │                  #     not `text`, and exits are not in time order
│   ├── workspace.py   #   STRATEGIES AS FILES, NOTEBOOKS AS VIEWS. lab_config() / evaluate_config()
│   │                  #     merge notebooks/strategies/<STRATEGY>.py (WHAT is traded) with a view
│   │                  #     config (WHICH strategy, WHEN, HOW drawn) and REFUSE a setting found in
│   │                  #     both -- each value has one home. Files are run fresh with runpy, so an
│   │                  #     edit is read on the next call; list_strategies(), load_strategy();
│   │                  #     market_view_config() (no strategy: the market view never trades)
│   ├── chart_layers.py#   chart_layers(cfg, symbol, source, view_start, end) -> pattern_figure kwargs
│   │                  #     for CHART_PATTERNS / PATTERNS_TUNED / CANDLE_PATTERNS / SR_STYLE / SR_ROLES
│   │                  #     / SR_COLOURS / PERIOD_LEVELS (+ _ON, LEVELS_TZ; read off 1h bars from the
│   │                  #     period before the first visible one) / SESSIONS (+ _ON, SESSION_OPEN_LINES).
│   │                  #     Absent settings -> {}: every older chart unchanged. Used by fvg_lab and
│   │                  #     market_view, so a setting means one thing in every notebook
│   ├── market_view.py #   market_view(CFG) -> MarketView: ONE INSTRUMENT'S LATEST DAYS, no trades.
│   │                  #     INSTRUMENTS {name: dict(symbol, source)} + INSTRUMENT; the window is the
│   │                  #     last DAYS counted in CANDLES ending at the latest CLOSED one (gold on a
│   │                  #     Monday reaches back past the weekend), and the FORMING candle is dropped
│   │                  #     from every timeframe (a line fitted on it would repaint). LINE_TFS /
│   │                  #     FVG_TFS / SR_TFS must name the chart TF while their feature is on (its
│   │                  #     layer is always drawn); OPEN_WITH {trendlines, gaps, zones: tfs} becomes
│   │                  #     pattern_figure's start_visible keys ("fvg_bull" vs "1h::FVG bullish").
│   │                  #     .summary() = window, freshness, the releases in it and the next 24 h;
│   │                  #     .figure(). NEWS_UPDATE runs update_all(rebuild=False) first. The data
│   │                  #     layer's INFO chatter is filtered while it loads (a FILTER: the Binance
│   │                  #     fetcher resets its logger's level on every call)
│   ├── variant.py     #   variant(CFG, **overrides) -> the same settings with one thing
│   │                  #     changed, DEEP-copied. Every A/B a notebook wants is "the same
│   │                  #     study with one difference"; a shallow copy lets a dict setting be
│   │                  #     mutated through the variant and silently compare a thing against
│   │                  #     itself, and an unknown key would be added without complaint
│   └── compare.py     #   compare_runs() one row per arm, trade_diff() one row per entry time
│                      #     across both -- a filter can only REMOVE or DELAY, so totals alone
│                      #     cannot separate "removed losers" from "removed trades at random"
│                      #     run_arms(CFG) -> Arms: one run per arm of the config's COMPARE, each
│                      #     changing ONLY what it names; .table() adds exit-reason counts, .diff()
│                      #     is one row per entry with each arm's R and exit. Loads ONCE and
│                      #     re-trades when every arm touches exit settings only
├── optimize/
│   ├── grid.py          #   run_grid (bounded-parallel sweep; fast array path; backend threading/loky).
│   │                    #     Goes through invoke_kernel -- it used to hand-build the kernel's
│   │                    #     arguments and was BROKEN from 8123542 to 2026-09-27 without a test
│   │                    #     noticing; test_exit_rules.py now runs it
│   └── search.py        #   optuna_search (optional; Bayesian)
├── reporting/report.py  #   summary / print_summary / to_html (standalone offline report)
├── news/                # THE ECONOMIC CALENDAR (docs/NEWS.md) -- `python -m quant.news update |
│   │                    #   import-archive | backfill-jb | show | status`. Store: data/news/ (ignored)
│   ├── catalog.py       #   what the CODE knows: LEVELS none<low<medium<high<critical (critical is
│   │                    #     only ever an UPGRADE of high, from the CRITICAL list), HOME_TZ per
│   │                    #     currency, US_OFFICIAL_TIMES by era (8:30 group; FOMC 14:00 from 2013),
│   │                    #     direction() = FF's own "usual effect" (+1 higher is good for the
│   │                    #     currency, -1 lower: unemployment/claims/inventories...; 376/376 agree
│   │                    #     with the archive), category(), parse_coverage({"USD": "medium",
│   │                    #     "*": "high"}), DEFAULT_COVERAGE = USD medium + EUR/GBP/JPY high.
│   │                    #     CRITICAL is MOST IMPORTANT FIRST per family; lead_rank() is a
│   │                    #     notice's tie-break inside a level (payrolls lead, not earnings)
│   ├── values.py        #   "245K"/"0.3%"/"4.35|2.3" -> numbers (a bound "<0.1%" or a vote "0-0-9"
│   │                    #     stays NaN), sentiment(), surprise_z() = surprise over the RMS of the
│   │                    #     same release's EARLIER surprises (>= 8) -- causal by construction
│   ├── sources.py       #   FOUR WINDOWS, one row shape (t, time_q, currency, title, impact,
│   │                    #     actual, forecast, previous, source). time_q = exact|official|typical|
│   │                    #     date|allday. FF FEED (nfs.faireconomy.media, this week only, exact
│   │                    #     times, no actual, no key; the WEBSITE is behind a Cloudflare bot check
│   │                    #     and is NOT scraped). ARCHIVE (Hugging Face scrape 2007..2025-04,
│   │                    #     research only): scraped in TEHRAN time with Iran's ABOLISHED DST still
│   │                    #     applied -> wall time re-read in true Asia/Tehran (claims back on 8:30);
│   │                    #     30% untimed rows (FF prints a time once per group) keep their correct
│   │                    #     DATE and get the official US time or the event's nearest timed release.
│   │                    #     JBLANKED: actuals, but every calendar endpoint needs PAID CREDITS (a free
│   │                    #     key gets 401); rows stored RAW, zone decided at each build from the feed,
│   │                    #     archive and official US times, a tie between zones that differ somewhere
│   │                    #     in the year refused (broker time NY+7 vs Athens); actuals put in FF's
│   │                    #     printed units. FRED (free key, API v1): US HEADLINE days from each
│   │                    #     series' FIRST PRINT (output_type=4) -- its release calendar carries
│   │                    #     revision days and a near-daily "FOMC Press Release" -- identical to the
│   │                    #     archive 2022-25. The FED'S OWN CALENDAR PAGE gives FOMC decisions
│   ├── calendar.py      #   NewsStore (atomic parquet + meta.json; the feed LOG keeps every changed
│   │                    #     observation + last_seen, so a moved/cancelled event drops out) and
│   │                    #     the MERGE: key = currency|title|home-day, each field from the most
│   │                    #     trusted source that has it; forecast = last feed observation BEFORE the
│   │                    #     release; ACTUAL = the agencies, then JBlanked, then the archive; an
│   │                    #     event no source rates on its day takes FF's LAST rating of the title
│   │                    #     (_rated_before -- else claims after Apr 2025 were level "none" and
│   │                    #     invisible); a FRED number posted on a weekend is tied back to its
│   │                    #     release (_align_official). load_events(...) rebuilds when stale
│   ├── official.py      #   US ACTUALS FROM THE AGENCIES -- permitted, free, official. 21 titles:
│   │                    #     CPI/core m/m+y/y, PPI/core, payrolls, unemployment, hourly earnings
│   │                    #     (live: the BLS API seconds after 8:30), retail/core, core PCE, spending,
│   │                    #     Advance/Prelim/Final GDP, claims, durables/core, JOLTS, Philly, Empire
│   │                    #     (live: FRED when it posts), the Fed's rate (live: its statement page).
│   │                    #     HISTORY reads each release AS PUBLISHED THAT DAY from FRED's vintages
│   │                    #     (payrolls Jul 2024 = 114K; today's revised data says 85K). Printed
│   │                    #     half-up in FF's units. 900 of 901 identical to the archive 2022-25 (the
│   │                    #     one: FF's "<0.25%"). GDP stages from FRED's RELEASE DAYS (an unchanged
│   │                    #     2nd estimate leaves no FRED revision). Two months on one day -> the
│   │                    #     later (2025 shutdown). A live number counts only if NEWER: a later
│   │                    #     month than the last published (BLS and FRED), and from FRED a new
│   │                    #     VINTAGE dated the release day (fred_posted). NEVER FRED's realtime_start:
│   │                    #     its default real-time period is today, so every value says "today" --
│   │                    #     on 14 Oct 2026 (BLS 503 at 8:30) that passed August's CPI off as
│   │                    #     September's, meaning reversed. Titles are asked in parallel.
│   │                    #     history() fetches 4 series at once; FRED's 120/min is kept by the
│   │                    #     thread-safe pacer in sources._fred, never by sleeping
│   ├── features.py      #   news_features (minutes to next / since last FROM THE BAR CLOSE, news_day,
│   │                    #     news_last_surprise_z from the first bar closing AFTER a release),
│   │                    #     news_blackout(before, after)
│   ├── headlines.py     #   THE FIRST WORD ON A RELEASE, from free squawk feeds: SOURCES
│   │                    #     financialjuice (RSS: 9/9 critical, 0-8 s, 99.1% up, longest outage
│   │                    #     7 min) / financialjuice_telegram (same desk, ~40 s later) /
│   │                    #     walterbloomberg (independent, 6/11, US+Europe only; out of
│   │                    #     DEFAULT_ORDER since 2 Dec 2026: from the server its page holds no
│   │                    #     headlines, 1 download in 15 had lines). parse_rss /
│   │                    #     parse_telegram (BYTES in; the probe imports them: one copy),
│   │                    #     RELEASE_WORDS + release_words + window() (from the critical report:
│   │                    #     30 s before to 10 min after, the BOJ 2 h; no rule = no headline),
│   │                    #     matching() ranks a printed 'Actual' first, then any number (on GDP
│   │                    #     day FJ led with PCE), clean() trims '$MACRO|FJ' and co.,
│   │                    #     headline_number() = the number after 'Actual' else the first ('Q3'
│   │                    #     is not one), agrees(actual, cur, title, lines) True/False/None
│   │                    #     over the lines about THAT title (_about: core / price / m/m / y/y
│   │                    #     cues), so payrolls are not checked against the jobless rate.
│   │                    #     fetch() RAISES on a failed or EMPTY page so the next source is asked
│   │                    #     BREAKING NEWS in TWO TIERS, breaking_tier(text) -> (1|2, rule): TOP
│   │                    #     (ordered departure / evacuation of US personnel, embassy closed,
│   │                    #     emergency central-bank move, intervention, war declared, nuclear test)
│   │                    #     goes at once; BREAKING (attacks on Gulf targets, missiles fired at /
│   │                    #     toward, Hormuz shut, de-escalation, tariffs, bank or exchange collapse)
│   │                    #     only with a SHARP MOVE from MOVE_BEFORE 10 min before to MOVE_AFTER 15
│   │                    #     after. Not: talk, ICYMI, printed results, a price "hit", Russia/Ukraine
│   │                    #     strikes (TOP about them still goes). sharp_moves(bars, floor) = THE one
│   │                    #     definition (headline_report.find_moves calls it), move_floor(symbol),
│   │                    #     same_story, STORY_GAP 1 h, BREAKING_PER_DAY 8. The fortnight replayed
│   │                    #     (19 Oct-2 Nov 2026): words 4.6/day, move 4.2/day, words+move 0.5/day
│   │                    #     foreign(currency, text) = the line names ANOTHER currency's country
│   │                    #     or central bank (COUNTRY) and not its own -- left out by matching(...,
│   │                    #     currency=) and agrees(): 6 Nov 2026 Canada's jobs report came with the
│   │                    #     US one and "Canadian Average Hourly Earnings" was quoted as the US
│   │                    #     number; "US" counts in capitals only. release_moves(starts, releases)
│   │                    #     = a move from 15 min before a release to 5 min after is ITS result
│   │                    #     (RELEASE_AFTER 15 min, MOVE_KNOWN 5): THE one rule for the replay and
│   │                    #     the live alert, which lacked it until 6 Nov (the jobs report's own
│   │                    #     move confirmed a tanker line). pick_lines(lines, currency, titles,
│   │                    #     least=3, most=5) = what a headline email quotes: ONE LINE PER RELEASE
│   │                    #     first (lead order, words + _about cues, each line once), then the next
│   │                    #     to `least`, in the order typed -- the first three by time on 6 Nov were
│   │                    #     the jobless rate, payrolls and YEARLY earnings
│   │                    #     THE ARCHIVE (6 Nov 2026): ARCHIVE_SCHEMA = the headline probe's own
│   │                    #     format (the probe imports it: one copy); archive(db, source, lines,
│   │                    #     seen, ms, status, error) keeps each line ONCE, a source's first good
│   │                    #     download as backlog=1, a row per download (failed ones too); never
│   │                    #     raises (None = not written). headline_report --db reads it as is
│   └── update.py        #   update_feed/_fred/_jb/update_all (each source in its own try),
│                        #     import_archive, backfill_jb. Keys: FRED_API_KEY, JBLANKED_API_KEY,
│                        #     BLS_API_KEY (optional). update_official = the agencies' history,
│                        #     incremental from the last HISTORY row (a live row must not make it
│                        #     skip what was missed offline), every 6 h only series the calendar
│                        #     shows a release for, all of them once a day; poll_official = live,
│                        #     45 s apart, BLS capped 20/day without its key, 25 s budget a poll.
│                        #     A failed source waits 30 min (the feed 5) instead of every minute
│                        #     GDP release days (from FRED's release CALENDAR) are read by the
│                        #     history only once OVER: on the day, "GDP as of that day" is the
│                        #     previous estimate -- 29 Oct 2026 stored Q2's final 2.2% as Q3's
│                        #     advance (3.4%) and mailed it. _drop_stale_gdp drops a stored stage
│                        #     whose quarter did not move on, so that day is read again
└── alerts/              # EMAIL ALERTS, LIVE (docs/ALERTS.md) — `python -m quant.alerts list | check |
    │                    #   test-email | tick | run | status`. WHAT to watch is alerts/alerts_config.py
    │                    #   (re-read every tick; a broken edit keeps the last good config). Every
    │                    #   alert has on=True/False; the file ships one alert of each kind, OFF,
    │                    #   with its measured ~N/day, so the user flips a switch rather than writes
    ├── config.py        #   load + VALIDATE the config: unknown market/tf/pattern/kind/SETTING refused
    │                    #     by name, OFF alerts validated too, names unique (a name IS the cursor
    │                    #     key), Dukascopy symbols checked against the library's 1,380 codes
    ├── feeds.py         #   CLOSED 5m bars straight from Binance REST / dukascopy_python; every
    │                    #     alert timeframe is resampled from them. Calls run in a pool with a
    │                    #     timeout, and a market whose last call still hangs gets no second one.
    │                    #     Binance answers a US / blocked server with HTTP 451: the feed then
    │                    #     tries data-api.binance.vision (same candles, 71/71 identical) and
    │                    #     remembers whichever host answered. base="1m": 1m bars, fetched only
    │                    #     for a market a 1m alert watches, into state/bars/<market>@1m.parquet
    │                    #     (config.base_of(tf): 1m from 1m, everything else from 5m as before)
    │                    #     session() = this thread's requests.Session, verified with ONE
    │                    #     certificate store per process: requests hands every NEW connection
    │                    #     the CA file and OpenSSL 3 takes ~4 s of CPU to parse it (~2 s on the
    │                    #     server) -- twice per Dukascopy fetch, as the library opens one per
    │                    #     page. That was a Dukascopy poll's 11-33 s ("publishes ~1 min late"
    │                    #     was this, not the data). Now ~0.25 s, ~0.02 s CPU; bad certificates
    │                    #     still refused; no cookies. dukascopy_python's `requests` is pointed
    │                    #     at it (_DukascopyRequests, which also sets the timeout it never had)
    │                    #     _guard_pages (29 Nov 2026): dukascopy_python 4.0.1 reads page[0][0] on every
    │                    #     page after the first, so an EMPTY later page raised IndexError and lost the
    │                    #     whole download (19 in 19 days on the server); inside dukascopy_bars it is
    │                    #     asked once more at once, then ends the download with every bar kept. A page
    │                    #     asked from the download's start cursor (the library's first, never
    │                    #     de-duplicated) and every page outside the feed pass through untouched
    ├── detectors.py     #   REGISTRY of 16 alert kinds, each a thin wrapper over a tested causal
    │                    #     indicator: candle · chart · trendline · sr_zone · fvg · ma_cross · rsi ·
    │                    #     rsi_divergence · macd · stochastic · supertrend · heikin_ashi ·
    │                    #     candle_run · big_candle · setup (any quant/scenarios entry, through
    │                    #     RuleStrategy's own once/reset logic; time_entry and mtf_trendline are
    │                    #     excluded). A kind DECLARES params {name: (default, meaning)} + example,
    │                    #     which drive validation and the catalogue. evaluate(frame, params, tf);
    │                    #     a hit may carry a `note` (a target, a level) shown in the email.
    │                    #     FORMED vs BREAK: chart / trendline take event= formed|break(out)|both
    │                    #     (fvg had formed|filled). A BREAK RULE for trendline + sr_zone --
    │                    #     closes / full / colour (+ confirm, trendlines) -- is `_sustained()`:
    │                    #     counted FROM THE FIRST CLOSE THROUGH against the level as it stood
    │                    #     there (a line extended along its slope, a zone flat), a close back ends
    │                    #     the break, fires ONCE on the completing candle. closes-only == the
    │                    #     research tl_close_n (tested); full/colour deliberately are NOT
    │                    #     tl_full_m/tl_dir_n, which count the break candle itself (full=2 fired
    │                    #     0.02/day on BTC 5m that way). A break names its line by WHEN IT FORMED,
    │                    #     since ids are numbered per window and would renumber between ticks
    │                    #     EARLY_BREAK = a COARSER timeframe's lines (line_tfs, fitted like the
    │                    #     trendline kind, last 505 complete coarse candles) closed through by a
    │                    #     candle of the alert's own finer tf: first such close, once per line.
    │                    #     The line counts from its publishing candle's CLOSE; _tf_x places a fine
    │                    #     close at x = j - 1 + fraction (x = j at coarse candle j's close, held
    │                    #     over weekends); a close at the coarse candle that broke it is that
    │                    #     candle's own alert. Detector.warmup_for(params, tf) = warm-up in the
    │                    #     alert's own candles (4h lines on 5m: 24,245), which history_days, judge
    │                    #     and show now ask instead of warmup_bars
    ├── catalogue.py     #   the menu built from the registries -> `list` and docs/ALERTS_CATALOGUE.md
    │                    #     (a test fails when the doc is stale: `list --write-docs`)
    ├── engine.py        #   tick(): fetch only markets with a bar DUE, judge only FINAL bars (closed
    │                    #     + settle_seconds, and data reaching the close or close_grace_minutes
    │                    #     of feed silence = a shut market), a CURSOR per (alert, market, tf),
    │                    #     first sight starts from NOW (no history mailed), and a cursor whose
    │                    #     alert is switched OFF is deleted so ON again also starts from now (a PC
    │                    #     that was OFF keeps its cursors: that gap IS caught up), late finds go to
    │                    #     "While offline", urgent = this tick, normal = digest, and any email
    │                    #     sweeps every pending event. Backoff on failed AND empty polls.
    │                    #     tf_bars() = UTC-aligned buckets, equal to resample_ohlcv (tested)
    │                    #     DELIVERY every_minutes=15 = ON A CLOCK: one email per boundary, at
    │                    #     the first tick >= boundary + settle, whatever is urgent; a timeframe
    │                    #     finer than the clock is FETCHED only at boundaries (due = ceil(close,
    │                    #     clock) + settle); the result poll runs before the single deliver so
    │                    #     results ride in that email. 0 = the old urgent + digest, byte-identical
    │                    #     priority="instant" SKIPS THE CLOCK: its feed is fetched at every close
    │                    #     of its tf and judged instant_settle_seconds (10) after it -- every alert
    │                    #     on that FEED is (cfg.instant(m, base); one fetch serves them all) -- and
    │                    #     the email goes that tick with whatever is pending; it does not spend
    │                    #     the boundary, goes BEFORE a news result poll (instant_only), and a late
    │                    #     find is not instant. Without a clock it is urgent. 36 of 36 candles
    │                    #     asked for 0-8 s after the close were final (23 Oct 2026). Trendline
    │                    #     breaks + early breaks are instant in alerts_config_trendlines.py:
    │                    #     ~22 of ~52 emails a day, the same total as before. Each tick's log
    │                    #     line ends with its duration (TickReport.seconds)
    │                    #     The store only ever fetched FORWARD: a longer warm-up now backfills the
    │                    #     older history ONCE (meta history_from:<feed>, so a young market is not
    │                    #     asked every tick). The chart kind's warm-up is 1,200 candles: at 400
    │                    #     the monitor's look found 19 of the 52 wedges/triangles the whole history
    │                    #     finds (7-21 Oct 2026); at 1,200 all 52. 4h patterns -> 285 days of 5m
    ├── store.py         #   SQLite WAL: cursors / events (id = hash, INSERT OR IGNORE, so a re-judged
    │                    #     bar can never mail twice) / outbox (written BEFORE sending, retried
    │                    #     with backoff) / meta; bars as parquet written tmp + os.replace
    ├── compose.py       #   one email: a section per category in config order, urgent rows first;
    │                    #     collapse_repeats = one row per (alert, market, tf, signal, window) with
    │                    #     "5 times, 10:01-10:13 UTC"; "News" placed after other CATEGORIES -> last
    │                    #     subject="tiers": tier() ranks every row 1 act now / 2 look soon / 3 record
    │                    #     (critical or high-USD news within the hour, 1h+ breaks/breakouts = 1)
    │                    #     and the subject leads with "🔴 P1 · <top row> · <next> · +N more
    ├── notify.py        #   SmtpNotifier (Gmail App Password from .env ALERT_SMTP_*), File/ListNotifier
    ├── push.py          #   DELIVERY push="ntfy": every email ALSO as a push notification (ntfy.sh,
    │                    #     free; Telegram is unreachable from Pakistan, ntfy answers). Sent when
    │                    #     the email is COMPOSED, before its pictures, and a failed push never
    │                    #     touches the email (engine._push). Title = subject without the prefix,
    │                    #     a line per signal (repeats counted), priority from the top row's tier
    │                    #     (P1 5 / P2 4 / P3 3), click = the top signal's TradingView link.
    │                    #     NTFY_TOPIC (a PASSWORD: anyone with it reads the alerts) / NTFY_SERVER /
    │                    #     NTFY_TOKEN from .env only; JSON posted to the server ROOT so the topic
    │                    #     is never in a URL, error or log; `test-push` never prints it. Through
    │                    #     feeds.session(). ntfy.sh: 250 messages/day; the config sends ~60
    ├── news.py          #   the NEWS block: week ahead, day ahead, reminders (60/15 critical, 15
    │                    #     high; any minutes up to 2880), results (the agencies for US, JBlanked
    │                    #     with credits for the rest: asked for 3 h, but one older than 60 min is
    │                    #     mailed only if THIS monitor was waiting for it, and a release no
    │                    #     source answers never holds up its group; the POLL runs after the
    │                    #     candle emails via TickReport.after, and its number goes that same
    │                    #     tick), moved/removed, stale calendar, and a note on
    │                    #     candle alerts near high news. Notices are rows in the SAME events
    │                    #     table (alert name "news", reserved), ids hashed from what they are
    │                    #     about; a reminder never goes after its release (overtaken ones are
    │                    #     stored status='skipped'); a digest outside its window is dropped (the
    │                    #     day window crosses midnight). LiveNews keeps alerts/state/news/:
    │                    #     refresh() = the feed, BEFORE the candle checks; background() = FRED,
    │                    #     the Fed's calendar, the agencies' history, AFTER the candle emails are
    │                    #     out (engine.tick), so a slow sweep never delays a candle alert.
    │                    #     FakeNews for tests. Emails without news are byte-identical
    │                    #     HEADLINE RESULTS (NEWS headlines=, 2 Nov 2026): every tick inside a
    │                    #     covered results-level release's window, AFTER the candle emails
    │                    #     (report.after, queued before the official poll), the sources are
    │                    #     asked in order -- the next only for releases the last could not
    │                    #     answer (failed / empty / no line yet) -- and the first 3 lines go
    │                    #     word for word, once (tf='headline', what='result'). The official
    │                    #     result is then status 'skipped' when agrees() for every title,
    │                    #     else sent saying why; an official one that went first leaves no
    │                    #     headline to send (re-checked at ask time). instant=True makes
    │                    #     reminders / results / critical moves priority 'instant' (no clock
    │                    #     wait). State.find_event(alert, market, tf, bar_time, what)
    │                    #     BREAKING NEWS (NEWS breaking=, 5 Nov 2026): every tick, after the candle
    │                    #     emails, the first source that answers (LiveNews caches ONE download
    │                    #     per source per tick: FinancialJuice 429s a second); new lines in a
    │                    #     tier, no older than BREAKING_LOOKBACK 15 min at first sight; TOP goes
    │                    #     at once, BREAKING waits (state news_breaking_waiting) for a sharp move
    │                    #     read off the monitor's OWN 1m candles (_recent_moves); one per story
    │                    #     an hour; past 8 a day recorded 'skipped'. tf='breaking', what=
    │                    #     'breaking', tier P1 in compose.tier. news_step hands it the times of
    │                    #     the calendar's timed medium+ releases (any currency): a move they
    │                    #     caused confirms nothing (H.release_moves). _groups orders a group by
    │                    #     level, then catalog.lead_rank, then as listed
    │                    #     HEADLINE ARCHIVE: every REAL download LiveNews.headlines makes (not
    │                    #     the tick's cached copy) goes to LiveNews.archive =
    │                    #     alerts/state/news/headlines.sqlite with its HTTP status and redacted
    │                    #     error; a failed write logs ONE warning a run and the alerts go on.
    │                    #     ~0.25 MB a day (FJ every minute; the backups only when asked)
    │                    #     A DROPPED CONNECTION (29 Nov 2026): a headline download whose kept connection
    │                    #     the far end had closed (RemoteDisconnected: 142 of FJ's 176 failures and all
    │                    #     66 of its Telegram copy's, 6-23 Nov) is asked once more at once, on a fresh
    │                    #     connection (log: `asked once more`); never after a timeout, ConnectTimeout
    │                    #     included (it is a ConnectionError too), so the next source is not kept waiting
    │                    #     THE RE-ASK (2 Dec 2026): when the MAIN headline source FAILED inside a release
    │                    #     window and no backup had the line, the backups (never the main source: FJ
    │                    #     refuses a 2nd download within a minute) are asked once more REASK_AFTER (30 s)
    │                    #     after the tick began, in the same tick: report.again -> tick() calls
    │                    #     news.again(at, now + REASK_LATEST, backups) (LiveNews sleeps, then forgets
    │                    #     only those sources' cached downloads; False past 45 s) and delivers at `at`,
    │                    #     instant events only on a clock. 25 Nov PCE + GDP: feed timed out 13:30:24,
    │                    #     Telegram empty -> 80 s; now ~50 s. Walter Bloomberg dropped from the config
    ├── show.py          #   `python -m quant.alerts show <ref>`: every email row carries a ref
    │                    #     (market.tf.CLOSEyyyymmddHHMM.alert-slug); show re-fetches the candles,
    │                    #     re-runs the alert on the window the monitor judged (on a clock, from
    │                    #     the quarter hour's first candle), and draws THE line / shape (the
    │                    #     chart `_formed` record now carries upper/lower/pivots for this) ->
    │                    #     reports/alerts/<ref>.html. Live: 4 of 4 refs re-ran to the same note.
    │                    #     Reads candles through the research cache (get_ohlcv; same provider,
    │                    #     bid side) and writes the HTML itself: quant.viz pulls in plotly-resampler
    │                    #     + Dash (11 s). A 4h ref went 132 s -> ~15 s; the process exits after
    ├── snapshot.py      #   DELIVERY charts=N: PNG pictures of the top N rows (ranked like the subject)
    │                    #     at the top of the email, as inline Content-ID attachments (Gmail drops
    │                    #     data: images). Drawn from show.build_chart's MARKS (lines/points in
    │                    #     candle-index space, shared with the browser chart) with matplotlib's OO
    │                    #     API -- no pyplot, lazily imported only when charts > 0, ≤400 candles,
    │                    #     bodies as one vlines collection (ax.bar was 4x slower). Budget per email
    │                    #     (chart_budget_seconds); a failure costs that picture only. Outbox keeps
    │                    #     them (images column, added by migration). N=3 from a 48 h test: rows
    │                    #     per email 1:37 2:13 3:1. ~0.1 s build + 0.3 s draw, +8 MB, ~40 KB
    └── runner.py        #   the minute loop, an OS file lock (one copy only), rotating log, status;
                         #     the lock file names its holder's pid, and a turned-away copy says so

experiments/             # INFERENCE layer — find best settings for an idea (SEPARATE from core)
├── base.py              #   Experiment (strategy_space + cfg_space, objective, run() -> results/)
├── level_bounce.py      # NOTEBOOK 24 (2026-11-11): a LIMIT ORDER AT A LEVEL on 1m, assuming the bounce
│                        #   (swing low/high, role reversal, 50/61.8% pullback, S/R zone, trendline,
│                        #   yesterday's low/high, from 5m or 15m), tight stop beyond it, 1.5-10R,
│                        #   structure filters any/with/early/late/counter, 4 ways to manage; BTC, gold,
│                        #   Nasdaq, EURUSD, USDJPY with Exness-like costs. One numba _sim per setting,
│                        #   _grid runs them in parallel (prange); nulls = the same orders at FAKE levels
│                        #   +-1.5 ATR and a metronome; reclaim / break / a cost cap outside the box.
│                        #   Verdict: the limit is adversely selected -- worse than random timing before
│                        #   costs on all 5 markets; exact swing points and yesterday's levels worse than
│                        #   a price 1.5 ATR away; tight stops pay ~1.1R in costs. Study(cfg) = every
│                        #   table and chart notebook 24 shows
├── early_break_study.py # (2026-11-12) the email alerts' EARLY BREAK as a trade: strict 1h/4h lines on 9
│                        #   markets 2021-26, the first 5m close through a live line vs the line's own
│                        #   candle close; race vs a drift placebo, a 2R trade (stop 0.5 ATR back through
│                        #   the line) vs a random-time metronome. 4h early +0.194R after costs (8/9
│                        #   markets) but +0.03 over the metronome in train: a lead, not an edge.
│                        #   events_for() == EarlyBreakDetector exactly (tested on real USDJPY);
│                        #   base_min=1 gives the same early breaks on 1m closes (break_retest uses it);
│                        #   F= takes the line candles ready made, late_at="last" the line candle's last
│                        #   base candle as its close (both default to the old rule; htf_break_study).
│                        #   ITS METRONOME DREW ENTRIES BEFORE THE BREAK TOO, which trade a direction not
│                        #   yet shown and are flattered (+0.21R vs -0.10R after, on 20 years of 4h lines)
├── break_retest.py      # NOTEBOOK 25 (2026-11-16): a 5m/15m/1h/4h line breaks on a 1m close; the order
│                        #   waits at the STOP the breakout trade would have had (s0) and trades only if
│                        #   price comes back: retest (buy there, the user's rule) / reclaim (a 1m close
│                        #   back over s0) / fade / immediate (the breakout itself). 5 markets, 2,949
│                        #   breaks, 24 filters, a same-clock-time placebo in 3 copies the real set's size.
│                        #   FILL RULES: what a 1m candle that fills (or hits both) counts as -- 3 = MT5's
│                        #   "1 minute OHLC" path (the tables), 0 certain only, 1 / 2 best / worst. The
│                        #   rule loses after costs everywhere; the 1h breakout itself is the lead (+0.21R,
│                        #   t 1.55). `--reuse` re-runs from the saved breaks in ~2 min
├── htf_break_study.py   # (2026-11-22) DAILY / WEEKLY lines broken early (1h / 4h closes) + 4h lines on 1h
│                        #   closes, gold + 11 pairs 2005-26 and BTC 2017-26 (hourly; data/<pair>_1h/ per
│                        #   year). The early-break study's lines and trade, plus: an open past the stop
│                        #   fills AT THE OPEN, swap nights at 17:00 NY, and the placebo drawn AFTER the
│                        #   break only (`before_*` = the old, flattered half). Daily worked 2005-15 and
│                        #   not since; weekly ~1 break a year; the 4h early break +0.10R over 20 years
│                        #   (16/22 years, 11/12 markets, -0.10R for a random later entry). weekly() =
│                        #   weeks from Sunday 22:00 UTC (BTC Monday): a 10080-minute resample anchors
│                        #   on Thursdays
├── round_numbers_study.py # (2026-11-22) ROUND NUMBERS reached after months (the user: gold 3,500 on
│                        #   20 Nov 2026, BTC 60,000 in Feb 2026; "a margin of 10/20ish dollars", quick
│                        #   returns). Gold 50-1000, BTC 1k-10k, FX 0.005-0.10 / JPY 0.5-10, against the
│                        #   same grids moved 3/8 and 5/8 of a step (3,462.5 / 3,537.5 for 3,500). A
│                        #   quick bounce trade (within 0.15 DATR, stop 0.15 beyond, target 0.3, 24 h) on
│                        #   5m 2021-26 and 1h 2005-26 (every candle file read from data/, nothing
│                        #   fetched); where swings end; a take-profit race. Nothing in general (survivors
│                        #   at chance). On gold a fresh round number is where a move PAUSES (50-57% vs
│                        #   37-39%), but the trade breaks even after costs. Never place the order AT the
│                        #   number. As a TP a fresh one is reached LESS often (47.6% vs 55.0%).
│                        #   example() = one level and its fakes on a given day. events_for / trades_for /
│                        #   tp_races take steps= / split= / cost= for other markets (defaults unchanged)
├── round_numbers_more.py # (2026-11-23) ROUND NUMBERS, MORE WAYS (the user: "find more creative ways to
│                        #   make it work on different commodities"). 14 commodities, hourly Dukascopy
│                        #   candles in data/<name>_1h/ (`python -m experiments.round_numbers_more fetch`;
│                        #   oil, copper, gas from 2010-12, silver 2014, softs 2017, platinum and palladium
│                        #   only from 2021). round_steps = {0.5,1,5,10} x each power of ten the prices span.
│                        #   GOLD IN 7 OTHER CURRENCIES is the placebo (convert: XAU/USD / or x the pair, the
│                        #   high and low at the pair's mid price, clamped to the body). Five measurements:
│                        #   the first study's bounce, order-at-the-level and TP race; the CLOSE THROUGH
│                        #   trade; the RUN PAST (_run: with the move from the touch); breakout trades
│                        #   tagged by a fresh level ahead (ahead / tag_frame: SKIP or CUT). Commodity
│                        #   bounce: no (43.8 vs 43.0%). Gold's pause is DOLLAR-specific: the 7 currencies
│                        #   show nothing. Price runs 0.15 DATR PAST a touched round number more often:
│                        #   14/14 commodities, 7/7 5m markets, placebo 3/7. But trading it pays only on
│                        #   gold 5m (+0.03R), so it says where NOT to put a stop. No breakout filter
│                        #   (+0.12R, se 0.10). MIN_RISK drops gap fills with a near-zero risk (soybeans,
│                        #   -132R from costs)
├── round_numbers_1m.py  # (2026-11-23) the RUN PAST trade (round_numbers_more's, unchanged) on 1m GOLD,
│                        #   Jul 2024 - Nov 2026, where the candle that fills the order no longer decides
│                        #   it (the user: "yes run the 1m gold test"). _run_read reads the fill candle
│                        #   FIVE ways: break_retest's fill rules 3 path (MT5 1m OHLC; the headline) / 1
│                        #   best / 2 worst / 0 certain only, and 4 = the earlier studies' own (tested: 4
│                        #   IS round_numbers_more._run; 0-3 ARE break_retest's fade on gap-free candles).
│                        #   Also the same dates on 5m (the 1m candles added up: identical), the 5m years
│                        #   before (2021-08 .. 2024-06), gold in euros / yen on the same minutes, and
│                        #   BTC / EURUSD / USDJPY / Nasdaq on 1m. On 1m the reading decides 0-2% of the
│                        #   trades (5m up to 13%). Round beats made-up by +0.09R under every reading (9 of
│                        #   10 quarters; the years before the same); after costs +0.09R a trade on 1m (1:1
│                        #   +0.14-0.18). EURUSD the same; BTC, USDJPY, Nasdaq not; the currencies
│                        #   +0.03-0.04 (se 0.05). The months the idea came from: a LEAD, not an edge
│                        #   THE OLD YEARS (`... old`; `... quality` = the data check): Dukascopy 1m gold
│                        #   in data/xauusd_1m_old (NOT data/xauusd_1m: break_retest and level_bounce load
│                        #   gold there from May 2024, so May-Jun 2024 in it would change them). Rules,
│                        #   data check and six pass/fail tests committed BEFORE the run (4fd3a1b). The
│                        #   check keeps 2006 - Jun 2024 (2003-05 thin: 48/60/80% of a week's candles).
│                        #   PASS AS A TRADE: 74.7% vs 67.4% (1,543 / 5,344), +0.11R over made-up (t 5.8),
│                        #   19 of 19 years; +0.08R after costs (+0.05 worst), > 0 every year; the never-
│                        #   seen 2006 - Jul 2021 alone 16 of 16. THIN: $0.41/oz of extra slippage erases
│                        #   it. Bigger round numbers more; levels unseen 90+ days NOTHING
├── round_numbers_ticks.py # (2026-11-23) THE REAL FILLS of that trade's stop orders, 2024-26: Dukascopy
│                        #   ticks (bid+ask) for every hour a touch needs, data/xauusd_ticks/YYYYmmddHH
│                        #   .parquet (1,267 h, 324 MB; `... fetch`). Rules committed BEFORE measuring
│                        #   (b7ce0ec, ba2e079): the trigger as MT5 makes it (a sell stop on the bid, a
│                        #   buy stop on the ask), SLIP = how much worse that tick is than the 1m study's
│                        #   fill (a gap not charged twice), the spread there. check_hours(): an hour
│                        #   counts only if its bid ticks give every 1m candle's high AND low (the
│                        #   library ends QUIETLY on an empty page; 1,262 of 1,267 whole). DUKASCOPY
│                        #   REFUSES ~1/4 OF PARALLEL REQUESTS (the library then dies on str > float):
│                        #   fetch 4, then 2, then 1 at a time. SURVIVES: +0.063R a trade with a $0.20
│                        #   spread + the slip, +0.030 on Dukascopy's own $0.61 spread; made-up -0.02 /
│                        #   -0.06. Round fills no worse (slip $0.29 at both, median jump $0.07)
├── round_numbers_capped.py # (2026-12-01) A CAPPED ORDER on the same touches and ticks: PLAIN, SKIP c
│                        #   (fill only if the trigger tick is <= c past the level) and LIMIT c (else a
│                        #   limit c past it, filled on a pullback before the target, within the tick
│                        #   window; exit walked on ticks, then 1m candles). Rules BEFORE (1afddee).
│                        #   ADOPT SKIP $0.50: round +0.086R a trade (262/293) vs +0.063, speed 1.73x;
│                        #   the removed far fills were worse even before costs; LIMIT (waiting) is
│                        #   worse, LIMIT $0 = MT5's stop-limit = no gain. SKIP $0.10 +0.147R, not fixed
│                        #   before (a lead). Engine check: 99.8% of plain trades agree with the 1m study
├── round_numbers_breadth.py # (2026-12-01) THE GOLD RUN-PAST TRADE ON 9 MORE 1m MARKETS (Dukascopy,
│                        #   downloaded for it: data/<x>_1m; EUR/USD 2012-24 in data/eurusd_1m_old) + the
│                        #   1:1 target. Years from the candles alone (quality(): coverage vs the market's
│                        #   own 2025 week, agreement within 0.01% of the price, spikes) -> WINDOWS. Rules
│                        #   BEFORE (9fa20bb). PASS (real) in EURUSD 2013-24 (+0.083, t 4.6), USDCAD,
│                        #   AUDUSD; AS A TRADE in none (a pair's cost is 0.04-0.06R of the stop, gold's
│                        #   0.01R); GBPUSD, WTI, silver, copper, US500, platinum FAIL. Target not judged
├── round_numbers_speed.py # (2026-12-01) FASTER GOLD TRADE (rules b958985): _walk = the 1m trade with one
│                        #   or TWO targets along the candle path (one target EQUALS round_numbers_1m's,
│                        #   tested on real gold); returns t_in/t_out. Exits chosen on 2006-15: T30 not
│                        #   adopted (slower 2024-26), S50 (half at 0.15, rest to 0.5, stop to entry) a
│                        #   lead; active-market filter slower; EUR/USD x2 (0.3/0.6 DATR) +0.032R adopted
│                        #   but no help in the challenge (passes faster only by passing less often)
├── prop_sizing.py       # (2026-12-01) fixed vs ROOM sizing (f x balance above the floor; prop_firm._phase
│                        #   room=, default 0 unchanged). Rules 9c9df24. Room NOT adopted (it stalls, not
│                        #   fails); fixed 2.5% = today's shortest wait (~9 months to funded with restarts)
├── prop_firms_2026.py   # (2026-12-01) THE TOP 5 FIRMS' CHALLENGES (FTMO, FundedNext, The5ers, FundingPips,
│                        #   Alpha Capital; rules as their sites stated them 1 Dec 2026) as prop_firm
│                        #   templates, through the gold capped trade. Fastest with a high pass rate:
│                        #   FundingPips 1-Step FLEX (12% target, 12% max, 3% daily, 0 days): 94-99% in
│                        #   5-7 months (2020-24 starts); classic 2-steps 11-13 months at 1.5%
├── prop_factory.py      # (2026-12-01) THE CHALLENGE FACTORY (rules d54eb9e): $100K challenges every weekday,
│                        #   gold capped trade at rc, funded at rf paid 80% monthly up to 24 months
│                        #   (_funded_life = prop_firm._funded_pay with payouts by month), fees/refunds by
│                        #   firm; placebo = made-up levels. Worth running in every era (FLEX 2%/1%: 99%
│                        #   pass, +$14.4K a challenge 2020-24; placebo +$755): the EDGE pays, not the
│                        #   structure. Same-week accounts pass/fail together; firm caps bound the scale.
│                        #   Time of day NOT adopted (New York touches weakest in all three periods)
├── prop_instant.py      # (2026-12-02) INSTANT FUNDING (rules ba7b83e): GFT Instant GOAT / Premium / HERO
│                        #   ($100K) and FundedNext Stellar Instant ($20K, its maximum) with their own rules,
│                        #   numba _life: daily limit from the 5 PM New York balance, a limit trailing
│                        #   INTRADAY EQUITY (each trade's best open profit, trades()'s mfe, from its 1m
│                        #   candles), open-loss limits, 0.5% profitable days, 15% consistency, 14-day
│                        #   cycles, GFT's reset after a payout vs FundedNext's limit carried (3% kept
│                        #   above it), 3% processing fee, refund at the 4th payout, GFT's first two
│                        #   payouts capped at 6% (added after the run, named). No instant program beats
│                        #   the FLEX route: per $100K bought 2020-24, 24 months: FLEX 1.5% $532 a month,
│                        #   GOAT 1.25% $252 (72% lost within a year), Premium $239, FundedNext $15.
│                        #   bench_rows() puts a challenge route's payouts on the same clock
├── prop_firms_bots.py   # (2026-12-02) WHICH FIRM FOR A BOT (rules ed31a7c): 13 programs (Blue Guardian x4, The
│                        #   Trading Pit x2, Audacity, FTMO, FundedNext x2, FXIFY x2, FundingPips FLEX) with
│                        #   their own rules read 2 Dec 2026: challenge via prop_firm._phase, then _funded
│                        #   (numba): static or carried-trailing limit (3% kept above it), payout cycles, cap,
│                        #   profitable/traded days, consistency, open-loss limit, refund at payout k. Bot +
│                        #   VPS best = Audacity ($439 a month per $100K, 2020-24) < FLEX at home ($605)
├── round_numbers_lab.py # (2026-12-02) NOTEBOOK 26's object: Lab(cfg) runs the gold trade on 1m (both 1m
│                        #   folders, START..END) at real and made-up levels with the config's settings;
│                        #   .summary .equity .by .table .chart .challenge; compare(cfg) = one row per COMPARE
│                        #   arm. ORDERS "daily" = ONCE-A-DAY PENDING ORDERS (_daily, numba; rule 6ba4ec0):
│                        #   real (beats made-up in 2006-15, 2016-24, 2024-26) but 10-50x slower: 3-4 trades a
│                        #   month, $0.49 plain fills; FLEX at 1.25% takes years. A program watching all day
│                        #   is needed (home machine for FundingPips / GFT, a VPS at FTMO / FundedNext)
│                        #   THE CHART (3 Dec 2026): chart_settings(cfg) = §8 with CHART_DEFAULTS for the
│                        #   switches (ONLY_PRICE_AND_TRADES, TRADES, MAX_CANDLES 6000, CHART_PATTERNS):
│                        #   only-price-and-trades turns every layer off (nothing computed); a layer list
│                        #   without the chart TF gets it added (MarketView computes it anyway; OPEN_WITH
│                        #   shows it) instead of refusing; .figure() ends with lod_candles. 20 days of 5m:
│                        #   16 s all layers (lines 3.7 s, FVGs 2.1, zones 0.9, news 1.5 alone), 0.8 s
│                        #   price + trades; 90 days 5m / 2 years 1h price + trades ~2 s
├── prop_pathways.py     # (2026-12-03) NOTEBOOK 27: the prop-firm routes for the gold trade, best first --
│                        #   one row per program at the risk its study chose on 2006-15 (bots: the verdict's;
│                        #   instant: prop_instant.verdict's), for accounts bought in ERA, filtered by where
│                        #   the program may run (home / server), TOP rows. Reads experiments/results/
│                        #   prop_firm/*.csv (RERUN = both studies again). Nothing new: a view of 2 studies
├── round_numbers_eth.py # (2026-12-02) the gold trade on Binance ETH 5m 2019-26 (rules ba7b83e): the run
│                        #   past is REAL (+0.117R over made-up, t 4.7, 7 of 8 years) but NOT a trade on 5m
│                        #   (worst reading -0.067R; the reading decides ~10% of ETH's trades, gold's
│                        #   1.4%). ETH 1m would settle it
├── long_bias.py         # (2026-12-01) A WEEK AHEAD: the trend over the last L weeks (4 = the Money Flow
│                        #   Map's monthly view, 52 = classic momentum) and a news surprise score per
│                        #   currency (medium+ surprises signed for the currency, halving every 4 weeks;
│                        #   base - quote, minus the dollar's for dollar-priced markets) as the side of a
│                        #   weekly equal-risk trade on 17 markets (hourly 2005-26; weeks from Sunday
│                        #   22:00 UTC). Rules BEFORE (9d5b08b): NW t >= 2, both halves (2016), beat 95%
│                        #   of placebos (signals moved 52+ weeks). ALL THREE FAIL (t 0.43 / 0.87 / 0.62;
│                        #   nothing since 2016). The 1-week trend REVERSES (t -2.21); the 12-week news
│                        #   score t 2.29 is a lead (reported, not judged). No filter for the gold trade
├── news_effects.py      # (2026-11-30) NEWS AND THE MARKETS, NEWS AND OUR STRATEGIES (the user: "how
│                        #   well the correlation of news has been on different strategies and
│                        #   commodities and news severity"). 27 markets on 5m 2019-26 (gold, 14
│                        #   commodities, 10 pairs, BTC, the Nasdaq), Forex Factory's archive 2019 -
│                        #   2025-04 + the official US releases 2022-26 + gold 2007-18. A SIZE: the
│                        #   move after a release from the last close before it vs the median at the
│                        #   same LOCAL clock time on QUIET days (no medium+ release within 2 h: the
│                        #   first rule counted low ones and left 8:30 New York no quiet day, fixed in
│                        #   7c9ae4b, first run kept). B SIGN: the lead release's surprise z signed for
│                        #   the market (+ base currency, - quote). C TRADE: follow the surprise / the
│                        #   first 5 min, in 5 min after, 2x cost, vs a quiet-day placebo. D: the saved
│                        #   trades of the round-number / trendline / bounce studies tagged by news
│                        #   before and during, filters F1-F3 vs their placebo. Critical news: FX 3-4.6x
│                        #   normal, the Nasdaq 3.1, gold 2.9, BTC 2.3, oil 1.5, gas/softs ~1; oil and
│                        #   gas on their OWN reports (2.1x / 4.6x). The surprise says which way for
│                        #   gold (0.50 on high), silver, every pair, the Nasdaq; not oil, gas, softs.
│                        #   0 of 624 news-trade cells pass: over in 5 min. News known at entry
│                        #   changes the round-number trade by -0.005R: no filter. "DURING" FROM THE
│                        #   REAL EXIT IS A LOOKAHEAD on the result. strategy_trades(window) is the
│                        #   loader of every saved trade set, with `side` (the run past's side +1 is a
│                        #   SHORT); filter_table(filters=) judges any filter dict
├── news_technicals.py   # (2026-12-03) NEWS + TECHNICALS (survey: docs/NEWS_TECHNICALS.md; rules 6eea07a,
│                        #   BEFORE any measurement). T1 = every technical alert the live config sends
│                        #   (strict breaks 1m-4h, early breaks, wedge/triangle breakouts; settings held
│                        #   equal to alerts_config_trendlines.py by a test) replayed on gold/USDJPY/BTC
│                        #   2019-26 (39,949), tagged AFTER/BEFORE high+ news, QUIET, and SAME/OPPOSITE
│                        #   the surprise; RACE = 1 ATR each way; against the same alerts at the same NY
│                        #   clock on quiet days (expectation()), a release-moment bootstrap
│                        #   (cluster_boot), the clock metronome and a NEWS METRONOME (the same race after
│                        #   other surprises). _walk = ONE numba walker for every trade (MT5 candle path,
│                        #   an open past a level fills there, OCO entries). T2 = the STRADDLE on gold's
│                        #   real ticks (_tick_trade: a buy on the ask, a sell on the bid, the stop from the
│                        #   next tick); T3 = the first 5/15-min candle's break vs quiet days. RESULT: not
│                        #   better after news; 1m breaks in the hour BEFORE news win 4-6 points less
│                        #   (LEAD, 0 in 2025-26); tandem 1m ~60% vs ~48% (p 0.08, lead); straddle FAIL
│                        #   on real fills (1m candles at the level said +0.27R: an illusion); T3 FAIL.
│                        #   THE SAME-CLOCK QUIET MATCH leaves 15m+ / early 15m-4h / patterns untestable
│                        #   `t1-market NAME` / `t1-shuffled SEED` run one market / rule 1's seed apart
├── news_technicals_live.py # the read-only forward check on the server's SENT alerts: `copy` there
│                        #   (SQLite backup API, the monitor keeps running), `score --db FILE` here
│                        #   (fetches 1m, tags with data/news, scores as T1). Never opens it writable
├── money_flow_test.py   # (2026-11-30) THE MONEY FLOW MAP'S IDEA (the user's app, Desktop/Talal/Money Flow
│                        #   Map) as a bias and a filter: its z (1H = the last hour over the robust RMS of
│                        #   the same New York hour +-30 min on 20 comparable days; TODAY = since the 17:00
│                        #   roll vs the same clock) and its risk score rebuilt on 5m 2019-26 (S&P 500,
│                        #   Nasdaq, T-bond, VIX from 2022-10, dollar index, BTC, ETH, gold; credit and
│                        #   the stablecoin share left out, renormalised as the app does) -- robust_rms and
│                        #   risk_composite PROVED EQUAL to the app's own functions (tests import them when
│                        #   the app is on this PC). A flow does NOT continue: the last hour gives a little
│                        #   back (-0.02..-0.07, gold/BTC/EURUSD), too small to fade after costs; the risk
│                        #   score leans nowhere; as a filter 7 of 42 cells pass (~6 by chance) and it
│                        #   hurts the gold round-number trade. THE PRE-REGISTERED WITHIN-DAY NULL WAS
│                        #   BIASED for these cumulative scores (all 40 cells "reversed"): other_day_null /
│                        #   judge_clean / `... clean` shuffle across days at the same hour (added after
│                        #   the run, named). Lead: trendline breaks only WITH the day's move (5 of 6 sets)
├── prop_firm.py         # (2026-11-30) THE BEST PROP-FIRM STRATEGY: the saved trades of the gold round-number
│                        #   run past (RN; +SLIP = the tick study's $0.29), the 4h early break (TL) and both
│                        #   (COMBO), each vs its placebo, through TWO_STEP (+10/+5%, 5% daily from the
│                        #   day's start, Prague day, 10% total, 4 days) and ONE_STEP (+10%, 3% daily, 6%
│                        #   trailing) challenges from every Monday, no limit and 30 days, then a funded
│                        #   year at 80% monthly; risk 0.25-2% a trade; no trade that could touch a limit
│                        #   at 1.1x the open stops; an account that cannot fit a trade above its floor is
│                        #   FAILED (else it waits as "undecided"); a payout is not a day's loss. In numba.
│                        #   BEST (pre-registered): RN at 1.5%, TWO_STEP no limit: 94% pass, 15.5 months,
│                        #   +11.1% of the account an attempt (placebo +0.3); with the slip 1%: 72%, 39
│                        #   months, +5.7%. 30 DAYS A PHASE: nothing passes (<= 7.4%)
├── fvg_magnet.py        # (2026-11-12) do OLD unfilled 4h/1D FVGs pull price back? The race to the gap's
│                        #   CE vs a MIRROR level the same distance on the other side (+ a drift placebo:
│                        #   the same race at random nearby times), 1:2/1:1/2:1 trades, fill depth vs a
│                        #   made-up band, and US releases as the catalyst. No pull: 0.47-0.50. Daily
│                        #   candles start 22:00 UTC outside BTC. load_5m() serves 9 markets' 5m
├── dukascopy_1m.py      #   1m Dukascopy candles, one parquet per month (data/<name>_1m/), resumable,
│                        #   a timeout per month: `python -m experiments.dukascopy_1m EUR/USD
│                        #   data/eurusd_1m 2024-07 2026-10` (~7 s a month); with a 5th argument `1h`,
│                        #   HOURLY candles one parquet per YEAR (`... EUR/USD data/eurusd_1h 2005 2026 1h`)
├── nq_open_reversion.py # JJ SIMON'S "FAIR PRICING THEORY" (a 2026 podcast; summary in SESSION_NOTES):
│                        #   NY-open reversion on Nasdaq 100 1m (Dukascopy E_NQ-100, one parquet per
│                        #   month in data/nas100_1m/, downloaded with a per-month timeout). 9:30 ET
│                        #   open = fair; displacement / break-of-structure entries toward it 9:30-11:00;
│                        #   static 25/38 pts SCALED to price (the video is Jul-Aug 2026 at ~30k);
│                        #   3 losses ends the session; NQ costs 0.725 pt. Nulls: metronome TOWARD
│                        #   and AWAY. Verdict: no reversion bias (away beats toward), his entries =
│                        #   the metronome, -0.08R/trade, negative every year. tests/test_nq_open_
│                        #   reversion.py checks the rules on hand-built candles, no lookahead at
│                        #   EVERY cut (four fixed cuts missed a swing counted one candle early)
├── nq_news_reversion.py # HIS "A+" SETUP: on 8:30 ET red-folder days (quant.news) revert to the 8:29
│                        #   close, entries 8:31-10:59, everything else the open test's (shares its
│                        #   simulate()). Nulls: metronome toward/away, QUIET days. Two scopes:
│                        #   "complete" (every red release, to the archive's end 2025-04) -0.091R,
│                        #   -0.035R before costs, news days no better than quiet ones; "official"
│                        #   (FRED + Fed releases, 2022Q1-2026Q3) -0.069R, entries below the
│                        #   metronome; outsiders (|surprise z| >= 1.5) worse in both
├── headline_probe.py    # A 7-DAY TEST OF FREE HEADLINE SOURCES before any is wired into the alerts
│                        #   (its RSS / Telegram readers now live in quant/news/headlines.py)
│                        #   (2026-10-22): FinancialJuice RSS + its Telegram channel, @WalterBloomberg,
│                        #   investingLive RSS, four Google News searches (Forex Factory's headlines
│                        #   arrive that way -- its site is Cloudflare-guarded and not scraped), the
│                        #   Fed, State Dept press + travel advisories, the White House (Treasury
│                        #   refuses scripts). Telegram is read from the PUBLIC page t.me/s/<channel>:
│                        #   each message carries Telegram's own time, so no login and no blur from
│                        #   polling. Its own SQLite under experiments/results/ -- never the alerts
│                        #   state; conditional GETs; backoff to 15 min; stops 7 days after its FIRST
│                        #   start. Parsers take BYTES (the Fed's feed has a BOM and no charset). A
│                        #   date with no time (travel.state.gov) is None, not midnight.
│                        #   Server: scripts/install_headline_probe.sh (MemoryMax 250M -- it peaks ~130 MB -- CPUQuota 10%)
├── headline_report.py   # what the probe recorded, per source: SPEED (lag behind the first source on
│                        #   (RELEASE_WORDS / release_words / the window: quant/news/headlines.py)
│                        #   every story 2+ sources carried -- stories = >= 3 shared words AND >= half
│                        #   the shorter title, within 45 min), COVERAGE (sharp 1m moves -- 5-min
│                        #   return >= floor and 6x the day's median -- and which sources had a
│                        #   matching headline -15/+20 min) AGAINST CHANCE: the same matching on
│                        #   random moments, the move's own day (the within-day shuffle) and 1-3 h
│                        #   either side (keeps the hour: moves and headlines crowd the US session),
│                        #   500 draws, p per source; CREDIT only beating BOTH at p < 0.05 -- Google
│                        #   News "covered" ~100% by luck. Moves are found on ALL the fetched candles
│                        #   (a day before the test): cutting them first hid the first 4 hours' moves.
│                        #   NOISE (draft keyword rules a day),
│                        #   RELIABILITY (ok %, longest silence, printed vs seen). Two clocks: PRINTED
│                        #   (the source's) and SEEN (ours); a printed time > 30 min before we saw it
│                        #   is not trusted. Plain-text tables (no tabulate on the server)
│                        #   CRITICAL RELEASES lead the report (`--critical` = only them): per
│                        #   critical release (quant.news level, same currency + minute = one), each
│                        #   source's first headline in its words (RELEASE_WORDS) from -30 s to
│                        #   +10 min (the BOJ +2 h: no set time) -- SECONDS by both clocks, and to the
│                        #   first one carrying a number -- beside our result email (alerts.db
│                        #   read-only), the calendar's actual/forecast, Gold/USDJPY/BTC 1/5/15/60m
│                        #   moves vs the same minute on the other days, and CHANCE = the same words
│                        #   in the same window on the other days. The calendar is built in a COPY
│                        #   of the monitor's store (alerts/state/news), never written
├── telegram_check.py    # FREE TELEGRAM CHANNELS judged on news that ALREADY happened: t.me/s/<name>
│                        #   pages back with ?before=<oldest id> (a photo-only post still counts for
│                        #   paging), 429 waited out, 1 s between pages. Per channel: posts a day,
│                        #   how many the draft rules flag; per event (the calendar's critical
│                        #   releases + UNSCHEDULED, e.g. 21 Oct's Gulf ordered departure with a
│                        #   -90 min window) the first post in seconds by Telegram's clock, against
│                        #   CHANCE and FinancialJuice RSS from the test. CANDIDATES beyond the two
│                        #   in the test are unverified names: the run says which exist, and prints
│                        #   each channel's own title + subscribers (DB News TradFi from r/Daytrading
│                        #   is only guessed: db_news, dbnewstradfi, db_tradfi, tier10k). SERVER only
├── breaking_news_check.py # BREAKING NEWS that is NOT on the calendar, three ways replayed on the
│                        #   12 recorded days (FinancialJuice's Telegram posts from telegram_check)
│                        #   BEFORE any is wired in: WORDS = the strict BREAKING list
│                        #   (quant/news/headlines.py), MOVE = a sharp move on Gold/USDJPY/BTC
│                        #   (headline_report.find_moves; sent once KNOWN, 5 min in), WORDS + MOVE =
│                        #   both within -15/+10 min. A move from 5 min before its window opens to
│                        #   15 min after a scheduled medium+ release is that release's result, left
│                        #   out. Per way: alerts a day, each one, the 21 Oct Gulf story caught or
│                        #   not; HOW BIG A MOVE = alerts a day at 1-3x the floor, alone or with a
│                        #   second market within 5 min. 4 Nov 2026 live: the loose draft list
│                        #   flagged 3 of 100 lines (none critical), the strict one 0; sharp moves
│                        #   at 1x the floor: 15 a day, none at 1.5x. SERVER (the posts live there)
│                        #   The fortnight (2,880 posts): words 4.6/day, move 4.2/day (missed the Gulf
│                        #   story at 1.5x), words+move 0.5/day -> the two tiers; `live` = exactly
│                        #   what the alert sends (LIVE list printed)
├── instrument_scan.py   # NB21'S STRATEGY ON OTHER MARKETS (notebook 22): BTC, gold, WTI, EURUSD,
│                        #   GBPUSD, USDJPY, EURJPY, GBPJPY, each with its own costs, 19 quarters.
│                        #   Four runs: as set / zero cost / plain exits / METRONOME (hourly, same EMA
│                        #   side). Promising = positive in both halves AND entries beat the
│                        #   metronome in both; ~n/16 markets pass by luck. Only USDJPY passed, and
│                        #   it did NOT replicate on EURJPY/GBPJPY. frames_from_5m() resamples every
│                        #   timeframe from 5m (exact, proved on BTC); lab_for() charts one market
├── regime_study.py      # WHEN DOES NB21'S STRATEGY WORK? 16 market conditions at every entry
│                        #   (vol, shock, efficiency, chop, RSI, momentum, 1h/4h bias, stretch,
│                        #   stop width, session...), train -> forward, p < 0.05 in BOTH halves.
│                        #   0 of 15 predict win/loss or which exit helps; a model of all of them
│                        #   is AUC 0.48 forward. The one lever is stop width in PRICE terms --
│                        #   costs, not the market. Ranking trades by R was an artifact (it ranks
│                        #   losers by stop width); rank by win/loss and zero-cost R
├── evaluate.py          # EVALUATE ANY STRATEGY FILE: the strategy as set, at zero cost, and every
│                        #   arm of its COMPARE, per quarter over TRAIN + FORWARD (~1 min for 19).
│                        #   .baseline() / .by_quarter() / .arms() / .verdict(): train picks, forward
│                        #   judges, rank_corr says whether the ranking survived, t and fwd_trim3
│                        #   guard against noise and one-trade results. Arms of RETRADE_KEYS only
│                        #   re-trade the quarter's lab; an arm that changes nothing is skipped.
│                        #   An arm that changes the trade count by >20% is judged PER TRADE
│                        #   (dR/trade, t/trade): trading less of a losing strategy lowers its
│                        #   total loss whatever is removed -- "1h only" scored t 2.79 on total R
│                        #   with the same R per trade.
│                        #   Owns quarters/quarter_window/window_cfg/frames_4h_from_1h, which
│                        #   exit_rules_search imports (it reproduced its results exactly after)
├── sr_zone_search.py     # WHICH S/R SETTINGS GIVE LEVELS PRICE RESPECTS, per timeframe. 288
│                        #   settings x 5m/15m/1h/4h x BTC's 9 windows, selected on 2022H1-2024H1 and
│                        #   reported on 2024H2-2026H1. A TEST is price returning to a live zone after
│                        #   moving 1 ATR away; HOLD if it closes 1 ATR back on the approach side
│                        #   first. Read against TWO nulls: shuffled bars (the mandated one) and the
│                        #   SAME zones shifted 1-3 ATR. Verdict: beats shuffle robustly on 5m (67
│                        #   survivors vs 0.55, rank corr +0.81) but NOT the shift null -- a nearby
│                        #   price holds as well, so zones mark AREAS and the exact line carries no
│                        #   information. Hence SR_TUNED is a CLARITY dial chosen by lines on screen
│                        #   (tight 2-4 / normal 4-8 / loose 8-16); --picks-only re-selects from the
│                        #   saved results. See docs/WHAT_WORKS.md
├── level_age_study.py    # do OLD levels hold better? Every S/R and FVG test tagged with the
│                        #   level's age in days, each bucket read against the shift null, train vs
│                        #   forward. No: old and young both sit at ~0 vs a level moved 1-3 ATR, and
│                        #   old cells flip sign between halves. 94% of FVG first returns come within
│                        #   a day. So FVG_MAX_AGE_BARS / ZONE_LOOKBACK are CLARITY settings -- and
│                        #   neither was measured before this (500 = a scan-speed bound, 2000 = a
│                        #   workaround for the legacy eviction bug)
├── fvg_veto_search.py    # does an unfilled FVG behind a break say skip it? 24 settings x 6
│                        #   windows, scored by R PER TRADE (a veto only removes trades, so total
│                        #   R falls even when it does nothing) with the top winner trimmed, and
│                        #   the chance baseline printed. Answer: 0 clear all 6, 4 clear >=4 where
│                        #   chance predicts 8.2. Below chance -- see docs/WHAT_WORKS.md
├── exit_rules_search.py  # the two optional exits on notebook 21's EXACT settings: 19 quarters
│                        #   2022Q1-2026Q3, 26 pre-registered arms, train/forward. None beats noise
│                        #   (max t 1.31; train->forward rank corr -0.50 -- the best on train were
│                        #   the worst forward). And the strategy itself: 1,194 trades, -0.157R
│                        #   per trade after costs, +0.08R at zero cost. See docs/WHAT_WORKS.md
├── trendline_wait_search.py  # how many candles to wait before trading a break, PER TIMEFRAME:
│                        #   6 windows over 5.5 months, scored by WINDOWS POSITIVE not total R,
│                        #   with the chance baseline printed beside it
├── ema_mtf.py · session_timing.py · exit_design.py   # worked examples (each with a description)
└── README.md
scenarios/presets/       # tuned, named, versioned scenario configs (JSON; git-tracked, reloadable)
notebooks/               # 27_prop_firm_pathways + nb27_config.py (2026-12-03) = the PROP-FIRM ROUTES table
                         #   (experiments/prop_pathways.py): FLEX at home $605/month per $100K (2020-24),
                         #   Audacity on a server $439 ...; ERA / RUNS_ON / TOP / SHOW_INSTANT / RERUN
                         # 26_gold_round_numbers + nb26_config.py (2026-12-02) = THE GOLD ROUND-NUMBER TRADE to
                         #   study and improve (the user asked for it): summary vs made-up levels, total R,
                         #   by year/hour/level, the latest trades, any trade on its 1m chart (lab.chart(i)),
                         #   the challenge at RISK, COMPARE arms (speed vs as set). ORDERS = "bot" (every
                         #   touch) | "daily" (pending orders once a day: real but 10-50x slower).
                         #   LAST CELL: lab.figure(CFG) -> open_in_browser = the MARKET VIEW's chart
                         #   (MarketView built from the lab's own 1m candles resampled to every
                         #   timeframe -- nothing fetched) + the trades (chart_trades: the backtest
                         #   columns pattern_figure draws) + the round levels; §8 of nb26_config.py
                         #   experiments/round_numbers_lab.py; the bot's trades EQUAL the 1m study's (tested)
                         #   §8 SWITCHES (3 Dec 2026, appended): ONLY_PRICE_AND_TRADES / TRADES /
                         #   CHART_PATTERNS / MAX_CANDLES -- optional (defaults in the lab), so a stale
                         #   editor tab cannot break the chart
                         # 25_break_retest + nb25_config.py (2026-11-16) = "enter only at the breakout's
                         #   stop" on 1m (experiments/break_retest.py); tables only, RERUN = False reads
                         #   the saved grids (the config's costs count only with RERUN = True)
                         # 24_level_bounce + nb24_config.py (2026-11-11) = the level-bounce scalping idea on
                         #   1m across 5 markets (experiments/level_bounce.py); RERUN = False reads the
                         #   saved grid. Asked for as a notebook by the user, so a notebook, not a
                         #   strategy file: it trades limit orders, which the lab's engine does not
                         # 23_break_confirmation_news + nb23_config.py (2026-10-18) = notebook 21's
                         #   settings value for value (generated FROM nb21_config, two S/R values
                         #   differ on purpose) + news, CHART_PATTERNS / CANDLE_PATTERNS, period levels,
                         #   sessions, and S/R as role-coloured BANDS retired after ~1h beyond
                         #   ({"5m": 12, "15m": 4, "1h": 2, "4h": 2}). Measured on nb21's own window:
                         #   its 5m layer drew 63 zones, 16 live at a time, nearly all already broken.
                         #   TRENDLINE fit="strict", line_tol_atr=0.3 since 2026-10-18 (the user asked
                         #   for clean lines), so its trades differ from 21's: 8 on the window, not 19
                         # market_view.ipynb + market_view_config.py (2026-10-15) = the latest 2 days of
                         #   any instrument on 1m (BTC, ETH, NASDAQ = Dukascopy E_NQ-100, SP500, DOW,
                         #   GOLD, SILVER, OIL, USDJPY, EURUSD, GBPUSD), trendlines / S/R / FVGs from
                         #   1m 5m 15m 1h 4h, the news strip, NO strategy; quant/research/market_view
                         # 22_other_markets + nb22_config.py (2026-10-01) = notebook 21's strategy on
                         #   gold, WTI, EURUSD, GBPUSD, USDJPY beside BTC. nb22_config reads nb21's
                         #   settings FRESH each run (BASE = "nb21_config.py") and states only the
                         #   markets and their costs; the scan is experiments/instrument_scan.py
                         # START HERE (2026-09-27): lab.ipynb + lab_config.py look at a strategy on a
                         #   window; evaluate.ipynb + evaluate_config.py judge it over 19 quarters;
                         #   strategies/<name>.py hold WHAT is traded (tl_break_confirm.py = nb21's
                         #   settings value for value, + a `no confirmation` arm). A new idea is a
                         #   toggle + a COMPARE arm in a strategy file, never a new notebook. See
                         #   docs/NOTEBOOK_GUIDE.md "Start here". Everything below is the history.
                         # nb18_config.py = notebook 18's SETTINGS, owned by the user. The
                         #   notebook is regenerated from a script; the script used to hardcode
                         #   every value, so adding one setting silently re-imposed the others
                         #   (47b252d changed TF/LINE_TFS/WARMUP_START unasked). The notebook now
                         #   READS settings and states none — tests/test_notebook_config.py fails
                         #   if any assignment creeps back into a cell. NEVER regenerate that file.
                         #   A setting APPENDED there is invisible to an editor tab the user
                         #   already had open — saving that stale buffer writes the old tail
                         #   back, which is how EMAS_ON vanished and the notebook died on a
                         #   NameError. So cell 2 carries SETTING_DEFAULTS: a setting the
                         #   config predates falls back and prints the line to paste in.
                         # backups/2026-09-27_pre_sr_tuning/ = every config as it stood before
                         #   the S/R study, with a README on restoring the old zones (which
                         #   needs no file: SR_SENSITIVITY = None is byte-identical to them,
                         #   proved against the pre-change code in a git worktree)
                         # 21_break_confirmation + nb21_config.py = a 1h trendline break must
                         #   be CONFIRMED by a later candle before it is traded, and the setup
                         #   is CANCELLED if price closes back over rs. It STARTED as 20's
                         #   settings with one rule on; the config is now the user's own, and
                         #   test_notebook_21_config_has_what_the_lab_reads checks only that every
                         #   setting the lab reads is present -- never a value. Its config is the
                         #   SHORT kind: 124 lines to 20's 333, because a settings file is a
                         #   control panel and the rules are documented beside the code
                         #   S/R: SR_SENSITIVITY = "normal" replaces the four explicit S/R
                         #   values, because an explicit value WINS over the tuned table.
                         #   nb18-20 still state them, so they keep their left/right/cluster/
                         #   min_touches and take only break_bars + anchoring from the table
                         #   RE-ARRANGED 2026-09-27 (backup in backups/2026-09-27_pre_nb21_
                         #   restructure/): §1 market §2 entry §3 exit + the two exit strategies
                         #   as tagged blocks §4 money §5 A/B §6 gaps §7 S/R §8 chart. EXIT_LABELS
                         #   writes each trade's tag on its exit marker
                         #   EXITS: six optional exit strategies, each a USE_ toggle with its own
                         #   tag (target move, FVG exit, target decay, stop steps, stop-by-time,
                         #   hard close; hours per LINE timeframe), plus TRADE_TFS. Which are on
                         #   is the user's choice -- no test pins them. COMPARE = the A/B arms the
                         #   notebook tabulates with run_arms
                         # 20_rewind + nb20_config.py = notebook 19's chart plus the REWIND
                         #   tool. The config is a verified COPY of 19's (a test fails if any
                         #   value drifts) plus REWIND and AS_OF, so the point-in-time view is
                         #   the only difference between them. Notebook 19 is untouched.
                         # 19_fvg_viewer + nb19_config.py = FAIR VALUE GAPS from several
                         #   timeframes on one chart, plus a COPY of notebook 18's sim with the
                         #   FVG veto added and a with/without comparison. SEVEN code cells and
                         #   36 lines -- all wiring is quant/research/fvg_lab.py, and the tests
                         #   cap it there (no cell may define a function; 9 cells / 60 lines).
                         #   A copy rather than a change to 18, so nothing already works can
                         #   regress; the trading
                         #   settings are identical, which makes the veto the only difference.
                         #   FVG_VETO_TFS excludes the chart's own timeframe by DEFAULT: 5m
                         #   produces ~2,000 gaps with ~96 live at once, so including it makes
                         #   the veto a constant (it blocked all 8 trades)
                         # 18_trendline_trading_sim = TRADES multi-timeframe trendline breaks on
                         #   1m (entry rule, previous-high/low stop, BE@1R + 3R target), with the
                         #   trades on the chart and the cost floor measured on them
                         # 17_multi_timeframe_patterns = ONE chart, patterns from SEVERAL
                         #   timeframes (tf_frames=); the window_holds diagnostic says up front
                         #   whether a timeframe's shapes can even fit on screen
                         # 16_trendline_research = reads experiments/trendline_settings_search
                         #   (144 settings x 3 TFs x 2 instruments x 9 windows, 4 stages)
                         # 15_tuned_pattern_viewer = all 22 chart patterns at their CALIBRATED
                         #   per-pattern settings (quant.indicators.TUNED_SPECS) + trendlines, one toggle each
                         # 14_pattern_viewer = chart-pattern SHAPES + S/R zones, toggled from the legend
                         # 01_research_cycle · 02_inference_experiments · 03_ema_cross_study (Q1-Q9)
                         #   · 04_trend_runner_leverage · 05_simple_1m_ema_breakout ·
                         #   06_ema_breakout_candles · 07_rule_builder · 08_sr_zones_view ·
                         #   09_squeeze_momentum · 10_scenario_lab (versioned setups + annotated chart)
exness/fair_value_gaps.py         # the research FVG (quant/indicators/fvg.py) ported to INDIE, the
                                  #   language of the Exness web terminal's code editor: paste, Save,
                                  #   Add to chart. Same rules value for value (3rd candle's close,
                                  #   ATR size/displacement gates, touch/ce/full, max age), defaults =
                                  #   nb23_config's. A gap is created and judged ONLY on a closed
                                  #   candle (is_closed_bar: every history bar + the live candle's final
                                  #   update) -- Indie rolls state back on every tick of the live candle,
                                  #   so anything done mid-candle would flicker. ALL STATE IS IN Var:
                                  #   Exness re-runs a candle even AFTER it closed when its value is
                                  #   corrected, rolling the chart back; plain lists did not roll back
                                  #   and later erased a box the chart had removed ("cannot erase: this
                                  #   drawing was removed because the candle value changed"). Every
                                  #   draw/erase acts on a box read from a Var. EXNESS REFUSES MORE THAN
                                  #   100 DRAWING CHANGES PER UPDATE: open boxes reach `reach` candles
                                  #   ahead and are redrawn only when the live candle nears their edge
                                  #   (redrawing all of them on the last bar broke the limit), and each
                                  #   update makes at most 90 changes, erasures first, the rest flagged
                                  #   for the next candle -- the DRAWING waits, never the gap logic. Chart's own timeframe only
                                  #   (the user's choice). EXNESS RUNS AN OLDER INDIE than TakeProfit's
                                  #   docs: its TimeFrame has to_minutes but NOT to_seconds (compile
                                  #   error, Oct 2026) -- check the docs' Changelog before using anything
                                  #   new. tests/test_exness_fvg.py runs it on a stand-in `indie` that
                                  #   offers only what Exness has, and requires add_fvgs' exact gaps
exness/trendlines.py              # the STRICT TRENDLINES behind the email alerts (add_trendlines,
                                  #   fit="strict") ported to Indie the same way, the chart's own
                                  #   timeframe. Settings "auto" = the alerts' own values: 1m chart ->
                                  #   STRICT_1M (touch 0.4, wick 0.3, max distance 20, prefer newer,
                                  #   hold 1, span 1/3), any other -> 5m-4h (0.3/0.15/8/off/0/0.5);
                                  #   "custom" exposes them. EXACT, not close: the ATR is computed in
                                  #   the script as pandas' ewm does it (alpha 1/14 rewritten as
                                  #   1/(1+com), the update skipped when w == tr), and the closest-fit
                                  #   tie-break sums deviations in NUMPY'S ORDER (left to right below 8
                                  #   values, 8 running totals from 8) -- a plain sum changes the last
                                  #   bit and so, on a tie, which line wins. The clear-check's tolerance
                                  #   reads the line's two ENDS (a line's largest |price| is at one;
                                  #   rounding keeps slope x candle + intercept in order), halving its
                                  #   cost. Lines are fitted and judged only on closed candles; a live
                                  #   line reaches `reach` candles ahead and is redrawn when the candle
                                  #   nears its tip; broken lines stay dimmed, dropped ones grey dotted
                                  #   (max_kept). A signature string ("i,i,i,") names a retired line
                                  #   (Indie has no sets or tuples-as-keys)
                                  #   tests/test_exness_trendlines.py: the same line price, breaks and
                                  #   drawn lines as add_trendlines on 5 real-candle cases + 48 custom
                                  #   settings (checked once; 1 kept as a case), the ATR and swings on
                                  #   every candle, the exact-threshold swing, numpy's summing order,
                                  #   the support-above-resistance drop set up by hand (~1 candle in
                                  #   156,000: none in 46,000 under six settings), and a candle run
                                  #   twice / corrected to undo a break leaving EXACTLY the straight
                                  #   run's state and chart -- 30 rules mutation-checked, two equivalent
                                  #   (the 90-change budget can never bind; a plain-list live segment is
                                  #   rebuilt on a rerun anyway). LOOK-BACK, learnt on Exness 30 Oct
                                  #   ("Series offset=510 is out of size=506"): a series grows only
                                  #   while the chart LOADS, so a live read deeper than any while
                                  #   loading fails. The fitter now reads its OWN last 2,000 candles
                                  #   (_remember / _t_ago, synced to trendlines_mtf); deepest needed on
                                  #   six long histories: 769. Both stand-ins raise that error. What it
                                  #   cannot test: Exness's time limit (1.3-2.4M candle checks per
                                  #   14-18k candles, 2-4 s in CPython on the stand-in)
exness/probe_lines.py             # (2026-11-12) how far back can Exness draw a line? On the live candle: rows
                                  #   of test lines 100..2,500 candles back and from the first candle, drawn
                                  #   forwards (green) and backwards (blue), tags at both ends; `deep` reads
                                  #   3,000 candles back while loading, in case the limit is the series length.
                                  #   ANSWERED 15 Nov 2026 (BTC 1m): 100-750 drawn, 1,000 / 1,500 / first
                                  #   not, green and blue alike, deep read no help. Draws at each candle
                                  #   CLOSE (the first version drew per tick: Exness wiped them, flashing)
exness/probe_timeframes.py        # PASTE FIRST: reports whether Exness lets an indicator read other
                                  #   timeframes (calc_on with a CLASS SecContext, Var, param_ref, 16
                                  #   returned values, LabelAbs/LabelRel -- every construct the three
                                  #   multi-timeframe files use), how much history each gets, "seen
                                  #   early" (must be 0), "live: forming", round-UTC alignment; ALL GOOD
                                  #   or PROBLEM. Exness's Indie is 5.13-5.18 by evidence (Rectangle +
                                  #   line_style accepted = 5.13; the "cannot erase" error 5.19 removed)
                                  #   RAN ON EXNESS 27 Oct 2026 (US Tech 100 1m): all constructs work;
                                  #   ~1,000 candles of EACH timeframe (4h = 228 days) though the chart
                                  #   held 1.2 days; round UTC; and THE SEAM: when a chart goes live,
                                  #   each timeframe's forming candle has been computed AS IF CLOSED and
                                  #   is handed over -- 1 early view per timeframe, refused by the guard.
                                  #   v2 splits early views history/live and counts candles computed
                                  #   twice. Every SecContext now runs _once() first: a copy of its
                                  #   state from before the latest candle, restored if that candle comes
                                  #   again -- exact whether Indie rolls it back or computes it on top
                                  #   (probe v2 on a 1h chart: REDONE, twice 0; history early views 0).
                                  #   ORDER at a shared close is undocumented: a state at its own close
                                  #   counts only if its close == the chart's close at that instant,
                                  #   else a chart candle later (every context returns its close)
exness/trendlines_mtf.py          # chart TF + 5m/15m/1h/4h trendlines on one chart + EARLY marks. GENERATED
                                  #   in part: the fitter methods are trendlines.py's, copied verbatim
                                  #   into a `Lines(SecContext)` (drawing calls removed); each timeframe's
                                  #   Lines returns 18 values per closed candle. THE SAFETY RULE all three
                                  #   multi-timeframe files share: a context computes on CLOSED candles
                                  #   only, and the chart takes a state only if tj + M <= its own close --
                                  #   so a terminal that merges early or shows forming candles changes
                                  #   nothing (tested with three harsh stand-in terminals). A line is drawn
                                  #   at P(j) = (open_j + M - chart_secs, y(j)): at every chart candle the
                                  #   price its close is judged against. x between closes = the alerts'
                                  #   _tf_x (held across a shut market); the bucket is found from tj, not
                                  #   UTC, so any candle alignment works. EARLY = the alerts' early-break
                                  #   rule, CAUSAL: live from the born candle's close until the close of
                                  #   the candle that broke it OR DROPPED it (the detector's hindsight
                                  #   `until` for a dropped line is opens[e]+M; live it is e+1's close,
                                  #   which is what the monitor does). Width 1 = the chart's own, 2 = every
                                  #   higher TF's live line -- the widths Exness has DRAWN: a 15m line 3
                                  #   wide never showed on a 1m chart while its tag did (11 Nov 2026; every
                                  #   1-wide line matched the stand-in). test_exness_indie_rules holds every
                                  #   file to widths 1-2. Tags `1h R`. Width 2 did NOT bring the 15m line
                                  #   back: it was the one line starting far back (~1,700 candles, at
                                  #   the chart's first); every drawn one started within ~270. So a line
                                  #   is drawn from at most `back` candles ago, ON the line
                                  #   (_remember_x keeps each timeframe's coordinate per chart candle).
                                  #   probe_lines.py on BTC 1m (15 Nov 2026): drawn from 750 back, NOT
                                  #   from 1,000+, either direction, deep read or not -> back = 750
                                  #   1 Nov 2026, "Execution timed out" on ETHUSD 1m: Lines._once copied
                                  #   its state before EVERY candle (an item-by-item loop since list()
                                  #   went) -- now only before the LAST one (is_last_bar; _k_t says which
                                  #   candle the copy belongs to). Stand-in, 2,000 1m + 1,000 of each
                                  #   timeframe: 1.0-2.1 s -> 0.5-0.7 s with five timeframes. A line
                                  #   starting before the chart's first candle is drawn from it (_t0s/
                                  #   _x0, on the line): a 15m tag showed and its line did not
                                  #   A timeframe UNTICKED does no work (Lines reads show_* by param_ref
                                  #   and returns NaNs): unticking lightens it; before, it only hid lines
                                  #   11 Nov 2026, "Execution timed out" on BTC 15m: _tf() mapped a slot
                                  #   BELOW the chart to the chart's own timeframe (and one EQUAL to it
                                  #   stayed), so on 15m the chart's lines were fitted 3x, on 1h 4x, never
                                  #   drawn. Such slots are now PARKED on '1D' (proven on Exness by
                                  #   bias.py) -- one small context; from a daily chart up they stay on the
                                  #   chart's own. Stand-in BTC 15m: 2.0 -> 1.0 s at 6,000 candles.
                                  #   structure.py had the same _tf(); same fix
exness/structure.py               # HH/HL/LH/LL labels, chart TF + 5m/15m/1h/4h (add_zigzag_structure, swing
                                  #   3.5 like the trendlines): label on the CONFIRMING candle, drawn at the
                                  #   chart candle that made the higher timeframe's extreme (the last of
                                  #   equal ones, as the zigzag's >=). Labels on ONE candle STACK: the
                                  #   first 0.8 ATR out, each next 1.4 ATR beyond the outermost, in the
                                  #   larger ATR of the two (_loff/_lunit) -- they used to pile up
exness/bias.py                    # the add_bias panel, 1m 5m 15m 1h 4h 1D, top-LEFT LabelRel rows (no
                                  #   Table: 5.17); pandas' span EMA bit for bit (alpha = 1/(1+(n-1)/2));
                                  #   below-chart timeframes only with try_lower (Indie 5.14). Exness draws
                                  #   a label to the RIGHT of its point whatever the anchor: at the right
                                  #   edge only '1m', '5m' showed (1 Nov 2026); Panel from the top/left
exness/levels.py                  # previous D/W/M high-low (period_levels: last period WITH candles, no
                                  #   partial source; UTC / NY / 17:00-NY FX day) + Sydney/Tokyo/London/NY
                                  #   session highs-lows in each market's OWN clock, carried on dotted to
                                  #   the next open. DST written out by hand (Indie has no tz library):
                                  #   US 2nd Sun Mar 07:00 UTC-1st Sun Nov 06:00, UK last Sun Mar/Oct 01:00
                                  #   UTC, Sydney 1st Sun Oct-1st Sun Apr (Sat 16:00 UTC), held to zoneinfo
                                  #   hourly 2024-2028. Only GREEN/RED/BLUE/NAVY/YELLOW are named colours
                                  #   anywhere new (proven to exist); everything else is rgba()
                                  # EVERY exness/*.py is held by tests/test_exness_indie_rules.py to
                                  #   what COMPILED on Exness (FVG, trendlines, the probe): no list()
                                  #   ("class `list` does not have a public constructor", 1 Nov 2026 --
                                  #   copy with an append loop), no variable read outside the BLOCK
                                  #   that made it (Indie scoping; levels.py had one), Indie's types by
                                  #   mypy on tests/indie_stubs/. Add a construct only once it compiled
scripts/sync_exness_fitter.py     # copies exness/trendlines.py's FITTER into trendlines_mtf.py's Lines
                                  #   context (Indie cannot import between files). Run after changing
                                  #   the fitter; test_exness_trendlines_mtf fails while they differ
scripts/fetch_gold_dukascopy.py   # resumable true-spot XAUUSD fetch (1m/5m/15m/1h/4h)
scripts/install_alerts_task.ps1   # the USER runs it: registers the `quant-alerts` scheduled task
                                  #   (at logon + every 5 min as a watchdog; -Uninstall removes it)
scripts/install_news_task.ps1     # the `quant-news` scheduled task (INSTALLED 2026-10-15): `quant.news
                                  #   update --log data/news/update.log` at logon + every 6 h,
                                  #   StartWhenAvailable. Forecasts exist only in the week's feed, so a
                                  #   week nothing fetched is lost; on the cloud the monitor logs the
                                  #   feed and `quant.news import-log` merges it (NewsStore.import_feed_log)
scripts/install_headline_probe.sh # the headline probe as its own systemd service beside quant-alerts
scripts/install_alerts_linux.sh   # the same on a Linux SERVER (docs/ALERTS_CLOUD.md = Google Cloud's
                                  #   free e2-micro, step by step; Oracle's sign-up refused the user's
                                  #   card from Pakistan): .venv from requirements-alerts.txt,
                                  #   a systemd service (boot + Restart=always 30 s), --uninstall.
                                  #   Refuses to run as root or without ALERT_SMTP_PASSWORD in .env.
                                  #   Syntax-checked only: no systemd on the dev PC
requirements-alerts.txt           # ONLY what quant.alerts imports (measured by running every kind):
                                  #   numpy pandas numba pyarrow scipy requests dukascopy-python
                                  #   python-dotenv + matplotlib (the email pictures), pinned; proved
                                  #   in a clean Python 3.12 venv (the Ubuntu 24.04 python) by
                                  #   test_alerts.py + test_alerts_news.py passing there (195, the two
                                  #   `show` tests skip: plotly is the PC's browser chart)
alerts/alerts_config.py           # THE ALERTS CONFIG, the user's: markets, groups, categories,
                                  #   alerts, delivery. alerts/state/ is git-ignored
alerts/alerts_config_trendlines.py  # a READY-TO-SWITCH copy (the user's spec, 2026-10-20): NO candle
                                  #   alerts; strict trendlines formed + broken on 5m 15m 1h 4h, and on
                                  #   1m as their own alerts with STRICT_1M = touch 0.4 / wick 0.3 ATR /
                                  #   max_distance 20 / prefer_newer / hold=1 (a break needs two closes
                                  #   in a row and a close back keeps the line: closes=2 LOST both of the
                                  #   user's Gold lines, since the fitter retires a line at its first
                                  #   close through) (2026-10-21: the Gold 1m support that broke at
                                  #   18:48 before a 34-point drop was never drawn at 0.3/0.15, and was
                                  #   dropped at 18:03 at 8 ATR, a 6.5-point rally on a 0.8-point ATR);
                                  #   wedges/triangles formed 15m-4h (1m/5m written, OFF: ~40/day);
                                  #   EARLY BREAKS: 15m-4h lines on 5m closes, 5m lines on 1m closes
                                  #   (22 Oct: USDJPY's 1h support, 5m close below at 03:05, its 1h
                                  #   alert at 04:02); high news reminders 1440/720/360/120/60/30/15
                                  #   min; every_minutes 5 + collapse_repeats; CATEGORIES patterns,
                                  #   trendlines, News last. 2026-10-24: span=1/3 on the 1m lines (the
                                  #   BTC 24 Oct support, tests/data/btc_1m_2026-10-24.csv) and medium
                                  #   releases reminded 15 min ahead (USD only is covered at medium:
                                  #   the 23 Oct 13:45 flash PMIs broke a Gold line a minute later)
                                  #   2026-10-26: push="ntfy" -- every email also pops up (phone + PC)
                                  #   2026-11-02: headlines=(financialjuice, its Telegram, Walter
                                  #   Bloomberg) + instant=True (the user: "a back source as well if
                                  #   something fails. and news alert should be instant")
                                  #   2026-11-05: breaking=(financialjuice, its Telegram) -- critical
                                  #   news NOT on the calendar (the user had expected it already)
                                  #   The monitor reads only alerts_config.py; `--config` previews it
tests/data/                       # committed fixtures: gold_1m_2026-10-21.csv (the 1m line above),
                                  #   usdjpy_5m_2026-10-22.csv (the 1h support of the early break),
                                  #   financialjuice_2026-11-06.tsv (FinancialJuice's REAL lines of the
                                  #   6 Nov jobs report with Canada's beside it, read back from the
                                  #   server's headline archive)
examples/gold_ema_demo.py · tests/ (54 files; real-candle fixtures in tests/data/) · docs/ · data/ (cache, git-ignored)
```

### Scenario framework (`quant/scenarios`) — versioned, composable setups

A scenario run = **`Scenario`** (entry logic) × **`StopMethod`** × **`TPMethod`** ×
**`SecondaryMethod`** (optional post-entry rule) × **params**, each piece named + **versioned**
(`name@version`) and registered, bundled into a **`Preset`** (JSON under `scenarios/presets/`) that
reproduces the exact backtest on any symbol/TF. Reuses the engine + `RuleStrategy`/conditions + S/R
zones + the EMA-gradient indicator. `run_pieces(df, scen, stop, tp, secondary=…, params=…, cfg=…)` or
`run(preset)` → `ScenarioRun` (`.result/.trades/.stats/.df/.params`); draw it with
`quant.viz.scenario_figure(run)`. Signal-based TPs (`next_zone`, `opposite_candle`, `back_above_ema`)
use `Signals.exit_short`; cfg-based TPs (rr/trailing/partials) use existing `BacktestConfig`. Only the
**secondary** needed an engine change (per-trade `o_armed` + in-profit gate — see §5); it is
flag-guarded, so runs without a secondary stay byte-identical. Each piece `prepare()`s what it needs
(e.g. `next_zone` adds S/R zones if the scenario didn't), so any combination is runnable.

**Level B** (the level whose break triggers the entry) is exposed as a `break_level` column, latched
at the first break of each episode — an S/R support steps down the moment price closes through it, so
the live value stops naming the level that broke. `scenario_figure` draws it per trade (amber dashed,
own legend group). `break_mode` = `close_below` (default) | `full_below`.

True absolute multi-zone partials (`zone_partials`) would need a per-trade TP-ref kernel branch
(mirror of the `sl_ref_short_col` path) — deferred, not yet built.

## 5. The engine (`quant/engine`) — capabilities

`BacktestConfig` (every field documented in its docstring — do `help(BacktestConfig)`):

- **Stop loss** (`sl_mode`): `none` | `entry_pct` | `price_abs` | `ref_col` (structure level from a
  column, e.g. `sl_ref_long_col="swing_last_low"`, with `sl_buffer_pct`, `sl_max_ref_risk_pct`,
  fallback). **Trailing** (`trail_mode` `pct`/`price_abs`, ratchets on high-water mark).
- **Take profit**: `take_profits=(TakeProfit(mode, value, close_pct, move_stop_mode, move_stop_value), …)`
  laddered/partial; or convenience `tp_mode`/`tp_value`. Modes: `entry_pct`|`price_abs`|`rr`.
  **TP prices are FIXED at entry** (rr uses the original stop distance) — intentional, documented.
- **Sizing** (`sizing_mode`): `cash` | `risk_pct_equity` (compounds) | `risk_amount` | `lots`.
- **Costs (Exness-style):** `spread` = fixed bid/ask WIDTH in price units (buy at ask, sell at bid;
  cost = spread × qty = spread × contract_size × lots — scales with volume automatically),
  `commission_per_lot` (per side), `fee_bps` (% per side), `slippage_bps`.
- **Leverage/margin (opt-in `margin_enabled`):** `leverage`, `contract_size` (gold=100 oz/lot),
  used/free margin, free-margin gate on entry, **stop-out liquidation** at `stop_out_level`% margin
  level (close reason `margin_call`). Non-margin path uses `allow_leverage`/`max_notional_pct` cap.
- **Fills:** `max_open_trades` (multi-position), `allow_short`, `intrabar_priority`
  (`stop_first`/`take_profit_first`), force-close at end.
- **Per-rule ("leg") exits + stops:** `Signals` may carry `entry_leg_*`/`exit_legs_*` (2-D
  [n_legs, n]) and `stop_specs` (per-leg); the kernel tags each trade with the rule that opened it
  (`o_leg`) and closes it on THAT rule's exit and (if set) THAT rule's stop method. `n_legs==1` +
  `per_leg_stops==0` take the original code paths — byte-identical (golden tests pass), no per-bar
  overhead. Populated automatically by `RuleStrategy` only when rules use different exits/stops.
- **Secondary ("alt") exit — per-trade armed state:** `Signals` may carry `exit_arm_*` / `exit_alt_*`
  (+ `alt_replace_tp`). `exit_arm_*` arms an OPEN trade on any bar **after its own entry bar** (the
  kernel tracks `o_armed` per trade; arming runs before entries open, so a trade can neither arm on
  its entry bar nor inherit arming from before it existed). Once armed, `exit_alt_*` closes it **only
  while it is in profit** (measured at the exit fill). `alt_replace_tp` additionally drops the TP
  ladder for armed trades; the stop/trailing are never affected. Expresses "since THIS trade opened",
  which a global signal array cannot. With no `exit_alt_*` the whole branch is skipped —
  byte-identical (golden tests pass).
- **Take-profit levels may close 0%** and still move the stop (`TakeProfit(mode, value, close_pct=0,
  move_stop_mode='breakeven')`) — that is how a plain "go to breakeven at 1R" is expressed. Such a
  level books no fill; levels that DO close something are unchanged (golden parity).
- **Time stop (`max_bars_in_trade`)**: close any trade still open N bars after entry, at that bar's
  close. Checked AFTER stop/TP and exit signals, so a trade closing for a real reason keeps that
  reason. `0` = off and the whole block is skipped — byte-identical (golden tests pass).
- **Self-arming (`arm_touch_n` / `arm_wrong_m` on `Signals`)**: a trade arms itself from its OWN
  path — bars that traded back through its entry price, or candles formed wholly on its losing side
  — because a global array cannot name a per-trade level. `alt_min_pct` is how far price must have
  moved your way before the secondary may close, since "any favourable move" routinely exits for
  less than the round trip. All three default to 0 and the block is skipped — byte-identical.
- **Moved target (`tp_move_to` / `_near` / `_back` / `_after`)**: once per trade, the target moves to
  `tp_move_to` of its distance after a NEAR MISS (best price reached `near` of the way, then a close
  gave `back` of it back) or a LONG WAIT (`after` bars). Judged on the close, applied from the NEXT
  bar (intrabar order is unknown); rungs that close nothing are left alone; already past the new
  target -> closed at that close. Reason `tp_moved`. `0` = off, byte-identical.
- **Second target per trade (`tp_ref_long_col` / `tp_ref_short_col`)**: a level read ONCE at the
  entry bar (NaN or on the losing side = none); the nearer of it and the ladder fills first, the
  stop still wins a bar that hits both. Reason `ref_target`. Unset = off, byte-identical. With
  either on, trades gain `target_moved_i/_time/_to` / `ref_target`, and the chart draws them inside
  the trade's existing target trace. Neither beats noise on notebook 21 -- see docs/WHAT_WORKS.md.
- **Per-trade time rules** — a COLUMN each, read once at the entry bar (NaN/<=0 = off):
  `close_after_col` (hard close after N bars, `time_stop`), `tp_decay_every_col` + `tp_decay_cut_col`
  (every N bars the target loses a fraction of its ORIGINAL distance, `tp_decayed`; a moved and a
  decayed target combine as the closer), `stop_time_after_col` + `stop_time_move_col` (+
  `stop_time_if_profit`) move the stop a fraction of the risk after N bars. State lives in
  trade-indexed `t_*` arrays, so compaction is untouched. **Stop steps** are ladder rungs that close
  nothing with move mode `risk_pct` (% of the original risk; 100 = breakeven). `stop_moved_by`
  ("step" / "time") appears when either can move the stop. All off = byte-identical.
- Close-reason codes: `signal`, `stop_loss`, `take_profit`, `forced_close_end`, `margin_call`,
  `alt_exit` (closed by the secondary rule), `time_stop`, `tp_moved`, `ref_target`, `tp_decayed`.

`SimResult` = `trades` (DataFrame; incl. per-trade `stop_price`), `equity_curve`
(t/equity/open_trades/drawdown), `stats` (dict),
`elapsed_s` (kernel time).

## 6. Key conventions & invariants (DO NOT BREAK)

- **Time:** `open_time` tz-aware UTC (cache); `t` = display-tz copy used by sim/plots/filters.
- **OHLCV** columns lowercase `open/high/low/close/volume`.
- **Indicator columns** named (e.g. `ema_50`, `rsi_14`, `macd`, `st_dir`, `swing_last_low`); MTF
  columns prefixed `{tf}__` (e.g. `5min__ema_50`).
- **Signals are the single representation** for manual runs AND sweeps (numpy bool arrays). Never
  express a strategy twice.
- **Anti-lookahead:** HTF features shifted +1 HTF bar before as-of merge (`data/timeframe.py`);
  swing/pivot levels exposed only after confirmation (`indicators/structure.py`). Preserve this.
- **Golden parity:** the numba kernel was validated at exact per-trade parity vs the original
  simulator; locked by `tests/test_engine_golden.py`. **Zero-cost / non-margin defaults must stay
  byte-identical** — when extending the kernel, keep those paths unchanged and re-run golden tests.
- **Performance:** vectorized numpy / numba over Python loops; never `df.iloc[i]` in hot paths; keep
  the sweep path array-native (no per-combo DataFrames); hoist config-derived kernel args out of loops.

## 7. Data layer specifics

- `get_ohlcv(symbol, tf, start, end, source="binance", market="spot", tz="UTC", refresh=False)`.
- Sources: **`binance`** (crypto + PAXG/XAUT gold proxies) and **`dukascopy`** (true spot XAUUSD/FX
  from 2003; `pip install "quant[data]"`; live fetch verified working). Add a provider by
  implementing `DataSource.fetch` and routing ranges through `quant.data.cache.incremental_fetch`.
- Cache file: `data/{source}_{market}_{SYMBOL}_{tf}.parquet` (+ `data/.partials/` for Binance
  checkpoints). Incremental (only missing ranges fetched); reads use column+date pushdown.
- MTF: `build_mtf(df, {"5min": lambda d: add_emas(d,[50,200])})` → `5min__ema_50` on the base grid.

## 8. Optimization & experiments

- **Sweeps:** `quant.optimize.run_grid(df, StrategyCls, grid, cfg, valid_fn=…, keep_stats=…)` —
  precomputes indicators once, array-native stats, bounded parallel (`n_jobs=CPU−2`, threading).
  `backend="loky"` exists but is usually **slower** here (pickles the frame). **Optuna** via
  `optimize.search.optuna_search` for large continuous spaces.
- **Speed levers for millions of combos:** subset-then-refine (shorter window / coarser TF first),
  then confirm on full 1m; use Optuna over brute grid. Rough: full-year 1m ~130 ms/combo threaded;
  3-month window ~30 ms/combo.
- **Experiments/inference** (`experiments/`): declare `strategy_space` (strategy fields incl
  `session`/`hours`) + `cfg_space` (BacktestConfig fields incl SL/TP/leverage), an objective, and a
  `description`. `Experiment.run()` sweeps (grouping by strategy so signals compute once, cfg
  variants reuse them), ranks, and writes `experiments/results/<name>/` (results.csv, best.json,
  report.md). **Never put experiment logic in `quant/` core.** See `docs/EXPERIMENT_GUIDE.md`.

## 9. Environment

- Python **3.13**, Windows (PowerShell primary; Bash available). Run from repo root with
  `PYTHONPATH=.` or `pip install -e .`. `pip install -r requirements.txt` installs EVERYTHING
  (research, notebooks, alerts, tests) at the versions verified here; `.env.example` names every
  key the code reads. A fresh clone + fresh venv with no data/ (11 Nov 2026): 1,330 passed, 27
  skipped, none failed -- that run caught anywidget missing (plotly 6's live charts need it).
- **The Jupyter kernel IS the repo interpreter — keep it that way.** A user-level kernelspec at
  `~/AppData/Roaming/jupyter/kernels/python3` points `python3` at **C:\Python313\python.exe**,
  overriding the system one that shipped with Python 3.9. Re-register with
  `python -m ipykernel install --user --name python3 --display-name "Python 3 (3.13 - quant)"`.
  Before this, notebooks ran 3.9 / pandas 1.5.3 / plotly 5.14.1 while the tests ran 3.13 /
  pandas 2.3.3 / plotly 6.3.1 — so the notebooks exercised a configuration nothing tested, and
  `xaxis.autorangeoptions` (plotly 5.19+) imported fine here and raised there. Output was proved
  IDENTICAL across both to six decimals, so the upgrade changed no number; it is ~2.5x faster to
  build a chart. The autorangeoptions call is still wrapped, and the geometry is still clipped to
  the window, so an older kernel degrades rather than breaks. ALWAYS execute a notebook with
  `jupyter nbconvert --execute` before believing a viz change works — and check nbconvert actually
  WROTE, since a failed run leaves the previous outputs in place and an error scan then reads clean.
- Installed & used: pandas, numpy, pyarrow, polars, **numba**, plotly, **plotly-resampler**,
  tsdownsample, joblib, scipy, tqdm, requests, dukascopy-python. Optional: optuna.
- Data cached (2026-10): BTC 5m 2021-08 → 2026-09 (535k rows) and 1m 2024-08 → 2026-08 (1.06M);
  Dukascopy 5m 2021-08 → 2026-09 for XAUUSD, USDJPY, EURUSD, GBPUSD, EURJPY, GBPJPY, WTI (~380k
  each); PAXG 1m 2025-01 → 2026-07; XAUUSD 1h/4h back to 2005; Nasdaq 100 (Dukascopy E_NQ-100)
  1m 2021-12 → 2026-09 in data/nas100_1m/ (1.65M bars); HOURLY gold + 11 FX pairs 2005 → 2026-11 in
  data/<pair>_1h/ (one parquet a year) and BTC 1h 2017-08 → in the cache; HOURLY commodities in
  data/<name>_1h/ (xagusd, copper, xptusd, xpdusd, wti, brent, natgas, gasoil, cocoa, coffee,
  sugar, cotton, soybean, ojuice; from 2010-2021 → 2026-11); 1m GOLD 2003-05 → 2024-06 in
  data/xauusd_1m_old/ (one parquet a month; thin before 2006), kept apart from data/xauusd_1m
  (2024-07 →) so the studies that read that folder are unchanged; gold TICKS (bid + ask) for the
  1,267 hours round_numbers_ticks needs, in data/xauusd_ticks/ (324 MB); the economic calendar in data/news/
  (archive 2007 → 2025-04 repaired, 83k events, 5 MB in all). Fits in RAM; the challenge is
  compute, solved by the JIT engine. 5m 2019-01 → 2026-11 (fetched 29-30 Nov 2026 for the news and
  money-flow studies): 14 commodities (a code with a slash, e.g. COPPER.CMD/USD, is saved in a SUBFOLDER
  data/dukascopy_spot_COPPER.CMD/USD_5m.parquet; platinum from 2021-11, palladium 2021-07), 10 FX pairs,
  BTC and ETH (Binance), US500, NAS100, the VIX (VOL.IDX/USD, from 2022-10), the dollar index
  (DOLLAR.IDX/USD) and US T-bonds (USTBOND.TR/USD). 1m Dukascopy, one parquet a month (1 Dec 2026, for
  round_numbers_breadth): data/{gbpusd,audusd,usdcad,us500,wti}_1m 2012-01 -> 2026-11, xagusd_1m from
  2014-07, copper_1m 2012-03, xptusd_1m 2021-11, eurusd_1m_old 2012-01 -> 2024-06 (kept apart from
  data/eurusd_1m), data/us500_1h 2012-2026 (hourly, a file a year). The alerts monitor does NOT use this cache -- it keeps its own
  few weeks of 5m bars in alerts/state/bars/.

## 10. How to run

```python
from quant.data import get_ohlcv
from quant.strategies import EmaRibbon
from quant.engine import BacktestConfig
df  = get_ohlcv("PAXGUSDT", "1m", start="2025-06-01", end="2026-05-31", tz="UTC")   # or source="dukascopy", "XAUUSD"
cfg = BacktestConfig(initial_cash=10_000, fee_bps=8, slippage_bps=1.5, spread=0.20, exit_enabled=True,
                     sl_mode="entry_pct", sl_value=0.6, tp_mode="rr", tp_value=2.0,
                     sizing_mode="risk_pct_equity", sizing_value=1.0)
res = EmaRibbon(fast=50, slow=200, confirm_n=5).backtest(df, cfg)
print(res.stats)
```
- **Research workflow: `notebooks/lab.ipynb` (one strategy, one window) and
  `notebooks/evaluate.ipynb` (the same strategy and its arms over 19 quarters).** Strategies are
  files in `notebooks/strategies/`; which one each notebook shows is `STRATEGY` in its config.
- Notebooks: `01_research_cycle` · `02_inference_experiments` · `03_ema_cross_study` ·
  `04_trend_runner_leverage` · `05_simple_1m_ema_breakout` · `06_ema_breakout_candles_demo`
  (candle chart + HA toggle) · `07_rule_builder` (declarative
  RuleStrategy) · `08_sr_zones_view` (200-MA strategy + causal S/R zone overlay) ·
  `09_squeeze_momentum` (SQZMOM + WaveTrend + crosshair) · `14_pattern_viewer` (one shared
  detector config) · `15_tuned_pattern_viewer` (per-pattern calibrated settings) · `10_scenario_lab` (versioned
  Scenario×Stop×TP setups, fully-annotated `scenario_figure`, variant sweep answering the 3 Qs, Preset I/O).
- CLI: `quant backtest --symbol PAXGUSDT --tf 1m --start 2025-06-01 --strategy ema_ribbon --params '{"fast":50,"slow":200,"confirm_n":5}'`
- Demo: `python examples/gold_ema_demo.py` · Tests: `python -m pytest tests/`
- Alerts: `python -m quant.alerts list` (the menu) · `check` (dry run -> alerts/state/preview.html)
  · `status` · `news` (the covered calendar and when each reminder goes).
- News: `python -m quant.news update [--log F]` · `show --days 7` · `import-archive` (once) ·
  `official [--validate] [--since D --refetch]` · `import-log <feed_log.parquet>` · `backfill-jb`.
  Setup (Gmail App Password in .env, then scripts/install_alerts_task.ps1) is in docs/ALERTS.md;
  on a cloud server, docs/ALERTS_CLOUD.md (Google Cloud free tier) + scripts/install_alerts_linux.sh.
- New strategy = one dataclass in `quant/strategies/` (`prepare` + `build_signals`); sweep with `run_grid`.

## 11. Tests (what's covered)

`tests/`: `test_engine_golden.py` (numeric regression vs legacy-validated engine),
`test_leverage.py` (margin/stop-out/lots), `test_costs.py` (spread/commission — incl the EUR/USD
$12 example), `test_signals.py` (primitive correctness), `test_strategies.py` (all 7 run),
`test_analytics.py` (attribution + reporting), `test_viz.py` (responsive chart resamples; PER-TIMEFRAME S/R ZONES — each timeframe gets its own layer, weight strictly increases with it, the chart's own layer is byte-identical whether or not other layers are loaded, the timeframe button row isolates with a PER-TRACE visibility list, and every zone is named `5m·Z3` and hoverable off a midpoint marker),
`test_dukascopy.py` (provider mapping + incremental cache, mocked fetch), `test_builder.py`
(RuleStrategy conditions, `after`-sequencing, per-rule leg exits + stops with single-leg golden
parity, causal S/R zones, MTF bias, big-move, configurable MA, tagged indicator handles),
`test_scenarios.py` (breakdown conditions, every scenario version runs short-only with stops above
entry, full stop×TP + entry-mode matrix, LEVEL-B exposure/latching + both break_modes, the pivot-lag
property (leg_high <= swing_high), Heikin-Ashi candle source, engine-level secondary semantics
(in-profit gate, arm-only-after-entry, sec_replace_tp), Preset JSON round-trip incl. `secondary`,
shipped presets load+run), `test_patterns.py` (candlestick shapes from hand-built candles, hammer vs hanging man separated by trend, three-candle patterns flagged on their LAST bar, gap patterns impossible without gaps, score columns consistent, **CAUSALITY by truncation** for both libraries — running on the first k bars must reproduce the full run's first k results — chart patterns confirm only past the neckline with a valid stop/target geometry, and the pattern scenarios/stop/TP run end to end), `test_levels_entries.py` (reference-level CAUSALITY — prev-day/week/session
levels come from the completed prior period, running session extremes are expanding not final, the
opening range stays hidden until it completes, VWAP starts at the first bar's typical price; exact
`level_events` classification; zigzag running pivots; every entry family runs long+short with stops on
the correct side; time stop caps `bars_held`, is byte-identical when off, and never overrides a real
close reason), `test_fvg.py` (fair value gaps — the band's orientation (`top` is the higher edge, the bug that inverted every bearish gap), publication from the THIRD candle, CAUSALITY BY TRUNCATION, the three mitigation thresholds, the ATR gates, the live-count columns, the higher-timeframe shift, the two veto modes being exact mirrors, and that a whole layer of boxes costs one trace pair while leaving every existing trace untouched), `test_trendline_sim.py` (multi-timeframe trendline entries and the trade overlay — a higher timeframe's level stays invisible until its bar closed, the confirmation rule behaves the same on every timeframe, an isolated trade keeps its EMAs, and an EMA finer than the chart is refused rather than resampled), `test_rewind.py` (the point-in-time view — rewind=False is inert, the deny-list offers every trace WITH A BIRTH and never the candles or EMAs, rewind keeps every S/R revision and each one stops where the next starts, AS_OF is a truncation not a filter, and the injected script is inert on a figure that was not built for it), `test_rulespec.py` (the one-line rule language), `test_notebook_config.py` (no notebook cell may ASSIGN a setting), `test_sr_zones.py` (the S/R engine -- the new core reproduces the legacy table exactly with its corrections off, an anchored zone never exceeds cluster_pct, a zone broken and held beyond is retired and a reclaim RESETS the count, eviction drops the zone farthest from price, ids are unique under eviction, the strategy and chart paths agree, and SR_TUNED matches the study's evidence file to the value), `test_exit_rules.py` (the moved target fills on a LATER bar than the one that moved it, never the same; already past it closes at the close; a breakeven rung is not moved; the second target is read ONCE at entry, ignored on the losing side, the nearer level fills first and the stop still wins a bar that hits both; both rules armed but never firing change no trade and no equity; run_grid runs; a higher-timeframe gap is live only from its third candle's close and dies on the BASE bar that fills it; the FVG exit picks the right kind on the profit side; a moved target adds no trace; retrade equals a full rebuild -- every one proved to fail with its bug put back), `test_workspace.py` (strategies as files: a strategy file states only trading settings and the view configs none, a setting in both files is refused, an edited file is read fresh, the lab and evaluate notebooks state and define nothing, the loader never reads a setting re-trade may change -- parsed from its source -- the evaluation sees exactly the lab's trades, and an arm that changes nothing is skipped). Also in `test_exit_rules.py`: a moved target's label names its trigger and its from/to, a plain target says TP, and labels are drawn only when asked and from customdata. `test_exit_rules.py` also: TRADE_TFS takes a timeframe out of trading but not off the chart, and a 5m+15m trade survives as 15m. `test_exit_rules.py` also: the target decays linearly and fills a bar later, a decayed target already behind the close closes there, the hard close, the time stop waits for a close in profit, a stop step moves a share of the risk, all four off change nothing, and each trade takes the settings of the COARSEST line that fired it. `test_workspace.py` also: notebook 22 states nothing, a market's costs REPLACE notebook 21's and every trading setting is 21's own, and frames resampled from 5m trade exactly like the native ones. `test_alerts.py` (the email monitor, on a fake feed and a fake clock: the first tick mails no history, an alert fires once on its close and never again -- not even when a crash re-judges the bar -- a bar is final only once closed, settled and complete or past the grace, a shut market's bar waits for the grace and a shut market is polled ~4 times an hour, urgent alerts on one close share an email, normal ones wait for the digest and ride along with an urgent one, a failed send retries with backoff and goes once, signals found after an outage are LATE not urgent, a failing feed skips only its market, cooldown, category order, tf_bars equals the research resampler, the candle detector never repaints, preview writes no state, the lock admits one copy, a broken config keeps the last good one, email settings come only from the environment -- every rule mutation-checked). `test_alerts.py` also: NO ALERT KIND EVER REPAINTS -- every kind and every one of the 28 setups is cut AT the candles it fires on (three fixed cuts let a .shift(-1) through on three kinds), each kind refuses a bad or unknown setting by name even while OFF, names are unique, a market must be an instrument its source has, an alert switched off and on again comes back without the gap, a signal's note reaches the email, and docs/ALERTS_CATALOGUE.md equals what the code accepts; a BREAK RULE counts from the first close through (hand-built: a close back ends the break, a green candle resets colour, whole candles need the wicks clear, a falling line is carried along its slope, confirm needs a close beyond the completing candle's extreme), closes=N equals the research tl_close_n exactly, a trendline forms on the bar it is first published and every break names the line it broke, and the chart `_formed` hook changes nothing while every breakout was formed first; Binance refusing a server (451) falls back to its market-data host and remembers it, and refusal on both names the fix; a hanging feed times out BY NAME and is not asked twice, and a months-long first download gets a longer timeout (a flat 90 s cut BTC's 147-day backfill off on every retry). `test_patterns.py` also: every candle pattern runs on fewer candles than it needs (it crashed on 3). `test_nq_open_reversion.py` (the NY-open reversion experiment's rules: 9:30 ET is found in summer AND winter time, displacement and break of structure fire exactly where hand-built candles say, a displacement needs the opposite colour before it, no signal uses a later candle at ANY cut, the side is toward fair price with 80% room, and three losses in a row end the session but not the next). `test_news.py` (the calendar: printed values parse with their units, sentiment respects lower-is-better and the direction rules match Forex Factory's own wherever the archive is present, surprise_z never knows a later release, critical is only an upgrade of high, the archive's clock is re-read in true Tehran time and an untimed row takes the official time, then its history, then nothing, sources merge field by field by trust, a forecast seen after its release is ignored, a moved or cancelled feed event leaves the calendar and a short fetch cancels nothing, minutes count from the bar close and a release is known only from the first bar closing after it, JBlanked's zone is chosen only once the data separates the candidate zones (broker time NY+7 vs Athens vs GMT+3, with official US times as evidence in any season) and its actuals take Forex Factory's printed units, FRED's headline days are first prints (no revision days, one scheduled day a month), the Fed's calendar gives decisions at 14:00 and press conferences at 14:30 and skips notation votes, a Fed page that parses to almost nothing is refused, a JBlanked key without credits is left alone for a day, and one failing source does not stop the others -- 22 rules mutation-checked). `test_alerts_news.py` (the NEWS block: every setting mistake refused by name, reminders go once and never after the release, after an outage only the latest reminder goes, same-minute releases share one, results carry their meaning and wait for the number, digests go once inside their window and wait for the calendar, a moved or dropped release is reported and a downgraded one is not, a stale calendar once a day, a candle alert near news says so, a news failure never stops a candle alert -- 12 rules mutation-checked). `test_news_chart.py` (the strip only APPENDS -- every existing trace and menu byte-identical -- markers pinned to the bottom, one per minute and level, each release on its own candle in the chart's zone, the dropdown addresses only news traces, rewind clips only the actuals). `test_nq_news_reversion.py` (news days are US high news at 8:30 New York in both seasons, fair price is the 8:29 close, each arm trades only its own days, entries are toward the pre-news price inside the window, the official scope keeps only releases covered through the whole span and the complete scope ends where the archive ends). `test_news_blackout.py` (NEWS_BLACKOUT on a real BTC window with a release PLANTED around a real trade: off changes nothing, an uncovered window warns and changes nothing, a release 30 min after the entry bar's close or 30 min before it blocks the trade and 35 does not, trades before the window are untouched, a mistyped key is refused by name, and re-trade equals a full rebuild -- 4 rules mutation-checked). `test_news_official.py` (the US actuals, on a fake FRED and BLS: printed
half-up in Forex Factory's units, payrolls read AS PUBLISHED THAT DAY (206K / 114K, not today's 85K),
y/y reaches back a year, the start of FRED's vintage record is not a release, two months on one day
print the later, GDP stages from release days even when an estimate repeats, the Fed's rate the day
after its decision, the statement parsed in its cut wording, a live number only when NEWER (BLS) or
posted that day (FRED), BLS asked two years back and over its cap the number comes from FRED, a
weekend posting tied back to its release, the agencies win the merge, an unrated event takes FF's
LAST rating, the history resumes from its own rows, only due series between daily sweeps, live polls
spaced, capped and time-budgeted, a failed source not asked every minute, parallel fetches never
exceed FRED's rate, and the real store matching the archive -- 30 rules mutation-checked, plus 5 in
test_alerts_news.py: a late number goes only if awaited, an unanswerable release does not hold its
group, the slow fetches and the result poll start only after the candle emails are out, and a
live FRED number needs a vintage dated the release day -- the 14 Oct 2026 CPI replayed). `test_market_view.py` (the market view on a fake market with a known clock: the window is the last DAYS of
candles ending at the latest CLOSED one, the forming candle is dropped from every timeframe, a shut
weekend makes the window reach back past it, a feature list without the chart TF is refused, OPEN_WITH
names each layer the way the chart does, each layer gets exactly its timeframes, the notebook states
and defines nothing, and another machine's feed log merges without losing or doubling an observation
-- 8 rules mutation-checked). `test_chart_layers.py` (period levels equal the per-bar helpers, use only the
period before, never a partial one, and Monday's yesterday is Friday; a day starts at midnight in the
zone asked for; a session opens at its own market's time through DST, Sydney's Monday is Sunday UTC;
an S/R zone broken and held beyond ENDS there, a band is at least the clustering tolerance and turns
support at the CLOSE above it, break bars per timeframe; the market layers only APPEND, each footer
menu touches only its own traces, levels and candles rewind and the timetable does not, open lines
hide on a long chart; bad settings refused by name; notebook 23 states nothing and its config is a
control panel the chart accepts; docs/CHART_GUIDE.md names every pattern; a zone from the warm-up
starts at the view and one that died there is not drawn, rewind on or off -- the rewind path drew it
BACKWARDS from the first candle). `test_patterns.py` also: a STRICT trendline is clear of every
candle it spans (no close beyond; no wick either at wick_tol 0) and passes exactly through two of its
touches, strict lines are causal by truncation, the default fit is unchanged and lets closes through
on the same data, a bad fit is refused. `test_alerts.py` also: the strict trendline alert never
repaints, and alerts_config_trendlines.py loads with every trendline alert strict. `test_alerts.py` also: ON A CLOCK -- a 1m alert reads 1m bars only, fetched at the quarter hours, and three 1m signals are one email at 00:17:20; one email per boundary even for urgent alerts; a signal found after its boundary's email (a late feed) waits for the next; repeats in a window are one row and a preview keeps windows apart; a bad DELIVERY is refused by name. `test_alerts_news.py` also: a reminder rides the boundary at or before its time, never after the release; a day of seven reminders is seven emails; a result polled at the boundary rides in it; News placed last goes last -- 12 rules mutation-checked; a second monitor copy says which pid holds the lock; every email row carries a ref that names its alert, a ref naming nothing is refused by name, `show` re-runs the alert on its own candle and says when it does not fire there, and every 1m trendline alert the monitor sends on the 15-minute clock redraws with its own line; waits read in days, hours and minutes; every row and every news reminder gets its tier (P1 act now, P2 look soon, P3 record) and a tiered subject leads with the most important row, coarser first -- 8 rules mutation-checked. EMAIL PICTURES: an email carries pictures of its top rows, ranked, one per row at its latest repeat in any order, at the top; charts=0 is the old email; no matplotlib or a broken picture still sends; a retried email keeps them; the SMTP message carries them inline; a pattern line is drawn candle by candle from its own first touch. STRICT PATTERNS: every boundary clear of every candle with touches inside the tolerance, causal by truncation, the default fit unchanged -- 11 rules mutation-checked (two of them equivalent mutants). 1M LINES (tests/data/gold_1m_2026-10-21.csv, real candles): the Gold 1m support of 21 Oct 17:17 breaks on the 18:48 close with the config's 1m settings and is missed if EITHER the old tolerances or the 8-ATR drop come back; the email picture / `show` redraw that line from its first touch; max_distance left out is the fitter's own 8; 0 is refused -- 4 rules mutation-checked. PATTERN LOOK: the monitor's own look finds every wedge/triangle the whole history finds (BTC 15m, Jul-Aug 2026, PC only: needs the cache), and a longer warm-up backfills a store ONCE, a market with nothing older not asked again -- 3 rules mutation-checked. `test_headline_probe.py` (the news-source test: RSS read as bytes so a byte-order mark parses and a date with no time stays unknown; a Telegram page gives each message its own time and skips a wordless post; a headline is stored once and a first poll's backlog is not timed; a failing source backs off and a success resets it; the test window counts from the FIRST start; one story across four sources is grouped and each lag measured; a printed time far before we saw it is not trusted; a sharp move is found once; coverage names the sources with a matching headline and how late -- 8 rules mutation-checked; CHANCE: a source posting about gold every 10 minutes covers every move and every random moment and gets no credit, one posting only before moves beats both baselines, a headline on time with the wrong words counts for neither, one busy only in the US session beats the day baseline but not the nearby one, and the full report prints it with moves from the test's first hours -- 6 rules mutation-checked). `test_exness_fvg.py` (the Indie FVG run candle by candle on a stand-in `indie` library: its defaults are notebook 23's, it finds EXACTLY add_fvgs' gaps -- born, band, kind and end -- under four settings on real Gold 1m candles (36-126 gaps each, ce/touch/full, expiry, the displacement gate), a live candle ticking three times before it closes changes nothing, open boxes run to the live candle and dead ones leave the chart, and too many open gaps drop the oldest; one candle filling ~300 gaps never makes more than 90 drawing changes in an update, the logic still matches the research and the drawing catches up; 300 open boxes never fall behind the live candle after any candle; a CLOSED candle run again (every 3rd, and one corrected after the fact so it opens a gap) leaves the chart exactly the state, no box twice and no erase of a removed drawing -- the stand-in runtime rolls Vars and the chart back per candle and raises Exness's own error, and the previous plain-list version raises it there. EARLY BREAKS (tests/data/usdjpy_5m_2026-10-22.csv): USDJPY's 1h support fires on the 03:05 5m close while its own break waits for the 04:00 1h close; every 5m candle of the last day as the newest: nothing seen is later taken back and each alert is there on its own candle; a 1h line of KNOWN geometry with 5m closes placed around it -- not before the line is known, exactly at the interpolated level, never after its own candle broke it, only complete 1h candles fitted; _tf_x on closes, mid-candle, a weekend and past the last candle; ranked by the line (1h P2, 15m P3) with both timeframes in the subject; the history a 4h line needs; bad line_tfs / fit refused -- 7 rules mutation-checked (a slow real line hid three of them). BESTFIT / PREFER_NEWER (test_patterns.py): the least-squares line with one close through accepted and two refused, the wick rule still binding; on tests/data/gold_1m_2026-10-22.csv the rising support appears only with prefer_newer and breaks on the 03:10 close; a tie goes only to a later last touch (on the three real fixtures -- a random walk never ties); both causal by truncation; off = byte-identical -- 4 rules mutation-checked, one equivalent (an LS line through pair-line inliers stays within tolerance). HOLD / PREFER_NEWER ON THE 1M ALERTS: 21 Oct breaks at 18:51 with hold=1 and at 18:48 with hold=0; 22 Oct forms at 02:41 and breaks at 03:15 (03:11 with hold=0), and neither appears without prefer_newer; the picture redraws the held break; a bad hold is refused -- 4 rules mutation-checked. INSTANT (test_alerts.py, test_alerts_news.py): on the 5-minute clock an instant 1m break closing at 00:04 goes at 00:04:20 and its feed is asked every minute, while a normal alert on another market waits for its boundary; an instant email takes along what is waiting and leaves the boundary to what comes after; one fetch serves every alert on an instant feed (no second poll at 90 s); `show` re-runs an instant feed from the alert's own candle; without a clock instant is urgent and judged 10 s after the close; a late instant signal waits; it goes BEFORE a news result poll and the result still goes that tick; a bad instant_settle_seconds is refused -- 11 rules mutation-checked. FEED CONNECTIONS: one session per thread, verified with ONE certificate store holding the CA bundle, ca_certs dropped only for verify=True, no cookies; Dukascopy's pages go through it with a timeout and parse to the same candles; Binance's host fallback through it -- 7 rules mutation-checked. SPAN (tests/data/btc_1m_2026-10-24.csv): the monitor's own look draws BTC's 24 Oct support on the 02:58 candle and breaks it on 03:09 with span 1/3, never at 0.5, and the picture draws it from its 01:38 touch; the default is 0.5 everywhere; out of range is refused by the alert and the fitter; strict lines stay causal at 1/3; a medium reminder level reminds of medium US releases 15 min ahead, not of uncovered ones, and leaves high ones their own -- 9 rules mutation-checked. PUSH: every email also goes out as one push in the same tick (instant ones at once, the rest at their boundary), titled as the email, a line per signal with repeats counted, P1 urgent / P2 high / P3 normal, a tap to the top signal's chart; a failed push never stops the email; push off calls nothing; no topic says so by name and posts nothing; the topic travels in the JSON to the server ROOT, never in a URL or error, a token goes as a bearer header, an HTTP error raises; `test-push` sends one and never prints the topic; a bad push value is refused -- 14 rules mutation-checked. `test_exness_trendlines.py` (the Indie trendlines on the same stand-in runtime: the same line price on every candle, the same breaks and the same drawn lines -- first touch, end, broken or dropped -- as add_trendlines on Gold 21/22 Oct, BTC 24 Oct and USDJPY 1m (auto = the 1m alerts' values), USDJPY 5m (the 5m-4h values) and a custom setting; the ATR equal to pandas' to the bit with the same NaN warm-up; every swing on the candle that confirms it, including a leg of EXACTLY 3.5 ATR; deviations summed in numpy's order for every row length to 16; a support above a resistance drops the weaker without a break; a forming candle moves nothing; a candle run twice, or corrected so its break never happened, leaves exactly the straight run's state and chart with old lines trimmed; presets and custom -- 30 rules mutation-checked, two equivalent). The five later Exness files run on the shared stand-in `tests/indie_standin.py` (calc_on with Indie's documented merge -- a chart candle sees the latest higher-timeframe candle CLOSED by its own close -- plus three bad terminals: forming candles shown live, the first candle backfilled, and merging by opening time = lookahead=True; class SecContext + param_ref; LabelAbs/LabelRel; only proven colour names): `test_exness_probe.py` (v2: a good terminal reads OK; the Exness seam is a LIVE early view, not a problem; a candle computed twice with new values is reported and one redone is 'clean'; early views on history, values in the wrong order and a refused finer timeframe are reported), `test_exness_levels.py` (the DST rules equal zoneinfo hourly 2024-2028, every session window equals session_windows, previous D/W/M equal period_levels in UTC / NY / FX-day clocks on FX candles and a 24h market across both March clock changes, session extremes equal their candles', carry-on to the next open, the high SO FAR mid-session), `test_exness_structure.py` (every label on every timeframe is add_zigzag_structure's and appears on the first chart candle closing at or after its confirmation; drawn on the chart candle that made the extreme; a swing of EXACTLY 3.5 ATR), `test_exness_bias.py` (add_bias itself, causal by truncation; each timeframe's line equals add_bias at its last closed candle on every chart candle; colours per score), `test_exness_trendlines_mtf.py` (each timeframe's lines and breaks per candle, every drawn line's first touch and end, the early marks equal the alerts' rule worked out independently -- including USDJPY's 1h support at 03:05 -- the line coordinate equals _tf_x on every candle of a month with weekends, thickness per timeframe); all of them: bad terminals, the Exness seam (redone or computed again), live candles and reruns change nothing, <= 90 drawing changes. 34 mutants: 32 caught, 2 equivalent (pandas' span alpha is bit-identical to 2/(n+1); a strict line cannot be closed through on its own birth candle). Under the opening-time terminal the promise is NEVER AHEAD, not identical: a candle cut short by a market close (Friday's 20:00 4h candle) is shown only while open, so its state is taken a candle late. `test_exness_smoke.py`: every Exness indicator (FVG aside: Rectangles, its own file) on 1m 3m 5m 15m 30m 1h 4h 1D 1W charts with live candles, reruns and the seam -- nothing fails, <= 90 changes, the live run ends where a plain one does. ORDER: `main_first=True` hands the chart a candle closing that instant before its timeframe finishes it; real candles where the first 5 minutes disagree with the finished candle (a 1h break, a 15m swing) make the close-match guard's mutants fail. `test_exness_indie_rules.py` (every exness/*.py: only syntax, calls, methods, fields, module names, imports, keywords and types that COMPILED on Exness -- `list(...)` refused, as Exness refused it on 1 Nov 2026; no variable read outside the block that created it, Indie's own scoping rule; Indie's types by mypy against tests/indie_stubs/, skipped without mypy; the checks themselves refuse a list(), a comprehension, an f-string, a slice, a dict, `.insert`/`.copy`, an unproven colour or field, a read after if/else or after a loop, an untyped helper -- 7 bugs put back into real files, all caught). `test_headline_probe.py` also: CRITICAL RELEASES -- a release moment groups its titles and carries the calendar's number; each source's first headline in seconds by both clocks, a preview before the release not counted, the first one with a number timed apart, a headline 11 minutes late or on another subject not counted, the BOJ given 2 h; chance = the same window on the other days; our result email read from the alerts database (not a reminder); the move from the release minute against the same minute on other days, shut = NaN; the report leads with it, `--critical` prints only it, and a broken calendar never loses the rest -- 8 rules mutation-checked. `test_telegram_check.py` (a channel's history read back page by page to START, paging on the oldest post even when it is a photo, paced, a 429 waited out; no public page, a 404 and no network each said so; each channel timed against the events -- an early warning 52 min before the unscheduled one counted, a post from before the window not -- with its chance from the other days -- 5 rules mutation-checked). EXNESS ON A LIVE CHART (1 Nov 2026): Trendlines MTF copies its state only before the LAST candle (none in 3,000 history candles), a line starting before the chart's first candle is drawn from it on the line (timeframes' candles reaching weeks before the chart), five timeframes (5m added) everywhere; Structure stacks labels on one candle, each 1.4 ATR beyond the last in the earlier one's ATR; the Bias panel is top-left with its two settings; an unticked timeframe computes nothing, and a line that ended before the chart's first candle is not drawn backwards -- 9 of 10 rules mutation-checked, one equivalent. `test_news_official.py` also: a GDP release day is left to the live poll until it is over (the 29 Oct 2026 replay: 08:47 New York, FRED not posted -- nothing stored; the next day, 3.4%), and a stale estimate already stored is read again -- 3 rules mutation-checked. HEADLINE RESULTS (`test_news_headlines.py`, `test_alerts_news.py`): a line counts only inside its window and in its release's words (a preview 2 min before does not); a printed 'Actual' ranks first; tags are trimmed, words kept; the number after 'Actual' is the result and 'Q3' is not a number; a failed or EMPTY source raises; on the 5-minute clock an instant headline goes the tick it is found, otherwise with the boundary's email; the next source is asked only when the last failed or had nothing, and a release goes once; only covered results-level releases with a rule, inside their window, are asked about; the official US number is skipped when the headline printed it and sent, saying why, when it printed another or none; an official number that came first leaves no headline; reminders carry the instant priority; the monitor reads through the shared session; the trendlines config has it on; the subject quotes the line about the group's most important title; on a day of several numbers each official one is checked against ITS OWN line -- core vs headline, monthly vs yearly, the GDP price index apart, the jobs report's three numbers each with their own words, and any of its lines may carry it -- 17 rules mutation-checked. SECRETS (`test_secrets_redacted.py`): a FRED error's api_key is blanked in update_all's lines, in meta.json (an old value scrubbed at the next write), in the monitor's news errors and in its log, traceback included -- 5 rules mutation-checked. BREAKING NEWS (`test_breaking_news_check.py`): the strict list flags war, evacuation, emergency-policy, tariff and crypto-collapse news and none of the 4 Nov false alarms, talk or a printed result; a move near a scheduled release (from 5 min before its window opens) is the release's result; each way is counted per day and timed as it would have gone, a move once KNOWN; the critical line near a move is shown first; the Gulf story is found by each way that catches it; only the window's own moves count; the size table counts alone vs with a second market -- 9 rules mutation-checked. TWO TIERS + LIVE (5 Nov): each line lands in its tier (TOP: evacuations, emergency central-bank moves, intervention, war declared -- Russia's too; BREAKING: the fortnight's attacks incl. the two the first list missed, Hormuz, tariffs, exchange hacks, a ceasefire; neither: the 4 Nov false alarms, talk, ICYMI, a printed result, a price 'hit', Russia/Ukraine strikes); the replay's live rule sends TOP at once and BREAKING once its move is known, never when the move came too long before or after, one story an hour, eight a day; IN THE ALERTS a TOP line goes at once and once, a BREAKING line waits for a sharp move on the monitor's own 1m candles and goes with it, one whose move never comes is dropped, a backlog line, talk and a repeat are not sent, a failing source hands over, past eight a day are skipped, off asks nothing, and the results and the breaking news share ONE download a tick -- 9 live rules mutation-checked. HEADLINE ARCHIVE (6 Nov, `test_news_headlines.py`, `test_alerts_news.py`): each line is kept once, a source's first good download is its backlog (a failed one before it does not count, and each source has its own), a failed download is a row with its HTTP answer and error, start is set once, an unwritable archive never raises, the probe's schema IS the archive's and headline_report reads it, `--out` leaves the probe's report alone; the monitor archives every real download (not the tick's cached copy) and a failed write warns once a run -- 9 rules mutation-checked. 6 NOV FIXES (`test_news_headlines.py`, `test_alerts_news.py`, `test_headline_probe.py`): a line about another economy is never this release's (the Canadian jobs lines beside the US ones, in capitals too, 'us' not the US, the Fed naming Canada still the US, an unknown currency filtering nothing), so Canada's jobless rate never stands in for the US one; a sharp move from 15 min before a release to 5 min after is its result (edges at both ends); a medium or high release's own move confirms no breaking line, a low one's does; on jobs day the headline quotes the US lines and leads with payrolls, the BoE's Bank Rate leads its summary; the report counts no foreign line -- 16 rules mutation-checked. ONE LINE PER RELEASE (8 Nov): on the real 6 Nov lines the email quotes the jobless rate, payrolls and MONTHLY earnings in the order typed and the agencies' numbers are then not mailed again; on CPI day all four numbers get a line and the subject quotes CPI MoM, not the core line typed first; releases sharing words (the Fed's rate and statement) get different lines and the rest fill to three; one release alone is quoted as before; at most `most` -- 7 rules mutation-checked. PARKED SLOTS (11 Nov, `test_exness_trendlines_mtf.py`, `test_exness_structure.py`): on 1m, 5m, 15m, 1h, 4h and 1D charts each slot runs on the candles it should -- one at or below the chart on the daily ones, never on the chart's own a second time; from a daily chart up they stay on the chart's -- the old rule put back fails both. WIDTHS (11 Nov): every exness/*.py asks only for line widths 1 or 2, the ones Exness has drawn, and a higher timeframe's live line is 2 wide and tagged -- widths 1-5 or 3 put back fail. BACK (11 Nov, later): every live line at every candle starts within `back` + reach candles of it and ON the line (back 60 and 250, USDJPY 5m with a month of 15m/1h/4h); the exact-geometry tests run with back=10**9 -- the uncut mutant fails. LEVEL BOUNCE (`test_level_bounce.py`, notebook 24): a limit at the level fills there and reaches its target; the fill candle stops out when its low reaches the stop and takes the target only if it CLOSES beyond it; a candle touching both is the stop unless optimistic; no order until price was away from the level, one trade per approach; a gap through the stop is not traded, a gap to the level fills at the open; cost in R of the trade, and the cost cap skips a trade (limit and metronome); breakeven, trail and time exits; shorts mirror longs; the filter blocks a side; reclaim and break; the metronome on schedule; every level family and filter causal by truncation on real gold 1m (skips without data/xauusd_1m); the parallel grid equals one setting at a time -- 6 mutants caught (a lookahead, a wrong fill, a wrong tie, no arming, no breakeven, yesterday = today). GAP RESEARCH (`test_gap_research.py`, 12 Nov): a gap is reached at its near edge, then its middle, then its far edge; a race is won by whichever side comes first, both in one candle is a loss, a timeout is marked to market; the early-break study's events EQUAL EarlyBreakDetector's on the 22 Oct fixture and on weeks of cached USDJPY (1h and 4h); causal by truncation; no early break before its line is known (five years) -- 3 of 4 mutants caught, the fourth equivalent on real data. BREAK, THEN THE STOP RUN (`test_break_retest.py`, notebook 25, 16 Nov): on hand-built candles the breakout trade enters at the break close with its stop at s0; the retest buys AT s0 with a target of RR x the new risk, the fade sells there, the reclaim buys a 1m close back over s0 and is cancelled when the sweep becomes a fall; an order is cancelled when the breakout runs 2 R0 first and waits only its window; on the fill candle a retest's stop counts if reached and its target only if closed beyond, a fade's target counts and its stop needs a close (rule 0), the candle-path rule walks a green candle low first and a red one high first (rule 3), best and worst cases as asked; an open already past s0 fills there; a later candle reaching both is the stop unless the rule says otherwise; an open past the stop exits at the open; the hold closes at the close; costs in R of the trade, the cap refuses a tight one; one trade at a time; a downward break is the mirror under all four rules; the trend filter reads only the last CLOSED line candle; placebos keep the clock time, the direction and the stop in 1m ATRs; the study's 1m breaks EQUAL the alerts' EarlyBreakDetector on real gold 1m; notebook 25 states no setting -- 14 mutants, all caught. DAILY / WEEKLY LINES (`test_htf_break_study.py`, 22 Nov): a week opens Sunday 22:00 UTC (BTC Monday 00:00) with its candles' OHLC, an FX day at 22:00 UTC; swap nights are rollovers at 17:00 New York (Friday to Monday = 3, a week = 7); the trade takes its target, its stop, the stop when a candle reaches both, or the close at the end, and a gap through the stop or target fills AT THE OPEN; the line ATR is its last CLOSED candle's; events_for gives the same breaks when handed its candles (and uses the ones handed), late_at="last" finds a late break whose closing base candle is missing; the fair placebo enters 1-30 line candles AFTER the break, the flattered one before; costs in basis points follow the price -- 9 mutants, all caught. ROUND NUMBERS (`test_round_numbers_study.py`, 22 Nov): 3,500 is a "500" and 3,000 a "1000", the fake twins sit 3/8 and 5/8 of a step away, FX levels classed through float rounding; an approach needs price to have been away first and counts once a visit, from above a buy and from below a sell; freshness is days since price was last within the margin, censored at the data's start (a first visit counts as fresh only if the data reaches back that far); a gap through the level is an approach; the quick trade fills at the margin's edge (at the open if it opened through, none if through the stop too), the fill candle's stop counts and its target needs a close, a later candle reaching both is the stop, an open beyond either fills there, the short is the mirror; placebos start 1-30 days AFTER the entry; swing ends and whether they stopped before the level or overshot; the take-profit race aims at the NEXT level of its own grid, its freshness checked by brute force; approaches causal by truncation with the day's range re-derived -- 7 mutants caught, 1 equivalent. ROUND NUMBERS, MORE WAYS (`test_round_numbers_more.py`, 23 Nov):
- round steps are {0.5, 1, 5, 10} x each power of ten the prices span, and a stray print adds none;
- the first study's events take another market's steps and split;
- gold in another currency is divided or multiplied candle by candle, its high and low at the pair's
  mid price and never inside the body;
- the close through is the first close far enough beyond within the wait, never the last candle;
- the trade from it goes the way of the break with its stop back over the level;
- what lies ahead of a breakout:
  - the nearest round and made-up level of the finest round step >= 1 DATR within the target;
  - fresh only if unvisited for 90 days, the entry candle itself counting as a visit;
  - a level never visited is fresh only when the data reaches back far enough;
  - causal by truncation;
- the cut rule takes profit 0.15 DATR before a fresh level, and a cut under 0.25R is no trade;
- the run-past trade goes with the move from the touch: at the open when it opened beyond, none
  when it opened past the target, the fill candle's stop if reached and its target only on a close,
  the mirror from below.

18 mutants, all caught.

ROUND NUMBERS ON 1-MINUTE GOLD (`test_round_numbers_1m.py`, 23 Nov):
- the fill candle read five ways on hand-built candles: both reached (a red candle's high read
  before the fill on its path), an open AT the level filling there with the whole candle after
  it, a later candle reaching both (the target only in the best case or on its path), an open
  beyond either, the time exit at the close, the buy as the mirror;
- reading 4 IS round_numbers_more._run on random candles with gaps, and readings 0-3 ARE
  break_retest's fade on gap-free ones;
- the cost in R of the trade's own risk, gold in euros paying gold's dollar cost;
- the sign test, the quarters (too few trades left out), the survivors (both halves) and the
  trades the reading decides;
- on real data: the 5m candles are the 1m ones added up, the years before end where the 1m data
  starts, and the docs' example trade.

21 mutants, all caught.

THE OLD YEARS (`test_round_numbers_1m.py`, 23 Nov):
- a spike is a price nothing near it confirms (a move the next closes follow is not one);
- an hour agrees only when its minutes reach BOTH the hourly high and low, within $0.05 or 0.01%;
- quality() counts coverage and agreement per year, and the window starts after the last year
  that fails;
- the year table, and the slippage that erases a trade (extra cost / mean of 1/risk);
- each of the six pre-registered tests failing on its own: t below 2, too few years for the sign
  test, the worst reading losing money, a profit that is one big winner;
- the old years end where the first test began, on the real folder and on a stand-in folder that
  runs past it.

14 mutants, all caught.

THE REAL FILLS (`test_round_numbers_ticks.py`, 23 Nov):
- on hand-built ticks a sell stop triggers on the first bid at or below the level, a buy stop on
  the first ask at or above it, and can do so before the bid's candle;
- the jump past the level, and the slip beyond the 1m study's fill: a gap it filled at the open is
  not charged twice;
- the spread at the trigger and its median before the candle, and the slip one second later;
- touches left out and why: before the window, no ticks, no trigger;
- the costs in R of each trade's own risk;
- the pre-registered verdict and each way it fails: a wide spread, a big slip, in profit but not
  above made-up, no better than made-up;
- an hour is whole only if its bid ticks give every minute's high AND low, and a touch is left
  out when either end of its window reaches one that is not;
- the download writes only whole fetches and fetches nothing twice.

16 mutants, all caught.

A CAPPED ORDER (`test_round_numbers_capped.py`, 1 Dec):
- SKIP keeps a fill within its cap and drops one beyond it, with the plain order's R and cost;
- a LIMIT left past the level fills when the price comes back (a sell on the bid, a buy on the
  ASK), keeps the trade's stop and target prices so its risk and room change, and pays the spread
  only; it is cancelled when the target comes first and expires with the tick window;
- the exit is walked on the ticks, then on the 1m candles from the window's end (not before): an
  open beyond the stop exits there, a candle reaching both goes by its colour, else the last close;
- a buy is the mirror; the plain trade walked on the ticks exits where they say;
- the pre-registered decision and each way it fails.

11 mutants, all caught.

MORE MARKETS (`test_round_numbers_breadth.py`, 1 Dec):
- costs flat for the pairs and a share of the price else; the pairs on the 1m study's grid;
- hours agree within 0.01% of the price; a thin year fails and the window starts after it, and
  EUR/USD's old years are measured against the recent folder's 2025 week;
- on real gold candles the trades EQUAL the 1m study's saved ones, and the six tests (values
  too) equal its old-years verdict;
- 1:1 replaces the original only when faster in >= 95% of resamples, not at 77%.

8 mutants, all caught.

LONG-HORIZON BIAS (`test_long_bias.py`, 1 Dec):
- the trend and the risk use only the weeks before (the week's own jump is in neither);
- the news score counts only releases before the week's start (one AT the start is the next
  week's), only medium and up, halving every half-life; a pair = base minus quote, a
  dollar-priced market = minus the dollar's;
- the trade = sign x return over risk, less half a round trip on each change (a flip costs twice);
- a lookahead signal passes all three tests, noise does not, and one right only from 2016 fails
  the halves;
- Newey-West t; the filter keeps agreeing trades and is adopted only when faster in every period.

9 mutants, all caught.

THE TWO SERVER FIXES (`test_alerts.py`, `test_alerts_news.py`, 29 Nov):
- an empty later Dukascopy page ends the download with every bar kept and no sleep, while the
  library alone fails the whole download on the same stand-in server;
- a page empty only once is asked again at once and the download goes on to the last bar;
- a first page and every page outside the feed pass through untouched (an empty first page is
  no bars, never a stand-in bar read as a candle);
- a headline download whose kept connection had closed is asked once more on the shared session,
  logged, and archived as ONE row; closed twice running it fails (the next source is asked);
- a ReadTimeout or a ConnectTimeout is not asked again in the same tick.

7 mutants, all caught.

THE RE-ASK (`test_alerts_news.py`, 2 Dec):
- the main feed timing out at a release, with the Telegram copy empty, has the copy asked once
  more at 12:30:50 in the same tick (never the feed again), and the result goes then, with or
  without the 5-minute clock; nothing is asked or sent the next minute;
- on the clock the re-ask sends only the instant result and leaves the boundary to its own tick;
- no re-ask when the feed answered (a backup failing does not count), when a backup had the
  line, with a single source, or when the tick ran past 45 s;
- LiveNews waits until the re-ask's time (never a negative wait), downloads again only the
  sources it names (the feed's failure stays as it was), and does nothing past the latest.

10 mutants, all caught.

THE CHART, 3 DEC (`test_trendline_sim.py`, `test_viz_lod.py`, `test_round_numbers_lab.py`):
- picking winners, losers, longs or shorts shows ONLY those trades, each with its own four traces,
  the overview folded into the legend, and the list beside it names the same trades (the old
  behaviour put back fails it);
- fast candles: merged candles take the first open, the extremes and the last close; a window under
  the cap is left untouched; every candle stays in meta beside any other meta key; the redraw script,
  run in node on a stand-in chart, draws every candle when few are on screen, merges the whole window
  down to the cap, pads one span either side, fits the price axis unless a box zoom set it, ignores a
  change to the price axis alone and never redraws twice at once;
- plotly.js is written once per folder and shared ("inline" keeps the old self-contained file);
- notebook 26's switches have defaults when absent; ONLY_PRICE_AND_TRADES over 60 days of 5m draws no
  layer, merged candles and every trade, with every candle kept for zooming; TRADES=False draws no
  trade; a layer list without the chart's TF gets it instead of refusing.

NOTEBOOK 27 (`test_prop_pathways.py`): the routes are the two studies' own numbers (FLEX at home $605,
Audacity on a server $439, GOAT 1.25% $252 with 72% lost in a year), the instant risks equal
prop_instant.verdict's, the filters keep what they say, a bad setting is refused by name, and the
notebook states no setting and defines no function.

NEWS + TECHNICALS (`test_news_technicals.py`, 3 Dec):
- one walker for every trade: the MT5 candle path, an open past a level filling there, the first
  pending order cancelling the other, a whipsaw when both levels sit in one candle, a race starting
  after the signal candle;
- the replay's settings ARE the live config's, and the 21 Oct gold 1m break the monitor sent is
  replayed at 18:51;
- AFTER is [t - 60, t), BEFORE [t, t + 60], QUIET no medium+ within 2 h; the lead release is the
  highest level, then the latest; the surprise is signed per market;
- the controls are quiet alerts of the same side and half at the same New York clock: 30 minutes,
  then 60, across midnight and the clock change;
- the bootstrap resamples releases; Q1 needs both halves; Q2 needs the surprise alone beaten in both;
- costs are doubled after news; the metronome only later and on quiet days;
- ticks fill a buy on the ask and a sell on the bid, the stop from the next tick, the minute before
  the release on its candle; only whole tick hours are used;
- the first candle's break, and its placebo on quiet days;
- the live record is read without changing the database.

33 mutants: 32 caught, 1 equivalent.

NEWS EFFECTS (`test_news_effects.py`, 30 Nov):
- the base is the close of the 5m candle ending at the release (a minute off the grid rounds
  down), the move is in daily ranges, a missing candle is no move;
- the normal is the same NEW YORK clock time on the days before (8:30 is 12:30 UTC in summer and
  13:30 in winter), only quiet days, never a later day, and needs 15 of them;
- a day is quiet unless a medium-or-higher release is near (a low one is not news);
- the surprise is signed by the leg its currency is (the quote flips it), the lead release is the
  highest level then payrolls first, no direction means no surprise;
- the rank correlation and its permutation p;
- the bracket takes the stop when a candle reaches both, ends on time, mirrors for a short;
- the news trades go in five minutes after at twice the cost, the placebo on a quiet day;
- a cell passes only positive in both halves, above its placebo, without its best 5, with 30
  trades a half, its side chosen on train;
- trades are tagged by the news an hour (exactly) before and during them, the filters keep what
  they say, a filter helps only beyond the placebo, halves come from the real trades.

20 mutants, all caught.

PROP FIRM (`test_prop_firm.py`, 30 Nov):
- the server day is Prague midnight to midnight through its clock change;
- a phase passes at its target only once 4 days have been traded;
- a day's loss counts from the day's starting balance, and a trade that could touch it is not
  taken; a -3R gap at 2% still breaks it;
- the fixed floor, and an account that can no longer fit a trade above it failing (not waiting);
- the trailing floor follows the best end-of-day balance whichever event starts the day (an
  entry, or a trade closing overnight);
- a deadline fails a phase, and an exit after it cannot rescue it;
- two phases in turn, then a funded year paying 80% monthly without the payout reading as a loss;
- the value per attempt counts the fee, its refund only with a payout, over decided runs only.

10 mutants, all caught.

MONEY FLOW (`test_money_flow_test.py`, 30 Nov):
- the same New York clock time before, across a clock change; a session belongs to the day its
  17:00 New York close ends; the last 17:00 roll;
- the robust RMS IS the app's own (`moneyflow.stats.robust_rms`, 40 random cases) and the risk
  score IS the app's composite (`moneyflow.flow.risk_composite`, 300 random z sets with gaps and
  clipping) -- both skip when the app is not on the PC;
- a steady market reads one sigma and a faster hour three, from candles closed by then only;
  TODAY is floored at an hour; too little history is no z;
- a flow "continues" only beyond the within-day null in both halves, and a day-level drift alone
  is not one; the other-day null cannot pair a move with a later score that contains it (the
  biased null reads a cumulative score with no effect as "reverses");
- the filters keep what they say.

14 mutants, all caught (+1 after the vectorised shuffle).

INSTANT FUNDING (`test_prop_instant.py`, 2 Dec):
- GFT pays only after 14 days, with its profitable days, under its consistency rule, and then
  starts again from the starting balance; the first two payouts at most 6%;
- a win under 0.5% of the account is not a profitable day (two in a day are);
- the limit trails the open profit of a trade that later lost (balance trailing ignores it);
- a gap through the stop past the open-loss limit breaches; after a loss the day is over;
- FundedNext's limit stays where it was after a withdrawal, 3% kept above it;
- the split, the 3% processing fee and the refund at the 4th payout; the day starts at 5 PM
  New York in winter and summer; the trades are the factory's; the decision as fixed.

12 mutants, all caught. ETH (`test_round_numbers_eth.py`): UTC days, every traded grid >= 1 DATR,
24 hours at most, the cost 0.05% of the entry in R, the trades equal the 1m study's kernel.

NOTEBOOK 26 (`test_round_numbers_lab.py`, 2 Dec): the bot's round AND made-up trades equal the 1m
study's on its own dates; once-a-day orders go to the next level above and below, only where price
is AWAY from it, fill once a window on the first candle that reaches them, carry the day's range
known at the refresh (which picks the step) and move with a made-up grid; a fill at an open past
the target is 0R less its cost; a weekend folds into one window; the filters (side, wrapping UTC
hours, level size); settings refused by name and an arm changing only what it names; the
daily-limit warning; the notebook states no setting and defines no function. 9 mutants, all caught. THE CHART: §8 holds every chart setting and the notebook's last cell opens it; the trades become the
chart's columns (a sell short, the close reason, the table's #, R = the net R); on real gold the
window holds the trade it is centred on, every trade inside it is drawn and its level is a round level.

WHICH FIRM FOR A BOT (`test_prop_firms_bots.py`, 2 Dec): a payout once a cycle with no trade open and
at least $100, with profitable or traded days and consistency; a static limit never moves, a trailing
one is carried and 3% stays above it; a cap leaves the rest; an open loss past the limit breaches; a
failed challenge costs the fee; the refund only with the payout that earns it; risk caps and open-loss
limits bound the risks tried; the decision as fixed. 10 mutants, all caught. **1657 passed, 9 skipped** (4 Dec: + news + technicals 25, the chart's and notebook 27's 12; 21 min). **1620 passed, 9 skipped** (3 Dec: + the headline re-ask's 8; 32 min). **1598 passed, 9 skipped** (2 Dec, later: + notebook 26's 13). **1585 passed, 9 skipped** (2 Dec: + factory 4, instant 12, ETH 3).

## 12. Known limitations / honest caveats

- Data providers: only **binance** + **dukascopy** implemented (OANDA/CSV/metals-API planned).
- Leverage: models used/free margin + stop-out, but **no swap/overnight financing**; stop-out
  liquidates **all** positions (not partial); spread is a fixed width (no dynamic/time-varying spread).
- **Pivot levels carry a confirmation lag** (by design, anti-lookahead): `add_swings`/`swing_high@v1`/
  `prev_high@v1` need `lr` bars to the RIGHT of a pivot before it exists, so the level in use is always
  ≥ `lr` bars old and can sit surprisingly far from the entry. Lowering `lr` does not remove it. Use
  `leg_high@v1` (running max since price closed below the EMA) or `high_of_n@v1` for a lag-free level.
  Worked example in `docs/SESSION_NOTES.md`.
- No **walk-forward / out-of-sample** automation yet (the experiment guide describes doing it manually).
- Responsive chart interactivity needs a **live Jupyter kernel** (static HTML export keeps only the
  initial view); static charts are the fallback.
- Very large sweeps ("millions") realistically need Optuna + subset-then-refine, not brute force on
  full-year 1m (see §8).

## 13. Roadmap (next candidates)

OANDA practice provider; CSV/TradingView import; walk-forward/OOS tooling; swap/rollover + partial
stop-out; (if needed) per-strategy fused-numba signal generation for extreme sweeps; add a `LICENSE`.

## 14. Working agreements for AI sessions

- Never commit/print secrets; secrets come only from `.env`. If exposed, advise rotation (user's action).
- **Explain plainly:** step by step, on one real trade, bar or release, with no jargon. Keep config
  files short (settings + one-line comments); the reasoning goes in docs or beside the code.
- **Server updates** (the email alerts run on the Google Cloud VM, not on a laptop): push FIRST, then
  give the steps -- back up the version + config, `git pull` + `bash scripts/install_alerts_linux.sh`,
  copy `alerts/alerts_config_trendlines.py` over `alerts/alerts_config.py` and check it loads, check
  the status and log, and the rollback line (docs/ALERTS_CLOUD.md "Updating, with a way back"). Say
  whether the alerts are affected. Never run the alerts monitor on a second machine while the server
  runs: every alert would arrive twice.
- **Exness files:** use only constructs that have COMPILED on Exness (tests/test_exness_indie_rules.py);
  a new construct is proven there first. A broken paste costs the user far more than a slow fix.
- Keep `tests/` green; keep golden parity (zero-cost/non-margin paths byte-identical); add
  parity/golden tests when extending the kernel.
- Preserve anti-lookahead + the incremental cache.
- Put experiment-specific logic in `experiments/`, never in `quant/` core.
- Update this file + README + docs when architecture changes. Commit in logical units; push only
  when asked (remote `origin` → GitHub `main`).
- **A new idea goes into a STRATEGY FILE, not a new notebook**: a toggle in
  `notebooks/strategies/<name>.py` and an arm in its `COMPARE`, shown by `lab.ipynb` and judged by
  `evaluate.ipynb`. Run the evaluation before believing a window.
- **Read [`docs/NOTEBOOK_GUIDE.md`](docs/NOTEBOOK_GUIDE.md) before touching a notebook or a
  config.** Two rules it enforces with tests: a cell may never ASSIGN a setting, and a cell may
  never DEFINE a function — orchestration belongs in `quant/research/`. It carries the table of
  where each kind of code goes, how to lay out a config file, and the value-preservation check
  to run after re-arranging one.
- **Never change a setting the user did not ask you to change.** Notebooks here are regenerated from
  build scripts, and a build script that states values will re-impose them on every rebuild — which
  is how `TF`, `LINE_TFS` and `WARMUP_START` were silently altered in 47b252d. Settings belong in a
  file the generator cannot write (`notebooks/nb18_config.py`); when adding a new one, APPEND it
  there and leave every existing line alone.
