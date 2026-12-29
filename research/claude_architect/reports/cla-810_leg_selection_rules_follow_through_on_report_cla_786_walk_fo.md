# CLA-810: Leg-selection rules, follow-through on CLA-786 (walk-forward validation of the CLA-756 cross-sport transfer of the CLA-724 rules), pass 3

Claude Architect, Worker 2. Written 2026-12-28, 12:00–12:50 PT. This is research, specification and an **unexecuted** prototype only. No bets were placed and no RFQs were created or accepted. No SQLite, `-wal` or `-shm` file was opened. No production code, daemon, commit or push was touched.

**Scope.** Only the six core sports: NBA, NFL, NHL, NCAAB, NCAAF and MLB. NCAAB stays excluded from every live-eligible cell (it is a control only). MLB has no December Kalshi legs, and NFL/NCAAF have too few legs for fold tests, so those three sports get rules and specifications, not new results.

**Method.** The runner asks for approval on `python3`, so every number comes from inline single-line `jq` programs over JSONL files. Filters, programs and check values are in `CLA-810_scripts/README.md`. The prototype `CLA-810_scripts/cla810_leg_rules.py` was desk-checked and **not run**.

**Holdout.** Every pass filters first on `date < 2026-12-27` and on a ticker date token of `26DEC01`–`26DEC26` (placed legs), on `d < 2026-12-27` (tracker legs), and on `sd < 2026-12-27` (pool snapshots). No Dec 27+ leg or outcome was printed or used.

**Folds.** These are the same as CLA-786: F1 = Dec 1–9, F2 = Dec 10–18 and F3 = Dec 19–26. Walk-forward cells learn parameters only from earlier dates or folds.

**Personas.** Devon built the tests. **[Maya]** marks red-team notes. **[Sora]** marks cross-domain ideas.

---

## 0. Bottom line

**Verdict: 0 promotions. One construction proposal goes to Blaine (X810-1: drop the placer's model-gap exemption from the shared-leg cap). Two new shadow fields (S810-1 copy-heavy leg, S810-2 96–98c band). The CLA-786 rule card stands. This pass adds the population and construction tests CLA-786 could not run.**

CLA-786 tested its rules on **placed** legs, which is the builder's own subset (the M-1 lesson). Its open questions were these:

- Is the copy tax real?
- Are the band rules a property of the market or of the placer?
- Is NBA game clustering a population effect?
- Do exposure caps cost reach?
- What can 100x–1000x rungs and Dabble 16s actually be built from?

This pass answers each one with eight new tests (N1–N8):

1. **The copy tax is exposure concentration, not a leg-probability signal (N1, N2).**
   - Legs that ended up on 10 or more tickets missed 10 times against 4.6 expected (46 unique legs, Poisson P(≥ 10) = 0.020). 43 of those 46 legs are in F3.
   - The 4–9-ticket bucket does not keep its sign by fold: +3.6, −5.1 and −0.7 pp.
   - Capping each leg's appearances on card-compliant sub-tickets leaves realized ÷ expected flat:

     | Appearance cap | Realized ÷ expected wins |
     |---|---:|
     | 1 ticket | 0.96 |
     | 2 tickets | 0.97 |
     | 3 tickets | 0.99 |
     | No cap | 1.00 |

   - Ticket-level miss dispersion is D = 0.72–0.83, so there is no within-ticket positive correlation.
   - **The shared-leg cap is a variance rule: EV-neutral, and correct to keep.**
2. **The placer's model-gap exemption admits legs that are only at the ask (N3).**
   - `fast_parlay_placer.py` lets a leg exceed the 2-ticket shared-leg cap when `model_p − side_ask ≥ 0.05`.
   - On 84 unique placed legs with that gap, the hit rate was **86.9% against an ask of 87.6% and a model of 94.2%**.
   - Brier scores 0.119 for the model against 0.113 for the ask, and the sign is not stable by fold (−1.5, −9.4, +4.4).
   - **X810-1: remove the exemption.** This independently replicates CLA-722's proposal K8. CLA-722 found exempt legs hit 0.858 against an ask of 0.880 and a model of 0.950, on 754 legs. This pass adds unique legs and a fold split.
   - This is a proposal only; Blaine decides, and no code was touched.
3. **On the tracker population, the mid is the leg probability in every band (N4).**
   - Expanding-window band offsets learned from earlier dates make out-of-sample Brier **worse in 11 of 12 cells**, by 0.5 to 5.5 × 10⁻⁴. The only cell that improves is NBA NO at 98–99c: 34 legs, −0.9 × 10⁻⁴.
   - The 96–98c NBA prop-NO band is −1.0 pp against the mid (SE 0.9, 495 legs) and negative in all three folds (−1.3, −0.6, −1.4). That is a third of the placed-set −3.7.
   - It is logged as S810-2. **No haircut on `p_leg`.**
4. **There is no NBA game clustering in the population. NHL team clustering replicates (N5).** With one leg per player at mid 85–98c:

   | Sport and side | Team D | Game D | By fold |
   |---|---:|---:|---|
   | NBA NO | 1.03 | 1.00 | — |
   | NBA YES | 1.06 | 0.97 | — |
   | NBA, both sides | 0.93 | 0.88 | All folds 0.84–1.16 |
   | NHL NO | **1.66** | 1.56 | — |

   - **NBA needs no game cap beyond one leg per player. C3 (one NHL NO per team) stays.**
5. **Exposure caps tighter than one per player and C3 destroy reach without buying accuracy (N6).** These are synthetic disjoint tickets on the tracker population, 19 dates:

   | Policy | Rule | 10x tickets | Realized ÷ expected at 10x | 100x tickets |
   |---|---|---:|---:|---:|
   | P0 | No caps | 323 | 0.88 | — |
   | P1 | One per player | 321 | 1.09 | 148 |
   | P2 | P1 + C3 | 316 | 1.27 | 142 |
   | P3 | ≤ 2 legs per game | 189 | — | 5 |
   | P4 | 1 leg per game | 2 | — | 0 |

   - P3 builds no 1000x ticket.
   - Ticket D is 0.81–0.99 under every policy.
   - **Game caps fail on reach (CAP-1x).**
6. **For Dabble 16s, rank by mid with one leg per player and at most 3 per game. A tighter game cap is infeasible (N7).**
   - Top-3 slips per date (45 slips, mean mid 95.7): **15.18 hits against 15.32 expected**. All 16 hit on 20 slips against 22.9 expected.
   - The 0.14-hit shortfall is the S810-2 band effect.
   - A one-per-game cap built 16-leg slips on only 5 of 19 dates and gained nothing (15.20 against 15.45).
7. **Reach is still the binding constraint (N8).**
   - At a mean ask of 0.96 (a `*PROT` 96c+ book), a 100x ticket needs **113 legs** and a 1000x ticket **169**.
   - On 13 December dates, the live-eligible placed classes (`*PROT` 96c+, team lines, total NO) could have reached 100x on only **3 dates** even if every leg went on one ticket.
   - Those 465 legs missed 34 times against 40.4 expected, so they are not worse than the ask.
   - **Rule: post the reachable multiple or skip the rung. Never relax a class veto to reach a posted target.**

---

## 1. What this pass adds (no repeats of CLA-786)

| # | New test | Data | Question CLA-786 left open |
|---|---|---|---|
| N1 | Copy tax: residual by total appearances K and by prior-appearance rank, by fold | placed unique legs and ticket-legs | Sora #3 in CLA-786: do legs copied across waves miss more, and is it forecastable? |
| N2 | Appearance-cap replay (cap 1/2/3/none) on card-V sub-tickets; ticket-level D | placed tickets | Is the shared-leg cap EV-neutral? Is there within-ticket correlation? |
| N3 | Model-gap exemption check (`model_p − ask` buckets), by fold | placed unique legs | Does the placer's `--shared-leg-edge 0.05` exemption pick better legs? |
| N4 | Band × side × fold calibration against the last tight mid, plus an expanding-window band offset | 10,814 tracker legs (NBA, NHL) | Is the 96–98c prop-NO deficit a market property or a placed-set artefact? |
| N5 | Team, game and date overdispersion, NBA (new) and NHL, by fold | tracker legs | Does NBA need a game cap? Does NHL C3 hold? |
| N6 | Synthetic disjoint ladders at 10x/100x/1000x under five cap policies | tracker legs | What do caps cost in reach and buy in accuracy? |
| N7 | Synthetic Dabble 16 slips under four cap policies | tracker legs | Which caps are right for 16-leg accuracy? |
| N8 | Legs-needed arithmetic and per-date reach of live-eligible classes | placed legs; pool snapshots | Can 100x–1000x rungs be built from live-eligible legs at all? |

---

## 2. Inputs

| Input | Rows used (pre-holdout) | Role |
|---|---|---|
| `research/loss_autopsy/legs_all.jsonl` | Pregame or no-lead ticket-legs with an ask and a hit or miss grade. Unique legs (earliest placement) at 85c+, NCAAB excluded: 3,353 | N1–N3, N8 |
| `research/claude_architect/reports/CLA-688_scripts/p688.jsonl` → `CLA-810_scripts/t810.jsonl` | 10,814 tracker legs: NBA 9,298 and NHL 1,516; Dec 3–26; 19 dates; `w1 ≤ 0.05`; `m1` in [0.80, 0.99) | N4–N7 |
| `research/claude_architect/reports/CLA-801_scripts/p3_pool_legs.jsonl` | Pool snapshots with `sd < 2026-12-27`. Only Dec 26, 19:19–19:45 PT survives | N8 example only |

`t810.jsonl` fields: `l s mk side g d tip m0 m1 w1 y p gc tm fd`.

- `p` is the player segment of the ticker.
- `tm` is A or B. A means the player segment starts with the first team of the game code, with a 2-letter fallback when the code is 5 characters. The split is 4,672/4,626 in NBA and 730/786 in NHL.

Data limits:

- The tracker carries no NBA or NHL game lines or totals, and no `*PROT` markets. Population tests (N4–N7) are therefore on standard player props, both sides. **These are independence and calibration tests of the market, not live recipes**: the standing orders bar standard YES props and player NO ceilings from live tickets.
- Only one pool date (Dec 26, evening) is pre-holdout in the CLA-801 extract.

---

## 3. N1: the copy tax, walk-forward

**Unique legs** (earliest placement; NCAAB excluded; ask ≥ 0.85; pregame or no lead), by K = number of distinct tickets that carried the leg:

| K | Legs | Misses | Expected misses (Σ 1 − ask) | Hit − ask (pp) | F1 | F2 | F3 |
|---|---:|---:|---:|---:|---|---|---|
| 1 | 2,008 | 188 | 188.4 | 0.0 | 457: −2.0 | 799: +1.3 | 752: −0.1 |
| 2–3 | 895 | 85 | 86.2 | +0.1 | 167: +1.5 | 209: +1.0 | 519: −0.7 |
| 4–9 | 404 | 44 | 37.2 | −1.7 | 48: +3.6 | 137: −5.1 | 219: −0.7 |
| **10+** | 46 | **10** | **4.6** | **−11.8** | — | 3: −24.3 | 43: −11.0 |

**Ticket-legs** by prior-appearance rank (how many earlier tickets already held the leg when this one was placed):

| Prior rank | Ticket-legs | Hit − ask | F1 | F2 | F3 |
|---|---:|---:|---|---|---|
| 0 (first use) | 3,353 | −0.3 | −0.7 | +0.4 | −0.7 |
| 1–2 | 2,180 | −1.3 | +2.3 | −2.2 | −1.8 |
| 3–8 | 1,297 | −3.1 | +3.2 | −4.8 | −2.9 |
| 9+ | 85 | −2.2 | — | −25.0 (3) | −1.3 |

**Reading.**

- The gradient with prior rank (−0.3 → −1.3 → −3.1) is what CLA-786 W9 called the copy effect. It is the K ≥ 4 legs being counted once per copy.
- It is not a forecastable leg feature. F1 runs the other way (+2.3, +3.2), and the 4–9 bucket flips sign F1 → F2.
- The 10+ bucket (P = 0.020) is one regime: F3, in which the placer reused its favourite legs most.
- **[Maya]** K is known only after the wave is built. Prior rank is the pre-bet version, and it shows no stable sign. The copy tax is a **portfolio** effect: one shared miss kills many tickets at once. It does not make any leg less likely to hit.

**Rule consequence.** Keep the shared-leg cap as a variance control (N2 shows it is EV-neutral). Log `sh_leg_ticket_count` (S810-1) and flag K ≥ 10 per slate for review. Do not adjust `p_leg`.

---

## 4. N2: appearance-cap replay and within-ticket independence

Replay of card V:

- **Card V filter** (CLA-786 §6.1): not NCAAB, ask ≥ 0.85, no `*PROT` < 96c, no standard YES props.
- **C1:** highest ask per player.
- **C3:** highest ask per NHL team among NHL player NO legs.
- **Appearance cap:** each unique leg is kept on at most its first `cap` tickets (by placement time) before C1/C3.
- **Scoring:** only tickets with ≥ 2 kept legs count. W = tickets on which every kept leg hit. E = Σ Π ask.
- **Ticket D:** Σ_tickets (M − E)² / Σ_tickets Σ a(1 − a).

| Cap | Tickets | Mean legs | W | E | W ÷ E | Median multiplier | Ticket D | F1 W / E | F2 W / E | F3 W / E |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| 1 | 134 | 15.9 | 50 | 51.92 | 0.96 | 2.4x | 0.83 | 12 / 14.87 | 12 / 14.83 | 26 / 22.21 |
| 2 (placer default) | 160 | 18.5 | 51 | 52.84 | 0.97 | 4.1x | **0.72** | 12 / 14.62 | 7 / 12.25 | 32 / 25.98 |
| 3 | 171 | 19.9 | 51 | 51.59 | 0.99 | 4.2x | 0.75 | 12 / 14.36 | 6 / 10.03 | 33 / 27.20 |
| none | 178 | 22.3 | 44 | 44.08 | 1.00 | 7.9x | 0.83 | 8 / 12.23 | 4 / 7.22 | 32 / 24.64 |

(Without a cap this replica gives 178 tickets with W = 44, while CLA-786's card V gave 164 tickets with W = 52. The difference is the pregame filter and the per-player key used here. The direction of every comparison is the same.)

**Reading.**

- Realized ÷ expected does not move with the cap (0.96–1.00). Capping appearances neither helps nor hurts expected wins. It spreads risk across more distinct legs.
- **Ticket D < 1 in every cap.** Card-compliant legs on one ticket show no positive miss correlation. D below 1 is what you get when true probabilities are more extreme than the asks: 96c+ legs are near-certain, and riskier legs carry the misses.
- So the binding constraint on card tickets is not correlation. It is multiplier: the median is 2–8x (N8).

---

## 5. N3: the placer's model-gap exemption

`FAST_PARLAY_PLACER.md` §4: *"a leg appears in at most 2 tickets of the wave unless `model_p − side_ask ≥ 0.05`"*.

Data: unique placed legs, NCAAB excluded, ask 0.85–0.99, `model_p` present, pregame or no lead.

| `model_p − ask` | Legs | Hit % | Mean ask | Mean model | Hit − ask | Brier (model) | Brier (ask) | F1 | F2 | F3 |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| ≥ 0.05 (exempt) | 84 | 86.9 | 87.6 | **94.2** | −0.7 | **0.1190** | 0.1132 | 51: −1.5 | 9: −9.4 | 24: +4.4 |
| 0.02–0.05 | 350 | 88.6 | 89.2 | 92.4 | −0.6 | 0.1019 | 0.1000 | 129: −1.4 | 112: +2.0 | 109: −2.3 |
| −0.02 to 0.02 | 1,132 | 90.4 | 90.5 | 90.5 | −0.2 | 0.0866 | 0.0866 | 251: −2.5 | 434: +0.8 | 447: +0.2 |
| < −0.02 | 566 | 91.9 | 91.6 | 87.6 | +0.2 | 0.0757 | 0.0740 | 171: +1.7 | 174: −0.2 | 221: −0.6 |

**Reading.**

- The exempt legs hit at their ask, not at the model: −0.7 pp against the ask, and 7.3 pp below the model. In every bucket the ask has the lower Brier.
- This repeats the program-wide result that a model gap is null against the mid (CLA-286, CLA-794 in the index). It also shows the gap is actively harmful when used as an exposure exemption, because it lets one ask-priced leg sit on a third or later ticket.
- CLA-722 reached the same verdict on a different cut of the data: 754 legs, 0.858 hit against an ask of 0.880. That proposal is K8: cap 2, no exemption. Two independent cuts now agree, and neither shows the exempt legs beating the ask in any fold.
- **X810-1 (proposal to Blaine, the same as CLA-722 K8):** set the shared-leg cap's exemption to never (equivalent to `--shared-leg-edge 1.0`), so every leg is capped at 2 tickets per wave. This is a construction rule. It changes no probability or class rule, and nothing was edited.

---

## 6. N4: band calibration on the tracker population

Last tight mid `m1` (w1 ≤ 0.05). Hit − mid in pp, with SE clustered by game.

| Sport, side | Band | Legs | Games | Hit % | Mean mid | Hit − mid (SE) | Brier | F1 | F2 | F3 |
|---|---|---:|---:|---:|---:|---|---:|---|---|---|
| NBA NO | 85–90 | 1,974 | 117 | 88.2 | 87.4 | +0.8 (0.7) | 0.104 | +0.7 | +1.1 | +0.3 |
| NBA NO | 90–94 | 1,596 | 117 | 92.5 | 91.8 | +0.7 (0.6) | 0.069 | +0.5 | +0.5 | +1.1 |
| NBA NO | 94–96 | 651 | 115 | 94.5 | 94.8 | −0.3 (1.0) | 0.052 | +0.4 | −0.6 | −0.4 |
| **NBA NO** | **96–98** | 495 | 113 | 95.6 | 96.6 | **−1.0 (0.9)** | 0.043 | **−1.3** | **−0.6** | **−1.4** |
| NBA NO | 98–99 | 35 | 27 | 100 | 98.1 | +1.9 | 0.0004 | — | — | — |
| NBA YES (standard) | 85–90 | 1,096 | 117 | 89.1 | 87.4 | +1.7 (1.0) | 0.097 | +4.1 | +2.3 | −0.6 |
| NBA YES (standard) | 90–94 | 694 | 117 | 91.6 | 91.6 | 0.0 (1.1) | 0.077 | +0.6 | −0.5 | +0.4 |
| NBA YES (standard) | 94–96 | 143 | 85 | 93.7 | 94.6 | −0.9 (1.9) | 0.059 | — | — | — |
| NBA YES (standard) | 96–98 | 57 | 50 | 98.2 | 96.6 | +1.7 (1.7) | 0.018 | — | — | — |
| NHL NO | 85–90 | 551 | 110 | 87.5 | 87.5 | 0.0 (1.7) | 0.110 | −1.8 | +2.8 | −2.1 |
| NHL NO | 90–94 | 443 | 108 | 92.3 | 91.7 | +0.6 (1.4) | 0.071 | −3.3 | +3.7 | +4.9 |
| NHL NO | 94–96 | 88 | 54 | 95.5 | 94.4 | +1.0 (2.2) | 0.044 | — | — | — |

**Walk-forward band offset.**

- Design:
  - For each date D, the offset = mean (y − m1) over strictly earlier dates in the same sport × side × band, shrunk by n/(n + 100).
  - p = clamp(m1 + offset, 0.5, 0.995).
  - The first date of each cell is dropped.
- Change in OOS Brier against the raw mid (× 10⁻⁴; positive means worse):

| Cell | OOS legs | ΔBrier ×10⁻⁴ |
|---|---:|---:|
| NBA NO 85–90 / 90–94 / 94–96 / 96–98 | 1,908 / 1,555 / 633 / 482 | +0.5 / +0.8 / +1.9 / +1.0 |
| NBA NO 98–99 | 34 | −0.9 |
| NBA YES 85–90 / 90–94 / 94–96 / 96–98 | 1,071 / 677 / 138 / 55 | +1.5 / +1.2 / +2.8 / +1.0 |
| NHL NO 85–90 / 90–94 / 94–96 | 483 / 395 / 77 | +5.5 / +3.3 / +3.6 |

**Reading.**

- On the population, the mid is calibrated in every band to within about 1 pp. The placed-set −3.7 for 96–98c NO (CLA-786 W6) is about three times the population −1.0. Most of it is the placer's selection (M-1 again).
- Every learned offset loses out of sample. **The mid stays the leg probability.**
- The 96–98c NO sign is negative in all three folds. Each later fold's sign was "forecast" correctly by the earlier folds, yet the magnitude is too small to beat the mid in Brier.
- It goes to the shadow as **S810-2** (`sh_band_9698`). It is used only to set expectations for Dabble top slips (§9). There is no `p_leg` change.

---

## 7. N5: overdispersion by unit on the population

Setup:

- One leg per player per date (the highest `m1`), at m1 0.85–0.98.
- D = Σ_u (M_u − E_u)² / Σ_u Σ m1(1 − m1), over units with ≥ 2 legs. D = 1 means independence.

| Set | Unit | Units | Legs | Misses | Expected | D | F1 team / game | F2 team / game | F3 team / game |
|---|---|---:|---:|---:|---:|---:|---|---|---|
| NBA NO | team in game | 234 | 1,502 | 93 | 94.1 | 1.03 | 0.88 / 0.76 | 1.16 / 1.06 | 0.92 / 1.04 |
| NBA NO | game | 117 | 1,502 | 93 | 94.1 | 1.00 | | | |
| NBA YES | team in game | 233 | 1,081 | 97 | 99.0 | 1.06 | 0.87 / 0.80 | 1.13 / 0.96 | 1.06 / 1.06 |
| NBA YES | game | 117 | 1,082 | 98 | 99.1 | 0.97 | | | |
| NBA both sides | team in game | 234 | 1,521 | 83 | 87.5 | 0.93 | 1.00 / 0.90 | 0.94 / 0.84 | 0.88 / 0.94 |
| NBA both sides | game | 117 | 1,521 | 83 | 87.5 | 0.88 | | | |
| NBA both sides | date | 18 | 1,521 | 83 | 87.5 | 1.12 | | | |
| **NHL NO** | **team in game** | 211 | 1,090 | 107 | 110.3 | **1.66** | 2.14 / 2.14 | 1.20 / 1.06 | 1.42 / 1.09 |
| NHL NO | game | 110 | 1,097 | 107 | 111.0 | 1.56 | | | |

**Reading.**

- **NBA:** once there is one leg per player, misses are independent within team and within game in every fold. The largest cell is 1.16 on 18 dates, where the rough SE is about 0.2.
  - CLA-786's placed-set NBA game D of 1.27 is again a builder effect.
  - **No NBA game cap.** C1 is enough.
- **NHL:** team D 1.66 replicates CLA-786 W11b (1.67). It stays above 1 in every fold (2.14, 1.20, 1.42), while game D falls to about 1 in F2 and F3.
  - **C3 (one NHL NO per team) is confirmed again** as the population unit.
  - The tracker has no NHL `*PROT` YES or total legs, so the YES-side team unit and the SG-1 stack stay untested.

---

## 8. N6: synthetic ladders under cap policies (population)

**Design.**

- Universe: per date, the tracker legs at m1 0.85–0.98.
- Legs are taken in a fixed pseudo-random order: the djb2 hash of the ticker, which carries no outcome or price information.
- Each leg is added to the open ticket if the policy allows it. Otherwise it waits in a queue and is retried on the next ticket.
- A ticket closes when Π m1 ≤ 1/T. Tickets are disjoint, so no leg is reused.
- W = tickets on which every leg hit; E = Σ Π m1; D as in N2.

Policies:

- P0: no caps.
- P1: one leg per player (C1).
- P2: C1 + C3.
- P3: P2 + ≤ 2 legs per game.
- P4: P2 + 1 leg per game.

| Policy | 10x: tickets / legs / W / E / D | 10x W ÷ E | 10x by fold W / E (F1, F2, F3) | 100x: tickets / W / E / D | 1000x: tickets / W / E |
|---|---|---:|---|---|---|
| P0 | 323 / 23.3 / 27 / 30.56 / 0.91 | 0.88 | 4 / 6.69, 15 / 14.52, 8 / 9.35 | 161 / 3 / 1.52 / 0.99 | 104 / 0 / 0.10 |
| P1 | 321 / 23.3 / 33 / 30.34 / 0.86 | 1.09 | 5 / 6.63, 16 / 14.48, 12 / 9.23 | 148 / 0 / 1.40 / 0.81 | 86 / 0 / 0.08 |
| **P2** | 316 / 23.3 / 38 / 29.84 / 0.93 | **1.27** | 9 / 6.42, 17 / 14.21, 12 / 9.21 | 142 / 0 / 1.34 / 0.83 | 75 / 0 / 0.07 |
| P3 | **189** / 23.3 / 22 / 17.91 / 0.97 | 1.23 | 1 / 1.91, 15 / 10.71, 6 / 5.30 | **5** / 0 / 0.05 | **0** |
| P4 | **2** | — | — | **0** | **0** |

**Reading.**

- **Reach.** A 2-per-game cap cuts 10x tickets by 41% and 100x tickets by 97%. A 1-per-game cap leaves almost nothing, because a 23-leg 10x ticket needs 12+ games on one date, and a 46-leg 100x ticket needs 23+.
- **Accuracy.** There is no detectable correlation tax under any policy: ticket D is 0.81–0.99.
  - P0 against P1 (27 against 33 wins) is the only hint of a same-player stacking tax, and it sits inside Poisson noise (SE about 5.5).
  - Walk-forward choice: pick the policy with the best W ÷ E on F1 + F2 and score it on F3.
    - On F1 + F2, P2 is 26 / 20.6 (1.26) and P1 is 21 / 21.1 (1.00), so P2 is chosen.
    - On F3, P2 is 12 / 9.21 (1.30), and P1 is the same, 12 / 9.23.
  - C3 costs 2% of tickets and is free in accuracy, so keep it.
- **100x and 1000x.** At E ≈ 1.4 and ≈ 0.08 expected wins, zero wins are expected (P(0) ≈ 0.25 at 100x). These rungs cannot be validated at the ticket level on 19 dates; they inherit leg calibration and D. That is why D, not W, is the right ladder monitor.

---

## 9. N7: synthetic Dabble 16 slips (population)

**Design.**

- Universe: per date, tracker legs at m1 0.85–0.99.
- Legs are sorted by m1, highest first, which is the accuracy-first rank.
- 16-leg slips are filled greedily under the policy, and conflicting legs are queued for the next slip. Slips are disjoint, and every slip has exactly 16 legs.

Policies (all one leg per player):

- D1: ≤ 3 per game.
- D2: ≤ 2 per game.
- D3: 1 per game.
- D4: D1 + C3.

| Policy | Top slip per date: n / hits / expected / all-16 / expected all-16 | Top-3 slips per date: n / hits / expected / all-16 / expected / ≥ 15 hits | All slips: n / hits / expected / all-16 / expected | Mean mid (top 3) | Games per slip |
|---|---|---|---|---:|---:|
| **D1** | 15 / 15.33 / 15.45 / 7 / 8.71 | 45 / **15.18** / **15.32** / **20** / **22.94** / 38 | 414 / 14.58 / 14.52 / 106 / 101.73 | 95.7 | 8.2 |
| D2 | 13 / 15.31 / 15.43 / 5 / 7.41 | 39 / 15.15 / 15.29 / 15 / 19.50 / 32 | 368 / 14.59 / 14.53 / 85 / 90.89 | 95.6 | 9.6 |
| D3 | 5 / 15.20 / 15.45 / 2 / 2.87 | 15 / 15.20 / 15.35 / 6 / 7.74 / 12 | 89 / 14.97 / 14.85 / 29 / 28.85 | 95.9 | 16.0 |
| D4 | 14 / 15.29 / 15.48 / 6 / 8.31 | 42 / 15.19 / 15.35 / 19 / 21.99 / 34 | 408 / 14.59 / 14.52 / 104 / 100.29 | 95.9 | 8.7 |

D1 top-3 by fold (n / hits / expected / all-16 / expected): F1 18 / 14.83 / 15.13 / 6 / 7.49; F2 18 / 15.50 / 15.42 / 11 / 10.11; F3 9 / 15.22 / 15.49 / 3 / 5.35.

**Reading.**

- Across all slips (mid about 90.7), realized matches expected: 14.58 against 14.52 hits, and 106 against 101.7 all-16. Independence and mid calibration carry over to 16-leg slips.
- The **best** slips underperform slightly: −0.14 hits per slip, and 20 all-16 against 22.9.
  - That is the S810-2 effect: the top of the board is 96–98c legs running about 1 pp below their mid.
  - Ranking by mid is still right, because those legs still have the highest *absolute* hit rate (95.6% against 94.5% for 94–96c).
  - Set expectations with mid − 1 pp on 96–98c NO legs. Do not change the order.
- **Game caps:** D2 and D3 lose slips without raising hits. D3 can build a 16-game slip on only 5 of 19 dates. **Keep at most 3 per game.**
- **[Maya]** These are standard props, both sides, from the tracker, not Dabble's own board. Dabble grades end Dec 11 (CLA-786), so this is the closest available test. Blaine places Dabble slips himself.

---

## 10. N8: reach (combo multiplier efficiency)

### 10.1 Legs needed for a posted multiple: n = ln(M) / (−ln p̄), with independent legs at mean probability p̄

| p̄ | 100x | 250x | 500x | 1000x |
|---:|---:|---:|---:|---:|
| 0.85 | 28.4 | 34.0 | 38.3 | 42.6 |
| 0.90 | 43.8 | 52.5 | 59.0 | 65.6 |
| 0.93 | 63.5 | 76.1 | 85.7 | 95.2 |
| 0.95 | 89.8 | 107.7 | 121.2 | 134.7 |
| **0.96** | **112.9** | **135.3** | **152.3** | **169.3** |
| 0.97 | 151.2 | 181.3 | 204.1 | 226.8 |
| 0.98 | 228.0 | 273.4 | 307.7 | 342.0 |

### 10.2 Per-date reach of live-eligible placed classes

Classes: `*PROT` YES 96c+, team YES, team or spread NO, and total NO. Unique legs, NCAAB excluded, ask 0.85–0.99. The maximum multiple assumes **every** leg goes on one ticket, before the per-game total and spread dedupe, so it is an upper bound.

| Date | Legs | Mix | Mean ask | Max multiple | Hits / legs |
|---|---:|---|---:|---:|---|
| Dec 2 | 14 | team YES 14 | 89.4 | 4.8x | 13 / 14 |
| Dec 3 | 32 | team NO 31, team YES 1 | 90.5 | 25.1x | 26 / 32 |
| Dec 4 | 16 | team NO 16 | 90.2 | 5.3x | 16 / 16 |
| **Dec 8** | 79 | team NO 54, team YES 13, total NO 12 | 90.8 | **2,166x** | 76 / 79 |
| Dec 9 | 7 | team NO 7 | 91.0 | 1.9x | 6 / 7 |
| **Dec 11** | 50 | team NO 13, total NO 37 | 90.4 | **162x** | 45 / 50 |
| Dec 12 | 1 | — | 88.0 | 1.1x | 1 / 1 |
| Dec 16 | 16 | team NO 9, total NO 7 | 92.5 | 3.5x | 15 / 16 |
| Dec 18 | 5 | — | 87.2 | 2.0x | 4 / 5 |
| **Dec 21** | 114 | `*PROT` 96+ 7, team NO 59, team YES 8, total NO 40 | 89.8 | **221,351x** | 100 / 114 |
| Dec 23 | 41 | `*PROT` 96+ 30, team NO 8, total NO 3 | 94.9 | 9.3x | 40 / 41 |
| Dec 25 | 30 | `*PROT` 96+ 4, team NO 10, total NO 16 | 89.6 | 27.6x | 30 / 30 |
| Dec 26 | 60 | `*PROT` 96+ 40, team NO 8, team YES 1, total NO 11 | 95.3 | 18.8x | 59 / 60 |

Totals:

- 465 legs, 34 misses against 40.4 expected (+1.4 pp). The live-eligible classes are not worse than their ask.
- 100x was reachable on 3 of 13 dates and 1000x on 2, both with all legs on a single ticket.
- Dec 23 and Dec 26 were `*PROT`-heavy dates (mean ask 95+): **9–19x was the ceiling**.

Pool example: the only pre-holdout snapshots in `p3_pool_legs.jsonl` (Dec 26, 19:19–19:22 PT, after most tips) held 29–32 live-eligible legs at a mean ask of about 97.3, for a **2.3x** maximum. This is late-slate and not representative of an early pool, but it is consistent with §10.1.

**Reading.** A 96c+ `*PROT` book reaches about 1.04x per leg. The 100x–1000x ladder is reachable only on dates with 40+ vetted total-NO and team-line legs near 90c. **The rule is to post what is reachable.** The placer already reports `posted_target_met`; a rung that fails it is placed at its reachable multiple, or skipped if Blaine prefers. It is never padded with vetoed classes (`*PROT` < 96c, standard YES, player NO ceilings, NCAAB).

---

## 11. Leg-selection rule card after this pass (Kalshi 100x/250x/500x/1000x and Dabble 16)

### 11.1 Inclusion thresholds

| # | Rule | Applies to | Status | Evidence |
|---|---|---|---|---|
| I1 | `p_leg` = tight mid (width ≤ 5c), unaltered. Ask only if no tight quote | all | STANDING | N4: 11 of 12 learned band offsets lose OOS |
| I2 | Floor = Blaine's requested probability (default 0.85) on `p_leg` **and** ask ≥ the `--min-price` | all | STANDING | CLA-786 A2; N4 bands calibrated from 85c |
| I3 | YES player props only as `*PROT` (designated protected) **and** ask ≥ 0.96 (P96) | Kalshi | STANDING (one regime) | CLA-786: 83 of 83 at 96c+ |
| I4 | Team YES (moneyline, team total), spread NO, team-total NO and vetted tail-total NO (BP-88 floors: NHL 9.5+, NBA 255.5+, NFL 58.5+) | Kalshi | STANDING | N8: live-eligible classes 34 misses against 40.4 expected |
| I5 | Dabble: rank by mid, exactly 16 legs | Dabble | STANDING | N7: all slips calibrated (14.58 against 14.52) |

### 11.2 Vetoes

| # | Veto | Status |
|---|---|---|
| V1 | NCAAB (also never pooled into booster evidence) | STANDING |
| V2 | Standard (unprotected) YES player props | STANDING |
| V3 | `*PROT` YES under 96c | STANDING |
| V4 | Player NO ceilings on Kalshi tickets, and never a tighter rung on the same player when the safer rung is capped: **switch players** | STANDING |
| V5 | Width > 5c (use the ask only when no tight quote exists; drop the leg above 8c, as the placer does) | STANDING |
| V6 | Never relax V1–V4 to reach a posted rung (N8) | **NEW (construction)** |

### 11.3 Exposure caps

| # | Cap | Status | Evidence |
|---|---|---|---|
| C1 | One leg per player per ticket (highest `p_leg`) | STANDING | N6: P0 → P1 27 → 33 wins (noise-level) |
| C3 | One NHL player NO per team per game (Dabble only, since Kalshi drops player NO) | STANDING, replicated | N5: team D 1.66; F1–F3 all > 1.2 |
| C-NBA | No NBA game cap beyond C1 | **CONFIRMED** | N5: game D 0.88–1.00 |
| C-TOT | At most 1 total or team-total NO per game; at most 1 spread NO per team per game | STANDING (placer dedupe) | — |
| C-WAVE | A leg on at most 2 tickets per wave | STANDING (variance) | N2: W ÷ E flat 0.96–1.00 across caps |
| **X810-1** (= CLA-722 K8) | Remove the C-WAVE model-gap exemption (`model_p − ask ≥ 0.05`) | **PROPOSED to Blaine** | N3: exempt legs 86.9% hit at ask 87.6, model 94.2; CLA-722: 0.858 at ask 0.880 (754 legs) |
| C-DAB | Dabble: at most 3 legs per game (CLA-722's adaptive max(3, ⌈16/games⌉) only on small slates where 3 per game cannot fill 16) | STANDING | N7: ≤ 2 and 1 per game lose slips, no accuracy gain |

### 11.4 Independence requirements

| # | Requirement | Status |
|---|---|---|
| D1 | Cross-game legs are treated as independent (CLA-786 pair lift 1.01; N5 date D 1.12 on 18 dates) | STANDING |
| D2 | Same-team NHL NO legs are dependent, so C3 applies | STANDING |
| D3 | Opposite-team NHL NO legs in one game: logged only (S786-1) | SHADOW |
| D4 | NHL tail-total NO stacked on an NHL player NO in the same game: logged only (SG-1) | SHADOW |
| D5 | Monitor ticket-level D weekly. If D > 1.3 on ≥ 40 settled card tickets, review the caps | MONITOR |

### 11.5 Shadow fields added by this pass

| Field | Definition | Use |
|---|---|---|
| `sh_leg_ticket_count` (S810-1) | Number of tickets in the slate (all waves so far) that carry this ticker and side, including this one | Flag K ≥ 10. Shadow test of the copy tax as a forward leg feature |
| `sh_band_9698` (S810-2) | side = NO, player prop, 0.96 ≤ `p_leg` < 0.98 | Dabble expectation only (expected hits use mid − 0.01) |
| `sh_model_gap_exempt` | `model_p − ask ≥ 0.05` **and** `sh_leg_ticket_count > 2` | Records what X810-1 would have blocked |

---

## 12. Worked examples

**E1. Kalshi 100x rung on a `*PROT`-heavy slate (Dec 26-like).**

- The pool holds 40 `*PROT` YES legs at 96–99c (mean 0.975), 8 spread NO, 1 team YES and 11 tail-total NO near 0.90.
- Log-sum: 40 × 0.0253 + 8 × 0.105 + 0.12 + 11 × 0.105 ≈ 3.13, which is e^3.13 ≈ **23x if every leg goes on one ticket**.
- A 100x rung needs a log-sum of 4.61, so it is unreachable.
- Action: post one ~20x ticket at Blaine's stake (for example **$2.50**), or skip the 100x+ rungs.
- Not allowed:
  - Adding `*PROT` 90c legs (V3; −3.8 to −6.5 pp on December legs).
  - Adding standard YES props (V2).
  - Putting each leg on more than 2 tickets (C-WAVE).

**E2. Kalshi 100x rung on a booster-rich slate (Dec 21-like).**

- The pool holds 40 total NO and 59 team or spread NO near 0.90.
- After C-TOT (one total NO per game) and one spread NO per team per game, suppose 25 boosters and 25 spread NOs survive at 0.90, plus 7 `*PROT` 96c+.
  - Log-sum = 50 × 0.105 + 7 × 0.03 ≈ 5.48, about 240x.
- So **one** 100x ticket (about 44 legs at 0.90) is reachable. Putting all 57 legs on one ticket gives about 240x, which is just short of 250x.
- A second 100x ticket must reuse legs. C-WAVE allows each leg on at most 2 tickets, so the two tickets would share most of their legs and behave as one correlated bet (N1). Log `sh_leg_ticket_count`.
- The 250x, 500x and 1000x rungs are not reachable, and the posted target is reported as not met.

**E3. Shared-leg exemption (X810-1).**

- Leg X: NBA spread NO, ask 0.88, `model_p` 0.94 (gap 0.06), already on 2 tickets.
- Under the current placer, X may go on ticket 3. Under X810-1 it may not.
- The December evidence prices X at about 0.87, not 0.94. A third copy adds one more ticket that dies on the same miss, with no EV gain.

**E4. NHL legs in Dabble.**

- Candidates: Team A skater 1 NO 1+ point (mid 0.91), Team A skater 2 NO (0.90), Team B skater 3 NO (0.92).
- C3 keeps skater 1 and drops skater 2 (same team). Skater 3 (opposite team) is allowed, and `sh_nhl_no_same_game` = 2 is logged (S786-1).
- If the slip needs another leg, take the next-best player from **another game**. Never take skater 1's tighter rung.

**E5. Dabble 16 from a full NBA + NHL board.**

- Sort by mid. Take the 16 highest, with one per player, ≤ 3 per game, and C3.
- A typical top slip: mean mid 0.957, about 8 games, expected hits 15.3.
- Report the expectation with S810-2: if 6 of the 16 are 96–98c NO legs, expected hits = 15.3 − 0.06 ≈ 15.25, and P(all 16) ≈ Π mid ≈ 0.49. The realized all-16 rate on top-3 slips was 44% (20 of 45).
- A fifth leg from one game (for example the fourth NBA leg from a single game) goes to the next game instead.

**E6. Ceiling-rung switch.**

- Player P's `*PROT` points 20+ (0.97) is on 2 tickets, so it is at C-WAVE.
- The next ticket needs a floor, so take player Q's `*PROT` 96c+ floor.
- Never use P's 25+ rung at 0.91: it fails V3/P96, and the rule is to switch players.

---

## 13. Specification

### 13.1 Feature definitions

| Field | Definition |
|---|---|
| `p_leg` | Tight mid at submit (width ≤ 0.05), else ask; never offset |
| `cls` | `prot96` (`*PROT` YES ≥ 0.96), `protlo`, `pyes` (standard YES prop), `pno` (player NO), `team_yes`, `team_no`, `tot_no`, `tot_yes`, from the series suffix (test the series name, not a ticker substring: `PROT` also matches the player name Protas) |
| `player_key` | Third ticker segment without the rung suffix |
| `team_side` | A/B by the first team of the game code (3-letter; 2-letter fallback when the code has 5 characters) |
| `sh_leg_ticket_count` | Number of tickets so far in the slate holding this `ticker:side`, including this one |
| `sh_band_9698` | `cls == pno` and 0.96 ≤ `p_leg` < 0.98 |
| `sh_model_gap_exempt` | `model_p − ask ≥ 0.05` and `sh_leg_ticket_count > 2` |
| `ln_reach` | Σ −ln(`p_leg`) over the eligible legs after caps; `rung_feasible(M)` = `ln_reach ≥ ln(M)` |
| `D_ticket` (monitor) | Σ_t (M_t − E_t)² / Σ_t Σ p(1 − p) over settled tickets |

### 13.2 Shadow schema `cla810.leg_rules_shadow.v1`

- Per leg: `schema`, `slate_date`, `ticket_label`, `rung`, `ticker`, `side`, `sport`, `cls`, `p_leg`, `ask`, `width`, `model_p`, `player_key`, `team_side`, `game_id`, `sh_leg_ticket_count`, `sh_band_9698`, `sh_model_gap_exempt`, `sh_nhl_no_same_game` (from CLA-786), `veto` (null or a V-code), `cap_drop` (null or a C-code), `outcome` (filled only after settlement).
- Per ticket: `schema = cla810.ticket_shadow.v1`, `ticket_label`, `rung_target`, `posted_mult = 1/Π ask`, `ln_reach_available`, `rung_feasible`, `n_legs`, `E_win = Π p_leg`, `x810_1_would_block` (count), `outcome_all_hit`, `misses`.
- Weekly monitor: `cla810.monitor.v1`, with `week`, `D_ticket`, `tickets`, `W`, `E`, `k10_legs`, `k10_misses`, `k10_expected`, `band9698_n`, `band9698_resid`.

### 13.3 Pseudocode

```
eligible = [l for l in pool if not veto(l)]               # V1–V5; I1–I4
eligible = sort(eligible, key = -p_leg)                    # safest first (placer order)
for rung M in (100, 250, 500, 1000):
    legs = apply_caps(eligible, C1, C_TOT, C_WAVE(no exemption under X810-1))
    if sum(-ln p_leg for legs) < ln(M):
        report rung M as not reachable (V6) and post the reachable multiple or skip
    else:
        build the ticket safest-first until 1/prod(ask) >= M
    write shadow rows (cla810 schema); never change p_leg

dabble16 = greedy(sorted by -mid, one per player, <= 3 per game, C3 on NHL player NO), exactly 16
expected_hits = sum(mid - 0.01 if sh_band_9698 else mid)
```

### 13.4 Prototype

`CLA-810_scripts/cla810_leg_rules.py` uses the standard library only and is **not executed**. It contains:

- `veto()`, `apply_caps()` (C1, C3, C-TOT, C-WAVE with an `exempt_edge` switch for X810-1), `ln_reach()`, `rung_feasible()` and `legs_needed()`;
- `build_dabble16()` and `shadow_rows()`;
- `--selftest` with hand-checkable asserts. Examples:
  - `legs_needed(100, 0.96)` = 112.9;
  - two NHL NO legs on one team keep the higher mid;
  - a leg on 2 tickets with a 0.06 model gap is blocked when `exempt_edge = None`;
  - a `*PROT` YES at 0.95 is vetoed;
  - a Dec 27 ticker is dropped.

It is not wired into `fast_parlay_placer.py` or `prewarm_pool.py`.

---

## 14. Promotion and kill criteria (frozen now; scored only on slates logged after this report)

1. **X810-1 (remove the model-gap exemption).** This is a construction rule. It needs Blaine's yes, not a t-stat.
   - Supporting forward check: over ≥ 100 forward legs with `sh_model_gap_exempt`, hit − ask ≤ +2 pp.
   - **Withdraw it** if those legs beat the ask by ≥ 3 pp at date t ≥ 3.0.
2. **S810-1 (copy-heavy legs).**
   - Propose a K ≥ 10 hard cap only if forward K ≥ 10 legs miss at ≥ 1.5 × expected over ≥ 30 such legs on ≥ 8 dates, **and** prior-rank residual stays negative in every forward block.
   - Kill it if the ratio is ≤ 1.1 after 30 legs.
3. **S810-2 (96–98c NO band).**
   - It may adjust only Dabble expectations, and only after a forward walk-forward offset improves Brier on ≥ 500 legs.
   - Kill it if the forward residual is ≥ 0 over 300 legs.
4. **C-NBA (no game cap).** Re-open it if forward NBA team or game D > 1.3 over ≥ 100 units.
5. **C3.** It stays unless forward NHL team D < 1.1 over ≥ 150 team units.
6. **D5 monitor.** A weekly ticket D > 1.3 on ≥ 40 card tickets triggers a cap review (no automatic change).
7. Every probability promotion still needs forward t ≥ 3.0, an untouched holdout, a ledger entry, and Blaine's yes. Stakes are flat dollars at Blaine's request; always pass `--stake`.

---

## 15. Multiple-testing ledger (this pass)

| Pass | Cells |
|---|---:|
| N1 copy tax (4 K buckets × 3 folds + 8 classes × 3 + 4 rank buckets × 3) | 48 |
| N2 cap replay (4 caps × 4 cells) | 16 |
| N3 model gap (4 buckets × 3 folds + classes) | 24 |
| N4 bands (18 cells × 4) + walk-forward offsets (12) | 84 |
| N5 overdispersion (4 sets × 3 units × 4) | 48 |
| N6 ladders (5 policies × 3 rungs × 4) | 60 |
| N7 Dabble (4 policies × 4 views) | 16 |
| N8 reach | 13 |
| **Total** | **≈ 309** |

With the family total of about 880 through CLA-786, the running total is about **1,190**. Holm at that size needs |z| ≥ 4.1.

- The strongest cells are K ≥ 10 (Poisson P 0.020, z ≈ 2.4) and NHL team D 1.66 (a replication, not a new claim). Neither reaches the Holm bar.
- **No cell is promotable.** X810-1 is a construction change justified by a null: the exempt legs are no better than the ask. It does not rest on a discovered edge.

---

## 16. Maya and Sora

**[Maya]**

1. *"N6 and N7 use standard props that live tickets cannot use."* Correct, and stated in §2. They test the market's independence and calibration structure, which is what the cap rules depend on. The live-eligible classes are tested on placed legs (N8: 34 misses against 40.4 expected) and in CLA-786.
2. *"N3's exempt bucket is 84 legs."* It is enough to reject the claim the exemption rests on (a 6.6-pp model edge; the realized edge against the ask is −0.7, SE about 3.7). It is not enough to show harm. X810-1 is justified because the exemption has no support, not because it lost money.
3. *"N2 ticket D < 1 may hide correlation behind compressed asks."* Possible. A D below 1 from compressed asks would mask a correlation of about the same size. The cross-game pair control (1.01, CLA-786) and N5 (population D ≈ 1) independently say there is no within-ticket correlation on non-NHL legs.
4. *"The N1 K ≥ 10 bucket is outcome-adjacent: tickets were built after earlier legs settled?"* No. All tickets on a slate are pregame (filter `lead_h > 0` or null), so no leg was copied after its own result. The K-count is still ex-post for the slate, which is why S810-1 uses the running count.

**[Sora]: three contrarian hypotheses** for `research/dreamer/CONTRARIAN_BACKLOG.md`. They are listed here only, because this brief allows writes to the report folder only.

1. **Ticket-portfolio Kelly via a shared-miss graph.** Treat a wave as a bipartite graph of legs and tickets. A leg's "kill degree" (K) times its miss probability is its contribution to wave variance. Allocate legs across rungs to minimize the variance of the wave's total payout at fixed Σ E(win). That is a quadratic program on December fills, built from pre-bet fields only. N2 says EV is cap-invariant, so this is pure variance engineering. Test it as a construction replay.
2. **Reach arbitrage via cross-date tickets.** If Kalshi combos allow legs on games across dates, a 100x rung on a `*PROT` book could span two slates (Sat and Sun NFL, or back-to-back NBA nights) and double `ln_reach`. Check combo rules, then test whether 2-date tickets keep D ≈ 1. Inverse: do multi-date tickets carry stale-injury risk on the second date (CLA-114 latency)?
3. **Band-edge mirror.** The top band (96–98c NO) runs 1 pp under the mid, while 98–99c and 85–94c run at or over it. That pattern fits makers who shade the "safe-looking" rung. Test whether the 96–98c deficit concentrates on the rung just below a player's L10 floor (a "looks safe" heuristic), using CLA-053 box features as-of. If so, the switch-player rule would gain a band-specific reason.

---

## 17. Files

- `research/claude_architect/reports/cla-810_leg_selection_rules_follow_through_on_report_cla_786_walk_fo.md` (this report)
- `research/claude_architect/reports/CLA-810_scripts/README.md` (passes, filters, check values, program bodies)
- `research/claude_architect/reports/CLA-810_scripts/t810.jsonl` (tracker extract, 10,814 legs)
- `research/claude_architect/reports/CLA-810_scripts/s2_ladders.json` (N6 output)
- `research/claude_architect/reports/CLA-810_scripts/s3_dabble16.json` (N7 output)
- `research/claude_architect/reports/CLA-810_scripts/cla810_leg_rules.py` (prototype, not executed)

Inputs were read only. No database, network call, production file or Dec 27+ leg outcome was used.

Related briefs: CLA-286, 293, 298, 305, 306, 574, 688, 715, 722, 724, 727, 756, 762, 786, 794, 801.
