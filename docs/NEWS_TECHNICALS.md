# News + technicals — what the research says, what this repo found, what to test

> Written 3 Dec 2026 for the strand "trade scheduled news together with technical signals".
> Part A is the survey: every idea with its claim, why it might work, how good the evidence is,
> and whether this repo already tested it. Part B (bottom) is the pre-registered test of the ideas
> that were testable here and untested: `experiments/news_technicals.py`.
> It is research, not financial advice.

**Evidence grades used below**

| grade | meaning |
|---|---|
| **A** | peer-reviewed, and confirmed by later work or by this repo's own data |
| **B** | one peer-reviewed study, or a central-bank working paper with a clear method |
| **C** | a working paper, or vendor research that shows its method |
| **D** | a broker page, a trading book, a blog or forum post: a claim, no independent test |

**What this repo had already found** (docs/WHAT_WORKS.md, 30 Nov - 1 Dec 2026):
- News moves the markets a lot. Critical releases move gold, FX, the Nasdaq and BTC 2-5 times
  their normal 15-minute move.
- The surprise (actual minus forecast) says which way. For gold, the rank correlation with the
  15-minute move is 0.50 on high releases.
- **It is priced in within the first minute.** After minute 1, the first minute's direction adds
  +0.006 to +0.008 of a day's range, which is nothing. After a big surprise, minutes 1-15 add +0.02.
- 0 of 324 news-trade cells passed: following the surprise or the first 5 minutes' move, entered
  5 minutes after the release, after costs.
- News filters change nothing for the gold round-number trade or the 4h early break.
- A week ahead, a news-surprise score has no dependable lean (a 12-week score is a lead).
- The Money Flow Map's "flow" does not continue. Trendline breaks taken WITH the day's move are a
  lead (5 of 6 sets), at the level chance gives.

---

## Part A — the survey

### 1. How prices take in scheduled news (academic)

**1.1 The price jumps in seconds to a minute.** **Grade A.** Matches this repo.
- [Andersen, Bollerslev, Diebold and Vega (2003)](https://www.nber.org/papers/w8959): six years of
  real-time FX quotes (DM, pound, yen, Swiss franc, euro against the dollar).
  - The surprise moves the exchange rate's mean abruptly, the moment it is out.
  - Bad news moves it more than good news.
- [Ederington and Lee (1995)](https://ideas.repec.org/a/cup/jfinqa/v30y1995i01p117-134_00.html):
  10-second data on interest-rate and FX futures.
  - The price starts moving within 10 seconds and is basically adjusted within 40.
  - It **overreacts in the first 40 seconds and corrects in minutes 2-3**.
  - Volatility is above normal just before a release, with no sign of leaks.
- [Fleming and Remolona (1999)](https://ideas.repec.org/a/bla/jfinan/v54y1999i5p1901-1915.html),
  US Treasuries. The adjustment comes in two stages:
  - first a brief one, where prices jump with little trading;
  - then a longer one, where volume rises and volatility and spreads stay high while traders
    reconcile their different readings.
- [Chaboud, Chernenko and Wright (2008)](https://econpapers.repec.org/RePEc:tpr:jeurec:v:6:y:2008:i:2-3:p:589-596)
  (EBS euro-dollar and dollar-yen; earlier version
  [IFDP 823](https://www.federalreserve.gov/pubs/ifdp/2004/823/default.htm)):
  - most of the immediate price jump comes BEFORE the burst of trading;
  - volume spikes even when the number matches the forecast.
- **This repo:** gold's first minute after a critical release moves 0.12 of a day's range; what
  follows is noise.
- **Verdict:** the news itself is not a slow signal anyone can follow after the first minute.

**1.2 Some information keeps arriving through trading for hours or days.** **Grade B.**
- [Evans and Lyons (2005)](https://ideas.repec.org/a/eee/jimfin/v24y2005i2p197-217.html): news
  changes how end-user customers (funds, corporations) trade, and those changes last for DAYS.
  The FX market does not take news in instantly.
- [Evans and Lyons (2008)](https://econpapers.repec.org/RePEc:eee:jfinec:v:88:y:2008:i:1:p:26-50)
  ([working paper](https://www.nber.org/papers/w9433)):
  - news moves currencies directly AND through order flow;
  - counted both ways, it explains more than 30% of daily price variance;
  - roughly two thirds of its effect on the DM/$ rate came through order flow.
- **This repo:** a week ahead, the news score has no dependable lean; minutes 1-15 after a big
  surprise drift +0.02 of a day's range in its direction. Both are small.
- **Verdict:** real, but too slow and too small to trade at our horizons. A 12-week news score
  remains a lead (docs/WHAT_WORKS.md, "LONG-HORIZON BIAS").

**1.3 Price can drift BEFORE the release.** **Grade B.**
- [Kurov, Sancetta, Strasser and Wolfe (2019)](https://econpapers.repec.org/RePEc:cup:jfinqa:v:54:y:2019:i:01:p:449-479_00),
  E-mini S&P and 10-year T-note futures, 2008-2014:
  - for about 9 of 20 market-moving US releases, prices start moving the right way about 30
    minutes early;
  - that drift is on average about 40% of the total adjustment;
  - the authors read it as leaks plus better private forecasts.
- [Bernile, Hu and Tang (2016)](https://econpapers.repec.org/RePEc:eee:jfinec:v:121:y:2016:i:3:p:496-520):
  informed trading during the FOMC embargo (lock-up), but none before payrolls, PPI or GDP.
- **Verdict:** not testable here as an entry: we cannot see who trades early. It is one reason a
  straddle placed just before the release can fill before the number is out (Part B, T2).

**1.4 The calm before the storm.** **Grade B.**
- [Bomfim (2003)](https://ideas.repec.org/a/eee/jbfina/v27y2003i1p133-151.html): stock-market
  volatility is unusually low the day before FOMC decisions, and a surprise raises it sharply.
- [Ederington and Lee (1995)](https://ideas.repec.org/a/cup/jfinqa/v30y1995i01p117-134_00.html)
  find volatility slightly HIGHER in the minutes just before macro releases.
- **Verdict:** a description, not an entry. Part B tests what the alerts do in the hour BEFORE a
  release (the BEFORE tag of T1).

**1.5 Speed decides who earns the jump.** **Grade A.**
- [Scholtus, van Dijk and Frijns (2014)](https://econpapers.repec.org/RePEc:eee:jbfina:v:38:y:2014:i:c:p:89-105):
  a news-based strategy on the S&P 500 ETF (2009-2011) loses much of its return with a delay of
  300 milliseconds or more.
- **This repo:** the alerts reach the user about 20-30 seconds after a candle closes, and the
  squawk headlines about 4 seconds after a release.
- **Verdict:** a retail trader cannot race for the first move. The only way to be in it is an
  order placed BEFORE the release (Part B, T2).

### 2. Announcement days, the Fed's calendar and surprise regimes

**2.1 The announcement-day premium.** **Grade A for US stocks.** Not tested here.
- [Savor and Wilson (2013)](https://ideas.repec.org/a/cup/jfinqa/v48y2013i02p343-375_00.html):
  US stocks earn far more on days with scheduled inflation, jobs and FOMC releases. Later work
  puts it at about 11 basis points a day, against about 1 on other days (1958-2009).
- **Verdict:** an equity premium paid for holding risk over the day. It is not an intraday entry,
  and it is not documented for gold, USD/JPY or BTC.

**2.2 The pre-FOMC drift.** **Grade A that it existed; grade B that it is gone.**
- [Lucca and Moench (2015)](https://econpapers.repec.org/RePEc:bla:jfinan:v:70:y:2015:i:1:p:329-371)
  ([NY Fed staff report](https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr512.html)):
  - the S&P 500 rose in the 24 hours before scheduled FOMC decisions, whatever was decided;
  - no such drift in Treasuries.
- [Kurov, Wolfe and Gilbert (2021)](https://ideas.repec.org/a/eee/finlet/v40y2021ics1544612320315956.html):
  the drift weakened sharply after 2015, with or without a press conference.
- **Verdict:** gone since it was published. Not tested here.

**2.3 The FOMC cycle.** **Grade B.**
- [Cieslak, Morse and Vissing-Jorgensen (2019)](https://econpapers.repec.org/RePEc:bla:jfinan:v:74:y:2019:i:5:p:2201-2248):
  US stocks 1994-2016 earned the whole equity premium in "even" weeks of the FOMC cycle (weeks
  0, 2, 4, 6 from the meeting). They tie it to a "Fed put".
- **Verdict:** US equities, weekly horizon. Not our markets or horizon. Not tested.

**2.4 The dollar on FOMC days.** **Grade B.**
- [Mueller, Tahbaz-Salehi and Vedolin (2017)](https://researchonline.lse.ac.uk/id/eprint/77256):
  a strategy SHORT the dollar against other currencies earns much more on FOMC days.
  - It earns more for currencies with a bigger interest gap, when policy is more uncertain, and
    under easing.
- **Verdict:** a daily carry premium for bearing policy risk. It could bias a USD/JPY short on FOMC
  days, but the effect is about holding through the day, not about an entry signal. Not tested.

**2.5 Drift after (and before) a policy surprise.** **Grade C.**
- [Neuhierl and Weber, "Monetary Momentum"](https://www.nber.org/papers/w24748) (working paper,
  US stocks 1994-2009):
  - stocks drift up for weeks before an easing surprise and down before a tightening one;
  - the gap grows after the meeting.
- **Verdict:** stocks, weeks. Not our horizon.

**2.6 Economic-surprise indices as a regime filter.** **Grade C-D.**
- [Cambridge Associates](https://publishedresearch.cambridgeassociates.com/assessing-the-track-records-of-predictive-indicators/)
  found that the Citi index's readings give no indication of stock returns 3 or 6 months ahead.
  The positive anecdotes are blogs with a handful of signals.
- [Campbell and Sharpe (2009)](https://ideas.repec.org/a/cup/jfinqa/v44y2009i02p369-390_09.html):
  consensus forecasts lean toward last month's number, so part of each surprise is predictable.
  But bond yields react only to the UNPREDICTABLE part: the market already corrects for it.
- [AQR, "A Half Century of Macro Momentum"](https://www.aqr.com/Insights/Research/White-Papers/A-Half-Century-of-Macro-Momentum)
  (vendor research, 1970-2016): going long assets whose economic trends improve and short those
  that worsen worked over decades; the author warns about data mining.
- **This repo:** "LONG-HORIZON BIAS" tested a 4-week news-surprise score per currency, a week
  ahead: FAIL. The 12-week version was a lead.
- **Verdict:** no evidence for a filter at intraday horizons.

**2.7 Event volatility.** **Grade B-C.** Not testable here.
- Options are priced for the event ahead of FOMC, CPI and payrolls, and implied volatility falls
  after the announcement:
  - [FEDS Notes, 2025](https://www.federalreserve.gov/econres/notes/feds-notes/which-days-matter-for-global-equity-markets-using-options-to-price-events-in-the-global-calendar-20251003.html);
  - [Federal Reserve Board, IFDP 1376](https://www.federalreserve.gov/econres/ifdp/files/ifdp1376.pdf).
- A practitioner study of one-day Nasdaq-100 straddles warns that a rare big reaction wipes out
  many small gains
  ([Nasdaq](https://www.nasdaq.com/articles/fomc-volatility-premium-evidence-1-day-nasdaq-100-straddles)).
- **Verdict:** a spot or CFD account cannot sell an option's event premium. The nearest a spot
  trader gets is the pending-order straddle (Part B, T2), which BUYS the move rather than selling
  its premium.

### 3. Gold, USD/JPY and Bitcoin

**3.1 Gold.** **Grade A.** Matches this repo.
- [Cai, Cheung and Wong (2001)](https://ideas.repec.org/a/wly/jfutmk/v21y2001i3p257-278.html):
  of 23 US releases, employment, GDP, CPI and personal income move COMEX gold most.
- [Christie-David, Chaudhry and Koch (2000)](https://scholarscommons.fgcu.edu/esploro/outputs/journalArticle/Do-macroeconomics-news-releases-affect-gold/99384088373606570):
  gold and silver futures respond to CPI, unemployment, GDP and capacity use.
- [Elder, Miao and Ramchander (2012)](https://ideas.repec.org/a/eee/jbfina/v36y2012i1p51-65.html),
  intraday 2002-2008:
  - metal futures respond quickly to surprises;
  - payrolls and durable goods at 8:30 have the biggest impact;
  - good US news pushes gold and silver DOWN.
- [Smales (2014)](https://ideas.repec.org/a/eee/jbfina/v49y2014icp275-286.html): Thomson Reuters
  news sentiment 2003-2012; bad news moves gold futures more than good news, more so in recessions.
- [Baur and Smales (2020)](https://ideas.repec.org/a/eee/jbfina/v117y2020ics037842662030090x.html):
  gold and silver hedge geopolitical risk, especially THREATS rather than events.
- **This repo:** critical releases move gold 2.9x normal; the surprise's rank correlation with the
  15-minute move is 0.50 on high releases.
- **Verdict:** gold's news response is fast, US-driven and signed as expected. It is the best-placed
  of the three markets for a news + technicals test.

**3.2 USD/JPY.** **Grade A for US news, B for intervention.**
- The ABDV evidence above covers the yen: US data dominate.
- [Fatum and Hutchison](https://www.nber.org/papers/w9648) (Japan, 1991-2000):
  - intervention moves the yen in the short run (under a month);
  - only large, coordinated interventions last.
- **This repo:** USD/JPY moves 3.9x normal on critical news; correlation 0.49 with high releases.
- **Verdict:** like gold for US news. Japanese intervention is unscheduled news: the breaking-news
  alerts already treat it as a top-tier headline.

**3.3 Bitcoin.** **Grade B, conflicting, and the regime changed after 2020.**
- [Corbet, Larkin, Lucey, Meegan and Yarovaya (2020)](https://ideas.repec.org/a/taf/eurjfi/v26y2020i14p1396-1416.html):
  - BTC responds to news on unemployment and durable goods;
  - not to news on GDP or CPI.
- [NY Fed Staff Report 1052](https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr1052.pdf)
  ([summary](https://libertystreeteconomics.newyorkfed.org/2023/02/is-there-a-bitcoin-macro-disconnect/)):
  intraday, Bitcoin is orthogonal to macro news EXCEPT CPI.
- [A 2023 preprint](https://arxiv.org/pdf/2301.10117.pdf): BTC falls on inflation surprises.
- **This repo:** BTC moves 2.3x normal on critical news, but the surprise's correlation is weaker
  (0.26 critical, 0.10 high).
- **Verdict:** the weakest of the three for news. Part B keeps it in but expects less.

### 4. Technical analysis and news (academic)

**4.1 Round numbers and stop cascades.** **Grade A.** Matches this repo's best trade.
- [Osler (2003)](https://ideas.repec.org/a/bla/jfinan/v58y2003i5p1791-1819.html)
  ([NY Fed SR 125](https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr125.html)),
  from a big dealing bank's actual orders:
  - take-profit orders cluster AT round numbers, which is why trends tend to pause there;
  - stop-loss orders cluster just BEYOND them, which is why price runs once it gets through.
- [Osler (2005)](https://ideas.repec.org/p/fip/fednsr/150.html): stop-loss orders cause rapid,
  self-reinforcing "price cascades", bigger than the response to take-profit orders.
- **This repo:** "the run past a round number" (notebook 26) is exactly Osler's cascade. It passed
  out of sample on gold 2006-2024. News filters did not improve it (docs/WHAT_WORKS.md, "NEWS AND
  THE MARKETS", D).
- **Verdict:** the mechanism behind the repo's one passing strategy. News adds nothing to it.

**4.2 Support and resistance sit where the orders are.** **Grade B.**
- [Kavajecz and Odders-White (2004)](https://ideas.repec.org/a/oup/rfinst/v17y2004i4p1043-1071.html):
  support and resistance levels coincide with peaks of depth in the limit order book; technical
  rules locate liquidity already there.
- **This repo:** the S/R study found zones mark AREAS. A price 1-3 ATR away holds as well, so the
  exact line carries no information.
- **Verdict:** consistent: levels describe where orders rest, not where price must turn.

**4.3 Technical profits come from news-like events.** **Grade B, FX in the 1980s-90s.**
- [LeBaron (1999)](https://www.nber.org/papers/w5505): FX trend rules' profits largely vanish
  once the days around Fed intervention are removed.
- [Neely and Weller (2003)](https://econpapers.repec.org/RePEc:fip:fedlwp:1999-016): intraday FX
  rules chosen by computer earn nothing after realistic costs and trading hours, though they find
  stable patterns.
- **Verdict:** if technicals work anywhere, it is around information events. That is the user's
  question, tested in Part B (T1).

**4.4 News moves continue, no-news moves reverse.** **Grade A for stocks over months; B intraday.**
- [Chan (2003)](https://econpapers.repec.org/RePEc:eee:jfinec:v:70:y:2003:i:2:p:223-260), stocks:
  - drift after news, especially bad news;
  - reversal after big moves with NO news.
- [Evans (2011)](https://ideas.repec.org/a/eee/jbfina/v35y2011i10p2511-2527.html), US futures:
  - about a third of intraday jumps fall on US macro releases;
  - news jumps show more persistence and lower-frequency predictability than other jumps.
- **Prediction for this repo:** a trendline break CAUSED by a release (the AFTER15 alerts) should
  follow through more often than the same break on a quiet day. Part B tests exactly this.

**4.5 Opening-range breakouts.** **Grade C.**
- [Holmberg, Lönnbark and Lundström (2013)](https://ideas.repec.org/a/eee/finlet/v10y2013i1p27-33.html):
  an opening-range breakout on crude oil futures beats a fair game. It is one market, without
  costs in the abstract.
- **Verdict:** the news version, "trade the break of the first candle after the release", is
  untested anywhere independent. Tested here (T3).

### 5. Practitioner methods (grade D unless stated)

What the pages promise, and what this repo already knows.

| method | the claim | evidence | this repo |
|---|---|---|---|
| **News straddle / OCO** ([fxnx](https://fxnx.com/en/blog/news-straddle-profit-volatility-not-direction), [EarnForex](https://www.earnforex.com/forex-strategy/important-news-trading-strategy)) | a buy stop above and a sell stop below, placed minutes before; the move fills one | D. The critics name slippage, spreads several times normal, and BOTH orders filling in a whipsaw ([FinancialSource](https://financialsource.co/why-straddle-news-trading-doesnt-work)). No independent backtest with real fills found | **untested -> Part B, T2**, on Dukascopy's real bid / ask ticks |
| **Fade the first spike** | the first move overshoots; trade back | B for a 40-second overreaction corrected in minutes 2-3 (Ederington and Lee), too fast for retail | tested 30 Nov: the fade is part of C (0 of 324 cells) |
| **Follow after 5 minutes** | the first move shows the direction | D | tested 30 Nov: 0 of 324 cells |
| **First 5- / 15-minute candle break or retest** ("second wave", [fxnx](https://fxnx.com/en/blog/news-trading-strategy-profit-from-the-second-wave-advantage)) | after the spike, a break of the first candle's high / low starts the real move | D | **untested -> Part B, T3** |
| **Pre-news range breakout** | the hour before is quiet; its range breaks on the number | D (C for opening ranges in general) | **Part B, T2's second distance** (the 60-minute range) |
| **Sell the news** | the move before a known event reverses after it | B for US stocks before FOMC, and gone after 2015 (2.2) | not for our markets |
| **NFP / CPI rules** ("wait 15 minutes", "only big surprises": [fxnx](https://fxnx.com/en/blog/mastering-nfp-cpi-mechanical-news-strategy), [BabyPips forum](https://forums.babypips.com/t/thoughts-on-trading-nonfarm-payrolls/51171)) | the second move after the big ones | D | covered by the 30 Nov C test (critical, \|z\| >= 1, in at 5 min): no |
| **Technical levels as targets around news** (S/R, round numbers, gaps) | news carries price to the next level | B for round numbers (Osler); D for gaps | round numbers: no news filter helps; old gaps: no magnet, with or without a release (docs/WHAT_WORKS.md, "OLD FAIR VALUE GAPS") |

**Prop firms ban the first minutes.**
- FTMO's funded Standard accounts may not open or close a trade within 2 minutes of listed
  high-impact news. A breach ends the account; evaluations are exempt
  ([Propvator](https://propvator.com/blog/is-news-trading-allowed-in-ftmo/),
  [MQL5 blog on the 2- and 5-minute windows](https://www.mql5.com/en/blogs/post/779559)).
- Other firms are tightening the same way
  ([FX News Group](https://fxnewsgroup.com/forex-news/retail-forex/exclusive-prop-firms-increasingly-restricting-news-trading/)).
- The repo's chosen route (FundingPips FLEX) has its own news windows.
- So **a straddle could only ever run on a personal account**, whatever Part B finds.

### 6. Systematic: headlines, language models, speed

**6.1 Headline sentiment.** **Grade B for gold (daily); C for language models.**
- Gold: Smales (2014), above.
- [Lopez-Lira and Tang](https://arxiv.org/abs/2304.07619), stock headlines read by ChatGPT:
  - earlier versions: the scores predict the next day's returns;
  - the October 2025 version: GPT-4 captures the INITIAL reaction (about a 90% hit rate on a move
    nobody can trade), and the strategy's returns fall as more traders use language models.
- **This repo:** the breaking-news alerts read FinancialJuice's headlines seconds after they are
  posted. In the fortnight replayed, a headline AND a sharp move came about 0.5 times a day.
- **Verdict:** the alert is a warning that price is already moving, not an entry. The live record
  is too short to test a trade.

**6.2 Surprise trading in real time.** **Grade A that it is a latency game** (1.5).
- **This repo:** the surprise calls the first minute's direction (all 5 US critical releases, 6 Nov
  to 2 Dec), but the minute is gone before an email arrives.

---

## The verdict per idea (survey + this repo)

| idea | evidence | status here | verdict |
|---|---|---|---|
| Follow the surprise after the release | A that it is priced in about a minute | killed 30 Nov (0/324) | **no** |
| Fade the first spike | B (40 s overreaction) | killed 30 Nov | **no** for anyone slower than seconds |
| Post-news drift, minutes to hours | B, small | +0.02 DATR after big surprises, below costs | **no** |
| News-score bias, a week ahead | C | FAIL (4-week); 12-week a lead | **no** (lead kept) |
| Announcement-day premium / pre-FOMC drift / FOMC cycle | A-B, US stocks, faded | not our markets | **not tested** |
| FX on FOMC days (short dollar) | B, daily | not tested | **not tested** (a daily carry bet) |
| Surprise indices as filters | C-D, mostly against | weekly score FAIL | **no** |
| Event volatility (options) | B-C | needs options | **not testable** |
| Round-number cascades | A (Osler) | PASS (gold, out of sample) | **yes, with or without news** |
| Technical signals better after news (news breaks continue) | B (Chan, Evans 2011, LeBaron) | **Part B, T1**: no; worse in the hour BEFORE (a lead) | **no** |
| Technical signal + surprise "in tandem" | none found | **Part B, T1 Q2**: 1m alerts ~60% vs ~48%, p = 0.08 | **no** (a lead) |
| News straddle (OCO) / pre-news range breakout | D, with known execution problems | **Part B, T2** on real ticks: −0.01 to −0.34R a fill | **no** |
| First-candle break after the release | D (C for opening ranges) | **Part B, T3**: 0 of 12 cells | **no** |
| Headline NLP | C, decaying | live alerts only, too short | **not testable yet** |

---

## Part B — the tests (`experiments/news_technicals.py`)

The rules, the pass/fail tests and the nulls were committed in **6eea07a**, before any of it was
measured. The full text is the module's docstring. In short:
- **T1 — the alerts around news (the user's question).**
  - The signals: every technical alert the live config sends, replayed on gold, USD/JPY and BTC,
    2019-2026: strict trendline breaks on 1m-4h, early breaks, wedge / triangle breakouts.
  - The score: a race, 1 ATR the signal's way before 1 ATR against; and two trades after costs.
  - The comparison: each alert in the hour AFTER (or BEFORE) a high or critical release, against
    the same alerts at the same New York clock time on quiet days.
  - In tandem: alerts whose direction agrees with the surprise, against those that disagree AND
    against the surprise alone (a "news metronome").
  - The checks: metronomes, the within-day-shuffled null on gold, survivors against chance, the
    best 5 trades removed, train / forward halves.
- **T2 — the straddle.**
  - Pending orders either side, placed one minute before every US high / critical release,
    2015-2026.
  - Filled on Dukascopy's real bid and ask ticks for gold.
  - The 1m version for USD/JPY and BTC is an upper bound.
- **T3 — the first candle's break.**
  - The first 5 or 15 minutes after a release: a stop order at its high and at its low, a 1R
    target.
  - The placebo: the same at the same clock time on quiet days.

### Results (run 3 Dec 2026; tables in experiments/results/news_technicals/)

**The data:**
- 39,949 alerts replayed: 26,439 in MAIN (2019-01 → 2025-04) and 13,510 in LATER (2025-05 → 2026-11).
- A race won by chance wins 50%.
- The quiet comparison is the same alerts (market, family, timeframe, direction) at the same New
  York time of day on quiet days.

**T1 Q1 — better or worse around news?** MAIN, race win rate, train / forward (alerts with
same-clock quiet controls):

| alerts | after news | quiet, same clock | before news | quiet, same clock |
|---|---|---|---|---|
| 1m trendline breaks (S2) | 49.9 / 49.0% (395 / 400) | 50.5 / 49.5% | **45.8 / 47.3%** (334 / 336) | 51.6 / 51.3% |
| 5m trendline breaks (S1) | 52.8 / 46.2% (144 / 93) | 46.4 / 53.9% | 44.3 / 52.3% (70 / 44) | 44.7 / 49.9% |
| early breaks of 5m lines on 1m (S4) | 50.0 / 62.5% (68 / 24) | 50.2 / 44.0% | 37.5 / 63.6% (32 / 11) | 51.7 / 49.2% |
| 15m and 1h/4h breaks, early breaks of 15m-4h lines, wedges / triangles | too few alerts with quiet controls at the same clock time (15m after news: 72.7 / 66.7% on 11 / 3) | | | |

- **Better after news: no.** No cell passes.
- **Worse before news: one cell.**
  - 1m breaks in the hour BEFORE a high or critical release win 4-6 points less than on quiet
    days, in both halves (p = 0.005).
  - By market: gold −5.8 points, BTC −6.8, USD/JPY +7.6 (only 56 alerts).
  - By timing: about the same 0-15 and 30-60 minutes ahead.
  - It does not count as a pass:
    - it is one of 14 cells, and only 2 are negative in both halves where chance gives 3.5;
    - in LATER (2025-26) the gap is 0.0 points (49.2% vs 49.2%, 234 alerts).
  - The rule fixed in advance makes it a **LEAD**.
- **After costs nothing pays, near news or away from it.**
  - The 1m alerts lose 0.3-0.5R a trade: a 1m ATR is small next to the spread.
  - The 5m-4h alerts lose 0.03-0.23R.

**T1 Q2 — in tandem with the surprise?** MAIN, releases with \|z\| >= 1:

| pool | agree with the surprise | disagree | the surprise alone (news metronome) | p |
|---|---|---|---|---|
| 1m alerts (S2 + S4) | 57.8 / 62.2% (45 / 45) | 46.7 / 50.0% (30 / 30) | 53.3 / 54.2% | 0.08 against disagree; 0.17 against the surprise alone |
| 5m-4h alerts | 41.5 / 63.2% (41 / 38) | 57.1 / 58.8% (14 / 17) | 52.1 / 56.1% | 0.74 / 0.64 |

- **No pass.**
- **A lead:** 1m alerts that agree with the surprise win about 60%, against about 48% for those
  that disagree, in both halves. But:
  - p = 0.08 is short of the 0.05 fixed in advance;
  - against the surprise alone they are only 5-8 points better (p = 0.17);
  - after costs they still lose 0.04-0.09R a trade (0.15R without the best 5).

**T1 Q3 — do the alerts beat random timing at all?** Reported: each alert's race against the same
race at the same New York time on random quiet days after it.
- 1m breaks: −0.4 points; 5m breaks: +0.4.
- 15m breaks: +5.1; early breaks of 15m-4h lines: +5.2.
- Wedges / triangles: +2.5; 1h/4h breaks: −0.7.
- The 15m breaks and the early breaks of coarse lines are the only alerts with a visible edge over
  random timing, which matches the earlier "4h early break" lead.

**T2 — the straddle, on gold's real ticks** (2015-2026; 2,175 of 2,179 release hours whole). R a
fill, train / forward:

| distance / exit | critical (fills) | high + critical (fills) |
|---|---|---|
| ±0.03 DATR, out after 1 min | −0.24 / −0.28 (386 / 387) | −0.27 / −0.29 (1,097 / 1,098) |
| ±0.03 DATR, 5 min | −0.14 / −0.34 | −0.18 / −0.30 |
| the hour-before range, 1 min | −0.07 / −0.11 (297 / 297) | −0.06 / −0.11 |
| the hour-before range, 5 min | −0.03 / −0.11 | −0.01 / −0.11 |

- **0 of 8 cells pass.**
- **On 1m candles the same straddle looks good.** Filled exactly at the level:
  - gold +0.27R a fill on critical releases;
  - USD/JPY +0.63R (no ticks to check it).
- **That is an illusion of perfect fills.** On gold's ticks the same trades lose 0.28R: in the
  first seconds the spread is about $1.31 and price jumps past the order before it fills.
- **About half the tight straddles on critical releases filled in the minute BEFORE the number**,
  on the pre-release moves of 1.3. They were then stopped out on both sides 37-63% of the time.
- **The quiet-day metronome on 1m:** fills 19-84%, R −0.01 to −0.20.

**T3 — the first candle's break:**
- **0 of 12 cells.** Every cell loses in train (−0.03 to −0.19R) and is about zero or negative
  forward (−0.001 to −0.09R).
- LATER is the same.
- The quiet-day placebo loses more, but only because a quiet 5 minutes is so narrow that costs
  dominate.

**Rule 1 (gold's candles shuffled within each day):** On gold's candles shuffled within each day (2 seeds), no cell passes (0 better, 0 worse, 0 in tandem). The largest gap is 1.5-1.6 points, against 5.9 on the real candles; the 1m before-news cell is −0.8 / −1.3 points shuffled against −5.9 real. The screen does not manufacture passes, so the verdicts stand.

**Verdicts (each by the rule fixed in advance):**

| test | verdict |
|---|---|
| T1: alerts better after news | **FAIL** |
| T1: alerts worse before news | **LEAD**: 1m breaks in the hour before a release, 4-6 points fewer wins in 2019-25; 0 in 2025-26 |
| T1: in tandem with the surprise | **FAIL**; a lead: 1m alerts agreeing with the surprise, p = 0.08 |
| T2: the straddle | **FAIL**: real fills lose; the candle test is an illusion |
| T3: the first-candle break | **FAIL** |

**What it means for the alerts:**
- News does not make the alert emails more reliable.
- A 1m break alert in the hour before a high or critical release deserves less trust, not more.
  That is a lead, not a rule.
- An alert agreeing with the surprise is a small lead, to watch on the live record
  (`experiments/news_technicals_live.py`).
- None of it makes the alerts a trade after costs.
