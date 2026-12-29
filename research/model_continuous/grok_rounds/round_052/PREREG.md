# Round 052 preregistration (paper only)
Written Dec 16 2026 ~4:27 AM PT before any round 052 scoring. Tenth round under EXPONENTIAL_LOOP.md; ledger read first (as of 8c3be7edc). Blindspots pass 159 (8536a5bf0) read. No messages. No live quote, preview, order or sell. Exposed slates Oct 22 – Dec 14 only. Nothing on Dec 15 or later, no frozen rule. No capture started. Nothing restarted.

## T1 — L24 + L07 rung/ask-bucket ask-shift (descriptive, uses outcomes)
Rebuild round 050 2-game 50x tickets on 6+ game slates (ANCH10, ANCH10H; seeds 50, 5001–5005), record chosen legs, check identical to round 050.
Buckets: rung = (series PTS/AST) × k (1, 2, 3, 4+); ask = no_ask ≤ .84, .84–.90, .90–.93, > .93.
Excess for a bucket = mean over pool legs in that bucket of bust − (1 − no_ask), estimated separately within each half (first ≤ Nov 18, second > Nov 18). Buckets with < 30 legs fall back to the half's series × k excess.
Shift: each chosen leg's ask is lowered by its bucket's half excess (clipped to [.01, .995]); implied hit chance = product of shifted asks × markup; R_adj = hits / Σ implied. Compare raw vs shifted for first half, second half, and the gap. Also report bucket excess by half, and the contribution of each bucket to the change in Σ implied in each half.
Reading: the remaining gap "sits in particular rungs" if a few buckets account for most of the shift and the gap after shifting is small.

## T2 — L07 second-half 2-game 50x without Dec 12 and Nov 23
Round 050 tickets, second half (> Nov 18), 6+ game slates, drop Nov 23 and Dec 12. R_adj with date-clustered bootstrap CI, per seed, both markups. Also without top 2 dates of the remaining set and top-date share of remaining hits. Stays above 1 if the point estimate is > 1 on all seeds under both markups; interval reported.

## T3 — L08 1000x hit dates vs slate goals (outcome check)
Round 049 tickets, 4-game 1000x, ANCH10 and ANCH10H, all dates. List each date with hits, hit count, slate mean goals, and the rank of that date's goals among 6+ game slate dates. Say whether all hit dates are in the lower-scoring half.

## T4 — pregame feature vs hit/miss dates, second-half 2-game 50x on 6+ game slates (new angle)
Pregame-only features, all known before puck drop, from round files / already-used non-protected sources:
- slate mean opening game total: round_025/games.csv 'line' (open total, is_open=1);
- slate share of games with a team on a back-to-back: GF hb/ab (from schedule);
- slate share of games with a non-usual starting goalie (GF BK);
- slate mean leg NO ask (price level of the offered pool);
- slate mean ask age before tip (age_h).
No outcome fields (goals, results).
Outcome for each second-half 6+ game date: per-date R_adj from round 050 tickets (ANCH10 main seed, and ANCH10H), and hit vs no-hit date.
Tests: Spearman of each feature vs per-date R_adj over the 14 second-half dates; mean feature on hit vs no-hit dates; also all 6+ dates as a contrast. Permutation p-values (dates shuffled, 5000 draws). A feature "separates" only if |rho| ≥ 0.5 with permutation p < 0.05 and the same sign in both markups and in the first half. With 14 dates this is exploratory.

## Battery
Pass 158 (without top 2 dates, top-date share) on any surviving lead. Nothing can be SUPPORTED on exposed slates alone given Blindspots 159 (no forward capture).
