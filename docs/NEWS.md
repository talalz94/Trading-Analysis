# News: the economic calendar

`quant.news` knows **what is released when, how much it matters, what was expected and what came
out**. It feeds three things:

- **research:** news-day filters and features on any bar grid, plus the news-day experiment;
- **alerts:** reminders, previews and results by email;
- **charts:** a TradingView-style strip of releases along the bottom.

## Getting it running

```bash
python -m quant.news import-archive
```
This is needed once, and only for research. It downloads 2007 – April 2025 (68 MB), keeps a
repaired 1.4 MB copy in `data/news/`, and deletes the download.

```bash
python -m quant.news update
```
Run this whenever you like. It fetches this week's calendar, plus FRED, the US actuals and
JBlanked when their keys are set.

```bash
python -m quant.news official --validate
```
Once, with the FRED key set: the **US actuals since 2022** from the agencies that publish them
(about a minute, ~1,350 releases, 23 KB), compared title by title with the archive's numbers.
After that it keeps itself current (`update` and the alerts monitor fetch only what is new).

```bash
powershell -ExecutionPolicy Bypass -File scripts\install_news_task.ps1
```
Once: a Windows scheduled task that runs `update` at logon and every 6 hours, and catches up after
the PC was off (`-Uninstall` removes it; its log is `data/news/update.log`). It matters for the
FORECASTS: the feed shows only the current week, so a week nothing fetched is gone for good. On
the cloud the alerts monitor does the same every 30 minutes, and `python -m quant.news import-log
<its feed_log.parquet>` merges the weeks your PC missed (docs/ALERTS_CLOUD.md, "Forecasts your PC
missed").

### How far back

| what | from | to | source |
|---|---|---|---|
| dates, impact, forecast, previous, actual — every currency | Jan 2007 | Apr 2025 | the archive (83k events, 10 currencies) |
| US release dates | 1999 | the scheduled ones a year ahead | FRED |
| Fed meetings | Jan 2021 | 2027 | the Fed's calendar page |
| US actuals | Jan 2022 (stored) | now | the agencies |
| forecasts | Oct 2026 | now, kept as long as the feed is fetched | the weekly feed |

- **The US actuals reach back to 2015, tested.** `python -m quant.news official --since 2015-01-01
  --refetch` read 3,317 releases in 134 s, and 2015-2021 matched Forex Factory's printed actuals on
  1,861 of 1,873: one durable-goods release (2018), one claims week (2017) and April 2020's payrolls
  (-20,500K against FF's -20,537K) differ. The Fed's rate needs the decision days, which the Fed's
  calendar page gives only from 2021. FRED keeps dated versions much further back for some series
  (CPI 1972, payrolls 1955, unemployment 1960, retail sales 2001) -- untested before 2015.
- **The store stays at 2022+ on purpose.** Before 2022 the archive already has Forex Factory's own
  numbers, and the agencies' number wins the merge, so a backfill would REPLACE FF's print on the
  few releases where the two differ.
- **The gap is forecasts from May 2025 to Oct 2026.** No permitted source has them: the archive
  ends in April 2025, and Forex Factory's past weeks are behind its bot check. Releases in that span
  have their actual but no forecast, so no surprise or sentiment.

```bash
python -m quant.news show --days 7
```
This prints the next 7 days in Pakistan time, filtered by the default coverage.

The two optional keys go in `.env` (git-ignored), and you create them yourself:

| key | where | what it adds |
|---|---|---|
| `FRED_API_KEY` (pick API **version 1**) | fredaccount.stlouisfed.org → API Keys | official US headline dates, past and scheduled, **and the US actuals** (below) |
| `BLS_API_KEY` (optional) | data.bls.gov/registrationEngine | lifts the Bureau of Labor Statistics' limit from 25 to 500 requests a day; not needed |
| `JBLANKED_API_KEY` | jblanked.com → profile → API key | actuals for **other currencies**, but only with **paid credits** |

Everything works without them. Without FRED, US dates after April 2025 come only from this week's
feed, and there are no US actuals after April 2025.

**JBlanked needs paid credits.** Checked 2026-10-13 with a free key: its `range`, `week` and
`today` calendar endpoints all answer HTTP 401, "This endpoint requires credits". The US actuals
no longer depend on it (they come from the agencies); without credits there are simply no actuals
for EUR, GBP, JPY and the rest after April 2025. The monitor notices the refusal and leaves the key
alone for a day rather than asking every 5 minutes, and `python -m quant.alerts news` says why.

## Where the news comes from, and how far each source is trusted

| source | gives | reliability |
|---|---|---|
| Forex Factory weekly feed | this week, every currency: exact time, impact, forecast, previous | **exact**: the time carries its own offset. No actuals. |
| Forex Factory archive (scraped by a third party, research only) | 2007-01 → 2025-04: impact, actual, forecast, previous | **dates right, clock repaired** (below) |
| JBlanked API (Forex Factory data) | actuals, by date range | its timestamps have no zone (stored raw). See *JBlanked's clock* below. |
| FRED (St. Louis Fed) | official US **headline** dates for CPI, PPI, payrolls, retail sales, PCE, GDP | official; dates only, so the time is the official one. See *FRED's calendar* below |
| The Fed's own calendar (federalreserve.gov) | every FOMC meeting 2021 → 2027, no key | official: decision 14:00, press conference 14:30, projections at the marked meetings |
| **The US agencies** (BLS, FRED's archive of past vintages, the Fed's statements) | **US actuals** for 21 titles, 2022 → now, and live at the release | official: they ARE the number every calendar reprints. Identical to the archive on every release checked (below) |

**The Forex Factory website is not scraped.** Its calendar and news pages sit behind a Cloudflare
bot check: a plain request gets "403 Just a moment…". The weekly feed is Forex Factory's own
export, and it is open.

**The archive's clock, repaired.** Two faults were measured, and both are fixed in
`quant/news/sources.py`:

1. **It was scraped in Tehran time, with Iran's abolished daylight saving still applied.**
   - From 2023 every stamp was an hour early: claims showed 7:30, ISM 9:00, the Fed 13:00.
   - Re-read in the true zone, they land exactly on the official times. Claims are 8:30 every
     year, ISM 10:00, the Fed 14:15 until 2012 then 14:00, and the ECB moved from 13:45 to 14:15
     in 2022.
2. **30% of rows have no time.**
   - Forex Factory prints a time only on the first row of a group of releases, and the scrape was
     re-sorted afterwards.
   - Their **dates** are right: all 24 CPI dates of 2023–24 were checked.
   - Their time comes from the official US schedule (CPI, payrolls, PPI, retail sales, GDP and
     PCE at 8:30 New York), or else from the same event's nearest timed release in its home zone.
   - The `time_q` column says which: `exact` / `official` / `typical` / `date` / `allday`.

**JBlanked's clock.** Its client's offsets (GMT = 3, EST = 7) point to MetaTrader broker time,
i.e. New York + 7 hours, which follows US daylight saving. That is a guess from constants, so
nothing assumes it:
- **Stored raw.** Rows are kept exactly as sent.
- **Zone decided at every build.** The evidence is the feed's exact times, the archive's exact
  times, and the **official US release times** on JBlanked's own dates, which are ground truth in
  any season.
- **No answer while a tie remains.** For half the year, broker time, Athens, Moscow and fixed
  GMT+3 all read the same. Broker time and Athens differ only in the weeks when US and EU clocks
  change on different Sundays. So until the data contains such a week, no zone is chosen. The
  rows then keep only their date: they lend their **numbers** to the matching release, and its
  time comes from the feed or the official schedule.
- **Units.** JBlanked's bare numbers are put into Forex Factory's printed units by the ratio of
  their forecasts. "254" or "254000" beside "140K" both become "254K".
- **Status.** `python -m quant.news status` shows the zone chosen and why (`jb_zone_evidence`).

**FRED's calendar.** FRED lists every day its data for a release *changed*, not only the headline
publication. That adds about one false date a year per release: CPI's February seasonal-factor
revisions, retail sales' April annual revision, payrolls' August benchmark preview. Its "FOMC Press
Release" changes almost every business day (3,894 dates since 2014).
- **The fix:** each headline day is taken from the series' **first print**
  (`series/observations`, `output_type=4`): CPIAUCSL, PPIFIS/PPIFGS, PAYEMS, RSAFS, PCEPI and GDP.
  GDP's second and third estimates come from its next two vintages. Future days come from FRED's
  schedule, one per month.
- **Checked against the archive, 2022 – April 2025:** identical dates for every release, no extras
  and none missing. The 2025 shutdown comes out right: September's CPI on 24 Oct, no October CPI,
  November's on 18 Dec, payrolls on 20 Nov and 16 Dec.
- **Fed decisions:** these come from the Fed's own page instead. Its 26 decisions in 2022–Apr 2025
  match the archive exactly.

**The US actuals, from the agencies** (`quant/news/official.py`). These are permitted, free,
official sources; nothing is scraped from behind a bot check.

| titles | history | live, at the release |
|---|---|---|
| CPI m/m and y/y, core CPI m/m and y/y, PPI and core PPI m/m, payrolls, unemployment rate, average hourly earnings | FRED | the BLS API, seconds after 8:30 (no key needed) |
| retail sales and core retail, core PCE, personal spending, Advance / Prelim / Final GDP, claims, durable goods and core, JOLTS, Philly Fed, Empire State | FRED | FRED, when it posts (usually within the hour) |
| Federal Funds Rate | FRED's target range, the day after each decision | the Fed's statement page at 14:00 |

- **Read as published that day, never from today's revised data.** Payrolls in July 2024 printed
  114K: 158,723 minus June *as revised in that same report* (158,609). From today's history the
  same subtraction gives 85K. FRED keeps every past version of a series (ALFRED), and one request
  per series returns all the versions needed.
- **Printed the way Forex Factory prints them:** rounded half-up from the published levels, in its
  units ("0.4%", "206K", "7.60M", "4.50%"), never "-0.0%".
- **Checked against the archive, 2022 – April 2025: 900 of 901 releases identical**, every title
  (claims 170 of 170, payrolls 40 of 40, CPI 39 of 39, all three GDP stages 13 of 13 …). The one
  difference in the whole check is the Fed of 26 January 2022, which Forex Factory printed as
  "<0.25%" and the Fed's range gives as 0.25%. `python -m quant.news official --validate` prints
  the table.
- **And after the archive ends:** the week of 12 Oct 2026, Forex Factory's own feed listed as
  "previous" exactly the agencies' last number for all 11 covered US releases (CPI ×4, PPI ×2,
  retail ×2, claims, Philly, Empire). Note it shows retail sales at 1.2%, the number AS RELEASED;
  today's revised data says 1.1%, which is why history is read from the vintages.
- **Edge cases, each from a real release:**
  - two months published on one day (the 2025 shutdown catch-up: JOLTS for September and October
    on 9 December) print the later month, as every calendar did;
  - GDP's second estimate sometimes repeats the first (27 Nov 2024, 27 Feb 2025), and FRED then
    records nothing that day, so the three stages are read on the release days from FRED's
    calendar instead of counted from FRED's revisions;
  - because those days come from a CALENDAR, a GDP day is read only once it is over. On 29 Oct
    2026 the history ran at 08:47 New York, before FRED had the third quarter, and stored "GDP as
    of that day" -- the second quarter's final 2.2% -- as Q3's advance (3.4%), and the alerts
    mailed it. The day itself is the live poll's, which checks the quarter moved on. A stored
    estimate whose quarter did not move on is dropped and read again;
  - FRED sometimes posts days late (the Philly Fed of 17 Nov 2022 is stamped Sunday the 27th): a
    weekend posting keeps only its date and is tied back to the release up to 14 days earlier;
  - December's y/y comes out in January, so the live BLS request reaches two years back.
- **A live number counts only when it is new**, from either source: its month must be LATER than
  the last one published, and from FRED the series must also list a new version dated the release
  day (`series/vintagedates`). FRED's values themselves cannot say when they were published: by
  default every one carries TODAY's date.
- **Tested live on the CPI of 14 Oct 2026**, and the first version failed. The BLS API answered
  HTTP 503 at 8:30, the collector fell back to FRED, and the old check (that "today" date) passed
  AUGUST's numbers off as September's: 0.4% for 0.6%, the meaning reversed on three of four lines.
  The rule above replaced it, a test now replays that morning, and the same release through the
  real servers now gives 0.6% / 0.3% / 3.7% / 2.6% from the BLS and from FRED alike. The
  reminders (11:30, 12:15 UTC) and the day-ahead (15:00) went to the second.
- **Cost:** the whole history since 2022 takes about a minute (four series fetched at once; one
  shared pacer keeps every request inside FRED's 120 a minute). The alerts monitor keeps only 150
  days: about 35 s on its first run, which it does AFTER that tick's candle emails are out. After
  that, every 6 hours only the series whose release the calendar shows since the last stored one
  (usually none), and every series once a day. At a release, one poll every 45 s for up to 3 h, at
  most 25 s of requests per poll (the titles asked at once), run AFTER the tick's candle emails
  are out, BLS capped at 20 a day without its key (it allows 25). A source
  that fails is not asked again for 30 minutes (the feed: 5). Plain HTTP, no browser, nothing new
  to install: the cloud server runs it as it is.
- **Limits:** US only. ISM, consumer confidence, the Michigan surveys and similar private releases
  have no free official feed, so they get no actual. Other currencies need JBlanked's credits.
- **Forecasts are not an agency number.** They come only from Forex Factory: the archive to April
  2025 and the weekly feed from now on (every fetch is logged). Releases between May 2025 and the
  start of the log have their actual but no forecast, so no surprise or sentiment.

**The merge** keys a release on currency + title + its day in the home zone. Each field is then
taken from the most trusted source that has it:

| field | taken from |
|---|---|
| time | the best `time_q` first |
| forecast | the feed's last observation **before** the release (a forecast revised afterwards is not what the market expected) |
| actual | the agencies, then JBlanked, then the archive |
| impact | the feed, then the archive. A release no source rates on its own day (claims after April 2025, known only from the agencies) takes the rating Forex Factory **last** gave the same title, so it is not left at level "none", which no chart or alert shows |

An event that drops out of its week's latest feed was moved or cancelled, and leaves the calendar.

## What each release carries

| column | meaning |
|---|---|
| `level` | criticality: `low` · `medium` · `high` (Forex Factory's impact) · **`critical`**. Critical is an upgrade of high only, for the releases that move everything: US CPI, payrolls, the Fed, PCE, PPI, retail sales, advance GDP; and the big central-bank decisions elsewhere. The full list is in `python -m quant.alerts list` §7. |
| `actual` / `forecast` / `previous` | as printed ("0.3%", "245K"); `_v` columns hold the numbers |
| `surprise` | actual − forecast |
| `surprise_z` | that surprise in units of the same release's **past** surprises (root mean square of the earlier ones, at least 8). It is causal: a z-score never knows a later release. |
| `direction` | +1 if a higher number is good for the currency, −1 if lower is (unemployment, claims, inventories …). These are Forex Factory's own "usual effect" rules, and they agree on 376 of 376 events. |
| `sentiment` | `better` / `worse` / `as expected` **for the currency**. "Hot CPI" is good for the dollar and often bad for Nasdaq and gold, so nothing here claims what it means for a market. |

## In research

```python
from quant.news import load_events, news_features, news_blackout
ev = load_events("2024-01-01", "2025-01-01", coverage={"USD": "high"})
f = news_features(df, ev)        # news_next_min, news_prev_min, news_day, news_last_surprise_z
mask = news_blackout(df, ev, before=30, after=30)    # True = within 30 min of covered news
```

**In a strategy file** (`notebooks/strategies/<name>.py`):
```python
NEWS_BLACKOUT = dict(before=30, after=30, coverage={"USD": "critical"})   # None = off
```
- **What it does:** no new trade from `before` minutes ahead of a covered release to `after` minutes
  past it, counted from each bar's close. Trades already open are left alone.
- **How it runs:** it is a re-trade setting, so a COMPARE arm costs one simulation.
- **When there is nothing to go on:** if the calendar covers nothing in the window, the lab warns
  rather than treat the window as news-free.
- **Why "critical":** those releases are covered the same way in every quarter. Lesser red releases
  are known only to April 2025.
- **Result:** measured on the trendline strategy, it touched 11 of 1,194 trades. Verdict in
  WHAT_WORKS.md.

**What is and is not lookahead:**
- **Not lookahead:** "CPI in 40 minutes". The schedule is published in advance.
- **Lookahead if used too early:** a release's actual. So `news_last_surprise_z` takes a release
  only from the first bar that **closes after** it.
- **One soft spot:** unscheduled items, such as a speech added that morning. The calendar does not
  say when they were added. Keep to `high` and up for scheduled data.

**The news-day experiment** (`experiments/nq_news_reversion.py`, verdict in WHAT_WORKS.md) tests
JJ Simon's "A+ setup": revert to the pre-news price on 8:30 red-folder days. It loses, and is
negative even before costs.

## In the alerts

The `NEWS` block in `alerts/alerts_config.py` controls everything. See `python -m quant.alerts
news` for what it currently covers and when each reminder will go.

| notice | when | priority |
|---|---|---|
| week ahead | once a week (Sunday 20:00 your time); waits up to 11 h for Forex Factory to publish the new week | normal |
| day ahead | every evening (20:00); tomorrow's covered releases; no email when there are none | normal |
| reminders | 60 and 15 min before critical, 15 before high; same-minute releases share one | urgent |
| results | the actual vs the forecast, the surprise and its meaning: about a minute after 8:30 for BLS releases, when FRED posts for the rest, 14:00-ish for the Fed (needs the FRED key) | urgent |
| headline result | `headlines=`: the first lines the squawk feeds typed, seconds after the release, word for word (below) | urgent |
| moved / removed | a covered high+ release that changed time or left the calendar | urgent if critical |
| calendar stale | the feed has not updated for 6 h; once a day | normal |
| on candle alerts | an alert closing within 30 min of high news says "news: USD CPI m/m in 12 min" | — |

`instant=True` makes every "urgent" above **instant**: it goes the moment it is found instead of
riding the next `DELIVERY every_minutes` email (90 s after each 5-minute boundary).

### Headline results

`headlines=("financialjuice", "financialjuice_telegram")` -- a release's result as the squawk
desks type it, in `quant/news/headlines.py`. Walter Bloomberg was the third source until 2 Dec
2026, when it was dropped: from the server its page answers but holds no headlines (1 download in
15 had lines, 6 Nov - 2 Dec). Chosen on the server's own record of 20 Oct - 1 Nov 2026 (9 critical
releases, UK CPI and the 21 Oct Gulf story):

| source | had | how soon (its own clock) | notes |
|---|---|---|---|
| FinancialJuice RSS feed | 9 of 9 | 0-8 s (51 s once: New Zealand) | the number in every decision headline; 99.1% of polls answered, longest outage 7 min; not cached by Cloudflare |
| FinancialJuice's Telegram channel | 11 of 11 | ~48 s | the same desk on Telegram's servers: the backup when the feed fails |
| Walter Bloomberg's channel | 6 of 11 | 9-20 s on US/Europe | an independent desk; none on New Zealand, Japan or the UK |
| the agencies (our official US numbers) | 2 of 9 emailed | 2 min 20 s and 17 min | FRED copies a release minutes to an hour after the agency |

How it works:
- **Which releases:** every covered one at the `results` level whose title has a rule in
  `RELEASE_WORDS` (all the critical ones of USD, EUR, GBP and JPY have one). A release no rule
  names gets no headline: a guess would only add noise.
- **When:** every tick from the release's time until 10 minutes after (2 hours for the BOJ, which
  announces when its meeting ends). A line printed up to 30 s before the time counts; a preview
  from earlier does not.
- **Which source:** asked after the candle emails are out, in order. The next source is asked only
  for the releases the last one could not answer -- it failed, returned nothing, or has no line
  about them yet.
- **What is sent:** one line per release first, most important first: payrolls, the jobless
  rate, then earnings; on inflation day CPI m/m, CPI y/y, core m/m, core y/y. Each is the first
  printed result ("Actual 2.5% (Forecast 2.4%...)") about THAT release: core kept apart from
  headline, monthly from yearly, and no line used twice. Then the next lines until there are at
  least three, never more than five. Each line shows its seconds after the release and its
  source, in the order typed, plus the calendar's forecast.
  - Why per release: on 6 Nov 2026 the first three lines by time were the jobless rate, payrolls
    and YEARLY earnings, so the monthly figure came only in the official email three minutes
    later.
  - Why at least three: the first line is not always the number asked for. On 29 Oct
    FinancialJuice led with the PCE line, and the GDP line came two seconds later.
- **The subject quotes the most important release's own line**, its cues included: "CPI m/m"
  never quotes a "Core CPI MoM" line typed a second before it.
- **Once per release.** A later line about it is not mailed.
- **Only lines about that economy.** A line naming another country or its central bank, and not
  the release's own, is left out ("US" counts in capitals only: "surprised us" is not the US).
  On 6 Nov 2026 Canada's jobs report came out with the US one at 13:30 UTC, and the US email
  quoted "Canadian Average Hourly Earnings YoY Actual 2%" as the US earnings number.
- **The most important release leads.** When several releases at one minute are equally
  critical, the email names the one listed first in `CRITICAL` (`quant/news/catalog.py`):
  payrolls before the jobless rate and earnings, the Bank Rate before the BoE's summary. Forex
  Factory's own order put earnings first.
- **The official US number is a check.** It is not mailed when the headline already printed it,
  read in its units ("Actual 245K" = 245,000; "Q3" is not a number). Each official number is
  checked against the lines about ITS title only: a jobs report prints payrolls, the jobless rate
  and earnings within seconds, and a CPI day four numbers, so a core title wants "core" and a
  headline one refuses it, m/m wants a monthly line and y/y a yearly one, and the GDP price index
  is kept apart from GDP. It is mailed when the
  headline printed another, or did not print it at all, and says so. An official number that
  came first leaves no headline to send.
- **Timing in practice:** the monitor looks once a minute, 20 s past it. A release at :00 typed
  within 8 s goes at ~:21 with `instant=True`; one typed later goes a minute after.
- **These are lines people typed, not official numbers.** The email says so.

### Breaking news

`breaking=("financialjuice", "financialjuice_telegram")`: critical news that is NOT on the
calendar, in two tiers (`quant/news/headlines.py`).

| tier | what | sent |
|---|---|---|
| TOP | an ordered departure or evacuation of US personnel, an embassy closed, an emergency central-bank move, intervention, war declared, a nuclear test | at once |
| BREAKING | attacks on Gulf targets, missiles fired at or toward a place, Hormuz shut or reopened, a ceasefire, new tariffs, a bank or crypto-exchange collapse | only when Gold, USDJPY or BTC moves sharply from 10 min before the line to 15 min after |

**Why two tiers.** The replay of 19 Oct to 2 Nov 2026 (`experiments/breaking_news_check.py`) used
2,880 FinancialJuice posts from a fortnight of war around Iran and the Gulf:
- **A word list alone:** 4.6 alerts a day, a third of them routine Russia/Ukraine strikes and
  politicians' statements. A list cannot tell a new event from talk about an old one.
- **A sharp move alone:** 4.2 a day at the old floor (gold 0.25% in 5 minutes). At 1.5x the
  floor it missed the 21 Oct Gulf story, because gold fell steadily, not in one lurch.
- **Words + move:** 0.5 a day, and it caught the Gulf story.

How it behaves:
- **Sources:** one FinancialJuice download per tick, shared with the headline results
  (FinancialJuice answers 429 to a second request within a minute). Its Telegram channel is asked
  when the feed fails.
- **A dropped connection is asked again at once.** On the server (6-23 Nov 2026), 142 of
  FinancialJuice's 176 failed downloads, and all 66 of its Telegram copy's, were a kept connection
  the other end had already closed ("Remote end closed connection without response"). Since 29 Nov
  2026 such a download is asked for once more at once, on a fresh connection, and the log says
  `asked once more`. A download that timed out is not asked again: its wait is already spent, and
  the next source is asked instead. Nothing was lost before the fix (the longest stretch with no
  answer was 2.5 minutes, and a line stays usable for 15), it only cost the odd minute.
- **A failed feed at a release: the Telegram copy is asked again 30 s later** (since 2 Dec 2026,
  `REASK_AFTER` in `quant/alerts/news.py`). 25 Nov 2026, 13:30 UTC, PCE + GDP: FinancialJuice
  typed the number 5 s after the release, but our download timed out at 13:30:24; the Telegram
  copy (which types the same lines ~36 s later) had nothing yet at 13:30:32, Walter Bloomberg's
  page held no headlines, and the email waited for the 13:31:20 look: 80 s. Now, when the FEED
  itself failed and no backup had the line, the backups are asked once more 30 s after the tick
  began, in the same tick, and what they bring goes at once (~50 s). The feed is not asked twice:
  it refuses a second download within a minute. On the 5-minute clock only the instant result
  goes then; the boundary's email stays with its own tick. Skipped when the tick has already run
  past 45 s: the next look is near. The log says `asked again at ..., N of M found`. A feed that
  answered but has no line yet (the 18 Nov FOMC minutes: typed 2 s after our look) still waits
  for the next minute.
- **No backlog:** a line older than 15 minutes when first seen (a first look, an outage) is not
  sent.
- **Limits:** one alert per story an hour, and at most 8 a day; the rest are recorded as skipped.
- **The sharp move** is read off the monitor's own 1m candles: a 5-minute return of at least the
  market's floor (gold 0.25%, USDJPY 0.12%, BTC 0.5%) and 6x the day before's usual. It is known
  5 minutes after it starts.
- **A scheduled release's own move confirms nothing.** A move starting from 15 minutes before a
  calendar release (medium and up, any currency) to 5 minutes after it is that release's result.
  The replay always left these out. The live alert did not until 6 Nov 2026, when the US jobs
  report's move (13:30) confirmed a 13:22 line about a tanker explosion and sent it.
- **Left out:** Russia/Ukraine strikes (daily; none moved Gold, USDJPY or BTC in the fortnight),
  talk ("could", "mulls", analysts), reposts (ICYMI), printed data results, and a price "hit"
  ("gold hit a record high").
- **The limit of free feeds:** they report after the market starts moving. On 21 Oct gold fell
  from 18:44 UTC and FinancialJuice had "ordered departure" at 18:47:50. The alert tells you
  something big is happening and why; it does not beat the first move.

### The headline archive

Every headline the monitor downloads is kept in `alerts/state/news/headlines.sqlite`, so the
lines can be studied later: which words came before a move, how fast each source was, what the
breaking-news rules would have sent with other settings.
- **What is kept:**
  - every line, once, with the source's own time and the minute the monitor first saw it;
  - one row per download: whether it worked, the HTTP answer, how long it took, and the error if
    it failed.
- **Which sources:** FinancialJuice's feed every minute, because the breaking news reads it every
  tick. Its Telegram channel (and, until 2 Dec 2026, Walter Bloomberg) only when it was asked,
  which is when the source before it failed or had nothing yet. So a backup's "seen" time and its
  gaps measure how rarely it is asked, not the channel: by its own clock the Telegram copy is
  ~36 s behind the feed.
- **A source's first download** holds its backlog, the ~10 hours already on the page. Those lines
  are kept but marked `backlog = 1`: the minute they were first seen says nothing about how fast
  they came.
- **Size:** about a quarter of a megabyte a day, under 100 MB a year.
- **It never costs an alert:** if the file cannot be written, the log says so once and the alerts
  go on.
- **Reading it:** it is the October headline test's format, so that test's report reads it:
  `python experiments/headline_report.py --db alerts/state/news/headlines.sqlite --out
  alerts/state/news/headline_report.txt --no-prices`. Without `--no-prices` it also checks the
  lines against sharp moves, downloading the candles for the whole span first. (The October test
  called the same sources `fj_rss`, `fj_telegram` and `walter_telegram`.)

### Every notice

How it behaves:
- **Each notice goes once**, even across a restart. Its id is a hash of what it is about.
- **A reminder is never sent after its release.** After an outage, only the latest one still
  ahead goes out ("in 3 min"). The others are recorded as skipped.
- **Stale digests are dropped.** A preview found more than 6 h late (12 h for the week) is not
  sent at all.
- **A result is fresh or it is not sent.** A number is asked for for 3 hours, because FRED can post
  an hour late. One that arrives more than 60 minutes after its release still goes, but only if
  the monitor was already waiting for it; the same number found after the PC was off is old news
  and is not mailed.
- **A release no source will ever answer** (ISM) does not hold up the rest of its group: CPI goes
  as soon as CPI is in.
- **News problems never stop candle alerts.** A failing or broken calendar only produces an
  error in the log.
- **Volume:** about 24 emails a week with the shipped settings, measured on 2024's calendar.

**Default coverage:**
- USD from medium up;
- EUR, GBP and JPY from high up;
- also available: AUD, CAD, CHF, NZD, CNY, or `"*"` for every currency not named.

## On the charts

```python
pattern_figure(df, ..., news=load_events(start, end, coverage={"USD": "medium"}),
               news_show="high", news_tz="Asia/Karachi")
```

In the lab notebook, set `NEWS` and `NEWS_SHOW` in `notebooks/lab_config.py`. The strip shows:
- **Markers** pinned to the bottom edge, coloured and sized by level.
- **A dotted line** at each critical and high release.
- **Hover:** the time in your zone and in New York, with forecast, previous and, once out, the
  actual and its meaning. US actuals are there from 2022 to the latest release.
- **A dropdown** under the chart, bottom right: `News: critical | high+ | medium+ | all | off`.
- **Legend:** each level is also its own legend entry.

**Rewind** keeps the schedule visible (it was known in advance), but hides each actual until the
moment it came out.
