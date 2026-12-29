# CLA-580 — Follow-through on CLA-548: cross-sport transfer of the GB-145 "Findings"

Worker 3, Claude Architect, 2026-12-28 PT. Research, spec and prototype only. I placed no bets, sent or accepted no RFQs, opened no SQLite database, changed no production code, restarted nothing, and did not commit or push. Every input row is dated Dec 26, 2026 or earlier, so the Dec 27+ holdout stays sealed. Scripts and outputs are in `research/claude_architect/reports/CLA-580_scripts/`. Scope is the six core sports only. NCAAB is measured for transfer but stays off live Kalshi tickets.

---

## 0. Bottom line

CLA-548 left four open items:
- an NHL warning that failed its Bonferroni bar;
- an "MLB slate factor" (ρ 0.0022, z 1.78);
- a 95–97¢ overpricing claim with no chronological check;
- an unexecuted prototype built on a fixed φ table.

This follow-through resolves all four.

1. **The same-game "tail-total NO × margin NO" double-miss clustering is mechanical. Plain count arithmetic predicts it, with no fitted dependence.** If two teams score independently (Poisson goals in NHL, negative-binomial runs in MLB), a big margin forces a higher total. With that assumption and no fitted correlation:
   - **NHL:** "NO Over 9.5 + NO home by 4+" should double-miss **2.12×** as often as independence. Observed: **1.82× (home) and 2.08× (away)** over 3,531 games.
   - **MLB** (NB, r = 3): underdog-margin pairs are predicted almost exactly (test half 1,341 double misses vs 1,301 NB vs 872 independent). Favourite-margin pairs come in at about 0.6–0.75 of the predicted excess.
   - **Basketball:** the same model predicts a lift of **1.00–1.11** (about 115 points per team washes the coupling out). Observed: null.
   - **Football:** observed lift is at or below independence, because game-script clock-killing compresses blowout totals.
   - So the cross-sport pattern in CLA-548 (MLB and NHL cluster, the others don't) is what count models predict. It is not a data-mined artefact.
2. **NHL evidence on its own is weaker than CLA-548 reported. MLB is robust.**
   - Across every rung pair with both legs ≥ 90% and game-clustered errors, NHL double-miss O/E is 1.47–1.63 in the train half (z 1.3) and 1.91–2.76 in the test half (z 2.0–2.7). No single cell reaches z 3.
   - MLB (85–90% legs; the research model has no 90%+ MLB rungs) is z 3.6–5.6 in **both** halves.
   - So the right object is a **count-coupling lint** (W580_CC): count-model lift × κ, with κ = 0.56 for NHL, 0.67 for MLB favourite margin and 1.0 for MLB underdog margin. It replaces CLA-548's fixed φ table and stays shadow.
3. **Ticket cost:** about **0.2 pp** (NHL) to **0.6 pp** (MLB) of Protected P(≤1 miss) per same-game tail × margin pair. The fix is a swap, not a ban: replace the margin NO with an equal-mid leg from a **different game**. That follows the standing switch-not-tighten rule.
4. **No MLB slate factor for boosters.**
   - The CLA-548 pooled ρ mixed classes that move in opposite directions on a high-scoring slate.
   - For the booster class itself (NO Over line+6), cross-game ρ is **−0.004 (z −0.9)**. It stays −0.005 after weather-bucket centring and −0.006 after month centring.
   - Weather buckets (temperature, wind in or out, roof) show no stable effect beyond the total line: signs flip between halves.
   - Stacking MLB NO Over legs across games is a true independent stack. Weather is not a booster filter on top of the line.
5. **The 95–97¢ overpricing is stable in NBA. It is noisy in NCAAB and NHL.**
   - NBA: hit − ask is −1.6 pp in Dec 3–14 and −1.9 pp in Dec 15–26.
   - NCAAB: −1.2 then −3.6 pp. NHL flips sign: −6.1 then +4.9 pp, on 56 and 35 legs.
   - The **mid beats the ask on Brier in 8 of the 10 half × band cells** (all four NBA cells and three of four NCAAB cells; the misses are NCAAB 97–99 H1 and the tiny NHL H2). That confirms "rank by mid" again.
6. **Real-ticket exposure is large, and the forward sample is not.**
   - About a third of the 277 placed Dec 3–26 tickets carried at least one same-game tail × margin NO pair (NBA 47 tickets, NHL 23, NCAAB 15, NFL 6).
   - NHL: 0 game-level double misses vs 0.41 expected over 15 games.
   - Basketball: **4 vs 1.1 expected over 60 games** (one-sided Poisson p ≈ 0.03). That contradicts the research tables and the count model, so it stays **watch-only**. It is the clearest open question (§5.3).

**Nothing is promoted.** Deliverables:
- shadow lint `cla580_count_coupling_lint.py` (schema `cla580.count_coupling.v1`; unexecuted, golden values in §6);
- feature definitions;
- promotion criteria (§7).

---

## 1. Inputs and constraints

| Input | Rows | Dates | Used for |
|---|---|---|---|
| `CLA-543_scripts/legs_*.jsonl` | 242,121 rung rows (MLB 5,348 games, NFL 6,998, NHL 3,531, NCAAB 1,933, NBA 237, NCAAF 231) | MLB 2023-06 – 2025; NFL 2000 – 2026-12-25; NHL 2024-03 – 2026-12-22; NBA/NCAAB/NCAAF 2026-11 – 12-26 | F1 rung sweep, F2 count-model walk-forward, F3 slate ρ |
| `CLA-086_scripts/mlb_wx_clean.jsonl` | 6,352 MLB games (all 5,348 leg games join on `pk`) | 2023–2025 | F3 weather buckets |
| `CLA-264_scripts/panel_cls.jsonl` | TIGHT tracker legs, ask 95–99.9¢ | Dec 3–26 | F4 near-certain halves |
| `CLA-453_scripts/legs453.jsonl` | 10,953 placed ticket-legs, 277 tickets | Dec 3–26 | F5 real exposure |

- **Tools.** Inline `jq` only. `python3`, `jq -f`, `jq --arg` (when referenced in the program) and `--slurpfile` needed approval in this runner. The Python lint is therefore unexecuted. Its golden values were computed with jq (§6.4).
- `p` in the CLA-543 tables is a walk-forward model probability, not a Kalshi ask. No MLB Kalshi data exists before 2027.
- **Rung semantics, checked against marginal miss rates:**
  - NHL `TA k` = NO Over k + 0.5, so it misses when T ≥ k + 1. TA9 is "NO Over 9.5".
  - NHL `HN/AN k` = NO on home/away winning by k+.
  - MLB `TN k` = NO Over (line + k).
  - MLB `FA k` / `DN k` = NO on the favourite / underdog winning by k+.

---

## 2. What CLA-548 claimed and what this brief re-tests

| CLA-548 item | Status there | Re-test here |
|---|---|---|
| W548_TM: MLB/NHL tail × margin same-game double misses run 2–2.5× independence | One rung per class near 92%; Poisson z; NHL HN+TA failed Bonferroni | F1: every rung pair, tiers ≥ 85/90/95%, game-clustered z. F2: is it predicted by count arithmetic? |
| Fixed φ table (MLB 0.137, NHL 0.053) | Untested out of sample as a predictor | F2: count-model joint + walk-forward κ; Brier and O vs E on the test half |
| MLB cross-game ρ 0.0022 (z 1.78), "slate factor" | Test plan: temperature split | F3: per class, weather and month centring |
| 95–97¢ legs ~2 pp under ask | Pooled Dec 3–26 | F4: chronological halves, Brier of ask vs mid |
| Ticket lint prototype | Unexecuted | §6: new lint, hand-verified golden values |
| (new) How often does the issue hit real tickets? | — | F5 |

---

## 3. Per-sport transfer: analog, data, effect, test plan

| Sport | Analog | Data (pre-Dec 27) | Expected effect on leg/ticket hit | Test plan / status |
|---|---|---|---|---|
| **NHL** | NO Over 9.5/10.5 goals + NO alt puck line (team by 3–5) in one game, on a Protected ticket | 3,531 research games (all rungs); 15 placed games with the pair | Poisson lift 1.4–3.2 by rung; observed 1.1–3.6. ≥90% tier double misses: train 76 vs 49.5 independent; test 110 vs 48.5 (Poisson 106). Cost ≈ −0.2 pp P(≤1 miss) per pair at κ 0.56 | **W580_CC shadow.** Forward: shadow-score every NHL game from the research generator; t ≥ 3 needs ~1.5 seasons (§7). 1st-period markets: predicted lift 1.5–2.2 (untested) |
| **MLB** | 2027: NO Over line+k + NO run line (fav by 5–7, dog by 3–5) | 5,348 research games, weather join | NB lift 1.3–3.2. Realized κ: favourite 0.67 (train 0.75, test 0.60), underdog 1.0 (0.93 / 1.09). Cost ≈ −0.6 pp per pair. **No cross-game slate factor** for NO Over legs (ρ −0.004) | **W580_CC shadow from Opening Day 2027.** One season of shadow tables gives t ≥ 3 (the test half alone gave z 3.7–4.6). F5 (first 5 innings) predicted lift 2.0–2.8 |
| **NFL** | NO Over line+k + NO alt spread | 6,998 research games; 3 placed games | Count model with 7-point units predicts 1.1–1.5. Observed: favourite pairs 1.04–1.37 (n.s.), underdog pairs **0.62–0.86** (test z −2.2 to −2.8). Game script compresses blowout totals | No warning. Never credit the negative coupling: do not treat the pair as a hedge, because the price side (2% per same-game leg) still applies |
| **NCAAF** | Same as NFL | 231 research games (71 train) | Test half: underdog 0.32, favourite 1.03. Underpowered | No action. Re-test after the bowl season (n ≥ 600 games) |
| **NBA** | NO Over line+12–24 + NO alt spread | 237 research games; **31 placed games** with the pair | Count model predicts 1.00–1.11. Research table: test 0.76–1.73 (n.s.). **Placed: 3 game-level double misses vs 0.64** | **Watch W580_BB** (§5.3): forward count on our own tickets; no lint weight until resolved |
| **NCAAB** (research only) | Same as NBA | 1,933 research games; 29 placed games | Research test 0.74–0.88 (null). Placed 1 vs 0.50 | Measured only. Stays off live tickets |

---

## 4. Results

### 4.1 F1: rung sweep of the same-game tail × margin double misses

All rung pairs with both walk-forward p in [0.85, 0.995). O = realized double misses, E = Σ(1−p₁)(1−p₂). The z is **game-clustered**; CLA-548 used a Poisson z on one rung pair per game.

| Sport | Margin class | Tier (min p) | Train O / E (O/E, z) | Test O / E (O/E, z) |
|---|---|---|---|---|
| MLB | FA (fav) | ≥ 0.85 | 326 / 138.4 (2.36, **5.56**) | 277 / 134.0 (2.07, **4.64**) |
| MLB | DN (dog) | ≥ 0.85 | 196 / 114.3 (1.71, **3.56**) | 127 / 69.8 (1.82, **3.71**) |
| NHL | AN | ≥ 0.90 | 34 / 20.8 (1.63, 1.27) | 57 / 20.7 (2.76, 2.74) |
| NHL | HN | ≥ 0.90 | 42 / 28.7 (1.47, 1.30) | 53 / 27.8 (1.91, 2.01) |
| NHL | AN | ≥ 0.95 | 6 / 1.7 (3.57, 1.76) | 9 / 2.0 (4.41, 2.32) |
| NHL | HN | ≥ 0.95 | 1 / 2.4 (0.42, −1.39) | 8 / 2.9 (2.75, 1.80) |
| NFL | FN | ≥ 0.90 | 21 / 16.7 (1.26, 0.93) | 20 / 15.5 (1.29, 1.02) |
| NFL | DN | ≥ 0.90 | 17 / 23.5 (0.72, −1.59) | 13 / 21.0 (0.62, −2.22) |
| NBA | DN | ≥ 0.85 | 13 / 4.5 (2.88, 1.22) | 8 / 4.6 (1.73, 0.73) |
| NBA | FN | ≥ 0.85 | 2 / 4.6 (0.43, −1.30) | 4 / 5.2 (0.76, −0.31) |
| NCAAB | DN | ≥ 0.85 | 58 / 37.3 (1.55, 1.39) | 37 / 50.0 (0.74, −1.21) |
| NCAAB | FN | ≥ 0.85 | 44 / 36.5 (1.21, 0.56) | 34 / 38.6 (0.88, −0.37) |
| NCAAF | DN / FN | ≥ 0.85 | 71 train games, O = 0 | 4 / 12.5 (0.32) · 12 / 11.7 (1.03) |

- Marginal calibration is fine everywhere the pair matters: tail O/E 0.94–1.07 and margin O/E 0.94–1.06 in MLB and NHL. The excess is joint, not marginal.
- In NHL the ≥ 0.85 and ≥ 0.90 tiers are identical, because the research model's NHL rungs at 85–90% are almost all ≥ 90%.

### 4.2 F2: count models explain the clustering with no fitted dependence

**NHL, independent Poisson** (λ_home 3.2, λ_away 2.9; league averages). Lift = P(both miss) / (product of marginal misses). Each cell is home / away.

| Rung pair | Poisson lift | Observed lift (3,531 games) |
|---|---|---|
| TA8 + k3 | 1.56 / 1.50 | 1.39 / 1.13 |
| TA8 + k4 | 1.73 / 1.65 | 1.28 / 1.23 |
| TA8 + k5 | 2.53 / 2.48 | 2.15 / 2.17 |
| TA9 + k3 | 1.46 / 1.36 | 1.24 / 1.16 |
| **TA9 + k4** (NO Over 9.5 + NO by 4+) | **2.12 / 2.04** | **1.82 / 2.08** |
| TA9 + k5 | 2.44 / 2.32 | 1.89 / 2.84 |
| TA10 + k3 | 1.71 / 1.62 | 1.25 / 1.15 |
| TA10 + k4 | 1.97 / 1.84 | 1.19 / 1.52 |
| TA10 + k5 | 3.15 / 3.04 | 1.99 / 3.55 |

- The Poisson marginals match the data: P(T ≥ 9) is 0.163 vs 0.175 observed, and P(T ≥ 11) is 0.047 vs 0.047.
- The observed excess over independence is about **0.56 of the Poisson excess**: home 534 observed vs 374 independent vs 654 Poisson; away 398 vs 293 vs 484.
- **Walk-forward (all rungs):** κ fit on the train half = 0.355.
  - Test half: O 509 vs 329 independent, 412 κ-shrunk and 561 full Poisson. The implied test κ is 0.78.
  - At the ≥ 90% tier, test O 110 vs 106 for full Poisson.
  - Coupling rose in 2025–26. One plausible cause is earlier goalie pulls producing empty-net goals; I did not test it here (cf. CLA-529).
- Joint Brier (×1e−4, test): independent 155.806, Poisson 155.472, shrunk 155.512. Both beat independence. As in CLA-548, the Brier gains are tiny; the double-miss counts are what move a Protected ticket.

**MLB, independent negative binomial** (r = 3, μ = 8.6 split 0.54/0.46). The parameters were set from marginal miss rates only. Lookup lifts: TN3+FA5 1.91, TN6+FA7 3.22, TN3+DN3 1.27, TN6+DN5 1.94.

| Class | Half | O | E independent | E NB | Implied κ | Brier ×1e−4: independent → NB |
|---|---|---|---|---|---|---|
| FA | train | 1,396 | 700.0 | 1,633.0 | 0.75 | 420.94 → 416.53 |
| FA | test | 1,233 | 685.7 | 1,596.3 | 0.60 | 369.58 → 367.85 |
| DN | train | 1,288 | 883.6 | 1,318.3 | 0.93 | 386.66 → 384.99 |
| DN | test | 1,341 | 871.5 | 1,301.0 | 1.09 | 399.22 → 397.04 |

- The NB model beats independence on Brier in all four cells.
- Favourite blowouts are a bit less high-scoring than a symmetric count model implies. Plausible reasons: they are usually driven by an ace suppressing the underdog, and a leading home side does not bat in the bottom 9th. Neither was tested.

**Basketball and football benchmarks:**
- NBA-scale Poisson (λ 117/112, totals ≥ 241–246, margins 6–18) gives a lift of **1.00–1.11**. That is why basketball is null.
- NFL in 7-point "units" (λ 3.4/2.9) predicts 1.07–1.53. Observed favourite pairs are 1.04–1.37 and underdog pairs 0.62–0.86: game script pushes NFL *below* a no-script count model.

**EE² horizontal predictions (no outcome data used; shadow targets):**
- NHL 1st period, NO Over 3.5 + NO by 2+: lift 2.18. NO Over 2.5 + NO by 2+: 1.52.
- MLB first five innings, NO Over 9.5 + favourite by 4+: 2.81. NO Over 8.5 + favourite by 3+: 1.99.

Smaller counts mean stronger coupling, so period markets are where the lint matters most.

### 4.3 F3: MLB weather and slate factor

Hit rate minus model p (pp) on TN6 (NO Over line+6, model p ≈ 0.894), train → test:
- cool (< 70°F): +3.9 → +0.4
- mild: +0.5 → +2.8
- hot (> 78°F): +1.4 → −0.6
- wind out ≥ 8 mph: +0.1 → −0.5
- wind in ≥ 8 mph: +1.0 → −2.7
- roof: −1.2 → −0.4

There are 193–658 legs per cell. No sign is stable, because the total line already prices the weather. TY5/TY6 behave the same way.

Cross-game same-slate ρ, one rung per class, 5,348 legs and 429 slates:

| Class | Raw ρ (z) | Weather-centred | Month-centred |
|---|---|---|---|
| TN6 (booster) | −0.0044 (−0.89) | −0.0046 | −0.0062 |
| TY6 | +0.0071 (1.45) | +0.0073 | +0.0011 |
| FA7 | +0.0034 (0.57) | +0.0037 | −0.0019 |
| DN5 | +0.0091 (1.52) | +0.0093 | +0.0066 |

**Verdict:** the CLA-548 "slate factor" is closed. Multi-game MLB NO Over stacks need no per-slate cap.

### 4.4 F4: near-certain 95–99¢ tracker legs (TIGHT quotes), by date half

| Sport | Band | Half | n (games) | Hit | Hit − ask | Hit − mid | Brier ask | Brier mid |
|---|---|---|---|---|---|---|---|---|
| NBA | 95–97 | Dec 3–14 | 331 (48) | 0.940 | −1.6 | −0.7 | 0.0570 | 0.0568 |
| NBA | 95–97 | Dec 15–26 | 430 (69) | 0.935 | −1.9 | −1.0 | 0.0612 | 0.0608 |
| NBA | 97–99 | Dec 3–14 | 232 | 0.948 | −2.5 | −1.6 | 0.0499 | 0.0495 |
| NBA | 97–99 | Dec 15–26 | 333 | 0.967 | −0.7 | +0.4 | 0.0321 | 0.0321 |
| NCAAB | 95–97 | Dec 3–14 | 632 (344) | 0.943 | −1.2 | 0.0 | 0.0538 | 0.0536 |
| NCAAB | 95–97 | Dec 15–26 | 393 (200) | 0.919 | −3.6 (z −2.39) | −2.6 | 0.0758 | 0.0749 |
| NCAAB | 97–99 | Dec 3–14 | 716 | 0.979 | +0.3 | +1.6 | 0.0205 | 0.0208 |
| NCAAB | 97–99 | Dec 15–26 | 555 | 0.971 | −0.5 | +0.5 | 0.0280 | 0.0279 |
| NHL | 95–97 | Dec 3–14 | 56 (32) | 0.893 | −6.1 | −4.9 | 0.0997 | 0.0981 |
| NHL | 95–97 | Dec 15–26 | 35 (18) | 1.000 | +4.9 | +5.8 | 0.0024 | 0.0033 |

- In NBA the 95–97¢ band is about 1.7 pp under the ask in both halves. Neither half alone is significant (z −1.1, −1.6).
- An independent 95¢ booster "paid in full" is roughly break-even, not free. Value boosters at the mid.
- The NHL halves contradict each other; there is no NHL rule.

### 4.5 F5: exposure on real placed tickets (Dec 3–26)

| Sport | Ticket×game groups with tail NO + margin NO | Tickets | Games | Game-level double misses, safest rungs: real / independent |
|---|---|---|---|---|
| NBA | 75 | 47 | 25 (31 with mids) | **3 / 0.64** |
| NCAAB | 42 | 15 | 20 (29) | 1 / 0.50 |
| NHL | 47 | 23 | 15 | 0 / 0.41 |
| NFL | 6 | 6 | 2 (3) | 0 / 0.04 |

- The NBA double misses were SAC@ORL on Dec 21, CHI@MIA on Dec 23 and UTA@NYK on Dec 23.
- Legs with a null mid or a 0.5 placeholder (all five Dec 8 NHL games) were dropped from the expected count.
- The pair is common: it appears on about a third of the 277 tickets. So the lint would fire often, but its forward sample on our own tickets is far too small to judge.

---

## 5. What this means for each priority

### 5.1 Independent extreme tail-total and spread boosters
- **Cross-game stacks are clean in all six sports.** This includes MLB NO Over (no slate factor) and the NHL NO Over 9.5 triple stack (CLA-548 T2, ρ −0.003).
- **Same-game NO Over + alt-margin NO in NHL or MLB costs real survival.** Worked example, Protected 6-leg ticket with four other legs at 0.92:
  - **NHL** TA9 0.925 + HN4 0.905: P(≤1 miss) is 0.91988 independent, 0.91779 at κ 0.56 (−0.21 pp) and 0.91615 under full Poisson (−0.37 pp).
  - **MLB** TN6 0.894 + FA7 0.914: 0.91347 independent, 0.90714 at κ 0.67 (**−0.63 pp**) and 0.90402 under full NB (−0.95 pp).
  - The formula is ΔP(≤1) = excess double-miss × (R₁ − R₀), where R₀ and R₁ are the rest of the ticket's 0- and 1-miss probabilities. Here R₁ − R₀ = −0.467.
- **Action (shadow):** suggest swapping the margin NO for an equal-or-higher-mid leg from a game not already on the ticket. Never move to a tighter rung on the same game; that follows the switch-player/switch-game rule. The swap also saves the ~2% per-extra-leg same-game fill markup (CLA-548 T4).
- **Brackets** (NO Over high + YES Over low, or NO on both sides' big margins): count models confirm the misses are exclusive. L548_BR stays a lead pending a Blaine-authorised RFQ eligibility and price study.

### 5.2 Protected star floors (`*PROT` YES)
No change. Different-player same-game dependence is about 0 (CLA-548 T1). The count logic applies only to game-level count legs, and *PROT floors are not those. Keep the one-leg-per-player cap (same player φ 0.11) and the 96¢+ *PROT YES rule.

### 5.3 Open question: basketball on our own tickets (W580_BB, watch)
- Research tables and count theory both say basketball tail × margin is independent. Our placed tickets show 4 game-level double misses vs 1.1 expected (60 games, p ≈ 0.03 one-sided, one of four sports looked at).
- The leading hypothesis is **thesis sharing**: the bot picked both legs on games it expected to be slow and close. When that game-type forecast is wrong, both legs fail together. This is a selection-induced, model-error coupling, not a physical one, so it would not show up in research tables that take every game.
- **Test (forward, after unsealing):** on Dec 27+ tickets, count game-level double misses for basketball same-game tail × margin pairs against independence. Compare the same pair classes from the research table on the same dates. An excess on tickets only would confirm thesis sharing.
- Until then there is no lint weight for basketball.

### 5.4 Right-tail breakouts
Nothing new. The count-coupling logic does cover an EE² mirror: YES Over high + YES favourite by a big margin in NHL/MLB is a positively coupled right-tail pair (both hit together). For an all-or-nothing payout that is a correlated-upside lead, but Kalshi's ~2% same-game markup and the unknown Dabble rules limit it (S548-DB).

### 5.5 Dabble 16-leg accuracy
Dabble pays all-or-nothing:
- Positively coupled same-game pairs raise P(all hit). For a 16-leg slip with an MLB TN6 + FA7 pair and 14 other legs at 0.95, the gain is about +0.66 pp absolute (+1.7% relative), if Dabble prices them independently.
- Brackets lower P(all hit). Never put both ends of one game in a Dabble 16.
- This remains S548-DB (shadow). MLB data arrives in 2027, and Dabble's correlated-leg rules are not in our data.

### 5.6 Combo multiplier efficiency
- Same-game legs cost about 2% each on fills (CLA-548). For NHL/MLB tail × margin pairs they also cost 0.2–0.6 pp of survival, so both costs point the same way.
- Rank boosters by mid. The 95–97¢ band runs about 1.7 pp under the ask in NBA in both halves.

### 5.7 Pre-bet and post-mortem auditing
- Add `cla580.count_coupling.v1` rows to the immutable pre-bet snapshot.
- In post-mortems, tag every two-miss ticket with `two_miss_same_game` and the pair class. That is the forward test for W580_CC and W580_BB.

---

## 6. Deliverable

### 6.1 Feature definitions

| Feature | Definition |
|---|---|
| `leg_kind` | `TOTAL_NO_OVER` (game TOTAL series, not TEAMTOTAL, side NO); `TOTAL_YES_OVER`; `MARGIN_NO` (SPREAD/alt puck line/run line, side NO); `PLAYER`; `OTHER` |
| `tmin` | Smallest total that makes a NO Over leg miss = floor(strike) + 1 for x.5 strikes. Read the strike from the market's `floor_strike`; do not parse the ticker suffix without checking it |
| `k` | Margin a team must win by for a MARGIN_NO leg to miss (e.g. "wins by over 3.5" → 4) |
| `lam_home, lam_away` | Per game, solved by bisection from the market mids: total λ so that P(T > line) = over-mid, and the split so that P(home wins) = home ML mid (NHL ties split 50/50 as an OT proxy). Fallback league defaults: NHL 3.2/2.9, MLB 8.6 × (0.54, 0.46) with NB r = 3 |
| `lift_model` | P(T ≥ tmin ∧ side wins by k+) / (P(T ≥ tmin) · P(side wins by k+)) on the independent count grid (NHL Poisson 30×30, MLB NB 40×40) |
| `kappa` | NHL 0.56; MLB favourite margin 0.67; MLB underdog margin 1.00; NBA/NCAAB/NFL/NCAAF 0 |
| `dbl_miss_adj` | `max(ind, ind + κ·(min(ind·lift, q₁, q₂) − ind))`, where ind = q₁q₂ and q = 1 − **mid**. Never below independence except BRACKET (= 0) |
| `delta_le1_pp` | Σ over adjusted pairs of excess × (R₁ − R₀) × 100 (exact for one pair; first-order for several) |
| `delta_all_pp` | Σ excess × R₀ × 100 (the Dabble / all-or-nothing mirror) |
| Flags | `W580_CC` (TAILxMARGIN in NHL/MLB), `W580_BB` (TAILxMARGIN in NBA/NCAAB, watch, weight 0), `L548_BR` (BRACKET), `W548_SP` (same player / ladder) |

### 6.2 Pseudocode (shadow, beside the placer; the placer is unchanged)

```
for ticket in dry_run_candidates:
    legs = annotate(ticket.legs)            # p = mid, kind, tmin, k, team, game, sport
    lam  = {g: solve_lambdas(game_mids[g]) for g in games(legs)}
    p0, p1 = poisson_binomial(q for legs)
    for (a, b) in same_game_pairs(legs):
        cls = pair_class(a, b)
        ind, adj = pair_dm(sport, a, b, cls, lam[g])
        R0, R1 = poisson_binomial(q for legs except a, b)
        d_le1 += (adj - ind) * (R1 - R0);  d_all += (adj - ind) * R0
        emit pair_row(...)
    emit ticket_row(p_le1_indep=p0+p1, p_le1_adj=p0+p1+d_le1, ...)
    if d_le1 < -0.001:
        advise "swap MARGIN_NO for an equal-or-higher-mid leg from a new game"   # advisory only
```

The implementation is `CLA-580_scripts/cla580_count_coupling_lint.py` (stdlib, unexecuted).

### 6.3 Shadow-output schema `cla580.count_coupling.v1`

- **Pair row:** `schema, row="pair", ticket_id, game, sport, leg_a, leg_b, pair_class, p_a, p_b, lift_model, kappa, dbl_miss_indep, dbl_miss_adj, dbl_miss_excess, flag`
- **Ticket row:** `schema, row="ticket", ticket_id, n_legs, n_games, same_game_extra_legs, p_le1_indep, p_le1_adj, p_all_indep, p_all_adj, delta_le1_pp, expected_fill_markup_ln, flags[], advice, live_effect="none (shadow only)"`
- **Post-settlement append:** `n_miss, miss_games[], two_miss_same_game, two_miss_pair_class, realized_double_miss_per_pair`

### 6.4 Golden values (`--selftest`; computed with jq and by hand)
- NHL Poisson λ 3.2/2.9, T ≥ 10, home by 4+: lift **2.12** (away by 4+: **2.04**).
- MLB NB, T ≥ 15, favourite by 7+: lift **3.22**.
- Six independent 0.92 legs: P(≤1 miss) **0.92271**.
- NHL TA9 0.925 + HN4 0.905 + four 0.92 legs: independent **0.91988**; κ 0.56 ≈ **0.9178**; full Poisson **0.91615**.
- Bracket pair (0.92/0.92) + four 0.92 legs: **0.92570**.

---

## 7. Promotion criteria (nothing promoted)

- **W580_CC (NHL/MLB warning; it would be a lint warning, not a block).** All three conditions are required:
  1. Forward shadow scoring of every game in the research tail generator after Blaine unseals Dec 27+. The test is double misses vs the κ-shrunk prediction, with game-clustered t ≥ 3.0 for "excess over independence" in **both** the NHL and MLB tables, or in MLB alone for an MLB-only lint. Power: MLB needs about one season (the test half gave z 3.7–4.6). NHL needs about 1.5 seasons at the ≥ 90% tier (test-half z 2.0–2.7 per 1,770 games).
  2. κ re-fit on the forward window stays within the [0.35, 1.1] band seen here.
  3. Blaine reviews the result and says yes.
- **W580_BB (basketball, watch).** It needs t ≥ 3.0 game-clustered excess on ≥ 150 forward basketball games with the pair on our own tickets, plus no excess in the research table on the same dates. Otherwise it closes.
- **L548_BR and S548-DB:** unchanged from CLA-548. They need an authorised RFQ price study and Dabble rules, respectively.
- **Closed by this brief:** the MLB cross-game slate factor and MLB weather buckets as booster filters beyond the line.
- **Multiple-testing ledger (this brief):** F1 48 cells, F2 26 (18 rung cells, 4 κ fits, 4 Brier), F3 48 (36 weather, 12 ρ), F4 10, F5 4: **136 looks**. With CLA-548's 136 the family is 272, a two-sided Bonferroni bar of z ≈ 3.7.
  - MLB FA survives in both halves (5.56 / 4.64). MLB DN survives pooled (≈ 5.1) and in the test half (3.71), and falls just short in the train half (3.56).
  - NHL does not survive as a data look. It is supported instead by a zero-dependence-parameter count model whose direction and size were set before looking at joint outcomes. That is why it stays shadow.

---

## 8. Red-team (Maya)

- **λ from league averages, κ from pooled halves.** The NHL λ and MLB NB marginals use full-table averages, which is mild look-ahead on marginals only. κ in the lint is the pooled value; the walk-forward κ (NHL 0.355 train vs 0.78 test) shows it drifts. The live spec solves λ per game from pre-game mids, which removes the look-ahead.
- **Research p are model probabilities, not asks.** If Kalshi makers already price same-game coupling, the warning saves survival but not price. Survival is the brief's priority. The flat ~2% fill markup suggests makers do not distinguish pair classes, but that is untested by sport.
- **Rung overlap.** F1 pairs share games, so game clustering is essential. The NHL z values here are lower than CLA-548's Poisson z for that reason, not because of a contradiction.
- **NHL empty-net drift.** The test half's higher coupling may reflect a strategy change. If so, recent data dominates, and κ should be refit on a rolling 1-season window.
- **The MLB research model is nearly static per rung** (p max ≈ p mean). Part of the "independence" excess could be game-level covariates (park, starters) that a richer model would absorb. The count model reproducing the excess from scoring arithmetic alone argues against that, but a starter-quality split is the next check.
- **Placed-ticket F5** uses mids that are null or 0.5 placeholders on some dates. Those legs were dropped. Ticket legs repeat across tickets, so the game level is the only honest unit.
- **NBA research sample** is 237 games, all from this season. Count theory and research both say null; only the 31-game ticket sample disagrees.
- **Holdout:** no Dec 27+ outcome was read. The NFL table ends Dec 25, NHL Dec 22, and the rest Dec 26.

## 9. Exploration log (Sora, 15% slot)

For `research/alpha_scanner/EXPLORATION_LOG.md`; not edited here because it is outside this brief's write scope.
1. **"Count coupling" is a cross-sport law.** Margin and total share variance in proportion to how few scoring events a game has. Rank sports by events per game (NHL 6, MLB 9, NFL ~10 scores, basketball ~200 possessions) and the coupling falls in that order. Period markets (NHL 1P, MLB F5) sit at the extreme. Testable hypothesis for Maya: 1P/F5 tail × margin lift ≥ 1.5 forward.
2. **Thesis sharing** (§5.3) is a selection-made correlation. Legs chosen for the same reason fail for the same reason. A ticket-level "thesis diversity" feature (count of legs whose miss requires the same game-script) may explain more two-miss tickets than physical correlation does.
3. **Mirror for Dabble:** a coupled right-tail pair (YES Over high + YES favourite big margin, NHL/MLB) is a cheap correlated-upside structure if the venue prices it independently. Dead until Dabble's same-game rules are known.

## 10. Files

- `research/claude_architect/reports/cla-580_cross_sport_transfer_follow_through_on_report_cla_548_cross.md` (this report)
- `research/claude_architect/reports/CLA-580_scripts/README.md`
- `research/claude_architect/reports/CLA-580_scripts/results.json`
- `research/claude_architect/reports/CLA-580_scripts/f1_rung_sweep.jq`
- `research/claude_architect/reports/CLA-580_scripts/cla580_count_coupling_lint.py` (unexecuted prototype)
