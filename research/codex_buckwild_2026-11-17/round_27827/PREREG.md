# Round 27827 — separately registered NHL scorer study

## Head coach and selection

R27826 beat a simple count comparator but remained badly calibrated and lacked executable prices. Earlier work repeatedly recycled exposed samples, used weak controls or treated waiting as progress. Individual critiques of every earlier round remain unfinished. Considered: scorer shot volume, possession and clock, coach rotation and fatigue, goalie travel workload, injury-induced usage shocks, and same-game shared opportunity. Select only the scorer volume equation from IDEAS_BANK external-model scan item 7. The equation is the unscored R27823 candidate. Its planned study aborted before scoring; that original protocol and abort disposition remain unchanged.

This is a **new, explicitly exploratory registration after source inspection**, not an independent replication. After the aborted study, an integrity-only diagnostic retrieved and retained the same 50 leaders' 2022–25 game logs, printed three records whose reported goals exceed shots, and did not calculate predictions or scores. The entire data response is exposed by that diagnostic and may contain unprinted outcomes; 2023–25 are held out chronologically from each prediction but not blindly. Independent box-score requests for those three games returned HTTP 403, so no correction or attribution is assumed.

## Frozen population and method

Use only the raw `source_audit.json.gz` held with this preregistration, and prior rink-study `players.csv.gz` from off-feed rounds 69 and 73 and `extra_players.csv.gz` from 74; the latter provide only game IDs for exclusion, not outcomes. Verify all four SHA-256 hashes against this committed preregistration before and after running. Quarantine **all games and history** for each of the three players with at least one impossible goals/shots record: 8479343, 8470794, 8480800. This player exclusion was determined after examining source integrity, including one target-season record; it can bias the sample. No inferred correction. Validate the remaining 47 unique leaders, their 141 player-season responses, season/type, regular-season game IDs and dates, nonnegative integer goals and shots with goals <= shots, minimum 20 appearances in 2022–23, and no duplicate player/game or player/date. Abort without scores if validation fails or input hashes differ. Do not silently amend.

Initialize from 2022–23 and evaluate 2023–24 and 2024–25, excluding all target-game IDs present in the three earlier rink files; those games may supply prior history. Each player uses up to 20 strictly earlier appearances, at least ten, so earlier evaluation-season games can enter later histories. Recorded participation is known retrospectively. Define n prior games, G prior goals, S prior shots. For 1+ goal, compare baseline `1-exp(-G/n)` with candidate `1-exp(-(S/n)*(G+3)/(S+30))`; the 30-shot 10% prior is fixed, not fitted. These are not xG models. No alternate windows, thresholds, subgroups, priors, repairs or sensitivities.

Evaluate paired row-weighted Brier and log loss, clipping only log probabilities to [.001,.999]. Candidate minus baseline; lower favors candidate. Whole-game bootstrap 5,000 draws, seed 27827; percentile 95% intervals, centered two-sided p-values with plus-one correction, Holm across the two metrics. An improvement requires negative difference and Holm p<.05. Report counts, means, hit rate and descriptive [0.70,0.90] band. Game clustering does not cover repeated players, shared dates, the source quarantine or adaptive research. No native ask, depth, fill, fees, contemporaneous lineup or settlement verification: no economic claim, ROI, promotion or live wiring.

## Registration and constraints

Family `nhl|skater_any_goal|prior_shots_shrunk_goal_rate_vs_prior_goals`, sample `NHL-202223-TOP50-POINTS-NONRINK-GOALS-2023-2025`: first scored look; prior R27823 is formally ABORTED, not scored. Commit this preregistration, source archive, audit code and planned manager-ledger look before running the score. Stop if another scored look exists for this family or sample. The as-of A1/A3/A4 protocol remains unfit and unscored under its original 30-slate and coverage gates. No fwd_dec3 gate check, sealed cohorts, live DB, real-bet data, placement code or protected processes.

## Input hashes
cf37cd11982b0e4c7f891ff4da3b9a42268e6c76e3fa44011ed14cfe8311d54e  research/codex_buckwild_2026-11-17/round_27827/source_audit.json.gz
ec1017579a4d8334b4ff1f4cf5cc482eb3536a455e65c70722120847c67d19ea  research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_69/players.csv.gz
b0e50c1bde4dc974663c4c12e84574274b27bf8df2225e5aabfbf98f10eb816c  research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_73/players.csv.gz
9202e87f35402724ffb52abf28b5ef70a201c5741834582021df89a7ad1632fb  research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_74/extra_players.csv.gz
