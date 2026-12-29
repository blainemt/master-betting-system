# CLA-273: Implementation Prototype: "Not done"

**Author:** Claude Architect (Worker 5) · **Date:** 2026-12-27 (run 09:14–09:55 PT) · **Status:** research / spec / prototype only. No bets, RFQs, production edits, database access, commits or web requests. Every output below carries $0 at risk.

## Executive summary

1. **The topic is a section heading, not a feature.** "Not done" is the last section of `research/discovery/2026-12-26_discovery.md` (line 40): one bullet listing sources the scout did not reach (Kaggle winners, r/sportsbook, r/NBAanalytics). CLA-183 validated what those sources hold, rejected every Kaggle recipe (clip, sharpen, 80/20 blend), and specified a pre-bet audit (`joint_ratio`, anchor probability, sharpening guard) that it could not run. **This brief builds and runs that audit engine.**
2. **What was built.** Three stages, executed as inline `jq` on files on disk, with a Python port and unit tests beside the report (`CLA-273_scripts/`):
   - Stage A, leg audit: anchor probability `p_leg`, recipe values, three flags, Protected routing, scope check.
   - Stage B, ticket audit: joint claims, `joint_ratio`, dollar break-even payouts, verdict, post-mortem tag.
   - Stage C, sixteen-set selector: 16 legs ranked by `p_leg`, one per player, one per game for Kalshi, exactly 16 for Dabble, exposure-cap switch to a different player.
   - 35 fixture cases (18 legs, 13 tickets, 4 sets) with goldens from the executed stages. **The Python port and its tests were not executed**: the runner refused Python.
3. **The anchor is calibrated wherever the model disagrees with it.** On 9,667 tracked Kalshi legs (20 dates, Dec 3–25) the quote mid is within 1.3 points of the hit rate in all four model-disagreement bands. The 1,187 legs the model rated 5+ points above the mid hit 83.2% against 84.5% (mid) and 95.0% (model). The 1,543 legs the model rated 97%+ with a mid below 97% hit 92.6% against 92.5% (mid) and 97.7% (model).
4. **Leg-level Brier: anchor 0.06866, model 0.07305** (difference −0.00439, date-clustered SE 0.00070; better on 16 of 20 dates and in both halves). The gain is an NCAAB result (−0.00715). NBA is a tie (+0.00003, SE 0.00009) and NHL is −0.00030 (SE 0.00021).
5. **Ticket-level: the anchor's joint claim is calibrated; the model's is not.** Of 385 disjoint 16-leg one-per-game sets ranked by the model, 123 went 16-for-16. The anchor predicted 119.4, the model 165.5. In the 157 sets the audit flags, 24.2% were perfect against 28.0% (anchor) and 54.0% (model). A weight on the model's joint claim, learned on earlier dates, settled at zero or below in every configuration.
6. **Real placed tickets (175 tickets, 6,382 legs, Dec 1–25).** The 94 flagged tickets missed 574 legs. The model expected 489, the anchor proxy (ask − 1c) 551. That contrast comes from Dec 1–13; from Dec 14 the two sit on either side of the result (232 misses; model 217, anchor 246). The 81 clear tickets missed 346 against 335 on both.
7. **Ranking by the anchor wins more sets.** Top 16 one-per-game on 18 slates: model-ranked 269 of 288 legs (93.4%), 6 perfect slates; anchor-ranked 283 of 288 (98.3%), 13 perfect. On the Dec 26 forward slate (NBA and NHL only) the selector's set went 15 of 16, no flag fired, and the model scored slightly better than the mid (Brier +0.00050 for the anchor, SE 0.00021).
8. **Dabble 16-leg slips.** On 24 slates the 16 highest raw-model legs hit 253 of 384. The raw model expected 272.5, the walk-forward engine 247.2. The `joint_ratio` threshold is not usable for Dabble (median ratio 3.99 on 16 legs near 65%), so the audit tracks expected hits there and enforces the 16-leg count.
9. **Verdict: run the engine in shadow now; do not promote any rule to a hard block yet.** It is not a new edge. It is a guard that stops a ticket from being priced on a model claim the price contradicts, plus a ranking key. Section 9 gives the promotion tests. Today's shadow rows (1,310 legs, one 16-leg set) are saved with a registered forward test (section 7).

---

## 0. Scope, method and evidence tags

**Scope.** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. The scope check is part of stage A; a soccer fixture is rejected by it.

**Tags.** [M] measured in this run from files on the box. [R] taken from an earlier report or its saved extract. [D] arithmetic on other numbers. [H] my judgment. [U] not verified.

**Tools.** Inline single-line `jq` only. `python3 -c "print(1)"` was refused at the start of the run, so no Python ran and no parquet was read. No SQLite file was opened.

**Leak control.** The audit has no fitted parameter: thresholds (5 points, 0.97, ratio 1.5, 4 legs, 5c quote width) were fixed by CLA-183 before this run. Probabilities and quotes are the last pregame values. The one fitted quantity in this report, the weight on the model's joint claim (6.3), is fitted on strictly earlier slate dates.

**Errors.** Standard errors are clustered on slate date unless stated (game for the single-date Dec 26 slate). "ΔBrier" is anchor minus model; negative is better for the anchor.

---

## 1. What the topic is and what this prototype does

| Item | Finding |
|---|---|
| Brief title | "Implementation Prototype: Not done" |
| Source of the title | Heading at `research/discovery/2026-12-26_discovery.md:40`; content is a list of unreached sources [M] |
| Validation brief | CLA-183: recipes rejected; section 10 specified `p_anchor`, `joint_ratio`, rules A1–A4 and a Python file that was never run [R] |
| Gap CLA-183 left | "The audit thresholds … have no demonstrated power to separate good tickets from bad ones yet" (its section 13) [R] |
| This brief | Runs the engine on tracked legs, real tickets, a forward slate and today's slate; tests the thresholds with tickets on both sides of them |

The brief generator still promotes status headings to briefs (CLA-183 section 12). I did not edit the generator or the queue.

---

## 2. Feature definitions and thresholds

### 2.1 Leg features (stage A)

| Field | Definition | Inputs |
|---|---|---|
| `width` | ask − bid, own side | Kalshi quote |
| `p_anchor`, `anchor_src` | First available of: standard twin's mid for a `*PROT` leg (`twin_mid`); the `*PROT` leg's own mid (`prot_mid`); own mid (`mid`); a walk-forward table or engine probability (`table`); ask − 0.01 for ledger rows that have no bid (`ask_px`); else null (`none`). A mid needs 0 < bid ≤ ask < 1 and width ≤ 5c | quote, twin quote, table |
| `p_leg`, `p_leg_src` | `p_anchor` if present; else min(`cal_p`, 0.95) with source `model_cap95` | |
| `p_clip95`, `p_sharp97`, `p_blend80` | The three rejected recipes, computed for audit only | `cal_p`, `p_anchor` |
| `d_model_anchor` | `cal_p` − `p_anchor` | |
| `flag_over_anchor_5pp` | `d_model_anchor` > 0.05 | |
| `flag_97_unanchored` | `cal_p` ≥ 0.97 and (`p_anchor` null or < 0.97) | |
| `flag_sharpen_violation` | a supplied `p_used` exceeds both `cal_p` and `p_anchor` | builder's working probability |
| `scope_ok` | sport is one of the six (aliases `cbb`, `cfb` mapped) | |
| `prot_route` | For a YES player prop on Kalshi: `IS_PROT`, `ROUTE_PROT_TWIN` (standard series with a protected twin; `kalshi_ticker` is rewritten to the `*PROT` series) or `NO_PROT_TWIN` (no protected series exists; `kalshi_ok` false). Otherwise `NOT_REQUIRED` | 18 protected series from the GB-145 series table [R, CLA-261] |
| `unit`, `ladder` | game + player; game + player + market + side | |

Why the standard twin's mid comes first for a protected leg: the protected ask carries a premium of about 2.3–3.2c over its twin, and protected YES legs asked 90–96c hit 85–89% [R, CLA-171, CLA-205]. Its own mid is kept as `prot_mid` and is not accepted by the set selector.

### 2.2 Ticket features (stage B)

| Field | Definition |
|---|---|
| `joint_cal`, `joint_leg` | product of `cal_p`; product of `p_leg` |
| `joint_anchor` | product of `p_anchor`; null if any leg has no anchor |
| `joint_clip95`, `joint_sharp97` | what the recipes would claim |
| `joint_ratio` | `joint_cal` / `joint_leg` |
| `exp_miss_model`, `exp_miss_leg`, `sd_miss_leg` | Σ(1 − p) under each; √Σp(1 − p) under `p_leg` |
| `fair_payout_usd_model`, `fair_payout_usd_leg` | stake ÷ joint claim: the payout at which the ticket breaks even under each claim |
| `ev_usd_leg` | stake × posted multiplier × `joint_leg` − stake (when a multiplier is supplied) |
| `audit_overclaim` | rule A1 |
| `audit_fail` | list drawn from `SHARPEN`, `SCOPE`, `PROT`, `LEGCOUNT`, `UNPRICED` |
| `audit_verdict` | `FAIL` if any failure; else `WARN_OVERCLAIM` if A1; else `PASS` |
| `postmortem_tag` | on a graded ticket: `WON`; `OVERCLAIM` (lost and A1); `EXCESS_MISS` (2+ misses and misses − `exp_miss_leg` > 2 SD); else `AT_PRICE` |

### 2.3 Rules and thresholds

| Rule | Threshold | Shadow action | Evidence in this run |
|---|---|---|---|
| A1 over-claimed ticket | `joint_ratio` > 1.5, or 4+ legs with `flag_over_anchor_5pp` | `WARN_OVERCLAIM`; price the ticket on `joint_leg` | 6.3, 6.4 |
| A2 unanchored 97%+ leg | `flag_97_unanchored` | Use `p_leg`, never the model's 97% | 6.1, 6.2 |
| A3 sharpening guard | `flag_sharpen_violation` on any leg | `FAIL: SHARPEN` | CLA-183 sections 3, 6, 8 [R] |
| A4 post-mortem tag | lost ticket with A1 | tag `OVERCLAIM` before any leg-level story | 6.4 |
| Scope | any leg outside the six sports | `FAIL: SCOPE` | standing rule |
| Protected | Kalshi ticket holding a YES player prop on a standard series | `FAIL: PROT` | standing rule |
| Dabble count | Dabble slip with a leg count other than 16 | `FAIL: LEGCOUNT` | standing rule |
| Exposure cap | a capped ticker removes its whole player from the pool | `cap_action: SWITCH_PLAYER` | standing rule; fixture `K_cap_top` |

All thresholds are CLA-183's, unchanged. None was tuned here.

---

## 3. Prototype

### 3.1 Stages and how they ran

| Stage | File | Input | Output schema | Executed on |
|---|---|---|---|---|
| A leg audit | `stage_a_leg_audit.jq` | one raw leg per line | `cla273.recipe_audit.leg.v1` | 18 fixtures; 120 set fixtures; 1,310 tracker legs (Dec 27); 6,382 ledger legs; 1,265 Dec 26 legs |
| B ticket audit | `stage_b_ticket_audit.jq` | stage A rows with `ticket_id` (slurped) | `cla273.recipe_audit.ticket.v1` | 13 fixture tickets; 175 real tickets; 2 sets for Dec 27 |
| C sixteen-set | `stage_c_sixteen_set.jq` | cfg rows + stage A rows (slurped) | `cla273.sixteen_set.v1` | 4 fixture configs; Dec 26; Dec 27 |
| Python port | `recipe_audit_engine.py`, `test_recipe_audit_engine.py` | same | same | **not executed** |

`jq -f` is refused in this runner, so each stage was run by pasting the file's one-line body inline. The saved `.jq` files hold exactly those bodies. Commands and adapters are in `CLA-273_scripts/README.md`.

Core logic in the Python port (same branch order as the jq):

```python
def mid_of(ask, bid):
    if not (ask is not None and 0 < ask < 1) or bid is None or bid <= 0 or bid > ask or (ask - bid) > 0.0501:
        return None
    return (ask + bid) / 2.0

# anchor order inside leg_row()
if is_prot and twin is not None:      pa, src = twin, "twin_mid"
elif is_prot and own is not None:     pa, src = own, "prot_mid"
elif own is not None:                 pa, src = own, "mid"
elif 0 < (table_p or 0) < 1:          pa, src = table_p, "table"
elif ask_only and 0.02 < ask < 1:     pa, src = ask - 0.01, "ask_px"
else:                                 pa, src = None, "none"
p_leg = pa if pa is not None else (min(cal_p, 0.95) if cal_p is not None else None)

# ticket level
joint_ratio = joint_cal / joint_leg
audit_overclaim = joint_ratio > 1.5 or n_over_anchor_5pp >= 4

# set selector: rank by (-p_leg, width, ticker); best leg per player; then
k = 1 if venue == "kalshi" else ceil(16 / games_in_pool)      # legs allowed per game
# a ticker in cfg["capped"] removes its whole player: the replacement is another player
```

### 3.2 Unit-test examples (fixtures with goldens from the executed jq) [M]

| Case | Input | Expected |
|---|---|---|
| L01 | NBA NO ceiling, 0.95 / 0.93, model 0.945 | anchor `mid` 0.94, no flags |
| L02 | NCAAB total NO, 0.94 / 0.92, model 0.985 | `p_leg` 0.93; both flags true |
| L03 | quote 10c wide, model 0.975, no table | `anchor_src` none; `p_leg` 0.95 (`model_cap95`); A2 flag |
| L04 | NFL total, wide quote, table 0.93 | anchor `table` 0.93 |
| L05 | `*PROT` YES 0.97 / 0.95 with standard twin 0.95 / 0.93 | anchor `twin_mid` 0.94; A2 flag (model 0.972) |
| L07 | standard NBA YES prop | `ROUTE_PROT_TWIN`; ticker rewritten to `KXNBAPTSPROT-…` |
| L08 | NHL YES prop | `NO_PROT_TWIN`; `kalshi_ok` false |
| L09 | soccer moneyline | `scope_ok` false |
| L10 | `p_used` 0.999, model 0.975, mid 0.96 | `flag_sharpen_violation` true |
| L11 | ledger row, ask 0.94, no bid | anchor `ask_px` 0.93 |
| L15, L16 | ask at 1.00; bid above ask | no mid; capped model |
| T02 | 16 legs like L02, $10 stake | ratio 2.5076; `WARN_OVERCLAIM`; fair payout $12.74 (model) against $31.94 (anchor) |
| T03, T04, T07 | sharpened leg; unprotected YES prop; soccer leg | `FAIL` with `SHARPEN`, `PROT`, `SCOPE` |
| T05, T06 | Dabble slip of 15 legs; of 16 legs | `FAIL: LEGCOUNT`; no failure |
| T08–T11 | graded tickets | tags `OVERCLAIM`, `WON`, `AT_PRICE`, `EXCESS_MISS` |
| `K_nocap` | 20 games × 3 players × 2 rungs | 16 legs, one per game |
| `K_cap_top` | same, top-ranked rung at its exposure cap | that player's two rungs leave the pool; the game's leg becomes a different player |
| `D_6games` | Dabble, six games | exactly 16 legs, 16 players, 3 per game |
| `K_10games` | Kalshi, ten games | `INSUFFICIENT_GAMES`, `slip_ok` false |

The test file asserts full-row equality with the goldens (tolerance 1e-6) and repeats each case above as a named test.

---

## 4. Shadow-output schemas

One JSON object per line. Every row carries `schema`. `result` and `graded_ts_utc` are filled by the grader; rolling statistics must key on `graded_ts_utc` [R, CLA-116].

**Leg row, `cla273.recipe_audit.leg.v1`**

```json
{"schema": "cla273.recipe_audit.leg.v1", "id": null, "ticket_id": null, "stake_usd": null,
 "posted_multiplier": null, "slate": "2026-12-27", "venue": "kalshi",
 "leg": "KXNBAPTS-26DEC27CHAMIA-MIABPORTIS95-15:no", "ticker": "KXNBAPTS-26DEC27CHAMIA-MIABPORTIS95-15",
 "series": "KXNBAPTS", "side": "no", "sport": "nba", "market": "player_points",
 "player": "Bobby Portis", "thr": 15, "game": "401910197",
 "tip": "2026-12-27T15:00:00-08:00", "quote_ts": "2026-12-27T09:05:52-08:00",
 "ask": 0.9, "bid": 0.89, "width": 0.01, "cal_p": 0.9045, "model_p": 0.9344,
 "p_anchor": 0.895, "anchor_src": "mid", "p_leg": 0.895, "p_leg_src": "mid",
 "p_clip95": 0.9045, "p_sharp97": 0.9045, "p_blend80": 0.9026, "d_model_anchor": 0.0095,
 "flag_over_anchor_5pp": false, "flag_97_unanchored": false, "flag_sharpen_violation": false,
 "scope_ok": true, "is_player_prop": true, "is_prot": false, "prot_route": "NOT_REQUIRED",
 "kalshi_ticker": "KXNBAPTS-26DEC27CHAMIA-MIABPORTIS95-15", "kalshi_ok": true,
 "unit": "401910197|Bobby Portis", "ladder": "401910197|Bobby Portis|player_points|no",
 "result": null, "graded_ts_utc": null}
```

(A measured row from `shadow_legs_2026-12-27.jsonl`.)

**Ticket row, `cla273.recipe_audit.ticket.v1`** (today's Kalshi set, measured)

```json
{"schema": "cla273.recipe_audit.ticket.v1", "ticket_id": "SET16|2026-12-27|kalshi", "venue": "kalshi",
 "slate": "2026-12-27", "n_legs": 16, "n_games": 16, "stake_usd": 10, "posted_multiplier": null,
 "joint_cal": 0.556445, "joint_clip95": 0.43458, "joint_sharp97": 0.68271,
 "joint_leg": 0.517114, "joint_anchor": 0.517114, "joint_ratio": 1.0761,
 "n_unanchored": 0, "n_over_anchor_5pp": 0, "n_97_unanchored": 2, "n_sharpen_violation": 0,
 "n_out_of_scope": 0, "n_yes_prop_unprotected": 0,
 "exp_miss_model": 0.5746, "exp_miss_leg": 0.645, "sd_miss_leg": 0.7854,
 "fair_payout_usd_model": 17.9712, "fair_payout_usd_leg": 19.3381,
 "posted_payout_usd": null, "ev_usd_leg": null,
 "audit_overclaim": false, "audit_fail": [], "audit_verdict": "PASS",
 "n_graded": 0, "n_missed": null, "ticket_result": null,
 "miss_excess_model": null, "miss_excess_leg": null, "postmortem_tag": null}
```

**Set row, `cla273.sixteen_set.v1`**: `cfg_id`, `slate`, `venue`, `pool_venue`, `n_target`, `n_legs`, `status` (`OK`, `INSUFFICIENT_GAMES`, `INSUFFICIENT_LEGS`), `slip_ok`, `max_per_game`, `n_games_pool`, `n_pool`, `n_players_pool`, `capped_units`, `n_skipped_capped`, `cap_action`, `joint_leg`, `joint_cal`, `joint_ratio`, `exp_miss_leg`, `p_min`, `fair_payout_usd_per_10`, and `legs[]` (`rank`, `leg`, `ticker`, `kalshi_ticker`, `sport`, `player`, `game`, `side`, `market`, `thr`, `p_leg`, `anchor_src`, `cal_p`, `ask`, `bid`, `width`, `prot_route`, two flags).

**Who reads what**

| Reader | Reads | Uses |
|---|---|---|
| Parlay builder | leg rows; set rows with `venue: kalshi` | rank on `p_leg`; place `kalshi_ticker`; skip `kalshi_ok: false`; pass exposure-capped tickers in `cfg.capped` |
| Dabble 16-leg builder | writes its slip as leg rows (`venue: dabble`, `cal_p` = builder estimate, `table_p` = walk-forward engine probability); reads the ticket row | `audit_fail` (`LEGCOUNT`), `exp_miss_leg` against `exp_miss_model` |
| Pre-bet audit | ticket rows | `audit_verdict`, `audit_fail`, `joint_ratio`, `fair_payout_usd_leg`, `ev_usd_leg` |
| Post-mortem | graded ticket rows | `postmortem_tag`, `miss_excess_leg`, `miss_excess_model` |

---

## 5. Data

| Panel | Rows | Dates | Source |
|---|---:|---|---|
| Tracked Kalshi legs, tight quotes, `cal_p` or mid at 0.90+ | 9,667 | 20 dates, Dec 3–25 | `CLA-116_scripts/panel_trk.jsonl` [R]: NBA props 3,193, NCAAB lines 5,929, NHL points 545 |
| Disjoint one-per-game sets built from that panel | 385 sets of 16; 941 sets of 8, per ranker | 18 dates | built here (`sets.jsonl`) [M] |
| Real placed tickets | 175 tickets, 6,382 priced graded legs (of 224 tickets) | 14 slate dates, Dec 1–25 | `research/loss_autopsy/legs_all.jsonl` [M]; leg results only, because ticket win fields count cash-outs |
| Unique placed contracts at 0.90+ | 1,425 | 13 dates | same |
| Dec 26 forward slate | 1,265 legs, 19 games (NBA, NHL) | 1 date | `CLA-174_scripts/panel_dec26.jsonl` [R] |
| Dabble graded legs | 674 legs on 24 slates with 16+ players | Oct 21–Dec 25 | `CLA-111_scripts/wf_legs.jsonl` [R] |
| Today's tracker slate | 1,310 legs, 19 games | quotes 06:08–09:05 PT, Dec 27 | `research/forward_tracker/log.jsonl` [M] |

The tracked panel holds tight quotes only (every row is 5c wide or less), so the wide-quote fallback is not tested on it. Sets are built per slate by taking the j-th best leg of each game as layer j, sorting each layer by the ranker and cutting it into consecutive groups of 16 (or 8). Sets under one ranker share no leg; they do share games across layers.

---

## 6. Backtests

### 6.1 Leg level: is the anchor calibrated where the model disagrees? [M]

Tracked panel, 9,667 legs. Overall hit rate 92.27%; mid 92.36% (gap −0.09, SE 0.22); model 92.51% (gap −0.24, SE 0.20).

| `cal_p` − mid | Legs | Dates | Hit | Mid | Hit − mid (SE), pp | Model | Hit − model (SE), pp |
|---|---:|---:|---:|---:|---:|---:|---:|
| below −5 points | 1,271 | 19 | 94.26% | 94.20% | +0.06 (0.54) | 83.39% | +10.87 (0.54) |
| −5 to 0 | 2,079 | 19 | 94.08% | 94.19% | −0.11 (0.54) | 92.60% | +1.48 (0.57) |
| 0 to +5 | 5,130 | 20 | 93.14% | 92.97% | +0.17 (0.39) | 94.17% | −1.03 (0.42) |
| **above +5 (flag)** | 1,187 | 19 | **83.24%** | 84.52% | −1.28 (1.13) | **94.97%** | −11.74 (1.11) |

| 97% cell | Legs | Dates | Hit | Mid | Hit − mid (SE), pp | Model | Hit − model (SE), pp |
|---|---:|---:|---:|---:|---:|---:|---:|
| model ≥ 0.97, mid ≥ 0.97 | 892 | 19 | 97.65% | 97.52% | +0.12 (0.57) | 97.53% | +0.11 (0.58) |
| **model ≥ 0.97, mid < 0.97 (A2)** | 1,543 | 20 | **92.61%** | 92.51% | +0.10 (0.49) | **97.71%** | −5.10 (0.54) |
| model < 0.97, mid ≥ 0.97 | 343 | 20 | 97.38% | 97.51% | −0.14 (0.96) | 88.84% | +8.54 (0.97) |
| neither | 6,889 | 20 | 91.25% | 91.40% | −0.15 (0.24) | 90.88% | +0.37 (0.21) |

- Both flags are stable by half. Flag band: 83.22% (715 legs, Dec 3–15) and 83.26% (472 legs, Dec 16–25). A2: 92.78% (942) and 92.35% (601).
- **Every flagged leg in the +5 band is an NCAAB line.** A2 is 1,472 NCAAB legs, 70 NBA legs (94.29% hit; mid 96.24%; model 97.45%) and one NHL leg. NBA `cal_p` is already price-anchored, so the flags are rare there.
- The flags are not leg vetoes. A flagged leg hits at its mid. The flag says the model's number is wrong for that leg, and by how much.

**Brier score, anchor against model** [M]

| Set | Legs | Dates | Hit | Brier anchor | Brier model | ΔBrier (SE) | Dates anchor better |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 9,667 | 20 | 92.27% | 0.06866 | 0.07305 | −0.00439 (0.00070) | 16 |
| Dec 3–15 | 5,832 | 12 | 92.11% | 0.06982 | 0.07450 | −0.00468 (0.00107) | 9 |
| Dec 16–25 | 3,835 | 8 | 92.52% | 0.06689 | 0.07083 | −0.00394 (0.00073) | 7 |
| NBA | 3,193 | 17 | 93.05% | 0.06447 | 0.06443 | +0.00003 (0.00009) | 4 |
| NCAAB | 5,929 | 19 | 91.96% | 0.06987 | 0.07701 | −0.00715 (0.00090) | 16 |
| NHL | 545 | 14 | 91.19% | 0.08004 | 0.08034 | −0.00030 (0.00021) | 9 |
| Flag band | 1,187 | 19 | 83.24% | 0.13146 | 0.15065 | −0.01919 (0.00387) | 13 |
| A2 legs | 1,543 | 20 | 92.61% | 0.06437 | 0.07105 | −0.00668 (0.00164) | 15 |
| Mid ≥ 0.90 | 8,199 | 20 | 93.74% | 0.05806 | 0.06056 | −0.00249 (0.00041) | 19 |

### 6.2 Leg level on placed contracts [M]

Unique placed contracts, anchor proxy = ask − 1c (the ledger has no bids), 1,425 contracts with either probability at 0.90+.

| Set | Contracts | Dates | Hit | Anchor proxy | Model | Brier anchor | Brier model | ΔBrier (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 1,425 | 13 | 91.02% | 91.88% | 92.24% | 0.08109 | 0.08261 | −0.00152 (0.00108) |
| NBA | 954 | 11 | 91.30% | 92.23% | 92.45% | 0.07878 | 0.07924 | −0.00046 (0.00064) |
| NCAAB | 210 | 6 | 87.62% | 90.91% | 91.10% | 0.10848 | 0.11629 | −0.00781 (0.00416) |
| NHL | 198 | 5 | 92.42% | 91.42% | 92.36% | 0.06988 | 0.07047 | −0.00058 (0.00065) |
| NFL | 63 | 2 | 93.65% | 91.25% | 92.35% | 0.06003 | 0.05952 | +0.00050 (0.00078) |

| Flag | Contracts | Dates | Hit | Anchor proxy | Model |
|---|---:|---:|---:|---:|---:|
| Model 5+ points above proxy | 57 | 5 | 80.70% | 86.54% | 94.88% |
| — NCAAB | 36 | 4 | 75.00% | 87.75% | 96.10% |
| A2 (model ≥ 0.97, ask < 0.97) | 29 | 5 | 79.31% | 91.76% | 98.26% |
| — standard YES props | 19 | 4 | 68.42% (13) | 91.53% | 98.57% |
| — NO legs | 8 | 3 | 100% (8) | 91.63% | 97.45% |
| Model ≥ 0.97, ask ≥ 0.97 | 111 | 2 | 99.10% (110) | 97.15% | 98.08% |

Small cells on few dates; the direction matches 6.1. The 19 standard YES props the model rated 98.6% went 13 for 19. That is the cell where a different player should be chosen, not a tighter rung.

### 6.3 Ticket level: disjoint one-per-game sets [M]

| Ranker, size | Sets | Dates | Perfect | Rate | Mean `joint_leg` | Mean `joint_cal` | Rate − anchor (SE), pp | Brier anchor | Brier model | ΔBrier (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Model, 16 | 385 | 18 | 123 | 31.95% | 31.00% | 42.98% | +0.95 (1.93) | 0.2010 | 0.2552 | −0.0542 (0.0091) |
| Model, 8 | 941 | 18 | 502 | 53.35% | 54.75% | 60.97% | −1.41 (1.45) | 0.2337 | 0.2635 | −0.0297 (0.0069) |
| Anchor, 16 | 385 | 18 | 156 | 40.52% | 40.33% | 31.21% | +0.19 (2.70) | 0.2161 | 0.2433 | −0.0272 (0.0114) |
| Anchor, 8 | 941 | 18 | 564 | 59.94% | 59.66% | 54.93% | +0.28 (1.61) | 0.2231 | 0.2421 | −0.0190 (0.0063) |

Predicted perfect sets, model-ranked 16-leg: anchor 119.4, model 165.5, observed 123.

**By `joint_ratio`, model-ranked 16-leg sets**

| `joint_ratio` | Sets | Dates | Perfect rate | Mean `joint_leg` | Mean `joint_cal` |
|---|---:|---:|---:|---:|---:|
| below 0.9 | 57 | 13 | 35.1% | 29.4% | 15.7% |
| 0.9–1.1 | 40 | 12 | 32.5% | 28.6% | 29.2% |
| 1.1–1.5 | 141 | 16 | 38.3% | 34.8% | 44.4% |
| 1.5–2.5 | 128 | 17 | 25.8% | 29.8% | 55.4% |
| 2.5 and above | 19 | 9 | 15.8% | 21.2% | 59.4% |

**Rule A1**

| Sets | A1 | Count | Perfect rate | `joint_leg` | `joint_cal` | Rate − anchor (SE), pp | ΔBrier anchor − model (SE) |
|---|---|---:|---:|---:|---:|---:|---:|
| Model, 16 | flagged | 157 | 24.2% | 28.0% | 54.0% | −3.8 (2.9) | −0.1142 (0.0204) |
| Model, 16 | clear | 228 | 37.3% | 33.1% | 35.4% | +4.2 (3.0) | −0.0129 (0.0049) |
| Model, 8 | flagged | 117 | 40.2% | 43.8% | 74.7% | −3.6 (5.3) | −0.1236 (0.0350) |
| Model, 8 | clear | 824 | 55.2% | 56.3% | 59.0% | −1.1 (1.8) | −0.0164 (0.0057) |

- A1 has demonstrated power as an over-claim detector: in flagged sets the model's claim is 2.2 times the result; in clear sets it is within 2 points.
- It is not shown to predict outcomes beyond `joint_leg`. Flagged 16-leg sets ran 3.8 points under the anchor and clear sets 4.2 over; each is inside 1.5 SE.

**Walk-forward weight on the model's joint claim.** P = `joint_leg`^(1 − b) × `joint_cal`^b, b chosen by log loss on all earlier dates (grid −0.5 to 1.5), 13 test dates.

| Sets | Test sets | b by fold | Brier anchor | Brier model | Brier learned |
|---|---:|---|---:|---:|---:|
| Model, 16 | 287 | 0.1, 0, −0.2, −0.1, −0.1, then −0.2 × 8 | 0.1965 | 0.2628 | 0.1960 |
| Model, 8 | 713 | 0.3, 0.1, 0.1, 0.2, 0.1, then 0 × 8 | 0.2319 | 0.2688 | 0.2334 |
| Anchor, 16 | 287 | 0.2–0.3 for 5 folds, then −0.2 to −0.1 | 0.2147 | 0.2464 | 0.2192 |
| Anchor, 8 | 713 | 0.3, 0.3, 0.2, 0.2, 0.2, then 0 × 8 | 0.2200 | 0.2427 | 0.2215 |

The learned weight never beats the plain anchor by more than 0.0005 and loses in three of four configurations. `joint_leg` is the number to price a ticket on.

**Top-16 sets (the first group of layer 1)**

| Ranked by | Slates | Legs hit | 16-for-16 | Mean claim by model | Mean claim by anchor | `joint_ratio` range |
|---|---:|---:|---:|---:|---:|---|
| Model | 18 | 269 of 288 (93.4%) | 6 | 77.7% | 34.6% | 1.51–3.50 |
| Anchor | 18 | 283 of 288 (98.3%) | 13 | 46.9% | 71.0% | 0.40–1.00 |

In dollars on a $10 ticket [D]: the model's claim says $12.87 is a fair payout for its own top 16; the anchor says $28.91; the realized break-even (6 of 18) was $30.00. For the anchor-ranked sets the anchor says $14.09 and the realized break-even (13 of 18) was $13.85.

Parity with CLA-183 on its 13 slates (Dec 8–25): model-ranked 195 hits and 4 perfect here against 192 and 4; anchor-ranked 205 and 10 against 204 and 9; mean model claim 0.7845 in both. The differences are tie order: NCAAB `cal_p` takes few distinct values, so legs tied on the ranker are picked in input order. Stage C breaks ties on width, then ticker.

### 6.4 Real placed tickets through stage B [M]

175 tickets (those with priced, graded legs; legs without an ask or a `cal_p` are dropped, so a ticket here is its covered legs). Anchor = ask − 1c.

| Group | Tickets | Dates | Legs | Missed | Expected, model | Expected, anchor | Excess per leg vs model (SE), pp | vs anchor (SE), pp |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 175 | 14 | 6,382 | 920 | 824.2 | 886.4 | +1.50 (0.71) | +0.53 (0.87) |
| A1 flagged | 94 | 12 | 3,930 | 574 | 489.2 | 551.5 | +2.16 (0.92) | +0.57 (1.05) |
| A1 clear | 81 | 11 | 2,452 | 346 | 335.0 | 334.9 | +0.45 (1.44) | +0.45 (1.23) |
| Flagged, Dec 1–13 | 54 | 7 | 1,867 | 342 | 272.6 | 305.2 | +3.72 (1.05) | +1.97 (1.04) |
| Flagged, Dec 14–25 | 40 | 5 | 2,063 | 232 | 216.6 | 246.3 | +0.74 (1.26) | −0.69 (1.70) |

| `joint_ratio` | Tickets | Legs | Missed | Expected, model | Expected, anchor |
|---|---:|---:|---:|---:|---:|
| below 1.1 | 35 | 1,069 | 144 | 159.9 | 148.0 |
| 1.1–1.5 | 57 | 1,797 | 270 | 233.4 | 245.5 |
| 1.5–2.5 | 50 | 2,272 | 308 | 264.2 | 290.4 |
| 2.5 and above | 33 | 1,244 | 198 | 166.7 | 202.6 |

- Per flagged ticket the model was short by 0.90 misses and the anchor by 0.24.
- The result is not stable by half: before Dec 14 the model was short by 69 misses on flagged tickets; from Dec 14 the model was short by 15 and the anchor long by 14. Treat the real-ticket evidence as supporting, not settling.
- Raw asks, with no 1c adjustment, expect 822.6 misses in total: the ask alone is as short as the model.
- Two tickets were perfect on their covered legs. The anchor's joint claims sum to 6.39 and the model's to 7.81.
- Post-mortem tags: `OVERCLAIM` 93, `AT_PRICE` 78, `EXCESS_MISS` 2, `WON` 2.
- 135 of the 175 tickets hold at least one YES player prop on a standard series and would return `FAIL: PROT` under today's standing rule. This is a count of the ledger as logged, not checked against the exchange.

### 6.5 Dec 26 forward slate (one date, NBA and NHL) [M]

Stages A and C run unchanged on the last pregame quotes.

| Check | Result |
|---|---|
| Legs with anchor ≥ 0.90 | 330; 312 hit (94.5%); anchor expected 307.2; model expected 309.0 |
| Brier, legs with either at 0.90+ (365 legs, 19 games) | anchor 0.04996, model 0.04946; Δ +0.00050 (game-clustered SE 0.00021) |
| Flags | `flag_over_anchor_5pp` on 2 legs; A2 on 14 legs, 14 hit |
| Selected Kalshi set | 16 legs, 16 games; `joint_leg` 57.4%; `joint_cal` 59.5%; ratio 1.04; expected misses 0.55; **15 of 16 hit** |
| Standard YES props routed to a protected twin, anchor ≥ 0.90 | 67 legs, 62 hit (92.5%); expected 61.9 |
| Layered sets | 16-leg: 5 of 8 perfect (anchor expected 3.25, model 3.67); 8-leg: 24 of 36 (20.9, 22.1); no set flagged, highest ratio 1.18 |

On this date the model scored better than the mid, as CLA-183 found. NHL NO-points legs went 93 of 94. One date; it does show that on an NBA and NHL slate the audit is quiet and the anchor has no measurable advantage.

### 6.6 Dabble 16-leg slips [M]

24 slates with 16 or more graded players; 16 distinct players per slate. Anchor = walk-forward engine probability (`table`).

| Ranked by | Legs hit | Rate | Expected, raw model | Expected, engine | Best slate |
|---|---:|---:|---:|---:|---:|
| Raw model | 253 of 384 | 65.9% | 272.5 (71.0%) | 247.2 (64.4%) | 14 of 16 |
| Engine | 257 of 384 | 66.9% | 268.3 | 248.4 (64.7%) | 14 of 16 |

- Per slip: the raw model expects 4.65 misses, the engine 5.70; 5.46 happened.
- `joint_ratio` (raw model over engine) has a median of 3.99 and exceeds 1.5 on 20 of 24 slates. A 5-point per-leg gap compounds over 16 legs near 65%, so the 1.5 threshold does not discriminate on Dabble. The Dabble audit therefore reports expected misses and enforces the leg count; it does not warn on the ratio.
- On 12 of the 24 slates exactly 16 legs were graded, so both rankers pick the same legs there. The two rankings produced different hit counts on 5 slates only (engine ahead on 4, raw model on 1).

---

## 7. Today's shadow output and the registered forward test [M]

Input: last pregame tracker quote per leg, 06:08–09:05 PT, Dec 27: 1,310 legs (NBA 1,201 in 12 games; NHL 109 in 7 games). The tracker carries player props only: no `*PROT` quotes and no game-level legs.

| Item | Value |
|---|---|
| Anchored on a tight mid | 1,308 of 1,310 (2 quotes wider than 5c) |
| `prot_route` | 446 standard NBA YES props routed to their protected twin; 3 NHL YES props blocked (no protected series); 861 not required |
| Flags | `flag_over_anchor_5pp` 3 (NHL NO legs anchored at 0.57–0.75); A2 12; sharpening 0 |
| Legs with anchor ≥ 0.90 | 296 (NBA 272, NHL 24) |
| Selected set (Kalshi rules) | 16 legs in 16 games: 9 NBA NO ceilings, 3 NBA YES props routed to `*PROT`, 4 NHL NO points; lowest `p_leg` 0.935 |
| Joint claims | anchor 51.7%; model 55.6%; clipped 43.5%; **sharpened 68.3%** |
| On a $10 ticket | fair payout $19.34 (anchor), $17.97 (model), $14.65 if sharpened [D] |
| Audit | ratio 1.08; `PASS`; expected misses 0.645 |

With 19 games on the slate the Dabble-rule set is the same 16 legs. The three routed YES props are anchored on the standard twin's mid; the protected twin's own quote is not in the tracker, and earlier work asks for a 96c protected ask before such a leg counts as secure [R, CLA-210].

**Registered before results (grade from `shadow_legs_2026-12-27.jsonl`):**

| Test | Prediction | Counts against the anchor if |
|---|---|---|
| R1: 296 legs with anchor ≥ 0.90 | 274.1 hits (model says 275.5) | fewer than 262 hit |
| R2: the 16-leg set | 15.36 hits; 51.7% chance of 16 | 13 or fewer hit |
| R3: 12 A2 legs | 11.57 hits (model 11.68) | 9 or fewer hit |
| R4: 93 routed YES props with anchor ≥ 0.90 | 85.8 hits | fewer than 79 hit |

R1's bound is about 2.7 binomial SDs (SD 4.5 if legs were independent); same-game legs are correlated, so read it as roughly a 2 SD bound [D, H].

---

## 8. How the standing rules are carried

| Rule | Where it lives | Tested by |
|---|---|---|
| Six core sports only | `scope_ok`; `FAIL: SCOPE` | L09, T07 |
| Protected Picks on; `*PROT` on every YES player prop | `prot_route`, `kalshi_ticker`, `kalshi_ok`; `FAIL: PROT` | L05–L08, T04; 446 routed legs today |
| Dabble slips are exactly 16 legs | `FAIL: LEGCOUNT`; stage C never marks a shorter set `slip_ok` | T05, T06, `D_6games`, `K_10games` |
| Capped rung → different player, never a tighter rung | `cfg.capped` removes the player's whole unit | `K_cap_top` |
| Hit probability and calibration before quote EV | ranking and joint claims use `p_leg`; `ev_usd_leg` is reported, never ranked on | sections 6.1–6.3 |
| Stakes in dollars | `stake_usd`, `fair_payout_usd_*`, `ev_usd_leg` | T02 |
| No sharpening | A3 | L10, T03 |

---

## 9. Promotion and demotion criteria (pre-registered)

Everything starts in shadow at $0. Evidence must come from legs and tickets graded after 2026-12-27.

| Step | Requirement |
|---|---|
| P1. `p_leg` becomes the builders' ranking key | 20+ graded slate dates and 3,000+ legs at `p_leg` ≥ 0.90; calibration gap inside ±1.0 point overall and inside ±2.0 in every `anchor_src` with 300+ legs; Brier(`p_leg`) below Brier(`cal_p`) with date-clustered z ≤ −2; same sign in both chronological halves |
| P2. Stage C set replaces a model-ranked set | 15+ slates on which the two rankers differ by 4+ legs; anchor-ranked leg hit rate at least 1.5 points higher; at least 8 of those slates without NCAAB legs |
| P3. A1 moves from warning to block | 150+ real tickets graded, 40+ in each group; flagged tickets' miss excess against the model at least +1.5 points per leg (z ≥ 2) while inside ±1.0 against `p_leg`; holds in both halves (it did not in 6.4) |
| P4. `twin_mid` anchor for protected legs | standard twin quote captured at placement for 300+ protected YES legs; calibration gap of the twin mid inside ±1.5 points |
| P5. Dabble | 30 slips with an engine probability on all 16 legs; expected misses under `p_leg` within ±0.5 per slip of the result |
| A3 sharpening guard | Promote now as a code-review rule: it needs no data beyond CLA-183 [H] |

Demotion: retire `p_leg` as a ranking key if its calibration gap is worse than −1.5 points with z ≤ −2.5 over 10+ dates, or if the model beats it on Brier by 0.0005 with z ≥ 2.5 over 10+ dates. Retire A1 after 40 graded dates without meeting P3.

**Status today**

| Item | Status |
|---|---|
| P1 | Met on Dec 3–25 in sample-free form (no fitted parameter), but the gain is NCAAB; NBA is a tie and Dec 26 went the other way. Needs the forward dates |
| P2 | 18 slates, 13 against 6 perfect; mostly NCAAB lines. Needs non-NCAAB slates |
| P3 | Fails the two-halves test |
| P4 | Untested: no twin quotes were captured at placement |
| P5 | 24 slates, engine within 0.24 misses per slip; the two rankings differ in hits on 5 slates only |

---

## 10. Limits and what was not verified

- **Python not executed.** The port and its 21 tests have never run. The jq stages are the executed reference; the port was written against them and may still differ in an edge case the fixtures do not cover.
- **The disagreement evidence is NCAAB.** Every leg in the +5 band on the tracked panel is an NCAAB line, and `catalog_notes.md` labels NCAAB research-only for Kalshi parlays [R]. On NBA and NHL slates the flags fire on a handful of legs (2 on Dec 26, 3 today), so the audit is a tripwire there, not a daily lever.
- **No priced NFL, NCAAF or MLB legs** were available in this run beyond 63 placed NFL contracts. Stage A accepts those sports and falls back to a table anchor when supplied; that path is tested by fixtures only.
- **Protected legs.** The `twin_mid` anchor is specified and unit-tested but has no backtest: the standard twin's quote is not captured at placement. The routed-YES result in 6.5 grades standard-series legs at their own mid.
- **Wide quotes.** The tracked panel has none, so `model_cap95` is untested. The set selector refuses such legs.
- **Real tickets** are covered legs only (175 of 224 tickets; legs without ask or `cal_p` dropped), the anchor is a 1c proxy, and the flagged-ticket contrast is unstable by half.
- **Sets** share games across layers and legs across rankers; errors are clustered on 18 dates. Model-ranked sets depend on tie order (6.3).
- **Dec 26** is one date. **Dabble** uses the raw model, not the builder's own estimate, because the estimate exists on only half the legs.
- **Thresholds** are CLA-183's judgment values. This run shows they separate over-claimed from fairly-claimed tickets; it does not show they are the best cut points.
- **Overlapping shadow schemas.** Sibling prototypes written the same morning (CLA-261, CLA-265, CLA-271, CLA-274) also emit a mid-anchored leg probability under their own field names. I read only their index notes, not their reports. Before any builder reads these rows, one leg table should be chosen as the source of the anchored probability [H].
- In-play legs are excluded only by quote time before start time. Tracker start times were not audited against a schedule [U].

---

## 11. Files and reproduction

All under `research/claude_architect/reports/CLA-273_scripts/`.

| File | Rows | What it is |
|---|---:|---|
| `stage_a_leg_audit.jq`, `stage_b_ticket_audit.jq`, `stage_c_sixteen_set.jq` | | The executed stage programs (one-line bodies; paste inline) |
| `recipe_audit_engine.py`, `test_recipe_audit_engine.py` | | Python port and unit tests. **Not executed.** |
| `tests/fx_legs_in.jsonl`, `fx_legs_golden.jsonl` | 18 | Leg fixtures and stage A goldens |
| `tests/fx_tickets_in.jsonl`, `fx_tickets_golden.jsonl` | 85 / 13 | Ticket-leg fixtures and stage B goldens |
| `tests/fx_set_in.jsonl`, `fx_set_legs.jsonl`, `fx_set_cfgs.jsonl`, `fx_set_golden.jsonl` | 120 / 120 / 4 / 4 | Set fixtures, configs and stage C goldens |
| `in_trk_2026-12-27.jsonl`, `shadow_legs_2026-12-27.jsonl` | 1,310 | Today's input and leg shadow rows |
| `shadow_set16_2026-12-27.jsonl`, `shadow_set16_ticket_legs_2026-12-27.jsonl`, `shadow_tickets_2026-12-27.jsonl` | 2 / 32 / 2 | Today's sets and their ticket audit |
| `in_ledger_legs.jsonl`, `replay_ticket_legs.jsonl`, `replay_tickets.jsonl` | 6,382 / 6,382 / 175 | Real-ticket replay (section 6.4) |
| `in_dec26_legs.jsonl`, `replay_legs_2026-12-26.jsonl`, `replay_set16_2026-12-26.jsonl` | 1,265 / 1,265 / 2 | Dec 26 forward slate (section 6.5) |
| `sets.jsonl` | 2,652 | Disjoint one-per-game sets (section 6.3) |
| `README.md` | | Commands, adapters, analysis programs, golden values |

Golden values for a re-run: 9,667 tracked legs, Brier 0.06866 (anchor) and 0.07305 (model); flag band 1,187 legs at 83.24%; A2 1,543 legs at 92.61%; 385 model-ranked 16-leg sets with 123 perfect, Σ`joint_leg` 119.35, Σ`joint_cal` 165.48; real tickets 175, flagged 94 with 574 misses against 489.18 and 551.47; Dec 26 set 15 of 16; today's set `joint_leg` 0.517114.

To run the tests once Python is allowed: `cd research/claude_architect/reports/CLA-273_scripts && python3 -m unittest test_recipe_audit_engine -v`.
