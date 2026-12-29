# Round 27815 — NFL game total and quarterback passing joint

## Head-coach review

R27814's fixed QB rushing/sacks adjustment did not clear its Holm threshold; the marginals were imperfect and prices were missing. Prior rounds too often treated repeated gate status, exposed historical outcomes, weak baselines or window changes as progress. A profitable parlay requires measured joint probabilities *and* executable prices; this round addresses only the former. A substantive individual critique of every prior round remains unfinished. The [preregistration](PREREG.md) names five ideas and selects the game-total/passing-under idea from the idea bank.

## Historical result

The protocol and [planned look](../../codex_manager/look_ledger/NFL_R27815_GAME_QB_UNDERS_LOOK.jsonl) were committed as `a8606e70c` before reading the selected outcome records. For each recorded team-quarterback appearance, the event is **41 or fewer total game points and 224 or fewer QB passing yards**. Two Beta-smoothed probabilities use that QB's eight prior recorded appearances, at least five. The comparison is the product of those probabilities against the fixed positive-dependence equation `pq[1+0.5(1-p)(1-q)]`. The 0.5 coefficient was assumed in advance, not estimated. Selection of the QB uses prior attempts among players who actually appeared; it is not an authenticated pregame roster.

The evaluation covers **1,032 team-games in 544 games**, 78 QBs, with 518 team-games in 2024 and 514 in 2025. The joint event occurred **257/1,032 (24.90%)**, versus 21.72% predicted by independence and 24.06% by the candidate. Game-under predictions averaged 39.91% versus 36.72% observed; QB passing-under predictions averaged 51.72% versus 51.84% observed. A game can contribute both teams and the game outcome is shared. The candidate's inclusive 70–90% band had one observation, so no reliability conclusion is possible.

| Metric | Independence | Candidate | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.194342 | 0.193550 | −0.000792 | [−0.002386, +0.000714] | 0.3219 |
| Log loss | 0.590903 | 0.583119 | −0.007784 | [−0.013301, −0.002467] | 0.0116 |

Lower is better. **Log loss meets the preregistered Holm criterion; Brier does not.** Unadjusted percentile intervals use 5,000 whole-game resamples; they do not separately account for repeated quarterbacks or common weeks, uncertainty in the fixed assumptions, or the broad adaptive research program. Imperfect marginals and the weak independence comparator can contribute to the result, so it does not estimate true correlation or validate 0.5.

The equation was fixed before this look and each history uses earlier weeks, including earlier weeks of the evaluation seasons. Those historical records and seasons were previously exposed; they are **not a globally blind holdout**. Actual participation was used retrospectively. Provider revision timestamps, pregame availability, official contract settlement and voids are unverified. There are no matched Kalshi asks, fees, depth, fills or priced tickets. Market log loss, paper ROI and executable edge are unavailable. **No promotion or live wiring.**

## Custody, verification and scoreboard

The [study](study.py) verifies the committed registration, refuses to repeat the scored look, checks the family/sample identifiers, and hashes the seven input files both before and after scoring. [Results](results.json) contain hashes, counts and exact values; the [scored ledger record](../../codex_manager/look_ledger/NFL_R27815_GAME_QB_UNDERS_SCORED.jsonl) records this target's first look. Overlapping game and quarterback records have appeared in other studies; this target uses different sides, and unindexed family overlap remains possible. Three synthetic tests passed for prior-only selection, duplicate and team matching, probability bounds, Holm arithmetic and game clustering.

The [scoped scoreboard entry](SCOREBOARD_ENTRY.md) and appended shared scoreboard record the result. No priced 750x+ ticket or paper hit was produced; its joint EV, fill haircut and ask-based ROI are unknown. Gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x before costs. The shared scoreboard already contained unrelated working-tree edits, so only this round's standalone entry is committed. Broader regrading and the individual critique of all earlier rounds remain unfinished.

The earlier NHL grade/v3, live-clock comparison and player-line reliability work were already completed. The as-of coefficient protocol remains subject to its existing coverage and 30-slate gates. No fwd_dec3 gate check, sealed outcomes, live database, real-bet file, placement code or protected process was accessed. Free disk fell to approximately 5 GiB, below the 25 GB trigger. This round created no bulky derived artifact to compress; no other process's files were changed or deleted.
