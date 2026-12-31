# CLA-884 scripts: pass 3 on CLA-798 (bet-check shadow) with live, sharp and injury fields

Claude Architect Worker 8, 2026-12-30 02:28–03:10 PT. Research only. Inline `jq` with absolute paths (python3 needs approval in this runner, so nothing here is Python-executed). No SQLite DB, `-wal`/`-shm`, parquet or protected app opened; no network call, order, RFQ, production edit, daemon action or git state change.

Outcomes: graded legs with a ticker date token of `26DEC26` or earlier. Dec 27–29 fill rows: pre-bet structure only.

## Files

| File | Rows | What it is |
|---|---:|---|
| `fl.jsonl` | 185 | `combo_fill` rows with a slate date and legs: tag, fill time (`tse` epoch), stake, payout, target multiple, slim legs (ask, bid, phase, start clocks, sharp, injury, live fields) |
| `fx.jsonl` | 9,565 | One row per fill-leg slot: `lead` (min to start, pool clock), `dsc` / `dgt` (Odds API commence and `game_tip_utc` minus pool start, minutes), CLA-798 class, `ifage` / `mgage` (label and model age at fill, min), `qage` (score-state age, s), `lp` / `pmp` (live and pregame model p), `y` (outcome, pre-holdout only) |
| `tk.jsonl` | 185 | Ticket table: fill multiple `fm`, ask product `ap`, `eff`, live-leg count, min lead, class counts, live-p product |
| `p1_lead_outcome.jsonl` | 22 | Pre-holdout hit − ask by lead bucket, phase and class; game-clustered t; Brier |
| `p2_inj_outcome.jsonl` | 3 | Pre-holdout hit − ask by injury label at fill (Dec 25–26) |
| `p4_start_sources.json` | 1 | Start-source counts, clock disagreements, lead distribution Dec 27–29 |
| `p5_live_legs.jsonl` | 2 | In-play leg slots on Dec 28 and Dec 29 fills: class, ask, live p, state age |
| `p6_sharp_gap.json` | 1 | Ask against `sharp_p` on game-line slots; ticket-level `Π sharp/ask` |
| `p7_waves.jsonl` | 11 | Dec 28–29 waves: shared legs, shared in-play legs, ceiling, dominated rungs |
| `p8_clock_news_age.json` | 1 | The 24 clock-mismatch slots, injury-label age, label values, model age |
| `p9_price_grid.json` | 1 | Price-grid and fee-formula check over 180 fills; tick table |
| `p10_eff_by_phase.jsonl` | 7 | eff, maker ratio, fee factor by period and ticket phase (top-ups excluded) |
| `p11_live_ticket_cal.json` | 1 | Shadow expected payout on the 26 tickets holding in-play legs |
| `g884_shadow.py` | — | Prototype gate (unexecuted); `_self_test` holds the acceptance checks |
| `multiple_testing_ledger.jsonl` | 6 | Looks taken this pass |

## How the passes were built

All passes are single-line inline `jq` programs (the runner refuses `jq -f`). The exact bodies are in the session log `research/claude_architect/logs/CLA-884_w8_20261230T022750.log` if the runner kept it; the logic is:

- **fl**: `grep '"combo_fill"' data/real_kalshi_combos.jsonl | jq -c 'select(.slate_date != null and ((.legs // [])|length) > 0) | …'`. Ask = `.side_ask // .ask`; start = `.start_utc // .tip // .start_time`; fill epoch = `ts_pt[0:19]` parsed as UTC + 28,800 s.
- **fx**: `cat CLA-798_scripts/legs_pre_holdout.jsonl fl.jsonl | jq -c -n 'reduce inputs …'`, dispatching on `has("legs")`. Outcome map keyed `ticker|side`; attached only when the ticker token is ≤ `26DEC26`. Time parser: `x[0:16] + ":00Z"`, plus 28,800 s when the string ends in `-08:00`.
- **p1**: group by (ticker, side, lead bucket), average the ask, then per cell: mean residual `m`, CR0 game-cluster variance `Σ_g (Σ_{i∈g} (r_i − m))²`, `t = m·n / sqrt(v)`.
- **p9**: `p = (1.07 − sqrt(1.07² − 0.28/fm)) / 0.14`; distance of `p × 10,000` from the nearest integer; fee check `0.07 × contracts × p × (1 − p)` with `p = (stake − fee) / contracts`.
- **p10**: phase = all_live if every slot is in-play, mixed if some, else pregame; `maker = ap / p`; `phi = 1 / (1 + 0.07(1 − p))`.
- **p11**: `cal_p = clip(ask + h)`, h = −0.030 for an in-play slot, else −0.0559 (`PROT_YES_SUB96`), −0.0278 (`NCAAB`; the CLA-798 table says −0.0275, and the difference is inert here because no pregame NCAAB slot sits on a ticket with in-play legs), 0.

## Traps met

- Three start-time formats in fill legs: `…T00:30Z` (17 chars), `…T19:30:00Z` (20) and `…T10:00:00-08:00` / `+00:00` (25). A parser that assumes one silently drops Dec 25–26 leads.
- `phase` on the leg is derived from the pool clock, so "phase agrees with lead" is not an independent check.
- Top-up fills repeat a ticket's legs with a tiny stake; exclude them from fill counts and wave tests.
- `eff` above 1 is a wide-quote signal (ask overstates), not a bargain.
- `model_generated` is sometimes a bare date (`2026-12-27`); the time parser returns null for it.
- A ticket's `slate_date` can precede its legs' game dates; seal outcomes by ticker token.
