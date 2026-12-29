You are working in /workspace/master-betting. Codex Manager follow-up CM-20c, Dec 3 2026 ~11:32 PM PT, America/Los_Angeles. Work ONLY under research/codex_manager/build5_floor_haircut/.

FIRST read the "Never forget" section of BLAINE_STANDING_ORDERS.md. Then read:
- research/strategy_lab/exp176_SUMMARY.txt and exp176_cbb_common.py (favourite/dog rule and IDEA-225 split)
- research/strategy_lab/exp177_SUMMARY.txt and exp177_FORWARD_SPEC_idea226.md (frozen look Fri Dec 18 2026 7:00 AM PT)
- research/codex_manager/build5_floor_haircut/README.md, IMPACT.md, build5_option_b.py, test_build5_floor_haircut.py

HARD RULES:
- Never ask Blaine anything. No bets, money, external messages, Kalshi writes, or push.
- Do not kill or restart forever2.sh, its watchdog, the recorder, stall_watchdog, the ops watchdog, or the :8787 app.
- No writes to live DBs. No recursive grep, find, or rg over data/ or *.db*.
- Do NOT edit live placement code. Forbidden to modify research/live_snipe/dec03_hp/build5.py (and build4, cbbpool.py, guards.py, place_combo, place2, placers, live scanner). Work on COPIES in this folder and deliver a patch.
- Do not write to live ticket/queue files (rfqs.json, placed_*.json, accepted_*.lock, data/real_kalshi_combos.jsonl, safe_leg_requote_log.jsonl, etc.). You may READ them.
- Do not peek at or score Dec 4 2026+ forward outcomes. Do not read or grade Exp 166 chalk CBB d running results, alt-line cohort outcomes sealed to Dec 18, or any other sealed look. Holdout metrics must use non-sealed retrospective data only.
- Recommend nothing for live apply. State clearly that the Fri Dec 18 2026 7:00 AM PT Exp 177 IDEA-226 look decides whether a dog/fav split belongs in the builder.
- git commit is allowed only for files under research/codex_manager/build5_floor_haircut/ plus research/codex_manager/CODEX_LOG.md if you write an entry. Prefer leaving the commit to the parent if the index is messy. No push.

GOAL
Dry-run a SIDE-AWARE CBB spread haircut as option C, compared to the flat -0.02 option B.

Exp 176 IDEA-225 (Nov 1-27 2026, tight books, ask>=.80, game-clustered; in-sample, not independent evidence):
- Spread NO on the underdog (dog-NO): d=-0.0365 [-0.0566, -0.0189] (hit .895 vs ask .931). Haircut about 0.035.
- Spread NO on the favourite (fav-NO): d=-0.0065 [-0.0222, +0.0084] (CI contains 0). Haircut 0.
- Spread YES on the favourite: d=+0.0066, CI contains 0; dog-YES empty at ask>=.80. KEEP the flat 0.02 haircut on YES spreads (unchanged from B; conservative; Exp 176 does not show a YES shortfall).
- Totals: over d=-0.0192, under d=-0.0133, difference not distinguishable. KEEP the flat 0.02 on totals.
- Unclassified (no favourite): Exp 176 d=-0.0228, CI contains 0. KEEP 0.02 (same as B) and report the count.
- ML stays min(ask, p_cal) (haircut 0), as in B.

Implement cal_use = min(ask - h, p_cal) with:
  h = 0.035  if mkt==SPREAD and side==NO and class==dog
  h = 0.0    if mkt==SPREAD and side==NO and class==fav
  h = 0.02   if mkt==SPREAD and side==YES
  h = 0.02   if mkt==TOTAL (any side)
  h = 0.02   if mkt==SPREAD and class unclassified
  h = 0.0    if mkt==ML
Put the rates behind clearly named constants or env flags (e.g. CBB_HAIRCUT_MODE=sideaware|flat, CBB_DOG_NO_HAIRCUT=0.035, CBB_FAV_NO_HAIRCUT=0, CBB_SPREAD_TOTAL_HAIRCUT=0.02 still the default for YES/totals/unclassified). Default MODE for the option C copy is sideaware. Document as provisional; Exp 177 look on Dec 18 decides. Do not change contractual ask, bid, fees, or posted multiple (1/prod(ask)).

Favourite classification: reuse the frozen Exp 176 / Exp 177 rule, implemented from cbbpool.json rungs only (no live Kalshi GETs in the dry-run or tests):
- Per game, keep spread rungs with yes_bid>0, yes_ask<1, yes_ask-yes_bid<=0.10.
- Ticker ends in TEAM + k (integer); threshold = k-0.5 = X. teams field is Away@Home.
- A = alphabetically first team code on the game's rungs. Put A rungs at +(k-0.5) with P=yes mid; the other team at -(k-0.5) with P=1-yes mid. Main margin m* = linear interpolation where P crosses 0.5 (same interp as exp176_cbb_common.py). Favourite = A if m*>0 else the other team.
- ML fallback if the spread ladder does not bracket 0.5: favourite = team with the higher mid on that game's ML market, if both sides are two-sided (spread<=.10) and mids differ.
- Else UNCLASSIFIED. A NO leg on the favourite's rung is fav; on the other team's rung is dog.
- Do not call Kalshi. Do not import live network helpers for classification.

PATCH
- Current live build5 is research/live_snipe/dec03_hp/build5.py at commit 260686748 (snapshot build5_head_260686748.py, sha256 in SNAPSHOT_C.json). It still uses min(ask,p_cal)-0.02 (the over-haircut). It also has later livegate + waived-POSTED logic. Option B's patch still dry-runs on this file with line offsets; do not apply it to the live tree.
- Produce build5_option_c_sideaware.patch against CURRENT HEAD build5 (260686748 / the snapshot). The patch may also add a small helper module in this folder that the patch copies to research/live_snipe/dec03_hp/ (e.g. cbb_haircut.py) if that keeps build5 readable; or keep the helper only in this folder and have the patch in-line the logic. Prefer a helper module in this folder plus a patch that adds it next to build5, so tests can import it without live edits.
- Also write build5_option_c.py (full copy) and, if needed for a fair diff, an updated build5_option_b_on_head.py that is current HEAD + option B's formula fix and flat 0.02 only (no live apply).
- `patch -p1 --dry-run` must be clean on current HEAD. Do not leave the live tree dirty; revert any accidental apply immediately.

DRY-RUN (B vs C, not vs live HEAD)
- Original dry_comparison.json used live pool/cbbpool copies from ~3:13-3:28 PM PT and a frozen clock 2026-12-03T23:00:00+00:00 (3:00 PM PT) with MINLEAD=0. Those sandbox copies were not committed. Live pool.json and cbbpool.json were later refreshed at 4:28 PM PT. Recreate a NEW sandbox under this folder (do not write back). Copy pool.json, cbbpool.json, bad_teams.txt, guards.py, inj_base_pull.json, rfqs.json, placed_*.json from the live directory into the sandbox. If you also need livegate.py, copy it but STUB blocked() to return an empty set in the sandbox copies only, so a late-night dry-run does not drop already-tipped games or hit ESPN. Freeze NOW to 2026-12-03T23:00:00+00:00 in the sandbox copies only (same hook as run_comparison.py). Set MINLEAD=0, do not set FORCE_HIGH_YES, do not set quote-floor waiver env, and set POSTED explicitly to TGT*1.6 when running so waived-POSTED defaults cannot change the grid. Use --dry only. Write all logs/outputs under this folder. Delete or gitignore the sandbox copies of live inputs (do not commit pool.json / placed tickets).
- Run option B (flat 0.02, min(ask-h,p_cal)) and option C (side-aware) on the SAME inputs, same FLOOR/TARGET grid as dry_comparison.json: floors 0.70/0.75/0.80/0.85 and targets 50 and 100.
- Report legs added/dropped vs B, which side (dog-NO / fav-NO / YES / total / ML / unclassified), cal_use and cal_joint / posted / EV-style product changes. "EV changes" means cal_joint and, if you compute it, cal_joint/ask_joint or expected payout under cal_use (do not invent a new EV model). Include candidate-pool diffs as well as selected-ticket diffs.
- Also report how many CBB spread NO legs in the Dec 3/4 pool classify as dog vs fav vs unclassified.

HOLDOUT METRICS (non-sealed only)
- Use research/cbb_track_2026-11-30/data/scored_contracts.parquet via exp176_cbb_common.build() (known path; Nov 1-27 2026, phase replay_2026). This is the Exp 176 IDEA-225 window. Do not use chalk_capture Dec 4+, do not open sealed looks, do not score Dec 4+ outcomes.
- For each eligible tight-book ask>=.80 leg, policy probability p = clip(ask - h, 1e-6, 1-1e-6) under B and under C (h as above; ML h=0). If a p_cal-like field is easily available you may also report min(ask-h, p_cal), but the primary comparison is the haircut-adjusted ask as the forecast.
- Report Brier and log loss for B vs C overall and by bucket (spread dog-NO, spread fav-NO, spread YES, totals, unclassified). State n, n_games, n_days.
- Because 0.035 / 0 were read off this same Nov 1-27 sample, the full-window score is DESCRIPTIVE and not an independent test. Also report a chronological slice (Nov 21-27 and/or Nov 14-27) clearly labelled as only a weak stability check (those days were inside the discovery window). Optionally report Nov 1-13 (Exp 176 said the spread shortfall was absent in the first half) as a stress check, also labelled. No claim that C is proven better.
- Do not peek at Dec 4+ or at running Exp 166 chalk CBB d.

TESTS
Add or extend pytest in this folder (no network, no live DBs):
- Classification: a small fixture of one game's rungs -> fav team, dog-NO vs fav-NO labels.
- Haircut: dog-NO h=0.035 so cal_use=min(ask-0.035, p_cal); fav-NO h=0 so cal_use=min(ask, p_cal); YES spread and totals still min(ask-0.02, p_cal); ML min(ask, p_cal); unclassified min(ask-0.02, p_cal).
- Existing option B tests must still pass.
- Patch dry-run of build5_option_c_sideaware.patch clean on current HEAD.

OUTPUTS (keep size reasonable; do not git-add sandbox pool copies or codex.log):
- build5_option_c_sideaware.patch, build5_option_c.py, helper if any
- tests + small fixtures
- IMPACT_C.md (or a new section) with pick diffs, classification counts, holdout Brier/log loss, and the explicit statement that nothing is recommended live and the Dec 18 Exp 177 look decides
- Update README.md with option C apply-on-copy steps, the provisional flag, and "do not apply live"
- RESULT_C.txt with one RESULT line
- dry_c_*.log and a dry_bc_comparison.json

End with exactly one line:
RESULT: <C vs B selected/candidate drop-add counts, holdout Brier/logloss B vs C, tests passed, patch dry-run clean yes/no, files, no live recommendation, Dec 18 Exp 177 look decides>
