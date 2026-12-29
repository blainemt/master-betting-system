# Round 026 PREREG — player-level "drop the bust-prone skaters": 2-game NHL all-NO HY stacks without first-line / PP1 forwards vs random 2-game NHL stacks at real 250x/500x/1000x (paper)
Written Dec 16 2026 ~12:55 AM PT, before any round-026 ticket is built and before any outcome is split by role. Only a coverage check (role match rate, no outcomes) was run first: 98.8% of Kalshi NHL player names appear in DFO; 98% of Nov–Dec leg rows have a pregame DFO capture within 3 days (Oct 26%).
Paper only. No fetches, no quotes, no orders, no sells, no messages. Blaine's 250x/500x/1000x targets and his "who has an off game" idea are ideas being tested, not rules. A miss is a selection problem.

## Data (read-only)
- Legs: round_017/rows_exposed.csv, same NHL HY pool as round 025 (KXNHLPTS k>=2 and KXNHLAST, no PTS 1+, age_h<=3, tier 1 NO ask .80–.88, tier 2 .88–.97, one rung per player/series/date). Dates end Dec 14; Dec 15 NOT scored (no placement asks outside snapshots.db).
- Roles: data/lineups.db dfo_lines (mode=ro). For each leg: the player's latest DFO capture with captured_at < game tip and within 3 days of tip (pregame only). Name match: ASCII-folded, letters only, lowercase.
- Markup: primary round 021 fit, log M = 0.143 + 0.0097 x legs. Sensitivity: round 025 concentration fit, log M = 0.099 + 0.0063 legs + 0.0156 max-legs-in-one-game + 0.098 (hasNHL); extrapolated past max 31 legs/game, flagged.
- snapshots.db, master.db, odds_hist.db, pm.db not opened.

## Roles (from that capture)
- D = player in group d1–d4. F = player in f1–f4 (or in pp1/pp2 and not D).
- TOP = forward in f1 or on pp1.
- D_PP = defenseman on pp1 or pp2. D_NOPP = defenseman with no PP role.
- F_PP2 = forward in f2–f4 on pp2 only. F_LOW = forward in f2–f4 with no PP role.
- UNK = no pregame capture, not in a skater group (IR/scratch), or unmatched.
- REFILL = F_LOW ∪ D_NOPP.

## Game eligibility
A game is eligible if both teams have a DFO capture before tip within 3 days. Dates need >= 2 eligible games with HY legs.

## Builds (same 2-game pair per draw; 200 draws/date; tier-1-first random order; band by round-021 post-markup payout: 250x [200,320], 500x [400,640], 1000x [800,1280]; payout capped 1000; up to 30 build attempts)
- NR (comparator): full HY pool of the 2 games.
- DP (primary): pool minus all TOP legs (all HY legs are PTS 2+/AST, so every TOP leg drops); REFILL legs first (tier 1 then tier 2), then F_PP2 / D_PP / UNK only if still short.
- DS (strict): REFILL legs only.
- TF (contrast, exploratory): TOP legs first, then everything else.

## Hypotheses and calls (date-clustered bootstrap, 2000 resamples, seed 2626; 95% CI)
- H1 (leg level, checked first): R = NO wins / Σ NO ask by role, and by role x family. Prediction: TOP R < REFILL R. Call on ratio TOP/REFILL: REFUTED-for-idea if CI > 1; SUPPORTED if CI < 1; else INCONCLUSIVE. Also busted-leg rate by role.
- H2 primary: DP − NR paired $1 P&L at 250x on draws where both built. SUPPORTED if CI lower > 0, REFUTED if CI upper < 0, else INCONCLUSIVE. Secondary: same at 500x and 1000x; DS − NR; TF − NR; R_adj (hits / Σ 1/payout) per arm; built-share difference.
- Seeds 2601–2605 (DP, NR): SIGN-STABLE if paired diff > 0 in >= 4 of 5 and pooled DP R > NR R; SIGN-STABLE-NEG if <= 1 of 5 and pooled DP < NR; else UNSTABLE.
- Sensitivity: same tickets re-priced with the concentration markup.

## Autopsy (preregistered)
DP misses: busted legs by role and family; top 25 busting legs with role; median busted legs; near-miss share (1 or 2 busts). Draws where NR hit and DP missed (and vice versa): which legs decided it. For each named miss: why (game goals) and which pregame signal would have avoided it.

## Not a promotion
Everything is exposed data. No live ticket change from this round regardless of result. Frozen held-out arms unchanged.
