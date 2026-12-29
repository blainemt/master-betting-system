# CLA-660: Live and Sharp-Market Integration of "Niche open models / repos"

**Run:** 2026-12-28, Claude Architect worker 3. **Status:** research, spec and shadow prototype only. **0 promotions.**
**Reference input:** `research/discovery/external_models_gap_audit_2026-12-23.md`, lines 52–57 ("Niche open models / repos").
**Lineage:** CLA-196 (walk-forward, REJECT), CLA-286 (shadow prototype), CLA-384 (leg rules), CLA-475 (post-mortem), CLA-567 (cross-sport, REJECT in every sport). The live/sharp siblings this brief builds on are CLA-635, 637, 638, 641, 644, 645, 650 and 651.
**The one new question:** once you add live Kalshi steam, sportsbook steam, injury news and in-game state, does any recipe from this section help pick winning legs before placement?
**Code and outputs:** `research/claude_architect/reports/CLA-660_scripts/`. `README.md` lists every `jq` program exactly as run, plus the outputs `p1_…json` to `p12_…json`, `multiple_testing_ledger.jsonl`, a forward shadow seed and `cla660_niche_live_gate.py`. The Python file is an **unexecuted** port. `python3` needed approval in this runner and `jq -f` was refused, so every number below comes from inline `jq`.
**Safety:** I opened no SQLite database, parquet file or protected app, and made no network call. I sent no order or RFQ, edited no production file, restarted no daemon and ran no git command. Every graded row starts on or before 2026-12-26. The Dec 27 shadow seed carries no outcome field, so the Dec 27+ holdout stays sealed.

---

## Executive summary

1. **Verdict: REJECT every recipe in this section as a live or sharp gate, boost or price input. 0 promotions across 22 walk-forward arms and 12 ranking arms.** The section's recipes are:
   - isotonic calibration plus EV selection (LeSingh1 edge-nba / edge-models);
   - CLV as proof of edge (SharpLab);
   - category auto-block (ryanfrigo);
   - an edge gate with half-Kelly sizing (OctagonAI);
   - order-book shadow-fill replay (Homerun, ayan-goel).

   Pairing them with live state does not rescue them. The current Kalshi mid stays the leg probability.
2. **The model edge does not become real when steam confirms it.** Legs where the raw model was 2c+ above the first mid and Kalshi then moved toward the model (steam ≥ +2c) hit:
   - NBA: +0.17 pp vs the current mid (598 legs, z 0.12);
   - NCAAB: +0.84 pp (3,720 legs, z 1.31).

   The move is already in the price. Walk-forward offsets for model gap, steam, gap × down-steam, gap × up-steam and confirmation were null in all 15 sport-arms (|z| ≤ 1.91, |ΔBrier| ≤ 0.00043).
3. **Sportsbook steam does not rescue the model edge either.** NBA EV legs whose DraftKings total moved toward the leg hit +3.8 pp vs mid in-sample (304 legs, z 1.8). Walk-forward, all 6 DraftKings arms make Brier worse or tie (NBA 5,522 test legs, NCAAB 3,055). The DraftKings close in that join is stamped near tip, after our last Kalshi quote, so it can only flatter the arm. A null under that bias is a robust null.
4. **Injury news and model age are process gates, not edges.** In the NBA 80–99c band:
   - EV picks made after an injury-label change hit 77.8% against a 0.853 mid (18 legs).
   - EV picks whose model snapshot was 12 h+ old hit −4.1 pp vs mid (108 legs, z −0.93).

   Both cells point the same way (a stale model manufactures fake EV) but neither is significant. The rule: model fields are `NOT_EVALUATED` after news or once 12 h old. Nothing gets boosted. The tracker's projected-minutes field never moved by 2+ minutes within a leg, so there is no minutes-news signal on disk.
5. **The edge-nba recipe applied to live in-game state makes things worse.** Walk-forward isotonic on in-game Kalshi NBA spread/total mids (4,883 test sides, 28 games, Dec 11–13) had Brier 0.08928 against the raw mid's 0.08814 (ΔBrier +0.00114, z 1.17), and was worse in every price band. The live problem is selection: placed in-play legs hit about 0.85 whatever the ask (CLA-644). A calibration map does not fix that; keeping in-play legs off pregame tickets does.
6. **The ryanfrigo category block does not guard the in-play loss.** Placed in-play legs in non-blocked cells hit 0.836 at a 0.906 ask (−7.0 pp, z −2.67, 116 legs, 16 games). Blocked cells in play were −2.0 pp (39 legs, 5 games). The in-play loss sits outside the blocked cells, so a phase check at submission is the guard (CLA-650/651).
7. **Dabble and top-16 accuracy: rank by the last mid.** Over 13 NBA+NHL slates (top 16, at most 2 legs per game and one per player):
   | Ranked by | Leg hit | Perfect slates | Slates with ≤ 1 miss |
   |---|---:|---:|---:|
   | Last mid | 95.7% | 5 | 12 |
   | Stale first mid | 93.3% | 5 | 10 |
   | Raw model | 92.8% | 5 | 7 |
   | Mid + ½ × model gap | 93.3% | 3 | 10 |

   Re-quoting before you rank is worth about 2.4 pp per leg. Model input costs about 3 pp.
8. **`*PROT` YES floor re-confirmed under every timing.** At 96c+, 90 of 90 legs won (21 stamped pregame, 69 unstamped). At 90–95c, legs won 76.2% in play (21 legs, 5 games) and 87.3% pregame (134 legs) against a 0.922 ask. The tracker has no `*PROT` quote path, so `*PROT` steam cannot be evaluated: it is `NOT_EVALUATED`, not PASS.
9. **One shadow lead, S660-1, below the bar.** It applies to NBA props at 80–90c whose Kalshi mid fell 2c+ over an hour or more while the raw model did *not* stay 2c above the new mid. Those legs hit 5.2 pp below the current mid (390 legs, 18 dates, date-clustered z −2.2, sign kept in both halves). However:
   - two dates (Dec 10 and Dec 12) carry it; without them it is −0.8 pp (z −0.44);
   - at 90c+ the same cell reverses (+3.8 pp, 94 legs);
   - the matching walk-forward arm A3 is null (ΔBrier −0.00002).

   It is logged as a shadow veto only (22 forward Dec 27 legs flagged). It needs t ≥ 3.0 forward to be promoted.
10. **Combo multiplier efficiency.** Model-EV legs claim +0.045 to +0.061 log-points over the mid per leg. A 10-leg ticket built from them overstates its win chance about 1.6× (e^0.5). The pre-bet audit line `model_overclaim_x` (CLA-567) stays; price tickets at the mid product.

---

## 1. Scope and standing rules

| Rule | How this brief applies it |
|---|---|
| Core 6 only | Tracker data covers NBA, NCAAB and NHL. NFL, NCAAF and MLB have no tracked Kalshi quote path on disk (CLA-650: steam can be computed for 0% of NFL/NCAAF placements), so they appear only as `NOT_EVALUATED` in the spec. The section's Polymarket leaderboard line (mostly tennis and soccer) is out of scope and not analysed. The prototype blocks any other sport (`NON_CORE_SPORT`). |
| Protected Picks on every Kalshi parlay; `*PROT` on every YES player prop | The gate blocks `YES_PROP_WITHOUT_PROT` and `*PROT` YES under 96c (§4.8). Protected floors come only from `*PROT` legs. |
| No NCAAB on live tickets | NCAAB is reported for research and flagged `LIVE_EXCLUDED_SPORT`. Dabble/top-16 replays use NBA+NHL only. |
| Dabble exactly 16 legs | §4.6 changes only the ranking key. Every replayed slate has exactly 16 legs, and dates without 16 qualifying legs are dropped. |
| Capped safer rung: switch player | No recipe here touches rung choice. The spec keeps the rule: a capped safer rung means switching player, never stepping to a tighter rung. |
| Hit probability and calibration over quote EV | Every table reports hit rate against the current mid (and ask), plus Brier. EV appears only as the thing being tested. |
| Dollars | The ticket audit schema has `stake_usd`. CLA-196's half-Kelly replay lost $1,137 on $65,450 staked; no Kelly sizing is proposed. |
| No look-ahead; chronological walk-forward | Each offset is fitted on strictly earlier dates, with 5 burn-in dates. Isotonic is fitted on earlier dates only. The category record uses strictly earlier dates. The one look-ahead risk (DraftKings close stamp) is flagged in §4.5. |

## 2. What "niche repo × live/sharp" means, recipe by recipe

| ID | Recipe (source) | Live/sharp pairing tested here | Section |
|---|---|---|---|
| A | Isotonic + EV: pick legs where model p − price ≥ τ (edge-nba, edge-models) | (i) EV × Kalshi steam; (ii) "confirmation": EV at first quote, then steam toward the model; (iii) isotonic on the **in-game** mid | §4.1, 4.2, 4.4 |
| B | CLV is proof of edge (SharpLab) | CLV-to-now = Kalshi steam since first quote, used as a pre-bet input | §4.1–4.2 (arm A2) |
| C | Forward evidence gate + category auto-block (ryanfrigo) | Block × placement phase (pregame vs in play) | §4.7 |
| D | Edge-versus-book gate + half-Kelly (OctagonAI) | EV × DraftKings book move; staleness gates on book stamps | §4.5, §5 |
| E | Order-book recording + shadow-fill replay (Homerun, ayan-goel) | Not a leg-probability model. Our equivalent is the tracker quote path, used here for steam windows, quote age and the forward shadow seed | §5, §7 |

The repos themselves were not fetched (web access is withheld in this runner). Their descriptions come from the audit file and CLA-196 §1.

## 3. Data and method

| Panel | File (all written by earlier briefs) | Rows used | Dates |
|---|---|---:|---|
| Tracker legs: first and last pre-tip quote, raw `model_p`, model snapshot time, result | `CLA-645_scripts/e645.jsonl` → `CLA-660_scripts/r660.jsonl` | 32,188 prepared; 18,115 in the steam band | Dec 3–26 |
| Injury label first/last, projected minutes | `CLA-638_scripts/path.jsonl` | joined on leg | Dec 3–26 |
| DraftKings open→close total move per leg | `CLA-638_scripts/dk_join.jsonl` | 12,653 | Dec 3–26 |
| In-game Kalshi NBA spread/total sides, 80–98c | `CLA-638_scripts/live_sides.jsonl` | 9,241 (4,883 test) | Dec 9–13 |
| Placed legs with placement minutes to tip | `CLA-644_scripts/j644.jsonl` | 7,272 | Oct–Dec 26 |
| Forward shadow seed (no outcomes) | `CLA-645_scripts/e645_raw.jsonl` | 1,583 | Dec 27 starts |

Definitions used throughout (`r660.jsonl`):

- `m0`, `m1`: the mid `(ask + bid)/2` at the first and last pre-tip tracker quote. `w1` = last width in cents.
- `st = m1 − m0` is **Kalshi steam**. It is only evaluated when the first and last quotes are 60+ min apart (`dt ≥ 60`). Buckets: down ≤ −2c, up ≥ +2c, else flat.
- `gap0 = model_p − m0` and `gap1 = model_p − m1`, using the raw production `model_p`, which is side-oriented (checked by sport × side). **EV** = `gap1 ≥ 0.02`.
- `mage` = minutes from model snapshot to last quote.
- **Steam band** = `0.80 ≤ m1 ≤ 0.99`, `w1 ≤ 5`, `dt ≥ 60`. The width cap follows the CLA-125 quote-width trap.
- **Metrics:** hit rate; residual vs current mid (`y − m1`) and vs ask; paired Brier difference model minus mid; overclaim `log(model_p / m1)`. SEs are clustered by game; P12 also clusters by date.
- **Walk-forward offset:** `b = Σx(y − m1)/(Σx² + 0.5)` on strictly earlier dates, first 5 dates burn-in; `p = clip(m1 + b·x, 0.01, 0.99)`; ΔBrier vs `m1`, game-clustered.

## 4. Results

### 4.1 EV × Kalshi steam (`p1_ev_x_steam.json`)

Residual vs current mid in pp, with game-clustered z:

| Sport | Cell | n | Hit | Mid | vs mid | z | Model − mid Brier | Overclaim/leg |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | EV, steam down | 220 | 0.886 | 0.844 | +4.19 | 1.83 | −0.0024 | 0.057 |
| NBA | EV, flat | 712 | 0.865 | 0.856 | +0.96 | 0.78 | +0.0007 | 0.048 |
| NBA | EV, steam up | 162 | 0.858 | 0.859 | −0.08 | −0.03 | +0.0013 | 0.046 |
| NBA | no EV, steam down | 484 | 0.826 | 0.861 | −3.46 | −2.31 | +0.0007 | −0.036 |
| NBA | no EV, flat | 5,133 | 0.894 | 0.892 | +0.21 | 0.49 | +0.0024 (z 3.9) | −0.042 |
| NBA | no EV, steam up | 1,355 | 0.873 | 0.883 | −0.98 | −1.09 | +0.0028 | −0.057 |
| NHL | EV, steam down | 283 | 0.876 | 0.865 | +1.18 | 0.47 | +0.0007 | 0.053 |
| NHL | EV, flat | 447 | 0.897 | 0.860 | +3.71 | 2.31 | −0.0015 | 0.052 |
| NHL | no EV, steam down | 167 | 0.934 | 0.889 | +4.52 | 2.31 | +0.0005 | −0.001 |
| NHL | no EV, flat | 425 | 0.901 | 0.899 | +0.24 | 0.16 | +0.0001 | −0.001 |
| NCAAB | EV, steam down | 252 | 0.825 | 0.852 | −2.66 | −0.91 | +0.0095 | 0.076 |
| NCAAB | EV, up | 1,156 | 0.899 | 0.895 | +0.38 | 0.32 | +0.0027 | 0.055 |
| NCAAB | no EV, up | 3,826 | 0.922 | 0.917 | +0.51 | 0.85 | +0.0039 (z 4.6) | −0.046 |

(Cells with under 25 legs are in the file and omitted here: NHL EV up 22, NHL no-EV up 24.)

**Confirmation cells** (EV at the *first* quote, then steam):

| Sport | Later steam | n | vs current mid | z |
|---|---|---:|---:|---:|
| NBA | up (moved toward model) | 598 | +0.17 | 0.12 |
| NBA | flat | 760 | +0.57 | 0.45 |
| NBA | down (moved away) | 86 | +8.08 | 2.90 |
| NCAAB | up | 3,720 | +0.84 | 1.31 |
| NCAAB | down | 154 | −2.16 | −0.62 |
| NHL | flat | 424 | +4.04 | 2.45 |

Reading:

- A model edge that the market then "confirms" is fully priced. This is the SharpLab claim ("positive CLV proves edge") turned into a pre-bet test, and it fails.
- The model's Brier is worse than the mid in every large cell (z 3.9–4.8 in the biggest NBA and NCAAB cells) and significantly better in none.
- Two patterns look interesting in-sample and are checked in §4.2 and §4.9:
  - NBA down-steam legs split by whether the model still sees edge (+4.2 vs −3.5 pp).
  - NHL legs run above mid in most cells.

### 4.2 Walk-forward offsets (`p2_wf_offsets.json`)

| Arm | x | NBA ΔBrier (z) | NHL ΔBrier (z) | NCAAB ΔBrier (z) |
|---|---|---|---|---|
| A1 | `gap1` (edge-nba EV) | +0.00002 (0.15) | −0.00043 (−1.45) | +0.00008 (1.09) |
| A2 | `st` (CLV-to-now) | +0.00001 (1.02) | +0.00003 (1.33) | +0.00002 (0.36) |
| A3 | `gap1` × [steam down] | −0.00002 (−0.31) | +0.00004 (0.63) | +0.00005 (0.91) |
| A4 | `gap1` × [steam up] | +0.00002 (0.35) | +0.00001 (0.79) | +0.00003 (1.03) |
| A5 | `gap0` × [steam up] (confirmation) | +0.00002 (0.47) | −0.00006 (−1.91) | 0.00000 (0.06) |
| | test legs | 6,623 | 878 | 6,156 |

All 15 are null. The best arm, NHL A1, is z −1.45. NHL legs beat the mid in the second half whether or not the model saw EV (H2: EV +4.9, no-EV +3.7 pp; `p10_split_half.json`). That is an NHL level effect, already logged as the CLA-637 NHL points-NO shadow, not a model effect. NCAAB's fitted coefficient flips sign over time (b −0.21 → −0.06).

### 4.3 Injury news and model age (`p3_news_model_age.json`, NBA band, no steam-window filter)

| Cell | n | Hit | Mid | vs mid | z | Model − mid Brier |
|---|---:|---:|---:|---:|---:|---:|
| Label unchanged "Not listed", EV | 1,223 | 0.864 | 0.854 | +1.04 | 1.01 | +0.0009 |
| Label unchanged "Not listed", no EV | 7,779 | 0.887 | 0.888 | −0.16 | −0.43 | +0.0023 (z 4.2) |
| Listed, unchanged, EV | 26 | 0.808 | 0.859 | −5.08 | −0.58 | +0.0073 |
| **Label changed (news), EV** | 18 | 0.778 | 0.853 | −7.50 | −0.75 | +0.0068 |
| Label changed (news), no EV | 127 | 0.913 | 0.884 | +2.97 | 1.36 | +0.0034 |
| Model age < 60 min, EV | 1,049 | 0.866 | 0.853 | +1.26 | 1.14 | +0.0008 |
| Model age 60–180, EV | 40 | 0.875 | 0.861 | +1.40 | 0.31 | +0.0009 |
| Model age 180–720, EV | 70 | 0.871 | 0.862 | +0.99 | 0.28 | +0.0006 |
| **Model age ≥ 720 min, EV** | 108 | 0.815 | 0.856 | −4.11 | −0.93 | +0.0042 |

Label transitions in the NBA tracker: 137 Day-To-Day → Not listed, 56 Not listed → Day-To-Day, 26 Questionable → Not listed and 10 Not listed → Questionable. NHL legs carry no injury label in this file.

Reading: when news lands or the model is old, the model's "edge" over the mid is the mid having already moved. Those picks run below price, directionally. This is exactly CLA-196's EV failure, concentrated where the model is stale. The fix is to stop reading the model there; adjusting the mid would be wrong. The 20-minute news hold (CLA-114: Kalshi lags ESPN by 10–20 min; CLA-651) stays a hold-and-requote rule.

### 4.4 Isotonic on in-game state (`p4_live_isotonic.json`)

| Band (in-game mid) | n | Hit | Mid | Isotonic | ΔBrier iso − mid |
|---|---:|---:|---:|---:|---:|
| 80–85c | 1,050 | 0.820 | 0.818 | 0.787 | +0.0030 |
| 85–90c | 1,039 | 0.868 | 0.876 | 0.851 | +0.0011 |
| 90–95c | 1,457 | 0.911 | 0.926 | 0.905 | +0.0006 |
| 95c+ | 1,337 | 0.970 | 0.965 | 0.970 | +0.0003 |
| All | 4,883 (28 games) | | Brier 0.08814 | Brier 0.08928 | +0.00114 (z 1.17) |

Spreads and totals are both worse (+0.0011 and +0.0012). The training window was two NBA nights (Dec 9–10), so the map over-corrects in the bands where those nights ran low.

The 90–95c in-game band does hit 1.5 pp under its mid. That fits CLA-651 (the ask premium grows near expiry) and CLA-644 (placed live legs about 0.85). But a refit map does not fix it out of sample. The working answer stays:

- no in-play legs on pregame tickets;
- in shadow, price any in-play leg at no more than 0.85.

### 4.5 Sportsbook (DraftKings) move × EV (`p7_dk_x_ev.json`, `p7b_wf_dk.json`)

| Sport | DK move vs leg | EV | n | vs mid | z |
|---|---|---|---:|---:|---:|
| NBA | FOR | EV | 304 | +3.77 | 1.80 |
| NBA | AGAINST | EV | 346 | −0.19 | −0.11 |
| NBA | FLAT | EV | 303 | +1.89 | 0.82 |
| NBA | any | no EV | 6,033 | −0.26 to +0.37 | ≤ 0.46 |
| NCAAB | AGAINST | no EV | 772 | −2.58 | −1.09 |

Walk-forward: NBA B1 (`gap1` × DK FOR) +0.00006 (z 0.45), B2 (× AGAINST) 0.00000, B3 (DK sign) +0.00011 (z 1.45); NCAAB +0.00010 to +0.00012. All are worse than the mid.

**Look-ahead flag:** `dk_join` uses the ESPN-recorded DraftKings close, which is stamped near tip, while the Kalshi "last" quote is earlier. Any DK effect here is therefore biased *toward* looking useful, and it still fails. This agrees with CLA-607/635/638: book steam passes through to the Kalshi mid.

### 4.6 Dabble 16 and top-16 accuracy (`p6b_top16_cap2.json`)

NBA + NHL, 13 slates (dates with 40+ band legs), top 16 by score, at most 2 legs per game and one per player:

| Score | Leg hit | Mean mid | Perfect 16/16 | Expected perfect (mid product) | ≤ 1 miss |
|---|---:|---:|---:|---:|---:|
| Last mid | 95.67% | 0.965 | 5 | 7.42 | 12 |
| Stale first mid | 93.27% | 0.960 | 5 | 6.85 | 10 |
| Raw model | 92.79% | 0.932 | 5 | 4.19 | 7 |
| Mid + ½·gap (EV blend) | 93.27% | 0.962 | 3 | 7.13 | 10 |
| Last mid, down-steam legs dropped | 95.67% | 0.964 | 5 | 7.35 | 12 |
| Last mid − 2c if EV | 96.15% | 0.965 | 5 | 7.41 | 13 |

- With one leg per game only 5 slates qualified (`p6_top16.json`): last mid 95.0%, model 95.0%, EV blend 93.75%.
- The last-mid vs last-mid-minus-EV difference is one leg in 208, which is noise.
- For Dabble slips (exactly 16 legs), rank by the freshest available market probability.
  - Re-quote first: a stale first mid loses about 2.4 pp per leg.
  - Never re-rank by a repo model or EV blend.
  - Dabble's own engine p stays its ranking input (CLA-567 §4.6). This replay only says that adding model EV hurts.

### 4.7 Category auto-block × phase (`p5_block_x_phase.json`, placed legs, NCAAB excluded, ask 0.80–0.99)

| Walk-forward blocked? | Phase at placement | n | Games | Hit | Ask | vs ask | z |
|---|---|---:|---:|---:|---:|---:|---:|
| no | pregame | 1,855 | 119 | 0.887 | 0.887 | +0.01 | 0.01 |
| no | **in play** | 116 | 16 | 0.836 | 0.906 | **−6.97** | −2.67 |
| no | no stamp | 2,846 | 330 | 0.883 | 0.886 | −0.37 | −0.51 |
| yes | pregame | 84 | 12 | 0.893 | 0.911 | −1.82 | −0.50 |
| yes | in play | 39 | 5 | 0.872 | 0.892 | −1.97 | −0.36 |
| yes | no stamp | 649 | 85 | 0.892 | 0.911 | −1.84 | −1.37 |

On placed legs the block is mildly in the right direction (−1.8 pp, never significant). On tracked legs it was wrong-way (CLA-196 +1.5 pp; CLA-567 in every sport). The in-play loss is in the *non-blocked* cells, so the block is no substitute for an in-play check at submission.

### 4.8 Protected star floors (`p9_prot_phase.json`)

| `*PROT` YES ask | Phase | n | Games | Hit | Ask |
|---|---|---:|---:|---:|---:|
| 96c+ | pregame | 21 | 12 | 1.000 | 0.971 |
| 96c+ | no stamp | 69 | 26 | 1.000 | 0.975 |
| 90–95c | pregame | 134 | 18 | 0.873 | 0.922 |
| 90–95c | in play | 21 | 5 | 0.762 | 0.922 |
| 90–95c | no stamp | 134 | 34 | 0.851 | 0.924 |
| < 90c | pregame | 181 | 22 | 0.796 | 0.835 |
| < 90c | no stamp | 211 | 35 | 0.730 | 0.836 |
| < 90c | in play | 18 | 4 | 1.000 | 0.856 |

- The 96c floor holds under every timing. Sub-96c `*PROT` YES legs lose, and lose most in play.
- No `*PROT` leg has a tracker quote path (`steamFH_down` count 0, because the path fields are null), so `*PROT` steam stays `NOT_EVALUATED`.
- The 18 of 18 under-90c in-play cell covers 4 games and changes nothing.

### 4.9 The two in-sample leads under stress (`p10`–`p12`)

**S660-1, the NBA adverse-steam split.** These are NBA band legs whose Kalshi mid fell 2c+ over an hour or more.

| Split | Model still ≥ 2c above new mid ("EV") | Model not above ("veto") |
|---|---|---|
| Dec 3–14 | +2.77 pp (117) | −4.57 pp (329), z −2.5 |
| Dec 15–26 | +5.81 pp (103) | −1.13 pp (155), z −0.44 |
| Mid 80–90c | +4.73 pp (202), z 2.13 | **−5.22 pp (390), z −2.88; date-clustered z −2.20** |
| Mid 90c+ | −1.83 pp (18) | +3.81 pp (94), z 1.82 |
| Steam 2–4c | +3.76 (156) | −3.38 (396), z −2.0 |
| Steam ≥ 4c | +5.25 (64) | −3.86 (88), z −0.96 |
| Model below new mid | | −3.88 (374), z −2.07 |
| All dates except Dec 10 and Dec 12 | | −0.80 pp (332), date z −0.44 |

By class: NBA NO ceilings −2.9 pp (367 legs) and NBA YES floors −5.3 pp (117 legs).

How to read it:

- The sign holds in both halves, and it is consistent with CLA-640 ("unabsorbed steam ≥ 4c against blocks") and CLA-645 ("screened legs that steam against −5.4 pp vs screen ask").
- But it lives on two slates.
- It reverses at 90c+, the band we care most about.
- The matching continuous walk-forward arm (A3) is null.
- It was found after looking at 27 cells.

**Verdict:** a shadow veto only (§7, flag `S660_1_VETO_SHADOW`). It never changes p or rank, and it is not a live rule.

**Reconciliation with CLA-662 (sibling brief, finished during this run).** CLA-662 found that `model_p` is frozen intraday: it moved 1c+ between first and last quote on 13 of 5,568 NBA 85c+ legs. So here `gap1 ≈ gap0 − steam`, and the S660-1 split is a split by where the frozen model sat *before* the move:

- **"Veto" legs:** the model was already at or below the old mid, and the price fell toward it.
- **"EV" legs:** the model was above the old mid, and the price fell away from it.

CLA-662's shadow S662-1 (mid down 3c+ with a flat model, all legs) ran −1.5 pp in train (58 legs) and −7.5 pp in test (55 legs), z about −1.1. That is the same family. Count S660-1 and S662-1 as **one hypothesis family with two looks** in the ledger, and evaluate them together forward. Nothing in this brief needs an intraday model re-run: news reaches legs only through the mid.

**NHL "model sees edge".** NHL legs beat the mid in both EV and no-EV cells in the second half. There is no model-specific effect (§4.2), so no lead is opened.

## 5. Gate specification: timing, staleness, gates and boosts

Order of checks at submission. Each check returns PASS, HOLD/REQUOTE, BLOCK or NOT_EVALUATED. NOT_EVALUATED is never read as PASS (CLA-650).

| # | Check | Exact definition | Threshold | Action | Evidence |
|---|---|---|---|---|---|
| 1 | Sport | `sport ∈ {nba, nfl, nhl, ncaab, ncaaf, mlb}` | — | BLOCK otherwise; NCAAB → BLOCK on live tickets | standing order |
| 2 | Protection | YES player prop must be `*PROT`; `*PROT` YES ask | ask ≥ 0.96 | BLOCK if not `*PROT` or ask < 0.96 | §4.8; CLA-196/286/567/635 |
| 3 | Phase at submit | `in_play = now ≥ tip` recomputed at submission (not the pool's `phase` or `is_live`) | — | BLOCK in-play legs on pregame tickets; in shadow price them at `min(mid, 0.85)` | §4.4, §4.7; CLA-644/650/651 |
| 4 | Quote freshness | `quote_age = now − last Kalshi quote time` | > 90 min | REQUOTE before pricing or ranking | §4.6 (stale first mid −2.4 pp); CLA-607/629 |
| 5 | Two-sided quote and width | `width_c = round(100·(ask − bid))`, bid > 0 | > 5c | Exclude from 85%+ selection (one-sided books anchor at ask) | CLA-125/637 |
| 6 | Injury news | ESPN label at model time ≠ label now, or label change in the last 20 min | 20 min | HOLD 20 min, then REQUOTE; player not found → HOLD (`NOT_EVALUATED`), never pass on None | §4.3; CLA-114/650/651 |
| 7 | Book freshness | Odds API `last_update` for the matched book line (never `sharp_age_min` file mtime) | > 10 min, or no stamp | Sharp veto disabled (`BOOK = STALE/NOT_EVALUATED`); does not change p | CLA-635/636/651 |
| 8 | Kalshi steam | `steam = mid_now − mid_at(now − ≥ 60 min)` | ≤ −2c = DOWN | No p change (absorbed). DOWN legs feed the S660-1 shadow check | §4.1–4.2, §4.9 |
| 9 | Repo model fields | `model_gap = model_p − mid`; `model_age = now − model_generated` | gap ≥ 2c = `REPO_EV_INFO`; age ≥ 720 min or news after snapshot → model `NOT_EVALUATED` | Informational only, never a boost | §4.1–4.3, §4.5 |
| 10 | S660-1 shadow | NBA, 0.80 ≤ mid < 0.90, steam DOWN, model usable and gap < 2c, width ≤ 5c | — | Log `S660_1_VETO_SHADOW`; no selection effect | §4.9 |
| 11 | Ticket audit | `p_ticket = Π mid`; `model_overclaim_x = exp(Σ log(model_p/mid))` | — | Print both; stake in dollars as Blaine requests; Kelly never used | §4.1; CLA-567 |

**Boosts:** none. No recipe in this section earns a probability uplift from live or sharp confirmation. Boost = 0.

**Pseudocode** (the full port is `cla660_niche_live_gate.py`):

```
for leg in candidate_pool:
    st = evaluate(leg_state_at_submit(leg))        # checks 1-10, in order
    if st.holds contains BLOCK_*:           drop leg
    elif st.holds contains HOLD_* / REQUOTE: re-fetch Kalshi quote (+ ESPN after 20 min), re-run evaluate
    p_leg = st.mid                           # never model_p, never iso(model_p)
rank surviving legs by p_leg (Kalshi) / engine p (Dabble), entity and game caps as in CLA-356..391
if a safer rung is at its cap: switch player (never a tighter rung on the same player)
ticket = ticket_audit(rows, stake_usd)       # p_ticket at mid, overclaim line, S660-1 count
write shadow rows (schema below) before any placement; post-mortem joins y later
```

## 6. Impact by leg type

| Leg type | What changes | What does not |
|---|---|---|
| **Protected star floors (`*PROT` YES)** | Hard floor at 96c under every timing (90/90). In-play sub-96c is the worst cell (0.762 at a 0.922 ask) | No steam or model input; tracker has no `*PROT` path |
| **Right-tail breakouts** (high YES rungs, under 80c) | Nothing testable here. The tracker band starts at 80c, and CLA-196 §3.10 found isotonic tails worse on 14 of 18 tables | Keep line-relative tables; no repo calibration |
| **Independent extreme tail-total/spread boosters** | In-game spread/total isotonic is rejected (§4.4). DraftKings move is not a boost (§4.5). Booster price = current Kalshi mid with a fresh book stamp for the veto only | No live boosters on pregame tickets; NHL in-game shadow S651-1 stays separate |
| **Dabble 16** | Re-quote before ranking (+2.4 pp/leg vs stale quotes). Never re-rank by model/EV (−3 pp). Exactly 16 legs | Engine p stays the Dabble rank (CLA-567) |
| **Combo multiplier efficiency** | `model_overclaim_x` printed per ticket. EV legs overclaim about 0.05 log-points each (10 legs ≈ 1.6×). Price at the mid product | No Kelly; stake is Blaine's dollar amount |
| **Pre-bet audit** | Add the shadow row (§7) to the immutable pre-bet snapshot: phase at submit, quote age, steam window, book stamp, injury transition, model age | `--skip-audit` never used |
| **Post-mortem** | Join `y` to shadow rows. Report S660-1, REPO_EV_INFO, MODEL_STALE and MODEL_PRE_NEWS hit vs mid. Kalshi-leg CLV stays a post-mortem column only | CLV never a pre-bet input (§4.1) |

## 7. Shadow-output schema `cla660.niche_live.v1`

One JSON row per candidate leg, written before placement (forward seed: `shadow_cla660_dec27.jsonl`, 1,583 Dec 27 rows, no outcomes):

| Field | Type | Definition |
|---|---|---|
| `schema` | str | `cla660.niche_live.v1` |
| `leg` | str | `TICKER:side` |
| `sport`, `market`, `side` | str | core-6 sport; tracker market; yes/no |
| `slate` | date | Pacific start date |
| `lead_min_last_quote` | int | minutes from last quote to tip |
| `ask`, `bid`, `width_c` | num | current quote; width in cents |
| `mid_first`, `mid_last` | num | first and current mid |
| `steam_c`, `steam_window_min` | num | `100·(mid_last − mid_first)`; window length (steam valid only if ≥ 60) |
| `model_p`, `model_gap_c`, `model_age_min` | num | raw model, `100·(model − mid)`, minutes since model snapshot |
| `overclaim_log` | num | `log(model_p / mid_last)` |
| `p_leg` | num | `mid_last` (capped at 0.85 if in play) |
| `flags` | obj | `WIDE_QUOTE`, `STEAM_NOT_EVALUATED`, `ADVERSE_STEAM`, `REPO_EV_INFO`, `S660_1_VETO_SHADOW`, `MODEL_STALE`, `REQUOTE_STALE_LAST_QUOTE`. The prototype adds `IN_PLAY_AT_SUBMIT`, `MODEL_PRE_NEWS`, `BOOK`, `BOOK_MOVE_AGAINST`, `YES_PROP_WITHOUT_PROT`, `NON_CORE_SPORT`, `LIVE_EXCLUDED_SPORT`, `INJURY_NOT_FOUND` |
| `holds` | list | BLOCK_/HOLD_/REQUOTE codes from §5 (prototype) |
| `selection_effect` | str | always `none_shadow_only` |
| `y` (post-mortem only) | int | joined after settlement |

The ticket row (`cla660.niche_live.v1.ticket`) has: `n_legs`, `stake_usd`, `p_ticket_mid`, `model_overclaim_x`, `legs_with_holds`, `s660_1_count`, `dabble_16_ok`.

Dec 27 forward seed counts:

- 661 of 1,583 legs are in the 0.85–0.99 band with width ≤ 5c.
- Flags: ADVERSE_STEAM 182, MODEL_STALE 104, REPO_EV_INFO 467, S660_1_VETO_SHADOW 22, STEAM_NOT_EVALUATED 162, WIDE_QUOTE 72.
- REQUOTE_STALE_LAST_QUOTE fired on 666 rows. That is the tracker's logging cadence before tip, not placement staleness; at placement, quote age is measured from the live quote.
- Mean overclaim in band: −0.028 (the model sits below the mid on average).

## 8. Promotion criteria (all must hold; none is met today)

1. **Forward only.** Shadow rows are written before tip on slates Dec 28 onward. The Dec 27+ results stay sealed for research until Backtest 05 rules allow them.
2. **S660-1 veto:** at least 300 flagged NBA legs across 15+ dates, with hit vs current mid ≤ −3 pp at date-clustered t ≤ −3.0. No single date may carry more than 25% of the summed residual. The result must hold separately in 80–85c and 85–90c. At 90c+ it must not reverse (it currently does).
3. **Any model/EV/steam/book arm:** a walk-forward ΔBrier vs the current mid < 0 at t ≥ 3.0 on a single-contract paper test, counted in the multiple-testing ledger (this brief adds 22 walk-forward arms, 12 ranking arms and about 125 descriptive cells).
4. **Ticket replay:** a mid-priced ticket win rate that is not worse at the 95% level, with every standing rule enforced (`*PROT` 96c+, no NCAAB, no in-play on pregame tickets, switch-player cap rule, Dabble 16).
5. **Blaine reviews and says yes** before any change to live tickets, Dabble slips or model code.

## 9. Multiple-testing ledger (this brief)

| Family | Count | Best result | Verdict |
|---|---:|---|---|
| P1 EV × steam cells | 27 | NBA EV-then-down +8.1 pp (86) | descriptive |
| P2 walk-forward offsets | 15 | NHL A1 z −1.45 | null |
| P3 news / minutes / model age | 16 | news EV −7.5 pp (18) | process gate |
| P4 in-game isotonic | 1 | +0.00114 (worse) | reject |
| P5 block × phase | 6 | blocked pregame −1.8 pp | reject as guard |
| P6/P6b ranking arms | 12 | 1 leg in 208 | rank by last mid |
| P7 DK cells / P7b walk-forward | 12 / 6 | NBA FOR-EV +3.8 / walk-forward null | null |
| P8 class split | 13 | — | descriptive |
| P9 `*PROT` × phase | 8 | 90/90 at 96c+ | re-confirmed |
| P10–P12 stability | 16 | 80–90c veto date z −2.2 | S660-1 shadow |

Machine-readable: `CLA-660_scripts/multiple_testing_ledger.jsonl`.

## 10. Limitations

- **Sports coverage:** the tracker holds only NBA, NCAAB and NHL. NFL, NCAAF and MLB legs have no quote path, so every live/sharp check for them is `NOT_EVALUATED` by construction.
- **In-game sides:** 5 NBA nights (Dec 9–13) and 28 test games. There is no in-game NHL ladder after Dec 13 (CLA-651).
- **Projected minutes** never change within a tracker leg, so minutes news is untestable. NHL injury labels are absent.
- **DraftKings join:** the close is stamped near tip, a possible look-ahead (§4.5). The null survives it.
- **Placement-phase stamps** exist for about 2,100 of about 5,600 placed band legs; "no stamp" legs are reported separately.
- **Repos not fetched:** recipe descriptions come from on-disk notes. The OctagonAI "5 gates" are not listed anywhere on disk; §5 is our own gate list.
- **The Python port is unexecuted.**

## 11. Files

`research/claude_architect/reports/CLA-660_scripts/`:

- `README.md`: inputs and every program as run.
- `r660.jsonl`, `r660i.jsonl`: prepared legs.
- `p1_ev_x_steam.json` … `p12_date_cluster.json`: result tables.
- `shadow_cla660_dec27.jsonl`: forward seed.
- `multiple_testing_ledger.jsonl`.
- `cla660_niche_live_gate.py`: unexecuted gate port.
