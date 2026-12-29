# Quirky edges — round 1 report (Nov 25 2026, ~1:40 AM PT)

Blaine (Nov 24, 11:53–11:58 PM PT) asked about the "side of the court decides over/unders" video, asked me to use Firecrawl to find more quirks like it, to invent my own, to track recent rule changes, and to make every test apply to this season.
This is paper research only. No orders were placed.

- Preregistration: PREREG.md v1 (commit b4042e65) and v2 (commit 6c39dfcd), both committed before any outcome was computed.
- Code: build_nba.py, tests.py, scorekeeper.py, mlb2026_holdout.py, qv_robust.py (exploratory, post hoc), build_catalog.py.
- Results: results/results.csv, results/qs_results.csv, results/qv_robust.json, results/mlb2026_holdout.json.

**Windows (Blaine's rule).** PRIMARY is 2021-22 to 2024-25, which is where verdicts come from. RECENT OOS is 2025-26. FINAL HOLDOUT is 2026-27 to date (MLB: the 2026 season). Seasons up to 2014 are context only.

**Statistics.** Benjamini–Hochberg (BH) correction runs across all 35 PRIMARY tests in v1. The v2 scorekeeper family (3 tests) gets its own BH correction. Bets are graded at closing lines, one side per game.

## 1. The video: Haralabos Voulgaris, My First Million #674 (YouTube eQF1oLwdWcM, uploaded 2025-02-07; Firecrawl transcript)

**What he says (about 20:30–25:00).**
- The away team picks which basket it shoots at.
- In his era (late 1990s to 2000s), about 27 of 28 road teams put their offense in front of their own bench in the first half. That makes first halves higher scoring and second halves lower.
- Three coaches flipped this: Jerry Sloan (Utah, "the king of this"), Eddie Jordan (Washington) and Byron Scott (New Jersey). Minnesota did it in some games.
- Those coaches put their defense in front of their bench first. That pushed scoring into the second half.
- Late-game fouling and overtime added to the second half too.
- Books priced half totals by roughly halving the full-game total. Their road games went about 9 overs in the first half against 32–33 overs in the second half per 41 games ("you could just print money").
- His explanation: you are "more efficient when your offense is in front of your bench… you can bark out instructions."
- He gave no ROI, stake size or seasons beyond naming the coaches. He bet through a Montreal bookmaker on credit.
- He said "I think most people have figured it out by now." On teams that switch from game to game: "it's probably screwing these gamblers."

**Coverage and decay.**
- The edge was first mentioned publicly in coarser form: books "just split the over/under in half" (Reddit r/sportsbook, 2016; Washington Post, Oct 5 2018).
- Collegeinsider and a Medium piece say books "got smarter and sharpened the lines tied to their totals" and that he lost his edge as a result.
- Wagervoice quotes him saying orientation changed efficiency, not pace.
- **Peer-reviewed confirmation:** Spilker & Deutscher, *Journal of Sport Management* 38(5), published online May 25 2024. They used 8 seasons and 9,308 games. Both teams score more with their offense in front of their own bench. The standard away choice is offense at the bench in the first half, and flipping is better for the away team.
- An X search found no posts specifically on the trick.

**Our test (court side from play-by-play, 2022-23 to 2025-26, 4,920 games).**
- **QV1.** When the visitor attacks the arena's non-usual end in the first half (a "flip"), D = 2H total − 1H total is **+7.9 points higher** (PRIMARY, 1,450 vs 1,940 games, q≈1e-39). In 2025-26 it was **+5.1**. The mechanism replicates today.
- **QV2.** A flip is predictable before the game from the visitor's habit (prior road flip rate). D is **+7.6 higher** in PRIMARY and **+8.6** in 2025-26 OOS. That works out to about −3.2 points in the first half and +4.5 to +5.4 in the second.
- **Nobody hides it any more.** 43% of road games are flips, and 11–14 teams per season flip 60–97% of the time (results/qv_flip_teams.csv).
- **The decisive check (exploratory, run after the results).** I added each visitor's prior road D (the team half-split habit any half-line model uses). The flip effect drops to +2.6 (z=2.4) in PRIMARY and to **−0.08 (z≈0) in 2025-26**. Within the same visitor and season, flip vs non-flip games differ by only +0.1 to +0.7 points.
- **QV3.** Full-game overs in flip games are 52.8% (p=0.05, q=0.26, ROI +0.5%) and 52.3% in OOS. Not a bet.
- **QV4 (backdrop / basket-end shooting).** Arena end effects don't persist from season to season (r=0.16, p=0.14). This matches the earlier bench_side study.

**My take.**
- The effect is real and still large, so Voulgaris's mechanism holds up.
- But it is now a stable, public team habit that shows up in simple team road half splits. A half-line built on team splits, which is standard now, already captures it.
- So "patched" is right. The edge came from books halving full-game totals, not from the bench itself.
- A modern test needs archived 1H/2H lines. We have none, so the lane will capture them going forward.

## 2. Other quirks: QUIRKS_CATALOG.csv (63 rows: 33 found online with source URLs, 30 ORIGINAL) and REGIME_CHANGES.csv (24 rule and structure changes)

**The main new finding: the NBA scorekeeper arena factor (QS1–QS3).**
- Source: van Bommel / arXiv 1602.08754 (2016), which found Utah's scorekeeper generous with assists.
- **Ten years later it still holds.**
  - Arena assist share persists season to season: r=0.62 in PRIMARY (q=2e-7) and r=0.64 in the OOS pair.
  - Visitors' assist share at each arena: r=0.49 in PRIMARY and **0.68** OOS.
  - Blocks: r=0.51, OOS 0.50.
- Visitors are credited more assists in 2025-26 at UTA (+5.9 percentage points of made field goals), BKN (+3.3), MIL (+3.6) and DEN (+2.0). They get fewer at HOU (−4.6), IND (−4.5), ORL (−2.8) and DET (−2.1).
- For a visiting guard averaging 8 assists, ±5 points of share is about ±0.6–0.7 assists, which is big relative to a prop line.
- **Status: OPEN for betting.** No historical assist prop lines exist, so this needs a forward paper test against Kalshi/Dabble assist props. This is the lane's top priority.

**ORIGINAL ideas tested (preregistered).** No edges after BH and OOS.
| ID | Idea | PRIMARY | 2025-26 | 2026-27 | Verdict |
|---|---|---|---|---|---|
| QO3 | NBA crew "whistle index" from PBP foul calls → overs | 55.7%, +6.2% ROI, **q=0.051** | 49.4% | – | **FAILED OOS** (the only BH pass, and it died) |
| QO10 | NBA spreads ≥13 → garbage-time overs | 56.2%, +7.1%, p=0.03, q=0.18 | 54.3%, +3.5% | 8-15 | OPEN / watch (older seasons showed the opposite: 44.8%) |
| QO19 | MLB day game after both teams played at night → unders | 53.1%, p=0.025, q=0.18 | 55.7%, +6.2% | **50.5%, −3.7% (n=553, 2026)** | FAILED HOLDOUT |
| QO13 | NBA first game after All-Star break → unders | 60.9% (n=46) | 57.9% (n=19) | – | watch, too small |
| QO8/9 | NBA Cup point-differential tiebreaker → favorites cover / overs | 47.5% / 51.7% | 51.7% / 41.7% | 46% / 43% | NULL |
| QO1/2/23 | East visitors at Pacific arenas (body clock) | 50.6% / 53.1% | reversed | – | NULL |
| QO4–7, 11, 12, 14–18, 20–22, 24–26 | DST weeks, road-trip ends, altitude after 0 days' rest, matinees, marquee days, NFL holidays/grass/crew chiefs/dome-in-cold, NHL warm-ice months/matinees, Coors, CFB late kicks, CBB November neutrals | – | – | – | all NULL in PRIMARY (QO22 CBB neutral-site unders DECAYED from 54.6% in old seasons to 49.2%) |

**Regime changes (did lines adjust fast?).** Every one says yes, the market adjusted.
- **R1:** NBA unders after the 2024 All-Star break hit 51.2%, then 47.6% the following season.
- **R2/R3:** NFL dynamic kickoff (2024) and touchback-to-35 (2025): weeks 1–6 overs 51.6% and 50.5%.
- **R4:** CFB 2023 clock rule: weeks 1–5 unders 48.5%. This matches the UNLV and UWF papers, which found the market slightly over-anticipated the change.
- **R5:** MLB 2023 pitch clock: overs through May hit 51.0%.
- **R6:** A cross-sport bet in the direction of each season's early scoring shift, days 15–45: 49.1%, OOS 48.6%, holdout 49.9%.
- **MLB 2026 (first ABS year):** unders 49.5%.
- **Not testable with our data yet:** 65-game rule, coach challenges, hip-drop ban, goalie gear, OT rules, portal/NIL churn, bowl opt-outs. The lane will pick these up.

**Big picture, as a playbook claim.** Anything structural and public gets priced within weeks, including rule changes, schedule spots and coach habits. What survives is information the market doesn't model, such as recording artifacts like scorekeeper generosity and physical factors like wind (NFL09). Folklore spots don't survive.

## 3. Data notes
- `historical_trends/data/games_mlb.parquet` has corrupted totals in 2022–2023 (odds values sitting in the total column; the mean "total" is −13 and −47). common.TOTAL_RANGE filters them here. **The historical_trends MLB07 result used those seasons and should be re-run.** This is flagged in the lane MISSION.
- The earlier grading bug (NaN totals counted as losses) was caught and fixed before any verdict; see the commit history.
- NBA 2022-23 odds come from SBR and cover only 664 of 1,230 games.
- Court-side play-by-play for 2026-27 isn't available, so the half tests have no 2026-27 holdout.
- Firecrawl spent 199 credits (101 calls, collector `quirky_edges`). The live balance is 69,824, which is 54,824 above the 15,000 floor. No hidden AI-agent instructions were detected (HIDDEN_INSTRUCTIONS.md has 0 quirky_edges entries).
