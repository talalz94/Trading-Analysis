# Session Notes / Handoff

> Point a fresh session or model here for the **non-obvious context** — research findings, gotchas,
> recently-fixed bugs, and open threads — that isn't derivable from the code alone. Pair with
> [`../CLAUDE.md`](../CLAUDE.md) (architecture) and [`../README.md`](../README.md) (usage).
> Keep this current; it is the running memory of the project.

## Current state (2026-07)
- Repo: https://github.com/talalz94/Trading-Analysis · branch `main`. **121 tests pass** (`pytest tests/`).

## Parked ideas — DO NOT ACTION YET (user will return to these)
> Captured 2026-07-27 at the user's request ("store these, don't work on them yet"). Three threads.

**1 — Manually backtrack & refine the support-break scenario/configs against a specific BTC window.**
Review `support_break_short@*` + the stop/TP configs (see the 2026-07-26 entry below) by eye, walk the
trades bar-by-bar, and refine them for the reference chart the user sent:
- **Reference chart:** BTCUSD **Coinbase, 1-minute**, window ≈ **13:30 → 20:15** (tz unstated on the
  screenshot), price band ≈ **64,480–65,520**, last price ~65,151. Shape = a long **range ~64,600–64,720
  until ≈17:15**, then a **strong impulsive up-swing 17:15 → 19:15** to ~65,500, then a **rollover/pullback
  into 20:15**. (This is a LONG-swing chart — note our scenario is short-only, so refining here may mean
  building the long mirror or judging where a short would/wouldn't have fired.)
- Chart overlays present (for context / possible replication): **Colored EMA/SMA (9, 200)**,
  **MA Shift [ChartPrime] (EMA, 40, hl2, 15, 0.5)** as the bottom histogram, plus manual arrows /
  trendlines / horizontal rays / S-R text.
- Goal: does the setup fire where a human would draw it? Tighten entry/stop/TP params to match.

**2 — Adaptive "when to get out of a caught swing" exit (trade management).** Once a good swing is
caught, choose the exit *adaptively*:
- pick the **trail EMA by the steepness / ROC of price (or of momentum)** — steeper move → faster EMA,
  shallower → slower EMA (ride longer);
- and/or **exit after N opposite-colour candles**, allowing a **larger % give-back the bigger the
  favourable move was** (asymmetric pullback tolerance scaled to the move captured).
- Belongs as new versioned `TPMethod`s in `quant/scenarios/takeprofits.py` (e.g. `roc_trail_ema@v1`,
  `asym_pullback@v1`); may need an ROC/steepness helper indicator. Ties to the `trailing`/`n_green_exit`
  family already built.

**3 — Test the 2 screenshot indicators, alone and in combos.** The two TradingView indicators shown:
- **Colored EMA/SMA (9, 200)** — a colour-by-slope MA overlay (the green/red/orange fast+slow lines).
- **MA Shift [ChartPrime] (EMA, 40, hl2, 15, 0.5)** — the bottom-pane teal/orange histogram (price-vs-
  shifted-MA deviation / momentum). Needs a faithful port (like SQZMOM/WaveTrend in `indicators/momentum.py`).
- Test **each alone**, then **in combo with WaveTrend (WT) + Squeeze (SQZMOM)** and/or **price structure**
  (HH/HL, S/R zones, 200-EMA). Likely a new notebook + faithful indicator port(s), reusing `studies_figure`.

### 2026-07-30 — Divergence lag quantified; ADAPTIVE (ZigZag) structure beats the fractal

Measured on BTC 1m, 2026-05-01 -> 2026-07-29 (128,161 bars).

**Divergence lag == `right` exactly. `left` is FREE** (those bars are already history), so an
asymmetric pivot keeps significance at minimal delay. Smaller `right` also produces MORE signals —
lag and noise trade off directly:

| left | right | lag | signals |
|---|---|---|---|
| 10 | 1 | 1 | 1727 |
| 10 | 2 | **2** | 1523 |
| 10 | 5 | 5 | 1379 |
| 10 | 10 | 10 | 1034 |

BUG FIXED: `scenario_figure` derived the divergence pivot from `struct_lr // 2`, so `STRUCT_LR=10`
silently forced a 5-bar lag the user never chose. Now explicit via `div_left` / `div_right`.

**Zero-lag IS possible but costs ~47% false positives.** `add_rsi_divergence_realtime` fires on the
running extreme vs the last confirmed swing — no lookahead, appears on the bar it becomes true.
Provisional **4300** signals vs **1523** confirmed; only **53%** are ratified by a confirmed
divergence within 15 bars. Frame it as an early warning, never as a better detector. There is no
lag-free AND accurate option — confirming a pivot requires future bars by definition.

**Structure: ATR-scaled ZigZag (directional-change events) is the right adaptive method.** Surveyed
fixed fractals, ATR/%-threshold ZigZag, efficiency-ratio adaptive lookbacks, and Perceptually
Important Points (offline only — not causal, unusable here).

| method | pivots | mean lag | max lag | up/down/side % |
|---|---|---|---|---|
| fractal lr=5 | 19,563 | 5.0 | 5 | 21 / 40 / 40 |
| fractal lr=10 | 9,994 | 10.0 | 10 | 21 / 40 / 39 |
| fractal lr=20 | 5,023 | 20.0 | 20 | 22 / 38 / 40 |
| **zigzag 1.5xATR** | 24,988 | **1.8** | 14 | 31 / 33 / 36 |
| **zigzag 2.5xATR** | 12,838 | **3.6** | 27 | 31 / 33 / 36 |

`zigzag 2.5xATR` gives MORE pivots than `fractal lr=10` at ~1/3 the lag. Lag at 1.5xATR: median **1**,
p75 2, p95 4 bars — short on sharp reversals, longer in chop (correct: chop shouldn't manufacture
structure). Regime split is also more balanced than the fractal's.
-> `add_zigzag_structure(df, atr_mult=...)` in `indicators/structure.py`; it is now the chart default
(`struct_method='zigzag'`). The fractal path stays for comparison.

### 2026-07-29 — THE ENTRY ITSELF HAS NO EDGE (the root cause of everything above)

Prompted by the right question from the user: *"the main driver of the profits should be the main
logic — or are you just looking at the secondary scenario results?"* Correct challenge; every test
until now measured entry+stop+exit **bundles**. Isolated the entry two ways, no stop and no target.

**Test 1 — drift-adjusted mean forward return.** For every raw entry signal (from `compose()`, so all
signals, not just those that became trades), forward move signed for a short, in ATR units, minus the
same statistic over all bars in that window (= the drift). `support_break_short@v1.2`:
- BULL +26%: edge **+0.08 … +0.36** ATR across horizons
- BEAR1 −24%: edge **−0.02 … −0.66** ATR  ← *negative*
- BEAR2 −28%: edge **−0.68 … +0.10** ATR (mixed)
Sign flips by regime; |t| never clears noise (max 2.15 across 54 cells tested, and those t-stats are
optimistic because the forward windows overlap).

**Test 2 — post-signal PATH (the fair test for a trailing exit).** A trailing stop harvests trending
behaviour, not mean forward return, so also measured the 60-min forward path: Kaufman efficiency of
the path after a signal vs a random-bar baseline, and MFE/MAE excursion asymmetry.
- **Efficiency delta ≈ 0.000 … 0.004 in every window for both v1.0 and v1.2.** The path after a
  signal is *exactly as choppy* as a random moment. **A trailing stop has nothing extra to harvest.**

**Conclusion: the entry contributes no measurable predictive power.** That is *why* exit choice
dominated every earlier result — when the exit rule explains the P&L, it means the entry does not.
Leverage multiplies zero edge to zero.

**The one consistent signal in the whole analysis — and it says we optimised the WRONG version.**
`support_break_short@v1.0` (the S/R-zone version) is the only piece with a consistent sign across all
three independent regimes:
- drift-adjusted 5-min edge **+0.068 / +0.038 / +0.037** ATR (BULL / BEAR1 / BEAR2) — all positive
- MFE/MAE excursion delta **+0.127 / +0.031 / +0.074** — all positive (ratio 1.04–1.09 vs base 0.95–1.02)
All of notebooks 10–12 tuned **v1.2** (no-structure). v1.2's own numbers flip sign by regime.
Effect size is small (~0.05 ATR ≈ $2/unit on BTC vs ~$6/unit round-trip at 0.7bp), so it likely does
not clear costs as-is — but if anything here is worth pursuing, it is v1.0, and the direction is
**fewer, higher-conviction entries** (it currently fires ~8–10/day), not more exit tuning.

### 2026-07-29 — Time-of-day / day-of-week: HOURS ARE NOISE, WEEKDAY PERSISTS

BTC 1m, 2025-01-01 → 2026-07-29 (826,561 bars). New module `quant/analytics/timing.py` +
`notebooks/12_time_of_day.ipynb` (`ROLL_FREQ` = the rolling cadence: 'M'/'Q'/'2W').

**Hour-of-day is NOT tradeable — do not build an hour blocker.** Four independent checks agree:
- Efficiency ratio (chop) by hour spans only **0.1127–0.1375** (22% relative); *every* hour is choppy.
- Best/worst hours **disagree across timeframes**: 1m best `[21,11,1,9]` vs 15m best `[23,6,8,19]`
  (no overlap); hour 3 is 1m-worst but 5m-best. Only hour **18** is bad on all three.
- **Quarter-to-quarter rank correlation of the hourly means: mean rho = −0.030** (5 of 6 negative,
  all p > 0.30). The ranking reshuffles every quarter.
- **Walk-forward blocking the prior quarter's worst 6 hours helped in 2 of 6 quarters** — worse than
  a coin flip. Strategy level: bear-vs-bull hourly rank correlation +0.217 (p = 0.308); only **4 of
  24** hours positive in both regimes, *below* the ~6 expected by chance.

**Day-of-week DOES persist (weak but real).**
- Weekday rank correlation quarter-to-quarter: **mean rho = +0.315**, all six ≥ 0 (0.75, 0.61, 0.21,
  0.21, 0.11, 0.00) — a clear contrast with the hourly −0.030.
- **Sunday is positive in 7 of 7 quarters** (mean follow-through +0.162 ATR vs ~0.02–0.05 for other
  days). Sign test p ≈ 0.008; t-test p = 0.047 (NOT significant after Bonferroni for 7 tests, 0.0071).
  Suggestive, not proven. Saturday is the weakest (3/7 positive, mean −0.022).
- Weekday filters on the strategy (spread 6.0, bear/bull): `all days` +0.107/−0.059 →
  `Mon+Thu+Sun` **+0.194/+0.177**, `Sun only` +0.167/+0.613, `exclude Sat` +0.135/+0.002.
  **CAVEAT: those day-sets were chosen after looking at the full sample, so the "bull" column is not
  a clean OOS test.** Only Sunday has independent support (picked on 7/7 sign consistency in the
  direction-agnostic measure, not on strategy PnL).

**Gotcha:** by-weekday stats of an *unfiltered* run ≠ running *with* a weekday filter — with
`max_open_trades=1`, blocking other days frees the slot so a different trade set is taken (Sunday was
−0.063R unfiltered but +0.167R as `Sun only`). Always re-run with the filter applied.

#### ...and the clean OOS test REFUTED it. Weekday filtering does NOT work.
Pre-registered protocol — select on **TRAIN 2025** only, evaluate on **TEST 2026-01→07** untouched;
control = score **all 127** non-empty weekday subsets on TEST (so regime cancels out).
- **Both selection rules made things worse.** ALL DAYS `expR +0.0721, +36.8%` →
  Rule A (`Mon+Thu+Fri+Sat+Sun`, picked on follow-through) `+0.0345, −0.6%`;
  Rule B (`Mon+Tue+Thu+Sun`, picked on train expectancy) `+0.0376, +2.5%`.
- **Both landed in the BOTTOM ~15% of all 127 subsets** (rank 110/127 and 107/127, where 1 = best;
  random would be ~64). Median subset `+0.0960`. So the trained picks were *worse than choosing days
  at random*.
- **Per-day sign flips: 5 of 7.** Train→test rank correlation **rho = −0.143 (p = 0.76)**.
  **Sunday: train rank 1 (+0.542) → test rank 6 (−0.013).** **Wednesday: train rank 6 (−0.224) →
  test rank 2 (+0.306).** Only Mon (and weakly Tue) kept its sign.
- Subsets containing Sunday averaged `+0.0721` vs `+0.1396` without it — including Sunday *hurt*.

**Correction to the entry above:** the +0.315 quarter-to-quarter persistence was real *in the
direction-agnostic follow-through metric*, but it does **not** translate into a tradeable weekday
filter. Sunday's 7/7 quarterly consistency did not survive contact with an unseen period. Treat both
hour-of-day and day-of-week filtering as CLOSED — negative results, do not revisit without a
materially longer history and this same OOS + all-subset control protocol.

**Method to reuse:** measure direction-agnostically (efficiency ratio, EMA follow-through in ATR
units) so market drift can't fake a result → rank-correlate consecutive periods → walk-forward the
blocking rule → only then check the strategy in a regime the buckets weren't chosen from.

### 2026-07-29 — 1-year validation of the support-break shorts: NO ROBUST EDGE FOUND

Tested the notebook-10/11 exit variants on **BTC 1m, 2025-07-29 → 2026-07-29** (525,601 bars).
Result: **the apparent winners are regime beta and/or die on costs.** Record this before re-running
the same experiments.

- **The window was a bear market: BTC −45.8%** (117,989 → 63,983). Everything here is **short-only**
  (`Scenario.side = 'short'` for all `support_break_short` versions), so a passive 1× short would have
  made ~+45.8%. Any short-only result in this window must be compared against that, not against zero.
- **SIZING BUG in my own test harness (watch for it):** `allow_leverage=True` is *not* enough —
  `max_notional_pct` defaults to **100**, which re-caps notional at ~1× equity. With a 0.25%-wide stop
  the realised risk was **0.25%**, not the configured 1%, and `ret_pct`/`sharpe`/`dd` were meaningless
  while `R` stayed valid. Set `max_notional_pct` high (e.g. 5000) for risk-based sizing to bind. Same
  75.5R went from **+0.1% to +56.7%** once uncapped.
- **Full year (correct sizing), ranked by expectancy:** trailing 2% `0.188R`, trailing 1% `0.136R`,
  rr3R `0.054`, rr2R `0.054`, bail-shaky `0.031`, bail-profit-candle `0.025`, rr1R `0.003`.
- **Split-half:** trailing is stable across both (bear) halves; **`bail: shaky` is NEGATIVE in H1**
  (−0.009R, −21.7%) and positive in H2 (+0.074R) — unstable.
- **OUT-OF-SAMPLE REGIME (2025-01-01 → 2025-07-29, BTC +26.0%): everything collapses.**
  trailing 2% `−0.079R` (−53.7%), bail-shaky `−0.041R`, trailing 1% `−0.036R` (−42.9%), rr2R
  `−0.020R`. Only `bail: profit candle` stayed positive (`+0.008R`, +10.6%). **So the trailing
  variants are directional beta, not edge.**
- **COSTS KILL THE BAIL RULES.** All the above ran at `spread=0`. At `spread=6.0` price units
  (**~0.7 bp**, deliberately optimistic) `bail: profit candle` goes **−0.0067R** in the bear year and
  −0.0225R in the bull. Its average win is only **0.25R** over ~2,600 trades, so it cannot absorb any
  friction. `trailing 1%` survives costs (+0.107R at 6.0) — but only in the bear window.
- **Refinement attempt (stricter down-gradient gate `grad_max` × `trail_pct`, spread 6.0):** exactly
  **1 of 10** cells was positive in both regimes (`grad_max=-0.05, trail_pct=2.0`: bear +0.055, bull
  +0.110) — but its neighbours flip sign (`-0.05/1.0` → bear −0.002; `-0.10/2.0` → bull −0.030).
  An isolated cell in a noisy grid is an overfit, not a discovery. **Do not trust it without a
  proper walk-forward.**

**Conclusion / next direction:** the binding constraint is that the family is **short-only**, so it
inherits market direction. Worth trying before more parameter tuning: (a) build the **long mirror**
(resistance-break-long) so both sides can trade; (b) a **higher-timeframe regime filter** (MTF EMA
bias) so shorts only fire in a confirmed downtrend — `grad_max` is a weak, same-timeframe proxy for it.

### 2026-07-29 — Scenario round 2: stop lag, level B, secondary rules

**GOTCHA worth remembering — pivot stops lag by construction.** User ran
`support_break_short@v1.2 + swing_high@v1 + rr@v1` on BTC 1m 2026-07-28 and asked why the stop sat so
far above the entry. Reproduced: entry bar 237 (`03:57`, 63284.60), `swing_last_high` = **63375.39**
(the `03:44` high), `× 1.0005` buffer → stop **63407.08**. Cause: `stop_swing_lr=12` means a pivot
needs **12 bars of confirmation to its RIGHT**, so the newest usable swing is always ≥12 bars old —
the nearer high (`03:55`, 63336.70) only confirmed at bar 238, *one bar after* the entry. **Lowering
`lr` does NOT fix this** (verified: `prev_high@v1` with `lr=3` returns the identical 63407.08). Any
pivot level has this property; it is anti-lookahead working correctly.
→ Fix = a lag-free definition. New **`leg_high@v1`**: running max of `high` since price last closed
below the EMA line (episode-restarted `cummax`), optional `stop_above_ema_only`. On that trade it
gives **63373.05** (~34 pts tighter), cutting the loss from -19.35 to -13.98. `high_of_n@v1` is the
other lag-free option.

**Level B is now a first-class column.** Each version writes `break_level_raw` (the live candidate)
and `break_level` (**latched at the first break of the episode**). The latch matters: an S/R support
steps DOWN to the next zone the instant price closes through it, so the live value stops naming the
level that actually broke — which is also why `break_mode='full_below'` returned 0 trades before
latching. `scenario_figure` draws it per trade (amber dashed, own legend group).
`break_mode = close_below` (default, the original rule) `| full_below`. Optional, default-off
`break_min_ema_dist_pct` / `break_max_ema_dist_pct` gate level B on its distance from the EMA line —
the notebook's level-B audit table prints that distance so thresholds can be chosen from real trades.

**Secondary rules = the 4th composable piece** (`quant/scenarios/secondaries.py`). Needed a real
kernel feature: "armed since THIS trade opened" is per-trade path-dependent state a global signal
array can't express. `Signals.exit_arm_*` / `exit_alt_*` + per-trade `o_armed`; arming is evaluated
before entries open, so **a trade arms only from the bar AFTER its entry** and can't inherit arming
from before it existed. Once armed, `exit_alt_*` closes it **only while in profit** (close reason
`alt_exit`). `sec_replace_tp` additionally drops the TP ladder for armed trades (stop/trailing never
affected). All flag-guarded → runs without a secondary are byte-identical (golden tests green).
`shaky_trend_bail@v1` turned the 63407 stop-out above into an `alt_exit` at 63269.30, in profit.

**Also:** `opposite_candle@v1` TP ("ride it while candles stay red, bail on the first green");
`candle_src='real'|'ha'` threaded through every candle test in the scenarios; `scenario_figure`
title/legend no longer overlap (title 14–34px, legend 79–99px, plot starts at 110px);
`zone_top@v1` now uses `break_level`, and `next_zone@v1` adds S/R zones itself — so every
stop×TP×scenario combination is runnable.

**Env gotcha:** the registered Jupyter kernels are **Python 3.9 / 3.10** while the project runs on
**3.13** — `nbconvert --execute` fails on old pandas. Notebook 10 was verified by executing its code
cells under the 3.13 interpreter instead. Registering a 3.13 kernel would fix this properly.

### 2026-07-26 — Scenario framework + EMA-gradient (earlier session)
- **`quant/scenarios/`** — new package: a run = **`Scenario` × `StopMethod` × `TPMethod` × params**,
  each `name@version`, registered, bundled into a **`Preset`** (JSON in `scenarios/presets/`,
  reloadable on any symbol/TF). `run_pieces(df, scen, stop, tp, params=…, cfg=…)` / `run(preset)` →
  `ScenarioRun`. Built on the existing engine + `RuleStrategy` (one-per-episode short rule, re-arm
  when price closes back above the EMA line) — **no kernel change, golden parity untouched.**
  - Scenarios: `support_break_short@v1.0` (core: close below smoothed 200-EMA + support-zone break),
    `v1.1` (+HH/HL structure into resistance), `v1.2` (no S/R: N red below EMA + prior-N-low break),
    `v1.3` (nearest-trough support). `entry_mode = break_close|wait_n|n_red|pullback` (the user's Q2).
  - Stops (Q1): `pct / swing_high / high_of_n / zone_top / atr`. TPs (Q3): `rr / fixed_pct / trailing /
    n_green_exit / back_above_ema / next_zone / rr_partials`. Signal-TPs write `Signals.exit_short`;
    cfg-TPs set `BacktestConfig`. **`zone_partials` (true absolute multi-zone partials) NOT built** —
    would need a per-trade TP-ref kernel branch mirroring `sl_ref_short_col` (deferred).
- **EMA-gradient indicator** `add_ema_gradient` (in `indicators/momentum.py`): `grad_line` =
  EMA(smooth) of EMA(period) — the red-dotted trend line; `grad` = ATR-normalised slope (≈±0.15 on
  BTC 1m; sign = trend direction, small threshold ≈±0.1 = flat). Scale is smaller than the
  screenshot's ±1 TradingView oscillator — cosmetic only; the threshold is the knob.
- **New conditions** (`strategies/conditions.py`): `broke_below_support` (close < prior-bar support),
  `broke_above_resistance`, `broke_below_prev_low(n)`, `n_red_below(n, level)`.
- **Viz** `quant/viz/studies.py`: `scenario_figure(run)` — one annotated chart (candles + EMA line +
  causal S/R zones + entries/stops/exits + gradient pane + crosshair); `zoom_to_trade(fig, run, i)`.
  **Notebook `10_scenario_lab`** drives it all (config → chart → zoom → variant sweep → save preset).
- **Sweep read (recent BTC 1m, in-sample, one window):** shorts get stopped often — BTC was trending
  UP, so this is the honest result and the chart shows why. Tight stops (atr/zone_top) → more trades,
  higher Sharpe than wide swing-high stops; `atr@v1 + trailing@v1` was the best risk-adjusted combo
  (~Sharpe 1.5). Not validated OOS; the point of this session was the **framework**, not an edge.

### Earlier 2026-07
- Package `quant/` + `experiments/` + `scripts/` + `notebooks/`. Legacy code removed.
- Strategies (REGISTRY): `ema_ribbon, ema_cross, rsi_reversal, macd_trend, heikin_ashi, supertrend,
  mtf_trend, key_level`. **`EmaCross` is the workhorse** for EMA-variant research (every variant is a param).
- Data sources: `binance` (PAXGUSDT/XAUTUSDT/BTCUSDT) and `dukascopy` (true spot XAUUSD/FX, working).
- Cached now: PAXGUSDT 1m/5m/15m/1h to ~2026-07-22; **Dukascopy XAUUSD 1m/5m/15m/1h/4h from 2026-01**
  (1m back to 2024-06). Re-run `python scripts/fetch_gold_dukascopy.py` to extend (resumable).

## Notebooks (what each is for)
1. `01_research_cycle` — full manual cycle (data → indicators → strategy/rules → SL·TP → sim → stats → chart → save).
2. `02_inference_experiments` — the inference layer: define an idea → sweep → interpret → pick → validate OOS.
3. `03_ema_cross_study` — answers the EMA-cross research questions Q1–Q9 via staged sweeps.
4. `04_trend_runner_leverage` — full-candle trend-runner + Exness-style leverage scaling ($1000 / 1:2000).
5. `05_simple_1m_ema_breakout` — long-only 1m: enter full candle > EMA200, exit full candle < EMA50,
   stop = previous swing low; candle chart with toggleable entry/exit/stop + trade table.

## Research findings so far (gold; validate before trusting)
Study run on PAXGUSDT, ~2025-06→2026-07, spread 0.12–0.24. **In-sample unless noted; one asset.**
- **Timeframe:** shorter wins for this idea — 1m/5m positive, 15m/1h weak/negative. Best risk-adjusted ~5m.
- **Entry:** the **"full candle beyond the EMA"** filter is what lifts it above a bare cross; 1–2
  confirmation candles good, 3+ too late, requiring candle *colour* hurt.
- **EMA period:** shorter (20) ≫ longer (200) at 5m.
- **HTF bias:** helped at 15m, **hurt at 5m** — timeframe-dependent, not a free win.
- **Heikin-Ashi:** did not help vs regular candles.
- **Session:** Tokyo/London positive, **New York worst (avoid)**, Sydney weak.
- **Exits:** a **wide fixed target (≈3R) beat trailing stops and HA/shorter-EMA "ride" exits**, which
  overtrade and bleed to costs at 1m/5m.
- **Best OOS-robust config found:** `EmaCross(ema_period=20, entry_mode='full_candle', confirm_n=2)`
  on **5m**, SL 0.6% / TP 2–3R, risk 1%/trade → **train +14% (Sharpe 1.24) / test +22% (Sharpe 1.31)**.
  Modest (PF ~1.07–1.11) → **very cost-sensitive**.
- **Long vs short (evaluate separately via `allow_long`/`allow_short`):** longs carry the edge, shorts
  lose standalone, but the **two-sided version has the best Sharpe/drawdown** (sides hedge each other).
- **Naive 1m long-only** (nb05) loses ~−90% — spread eats ~10k trades. Filters are mandatory.

**Honest caveat:** these are a proxy (PAXG), mostly in-sample, and I selected some params after
seeing results. Re-run on **Dukascopy XAUUSD** + a proper **walk-forward** before acting.

## Gotchas / footguns (read before debugging)
- **Restart the Jupyter kernel** after editing `quant/` code — a running kernel holds the old code;
  the notebook cell text is unchanged but behaviour won't update until re-import.
- **Costs:** `spread` is the bid/ask WIDTH in **price units** (gold ≈ 0.12–0.30); cost = spread × qty.
  Standard Exness account → `spread≈0.12, commission_per_lot=0`; Raw account → `spread≈0.02 + commission_per_lot`.
- **Sides:** the STRATEGY controls long/short (`allow_long`/`allow_short`); `BacktestConfig.allow_short`
  defaults True and is just an engine gate (set False only to force long-only).
- **Leverage:** return is set by **risk-per-trade** (`sizing_value`), not leverage; leverage only raises
  the size ceiling + stop-out risk. Watch `max_drawdown_pct` and count of `margin_call` closes (aim 0).
- **Single data cache** at repo-root `data/` (absolute); providers no longer write to `cwd/data`.
- **`get_ohlcv` extends** the cache when you request beyond it (don't assume a warm cache is complete).
- **Sweep + indicator params:** strategies must name indicator columns **per-parameter** (e.g.
  `EmaCross` uses `ema_entry_px_20`) — `run_grid` caches indicator columns by name, so a fixed name
  makes a param sweep silently reuse one value. (The `experiments.Experiment` path re-prepares per
  combo and is immune, but keep the convention.)
- **Charts:** overlays (trade markers, stop-loss) are added un-aggregated and AFTER the resampled hf
  traces; don't interleave `_add_static` with `_add_hf` or plotly-resampler desyncs / asserts on x.

## Bugs fixed this session (don't reintroduce)
- Notebook setup cell now re-imports `quant` after the sys.path shim (was NameError).
- `get_ohlcv` fetches the gap when the request exceeds the cache (was silent truncation).
- `.gitignore` `data/` → `/data/` (was excluding the whole `quant/data/` package from git).
- Split cache (`notebooks/data/` from cwd default) consolidated; `BinanceSource` uses absolute dir.
- `EmaCross` EMA columns are period-encoded (fixes `run_grid` ema_period sweeps).
- Spread model simplified (fixed width; dropped the wrong `spread_per_lot` widening term).
- Chart: native-candle initial window, rich trade hover, stop-loss lines, resampler monotonic crash.

## Open threads / best next steps (highest value first)
1. **Re-run the EMA-cross study on Dukascopy XAUUSD** (true spot) to confirm the 5m edge isn't a PAXG artifact.
2. **Walk-forward validation** (rolling train/test) — turn the manual OOS split into a systematic cell/util.
3. **Volatility "avoid-chop" filter** (trade only when ATR% is in a healthy band) — `EmaCross` already
   computes `atr_14`; add `vol_lo/vol_hi` fields + a `vol_regime` signal primitive.
4. **`SessionBreakout` strategy** (London/NY opening-range breakout) — a complementary, low-correlation edge.
5. Engine extensions if needed: swap/overnight financing, partial (not all-at-once) stop-out, native ATR stop mode.

## Verify / run
```bash
pip install -e .           # add "quant[data]" for Dukascopy
python -m pytest tests/    # 40 pass
python scripts/fetch_gold_dukascopy.py   # (re)fetch true spot XAU/USD, resumable
jupyter lab notebooks/     # restart kernel after any quant/ code change
```

---

## Phase A findings — gold market character (Discovery 2024-06 → 2025-08, Dukascopy XAUUSD 1m)

Cost model: spread 0.25 $/oz, slippage 1bp/side → **~2.9 bp round-trip** at price ~2740.

1. **No cheap statistical edge.** Variance ratio ~0.94 (mild mean-reversion) across 5m–120m; lag-1
   autocorr ≈ 0. Conditional-fade test: **no move-size bucket beats cost** — even top-1% extreme
   moves revert only ~2.5 bp vs 2.9 bp cost, and signs are unstable across windows. High-frequency
   momentum AND mean-reversion are both < cost. → naive RSI-fade / MA-scalp are out.
2. **Fat tails exist and are harvestable.** After a new N-bar high, MFE ≈ MAE (no directional edge)
   BUT **MFE > 2×cost in 68–86%** of cases (more at longer horizons); p90 MFE 31–64 bp. 60m-return
   kurtosis 8.5. → the raw material for **breakout/trend-CAPTURE with trailing / RR-ladder exits**
   is there; profitability must come from **exit design + selectivity**, not the entry's mean edge.
3. **Bull-market regime bias.** 58.8% of time above EMA200(15m) — gold rallied hard 2024–25.
   Long-biased backtests are flattered by this; MUST validate OOS (2026 H1) + walk-forward, and
   test SHORT side too. Median run on one side of EMA200 = ~60 min (whippy); p90 ~19h.
4. **Negative skew (−0.47).** Sharper down-moves than up → short setups may have positive-skew
   payoff; long trend-following faces occasional sharp reversals.
5. **Session:** overlap 12–16 UTC = the big moves (avg 2.7 bp/bar) but near-random (VR 0.97);
   afternoon/late (16–24 UTC) reverts more (VR 0.90 / 0.75) but too small to trade after cost.
   Hourly directional drift negligible; no day-of-week edge.

**Strategic pivot for Phase B:** de-prioritise high-frequency fade/scalp; prioritise **selective,
low-frequency breakout/trend-capture on 5m/15m with trailing / RR-ladder exits** (harvest the fat
right tail), S/R zones as entry/stop/target structure, HTF+session filters for selectivity, and
**test both directions** while staying sceptical of the 2024–25 bull bias.

## Phase B findings — trend/breakout capture family (EmaCross entry + exit matrix)

- **3-month subset (2025 Q1) looked promising**: long trailing-trend-capture (EMA50, trail ~0.3%)
  PF ~1.15-1.2, broad plateau. **Full 14-month Discovery killed it**: PF collapses to ~1.03-1.05.
- **Per-quarter: best config positive in only 2/6 quarters** (wins in gold up-quarters, loses in
  chop/down). Short side is a disaster (PF 0.7-0.8). It's inconsistent long-beta, not an edge.
- Refinements that *did* matter: **5m > 1m**, **EMA100 > EMA50** → 5m/EMA100/trail0.4 reaches 5/6
  positive quarters, PF 1.12, +10.5%, DD 5.9%. **HTF trend filters did NOT help** (removed trades
  without improving quality).
- **DECISIVE BENCHMARK:** vs buy-and-hold gold over Discovery (+48.2%, Sharpe 2.14), the best
  strategy makes **+10.5%, Sharpe 1.11**, 76% time in market. **It underperforms holding on BOTH
  raw and risk-adjusted terms.** → the trend-capture family is expensive diluted beta, not alpha.

**Deeper problem:** Discovery (2024-06 → 2025-08) is a near-monotonic gold BULL (+48%). On such a
sample, any long strategy just tracks the trend, any short loses, and **nothing intraday beats
buy-and-hold** — the sample can't distinguish timing-alpha from beta. "Profitable" must be
redefined as **beat buy-and-hold risk-adjusted** (or protect capital in the OOS/other regimes),
which is a much harder and different target than a standalone positive backtest. Decision point
before continuing.

## Goal redefined (user decision)

Beating buy-and-hold is OFF the table (impossible on a monotonic bull; can't distinguish alpha
from beta). New target: a **controlled-risk absolute-return system** — market-neutral or
capital-protection — judged on **Sharpe / Sortino / max-DD / consistency across quarters & OOS**,
with positive expectancy NET of the 0.25 cost. Trade count can be low; selectivity + defined
risk/reward is the path. First test: symmetric S/R (long at support, short at resistance, stop
beyond the zone, RR target) — structural, defined-risk, not pure beta.

## Phase B breakthrough — the edge lives at HIGHER timeframe (1h/4h)

Testing genuinely different families first confirmed the cost wall intraday:
- Symmetric S/R mean-reversion: PF 0.63-0.71, clear LOSER (bounce doesn't beat cost).
- Opening-range breakout (NY): PF ~1.00, break-even net of cost (short side faintly +).
→ At 0.25 cost (~2.9bp), NO intraday family beats cost.

**But cost is a FIXED per-trade tax — negligible when a trade rides a multi-day move.** At 1h/4h,
long trend-capture (EMA breakout + % trailing) works:
- **4h EMA50 sl/trail 2%: Sharpe 3.22, PF 5.6, DD 3.4%, +19.3%, 6/6 quarters +, 22 trades.**
- 1h EMA50 2%: Sharpe 2.79, PF 2.67, 6/6q. | 1h EMA20 1%: Sharpe 2.26, +29%, 119 trades, 6/6q.
- vs buy-hold gold (Sharpe 2.14): these **beat it RISK-ADJUSTED** (higher Sharpe, DD 3-7% << gold's)
  — satisfying the controlled-risk goal even though raw return (+19-29%) < buy-hold (+48%).

**CAVEATS (must validate):** (1) still LONG-only / bull-dependent — short side loses badly; needs
OOS (2026) + ideally a bear regime. (2) best configs have few trades (22-37) → overfit risk; prefer
higher-trade 1h configs (~120 trades) for robustness. (3) Sharpe 3.2 on 22 trades likely optimistic.

**Next:** focus Phase C on 1h/4h trend-capture — sweep the full exit matrix (trailing/RR/BE/
time-stop) + a trend-regime filter, rank by consistency×Sharpe×trade-count, then Selection then
lockbox OOS.

## Phase C/F — FINAL VERDICT (the lockbox caught it)

Phase C exit-matrix sweep on 1h/4h: huge robust plateau (179/215 configs Sharpe>1.5 & PF>1.3);
winners = tight stop (1-2%) + RR-3 take-profit. Held on Selection (OOS#1, 2025-09→2026-01):
PF 2.5-3.1, Sharpe ~5, DD ~7%. Looked like a validated controlled-risk edge.

**Then the LOCKBOX (2026-02→06) — which is the ONE period gold FELL (-16.9%) — failed both frozen
finalists:**
- A (EMA50 tight+trail+RR3): -5.1%, PF 0.77, DD 13.5%  (risk mgmt limited the bleed)
- B (EMA20 stop+RR3):        -19.3%, PF 0.50, DD 23.4%
Cost stress (0.30) barely changes it — cost was never the issue at 1h.
Walk-forward whole span: 8/10 quarters positive, but the 2 losers = the 2026 downturn quarters.

**Conclusion:** what we found is well-risk-managed **long-only gold BETA**, not alpha. It makes money
when gold rises (Discovery + Selection, both bull) and loses when gold falls (lockbox). The rigorous
lockbox (a period the strategy was never tuned on, which happened to contain the regime shift)
PREVENTED deploying a strategy that would have lost real money in 2026 — which every in-sample and
Selection test missed. Config A's tight stop/trailing did contain the drawdown (-5% vs gold -17%),
so risk management is real, but the entry is beta.

**No validated regime-independent controlled-risk edge exists in this 2-year (mostly-bull) sample.**
To build/validate one that survives bear+range REQUIRES the deeper Dukascopy history (2003-2024) —
the option previously declined. Otherwise: treat any long-gold trend system as beta, size it as
such, and do NOT trust bull-only backtests.

## Deep-history verdict (2005-2026, 1h, all regimes) — DEFINITIVE

Fetched Dukascopy XAUUSD 1h+4h back to 2005 (410 -> 4000, bull/bear/range).
- **Trend-following (both directions), 22yr: net -6258, positive 8/22 yrs.** BULL +2276, RANGE -6504,
  BEAR -2029. Shorts total -6900 — LOSE EVEN IN THE 2013 -28% CRASH. No trend edge exists at 1h.
- **User's ride-the-EMA idea** (enter above EMA200, ride till cross under smaller EMA): PF 0.98-1.06.
  The "low win-rate, win big" mechanic is real (30% win, big winners) BUT nets positive only via bull
  (+5475 bull vs -2848 bear+range). Bull-beta.
- **EMA-cross continuation base rate = 52% (coin flip).** A full EMA cross carries ~no directional
  info net of cost. The "price always continues" intuition is false over 22yr.
- **Adaptive macro-direction filter** (long above / short below daily EMA200): net +14875, PF 1.14,
  but ALL from bull longs (+23634 bull; RANGE -7348, BEAR -1410; shorts still -8357). Concentrates
  beta, doesn't create a regime-independent edge.

**FINAL:** No profitable, regime-independent, controlled-risk intraday/short-swing gold strategy
exists in 22 years at 0.25 cost. Every 'winner' is long-gold BETA that pays only in bull markets;
shorts never work (gold spikes up, drifts down). The only honest artifact is a LONG-ONLY,
macro-filtered (daily EMA200) trend overlay — a low-drawdown way to hold gold in uptrends, sized as
beta, NOT alpha. Mean-reversion/scalping lose to the fixed cost. Adaptation cannot manufacture an
edge that isn't in the data.

## BREAKTHROUGH — conditional entry + let-winners-run (user was right to push)

Aggregate tests said "no edge"; that was too COARSE. Slicing the EMA-cross continuation by context,
with IS(2005-18)/OOS(2019-26) persistence, revealed durable pockets: US-pm(16-21) & Asia(0-7)
sessions, macro-uptrend (EMA200 rising), higher-low structure — each small but OOS-persistent.
Open-space/S-R proximity did NOT persist (data-mined).

**The exit was the other half.** Same conditional entry, capping winners (RR2) → Sharpe 0.27,
IS-negative. LETTING WINNERS RUN (trailing 2-2.5%) → the edge appears. Final strategy:

  ENTRY (1h): 2 closes above EMA50  +  session in {US-pm 16-21, Asia 0-7}  +  EMA200 rising
              +  higher-low structure (swing_last_low rising)   [one per episode, long only]
  EXIT: 0.5% initial stop, 2.0-2.5% TRAILING stop (ride winners), no fixed TP.

Full 2005-2026: **+503% (trail2%) / +720% (trail2.5%), PF 1.6-1.8, Sharpe 1.07-1.18, maxDD 25-29%,
15/22 years positive.** Robust: trail 2/2.5/3% all work (plateau); positive IS AND OOS; positive in
BULL(+44k) AND RANGE(+10k); only mildly negative BEAR(-4k, filter minimises exposure); survives
spread 0.30; 68% of profit survives excluding 2025.

HONEST CAVEATS: still LONG-only (a conditioned trend-capture, not market-neutral); Sharpe ~1.1 &
DD ~26% = a real trend system, not a holy grail; 36% win rate (must stomach long losing streaks);
session condition was selected on IS (mild bias, but IS/OOS/regime/plateau evidence is strong).
Both of the user's instincts were correct: (1) condition by time/structure, (2) small win-rate/win-big.

NEXT: formalise as a RuleStrategy + notebook; final walk-forward + lockbox; adaptive re-optimisation.

## EMA-crossover sweep (Stage 1) — findings

Swept fast×slow pairs (10-300) × TF(1m/5m/15m/1h/4h) × exit(opposite-cross vs trailing) × direction,
cost 0.25, gold.
- **Opposite-cross exit = dead everywhere** (whipsaw). Only TRAILING exits produce positives — the
  exit does the work, not the crossover entry (consistent with all prior findings).
- **Plain crossovers marginal**: best raw 1h 50x200+trail = PF 1.33, Sharpe 0.66. Short side loses
  (gold). Long-only lifts it to PF 1.61.
- **Session filter (US-pm 16-21 / Asia 0-7) is a robust improvement**: 1h 50x200 long+session+trail
  -> PF 1.90, Sharpe 0.90, **DD 11.4%**, positive IS+OOS AND bull/range/bear. A PLATEAU of good 1h
  pairs (50x100 PF1.86 Sh0.95 DD17; 50x200; 100x300 DD10.4; 20x100; 20x200) — not a spike.
- **Candle-confirmation (2-green) OVER-filters** the crossover (it already implies momentum) -> kills it.
- **Small TFs (1m/5m) show Sharpe 2.3+ but ONLY on the 2024-26 BULL sample** (no deep small-TF data)
  -> treat as bull-beta, UNVALIDATED. 15m weak.

**Best crossover strategy:** 1h EMA 50x100 or 50x200, LONG-only, US-pm|Asia session, 0.5-1% stop +
2% trailing. Comparable to the earlier '2 closes>EMA50' strategy but LOWER drawdown (11-17% vs 25%).
Session/time-of-day genuinely helps; short side and candle-confirm do not.

NOT yet done: band-width / cut-through-rate, day-of-week, MTF-crossover (fast on 1TF vs slow on
higher TF), adaptive walk-forward re-optimisation. Small-TF needs deep data to validate.

---
---

# SESSION 2026-08-24 — systematic strategy search, then the pattern libraries

Everything below supersedes the exploratory notes above. Read
[`WHAT_WORKS.md`](WHAT_WORKS.md) first for the verdicts and
[`STRATEGY_SEARCH_LOG.md`](STRATEGY_SEARCH_LOG.md) for the evidence; this is the working context.

## The headline

**No entry rule tested in this project has a validated edge**, and the binding constraint is
arithmetic rather than signal quality. Spread is **10.8% of one R** on BTC 1m at a 1.5xATR stop,
which requires a **36.9% win rate at 2R** to break even; every entry family measured **31-35%**.

## Methodology rules now in force (each earned by a wrong result)

1. **Difference every forward-return screen against a within-day-shuffled null**
   (`experiments/null_control.py`). Two independent, plausible control schemes both MANUFACTURED
   edges of exactly the size being hunted; shuffled data with no structure produced larger ones.
2. **Every entry competes against a metronome** — `time_entry_{long,short}@v1` enters on a fixed
   schedule with no signal, through the same stops, targets, costs and windows. Most "real" entries
   lose to it.
3. **Count survivors against chance** (`n_configs x 0.5^n_windows`, and use the right binomial tail
   for "k of n windows" filters — getting this wrong once made 6 survivors look like 15x chance when
   it was 1.35x).
4. **Trim the top K trades, not just the top one.** Fat-tailed payoffs pass every conventional gate;
   deleting the best 10 of 600-2,300 turned every Phase-3 survivor negative.
5. **Bootstrap per window, never pooled.** Pooling showed `p_neg ~ 0.0001` when no individual
   window's lower bound cleared zero.
6. **A gate the metronome also passes is not a gate.** Rotating out-of-sample was passed by a random
   entry with a trailing stop, which retires that test for fat-tailed payoffs.
7. **Judge a filter at constant trade count.** Apparent edge and sample size moved in opposite
   directions almost monotonically; a 7-trade configuration scored +1.49R.
8. **Balance the window set before trusting a directional result.** Three windows from one falling
   market cannot separate "short edge" from "short beta" — this retracted the eventual winner.
9. **Measure capture before optimising exits.** Fixed targets already capture 87-93%; the real leak
   was that 30% of trades reaching +1R end up losing.
10. **Check ATR-normalised results in PRICE terms.** A "1.79x expansion after quiet" was entirely the
    denominator shrinking. The pattern-expansion result was re-checked this way and survived.

## Window sets

`experiments/phase9_long_fair_test.WINDOWS` is the **balanced nine-window cycle** (BTC 15m,
2022-2026): five bull (+26% to +84%) and four bear (-16% to -57%). Use this, not the old three-window
set from `search_harness.make_windows`, which was 2/3 bear and produced a retracted result.

## What was built

* `quant/indicators/levels.py` — prev-day/week/session levels, opening range, session VWAP + bands,
  volume features (first use in this project), round numbers, `level_events()`.
* `quant/indicators/candle_patterns.py` — 62 candlestick patterns.
* `quant/indicators/chart_patterns.py` — 19 chart patterns over fitted trendlines.
* `quant/strategies/regimes.py` — regime conditioners with rolling-quantile thresholds.
* `quant/scenarios/entries.py` — 12 entry families, each long AND short, incl. the metronome.
* Engine: `max_bars_in_trade` time stop; a TakeProfit closing 0% now still moves the stop (that was
  silently inert, so "breakeven at 1R" did nothing). Golden parity preserved throughout.
* `experiments/mgmt_sweep.py` — prepares an entry once and reuses it; identical trades to
  `run_pieces`, ~9x faster.

## Bugs found the hard way — worth not repeating

* **`EntryBundle` cached under a prepare-only key** made every variant run with the FIRST variant's
  trigger and threshold. 288 configs returned deltas of *exactly* 0.0000, which reads as a clean
  negative rather than a failure. Locked by `test_sweep_shares_frames_without_leaking_params`.
* **`add_candle_patterns` called twice** left duplicate columns; `df[col]` then returns a DataFrame
  and every boolean test silently misbehaves — named-subset entries produced ZERO trades, no error.
* **Chart patterns called any two pivots a trendline.** Two points define a line exactly, so every
  pair "fit". Now RANSAC + envelope with a touch requirement.
* **An open Jupyter autosaved a stale notebook over a fix, and `git add -A` committed the revert.**
  Check the diff when committing alongside an open notebook.

## Current state of the pattern work  (rewritten 2026-08-24 evening)

### The de-duplication lookahead — read this before trusting any older pattern number

`_dedupe` ranked every detection globally by how well-formed it was, so a pattern confirming at bar
5,000 could delete one that had already fired at bar 2,997. **A past signal depended on future bars.**
Fixed in `1bfd5a8`; overlaps now resolve in confirmation order, which is also what a trader
experiences (the earlier signal is already taken and cannot be un-taken).

The truncation test missed it for a year because it checked ONE boundary at default sparse settings,
where no overlap clash ever straddled that point. Now parametrized over six boundaries at settings
dense enough to generate overlapping wedges, plus an assertion that the fixture really produces them.

What it was worth, BTC 15m 2022H1, `rising_wedge` at its own best settings: detections 67 -> 83,
drift-adjusted move **1.34 -> 0.53 ATR**, hit rate **56.7% -> 51.8%**. At phase 12-14 settings across
all nine windows, **21% of firings changed** (rising_wedge 45%, symmetrical_triangle 55%).

### The verdict, from the clean re-run

The metric itself is sound: on within-day-shuffled bars the same 108-setting grid scores **+0.011**
with 51.0% of cells positive, so a positive result on real data is signal, not measurement artifact.

**Direction is dead, three independent ways.** Paired against its own shuffled twin per window,
**0 of 13** patterns beat the null in >=8 of 9 windows (chance 0.3; best three reach 7 of 9, p=0.09).
Median hit rate **0.480 real vs 0.500 null** — real data is WORSE than shuffled. The real hit rate
exceeds 50% in **1 of 9** windows.

**Expansion survived and grew.** Forward 20-bar range against a null of ~0.97: triple_bottom **1.42**,
triple_top 1.25, symmetrical_triangle 1.22, head_shoulders 1.21, inverse_head_shoulders 1.18. The old
figure was 9-32%; it is now 18-42%. Removing the hindsight de-dup STRENGTHENED it, consistent with the
old path diluting the effect by keeping shapes selected after the fact. **A chart pattern says a big
move is coming, not which way.**

Effect size is 0.17-0.36% over 20 bars against a 0.007% spread — **10-25x the cost floor**. Unusually
for this project, cost is not the binding constraint here; the sub-50% hit rate is.

### "Best settings per pattern" has no stable answer — this is the methodology lesson

Re-running the identical grid on the fixed detector **moved the winning cell for 13 of 13 patterns**,
including patterns whose rank correlation across all 108 settings is 0.98-0.999. The surface is flat
and the argmax is decided by noise. **Never hand over a per-pattern argmax table.**

`experiments/phase15b_pattern_controls.py` therefore selects settings on SAMPLE SIZE (outcome-blind:
strictest setting still yielding >=10 detections/window in all 9 windows), with the quality knobs taken
from the pooled scan over 13 patterns x 9 windows. That scan independently landed on
**min_touches=3**, and the planted **min_touches=2 control now scores WORST** — so the touch
requirement is doing real work, which it was not able to show before the fix.

### Methodology rule 11 (new)

**Re-run the whole search after fixing a detector bug, and compare the argmax, not just the mean.** A
21% perturbation of the signal set left rank correlations at 0.98+ while relocating every single
winner. Stability of the ranking says nothing about stability of the optimum.

## Detector geometry work (2026-08-25) — two bugs from a rendered chart, then two new families

Both bugs were found by LOOKING at a chart, not by a test. Worth remembering: the test suite was
green throughout, because neither defect violates an invariant anyone had thought to assert.

### Bug A — the dots were not touches

`_best_line` computes the RANSAC inlier mask that decides which pivots the boundary is fitted
through, then **discarded it** and returned only the count. The row published `pivot_i` (the whole
lookback window) and `pattern_figure` drew that with the hover label "<pattern> touch".

Measured on BTC 1m over five days: **210 dots for 106 real touches** — half the dots marked a swing
touching nothing. Across all patterns on 15m the trendline shapes were drawing **42-63%** spurious
dots. `_Fit` now keeps its inliers; the shapes table publishes `touch_i` / `touch_price` / `touch_t`;
the figure draws those. Level shapes (H&S, double/triple tops) have no fitted lines, so their
defining extremes ARE the touches and they legitimately draw 100% of their pivots.

### Bug B — symmetrical triangles were not symmetrical

The test was only "upper falls, lower rises, converging". Nothing tied the two slopes together, so a
boundary falling at **-12.9** against one rising at **0.76** qualified. Ratios reached **17:1**,
median 3.3. Added `slope_sym_max` (default 2.5) and applied it to broadening formations too, where
ratios reached 10:1 — a megaphone is symmetric by definition. Same chart: 16 triangles -> 10, worst
ratio 2.22.

A shape that converges but fails the bound is **dropped, not reclassified**: it is not flat-topped or
flat-bottomed either, so it is not a classical named pattern.

### New: CHANNELS (`channel_up`, `channel_down`, `channel_flat`)

Two PARALLEL boundaries holding a roughly constant width. `width_tol_frac` (0.25) IS the parallelism
test — if the gap is the same at both ends the lines are parallel, and "fixed size with some margin
of error" is exactly that number.

Adding them exposed a THIRD latent bug: `converging` meant only `w1 < w0`, any hair of narrowing, so
**a dead-parallel channel was being emitted as a wedge**. `converge_min_frac` (0.25) now requires a
shape to actually narrow, which makes channels and wedges mutually exclusive by construction. Wedge
counts fell 32->29 and 27->21, broadening 10->6 and 12->6 — those were the degenerate ones.

Channels also fixed the FLAG model. A bull flag is textbook a counter-sloping channel after a pole,
but the only flaggable shapes were rectangles, so only perfectly flat flags could ever be found.
`_FLAGGABLE` now includes channels, with an up-channel after an up-pole correctly NOT a flag.

### New: TRENDLINES (`quant/indicators/trendlines.py`)

One fitted line, not a closed shape. `add_trendlines` maintains the live support and resistance line
bar by bar and flags `tl_break_up` / `tl_break_dn` on the close through it; a broken line is retired.
Same RANSAC + envelope fit and the same causality rule (published only from the bar its last pivot
CONFIRMED). Verified causal by truncation at three points.

One bug caught while building it: a line SUPERSEDED by a better fit never had its `end_i` set, ran to
the end of the chart, and extrapolated to endpoints like **-125,741** on a 60,000 instrument. Same
extrapolation trap the pattern targets already guard against.

### Calibration for the new shapes

Channels were added after the Phase-15 sweep, so their settings were picked by the SAME outcome-blind
rule applied afterwards (strictest setting still giving >=10 detections per window across the nine
windows): `atr_mult=2.5, min_span_bars=100`, giving minima of 20 and 18 per window. **`channel_flat`
clears no setting** — BTC almost never holds a strict fixed-width sideways band for 100+ bars. That is
a property of the instrument, not a detector failure, and it is documented as such.

`TUNED_SPECS` is now 16 entries. Tests: 302 passing.

## Shape-quality audit (2026-08-25) — `experiments/pattern_quality_audit.py`

Built because three detector bugs in a row were found by LOOKING at a chart while the suite stayed
green: every existing test asserts an INVARIANT (causality, subset relations, monotonicity) and none
asserted that a shape RESEMBLES ITS OWN DEFINITION. Six checks, each with a pass criterion derived
from the pattern's definition. Run over the nine windows on **BTC 15m, BTC 1h and XAUUSD 15m** —
4,026 shapes.

### What passed, and it is worth knowing these are now measured rather than assumed

* **Causality: 0 mismatches** over 12 truncation points x 9 windows x 3 instruments, on REAL data.
  The suite only ever truncated a synthetic random walk.
* **Definitional contract: 100%** on all 16 patterns, all three runs.
* **Scale invariance CONFIRMED.** Median containment differs by at most **0.006** between BTC near
  $60,000 and gold near $2,000, per pattern. The detector really is ratio-based; nothing absolute
  leaked in. Same for 15m vs 1h.
* **Touch residuals 0.13 median** against the 0.6 ATR tolerance that admitted them — the fits are not
  being dragged to the limit, which is what you would see if the tolerance were doing the work.
* Trendlines: zero off-chart endpoints, zero touch-count mismatches, zero breaks on the wrong side.

### Three findings that came out of it

1. **LEVEL SHAPES ARE LOCKED AT EXACTLY 1:1.** For double/triple tops and bottoms and both
   head-and-shoulders, `pattern_target` is the neckline plus the height and `pattern_stop` is the
   extreme that height was measured from — so reward IS risk, by construction. Measured
   reward-to-risk 1.000 with **zero variance across all 1,936 level-shape detections**. With a 0.48
   hit rate that pairing is a guaranteed loser, and it is 48% of everything the library detects. Not
   a bug (it is the textbook measured move) but it was undocumented; `pattern_target@v1` now says so.
   The fitted-boundary shapes are fine — their stops come from real swings and R:R runs 1.4-3.7.

2. **EXTRAPOLATION IS THE TRIANGLES' PROBLEM.** `max_wait=150` lets a shape wait that long for its
   break, and the boundaries are extrapolated the whole way. Split by draw distance:

   | drawn past last pivot | n | containment | below 0.80 | width drift |
   |---|---|---|---|---|
   | short | 239 | 0.990 | **0.0%** | 0.085 |
   | long  | 226 | 0.913 | **32.7%** | 0.452 |

   Same detector, same patterns — only the extrapolation differs. Channels are immune (drift 0.006:
   parallel lines stay parallel); converging shapes are not. **Proposed fix, NOT yet applied because
   it changes what confirms and would invalidate the calibration and every phase result: expire a
   converging pattern once price passes a fraction of the way to its APEX**, which is also the
   textbook rule.

3. **The audit had a hole in its own verdict** — `rr_ok` was computed by check 4 and never consulted,
   so extreme reward-to-risk could not fail the run. 18 of 4,026 shapes (0.45%) sit outside the
   0.2-20 band, worst 41.6, all wedges and channels. Now wired in, along with a triangle-containment
   gate.

## Correctness pass on the detector (2026-08-25/28)

Driven by the shape-quality audit and the contact sheet. **Five defects**, each surfaced by a
MEASUREMENT rather than by reading code, with the test suite green throughout — every existing test
asserted an invariant and none asserted that a shape resembles its own definition.

1. **Converging shapes drawn and confirmed past their APEX.** Beyond it the upper boundary sits below
   the lower one and the shape is inverted. `max_apex_frac` (0.75) constrains exactly the right family
   for free: channels are parallel (no apex) and broadening shapes met theirs in the past.
2. **Shapes that did not contain their own price action.** The apex limit alone does not bite when
   convergence is slow. `min_containment` (0.80) is the direct statement instead of a proxy, checked
   at the break where every bar is already past, so no lookahead. Worst containment **0.309 -> 0.810**,
   shapes below 0.80 **18.3% -> ZERO**, and detections went slightly UP because rejecting a malformed
   shape lets a better overlapping one survive de-duplication.
3. **Requesting a subset of patterns silently lost shapes.** The flag rename ran unconditionally, so a
   channel relabelled `bull_flag` was dropped by the `not in hits` filter instead of staying a
   channel. Channels-only returned 21 where channels+flags returned 21 channels plus 36 flags, and the
   count moved with `pole_mult` — a parameter unrelated to channels. Now stable at 55.
4. **TUNED_SPECS covered 16 of 22 patterns**, so `chart_pattern_shapes_tuned` never requested
   rectangles, flags or pennants and they showed zero detections — not because none exist but because
   nothing asked for them.
5. **Degenerate stops.** On a long, steeply rising wedge the rising lower boundary catches up with the
   highest high, so the stop landed a hair from the break: reward-to-risk **585:1** on gold. Being on
   the correct side of entry was tested; being a meaningful DISTANCE from it was not. `min_risk_frac`
   (0.05), which is equivalent to capping R:R at 1/min_risk_frac since the target is one height away.

Trendlines also gained identity: a refit used to spawn a whole new line record with a reset `born_i`,
which is why 16% of lines lived under 10 bars. Median life **55 -> 92 bars**.

### Audit verdict after the fixes

PASS on **BTC 15m, BTC 1h and XAUUSD 15m** — 4,077 shapes. Zero causality mismatches over 12
truncation points x 9 windows x 3 instruments, contract 100%, zero trendline invariant violations.
**Scale invariance confirmed**: per-pattern median containment differs by at most 0.006 between BTC
near $60,000 and gold near $2,000.

### Recalibration

The new gates reject shapes the old settings were calibrated to produce, so only 7 of 22 patterns
still cleared the >=10-per-window floor. `experiments/recalibrate_tuned_specs.py` re-derives by the
identical outcome-blind rule (count only, never forward returns). **11 of 22 clear it**; the other 11
are marked `# rare in BTC 15m` and set to the most permissive combination — reported as rare rather
than loosened until they appear, because manufacturing detections by relaxing geometry is the failure
this whole line of work exists to prevent.

`TUNED_COMMON` shrank to the knobs the pooled scan genuinely fixed for everything
(`min_touches`, `line_tol_atr`); `min_height_atr` moved into each entry, since 11 of 22 override it
and a "common" constant half the entries contradict is a lie about the data.

**The phase 12-15 research numbers are now STALE** — they were measured before these gates. Given the
verdict there was comprehensively negative and the goal here was correctness, they were not re-run.

## Drawing defects found from a rendered chart (2026-08-29/30)

The user opened a chart and found three things wrong that the audit had passed. Six defects behind
them, and — worth recording — **two of the three "failures" the new audit checks first reported were
flaws in the CHECKS, not the code.**

### The six defects

1. **Trendlines drawn from `born_i`**, which is after every pivot they are fitted through, so ALL 36
   lines in the sample had their touch dots outside the drawn segment. Now drawn from the first touch.
2. **Zero-life lines.** Several pivots can confirm on one bar, so a line could be born and superseded
   before ever publishing. Those were still drawn across 343 bars; the worst sat **71 ATR** from price.
   A line that never published is now dropped.
3. **Broken lines resurrecting.** A retired line was refit from the same pivots a bar later, which is
   why consecutive lines shared a `start_i` and differed in slope by under 5%. `retired` now
   remembers touch-sets: "a broken line is retired" has to mean it stays retired.
4. **Converging shapes did not close.** Boundaries stopped at the break, so a triangle read as two
   lines heading toward each other. They now extend to the APEX.
5. **Level-shape dots on the wrong side.** A triple top's pivot list carries its three highs AND the
   two troughs that set the neckline; all were drawn as touches, putting **33-40% of dots on the low
   of a candle**. `_touch_pivots` now keeps only the side the pattern is named for.
6. **"Equal" tops that were not.** Equality was checked only between ADJACENT pairs and scaled by the
   whole pivot window's range, letting three tops sit **14.8 ATR apart**, 65% of the shape's height.
   Now the FULL SPREAD must fit inside `level_tol_atr`, whose default is DERIVED not tuned: a level
   is a horizontal trendline, so 2 x `line_tol_atr`.

Plus one real anomaly the new checks caught: **support and resistance could CROSS** — one bar in
~156,000 had support above resistance, letting a single bar break both ways. The weaker line now
gives way.

### METHODOLOGY RULE 12 — audit a rule in the rule's own frame of reference

The new checks reported 8 dots off their line and 38 lines far from price. Measured correctly: **0
and 0**. The dot check used the ATR at CONFIRMATION when the fit used the ATR at FORMATION; the
distance check used the window-median ATR when the retirement rule uses the local one. This is the
same mistake the audit already made once with the contract frame, three times in total. Getting the
frame wrong makes a check STRICTER than reality and manufactures defects — the safe direction to be
wrong in, but it cost two rounds of investigation.

### Audit state

PASS on BTC 15m, BTC 1h and XAUUSD 15m: 3,508 shapes, **21,763 drawn dots with zero off their line
and zero on the wrong side**, zero causality mismatches, all trendline invariants zero. Two new
checks now gate the verdict — every drawn dot must sit on what it marks, and every drawn line must
stay near the price it describes. 317 tests.

## In flight — trendline settings search

`experiments/trendline_settings_search.py`, results read by `notebooks/16_trendline_research.ipynb`.
144 settings x 3 timeframes (1h/15m/5m) x 2 instruments x 9 windows, ~3 hours.

Four stages kept apart: QUALITY (outcome-blind, and the only stable answer), SCREEN (null-differenced
with a matched control), MULTI-TIMEFRAME, CONFIRMATION on the second instrument.

Three sizing decisions came from measurement rather than assumption, and are worth keeping:

* **The obvious MTF test is unanswerable at this event rate.** Requiring a break on BOTH timeframes
  gives 0-1 events: 1h yields ~6 up-breaks in six months. Reporting that as a null result would have
  been reporting arithmetic as a finding. The higher timeframe now supplies a STATE (its line sloping
  with or against the break), splitting hundreds of events.
* **1m is excluded.** Its cache covers only part of the nine-window span, so it turned a compute job
  into 1,052 network pages per window — four hours of fetching before any measurement — against a
  10.8%-of-R cost floor no entry family here clears. `prewarm()` now touches every cache up front.
* **The grid was cut 324 -> 144** after measuring 0.22s per detection per 4,400 bars: at 324, stage 1
  alone ran 5 hours. Cheap to cut, because the argmax of the score surface is known to be noise.

## Trendline settings search — RESULTS (2026-08-30)

`experiments/trendline_settings_search.py`, 144 settings x 3 timeframes x 2 instruments x 9 windows.
Ran in **72 minutes**, against a 3-hour estimate — the cost model built at 324 combinations
over-predicted, so trust the measurement over the extrapolation next time.

### Settings (stage 1, outcome-blind) — stable, but read the caveat

Every selection converged on `min_touches=4, line_tol_atr=1.0, min_span_bars=80`, with `atr_mult`
varying by timeframe: **1h -> 2.5, 15m -> 3.5-5.0, 5m -> 5.0**. Slower timeframes want a finer zigzag
because they have fewer bars to find swings in.

**CAVEAT, and it matters: `min_touches=4` was chosen by the tie-break, not by being better.** The
selection rule takes the STRICTEST setting that still clears the sample floor, and 4 is stricter than
3. On the gate itself 3 passes **80.1%** of the time against **53.5%** for 4. So the honest label is
"the strictest that still works", not "the best". `min_span_bars=80` and `min_touches=4` are also the
maximum values in the grid, so stricter settings were never tested.

Pass rates by knob: `atr_mult` 2.5=92% / 3.5=70% / 5.0=39%; `line_tol_atr` 0.4=54% / 1.0=80%;
`min_span_bars` and `break_buffer_atr` are flat (66-67%), so neither is doing much.

### Direction (stage 2) — dead, consistent with everything else here

* hit rate above 0.50 in **36% of 102 cells** — BELOW the 50% chance rate — median exactly **0.5000**
* 56 of 102 cells beat their shuffled null: **55%, chance 50%**
* positive AND consistent in >=8 of 9 windows: **2, chance expectation 2.0**
* worst on 5m: 22.5% of cells above a coin flip, median hit 0.4896

### Multi-timeframe (stage 3) — INCONCLUSIVE, and must not be reported as negative

The redesign (HTF slope as a state rather than requiring two breaks) still lacks power: a
higher-timeframe line is live on only **3-22% of bars**, so classifying lower-timeframe breaks by it
produced **5 classified events against 1,705 unclassified**. The question is unanswered, not answered
in the negative. Answering it needs either a state that exists on most bars (an EMA slope, a
structural bias) or far more data.

## Chart viewer (2026-08-31) — notebook 15, and three lessons worth keeping

`quant.viz.pattern_figure` gained the controls needed to actually READ a dense chart. What matters
here is less the features than what building them revealed.

### WARM-UP HELPS MOST INDICATORS AND HURTS S/R ZONES

Loading history so trendlines, zones and a 200-EMA have something to stand on is right for almost
everything — and wrong for S/R zones. The zone tracker keeps the `max_zones` most-touched levels,
and in a trending market those are all OLD. Measured on BTC 5m running 66k to 82k with a two-month
warm-up: **1 of 40 zones was anywhere near the price on screen**. With a 2,000-bar lookback, 38 are.
`zone_lookback_bars` therefore builds zones from a BOUNDED history ending at the view, deliberately
different from every other indicator on the chart.

Two related traps in the same code: `max_zones` caps zones held SIMULTANEOUSLY, not rows — each zone
emits a row per price revision, so 40 zones produced 1,366 segments and the legend read "S/R zones
(767)". Drawing every row also stacks a zone's whole history of slightly-different levels; only the
LAST revision is the level in force.

### WARM-UP SHOULD BE COMPUTED, NOT DRAWN

The browser was handed all 20,161 candles to display 2,593. Everything is now calculated on the full
frame and drawn from `view_start` — 87% fewer points, plus patterns that confirmed entirely inside
the warm-up and trendlines that died before the window opened are dropped.

### PLOTLY CAN CASCADE, THROUGH THE LAYOUT PATCH

A dropdown of 130 entries is no more readable than the overlapping lines it replaces. Plotly has no
native cascading menu, but a button's `update` method carries a LAYOUT patch alongside the trace
patch, and a menu's buttons are a layout property — so the family menu rewrites
`updatemenus[1].buttons`. Picking "support trendline" leaves the instance menu showing only support
trendlines.

Also added: EMA overlays (on by default — they were previously added as `legendonly`, so they
appeared in the legend and nowhere else), and a STAR at each pattern's confirmation bar with the bar
count since its last pivot in the hover. That lag is large and was invisible: median 15 bars on BTC
15m, about 42 for a double top.

### A PROCESS NOTE THAT COST TWO ROUNDS

The generated notebook was overwritten twice by the user's own edits (open in Jupyter, dates changed,
saved). On top of that, a builder patch anchored on a line ending `fig` silently did nothing because
the cell ends `# fig` — `str.replace` does not complain when it matches nothing. **Patch notebooks IN
PLACE and assert every anchor.** Regenerating destroys the user's settings; unasserted replaces
destroy the edit without telling you.

## Multi-timeframe patterns on one chart (`tf_frames=`)

`pattern_figure(df_15m, tf_frames={"4h": df_4h, "1h": df_1h})` draws other timeframes' shapes and
trendlines over the chart you are watching. Load the frames with `quant.data.tf_frames`.
**`notebooks/17_multi_timeframe_patterns.ipynb`** is the ready configuration. It is a NEW notebook
rather than more edits to 15, because a running Jupyter kernel saved its in-memory copy of 15 over
the committed one three separate times this session.

**Why it is additive rather than a rewrite.** Everything `pattern_figure` emits is already
`(timestamp, price)`, and a fitted slope is only ever evaluated at an index *of the frame it was
fitted on*. So each layer keeps its own `t` array, its own view index and its own bar count, and the
timestamp is the only coordinate the frames share. No index remapping exists anywhere in the feature.
The chart layer's traces come out byte-identical with extra layers loaded — asserted in
`test_extra_timeframes_leave_the_chart_timeframes_own_drawing_untouched`.

**Causality.** Bars carry their OPEN time everywhere in this project, so a 4h pattern confirming on
the bar stamped 12:00 is not knowable until 16:00. Events (the confirmation star, the trendline break
X, the "line confirmed" diamond, the right end of an extended line) are stamped at `open + interval`;
geometry (left ends, touch pivots) stays at the open, where the candle sits. The interval is
`median(diff(t))` of the frame itself — there is no timeframe-string parser in the drawing path, so a
relabelled or gappy frame still reports the truth. Same discipline as `align_timeframes(shift_bars=1)`.

**The engineering problem was payload size, not drawing.** Dropdown buttons carry a `visible` vector
as long as the whole trace list, so the menu costs *buttons x traces*. Naively adding four timeframes
to the nine-day BTC 15m window gave **1,027 traces x 479 buttons = 9.8 MB of dropdown JSON and an
11.4 s build** — a chart that does not open, which is worse than one that is cluttered. Three changes
brought it to **447 traces / 67 buttons / 1.23 MB**:

* **three cascading menus** — timeframe, then pattern, then occurrence. The first attempt folded the
  timeframe into the family label to avoid the nesting cost, but that left one 51-row list, and
  **plotly menus do not scroll**: they render every button and clip the overflow, so at 969px in a
  900px figure the last families could not be reached. Cascading keeps each menu short by
  construction. It is affordable because the wide `▸ all timeframes` state lists no families at all
  (it prompts for one) and each occurrence appears under its own family only;
* **multi-select is the LEGEND, not the menus.** A plotly dropdown is single-choice, so choosing a
  family promotes its occurrences to individual legend entries — that is what lets you keep two of
  five channel-ups with the EMAs untouched;
* **`legend_instances=` is the only way to select ACROSS families.** Menu buttons are STATELESS:
  each press writes a whole state, so choosing the 5m family destroys the 15m pick and *one 15m
  resistance line plus two 5m ones plus a few 1m shapes* is inexpressible in the menus at any depth
  of cascade. Pinning those families instead puts every one of their occurrences in the legend
  permanently, each starting off. Legend entries toggle independently, accumulate, and the menus are
  written never to drop a pinned one — so any combination can be clicked together. Keys are
  `"name"` (chart timeframe, matching `patterns=`), `"5m::name"`, `"*::name"`, `"5m"`, or `"all"`,
  with spaces and underscores equivalent because patterns use one and trendlines the other. Pin only
  what you are working on; `"all"` is a legend hundreds of rows long. Notebook 17 prints the keys;
* **each instance is listed once.** It used to appear in the initial menu, under its timeframe and
  under its family; three copies of the dominant term was 1.1 MB of the 1.6 MB. Wide selections now
  list families, and the family itself lists its instances;
* **the caps bound what is DRAWN and what is LISTED together.** They used to trim only the menu,
  which left a legend reading `(11)` beside a dropdown offering nine and two lines on the chart that
  could not be isolated at all. The cap is now derived from the family count BEFORE anything is
  drawn, so the two numbers cannot disagree. `max_picker_instances` (60) is shared across a layer's
  families with a floor of one each, so it steers the total rather than capping it exactly;
  `max_shapes_per_tf` (40) is the per-family ceiling. The chart's own layer is never trimmed.

With the cascade and 1h + 5m + 1m loaded: **461 traces, menus of 5 / 3 / 1 rows, 1.39 MB**, and the
tallest menu you can ever open is 21 rows.

**Measured cost** (BTCUSDT, view 2026-06-01 -> 2026-06-10, 800 bars warm-up per timeframe):

| tf | bars | detect | shapes | confirming in view | build with it added |
|---|---|---|---|---|---|
| 4h | 859 | 0.15 s | 7 | **0** | — |
| 1h | 1,033 | 0.18 s | 8 | 3 | 5.5 s (with 4h) |
| 15m (chart) | 1,729 | 0.46 s | 24 | 11 | — |
| 5m | 3,457 | 0.90 s | 29 | 23 | 6.9 s |
| 1m | 14,401 | 4.88 s | 174 | **155** | 16.7 s |

**Coarse timeframes need a WIDE view; fine ones need a NARROW one.** A 4h shape spans 100-200 4h
bars = 17-33 days, so over a nine-day window 4h confirmed **nothing** — that is arithmetic, not a
bug. At the other end 1m confirmed 155 shapes over the same window, which is the clutter rather than
a feature. `PATTERN_TFS = ("4h", "1h")` is the useful default; reach for 1m/5m on a one- or two-day
window.

**Higher-timeframe EMAs (`mtf_emas=`).** Same spec as `scenario_figure` — `("1h", 200)`,
`("1h", [50, 200])`, or a list of pairs. Drawn as a **step** (`line_shape="hv"`) that changes only at
its own bar's close, for the same reason the event markers do: that is the only moment the value is
final, and an interpolated 1h EMA shows numbers nobody could have read. A timeframe already in
`tf_frames` is reused rather than resampled, which is not cosmetic — an EMA needs `period` bars of
its OWN timeframe, and a three-week 15m chart resamples to only 126 4h bars, so a 4h EMA200 came out
**entirely NaN**. That now raises a warning naming the shortfall instead of silently drawing nothing,
because a missing line looks exactly like one you forgot to switch on.

**`y_from_price` (new, on by default).** A 1h falling wedge that began before the window ran from
86,000 down to a 51,800 apex, and plotly's autorange stretched a 60k-76k chart out to 50k-85k,
leaving the price action a third of the pane. The line was correct — it really is that tall. The
y-axis is now scaled to the candles on screen. Pass `y_from_price=False` for the old behaviour.

## Multi-timeframe trendline trading simulation (notebook 18)

Trades fitted support/resistance lines from 1m, 5m, 15m and 1h on a 1m chart. Pieces:
`quant.indicators.mtf_trendlines` (fit per timeframe, merge with `shift_bars=1`),
`mtf_trendline_long/short@v1` in `quant/scenarios/entries.py`, `trendline_trigger()` for
attribution, and `pattern_figure(trades=..., trade_tp_rr=...)` for the overlay.

**The bug worth remembering: a line is RETIRED the moment it breaks.** So "two closes beyond the
line" asked the second bar to compare itself against a level that had just become NaN, and NaN
comparisons are False. Measured: the base timeframe fired **0** times at `tl_close_n=2` while the
merged higher timeframes, whose values persist across their own bar, fired hundreds — the rule
silently meant something different on the frame it was fitted on. The entry now holds the last
published value for exactly the length of the confirmation window (a past value, so still causal),
after which 1m went 0 -> 48 long / 56 short over the same window.

**Result on BTCUSDT 1m, 2026-06-01 -> 2026-06-10**, `n=2` closes, stop at the 20-bar extreme,
breakeven at 1R, target 3R, `fee_bps=8` + `slippage_bps=1.5`, 1% risk per trade:

| | trades | win | PF | total R | return |
|---|---|---|---|---|---|
| long | 18 | **0.0%** | 0.00 | -19.2 | -10.67% |
| short | 26 | 23.1% | 1.17 | -2.7 | +1.42% |
| both | 44 | 13.6% | 0.48 | -21.8 | **-9.25%** |

**The cost floor is the story, and it is measurable on these very trades.** Median risk was 0.568%
of price, so 1% equity risked is a ~1.8x notional and a round trip costs **0.28R**. Break-even win
rate `p* = (1 + 0.28) / (1 + 3) = 32.1%`; realised **13.6%**. The price move on a stop was a clean
-1.02R, so the engine is doing exactly what it should — the losses are the rule and the costs, not
the mechanics. Tightening the stop makes this WORSE, not better: at `STOP_N=20` on a shorter warm-up
the risk was 0.366% and the cost went to 0.44R.

This has NOT been through the phase-12 screen — no shuffled null, no metronome, no bootstrap, no
trim-top-K — and `WHAT_WORKS.md` already records trendline breaks as carrying no directional edge
(hit rate above 0.50 in 36% of 102 cells, below chance). Treat the numbers above as a description of
one window.

### Naming every object on the chart

Reading the chart was guesswork: four concatenated traces meant the stop you hovered could belong to
any of forty-four trades, and "which line caused this" was not answerable at all. Everything now
carries an id, and all of them come from ONE place so they cannot drift:

* a **line** is `5m·S7` — `trendline_table` gained an `id` column (`R0`, `S0`, … per kind, in
  publication order) and the figure prefixes the timeframe;
* a **pattern** is `1h·rising_wedge#2`;
* a **trade** is `#12`, and its entry, entry level, stop, target and exit all hover with it.

`add_trendline_ids` adds `tl_res_n` / `tl_sup_n` — which line is live on each bar — merged across
timeframes like the levels. `trendline_trigger` reads it at the entry bar and returns a `cause`
column naming the exact line. It needed the same hold as the level: the line retires on the bar it
breaks, so at an `n=2` entry its id was already gone and every base-timeframe trade reported `?`.

Two more dropdowns (longs / shorts / winners / losers, then a trade) isolate **one trade plus the
line that caused it** — nothing else on the chart. Rows read `#07 S 1m·S59  -2.88R sl`. A line named
as a cause is exempt from `max_picker_instances` and `max_shapes_per_tf`: the caps exist to keep the
figure openable, but not at the price of hiding the answer the picker exists to give. Cost: 693
traces and 3.6 MB with 40 trades and four timeframes loaded.

### How long to wait before trading a break (`experiments/trendline_wait_search.py`)

`TL_CLOSE_N` was one number for every timeframe, which cannot be right: two 15m closes is half an
hour and two 1m closes is two minutes. It now takes a dict keyed by timeframe, resolved by
`tl_per_tf()`, and the same applies to `tl_full_m` and `tl_touch_k`.

Swept on BTCUSDT 5m + 15m + 1h lines, **5.5 months in 6 windows**, each timeframe alone so a good
15m number cannot be an artifact of 5m trades that happened to be open. Scored by **windows
positive**, not total R.

| tf | side | trades | windows + | total R | |
|---|---|---|---|---|---|
| 5m | long | 53 | 4/6 | -2.0 | wait=4; R rises monotonically from -33.8 at wait 1 |
| 5m | short | 54 | 4/6 | +1.3 | wait=4; -8.0 at wait 1 |
| 15m | short | 19 | 4/6 | +9.4 | wait=5, thin |
| 15m | long | 35 | 3/6 | -9.2 | negative at every wait |
| 1h | either | 9-11 | 1-3/6 | - | too few trades to infer anything |

**Nothing cleared 6 of 6**, and six settings over six windows produce a 6/6 winner by luck about 9%
of the time, so no wait is validated. The one thing worth keeping is the **monotone trend on 5m**:
longer waits improve total R *and* per-trade R (-0.32 -> -0.08 for longs), so it is not merely fewer
trades paying fewer fees. Hence the notebook default `{"5m": 4, "15m": 5, "1h": 4, "*": 2}`, with 1h
matched to the others rather than set to its own 11-trade argmax.

The sweep says something louder than any wait: **longs lose at every wait on every timeframe** and
shorts do not. That is a downtrending sample, not an edge.

### Two red lines

The isolated trade view drew entry, stop and target as ONE trace, so a losing trade rendered all
three in red and the reader reasonably concluded the stop was below a short's entry. Each level is
its own trace now, in the grouped view's colours: grey entry, red stop, green target.

The same screenshot showed the second half of the confusion. Trade `#05` was a short with entry
63,203 and a stop at 64,010, and it exited at 63,213 — 1.2% of the way to that stop. Nothing was
wrong: `BE_AT_RR=1.0` had walked the stop to breakeven after the trade reached +1R, and the chart
draws the stop **as set at entry**. Such trades are now tagged `sl@be` in the picker and say so on
hover.

Notebook 18 was cut from 26 cells to 10 — config, run, chart, results, one appendix.

### Candle colour is not the same condition as closing beyond the line

`tl_close_n` counts closes past the trendline. That is not "n red candles": a candle can close
below a support and still be green, and on BTC 5m over this window **30 of 72 short entry bars were
not red at all** — the entry bar is the *n*th close past the line, several bars after the break, and
by then the candle is often a green pullback bar.

`tl_dir_n` counts candles of the trade's own colour (red for a short, green for a long), per
timeframe like the rest, joined by the same `tl_combine`. On BTC 5m + 15m + 1h lines, short entries
went 72 -> 42 -> 18 -> 8 as `tl_dir_n` rose 0 -> 1 -> 2 -> 3.

**Whose candles?** `tl_dir_src="chart"` counts the execution frame's; `"line"` counts the
timeframe the line was fitted on, so a 15m line can demand three red *15m* candles. That needed
`add_candle_runs()` in `quant/indicators/candles.py`, which returns the RUN LENGTH rather than a
fixed-n predicate: `consecutive_red(df, 3)` on a 5m grid counts 5m candles no matter whose line you
are trading, whereas a run counted on the 15m frame and merged through `align_timeframes` is
measured in 15m bars and stays invisible until that bar closed. Both directions of the source are
looser or tighter for a real reason — the line's own clock is slower, so `"line"` fires more often
than `"chart"` at the same n.

### Extending a broken line, and asking for colour AND clearance together

`tl_dir_full_n` wants n candles that are BOTH the trade's colour AND wholly clear of the line, wicks
included -- a red candle whose HIGH is still under the support. On BTC 5m short entries: 74 -> 39 ->
15 -> 5 at n = 0/1/2/3. Under `tl_combine="all"` it is exactly `tl_full_m` and `tl_dir_n` set to the
same number; it exists as one condition so it survives `"any"` and can be OR-ed against something
else (82 entries vs 1,431 for the split spelling under `"any"`).

**`tl_extend` (new, default True) is the part that was quietly wrong.** A line is retired the moment
price closes through it, so any multi-bar confirmation has to be told where the line WOULD have been
-- previously a flat `ffill`. A sloping line does not stay flat: a rising support keeps rising, so
over the three or four bars a rule spans, a flat hold makes the test lenient on one side and strict
on the other. The held value is now extrapolated along the line's own `{prefix}_{sup,res}_slope`.
It reads only already-published values, so it is still causal (truncation test).

This DOES move existing numbers slightly -- short entry bars went 72 -> 74 on the notebook's window,
because the level a rule is measured against now moves during the hold.

### "The move stopped convincing me" — a trade that arms itself

`entry_retest_bail@v1`. A trade that goes your way and then keeps coming back to where you got in is
oscillating around your entry, not trending, and the 3R target it was given is a bet on a move that
is not happening. Arm on either count and hand it to "exit on the first opposite candle while in
profit":

* `sec_touch_n` — bars since entry that traded back THROUGH the entry price;
* `sec_wrong_m` — candles formed WHOLLY on the losing side of it.

**Both had to go in the kernel.** Every other arming condition here is a global signal array, but
the level these measure against is *each trade's own entry price*, which no such array can express —
it is why `shaky_trend_bail` settles for watching an EMA instead. `o_touch` / `o_wrong` sit beside
`o_armed`, are copied on compaction, reset at entry, and the whole block is skipped when both counts
are 0 (golden parity holds).

**"In profit" was not enough.** The engine's gate is "the fill is on the favourable side of entry",
and on BTC 5m that let three of ten bail-outs exit for LESS THAN THE ROUND TRIP: one moved 0.92 in
price against 15.39 of fees, closing at -14.47. `alt_min_pct` is the move the exit must clear, as a
percent of entry. A round trip at `fee_bps=8` + `slippage_bps=1.5` is 19 bps, and `sec_min_pct=0.2`
took the net-negative bail-outs from 3 to 0.

On the notebook's window: 9 trades / +3.4R without it, 15 trades / -3.6R with it at
`sec_touch_n=2`. More trades because closing early frees the single slot sooner. Nine days and two
configurations is not evidence either way — it is off by default.

### EMAs stay on while one trade is isolated

Already true: `_isolate_trade` never touched traces whose legendgroup starts `ema`/`mtfema`, and a
test now pins it across every trade row. The reason none showed was that notebook 18 passed
`emas=()`. It now sets `EMAS` and `MTF_EMAS`.

### Settings moved OUT of notebook 18, because the generator kept overwriting them

Notebook 18 is regenerated from a build script, and that script hardcoded every setting. So every
time a new one was added, the rebuild re-imposed all the others. Commit **47b252d** did exactly that
while "making the notebook clean": `TF` went `1m` -> `5m`, `LINE_TFS` `("5m","15m","1h")` ->
`("15m","1h")`, `WARMUP_START` `2026-05-25` -> `2026-05-01`. None of it was asked for, and none of
it was mentioned.

Settings now live in `notebooks/nb18_config.py`, which nothing regenerates. The notebook imports it
with `importlib.reload`, so editing the file lands without a kernel restart — and as a side effect
Jupyter can no longer clobber the settings when it saves, which is the other way they have gone
missing in this project.

`tests/test_notebook_config.py` pins the rule that makes this hold: **the notebook may READ a
setting and must never STATE one.** It parses every code cell and fails on any assignment to a name
the config owns, so the same mistake cannot be reintroduced quietly. It also asserts each of the
three changed values has exactly one home, parsed with `ast` rather than matched by regex so prose
about them cannot count.

The three values were left where they ended up rather than silently reverted — changing them back
without asking would have been the same mistake twice. The config's docstring names them and the
originals.

### A one-line rule language for the notebook config

`quant/strategies/rulespec.py`. `ENTRY_RULES` in notebook 18 is now a list of sentences:

```
"long:  2 candles EMA_5m_200 close above"
"short: 3 candles EMA_15m_50 formed fully below red"
"1 candle SUP_15m touched"
```

The `Cond` algebra could already express every one of these — `(full_above(ema(200), n=3) & red(3))`
— but only as code, and a config is not the place for code: that expression is three ideas spelled
as one, and changing a timeframe means editing it rather than a token.

Grammar: `<n> <reference> <close|formed fully|touched> [above|below] [red|green|NA]`, order-free
with filler words ignored, so `"red 3 the EMA_5m_200 is formed fully below"` parses identically. A
`long:` / `short:` prefix scopes a rule to one side. References are `EMA_<tf>_<period>`,
`RES_/SUP_<tf>`, or any column already on the frame; `resolve_ref` maps them, with the chart's own
timeframe unprefixed (`EMA_5m_200` is `ema_200` on a 5m chart and `5m__ema_200` on a 1m one).

Three decisions worth keeping:

* **`touch` refuses a side.** A touch is the candle straddling the level; "touched above" would be a
  different test, and silently picking one reading is worse than refusing.
* **`build_rules` returns None when no rule applies**, rather than an empty `all` (vacuously true) or
  an empty `any` (never true). Guessing either would turn "I wrote no short rules" into "no short may
  ever trade".
* **A bad sentence raises, naming the problem.** A rule that quietly matches nothing filters every
  entry away and looks like a strategy that found no setups.

`required_emas()` says which EMA columns a rule set needs, and `add_mtf_emas()` (new, in
`indicators/overlays.py`) adds them from the LOADED frames rather than by resampling like
`build_mtf` — an EMA200 wants 200 bars of its own timeframe, and a short base frame silently yields
NaN. Causal by the same `shift_bars=1` rule as everything else, with a truncation test.

Watch one thing when reading results: with `max_open_trades=1`, filtering ONE side can **increase**
the total trade count, because a slot the filtered trade would have taken is now free for the other.

### Where the breakeven stop came from

Nobody asked for it explicitly. "Use the best known setting" was read against `WHAT_WORKS.md`'s
"breakeven at 1-1.5R with a 3R target, +0.0095R over a plain 3R target", so `be_ladder@v1` came in
at its default `be_at_rr=1.0`. The notebook said "breakeven at 1R" without saying that this MOVES
THE STOP, which is why a trade closing as `stop_loss` with its exit at the entry level read as a
broken chart. Now stated in the config.

Measured on the notebook's own nine-day window it cost **-3.55R over 8 trades**, but -3.00R of that
is a single trade (#04, which reached 1.52R before reversing). Over the same 6 windows and 5.5
months the wait search used, 129 trades: **+6.2R total, +0.048R per trade, helping in 4 of 6
windows** — same sign as the documented number. Nine days says nothing either way; the expected
value of the rung over 8 trades is about +0.08R, far smaller than one trade's swing.

## Not done / next

* The multi-timeframe question is still OPEN — see the power problem above. If it is worth pursuing,
  use a higher-timeframe state that exists on most bars rather than one that exists on 3-22% of them.
* Trendline settings could be swept STRICTER: `min_touches=4` and `min_span_bars=80` are the grid
  maxima and were selected, so the useful range may lie beyond what was tested.

* The 3 channels and the trendlines have NOT been through the research pipeline — no phase-12 screen,
  no null differencing, no metronome comparison. They are drawing tools until they have been. Given
  every other family measured, expect no directional edge; a trendline break in particular is a close
  cousin of the level-break family that was already measured and found to carry none.
* **DONE this session:** plotting the tuned settings (notebook 15). The outcome-blind table lives in
  `experiments/phase15b_pattern_controls.FINALISTS` and draws with `notebooks/14_pattern_viewer.ipynb`.
  It is unaffected by the retractions, because those settings were selected on sample size rather
  than on score.
* Rewrite the pattern sections of `STRATEGY_SEARCH_LOG.md` — `WHAT_WORKS.md` is already corrected,
  the phase-by-phase log is not.
* Cross-instrument for chart patterns still needs more gold data to be answerable (1 of 9 windows
  clears the 40-trade floor).
* The parked ideas in `memory/parked-strategy-ideas.md` remain parked.
* Multi-timeframe patterns are a DRAWING feature only. Nothing about whether a 4h shape confirmed
  under a 1h trend is worth trading has been measured, and the phase-12 screen has not been run on
  any cross-timeframe combination. Expect nothing until it has been.

---

## An EMA of a timeframe finer than the chart was the chart's own EMA

`MTF_EMAS = [("1m", ...)]` on a 5m chart drew a "1m EMA 200" that was the **5m** EMA 200. Measured
on BTC, 2026-05-01 → 2026-06-10:

```
the 5m chart frame has 11,521 bars
resample_ohlcv(5m frame, '1min') -> 11,521 bars     # upsampling cannot invent bars never loaded
'1m EMA200' vs the 5m EMA200: identical on 100.0% of bars, max difference 0.000000
a REAL 1m EMA200 is computed on 57,601 bars
  at the last 5m bar:  fake 62,096.11   real 61,786.14   5m 62,096.11
```

310 points out, with nothing on the chart to say so. `pattern_figure` fell back to
`resample_ohlcv(chart_frame, ...)` whenever `tf_frames` had no frame for a timeframe — sound going
*up* (5m → 15m), meaningless going *down*. It now **refuses** the downward case by name and takes
`ema_frames={"1m": df_1m}` for it; `mtf_ema_timeframes(spec, chart_tf=)` says which frames a spec
needs, and notebook 18 loads exactly those. Those frames are kept **out of `FRAMES`** on purpose:
`FRAMES` is what trendlines are fitted on, so adding 1m there would have started trading 1m lines.

**The general shape of this bug:** a fallback that is correct in one direction and silent in the
other. The fix is not a better fallback, it is refusing the direction that cannot work.

## Two plotly defaults that fight the trade picker

- `legend.itemdoubleclick` defaults to `"toggleothers"` — a double-click **isolates** that entry.
  With one trade isolated, double-clicking an EMA hid the trade and the trendline that caused it.
  Set to `"toggle"`, so a double-click does what a single click does.
- That default was also the only way to turn every EMA off at once, so replacing it needed a
  control: an `EMAs on / off` button pair (`method="restyle"` over just the EMA trace indices, so it
  costs nothing and cannot disturb anything else) plus `emas_on=` / `EMAS_ON` for the starting
  state. `emas_on=False` draws every EMA `legendonly` — still listed, still individually clickable,
  which was the point. Every picker button inherits it, because their `visible` vectors are built
  from each trace's initial `visible`.

The buttons menu is appended **last** so the existing absolute `updatemenus[4]` references in the
trade cascade do not shift. Four tests were locating that menu as `updatemenus[-2]`; they now find
it by content, and a button's layout patch is read through a helper because a `restyle` button puts
trace indices in `args[1]` where an `update` button puts the layout dict.

## Appending a setting is safe against a rebuild, not against an open editor tab

`EMAS_ON` was appended to `nb18_config.py` and committed. It was gone from the working file an hour
later, and the notebook died on `NameError: name 'EMAS_ON' is not defined` — while the user's own
edit to `ENTRY_RULES`, made in the same file, was present. An editor tab holding the pre-append
version had saved its buffer back over the file, taking the tail with it.

Appending is still right: it cannot touch a line the user has edited, which was the 47b252d failure.
But it is not enough on its own, because the file the user is looking at may predate the append. So
cell 2 now carries `SETTING_DEFAULTS`: any setting `nb18_config` does not define falls back and the
notebook prints the line to paste in. `tests/test_notebook_config.py` checks each default names a
setting the notebook actually reads AND that the config file has a line for it — a default with no
home in the config would be a second place a value is stated, which is the original bug again.

---

## Fair value gaps: three bugs the fixtures caught, and two that cost 4x

**`top` and `bot` written in candle order inverted every bearish gap.** A bullish band is
`(high[i-2], low[i])` and a bearish one `(high[i], low[i-2])` — transcribing both in that order puts
the LOWER number in `top` for bearish gaps. An inverted band inverts its own mitigation test, its
midpoint and the box drawn for it, and none of it looks wrong on a chart. Caught by a hand-built
three-candle fixture asserting `bot < top`, which is now a test.

**Performance: two "optimisations" that made it 4x slower.** Vectorising the gap ids with
`np.where(...) + cumcount().to_numpy().astype(str)` and the time columns with
`tv[...].astype("datetime64[ns]")` took `add_fvgs` on 230k bars from 1.08 s to **2.70 s**. Cause: a
tz-aware column comes back from `.to_numpy()` as an **object array of Timestamps**, so `.astype` was
converting 58,776 Python objects one at a time — 2.6 s of a 3.4 s call, more than detection,
mitigation and the per-bar pass combined. `pd.DatetimeIndex(...).take(idx)` stays in the C path.
Final: **270 ms**. The lesson is narrow and worth keeping: on a tz-aware column, `.to_numpy()` is a
Python-object trapdoor.

**numba allocates on every `np.full` inside a loop.** `_live_state` used a two-element array per bar
for "nearest gap per direction" — 460k heap allocations on a 1m year, and the single biggest cost in
the function. Scalars instead.

## Drawing hundreds of boxes without hundreds of traces

`fill="toself"` on a Scattergl takes any number of `None`-separated polygons, so a whole layer of
gaps costs **one trace** (plus one invisible centroid-marker trace for hover — a filled polygon only
reports its outline, so hovering the middle of a box said nothing). That matters more here than
anywhere else on this chart: every picker button carries a `visible` vector as long as the trace
list, so cost is buttons x traces. Measured: 241 -> 353 traces and 0.72 -> 1.29 MB of JSON with four
gap layers on, and no measurable change in build time — `_best_line` in `chart_patterns.py` is 4.3 s
of the 4.9 s and dominates everything.

Two ordering facts, both learned the hard way: gap boxes must be added **before** every other layer
or plotly paints them on top of the trendlines they are background for; and the picker's family key
must be the **prefixed** label, because "FVG bullish" is the name of four different families at once
and keying by the bare name made every timeframe's menu show the 4h layer's counts.

## The veto: measured, and it is nothing

See `docs/WHAT_WORKS.md`. The part worth repeating here is the methodology trap it walked into
first. On notebook 19's nine-day window the sim takes 8 trades, 4 winners and 4 losers; a 96-cell
gate sweep showed `barrier` blocking losers and `retrace` blocking winners with striking
consistency. That consistency is an artifact: **all 96 cells score the same eight trades**, so they
are one observation, not 96 — and a three-trade block that is all losers arises by chance 7.1% of
the time, meaning ~7 such cells come free. Run across six windows and scored by windows-won against
the chance baseline, 0 of 24 settings clear all six and 4 clear >=4 where chance predicts 8.2.

R per trade, not total R, is the score for anything that only REMOVES trades: random removal from a
positive-expectancy strategy lowers total R while leaving the per-trade number alone.

---

## Notebook 19, second pass: settings → one call → a chart

The complaint was "functions are out there in the open... it only makes me confused about what to
do and where". The Run cell defined `_filter` and `_run` and assembled `PARAMS` inline — about
forty lines of machinery in front of the person using it. All of it moved to
**`quant/research/fvg_lab.py`**, a new package for notebook-facing orchestration. The notebook is
now **7 code cells, 36 lines**, and two tests keep it there: no cell may define a function or
class, and the notebook is capped at 9 cells / 60 lines.

`quant/research/` is the only package boundary here that is easy to get wrong, so its `__init__`
docstring states it: it CALLS indicators, scenarios and viz; it holds no strategy logic, no
indicator maths, no drawing, no sweeps — and **no default for any setting a config owns**, because
a value stated in two places is precisely the 47b252d bug. Settings arrive as the config MODULE and
are read through `_get(cfg, name, default)`, so a config predating a setting degrades rather than
raising. `docs/NOTEBOOK_GUIDE.md` is the full version, for whoever touches a notebook next.

One naming wrinkle worth knowing: `quant/research/__init__.py` re-exports the function `fvg_lab`,
which **shadows the submodule of the same name** — `import quant.research.fvg_lab as fl` gives you
the function, not the module. Import the names, not the path.

### Re-arranging a config without changing it

Both config files were reorganised into numbered sections. The check that makes that safe, and
which now lives in the notebook guide:

```python
exec(compile(old_text, "old", "exec"), a); exec(compile(new_text, "new", "exec"), b)
assert not [k for k in a if k.isupper() and k in b and repr(a[k]) != repr(b[k])]
```

nb18: 42 settings before and after, zero values changed. nb19: 59 → 60, zero changed, the one
addition being `START_VISIBLE` which had been hardcoded in a cell (so rule 1 now covers it).

## Isolating one timeframe's gaps

The legend already toggled each layer, but as `4h · FVG bullish` / `4h · FVG bearish` — two clicks
per timeframe and six rows to hunt through. A button row (`FVGs: all | 4h | 1h | 15m | 5m | 1m |
none`) does it in one press. The mechanism worth remembering: **`restyle` accepts a LIST of
visibilities alongside a list of trace indices**, so a single button can show one layer and hide
the rest — which a single style value cannot express.

Gap layers may be FINER than the chart (1m gaps on a 5m chart draw fine, 2,930 of them). No
resampling is involved: each layer is detected on its own real frame, so the trap that made a "1m
EMA" come back as the 5m EMA cannot recur here.

---

## S/R zones, one layer per timeframe

Same treatment the gaps got, because the underlying fact is the same: **a level clustered from 1h
pivots is not the level clustered from 5m pivots**. Each frame is clustered in its own bar space and
only becomes a chart coordinate when a bar index turns into a timestamp — no index remapping, the
same reasoning the pattern and trendline layers already used. `zone_lookback_bars` is therefore in
each layer's OWN bars, so 2000 is about a week on 5m and about eleven months on 4h.

Zones are named (`4h·Z8`) like everything else here, and hover lives on a **midpoint marker** as
well as the line, because a horizontal line is a one-pixel target for a cursor.

**Two bugs this turned up, both worth remembering:**

**A bare `except Exception` returning a plausible number.** I added a small helper to recompute the
chart's bar length in minutes, wrapped in `try/except: return 1.0`. `bar_interval` is imported
*inside* `pattern_figure`, so the module-level helper hit a `NameError` every time — and the fallback
turned that into a silent 1.0, which made every layer's weight saturate at the cap and look merely
"a bit wrong" rather than broken. The block now runs after `base_min` is computed, so the helper is
gone entirely. A fallback that produces a believable value is worse than a crash.

**Shade indexed by position, not by rank.** `_SR_SHADES[position_in_the_ordered_list]` meant the
chart's own layer was the brightest grey when drawn alone and a different grey the moment a 4h frame
was added — the same levels changing appearance because of an unrelated setting. Anchored on the
chart's own layer instead (`3 - (anchor - n)`), which also restores its original `#8e9aa6` exactly.
`test_adding_sr_layers_leaves_the_chart_own_layer_alone` locks it.

**The isolate button, again.** `restyle` takes a LIST of visibilities beside a list of trace
indices, so one button shows one layer and hides the rest. Three rows now sit on the chart —
`FVGs:`, `S/R:`, `EMAs on/off` — stacked at y=1.105/1.165/1.045.

---

## A setting that only one place knew how to satisfy

`MTF_EMAS = [("1m", ...)]` in nb19 raised *"1m is FINER than the chart and no 1m frame was given"*.
The refusal was right — resampling a 5m frame to 1m returns the 5m EMA under another name — but the
only way out looked like adding `"1m"` to `FVG_TFS` or `LINE_TFS`, settings that have nothing to do
with EMAs and which would have started drawing 1m gaps or **trading 1m trendlines**.

The lab now loads frames for EMA-only timeframes itself, which is what notebook 18 already did. Four
frame sets, one per job: LINE (fitted and traded) · GAP (drawn, may veto) · S/R (clustered, drawn) ·
EMA (feeds `mtf_emas`). The general shape worth remembering: **when a setting can only be satisfied
by editing an unrelated setting, the wiring is wrong, not the user.**

---

## Five chart complaints, and the two bigger things underneath

**`patterns=[]` meant "draw all 22 chart patterns".** `nm = list(want) if want else list(_PD)` —
an empty list is falsy, so every notebook asking for trendlines only (`patterns=[]`, which is all of
16, 18, 19 and the lab) was detecting and drawing the entire pattern library. That is most of the
clutter, most of the dropdown, and the slowest call in the figure. `want=None` is now "everything"
and `want=[]` is "none", with detection skipped rather than filtered. Notebook 19: **446 → 292
traces, 5.0 s → 2.3 s.**

**The Jupyter kernel is not the repo interpreter.** The registered `python3` kernel is **Python 3.9
with plotly 5.14.1**; the repo runs 3.13 / plotly 6.3.1. Every notebook execution verified in this
project has been on 5.14. `xaxis.autorangeoptions` (plotly 5.19+) imported fine in the repo and
raised in the kernel, and because nbconvert then never writes the file, an "are there errors?" check
read the *previous* successful outputs and said no. Two lessons: wrap version-dependent plotly
properties, and check that nbconvert actually **wrote** before trusting a clean notebook.

### The four smaller ones

- **Autoscale escaped the window.** `range=` only sets the opening view; the button rescales to the
  DATA, and a 4h gap born 131 days earlier or a trendline fitted through pivots ten days back
  dragged the chart to all of it. Three layers of fix: gap boxes clamp their left edge to the
  window; trendline segments clip with **y interpolated along the fitted line**, so the slope stays
  honest where truncating x alone would have tilted it; and `autorangeoptions.minallowed` bounds the
  axis where plotly supports it. Worst reach: 131 days → **1 hour**.
- **Picking a trade re-showed layers you had switched off.** Every picker button carried a
  visibility vector as long as the whole figure. They now pass an explicit trace-index list as the
  third `update` argument, so the bulk EMA / gap / level layers are never addressed — a button that
  does not address a trace leaves it exactly as you set it. The isolatable `i#` instances stay
  picker-owned, or selecting one gap from the dropdown would stop working.
- **Two dropdowns overlapped.** A plotly dropdown is as wide as its widest row and the menus sit at
  fixed x. `_short()` caps every menu label at 34 characters, applied where the rows are built so it
  holds for patterns, trendlines, gaps and levels alike.
- **Two trades on the same trendline are not a duplicate.** A steeply falling 15m resistance dropped
  ~940 points between the two: a 5m close cleared it at 61,960 and again nine hours later at 61,019,
  while the 15m line was still live because its own timeframe never closed through it. Both are
  labelled `15m·R8`, which is what reads as a duplicate. `tl_once_per_line` (default **off**) spends
  a line on its first entry.

---

## Kernel upgraded to the interpreter the tests actually use

`~/AppData/Roaming/jupyter/kernels/python3` now points at `C:\Python313\python.exe`, overriding the
system kernelspec that came with Python 3.9. Before: notebooks ran **3.9 / pandas 1.5.3 / numpy
1.23.5 / numba 0.53.1 / plotly 5.14.1**; tests ran **3.13 / 2.3.3 / 2.3.3 / 0.62.1 / 6.3.1**.

Checked before touching anything, by running the same computation under both and comparing:

```
                  kernel 3.9                repo 3.13
close_sum         864754757.890000    ==    864754757.890000
gaps 1128         top/bot/dead sums   ==    identical
zones 133         8344662.529556      ==    8344662.529556
trades 8          R_sum 6.994632      ==    6.994632, same causes in order
```

**No number moved.** What changed is speed — figure build **5,220 ms → 2,093 ms** (~2.5×), the full
lab 1,275 → 998 ms; data load and detection were already noise. The old kernelspec is preserved in
the backup under `_jupyter_kernels_backup/python3_py39_ORIGINAL`.

The real argument was never speed: 514 tests all ran on 3.13, so **nothing tested the configuration
the notebooks were actually using**. That blind spot is what produced the `autorangeoptions` break.

### A failed nbconvert leaves the old outputs in place

When that plotly call raised, nbconvert never wrote the file — so a script that opened the notebook
and looked for error outputs read the *previous, successful* run and reported clean. Check that
nbconvert **wrote** before trusting a green notebook.

## Rewind: one clip does every shape

`quant/viz/asof.py`. Arm the button, click a candle, and everything derived snaps back to what was
knowable there. It works because the data was already causal — every artefact carries its own birth,
so rewinding is a **filter over what is already true**, not a reconstruction.

The whole tool is one operation: *drop segments starting after k, clip the rest at k with y
interpolated*. Every trace here is `None`-separated segments, so that single rule handles all of it
with nothing special-cased — a gap box ends at k (so one **mitigated later still reads open**, which
is the entire point), a trendline keeps its slope, a later trade disappears. Candles and EMAs are
left running deliberately: you study a bar to see what happened next.

Three things worth keeping:

- **A deny-list, not an allow-list.** Naming the rewindable kinds missed the per-trade
  entry/stop/target traces, which carry neither a name nor a legendgroup — and the next layer added
  would have been missed too. "Everything except the candles and the EMAs" cannot rot.
- **plotly.py 6 base64-encodes numeric columns**, so `gd.data[i].y` is not always an array —
  three trade-marker traces arrived as `{dtype, bdata}` and `.slice()` threw. `gd._fullData[i]` is
  plotly's decoded copy, where the same column is a `Float64Array`.
- **The S/R lookahead this exposed.** `sr_zone_table` emits a row per price revision and the normal
  chart draws only the LAST — today's level painted across the whole window. Harmless live, a quiet
  lookahead when studying history, so `rewind=True` keeps every revision and the clip picks the one
  that was live.

Verified by driving a real chart in a browser: 345 rewindable traces, **0 left past the cut**,
candles and EMAs still running, the marker drawn, and `live` restoring exact point counts.

`AS_OF` is the other half and cost almost nothing: since every detector is causal, **an earlier END
is a point-in-time run**. Slower and not clickable, but nothing is filtered and it works inline.

### The rewind bug only a real click could find

Driving the finished chart in a browser turned up something no Python test would have: the cut was
landing **five hours early**.

`plotly_click` hands back `ev.points[0].x` as a *formatted* string — `"2026-06-06 06:10"`, with no
offset — and `new Date()` reads an offset-less string as **local time**. On a UTC+5 machine that is
01:10Z, so everything between 01:10 and the clicked candle was dropped instead of clipped. The
symptom was subtle in the right way: the chart still looked plausibly rewound, just to the wrong bar.

Measured:

```
clicked candle        2026-06-06 06:10 (chart/UTC)
cut actually applied  2026-06-06 01:10Z
local offset          -300 minutes
```

The fix is to take the point's **stored** value — `gd._fullData[p.curveNumber].x[p.pointIndex]` —
which still carries `+00:00` and parses correctly. The as-of marker had the mirror of the same
problem: `x0: new Date(cut)` renders in the browser's zone, so it is drawn at the raw x instead. The
readout now says `UTC` explicitly.

After the fix, verified on the same click: as-of line at exactly `06:10:00Z`, **0 of 345 rewindable
traces past the cut**, the 15m bullish gap layer *clipped* to end at 06:10 rather than dropped, and
the only thing still drawn to the right is the candlestick trace — which is the intended behaviour.

**The general lesson:** a browser feature is not verified until it has been clicked in a browser.
Both bugs in this tool (the base64 columns and this one) were invisible to the Python side.

---

## Autoscale jumped to the year 2000: `minallowed` must be epoch milliseconds

`xaxis.autorangeoptions.minallowed` was being written as a date STRING
(`"2026-06-01T00:00:00+00:00"`, straight from the pandas Timestamp). plotly.js cannot compare a
string there — autorange produced **no valid range at all** and the axis fell back to its empty-date
default, which is `2000-01-01 .. 2001-01-01`. Pressing Autoscale threw the chart 26 years into the
past and the only way back was a page reload.

Every string form fails; only the number works. Measured in the browser:

```
"2026-06-01T00:00:00+00:00"  ->  ["2000-01-01", "2001-01-01"]
"2026-06-01T00:00:00"        ->  ["2000-01-01", "2001-01-01"]
"2026-06-01"                 ->  ["2000-01-01", "2001-01-01"]
Date.UTC(2026, 5, 1)         ->  ["2026-06-01", "2026-06-10 05:27"]   correct
```

Now `int(pd.Timestamp(_vs).value // 1_000_000)`, with a test asserting the type.

## A rewound gap box collapsed into a line: a polygon is not a polyline

The generic clip walked each `None`-separated segment to the cut and stopped. That is right for a
line, and wrong for a **closed polygon**: a gap is `[x0,x1,x1,x0,x0] x [bot,bot,top,top,bot]`, so
truncating at the cut kept only the first edge — the bottom — and every rewound gap drew as a flat
line at its lower boundary.

Two clips now, dispatched on `fill === 'toself'`:

- **line — TRUNCATE**, interpolating y onto the cut. Moving x without recomputing y would tilt a
  trendline, which is worse than not clipping.
- **box — CLAMP** each vertex back to the cut. The polygon stays closed, so the box keeps the gap's
  real height and only gets shorter. Verified on a box spanning the cut: 5 vertices, 2 distinct y
  levels, height 356.03 preserved, drawn 05:45 → 06:10.

## Button rows that lied about the chart

Both timeframe rows opened highlighting **all** while `START_VISIBLE = ("trades",)` meant every gap
and level layer started `legendonly`. `_row_active` now reads the traces' initial visibility: all
visible → `all`, none visible → `none`, mixed → `-1` (highlight nothing) rather than name a button
that is not true.

## "That big candle should have left an FVG" — why it did not

Trade #04's entry candle (2026-06-05 18:50, a 578-point red bar) looks like it must have gapped.
It did not, and the reason is worth keeping: **a fair value gap is the space between the candle's
NEIGHBOURS, not the size of the candle itself.**

```
18:45   low  59,669.60      <- the first candle's low
18:50   the displacement candle, close 59,207.42
18:55   high 59,649.99      <- the third candle wicked almost all the way back up
```

The gap is `high[18:55] < low[18:45]` → a band of **19.61 points, 0.059 ATR** — the 18:55 candle
rallied back and ate all but a sliver of the space the drop had opened. At `FVG_MIN_SIZE_ATR = 0.50`
it is filtered at detection, correctly; it was also mitigated six bars later. Set the gate to 0 to
see gaps like it, at the cost of ~2,000 gaps on 5m.

---

## Two rewind bugs, both in the same blind spot

**Isolatable gaps rewound into a sliver.** The box/line dispatch read `gd._fullData[i].fill`, and
plotly only computes full defaults for traces it has actually drawn — every isolatable gap is built
`visible:false`, so `fill` was **undefined for all 41 of them** and they were clipped as polylines.
Pick one gap out of the dropdown, rewind, and it collapsed. `gd.data[i]` (the spec) always has it.
After: 26 polygons across the cut, **0 collapsed, 0 heights changed**.

**The trade picker looked broken while rewound.** It was not — the trades had not happened yet, so
every row drew nothing and nothing said so. Stress-tested across three rounds of rewind/pick/live:
zero JS errors, picker recovering every time. The fix is legibility. The readout now reads
`as of 2026-06-02 00:00 UTC · 2 of 8 trades so far (the rest are hidden — press live)`, counting
ENTRY markers only — counting everything in the `trades` legendgroup counts exits too and reported
"16 trades" for eight.

No FVG box ever extended, on any layer or any cut: 0 of 153 grew, 73 shrank, 80 unchanged. An
earlier scan that appeared to show 36 extended S/R segments was my own matching bug — several
revisions share a start bar, so keying by start alone matched the wrong one.

## How long after a break can a trade still fire?

`hold = max(tl_close_n, tl_full_m, tl_dir_n, tl_dir_full_n)` bars **of the line's own timeframe**.
At the current config (all 1) that is one bar: 5 minutes for a 5m line, 15 for a 15m, 60 for a 1h.
Measured on the eight live trades, **every one fired while its line was still live** — the hold is
never reached, because `TL_CLOSE_N = 1` puts the entry on the break bar itself.

The entry rule (`EMA_15m_100`) does not widen this: it is ANDed on the same bar, so if it fails
there the trade is simply not taken — it cannot wait. Raising `TL_CLOSE_N` does not give a waiting
window either; it asks for **n consecutive closes** beyond the line, a different condition.
`TL_CONFIRM_N` is the setting that actually means "within n bars".

## TL_CONFIRM_N — wait for the move to repeat itself

A break candle that is huge next to its neighbours and closes a whole new body beyond the line looks
decisive, and is exactly the shape that gets swept back, so its close is the worst price of the
move. `TL_CONFIRM_N = n` asks the market to do it again: within n chart candles one candle must be
the **trade's own colour** AND close beyond the **whole** trigger candle (below its low for a
short). The entry is on that close; no confirmation in the window means no trade.

Beyond the trigger's low rather than its close, deliberately — the point is a fresh body clear of
the entire bar, and closing back inside its range IS the sweep.

One thing it breaks if you are not careful: the line is retired at the break, so a delayed entry
lands on a bar where the line's id is already gone and every confirmed trade is labelled `15m·?`.
The id is now held for the trigger's own window **plus** the wait. The LEVEL hold is deliberately
not extended — that would let the break itself fire later, which is a different change.

On this window (8 trades, so read nothing into it): `n=2` → 6 trades, `n=3` and `n=5` → 7.

## An unfilled FVG expired in the counts but ran forever on the chart

A thick bearish box ran the full width of the chart through price that had plainly traded
through it. It had not been filled — it had EXPIRED, and nothing recorded that. `_live_state`
retires a gap once it outlives `max_age_bars`, but `dead_i` records only mitigation, so an aged-out
gap kept `dead_i = -1` and every consumer read "still open": the chart drew it to the right edge,
the census counted it open, while the counts the veto reads had dropped it days earlier. On a
20-day window 75 of the 80 "open" 5m gaps had expired. `end_i` / `end_reason`
(filled | expired | open) are now the one source of truth; the 12 per-bar columns the veto reads
were proved byte-identical against the old code. The empty-table branch also lacked every derived
column, so a quiet frame would have raised on `end_reason`.

The test is an INVARIANT, not a case: for every gap on every bar, the table's [born, end) must
equal the live count. Its first fixture put the gap at bar 2, where ATR is still NaN, so the size
gate dropped it and the test passed on an empty table — the recurring trap in this project.

## S/R zones: three corrections, a study, and a clarity knob

**The corrections** (one engine, `_sr_core`, behind both `add_sr_zones` and `sr_zone_table`):
1. **Anchored clustering.** Pivots joined a zone if within `cluster_pct` of its RUNNING MEAN,
   which moves as pivots join — zones crept to 0.257% against a 0.15% setting. Now the whole band
   (min-max of the pivots) must fit.
2. **Break retirement.** Crossing a zone did nothing; 48 of 54 zones on one chart had been broken
   and held beyond. `break_bars` consecutive closes on the far side retire it; a close back RESETS
   the count, so a wick-and-reclaim does not kill a level.
3. **Farthest-from-price eviction.** Found by the study, not the chart: the legacy rule dropped the
   least-touched zone, so old strong levels held every slot and each new zone near price was
   evicted as it formed. BTC 4h ended 2022-26 with 40 zones a median 67% from price, 1 within 5%.

Also found while reading the legacy code, and fixed on the new path: the two "mirror" functions
evicted with DIFFERENT tie-breaks, and `sr_zone_table` used the SLOT index as the zone id, so an
evicted zone and its replacement shared an id and the chart's one-line-per-zone step dropped one.

**Legacy is preserved on its original code path** and reached by `SR_SENSITIVITY = None`. That was
proved byte-identical against the actual pre-change code, run in a temporary git worktree —
asserting it would not have been enough. `add_sr_zones` defaults to legacy too, because the
scenarios that read it (`level_event`, `zone_top`) have results recorded in docs/.

**The study** (`experiments/sr_zone_search.py`) and its verdict are in docs/WHAT_WORKS.md. The short
version: zones beat shuffled bars but not the same zones moved 1-3 ATR, so they mark AREAS. That
turned the knob from a quality dial into a CLARITY dial, and the first selection rule — argmax of
train edge — had to go: it chose a 15m setting that drew 0.5 lines and lost forward.

Two measurement lessons worth keeping:
- **Clutter must be measured as what is DRAWN.** The first metric counted every live zone,
  including ones 25% from price that no chart shows; it now counts zones within 20 ATR.
- **Distinct zones are not lines on screen.** On notebook 21 the 4h layer went from 9 zones to 18
  and looked like a regression — but with retirement each is short-lived, and lines visible at any
  moment went 5.1 -> 1.2. Across all layers: ~52 -> ~7.

**Precedence, and what that means per notebook.** An explicit setting always wins over the table
(`sr_params(tf, level, **overrides)`, None = not stated). Notebook 21 states `SR_SENSITIVITY` in
place of its four S/R values and gets the full preset. Notebooks 18-20 still state
`ZONES_LEFT` etc., so they keep those and take only `break_bars` and anchoring from the table —
their files were not edited. Backups: `notebooks/backups/2026-09-27_pre_sr_tuning/`.

### Level age (2026-09-27) — the two age limits had never been measured

Asked whether `FVG_MAX_AGE_BARS` and `ZONE_LOOKBACK` were tested: they were not.
`max_age_bars=500` was chosen when the FVG detector was built, to bound the per-gap mitigation scan
(0 = no limit is exact but O(bars) per unfilled gap); `fvg_veto_search` varied only the VETO's age
(20/60), never the detector's. `zone_lookback_bars=2000` (e4b63fd) fixed "1 of 40 zones near price" —
a symptom of the legacy least-touched eviction, which the S/R study later fixed at the root. Its
reason is gone; the setting stayed because it is the user's.

`experiments/level_age_study.py` measured age directly (verdict in docs/WHAT_WORKS.md): no age
effect either way. The user's example — BTC back at 86k months later — is real price behaviour, but
the evidence says price reacts to the AREA, and a line placed $2-5k away does as well. Keeping old
levels is harmless; it just adds lines.

Two traps in the measurement worth keeping:
- **Age counts from the zone's FIRST pivot**, not from when it earned enough touches to be drawn.
  The segment table's first KEPT row is the latter, so birth is taken from the unfiltered segments.
- **The shift null must keep the level's birth and size.** A shifted FVG band that already surrounds
  price at birth has no approach side and is not a test; it is skipped, as a real one would be.

### Exit rules: moved target and FVG exit (2026-09-27)

Asked for two rules from one screenshot (nb21 #04, 0.1R short of 3R, then stopped). Built into the
ENGINE, because both are per-trade: a target that moves is that trade's own state, and "a gap near
THIS trade's target" depends on its own stop. Neither can be a global signal array.

- `tp_move_*` (BacktestConfig): once per trade, on the bar's CLOSE, after every exit, applied from
  the NEXT bar. A bar that reached the target zone and gave it back has unknown intrabar order, so
  it may not also fill the new target -- the test's bar 2 would have, at 97.4 against 98.2.
  Rungs that close nothing (breakeven moves) are not moved: they are stop rules. Already past the
  new target -> closed at that close.
- `tp_ref_*_col` (BacktestConfig): a second target per trade, read ONCE at the entry bar. When one
  bar reaches it and a ladder level, the NEARER one fills first -- price cannot reach the far one
  without passing the near one. The stop still wins a bar that hits both under stop_first.
- The FVG level: `fvg_on_grid` places every timeframe's gaps on the base grid (live from the third
  candle's CLOSE, mitigation re-checked on the base bars, expiry in the gap's own bars), and
  `strategies.fvg_target` picks, per bar, the gap a trade opened there would aim at. It uses the
  lab's own `fvg_kwargs`, so the gap a trade exits on is one the chart draws.
- Off is byte-identical (golden tests) and adds no trade columns. With either on, trades gain
  `target_moved_*` / `ref_target`, and the chart draws a moved target as a STEP and the FVG level as
  a second segment -- inside the existing target trace, because every picker addresses a trade's
  traces by the fixed TRADE_TRACES count.

`FvgLab.retrade(**exit_settings)` re-runs only the sim (EXIT_KEYS), proved equal to a full rebuild;
`run_arms(CFG)` uses it when every COMPARE arm touches exit settings only -- 4 arms in 6 s, not 24.

**Found on the way: `run_grid` had been broken since 8123542.** It built the kernel's arguments by
hand and fell behind when the secondary-exit arguments were added: every sweep died on "expected 70
arguments, got 59", and no test ran it. It now goes through `invoke_kernel` like `run_backtest`,
and `test_the_sweep_runs_again` runs it.

**The test harness** (`experiments/exit_rules_search.py`) builds 4h from 1h (the 4h cache starts
2025-08) and switches drawing-only settings off; both were proved to change no trade on notebook
21's window. The 2022Q1 warm-up needed 1h bars from 2021-08, which the loader FETCHED from Binance's
public API into the cache (~2,400 bars) -- normal incremental behaviour, noted because it happened.

Verdict in docs/WHAT_WORKS.md: no arm beats noise, and the strategy loses 0.157R per trade after
costs over 1,194 trades. The lesson worth keeping: **a rule drawn around one trade always fixes that
trade.** Notebook 21's window made both look like +3R to +5R improvements; four and a half years
said the aggressive versions cost 30R forward.

### Strategies as files, notebooks as views (2026-09-27)

Asked for a structure that scales: every idea had become a new numbered notebook with a copied
config, and the copy tests kept breaking on the owner's own edits (FVG_MAX_AGE_BARS in 21 was the
latest). Now: `notebooks/strategies/<name>.py` (what is traded), `lab_config.py` + `lab.ipynb` (one
strategy on one window) and `evaluate_config.py` + `evaluate.ipynb` (the verdict over 19 quarters).
Details in docs/NOTEBOOK_GUIDE.md "Start here".

Decisions worth knowing:
- The split is by WHO READS A SETTING: the strategy file holds everything the sim or the loader
  needs to produce trades (including gap detection, since the veto and FVG exit read gaps); the
  view holds the window and everything only the chart reads. Proved exact on the first file:
  `tl_break_confirm.py` + `lab_config.py` reproduce `nb21_config.py` value for value.
- `COMPARE` lives in the strategy, not the view: the same arms are the lab's table on a window and
  the evaluation's table over the quarters. The first file adds `no confirmation`, the question
  notebook 21 was built around -- over 19 quarters it is noise too (t 1.12; +45R train, -10R
  forward).
- `RETRADE_KEYS` widened from the four exit toggles to every setting the loader does not read
  (confirmation, stops, targets, costs, veto). The guard is a test that PARSES the loader's source
  for `c.X` / `_get(c, "X")` and fails on any overlap -- a list kept correct by memory would not
  stay correct.
- `experiments/evaluate.py` owns the quarter/window/4h helpers and `exit_rules_search` imports them;
  after the refactor it reproduced its recorded CSV exactly.
- Drawing-only settings default OFF in the evaluation window (`_WINDOW_ONLY`), and a test checks the
  evaluation's window reproduces the lab's trades on the lab's window.

### Notebook 21: config re-arranged, exit tags on the chart, and "when does it work" (2026-09-27)

The user preferred to stay on notebook 21 rather than the lab/evaluate layout (which stays in the
repo, unused for now). `nb21_config.py` was re-arranged into §1 market & dates, §2 entry, §3 exit
with the two exit strategies as named blocks, §4 money, §5 A/B, §6 gaps, §7 S/R, §8 chart --
backup in notebooks/backups/2026-09-27_pre_nb21_restructure/, every value proved unchanged except
`tag=` added to TP_MOVE / FVG_EXIT and a new EXIT_LABELS.

EXIT TAGS: `quant/research/exit_labels.py` gives each trade `exit_tag` (TP, SL, BE, TP·MOVED,
TP·FVG, open) and `exit_why`, a sentence recomputed from the trade and the bars with the engine's
own definitions -- which trigger moved the target and from where to where, or which timeframe's gap
filled and how far short of the target. `pattern_figure(exit_labels=True)` writes the tag on the
exit marker and the sentence in every hover. Two things worth knowing:
- **The tag is drawn with `texttemplate="%{customdata[3]}"`, never a `text` array.** Rewind drops
  markers after its cut and filters customdata with them, but not `text`; and the exits trace is NOT
  in time order (longs and shorts run separately and can overlap -- #05 exits after #06), so a cut
  removes points from the middle and a text array would slide every later label onto the wrong
  trade. Checked by driving the real rewind in the browser: cut at Jun 14 12:00, #05 dropped from
  the middle, #06 still reads SL.
- The labeller must be handed the SAME rule settings the run used; a test that labelled with a
  different `after_bars` reported a time trigger the sim never had.

The regime study and its trap (ranking by R ranks losers by stop width) are in docs/WHAT_WORKS.md.

### "5m+15m" trades, and TRADE_TFS (2026-09-29)

A trigger of "5m+15m" is ONE trade: `trendline_trigger` re-runs each timeframe's rule on its own
and names every one that holds on the entry bar -- #05 (06-11 17:55) broke 5m·R69 and 15m·R12,
both confirmed by 17:55. There was no way to stop a timeframe trading: fvg_lab always passed the
chart's own timeframe ("" prefix) plus every LINE_TFS frame as `tl_prefixes`. `TRADE_TFS` now picks
which of the FITTED timeframes trade (the rest stay fitted and drawn); None = all, so every older
config is unchanged. It is a RETRADE_KEY, so an A/B of it costs one sim per arm.

**Evaluator fix found on the way:** `evaluate.arms()` scored everything by TOTAL R, and "1h only"
came out at t 2.79 -- purely because it takes 160 trades instead of 955 of a losing strategy. Its
R per trade was unchanged. Arms that change the trade count by more than 20% are now judged per
trade (`dR/trade`, `t/trade`), and the verdict says so. The same trap the FVG-veto study documented,
re-found in a new tool: any arm that REMOVES trades has to be read per trade.

Two test slips worth not repeating: `"15m"` contains the text `"5m"` (split the label on "+"), and
an assert message on its own line needs a backslash or parentheses.

### Four per-trade time/stop rules, settable per line timeframe (2026-09-29)

TP decay (every N hours the target loses x% of its ORIGINAL distance, linear: 2% a day for 5 days =
10%), stop steps (at x% of the way to the target move the stop y% of the risk; 100 = breakeven),
stop by time (after N hours, optionally on the first close in profit), and a hard close after N
hours. The hour settings can be a dict by LINE timeframe.

- **Per trade, not per bar.** fvg_lab works out, for every bar, which line would have fired a trade
  there -- the COARSEST when several did, so "5m+15m" is a 15m trade -- and writes each rule's value
  in BARS to a column; the engine reads it ONCE at the entry bar (`*_col` fields, like tp_ref).
- **Kernel state lives in trade-indexed `t_*` arrays**, not the slot-indexed `o_*` ones, so none of
  the four compaction blocks had to grow. `t_tp_orig` keeps each ladder level as set at entry, so a
  moved target and a decayed one combine as the CLOSER of the two instead of compounding.
- Stop steps needed no new mechanism: ladder rungs that close nothing, with a new move mode
  `risk_pct`. `t_stop_by` records who moved the stop (1 rung, 2 time rule), surfaced as
  `stop_moved_by`, so a stop-out at a moved stop is labelled SL·STEP / SL·TSTOP rather than reading
  like a broken chart.
- Found by a test: a fill on a DECAYED target was labelled plain `take_profit` -- the fill code knew
  only moved targets. The reason now names whichever change was in force.
- The user put "5m" (the chart's own timeframe) in LINE_TFS, which fitted it twice and would trade
  every 5m break under two names; fvg_lab now drops TF from LINE_TFS.
- **The notebook-21 "copy of 20" test is gone**, replaced by a check that the config carries what
  the lab reads. It broke on four of the owner's edits in two days and guarded against a build
  script re-imposing values, which can no longer happen. The config line cap went 160 -> 200; the
  comment-ratio cap still stops prose.

Verdict in docs/WHAT_WORKS.md: none of the four beats noise.

### Notebook 22: notebook 21's strategy on gold, oil and FX (2026-10-01)

`nb22_config.py` reads nb21's settings FRESH each run (`BASE = "nb21_config.py"`) and states only
the markets and their costs, so 22 always tests what 21 trades. Verdict in docs/WHAT_WORKS.md: only
USDJPY passed, and it did not replicate on EURJPY / GBPJPY.

- **Only 5m is downloaded; 15m/1h/4h are resampled from it** (`frames_from_5m`), so every market's
  frames come from one source. Proved exact on BTC: identical trades to the native frames
  (`test_frames_built_from_5m_trade_exactly_like_the_native_frames`).
- **A market's costs REPLACE notebook 21's** (fee_bps / slippage_bps / spread / commission_per_lot,
  unstated = 0) -- otherwise Binance's 8 bps fee would be charged on a gold CFD.
- Dukascopy oil is `E_Light` / `E_Brent`, now mapped as "WTI" / "BRENT" in quant/data/dukascopy.py.
- **A Dukascopy request can hang forever.** EURJPY stalled at 2023-09 for 20 minutes with no error;
  the fetch now runs one month per process under `timeout 90` with three tries. Watch the cache
  file's last bar, not the log, to tell a slow download from a dead one.
- R is the unit throughout. In money terms FX positions are capped by the non-margin sim at account
  equity (allow_leverage=False), so a +3.6R USDJPY window shows only +0.34% -- real FX needs leverage.

### Email alerts: quant.alerts (2026-10-07)

The first LIVE piece of the repo: it emails when a configured pattern forms on a closed candle and
never trades. Guide: docs/ALERTS.md. The user chose:

- Gmail with an App Password, kept in .env;
- run on this PC;
- urgent alerts at once and a 15-minute digest for the rest;
- Gold, USDJPY and BTC on 15m/1h/4h.

They asked for **one simple example first**: candlestick patterns only. Notebook 21's setups and
trendline breaks are the next detector kinds, deliberately not built yet.

- **Design.** One 5m feed per market, with every timeframe resampled from it. A cursor per
  (alert, market, tf). Events are keyed by a hash, so a re-judged bar can never mail twice. An email
  goes into an outbox before it is sent. The config is re-read every tick, and a broken edit keeps
  the last good one. A scheduled task (`scripts/install_alerts_task.ps1`, which the USER runs)
  restarts the monitor at logon and every 5 minutes as a watchdog.
- **A bar is judged 90 s after it closes, for EVERY market.** Dukascopy publishes ~1 minute late
  and Binance at once. Waiting the same for both puts one bar close's signals in one email instead
  of two.
- **The weekend needs a rule.** Friday's 20:00 4h bar never receives its last 5m bar, so "data
  reaches the close" alone would leave it unjudged until Monday. It is judged once the feed has
  answered for `close_grace_minutes` (20) past the close with nothing more. That is 20, not 10,
  because a feed that is merely LATE would otherwise have a half-built candle judged.
- **A shut market used to be polled every minute all weekend**: its pairs stay "due" because no
  bar comes to advance the cursor. Empty polls now back off 1, 2, 4 … 15 minutes, the same as
  failed ones. Tested: ≤ 12 polls in 2 hours.
- **dukascopy_python logs every page at INFO in LOCAL time** (`22:35` on a UTC+5 machine at 17:35
  UTC), and resets its own level on each call, so `setLevel` does nothing. A logger FILTER silences
  it. The bars themselves ARE UTC: checked against Binance, both end on the same 5m bar.
- **A cp1252 console cannot print ⚡**, which the subject of an urgent email carries, so the CLI
  reconfigures stdout with `errors="replace"`.
- How often the example fires (Mar–Jul 2026, all three markets, per day): engulfing 15m ~38 / 1h ~10
  / 4h ~2.5; hammer + shooting star 15m ~10 / 1h ~2.4 / 4h ~0.6. So engulfing is urgent only on 4h
  and is not watched on 15m. A live 24h dry run found 28 signals.
- Cost: a full 19-day backfill of three markets ~19 s. A due poll is ~2 s (Binance) or ~4 s
  (Dukascopy). Detection takes milliseconds, after a ~2 s numba compile per process.
- Two tests passed with their rule deleted (the settle wait, and the grace measured against the last
  poll rather than `now`). Both turned out to be redundant: the market-is-due check already waits
  for the settle, and grace only runs right after a successful poll. The finality rule was
  simplified and given its own direct test. Every rule in `tests/test_alerts.py` is now caught when
  broken.

### Alerts: the full menu, and a config of switches (2026-10-09)

The user asked for an easy config and a list of everything an alert can use. The engine already
took any kind, so this added 14 kinds next to `candle`. Each is a thin wrapper over an indicator
in `quant/` that is already tested. Together with ~1,380 Dukascopy instruments that makes the
catalogue: `python -m quant.alerts list`, and docs/ALERTS_CATALOGUE.md generated from the same
code.

- **The config is a panel of switches.**
  - Every alert has `on=`.
  - The file ships one example of each kind, OFF, with its measured `~N/day` on Gold + USDJPY +
    BTC (Mar–Aug 2026).
  - The three alerts that were on are unchanged, value for value.
  - The email section now defaults from the kind, so `category=` and `CATEGORIES` are optional.
- **A setting a kind does not take is an error, not a default.** Each kind declares
  `params = {name: (default, meaning)}`, and the same declaration drives validation and the
  catalogue. OFF alerts are validated too, so switching one on is never the moment it breaks.
- **Switching an alert off and on is not an outage.** Before this, its old cursor survived, and
  ON again would have judged every candle since as "while offline". Now each tick deletes the
  cursor of any (alert, market, tf) the config no longer runs. A PC that was off keeps its cursors.
- **Three fixed truncation cuts are not enough to catch a lookahead.** A `.shift(-1)` changes only
  the last candle of a cut, and three cuts at fixed bars let it through on ma_cross, rsi and
  big_candle. The test now cuts AT the candles each kind fires on (up to 25) plus 10 random ones.
  That is also the real alerting property: a signal on bar i must exist when the data ends at i.
- **The sharper test found a real crash:** `add_candle_patterns` on fewer candles than a pattern
  spans. `_Anatomy.p(arr, k)` returned `k + len - k` items when k > len, because `arr[:-k]` is
  empty. A monitor meets this on a market it has just started to watch. Fixed (pad =
  min(k, len)); byte-identical for every normal frame; tested in test_patterns.py.
- **Setups reuse the backtest's own `RuleStrategy` once/reset logic,** not a rising edge, so an
  alert fires on the bar the backtest would have entered. `time_entry` (the metronome) and
  `mtf_trendline` (it needs other timeframes' lines prepared outside) are excluded. Notebook 21's
  own multi-timeframe setup is still not an alert kind.
- **Dukascopy symbols:** `_instrument` now accepts any of dukascopy_python's 1,380 codes as given
  (case-insensitive), plus short names for metals, indices and DXY. Live fetches were checked for
  E_SandP-500, XPT.CMD/USD, DOLLAR.IDX/USD and BTC/USD. The config validates a Dukascopy market
  offline against that list.
- **Cost of switching things on:** history kept = the heaviest ON alert's warm-up. That is 19 days
  for the default three and 147 with everything in the file on (EMA-200 on 4h needs ~600 candles).

### Alerts: formation, and breaks by a rule (2026-10-11)

The user asked for an alert when a pattern or level FORMS, and another at the exact candle that
breaks it by a rule, e.g. "2 candles formed below the 5m trendline".

- **Formed events.**
  - **trendline:** the line's born_i from trendline_table, which is the bar its last pivot
    confirmed and the bar it is first published. The note reads the level and touches from the
    per-bar columns AT that bar; the table's touches are final and would repaint.
  - **chart:** a new opt-in hook, `add_chart_patterns(_formed=[])`, receives every shape on the
    bar it is registered. The breakout rows (and chart_pattern_shapes' formed_i) exist only for
    shapes that later broke out, so taking formations from them would be a lookahead. On BTC 1h
    the four tops/bottoms shapes registered 23 times in 184 days and broke out 9.
  - **fvg:** already had formed and filled.
- **Break rule** (trendline and sr_zone): closes / full / colour, plus confirm for trendlines.
  - Counted from the first close through; a close back ends the break; fires once.
  - First tried by reusing the research `_tl_entry`. Its `closes` matches exactly, and a test
    keeps it that way: 97 / 72 / 61 identical alerts on BTC 5m for closes = 1 / 2 / 3.
  - Its `tl_full_m` / `tl_dir_n` count the break candle itself, and hold the line only
    max(n, m) - 1 bars. "2 whole candles below" therefore needed the crossing candle to be wholly
    below already: 0.02 a day. Counted from the break it is 0.8 a day.
  - So `_sustained()` is the alert's own, with the semantics written down in detectors.py.
- **A break names its line by when it formed** ("line formed 10 Oct 04:05 · 3 touches"), not by
  the S7 / R3 id. Ids are numbered within the frame the detector sees, and each tick sees a
  different window.
- **Rates** on Gold + USDJPY + BTC, Mar–Aug 2026:
  - 5m trendline, 2 closes beyond: 2.4 a day;
  - trendline formed, 1h + 4h: 0.6;
  - tops & bottoms formed + breakout, 1h + 4h: 0.6;
  - S/R zone, 2 closes beyond, 4h: 0.8.
- **Live check:** a 72 h dry run on the user's example found 6 breaks across BTC, gold and
  USDJPY, plus 2 formations.

### Alerts on a free cloud server (2026-10-11)

The user wanted the monitor running without their PC on. Chosen: **Oracle Cloud Always Free**.
Step-by-step guide in docs/ALERTS_CLOUD.md; `scripts/install_alerts_linux.sh` installs it as a
systemd service.

- **Free-tier facts** (checked 2026-10-11 on Oracle's own page):
  - the Arm allowance is now **2 OCPU / 12 GB**, not the 4 / 24 most guides still quote;
  - idle reclaim applies under 20% CPU, network and memory over 7 days;
  - Always Free compute exists only in the home region, which is permanent.

  The monitor will look idle. The usual fix is upgrading to Pay As You Go, which users and Oracle
  emails say stops reclaim and keeps Always Free free. Oracle's page does not state the exemption.
- **Binance refuses US servers and many datacenter ranges.** Railway reports even its Netherlands
  and Singapore regions. Step 7 of the guide tests it with one curl. The fallback is Dukascopy
  `BTC/USD`, measured over 20 days against Binance:
  - 24/7;
  - median close −0.03%;
  - 1h / 4h candles the same colour 96% / 98% of the time;
  - but only 60 of Binance's 108 hourly candle-pattern alerts also fired. Patterns are sensitive
    to exact OHLC, so "same chart" needs Binance itself.
- **What a server needs**, measured rather than guessed:
  - running every alert kind imports only numpy, pandas, numba, pyarrow, scipy, requests,
    dukascopy-python and python-dotenv (no plotly, polars, tqdm or joblib);
  - pinned in requirements-alerts.txt, and test_alerts.py passes in a clean Python 3.12 venv
    holding only those (Ubuntu 24.04 ships 3.12);
  - peak memory is 132 MB for the default three alerts and a 19-day backfill, so the 1 GB AMD
    micro VM is enough when the Arm VM is out of capacity.
- **Not tested here:** the systemd half of the install script (no Linux or WSL on the dev PC).
  It is syntax-checked, and the venv half and the Python commands it runs are proved. The branch
  must be PUSHED for the server to clone it (the repo is public; only `main` was on GitHub).

### Cloud host: Google Cloud, not Oracle (2026-10-12)

- **Oracle's free sign-up failed from Pakistan.** Its fraud check is known to refuse PIN-type debit
  cards, cards outside the US/EU, VPNs, and IP/billing-country mismatches. The user has a Dubai
  card but is located in Pakistan, which is exactly such a mismatch. PayPal does not operate in
  Pakistan.
- **Survey of free always-on options (2026-10):**
  - Free indefinitely AND a real always-on VM: only Oracle Always Free and Google's e2-micro.
  - Free for a limited time: Azure (12 months), AWS (6 months / credits).
  - They sleep: Koyeb (scales to zero after 1 h, no workers or volumes) and Render.
  - No free tier: Fly.io (about $2 a month).
  - PythonAnywhere: $10 a month for an always-on task.
  - Northflank: claims always-on, but compute and volumes are vague and it says "not for
    production".
  - GitHub Actions: runs 5–30 minutes late, can drop runs, and is on US IPs.
- **Chosen: Google Cloud's free tier.** docs/ALERTS_CLOUD.md was rewritten for it.
  - Always Free continues after the 90-day trial only if the account is upgraded; otherwise
    billing is disabled and access is lost.
  - Only us-west1, us-central1 and us-east1 qualify.
  - The disk must be *Standard* persistent; the console default, *Balanced*, is charged.
  - 1 GB of outbound traffic a month.
  - Whether the in-use external IPv4 is charged on the free VM is contested: older Google pages
    say it is free, a 2026 aggregator says $0.005 an hour. The guide's step 11 reads the bill.
- **Binance from a US server:** api.binance.com answers 451. The feed now falls back to
  `data-api.binance.vision`, which serves the same /klines (71 of 71 candles identical, checked
  live), and remembers which host answered. Whether that host also refuses US servers is
  unknown; step 7 of the guide tests it. If both refuse, BTC moves to Dukascopy `BTC/USD`.

### JJ Simon's "fair pricing theory", and testing its core (2026-10-13)

**The source:** a 2026 podcast with a prop-firm trader, about $1.5–1.8M in payouts against about
$400k spent on fees. He trades NQ futures on the 1-minute chart, price only. His idea:
- **Fair price:**
  - the session's opening price (9:30 ET; also the 2 pm, Asia and London opens);
  - on scheduled 8:30 news days, the price just BEFORE the news ("priced in");
  - after surprise news, the consolidation that follows.
- **Trades, only in the first 90 minutes of each session:**
  - one continuation in the opening candle's direction;
  - then reversions back toward fair price, entering on a candle close:
    - a displacement: body bigger than the previous opposite-coloured candle's, closing beyond its
      wick;
    - or a break of structure: a close beyond a swing.
- **Targets and stops are static dollar amounts chosen for each prop firm's rules,** not the
  chart: evaluations 25/38 points, funded accounts bigger.
- **Three losses in a row ends the session.**
- **He says the edge per trade is "slight".** The money comes from running it across 40+ prop
  accounts, where only evaluation fees are at risk.

**Tested** in `experiments/nq_open_reversion.py`: the NY-open reversion as he states it, on
Dukascopy's Nasdaq 100, 1,243 days 2022–2026. Verdict in docs/WHAT_WORKS.md:
- no bias toward the open — a metronome trading AWAY from it beats one trading toward it;
- his entries score the same as the metronome;
- -0.08R a trade after NQ costs, negative every year.

Gotchas, for anyone extending it:
- **His points are 2026 points.** The video's trades are July–August 2026 (CPI on "Tuesday July
  14th"), with Nasdaq near 30,000. In 2022 Nasdaq was near 12,400, so a fixed 25-point stop would
  be 2.5× wider relative to the market. The main test scales stop and target to each day's price;
  his literal fixed points give the same verdict.
- **Time zones:** 9:30 ET is 13:30 UTC in summer and 14:30 UTC in winter. The sessions are built
  with America/New_York, and a test covers both seasons.
- **Lookahead:** a swing low is only known once the NEXT candle closes. Counting it one candle
  early changes a result only when a break lands on exactly that candle, so the no-lookahead test
  cuts at every bar; four fixed cuts let it through.
- **The 3-loss rule is applied after the engine run.** With one position at a time, dropping a
  session's trades after its third loss in a row is exactly the same as having stopped trading.
- **Not tested yet:** his "A+" news-day reversion to the pre-news price (it needs a CPI/PPI/NFP
  calendar), the opening continuation, and his discretion.

### The economic calendar (`quant.news`), and the news-day test (2026-10-13)

The user asked for news as a feature: criticality, actual/forecast/previous, sentiment, use in
research and alerts (e.g. a reminder the day before critical news), and a TradingView-style strip
on the charts. docs/NEWS.md is the guide. What was found on the way:

- **Forex Factory's website cannot be scraped.**
  - Calendar and news pages answer "403 Just a moment…" (`cf-mitigated: challenge`).
  - Getting past that means defeating a bot check, which is not done here.
  - The weekly export (`nfs.faireconomy.media/ff_calendar_thisweek.json`) is open. It has exact
    times with their offset, impact, forecast and previous, but no actual and no other week.
  - The XML version has the same events with times in UTC.
- **The scraped archive (Hugging Face, Tropstan/Forex_Factory_Calendar) has two clock faults,
  and its dates are right.**
  1. **Scraped in Tehran time.** Iran abolished daylight saving in 2022, but 2023–25 rows are still
     stamped +04:30, so they read an hour early (claims at 7:30, ISM 9:00). Re-reading the wall
     time in true `Asia/Tehran` puts every one on its official minute.
  2. **30% of rows are at 00:00.** Forex Factory prints a time only on a group's first row, and
     the scrape was re-sorted.
     - Their date is right: all 24 CPI dates of 2023–24 checked.
     - My first measure of "8:30 releases stamped at 15:30 New York" was an artefact. Midnight in
       Tehran is 15:30 New York the previous day.
  3. **The hour Tehran's clocks went back happens twice.** The first pass (daylight time) is
     taken, which puts the 21 Sep 2022 FOMC press conference on its official 14:30.
- **FF's "usual effect" text** gives each event's direction ("'Actual' less than 'Forecast' is good
  for currency"). The hand-written rules in `catalog.direction` match it on 376/376 events with
  values. That matters because the cloud monitor has no archive.
- **Sizes:**
  - archive CSV 68 MB; stored repaired 1.4 MB, with directions 10 KB;
  - the merged calendar (83k events) is 3.6 MB and builds in ~5 s. It was 18 s until categories,
    directions and values were computed per DISTINCT title/value rather than per row.
- **JBlanked** (free key, one request per 5 minutes) serves Forex Factory's calendar WITH actuals
  by date range.
  - **Format (from its own source code):** `"Date": "2024.02.08 15:30:00"`, plus `Name`,
    `Currency`, `Event_ID`, `Actual`, `Forecast`, `Previous`, `Impact` and so on.
  - **Its clock:** the client's offset table (GMT = 3, EST = 7) implies MetaTrader broker time,
    i.e. New York + 7 hours, which follows US daylight saving.
  - **The trap:** calibrating on one week cannot tell broker time from Athens, Moscow or GMT+3.
    The first version, run in October, would have picked fixed GMT+3 and been an hour wrong all
    winter, with JBlanked's "exact" time beating the official one.
  - **Now:** rows are stored RAW, and the zone is decided at every build from the feed, the
    archive and the official US times on JBlanked's own dates. A tie between candidates that
    differ somewhere in the year is refused, so the rows keep only their date and lend only their
    numbers. Actuals are put in Forex Factory's printed units.
  - Mutation-checked: 5 rules.
  - **Still unseen live:** no key yet.
- **FRED** release names are matched by NAME at run time. All seven were checked against FRED's
  public release list: CPI rid 10, PPI 46, Employment Situation 50, Advance Monthly Sales for
  Retail and Food Services 9, Personal Income and Outlays 54, Gross Domestic Product 53, FOMC
  Press Release 101.
  - Both APIs answer from this PC; without a key, FRED says "api_key is not set" and JBlanked
    returns 401.
  - FRED's WEBSITE times out for scripted requests from here; the API does not.
  - **To check once the key exists:** do FOMC Press Release (101) dates include press releases
    that are not rate decisions?
- **Gaps until the keys exist:** the calendar has no actuals after 2025-04-07 and no dates for
  2025-04 .. 2026-10, so the lab's June 2026 window shows no news strip yet. The news-day test runs
  on Nov 2021 – Apr 2025 for now; with the keys, rerun
  `python -m quant.news update && python -m quant.news backfill-jb && python -m
  experiments.nq_news_reversion` and the forward half fills in.
- **The news-day test** (verdict in WHAT_WORKS.md): -0.091R a trade, negative before costs,
  news days no better than quiet days. Big-surprise days are worse, as JJ says, but that is 28 days.
- **Alerts:** news notices are events in the same SQLite table (alert name `news`, reserved).
  - A digest window that crosses midnight (20:00 + 6 h) needs the PREVIOUS day's slot. The first
    version missed that, and a test caught it.
  - Emails without news were proved byte-identical to before on 300 random cases.
- **Chart:** the strip sits on an overlay axis fixed at [0, 1], and its menu is appended LAST. The
  cascades address `updatemenus[1]/[2]/[4]` by index, so they keep working.
  - Rewind keeps the schedule (known in advance) and clips only the actuals, which live on
    invisible markers of their own.
  - Verified in a browser: the 11 Jul 2024 CPI hover reads A -0.1% vs F 0.1%, "worse for USD",
    -1.5σ; after rewinding to 12:00 that day the actual is gone and the marker stays.


### News setup finished (2026-10-14)

Both keys are in `.env`.
- **FRED headline days from first prints:** identical to the archive 2022–2025, and the 2025
  shutdown comes out right.
- **FOMC decisions from the Fed's own calendar page:** 56 decisions 2021–2027, and the 26 in the
  archive's span match exactly.
- **JBlanked:** every calendar endpoint needs paid credits. The monitor now remembers a "requires
  credits" answer and leaves the key alone for a day. Whether to buy credits is the user's call.
- **News-day test rerun in two scopes** (complete calendar to Apr 2025; official releases to Sep
  2026): the verdict holds on the whole span, -0.069R a trade, entries no better than the
  metronome. See WHAT_WORKS.md.
- **Gotchas:**
  - FRED's `output_type=4` needs `realtime_start=1776-07-04`, `realtime_end=9999-12-31`, or it
    answers "No vintage dates exist" for today's window.
  - FRED's WEBSITE times out for scripted requests from here; its API does not.
- **Mutation-checked:** 7 rules (artifacts, one per month, first prints vs calendar, notation
  votes, broken Fed page, no-credits memory, complete-scope end).

### News blackout switch (2026-10-14)

- **The switch:** `NEWS_BLACKOUT` in `notebooks/strategies/tl_break_confirm.py`, OFF, plus a COMPARE
  arm "news blackout 30/30". It is applied in `fvg_lab._trade` as one more may-enter condition
  beside the FVG veto. It is a RETRADE key.
- **Coverage is USD "critical"** on purpose. After April 2025 the calendar has only the official
  releases (FRED + the Fed), and "critical" is the level covered identically in all 19 quarters.
- **19-quarter verdict:** 11 of 1,194 trades touched, t/trade 0.93. Too rare to matter; it stays
  off. See WHAT_WORKS.md.
- **Gotcha in the test:** `numpy.bool_ is True` is always False. Compare with `bool(x) == ...`.

### US actuals from the agencies (2026-10-14)

The user could not buy JBlanked credits and asked for a permitted source of the actual numbers
("collecting data is one problem; bypassing anti-bot protection is another"). Checked by robots.txt
and challenge pages: Forex Factory's site, Investing.com and Myfxbook sit behind bot checks;
TradingView's calendar host disallows everything; Yahoo ignores the day and needs JavaScript;
Nasdaq's calendar lacks CPI and NFP; Trading Economics' guest key is gone (410). The agencies
themselves are open, free and official: `quant/news/official.py`, docs/NEWS.md has the guide.

- **History from FRED's vintages (ALFRED), as published that day.** Payrolls July 2024 = 114K
  (158,723 - June as revised IN THAT REPORT, 158,609); from today's data it reads 85K. One request
  per series returns every vintage needed (`output_type=2` + `vintage_dates`, wide columns
  `PAYEMS_20240705`).
- **Validated: 900 of 901 identical** to the archive's printed actuals, every one of 21 titles, 2022 -
  Apr 2025. The one: the Fed of Jan 2022, which FF printed "<0.25%".
- **Live:** BLS API v1 (no key, 25 a day) for the BLS titles seconds after 8:30; FRED for the rest
  when it posts; the Fed's statement page at 14:00. Replayed against the real servers on the latest
  release of every title: identical to the stored history wherever nothing was revised since.
- **Gotchas, each found on real data:**
  - GDP's second estimate can repeat the first (27 Nov 2024, 27 Feb 2025), and FRED then records NO
    vintage that day, so counting FRED's revisions put later stages one off. Stages come from the
    release days in FRED's release calendar instead.
  - FRED posts late sometimes: the Philly Fed of 17 Nov 2022 is stamped Sunday 27 Nov. Weekend rows
    keep their date only and `calendar._align_official` ties them to the release up to 14 days back.
  - The 2025 shutdown published two months on one day (JOLTS Sep+Oct on 9 Dec; CPI y/y and the
    unemployment rate in December). The first version kept the OLDER month: four wrong numbers.
  - Fed statements on a cut say "by 1/2 percentage point to 4-3/4 to 5 percent". The first regex
    missed that wording, i.e. every live decision that moved the rate. Caught by the test.
  - December's y/y is released in January: the live BLS request must reach two years back.
  - After the archive ends, claims/Philly/Empire/durables/JOLTS existed only as agency rows with no
    impact, so they were level "none" and invisible. An unrated event now takes FF's LAST rating.
  - A test fixture patched `O.time.sleep`, i.e. the GLOBAL time.sleep, which silently disabled the
    FRED pacer in the pacer's own test.
- **Speed:** the monitor's first run went 138 s -> 58 s, the full history ~4 min -> 62 s (four
  workers behind one thread-safe pacer at FRED's 2 requests a second; identical output).
- **The monitor's order changed:** `LiveNews.refresh` (before the candle checks) is now the feed
  only; FRED, the Fed's calendar and the agencies' history run in `LiveNews.background`, which
  `engine.tick` calls AFTER the candle emails are delivered. The Fed's calendar goes first, because
  the history reads its decision days (the first version had no rate on a fresh store).
- **Results emails:** a number is asked for for 3 h (FRED can post an hour late), but one found more
  than 60 min after its release is mailed only if the monitor was already waiting for it -- never
  after the PC was off. A release no source answers (ISM) no longer holds up its group.
- **News-day experiment rerun with the agencies' actuals first:** results files byte-identical.
- **Forecasts stay Forex Factory's:** the archive to Apr 2025 and the weekly feed from 2026-10-11 on.
  Releases in between have actuals but no forecast, hence no surprise or sentiment.
- **Mutation-checked:** 28 rules in test_news_official.py, 4 in test_alerts_news.py.

- **Live test on the real CPI of 14 Oct 2026 -- and the bug it found.** Two scripts ran the release:
  the collector's live path, and the real alerts loop on the user's NEWS settings (emails into a
  list). Reminders went at 11:30:00 and 12:15 UTC, the day-ahead at 15:00, all on time. The RESULT
  WAS WRONG: the BLS API answered 503 at 8:30, the collector fell back to FRED, and FRED's
  `realtime_start` -- which by default is TODAY on every value -- passed August's CPI off as
  September's (0.4% for 0.6%; "worse for USD" where the truth was as-expected / better). Fixed:
  FRED must list a vintage dated the release day (`series/vintagedates`) AND the month must be newer
  than the last published, exactly like the BLS path. The unit tests had faked FRED with honest
  dates, which is why they passed; the fake now stamps every value with "today" like the real one,
  and a test replays that morning. Replayed through the real servers: 0.6 / 0.3 / 3.7 / 2.6 from both
  sources. Also from that morning: the poll made one tick take 40 s, so it now runs after the
  candle emails (TickReport.after) and its number is sent in the same tick; and the titles are asked
  in parallel (FRED alone: all four CPI numbers in 18 s instead of two in 25).

### Market view notebook, the news task, and how far back (2026-10-15)

- **`notebooks/market_view.ipynb` + `market_view_config.py`**: any instrument's latest 2 days on 1m
  (BTC, ETH, NASDAQ = Dukascopy E_NQ-100, SP500, DOW, GOLD, SILVER, OIL, USDJPY, EURUSD, GBPUSD),
  trendlines / S/R / FVGs from 1m 5m 15m 1h 4h, the news strip, no strategy
  (`quant/research/market_view.py`). The window counts CANDLES back from the latest CLOSED one, and
  the forming candle is dropped from every timeframe. Opens on OPEN_WITH (15m/1h/4h lines and gaps,
  1h/4h zones): the 1m layer alone has ~600 gaps in two days of BTC and buried the price.
- **First loads fill the cache gap.** The caches ended Jul-Sep 2026: BTC 1m took 5.7 min (51 days),
  BTC's other timeframes 2.5 min, NAS100 31 s, gold 71 s, USDJPY 56 s. After that a run is ~8 s to
  load and ~14 s to draw.
- **The `quant-news` scheduled task is installed** (scripts/install_news_task.ps1): `update --log`
  at logon + every 6 h, StartWhenAvailable. First run ok (result 0). Forecasts live only in the
  week's feed; `import-log` merges the cloud monitor's feed log for weeks the PC missed.
- **How far back, measured:** the archive 2007-01 -> 2025-04 (every currency); US actuals stored
  2022+; `official --since 2015-01-01 --refetch` (new) read 3,317 releases in 134 s and matched FF
  on 1,861 of 1,873 in 2015-2021. Kept at 2022 on purpose: the agencies win the merge, so a backfill
  would overwrite FF's own print where they differ. Fed decisions only from 2021 (the Fed's page).
- **Gotchas:** the Binance fetcher resets its logger's level on every call, so quieting it needs a
  logging FILTER; FRED refuses a first-prints request whose real-time span holds more than ~2,000
  vintages (weekly claims since 1990), fine from 2015; the browser pane cannot open file:// URLs --
  serve reports/ with the `reports` launch config instead.

### Notebook 23, market hours, period levels, and S/R as bands (2026-10-18)

The user's notebook 21 chart had dozens of S/R lines that price cut straight through. Two causes:
- the tuned "normal" setting has `break_bars = 0` on 5m and 15m, so a zone there is never retired;
- with rewind OFF, `pattern_figure` drew a zone's last revision to the right edge even when it had
  died. That was a bug: only rewind mode honoured a segment's end.
Measured on nb21's own window (BTC 5m, 1 Sep - 19 Oct): the 5m layer drew 63 zones with 16 live at
a time. Retiring after ~1h beyond (`{"5m": 12, "15m": 4, "1h": 2, "4h": 2}`) leaves the 1h/4h layers
with ~5 live zones each and the 5m layer with almost none -- a 4-touch 5m level rarely survives an
hour beyond it. Dead zones now end where they died in every mode.

New, all opt-in (absent = byte-identical charts):
- `SR_STYLE="band"` (the clustering tolerance, widened to every pivot) and `SR_ROLES` (blue support
  / orange resistance, the colour changing at the CLOSE that crossed the level);
- `period_levels` / `session_windows` (quant.indicators.levels) drawn by quant/viz/markets.py;
- `CHART_PATTERNS` / `CANDLE_PATTERNS`, through `quant/research/chart_layers.py` for fvg_lab and
  the market view alike;
- notebook 23, generated FROM nb21_config.py (two S/R values differ on purpose);
- docs/CHART_GUIDE.md, with every pattern name tested against the code.

Gotchas:
- the footer menus are placed in fractions of the plot's width, so one row of three overlapped
  below ~1,400 px; Levels and Sessions moved to a row under News;
- the S/R "none" I first read as a bug was the FVG row, correctly showing that all gaps start hidden;
- the browser pane cannot open file:// -- serve reports/ with the `reports` launch config.

### Warm-up S/R zones, strict trendlines, the trendline alerts config (2026-10-18)

Three follow-ups from the user's screenshots of notebook 21:
- **"S/R zones not carried forward from the warm-up."** They were; what showed were zones that had
  DIED in the warm-up, drawn with rewind on from the first visible candle BACKWARDS to where they
  ended (x_from clamped to the view, x_to not). A fan of grey lines ending exactly at the view start
  looked like levels the view had dropped. Fixed in `_draw_sr`: a segment must reach the window
  (x_to > x_from) or it is not drawn, in both modes; the legend counts zones, not revisions. Pre-dated
  this session's S/R work -- the old rewind branch had it too.
- **A 15m support "poorly formed"** (S15, 11-15 Sep): the default fitter tests only zigzag PIVOTS
  against the line, then refits it by least squares. The 12:30 Sep 11 bar was an OUTSIDE bar (low
  76,047, high 77,700) right after a confirmed low, so the zigzag never made it a pivot -- and its
  wick sat 2.2 ATR under the line. Touches were -0.40/+0.17/+0.46/-0.23 ATR off it. On that window
  17 of 55 15m lines had a CLOSE through them before they were even published. `fit="strict"` keeps
  the RANSAC pair's own line and accepts it only if every candle from the first touch to the publish
  bar is clear (closes never, wicks <= wick_tol_atr). With line_tol_atr 0.3: 34 lines, all clean.
  Opt-in: 19 quarters of notebook 21 show 18% fewer trades and -0.024R/trade forward (t -0.99) -- no
  measurable change, so nb21 and the strategy file keep the default and nb23 + market view use strict.
  nb23 trades 8 times on the window, not 19 (+0.94R vs -9.05R; one window, not evidence).
- **alerts/alerts_config_trendlines.py**: strict trendline alerts (formed 1h/4h ~0.3/day, 2 closes
  1h/4h ~0.1/day, 15m break confirmed ~0.3/day) + engulfing / hammer / star on 4h + tops & bottoms,
  ~4.7/day as set, measured on Gold + USDJPY + BTC Mar-Aug 2026 exactly like the original's
  comments (engulfing 4h reproduced the original's ~2.5/day). The trendline alert kind gained
  `fit` / `touch_tol` / `wick_tol`, defaulting to today's behaviour.

Gotchas:
- `resample_ohlcv(df, "15m")` is FIFTEEN MONTHS to pandas -- pass "15min". The alerts engine and
  tf_frames do not go through that string, which is why nothing live was affected; a measurement
  script that did came back with zero 15m alerts.
- one guard in strict mode (a refit must be clean from the incumbent's start) is not reached by any
  random or hand-built series tried; it is kept as cheap insurance, and the mutation run says so.

### Alerts on a 15-minute clock, 1m bars, the user's trendline config (2026-10-20)

The user's spec: no candle alerts; trendline FORMATION on 1m 5m 15m 1h 4h (their example was five
1m closes through a line, so BREAKS too); wedges/triangles forming; high/critical news reminders
1 day, 12 h, 6 h, 2 h, 1 h, 30 and 15 min before; at most one email per 15 minutes carrying every
layer -- and a 1m/5m signal reported once, after its quarter hour, however many candles fired.

- 1m: the monitor was 5m-only (every timeframe resampled from 5m). A market a 1m alert watches is now
  also fetched at 1m into its own store (`state/bars/<m>@1m.parquet`, ~4 days: the alert's warm-up),
  with its own backoff keys; config.base_of(tf) picks the store. The 5m path is unchanged.
- DELIVERY every_minutes=15: emails only at boundaries (first tick >= boundary + settle, i.e.
  :02:20 :17:20 :32:20 :47:20 with the runner's :20 offset), one per boundary, urgent included.
  Pairs finer than the clock are DUE only at boundaries, so 1m is fetched 4x an hour, not 60x.
  News reminders on the clock are due from floor(release - k) -- early by up to 15 min, never late
  (tested with a release at 12:40, off the quarter hour). The result poll runs BEFORE the one
  deliver of the tick, so a result polled at a boundary rides in that email.
- collapse_repeats: one row per (alert, market, tf, signal, window); "3 times, 00:04-00:12 UTC".
- Measured rates (per day; 5m-4h on Gold+USDJPY+BTC Mar-Aug 2026, 1m on BTC Jun-Aug 2026):
  trendline formed 1m 9.8 / 5m 3.9 / 15m 1.2 / 1h 0.2 / 4h 0.1; broken 4.4 / 1.9 / 0.6 / 0.1 / 0;
  wedges+triangles formed 22 / 9.2 / 3.0 / 0.6 / 0.1 -- so patterns are ON for 15m-4h only and
  1m/5m is written OFF. Expect many quarter hours to carry something: ~30-40 emails a day as set.
- A Claude crash in the middle of a mutation run left news.py mutated while the orphaned script
  kept running; it restored itself on finishing. Check `git diff` and running python processes
  after any interrupted mutation run before editing anything.

### Email charts, tiered subjects, strict chart patterns (2026-10-21)

- Pictures in the email (DELIVERY charts=N, quant/alerts/snapshot.py). Measured on live data: build
  (re-run the alert) median 0.1 s, draw 0.3 s after drawing candle bodies as one vlines collection
  (ax.bar: 1.1-1.6 s), PNG 30-53 KB, +8 MB process memory and none after 45 more pictures. Rows per
  15-minute email in a 48 h test: 1 row 37 emails, 2 rows 13, 3 rows 1 -> charts=3. The rollback
  point for the server is the tag alerts-live-2026-10-20 (the code it ran before this).
- A pattern line drawn from two ENDPOINTS on a time axis bends wherever the market shut: the Gold
  15m falling wedge the user flagged had its top line drawn ~20 points too high on 15-16 Oct because
  the straight segment crossed the weekend. Lines are now drawn candle by candle, each boundary from
  its OWN first touch (the record now carries upper/lower_touches), not the pattern's earliest pivot.
- The same wedge was also a poor fit: a close above its top line after the first touch, touches up
  to 0.49 ATR off. add_chart_patterns(fit="strict", line_tol_atr=) gives patterns the strict
  trendline fit; strict alone still let 0.9 ATR count as a touch, hence touch_tol. 0.7/day at 0.5.
- Since the server went live (19 Oct 23:46 UTC) to 21 Oct 00:43 the default fit found 10 wedge/
  triangle formations + 2 breakouts; the user had not noticed them under "N signals" subjects.
- A renamed alert gets new email refs and the old ones stop resolving -- keep names stable.
- Dukascopy 1m once raised IndexError inside dukascopy_python for USDJPY; not reproducible minutes
  later. The monitor backs off a minute and retries, so it costs one email's delay at most.

### 1m trendlines: the Gold drop of 21 Oct, and a 5-minute clock (2026-10-21)

- Gold fell 4,140 -> 4,104.6 between 18:44 and 19:02 UTC (oil +1.4%, USDJPY +0.12%, BTC -0.6%
  in the same half hour) through a rising 1m support the user had drawn (lows 16:37 4127.28, 17:04
  4128.76, 17:28 4131.01). The monitor said nothing, for two separate reasons:
  - Tolerance. Gold's 1m ATR is ~1 point, so touch 0.3 / wick 0.15 ATR asked for touches within
    0.3 points of the line -- the middle low sits ~0.5 off. No line was ever drawn.
  - Distance. At 0.5 ATR the fitter draws the line (touches 14:09, 16:38, 17:04; formed 17:17) and
    then DROPS it at 18:03: max_distance_atr=8 retires a line price closed 8 ATR from, and in the
    quiet 18:00 rally the ATR shrank to 0.82, so 6.5 points was 7.8 ATR. Without the drop it breaks
    on the 18:48 close. The ATR yardstick shrinking in quiet hours is the 1m-specific fault.
- In the monitor's own window (500 candles before the look) the break is caught only when BOTH change:
  touch >= 0.4 with wick >= 0.3, and max_distance >= 12. Chosen: 0.4 / 0.3 / 20 on 1m only (5m-4h
  keep 0.3 / 0.15 / 8, the clean lines asked for). 1m alerts per market per day, 19-21 Oct: Gold
  9.6 formed / 6.0 broken (was 9.6 / 4.6), USDJPY 10.0 / 6.5 (8.6 / 4.5), BTC 10.0 / 6.9 (5.8 / 3.4).
  `max_distance` is now a trendline alert setting (default 8 = the fitter's, so nothing else moved).
- A 3-day one-pass count found an extra break at 18:50 with only max_distance raised -- from a line
  anchored on swings before the monitor's window. One-pass counts are rates, not what the monitor
  sends: check a specific case in the monitor's window (500 candles before the look).
- Delay: on the 15-minute clock the 18:48 break would have been mailed at 19:02, at the low; on a
  5-minute clock at 18:52. The trendline config is now every_minutes=5 (a 1m signal arrives 2-7
  minutes after its candle).

### The pattern alert looked at too few candles (2026-10-21)

- The server mailed 3 wedge/triangle formations between 20 Oct 15:00 and 21 Oct 12:00; `check`
  had listed ~10. A replay of the monitor quarter hour by quarter hour with the server's own
  config gave exactly the server's 3, so nothing was lost in delivery: the two judge differently.
  `check` runs the detector once over ALL stored history (121 days); the monitor passes only the
  kind's warm-up before the newest candle -- 400 for chart patterns.
- Measured (Gold/USDJPY/BTC 15m+1h, every candle 7-21 Oct, strict and default fit): the whole
  history found 52 formations (7 strict, 45 default fit); a 400-candle look found 19 of them
  (37%); a 1,200-candle look found all 52
  and nothing else. A wedge spans 200+ candles and the zigzag needs its earlier pivots to settle.
  ChartDetector.warmup_bars 400 -> 1,200. Cost: one 15m look 0.64 s on the PC (~2-2.5 s on the
  e2-micro), 1h 0.29 s, 4h 0.24 s; 4h at 1,200 candles needs 285 days of 5m (7.4 MB per market).
- The bar store only ever fetched forward from its newest candle, so a longer warm-up never got its
  older history. refresh_bars now backfills once (meta history_from:<feed>).
- So the pattern rates quoted earlier (0.7/day strict at touch 0.5) were whole-history counts the
  monitor could not reach; with 1,200 it does.

### Testing free headline sources before using them (2026-10-22)

- The question: can a free source tell the alerts about UNSCHEDULED news fast enough to rank them?
  On 21 Oct gold started falling at 18:44 UTC; free sources had the Gulf "ordered departure" story
  at: FinancialJuice RSS 18:47:50, Forex Factory via Google News 18:48:38, a Reuters copy 18:57,
  investingLive 19:13. Google News also had an official "Security Alert: U.S. Mission to Saudi
  Arabia" at 17:52 -- an hour early. Paid wires had it first; free sources explain, not front-run.
- Ruled out: FinancialJuice PRO ($69/quarter) is personal-use with no API, and its free feed is
  only >= 15 s behind; scraping its logged-in site (or Forex Factory past Cloudflare) breaks terms,
  needs a 300-500 MB headless browser on a 1 GB VM, and buys seconds of a minutes-long gap. X is
  pay-per-use (~$0.005 a post read). Telegram cannot be reached from the dev PC at all.
- So experiments/headline_probe.py records 12 sources for 7 days on the server, and
  headline_report.py judges speed / coverage of sharp moves / noise / reliability. The sharp-move
  rule finds ~1 move per market per day (Oct 15-21: Gold 8, USDJPY 3, BTC 9), including the 21 Oct
  drop (from the 18:47 close) and USDJPY at 12:34 on 15 Oct after the US PPI / retail sales.
- A draft keyword list flagged 26 of 100 FinancialJuice headlines in 5.8 h on a geopolitical day
  (21 "security") -- the layer will need a short P1 list and context-only matches, not 4 emails an hour.

### Early breaks, and the Gold line drawn through three lows (2026-10-22)

- USDJPY 22 Oct: the 1h support (formed 21 Oct 20:00, 4 touches) was first closed below by the
  03:05 5m candle (157.805 vs 157.877); the 1h candle closed at 04:00 (157.700) and the 1h break
  alert went at 04:02 -- 57 minutes later, 10 pips lower (low 157.647 at 03:40). The 1h-close
  rule is deliberate (a wick that comes back is not a break), so the fix is a second alert, not a
  looser first one: `early_break`, a coarser line closed through on a finer candle, once per line.
- Measured 12-22 Oct, per market per day: 1h lines on 5m closes ~0.3, 100% then confirmed by the
  1h close (few events); 15m lines 0.3-0.4, 0-33% confirmed; 4h none; 5m lines on 1m closes
  1.2-1.7, 36-56% confirmed. About 6 more alerts a day across Gold, USDJPY, BTC.
- The first tests passed with three real bugs put back (a line fitted on an unfinished candle, a
  level one candle off, a line used an hour before it was known): USDJPY's 1h line rises 0.003 an
  hour, so none of them moves a real alert. A line of KNOWN geometry with 5m closes placed around
  it catches all three; a slow real line cannot.
- Gold 22 Oct, the user's rising 1m support through the lows of 01:25 (4107.20), 02:07 (4108.30)
  and 02:51 (4111.52, which DID bounce to 4118 -- a confirmed swing): no straight line passes
  through all three within the strict rule. Through the outer two, the middle low is 1.01 below
  (0.59 ATR) with 4 closes under it; through either other pair the third misses by ~2 points. The
  BEST-FIT line misses each by 0.2-0.4 ATR -- the line an eye draws -- with one close below it and
  one wick 0.42 ATR through. A "best-fit" mode (touches within 0.4 ATR of a fitted line, at most
  one close through) would have drawn it at 02:57 and broken it on the 03:05 close. Not built.
  Separately, the fitter keeps ONE live support line per timeframe, and a falling support of
  20:36 / 01:02 / 01:25 held that slot until 03:19.

### Best-fit lines and "a newer line wins a tie": researched (2026-10-22)

- Two opt-in options in add_trendlines, both off (every existing result unchanged, tested):
  fit="bestfit" (least squares through the touches, each within line_tol_atr, at most
  `closes_through` closes beyond, wicks within wick_tol_atr) and prefer_newer=True (a new fit with
  as many touches as the live line takes the ONE slot if its last touch is more recent).
- Gold 1m 22 Oct, in the monitor's own looks: strict and bestfit alone draw nothing (the falling
  line holds the slot). With prefer_newer, both draw a rising support through 21 Oct 19:03, 01:25,
  02:07 -- just under the user's line (01:25 / 02:07 / 02:51), which loses on SPAN at equal
  touches -- formed 02:40 (strict) / 02:16 (bestfit), broken on the 03:10 close: an alert at 03:11,
  six minutes after the user's line broke (03:05). All variants still catch 21 Oct's 18:48 break.
- 1m, Gold + USDJPY + BTC, 12-22 Oct, per day: strict 29.4 lines / 18.6 breaks; strict+newer
  31.2 / 19.3; bestfit 31.0 / 19.8; bestfit+newer 33.7 / 20.5. Share of breaks still beyond the
  line 10 candles later: ~30% for every variant -- the fit does not change what a break is worth.
- The bigger finding: ~70% of 1m breaks are closed back across within 10 minutes, whatever the
  fit. closes=2 (two closes in a row) gives 13.3 breaks/day and 40% still beyond.
- CORRECTION, and what was deployed: closes=2 as first measured (13.3 breaks/day, 40% holding)
  is not what the alert would do. The break rule counts from the FIRST close through, and the
  fitter retires the line at that close -- so when the next candle closes back, the break is
  dead and so is the line; both of the user's Gold lines (21 Oct 18:48, 22 Oct 03:10) wobbled
  back once and were lost. The fitter's break_sustain_bars keeps a line alive through a close
  back; exposed as the trendline alert setting `hold`. 1m, three markets, with prefer_newer:
  hold=0 19.3 breaks/day 31% holding; hold=1 17.9/day 42% holding; the user's lines alert at
  18:51 and 03:15. The 1m alerts now run prefer_newer=True, hold=1.
- Deployed b537a8b on the server (22 Oct 13:2x UTC). The 1m bar files stayed at 4 days (from
  18 Oct) though history_days(1m) went 4 -> 6: the one-time backfill fires only when the store is
  MORE than 3 days short (the weekend slack), and this was 2. Not a fault -- history_days already
  carries x7/5 + 3 days of margin over the 2,530 1m candles the 5m-line early breaks need (~5,000
  held) -- and the store grows to 6 days by itself, since it is now trimmed at 6.

### Trendline breaks emailed at once, and why a Dukascopy poll took 30 s (2026-10-23)

- The user asked for break alerts "the moment price closes". On the 5-minute clock a 1m break
  waited for its boundary (2-7 min) and every candle waited `settle_seconds` = 90 s (~2.5 min
  with the :20 tick). New priority="instant": the alert's feed is fetched at every close of its
  timeframe, judged `instant_settle_seconds` (10) after it, emailed that tick. Every alert on the
  same FEED is judged on that fetch (otherwise a normal 15m alert on the 5m feed made a second,
  empty poll at its own 90 s); an instant email carries what is pending, does not spend the
  boundary, and goes before a news result poll. All trendline breaks (1m-4h) and both early breaks
  are instant in alerts_config_trendlines.py; formations and patterns keep the clock.
- Is 10 s safe? Polled both feeds around closes: 36 of 36 1m/5m candles asked for 0-8 s after the
  close were already FINAL (equal to a fetch 3 minutes later); Binance has a candle in 0.3 s and
  Dukascopy had it on calls STARTED 1 s after the close. Its candles appear only once closed.
- The "Dukascopy publishes ~1 minute late" behind the 90 s (2026-10-12 note) was the FETCH:
  11-33 s per call. cProfile: `load_verify_locations` -- requests hands every NEW connection the
  CA file and OpenSSL 3 parses it in ~4 s of CPU (Python 3.13 / Windows here; Ubuntu 24.04's
  OpenSSL 3 on the server, ~2 s -- the headline probe's 24 s a round was the same thing), and
  dukascopy_python opens a fresh connection for each of its two pages. A shared SSLContext is not
  enough: urllib3 loads `ca_certs` INTO it per connection, so cert_verify must drop ca_certs.
  feeds.session(): per-thread Session, context loaded once, no cookies; a new connection 0.03 s
  of CPU; wrong host / self-signed / expired / untrusted root still refused (badssl.com). Polls
  now ~0.25 s. Without it, a 1m poll a minute would have spent ~25% of the e2-micro's CPU.
- Volume, last 3 days of live candles (20-23 Oct, Gold + USDJPY + BTC): 51.7 emails/day all on
  the clock, 52.3 with instant breaks (21.7 instant, 30.7 at boundaries) -- an instant email takes
  along what was waiting. Busiest hour 8. Instant events/day: 1m breaks 17.1, 5m-4h breaks 3.6,
  early breaks 2.0.
- CPU of judging (no network, BTC Aug 2026 served to three markets, ticks every minute for an
  hour): 65 s on the clock vs 80 s instant on the PC; the boundary spikes shrink (max 10.2 s ->
  5.7 s) since a 1m feed is judged a candle at a time.
- Still between the close and the email: the :20 tick, the fetch, judging, three pictures and
  SMTP. The 1m break also keeps hold=1 (the user's choice of 22 Oct): it fires on the SECOND close
  beyond the line. hold=0 in STRICT_1M would fire on the first, with ~70% of those closed back
  across within 10 minutes.
- Live on the PC (23 Oct 14:40-14:52 UTC, real feeds, scratch state, no SMTP): the first tick
  (history download) 32 s; every 1m tick done 1-2 s after its :20 start, i.e. a 1m candle judged
  ~21-22 s after its close; ticks that also fetch the 5m feeds 3-10 s. A USDJPY 1m resistance
  line formed on the 14:52 close, was judged at 14:52:20 and rode the 14:50 boundary email sent
  that same tick: a NORMAL 1m alert on an instant feed is judged every minute too, so 1m
  formations now arrive 20 s to ~5 min after their candle instead of 2-7 min.

### Missed lines: BTC 24 Oct (the span rule), Gold 23 Oct (two touches, and news) (2026-10-24)

- BTC 1m 24 Oct: the user's rising support (Exness BTCUSD sits ~110 below Binance BTCUSDT, same
  shape) runs under the Binance lows 01:38 / 02:20 / 02:53. Never drawn: _best_line wants a line's
  touches to span half the stretch of the last 16 swing points (`spans >= 0.5 * total_span`), and
  after the evening's big swings those reached back to 23:05 -- 222 min of lows, 111 needed, the
  line has 75. Its steeper cousin through 01:38 / 02:20 also had a close 0.1 below it at 02:54.
  Price closed under the line from 03:08 (the drop seen on Exness at 03:35-03:47 came later).
- Measured 12-24 Oct, Gold + USDJPY + BTC 1m, the 22 Oct method (one pass of the alert's own
  detector, per 1,380 candles; validated against the monitor's candle-by-candle look on 22 Oct:
  25/25, 24/24, 50/50 alerts at swing 2.5, within 1-3 at 3.5):

  | 1m setting | formed/day | broken/day | held 10 candles | BTC 24 | Gold 21 | Gold 22 |
  |---|---|---|---|---|---|---|
  | swing 3.5 (was) | 29.2 | 16.8 | 45% | no | yes | yes |
  | swing 3.0 | 40.4 | 22.3 | 46% | yes | yes | no |
  | swing 2.5 | 59.5 | 33.2 | 48% | yes | yes | no |
  | 3.5 + span 1/3 (now) | 38.3 | 20.7 | 43% | yes | yes | yes |
  | 3.5 + span 1/4 | 42.7 | 22.4 | 44% | yes | yes | yes |
  | 2.5 + 24 / 32 pivots | ~60 | ~34 | 44-47% | no | yes / no | no |
  | min_touches 2 | 75.9 | 45.1 | - | - | - | - |

  Smaller swings lose LONG lines: lookback_pivots is a count, so more pivots cover less time and
  Gold 22 Oct's line (anchored 21 Oct 19:03) is forgotten. No variant changes how often a break
  holds. Chosen: span 1/3 (`min_span_frac`, opt-in, default 0.5 byte-identical); BTC passes it by
  one minute (74 needed), 1/4 would give margin at +4 formed / +2 broken a day.
- Gold 23 Oct: an "ascending triangle" (flat top 4,033, rising line through 04:50 4,001.8 and
  08:09 4,009.4) broke on the 13:46 close and fell to 3,975 by 14:30. The rising line has TWO
  swing lows; nothing touched it from 08:09 to the break, so no 3-touch rule draws it, and the
  triangle alert found nothing on 1m / 5m / 15m. What the monitor sent (replayed): 1m support
  formed 12:06, broken 12:13 -- price then ROSE to 4,032.6 within the hour. The 13:46 break came a
  minute after the US flash manufacturing + services PMIs (13:45, medium), which the config did
  not remind of (high only). min_touches=2 would have alerted breaks at 07:53, 11:58, 12:13 and
  13:34 that morning, at 2.6x the volume.
- Added: medium-level reminders 15 min ahead (only USD is covered at medium; ~3 times a week).
  The user kept "trendline formed, 1m" (it drives ~22 of the ~37 emails/day 1m lines cause).

### Push notifications through ntfy (2026-10-26)

- The user wanted alert emails OUT of the main inbox (a Gmail filter: skip inbox, label "Trading
  Alerts") AND a pop-up for every one. Gmail cannot do both: its PC pop-ups fire only for mail that
  lands in the inbox, the iPhone app cannot notify per label, and the alerts are sent from the
  user's own address to itself, which Gmail usually does not notify for at all.
- Telegram was the obvious channel and is out: it is blocked in Pakistan (api.telegram.org gives
  no answer from the user's connection; works in the UAE). The SERVER reads Telegram channels fine,
  so it stays a headline SOURCE in the probe. ntfy.sh answers from Pakistan (1.7 s).
- push.py: one notification per email, posted as JSON to ntfy's root (the topic is a password and
  never appears in a URL). Round trip checked against ntfy.sh with a throwaway topic: the emoji
  title, priority 5 and the TradingView click came back exactly as sent. ntfy.sh's daily limit is
  250 messages; ~60 emails a day.

### The alerts' trendlines on Exness, exactly (2026-10-27)

- The user asked whether the trendlines could appear on their own on any Exness chart, by the
  same algorithm. exness/trendlines.py is add_trendlines(fit="strict") in Indie, with
  `Settings: auto` = the alerts' own values for the chart's timeframe (1m -> STRICT_1M, else the
  5m-4h ones). Chart's own timeframe only, like the FVG indicator.
- "Exact" needed two things beyond porting the rules:
  1. The ATR is computed in the script, as pandas' ewm(alpha=1/14, adjust=False) does it: alpha
     rewritten as 1/(1+com), and the update skipped when the running value equals the true
     range. Using the terminal's own ATR would move every swing threshold by its last bits.
  2. When two candidate lines have the same touches and span, the smaller mean deviation wins,
     and that mean is a numpy row sum. numpy sums fewer than 8 values left to right and 8+ with
     eight running totals combined in pairs; a plain loop gets a different last bit on 25% of
     rows of 8+ values in the test's sample, which on a tie changes which line is drawn.
- The clear-check (no close beyond the line, wicks within tolerance, from the first touch) was
  the cost: its tolerance needed the largest |line price| on the span, a full pass. A line's
  largest is at one of its ends, and rounding keeps slope x candle + intercept in order, so the
  two ends give the identical value -- half the work, nothing changed.
- Tested on the stand-in runtime (tests/test_exness_trendlines.py) against add_trendlines: five
  real-candle cases + 48 custom settings, all equal on every candle. The support-above-
  resistance drop never fired on ~46,000 1m candles under six settings (the research comment
  says 1 in 156,000), so it is tested on a hand-set state. 30 mutants, 28 caught, 2 equivalent.
- What only Exness can show: its time limit (not documented) and how far back a script may read
  its own candles (Indie documents a limit only for series a script creates; on 12 days of 1m
  Gold, BTC and USDJPY the deepest read was 663 candles). The work: 1.3-2.4M candle checks per
  14-18k candles, 2-4 s in CPython on the stand-in, at most ~11,600 in one update. If Save or Add
  to chart fails, the error names which.

### Exness: other timeframes, HH/HL, bias, levels (2026-10-27)

- The user asked for the alerts' 15m/1h/4h trendlines on lower-timeframe charts (with the early
  marker), HH/HL per timeframe, a bias per timeframe, and session/day/week highs and lows, all on
  Exness. Built as five files (docs/EXNESS.md): probe_timeframes (paste first), trendlines_mtf,
  structure, bias, levels; add_bias is the new research reference (quant/indicators/bias.py).
- Exness's Indie is 5.13-5.18 by evidence: it accepts Rectangle + line_style (5.13) and raised
  the "cannot erase" error that 5.19 made a no-op. So no tables (5.17: the bias panel is LabelRel
  rows) and no lower timeframes unless asked (5.14). Indie's docs give calc_on since 3.0 and a
  class-form SecContext (what @sec_context desugars to) with new_var / is_closed_bar / param_ref;
  only Exness can confirm, hence the probe, which uses every one of those constructs.
- ONE SAFETY RULE for all three multi-timeframe files: compute on closed candles only, and take a
  higher timeframe's state only if its candle closed by the chart candle's close. Tested against
  three bad terminals: one showing forming candles live, one backfilling the first candle, and
  one merging by OPENING time (calc_on lookahead=True). The first two could not tell whether the
  guard was there -- a fitter that returns stored closed state hides it -- which the mutation run
  showed; the third does.
- trendlines_mtf's fitter is trendlines.py's code copied by a generator (drawing calls removed),
  so its exactness carries over; each timeframe's lines, breaks and drawn geometry equal
  add_trendlines on that timeframe's candles. The early mark is the alerts' rule made causal: a
  DROPPED line stays live until the close of the candle that dropped it. EarlyBreakDetector in
  hindsight ends it at the close of its last valid candle -- its live behaviour already matches.
- Found by the tests: a 4h candle's bucket was searched only 8 entries back, behind sixteen 15m
  and four 1h entries, so 4h labels sat on partial extremes; and the "late state" rule called
  Sunday's first candles late because the previous chart candle was after Friday's.
- Daylight saving is spelt out in levels.py (US, UK/EU, Sydney) and held to zoneinfo hour by
  hour 2024-2028; sessions to session_windows, levels to period_levels in all three day clocks.
- HISTORY DECIDES THE HIGHER LINES: on 12 days of 1m data the strict fitter finds Gold 3 / 0 / 0
  and BTC 2 / 0 / 0 lines on 15m / 1h / 4h (920 / 230 / 62 Gold candles); the alerts fit a 4h line
  on ~505 4h candles. Whether Exness hands a calc_on context months of 1h/4h candles is the probe's
  second question. Cost on the stand-in: 2-6 s per 14-18k 1m candles for each of the four files,
  peak 4 / 3 / 6 / 18 drawing changes in an update (trendlines_mtf / structure / bias / levels).

### The first probe on Exness, and the seam (2026-10-27)

- US Tech 100, 1m: every construct worked: calc_on, a class SecContext, Var, param_ref, 16 values
  with none wrong, LabelAbs and LabelRel. Each timeframe got ~1,000 of its OWN candles (15m 1045 =
  15.3 days, 1h 1011 = 62 days, 4h 1003 = 228 days) while the chart held only 1,662 1m candles
  (1.2 days). So history is not the limit for 1h/4h lines (alerts: 505 4h candles). 100% on round
  UTC times.
- "seen early 1" on each timeframe and "forming 1 of 1": the CSV docs say a timeframe's unclosed
  last candle becomes "the freshest data" when the chart switches to live. Exness computes that
  forming candle as if CLOSED while loading (is_closed_bar true) and hands it over. The indicators'
  guard refuses it. Open question: when it really closes, does Indie roll it back first, or compute
  it on top? The stand-in models both (seam="redo" / "again"). Computed on top, an HH/HL label
  changed over 400 live candles, so each timeframe context now keeps a copy of its state from
  before the latest candle (_save / _load / _once), and the same candle a second time starts from
  that copy. Exact under both. Probe v2 says which one Exness does ("twice ... (changed ...)").
- Probe v2 on Exness (US Tech 100, 1h chart, 27 Oct): 4h 1,234 candles / 279.5 days, early: history
  0, live 2, forming live 2/3, twice 0 (changed 0) in 2 last-candle closes, wrong 0. The seam
  candle is REDONE from scratch (Indie's rollback); the _once guard is insurance, not a fix. v2's
  last line still said "leave it running": it waited for 15m/1h closes, which a 1h chart never
  asks -- the verdict now takes any timeframe asked.
- Bug review after the probes (28 Oct): (1) the ORDER at a shared close is undocumented: chart
  first, after a load, it could take the load-time version of a candle closing that instant and
  never re-take it (a 1h support broken by a candle that held 5 minutes in became DROPPED, not
  broken; a 15m candle whose first 5 minutes confirm a swing it never makes left that label for
  good). A state at its own close now counts only if its close is the chart's close; otherwise
  a chart candle later. Stand-in `main_first=True`; the three mutants are caught by those real
  candles. (2) structure drew one label, the latest, for swings from before the chart's first
  candle (each timeframe brings ~1,000 candles of its own): none now. (3) levels: sessions on
  charts of 1h and less only (a 4h candle straddles a session), each period only on charts finer
  than it.
- Exness, Gold 1m, 30 Oct: "Series offset=510 is out of size=506" from the trendlines. Indie's
  docs say a series' size may grow only while the chart loads ("we cannot expand the size at
  realtime"); a line checked live reached 510 back, deeper than any check while loading. Both
  trendline files now keep their own last 2,000 candles in Vars (_remember / _t_ago) and the
  fitter reads only those. The deepest read on six long histories (BTC/Gold 1m 60k, BTC 5m 50k,
  Gold 15m/1h, BTC 4h) was 769 (clear) / 979 (drawing). Both stand-ins now raise Exness's own
  error for a live read deeper than loading reached; test_exness_smoke goes live just before the
  run's deepest check, and the old code fails it ("offset=554 is out of size=550").

### The headline report gets a chance baseline (2026-10-31)

- Before the final report of the 8.5-day headline test: COVERAGE alone credited every busy
  source (Google News, 300-600 a day, "matched" BTC's biggest drop to a headline about Ukraine).
  Now each source's coverage is set against the same matching on random moments -- the move's own
  day (the project's within-day shuffle) and 1-3 hours either side (moves and headlines both crowd
  the US session, so the day alone flatters a session-busy source) -- 500 draws, a p-value each,
  and CREDIT only where both are beaten at p < 0.05.
- Found on the way: moves were looked for on candles cut at the test's start, though "sharp" is
  judged against the day before and fetch_bars fetches that day for it -- so no move could be
  found in the first 4 hours. Moves are now found on all candles, then kept from the start.

### The headline test's final report: no source beats chance (2026-11-01)

- 22 Oct 01:32 -> 30 Oct 13:32 UTC, 8.5 days, 20,593 timed headlines, 12 sources, run on the server
  with the chance baseline (2a34e59).
- SPEED and RELIABILITY: FinancialJuice RSS is the source -- first on 93% of 1,372 shared stories,
  258 headlines a day, a median 43 s from its own time to ours, 99.1% of polls ok. Its Telegram copy
  is 24 s behind it; Walter Bloomberg's Telegram 19 s behind (first on 42% of the 158 it shared),
  49 a day. investingLive appears ~33 min after its own time; Google News 25-55 min, 300-690 a day,
  180-390 flagged a day by the draft rules. The State Dept press feed is broken (2.9% of polls ok,
  a 56-hour gap); the Fed's feed posted nothing.
- COVERAGE: 52 sharp moves. Against random moments with the same keyword matching, every source
  reads "chance": investingLive 46% vs 40%, Walter 33% vs 26-29% (p_near 0.068 -- with 12 sources,
  one under 0.07 is expected by luck), FinancialJuice 65% vs 64-65%, Google News 92-98% vs 89-99%.
  The "first headline" on the biggest BTC moves were a Nicki Minaj story, Iranian online schools and
  SpaceX results: broad words ("trump", "war", "bitcoin") match something every few minutes.
- Read: keyword-matched headlines do not explain sharp moves better than chance, so a headline is
  not an alert trigger or an explanation. If a breaking-news pop-up is still wanted for the rare big
  event, FinancialJuice RSS is the feed (Walter's Telegram as backup) with rules tightened far below
  its ~41 flagged a day. Limits: 52 moves is small, keyword matching is crude, and the two misses
  that motivated the test (Gold 21 Oct, 23 Oct) predate it or were scheduled news.

### Exness: "class `list` does not have a public constructor" (2026-11-01)

- Trendlines MTF failed to compile on Exness (ETHUSD 1m). Each timeframe's `_once()` snapshot,
  added on 28 Oct, copied its lists with `list(...)`, which Exness's older Indie refuses (the
  current docs list it as a builtin). bias.py did the same. Both now copy with an append loop.
- A file can pass every stand-in test and still not compile, because the stand-in is CPython. So
  tests/test_exness_indie_rules.py checks every exness/*.py three ways:
  - only constructs that have compiled on Exness (fair_value_gaps.py, trendlines.py, the probe);
  - Indie's block scope: a variable created inside an `if` does not exist after it;
  - Indie's static types, by mypy against stubs of the Indie API.
- What it found beyond `list()`:
  - levels.py `_start` set `z` in both halves of an if/else and read it after. That is the Indie
    docs' own example of a compile error. Fixed.
  - Trendlines MTF set a label's `text_color` after making it, which had never compiled on Exness.
    It now gets its colour when it is made: the side never changes for a slot.
- The code that compiled on Exness passes all three checks with no error, so the checks match
  Exness on it. Seven bugs were put back into real files on purpose: the checks caught all seven.

### Critical releases in the headline test (2026-11-01)

- The sharp-move coverage asked whether ANY headline explains a move. The user's question is
  narrower: when a CRITICAL release comes out (FOMC, CPI, payrolls, GDP, PCE, ECB, BOJ ...), which
  source has the result first, in seconds, beside our own alert email.
- headline_report.py now leads with CRITICAL RELEASES, one block per release. Each block gives
  the calendar's number, our result email's delay (from alerts.db, read-only), and each source's
  first headline about it. Every delay is in seconds, by the source's clock and by ours, plus the
  delay to the first headline that carries the number.
- Then Gold, USDJPY and BTC moves at 1/5/15/60 min, against the same minute on the test's other
  days. A per-source table follows, with each source's CHANCE: the same words in the same window
  on the other days. `--critical` prints only this section.
- Nine critical moments fell in the 8.5-day test:
  - 28 Oct: RBNZ 01:00, Bank of Canada 13:45, FOMC 18:00 and its press conference 18:30;
  - 29 Oct: US GDP + Core PCE 12:30, ECB 13:15 and its press conference 13:45;
  - 30 Oct: BOJ 03:02 (Forex Factory's guess: a 2 h window) and its press conference 06:30.
- The calendar has no number for the RBNZ, BoC, ECB or BOJ: outside the US that needs JBlanked's
  paid credits. So for those the alerts send no result, and a headline would be the only fast one.

### Telegram channels that post only the big news (2026-11-01)

- The user asked whether a Telegram channel posting only critical news would beat filtering
  FinancialJuice's ~258 a day. Two catches were known up front:
  - every free channel copies the paid terminals, so none can beat the market;
  - a channel that posts little can also miss, or post something false. Walter Bloomberg posted
    the false "tariff pause" headline of 7 Apr 2025.
- experiments/telegram_check.py judges channels on news that ALREADY happened. A public
  channel's page t.me/s/<name> pages back with ?before=<id>, each post with Telegram's own time,
  so there is no week of recording. It reports:
  - posts a day, and how many the draft rules would flag;
  - for each critical release and for 21 Oct's Gulf ordered departure (gold fell from 18:44
    UTC; a 90-minute window before it, because an early warning is the point), the seconds to
    each channel's first post;
  - the same words on the other days, as chance;
  - FinancialJuice RSS from the test, beside them.
- Only WalterBloomberg and FinancialJuice were in the headline test. Neither this PC nor the
  fetch tool could open Telegram to confirm the other candidate names, so the server run reports
  which exist.
- Two Reddit threads the user found:
  - r/Daytrading "best platform for fast/accurate news" named FinancialJuice, Walter
    Bloomberg, "db news tradfi", X and BizToc. The first two were already in the test. DB News
    TradFi's t.me name could not be found, so four guesses are in CANDIDATES and the report
    prints each channel's own title to confirm them. Reading X automatically is paid. BizToc
    has a feed, biztoc.com/feed according to a third-party directory. A feed shows only its
    latest items, so BizToc can only be judged by recording it live.
  - r/singaporefi "useful finance telegram channels" lists Singapore personal-finance creators
    and tools, plus a daily gold-PRICE channel. None of them is a news source.

### Exness on a live chart: time-out, a missing 15m line, the bias panel, labels (2026-11-01)

- The user added the indicators to ETHUSD 1m. Five things came back:
  - **Trendlines MTF: "Execution timed out".** The cause was the 28 Oct guard. Every timeframe
    copied its whole state before every candle, so that a candle computed twice counts once. Since
    `list()` had to go, each copy was an item-by-item loop on every candle of every timeframe. The
    profile put it at most of the run time. Only the LAST candle can come again (Exness's seam), so
    the copy is now taken only then: `is_last_bar`, with `_k_t` naming the candle the copy belongs
    to. On what Exness hands the indicator (2,000 1m candles and 1,000 of each timeframe), the
    stand-in takes 0.5-0.7 s with five timeframes. The four-timeframe version that timed out took
    1.0-2.1 s, and the single-timeframe trendlines, which run on Exness, take 0.2-0.4 s. Each
    timeframe's 19 values are now read only when that timeframe has a new candle.
  - **A 15m tag without its line.** Every timeframe arrives with ~1,000 of its own candles, so its
    line can start days before the chart's first candle. A line is now drawn from that candle, at
    the line's own price there; one that ended before it is not drawn. A test with the timeframes'
    candles reaching weeks before the chart checks it on every live line.
  - **Bias showed only "1m", "5m" ... at the right edge.** Exness draws a label to the right of its
    point, the anchor notwithstanding. The panel now sits top-left, where the probe's panel showed
    fine, with "Panel from the top / left" settings.
  - **Structure labels piled up.** Each timeframe placed its label at its own ATR distance, so two
    labels on one candle could coincide. They now stack: the first 0.8 ATR out, then each next one
    1.4 ATR beyond the outermost, measured in the larger of the two ATRs.
  - **5m** was added to Trendlines MTF and Structure. Bias already had it.
- Lines vanishing and coming back after a scroll is Exness re-running the indicator from its first
  candle once older candles load. A faster script means a shorter gap.
- Unticking a timeframe in Trendlines MTF now stops its work entirely: each timeframe reads its own
  show_* setting and returns nothing when off. Before, unticking only hid the lines, so it could
  never help a chart that is slow.
- The type check caught a compile error on its first day. Structure's new list reused a name
  (`o1`) already declared as list[int]. Python rebinds it; Indie refuses it.

### Critical releases: who had the number first, and a wrong GDP result (2026-11-02)

- The --critical report ran on the server: 9 critical release moments in the 8.5-day test.
- FinancialJuice RSS had all 9 and was first on 7. Its median was 8 s after the scheduled time by
  its own clock, 38 s by ours, and every headline carried the actual and the forecast ("BoC Rate
  Decision Actual 2.5% (Forecast 2.5%, Previous 2.25%)" at +0 s, seen +36 s). Its chance, the same
  words in the same window on other days, was 10%.
- The other sources:
  - its Telegram copy: ~45 s behind it;
  - Walter Bloomberg: 5 of 9, ~20 s, missed the RBNZ and BOJ;
  - investingLive: minutes late;
  - Google News: 2-20+ minutes late;
  - the Fed's feed: posted the statement link at 0 s with no number, seen 4 min later;
  - State Dept and White House: nothing.
- Our result emails: 2 of 9, the US ones only. FOMC came at 140 s; GDP + PCE at 1,040 s, and WRONG.
  No number reached the user for the RBNZ, BoC, ECB or BOJ, since JBlanked's credits are not bought.
- **The GDP bug.** The server's history update ran at 08:47 New York (12:47 UTC), 17 min after
  the release. GDP's release days come from FRED's release CALENDAR, so 29 Oct was already listed,
  and "GDP as of 29 Oct" was still Q2's final 2.2%. That was stored as Q3's advance (really 3.4%)
  and mailed: a miss reported where there was a beat. The stored number then stopped the live
  poll, and the history never revisits a day.
  - Fix: a GDP day is read by the history only once it is over; the day itself is the live poll's,
    which checks that the quarter moved on.
  - Repair: a stored stage whose quarter did not move on is dropped and read again, which mends the
    server's 29 Oct row on its own.
- What moved the user's markets: the FOMC decision (Gold -0.16% in 5 min, 4.2x the usual), its
  press conference (Gold +0.45% in 15 min, 5.8x; USDJPY -0.20%, 10.7x) and the BOJ decision (USDJPY
  -0.12% in 5 min, 7.7x). The RBNZ, BoC, ECB decision and GDP/PCE barely moved Gold or USDJPY.
- Next step, pending the user's go-ahead: FinancialJuice RSS as the result source for critical
  releases in every currency, which would be ~40 s after the release instead of 2-17 min or never.

### Headline results: FinancialJuice first, two backups, instant news (2026-11-02)

The user approved it ("a back source as well if something fails. and news alert should be
instant").
- **Telegram check first** (experiments/telegram_check.py on the server; 20 candidates; 11 events,
  the 9 critical releases plus UK CPI and the Gulf story):
  - no channel beat FinancialJuice's RSS;
  - its own channel had 11/11 but ~48 s later (a copy);
  - Walter Bloomberg had 6/11, fast on US and Europe, missing New Zealand, Japan and the UK;
  - the rest were 4-15 min late, private, or silent;
  - "DB News TradFi" (Reddit) is public only as a "(Delayed)" channel with 0 posts in 12 days.
- **Gulf story, 21 Oct:** gold fell from 18:44. FinancialJuice RSS had "ordered departure" at
  18:47:50 and a related embassy warning at 18:34. Walter and ClashReport had it ~18:52.
- **Built:**
  - quant/news/headlines.py: the probe's readers and the report's word lists, moved so there is
    one copy.
  - The alerts' NEWS block: `headlines=` (sources in order of trust) and `instant=`.
  - The next source is asked only for the releases the last one could not answer.
  - The first 3 lines are quoted, a printed "Actual" first.
  - The official US number is skipped when the headline printed it.
  - Both are ON in alerts_config_trendlines.py.
- **Timing:** the monitor looks at :20 past each minute. A release typed within 8 s goes at about
  +21 s. Without instant it would ride the boundary email: the 12:30 one goes at 12:32:20
  (settle_seconds 90).
- **Found on the way:** a failed FRED download's error carried its URL with api_key. It sat in
  data/news/meta.json and update.log on the PC (11 lines), and very likely in the server's state and
  alerts.log.
  - Now blanked: `quant.logging_utils.redact` in update_all, a scrub of every string at each
    NewsStore.set_meta, LiveNews's errors, and a RedactFilter on the monitor's log handler
    (tracebacks included).
  - The PC's two files were scrubbed by hand.
  - The user postponed getting a new FRED key, since FRED works.
- **`feed_error ... IndexError` in status** is dukascopy_python's `fetch()`: it reads
  `lastUpdates[0]` before checking the page is empty. It is harmless (one market skipped for one
  look); 4 times in 12 days.
- **Deployed the same day** (cc4d771): all three sources answered from the server (100 / 20 / 20
  lines) and no key was left in its log or state.
- **Fixed after deploying**, before the first jobs report: the official-number check used the
  FIRST line with the release's words. On a jobs day payrolls, the jobless rate and earnings share
  those words, so payrolls would have been "checked" against 4.2% and mailed again as "differs".
  - Now the jobs report's three numbers have their own words.
  - A title is checked only against lines about it: core vs headline, m/m vs y/y, the GDP price
    index apart.
  - Any of those lines may carry the number.
- **Breaking news (5 Nov):** the user had expected the headline results to cover breaking news.
  They do not. They cover scheduled releases only; that was never said plainly enough.
  - Unscheduled news is now measured first: experiments/breaking_news_check.py replays three ways
    on the 12 recorded days.
  - On 4 Nov's live 100 lines, the loose draft list flagged 3, none critical (a North Korean
    air-defence missile TEST, routine sanctions, the UAE "mulling" a Hormuz pipeline). The strict
    BREAKING list flagged 0.
  - Sharp moves at the report's floor happen ~15 times a day (gold 0.25% in 5 min), and none
    reached 1.5x the floor that day.
  - So "a sharp move" alone is noise at that size. The replay's HOW BIG A MOVE table picks the
    size.
- **The fortnight replayed** (5 Nov): 2,880 FinancialJuice posts of 19 Oct to 2 Nov, a war
  around Iran and the Gulf.
  - Words alone: 4.6 alerts a day, a third of them Russia/Ukraine strikes and statements.
  - A sharp move alone: 4.2 a day at the floor. At 1.5x the floor it missed the Gulf story: gold
    fell steadily, and only 1x showed it.
  - Words + move: 0.5 a day, Gulf story caught.
  - The first strict list also MISSED events: "Houthis attacked Saudi Arabia's Ras Tanura
    refinery" (no "on"), and a missile "fired ... toward Riyadh" (word order).
  - So, two tiers: TOP lines at once; BREAKING lines only with a move from 10 min before the line
    to 15 min after.
  - Built live in the alerts. One FinancialJuice download a tick is shared with the results,
    because a second download within the minute gets HTTP 429.
- **Running on the server, 2 Nov 11:40 UTC, at f7719e6.** Its 29 Oct GDP row now reads 3.4%: the
  stale-estimate repair (c77e8d0) dropped the 2.2% and read the day again by itself. The first
  live headline results to check: BoE Thu 5 Nov 12:00 UTC and US jobs Fri 6 Nov 13:30 UTC.
- **Headline archive (6 Nov):** the user asked whether the headlines are saved for later
  analysis. They were not: the monitor read ~250 FinancialJuice lines a day and kept only what it
  sent.
  - Now every real download goes to alerts/state/news/headlines.sqlite, in the headline probe's
    format (ARCHIVE_SCHEMA, one copy), so headline_report reads it with `--db`. `--out` was added
    so that report does not overwrite the probe's own report.txt.
  - Size, measured on a made-up day (1,440 downloads, 411 lines): ~0.3 MB. The user was first
    told ~40 KB a day; that counted the lines' text only.
  - Source names are the alerts' own (financialjuice / financialjuice_telegram /
    walterbloomberg); the probe called them fj_rss / fj_telegram / walter_telegram.
  - It never raises: a failed write logs one warning a run. 9 rules mutation-checked.
- **Running on the server, 6 Nov 11:00 UTC, at 8ccb029:** breaking news plus the headline
  archive. The server had been at d1eef2c since the replay pull. The archive filled from the first
  tick: 103 FinancialJuice lines by 11:23 (100 of them the backlog), every download answered in
  ~60 ms.
- **The first live week, read 8 Nov from the server** (alerts.db + the archive):
  - BoE Thu 5 Nov 12:00 UTC: headline at 12:00:20, the right line.
  - US jobs Fri 6 Nov 13:30 UTC: headline at 13:30:20 quoted CANADA's earnings line, because
    Canada's jobs report came out at the same minute and the US earnings words matched it. The
    official US number went at 13:33:20 (0.4% vs 0.3%).
  - A BREAKING line from 13:22 ("One seafarer dead in the November 5th explosion on a
    Greek-operated oil products tanker...", the attack rule) went at 13:31:20. Its move was the
    jobs report's own (dated 13:26): the replay left release moves out, and the live alert did not.
  - Ueda Fri 16:00 UTC: the first line of his speech at 16:00:20, as designed.
  - Archive: FinancialJuice 2,245 downloads, 99.9% answered, longest gap 2 min, ~70 ms; 285 new
    lines in 37 h. The Telegram backup was asked twice, and answered once.
  - Fixed (the next commit): foreign() drops lines about another economy; release_moves() is
    shared by the replay and the live alert; equally critical releases lead in CRITICAL's order
    (payrolls first).
- **Deployed 8 Nov 01:15 UTC at 8bdfef7, then checked on the real lines.** The archive gave
  FinancialJuice's 19 lines of 6 Nov 13:20-13:36, its first use. On them, the old match quoted
  Canada's jobless rate, Canada's earnings and the US jobless rate. The fixed one quotes the US
  jobless rate, payrolls (165k vs 70k) and earnings y/y, and every official number agrees with a
  line. Those lines are now the tests' fixture (tests/data/financialjuice_2026-11-06.tsv).
- **One line per release (8 Nov, the user: "yes do it before Tuesday").** The headline email
  quoted the first three lines by time. On 6 Nov those were the jobless rate, payrolls and YEARLY
  earnings, so the monthly figure came three minutes later in the official email. It now quotes
  one line per release first (pick_lines: lead order, words + cues, no line twice), then fills
  to three, at most five. Replayed on the real lines, all three jobs numbers go in the first
  email and the official one is skipped. The subject's line also obeys the cues now: on CPI day
  "CPI m/m" could have quoted a "Core CPI MoM" line typed first.
- **Running on the server, 8 Nov 02:38 UTC, at 1306fc3.** Replayed from the archive on the
  server, the jobs report's lines come out as US jobless rate, payrolls and MONTHLY earnings. A
  restart can draw ONE FinancialJuice 429: the old process fetched at 02:37:20 and the new one at
  02:38:21. The Telegram backup answered that minute. First live check: US CPI, Tue 10 Nov
  13:30 UTC.
- **US CPI, Tue 10 Nov 13:30 UTC: the first live check of the 8 Nov changes, passed.**
  - FinancialJuice typed CPI MoM 0.4% (forecast 0.3%) at 13:30:03 and core MoM 0.3% (0.2%) at
    13:30:04; it typed no y/y lines.
  - The headline email went at 13:30:20, subject "USD CPI m/m: US CPI MoM Actual 0.4% (Forecast
    0.3%, Previous 0.6%)", with both lines.
  - The agencies' numbers agreed, so the official email was recorded 'skipped' (no repeat).
  - All seven reminders went on time (1 day to 15 min).
- **Ready for a new computer (11 Nov, the user: "make sure this project is updated with all the
  docs and pushed ... so i can continue this project in any new laptop").**
  - docs/NEW_MACHINE.md: what git does not carry (.env, data/, results), install, keys, data, the
    check, the live pieces, what is open.
  - requirements.txt installs everything; .env.example names all 13 keys.
  - The user's notebooks 21/23 and nb21's dates are committed as they stood.
  - `main` is fast-forwarded to the research branch.
  - The proof: a fresh clone in a fresh venv, with no data/ and no .env, gave 1,330 passed and 27
    skipped. It first caught `anywidget` missing (3 chart tests failed), which is now in
    requirements.txt.
- **No keys, and the commits under the personal account (11 Nov).**
  - The user: "just make sure there are no keys and fix the email ... my personal github repo
    talalz94 that is linked with my personal gmail".
  - Key scan of all 231 commits (AWS, GitHub, Google, Slack, Stripe and OpenAI/Anthropic keys,
    JWTs, private keys, stand-alone 64-character keys, URLs with credentials, key = value): none.
    The only hit is the redaction test's fake `abc123notarealkey`. No secret file was ever
    committed.
  - Every commit and the annotated tag `alerts-live-2026-10-20` went from the old work address to
    talalz994@gmail.com (git filter-branch). The user typed talalz94@ and confirmed 994: GitHub's own
    web commit carried it.
  - 231 of 231 commits kept the same files, dates and messages. The old IDs the docs cited (25 of
    them in 19 files) were swapped for the new ones, checked by message. nb18_config.py was left
    alone (a settings file).
  - Force-pushed with lease, branches and tags. The repo's own git config now commits as Talal
    <talalz94@gmail.com>.
  - The server re-syncs once with `git fetch` + `git reset --keep` (docs/ALERTS_CLOUD.md).
  - What cannot be undone: copies taken before, by the 65 cloners of the last 14 days, still carry
    the old address.
- **Exness, 11 Nov: "Execution timed out" for Trendlines MTF on BTCUSD 15m, and no higher-TF lines
  on 1m.**
  - The time-out: `_tf()` sent every slot at or below the chart to the chart's own timeframe, so
    on 15m the chart's lines were fitted three times (slots 0, 5m, 15m; 520 fits each at 6,000
    candles), on 1h four times. None of the copies was ever drawn.
  - The fix: those slots are now parked on '1D', a timeframe already proven on Exness by bias.py.
    Stand-in BTC 15m: 0.8 -> 0.3 s at 2,000 candles, 2.0 -> 1.0 s at 6,000, same lines.
    structure.py had the same `_tf()` and got the same fix.
  - On 1m: the stand-in with Exness-sized histories (1,700 1m candles, 1,000 of each other
    timeframe) takes every timeframe's state, and still draws no 1h/4h line on 19-21 Oct. The
    research had none live then either.
  - Strict lines are live 10/3% (5m res/sup), 1/6% (15m), 6/18% (1h) and 6/9% (4h) of the time.
    A day of 1m chart often has none: that is the rule, not a fault.
- **Exness 1m BTC, 11 Nov: "15m R" tag showing, no 15m line.**
  - Rebuilt on the stand-in from Binance 1m candles to 02:13 UTC (1,700 1m candles, 1,000 of each
    other timeframe). The same live 15m resistance appears, its tag at 74,869 at 02:30 (the
    user's ~74,750). The segment is drawn from the chart's first candle, 09 Nov 21:54 @ 75,493.
  - Every 1-wide line in the screenshot matched a stand-in line (16:20-20:48, 18:22-23:01,
    21:34-01:30...). The only line missing was the only one wider than 1: the live 15m line,
    3 wide. Same colour and style as the visible 1m lines, its tag drawn in the same update, no
    error.
  - Fix: widths 1 (the chart's own) and 2 (higher TFs, tagged): the widths Exness has drawn. The
    rules test now refuses any other width. The 1 Nov fix (draw from the chart's first candle)
    was likely the wrong cause.
  - NOT YET CONFIRMED on Exness: the user re-pastes trendlines_mtf.py.
- **Exness, 11 Nov (later): "Still cant see the 15m line on the 1m chart" after the width fix.**
  - So width was not it. The one remaining difference: the missing line was the only one whose
    start sat far back from the candle drawing it (~1,700 candles: the chart's first candle, where
    the 1 Nov fix put it). Every line Exness drew started within ~270 candles.
  - Fix: a line is drawn from at most `back` candles ago (setting `Lines drawn back at most`,
    250), starting ON the line. `_remember_x` keeps each timeframe's line coordinate for the last
    `back` chart candles, so the cut start is exact, weekends included. A line that ended before
    the candle it would be drawn from is not drawn.
  - Tests: the exact-geometry tests run with back=10**9; a new test (back 60 and 250) checks every
    live line at every candle starts within back+reach candles and on the line. The mutant
    without the cut fails it.
  - NOT YET CONFIRMED on Exness. If it still fails: a probe drawing lines from 50..1,500 candles
    back would show Exness's actual limit.
- **11 Nov: notebook 24, level bounce on 1m (the user's MT5 / Exness scalping idea).** Verdict in
  docs/WHAT_WORKS.md ("LEVEL BOUNCE ON 1-MINUTE CANDLES").
  - Rules in `experiments/level_bounce.py`: a limit order AT the level once a 1m candle has been
    `AWAY_ATR` clear of it, stop `stop_k` x ATR(5m/15m) beyond the level, target RR x risk; fixed /
    breakeven at +1R / trail 1R behind / closed after 30 min; one trade per approach; one position
    at a time. The fill candle: the stop counts if its low reached it (certain), the target only if
    it CLOSED beyond (its high may predate the fill). Later candles touching both = stop
    (`optimistic` is the other run; it moved results < 0.01R).
  - Nulls: the same orders at fake levels +-1.5 ATR, and a metronome (market order every 30 min,
    same side, stop, target, management). Outside the box: `reclaim`, `break`, and a cost cap
    (skip a trade whose cost is > 10% of its risk).
  - Data: Dukascopy 1m for gold, EURUSD and USDJPY downloaded by `experiments/dukascopy_1m.py` into
    data/xauusd_1m, data/eurusd_1m, data/usdjpy_1m (~7 s a month); Nasdaq from data/nas100_1m; BTC
    from the cache. The grid: ~25 min (numba, parallel over settings), saved to
    experiments/results/level_bounce/grid.parquet.
  - Tests: tests/test_level_bounce.py (fills, stops, targets, management, the cap on hand-built
    candles; every level causal by truncation on real gold; the parallel grid equals one setting at a
    time) -- 6 mutants (a lookahead, a wrong fill, a wrong tie, no arming, no breakeven, yesterday =
    today) all caught.
  - The one direction with any support, if the user wants to go on: `reclaim` at S/R zones or
    role-reversal levels on gold / USDJPY, stops wide enough that costs are < 10% of R, far targets,
    forward-tested on an Exness DEMO through the MetaTrader5 package. Not built: asked for nothing live.
- **12 Nov: three questions from two screenshots (BTC 1m on Exness, USDJPY 4h).**
  - **The 15m line on 1m now shows but looks cut off.** It is drawn over its last 250 candles only
    (116655a). `exness/probe_lines.py` finds Exness's real limit: one row of test lines per distance
    (100 ... 2,500 candles back, and the chart's first candle), drawn forwards (green) and backwards
    (blue), plus a second run that reads 3,000 candles back while loading (`deep`), in case the
    limit is how far the indicator reads. Waits on the user's screenshot.
  - **Was there an alert for the yellow USDJPY 4h line?** No: the strict fitter never drew it (its
    third touch, the 4 Nov high, sat 0.18 yen = 0.5 ATR under the line through the 24 Sep and 14 Oct
    highs). Had it been drawn: 5m close above Tue 10 Nov 16:40 UTC at 158.84, 4h close Wed 04:00 at
    158.87; high 159.94 Wed 17:15. The catalyst: US CPI 10 Nov 13:30 UTC, 0.4% vs 0.3% (core 0.3% vs
    0.2%); 11 Nov was a US bank holiday.
  - **Early breaks** (`experiments/early_break_study.py`, results in docs/WHAT_WORKS.md): 4h line,
    5m close: +0.194R a trade after costs, 215 breaks, 8/9 markets, but only +0.03 over random entries
    in the train half (t 1.2 overall). Track live; do not size up.
  - **Old FVGs as magnets** (`experiments/fvg_magnet.py`): no. Reached first 0.47-0.50 of the time
    against a mirror level; a US release changes nothing; once touched they fill no deeper than a
    made-up band. The study reproduces the user's gap exactly: 4h, born 2 Sep 20:00, 159.011-159.620,
    touched 24 Sep 15:30, CE 11 Nov 13:15, full 11 Nov 14:25.
  - Data: 5m for USDJPY, EURUSD, GBPUSD, EURJPY, GBPJPY, XAUUSD, WTI, BTC to 11 Nov 2026 (the cache);
    Nasdaq 1m to Nov (data/nas100_1m). A daily candle starts 22:00 UTC outside BTC (no Sunday stub).
  - Tests: tests/test_gap_research.py -- the fill and race kernels on hand-built candles; the study's
    early breaks equal EarlyBreakDetector's on the 22 Oct fixture and on weeks of cached USDJPY (1h
    and 4h); causal by truncation; no early break before its line is known (5 years). Mutants: 3 of
    4 caught; "line known from its candle's OPEN" changes nothing on real data (a line is published
    ~3.5 ATR from price, the swing that confirmed its last touch), so it is equivalent in practice.
- **15 Nov: the line probe answered.** BTC 1m, two screenshots (deep read off / on): rows starting
  100, 200, 300, 400, 500 and 750 candles back drawn in full, green and blue; rows from 1,000, 1,500
  and the first candle not drawn at all (only their near-end tags), either way round; the deep read
  changed nothing. So Exness drops a line whose start is somewhere between 750 and 1,000 candles
  before the candle drawing it. trendlines_mtf `back` 250 -> 750 (max 1,000): a 15m line on 1m now
  runs 12.5 hours back. The first probe drew on every live update and only flashed (Exness wipes a
  live update's drawings at the next); it now draws at each close (cc9b772).
- **16 Nov: notebook 25, the break then the stop run** (the user: on 1m a 5m line breaks; enter only
  if price comes back to the stop the breakout trade would have had, new stop from there). Verdict
  in docs/WHAT_WORKS.md ("BREAK, THEN THE STOP RUN").
  - `experiments/break_retest.py`: the breaks are the alerts' early breaks on 1m closes
    (`early_break_study.events_for(..., base_min=1)`), strict 5m/15m/1h/4h lines, 5 markets, Jul
    2024 - Oct 2026, 2,949 breaks. s0 = break candle's extreme / line -0.25 / -0.75 ATR; the order
    waits 6 line candles, cancelled at 2 x R0 the other way; retest (the rule) / reclaim / fade /
    immediate; f 0.5/1/2, 1-3R, 24 filter combinations. ~2 min with `--reuse` (the breaks are
    saved; fitting the lines is the slow part, ~10 min).
  - THE FILL CANDLE decides a lot for 1m limit and stop orders: the first run counted "only what is
    certain", which flatters stop orders (fade) and is harsh on limits (retest). Now four rules,
    each run: 3 = MT5's "1 minute OHLC" path (green O-L-H-C, red O-H-L-C), the headline; 0 certain
    only; 1 / 2 every unclear minute the trade's way / against it. The rule only changes the
    retest by +0.2R in the best case (still not profitable) and the fade by -0.4R in the worst.
  - THE LUCK BASELINE needs placebo copies AS BIG AS THE REAL SET: three copies pooled have 3x the
    trades, so more settings pass MIN_TRADES and fewer look lucky. Each copy is its own `kind`
    (placebo0..2); summary() adds their pool as `placebo`.
  - Tests: tests/test_break_retest.py on hand-built candles (fills, the four fill rules, cancel,
    wait, reclaim, cap, one trade at a time, gaps, the hold, the mirror, causal trend filter,
    placebos) -- 14 mutants, all caught.
  - The one lead: the breakout trade itself on 1h lines, at the first 1m close, stop 0.75 ATR(1h)
    beyond the line, 3R: +0.21R after costs, 195 trades, t 1.55, 2026 flat, gone without its best
    10-20 trades. Consistent with the early-break study's 4h lead; nothing to trade yet.
- **22 Nov: daily and weekly trendlines, and the 4h early break over 20 years** (the user: "what
  daily or weekly timeframes?", "do btc as well"). `experiments/htf_break_study.py`, verdict in
  docs/WHAT_WORKS.md ("DAILY AND WEEKLY TRENDLINES").
  - Data: hourly Dukascopy candles 2005-2026 for gold + 11 pairs, one parquet a YEAR in
    data/<pair>_1h/ (`experiments/dukascopy_1m.py` now takes interval="1h": ~10 s a year); BTC 1h
    2017-08 on through the cache. Days start 22:00 UTC (BTC: UTC), weeks Sunday 22:00 UTC (BTC:
    Monday) -- `weekly()`, since a fixed 10080-minute resample anchors weeks on Thursdays.
  - `early_break_study.events_for` takes the line candles ready made (`F=`) and `late_at="last"`
    (a line candle's last base candle as its close when none closes on the nominal end: a Friday,
    every weekly candle); both default to the old behaviour, proved unchanged on the fixture.
  - THE PLACEBO TRAP: the old metronome drew random entries 1-30 days before AND after the break.
    Before the break it trades a direction price has not shown yet, so it is flattered (+0.21R on
    4h lines) while entries after the break make -0.10R. Only AFTER is fair; `before_*` is kept as
    an upper bound. Any study that re-uses the drift placebo should draw it after the event.
  - Results: daily early breaks +0.33R (2005-09) falling to -0.19R (2020-26); weekly 23 breaks in
    20 years; BTC 3 daily / 1 weekly. The 4h early break on a 1h close: +0.10R a trade after costs,
    790 breaks, positive in 16 of 22 years and every 5-year block, 11 of 12 markets, +0.04R at
    double costs, held ~7 h -- the most consistent result in the project, still small (t 2.0).
  - Tests: tests/test_htf_break_study.py -- the week and the FX day open where they should, swap
    nights at 17:00 New York, a gap through the stop fills at the open, the line ATR is the last
    closed candle's, F= and late_at="last" change nothing when not needed and work when they are,
    the fair placebo enters after the break -- 9 mutants, all caught.
  - Next, if the user wants it: score the live 4h/1h early-break alerts as paper trades.
- **22 Nov (later): round numbers reached after months** (the user: gold and BTC react at round
  numbers, "most specially when reaching them after months or years", quick bounces with "some
  margin, like 10/20ish dollars"; then, on a gold 5m screenshot of 19-20 Nov: "there are bounces,
  for quick returns not long hold! why cant you see it?"). `experiments/round_numbers_study.py`,
  verdict in docs/WHAT_WORKS.md ("ROUND NUMBERS").
  - THE FIRST CHECK WAS AT THE WRONG SCALE: it counted swing ends of 1.5-3 daily ATRs ($150-300 on
    gold now), so a $20-80 bounce never registered. The user was right to push back. The study
    works at the user's scale: 5m candles; margin and target as shares of the day's range (0.15 and
    0.3 DATR, ~$16 and ~$33 on gold now); out within 24 h. Hourly 2005-26 is the long check.
  - THE NULL is the same grid moved 3/8 and 5/8 of a step (halfway between quarter-steps). A grid
    counts only where its step is >= 1 DATR; finer than that, the margin zones of round and fake
    levels overlap. Each real level is counted once, in its own class's grid (`own`: 3,500 in the
    500 grid).
  - FRESH = days since price was last within the margin. A first visit in the data is censored: it
    counts for ">= N days" only if the data reaches N days back. A level untouched for N days can
    only be reached at a new N-day high or low, so fresh approaches are breakout moments. Momentum
    is the base rate there, and the fake levels carry it too: that is why they are the fair
    comparison.
  - RESULT:
    - In general nothing; survivors at chance.
    - Gold: at fresh round numbers the counter-trade wins 50-57%, against 37-39% at made-up prices.
      The move pauses at round prices and runs on through the others. But the round-number trade
      itself only breaks even after costs over 20 years (-0.04R).
    - The margin matters: an order at the exact number does worse than at a made-up price.
    - As a take-profit, a fresh round number is reached first LESS often: 47.6% vs 55.0%
      (12 markets, 20 years).
  - THE 20 NOV EXAMPLE, worked through (hourly; the 5m caches end 11 Nov): entry 3,514.0 at 18:00
    (DATR $93), target hit at 21:00. The made-up 3,562.5 and 3,537.5 lost that same morning. The day
    agrees with the user; the history is a coin flip.
  - get_ohlcv's EXTEND path asks Binance again for BTC's old exchange outages on every hourly load
    (29 requests, 0 rows). The study reads every candle file straight from data/ instead.
  - Tests: tests/test_round_numbers_study.py covers:
    - levels and classes (FX float rounding);
    - an approach needs price away first, and counts once a visit;
    - freshness and censoring; a gap through the level counts;
    - the trade's fill and exit rules, and the short as the mirror;
    - placebos after the entry; swing ends and the side they stopped on;
    - the TP race's next level, and its freshness checked by brute force;
    - approaches causal by truncation.
    7 mutants caught, 1 equivalent.
  - Next, if the user wants it: an alert note when gold reaches a round number unseen for 90+
    days (a "pause zone" note, not a trade). Or test the pause as a filter: skip breakout entries
    INTO a fresh gold round number.
- **23 Nov: round numbers, more ways** (the user: "do more analysis and find more creative ways to
  make it work on different commodities", and yes to testing gold's pause as a breakout filter).
  `experiments/round_numbers_more.py`; verdict in docs/WHAT_WORKS.md, "ROUND NUMBERS, MORE WAYS".
  - DATA: hourly Dukascopy candles for 14 commodities into data/<name>_1h/, one parquet a year
    (`python -m experiments.round_numbers_more fetch`). Start dates:
    - silver 2014-07; Brent 2010-12; WTI 2011-11; copper 2012-03; natural gas 2012-06;
    - gasoil and the softs 2017-10..12; palladium 2021-07; platinum 2021-11.
    - Dukascopy has nothing earlier: XPT/XPD returned 0 bars for every year before 2021.
    - The softs trade ~10 h a day, so their daily opens gap.
  - ROUND STEPS for any market = {0.5, 1, 5, 10} x 10^(k-1) for each power of ten k its 1st-99th
    percentile closes span. Gold gets 5-1,000 that way, and the first study's results stand under it.
  - GOLD IN OTHER CURRENCIES as the placebo: XAU/USD divided by EURUSD / GBPUSD / AUDUSD / NZDUSD,
    or multiplied by USDJPY / USDCHF / USDCAD, candle by candle. The high and low are taken at the
    pair's mid-candle price, clamped to the body.
    - It shows nothing at its round numbers: the bounce -0.04R (se 0.03); the run past 3 of 7.
    - So gold's dollar pause is not something the method makes.
  - RESULT:
    - Commodity bounce: no. The prediction fixed before the run failed (43.8% vs 43.0%).
    - Metals and energy lean gold's way, 46.2% vs 42.3%; softs the other way. Post hoc, a lead
      only.
    - What replicated everywhere is the RUN PAST: once a round number is touched, price goes 0.15
      DATR past it more often than past a made-up price.
      - 14 of 14 commodities, 7 of 7 5m markets.
      - An order AT the number loses more often: commodities 28.7% vs 30.7%, t 3.9.
    - Going with the touch pays only on gold 5m: +0.03R, 547 trades, not significant.
    - So the use is where NOT to put a stop: just past a round number.
    - The fresh-round-number target is reached less often (commodities 46.3% vs 51.4%).
    - The breakout filter: SKIP +0.12R (se 0.10); take profit before the level +0.07R (se 0.08).
      Nothing reliable.
    - The 4h early break on commodities: +0.01R after costs, but +0.16R over its placebo (t 2.0).
  - THE EXAMPLE (gold 5m, 23 Oct 2026): it fell to 4,000 at 01:55 and ran to 3,986.5 (0.18 DATR
    past). It was back above 4,013 by 02:10 and reached 4,028. A $12 stop under 4,000 went first.
  - SOYBEANS' -132R: a fill at a gap open just inside the stop left a 0.02-cent risk, so its cost
    in R exploded. Bounce fills with risk under 0.1 DATR are left out of every R (MIN_RISK): 365 of
    139,750, round and made-up alike. Win rates are unaffected.
  - HOURLY CANDLES CANNOT JUDGE THE RUN TRADE'S OWN R. The touch candle usually also reaches a stop
    0.15 DATR back, and the pessimistic fill-candle rule counts that as a loss: 8-12% won at 1:1.
    Round minus made-up is still fair, because the rule is the same for both. 5m judges the R.
    (Corrected later the same day by the 1m test: 5m judges it only with the stop 0.3 back. At 1:1
    the 5m reading decides 13% of the trades.)
  - The first study's events_for / trades_for / tp_races take steps=, split= and cost= now. Every
    old call is unchanged: its 14 tests pass, and gold's 5m and 1h main trades re-run to the saved
    ones exactly (3,554 and 8,402). trades_for also records each trade's risk.
  - The breakout trades are re-run on the studies' own candles, checked candle by candle (each
    entry = that candle's close, BTC read from its cache file). The re-run reproduces the 5m study's
    +0.19R a trade on 4h lines.
  - Tests: tests/test_round_numbers_more.py (11) covers:
    - round steps per market, and the first study taking another market's steps and split;
    - gold converted candle by candle (the body clamp);
    - the close through and the trade from it;
    - what lies ahead of a breakout: the nearest level of each kind, freshness, the entry candle
      counted as a visit, censoring, causal by truncation;
    - the cut and skip rules;
    - the run trade's fills (at the open beyond the level, none past the target, the fill
      candle's stop and close rules, the mirror).
    18 mutants, all caught.
  - Next, if wanted: an alert note "this stop sits just past a round number". Or test the run past
    on 1m gold (2024-26 in data/xauusd_1m), where the fill candle no longer decides the trade.
- **23 Nov, later: round numbers on 1-minute gold** (the user: "yes run the 1m gold test").
  `experiments/round_numbers_1m.py`; verdict in docs/WHAT_WORKS.md, "ROUND NUMBERS ON 1-MINUTE GOLD".
  - THE TRADE is round_numbers_more's run-past, unchanged:
    - on the first touch, a stop order AT the number goes with the move;
    - target 0.15 DATR beyond, stop 0.3 or 0.15 back, 24 h;
    - gold's 50-1,000 grids; $0.20 a round trip.
  - Candles: data/xauusd_1m, Jul 2024 to 11 Nov 2026. Halves split at the 1m median, 4 Sep 2025.
  - THE FILL CANDLE READ FIVE WAYS (`_run_read`, rule=):
    - 3 = its own path, as MT5's 1-minute OHLC draws it: green open-low-high-close, red
      open-high-low-close (the headline, as break_retest);
    - 1 = best case; 2 = worst case;
    - 0 = certain only: a stop order is sure to have seen the candle's best price after it filled;
    - 4 = the earlier studies' own reading.
    - An open AT the level counts as a fill at the open, so the whole candle follows (as
      break_retest).
    - Tested: rule 4 IS round_numbers_more._run on random candles with gaps, and rules 0-3 ARE
      break_retest._run's fade on gap-free candles.
  - THE 5m CANDLES ARE THE 1m CANDLES ADDED UP: 168,184 of 168,184 identical. So "the same dates on
    5m" differs only by the candles.
  - RESULT:
    - The reading decides 0-2% of the round-number trades on 1m, against 1.4-13% on 5m.
    - Round beats made-up by +0.09R with the stop 0.3 back (73.4% vs 67.2%, 304 / 922) and +0.14R
      at 1:1, under every reading.
    - That holds in 9 of 10 quarters, and on the 5m years before (Aug 2021 to Jun 2024, +0.09R,
      8-9 of 12 quarters).
    - After costs: +0.09R a trade on 1m (1:1: +0.14 to +0.18R). Made-up: -0.01 / +0.04.
    - The years before on 5m: +0.07R on the candle path, -0.00R in the worst case.
  - CHECKS:
    - EUR/USD on 1m shows the same (+0.11R over made-up, +0.05R after costs). BTC, USD/JPY and
      Nasdaq show nothing (+0.02, +0.03, -0.03).
    - Gold in euros and in yen on the same minutes: +0.03 / +0.04 (se 0.05).
    - Cells within gold: 1 of 4 (stop 0.3 back) and 3 of 4 (1:1) beat made-up in both halves.
  - HOW FAR (described): the extra run past a round number is 4-7 points at every distance from
    0.1 to 0.3 DATR. It does not stop at 0.15, so "a stop ~$25 past is far enough", said to the
    user on 23 Nov, was too strong.
  - THE EXAMPLE: 23 Oct 2026, 4,000 (DATR $76.92).
    - Sell stop filled at 01:55; target 3,988.46 reached at 02:00 (low 3,986.54); +0.5R.
    - The highest price in those minutes was 4,001.5, nowhere near either stop.
    - test_the_example_of_the_docs keeps it true.
  - NOT NEW DATA: the 1m months are inside the 5m sample the idea came from. A lead, not an edge.
  - Tests: tests/test_round_numbers_1m.py (15) covers:
    - every reading on hand-built candles: both reached on the fill candle, a gap and an open AT
      the level, a later candle reaching both, opens beyond either, the time exit, the mirror;
    - the two equivalences above;
    - the cost in R (gold in euros pays gold's dollar cost);
    - the sign test, quarters, survivors and decided counts;
    - on real data: 5m = 1m added up, the years-before window, the example.
    21 mutants, all caught (two only after their tests were sharpened: a time exit at the open,
    and quarters counted by profit instead of by beating made-up).
  - Next, if the user wants it: gold's 1m candles from Dukascopy before Jul 2024 (~7 s a month,
    `experiments.dukascopy_1m`). 2015 to Jul 2021 is a period no round-number study has seen finer
    than hourly: the out-of-sample test. Aug 2021 to Jun 2024 on 1m settles the reading there. Then
    watch it forward.
- **23 Nov, last: round numbers on 1-minute gold, THE OLD YEARS** (the user: "yes run it on the older
  1m data"). `experiments/round_numbers_1m.py` (`python -m experiments.round_numbers_1m old`;
  `... quality` = the data check). Verdict in docs/WHAT_WORKS.md, "ROUND NUMBERS ON 1-MINUTE GOLD,
  THE OLD YEARS".
  - DATA: Dukascopy 1m gold, 2003-05 to 2024-06, one parquet a month in data/xauusd_1m_old (254
    files, ~4 s a month). Gold begins in May 2003; Jan-Apr 2003 came back empty and were deleted.
    - NOT data/xauusd_1m: break_retest (DATA_START 2024-05-01) and level_bounce load gold there
      from May 2024 to warm up their lines. May-Jun 2024 in that folder would have changed their
      gold results. That folder still holds Jul 2024 on, exactly as before.
  - PRE-REGISTERED: the rules, the data check and six pass/fail tests were committed as 4fd3a1b
    before any trade was run on those years.
  - THE DATA CHECK, quality():
    - (a) median week >= 90% of a 2025 week's candles;
    - (b) >= 99% of hours agreeing with data/xauusd_1h, high and low within $0.05 or 0.01%;
    - (c) <= 10 one-minute spikes, i.e. a high or low 0.5 DATR beyond every close within 5 candles.
    - 2003 / 2004 / 2005 hold 48 / 60 / 80% of a week's candles (Dukascopy writes no candle for a
      minute without a tick). From 2006 every year passes: coverage 0.95-1.05, agreement >= 99.97%,
      at most 2 spikes. So the window is Jan 2006 to Jun 2024; quality_old.csv in the results.
  - RESULT: PASS AS A TRADE, all six tests (stop 0.3 back, the candle path).
    - 74.7% won vs 67.4% (1,543 / 5,344 trades), +0.110R over made-up (t 5.8).
    - Round ahead of made-up in 19 of 19 years.
    - After costs +0.081R a trade (+0.050 in the worst reading), > 0 in 19 of 19 years.
    - +0.076R with the best 1% of trades taken out.
  - THE NEVER-SEEN STRETCH, Jan 2006 - Jul 2021 (Aug 2021 on was in the 5m data the idea came from):
    +0.11R over made-up, 16 of 16 years, +0.08R after costs.
  - THIN: $0.41 an ounce of extra slippage a trade erases it ($0.26 worst), on a median risk of
    $5.58, so the break-even total cost is ~$0.60. By year the margin ranges from $0.05 (2010, 2016)
    to $1.14 (2023).
  - PATTERN:
    - Bigger round numbers show more: $50 +0.06, $100 +0.15, $500 +0.28 (46 trades), $1,000 +0.15.
    - Levels unseen for 90+ days show NOTHING (+0.01, 139 trades): the ordinary round number, not
      the long-awaited one.
    - Both sides. 7 of 8 step x side cells beat made-up in both halves (chance 2).
    - The extra run grows out to 0.3 DATR: +9.6 points there.
  - THE EXAMPLE, chosen by a rule before its result was seen (gold's first $1,000):
    - 14 Mar 2008 14:00 UTC, DATR $15.09: the buy stop at 1,000.00 filled.
    - Target 1,002.26 reached at 14:02 (high 1,003.18): +0.5R, +0.46 after costs.
  - The period blocks' first label reads 2006-09 (a label only: 2003-05 failed the data check).
  - Tests: tests/test_round_numbers_1m.py, now 24. The 9 new ones cover:
    - a spike is a price nothing near it confirms;
    - an hour agrees only when its minutes reach BOTH the hourly high and low;
    - quality() counts coverage and agreement per year;
    - the window starts after the last failing year;
    - the year table; the slippage that erases a trade;
    - each of the six verdict tests failing on its own;
    - the old years cut where the first test began, on the real folder and on a stand-in folder
      that runs past it.
    14 mutants, all caught. The cut was caught only after the stand-in-folder test was added: on
    the real folder it changes no row. The cases for test 1's t, test 4's reading, test 6's trim
    and the hour's low were written for their mutants before the run.
  - Next, if wanted: what a stop order at a round number really fills at (an Exness demo, or tick
    data), since about 40 cents an ounce decides it. Then watch it forward.
- **23 Nov, after the old years: round numbers, THE REAL FILLS** (the user: "yes start option 2").
  `experiments/round_numbers_ticks.py` (`... fetch`, then `python -m experiments.round_numbers_ticks`).
  Verdict in docs/WHAT_WORKS.md, "ROUND NUMBERS, THE REAL FILLS".
  - TICKS: Dukascopy XAU/USD, bid + ask + volumes, every hour that a 2024-26 touch's window (2 min
    before its candle to 10 min after) reaches: 1,267 hours, 324 MB, data/xauusd_ticks/
    YYYYmmddHH.parquet. They come through quant.alerts.feeds' session (a 60 s timeout per request).
  - DUKASCOPY REFUSES PARALLEL REQUESTS: about a quarter of those made 4 at a time come back
    without data. dukascopy_python then fails on '>' between str and float, after its retries.
    - Three passes (4, 2 and 1 at a time) fetched everything in ~30 min; one at a time, none
      failed.
    - The library also ends a fetch QUIETLY on an empty page. So check_hours(): an hour counts
      only if its bid ticks give every 1m candle's high and low.
    - 1,262 of 1,267 hours are whole. The 5 others are complete to :59:59 and differ in one minute
      each: a tick the candle feed left out, up to $5 at 14:30 UTC on 20 Mar 2026.
  - PRE-REGISTERED (b7ce0ec, ba2e079):
    - the trigger as MT5 makes it (a sell stop on the bid, a buy stop on the ask);
    - the slip beyond the price the 1m study filled at (a gap it filled at the open is not charged
      twice);
    - the decision: the round trade's R after its own measured costs > 0 and above made-up's, with
      a $0.20 spread and with Dukascopy's.
  - RESULT: SURVIVES THE FILLS and on Dukascopy's own prices.
    - Round +0.063R a trade with a $0.20 spread + the slip, +0.030R on Dukascopy's spread.
    - Made-up -0.021 / -0.059.
    - Round minus made-up +0.084 / +0.088 (se 0.045).
  - THE FILLS:
    - The slip averages $0.29 at round AND made-up levels (median jump $0.065 / $0.08; 10.6% over
      $0.50, 5.8% over $1).
    - Dukascopy's spread at the trigger is $0.61 (median), $0.59 before it: it does not widen at
      the touch.
    - 44% of round buy stops fire on the ask before the bid's candle.
    - The $1,000 levels slip most ($0.62) and lose there (-0.10R, 35 trades).
  - WHY IT SURVIVES IN 2024-26 BUT MIGHT NOT EARLIER: the margin was $1.37 a trade on a median
    $16 risk (gold's daily range $50-80). The old years' $0.41 on $5.6 would not cover a $0.29
    slip plus a $0.61 spread. Option 3 (ticks 2006-24, ~10 h) would measure it.
  - THE EXAMPLE: 23 Oct 2026, 4,000.
    - The bid went from 4,000.035 (01:55:47.014) to 3,999.765 (47.116): filled 23.5 cents past.
    - The spread was $0.54; the bid was back at 3,999.905 a second later.
    - Still the target: +0.48R.
  - Tests: tests/test_round_numbers_ticks.py (8) covers:
    - a sell stop triggers on the bid, a buy stop on the ask (and can beat the bid's candle);
    - a gap is not charged twice;
    - the excluded touches and why;
    - the costs in R;
    - the verdict, each way it can fail;
    - an hour whole only if every minute's high AND low match, from either end of a window;
    - the download writes only whole fetches and resumes.
    16 mutants, all caught. Four only after their test cases were added: the spread before, beating
    made-up, the lows, and a window's second hour.
- **29 Nov: two server fixes** (the user: "do 1"), committed 2cc4243, NOT deployed:
  - a headline download whose kept connection had closed is asked once more at once (142 of
    FinancialJuice's 176 failures and all 66 of its Telegram copy's, 6-23 Nov), never after a
    timeout;
  - an empty later Dukascopy page ends the download with every bar kept instead of failing it
    (19 IndexErrors in 19 days). Docs: ALERTS.md (outage table, known limits), NEWS.md.
- **29-30 Nov: NEWS AND THE MARKETS, NEWS AND OUR STRATEGIES** (the user: "how well the
  correlation of news has been on different strategies and commodities and news severity and whats
  our best dynamic strategy is so far, be through please"). `experiments/news_effects.py`
  (`python -m experiments.news_effects`, `... report`). Verdict in docs/WHAT_WORKS.md, "NEWS AND
  THE MARKETS".
  - DATA FETCHED FIRST: 5m candles 2019-01 .. 2026-11 for 14 commodities (Dukascopy; platinum from
    2021-11, palladium 2021-07), 10 pairs and BTC (Binance), through get_ohlcv into the research
    cache (~1 h, one at a time). A code with a slash is saved in a SUBFOLDER:
    data/dukascopy_spot_COPPER.CMD/USD_5m.parquet (cache_path does it; the loader finds it).
  - PRE-REGISTERED (9be8df3), then ONE CHANGE (7c9ae4b), on coverage alone: quiet comparison days
    had counted LOW releases, and at 8:30 New York no day was quiet, so gold kept 0% of its
    critical 8:30 releases (CPI, payrolls, retail sales, PPI). Quiet = no medium+ release within
    2 h (the alerts' news floor): 87% kept at 15 min, 59% at 4 h. First run kept in
    results/news_effects/first_run/.
  - A SIZE: critical releases move FX 3-4.6x normal, the Nasdaq 3.1, gold 2.9, silver 2.7, BTC
    2.3, copper 2.2, oil 1.3-1.5, gas and softs ~1.0; the same 2022-26 and for gold 2007-18. Oil
    and gas move on their OWN reports (WTI 2.1x, gas 4.6x at 5 min).
  - B SIGN: a surprise says which way for gold (high: 0.50, 81% of big ones its way), silver,
    platinum, every FX pair (0.30-0.49), the Nasdaq (critical 0.43), less BTC (0.26); not oil,
    gas, softs; both halves agree. Gold 2007-18 weaker (0.13-0.20).
  - C TRADE: none of 324 + 288 + 12 cells passes. From five minutes after, following the move or
    the surprise earns +0.000 / +0.002 DATR an hour before costs. The reaction is over by then.
  - D STRATEGIES: by the news in the hour before entry the round-number trade is positive at every
    level; held through news it loses (-0.17..-0.52R), but so do made-up levels, and "during"
    depends on how long a trade lasted (its result). Filters: 6 of 42 pass, chance ~6. CHECKED
    AFTER, with what is KNOWN AT ENTRY (a high/critical release -30..+60 min): -0.005 / -0.003R a
    trade for the round-number trade. News changes nothing for our strategies on average.
  - E: no dynamic strategy passed; the best stays the static round-number run past.
  - GOTCHA: tagging a trade by news "during" it, from its real exit time, is a lookahead on its
    result (losers and winners last different times). Use a window known at entry.
  - Tests: tests/test_news_effects.py (12). 20 rules broken on purpose, all caught (one of my
    first mutants was equivalent and was redone; three were missed until their cases were added:
    a release exactly an hour before entry, the bracket's tie, halves from real trades only).
- **30 Nov: THE BEST PROP-FIRM STRATEGY** (the user: "after that automatically work on the best
  prop firm trading strategy"). `experiments/prop_firm.py` (`python -m experiments.prop_firm`,
  `... report`). Verdict in docs/WHAT_WORKS.md, "THE BEST PROP-FIRM STRATEGY".
  - PRE-REGISTERED (d5c674a): TWO_STEP (+10% / +5%, 5% daily from the day's start on the Prague
    server day, 10% total, 4 days a phase) and ONE_STEP (+10%, 3% daily, 6% trailing the best
    end-of-day balance, locked at the start), no limit and 30 days a phase; funded year 80% monthly;
    fee 0.55% refunded with a payout; risk 0.25-2% a trade, no trade that could touch a limit at
    1.1x every open stop; an account that can no longer fit a trade above its floor is FAILED.
  - RESULT: RN (gold round-number run past, $0.20) at 1.5% under TWO_STEP without a time limit:
    94% pass both phases (95 / 94 by half), median 15.5 months, funded year kept 81%, +11.1% of
    the account per attempt (placebo +0.3). With the tick study's $0.29 slip the best is 1%: 72%,
    39 months, +5.7%. ONE_STEP: RN 1% 74%, 13 months, +5.3%. WITH 30 DAYS A PHASE NOTHING PASSES
    (<= 7.4%): these edges make ~7-11% a year at those sizes.
  - THE 4h EARLY BREAK is weak here (50% at 1%, 21% from 2016, the funded year rarely kept): 40%
    winners, weekend gaps through the stop (-3.3R once) and correlated FX losses hit the daily
    limit. COMBO passes faster (6 months at 1.5%) but less (43%).
  - GOTCHAS:
    - a payout reset the balance and was read as a day's loss (the daily limit fired on payday);
    - after -8% at 2% no full trade fits above the floor, and waiting it out made dead accounts
      "undecided" -- both caught by hand-checked tests before any real run.
  - A firm's 2-minute news rule blocks ~5% of these trades at about their average R: harmless.
  - Tests: tests/test_prop_firm.py (8). 10 rules broken on purpose, all caught (the trailing floor
    only once a test held trades overnight every day, since its two update sites take turns).
- **30 Nov: THE MONEY FLOW MAP'S IDEA** (the user: "also you can test whether this idea, contained
  in this app, helps us with our strategy, bias, filtering" -- Desktop/Talal/Money Flow Map).
  `experiments/money_flow_test.py` (`python -m experiments.money_flow_test`, `... clean`,
  `... report`). Verdict in docs/WHAT_WORKS.md, "THE MONEY FLOW MAP'S IDEA".
  - DATA FETCHED: 5m 2019-01 .. 2026-11 for US500 (E_SandP-500), NAS100 (E_NQ-100), VOL.IDX/USD (the
    VIX: Dukascopy has it only from 2022-10-05), DOLLAR.IDX/USD, USTBOND.TR/USD, ETHUSDT (Binance).
  - THE APP'S MATHS rebuilt from its source (moneyflow/stats.py, flow.py) and PROVED EQUAL: the tests
    import the app's robust_rms and risk_composite when it is on the PC (python -I hides the user
    site-packages, where tzdata lives: the app's clock then refuses to import).
  - PRE-REGISTERED (b957516); before the run the within-day shuffle was vectorised (lexsort by day
    then a random key: the same null, ~100x faster: the Python loop over days was ~86M steps).
  - THE PRE-REGISTERED NULL WAS BIASED: within a day a forward hour gets paired with a LATER score
    that already holds it (TODAY sums the day; 1H at t+1h is the forward hour). Null bands +0.02 ..
    +0.24, so all 40 continuation cells read "reverses". Added after the run, named: other_day_null
    (the same clock hour of OTHER days) -- bands ~ +-0.01..0.02. A test shows the bias on a made-up
    cumulative score with no effect. THE PROJECT'S RULE 1 now carries this caveat (CLAUDE.md top).
  - RESULT: no continuation; the last hour reverses a little (gold -0.037/-0.022, BTC -0.069/-0.060,
    EURUSD -0.040/-0.027), too small to fade after costs; the risk score leans nowhere; filters 7 of
    42 (~6 chance); with-the-flow helped 5 of 6 trendline-break sets (a lead) and hurt the gold
    round-number trade.
- **1 Dec: MAKING THE GOLD ROUND-NUMBER TRADE PAY SOONER** (the user, 30 Nov: "we have to improve on
  it iteratively ... this will take too long to be fruitful ... think more deeply but in a structured
  way"; then "Try again" on "AUTO CONTINUE WHEN LIMIT RESETS" = go ahead with the plan). The plan:
  a challenge's speed at a fixed risk of failing goes with trades x (edge per trade)^2 / variance, so
  (1) cheaper fills, (2) the target, (3) more markets, then the long-horizon bias tests and a rerun
  of the prop-firm simulation.
  - STEP 1, A CAPPED ORDER: `experiments/round_numbers_capped.py`, rules before (1afddee). ADOPT SKIP
    $0.50 (fill only if the trigger tick is <= $0.50 past the number): round +0.086R a trade (262 of
    293) against +0.063R, speed 1.73x; the 132 removed fills (round + made-up) were worse even BEFORE
    costs (-0.08R vs +0.04R) -- a price that crosses the number in one jump does not run on. Waiting
    for a pullback (LIMIT c, MT5's stop-limit) is worse: the late fills lose. SKIP $0.10 looks better
    (+0.147R, 3.7x) but was not fixed before; it needs other years' ticks or live fills. Running it
    needs a small MT5 script: a pending stop order cannot refuse a far fill.
  - GOTCHA: the saved trigger time is a float, which loses a few hundred ns at 1.7e18 -- find the
    tick within a microsecond (Dukascopy's ticks are milliseconds apart), not by exact match.
  - Tests: tests/test_round_numbers_capped.py (7). 11 rules broken on purpose, all caught (a buy
    limit filling on the bid instead of the ask only after a tick with the bid back and the ask not).
  - STEP 5, A WEEK AHEAD (the user asked about LONG-term biases from news and the money flow):
    `experiments/long_bias.py`, rules before (9d5b08b). Trend 4w / 52w and a news surprise score
    (4-week half-life) as the side of a weekly equal-risk trade on 17 markets: ALL FAIL (t 0.43 /
    0.87 / 0.62; a little before 2016, nothing since). Reported: the 1-week trend reverses (t -2.21);
    a 12-week news score t 2.29 in both halves -- a lead for when the server's feed log has a year of
    forecasts. No filter for the gold trade. Tests: tests/test_long_bias.py (6), 9 mutants caught.
  - DOWNLOADS: `experiments/dukascopy_1m.py` now uses the alerts' `_DukascopyRequests` (one
    certificate store, kept connections): 20-25 s a month -> 3-8 s. At that pace Dukascopy refuses
    bursts (str > float in the library), so it backs off 3/6/9/12 s; three lanes ran clean.
  - STEPS 2-3, MORE MARKETS + THE TARGET: `experiments/round_numbers_breadth.py`, rules before
    (9fa20bb), 1m candles downloaded for it. The run past is REAL in EUR/USD 2013-24 (+0.083, t 4.6,
    12/12 years), USD/CAD (+0.053) and AUD/USD (+0.048) -- but PAYS in none of the nine: a pair's
    round trip is 0.04-0.06R of the stop (gold 0.01R); the metals' 0.07-0.27R. Silver, copper, WTI,
    GBP/USD, the S&P 500 and platinum show nothing reliable. The 1:1 target was not judged (no
    market passes as a trade). GOTCHA: Dukascopy's FX 1m for 2012 has ~1.4x the 2025 candles a
    week and disagrees with its own hourly file (97.5%); the data check drops it.
  - THE PROP-FIRM RERUN with the capped order's slip ($0.10 on the fills it keeps, the far ones not
    removed: cautious): two-step, no time limit, 1.5% a trade -> 89% pass, 17.5 months, +8.6% a
    try (the plain stop: 72%, 39 months, +5.7% at 1%). experiments/results/prop_firm/capped_rerun.csv.
  - WHERE IT LEAVES THE PLAN: gold with the cap is the trade; more markets do not help at these
    costs; the long-horizon news / trend leans fail. Next candidates: the broker's own spread (the
    user's MT5 tick export), the MT5 script for the capped order, SKIP $0.10 on other years' ticks.
- **1 Dec, later: "17.5 months is too long ... strategize what works and build upon it".** The
  arithmetic: time to pass ~ 1 / (trades a year x mean^2 / variance). By era (capped trade, 1.5%):
  2006-15 15.6 months, 2016-19 34 (the trade made ~0), 2020-24 12.8 (7.8 at 2%, 76% pass).
  `experiments/round_numbers_speed.py` (rules b958985): the split/farther exits not adopted (T30
  chosen on 2006-15, slower in 2024-26; S50 beat the trade in all three periods = a lead); the
  active-market filter slower everywhere; EUR/USD at twice the size (0.3 / 0.6 DATR) ADOPTED at
  +0.032R a trade, ~1.2x gold's speed in 2024-26. Old-years ticks (2006-24 touches) downloading to
  confirm the $0.10 cap.
  - IN THE CHALLENGE (two-step, no limit, starts 2020 - Jun 2024): gold alone 2% -> 76% pass, 7.8
    months; adding EUR/USD x2 (same size or 0.4 of it) is FASTER only by passing less often (72-73%
    at 9.6-9.9 months, lower value per try): its thin edge adds swings faster than profit and its
    losses come with gold's (both dollar). The walk now returns each trade's exit candle.
  - THE $0.10 CAP ON THE OLD YEARS' TICKS (rules 464dfbf; 1,857 hours of round-touch ticks, made-up
    still downloading): NOT confirmed -- slower than the $0.50 cap in 2006-15 (0.79 vs 0.86) and
    2016-24 (0.11 vs 0.26). The $0.50 cap IS confirmed (beats the plain order in both halves).
    Old fills: slip $0.175, Dukascopy spread $0.40, risk $5.6 -> costs 0.067R a trade.
  - BET SIZE (experiments/prop_sizing.py, rules 9c9df24): room sizing (f x balance above the floor)
    NOT adopted -- it never formally fails, it stalls (100% "pass" after 25-70 months). Fixed 2.5%
    is today's fastest: 60% pass in 5.4 months, ~9 months to get funded counting restarts (2% ->
    10.3). prop_firm._phase takes room=0 by default (unchanged; 9 tests).
  - BOTTOM LINE OF 1 DEC: every trade-side idea failed or was small; the trade is gold + the $0.50
    cap; about 8-9 months in today's market. Going faster needs a stronger edge than any found.
- **1 Dec, later: THE TOP FIVE PROP FIRMS** (the user: "whats the best commodity or mix ... and what
  timeframe to pass, you need to fetch latest prop firms criterias pick top 5"). Rules read from the
  firms' own sites (FTMO, FundedNext, The5ers, Alpha Capital via a reader; FundingPips refused it
  with HTTP 429 and was read in the built-in browser). `experiments/prop_firms_2026.py`: FundingPips
  1-Step FLEX (12% / 12% / 3% daily, no min days, no consistency rule) fits the gold trade best --
  94-99% pass in 5-7 months for 2020-24 starts (74% if its limit trails); FTMO 1-Step 52% in 2.8
  months at 2.5%; classic 2-steps 11-13 months at 1.5%. EUR/USD x2 earned in gold's quiet years
  (2016-19) and adding it at 0.4 size helped those starts (34 -> 21 months), slowed 2020-24 ones.
  GOTCHA: The5ers needs WRITTEN APPROVAL for automated trading, FundedNext a paid EA add-on --
  matters for the capped-order script.
- **1 Dec, later: THE CHALLENGE FACTORY** (the user: "start many accounts ... do more risk ... like a
  factory ... try different strategies, TF, patterns, news, time of days"). `experiments/prop_factory.py`
  (rules d54eb9e). Many settings worth running in all three eras; best per challenge FLEX challenge
  2% / funded 1-1.5% (+$14-23K a challenge for 2020-24 starts, +$6.6-9.9K for 2016-19); the no-edge
  placebo nets ~0 (+$755 / -$661 / +$85) -- the edge pays, not the structure. More challenge risk
  earns LESS per challenge; more funded risk more (to the funded daily limit). Same-week accounts are
  one account copied; firm allocation caps are the real limit on scale. Time of day not adopted;
  New York-session touches weakest in all three periods (a lead).
- **2 Dec: THE STRATEGY FOR A BOT** (the user: "whats the strategy in simple terms now ... i want to
  automate it so like mt5 or some bot will be doing it cuz we want to be consistent"). The rules a bot
  follows are the 1m study's trade + the $0.50 cap, nothing else: DATR = Wilder ATR(14) of finished
  days from 22:00 UTC; levels = the smallest of $50/$100/$500/$1000 that is >= 1 DATR (Nov 2026,
  DATR ~$85: every $100; Feb-Mar 2026, DATR $170-210: only $500s); armed once price was 0.5 DATR
  away; on the touch go WITH the move (falling onto it = sell on the bid, rising = buy on the ask),
  skipped if the trigger tick is > $0.50 past; target 0.15 DATR past the level, stop 0.3 DATR back,
  out after 24 h; fixed risk of the STARTING balance, no trade whose stop (x1.1, with any open one's)
  could reach the daily or overall floor (2% on a 3% day = stop for the day after a loss).
  - FIRM RULES FOR BOTS (read 2 Dec 2026). FundingPips (help.fundingpips.com, "Trading Conduct and
    Security Standards", "News Trading & Weekend Holding"): a PERSONAL EA may fully automate with
    proof of ownership (uncompiled .mq5, version-control history, dev-environment evidence, the logic
    explained on a call; a compiled file alone is not proof); third-party EAs only as trade/risk
    managers. NO VPN OR VPS when accessing the account -> the bot runs on the user's own PC, same IP
    region. Copying the same direction between one's OWN accounts is allowed. Master accounts:
    positions auto-closed daily 20:45-21:00 UTC (summer) / 21:45-22:00 (winter) unless the Swing
    add-on (+10%); profits of trades opened or closed 5 min either side of restricted high-impact news
    (USD for gold) may be deducted unless opened 5+ h before; "purposely trading news" is prohibited
    in every phase. 30 days of inactivity = hard breach. A free trial (MT5, real spreads, 2 Step /
    2 Step Pro, 14 days a phase) = where to measure the bot's fills. FTMO: EAs allowed (a widely
    shared third-party EA can trip the allocation rule; ours is unique); VPN/VPS allowed (not
    geolocated to the US); its Oct 2026 terms count 30 days without a trade as inactivity; standard
    funded accounts: no trades 2 min around high-impact news, no weekend holding (third-party
    summaries; the Swing account allows both).
  - MEASURED on the prop simulation's 1,847 trades (gold 1m, 2006 - Nov 2026): 30+ days without a
    trade happened 15 times (latest 27 Mar - 18 May 2026, 51 days) -> the bot needs a keep-alive trade
    after ~25 quiet days (confirm the firm counts it). 5.5% of trades open within 5 min of a
    high-impact US release (2007 - Mar 2025); skipping them moves the mean from +0.067R to +0.063R.
    6.8% are still open at 16:45 New York (FundingPips' auto-close); median hold 23 min, 90% closed
    within 4.2 h. Real example for explanations: 23 Oct 2026 01:55 UTC, DATR $76.92, sell at 4,000,
    target 3,988.46 hit at 02:00 (+0.5R); loss: 30 Oct 14:24 sell at 3,900, stopped at 3,921.68 15:01.
  - NEXT (offered): the MT5 EA, checked trade by trade against the backtest in MT5's tester on real
    ticks, then weeks on FundingPips' free trial to measure spread and slip ($0.41/oz erases the edge).
- **2 Dec, later: INSTANT FUNDING + ETH** (the user: "check 2 other prop firms, goatfunded and
  fundednext ... instant funding, without any tests ... why are you not suggesting any other commodity
  like btc/eth/usdjpy/nasdaq100/oil ... 7 months is still a long time ... how much monthly income can
  we expect per account?"). Rules before the run: ba7b83e.
  - `experiments/prop_instant.py`: GFT Instant GOAT / Premium / HERO ($100K) and FundedNext Stellar
    Instant ($20K, the most it allows) simulated with their own rules (intraday-equity trailing from
    each trade's best open profit, open-loss limits, 0.5% profitable days, 15% consistency, 14-day
    cycles, 3% processing fee, refund at the 4th payout; FundedNext's limit carried after a
    withdrawal, 3% kept above it). CORRECTION after the run: GFT's first two payouts capped at 6%
    (missed when the rules were written). NO instant program beats FLEX: per $100K bought 2020-24,
    24 months: FLEX 1.5% $532 a month, FLEX 1% $341, GOAT 1.25% $252 (72% lost within a year), Premium
    0.75% $239, HERO $204, FTMO 2-Step $264, FundedNext $15. 2016-19: all ~$0-80 a month.
  - `experiments/round_numbers_eth.py`: ETH 5m 2019-26 -- the run past is REAL (+0.117R over made-up,
    t 4.7, 7 of 8 years, both halves; +0.078R after 0.05% on the candle path) but NOT a trade: the
    worst reading of the 5m fill candle loses (-0.067R; ~10% of ETH trades decided by the reading vs
    gold's 1.4%). NEXT (offered): ETH 1m from Binance, the same rules -- it would settle it.
  - Other markets, already answered by earlier studies: BTC / USD/JPY / Nasdaq 1m no effect; WTI,
    silver, copper, platinum, S&P 500, GBP/USD fail; EUR/USD, USD/CAD, AUD/USD real but costs eat it;
    gold + the 4h trendline breaks on 12 markets (COMBO) passed 43% against gold alone's 94%.
- **2 Dec, later: NOTEBOOK 26 + ONCE-A-DAY PENDING ORDERS** (the user: "why do i need an mt5 bot, i
  cant be running it all the time on my system ... prepare an easy to follow, to the point, python
  notebook ... visualize and study the trades and work on improving them, make them faster").
  - `notebooks/26_gold_round_numbers.ipynb` + `nb26_config.py` (settings in 7 sections, COMPARE
    arms), orchestration `experiments/round_numbers_lab.py` (`Lab`, `compare`); the bot's trades
    equal the 1m study's (round and made-up). Executed: 2024-26, 304 trades, 73.4% vs made-up 67.2%,
    +0.080R after $0.30, FLEX at 2% 99% pass in 5.8 months. COMPARE on these 2.5 years (leads only,
    never checked on 20 years): target 0.10 speed x1.19, away 0.3 x1.05 (17 trades a month, 3.3
    months), target 0.20 x0.31, stop 0.25 x0.83, no $50 levels x0.35.
  - ONCE-A-DAY PENDING ORDERS (rule 6ba4ec0): real (beats made-up in all three periods) but 10-50x
    slower -- 3-4 trades a month, +0.016 / +0.023 / +0.044R at $0.49 plain fills; FLEX at 1.25% 49% in
    27 months / 78% in 51 / none finished. The pre-registered rule passed; it did not ask about speed.
    So: a program watching all day -- an always-on machine at home for FundingPips / GFT (they ban
    VPS), or a VPS at FTMO / FundedNext. NOT TRIED: several refreshes a day (the far-fill cost alone
    makes it ~3x slower).
- **2 Dec, later: WHICH PROP FIRM FOR A BOT** (the user: "check those firms now completely").
  `experiments/prop_firms_bots.py` (rules ed31a7c): 13 programs, challenge + funded with each firm's
  own rules read 2 Dec 2026 (E8's EA/VPS pages 403; Maven / Apex / Take Profit Trader: no bots;
  Topstep: bots only from your own device, none on Live; Lux: $500 profit cap a trade). Per $100K
  bought 2020-24, 24 months: FLEX (home only) $605 a month, AUDACITY Ability Challenge (bot + VPS)
  $439 = the best for a rented server but NOT matching FLEX (73% of its net), FundedNext 2-Step $422
  (+ add-ons), The Trading Pit 2-Phase $409, FTMO $404, FXIFY Classic $376, Blue Guardian 2 Step
  Standard $323. 2016-19 all $45-62. Not modelled: 2-minute holds (BG, Audacity), news windows.
- **2 Dec, later: NOTEBOOK 26 CHART** (the user: "a notebook26 that i can open up a chart in the same
  format/features we built ... timeframe etc ... in a seperate window ... by default keep the best
  configs"). `Lab.figure(cfg)` builds the market view's MarketView from the lab's own 1m candles
  (resampled per timeframe, nothing fetched) and adds the trades (`chart_trades`) and the round levels;
  §8 of nb26_config.py (appended, the user's lines untouched) = TF 5m, DAYS 5, CHART_END / CHART_TRADE,
  LINE/FVG/SR_TFS 5m-4h, the alerts' strict TRENDLINE, news strip, rewind; the last cell opens it with
  open_in_browser. 15 s to load the lab, ~18 s to build the chart (5m, 5 days, four timeframes).
- **2-3 Dec: SERVER UPDATED + THE HEADLINE RE-ASK** (the user: "yes give me the deployment steps";
  then "make the faster re-ask change, and drop Walter Bloomberg").
  - Deployed ee5026b on 2 Dec ~05:07 UTC (the 29 Nov fixes: a dropped news connection asked once
    more; an empty later Dukascopy page keeps the bars), then a reboot for Ubuntu's updates at
    05:23 (`sudo reboot` was refused once with "I'm sorry ... I'm afraid I can't do that"; the
    machine restarted cleanly anyway). After a restart FinancialJuice can answer ONE 429: the
    first tick ran 12 s and the next came 5 s later.
  - The headline report on the server's archive (6 Nov - 2 Dec, critical + high): FinancialJuice
    first on 15 of 15 (median 4 s, seen ~25 s); every covered release got its email, 7 at ~20 s,
    the FOMC minutes at 80 s (typed 2 s after our look), PCE + GDP at 80 s, BOJ Ueda at 800 s (the
    first line came 12.5 min in). The backups' "30 min late" and gaps are how rarely they are
    ASKED (only when the feed fails); by its own clock the Telegram copy is ~36 s behind.
  - 25 Nov PCE + GDP, read from the archive's polls: 13:30:24 FJ ReadTimeout, 13:30:32 Telegram
    RemoteDisconnected, 13:30:33 Walter Bloomberg 200 "the page holds no headlines", 13:31:20 FJ
    ok. The 29 Nov fix would not have saved it (a timeout is not asked again; the copy lags).
  - THE RE-ASK (quant/alerts/news.py REASK_AFTER / REASK_LATEST, engine.tick report.again): when the
    MAIN source failed in a release window and no backup had the line, the backups are asked once
    more 30 s after the tick began, in the same tick, and the result goes then (~50 s instead of
    80); never the main source (FJ: one download a minute), only instant events on the clock,
    skipped past 45 s. Walter Bloomberg out of the trendlines config and DEFAULT_ORDER. 8 tests,
    10 mutants. Live behaviour changes only when the feed fails at a release.
  - The news + technicals study was started as its own session; it stopped at once on the
    account's weekly usage limit (resets 4 Dec, 21:00 Pakistan time) and has done nothing yet.
- **3 Dec: NEWS + TECHNICALS** (the main session's brief: news together with technicals as its own
  strand, and the user's question: do the alert emails' signals behave better or worse around
  news, and does a surprise pointing the same way help?).
  - Survey: `docs/NEWS_TECHNICALS.md`.
    - About 40 sources verified by web search and graded A-D.
    - Verdict per idea, cross-checked against WHAT_WORKS.
    - The research helpers died on the usage limit, so the source checks were done by hand.
  - `experiments/news_technicals.py`: the rules in the docstring, committed BEFORE any
    measurement in 6eea07a. 25 tests; 33 mutants, 32 caught, 1 equivalent.
    - T1: every technical alert the live config sends, replayed on gold / USD/JPY / BTC 2019-26
      (39,949 alerts). The race is 1 ATR each way. Alerts after / before high+ news are compared
      with the same alerts at the same NY clock time on quiet days.
    - T2: the straddle on gold's real ticks (all 2,232 US high+ release hours 2015-26 are now in
      data/xauusd_ticks; 2,175 of 2,179 whole).
    - T3: the first 5/15-minute candle's break.
  - **Results:**
    - better after news: no;
    - worse BEFORE news: 1m breaks win 4-6 points less, both halves, p 0.005. A LEAD: 1 of 14
      cells, and 0.0 in 2025-26;
    - in tandem: 1m alerts agreeing win ~60% vs ~48% (p 0.08), only +5-8 over the surprise alone.
      A lead;
    - straddle: 0 of 8 cells. Real fills −0.01 to −0.34R, while 1m candles filled at the level
      showed +0.27R gold / +0.63R USD/JPY: the candle test is an ILLUSION at news;
    - first candle: 0 of 12.
  - **Gotchas:**
    - the same-clock quiet matching leaves the coarse families (15m+, early 15m-4h, patterns)
      untestable: too few quiet alerts at the same New York time;
    - tight straddles fill in the minute BEFORE the number about half the time;
    - a quiet 5 minutes is so narrow that a placebo's cost in R is huge (T3's placebo).
  - **Live forward check** (`experiments/news_technicals_live.py`, read-only):
    - on the server: `.venv/bin/python -m experiments.news_technicals_live copy`;
    - download ~/alerts_copy.db;
    - on the PC: `python -m experiments.news_technicals_live score --db <file>`.
    - Not run yet.
- **3 Dec: NOTEBOOK 26'S CHART, FAST AND MODULAR + NOTEBOOK 27** (the user: "winning and loosing
  trades werent clearly getting filtered"; "a fast, responsive chart that is quick to load ...
  modular so i should be able to just toggle price chart and trade artifacts for fastest, long
  data-range viewing"; "show me the notebook ... with the best strategies/pathways listed").
  - The group menu (longs / shorts / winners / losers) now shows only that group's trades; before it
    showed all of them again and only refilled the list beside it (quant/viz/studies.py).
  - Where the time went, 20 days of 5m with every layer: 16 s to build, 21 s to WRITE. Writing any
    ~5 MB file costs ~4 s on this PC (the antivirus reads it), plotly.js is 4.6 MB of each chart, and
    open_in_browser wrote the file twice. Now plotly.js is written once per folder and shared
    (plotly-<version>.min.js beside the charts) and the page is written once.
  - Layers alone on that window: trendlines 3.7 s, FVGs 2.1, S/R zones 0.9, news 1.5, price + trades
    0.8 (5,760 candles). §8 switches appended to nb26_config.py (optional, defaults in the lab):
    ONLY_PRICE_AND_TRADES, TRADES, CHART_PATTERNS, MAX_CANDLES (6,000); a layer list without the chart
    TF gets it added.
  - FAST CANDLES (quant/viz/lod.py): past MAX_CANDLES the chart draws merged candles and its script
    redraws the visible stretch on every zoom, every candle once few are on screen, with the price
    axis fitted to them. 90 days of 5m (25,920 candles) opens as 5,184.
  - Notebook 27 (27_prop_firm_pathways + nb27_config.py, experiments/prop_pathways.py): the prop-firm
    routes table from the saved runs, filterable by era and by where the program runs.
