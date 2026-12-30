# CLA-840 scripts and extracts

All numbers come from inline single-line `jq` (the parallel runner refuses `python3`). `postmortem_cf_840.py` mirrors the jq logic. It is **desk-checked, not executed**.

Holdout: every outcome comes from a game dated 2026-12-26 or earlier. Legs whose ticker matches `26DEC2[789]|26DEC3` are dropped. `fills840.jsonl` carries fill *prices* only, never results.

## Files

| File | Built from | Content |
|---|---|---|
| `l840.jsonl` | `research/loss_autopsy/legs_all.jsonl` (date ≤ 2026-12-26, sealed tickers dropped) | 10,221 leg rows, slim fields |
| `t840.jsonl` | `l840.jsonl` | 267 tickets. Legs are de-duplicated by ticker+side, with a class `c` and only graded legs kept |
| `fills840.jsonl` | `data/real_kalshi_combos.jsonl`, `combo_fill` events | 189 fills: tag, combo, leg count, stake, payout, posted/fill/fair multiple |
| `cf840.jsonl` | `t840` + `fills840` | 251 complete tickets with per-rule counterfactuals |
| `c1_rule_counterfactuals.json` | `cf840` | Per-rule aggregates. Empty-ticket bug: see note |
| `c2_rule_variants_loo.json` | `cf840` + `t840` | Singles, the full set and leave-one-out variants, by week. **Reference table** |
| `c3_residual_failure_classes.json` | same | Kill-leg class on 1-miss tickets after all rules; unique kept legs by sport × class |
| `c4_residual_bands.json` | same | Kept unique legs by class × ask band × half (H1 ≤ Dec 14) |
| `c5_prebet_flags_wf.json` | same | Four pre-registered pre-bet flags on kept NO ceilings, H1 vs H2 |
| `c6_fill_efficiency.json` | `fills840` | fill_multiple / posted_mult by leg count and multiple band |
| `c7_all_rules_by_date.json` | same | Full rule set by slate date, jackknife, excluding Dec 25–26 |
| `c8_two_sided_unique_legs.json` | same | Unique legs removed by each rule (saves and passed winners), plus kept legs |
| `c9_prot_conversion_variant.json` | same | "Convert to `*PROT`, then XK5" version of the PY rule |
| `c10_wins_by_multiplier_band.json` | same | Wins against claimed by multiplier band, base and full rule set |
| `postmortem_cf_840.py` | — | Prototype for shadow row `cla840.ticket_cf.v1` |

**Note on `c1`:** `c1` counts an empty remainder (every leg removed) as a "win". Use `c2`, `c7` and `c10`, which treat an empty remainder as no bet and require at least 2 legs where stated.

## Core jq definitions (pasted inline in every pass)

```
def cls: if .sport=="cbb" then "ncaab" elif .prot then (if .ask>=0.96 then "prot96" else "protlt96" end) elif (.mkt|test("TOTAL")) then "tt_"+.side elif (.mkt|test("SPREAD")) then "spr_"+.side elif (.mkt|test("GAME|ML")) then "ml_"+.side elif .side=="yes" then "prop_yes" else "prop_no" end;
def pk: if (.c|test("prop|prot")) then (.tk|split("-")[2]) else null end;      # player entity
def tk1: if (.c|test("^tt_")) then .g else null end;                          # total family per game
def km(k): (map(select(k==null))) + (map(select(k!=null)) | group_by(k) | map(max_by(.ask)));  # keep safest rung
def prodask: reduce .[] as $l (1; . * $l.ask);
def allr: map(select(.c!="ncaab" and .c!="protlt96" and .c!="prop_yes")) | km(pk) | km(tk1);
```

**Ticket completeness.** A ticket is complete when it has no unfinalized leg, at least 2 legs, and a non-null ask on every leg. Its leg count must also match the ledger: either `ticket_n_legs == n`, or `ticket_n_legs` is null and the fill `n_legs` is null or equals n.

**Void legs** are dropped from the ticket; 46 tickets contain at least one.

**Statistics:**
- Miss ratio = Σ misses / Σ(1 − ask).
- `zc` = Σ_g(y − ask) / sqrt(Σ_g(Σ(y − ask))²), clustered by game.
- The date-clustered z for wins uses Σ_d(wins − claimed) / sqrt(Σ_d(wins − claimed)²).
