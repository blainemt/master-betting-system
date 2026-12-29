# CLA-430 — Failure-mode and post-mortem review: arena official-scorer SOG bias (catalog NHL-03)

Claude Architect worker 2, 2026-12-27, 22:00–22:10 PT. Research and post-mortem only: no bets, no RFQs, no production edits, no daemons touched, no SQLite opened, no Dec 27+ results opened. Scripts and extracts: `research/claude_architect/reports/CLA-430_scripts/`.

Personas: **Devon** (builder) ran the joins and counterfactuals; **Maya** (red-team) audit is in section 9; this is not an exploration slot.

---

## 0. Verdict (read this first)

1. **No placed ticket was lost because of the rink. No rink rule would have saved any.** Across 118 settled NHL-bearing Kalshi tickets (Dec 1–22; all 118 lost) and 1,829 NHL ticket legs, a rink veto in the hypothesised direction would have rescued **1** ticket. It would have removed 45 missed legs and 255 winning legs (15.0% miss rate in the vetoed set against 13.1% baseline). Even at the most generous assumption (points scale one-for-one with the rink's shot effect), the rink term explains **at most 4.3%** of any of the 194 pre-game NO-ceiling miss margins. That puts **0 of 194** misses above the 25% "material" bar.
2. **On placed Kalshi legs the observed sign is the opposite of the hypothesis, and one game drives it.** In high-SOG rinks, NO player ceilings beat their ask by +3.9 pts; in low-SOG rinks they trailed by −4.1 pts (high minus low +8.0 ± 7.5 game-clustered, z +1.1). The hypothesis predicts a negative sign. Drop the 6–0 NSH–CHI game on Dec 3 (a low-SOG rink, 20 of 33 NO 2+ point legs missed across 21 tickets) and the gap shrinks to +3.7 ± 5.9.
3. **The rink terms on SOG legs sort both sides the same way, so they reflect dispersion, not a counting shift.** Production 1+ SOG floors (pre-game, 650 legs) hit 89.5% in high own-form rinks against 95.8% in low ones (−6.4 ± 3.2). A counting bias would push that the other way. NO ceilings at 90–95% hit −2.9 ± 1.0 in high rinks, which does match the hypothesis. A real scorer bias would move floors and ceilings in opposite directions; here both lose in high rinks. Adding the tilt worsens floor Brier (0.05888 → 0.05898). The 25 legs the tilt adds to the 90% set hit 84.0%, and the 13 it removes hit 92.3%.
4. **There is no betting surface.** Kalshi lists no NHL SOG series (reconfirmed by CLA-241/334/336). Dabble SOG legs are 1.5/2.5/3.5 lines priced 48–64%. They hit 60% overall, and by host-rink bucket 58.1% / 54.5% / 67.4% (high / mid / low, n 43/55/43; high minus low −9.3 ± 10.4). These legs do not belong in a 16-leg accuracy slip whatever the rink.
5. **The failure mode that actually shows up is same-game NO-ceiling stacking and leg reuse, not the rink.** On a ticket, a group of 5+ NO ceilings from one game had at least one miss 59.0% of the time; a single leg missed 23.0% of the time. The standing "no player NO ceiling traps" order and the CLA-410 leg-reuse finding already cover this. No new rule is proposed here.
6. **Recommendation: KILL NHL-03 as a selector, veto, haircut or booster filter on every surface** (Kalshi tickets, `*PROT` floors, tail-total boosters, Dabble). Keep one log-only post-mortem column (`rink_share_of_miss`, schema in section 7) so future losses can be checked in a single lookup. No promotion path is open. Section 8 gives the only conditions that would justify reopening it.

This is the fifth independent look at NHL-03, after CLA-068, CLA-151, CLA-241 and CLA-336 (plus CLA-334 on adjacent SOG floors). It adds the **settled-ticket** and **two-sided counterfactual** views those briefs did not have. It does not change their verdict.

---

## 1. Question and hypothesis

Catalog row NHL-03 (`research/discovery/niche_micro_stats_catalog.md:73`): official scorers at some rinks may record shots on goal generously or stingily. If so, (a) SOG props at those rinks are mispriced, and (b) a SOG-driven points or totals model inherits a biased input. The catalog warns (line 111) that fixed percentages are hypotheses to measure, not constants.

This brief asks a narrower, post-mortem question. **Did this effect cause any settled losses, and would any rink rule have raised ticket or leg hit rates without discarding more winners than losers?**

Testable predictions under the counting-bias hypothesis (host rink factor `e > 0` means more SOG recorded):

| Leg type | Predicted sign in high-`e` rinks | Why |
|---|---|---|
| YES SOG floor (1+) | hits **more** | more shots recorded |
| NO SOG ceiling | hits **less** | more shots recorded |
| NO player points/goals/assists ceiling | **≈ 0** (recording bias) or **less** (if real volume) | scorers do not create goals |
| NO Over tail total | **≈ 0** or less | same |
| Dabble "Less" SOG | hits **less** | same as ceiling |
| Dabble "More" SOG | hits **more** | same as floor |

A real location shift must move opposite-side legs in opposite directions. That is the main diagnostic used below.

---

## 2. Data, sample sizes and leakage controls

| Source | Rows used | Dates | Role |
|---|---|---|---|
| `research/loss_autopsy/legs_all.jsonl` | 1,829 NHL legs on 118 tickets (1,641 pre-game) | Dec 1–22, 2026 | settled Kalshi tickets, graded legs |
| `CLA-151_scripts/wf_feat.jsonl` | 3,224 games; all 1,829 legs joined (0 misses, 0 neutral sites) | 2024-10-04 → 2026-12-22 | walk-forward as-of rink SOG effects |
| `CLA-336_scripts/legs336.jsonl` | 8,260 pre-game production SOG skater-games (650 floors at p ≥ 0.90; 5,094 ceilings at 0.90–0.95) | 2026-27 season to Dec 22 | candidate SOG legs, both placed-type and passed |
| `CLA-151_scripts/dab.jsonl` | 141 graded Dabble SOG legs with rink terms (112 Less, 29 More; 15 slates) | Oct 28 → Dec 17 | Dabble SOG accuracy |
| `CLA-241_scripts/res_fwd_dec26.json` | 11 games, 395 graded skaters | Dec 26 | last forward day before the sealed holdout |

**Leakage controls.**
- The rink factor `e82H` in `wf_feat.jsonl` is built from games strictly before each game's date: an expanding walk-forward with K=82 shrinkage toward zero, from CLA-151. So every ticket leg is scored out of sample against the factor.
- "Pre-game" means `placed_in_game` false and `lead_h` null or positive. That removes 188 in-game legs.
- For legs336, only rows whose forecast was stamped before puck drop are used (`pre`). CLA-241 found 4,601 of 12,861 rows stamped late.
- **No Dec 27+ results were opened.** `shadow_nhl03_20261227.jsonl` and `_20261228_prelim.jsonl` exist in CLA-241's folder and were not read.

**Probability used for calibration.** For Kalshi ticket legs I use the **ask** as the leg probability because it is the only price present on every row. Earlier work found the mid is the better anchor (CLA-184/274/103), but mids are not in the ledger. Asks run about 1 pt high, so absolute gaps are biased about 1 pt toward "legs beat price". Bucket **differences**, which are what this brief tests, are unaffected.

**Clustering.** Ticket legs are heavily reused: 1,473 pre-game NO-ceiling rows are only 592 distinct legs across 47 games. All Kalshi standard errors are therefore clustered by game, `se = sqrt(Σ_g (r_g − gap·n_g)²) / N`. I also report a unique-leg version.

**Tooling.** The parallel runner refuses `python3`, so all passes are inline jq (README). The Python prototype in section 7 has not been executed.

---

## 3. Results — settled Kalshi tickets (the post-mortem proper)

### 3.1 What NHL legs were actually placed

| Market / side | Pre-game legs (non-void, ask present) | Hit | Mean ask |
|---|---|---|---|
| KXNHLPTS NO (points ceiling) | 729 | 84.1% | 82.6 |
| KXNHLGOAL NO (anytime-goal NO) | 534 | 91.6% | 89.7 |
| KXNHLAST NO (assist ceiling) | 210 | 84.8% | 91.6 |
| KXNHLTOTAL NO (Over-total NO, booster) | 38 | 97.4% | 88.7 |
| KXNHLTOTAL YES | 18 | 83.3% | 84.6 |
| KXNHLSPREAD NO | 43 | 69.8% | 83.9 |
| KXNHLPTS YES | 24 | 62.5% | 57.9 |
| KXNHLGAME (YES 5, NO 2) | 7 | 85.7% | 65.6 |

(Direct jq aggregate over pre-game, non-void rows with an ask. Assist NO ceilings missed their ask by 6.8 pts and spread NO legs by 14.1 pts; neither is rink-related, since section 3.2 shows no rink gradient. They are noted for the general NHL post-mortem queue.) **No placed leg is a SOG leg.** The topic can reach tickets only indirectly, through points, goals or assists ceilings and totals. 89% of NHL ticket legs (1,634 of 1,829) were NO player ceilings, a construction the standing orders now forbid.

### 3.2 NO player ceilings by host-rink bucket (game-clustered)

| Rink bucket (`e82H`) | Leg rows | Games | Hit | Ask | Hit − ask | SE (cl.) |
|---|---|---|---|---|---|---|
| high (> +0.008) | 288 | 15 | 85.1% | 81.2 | **+3.9** | 5.3 |
| mid | 860 | 21 | 89.1% | 88.0 | +1.0 | 3.8 |
| low (< −0.008) | 325 | 11 | 82.8% | 86.9 | **−4.1** | 5.3 |
| low, excluding NSH–CHI Dec 3 | 292 | 10 | 87.7% | 87.4 | +0.2 | 2.5 |

- **High minus low: +8.0 ± 7.5 (z +1.1).** That is the wrong sign for the hypothesis. Without NSH–CHI it is +3.7 ± 5.9 (z +0.6).
- **Unique legs** (592, one row per distinct leg): high +2.3 ± 3.6, mid +1.5 ± 3.0, low −6.0 ± 4.6. Overall the NO ceilings hit exactly at ask (85.6% vs 85.6). OLS slope of `hit − ask` on `e82H` is +0.87 per unit of `e`, which is +0.7 pts for a one-SD rink (0.0153). That is again the wrong sign and negligible.
- **By market** (high / low gap): PTS +4.0 ± 5.9 / −13.1 ± 8.4; GOAL +8.0 ± 4.5 / +4.8 ± 0.7 (3 low games); AST −19.7 ± 10.9 (6 legs, 2 games) / −0.2 ± 4.1.
- **By home/road:** the low-bucket shortfall is all home skaters (−10.5 ± 10.6, 171 rows). Road skaters at low rinks beat the ask (+3.3 ± 3.6). That is the NSH–CHI signature: NSH were the home team.

### 3.3 The single largest loss cluster

On Dec 3, NSH beat CHI 6–0 at Nashville (`e82H` −0.022, a low-SOG rink). NO 2+ point legs on four NSH skaters (Marchessault 2, Bourque 2, O'Reilly 3, Stamkos 3) were reused across **21 tickets**: 33 rows, 20 misses, residual −13.95 against the ask. This one game accounts for **35% of all pre-game NO-ceiling misses in low rinks**.

A rink rule would not have caught this game. The counting-bias hypothesis says a low-SOG rink makes NO ceilings **safer**, so the rink signal was on the wrong side of the biggest NHL loss in the ledger. The cause was a home blowout landing on one team's stacked NO ceilings, reused across tickets.

### 3.4 Two-sided ticket counterfactual

Rules applied to pre-game NO player ceilings only. "Rescuable" means a lost ticket whose every miss, in any sport, is a vetoed leg, assuming a replacement leg hits. That is an optimistic upper bound.

| Rule | Leg rows vetoed | Misses removed | Winners removed (passed winners) | Miss rate in vetoed set | Tickets touched | Lost tickets rescuable |
|---|---|---|---|---|---|---|
| **R-H** veto at high rinks (`e82H` > +0.008), the hypothesised direction | 300 | 45 | 255 | 15.0% | 57 | **1** |
| **R-L** veto at low rinks (opposite, data-mined) | 337 | 57 | 280 | 16.9% | 79 | **0** |
| **R-M** veto on matchup `0.5(e82H − e82A)` > +0.008 | 247 | 25 | 222 | 10.1% | 48 | **0** |
| baseline (all pre-game NO ceilings) | 1,473 | 193 | 1,280 | 13.1% | — | — |

- None of the 118 NHL tickets won, so no winning ticket would have been broken. All the "passed winner" cost is at the leg level: every rule discards 4.9 to 8.9 winning legs per miss removed. A rule needs a vetoed-set miss rate well above baseline to pay; R-H is +1.9 pts and R-M is −3.0 pts.
- Tickets missed by a median of 6 legs (median 34 legs per ticket). Only 5 tickets missed by exactly 1, and 3 of those single misses were NHL legs. Removing one leg type cannot rescue tickets built like this.
- **Miss attribution:** for all 194 pre-game NO-ceiling misses, `rink_share_of_miss = |l10_mean · e82H| / (actual − thr + 1)` has mean 0.9% and maximum 4.3%, even at elasticity 1 (the upper bound). **0 of 194** reach the 25% material bar. Under pure recording bias (elasticity 0) the share is 0 by construction.

### 3.5 Tail-total boosters

KXNHLTOTAL NO (NO Over, the approved booster type), pre-game: high 4/4, mid 25/26, low 8/8. The one booster miss was in a mid rink. KXNHLTOTAL YES: high 6/9 (ask 82.3), mid 7/7, low 2/2. The sample is too small to separate, but there is no failure to explain. CLA-336's game-level table (2,578 games) shows no rink gradient in 10+ goal games (7.9% / 6.4% / 8.3% high / mid / low). **The rink should not enter the tail-total booster filter.** Goalies, xG and referees stay as the filters.

---

## 4. Results — SOG candidate legs (placed-type and passed, both sides)

### 4.1 Production SOG floors and ceilings by own-form rink bucket (legs336, pre-game)

| Leg class | Bucket (`v82`) | n | Games | Hit | Claim | Hit − claim | SE (cl.) |
|---|---|---|---|---|---|---|---|
| 1+ floor, p ≥ 0.90 | high | 133 | 58 | 89.5% | 92.9 | −3.4 | 2.8 |
| | mid | 352 | 136 | 94.9% | 92.9 | +2.0 | 1.1 |
| | low | 165 | 57 | 95.8% | 92.8 | +3.0 | 1.6 |
| NO ceiling, 0.90 ≤ p < 0.95 | high | 1,188 | 77 | 90.7% | 92.7 | −1.9 | 0.8 |
| | mid | 2,794 | 170 | 91.3% | 92.7 | −1.4 | 0.5 |
| | low | 1,112 | 73 | 93.7% | 92.7 | +1.0 | 0.6 |

- Floors high minus low: **−6.4 ± 3.2** (z −2.0). A counting bias predicts **+**, so this is the wrong sign.
- Ceilings high minus low: **−2.9 ± 1.0** (z −2.9). This matches the hypothesis, and it is the same cell CLA-151 found and CLA-241 re-tested.
- **Both sides hit less in high-`v82` contexts.** A location shift cannot do that. The pattern fits CLA-241's reading of baseline contamination: the season shot rate is already inflated or deflated by the skater's own home rink, so the "high" group is the noisier group, not the over-counted one. The z −2.9 ceiling cell has now been looked at four times. Under that multiple testing, and with CLA-241's walk-forward haircut failing (Brier −0.00016 ± 0.00017, z −0.9) and the Dec 26 forward gap at −0.1 ± 2.4, it is not promotable.

### 4.2 Two-sided tilt counterfactual on the 90% floor set

Tilt: `p0_tilt = 1 − (1 − pk[0])^(1 + v82)`, the Poisson zero-term under a `(1+v82)` scaling of the mean.

| Set | n | Hit | Claim | Meaning |
|---|---|---|---|---|
| Base 90% floors | 650 | 94.0% | 92.9 | production is calibrated (+1.1 ± 0.9) |
| **Added by tilt** (passed winners the rule would have picked up) | 25 | **84.0%** | 90.2 | the "found" legs are worse than the claim (−6.2 ± 7.4) |
| **Removed by tilt** (legs the rule would have passed on) | 13 | **92.3%** | 90.2 | the "dropped" legs were fine |
| Brier over the 675-leg union | — | base 0.05888 | tilt 0.05898 | tilt is worse by +0.00010 |

The tilt trades good legs for bad ones in both directions. Separately, no venue lists a 1+ SOG leg (CLA-334), so these floors are model-only either way.

### 4.3 Dabble SOG legs by host-rink bucket (141 graded)

| Bucket (`eH`) | n | Hit | Engine p (n) | Less: n / hit | More: n / hit |
|---|---|---|---|---|---|
| high | 43 | 58.1% | 64.3 (36) | 34 / 58.8% | 9 / 55.6% |
| mid | 55 | 54.5% | 63.6 (51) | 44 / 54.5% | 11 / 54.5% |
| low | 43 | 67.4% | 65.1 (38) | 34 / 64.7% | 9 / 77.8% |

- High minus low: −9.3 ± 10.4 (z −0.9). On Less legs, −5.9 ± 11.8, which matches the hypothesis but is noise. More legs at high rinks hit **less** (55.6% vs 77.8%, 9 each), which is the wrong sign. The same both-sides pattern appears again.
- **Dabble 16-leg impact.** The weakest SOG bucket still hits under 70%, so any SOG leg is the weakest leg on a 16-leg slip. Earlier work found that Dabble legs need mid ≥ 0.965 to hit about 95% (CLA-393). A rink adjustment of ±1–3% cannot lift a 48–64% leg anywhere near that bar. **Fix: keep SOG legs off Dabble accuracy slips.** That fix is independent of the rink.

### 4.4 Dec 26 forward day (last slate before the sealed holdout)

Across 11 games, the correlation between CLA-241's expected rink shift and the realised game shot deviation is 0.25 (t ≈ 0.8). The slope is 3.1 against an expected 1, which is noise at this n. Floors in high rinks hit 84.6% (n 13) and low 100% (n 8): the same "high floors underperform" sign as the season. Ceilings at 90–95%: high 90.8% (65), mid 91.0% (133), low 90.9% (44), so no ceiling gap. CLA-241's miss post-mortem: 35 missed 90%+ legs, all `ARENA_NOT_MATERIAL`, maximum share 4.1%.

---

## 5. Failure-mode taxonomy (what actually lost, and whether the rink touches it)

| # | Failure mode | Evidence here | Rink-connected? | Fix that would have raised hit rate | Status |
|---|---|---|---|---|---|
| F1 | Same-game NO-ceiling stacking on one team (home blowout) | NSH–CHI Dec 3: 20/33 misses, 21 tickets. Groups of 5+ ceilings from one game: any-miss 59.0% vs 23.0% for single legs | **No** (rink sign wrong) | game/team cap + no player NO ceilings | already a standing order; CLA-410 leg reuse; CLA-336/334 caps |
| F2 | Leg reuse across tickets amplifies one bad game | 1,473 rows from 592 legs; one game touches 21 tickets | No | wave overlap cap (CLA-391 index) | existing rule |
| F3 | Mega-tickets (median 34 legs) cannot clear | 118/118 lost; median 6 misses | No | smaller tickets with high-mid legs | existing (CLA-311 small vs big trade-off noted) |
| F4 | SOG legs on Dabble at 48–64% | 60% hit; no rink bucket above 67.4% | Marginal (noise) | exclude SOG from 16-leg accuracy slips | **new explicit recommendation (not rink-based)** |
| F5 | Rink tilt adds overconfident floors | added 25 legs hit 84.0% | **Yes, harmful** | do **not** apply rink tilt | kill |
| F6 | Ceiling 90–95% underperforms in high own-form context | −2.9 ± 1.0 in-sample; walk-forward z −0.9; Dec 26 null | Partly (baseline contamination) | none promotable; Dabble-only surface | shadow log only |

Cap counterfactual for F1 (all pre-game NO ceilings, keeping the two highest-ask legs per ticket-game): kept 723 legs with 93 misses (12.9%), dropped 750 with 100 (13.3%). The cap does not make individual legs more accurate. It reduces **correlated** multi-miss exposure, which matters for whether a ticket clears and does not show up in leg hit rates. That is consistent with CLA-334/336 finding near-independence for different-player SOG legs but strong same-team script dependence for points ceilings.

---

## 6. Fixes ranked by impact on winning each leg

1. **Protected star floors (`*PROT YES`).** No change. No placed `*PROT` leg is NHL SOG and no Protected NHL series exists (CLA-334: all 18 Protected series are NBA/NFL). The rink must not be used to rate an NHL points floor: the points-ceiling slope is wrong-signed and 0.7 pts per SD.
2. **Right-tail breakouts.** Do not use the rink as a breakout signal. High-rink "More" SOG legs hit 55.6% (n 9), and the tilt-added floors hit 84.0%.
3. **Independent extreme tail-total boosters (NHL NO Over 9.5).** Keep goalie/xG/referee filters and add **no** rink filter: there is no gradient in 10+ goal games across 2,578 games, and the boosters on the 38 placed legs went 37/38.
4. **Dabble 16-leg accuracy.** Exclude NHL SOG legs from accuracy slips regardless of rink. If Blaine wants an SOG leg anyway, the rink column should be ignored. Its best bucket is still under 70% and its direction flips between Less and More.
5. **Combo multiplier efficiency.** The rink offers nothing here. Same-game NO-ceiling stacking (F1) is where the multiplier was wasted, and it is already ruled out.
6. **Pre-bet / post-mortem auditing.** Add one **log-only** column, `rink_share_of_miss` (section 7). Post-mortems can then dismiss the "scorer cost us" story in one lookup instead of a new brief. It is never a gate.

---

## 7. Implementable output (shadow only)

### 7.1 Feature definitions

| Feature | Definition | Source |
|---|---|---|
| `rink_e82_host` | as-of K=82 shrunk log effect of the host rink on both-team SOG, from games before the slate date: `e = Σ(log T_home_games − log T_league) / (n + 82)` style expanding estimate (CLA-151 §4) | `wf_feat.jsonl.e82H` / CLA-241 `state241_<cutoff>.jsonl` |
| `rink_e82_visitor_own` | same, for the visiting team's own home rink | `e82A` |
| `rink_matchup` | `0.5 · (rink_e82_host − rink_e82_visitor_own)` (correct split for an opponent-adjusted baseline; CLA-151 trap) | derived |
| `rink_bucket` | `high` if `rink_e82_host > +0.008`, `low` if `< −0.008`, else `mid` | derived |
| `miss_margin` | for a NO ceiling miss: `actual − thr + 1` (stat units past the line) | ledger |
| `rink_shift_stat[el]` | `l10_mean · rink_e82_host · el`, `el ∈ {0 (recording), 1 (volume upper bound)}` | derived |
| `rink_share_of_miss[el]` | `|rink_shift_stat[el]| / miss_margin` | derived |
| `rink_verdict` | `RINK_MATERIAL` if share at el=1 ≥ 0.25, else `RINK_NOT_MATERIAL` | derived |
| `ticket_game_ceilings` | count of pre-game NO player ceilings from the same game on the same ticket | ledger |
| `flag_game_stack` | `is_ceiling_no and ticket_game_ceilings ≥ 3` | derived |

### 7.2 Pseudocode (post-mortem stage)

```
for leg in settled_ticket_legs where sport == nhl:
    rink = asof_rink_table[leg.game_id]           # built only from games before slate_date
    row = base fields + rink terms
    if leg is NO ceiling and leg missed:
        margin = actual - thr + 1
        share  = |l10_mean * rink.e82H| / margin   # volume upper bound
        verdict = RINK_MATERIAL if share >= 0.25 else RINK_NOT_MATERIAL
    row.flag_game_stack = NO ceiling and (#NO ceilings same ticket & game) >= 3
    row.applied = false                           # never gates, never re-prices
summary: game-clustered hit - ask by rink_bucket; verdict counts; misses in game stacks
```

Prototype: `CLA-430_scripts/cla430_rink_postmortem.py` (unexecuted; `--selftest` holds a hand-computed fixture, the NSH-style leg with share 0.0099). Command for whoever can run Python:

```
python3 research/claude_architect/reports/CLA-430_scripts/cla430_rink_postmortem.py --selftest
python3 research/claude_architect/reports/CLA-430_scripts/cla430_rink_postmortem.py \
  --ledger research/loss_autopsy/legs_all.jsonl \
  --rinks research/claude_architect/reports/CLA-151_scripts/wf_feat.jsonl \
  --out /tmp/cla430_rinkpm.jsonl
```

Expected parity with this report's jq passes: 1,829 rows; low-bucket gap −4.1 ± 5.3 pts; 0 `RINK_MATERIAL` among pre-game NO-ceiling misses. Minor differences may arise because the prototype keeps rows without an ask out of the gap but in the verdict count (194 vs 193).

### 7.3 Shadow-output schema `cla430.rinkpm.v1` (one row per NHL ticket leg)

| Field | Type | Notes |
|---|---|---|
| `schema` | str | `"cla430.rinkpm.v1"` |
| `slate_date`, `combo`, `ticker`, `market`, `side`, `player`, `player_team`, `game_id`, `home`, `away` | str | identifiers |
| `is_home`, `pregame`, `is_ceiling_no`, `flag_game_stack`, `applied` | bool | `applied` is always false |
| `ask`, `p_leg` | float | `p_leg = cal_p` else ask (use mid when available) |
| `result` | str | hit / miss / void |
| `rink_e82_host`, `rink_e82_visitor_own`, `rink_matchup` | float | as-of |
| `rink_bucket` | str | high / mid / low |
| `miss_margin` | float/null | NO ceiling misses only |
| `rink_shift_stat`, `rink_share_of_miss` | object `{recording, volume_upper}` | |
| `rink_verdict` | str/null | `RINK_MATERIAL` / `RINK_NOT_MATERIAL` |
| `ticket_game_ceilings` | int | |

Final line: `cla430.rinkpm.v1.summary` with `gap_high/mid/low` (`n`, `games`, `gap`, `se_cl`), `miss_verdicts`, `misses_in_game_stacks`.

---

## 8. Promotion criteria (and why none are met)

NHL-03 could be reopened as a **ranking-only Dabble SOG input** only if all of the following hold on data after Dec 27, 2026 that has not been looked at:

1. **Opposite-side test passes:** in high-rink contexts, floors/"More" and ceilings/"Less" move in **opposite** directions, each by at least 1.5 SE (the location-shift diagnostic). Today both move the same way.
2. **Forward t ≥ 3.0** on the change in Brier versus the mid (not the ask), clustered by game, over at least 40 slates, with the tilt fixed in advance (`(1 + rink_matchup)` scaling, K=82, cut ±0.008). No re-tuning.
3. **Two-sided counterfactual is positive:** the legs the rule adds hit at least their claim, the legs it removes hit at most their claim, and the vetoed-set miss rate exceeds baseline by at least 3 pts with z ≥ 2.
4. **A venue exists:** a Kalshi SOG or Protected NHL series lists the leg, or Dabble prices a leg at mid ≥ 0.965.
5. **Logged in the multiple-testing ledger** with every look counted (section 9.3), and Blaine has seen it and said yes.

On Kalshi tickets the rink must never become a gate, veto or haircut: criteria 1 and 3 both fail there with the wrong sign.

---

## 9. Maya (red-team) audit

### 9.1 Attacks tried on Devon's findings

- **"The ticket sample is just 47 games; the null is underpowered."** True: a ±7.5-pt cluster SE cannot rule out a 3-pt effect. But the point estimate has the **wrong sign**. The SOG-leg sample (650 floors / 5,094 ceilings over 200+ games) has power and shows the both-sides pattern. The underpowered side cannot rescue a hypothesis the powered side contradicts.
- **"Ask is a biased anchor."** About +1 pt everywhere (CLA-103), so it cancels in bucket differences.
- **"In-game legs leaked in."** They were excluded with the `pre` flag. All 188 in-game rows are out of every Kalshi table above.
- **"The rink factor was fitted on the test games."** It was not: `e82H` is expanding walk-forward from CLA-151. CLA-241 rebuilt it independently and matched on all 3,224 shared games.
- **"The ±0.008 cut was chosen to fit."** It was fixed by CLA-151 before any ticket was joined. The continuous slope (+0.87 per unit, wrong sign) does not depend on it.
- **"NSH–CHI is a legitimate low-rink signal."** No. The NSH misses were points on goals, a 6–0 home blowout, and the rink effect −0.022 would have predicted *fewer* recorded events. The rink and the outcome point opposite ways.
- **"Dabble engine p already uses rink."** No: engine p is flat across buckets (64.3 / 63.6 / 65.1), so the rink was neither priced nor exploited.
- **Proxy-price trap.** No SOG leg on any surface has a Kalshi price, so every SOG "edge" here is against a model or a Dabble price, never an executable Kalshi ask.

### 9.2 Residual concerns

- The z −2.9 ceiling cell (4.1) is the strongest number in the brief. It survives only in-sample. Its walk-forward haircut failed and its forward day is null. It is the cell most at risk of being re-mined; it should be cited only with this history attached.
- `legs336.v82` is the own-form term (side-dependent), while ticket legs use the host term `e82H`. They are not the same feature. Section 4 tests the form production would have used; section 3 tests the catalog's "tonight's rink" form. Both are null or wrong-signed.

### 9.3 Multiple-testing ledger entries (count every look)

| # | Look | Result |
|---|---|---|
| 430-1 | Kalshi NO ceilings, host bucket, clustered | +8.0 ± 7.5 (wrong sign) |
| 430-2 | same, unique legs + slope | +8.3 ± 5.8; slope +0.87 (wrong sign) |
| 430-3 | same, by market and home/road | no consistent cell |
| 430-4 | ticket veto R-H / R-L / R-M | 1 / 0 / 0 rescuable |
| 430-5 | SOG 90% floors by own-form bucket | −6.4 ± 3.2 (wrong sign) |
| 430-6 | SOG ceilings 90–95 by own-form bucket | −2.9 ± 1.0 (re-look of CLA-151/241/336 cell) |
| 430-7 | tilt added/removed floors | 84.0% / 92.3% (harmful) |
| 430-8 | Dabble SOG by host bucket | −9.3 ± 10.4 |
| 430-9 | Dec 26 game shift vs deviation | r 0.25, n 11 |
| 430-10 | same-game ceiling stack cap | leg-level null, group-level risk confirmed (not rink) |

Prior NHL-03 looks: CLA-068, CLA-151 (≈ 12 looks), CLA-241 (≈ 8), CLA-336 (≈ 7). Cumulatively that is about 37 looks, so a single z of 2.9 is expected by chance.

---

## 10. Limitations

- The loss-autopsy ledger contains only lost NHL tickets (by construction), so "passed winners" can be measured only at the leg level, not the ticket level.
- The NHL ticket legs end Dec 22. Dec 26 NHL tickets were not regraded here (the CLA-241 forward day covers the SOG side). Dec 27+ is sealed.
- Ledger rows lack `ticker` in my extract, so unique legs are keyed on game + player + line. This could merge two different stat markets on the same player and line; the effect is small because market is near-constant per player-line.
- The Python prototype is unexecuted. The jq passes are the reference.
- The official scorer is never observed directly. The rink factor is an indirect proxy (catalog line 73), so "no rink effect on outcomes we bet" is the claim, not "scorers are unbiased".

---

## Appendix A — jq pass bodies (all ran from the repo root)

P1 (game-clustered NO-ceiling bucket gaps):
```
jq -s -c 'map(select(.pre and .res!="void" and .ask!=null and .s=="no" and (.m=="KXNHLPTS" or .m=="KXNHLGOAL" or .m=="KXNHLAST"))) | map(. + {y:(if .res=="hit" then 1 else 0 end)}) as $L | def cl($rows): ($rows|group_by(.g)|map({n:length, r:(map(.y - .ask)|add)})) as $G | ($G|map(.n)|add) as $N | (($G|map(.r)|add)/$N) as $gap | {n:$N, games:($G|length), hit:(($rows|map(.y)|add)/$N*1000|round/10), ask:(($rows|map(.ask)|add)/$N*1000|round/10), gap:($gap*1000|round/10), se_cl:((($G|map((.r - $gap*.n)*(.r - $gap*.n))|add)|sqrt)/$N*1000|round/10)}; {all:[("high","mid","low") as $b | {bk:$b} + cl($L|map(select(.bk==$b)))], drop_nshchi:[("high","mid","low") as $b | {bk:$b} + cl($L|map(select(.bk==$b and .g!="2026020454")))], by_mkt:[("KXNHLPTS","KXNHLGOAL","KXNHLAST") as $m | ("high","low") as $b | {m:$m,bk:$b} + cl($L|map(select(.bk==$b and .m==$m)))], home_road:[(true,false) as $h | ("high","mid","low") as $b | {home:$h,bk:$b} + cl($L|map(select(.bk==$b and .home==$h)))]}' research/claude_architect/reports/CLA-430_scripts/kalshi_nhl_legs_arena.jsonl
```

P2 (ticket counterfactual):
```
jq -s -c 'map(select(.res!="void")) | map(. + {ceil:(.s=="no" and (.m=="KXNHLPTS" or .m=="KXNHLGOAL" or .m=="KXNHLAST"))}) | group_by(.combo) | map({c:.[0].combo, sd:.[0].sd, tw:.[0].tw, tm:.[0].tm, tl:.[0].tl, pnl:.[0].pnl, nhl:length, fh:(map(select(.pre and .ceil and .bk=="high"))), fl:(map(select(.pre and .ceil and .bk=="low"))), mt:(map(select(.pre and .ceil and .mx > 0.008)))}) as $T | def rule($k): ($T|map({tw, tm, pnl, f:(.[$k])}) | {legs_flagged:(map(.f|length)|add), misses_removed:(map(.f|map(select(.res=="miss"))|length)|add), winners_removed:(map(.f|map(select(.res=="hit"))|length)|add), tickets_touched:(map(select((.f|length)>0))|length), lost_tickets_rescuable:(map(select((.tw|not) and .tm>0 and ((.f|map(select(.res=="miss"))|length)==.tm)))|length)}); {tickets:($T|length), R_high:rule("fh"), R_low:rule("fl"), R_matchup:rule("mt")}' research/claude_architect/reports/CLA-430_scripts/kalshi_nhl_legs_arena.jsonl
```

P4 (SOG floors/ceilings and tilt counterfactual): see README; core definitions `bk` from `.v82` at ±0.008, `p0t = 1 - pow(1 - .pk[0]; 1 + .v82)`, floor hit `.s >= 1`, ceiling hit `.s < .ck` with `0.90 ≤ .cp < 0.95`, rows `select(.pre and .neu==false)` on `CLA-336_scripts/legs336.jsonl`.

Miss attribution (upper bound):
```
... | select(.result=="miss" and .side=="no" and (.placed_in_game|not) and (.market in PTS/GOAL/AST) and .thr != null and .actual != null and .l10_mean != null) | {share: ((.l10_mean * e82H | fabs) / (.actual - .thr + 1))}
→ n 194, mean 0.0086, max 0.0433, n ≥ 0.25: 0
```
