# Worker 2 — Harden HC scanner: diagnose 0 admitted, wire confirmed-starter evidence

Work ONLY in /workspace/master-betting. Local commits OK. NEVER push/orders.

## Known HC scan on 2026-10-28
considered=300, admitted=0. Failures: Prop requires starter (256), ask>0.90 (211), model<0.89 (240), blowout (49). `adapt()` only sets starter from frozen `pregame_starter`/`in_lineup` True. Many freeze rows leave those null even when lineup_snapshot or core_status could fill them at freeze time.

## Exclusive edit scope
- hc_scanner.py, ui_hc_scanner.py
- Freeze builders ONLY to stamp confirmed lineup fields: daily_top50.py / top_lists.py / pregame_freeze.py / engine/blowout.py — coordinate carefully; prefer reading existing core_status / confirmed_lineup_role at freeze write time rather than inventing starters
- tests/test_hc*.py
- research/loop_runs/confident_picks_wave5_2026-10-28/W2_SUMMARY.md

DO NOT: relax admit thresholds; edit research/live_snipe; edit placeable helper if W1 owns it (you may call parlay_rules); no Streamlit.

## Goals
1. Root-cause write-up: why freezes lack starter flags; fix freeze write path to set `pregame_starter`/`in_lineup` from confirmed lineup_snapshot when available (fail closed / null when unconfirmed — never invent).
2. HC UI: show failure Counter prominently when admitted=0; link to rules; never imply a ticket exists.
3. If after starter stamping + using placeable-priced rows some legs admit, show paper combos; else keep honest empty with diagnosis.
4. Tests for adapt()+scan with fixtures including confirmed starter.

## Done when
tests pass, summary with admitted counts before/after on 2026-10-28, local commit.
