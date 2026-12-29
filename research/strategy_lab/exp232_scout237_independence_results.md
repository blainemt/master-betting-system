# Exp 232 results — scout #237 leg independence, back-OOS on Oct 21-Dec 1 Kalshi near-tip ladders (written 8:00 AM PT Dec 9 2026)
Spec exp232_SPEC_scout237_independence.md, sha256 3f0e3549...875 (hashed 7:58 AM PT, before the run). PAPER, read-only. Data: Exp 229 extraction (data/snapshots.db kalshi_ladder_snapshot, latest snapshot per ticker within 6h of start) + Kalshi public GET outcomes cached in exp229_data/event_results.jsonl.

Universe: 54,637 legs at mid .80-.99 (NBA 31,730, NHL 14,431, NFL 8,476), 503 games, 33 dates (Oct 21-Dec 1). Hit 90.05% vs mean mid 90.06%. No CBB in this data.

| cell | games | pairs | approx corr | 95% CI (game-cluster) | joint hit vs product of mids |
|---|---|---|---|---|---|
| M1 same game, different ladder, all | 503 | 3,230,729 | +0.0072 | [+0.0042, +0.0107] | 80.90% vs 80.71% (+0.19pp) |
| M1 NBA | 234 | 2,102,451 | +0.0026 | [0.0000, +0.0053] | +0.37pp |
| M1 NHL | 215 | 477,319 | +0.0149 | [+0.0081, +0.0219] | -0.62pp |
| M1 NFL | 54 | 650,959 | +0.0172 | [+0.0060, +0.0314] | +0.21pp |
| V-237a strict (different player), all | 503 | 3,131,378 | +0.0043 | [+0.0013, +0.0075] | +0.16pp |
| V-237a NBA / NHL / NFL | | | +0.0002 / +0.0105 / +0.0139 | [-0.0022,+0.0031] / [+0.0043,+0.0175] / [+0.0037,+0.0294] | |
| V-237b spread <=6c, all | 503 | 2,699,725 | +0.0073 | [+0.0036, +0.0115] | -0.06pp |
| M2 cross-game same day | 33 dates | 49,990,519 | +0.0002 | [-0.0004, +0.0010] (date-cluster) | 81.27% vs 81.05% |

M3 daily shocks (binomial se, as pre-specified): 3 of 33 days |z|>3 (Nov 1 -3.82pp z -4.56, 9 games; Nov 21 -2.33pp z -3.30; Nov 29 +1.89pp z +3.36); sum z^2 100.9 on 33 df.
POST-HOC (not in spec): with a game-clustered se the max |z| is 1.98, no day >3, sum z^2 31.2 on 33 df. The binomial se treats ~140 legs per game as independent, but rungs of the same ladder are strongly dependent, so it overstates shocks.

Verdict under the locked rules: independence_replicates FALSE (fails only because of M3 days), independence_killed TRUE (same reason), NHL +0.06 adjustment NOT SUPPORTED (NHL corr +0.015, below the 0.03 bar), NBA adjustment NOT SUPPORTED.
Plain reading: the locked kill came from a badly specified binomial day test (a flaw in the scout's own rule, which I copied). The substantive results agree with #237: legs in different games are independent (+0.0002), and legs in the same game are only slightly positively correlated (+0.007 overall, +0.015 NHL, +0.017 NFL, about 0 in NBA once the same player is excluded). The scout's NHL +0.06 is about 4x too big. Multiplying near-tip mids prices >=80% parlays correctly to within a fraction of a pp per pair. This is back-OOS (an earlier window), not forward, and uses mids, not asks.
Confidence that cross-game independence holds: high. Same-game corr small positive (+0.005 to +0.02): moderate. CBB: unknown (not in data).
m: 18 spec cells + 1 post-hoc = 19; m 3,843 -> 3,862.
