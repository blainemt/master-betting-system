# Head-coach review — round 144

Round 144 caught a missing kickoff forecast and kept the study seals intact, but another weather receipt still did not supply a Kalshi price or a settled result. Drill the exact timing boundary and stadium evidence, then score the frozen cohorts when their original release gates actually permit it. A forecast check is not progress on profitability by itself.

**Verdict: NEEDS_FORWARD_DATA.** Four already-open college-total studies are formally reported below; zero new economic preregs or cohorts were opened and zero economic tests scored. No strategy, model coefficient or profitability claim is promoted. [Continuation and coaching](PREREG.md) were committed as `af25451df` before the requests.

| Existing college study | Previously reported enrolled | Status |
|---|---:|---|
| [R136 close-game totals](../round_136/REPORT.md) | 13 on Dec 1 ET; 0 on Dec 2 attempt | Sealed; Dec 3 ET one-shot remains unused. |
| [R137 mismatch totals](../round_137/REPORT.md) | 20 | Sealed. |
| [R138 early-clock totals](../round_138/REPORT.md) | 1 | Sealed. |
| [R139 heavy-favorite totals](../round_139/REPORT.md) | 14 | Sealed. |

These enrollment counts overlap across studies and are not independent. No selections, scores, final exact-contract settlements or frozen holdout datasets were inspected. Each college study requires noon PT Dec 5 **and** every selected contract settled before outcome access; authenticate terms before scoring. Their one- to three-date pilot designs cannot meet the 10-date inference gate. Two comparisons per study were planned, but **m=0 tests run this round**; effect, confidence interval, p and BH/BY q are unavailable. A formal report is not a score or retirement.

## NFL09 forecast horizon and guard

At **5:46 AM PT Dec 1**, the fresh public schedule still listed Dallas at Seattle at **5:15 PM PT Dec 7**, Lumen Field, `indoor=false`, non-neutral and pregame. The [NWS response](weather_receipt.json) ended at **5:00 PM PT**, so **zero hourly periods** covered the scheduled kickoff; it falls 15 minutes after the forecast horizon. The interval ending at 5:00 PM was not substituted. No new forecast-qualified game, Kalshi total ask, displayed depth, fill or outcome was enrolled. This check does not establish the study's cumulative enrollment. The unchanged NFL09 requirement remains at least 40 qualifying outdoor games with an actual forecast at least three hours before kickoff, a native under ask and positive one-sided 90% lower bound after fees and +1¢ stress.

The [weather audit](weather_audit.py) fails closed on overlapping kickoff periods, late or future timestamps, timezone-naive values, malformed intervals and unsupported wind units; ranges crossing the 10 mph threshold remain ambiguous. [Tests](test_weather_audit.py) passed 16 synthetic cases and independently confirmed the prior round's zero coverage. [Verification](verification.json) checked current raw response hashes, lengths, receipt order and coverage; it does not authenticate schedule accuracy, historical issuance or exchange execution. One initial test launch failed because of a working-directory path error before files were created; after correcting the path all 17 cases passed. These checks neither prove a strategy nor validate every possible forecast payload.

The [venue's own facts](https://www.lumenfield.com/venue-info/stadium-history-facts) say its roof protects 70% of seats; the [Seahawks seating guidance](https://www.seahawks.com/game-day/frequently-asked-questions/mobile-view) also describes some uncovered seating. Neither source directly establishes field-level wind or an exact roof-exposure classification for the game. ESPN's `indoor=false` is useful but insufficient on its own to authenticate playing-field exposure. NWS [describes](https://www.weather.gov/documentation/services-web-api) its hourly products as grid forecasts; grid wind is not necessarily field-level wind. The source timestamps establish the contents of a received response, not independent historical subscriber receipt.

**Next drill:** independently establish field exposure and obtain a fresh schedule and a forecast interval actually containing kickoff. A valid forecast alone cannot enroll a paper under: record the exact native contract, rule wording, timed executable ask and size under the existing NFL09 protocol. Use R136's Dec 3 ET attempt only as originally specified. After Dec 5 noon PT and all settlement, authenticate and score R136–139 unchanged; do not use interim results to open or tune another study.

## Scoreboard and boundaries

[Round scoreboard](SCOREBOARD_ENTRY.md): newly settled NFL and NCAAB legs **0**, model-versus-ask log loss, calibration and fee-adjusted ROI including +1¢ all unknown; other sports unassessed. Round-built 750x+ paper constructions / authenticated maker prices / positive-EV constructions / settled / hits: **0 / 0 / 0 / 0 / 0**. Daily totals, joint model probability and maker haircut are unknown. Gross 750x and 1000x break-even chances are **0.133333%** and **0.100000%**, before costs. No fill or joint edge can be inferred.

The five requested Firecrawl-sourced trends and their mechanical era tests were not completed: required shared credit accounting and catalog changes are outside this round's allowed write scope, and no billed Firecrawl call was made. The free historical public splits, independently issued stadium-representative archive, MLB field wind and verified free sharp closes remain gaps. No [LIT→OURS] finding is confirmed. Five proposed blind spots and an original conjecture remain in the local coaching board because shared feature/playbook files are outside the authorized paths. [Archive coverage](archive_coverage.json) records 752 main-loop reports read as bytes, not 752 individual critical reviews. Paper only; no bets, orders, RFQs or tickets; no protected service changes.
