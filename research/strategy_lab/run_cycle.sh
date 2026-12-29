#!/bin/bash
# Strategy Lab routine cycle helper (rebuilt 2026-12-15 from log_0404.txt command order).
# Usage: research/strategy_lab/run_cycle.sh D D1 [late-dates...]   e.g. 2026-12-15 2026-12-16 2026-12-14 2026-12-15
# PAPER ONLY. Never add Kalshi order/RFQ calls, never `exp271 crew`, never --dry/--retro.
D=${1:?D}; D1=${2:?D1}; shift 2; LATE=("$@"); [ ${#LATE[@]} -eq 0 ] && LATE=("$D")
ROOT=/workspace/master-betting; SL=$ROOT/research/strategy_lab
run(){ local dir=$1; shift; echo "=== $(date '+%-I:%M:%S %p') [$dir] $*"; (cd "$ROOT/$dir" && timeout 1500 "$@" 2>&1 | tail -40; echo "rc=${PIPESTATUS[0]}"); }
# b2-b5 captures
run . python3 research/strategy_lab/exp270_idea327.py capture
run . python3 research/strategy_lab/exp270_idea327.py freeze
run . python3 research/strategy_lab/exp271_idea328.py capture
run . python3 research/strategy_lab/exp271_idea328.py freeze
run . python3 research/strategy_lab/exp280_v327b_nba.py capture
run . python3 research/strategy_lab/exp280_v327b_nba.py score
run . python3 research/strategy_lab/exp290_nhl_ref_probe.py capture
# 2a (exp245 only; allowed after 8 PM)
run research/strategy_lab python3 exp245_nfl_rec_floors.py freeze --date "$D"
# 2b freezes D, D+1
for X in "$D" "$D1"; do
  for s in exp224_tworegime exp225_drift_dose exp227_idea296_addendum exp228_band_control exp233_placed_veto; do run research/strategy_lab python3 $s.py freeze --date "$X"; done
  run research/strategy_lab python3 exp233_reuse_addendum.py
  for s in exp238_shadows exp240_forward exp242_cbb_spread_yes exp244_nba_armY exp245_nfl_rec_floors exp247_cbb_dog_shadow exp251_cbb_normal_fit exp252_vetoA_split exp253_scout252; do run research/strategy_lab python3 $s.py freeze --date "$X"; done
done
run . python3 research/bugs/settle_status.py prewarm
# 2c scores
for s in "exp223_twins.py score" "exp224_v293c.py score" "exp224_tworegime.py score" "exp225_drift_dose.py score" "exp227_idea296_addendum.py score" "exp228_band_control.py score" "exp231_veto_overlap.py score" "exp233_placed_veto.py score" "exp238_shadows.py score" "exp240_forward.py score" "exp242_cbb_spread_yes.py score" "exp244_nba_armY.py score" "exp245_nfl_rec_floors.py fwd_score" "exp247_cbb_dog_shadow.py score" "exp251_cbb_normal_fit.py score" "exp252_vetoA_split.py fwd_score" "exp253_scout252.py fwd_score" "exp254_nfl_td_forward.py score" "exp262_forward.py score" "exp265_cbb_ml_resid.py fwd_score"; do run research/strategy_lab python3 $s; done
run . python3 research/strategy_lab/exp276_forward.py score
run . python3 research/strategy_lab/exp278_veto.py freeze
run . python3 research/strategy_lab/exp278_veto.py score
run . python3 research/strategy_lab/exp279_totals_side_addendum.py
run . python3 research/strategy_lab/exp288_three_arm.py freeze
run . python3 research/strategy_lab/exp288_three_arm.py score
run . python3 research/strategy_lab/exp281_idea334.py freeze
run . python3 research/strategy_lab/exp281_idea334.py score
run . python3 research/strategy_lab/exp282_v332a.py score
run . python3 research/strategy_lab/exp284_v328a.py forward
run . python3 research/strategy_lab/exp291_idea335.py freeze
run . python3 research/strategy_lab/exp291_idea335.py score
run . python3 research/strategy_lab/exp292_idea337.py freeze
run . python3 research/strategy_lab/exp292_idea337.py score
run . python3 research/strategy_lab/exp293_idea336.py freeze
run . python3 research/strategy_lab/exp293_idea336.py score
for s in "exp266_forward.py score" "exp270_idea327.py score" "exp271_idea328.py score" "exp272_drift.py forward" "exp275_idea331.py score" "exp223_idea292b.py ledger"; do run research/strategy_lab python3 $s; done
run . python3 research/strategy_lab/exp179_v122b_ledger_addendum1.py
for X in "${LATE[@]}"; do run research/strategy_lab python3 exp217_freeze_late.py "$X"; done
for s in exp217_forward_ledger.py exp218_forward_ledger.py exp157_v2_3_regression_test.py "exp157_floor_tier_score_v2_3.py count" "exp157_floor_tier_score_v2_3.py report" leg_selection_grid.py exp209_addendum2_ledger.py exp212_ledger_282.py exp219_forward_ledger.py exp220_idea289_matched.py "exp221_forward.py idea290" "exp221_forward.py idea292" exp154_idea208_scorer.py exp157_v147a_tagger.py; do run research/strategy_lab python3 $s; done
run . python3 research/strategy_lab/exp303_idea368_live_legs.py  # IDEA-368 (+ IDEA-372/V-372a) live-placed legs forward ledger (Exp 303; paper, read-only)
run . python3 research/strategy_lab/exp305_idea369_model_vs_ask.py  # IDEA-369 + V-369a model-vs-ask forward ledger (Exp 305; paper, read-only)
echo "ALLDONE $(date '+%-I:%M %p')"
