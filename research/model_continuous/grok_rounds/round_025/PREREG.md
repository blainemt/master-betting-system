# Round 025 PREREG — NHL quiet-game selection (total, goalie, pace) for all-NO stacks at real 250x/500x/1000x + same-game markup check
Paper only. Written and committed BEFORE any round 025 ticket is built or any outcome by signal is looked at. Blaine's 50x–1000x targets are an idea being tested, not a rule. A miss is a selection problem: the report names the games and legs that busted and the signal that would have avoided them.

## Data (read-only, already on disk; nothing fetched)
- Legs: round_017/rows_exposed.csv, age_h <= 3 (same cohort as rounds 020–024). NHL only: KXNHLPTS k>=2 NO (high-alt, "A-NHL") and KXNHLAST NO (assists, all k). Low rungs (KXNHLPTS k=1) EXCLUDED everywhere. NO ask in [.80, .97]. Pool built exactly like round 024 HY (tier 1 = .80–.88 picked closest to .84, tier 2 = .88–.97 closest to .88, one rung per (date, series, player)).
- Game lines: data/game_lines.db (opened mode=ro), NHL DraftKings total, is_open=1 ("open" field). Joined to legs by ESPN event id in source_url. Lines exist from Oct 21; legs before Oct 21 have no line and are excluded from all selection arms (and from the matched comparator).
- Goalies: data/lineups.db (mode=ro) dfo_lines positionIdentifier='g1' (DailyFaceoff projected starter), earliest capture per (snapshot_day, team), used only if captured before tip. Coverage ends Dec 11.
- Results for pace/goalie history: game_lines.db game_results (final scores), strictly BEFORE the game's date.
- Markup (primary): round 021 fit, log M = 0.143 + 0.0097 × legs. Payout = min(exp(Σ −log ask − log M), 1000). Sensitivity only: round 024 exploratory concentration fit log M = 0.161 + 0.0065 legs + 0.040 + (−0.163 if <=3 games) + 0.0246 × legs-per-game.
- Held-out: Dec 15 NOT scored. rows_exposed.csv and daily/ end Dec 14; round_017 settled JSONs hold Dec 15 settlements but no placement-time asks, and placement asks live only in snapshots.db (off limits). Nothing fetched.

## Game signals (all pregame, all computed per NHL game)
- T (total): open total line + novig P(over) shift: E = line + (p_over_novig − 0.5). Lower = quieter. (Lines are only 5.5 or 6.5, so the price shift breaks ties.)
- P (pace): mean of the two teams' prior-game average total goals (goals for + against, games strictly before the date, >= 3 prior games each, else missing). Lower = quieter.
- G (goalie): mean over the two projected starters of a prior goals-against proxy = team goals allowed in prior games where that goalie was the DFO g1 (>= 3 prior such games, else that team's prior GA/game). Secondary goalie flag: backup starting = today's g1 is not the team's modal g1 in prior snapshots (>= 3 prior). Lower GA proxy = quieter.
- Q (combined): mean of the available z-scores of T, P, G (z over all scored games). Requires T present. Missing P/G just drop out of the mean.

## H1 — game level (does the signal pick games where the NO stack cashes?)
For each NHL game with T present: (a) leg R_g = Σ NO wins / Σ NO asks over the game's NHL HY pool legs; (b) joint stacks: lowest-ask-first first K legs, K in {10, 20}: hit = all K NO won, R = Σ hit / Σ Π asks; (c) sanity: Spearman of each signal with actual total goals. Compare quiet tercile vs loud tercile of each signal (T, P, G, Q), date-clustered bootstrap (2,000). SUPPORTED if the quiet/loud ratio CI is entirely > 1 for Q at K=20; REFUTED if entirely < 1; else INCONCLUSIVE.

## H2 — tickets (primary): QS quiet stack vs NR random NHL games, same game count, paired
Per date with >= 2 NHL games with T: 200 draws; each draw ng in {1, 2} (50/50). Builds, all NHL-only HY lowest-ask-first leg order, real post-markup bands 250x (200–320), 500x (400–640), 1000x (800–1280), up to 30 build attempts per band:
- QS: the ng quietest games by Q.
- NR: ng random NHL games on the date (comparator, paired by draw).
- QT / QP / QG: ng quietest by that single signal (secondary).
- LS: ng loudest by Q (monotonicity check, secondary).
- HY24: round 024 HY (all sports, random 1–3 games), reference only.
Metrics: built share, legs, hits (hitting slates), R_adj = hits / Σ(1/pay) with date-clustered CI, $1 P&L. Primary call per band: paired QS − NR $1 P&L (pairs where both built; also built-share difference). SUPPORTED if CI > 0, REFUTED if CI < 0, else INCONCLUSIVE. QS R_adj vs 1 reported per band.
Main seed 25; stability seeds 2501–2505 for QS and NR at 250x–1000x (SIGN-STABLE if QS − NR point > 0 in >= 4/5 and pooled same sign).

## H3 — real price: same-game NHL stacks in the real fills
From data/real_kalshi_combos.jsonl (round 021 parser, same 236 priced fills): per fill count legs per game, max legs in one game, NHL same-game legs, share of legs in the top game. Report the max same-game NHL concentration any fill reached, and fit log M on legs + max-legs-in-one-game (+ NHL flag) if >= 10 fills have >= 5 legs in one NHL game. If none resemble a 50–70 leg, 1–2 game NHL stack (>= 25 legs in one NHL game), say so plainly: the price of these tickets is unknown and the next step needs one real quote, which needs Blaine's go-ahead (not requested here).

## Failure autopsy (required)
For QS tickets that missed: list busting games (date, matchup, total, P, G, actual score) and count busting legs by family (A-NHL k=2, k=3+, AST k=1, k>=2) and by ask band; compare actual goals and signals of cashing vs busting quiet picks; name the signal that would have separated them (exploratory).

## Caveats fixed in advance
All 66 slates are EXPOSED (lines from Oct 21, so ~53 dates in the selection arms). The total line is ESPN's "open" field captured retroactively (timing unverified). DFO goalies are morning projections, not confirmed starters, and stop Dec 11. The markup has never been fit on 1–2 game NHL stacks; that is the deciding unknown. Many cells, no multiplicity correction.
