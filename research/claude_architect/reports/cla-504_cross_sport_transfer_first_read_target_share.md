# CLA-504 — Cross-Sport Transfer: First-Read Target Share

**Worker:** Claude Architect (Worker 4) · **Written:** Dec 28, 2026 (PT) · **Status:** research/spec/prototype only. No bets, RFQs, live-code edits, daemon restarts or commits. No SQLite database opened. No results from games on or after Dec 27, 2026 were read; the holdout stays sealed.

**Catalog item:** NFL-07 (`research/discovery/niche_micro_stats_catalog.md`): receiver targets with `read_thrown=1` divided by the team's first-read targets.

**Roles used:** Devon (builder) built the analogs and joins. Maya (red team) wrote §6 and set the verdicts. Sora (explorer) wrote the leads in §10.

---

## 1. Bottom line

1. **The idea does not transfer as a leg-probability edge in any of the 6 core sports.** "First read" means the player the play is designed to go through first. In every sport its measurable stand-in is an opportunity share (usage, targets, power-play time, lineup slot), and the Kalshi mid already prices that share.
2. **New NBA test.** 10,330 priced Kalshi NBA player legs (Dec 3–25) were joined to each player's strict as-of usage rank on his team. Hit rate against the price-based probability `cp` showed nothing usable for the top two options: +0.5 pp at 85c+ and −1.7 pp at 90c+ (|z| ≤ 1.02). The only cell that looked like a signal was YES legs on a team's 6th-or-lower usage option priced 80–85c: 80.1% vs 86.8% in Dec 3–14, but 85.6% vs 87.0% in Dec 15–25. It reverses at 90c+ (+3.9 pp in Dec 15–25). A walk-forward offset made Brier worse at full strength (0.10652 vs 0.10621) and improved it by only 0.00014 at half strength. **Verdict: null.** The cell is already covered by the existing "no YES under 85c" rule.
3. **New NHL test.** As-of power-play share on 2,366 `KXNHLPTS` NO legs: every tier was within ±0.4 pp of `cp` (|z| ≤ 0.31). There are only 61 YES legs. **Null**, which repeats CLA-340.
4. **New NCAAF test (closest analog).** As-of target share from the previous ≤4 games explains 35.1% of same-game share (r 0.593, 1,248 receiver-games, 201 team-games). That is the same as the NFL figure of about 32% (CLA-133). The as-of top receiver was still the team's top target only 49.3% of the time. He reached 3+ targets 87.1% of the time and 5+ targets 72.6%. **A target tree cannot produce 90%+ floors in college football.**
5. **NFL, the source sport, has now been tested four times.** CLA-133, CLA-223, CLA-318 and CLA-412 were all null on leg probability. Real `read_thrown` charting is still not on disk. The only shadow tag (third-option WR −2.5 to −3.2 pp, CLA-318) never rescued a placed ticket (CLA-412).
6. **What to keep is a pre-bet audit tag, not a price adjustment.** §7 specifies `rank_strict` and `share`, a shadow schema, and one pre-registered forward test (NBA r6+ YES 80–85c). Nothing qualifies for promotion. Promotion would need forward t ≥ 3.0 and Blaine's sign-off.

---

## 2. What the idea is, stripped to its mechanism

Charted first-read share separates **designed** opportunity (the QB's first progression) from **residual** opportunity (checkdowns, scrambles, broken plays). It is supposed to help in three ways:

- **(a) Floors.** Designed volume should be more stable than residual volume, so YES floors on first-read players should miss less often.
- **(b) Right tail.** A player with high first-read share but low realized targets is due to regress upward, which favours breakouts.
- **(c) Concentration.** A team that funnels through one read has a more fragile offense when that read is taken away, which matters for tail totals and spreads.

To transfer, a sport needs two things: (i) a split between designed and residual opportunity that can be observed before the game, and (ii) evidence that the split carries information the price lacks.

---

## 3. Per-sport analog, data, expected effect, test plan

| Sport | Analog of "first read" | Data on disk (read-only) | Expected effect on leg hit probability | Test done here | Verdict |
|---|---|---|---|---|---|
| **NFL** | FTN `read_thrown=1` share; stand-ins are target share, WR+TE pool share, air-yards share and strict tree rank | nflverse PBP/weekly in prior extracts (`CLA-133_scripts/fr.jsonl`, `CLA-318_scripts/pp2.jsonl`, `CLA-412_scripts/legs_mech.jsonl`). **FTN charting is not in the repo.** | Small. Target share adds about 3e-4 Brier over the CLA-081 model. A real first-read signal would need about 7 R² points to move the 2+ reception 90% set from 93.2% to 95.0% (CLA-133 fidelity bar). | Prior work only (4 briefs) | Null; one shadow tag |
| **NCAAF** | Target share and receiver tree rank (charting does not exist) | `CLA-500_scripts/cfb_rg.jsonl` (receiver-game targets, Oct 27 – Dec 26) | Floors: as-of rank-1 reaches 3+ targets 87.1%, so no 90%+ floors. Unstable trees (49% rank-1 retention) favour NO on volume ceilings, but player NO ceilings are banned. | **Persistence, §4.3** | No floor use; data too thin for price tests |
| **NBA** | "First option" = strict as-of usage-share rank (FGA + 0.44·FTA + TOV). Designed-play share (play-type "isolation/PnR ball handler") is the closer twin but is not on disk. | `CLA-501_scripts/nba_box501.jsonl` (box, Oct 20 – Dec 25) + `nba_legs501.jsonl` (priced Kalshi legs, Dec 3–25) | (a) Star floors: priced. (b) Low-option YES legs near 80–85c might be over-priced. (c) Same-team usage is zero-sum, but floors were independent in NFL (CLA-318). | **Priced walk-forward, §4.1** | Null; one pre-registered forward cell |
| **NCAAB** | Usage-share rank; "go-to" scorer. Live tickets exclude CBB. | ESPN summaries `data/cbb/summaries/*.json` (box scores, 2026-27); `CLA-044_scripts/analysis_2027.jsonl` (game level) | Only relevant to Dabble and research. Bench depth, tempo and possession-type twins were all null (CLA-160/162/163/164). | Spec only (§5) | Not prioritized: no live use |
| **NHL** | Power-play unit-1 share (who the PP runs through) for points; even-strength shot share for SOG | `CLA-340_scripts/legs340.jsonl` (2,427 graded `KXNHLPTS` legs with strictly prior `ppshare`, `p_ppp1`) | Points legs are almost all NO (2,366 of 2,427), and player NO ceilings are banned. PP-share tiers make no difference. | **Priced tiers, §4.2** | Null (repeats CLA-340) |
| **MLB** | Lineup slot (1–3 = first read) giving PA share; bullpen "first call" (closer/setup) giving save and hold chances | None current (December is the off-season). Prior MLB briefs CLA-046 to CLA-444 were rejected or null. | Lineup slot sets plate appearances, but books and Kalshi post after lineups and price slot explicitly. Expected effect is zero once lineups are confirmed. | Spec only (§5) | Lowest priority; revisit at Opening Day |

---

## 4. Results (walk-forward, information strictly before tip-off)

### 4.1 NBA: strict as-of usage rank vs Kalshi price

**Setup.** The cutoff is the slate date at 12:00Z (04:00 PT, before any tip). For each team, the window is the last 8 games before the cutoff. Each player gets `share = Σu / Σu_team` and a strict rank by total (so missing games lowers rank). The baseline is `cp`, the tracker's price-based probability (between bid and ask, per CLA-103/184 "mid is the leg probability"). z is clustered by game. 10,330 of 10,685 legs matched (96.7%). The 355 unmatched have position-suffix tickers.

**YES legs (the type Blaine bets).** `n` is legs. Player-games are fewer because ladders share a player.

| Floor | Rank bucket | n | Hit % | cp % | Δ pp | z (game) | Brier(cp) |
|---|---|---|---|---|---|---|---|
| 80c+ | r1-2 | 903 | 87.5 | 88.0 | −0.5 | −0.41 | 0.1075 |
| 80c+ | r3-5 | 734 | 89.9 | 87.2 | +2.7 | +2.10 | 0.0903 |
| 80c+ | r6+ | 474 | 82.5 | 86.9 | −4.4 | −2.25 | 0.1421 |
| 85c+ | r1-2 | 658 | 90.6 | 90.1 | +0.5 | +0.39 | 0.0856 |
| 85c+ | r3-5 | 475 | 92.4 | 89.8 | +2.6 | +1.70 | 0.0708 |
| 85c+ | r6+ | 272 | 88.6 | 90.2 | −1.6 | −0.74 | 0.1004 |
| 90c+ | r1-2 | 318 | 90.9 | 92.6 | −1.7 | −1.02 | 0.0824 |
| 90c+ | r3-5 | 203 | 94.6 | 92.8 | +1.8 | +1.06 | 0.0524 |
| 90c+ | r6+ | 135 | 94.1 | 92.8 | +1.3 | +0.66 | 0.0571 |

Single-rank cells (YES, 80c+): r1 483 legs, 86.5% vs 87.9% (z −0.78); r3 305 legs, 91.8% vs 87.6% (z +2.18). All cells are in `CLA-504_scripts/res_nba_rank_cells.jsonl`.

**Stability by half (YES).** A = Dec 3–14, B = Dec 15–25.

| Floor | Bucket | A: n / hit / cp / z | B: n / hit / cp / z |
|---|---|---|---|
| 80c+ | r1-2 | 499 / 88.4 / 87.9 / +0.31 | 404 / 86.4 / 88.2 / −0.83 |
| 80c+ | r3-5 | 398 / 89.4 / 87.2 / +1.36 | 336 / 90.5 / 87.3 / +1.61 |
| 80c+ | r6+ | 266 / 80.1 / 86.8 / **−2.16** | 208 / 85.6 / 87.0 / −0.72 |
| 85c+ | r6+ | 149 / 87.2 / 90.2 / −0.87 | 123 / 90.2 / 90.1 / +0.05 |
| 90c+ | r1-2 | 163 / 90.8 / 92.7 / −0.78 | 155 / 91.0 / 92.5 / −0.66 |
| 90c+ | r6+ | 75 / 92.0 / 92.8 / −0.27 | 60 / 96.7 / 92.8 / +1.72 |

**By market (YES 80c+, r6+):** points −3.7 pp (n 89), rebounds −3.0 (248), assists −8.9 (61), threes −6.1 (76). None has |z| above 1.65. For r1-5 the same markets run +0.7, +0.4, −0.1 and +2.9 pp.

**Walk-forward Brier.** Offsets fitted per bucket on A and applied to B (948 YES 80c+ legs): `cp` 0.10621, full offset 0.10652 (worse), half-shrunk offset 0.10607 (−0.00014). That is far below any useful bar.

**NO legs (research only; player NO ceilings are banned on live tickets).** All 12 cells fall between −1.2 and +0.7 pp, with |z| ≤ 1.12. The exception is the unmatched `na` group at 85c+ (+3.6 pp, n 120), which is a name-join residue and not a feature.

**Reading (Maya-audited).**
- The r6+ deficit lives at 80–85c. It mostly disappears in the second half and flips at 90c+. That shape matches the known finding that YES legs under 85c fail (CLA-412: YES receiving under 85c hit 64.6% vs 75.3c). A usage rank adds nothing on top of it.
- The r3-5 surplus is the most consistent cell: +2 to +3 pp in both halves (z 1.4–1.6) and +2.7 pp pooled at 80c+ (z 2.10). It sits beside a reversed NFL finding (third-option WR −2.5 pp, CLA-318). Opposite signs in neighbouring sports argue against a shared mechanism. It is logged as a lead, not an edge.
- Star options at 90c+ run −1.5 to −1.9 pp in both halves (z about −0.7). That is consistent with a small public premium on star floors, but n = 318 cannot separate it from zero.

### 4.2 NHL: power-play share tier vs Kalshi price (`KXNHLPTS`)

| Side | PP-share tier (as-of) | n | Games | Hit % | cp % | Δ pp | z (game) |
|---|---|---|---|---|---|---|---|
| NO 80c+ | < 0.15 | 394 | 108 | 90.6 | 91.0 | −0.4 | −0.31 |
| NO 80c+ | 0.15–0.35 | 869 | 110 | 87.7 | 88.1 | −0.4 | −0.31 |
| NO 80c+ | 0.35–0.55 | 398 | 103 | 87.7 | 87.5 | +0.1 | +0.08 |
| NO 80c+ | ≥ 0.55 | 2 | 2 | — | — | — | — |
| YES (all) | all | 61 | 40 | 73.8 | 72.8 | +1.0 | +0.19 |

The < 0.15 tier flips sign between halves (−2.0 pp, then +4.0 pp). PP share does not help select NHL points legs. That matches CLA-340 ("no selector; same-unit pairs correlate 0.21"). The only NHL use for the concept is **exposure**: two legs from the same PP unit are positively dependent, so ticket construction should count them as one exposure.

### 4.3 NCAAF: target-share persistence (no prices)

| As-of rank (prev ≤4 games) | n | As-of share | Same-game share | P(≥3 targets) | P(≥5 targets) |
|---|---|---|---|---|---|
| 1 | 201 | 0.265 | 0.232 | 87.1% | 72.6% |
| 2 | 201 | 0.190 | 0.171 | 80.6% | 55.2% |
| 3 | 201 | 0.146 | 0.138 | 66.2% | 39.8% |
| 4+ | 1,828 | 0.044 | 0.045 | 21.8% | 7.3% |

The correlation between as-of share and same-game share is 0.593 (R² 0.351) over 1,248 receiver-games with as-of share ≥ 0.05 and team targets ≥ 15. The as-of rank-1 receiver led the team in targets 49.3% of the time. Shares regress about 12% toward the mean in one game (0.265 → 0.232).

Caveats:
- The window is only Oct 27 – Dec 26.
- Bowl-season opt-outs (CLA-029) will break trees in exactly the games that remain.
- There is no Kalshi NCAAF receiving-prop price panel on disk, so no leg-level test was possible.

---

## 5. Test plans for the untested analogs (ready to run; nothing launched)

**NCAAB usage rank.** Dabble/research only; no CBB legs on live tickets.
1. Parse `data/cbb/summaries/*.json` box scores with `cat … | jq` into player-game `{g, d, team, name, fga, fta, tov, min}`.
2. Use a strict 6-game window and the same `u` definition as NBA.
3. Join to graded Dabble NCAAB legs (CLA-088/112 tables) and any priced NCAAB player legs.
4. Report hit vs price by r1-2 / r3-5 / r6+ at 80/85/90%, and split by date half.
5. Pre-register the r6+ YES 80–85c cell only. Kill the test if |Δ| < 2 pp at n ≥ 300.

**MLB lineup-slot share.** At Opening Day 2027.
1. Feature: batting-order slot from the **confirmed** lineup, with as-of PA/game by slot.
2. Test against hits/total-bases floors priced *after* the lineup post.
3. Expected null, because books price the slot. The only plausible gain is the **timing gap**: legs priced from the projected lineup before the confirmed lineup posts. That belongs with the injury-latency work (CLA-114: Kalshi lags ESPN by 10–20 minutes), not with this feature.

**NFL with real charting.** Run only if FTN `read_thrown` lands in the repo.
1. Re-run CLA-133's fidelity bar. A charted first-read share must add at least 1–2 R² points on next-game target share before any leg test is worth running.
2. Then run CLA-223's pre-registered deep-role NO-ceiling forward test, as research only.

**NBA play-type twin.** If NBA Stats `synergyplaytypes` becomes readable, use the PnR-ball-handler + isolation possession share as the "designed" share, then test whether it adds anything over the usage rank in §4.1.

---

## 6. Red-team audit (Maya)

| Risk | Check | Result |
|---|---|---|
| Look-ahead in rank | Cutoff at 04:00 PT on the slate date; only games with `ts < cutoff` | Pass. The "same-day rank" trap from CLA-318 is avoided: the rank uses the team's previous 8 games, not the players listed for the scored game. |
| Holdout leakage | Max leg date Dec 25 (NBA), Dec 26 (NHL), Dec 26 (NCAAF) | Pass. Nothing on or after Dec 27 was read. |
| Rung clustering | z clustered by game; ladders of one player share a game | Pass. Naive z overstates the r6+ cell (−2.86 naive vs −2.25 clustered). |
| Multiple testing | About 75 looks in this brief (NBA 24 floor×bucket cells + 12 single-rank cells + 18 half cells + 8 market cells + 2 walk-forward; NHL 9 cells + 1 YES; NCAAF 1 descriptive) | At Holm α = 0.05 over 75 looks the threshold is about z 3.4. The best cell is |z| 2.25. **Nothing survives.** |
| Price anchor | Baseline is the price-based `cp`, not a research model | Correct comparison for leg selection (CLA-184/274: the mid is the leg probability). |
| Name-join bias | 3.3% unmatched, with position suffixes | Unmatched legs are excluded from rank cells. If they are traded or two-way players, the bias runs toward stable rotations. Minor. |
| Survivorship in rank | Totals-based rank pushes returning players down | Intentional (strict). A per-game-rate rank would mix in injury returns (the CLA-318 self-return effect, −5.5 pp, z −1.6, null). |
| Regime | 23 NBA slate dates, one season segment | Too short for seasonality. The second-half shrinkage of the r6+ cell is the main warning. |

---

## 7. Implementable spec (shadow only)

### 7.1 Feature definitions

| Field | Definition |
|---|---|
| `u` (opportunity unit) | NBA/NCAAB `FGA + 0.44·FTA + TOV`. NFL/NCAAF: first-read targets if charted, else targets. NHL: PP TOI seconds (points) or even-strength SOG (shots). MLB: plate appearances. |
| `window` | Team games strictly before the cutoff. NBA 8, NCAAB 6, NFL 8, NCAAF 4, NHL 10, MLB 15. |
| `asof_cutoff_utc` | `slate_date + "T12:00Z"` (04:00 PT) |
| `share` | `Σ_window u_player / Σ_window u_team` |
| `rank_strict` | Descending rank of `share` among all teammates with any `u` in the window |
| `rank_bucket` | `r1-2`, `r3-5` or `r6+` |
| `flag_low_option_yes_80_85` | `side == yes ∧ rank_strict ≥ 6 ∧ 0.80 ≤ mid < 0.85`. Audit tag only. Already redundant with the standing "no YES under 85c" practice. |

### 7.2 Pseudocode

```
for leg in pool (pre-bet, GET-only data):
    ranks = strict_ranks(sport, box_games, leg.team, slate_date+"T12:00Z")
    r = longest-key match of ticker player token to ranks
    emit ShadowRow(..., share=r.share, rank_strict=r.rank,
                   p_shadow = leg.mid,      # no offset: nothing promoted
                   promoted=false, action="NONE", stake_usd=0)
post-mortem: join shadow rows to settlements; update the forward cell in §8
```

The reference port is `CLA-504_scripts/first_read_share_xsport.py`. It was **never executed** because Python was refused in this runner. The golden values are the jq outputs in the same folder.

### 7.3 Shadow-output schema `cla504.first_read_xsport.v1`

| Key | Type | Note |
|---|---|---|
| `schema_version` | str | `"cla504.first_read_xsport.v1"` |
| `sport` | str | one of `nba`, `ncaab`, `nfl`, `ncaaf`, `nhl`, `mlb` |
| `slate_date` | str | YYYY-MM-DD (PT) |
| `team`, `player_key` | str | `player_key` = first initial + other name tokens, letters only, no suffix |
| `asof_cutoff_utc` | str | |
| `team_games_used`, `games_played_in_window` | int | |
| `share` | float | 4 dp |
| `rank_strict` | int | |
| `rank_bucket` | str | |
| `leg_ticker`, `leg_side`, `leg_mid` | str/str/float | |
| `flag_low_option_yes_80_85` | bool | |
| `p_shadow` | float | equals `leg_mid` until a cell is promoted |
| `promoted` | bool | always `false` |
| `action` | str | always `"NONE"` |
| `stake_usd` | float | always `0.0` |

### 7.4 How each pipeline should use it

| Pipeline | Use | Change to live behaviour |
|---|---|---|
| Protected `*PROT` YES star floors | Show `rank_strict` in the pre-bet audit. The rank does not change the probability: star floors at 90c+ ran −1.7 pp, not significant. | None. The *PROT YES 96c+ guidance (CLA-276/296) stays the binding filter. |
| Right-tail breakouts | No transfer. NCAAF rank-1 hit 5+ targets only 72.6%, and NBA top options carry no surplus. | None |
| Independent tail-total/spread boosters | Team concentration is null on NFL tails (0 of 20 tests, CLA-133). No new test supports concentration as a booster filter. | None |
| Dabble 16-leg slips | Tag legs with `rank_bucket` and avoid r6+ YES legs near the 80–85% band. That is the existing price-floor rule restated. | None (Blaine places Dabble himself; always exactly 16 legs) |
| Combo multiplier efficiency | Exposure: count same-PP-unit NHL legs as one exposure (CLA-340, r 0.21). Same-team NBA/NFL floors are independent (CLA-318). If a safer rung is at its exposure cap, switch players rather than tightening the rung. | None (already covered by the exposure ledgers) |
| Pre-bet / post-mortem audit | Add `rank_strict` and `share` to the post-mortem join so the §8 forward cell accumulates automatically | Shadow only |

---

## 8. Promotion criteria and the pre-registered forward test

- **Pre-registered cell (single test, counted in the ledger):** NBA YES legs with `rank_strict ≥ 6` and `0.80 ≤ mid < 0.85`.
  - Forward window: slates from Dec 27, 2026, graded only after the holdout policy allows it.
  - Hypothesis: hit − mid < 0.
  - Required for promotion: n ≥ 400 forward legs, game-clustered forward t ≤ −3.0, a negative sign in each of 3 consecutive two-week blocks, and a walk-forward Brier gain ≥ 0.0010 over the mid.
  - **Sunset:** Feb 28, 2027, or earlier if forward Δ > −1 pp at n ≥ 200.
- **Even if it passes,** the only allowed action is a pre-bet *veto tag*. It must not raise the probability of any other leg. Blaine has to see it and say yes first. A paper test on single contracts comes before any ticket use.
- **Nothing else from this brief is eligible.** NHL PP-share tiers, NBA r3-5 surplus and NCAAF tree rank are logged as tested and failed.

---

## 9. Multiple-testing ledger entry (to append by the ledger owner)

`CLA-504 | first-read share cross-sport | ~75 looks | best |z| 2.25 (NBA r6+ YES 80c+, game-clustered) | Holm threshold ≈3.4 | 0 survive | 1 forward cell pre-registered (§8)`

---

## 10. Exploration notes (Sora)

These leads are logged here because this brief may write only its own report. They can be copied to `research/alpha_scanner/EXPLORATION_LOG.md` by the log owner.

- **Hypothesis for Maya.** NBA secondary options (usage rank 3–5) beat the YES price by +2 to +3 pp in both halves (z 1.4–1.6). The mechanism could be that retail attention concentrates on the top two options and leaves the next tier under-priced. Test it forward together with the §8 cell, using the same data.
- **Mirror of the NFL result.** The NFL third-option WR runs −2.5 pp while the NBA r3-5 runs +2 to +3 pp. If both hold forward, the difference is structural: NFL target distributions are zero-sum and lumpy, while NBA usage spreads more evenly. That would argue for keeping per-sport opportunity-rank rules separate.
- **Dead end.** NHL PP share for points legs is a dead end for selection (third null after CLA-340). Its only value is exposure counting.
- **Dead end for floors.** NCAAF trees regress about 12% per game, and the top receiver keeps the top spot only half the time. The only possible use would be volume NO ceilings, which are banned.
- **Timing lead (MLB, Opening Day).** The gap between the projected lineup and the confirmed lineup is the only place lineup-slot share could beat the price. Route it to the injury-latency line of work (CLA-114).

---

## Appendix A: NBA join program as run (inline jq)

```
jq -s -c '
def nk: ascii_upcase | gsub("[^A-Z ]";"") | split(" ") | map(select(length>0 and . != "JR" and . != "SR" and . != "II" and . != "III" and . != "IV")) | (.[0][0:1] + (.[1:]|join("")));
(map(select(.p))) as $box
| ($box | [ .[] as $gm | $gm.p[] | {g:$gm.g, ts:$gm.ts, t, k:(.n|nk), n, u:(.fga + 0.44*.fta + .to), fga, min} ]) as $P
| ($P | group_by(.t) | map({key:.[0].t, value:.}) | from_entries) as $PT
| (map(select(.mk))) as $L
| ($L | map({t, dt}) | unique) as $TD
| ($TD | map(. as $x | ($x.dt + "T12:00Z") as $cut
    | ($PT[$x.t] | map(select(.ts < $cut))) as $prev
    | ($prev | map({g,ts}) | unique | sort_by(.ts) | .[-8:] | map(.g)) as $g8
    | ($prev | map(select(.g as $gg | $g8 | index($gg)))) as $p8
    | ($p8 | map(.u) | add) as $tu
    | ($p8 | group_by(.k) | map({k:.[0].k, n:.[0].n, us:((map(.u)|add)/$tu), gp:length, mpg:((map(.min)|add)/length)}) | sort_by(-.us) | to_entries | map(.value + {rk:(.key+1)})) as $rk
    | {key:($x.t+"|"+$x.dt), value:{ng:($g8|length), rk:$rk}}) | from_entries) as $R
| $L[] | . as $l | ($R[$l.t+"|"+$l.dt]) as $r
| ($l.tk|split("-")[2]|gsub("[0-9]+$";"")) as $tp
| ([$r.rk[] | select(. as $c | $tp | endswith($c.k))] | max_by(.k|length)) as $m
| {dt, g, mk, sd, thr, ask, bid, cp, hit, tk, t, ng8:$r.ng, rk:($m.rk // null), us:($m.us // null), gp8:($m.gp // null), mpg8:($m.mpg // null), nm:($m.n // null)}
' CLA-501_scripts/nba_box501.jsonl CLA-501_scripts/nba_legs501.jsonl > CLA-504_scripts/nba_legs_rank504.jsonl
```

The cell, half, market, walk-forward, NHL and NCAAF programs follow the same pattern. Their definitions are in `CLA-504_scripts/README.md`.

## Appendix B: sources reused

`CLA-501_scripts/nba_box501.jsonl`, `CLA-501_scripts/nba_legs501.jsonl`, `CLA-340_scripts/legs340.jsonl`, `CLA-500_scripts/cfb_rg.jsonl`; prior NFL-07 briefs CLA-133, CLA-223, CLA-318 and CLA-412; and CLA-340, CLA-103, CLA-184, CLA-274, CLA-276 and CLA-296 for the price-anchor and *PROT rules.
