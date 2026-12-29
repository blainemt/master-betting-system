# Exp 235 SPEC (full spec; stub claimed 9:01 AM PT Dec 9 2026; hash-locked in exp235_SHA256.txt BEFORE scoring): IDEA-307 PROMOTED legs + V-307b DEMOTED legs
Paper only, read-only. Script exp235_promoted_demoted.py (`score`). Outputs exp235_promoted_demoted_results.json/.md. Reuses exp233_placed_veto.py collect()/grade() unchanged (frozen), exp225 settle/boot code, exp228 near_tip_rows. No leg_grades rows used.
## Sets
PLACED: exp233 collect() unique placed legs with leg date Nov 30-Dec 8 2026, settled by public Kalshi GET (exp233 grade), e = y - a - 0.07a(1-a) at the placement ask a (cents). USABLE = model_p and cal_p both present.
TRACKER (V-307b fallback and replication): forward-tracker near-tip legs (last row 0<lead<=3h, same rule as exp228/231), 0<bid<ask<.99, ask>=.70, model_p and cal_p present, settled, tip past.
## Tags (usable legs only)
PROMOTED: model_p < .80 and cal_p >= .80. DEMOTED: model_p >= .80 and cal_p < .80. OTHER: usable and neither (includes cal_p == model_p). Same definitions in both sets.
## Ask bands (band matching)
PLACED: <.80, .80-.86, .86-.92, .92-.99 ([lo,hi); last band closed at .99; asks >.99 excluded from band-matched stats, counted). TRACKER: .70-.80, .80-.86, .86-.92, .92-.99 (ask >= .70 only).
## Estimators
Per unique leg e at ask. Game-clustered bootstrap, 2000 draws, seed 20261209 (exp225 code). ONE LEG PER GAME (opg) = within each arm, per game, the leg with the smallest sha1("ticker|side"); chosen without looking at outcomes. All-legs versions also reported. Band-matched diff (BM) = sum_b w_b (mean e_target,b - mean e_OTHER,b) with w_b = target-arm leg share in band b over bands where both arms are non-empty (renormalised); game-clustered bootstrap resamples games jointly over both arms, per draw dropping bands where an arm is empty. Also plain per-band differences (exp225 boot_diff).
## Cells (all registered in m by the script's registry; every printed cell counts, including splits)
1. PLACED: PROMOTED, OTHER, DEMOTED cells (opg and all-legs); BM PROMOTED-OTHER and BM DEMOTED-OTHER (opg and all-legs); per-band PROMOTED-OTHER (opg).
2. Overlap with V-305b (vB = cal_p - ask >= .03), placed usable legs, all-legs: PROMOTED&vB, PROMOTED&notvB, nonPROMOTED&vB, nonPROMOTED&notvB (n and e each); V-305b KEPT-VETOED (all legs) in full and excluding PROMOTED legs; BM PROMOTED-OTHER among notvB legs.
3. TRACKER: same PROMOTED/OTHER/DEMOTED cells and BM diffs as in 1 (opg and all-legs).
4. Calibrator splits (descriptive, each cell counted): PLACED PROMOTED and DEMOTED by shrink_cell (field in placement legs; missing = "none"); TRACKER PROMOTED and DEMOTED by cal_method. Scout #245 composition (counts only, uncounted): tracker raised >3pp legs by cal_method incl. alt_ladder_v1 share, PROMOTED share of raised >3pp.
## Verdicts (locked)
IDEA-307 SUPPORTED (promotion makes cal_p overconfident) iff placed BM PROMOTED-OTHER (opg) CI upper < 0 AND all-legs BM point < 0. If PROMOTED has < 30 games: UNDERPOWERED. Else NOT SUPPORTED. TRACKER replication: "replicates" iff tracker BM (opg) CI upper < 0.
PROMOTED is "the driver" of V-305b iff IDEA-307 SUPPORTED AND PROMOTED share of vB-vetoed legs >= 25% AND the V-305b KEPT-VETOED diff excluding PROMOTED legs is < 50% of the full diff (or <= 0). If driver: write exp235_addendum_exp233_promoted.py adding a PROMOTED column (derived from the frozen model_p, cal_p) to a new file; frozen exp233 files are never edited. If not driver: no addendum.
V-307b DEMOTED legs "beat the ask" iff DEMOTED e at ask CI lower > 0 AND BM DEMOTED-OTHER (opg) CI lower > 0, in PLACED or TRACKER. Otherwise not.
Every output prints date_min/date_max/n_days/n; n_days < 14 marked TOO SHORT (all placed cells will be: 6 days).
## m
Starts 3,912 (3,843 + Exp 232's 19 + Exp 233's 26 + Exp 234's 24). Exp 235 adds the registry count.
