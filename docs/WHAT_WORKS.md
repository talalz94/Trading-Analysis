# What works and what doesn't — the short version

> The full evidence, phase by phase, is in [`STRATEGY_SEARCH_LOG.md`](STRATEGY_SEARCH_LOG.md).
> The plan that was executed is [`SEARCH_PLAN.md`](SEARCH_PLAN.md).
> Everything below is measured on BTCUSDT and XAUUSD, 2025-01 → 2026-07, three regime windows
> (+26%, −24%, −28%), always after costs, always compared against a **null entry** that trades on a
> fixed schedule with no signal at all.

---

> ## CORRECTION 2026-08-24 — the chart-pattern re-measurement is COMPLETE
>
> `_dedupe` in `quant/indicators/chart_patterns.py` ranked all detections globally by how well-formed
> they were, so a pattern confirming at bar 5,000 could delete one that had already fired at bar
> 2,997 — **a past signal depending on future bars**. Fixed in `1bfd5a8`. Phases 12-15 were re-run on
> the causal detector and the rows below now carry the corrected numbers.
>
> **Retracted:** `chart_short_rr8` (8 of 9 windows -> **5 of 9**, the same as the metronome) and the
> monotonic target ladder (+0.012 rising to +0.152 -> **no trend at all**). Both were the lookahead.
>
> **Strengthened:** the expansion finding, from 9-32% to **18-42%** more forward range. Removing a
> hindsight filter made it bigger, which fits — the old path kept shapes selected after the fact.
>
> **Unaffected:** candlesticks, levels, entry families, exits, regimes, the cost floor, every
> metronome comparison. `add_candle_patterns` has no de-duplication step and no other phase used
> chart patterns.

---

## NEWS + TECHNICALS (2026-12-03) — the alert emails are no better after news and a little worse in the hour BEFORE it (a lead, absent in 2025-26); an alert agreeing with the surprise is a weak lead; the straddle loses on real fills; the first-candle break loses

News together with technical signals, as its own strand. The user's question: do the live alert
emails' signals behave better or worse around news, and does a surprise pointing the same way
("in tandem") help?
- **The code:** `experiments/news_technicals.py`. The survey of the research and of practice is
  `docs/NEWS_TECHNICALS.md`.
- **Committed first:** the rules were committed before any measurement (6eea07a).

- **The alerts:** every technical alert the live config sends, replayed on gold, USD/JPY and BTC,
  2019-01 to 2026-11. That is 39,949 alerts: strict trendline breaks on 1m-4h, early breaks, and
  wedge / triangle breakouts.
- **The score:** a race from the alert's close, 1 ATR its way before 1 ATR against. A coin flip
  wins 50%.
- **The comparison:** alerts in the hour AFTER (or BEFORE) a high or critical release, against the
  SAME alerts at the same New York time of day on quiet days.

**1. Better or worse around news?** 2019-25, train / forward:

| alerts | after news | quiet, same clock | before news | quiet, same clock |
|---|---|---|---|---|
| 1m breaks | 49.9 / 49.0% (395 / 400) | 50.5 / 49.5% | **45.8 / 47.3%** (334 / 336) | 51.6 / 51.3% |
| 5m breaks | 52.8 / 46.2% (144 / 93) | 46.4 / 53.9% | 44.3 / 52.3% (70 / 44) | 44.7 / 49.9% |
| early breaks of 5m lines on 1m | 50.0 / 62.5% | 50.2 / 44.0% | 37.5 / 63.6% | 51.7 / 49.2% |

- 15m, 1h/4h, early breaks of 15m-4h lines and the wedges / triangles have too few quiet alerts
  at the same clock time to compare.
- **Better after news: no.**
- **Worse BEFORE news: 1m breaks win 4-6 points less in both halves (p = 0.005).** It is a
  **LEAD**, not a pass:
  - 1 of 14 cells, and only 2 negative in both halves where chance gives 3.5;
  - in 2025-26 the gap is 0.0 (234 alerts).
- **After costs nothing pays, near news or not.** The 1m alerts lose 0.3-0.5R a trade.

**2. In tandem with the surprise?** Releases with \|z\| >= 1:
- **1m alerts that agree with the surprise win 57.8 / 62.2%** (45 / 45), against 46.7 / 50.0% for
  those that disagree (30 / 30), so positive in both halves. But it is not a pass:
  - p = 0.08 against the alerts that disagree;
  - against the surprise alone (the same race, the same delay, after other surprises: 53.3 /
    54.2%) it is only 5-8 points better (p = 0.17);
  - after costs it still loses 0.04-0.09R a trade.
- The 5m-4h alerts: nothing.
- **FAIL; a lead to watch live.**

**3. Do the alerts beat random timing at all?** Against the same race at the same clock time on
random quiet days:
- 1m breaks −0.4 points, 5m breaks +0.4;
- 15m breaks +5.1, early breaks of 15m-4h lines +5.2;
- wedges / triangles +2.5.

**4. The straddle**: pending orders either side, placed one minute before every US high / critical
release, on gold's REAL bid and ask ticks, 2015-26.
- **0 of 8 cells pass.**
  - ±0.03 of a day's range, out after 1 or 5 minutes: −0.14 to −0.34R a fill.
  - The hour-before range: −0.01 to −0.11R.
- **The same straddle on 1m candles, filled exactly at the level, looks good:** +0.27R on gold's
  critical releases, +0.63R on USD/JPY's.
- **That is an illusion of perfect fills.** In the first seconds the spread is about $1.31 and price
  jumps past the order.
- **Half the tight straddles filled in the minute BEFORE the number**, then were stopped out both
  ways.
- **And prop firms ban trading in those minutes anyway.** FTMO's funded accounts allow no trade 2
  minutes either side of a release.

**5. The first candle's break** (a stop order at the high and the low of the first 5 or 15 minutes
after a release, 1R target):
- **0 of 12 cells**: every one loses in train (−0.03 to −0.19R) and is about zero or negative
  forward.

**Rule 1, gold shuffled within each day:** On gold's candles shuffled within each day (2 seeds), no cell passes (0 better, 0 worse, 0 in tandem). The largest gap is 1.5-1.6 points, against 5.9 on the real candles; the 1m before-news cell is −0.8 / −1.3 points shuffled against −5.9 real. The screen does not manufacture passes, so the verdicts stand.

**VERDICT:**
- News does not make the alert emails more reliable.
- Breaks in the hour before a release are a little LESS reliable (a lead that 2025-26 did not
  repeat).
- An alert agreeing with the surprise is a weak lead.
- No news trade or news + technicals trade passed; the gold round-number trade stays the best
  strategy.
- The live record of the sent alerts can be scored with `experiments/news_technicals_live.py`.

## WHICH PROP FIRM FOR A BOT (2026-12-02) — on a rented server, Audacity Capital is the best fit, at about three quarters of what FundingPips FLEX pays with the bot on a machine at home

The user: "have we tested all major reliable prop firms?" ... "check those firms now completely".
`experiments/prop_firms_bots.py`, rules and decision committed before the run (ed31a7c). Each firm's
rules read from its own pages on 2 Dec 2026; each program's challenge AND funded account run with
the gold trade, accounts bought every weekday, 24 months each.

**Who allows what** (official pages):
- **A bot on a rented server (VPS):** Blue Guardian (own EA, a dedicated VPS), The Trading Pit
  (own EA, "You may use a VPS"), Audacity Capital (own EA, VPS allowed; its FAQ also says EAs are
  not: ask first), FTMO, FundedNext (paid EA/VPS add-ons).
- **A bot, VPS not stated:** FXIFY (its program pages say EAs allowed; its FAQ wants pre-approval).
- **A bot only on your own machine:** FundingPips, Goat Funded Trader, Topstep (futures; no bots on
  its Live accounts). E8's EA/VPS pages refused our reader: not run.
- **No bots:** Maven, Apex, Take Profit Trader (third-party pages; its own help center did not
  load). Lux allows own EAs but caps each trade's profit at $500 on $100K: not run.

| per $100K, bought 2020 - Jun 2024, 24 months | challenge / funded risk | passed | months to pass | first payout | net | a month |
|---|---|---|---|---|---|---|
| **FundingPips 1-Step FLEX** (home machine only) | 2.5 / 1.5% | 94% | 5.0 | ~6.5 mo | **+$14,508** | **$605** |
| **Audacity Ability Challenge** (bot + VPS) | 2.5 / 1.5% | 75% | 5.7 | ~6.5 mo | **+$10,534** | **$439** |
| FundedNext Stellar 2-Step (+ EA/VPS add-ons) | 2.5 / 1.5% | 62% | 4.6 | ~5.5 mo | +$10,130 | $422 |
| The Trading Pit Prime 2-Phase | 2.5 / 1.5% | 62% | 5.2 | ~6.5 mo | +$9,810 | $409 |
| FTMO 2-Step | 2.5 / 1.5% | 61% | 5.2 | ~6.5 mo | +$9,700 | $404 |
| FXIFY 2-Phase Classic (VPS not confirmed) | 2.5 / 1.5% | 64% | 5.3 | ~10.5 mo | +$9,013 | $376 |
| Blue Guardian 2 Step Standard | 2 / 1.5% | 62% | 5.2 | ~6.5 mo | +$7,749 | $323 |
| The Trading Pit Prime 1-Phase | 1.5 / 1.5% | 75% | 6.1 | ~7.5 mo | +$7,258 | $302 |
| FXIFY 2-Phase Pro / Blue Guardian 2 Step Nano | | | | | +$6,805 / +$6,025 | $284 / $251 |
| FundedNext 1-Step / Blue Guardian 1 Step Standard / 1 Step Nano | | | | | +$3,748 / +$3,038 / +$1,437 | $156 / $127 / $60 |

- **The decision:** the best bot-on-a-VPS program is Audacity's (positive in 2016-19 too), but it
  does NOT match FLEX (needs 80% of FLEX's 2020-24 net; it has 73%).
- **Quiet years bought 2016-19:** everything $45-62 a month (FLEX $59, Audacity $62). Bought
  2006-15: FLEX $436, Audacity $308, FundedNext $301, FTMO $276.
- **Why FLEX stays ahead:** a 12% loss limit against a 12% target, 3% a day, no minimum days, so
  2.5% a trade passes 94% of the time; the two-steps pass ~62% at the same risk.
- **Trailing and tight one-steps lose** (6% trailing limits, 50% consistency): $60-302 a month.
- **Not modelled:** Blue Guardian's and Audacity's 2-minute minimum hold (12% of the trades close
  within 2 minutes), news windows, the FundedNext add-on price, the VPS (~$10-20 a month).

## ONCE-A-DAY PENDING ORDERS (2026-12-02) — the gold trade without a program: still real, but 10-50x slower; it needs something watching the price all day

The user: "why do i need an mt5 bot, i cant be running it all the time on my system. theres got to
be an easier/efficient way". The trade's entry is a known price, so the orders can wait on the
broker's server: each day at 03:00 UTC (8 AM in Pakistan), a buy stop at the next round level above
the price and a sell stop at the next below (each only if price is half a day's range away), the
stop and target attached; replaced the next day. `experiments/round_numbers_lab.py` (notebook 26),
rule fixed before the run (6ba4ec0): they can replace the bot if they make money after costs and
beat made-up levels in each of three periods. Cost $0.49 an ounce: a pending order cannot refuse a
far fill ($0.20 + the plain order's $0.29 slip on ticks), against the bot's $0.30.

| | trades a month | win % | R a trade after costs | beats made-up by | speed | FLEX challenge (pass, months) |
|---|---|---|---|---|---|---|
| 2006-15: bot / once-a-day orders | 7.3 / 3.2 | 75.8 / 74.9 | +0.070 / +0.016 | 0.116 / 0.098 | 1.04 / 0.02 | 89% in 7.2 (2%) / 49% in 27 (1.25%) |
| 2016 - Jun 2024 | 6.5 / 2.6 | 73.1 / 73.1 | +0.049 / +0.023 | 0.100 / 0.099 | 0.41 / 0.04 | 89% in 11.4 / 78% in 51 |
| Jul 2024 - Nov 2026 | 10.7 / 4.0 | 73.4 / 71.7 | +0.080 / +0.044 | 0.092 / 0.029 | 1.86 / 0.20 | 99% in 5.8 / none finished |

- **By the rule fixed in advance, the orders CAN replace the bot**: positive after costs and above
  made-up levels in every period. The rule did not ask about speed, and speed is the answer.
- **They are 10-50x slower.** They get less than half the trades: one order a side, only where it
  is armed at the refresh, at most once a day. Each trade also nets about half as much, because
  the far fills are no longer refused. The challenge at 1.25% (two losses must fit a 3% day) takes
  years.
- **So the trade needs something watching the price all day.** FundingPips and Goat Funded Trader
  ban VPS and VPN: there it means a small always-on computer at home (MT5 + the program; a UPS for
  power cuts). FTMO allows a VPS (and FundedNext with its add-on): a rented server, at the cost of
  a slower challenge.
- **Not tried:** refreshing several times a day. That would get back trades, but not the far-fill
  cost, which alone makes it about 3x slower (speed goes with the edge squared).

## INSTANT FUNDING (2026-12-02) — no challenge, but no faster money either: per $100K account, Goat Funded Trader's and FundedNext's instant accounts pay less over two years than the FundingPips FLEX challenge route

The user: "check ... goatfunded and fundednext offers ... there is one offer that lets you get
instant funding, without any tests ... 7 months is still a long time to wait ... how much monthly
income can we expect per account?" `experiments/prop_instant.py`. The rules and the decision were
committed before the run (ba7b83e). One rule was missed then and added after the run, named in the
module: GFT pays its first two payouts at most 6% and deducts the rest.

- **The offers, read 2 Dec 2026** (prices with the codes on the pages that day):
  - GFT Instant GOAT $100K, $408: 3% daily, 6% trailing on intraday equity highs (reset after each
    payout), 2% open-loss limit, 15% consistency, 5 profitable days of 0.5%, every 14 days, 80% less
    a 3% fee, the fee back at the 4th payout.
  - GFT Instant Premium $100K, $740: as GOAT, but a 1% open-loss limit and no consistency rule.
  - GFT Instant HERO $100K, $328: 5% trailing, 1% open loss, 6 profitable days, 15%, 90%.
  - FundedNext Stellar Instant: at most $20K per person ($360), no daily limit, 6% trailing on the
    balance that is never set back after a withdrawal, paid at 5% growth or every 14 days, 70%.
  - Not run: GFT Instant Daily (it pays only while the biggest win is at least the biggest loss,
    and our wins are half our losses) and Instant PRO (no longer sold).
- **Bots:** GFT allows only an EA you wrote, and no VPN / VPS (from 6 Oct 2026), like FundingPips;
  FundedNext allows VPS but EAs need a paid add-on.

| per $100K account, bought 2020 - Jun 2024, over 24 months | paid within a year | first payout (median) | lost within a year | paid in year 1 | paid in 2 years | net a month |
|---|---|---|---|---|---|---|
| **FundingPips FLEX, challenge 2%, funded 1.5%** | 62% | ~10.5 months | 1% (challenge failed) | $3,761 | $13,424 | **$532** |
| FundingPips FLEX, funded 1% | 62% | ~10.5 months | 1% | $2,507 | $8,849 | $341 |
| GFT Instant GOAT 1.25% (chosen on 2006-15) | 53% | ~4.5 months | **72%** | $3,169 | $6,408 | $252 |
| GFT Instant Premium 0.75% | 75% | ~8.5 months | 4% | $2,429 | $6,473 | $239 |
| GFT Instant HERO 0.75% | 42% | ~11.5 months | 27% | $2,157 | $5,213 | $204 |
| FTMO 2-Step 1.5% / 1% | 32% | ~14.5 months | 6% | $1,157 | $6,443 | $264 |
| FundedNext Stellar Instant, $20K (the most allowed), 1% | 97% | ~1.5 months | 96% | $704 | $710 | $15 |

- **Bought 2016-19 (gold's quiet years): everything is close to nothing**, $16-80 a month (the
  instant ones a little ahead: FLEX $16, GOAT $23, Premium $38, HERO $56). 2006-15: FLEX 1.5%
  $375 a month, GOAT $181, Premium $207.
- **The decision: no instant program beats FLEX** (each lost in 2020-24, with or without the cap).
- **Faster money only by losing the account.** GOAT at 1.25% pays a surviving account in about
  4.5 months, but 72% of them are lost within a year. Premium at 0.75% rarely dies but first pays
  after ~8.5 months: a win of 0.375% is not a "profitable day", so only days with two wins count.
- **Why:** the gold trade earns about 0.6R a month. The instant rules suit large, quick winners: a
  0.5% minimum day, the 15% consistency rule, the 6% cap on the first payouts, open-loss limits of
  1-2% (our stop IS the open loss), and a limit that trails intraday equity.

## ROUND NUMBERS ON ETHEREUM (2026-12-02) — the run past is real on ETH (beats made-up levels by +0.12R, 7 of 8 years), but it is not yet a trade: on 5m candles the worst reading of the fill candle loses

The user asked why no other market is suggested; ETH was the one named market the trade had never
run on. `experiments/round_numbers_eth.py`, rules committed before the run (ba7b83e): the gold
trade unchanged, Binance ETH/USDT 5m Jan 2019 - Nov 2026, UTC days, round steps of its prices,
0.05% of the price a round trip, the six tests of the gold old years.

| ETH 5m, target 0.15 DATR past, stop 0.3 back | round trades | round win % | made-up win % | round − made-up, R | round R after costs |
|---|---|---|---|---|---|
| candle path (the headline) | 1,022 | 74.2 | 66.2 | **+0.117** (t 4.7) | **+0.078** |
| best case | 1,022 | 74.2 | 66.4 | +0.113 | +0.078 |
| worst case | 1,022 | 64.5 | 54.6 | +0.146 | −0.067 |

- **The effect is real:** 7 of 8 years (p 0.035), both halves (+0.093 / +0.141), ~130 round trades
  a year (gold ~90). On the candle path it makes +0.078R after costs, positive in 7 of 8 years: the
  most of any market after gold (EUR/USD +0.02 to +0.05).
- **Not yet a trade:** on 5m the fill candle decides ~10% of ETH's trades (win 74.2% → 64.5%
  between the readings); for gold it was 1.4%. The worst reading loses even at no cost (−0.03R).
- **What settles it:** ETH on 1-minute candles, as gold was settled. If it passes there, ETH beside
  gold would add more trades than any market tried, and the earlier EUR/USD lesson applies: it helps
  the challenge only if its own edge after real costs is clearly positive.

## THE CHALLENGE FACTORY (2026-12-01) — buying many challenges multiplies the income, it does not make passing faster; the profit comes from the edge, not from the firms' payout structure

The user (1 Dec): "lets start many accounts and keep taking accounts and do more risk, like if we
have 20 accounts and 10 pass in a week ... keep repeating like a factory". `experiments/prop_factory.py`;
rules committed (d54eb9e) before the run. $100K challenges started every weekday, the gold capped
trade, funded accounts paid 80% monthly for up to 24 months; the same factory on made-up levels
as the no-edge placebo.

| per challenge ($100K), challenges started 2020 - Jun 2024 | passes | paid per funded account | net per challenge (fee and refund counted) | same, 2016-19 starts | same, 2006-15 |
|---|---|---|---|---|---|
| FundingPips 1-Step FLEX, challenge 2%, funded 1% | 99% | $15,300 | **+$14,400** | +$6,600 | +$9,800 |
| FundingPips 1-Step FLEX, 2% / funded 1.5% | 99% | $23,700 | +$22,700 | +$9,900 | +$15,000 |
| FundingPips 1-Step FLEX, 2.5% / 1% | 94% | $14,300 | +$12,700 | +$6,200 | +$8,900 |
| FTMO 2-Step, 1.5% / 1% | 94% | $16,100 | +$15,200 | +$6,200 | +$8,600 |
| FTMO 1-Step, 1.5% / 1% | 75% | $14,900 | +$10,500 | +$6,200 | +$7,000 |
| FundedNext 1-Step, 2% / 1% | 66% | $12,000 | +$7,600 | +$4,300 | +$5,000 |
| **the same FLEX 2% / 1% with NO edge (made-up levels)** | 40% | $3,600 | **+$755** | −$661 | +$85 |

- **THE VERDICT FIXED BEFORE THE RUN: many settings are worth running.** Net per challenge is
  positive and above the placebo in all three eras. Without the edge the factory breaks even at
  best: the firms' structure alone does not pay.
- **Lower challenge risk earns more per challenge.** Higher risk passes faster but fails more,
  especially in quiet years (FLEX 2.5% passes 71% for 2016-19 starts, 1.5% passes 91%).
- **Higher funded risk earns more**, up to what the funded daily limit allows: 1.5% on FLEX, whose
  funded daily limit is 2%.
- **"10 of 20 passing in a week" cannot happen with real trading here:**
  - The daily loss limit caps a trade's risk (below 3% on a 3% day, 5% on a 5% day).
  - The trade comes ~9 times a month, so the fastest median pass is still months (FTMO 1-Step at
    2.5%: 2.8 months, half failing).
  - Challenges started in the same week ride the same trades: they pass or fail TOGETHER. At 20 a
    week FLEX 2.5% averages 18.6 passes a week in 2020-24 but none in 3% of weeks; at FTMO 2-Step
    2.5%, none in 32% of weeks.
- **The unconstrained totals are NOT reachable** ($0.6-1.6 million a month at 20 a week; $0.65-2.8
  million of fees before payouts cover them). Every firm caps one trader's funded capital (Alpha
  Capital $400K; The5ers one $100K High Stakes account at a time), so a factory is a few accounts
  per firm, refilled as they are lost.
- **B, TIME OF DAY: NOT ADOPTED.** Asia + London was chosen (fastest of the sessions in 2006-15). It
  was faster in 2016-24 (0.56 against 0.43) but slower in 2024-26 (1.75 against 1.82). The one
  steady pattern: touches in the New York session (13-21 UTC) were the weakest in all three
  periods (speed 0.26 / 0.04 / 0.41). A lead only.

## THE TOP FIVE PROP FIRMS, AND WHICH MARKET WHEN (2026-12-01) — a one-step challenge with a wide loss limit fits the gold trade best: FundingPips 1-Step FLEX passes 94-99% of the time in 5-7 months; the classic two-steps take 11-13 months

The user (1 Dec): "whats the best commodity or mix of commodity as per circumstances? ... and what
timeframe to pass, you need to fetch latest prop firms criterias pick top 5 prop firms".
`experiments/prop_firms_2026.py`; each firm's rules as its own site stated them on 1 Dec 2026.
Rules change often: check before buying.

| firm, program ($100K) | targets | daily loss | max loss | min days | fee | notes |
|---|---|---|---|---|---|---|
| FTMO 2-Step | 10% / 5% | 5% | 10% static | 4 | €540 (−20% now) | refunded; up to 90%; EAs allowed; funded: no orders 2 min around news, close before weekends (Standard) |
| FTMO 1-Step | 10% | 3% | 10% trailing (end of day) | – | – | best day ≤ 50% of profit |
| FundedNext Stellar 2-Step | 8% / 5% | 5% | 10% static | 5 | $550 | refunded; EAs need a paid add-on; weekends allowed |
| FundedNext Stellar 1-Step | 10% | 3% | 6% static | 2 | $570 | |
| The5ers High Stakes | 10% / 5% | 5% | 10% | 3 profitable days (≥0.5%) | – | automated trading needs written approval |
| The5ers Hyper Growth | 10% | 3% | 6% | – | – | |
| FundingPips 2-Step | 8% / 5% | 5% | 10% | 3 | $652 | |
| **FundingPips 1-Step FLEX** | **12%** | **3%** (2% funded) | **12%** | **0** | **$666** | no consistency rule; biweekly 80% |
| Alpha Capital Pro 10% / Swing | 10% / 5% | 5% | 10% static | 3 | – | no refund; metals 1:30 |
| Alpha Capital One 10% | 10% | 4% | 6% trailing | 1 | $477 | metals leverage 1:9 |

**The gold trade (capped order, $0.30 a round trip) through each, challenges started 2020 - Jun
2024 (today's market):**

| program | risk a trade | passes | months to pass | months to get funded, counting restarts |
|---|---|---|---|---|
| FundingPips 1-Step FLEX (loss limit fixed) | 2% | 99% | 6.9 | 7.0 |
| FundingPips 1-Step FLEX (loss limit fixed) | 2.5% | 94% | 5.2 | 5.5 |
| FundingPips 1-Step FLEX (if the limit trails) | 2% | 74% | 5.6 | 7.6 |
| FTMO 1-Step | 2.5% | 52% | 2.8 | 5.4 |
| FundedNext 1-Step / The5ers Hyper Growth | 1.5% | 81% | 6.9 | 8.5 |
| FundedNext 1-Step / The5ers Hyper Growth | 2.5% | 52% | 2.9 | 5.6 |
| FundedNext / FundingPips 2-Step (8% / 5%) | 1.5% | 92% | 11.2 | 12.2 |
| FTMO 2-Step / The5ers High Stakes / Alpha Pro 10% | 1.5% | 93% | 12.8 | 13.7 |

- **Why the 1-Step FLEX fits:** one phase, and the loss limit (12%) is as far away as the target.
  A small steady edge needs room more than it needs a low target. The two-steps make it climb
  twice, the 6% one-steps leave little room.
- **Over all eras (2006-24 starts) it is slower but holds:** 2.5% → 83% pass, 6.8 months.
- **Not modelled:** best-day rules, news windows, The5ers' profitable-day size. The FLEX page does not
  say whether its 12% limit is fixed or trails, so both are shown. Passing at 2.5% leaves a funded
  account that often fails within a year (27% kept it). Trade the funded account at 1-1.5%: FLEX's
  funded daily limit is 2%.
- **WHICH MARKET WHEN (all backtests):**
  - Gold is the only market where a tested trade pays after costs. The round-number run past made
    money in 17 of 21 years. Strongest when gold trends with wide days (2008-09, 2021, 2023-24:
    +0.10..+0.15R a trade); nothing in 2016-19.
  - EUR/USD at twice the size (+0.032R) is the only other one, and it earned in gold's quiet years
    (2016 +0.09, 2017 +0.14, 2019 +0.06R; yearly correlation with gold −0.12).
  - In the challenge simulation, adding EUR/USD at 0.4 of gold's size cut the wait for 2016-19
    starts from 34 to 21 months at the same pass rate (82-85%). For 2020-24 starts it slowed it.
    Nothing tested predicts which era is coming (the active-market filter failed), so this is a
    watch-and-switch idea, not a tested rule.
  - Everything else tested pays nothing after costs: silver, platinum, copper, oil, the S&P 500,
    Nasdaq, BTC, USD/JPY, GBP/USD, AUD/USD, USD/CAD, news trades, weekly trend and news leans.

## HOW MUCH TO RISK A TRADE IN A CHALLENGE (2026-12-01) — betting a share of the room left above the floor is NOT better; in today's market a fixed 2.5% gives the shortest wait, about 9 months to get funded

`experiments/prop_sizing.py`, rules committed (9c9df24) before the run. The gold trade with the
capped order's cost; two-step, no time limit. Score: months per pass = median months to pass /
the share that pass (about the wait to get funded when a failed challenge is restarted).

| challenges started | fixed 2% | fixed 2.5% (chosen) | room f 0.3 (chosen) |
|---|---|---|---|
| 2016-19 | 69% pass, 26.5 months -> 38.2 | 51%, 22.4 -> 43.7 | 100%, 69.8 -> 69.8 |
| 2020 - Jun 2024 | 76%, 7.8 -> 10.3 | **60%, 5.4 -> 9.0** | 100%, 24.9 -> 24.9 |

- **ROOM SIZING IS NOT ADOPTED:** slower in both judging eras.
  - Its 100% "pass" is misleading: an account that shrinks its bets near the floor almost never
    fails, it stalls for years.
  - It was chosen on 2006-15 by a fluke (1.7 months).
- **Today's best is a higher fixed bet:** 2.5% a trade passes 60% of the time, in 5.4 months; about
  9 months to get funded counting restarts, against 10.3 at 2%. The cost of the extra failures is
  only the challenge fee.

## MAKING THE GOLD TRADE FASTER: EXITS, ACTIVE MARKETS, PAIRS AT TWICE THE SIZE (2026-12-01) — a farther target is faster in the old years but not in 2024-26; skipping quiet markets is slower; EUR/USD at twice the size pays a little

The user (1 Dec): "so your best strategy is still taking 17.5 months to pass? we need to do better
... Lets strategize what works and build upon it". `experiments/round_numbers_speed.py`; rules and
pass/fail committed (b958985) before anything was measured. SPEED = trades a year x mean^2 /
variance of R after costs (a challenge's time goes with 1 / speed at the same risk of failing).
Gold costs $0.30 a round trip ($0.20 + the capped order's $0.10 slip).

| gold, round levels | 2006-15 (choose) | 2016 - Jun 2024 (judge) | Jul 2024 - Nov 2026 (judge) |
|---|---|---|---|
| T15, the trade as it is: R / speed | +0.070 / 1.04 | +0.050 / 0.43 | +0.080 / 1.82 |
| T30, target 0.3 (1:1) | +0.175 / **2.88** | +0.124 / 1.27 | +0.101 / 1.31 |
| S30, half at 0.15, rest to 0.3, its stop at the entry | +0.113 / 2.27 | +0.080 / 0.97 | +0.083 / 1.78 |
| S50, half at 0.15, rest to 0.5, its stop at the entry | +0.132 / 2.60 | +0.079 / 0.84 | +0.098 / **2.12** |
| B. only when gold's range is above its 2-year median (T15) | +0.055 / 0.32 | +0.058 / 0.30 | +0.061 / 0.75 |

- **A, THE EXIT: NOT ADOPTED.**
  - The rule took the fastest of 2006-15, T30 (1:1). It was faster again in 2016-24 (1.27 against
    0.43), but slower in 2024-26 (1.31 against 1.82).
  - A lead, not judged: S50 (half off at the usual target, the rest run to 0.5 with its stop at the
    entry) beat the trade as it is in all three periods. It was not the rule's choice, so it needs
    new data before it counts.
- **B, ACTIVE MARKETS ONLY: NOT ADOPTED.** It is slower in every period: it keeps half the trades
  and they are no better. The quiet years 2016-19 are not explained by a quiet gold.
- **C, THE PAIRS AT TWICE THE SIZE** (target 0.3 DATR, stop 0.6; their costs half as large in R):

  | 2013 - Nov 2026 | round trades | R after costs | before 2020 / from 2020 | round − made-up (t) | speed a year | verdict |
  |---|---|---|---|---|---|---|
  | EUR/USD | 2,352 | **+0.032** | +0.039 / +0.025 | +0.058 (3.6) | 0.39 | **ADOPTED** |
  | AUD/USD | 2,504 | +0.005 | +0.006 / +0.004 | +0.045 (2.7) | 0.01 | adopted, worthless |
  | USD/CAD | 2,452 | −0.008 | −0.007 / −0.009 | +0.035 (1.9) | 0.02 | no |

  - EUR/USD at twice the size pays a little in both halves. It adds about a fifth to gold's speed
    in 2024-26 and about doubles it in 2016-24, if the two are independent.
  - AUD/USD passes the rule by +0.005R a trade: no use.
- **But in the challenge simulation EUR/USD does not help.** Two-step, no time limit, challenges
  started 2020 - Jun 2024:

  | | risk a trade | pass | months to pass | per attempt |
  |---|---|---|---|---|
  | gold alone (capped order) | 1.5% | 93% | 12.8 | +14.0% |
  | gold alone | 2% | 76% | 7.8 | +11.0% |
  | gold alone | 2.5% | 60% | 5.4 | +5.4% |
  | gold + EUR/USD at the same size | 1% | 73% | 9.9 | +7.3% |
  | gold + EUR/USD at 0.4 of gold's size | 1.5% | 72% | 9.6 | +11.1% |

  - For the same chance of passing, gold alone at 2% is faster than any mix.
  - EUR/USD's thin edge adds swings faster than profit, and both are moved by the dollar, so their
    losses come together. experiments/results/prop_firm/gold_eurusd_rerun.csv.
- **Where that leaves it:** gold alone, about 8 months at 2% in today's market. The next real gain
  must come from the edge per trade: refusing fills beyond $0.10 (being checked on the 2006-24
  ticks) and S50.

## ROUND NUMBERS ON MORE 1-MINUTE MARKETS, AND THE TARGET (2026-12-01) — the run past is real in the currency pairs too, but no other market pays after costs; gold stays the only one

The user (30 Nov): make the gold round-number trade pay sooner. More markets would add trades.
`experiments/round_numbers_breadth.py`, on Dukascopy 1m candles downloaded for it (never traded
before). The rules, each market's years (from the candles alone) and the pass/fail were committed
(9fa20bb) before any trade was run.

| the gold trade, unchanged (0.15 DATR past, stop 0.3 back), after Exness-like costs | years | round trades a year | round R | made-up R | round − made-up (se) | verdict |
|---|---|---|---|---|---|---|
| EUR/USD, 2013 - Jun 2024 (before the 1m study's years) | 11.5 | 171 | +0.022 | −0.061 | **+0.083** (0.018) | PASS, not as a trade |
| USD/CAD | 14 | 177 | −0.038 | −0.091 | **+0.053** (0.017) | PASS, not as a trade |
| AUD/USD | 14 | 180 | −0.032 | −0.080 | **+0.048** (0.016) | PASS, not as a trade |
| GBP/USD | 14 | 151 | −0.036 | −0.055 | +0.019 (0.018) | FAIL |
| WTI | 9 | 89 | −0.005 | −0.048 | +0.043 (0.027) | FAIL |
| silver | 12.5 | 127 | −0.090 | −0.124 | +0.034 (0.020) | FAIL |
| copper | 7 | 105 | −0.101 | −0.119 | +0.018 (0.030) | FAIL |
| the S&P 500 | 8 | 143 | +0.006 | +0.006 | 0.000 (0.024) | FAIL |
| platinum | 5 | 102 | −0.212 | −0.209 | −0.003 (0.035) | FAIL |
| (gold 2006-24, for comparison) | 18.5 | 83 | +0.081 | −0.029 | +0.11 | PASS AS A TRADE |

- **The run past is not only gold's.** Three of the nine markets pass its three tests (about 0.2
  would by luck), all currency pairs. EUR/USD's earlier years beat made-up levels in 12 of 12
  years (t 4.6), which repeats what its 2024-26 candles showed.
- **But no market pays as a trade.**
  - A pair's round trip (0.8-1.4 pips) costs 0.04-0.06R of a stop 0.3 DATR wide. Gold's $0.20 is
    about 0.01R.
  - The commodities pay 0.07-0.27R a trade in costs.
  - EUR/USD comes closest: +0.022R on the candle path, −0.029R in the worst reading, positive in
    8 of 12 years.
- **Silver, copper, WTI and the S&P 500 show no reliable run past.** Silver is +0.034 (t 1.7), the
  S&P 500 exactly zero.
- **THE TARGET (1:1) WAS NOT JUDGED:** the rule needed markets that pass as a trade, and none did.
  - Reported: at 1:1, round minus made-up is about the same as at 0.15 in the pairs.
  - WTI's is +0.100 (t 2.6) and the S&P 500's +0.058 (t 1.7), but neither market showed it at the
    trade fixed in advance.
- **Big levels do not carry more here:** in the pairs the 100-pip levels carry the effect (+0.04 to
  +0.09); the 500 and 1,000-pip levels show nothing extra.
- **So the faster path is not more markets at these costs.** With a raw-spread account EUR/USD
  might reach about +0.03R a trade: too thin to rely on.

## LONG-HORIZON BIAS FROM THE NEWS AND THE TREND (2026-12-01) — no: a week ahead, neither the news surprise score nor the monthly or yearly trend leans the right way dependably; last week's move gives a little back

The user (30 Nov): "so news is not accurate info or it doesnt help with our style of trading? im
thinking both, long and short term to form trade biases" -- and the same of the Money Flow Map.
Every earlier test looked minutes to hours ahead; this looks a week ahead.
`experiments/long_bias.py`; rules and pass/fail committed (9d5b08b) before anything was measured.

- **The trade every signal is judged by:**
  - each week (from Sunday 22:00 UTC), long or short each of 17 markets by the signal's sign;
  - the markets: gold, ten currency pairs, silver, copper, WTI, platinum, BTC and the S&P 500;
  - sized to equal risk, held one week, with costs on every change of position.
  - Results are in units of a week's typical move.
- **The signals:**
  - A, THE TREND: the market's own move over the last 4 weeks (the Money Flow Map's monthly view)
    and over the last 52 (the classic "momentum" of the research papers).
  - B, THE NEWS SURPRISE SCORE: every medium-or-higher release's surprise, signed for its
    currency, fading by half every 4 weeks; a pair = its base currency's score minus its quote's.
  - B runs 2007 to Apr 2025, where releases still carry forecasts.

| 2005-2026 (B: 2007 - Apr 2025), after costs | weeks | a week | Sharpe a year | t (Newey-West) | before 2016 | from 2016 | placebos' 95th | verdict |
|---|---|---|---|---|---|---|---|---|
| A, trend 4 weeks (judged) | 1,116 | +0.006 | 0.08 | 0.43 | +0.027 | −0.014 | 1.69 | **FAIL** |
| A, trend 52 weeks (judged) | 1,090 | +0.013 | 0.18 | 0.87 | +0.025 | +0.002 | 1.80 | **FAIL** |
| B, news, 4-week half-life (judged) | 936 | +0.011 | 0.15 | 0.62 | +0.022 | +0.002 | 1.66 | **FAIL** |
| A, trend 1 week (reported) | 1,116 | −0.031 | −0.46 | −2.21 | −0.046 | −0.017 | | the wrong way |
| A, trend 26 weeks (reported) | 1,116 | +0.025 | 0.35 | 1.65 | +0.047 | +0.004 | | |
| B, news, 12-week half-life (reported) | 936 | +0.042 | 0.58 | 2.29 | +0.053 | +0.032 | | a lead |

- **THE VERDICT FIXED BEFORE THE RUN: all three judged signals FAIL.**
  - The trend made a little before 2016 and nothing since.
  - The news score made a little in both halves, but no more than the same signal moved to the
    wrong weeks (the placebos).
- **Last week's move gives a little back** (t −2.21, both halves): the weekly version of what the
  Money Flow Map's hourly view showed. Fading it was not tested as a trade.
- **The one lead: a slow news score** (surprises fading over 12 weeks). t 2.29, positive before and
  from 2016. But it was one of five reported variants, not the one fixed in advance, and its
  placebos were not run. It needs testing on fresh releases (forecasts after Apr 2025 are being
  collected by the server's feed log).
- **As a filter on the gold round-number trade, none is adopted.**
  - The 4-week trend helped 2024-26 (+0.144R a trade kept against +0.086R).
  - But it hurt the old years' second half (+0.018R against +0.065R).
- **By market, nothing stands out beyond chance.** BTC trends (4 weeks t 2.32, 52 weeks t 1.92) and
  gold's 52 weeks has t 1.90, among 51 market x signal cells.
- **In plain words:** the news and the money flow describe the market accurately. As a lean for the
  next week they have not been dependable since 2016. Use them to understand what is moving, not to
  choose the side of a trade.

## ROUND NUMBERS, A CAPPED ORDER (2026-12-01) — refuse a fill more than $0.50 past the number: the gold trade makes +0.086R instead of +0.063R, about 1.7x faster; waiting for the price to come back is worse

The user (30 Nov): the gold round-number trade "will take too long to be fruitful"; cheaper fills
were the first step of the plan. `experiments/round_numbers_capped.py`, on the same 2024-26 touches
and Dukascopy ticks as "ROUND NUMBERS, THE REAL FILLS". The rules and the decision were committed
(1afddee) before anything was measured.

- **The orders compared:**
  - PLAIN: the stop order, filled at the first tick at or past the number, however far past.
  - SKIP c: filled only if that tick is at most c past the number; otherwise no trade.
  - LIMIT c: as SKIP, but a far tick leaves a limit order c past the number, which fills if the
    price comes back before the target (within the tick window). LIMIT $0 is what MT5's own
    stop-limit order does with its limit on the number.
  - Stop and target stay the same prices in every order.

| 2024-26 round touches (293), target 0.15 DATR past, stop 0.3 back | trades | win % | R before costs | R after $0.20 + slip | R after Dukascopy's spread + slip | speed vs plain |
|---|---|---|---|---|---|---|
| PLAIN (as before) | 293 | 72.7% | +0.089 | **+0.063** | +0.030 | 1.00 |
| **SKIP $0.50 (the rule fixed before)** | 262 | 73.7% | +0.104 | **+0.086** | +0.059 | **1.73** |
| SKIP $0.25 | 228 | 75.0% | +0.124 | +0.107 | +0.081 | 2.43 |
| SKIP $0.10 | 170 | 77.6% | +0.163 | +0.147 | +0.122 | 3.72 |
| LIMIT $0 (MT5's stop-limit on the number) | 279 | 71.7% | +0.075 | +0.062 | +0.036 | 0.92 |
| LIMIT $0.50 | 289 | 72.3% | +0.082 | +0.065 | +0.037 | 1.05 |

("Speed" = trades x average^2 / variance: how fast a prop-firm challenge passes at the same risk of
failing it.)

- **THE VERDICT FIXED BEFORE THE RUN: ADOPT SKIP $0.50.**
  - It removes 132 of the 1,194 touches (round and made-up together; the order cannot know which
    level is round). Those made −0.27R in the first half and −0.11R in the second after their own
    costs, against +0.01 and +0.03 for the trades kept (pooled t −2.84).
  - On the round touches the trade keeps more per touch: +0.077R against +0.063R.
- **The far fills were worse trades before any cost.**
  - The removed trades made −0.08R even with the entry counted at the number itself, against
    +0.04R for the kept ones.
  - So a price that crosses the number in one jump (a news spike, a thin market) tends not to run
    on. The cap saves the slip AND drops the weaker trades.
- **Waiting for the price to come back is worse.**
  - The LIMIT orders that had to wait filled mostly on pullbacks that failed: −0.14R a trade at
    $0.50, −0.11R at $0.25.
  - MT5's own stop-limit with its limit on the number (LIMIT $0) is no better than the plain stop:
    +0.062R.
- **ON THE OLD YEARS' TICKS (2006 - Jun 2024, 1,494 round touches measured; rules committed in
  464dfbf before any old tick was measured): the $0.50 cap holds; the $0.10 cap does not.**

  | round touches, R after $0.20 + the measured slip | 2006-15: trades / R / speed a year | 2016 - Jun 2024 |
  |---|---|---|
  | PLAIN | 848 / +0.057 / 0.67 | 646 / +0.035 / 0.21 |
  | **SKIP $0.50** | 784 / +0.068 / **0.86** | 602 / +0.041 / **0.26** |
  | SKIP $0.25 | 732 / +0.074 / 0.97 | 567 / +0.034 / 0.17 |
  | SKIP $0.10 | 545 / +0.078 / 0.79 | 493 / +0.030 / 0.11 |

  - SKIP $0.10 is slower than SKIP $0.50 in both halves: it does NOT replace it. The 2024-26 result
    was luck or a recent pattern.
  - SKIP $0.50 is faster than the plain order in both halves, as it was in 2024-26: confirmed.
  - The made-up levels on the same ticks (5,195 touches) lose after costs: −0.058R a trade plain,
    −0.050R with the $0.50 cap (2006-15; −0.065 / −0.055 in 2016-24). So with real fills the round
    levels still beat made-up ones by about +0.1R a trade, and the cap helps both.
  - The old years' fills: median jump $0.045, slip $0.175 on average, Dukascopy's spread $0.40;
    risk only $5.6 a trade then, so costs took 0.067R. On Dukascopy's own spread the old years
    made about nothing.
- **Tighter caps looked better on 2024-26, but they were not the rule fixed in advance.**
  - SKIP $0.10 keeps 58% of the trades at +0.147R. The pattern runs the same way on the made-up
    levels (−0.021R → +0.012R).
  - They need confirming on other years' ticks (2006-24, about 10 hours of download), or on live
    fills, before they replace $0.50.
- **How to run it:** a pending stop order cannot refuse a far fill, and MT5's stop-limit waits for a
  pullback (LIMIT $0). It needs a small MT5 script that watches the price and sends a market order
  only while the price is within $0.50 past the number. Its market order fills about a second
  later. On the round touches kept that changes little: the slip averages $0.08 a second later
  against $0.10 at the trigger (all touches kept: $0.18 against $0.11, about 0.005R a trade).
- **In the prop-firm simulation** (`experiments/prop_firm.py`, the same 2006-26 gold trades), the
  two-step challenge with no time limit:

  | gold round-number trade | best risk | pass both phases | months to pass | per attempt |
  |---|---|---|---|---|
  | plain stop, measured slip $0.29 | 1% | 72% | 39 | +5.7% |
  | **capped order, its kept fills' slip $0.10** | **1.5%** | **89%** | **17.5** | **+8.6%** |
  | (1% with the cap) | 1% | 100% | 27 | +5.6% |
  | the $0.20 cost alone (the first study) | 1.5% | 94% | 15.5 | +11.1% |

  This is cautious: it charges the cap's lower slip but still takes the far fills it would refuse,
  which were the worse trades. Saved in experiments/results/prop_firm/capped_rerun.csv.
- **The engine is checked:** walked on the ticks from the same trigger, 99.8% of the plain trades
  exit where the 1m study's candles say.
- **Limits:**
  - These are Dukascopy's quotes on the touches the edge was found on. The cap is new; the trades
    are not.
  - No exit slippage is charged, in any order.

## THE MONEY FLOW MAP'S IDEA, AS A BIAS AND A FILTER (2026-11-30) — a strong move does not keep going (the last hour gives a little back), the risk score gives no lean, and as a filter it does no better than chance

The user: "also you can test whether this idea, contained in this app, helps us with our strategy,
bias, filtering".
- **The app** (Desktop/Talal/Money Flow Map) reads each market's move over a window in units of its
  own typical move for that window and clock time (its z, "sigma"). It draws "flows" from markets
  sold to markets bought, and gives a risk-on / risk-off score.
- **The rebuild:** `experiments/money_flow_test.py` rebuilds that read on 5m candles 2019-26 from
  the S&P 500, the Nasdaq, US T-bonds, the VIX (from Oct 2022), the dollar index, BTC, ETH and gold.
  Its sigma and risk score match the app's own functions on this PC (tested).
- **Committed first:** the rules were committed before any measurement (b957516).

**1. Does a flow keep going?** At every hour, each market's z for the last hour (1H) and for the
day so far (TODAY) was set against its next 1 and 4 hours, on 10 markets.
- **The null fixed in advance (z shuffled within each day) was BIASED here.**
  - A shuffled pair can join a forward hour to a LATER score of the same day, one that already
    contains that hour (TODAY sums the day so far).
  - Its band sat at +0.02 to +0.24, so all 40 cells read "reverses" against it.
  - The cells were judged again after the run, against z shuffled among the same clock hour of
    OTHER days, which cannot overlap. A test shows the bias on made-up data.
- **15 of the 40 cells REVERSE in both halves, and none continues** (chance: about 0.05 of a cell).
- **The last hour's unusual move gives a little back.** Rank correlation with the next hour (train
  / forward):
  - gold -0.037 / -0.022;
  - silver -0.052 / -0.044;
  - BTC -0.069 / -0.060, ETH -0.057 / -0.055;
  - EURUSD -0.040 / -0.027.
  - Nothing for oil, copper, the Nasdaq, the S&P 500 or USDJPY.
- **The day's move so far:** a little back in BTC and ETH (every cell), silver and EURUSD (the
  next hour); nothing for gold.
- **So money "flowing in" does not keep flowing.** The read describes what happened.

**Can that reversal be traded?** (checked after the run) Going against an hour of |z| >= 2, for the
next hour:
- before costs: +0.3 to +1.5 basis points (gold, BTC, EURUSD, the Nasdaq);
- after costs: negative in every forward cell (gold -0.4 bp, BTC -1.5, EURUSD -0.4, the Nasdaq -0.6).
- No.

**2. Does the risk score give a lean?** Against the next 1-4 hours:
- gold +0.003 / -0.012, the Nasdaq -0.007 / +0.014, USDJPY about 0;
- BTC -0.03 / -0.02, the opposite of risk-on: BTC's own reversal, since it is part of the score.
- No reliable lean.

**3. As a filter on our strategies** (their saved trades 2019-26, judged by the news study's rule:
better in both halves, by more than it does to the placebo):
- **7 of 42 cells pass, where chance gives about 6.**
- **"With the flow" (side x z >= 0.5) helped 5 of the 6 trendline-break sets.** For the 4h early
  break on 1h closes: +0.17 / +0.20R on 132 / 132 trades, against +0.09 / +0.12 for all; its
  placebo +0.06 / -0.09. A break in the same direction as the day's move does better. But the sets
  share their lines, and the count is what chance gives.
- **On the gold round-number trade it HURTS:**
  - with the flow: -0.035 / -0.010R a trade;
  - against it: -0.014 / -0.021;
  - the risk agreeing: -0.08 / +0.06.

**VERDICT:**
- The app is a good DESCRIPTION of where markets moved unusually.
- Its read does not say where they go next, and it does not improve our best strategy.
- One lead to watch: trendline breaks taken only in the direction of the day's move.
- A methodology lesson: a within-day shuffle is biased for any score that sums the day so far or
  overlaps the forward window. Shuffle across days at the same hour instead.

## THE BEST PROP-FIRM STRATEGY (2026-11-30) — the gold round-number trade at 1-1.5% a trade, in a challenge with NO time limit; passing takes one to three years, and a 30-day limit fails everything here

The user: "after that automatically work on the best prop firm trading strategy".
`experiments/prop_firm.py`. The rules and the decision were committed before anything was
measured (d5c674a).

- **The challenges simulated** (common templates; check your own firm's rules):
  - TWO_STEP: +10% then +5%, a 5% daily loss counted from the day's starting balance (the Prague
    server day), 10% total loss, at least 4 trading days a phase.
  - ONE_STEP: +10%, a 3% daily loss, 6% total loss trailing the best end-of-day balance.
  - Each with no time limit and with 30 days a phase.
  - Then a funded year paying 80% of each month's profit. A 0.55% fee, refunded with the first
    payout.
- **The trader:** a fixed risk per trade, 0.25-2% of the starting balance. Never a trade that
  could touch a limit if every open trade hit its stop (x1.1).
- **The trades:** the saved ones, replayed from every Monday of their history:
  - RN: the gold round-number run past, 2006-26, at the study's $0.20 cost;
  - RN+SLIP: the same plus the $0.29 a trade the tick study measured;
  - TL: the 4h early break, 2005-26, gold, 11 pairs and BTC;
  - COMBO: RN+SLIP and TL together.
  - Each beside its placebo (the same trade with no edge), which shows what luck alone passes.

| TWO_STEP, no time limit | pass both phases (starts before 2016 / from 2016) | months to pass (median) | funded year kept | paid in the funded year | value per attempt (its placebo) |
|---|---|---|---|---|---|
| **RN, 1.5% a trade** | **94% (95 / 94)** | **15.5** | 81% | 11.8% | **+11.1% (+0.3)** |
| RN, 1% | 100% (100 / 100) | 22 | 100% | 7.1% | +7.1% (+0.5) |
| RN, 2% | 79% (78 / 80) | 10 | 54% | 13.9% | +10.8% (+0.7) |
| RN+SLIP, 1% | 72% (58 / 88) | 39 | 96% | 8.1% | +5.7% (-0.5) |
| RN+SLIP, 0.75% | 91% (88 / 95) | 73 | 100% | 5.5% | +4.9% (-0.55) |
| COMBO, 1.5% | 43% (53 / 30) | 6 | 14% | 9.9% | +3.9% (-0.3) |
| TL, 1% | 50% (69 / 21) | 29 | 70% | 2.5% | +0.9% (-0.5); -0.3% from 2016 |

- **Value per attempt** = what the funded year pays, minus the fee (plus its refund when it paid),
  in % of the account, averaged over every start.
- **ONE_STEP, no time limit:**
  - RN at 1%: 74% pass, 13 months, +5.3%.
  - RN at 0.5%: 100%, 30 months, +3.4%.
  - RN+SLIP at 0.5%: 65% (46 / 88), 46 months, +2.0%.
- **With 30 days a phase, nothing works:**
  - no strategy passes more than 7.4% of the time, and every one loses its fee;
  - RN at 1.5% passes 0.0%;
  - these edges earn about 7-11% a year, so a month cannot reach +10%.
- **THE DECISION (fixed before): RN at 1.5% a trade in a TWO_STEP challenge with no time limit:**
  - +11.1% of the account per attempt;
  - above zero, and above its placebo, in both halves.
  - With the measured slip, the best is RN+SLIP at 1%: +5.7%, 72% pass, a median of 39 months.
- **The example, chosen by date: Monday 6 Jan 2020, $100,000, 1.5% = $1,500 a trade:**
  - phase 1 passed on 22 Jul 2020, after 59 trades (76% won);
  - phase 2 passed on 24 Feb 2021, after 80 more;
  - the funded year paid $9,830;
  - the balance never went below $99,669.
  - With the slip, at 1%: phase 1 on 26 May 2021, phase 2 on 27 Oct 2023, then $12,724.
- **The catches:**
  - It is one history replayed from 955 overlapping starts, not 955 independent tries. "100%"
    means it never failed here, not that it cannot.
  - The fills decide it: the measured slip halves the value per attempt and triples the time.
  - The edge must keep working. It held 19 of 19 years before 2024 (see "ROUND NUMBERS ON
    1-MINUTE GOLD, THE OLD YEARS").
  - A firm's news rule (no trade opened or closed within 2 minutes of a high-impact release) blocks
    about 5% of these trades, at about their average R: it costs nothing.

## NEWS AND THE MARKETS, NEWS AND OUR STRATEGIES (2026-11-30) — news moves FX, gold, silver, the Nasdaq and BTC 2-5x normal, and the surprise says which way; but it is over in five minutes, and no news rule helps our strategies

The user: "how well the correlation of news has been on different strategies and commodities and
news severity and whats our best dynamic strategy is so far". `experiments/news_effects.py`. The
rules and pass/fail were committed before any measurement (9be8df3). One change after the first
run, on coverage alone, named in 7c9ae4b: a "quiet" comparison day had counted LOW releases too,
which left no quiet day at 8:30 New York (CPI, payrolls, retail sales, PPI). Quiet now means no
medium-or-higher release within 2 hours, the floor the alerts already use for news. The first
run's tables are kept in results/news_effects/first_run/; its trading verdict was the same (0 of
294 cells).

- **The data:**
  - 27 markets on 5m candles: gold, 14 commodities, 10 currency pairs, BTC and the Nasdaq.
  - The main test is 2019-01 to 2025-04, every currency and level in Forex Factory's archive;
    train before Mar 2022, forward after.
  - Two checks: the official US releases 2022-26 (past the archive's end), and gold 2007-18.
- **The normal a move is measured against:** the median move at the same LOCAL clock time on the
  quiet days of the 90 before (8:30 New York is 12:30 UTC in summer, 13:30 in winter). A placebo
  (one quiet day against the others) shows what chance gives: 18-25% of moves over twice normal.

**A. HOW BIG: 15 minutes after a release, the median move in multiples of normal (1.0 = no effect)**

| market | critical | high | medium | low |
|---|---|---|---|---|
| EURUSD / GBPUSD / USDJPY | 3.8 / 3.9 / 3.9 | 2.0 / 1.7 / 2.2 | 1.2 / 1.3 / 1.3 | 1.1 |
| AUDUSD / NZDUSD / USDCHF / USDCAD | 3.9 / 4.6 / 3.7 / 3.1 | 1.9 / 2.0 / 1.8 / 1.5 | 1.1-1.35 | 1.1 |
| Nasdaq 100 | 3.1 | 1.6 | 1.2 | 1.1 |
| gold / silver | 2.9 / 2.7 | 1.7 / 1.6 | 1.2 / 1.2 | 1.1 / 1.15 |
| BTC | 2.3 | 1.5 | 1.45 | 1.3 |
| copper / platinum / palladium | 2.2 / 1.8 / 1.4 | 1.3 / 1.4 / 1.2 | 1.0-1.2 | 1.1 |
| WTI / Brent / gasoil | 1.5 / 1.4 / 1.3 | 1.1 | 1.05-1.1 | 1.1 |
| natural gas, cocoa, coffee, sugar, cotton, soybeans, orange juice | 0.95-1.5 | 0.9-1.1 | 0.9-1.1 | 1.0-1.1 |

- **Critical releases move 60-74% of the time over twice normal** on FX, gold, silver and the
  Nasdaq, against 18-25% for the placebo.
- **The same on the official releases 2022-26** (critical: EURUSD 4.9, USDJPY 4.6, BTC 3.3, the
  Nasdaq 3.1, gold 3.0, silver 2.7, WTI 1.4) **and on gold 2007-18** (critical 3.0, high 1.5).
- **Commodities move on their OWN reports, not on the macro calendar:**
  - after the weekly crude inventories: WTI 2.1x normal at 5 minutes (1.9 at 15), Brent 2.3,
    gasoil 2.1;
  - after the gas storage report: natural gas 4.6x at 5 minutes (3.0 at 15);
  - gold around the crude report, the control: 1.15.
- **Which country's news moves what** (high + critical, 15 minutes):
  - US news: gold 2.1, the Nasdaq 2.0, silver 1.9, BTC 1.8, copper 1.6, oil 1.2.
  - China's moves copper 1.4 and the Nasdaq 1.35.
  - Canada's 1.4-1.7 is mostly the US release in the same minute.
  - The others 0.85-1.4.

**B. WHICH WAY: does the surprise (actual vs forecast) say where the market goes?** The surprise is
signed for the market: positive = the market moves the way the surprise says for its currency (a
strong US number: the dollar UP, gold, silver, the Nasdaq and BTC DOWN). Rank correlation with the
15-minute move (train / forward), and how often a big surprise (|z| >= 1) moved its way:

| market | high releases | critical releases |
|---|---|---|
| gold | 0.50 (0.45 / 0.55), 81% | 0.33 (0.19 / 0.47), 62% |
| silver / platinum | 0.43, 74% / 0.38, 79% | 0.31 / 0.36 |
| USDJPY / EURUSD / USDCHF / NZDUSD | 0.49 / 0.47 / 0.48 / 0.48, 74-80% | 0.33-0.37 |
| GBPUSD / AUDUSD / USDCAD, the crosses | 0.30-0.44 | 0.32-0.43 |
| the Nasdaq (from 2021-12) | 0.19 | 0.43, 78% |
| BTC | 0.10 | 0.26, 68% |
| copper | 0.17 (0.00 / 0.28: not consistent) | 0.14 (-0.12 / 0.37) |
| oil, gas, softs | -0.07 to +0.07 | -0.05 to +0.14 |

- Both halves agree for gold, silver, the FX pairs (p = 0.0005 each).
- Gold 2007-18 is weaker: 0.13 (high), 0.20 (critical), 55-58% its way.

**C. CAN IT BE TRADED? No. The move is over in five minutes.**
- **The two rules:** follow the surprise (|z| >= 1) or follow the first five minutes' move
  (>= 0.05 DATR). In at five minutes after the release. Out after an hour, or a 0.15 / 0.30 DATR
  bracket for 4 hours. Twice the usual cost.
- **0 of 324 cells pass** (market x rule x level x exit), 0 of 288 on the official releases, 0 of 12
  on gold 2007-18.
- **Pooled over every market, before costs:** following the move earns 0.000 DATR in the next hour,
  following the surprise +0.002. After costs both are -0.08.
- **Near misses:** 5 of 324 cells were positive in both halves, 2 of them above their placebo, and
  none survived removing its best 5 trades.

**HOW FAST IT IS PRICED IN** (added 30 Nov 2026, the user: "or are you saying the news at the
time we receive it, is already factored in the price?"). Gold on 1-minute candles around every high
and critical US release 2007-2025, `news_effects.speed_table()` / `release_spreads()`, descriptive:
- **Distance from the last price before a critical release** (daily ranges; $ at a $40 range):
  - 0.12 after 1 minute ($4.84);
  - 0.17 after 5; 0.23 after 15; 0.30 after 60.
  - High releases: 0.06 / 0.09 / 0.13 / 0.20.
- **What comes after the first minute, in the first minute's direction:** +0.006 to +0.008 daily
  ranges ($0.23-0.33; se 0.005-0.011), indistinguishable from nothing.
- **After a big surprise (|z| >= 1):** minutes 1-15 add +0.02 in the surprise's direction (high
  releases: se 0.007), about $0.8-1.0 at a $40 range.
- **The spread then** (Dukascopy's ticks, 131 releases 2024-26, medians):
  - $0.55 before;
  - $1.31 in the first 10 seconds, $0.89 in the first minute, $0.67 in minutes 1-5;
  - the widest tick in the first minute, $4.38.
- **So by the time an alert can be acted on, the news is in the price.** What still follows the
  first minute is about the size of the spread at that moment.

**D. OUR STRATEGIES AROUND NEWS (their saved trades, 2007 to 2025-04)**
- **The gold round-number run past, by the news in the hour BEFORE entry:**
  - none: +0.085R (1,148 trades);
  - low: -0.04 (125); medium: +0.06 (94);
  - high: +0.21 (141); critical: +0.07 (108).
  - Its placebo (the same trade at made-up levels) is lower at every level.
- **Open DURING a medium-or-higher release:** -0.17 to -0.52R a trade, but the made-up levels do
  the same (-0.23 to -0.36). And "during" is partly decided by the result: this trade's losers last
  longer, so they meet more news. Only the placebo comparison is fair.
- **The filters, judged by the rule fixed in advance** (better in both halves than all trades, by
  more than the same filter does to the placebo):
  - 6 of 42 strategy x filter cells pass, where chance gives about 6.
  - The 4h early break (1h closes) after high news in the hour before: +0.16 / +0.21R on 64 / 54
    trades, against +0.11 / +0.04 for all. But its 5m version, the alerts' own, goes the other way.
- **Checked afterwards, with only what is KNOWN AT ENTRY** (a high or critical release from 30
  minutes before to 60 after the entry; scheduled, so known):
  - skipping it changes the gold round-number trade by -0.005 / -0.003R a trade, and the made-up
    levels by -0.007 / -0.002;
  - it changes the 4h early break by +0.004 / -0.028R.
  - News makes no difference to these strategies on average.

**E. THE BEST DYNAMIC STRATEGY: nothing dynamic passed.**
- Neither a news trade (C) nor a news filter (D) passed.
- The best strategy stays the static one: going with a touched gold round number (above), then
  the 4h early break.
- What news is good for here:
  - knowing WHEN the market will move hard (A);
  - which way the first minutes go once the number is out (B);
  - which markets do not care (oil, gas and softs, except for their own reports).

## ROUND NUMBERS, THE REAL FILLS (2026-11-23) — on Dukascopy's ticks the run past survives its real fills; round numbers do not fill worse

The user: "yes start option 2". Dukascopy's ticks (bid and ask) for every hour a 2024-26 touch of
the run-past trade needs, round and made-up: 1,267 hours, 324 MB in data/xauusd_ticks/.
`experiments/round_numbers_ticks.py`. The rules and the decision were committed (b7ce0ec, ba2e079)
before any tick was measured.

- **What was measured, per touch:**
  - The trigger as MT5 makes it: a sell stop on the first bid at or below the level, a buy stop on
    the first ask at or above it.
  - The slip: how much worse that tick is than the price the 1m study filled at.
  - Dukascopy's spread at that tick.
- **Coverage:** 1,194 of 1,226 touches measured (293 of 304 round). Left out:
  - 26 buy stops whose ask was already at the level 2 minutes before the candle;
  - 6 made-up touches in hours whose ticks missed one minute's candle high or low (1,262 of the
    1,267 hours are whole).

| 2024-26, target 0.15 DATR past, stop 0.3 back (293 / 901 trades) | round R | made-up R | round − made-up |
|---|---|---|---|
| flat $0.20 (the 1m study, the same trades) | +0.076 | −0.007 | +0.084 (se 0.045) |
| a $0.20 spread + the measured slip | **+0.063** | −0.021 | +0.084 |
| Dukascopy's own spread + the slip | **+0.030** | −0.059 | +0.088 |
| the same, 1 second after the trigger ($0.20 / Dukascopy) | +0.066 / +0.033 | | |

- **The verdict fixed before the run: it SURVIVES THE FILLS, and it SURVIVES ON DUKASCOPY'S OWN
  PRICES.**
- **Round numbers do not fill worse.**
  - The slip averages $0.29 at round and at made-up levels alike.
  - Most jumps past the level are small: median $0.065 round, $0.08 made-up.
  - The average comes from a tail: 1 slip in 10 is over $0.50, 1 in 17 over $1.
  - At the median risk of $17, $0.29 is 0.014R.
- **Dukascopy's spread is wide.**
  - $0.61 at the trigger (median), $0.59 in the 2 minutes before: three times the $0.20 the
    studies assumed.
  - It costs 0.045R a trade. Exness's gold spread is usually narrower; check your own.
- **A buy stop often goes off before the bid gets there.** 44% of the round-number buy stops
  triggered on the ask before the bid's touch candle.
- **The $1,000 levels (3,000, 4,000) slip most:** $0.62 on average (35 trades). After costs they
  lose (−0.10R).
- **2024-26 has room that the old years lacked.**
  - Its margin is $1.37 a trade beyond the $0.20 (median risk $16), because gold's daily range was
    $50-80.
  - The measured costs took $0.29 (the slip) plus $0.41 (Dukascopy's extra spread).
  - In the old years (margin $0.41, median risk $5.6) the same costs would have erased it. Whether
    they would have is option 3: ticks for 2006-24, about 10 h of download at one hour at a time.
- **The example: the 23 Oct 2026 touch of 4,000, on ticks.**
  - At 01:55:47.014 the bid was 4,000.035. The next tick, a tenth of a second later, was 3,999.765:
    the sell stop filled 23.5 cents past 4,000, with the spread at $0.54.
  - A second later the bid was back at 3,999.905.
  - The target was still reached: +0.48R after a $0.20 spread, +0.47R on Dukascopy's.
- **Limits:**
  - These are Dukascopy's quotes, not your broker's.
  - A buy stop also fires when only the ask reaches the number; those trades are not in this set.
  - The exit's own slippage is not measured (a stop-loss is a stop order too).

## ROUND NUMBERS ON 1-MINUTE GOLD, THE OLD YEARS (2026-11-23) — out of sample, 2006–2024: it holds in every year; a real but thin edge

The user: "yes run it on the older 1m data". The run-past trade of the next section, unchanged, on
Dukascopy's 1-minute gold from Jan 2006 to Jun 2024. `experiments/round_numbers_1m.py`
(`python -m experiments.round_numbers_1m old`).

- **Fixed before the run, and committed (4fd3a1b) before any trade was run on those years:**
  - Which years, from the data alone:
    - a year's median week must hold at least 90% of a 2025 week's candles;
    - at least 99% of its hours must agree with Dukascopy's hourly file;
    - it may have at most 10 one-minute spikes.
    - 2003-2005 fail (48 / 60 / 80% of a week's candles). Every year from 2006 passes.
  - The trade, levels, made-up levels, $0.20 cost and five readings exactly as in 09a6353.
  - Six pass/fail tests, listed below.
- **What "out of sample" means here:**
  - Jan 2006 – Jul 2021 had never been measured finer than hourly. Aug 2021 – Jun 2024 is where
    the run past was first seen, on 5m candles.
  - The trade's profit on 1-minute candles had been measured on none of these years.
  - The hourly study had hinted at the direction on all of them: round ahead of made-up, 33% vs
    29% wins. But there the fill candle decided most trades.
  - **The never-seen stretch alone, Jan 2006 – Jul 2021, passes too:**
    - 74.9% won vs 67.4% (1,262 / 4,363 trades), +0.11R over made-up (se 0.021);
    - round ahead of made-up in 16 of 16 years, and in profit in all 16;
    - +0.08R a trade after costs (+0.06 in the worst reading).
  - Aug 2021 – Jun 2024 alone: +0.09R over made-up (se 0.042); +0.08R after costs (+0.02 worst).
- **The candles are in data/xauusd_1m_old, not data/xauusd_1m.** Two other studies load gold there
  from May 2024, so May–Jun 2024 in that folder would have changed their results.

| target 0.15 DATR past, stop 0.3 back, 2006 – Jun 2024 | round | made-up |
|---|---|---|
| won (trades) | **74.7% (1,543)** | **67.4% (5,344)** |
| R a trade after the $0.20 cost, candle path / worst reading | **+0.081 / +0.050** | −0.029 / −0.052 |
| round − made-up, R | +0.110 (se 0.019, t 5.8) | |
| years round beats made-up | **19 of 19** | |
| years round makes money after costs, candle path / worst | 19 / 15 of 19 | |
| round − made-up in 2006-09 / 2010-14 / 2015-19 / 2020-24 | +0.15 / +0.09 / +0.11 / +0.11 | |
| round R after costs, the same periods (candle path) | +0.13 / +0.07 / +0.04 / +0.09 | |
| 1:1 (stop 0.15 back): won; R, candle path → worst | 60.0% vs 51.9%; +0.12 → +0.01 | |

- **The six tests fixed before the run: all pass. Verdict: PASS AS A TRADE.**
  1. Pooled round − made-up: +0.110R, t = 5.8 (needs ≥ 2).
  2. Best / worst reading: +0.109 / +0.102 (both > 0).
  3. Round beats made-up in 19 of 19 years (sign test p < 0.001).
  4. Pooled R after costs, worst reading: +0.050 (> 0).
  5. R after costs > 0 in 19 of 19 years (candle path).
  6. Pooled R with the best 1% of trades taken out: +0.076 (> 0).
- **Also:**
  - Both halves: +0.12 / +0.10 (split Feb 2015).
  - Both sides: a sell (falling into the number) +0.12, a buy +0.10.
  - 7 of 8 cells (step × side) beat made-up in both halves; chance is 2. Six of them also make
    money in both.
- **Bigger round numbers show more.** Over made-up: $50 levels +0.06R, $100 +0.15, $500 +0.28 (46
  trades), $1,000 +0.15 (48).
- **Not freshness.** Levels unseen for 90+ days show nothing: +0.01R on 139 trades. Price runs
  through the ordinary, much-traded round number, not the long-awaited one. That is the opposite of
  the idea this research began with.
- **The reading barely matters:** it changes 2% of the trades with the stop 0.3 back, 6% at 1:1.
- **How far past (described, not tested):**
  - Before price comes 0.3 DATR back, it reaches 0.05 / 0.1 / 0.15 / 0.2 / 0.3 DATR past the number
    +2.4 / +5.6 / +7.3 / +9.1 / +9.6 points more often than past a made-up price (se about 1).
  - So a stop within 0.3 DATR beyond a round number is hit about 10 points more often.
- **But the edge is THIN:**
  - The profit is $0.41 an ounce a trade (0.024 DATR) on a median risk of $5.58, on the candle path;
    $0.26 in the worst reading.
  - That much extra slippage or spread per round trip, on top of the $0.20 counted, erases it. The
    break-even total cost is about $0.60 (path) or $0.46 (worst).
  - Retail gold spreads in the 2000s were wider than today's $0.20.
  - A stop order at a round number may fill worse than the number, exactly when price runs through
    it.
  - By year, the margin ranges from $0.05 (2010, 2016) to $1.14 (2023).
- **About 83 round-number trades a year** (1.6 a week).
- **The example, picked by a rule before its result was seen (gold's first touch of $1,000):**
  - 14 Mar 2008, DATR $15.09. The 13:59 high was 999.60.
  - At 14:00 UTC the buy stop at 1,000.00 filled. Target 1,002.26, stop 995.47.
  - At 14:02 price reached 1,003.18: +0.5R, +0.46R after costs, every reading alike.
- **Verdict:**
  - The first round-number idea here to pass a test fixed before the run.
  - With 2024-26 that makes 20 years, with round ahead of made-up in every one.
  - But the edge is about 40 cents an ounce a trade. Before any real money, measure what a stop
    order at a round number actually fills at on a demo account: slippage of that size decides it.

## ROUND NUMBERS ON 1-MINUTE GOLD (2026-11-23) — the run past a round number holds on clean candles and pays a little; a lead, on the years it was found in

The user: "yes run the 1m gold test". That is the run-past trade of the next section, on gold's
1-minute candles from Jul 2024 to Nov 2026, where the candle that fills the order can no longer
decide the result. `experiments/round_numbers_1m.py`.

- **The trade, unchanged:**
  - When price first touches a round number after being 0.5 DATR away, a stop order AT it goes
    with the move.
  - Target 0.15 DATR beyond the number, stop 0.3 (or 0.15) back, out after 24 h.
  - Gold's 50 / 100 / 500 / 1,000 levels; made-up levels 3/8 and 5/8 of a step; $0.20 a round
    trip.
- **The fill candle is read five ways:** break_retest's four fill rules, plus the earlier
  studies' own.
  - Its own path, as MT5's "1 minute OHLC" tester draws it (the headline).
  - Best case and worst case.
  - Certain only, and as before.

| target 0.15 DATR past, stop 0.3 back (round trades) | round win % | made-up win % | round − made-up, R | round R after costs |
|---|---|---|---|---|
| 1m, Jul 2024 – Nov 2026, candle path (304) | **73.4** | **67.2** | +0.09 (se 0.045) | **+0.086** |
| the same, worst case | 73.4 | 66.3 | +0.11 | +0.086 |
| 5m, the same dates, best → worst case (283) | 73.9 → 72.4 | 67.1 → 63.5 | +0.10 → +0.14 | +0.09 → +0.07 |
| 5m, Aug 2021 – Jun 2024, best → worst case (256) | 73.4 → 68.4 | 67.3 → 61.8 | +0.09 → +0.10 | +0.07 → −0.00 |
| 1:1 (stop 0.15 back), 1m, path → worst (304) | 60.2 → 58.2 | 53.5 → 49.8 | +0.14 → +0.17 | +0.18 → +0.14 |
| 1:1, 5m same dates, best → worst (283) | 60.4 → 47.3 | 53.7 → 42.6 | +0.14 → +0.10 | +0.18 → −0.08 |
| gold in euros / in yen, 1m, path | 69.5 / 72.4 | 66.9 / 70.0 | +0.03 / +0.04 (se 0.05) | |
| EUR/USD, 1m, path (384) | 73.4 | 66.1 | +0.11 (se 0.04) | +0.05 |
| BTC / USD/JPY / Nasdaq 100, 1m, path | 67.3 / 68.5 / 66.1 | 66.0 / 65.4 / 68.3 | +0.02 / +0.03 / −0.03 | −0.01 / −0.02 / −0.02 |

- **The reading no longer decides.**
  - On 1m it changes the result of 0% of the round-number trades with the stop 0.3 back (1% of
    the made-up ones), and 2% at 1:1 (4%).
  - On 5m it changes 1-5% and 13%. The 1:1 trade on 5m went from +0.18R to −0.08R between the best
    and the worst reading. "As a trade it does not pay" in the next section was partly the reading.
- **Round beats made-up by about +0.09R in both periods, under every reading.**
  - 1m: 9 of 10 quarters (p 0.01 against coin flips), and both halves (+0.13 / +0.04, split
    4 Sep 2025). Round makes money in 8 of 10 quarters, made-up in 3.
  - The 5m years before: 8-9 of 12 quarters (p 0.07-0.19).
  - Both sides: falling into the number (a sell) +0.11, rising into it (a buy) +0.08.
  - With the best 10 trades taken out: +0.07R (1m, 0.3 back).
  - Cells (step × side) that beat made-up in both halves: 1 of 4 with the stop 0.3 back, 3 of 4
    at 1:1. Chance is 1.
- **The trade makes money on 1m: +0.09R a trade after costs** with the stop 0.3 back, and
  +0.14-0.18R at 1:1.
  - Made-up levels: −0.01R and +0.04R.
  - About 2.5 trades a week.
  - In the years before: +0.07R if the fill candle went along its own path, −0.00R in the worst
    case. 1m candles would settle it.
- **How far past (described, not tested):**
  - Price goes 0.1-0.3 DATR past a touched round number 4-7 points more often than past a made-up
    price, about the same at every distance. For example, 0.3 past before 0.3 back: 55.9% vs 50.6%.
  - The extra run does not stop at 0.15 DATR: no stop within 0.3 DATR beyond a round number is
    safe from it.
- **Not everywhere, and not yet out of sample:**
  - EUR/USD shows it as strongly; BTC, USD/JPY and Nasdaq do not. Pooled over the five markets,
    8 of 22 cells beat made-up in both halves (chance 5.5).
  - Gold in euros and in yen, on the same minutes: +0.03 / +0.04R (se 0.05). On hourly candles the
    7 currencies showed exactly 0.
  - The 1m candles are the same months the idea came from: the 5m candles add up to them exactly.
    This proves the measurement, not the future.
  - A stop order at a round number can fill worse than the number. $1 of slippage on the median
    $15 risk costs 0.07R, most of the edge over made-up levels.
- **The example, 23 Oct 2026 (DATR $76.92):**
  - At 01:55 UTC gold fell through 4,000 and the sell stop filled at 4,000.00. Target 3,988.46
    ($11.54 below), stop 4,023.08 ($23.08 above).
  - The next minutes' lows were 3,992.5, 3,992.6, 3,991.7 and 3,990.9, then 3,986.54 at 02:00:
    the target, +0.5R (+0.49R after costs).
  - The highest price in those minutes was 4,001.5, nowhere near either stop. Every reading gives
    the same trade.
- **Verdict: a lead, the best round-number result so far, not an edge.** To trust it, test gold's
  1m candles before Jul 2024 (Dukascopy has them back to 2003). Before Aug 2021 no round-number
  study has measured finer than hourly; from then on, 1m would settle the reading. Then watch it
  forward.
  - Done the same day (the section above): out of sample 2006-2024 it passed all six tests fixed
    before the run, in 19 of 19 years. It is real, but thin.

## ROUND NUMBERS, MORE WAYS (2026-11-23) — price runs PAST a round number; no bounce on commodities; no breakout filter

The user: "do more analysis and find more creative ways to make it work on different commodities",
and yes to testing gold's pause as a filter on breakout trades. `experiments/round_numbers_more.py`.

- **Markets, hourly Dukascopy candles:**
  - 14 commodities, to Nov 2026: silver, copper, platinum, palladium, WTI, Brent, natural gas,
    gasoil, cocoa, coffee, sugar, cotton, soybeans, orange juice. Their histories start between
    2010 and 2021.
  - Gold priced in 7 other currencies, 2005-2026.
  - The first study's 5m markets.
- **Method, as in the first study:**
  - Round steps are {0.5, 1, 5, 10} x each power of ten the prices span: silver 0.5-10, copper
    0.05-1, WTI 0.5-100.
  - The made-up levels are the same grids moved 3/8 and 5/8 of a step.
  - Everything is scaled by the day's range (DATR).

| win % (trades) | round | made-up |
|---|---|---|
| bounce from 0.15 DATR before, unseen 90+ days: 14 commodities | 43.8 (1,316) | 43.0 |
| the same: gold in 7 other currencies | 42.8 (1,506) | 44.4 |
| the same: gold in dollars | **52.8 (233)** | **39.2** |
| a limit order AT the number, any visit: 14 commodities | 28.7 (10,677) | 30.7 |
| run 0.15 DATR past the number once touched (stop 0.3 back): gold, 5m | **69.8 (547)** | **62.2** |
| the same: BTC + 5 pairs, 5m | 61.1 (3,765) | 57.6 |
| the same: 14 commodities, 1h | 38.6 (10,802) | 36.0 |
| the same: gold in 7 other currencies, 1h | 31.1 (11,660) | 31.1 |
| a fresh (90+ days) round number below price, as a target: 14 commodities | 46.3 | 51.4 |

- **Gold's pause is about DOLLAR round numbers, so it is real.**
  - The same gold moves priced in euros, pounds, yen, Swiss francs, and Australian, Canadian and
    New Zealand dollars show nothing at their round numbers: 42.8% vs 44.4%, -0.04R (se 0.03).
    None of the 7 currencies beats made-up by much.
  - So the method does not manufacture the first study's result: in dollars, +0.27R (se 0.07,
    both halves).
  - The trade still only breaks even: +0.00R after costs, -0.04R without its best 10 trades.
  - None of the first study's 27 bounce settings (margins 0.1-0.2) makes money on gold hourly
    over 20 years.
- **No bounce on commodities.**
  - The prediction fixed before the run fails: at levels unseen 90+ days, 43.8% vs 43.0%, +0.01R
    (se 0.03). Survivors: 11 of 30 cells (chance 7.5).
  - Split after looking: metals and energy lean gold's way, 46.2% vs 42.3% (+0.07R, se 0.04, both
    halves). Softs and gasoil lean the other way, 40.3% vs 43.9%. That is a lead, not a result.
  - Every commodity bounce loses after costs: -0.16R (Brent) to -0.72R (sugar).
- **What replicates everywhere: once price touches a round number, it runs past it.**
  - An order exactly AT the number loses more often than one at a made-up price:
    - commodities 28.7% vs 30.7% (t 3.9, both halves);
    - gold 26.7% vs 30.8% hourly, 26.3% vs 32.7% on 5m;
    - gold in other currencies: no difference (-0.00R, se 0.02).
  - The opposite trade: on the first touch, go with the move for 0.15 DATR past it.
    - Round beats made-up in all 14 commodities (9 in both halves), and in all 7 5m markets (all 7
      in both halves).
    - Gold in other currencies: 3 of 7, none in both halves. That is chance.
  - **As a trade it does not pay.** Gold 5m makes +0.03R a trade after costs (547 trades; +0.02R
    without the best 10). BTC + FX 5m makes -0.13R. Hourly candles cannot judge it: the fill
    candle's stop rule decides most trades.
    - Later the same day, on 1m candles (the section above): the reading of the fill candle had
      cost the 5m trade part of its R. On 1m, gold makes +0.09R a trade under every reading. A
      lead.
  - **Use it for stops, not entries.** A stop just past a round number, within ~0.15 DATR, is hit
    more often than one past an ordinary price. (On 1m the extra run is about the same out to 0.3
    DATR: the section above.)
    - Gold on 23 Oct 2026: it fell to 4,000 at 01:55 and ran on to 3,986.5, $13.50 (0.18 DATR)
      past.
    - It was back above 4,013 by 02:10 and reached 4,028. A buy at 4,000 with a $12 stop was
      stopped first.
- **After a CLOSE through the number, it is a coin flip.**
  - The trade: in at the first hourly close 0.15 DATR through, stop 0.15 back over the level, 1:1.
  - Commodities, unseen 90+ days: 48.0% vs 50.7% (-0.07R, se 0.04). Any visit: the same as
    made-up.
  - Gold closes through within 24 h more often (60.1% vs 55.9%). But the trade after that close
    makes +0.01R.
- **A fresh round number as a target is reached less often.** The first study's finding
  replicates:
  - commodities, a level below unseen 90+ days: 46.3% vs 51.4% (se 2.2, both halves);
  - unseen a year: 48.9% vs 54.7%;
  - a level above: 50.6% vs 53.0%.
  - Gold in other currencies: no consistent sign.
- **No filter for breakouts.**
  - The trades: 2,390 trendline early breaks from the hourly 4h/daily study (2005-26, plus the
    commodities) and the 5m study (2021-26).
  - Each is tagged by whether a level unseen 90+ days lies between its entry and its 2R target.
  - With a round level ahead: -0.01R (238 trades). With a made-up level ahead: +0.07 / +0.15R.
    With nothing ahead: +0.05R. Round minus made-up: -0.12R (se 0.10).
  - Two rules:
    - SKIP those trades: +0.12R better than skipping at made-up levels (se 0.10).
    - Take profit 0.15 DATR before the level: +0.07R (se 0.08).
  - Gold alone has the opposite sign, on 13 trades. Not reliable.
- **By-product: the 4h early break on commodities.**
  - 390 trades: +0.01R after costs, against -0.15R for the same trade at random later times
    (t 2.0).
  - Daily lines: 85 trades, +0.15R (t 1.3).
  - It beats random timing, as on gold and FX, but commodity costs eat it.

## ROUND NUMBERS (2026-11-22) — no edge in general; on gold a fresh round number is where a move pauses, and it is no magnet

The user: gold and BTC "behave interestingly at round number prices, most specially when reaching
them after months or years". The examples were gold's lows of 3,514 and 3,502.7 on 20 Nov 2026
(3,500 last traded Sep 2025) and BTC's 60,000.00 low in Feb 2026. The user saw "bounce opportunity
for some quick returns ... not long hold", with "some margin, like 10/20ish dollars".
`experiments/round_numbers_study.py`.

- **Levels:** gold 50 / 100 / 500 / 1,000; BTC 1,000 / 5,000 / 10,000; FX 0.005 / 0.01 / 0.05 /
  0.10 (JPY pairs 0.5 / 1 / 5 / 10).
- **The null:** the same grids moved 3/8 and 5/8 of a step (3,500 -> 3,462.5 / 3,537.5), measured
  the same way.
- **Scale:** everything is in the day's range (DATR). That is ~$110 on gold in Nov 2026, so the
  user's $10-20 is ~0.1-0.2 DATR.
- **The quick bounce trade, fixed before the run:** when price first comes within 0.15 DATR of a
  level it had left, trade the bounce from there. Stop 0.15 DATR beyond the level, target 0.3 DATR,
  out within 24 h. After each market's costs.
- **Data:** 5m candles 2021-08 to 2026-11-11 (gold, BTC, 5 pairs); hourly 2005-2026 (gold, BTC,
  10 pairs).

At 1:1, a coin flip wins half of these trades.

| the quick bounce: win % (trades) | 5m round | 5m made-up | 1h round | 1h made-up |
|---|---|---|---|---|
| falling into it (a buy), any visit | 49.9 (3,050) | 49.5 | 47.1 (16,554) | 48.2 |
| falling into it, unseen 90+ days | 48.0 (123) | 48.0 | 44.8 (1,325) | 45.3 |
| rising into it (a sell), any visit | 48.0 (2,863) | 49.4 | 48.1 (16,049) | 48.0 |
| rising into it, unseen 90+ days | 46.0 (265) | 43.3 | 45.7 (1,496) | 43.8 |
| **gold only, unseen 90+ days** | **57.1 (70)** | **36.9** | **50.5 (190)** | **38.8** |

- **In general, no.**
  - Across 12 markets a round number does no better than a made-up price: fresh or not, falling
    or rising.
  - Cells (market x step x side) where round beats made-up in both halves: 20 of 66 hourly
    (chance 16.5), 1 of 7 on 5m (chance 1.8).
  - Every pooled row loses after costs (-0.04 to -0.22R a trade).
  - BTC unseen 90+ days: 43.3% vs 42.6%. FX big figures: no better (EURUSD 0.01: 37% vs 45%).
- **Gold is the exception, and only relative to non-round prices.**
  - At a gold round number unseen for 90+ days, the quick counter-trade wins 50-57%, against
    37-39% at made-up prices. The move runs on through non-round prices and pauses at round ones.
  - That is +0.24R a trade better over 20 years (t 3.0, both halves; 2005-2020 alone +0.16, t 1.5).
    On 2021-26 5m it is +0.41R better (t 3.1).
  - It shows in the 50s and 100s as much as the 500s and 1,000s.
  - **But the round-number trade itself only breaks even after costs.** It makes -0.04R over 20
    years. On 2021-26 it makes +0.12R, and -0.02R once its best 10 trades are removed.
  - The falling side, the user's case now: 56 trades in 20 years, 50% won, -0.05R.
- **The margin is real: never place the order at the exact number.**
  - On gold, an order AT the round number does worse than at a made-up price. The move that
    reaches it is the one that goes through.
  - Selling into fresh highs, all stops and targets pooled, 5m: 22% won at the level vs 28% made-up.
    With the order 0.15 DATR before the level: 54% vs 36%.
  - Over 20 years the same comparison is 23% vs 26% at the level, and 49% vs 40% at 0.15 before.
  - So 0.15-0.2 DATR (~$16-22 on gold now) is the margin.
- **As a take-profit, a fresh round number is hit LESS often, not more.**
  - The test: the next level 0.3-1 DATR away, raced against the same distance the other way, every
    hour.
  - A round number above price, unseen for a year, is reached first 47.6% of the time. A made-up
    level the same distance away: 55.0% (20 years, 12 markets, se 1.9, both halves).
  - Unseen 90 days: 48.1% vs 53.7% (se 1.4). Below price, unseen a year: 47.1% vs 52.4%.
  - Gold above, unseen a year: 49.8% vs 62.1%.
  - Price tends to stop short of a number it has not seen in months. Put the target in front of it:
    0.15 DATR before closes a third to half of the gap.
- **Swings do not end AT round numbers.**
  - Hourly, 3.3M swing-end x grid checks: within 0.15 DATR of a round number 2.23% of the time,
    vs 2.29% at made-up prices.
  - For new 90-day extremes: 2.36% vs 2.30%.
  - Gold's new 90-day swings: 4.9% vs 4.3% (se 0.6), not significant.
- **The user's two days.**
  - Gold, 20 Nov 2026, hourly, DATR $93: buy 3,514.0 at 18:00, stop 3,486, target 3,542. The target
    was hit at 21:00: +1R. The same trade at the made-up 3,562.5 and 3,537.5 lost earlier that day.
  - BTC 60,000 on 6 Feb 2026 also won, in 20 minutes.
  - That is what the user saw. Over 20 years the same setup wins about half the time.

## DAILY AND WEEKLY TRENDLINES (2026-11-22) — no; but the 4h early break holds over 20 years

The user: "what daily or weekly timeframes?", then "do btc as well". `experiments/htf_break_study.py`:
the early-break study's lines, signals and trade (strict lines; EARLY = the first close of a finer
candle beyond a live line, LATE = the line's own candle closing beyond it; stop half the line's ATR
back through the line, 2R, at most 10 line candles), on gold + 11 currency pairs 2005-2026
(Dukascopy hourly) and BTC 2017-2026. Daily lines broken on a 1h close, weekly lines on a 4h
close, and 4h lines on a 1h close for comparison. An open beyond the stop fills at the open; swap
nights counted. After costs:

| line tf, signal | breaks | a year (12 markets) | R a trade | random later entry | 1st half | 2nd half | best 20 removed |
|---|---|---|---|---|---|---|---|
| **4h early** | **790** | 36 | **+0.10** (t 2.0) | -0.10 | +0.13 | +0.08 | +0.05 |
| 4h late | 1,002 | 46 | -0.03 | -0.08 | -0.03 | -0.02 | -0.07 |
| 1D early | 229 | 10 | +0.03 | -0.08 | +0.23 | **-0.19** | -0.16 |
| 1D late | 223 | 10 | +0.16 | -0.15 | +0.33 | -0.02 | -0.02 |
| 1W early | 23 | 1 | -0.04 | -0.12 | | | |
| 1W late | 22 | 1 | +0.24 | -0.17 | | | |

- **Daily lines stopped working**: the early break was +0.33R a trade in 2005-09, +0.09 in 2010-14,
  +0.01 in 2015-19 and -0.19 in 2020-26; 10 of 22 years positive. The daily candle closing through
  (late) earned +0.33R in 2005-15 and -0.02 since.
- **Weekly lines are too rare to judge**: 23 early breaks in 20 years across 12 markets.
- **BTC**: 3 daily and 1 weekly line broken in 9 years. On 4h lines +0.24R on 36 trades, carried
  by a few runs (-0.43R without its best 10).
- **The 4h early break is the most consistent result in the project**: +0.16R before costs, +0.10R
  after; positive in 16 of 22 years and in every 5-year block (+0.28 / +0.02 / +0.08 / +0.09); on
  11 of 12 markets (NZDUSD -0.09; USDCAD, EURJPY, EURGBP only +0.01 to +0.03); +0.04R with costs
  doubled; held ~7 hours, so swap does not matter. Here it is a 1h close; the alerts send the
  earlier 5m close, which made +0.19R on 2021-26. Still small and t 2.0: watch it live first.
- **Waiting for the 4h candle to close through the line loses** (-0.03R): the early close is the
  better entry by 0.13R, the same as in the 2021-26 study.
- **CORRECTION to the early-break study's metronome**: its random entries were drawn 1-30 days
  BEFORE as well as after the break. A long placed before an up-break bets on a rise that had not
  happened yet -- here those make +0.21R on 4h lines, against -0.10R for entries AFTER the break,
  the only fair null. Against the fair null the 4h early break leads by 0.20R (t 3.4); the old
  "only +0.03 over the metronome" was measured against a bar set too high (not re-run).

## BREAK, THEN THE STOP RUN (2026-11-16) — entering at the breakout's stop loses after costs

The user's rule (notebook 25): on 1m a 5m (15m, 1h, 4h) trendline breaks. Do not take the breakout;
take a trade only if price first comes back to the stop that breakout trade would have had, with a
new stop from that entry. `experiments/break_retest.py`: the alerts' early breaks on 1m closes,
strict lines, BTC / Gold / Nasdaq / EURUSD / USDJPY, Jul 2024 - Oct 2026, 2,949 breaks, each
market's costs. The old stop s0 three ways (break candle's extreme, line -0.25 / -0.75 ATR), an
order waiting 6 line candles; new stop 0.5 / 1 / 2 x the old risk, 1-3R; 24 filter combinations.
Placebo = the same order at the same clock time on a random day 1-30 days away. Fill candle read
the way MT5's "1 minute OHLC" tester reads it. No filters, every setting averaged, after costs:

| way in | 5m lines | 15m | 1h | 4h | before costs, 15m+ | vs placebo, before costs |
|---|---|---|---|---|---|---|
| **retest** (the rule: buy at the old stop) | -0.44 | -0.23 | -0.16 | -0.12 | 0.00 to +0.02 | +0.10 to +0.13 |
| reclaim (a 1m close back over it) | -0.28 | -0.10 | -0.04 | +0.02 | +0.11 to +0.13 | +0.13 to +0.17 |
| fade (sell at the old stop) | -0.18 | -0.20 | -0.15 | -0.11 | 0.00 to +0.04 | worse |
| immediate (the breakout trade itself) | -0.29 | -0.22 | +0.07 | +0.01 | -0.02 to +0.20 | +0.17 (1h), +0.14 (4h) |

- **The rule loses after costs everywhere**: every line timeframe, forward in 19 of 20 market x
  timeframe cells. Its best settings on train lose forward (-0.13 to -0.19R, the same as placebo
  picks). With every unclear minute counted its way, it only reaches break-even (-0.04 to +0.03R
  from 15m up). The trendline does make the stop-run entry ~0.1R better than the same order at a
  random time; a limit at the old stop is a coin flip before costs, and the spread decides.
- **Filters**: only the cost cap (skip a trade whose cost is > 10% of its risk) matters: the rule
  goes from -0.36 to -0.05R forward. Structure with / against, London + NY hours and no US news
  within 30 minutes change little.
- **Reclaim** is the better waiting entry (+0.15R over random before costs) and about zero after:
  its best train picks are break-even forward and negative once their best 5 trades are removed.
- **The lead is the breakout itself on 1h lines**: first 1m close through, stop 0.75 ATR(1h) beyond
  the line, 3R: +0.21R after costs on 195 trades, positive on BTC, Gold and Nasdaq, flat on EURUSD
  and USDJPY, +0.30 / +0.36 / -0.03R in 2024 / 2025 / 2026, t 1.55, +0.06R without its best 10
  trades and -0.11R without its best 20. The same "lead, not an edge" as the 4h early break below.
- On 5m lines the stop is one or two 1m candles and the round trip costs 0.3-0.4R a trade.

## EARLY BREAKS OF 1h / 4h TRENDLINES ON 5m (2026-11-12) — the 4h one is a lead, not yet an edge

The user, after USDJPY 4h (11 Nov 2026): by the time a 4h candle closes through a line, is it too
late, and does a 5-minute close through the line work instead? `experiments/early_break_study.py`:
the strict lines the email alerts draw (touch 0.3, wick 0.15, 3 touches), 9 markets, 2021-08 ..
2026-11. `early` = the first 5m close beyond a live line (the "early break" alert); `late` = the
line's own candle closing beyond it. One trade, fixed before the run: stop half an ATR back through
the line, target 2R, at most 10 line candles, after each market's costs. The metronome is the same
trade (direction, stop, target) entered at random times 1-30 days away.

| line tf, signal | breaks | 1 ATR right way first (placebo) | R after costs | metronome | train R | forward R |
|---|---|---|---|---|---|---|
| 1h early | 681 | 0.546 (0.510) | +0.035 | -0.126 | -0.056 | +0.118 |
| 1h late | 700 | 0.524 (0.513) | +0.024 | -0.060 | -0.046 | +0.087 |
| **4h early** | **215** | **0.589 (0.524)** | **+0.194** | +0.052 | +0.068 | +0.315 |
| 4h late | 206 | 0.546 (0.546) | +0.069 | +0.054 | -0.063 | +0.205 |

- **Early beats late.** The 5m close comes a median 45 minutes (1h lines) / 3 hours (4h lines)
  before the line's own candle closes, 0.20 / 0.29 ATR better. The late 4h signal is no better than
  random timing.
- **4h early is the best result here:** positive in 8 of 9 markets, ahead of its metronome in 7, in
  5 of 6 years, still +0.106R with its best 10 trades removed. **But** t 1.9 on R and only 1.2
  against the metronome; the train half is +0.068R, just +0.03 over random entries; about 40 trades
  a year across all nine markets. A lead to track live (the alerts already send it), not an edge.
- An old unfilled gap ahead of the break does not help (race 0.568 with one, 0.612 without).
- USDJPY 10-11 Nov: the alerts never drew the user's yellow 4h line. Its third "touch" (4 Nov high)
  sat 0.18 yen (0.5 ATR) under the line through the 24 Sep and 14 Oct highs; strict asks 0.3 ATR.
  Had it been drawn, the 5m close above came Tue 10 Nov 16:40 UTC at 158.84 (3 h after the CPI),
  the 4h close Wed 04:00 at 158.87, and the high was 159.94 on Wed 17:15: plenty of room left.

## OLD FAIR VALUE GAPS AS MAGNETS (2026-11-12) — no pull, with or without a news catalyst

The idea: a 4h / daily gap left unfilled for weeks gets filled in the end (USDJPY's 2 Sep 2026 gap,
filled 11 Nov after a hot CPI), so hunt them. `experiments/fvg_magnet.py`: 9 markets, 2021-08 ..
2026-11, gaps >= 0.5 ATR. When a gap has stayed unfilled (to its midpoint, the CE) for N days, put a
MIRROR level the same distance away on the other side of price. With no pull, price reaches either
first half the time; that race IS a 1:1 trade toward the gap. Gaps 0.3-3 daily ATRs away:

| gap, unfilled for | gaps | P(gap first vs mirror) | drift placebo | R after costs (1:1) |
|---|---|---|---|---|
| 4h, 7 days | 1,006 | 0.498 | 0.444 | -0.010 |
| 4h, 14 days | 558 | 0.481 | 0.406 | -0.044 |
| daily, 7 days | 349 | 0.475 | 0.416 | -0.064 |
| daily, 14 days | 201 | 0.467 | 0.387 | -0.073 |

- **Gaps are reached first no more often than a made-up level on the other side**, at every age,
  both timeframes, 1:2 / 1:1 / 2:1 targets, both halves; 1 of 9 markets is above 0.5 in both halves
  on 4h (chance ~2). Within 20 days, a gap 1-2 daily ATRs away has its CE reached 60% of the time
  and the mirror 62%.
- **They do beat the drift placebo** (the same race at random nearby times: 0.39-0.44). Gaps sit
  against the local trend, where any race loses; a gap only brings that back to a coin flip. Nothing
  to trade.
- **"Filled to a good extent once reached" is what any band does:** half-way within a day of
  touching it 74% for 4h gaps and 78% for a same-size made-up band (daily: 56.5% vs 56.5%).
- **A catalyst does not change it:** from 15 minutes after a US release (CPI, payrolls, the Fed ...),
  the gap is reached first 0.487 of the time against 0.501 at the same clock time with no release;
  0.489 when the first 15 minutes moved toward the gap, 0.476 when the surprise pointed at it.

## LEVEL BOUNCE ON 1-MINUTE CANDLES (2026-11-11) — the level gives worse entries than random timing

The idea, from the user for an MT5 / Exness scalper: a resting LIMIT order on a level (swing low,
role-reversal high, 50 / 61.8% pullback, S/R zone, trendline, yesterday's low), assuming the bounce,
with a tight stop beyond it and a far target; optionally only WITH the structure (HH+HL) and only
EARLY in it. `experiments/level_bounce.py` / notebook 24: BTC, Gold, Nasdaq 100, EURUSD, USDJPY on
1m, Jul 2024 - Sep 2026, levels from 5m or 15m, Exness-like round-trip costs; 22,400 settings
(7 levels x 5 structure filters x 4 stops x 4 targets x 4 managements x 2 timeframes x 5 markets),
chosen on 2024Q3-2025Q2, judged on 2025Q3-2026Q3. Forward R per trade, every setting pooled:

| | limit at the level | reclaim (through it, closed back) | break (no bounce) | random entry |
|---|---|---|---|---|
| before costs | **-0.04 to -0.14** on all 5 | +0.02 to +0.09 on all 5 | -0.03 to +0.11 | **+0.02 to +0.15** |
| after costs | -0.37 to -1.02 | -0.06 to -0.41 | -0.12 to -0.61 | -0.13 to -0.79 |
| after costs, trades costing > 10% of R skipped | -0.09 to -0.55 | **-0.03 to -0.11** | | -0.04 to -0.08 |

- **The limit order is adversely selected.** It fills most when price goes THROUGH the level;
  random entries on the same side with the same stop, target and management beat it on nearly
  every market and level, in both halves.
- **The obvious levels are the worst.** Exact swing lows/highs and yesterday's high/low do WORSE
  than the same orders 1.5 ATR away on BTC, gold and Nasdaq (better in both halves in 0-10% of
  settings): stops sit there and get run. S/R zones on gold and Nasdaq are the one level that beats
  its fakes (+0.07-0.09R, 72% of settings in both halves) -- still not positive alone.
- **Tight stops cannot pay on 1m:** at 0.15 ATR of the 5m/15m chart costs take ~1.1R a trade
  (0.6R at 0.3, 0.3R at 0.6, 0.2R at 1.2). A 10R target wins 8.6-9.1%: the coin-flip rate, 1 in 11.
  The 1-minute resolution is not the problem: counting every candle that touched both stop and
  target as a win moves the result by under 0.01R.
- **Structure (with / early) moves it by hundredths of an R**; early vs late swap places between
  the halves on BTC and gold.
- **Best on train -> forward:** Gold (5m swing low, late, stop 1.2 ATR, 10R) +0.44 -> +0.53R a trade,
  USDJPY (15m 61.8%, early, 0.6 ATR, 10R, breakeven) +0.49 -> +0.31, BTC +0.40 -> +0.15; Nasdaq and
  EURUSD fail forward. **Delete each pick's best 10 forward trades and all five are negative.** 338
  of 22,400 settings were positive in both halves (80 if the halves were unrelated), nearly all with
  stops >= 0.6 ATR and 5-10R targets: big targets in trending markets, which the random entry also
  collects.

---

## FAIR VALUE GAPS (2026-09-15) — no edge as a veto, at any setting tried

An unmitigated fair value gap behind a trendline break does **not** tell you to skip the trade.
`experiments/fvg_veto_search.py`, 24 gate settings x 6 windows over five months, BTCUSDT 5m, scored
by **R per trade** with the top winner trimmed:

| | observed | expected by chance |
|---|---|---|
| settings clearing all 6 windows | **0** | 0.38  (24 x 0.5^6) |
| settings winning >= 4 of 6 | 4 | **8.2**  (24 x 34.4%) |

Fewer survivors than chance, which is the same shape every other entry family in this document
produced. R per trade is the right score because a veto can only REMOVE trades: removing them at
random lowers total R while leaving the per-trade number alone, so only a per-trade improvement
means the removed trades were worse than the kept ones.

**Both directions were tested**, since they are exact mirrors and guessing would have been a coin
flip: `retrace` (an unfilled bullish gap below blocks a long — price returns to sweep it) and
`barrier` (an unfilled bearish gap above blocks a long — you are buying into a seller's zone).
`barrier` sat at the top of the table at 4 of 6 windows and `retrace` at 3, but 4 of 6 is a 34%
event and 24 settings should produce about eight of them.

**What NOT to conclude from notebook 19.** On its default nine-day window the whole sim takes eight
trades, 4 winners and 4 losers. A three-trade block that happens to be all losers arises by chance
7.1% of the time (C(4,3)/C(8,3)), so the 96-cell grid first run there produced about seven such
cells for free — and those 96 cells are not 96 observations, they all score the SAME eight trades.

**What the gap census DOES say,** and it is structural rather than predictive: on 5m BTC over 40
days there are 1,974 gaps at `min_size_atr=0.25` with ~96 unmitigated at any moment, and the median
gap is filled within **4-6 bars**. A gap of either direction is therefore live on almost every bar,
which is why including the chart's own timeframe turns any gap veto into a constant rather than a
filter — it blocked all 8 trades. Any rule built on FVGs has to start by getting the population
down: `min_size_atr >= 0.5` (above the median) and coarser timeframes only.

## S/R ZONES (2026-09-27) — they mark areas, not levels; tuned for clarity, not edge

`experiments/sr_zone_search.py`: 288 settings (pivot width, cluster %, min touches, break
retirement, anchoring) x 5m / 15m / 1h / 4h x BTCUSDT's 9 standard windows, 2022-2026. Selected
on 2022H1-2024H1, **reported on 2024H2-2026H1**, which the selection never saw.

A **test** is price returning to a live zone after moving at least 1 ATR away; it **holds** if it
closes 1 ATR back on the side it came from before closing 1 ATR through. The hold rate means
nothing alone — any level in a driftless market holds about half the time — so it is read
against two nulls:

| | 5m | 15m | 1h | 4h |
|---|---|---|---|---|
| train -> forward rank correlation | **+0.81** | **+0.66** | +0.02 | +0.16 |
| settings beating **shuffled bars** in every window | **67** of 282 | **22** of 247 | 0 of 138 | 0 of 23 |
| ...expected by chance | 0.55 | 0.48 | 0.27 | 0.04 |
| mean forward edge vs the **same zones moved 1-3 ATR** | **-0.015** | **-0.022** | **-0.012** | -0.009 |

**Against shuffled bars the detector finds something real on 5m and 15m** — far more survivors
than chance and a ranking that holds up out of sample. **Against the shift null it finds nothing:**
a price 1-3 ATR from the zone holds as often as, or slightly more often than, the zone itself. The
likely reading is that real BTC has short-term mean reversion that shuffled bars lack, and any
nearby level captures it. **A zone marks an area where price turns; the exact line carries no
information.** Do not trade the line as a precise level.

**What that did to the tuning.** Ranking every setting on edge picked degenerate ones — 15m's
"best" drew 0.5 lines and went negative forward. So `SR_SENSITIVITY` is a **clarity dial**: each
level is a band of lines on screen (tight 2-4, normal 4-8, loose 8-16 within 20 ATR of price) and
edge only breaks ties inside it. On 1h and 4h the tie-break is noise (rank corr +0.02 / +0.16):
any setting in a band is as good as any other there.

| lines drawn near price | 5m | 15m | 1h | 4h |
|---|---|---|---|---|
| old defaults | 18.3 | 21.1 | 17.2 | 8.3 |
| `normal` | **5.5** | **4.8** | **4.3** | **4.2** |

On notebook 21's chart that is **~52 S/R lines on screen at any moment down to ~7**, with no
measurable change in how often price reacts at them (every forward edge within +-0.03, a hold-rate
standard error being ~0.02).

**Three things measured along the way:**
- **Anchoring** (a zone may not be wider than `cluster_pct`) moves edge by +-0.003 on every
  timeframe — noise. It is a correctness fix at no cost, and every preset uses it.
- **Retiring broken zones costs reaction on 5m and 15m** (forward edge +0.017 with no retirement
  against -0.008 to -0.020 with it on 5m; +0.013 against -0.019 to -0.036 on 15m). Broken levels
  keep acting as levels — role reversal. So the table does not force retirement there; `normal`
  gets its clarity from tighter clusters instead. `SR_BREAK_BARS = 4` forces it, at that measured
  cost. On 1h and 4h it runs the other way (+0.029 and +0.073 at `break_bars = 8`), which is why
  their presets do retire — but those two rankings are noise, so read that as "no harm" at most.
- **The legacy eviction rule was wrong**: it dropped the least-touched zone, so on a trending
  instrument old strong levels held every slot. BTC 4h, 2022-26, ended with 40 live zones a median
  67% from price and 1 within 5%. The corrected engine drops the zone farthest from price.

### Does an OLD level matter more? (2026-09-27) — no, and no less either

`experiments/level_age_study.py` tags every test with the level's age in days and reads each age
bucket against the same shift null. Same yardstick, same train/forward split. Pooled across
timeframes:

| forward edge vs the level moved 1-3 ATR | young (<30 days) | old (>30 days) |
|---|---|---|
| S/R, `normal` presets | +0.002 (n 13,970) | -0.017 (n 1,152, se 0.020) |
| S/R, retirement OFF | +0.002 (n 14,943) | -0.003 (n 3,654, se 0.011) |
| FVG, first return | -0.002 (n 23,655) | +0.037 (n 188, se 0.041) |

Every old-level cell flips sign between train and forward (S/R +0.042 -> -0.017; FVG -0.103 ->
+0.037). **An old level holds exactly as often as a young one, and neither beats a price 1-3 ATR
away** — on 4h that is $2-5k at BTC 86k. Price does come back to old areas; the old LINE is not
what it reacts to. The age limits are therefore a CLARITY choice, never an edge one: keeping old
levels does not hurt reaction and does not help it.

How often price returns to an old gap at all: **94% of first returns into an FVG happen within a
day of its birth**, 1.8% after a week. The S/R zones never reach a year old, even with retirement
off — the 40-zone cap evicts the farthest first.

The limits these replace were never measured: `FVG_MAX_AGE_BARS = 500` was a speed bound on the
mitigation scan, and `ZONE_LOOKBACK = 2000` was a workaround for the legacy eviction bug above.
Both are counted in each layer's OWN bars, so the same number means very different ages:

| | 5m | 15m | 1h | 4h |
|---|---|---|---|---|
| 500 bars | 1.7 d | 5.2 d | 21 d | 83 d |
| 2000 bars | 6.9 d | 21 d | 83 d | 333 d |

The S/R tuning study ran on UNBOUNDED history, so its line counts assume no lookback cut.

---

## EXIT RULES (2026-09-27) — neither beats noise; the strategy they were tried on loses to costs

Two rules, both proposed from ONE trade (notebook 21's #04: 0.1R short of a 3R target, then
stopped out):

- **move the target** (`USE_TP_MOVE`) — after a near miss (the best price got `near` of the way,
  then a close gave `back` of it back) or a long wait (`after_bars`), the target moves to `to` of
  its distance;
- **FVG exit** (`USE_FVG_EXIT`) — a live gap sitting within `near_r` R of the target when the trade
  opens; price filling it closes the trade.

`experiments/exit_rules_search.py`: notebook 21's exact settings over 19 quarters, 2022Q1-2026Q3
(1,194 trades), 26 arms fixed before the run, selected on 2022Q1-2024Q2 and judged on
2024Q3-2026Q3, scored as total R minus the baseline's, per quarter.

| | |
|---|---|
| arms beating the baseline in every quarter | 0 of 26 |
| train -> forward rank correlation of the arms | **-0.50** — the best on train were the worst forward |
| largest quarterly t-statistic, any arm | 1.31, with 26 tried |
| best train arm (near 0.6, back 0.4, to 0.4) | +39.2R train -> **-29.7R forward** |
| arms positive in BOTH halves | 6 of 26 — chance predicts 6.5 |

The arms that do no harm are the gentlest (near 0.9; a gap exited at its far edge), and they are
the ones closest to doing nothing. **Why the idea fails:** the near miss it is built for is real,
but a pullback that goes on to the full target is MORE common. The gentlest version fired 59 times
in 1,194 trades — 23 of those would have stopped out, 35 still reached the full 3R. Aggressive
versions cut far more winners than they rescue.

**The larger finding is the strategy itself.** Notebook 21's settings lose over four and a half
years: 1,194 trades, **-0.157R per trade**, 26.8% win, 17 of 19 quarters negative. The same trades at
ZERO cost make **+0.08R per trade**, so costs (8 bps fee + 1.5 bps slippage per side, against a
median stop 0.94% from entry) take ~0.24R from every trade — three times the gross result. That
+0.08R has not been tested against the `time_entry` metronome, so it is not evidence of an edge
either. The window the notebook shows (+4R on 8 trades) is a good stretch of a losing rule. No exit
rule can repair that; the lever is the entry, or the cost per R.

Both rules stay in the engine, off by default, because they are correct tools and cheap to re-test
on a different entry. Neither should be switched on on this evidence.

### When does it work? Market conditions at entry (2026-09-27) — nothing predicts; stop width sets the cost

`experiments/regime_study.py`: every one of the 1,194 trades, 16 conditions read at its entry bar
(volatility level and rank, a recent vol shock, Kaufman efficiency, 1h choppiness, RSI 5m/1h,
momentum into the break, 1h/4h trend bias and slope, stretch from the entry EMA, range position,
stop width, relative volume, side, trigger timeframe, session), judged train 2022Q1-2024Q2 ->
forward 2024Q3-2026Q3, counting a relationship only if p < 0.05 in BOTH halves with the same sign.

| question | features that hold in both halves | all features together (forward AUC) |
|---|---|---|
| what separates winners from losers | **0 of 15** (chance ~0.02) | **0.48** [0.43, 0.53] |
| when does moving the target help | 0 of 15 | 0.47 [0.40, 0.55] |
| when does the FVG exit help | 0 of 15 | 0.51 [0.45, 0.58] |

The model fits the train half at AUC 0.93-0.99 and is a coin flip forward: it memorised. Session,
trigger timeframe and side move the averages in one half and not the other (Asia vs the rest:
p 0.21 train, 0.33 forward). **Nothing in the market at entry says whether this strategy wins, or
which exit to use** — the same answer the hybrid-strategy search gave on the entry families.

**The trap the first pass fell into.** Scored on R, 11 of 15 features "held" with Spearman up to
0.54. It was costs: 73% of trades lose -1R MINUS costs, and costs are a fixed % of price, so a tight
stop makes the same fee a bigger slice of R; ranking by R ranked the losers by stop width. Scored on
win/loss and on zero-cost R, every one of them vanished. **Never rank trades by R to find
predictors — rank by outcome, and read costs separately.**

**The one lever: stop width in price terms.** Costs take 0.43R from a trade in the quietest third
of markets and 0.10R in the most volatile (Spearman -0.92). Skipping entries whose stop is tighter
than 0.76% of price (the train tercile) leaves the gross result unchanged (+0.006 -> -0.029 train,
+0.180 -> +0.214 forward) and cuts costs from ~0.24R to ~0.14R a trade: net -0.235 -> -0.168R train,
-0.069 -> +0.062R forward, better in **15 of 19 quarters (7 of 9 forward)**. It is cost management,
not an edge — train is still negative — but it is consistent, and it is the only thing here that is.

Also measured: 34% of losers were +1R before they turned, but breakeven at 1R LOSES 24.8R forward
(1.5R: +27.6 train, -12.2 forward). The winners pull back through +1R too.

**Which line timeframes to trade** (`TRADE_TFS`, 2026-09-29, the user's settings: 5m confirmation
on, FVG exit on). Judged per trade, since each arm removes trades:

| trading | trades | R/trade train | R/trade forward | vs all three, per trade |
|---|---|---|---|---|
| 5m + 15m + 1h | 955 | -0.240 | -0.053 | -- |
| 15m + 1h | 515 | -0.255 | +0.009 | -0.015 / +0.061, t 0.17 |
| 1h only | 160 | -0.236 | -0.066 | +0.004 / -0.013, t -0.25 |
| 5m only | 717 | -0.324 | -0.108 | **-0.084 / -0.055, t -3.35** |

5m-line trades on their own are the worst, consistently. Dropping them halves the trade count and
leaves the rest no better or worse per trade. Nothing here turns the strategy positive.

**Four time and stop rules** (2026-09-29, the user's settings then: 15m+1h+4h lines trading, FVG exit
on; 546 trades, -0.111R per trade). The config's example values, one arm each:

| rule | train dR | forward dR | forward quarters beaten | t |
|---|---|---|---|---|
| DECAY: target -2% of its distance every 24h | -3.7 | -0.5 | 2/9 | -0.69 |
| STEP: at 50% of the way stop +50% of risk, at 80% to breakeven | +15.5 | -11.7 | 2/9 | 0.40 |
| TSTOP: after 12h, on a close in profit, stop to breakeven | +5.4 | -31.2 | 3/9 | -1.26 |
| HARD: close 15m-line trades after 48h | +16.6 | -18.8 | 2/9 | -0.15 |

Train -> forward rank correlation -0.40: the ones that helped 2022-24 are the ones that hurt
2024-26. **None beats noise.**

### Other markets (2026-10-01) — one candidate, and it did not replicate

`experiments/instrument_scan.py` / notebook 22: notebook 21's settings as they stood (15m+1h+4h lines
trading, FVG exit on, target decay 5% per 24h), each market with its own costs, 2022Q1-2026Q3.
**Promising** = R per trade > 0 after costs in BOTH halves AND the trendline entries beat a
metronome (an entry every hour on the same side of the 15m EMA, same exits) in both.

| market | trades | R/trade | train | forward | costs/trade | entry vs metronome (train / fwd) |
|---|---|---|---|---|---|---|
| **USDJPY** | 387 | **+0.147** | +0.196 | +0.089 | 0.018 | **+0.157 / +0.247, t 2.82** |
| Gold | 358 | +0.030 | -0.176 | +0.279 | 0.028 | -0.201 / +0.248 |
| EURJPY | 388 | +0.051 | +0.250 | -0.132 | 0.032 | +0.100 / -0.074 |
| GBPUSD | 402 | -0.010 | -0.047 | +0.033 | 0.029 | +0.060 / +0.072 |
| EURUSD | 401 | -0.014 | -0.148 | +0.145 | 0.026 | -0.162 / +0.150 |
| GBPJPY | 428 | -0.058 | -0.001 | -0.120 | 0.033 | -0.060 / -0.029 |
| WTI oil | 414 | -0.102 | -0.141 | -0.051 | 0.029 | -0.036 / +0.105 |
| BTC | 567 | -0.148 | -0.253 | -0.038 | 0.201 | +0.065 / +0.270 |

USDJPY passed, survived double the spread and a 4-hourly metronome, made money on both sides, and its
entries beat the null in 15 of 19 quarters. **But it did not replicate:** EURJPY and GBPJPY -- added
afterwards to test exactly that -- fail, EURJPY flipping from +0.250 to -0.132. With four coin flips
per market, ~0.5 of 8 markets pass by luck alone; one did. 2022 also supplied 32R of USDJPY's 57R.
Read USDJPY as a lead to watch forward, not a result.

Two things that generalise: **costs are a BTC problem** -- 0.20R a trade there against 0.02-0.03R on
gold and FX, where the stops are wide against the spread; and **a trending market flatters any entry**
-- on gold the hourly metronome made +0.046R a trade, MORE than the trendline entries (+0.030R).

### New York open reversion ("fair pricing theory") on Nasdaq 100 (2026-10-13) — no edge, and no bias

From a 2026 podcast with a prop-firm trader, JJ Simon (summary in docs/SESSION_NOTES.md). He trades
NQ futures on the 1-minute chart and says the edge per trade is "slight".
`experiments/nq_open_reversion.py` tests the rule as he states it:
- fair price = the 9:30 ET open; entries only 9:30–11:00, back TOWARD fair price;
- on a candle close: a displacement (bigger body than the opposite-coloured candle before it,
  closing beyond its wick) or a break of structure (a close beyond the latest swing);
- at least 80% of the target left to fair price;
- static 25 / 38 points (his evaluation setting, 2026 points, scaled to each day's price);
- one position at a time; three losses in a row ends the session; NQ futures costs 0.725 points.

Data: Dukascopy NAS100 1m, 1,243 days, 2022Q1–2026Q3.

| arm | trades | win % | R gross | R net | train | forward | quarters + |
|---|---|---|---|---|---|---|---|
| his rules (either entry) | 5,115 | 38.5 | -0.029 | **-0.080** (t -4.7) | -0.060 | -0.104 | 2/19 |
| break of structure only | 3,406 | 39.1 | -0.015 | -0.066 | -0.064 | -0.069 | 2/19 |
| displacement only | 4,004 | 38.7 | -0.025 | -0.075 | -0.060 | -0.092 | 3/19 |
| target = fair price itself | 3,586 | 21.3 | -0.050 | -0.100 | -0.023 | -0.189 | 6/19 |
| without the 3-loss stop | 6,438 | 38.8 | -0.022 | -0.073 | -0.060 | -0.089 | 1/19 |
| metronome TOWARD the open (every 5 min) | 7,510 | 38.5 | -0.030 | -0.080 | -0.073 | -0.088 | 3/19 |
| metronome AWAY from the open | 8,340 | 40.6 | +0.023 | -0.027 | -0.060 | +0.009 | 8/19 |

- **There is no reversion bias to capture.** Trading toward the open every 5 minutes does WORSE
  than trading away from it, in both halves. If anything the first 90 minutes drift away from the
  open.
- **His entries add nothing.** They score the same as the toward-metronome (+0.013 train,
  -0.015 forward). The win rate is 38.5% where 40.8% is needed after costs.
- **Negative every year 2022–2026**, both price-scaled and at his literal fixed 25/38 points.
- **Not tested:**
  - the opening continuation trade;
  - his discretion (moving fair price, "wick rejection" entries).
  - His A+ setup is tested below.
- The away-metronome's +0.009 forward is not a finding. It was a null, t 0.45, and negative in
  train.
- **What this does NOT say:** whether the method pays on prop firms. With many accounts and losses
  capped at evaluation fees, a firm's payout rules can turn a small negative edge per trade into
  payouts. That is a bet on the firm's rules, not on the market. These trades carry no edge of
  their own.

### A news blackout on the trendline strategy (2026-10-14) — too rare to matter

`NEWS_BLACKOUT` in `notebooks/strategies/tl_break_confirm.py` means no new trade from 30 minutes
before to 30 minutes after a USD critical release: CPI, payrolls, the Fed, PCE, PPI, retail sales,
GDP. Those are the releases the calendar covers in every quarter. One arm, fixed before the run,
judged by `experiments/evaluate.py` over 19 quarters on BTC 5m.

| | trades | R / trade | train dR/trade | fwd dR/trade | t/trade |
|---|---|---|---|---|---|
| strategy as set | 1,194 | -0.157 | | | |
| news blackout 30/30 | 1,183 (-11) | | +0.023 | -0.007 | 0.93 |

- **It touches 11 trades in four and a half years.** Critical US news falls inside this strategy's
  entries too rarely to change anything.
- The train gain (+15.1R over 9 quarters) does not carry forward (-3.6R). Per trade it is t 0.93.
- It stays OFF. It is not harmful, just unmeasurable. A wider window or more currencies would be a
  new arm with its own chance baseline, not a re-run of this one.

### His "A+" setup: the expected-news reversion (2026-10-13) — negative even before costs

His favourite trade, the one he risks most on. On 8:30 a.m. New York "red folder" days (CPI,
PPI …) the news is "priced in", so the huge candle off the release is "unfair" and price returns
to where it stood before the news. `experiments/nq_news_reversion.py`:
- **News days** come from the new economic calendar (`quant.news`, docs/NEWS.md): days with a US
  high/critical release at 8:30, about 100 a year.
- **Fair price** is the 8:29 close.
- **Entries** use his displacement / break-of-structure rules toward it, on candles from 8:31 to
  10:59.
- **Everything else** is the open test's: price-scaled 25/38, 3 losses end the day, NQ costs.

**With the complete calendar** (every red-folder release, Nov 2021 – Apr 2025: 302 news days):

| arm | trades | R gross | R net | train | forward |
|---|---|---|---|---|---|
| his rules, every 8:30 red day | 1,723 | -0.035 | **-0.091** (t -3.1) | -0.103 | -0.054 |
| CPI / PPI / payrolls days only | 738 | -0.027 | -0.083 | -0.096 | -0.046 |
| entering only from 9:30 | 1,490 | -0.009 | -0.065 | -0.070 | -0.050 |
| small surprises only (\|z\| < 1.5, "priced in") | 1,554 | -0.027 | -0.082 | -0.094 | -0.051 |
| big surprises only ("outsiders") | 161 | -0.155 | -0.216 | -0.217 | -0.204 |
| metronome TOWARD the pre-news price | 2,245 | -0.018 | -0.073 | -0.082 | -0.048 |
| metronome AWAY from it | 2,370 | +0.024 | -0.033 | -0.024 | -0.066 |
| his rules on QUIET days (no US high news) | 1,518 | -0.013 | -0.072 | -0.066 | -0.103 |

**Over the whole span** (2022Q1 – 2026Q3, 309 news days). This uses the releases the official sources
cover throughout: FRED's CPI, PPI, payrolls, retail sales, PCE and GDP, plus the Fed's own
decisions. Both halves use one definition.

| arm | trades | R gross | R net | train | forward | quarters + |
|---|---|---|---|---|---|---|
| his rules, official 8:30 days | 1,814 | -0.018 | **-0.069** (t -2.4) | -0.099 | -0.029 | 7/19 |
| CPI / PPI / payrolls days only | 1,015 | -0.017 | -0.067 | -0.096 | -0.033 | 6/19 |
| metronome TOWARD the pre-news price | 2,389 | +0.013 | -0.038 | -0.082 | +0.014 | 7/19 |
| metronome AWAY from it | 2,345 | -0.010 | -0.062 | -0.042 | -0.091 | 7/19 |
| big surprises only (to Apr 2025) | 136 | -0.129 | -0.191 | -0.190 | -0.204 | 2/9 |

- **It loses, and before costs too.** -0.035R gross means the reversion is not there to be paid
  for.
- **News days are no better than quiet days** with the complete calendar (-0.091 vs -0.072). The
  8:29 price is not special on news days. (The whole-span quiet days, -0.100, include lesser red
  releases the later period cannot see, so they are not a clean comparison.)
- **His entries add nothing**: against the metronome they are -0.020 train and -0.006 forward on
  the complete calendar, and -0.017 / -0.043 over the whole span.
- **Toward vs away flips between halves**: away is better in train, toward in forward. So there is
  no consistent bias.
- **His one checkable claim holds in direction**: "outsiders" (a surprise of 1.5 times the
  release's usual size or more, judged only from earlier releases) are much worse. But that is 28
  days, and avoiding them still leaves -0.082R.
 Stop moves in particular convert more of the trades that would have
reached 3R into breakeven exits than they rescue from the stop -- the breakeven-at-1R result again.

---

## The one-paragraph answer

**No entry rule tested in this project has a validated edge.** Nine entry families, both directions,
eight level types, four interaction types, six timeframes, two instruments, 150 management
combinations and ten regime conditioners — the search kept producing *fewer* survivors than chance
would, and the two configurations that looked genuinely good both failed the gates that discriminate:
one is carried by under 1% of its trades; the other turned out to be short beta, losing in four of five bull windows once the sample was balanced. The
binding constraint is not the signal, it is the **cost floor**.

---

## The number that governs everything

Spread as a percentage of one R (1.5 × ATR stop):

| | 1m | 5m | 15m | 1h |
|---|---|---|---|---|
| BTCUSDT (spread 6.0 ≈ 0.7 bp) | **10.8%** | 3.8% | 2.0% | 0.9% |
| XAUUSD (spread 0.25/oz) | **7.0%** | 2.9% | 1.6% | 0.8% |

Which converts into a **break-even win rate**, `p* = (1 + cost) / (1 + RR)`:

| market | at 1R | at 1.5R | at 2R | at 3R |
|---|---|---|---|---|
| BTC 1m | 55.4% | 44.3% | **36.9%** | 27.7% |
| BTC 15m | 51.0% | 40.8% | 34.0% | 25.5% |

**Every entry family measured 31–35% wins at 2R on BTC 1m. The requirement is 36.9%.** That gap —
two to six percentage points — is the whole result. Nothing in the search closed it.

---

## ✗ What does NOT work

| Idea | Verdict | The evidence that killed it |
|---|---|---|
| Prev-day / week / session high-lows, opening range, round numbers, S/R zones, VWAP bands | ✗ no edge | Null-differenced screen: symmetry 10/50 pairs vs ~12 by chance; 2 surviving cells of 320 vs ~16 by chance |
| Break / **fade** / **sweep** / **retest** of any level | ✗ no edge | Same screen. "Fade the break" — the previously untested inverse — is not supported |
| BOS / CHoCH structure breaks | ✗ | Phase 2: worse than the metronome |
| **Volume** confirmation (first use in this project) | ✗ worse than random | Phase 2: −0.052 vs null −0.045 |
| Squeeze release, EMA-gradient extremes | ✗ worse than random | Phase 2 |
| WaveTrend cross, RSI divergence (confirmed *and* zero-lag), VWAP reversion | ✗ | Beat the null only by clawing back cost drag, still negative |
| **Reversion to the New York open** (Nasdaq 100 1m, JJ Simon's "fair pricing theory") | ✗ no bias | Toward-the-open metronome -0.080R vs away +0.009R forward; his displacement/structure entries = the metronome; -0.08R a trade after NQ costs, negative every year 2022-26 |
| **Old 4h / daily FVGs as magnets** (hunting unfilled gaps; with a US news catalyst; 9 markets 2021-26) | ✗ no pull | Reached first 0.47-0.50 of the time against a made-up level the same distance away on the other side; a release changes nothing (0.487 vs 0.501 without); once touched they fill no deeper than a same-size made-up band |
| **Round numbers as bounce levels** (gold 50-1,000, BTC 1k-10k, FX big figures; reached for the first time in 90+ days or not; falling or rising into them; quick 0.3-DATR bounce with a 0.15 margin; 5m 2021-26 + 1h 2005-26, 12 markets) | ✗ no better than a made-up price | 47-50% won at round vs 48-50% at the same grid moved 3/8 of a step; survivors at chance (20 of 66 vs 16.5). Gold only: at fresh round numbers 50-57% vs 37-39% (a pause, not a bounce) but -0.04R after costs over 20 years. As a TP a fresh round number is reached first LESS often (47.6% vs 55.0%) |
| **Round numbers, more ways** (14 commodities hourly; gold in 7 other currencies as a placebo; the close through; going with the touch; as a breakout filter) | ✗ nothing that pays (but see ✓: going with the touch on 1m gold passed out of sample) | Commodity bounce 43.8% vs 43.0% (the fixed prediction fails); gold in other currencies nothing, so gold's dollar pause is real but still breaks even. Price runs 0.15 DATR PAST a touched round number more often (14/14 commodities, 7/7 5m markets, 3/7 placebo currencies), but the with-the-move trade is +0.03R on gold 5m and negative elsewhere; a breakout filter at fresh round levels +0.12R (se 0.10) |
| **Level bounce on 1m** (limit order AT a swing low / pullback / S/R / trendline / yesterday's low, tight stop, 3-10R, with or early in HH-HL structure; BTC, gold, Nasdaq, EURUSD, USDJPY) | ✗ worse than random timing | -0.04 to -0.14R a trade BEFORE costs on all 5 markets; random entries with the same stops/targets +0.02 to +0.15; exact swing points and yesterday's levels worse than a price 1.5 ATR away; a 0.15-ATR stop pays ~1.1R a trade in costs; every market's best train pick negative once its best 10 trades are removed |
| **News blackout** (no new trade 30 min either side of USD critical news), trendline strategy | ✗ no effect | 11 of 1,194 trades touched; +0.023R/trade train, -0.007 forward, t 0.93 |
| **Trading the news reaction** (follow the surprise or the first five minutes' move, in five minutes after; 27 markets 2019-25, the official releases 2022-26, gold 2007-18) | ✗ the move is over in five minutes | 0 of 324 / 288 / 12 cells pass; pooled before costs +0.000 / +0.002 DATR an hour; news known at entry changes the round-number trade by -0.005R a trade (see "NEWS AND THE MARKETS") |
| **Money flow (the Money Flow Map's read)**: a market's unusual move as a sign of where it goes next; the risk-on / risk-off score as a lean; either as a filter on our strategies (10 markets, 5m 2019-26) | ✗ describes, does not predict | The last hour's unusual move gives a little BACK (rank corr -0.02 to -0.07 with the next hour, gold / BTC / EURUSD, both halves) and fading it loses after costs; the risk score leans nowhere (|corr| <= 0.03); 7 of 42 filter cells pass, ~6 by chance, and it hurts the gold round-number trade (see "THE MONEY FLOW MAP'S IDEA") |
| **Reversion to the pre-news price on 8:30 news days** (his "A+" setup) | ✗ | -0.091R a trade, -0.035R even before costs; news days no better than quiet days; his entries = the metronome |
| **Free headline feeds as the reason behind sharp moves** (FinancialJuice RSS + Telegram, Walter Bloomberg, investingLive, four Google News searches, Fed, State Dept, White House; 8.5 days, 22-30 Oct 2026) | ✗ no source beats chance | 52 sharp Gold / USDJPY / BTC moves vs the same keyword matching on random moments (same day; 1-3 h away): best investingLive 46% vs 40%, Walter 33% vs 26-29% (p 0.07), FinancialJuice 65% vs 64-65%, Google News 92-98% vs 89-99%. As a SPEED source FinancialJuice RSS is first on 93% of 1,372 shared stories and reaches us in ~43 s |
| Hour-of-day / weekday filters | ✗ | No quarter-to-quarter persistence; trained pick ranked 110/127 out-of-sample |
| Higher timeframe as a cure | ✗ | `real − null` is negative at every symbol × timeframe and gets **worse** higher up |
| Support/resistance-break family (the original setup) | ✗ | Parameter spike with negative neighbours; 1 of 36 survivors where chance predicts ~4 |
| Bail-out rules as the sole exit | ✗ dies on costs | +0.025R at zero cost → −0.007R at 0.7 bp |
| **Hybrid / conditional strategies** — volatility terciles, trend vs chop, range position, session, HTF bias (with *and* against) | ✗ | 3 survivors of 304, chance ~38. The metronome filtered to the US session scores +0.070 and clears the same bar |
| **Volatility compression then breakout** (quiet range, big move off the 200-EMA) | x the filter HURTS | Paired control over 288 matched pairs: compression helped in **10.1%**, median delta **-0.045R**. Quiet periods are followed by *smaller* absolute moves (57 vs 103 bps); longer coils do NOT spring harder (flat 78-86 bps); release direction is a coin flip (47.8% up). Best configs *fade* the break and die on trim-top-K (5 trades of 351) |
| **Improving the best strategy with S/R zones / EMA bias / HH-HL structure** | x no improvement | Phase 8: every filter keeping >=294 trades scored BELOW the unfiltered base; the ones that look better run on 11-71 trades. Only 1 of 153 configs beat the base at >=300 trades, by +0.006R |
| **Faster timeframes for the best strategy** | x worse | Unconditioned `wt_cross_short`: 15m **+0.065**, 5m -0.063, 1m -0.056. On 1m *every* conditioner is negative |
| **Long side vs short side** | ~ mirror images, both beta | Phase 9, nine windows over a full cycle: longs +0.014 mean in bulls / -0.063 in bears; shorts -0.044 in bulls / +0.048 in bears. Neither is inherently better; the earlier apparent superiority of shorts was a biased sample |
| **Trailing stops as an exit family** | x worst tested | Capture only **37%** of the favourable move vs **87-93%** for fixed targets; bottom of all 29 exit designs in Phase 11 |
| **"The move keeps going after I exit"** | x illusion | The metronome shows MORE continuation than the strategy (cont30 1.07 vs 1.00) - it is the max-of-a-random-walk effect |
| **Candlestick patterns** (62, incl. every classic reversal) | x no directional edge | Hit rate **50.1-50.5%**, NEGATIVE excess over a null that preserves their exact candle shapes and destroys only the order. Several INVERT (`three_inside_down` -0.57, `hanging_man` -0.42). Only `marubozu_bull` is consistent, and it is a momentum bar |
| **Chart patterns as a directional trade** (19: double/triple tops, H&S, wedges, triangles, flags) | x **settled: no directional edge** | Re-measured on the causal detector against a shuffled null that the metric handles correctly (null scores +0.011, 51.0% of cells positive). Median hit rate **0.480 real vs 0.500 null** — real data is WORSE than shuffled — and the real hit rate exceeds 50% in **1 of 9** windows. Paired per window, **0 of 13** patterns beat their own null in >=8 of 9 (chance 0.3). `chart_short_rr8` fell from 8 of 9 windows to **5 of 9**, matching the metronome; trim-top-K takes every configuration to about -1.0 after 5 trades; no bootstrap lower bound is positive in any window. The monotonic target ladder is gone |
| **Trendline breaks** (support/resistance, 144 settings x 3 TFs x 2 instruments x 9 windows) | x no directional edge | Hit rate above 0.50 in only **36% of 102 cells** — *below* the 50% chance rate — with a median of exactly **0.5000**. 56 of 102 cells beat their shuffled null (55%, chance 50%); positive AND consistent in >=8 of 9 windows: **2, against a chance expectation of 2.0**. Worst on 5m (22.5% of cells above a coin flip). The multi-timeframe test is **INCONCLUSIVE, not negative** — a higher-timeframe line is live on only 3-22% of bars, so classifying lower-timeframe breaks by it produced 5 classified events against 1,705 unclassified |
| **S/R zones as precise levels** (288 settings x 4 TFs x 9 windows) | ✗ no level-specific edge | Beat shuffled bars on 5m (67 survivors vs 0.55) but NOT the same zones moved 1-3 ATR (mean forward edge -0.015 5m, -0.022 15m): a nearby price holds as well. Zones mark areas. Retiring broken zones measurably LOWERS reaction on 5m/15m (role reversal) |
| **Consecutive-loss lockouts / daily loss caps** | ✗ ruled out analytically | Trade outcomes are **independent** (all autocorrelations inside ±0.027, `P(loss\|prev loss) − P(loss)` ≤ 0.011 and sign-flipping). Caps made expectancy *worse*: −0.023 → −0.057 |

## ~ What genuinely helps, but is not an edge

| Idea | What it actually does |
|---|---|
| **Time stop** (new engine feature, `max_bars_in_trade`) | Median expR −0.045 → −0.027 at 15–30 bars, median drawdown 62.9% → 55.8%. It helps the **null entry** by about as much, so it is cutting cost-weighted dead time, not finding better exits. Keep it; don't count it as alpha. |
| **Trailing stop** | Turns almost anything positive in-sample — including a random entry — by harvesting BTC's fat-tailed trend structure. Not an entry edge. |
| **Higher timeframe for drawdown** | Median max drawdown 64% → 32% → 14% from 1m → 5m → 15m. Real, and unrelated to expectancy. |
| **Hit the target, then exit on the first opposite candle** | Best of 29 exit designs (+0.0333 mean, +0.0375 over the metronome) and better than any trail. Real, but worth ~+0.01R - it improves a losing system, it does not make one win. |
| **Breakeven at 1-1.5R with a 3R target** | +0.0095R over a plain 3R target, the best simple exit change. Needed an engine fix: a TakeProfit closing 0% was silently inert. |
| **Smaller position size** | The ONLY risk control that works. 1% → 0.25% risk leaves `expR` identical and divides drawdown by the same factor — it buys nothing you couldn't get by trading smaller. |

## ✓ The positive, actionable rules found

**Once gold touches a round number, it runs past it (1-minute candles, 2026-11-23).**
- Going with the touch made money in every year, in a test fixed before the run on 2006-2024:
  - a stop order AT the number;
  - target 0.15 of a day's range beyond it, stop 0.3 back.
- Results: 74.7% won against 67.4% at made-up prices, +0.11R a trade over them (t 5.8), 19 of 19
  years. +0.08R a trade after a $0.20 cost.
- It is thin: $0.41 an ounce of extra slippage a trade erases the profit, so real fills of stop
  orders at round numbers decide whether it pays.
- On Dukascopy's ticks for 2024-26 it survives its real fills:
  - +0.06R a trade with a $0.20 spread;
  - +0.03R on Dukascopy's own $0.61 spread;
  - round numbers fill no worse than made-up prices (slip $0.29 at both).
  - See "ROUND NUMBERS, THE REAL FILLS".
- Refusing a fill more than $0.50 past the number (a rule fixed before the run) raises it to
  +0.086R a trade, about 1.7x faster; the far fills were worse trades even before costs. Waiting
  for a pullback instead (a stop-limit) is worse. See "ROUND NUMBERS, A CAPPED ORDER".
- It is not only gold's: EUR/USD, AUD/USD and USD/CAD run past round numbers too (1m, 2013-26).
  But at their costs none of nine other markets pays as a trade. See "ROUND NUMBERS ON MORE
  1-MINUTE MARKETS".
- The safer use is the other side: a stop just past a round number is hit more often, out to at
  least 0.3 of a day's range.
- See "ROUND NUMBERS ON 1-MINUTE GOLD, THE OLD YEARS" at the top.


**Chart patterns predict EXPANSION, not direction — and this is the one pattern finding that survived.** Forward 20-bar range after a confirmed shape, against a shuffled null sitting at **0.97** (i.e. no expansion, exactly as it must): `triple_bottom` **1.42**, `triple_top` 1.25, `symmetrical_triangle` 1.22, `head_shoulders` 1.21, `inverse_head_shoulders` 1.18. Previously reported as 9-32% on the superseded detector; removing the hindsight de-duplication made it **larger**, which fits the mechanism — the old path kept shapes selected after the fact and diluted the effect. It survives in PRICE terms as well as ATR units, so it is not the denominator trap. The effect is 0.17-0.36% over 20 bars against a 0.007% spread, **10-25x the cost floor** — unusually for this project, cost is not what stops it. The **sub-50% hit rate** is: exploiting expansion without direction needs a wide target, and phase 14 shows every such configuration collapsing to about -1.0 once the best 5 trades of ~45 are removed. Useful as a **risk signal** — size down, widen stops, expect a move — not as a trade.

**Compression releases cluster at the US open.** 35% of 3,622 compression episodes release in
12:00-14:00 UTC (cash open 13:30) and travel ~40% further there (111-125 bps vs 60-90). Real, but
it is a session-volume effect and it did NOT convert into a tradable rule. The weekend version is
backwards: 99.8% of weekend compressions resolve on the weekend, and they are *smaller*.

**Do not trade into a volatility shock, and do not chase the hour after it.** Conditioning entries on
the shock bar itself costs **−0.2596R** — the single largest effect measured anywhere in this search —
and the following 60 minutes costs −0.0888R. It holds across every entry family and both directions.
Since `vol_shock` is the announcement proxy (no economic calendar is available to this platform),
this is the empirical form of "stay out of the release." It is a rule about when *not* to trade
rather than an edge, but it is large, consistent, and the only Phase-4 result worth acting on.

## ? The only two things that are not obviously nothing

**0. A chart pattern breaking AT an S/R support zone** (measured on the superseded detector; not re-tested) — the only filter in the whole project that improved a rule on a like-for-like basis instead of by starving it: +0.0197 -> +0.0495 while giving up just 13% of its trades. Unvalidated, but the shape of the result is right.

**1. `pdlow_fade_long` + trailing stop (BTC 1m)** — long on a fade of the previous day's low.
Worst-window +0.136R against the null's +0.040R, survives 2× spread where the null does not, and is
positive across every stop and trail value tested. **But:** the top 1% of trades supply 40–77% of all
profit, deleting the best 10 trades of 2,081 turns it negative, and its bootstrap lower bound is
below zero in two of three windows.

**2. `wt53_short|atr2.5/rr1.5` (BTC 15m) — RETRACTED.** It looked like the cleanest result in the
search (+0.074 / +0.148 / +0.077, 509 trades, 17.3% drawdown). Phase 9 re-ran it on nine windows
spanning a full cycle and it **loses in four of the five bull windows**:

```
2022H1  2022H2  2023H1  2023H2  2024H1  2024H2  2025H1  2025H2  2026H1
 bear    bear    bull    bull    bull    bull    bull    bear    bear
+0.196  -0.043  -0.202  -0.092  -0.131  -0.079  +0.074  +0.148  +0.048
```

It scored well only because the original window set was 2/3 bear. **It is short beta, not an edge.**

Neither is fundable. Both are what a 648-config search returns when the true edge is zero.

---

## The methodology that produced these verdicts

Three separate times, a plausible-looking measurement turned out to be measuring itself. These are
now standing rules:

1. **Difference every forward-return screen against a within-day-shuffled null.** Two independent
   control schemes (whole-window drift adjustment, day-matched) both manufactured edges of exactly
   the size being hunted. Shuffled data with no structure produced *larger* "edges" than the real
   series.
2. **Every entry competes against a metronome.** `time_entry` trades on a fixed schedule with no
   signal, through the same stops, targets, costs and windows. Most "real" entries lose to it.
3. **Count survivors against chance.** `n_configs × 0.5^n_windows`. Phase 1: 2 vs ~16. Phase 2: 1 vs
   ~22. Phase 4: 3 vs ~38. Phase 5: 18 vs ~81. Cross-instrument: **0 vs ~81**. Six counts, five of
   them below chance. A search that keeps returning fewer survivors than random is describing an
   empty space.
4. **Trim the top K trades, not just the top one.** Fat-tailed payoffs pass every conventional gate.
   Deleting the best 10 of 600–2,300 trades turned *every* Phase-3 survivor negative.
5. **Bootstrap per window, never pooled.** Pooling let candidates show `p_neg ≈ 0.0001` when no
   individual window's lower bound cleared zero.
6. **A gate the metronome also passes is not a gate.** Rotating out-of-sample was passed by a random
   entry with a trailing stop, which retires that test for this payoff shape.

7. **Judge a filter at constant trade count.** Apparent edge and sample size moved in opposite
   directions almost monotonically in Phase 8 — cut any sample hard enough and some subset looks
   excellent. A 7-trade configuration scored +1.49R.
8. **Balance the window set before trusting a directional result.** Three windows drawn from a
   single falling market cannot separate "short edge" from "short beta". Every gate in Phases 6
   and 8 was applied to the eventual winner and none caught it, because they all took the window
   set as given. Phase 9's nine-window cycle retracted it in one table.
9. **Measure capture before optimising exits.** "Am I leaving money in winners?" and "am I giving winners back?" have opposite fixes. Fixed targets already capture 87-93%; the real leak was that **30% of trades reaching +1R end up losing**.
---

## What would have to change

The search space of *signals on 1-minute BTC* is exhausted; more indicators will not help, because
the constraint is arithmetic. What could move the needle, in order of expected value:

1. **A lower cost structure.** At 0.7 bp the 1m game needs a 36.9% win rate at 2R. Maker-only
   execution, or a venue with materially tighter effective spread, changes the required edge more
   than any indicator could.
2. **Longer holding periods.** Everything here targeted minutes to hours. The cost floor falls ~12×
   from 1m to 1h and ~27× to 4h. That contradicts "quick trades", which is the honest tension.
3. **A different edge class entirely** — funding-rate / basis, cross-exchange dislocation,
   order-book microstructure. None is reachable with OHLCV bars, which is all this platform ingests.
4. **Test the assumption before building on it.** The clustering test settled the entire risk layer
   in one measurement: outcomes are independent, so no lockout can help. That is cheaper and more
   honest than sweeping lockout lengths and keeping the best-looking one.
5. **Accepting a trend-following payoff for what it is** — 15–30% win rate, median trade a full
   stop-out, profits from a handful of runners, 25–80% drawdowns. That is a real and well-documented
   way to make money. It is also the **worst possible profile to leverage**, which is the direct
   conflict with the stated goal of "quick easy trades with high leverage".
