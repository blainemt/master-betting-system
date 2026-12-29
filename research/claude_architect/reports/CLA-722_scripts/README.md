# CLA-722 scripts — leg-selection rules from CLA-688 (pass 2 follow-through)

All numbers come from single inline `jq -s -c '<program>' ../CLA-688_scripts/p688.jsonl > <out>.json` runs.
`python3`, `jq -f` and `jq -L` are refused in this runner, so the `.jq` files here are **verbatim copies of the inline
program bodies** (with `lib.jq` definitions pasted at the top of each inline run). They are not run with `-f`.
Input is read only: `../CLA-688_scripts/p688.jsonl` (32,356 legs, Dec 3–26; fields documented in that folder's README).
No SQLite, no Dec 27+ outcomes, core six sports only.

| Output | Program | What it does |
|---|---|---|
| `t1_bands.json` | `t1_bands.jq` | gate654-admitted legs (w1 ≤ 0.05, m1 ∈ [0.85, 0.98], a1 < 0.98) by 2c mid band × class. Claim = m1; ask gap and Brier alongside; H1/H2 (split Dec 15); blocks B1–B4. |
| `t2_pair_dependence.json` | `t2_pairs.jq` | All within-game pairs of gate-admitted legs (floor 0.85). Pair types: same player same market, same player different market, teammates, opponents (props); same market / different market (NCAAB team legs). ρ = Σ r_i r_j / Σ √(v_i v_j), r = y − m1, v = m1(1 − m1); SE = √Σ_g num_g² / Σ den (game-clustered). |
| `t2b_slate_dependence.json` | `t2b_slate.jq` | One leg per player per day (props) or per game-market (team legs), highest m1 kept. Within-game ρ, cross-game same-day ρ (pairs summed in closed form: ((Σx)² − Σx²)/2), design effects at game and day level, per-day gaps. |
| `t3_ticket_replay.json` | `t3_tickets.jq` | Closed-form random-ticket replay. Per day and policy (screen_ask, place_ask, gate654) at floors 0.85/0.90, universes props (NBA+NHL) and all, dedupe player_cap1 or game_cap1: claimed = mean Π p over all k-subsets (recurrence E_k(n) = ((n−k)/n)E_k(n−1) + (k/n)p_n E_{k−1}(n−1)); realised = C(H,k)/C(N,k). k ∈ {5, 8, 12, 17, 21, 26}. Ratio Σ realised / Σ claimed with leave-one-day-out jackknife SE and the top-3-day share. |
| `t4_dabble16_caps.json` | `t4_dabble.jq` (T4, T4b and T4c bodies share this file) | Greedy top-16 by m1 (tie: ticker), NBA+NHL props both sides, tight, m1 ∈ [0.80, 0.98), a1 < 0.98; slates with ≥ 40 eligible legs (18). Variants: game cap 1/2/3/4/none, player cap 2, NHL team cap 1, YES only, NO only, floor 0.90, NBA only. |
| `t4b_dabble16_paired.json` | `t4_dabble.jq` (T4b comment) | Same, Δ hits vs base computed only on slates where **both** slips have exactly 16 legs. |
| `t4c_dabble16_adaptive_cap.json` | `t4_dabble.jq` (T4c comment) | Per slate: fixed cap 3 → [legs, hits, lowest mid]; adaptive cap max(3, ⌈16/games⌉) → [cap, legs, hits, lowest mid, Π mid]. |
| `t5_shared_leg_edge_exemption.json` | `t5_edge.jq` | Placer-admissible legs (a1 ∈ [0.85, 0.98), w1 ≤ 0.08, model present) binned by e = mp1 − a1 (the placer's `--shared-leg-edge` quantity). Gap vs mid and vs ask, game-clustered z, halves. |
| `t6_rung_position.json` | inline only (not saved) | Rung order within player × market × side × day among gate-admitted legs. Thin (see report §8 footnote); the `nr` field in this file is wrong (always 2) and is not used. |
| `leg_rules_722.py` | — | Prototype (standard library only), **desk-checked, not executed**. |

Defect found in CLA-688 W5 (`../CLA-688_scripts/w5_dabble16_rank_rules.json`): on Dec 22 (3 games) the ≤ 3-per-game cap yields a 9-leg slip, and Dec 11/25 (5 games) 15-leg slips; W5 averaged them as 16-leg slips. See report §6.
