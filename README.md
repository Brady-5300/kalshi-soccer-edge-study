# Is there an exploitable edge in Kalshi soccer markets?

*Brady Price · independent quant research · September–November 2026*

**Question.** Can a retail trader with free data and a laptop find a repeatable, positive-expected-value edge in Kalshi's soccer match-winner contracts, after fees and the bid–ask spread?

**Approach.** I built and validated an expected-goals match model, ran it live against Kalshi prices, then tested six separate edge hypotheses against historical Kalshi order-book data (minute-level bid/ask), Betfair Exchange closing odds and bookmaker odds. Every test fixed its decision rule before seeing the result and counted Kalshi's fee and spread.

**Result.** No exploitable edge. The model matched professional bookmakers' accuracy but not better. Kalshi's prices sat within 0.4–0.6 probability points of Betfair's in all 19 leagues tested (about 1,450 matches), down to markets trading only 4,000 contracts. The one real inefficiency found, a slow 1.2¢ drift after lineups are announced, is smaller than the roughly 4–5¢ round-trip cost of trading it. The evidence points to automated market makers quoting every Kalshi soccer market off the sharp exchange.

## Findings at a glance

| Hypothesis | Data | Key number | Verdict |
|---|---|---|---|
| H1. A free-data xG model out-predicts the market | ~800 held-out matches, 2024–26 | Brier 0.1994 vs 0.1983 | No edge |
| H2. Kalshi drifts from the sharp market (EPL) | 50 EPL matches | 0.5 pt average gap | No edge |
| H3. Thinner leagues are mispriced | ~1,450 matches, 19 leagues | 0.4–0.6 pt average gap | No edge |
| H4. Kalshi reacts slowly to lineups | 56 matches, minute data | +1.2¢ drift, −3.7¢ per trade | Real, too small to trade |
| H5. Pre-kickoff price jumps keep moving | 70 matches, minute data | −5.6¢ per trade | No edge |
| H6. The possession favourite rises early in play | 70 matches, minute data | −4.7¢ per trade | No edge |

<p align="center"><img src="research/signal-vs-cost.svg" alt="Every signal found was between −0.2 and +1.2 cents per contract, below the 2.25¢ one-way and 4.5¢ round-trip trading cost." width="640"></p>

*Every signal I found, next to what it costs to trade on Kalshi as a price-taker: half the 1¢ spread plus Kalshi's fee (≈1.75¢ at a 50¢ price) each way. The lineup drift is the only signal that is statistically real, and it covers neither cost line.*

## Background

A Kalshi match-winner contract pays $1 if its outcome happens (home win, draw or away win), so its price reads as a probability. Two costs apply to anyone who buys at the ask and sells at the bid:

- **Spread:** about 1¢ in every league tested, the exchange's minimum tick.
- **Fee:** `ceil(0.07 × p × (1 − p))` per contract, about 1.75¢ at p = 0.50, charged on each trade.

So a strategy that enters and exits starts about 4–5¢ behind, and one that holds to settlement starts about 2–2.5¢ behind. Accuracy is measured with the Brier score (mean squared error of the three outcome probabilities; lower is better). Always predicting league base rates scores about 0.215.

## The model

The research engine is a Java 21 / Spring Boot application ([`kalshi-epl-engine`](kalshi-epl-engine)) that scrapes shot-level data (Understat) and lineups (FotMob), prices every open Kalshi EPL market, logs each prediction next to Kalshi's bid/ask until kickoff, and records the settled result. It ran live during the study and has 188 automated tests.

- **Shot model:** logistic regression on distance, angle, shot type and situation (its own xG, not Understat's).
- **Team ratings:** 30-match cross-season window, 0.96 recency decay, shrinkage toward a prior (with a separate prior for promoted teams), iterative opponent adjustment, and 30% real goals mixed into xG.
- **Match model:** Poisson regression on log attack, log opponent defence and home advantage, then a Poisson score grid to win/draw/loss.
- **Lineup layer:** missing regular attackers cut expected goals by `exp(−0.245 × S)`, where S is their share of team xG (fitted on 2022–24, checked on later seasons).

## Hypotheses and results

### H1. A free-data model can out-predict the market — rejected

Fit on 2020–23 and scored on about 800 held-out matches from 2024–26, the model reached a Brier score of **0.1994**, against **0.1983** for bookmakers' closing odds, a gap within statistical noise. I tested 15 model ideas against that benchmark, each with settings chosen before seeing the held-out seasons. Two improved it:

| Idea | Held-out result | Kept? |
|---|---|---|
| Opponent-strength adjustment | 0.2002 → 0.1994, better every season | Yes |
| 30% real goals in ratings + refit | 0.2000 → 0.1994; favourite bias halved | Yes |
| Calibration layers (temperature, per-outcome) | worse by 0.0012–0.0014 | No |
| Larger shot model (69k shots, chance type) | shot log-loss −2.6%, match Brier unchanged | No |
| Dixon–Coles draw correction | fitted ρ = 0, no change | No |
| Player-based squad strength | −0.00007 (SE 0.00028) | No |
| Rest days, recent-season weighting, retuned windows, in-season scoring level, last-season discount | all slightly worse | No |

Betting the model's own "undervalued" picks against bookmaker odds returned about −1% to −5%, and −8% on underdogs, the bulk of its picks. Live against Kalshi (one weekend, 9 matches) it scored 0.215 to Kalshi's 0.200, and its 5 picks lost. A decomposition of model–market disagreements showed about 35% of them are persistent views of specific teams, mostly the market rating elite clubs higher: information that shot data alone doesn't carry.

### H2. Kalshi drifts away from the sharp market — rejected

If Kalshi's price ever sat below the sharp fair price by more than its fee, buying would be positive-EV without any model. Comparing Kalshi's last minute before kickoff with Betfair Exchange and market-average closing odds (de-margined) for 50 EPL matches: the average gap was 0.5 points at kickoff and 0.6 points a day earlier, no outcome was more than 2 points off at kickoff, and no bet beat Betfair's fair price after Kalshi's fee.

### H3. Thinner leagues are less efficient — rejected

The same comparison across 19 leagues (Oct–Nov 2026, about 1,450 matches). Of about 4,300 outcomes, 8 were priced better than Betfair after the fee, all by under 2 points, and together they lost money.

| League | Matches | Contracts / market | Spread | Gap to Betfair | Brier Kalshi | Brier Betfair |
|---|--:|--:|--:|--:|--:|--:|
| La Liga | 68 | 1,615,670 | 1.0¢ | 0.5 pt | 0.1814 | 0.1818 |
| Premier League | 70 | 1,285,122 | 1.0¢ | 0.4 pt | 0.2049 | 0.2043 |
| Serie A | 78 | 664,417 | 1.0¢ | 0.5 pt | 0.1650 | 0.1657 |
| Bundesliga | 63 | 498,003 | 1.0¢ | 0.4 pt | 0.2019 | 0.2015 |
| Ligue 1 | 62 | 414,540 | 1.0¢ | 0.4 pt | 0.1740 | 0.1738 |
| Liga Portugal | 42 | 183,276 | 1.0¢ | 0.5 pt | 0.1645 | 0.1654 |
| Süper Lig | 61 | 145,386 | 1.0¢ | 0.5 pt | 0.1475 | 0.1483 |
| LaLiga 2 | 107 | 137,459 | 1.4¢ | 0.4 pt | 0.1954 | 0.1953 |
| Eredivisie | 63 | 94,887 | 1.0¢ | 0.5 pt | 0.2164 | 0.2151 |
| Championship | 121 | 78,526 | 1.0¢ | 0.5 pt | 0.2042 | 0.2039 |
| 2. Bundesliga | 63 | 74,083 | 1.1¢ | 0.4 pt | 0.1944 | 0.1945 |
| Belgian Pro League | 54 | 47,746 | 1.1¢ | 0.5 pt | 0.1847 | 0.1850 |
| Super League Greece | 48 | 46,212 | 1.1¢ | 0.4 pt | 0.1425 | 0.1429 |
| Scottish Premiership | 47 | 33,304 | 1.2¢ | 0.5 pt | 0.1848 | 0.1852 |
| Serie B | 89 | 30,647 | 1.1¢ | 0.5 pt | 0.2110 | 0.2106 |
| Ligue 2 | 54 | 27,477 | 1.1¢ | 0.4 pt | 0.1883 | 0.1884 |
| League One | 108 | 14,652 | 1.1¢ | 0.5 pt | 0.1996 | 0.1997 |
| National League | 127 | 12,438 | 1.2¢ | 0.6 pt | 0.1826 | 0.1832 |
| League Two | 36 | 4,045 | 1.2¢ | 0.5 pt | 0.2108 | 0.2123 |

A market trading 4,000 contracts being quoted at the minimum spread and to Betfair's accuracy is the signature of automated market makers pricing directly off the exchange, not of human traders.

### H4. Kalshi reacts slowly to confirmed lineups — real, but too small to trade

Replaying the lineup layer on 56 matches with Kalshi's minute-level bid/ask: Kalshi did not jump when lineups came out, then drifted toward the lineup-implied price by **+1.2¢** by kickoff (SE 0.5¢, in the predicted direction in 6 of 9 signal markets). The engine's live log showed the same drift. But buying at lineups and selling at kickoff lost **3.7¢** per contract in all 9 cases, and strong lineup signals (2+ points) occurred in only 5 of 56 matches. The rule for calling this an edge (profit after fees with the 95% interval above zero, after 40 matches) was fixed in the engine before data arrived.

### H5. Pre-kickoff price jumps keep moving — rejected

Across 70 matches, only 7 had a move of 3¢ or more within 3 minutes in the two hours before kickoff, 5 of them 66–74 minutes out, when team news breaks. After a jump the price did not continue (−0.2¢ after 5 minutes, −1.0¢ after 60). A bot buying one minute after each jump and selling at kickoff lost **5.6¢** per contract in all 7 cases.

### H6. The possession favourite's price rises early in play — rejected

Buying the pre-match favourite (who also had more possession in 56 of 67 matches) just before kickoff and selling at the bid two minutes in lost **4.7¢** per contract, profitable in 1 of 70 matches; in most matches the price hadn't moved at all by minute 2. Using the team that actually had more possession, known only in hindsight, did no better (−4.7¢).

## Conclusion

Kalshi's soccer match-winner markets are efficiently priced for a retail trader. Across every league and time window tested, prices track the sharp exchange to about half a probability point, at the exchange's minimum spread. The small effects that do exist, chiefly the slow post-lineup drift, are measurable but 2–4 times smaller than the cost of trading them as a price-taker. Speed doesn't help either: the market absorbs team news within minutes, through participants with faster data than free sources provide.

Where an edge could still exist for an independent researcher is in markets without a sharper external market to copy, such as weather contracts priced from forecasts, or in providing liquidity rather than taking it.

## Methods and safeguards

- **Held-out testing:** model choices were made on earlier seasons and scored only on later ones (fit 2020–23, select on 2022–24, test 2024–26; rolling refits where relevant).
- **Pre-set decision rules:** thresholds (signal size, sample size, required confidence) were fixed before results were seen, and ideas that failed them were dropped even when they looked good on the test seasons.
- **Real costs:** every trade simulation paid the ask, sold at the bid and paid Kalshi's fee on each trade.
- **Honest error bars:** standard errors clustered by match, since a match's three outcomes aren't independent.
- **Data:** Kalshi public and historical API (minute bid/ask candles, settlements); [football-data.co.uk](https://www.football-data.co.uk) (Betfair Exchange and market-average closing odds); [Understat](https://understat.com) (shots, lineups); [FotMob](https://www.fotmob.com) (lineups, fixtures, match stats).

## Limitations

- Minute candles show the best bid and ask each minute, not every tick or the depth behind them, so sub-minute behaviour and fill sizes are unobserved.
- The live Kalshi log covers few matches; the larger conclusions rest on historical price data.
- Pinnacle closing odds were unavailable after January 2026, so Betfair Exchange closing odds served as the sharp reference.
- Possession was proxied by the pre-match favourite (with a hindsight check), not by a forecast of possession.
- Fees were rounded up per contract, slightly overstating costs (about 0.25¢); no conclusion depends on it.
- Strategies that post resting orders (market making) can't be evaluated from candle data and were not tested.

## Repository

```
research/
  analysis/                 Python scripts for H3, H5 and H6 (see research/analysis/README.md)
  signal-vs-cost.svg        the chart above
kalshi-epl-engine/          the research engine: xG model, ratings, live Kalshi pricing and logging (Java 21, Spring Boot)
data/prediction-log.jsonl   the live log: every prediction next to Kalshi's bid/ask, lineup-time prices and results
```

### Running the engine

Requires Java 21; the project ships its own Maven wrapper, and no API keys are needed.

```bash
cd kalshi-epl-engine
./mvnw spring-boot:run      # Windows: mvnw.cmd spring-boot:run
```

Then open http://localhost:8080. The dashboard shows the model's probabilities next to Kalshi's prices, the live track record, and the lineup-speed measurement. The first scan takes a minute or two while it downloads match data. Run the tests with `./mvnw test`.

Understat and FotMob are read through the same endpoints their own websites use; this project is for personal research use. Nothing here is investment advice.
