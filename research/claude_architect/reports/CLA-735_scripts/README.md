# CLA-735 scripts (failure-mode and post-mortem review of CLA-713)

Report: `../cla-735_failure_mode_and_post_mortem_review_follow_through_on_report.md`. Research only: no database, no network, no order or RFQ, no production edit, no outcome from a game on or after Dec 27, 2026 (every ticker date token in the inputs is 26DEC03 to 26DEC26).

python3 was refused in this worker session, so every number comes from inline jq programs. The Python port is **not executed**.

| File | What |
|---|---|
| `pl735.jsonl` | 10,772 placed ticket-legs from `CLA-713_scripts/shadow_cla713_placed_legs.jsonl`, slimmed, with CLA-713's removal reason `r` (STANDING / IN_PLAY / BOOK / FLOOR / MOVED / KEPT) and valid-book flag `v` (bid >= 0.30, width <= 8c). |
| `pl735b.jsonl` | `pl735` plus the strict standing mirror: `s` (series), `side`, `line` (ticker suffix - 0.5), `g7` code, `r2` (STANDING when `g7` is set, otherwise `r`). |
| `g735_strict_g7.jq` | The strict G7 stage body (one line). It is the program that built `pl735b.jsonl`. |
| `g735_fixtures.jsonl` | 21 leg fixtures, one per G7 branch. The stage passes 21/21 when run inline (`jq -s` over the fixtures, adding `r: "KEPT"`). |
| `passA_ticket_cf.json` | Ticket counterfactuals by CLA-713's removal reasons: wins against expected, posted dollar return. |
| `passA2_ticket_cf_strict.json` | The same with strict rules, plus date-clustered t. |
| `passB_kept_misses.json` | The 41 unique-wave legs CLA-713 kept that missed. |
| `passC_cells.json` | Unique-leg, game-clustered calibration by strict reason, half, kept family, `*PROT` band and G7 code. |
| `passD_join.jsonl`, `passD_reread.json` | Placed valid legs joined to the last pre-tip tracker mid (`CLA-667_scripts/legs667.jsonl`, `*PROT` mapped to its standard twin), and the re-quote counterfactual. |
| `passE_reuse_prior.json` | Build-time prior-copy counts (S735-1) and reuse caps. |
| `passF_dabble.jsonl` | CLA-713 Dabble 16 replay slips joined to graded legs. |
| `passG_blind.json` | Audit blind spots, miss-count distribution, the 37 near-miss tickets. |
| `passH_kappa.json` | Multiplier efficiency kappa by family. |
| `passI_extra.json` | Below-floor tail NO by half and series; per-date pool of strict-kept legs. |
| `cla735_postmortem_audit.py` | Python port: `strict_g7`, `prior_copies`, `ticket_audit`, `kappa_family`. **NOT EXECUTED.** |
| `test_cla735_postmortem_audit.py` | 7 unittest cases, including fixture parity with the jq stage. **NOT EXECUTED.** |
| `multiple_testing_ledger.jsonl` | 99 cells in 17 families; 0 survivors, 0 promotions. |

Conventions:
- **Unique leg** means `group_by(.leg) | map(.[0])` over valid-book rows. CLA-713's "unique-wave" key (leg, placement minute) still counts the same leg once per wave.
- z is game-clustered: Σ(y − p) / sqrt(Σ_game (Σ(y − p))²).
- Date t is a one-sample t over per-date sums.
