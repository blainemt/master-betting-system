import json
D='research/model_continuous/mr52_cbb_fav_ml_reliability_2026-12-10/'
R=json.load(open(D+'results.json')); X=json.load(open(D+'extra.json'))
pc=lambda v:f'{100*v:.1f}'
ci=lambda v:f'{100*v[0]:+.1f} [{100*v[1]:+.1f}, {100*v[2]:+.1f}]'
lc=lambda v:f'{v[0]:+.4f} [{v[1]:+.4f}, {v[2]:+.4f}]'
def Frow(k,lab):
    v=R['F'][k]; return f"| {lab} | {v['n']} | {pc(v['hit'][0])} | {pc(v['p_m'][0])} | {pc(v['p_a'][0])} | {pc(v['p_ap'][0])} | {pc(v['p_b'][0])} | {ci(v['hmp_m'])} | {ci(v['hmp_b'])} |"
def Drow(k,lab):
    v=R['D'][k]; return f"| {lab} | {v['n']} | {v['n_dates']} | {pc(v['hit'][0])} | {pc(v['p_m'][0])} | {ci(v['hmp_m'])} |"
def Lrow(k,lab):
    v=R['F'][k]; return f"| {lab} | {v['ll_m'][0]:.4f} | {v['ll_a'][0]:.4f} | {v['ll_ap'][0]:.4f} | {v['ll_b'][0]:.4f} | {lc(v['dll_a'])} | {v['dll_a2'][0]:+.4f} | {lc(v['dll_b'])} |"
def Arow(k,lab):
    v=R['A'][k]; return f"| {lab} | {v['n']} | {v['ll_m'][0]:.4f} | {v['ll_a'][0]:.4f} | {v['ll_ap'][0]:.4f} | {v['ll_b'][0]:.4f} | {lc(v['dll_a'])} | {lc(v['dll_b'])} |"
phs=[('ND','Nov-Dec'),('JM','Jan-Mar'),('ALL','all phases')]
L=[]
M=R['meta']['inputs']; V=R['verdicts']; S=R['S27']
L.append(f"""# MR-52 REPORT: CBB model favorite (p >= 0.75) moneyline reliability (IDEA-346, V-346a)
Paper only. PREREG.md committed before scoring. All numbers below are copied from results.json (run.py), extra.json (exploratory) or verify_output.txt.

## Verdicts
- **IDEA-346 model overconfidence in past Nov-Dec: NOT REAL.** On the decision set (all model favorites >= 0.75, Nov-Dec, 2025+2026, n={R['D']['ND_pooled']['n']}) hit-minus-model-p is {ci(R['D']['ND_pooled']['hmp_m'])} pp. The model is slightly UNDERconfident there. The rule needed <= -3.0 with CI upper < 0. Confidence: high.
- **SWITCH to spread-implied (model mean_margin, Normal, Ideas' sd): NO.** Log loss gain vs model on the favorite complete-case set: 2025 {V['dll_a_by_season_allphase_setF']['2025'][0]:+.4f}, 2026 {V['dll_a_by_season_allphase_setF']['2026'][0]:+.4f}; the rule needs >= +0.002 in both. Confidence: high.
- **Unrequested finding (past Jan-Mar): the model IS overconfident on 0.75+ favorites there.** Hit-minus-model-p {ci(R['D']['JM_pooled']['hmp_m'])} pp (n={R['D']['JM_pooled']['n']}); both seasons' CIs are below 0. Power-de-vigged close on the same games is calibrated ({ci(R['F']['JM_pooled']['hmp_b'])}). Confidence: high that it exists in the past data; this was not part of the preregistered rule.
- **2027 descriptive (not independent, 9 tip dates): model favorites are short.** See below. Confidence: low.
- **V-346a (NBA): skipped.** No NBA out-of-sample win-probability file with finals and closing moneylines for past seasons exists on the box (searched below). Model-only descriptive shown, not a V-346a test.

## Counterarguments first (against my own verdicts)
1. The preregistered rule is on past Nov-Dec, but the live worry is 2027 Nov-Dec. The rule passes (no overconfidence) while the 2027 sample says the model is short. Both can be true if 2027 is a regime shift (rosters, travel adjustment, early-season rating scale). A "NOT REAL" verdict is about past seasons only and must not be read as "the live model is fine".
2. The model's own scale errors flip sign by phase (exploratory, extra.json): the slope of actual margin on mean_margin is 1.12 and 1.13 in Nov-Dec (2025, 2026) but 0.79 and 0.72 in Jan-Mar. A Nov-Dec reading of "not overconfident" is therefore partly an accident of the sd the model uses in Nov-Dec ({R['meta']['sd_margin_by_phase_season']['2025_ND']:.2f} average, wider than the 11.55 Ideas gave). It says nothing about whether the mean is right.
3. The complete-case set F (valid close and spread) holds {R['F']['ND_pooled']['n']} of {R['D']['ND_pooled']['n']} Nov-Dec model favorites. The favorites without a usable close are mostly 0.92+ mismatches ({R['D']['ND_pooled_band_0.92+']['n']} in D vs {R['F']['ND_pooled_band_0.92+']['n']} in F). Comparisons against the close are made on a different, more competitive population than the decision set.
4. Ideas' sd values (11.55, 11.01, 10.9) were used as given; I did not verify scout #280. They look like market-residual sds. The model's own residual sd around mean_margin was {X['2025_ND']['resid_sd']:.1f} and {X['2026_ND']['resid_sd']:.1f} in Nov-Dec and {X['2025_JM']['resid_sd']:.1f} and {X['2026_JM']['resid_sd']:.1f} in Jan-Mar, so the "spread-implied" arm in Nov-Dec is a sharper (narrower-sd) transform of the same mean. Its Nov-Dec gain ({lc(R['F']['ND_2025']['dll_a'])} in 2025) is a dispersion effect, not new information, and flips to a loss in Jan-Mar.
5. The phase split is by calendar tip month in Pacific time, not by games played, and the oos file's out-of-sample construction was taken as given.
6. The power de-vig close beats the model by a lot ({lc(R['F']['ALL_pooled']['dll_b'])} pooled), but the close uses information (injuries, lineups, sharp money) that arrives after our model's cutoff. It is a ceiling benchmark, not evidence that our favorites are mispriced.

## Data and definitions (see PREREG.md)
oos rows {M['oos_rows']} (2025: {M['oos_by_season']['2025']}, 2026: {M['oos_by_season']['2026']}); games with valid power close and closing spread: {M['games_with_valid_power_close']}; games with an ML row: {M['oos_with_ml_row']}; dropped by the overround filter: {M['oos_ml_dropped_by_overround_filter']}; with closing spread: {M['oos_with_closing_spread']}. Model p_home_win matches Normal(mean_margin/sd_margin) to within {M['model_p_vs_Phi_maxdiff']:.4f}. Bootstrap: date-clustered, B=2000, seed 20261210, 95% percentile. Columns: hit = favorite win rate; model p; spread-implied p (a, mean_margin, Ideas' sd); closing-spread p (a', same sd); power close p (b). hmp = hit minus p in percentage points.

## Decision set D: model favorites >= 0.75, model p only (no close needed)
| group | n | dates | hit % | model p % | hit - model p (pp) |
|---|---|---|---|---|---|""")
for ph,lab in phs:
    for s in ('pooled',2025,2026):
        L.append(Drow(f'{ph}_{s}',f'{lab} {s}'))
L.append("\n### Bands on D (hit - model p, pp)\n| group | 0.75-0.85 | 0.85-0.92 | 0.92+ |\n|---|---|---|---|")
for ph,lab in phs:
    for s in ('pooled',2025,2026):
        L.append(f"| {lab} {s} | "+' | '.join(f"{R['D'][f'{ph}_{s}_band_{b}']['n']}: {ci(R['D'][f'{ph}_{s}_band_{b}']['hmp_m'])}" for b in ['0.75-0.85','0.85-0.92','0.92+'])+' |')
L.append("\n## Key table: favorite complete-case set F (same games, all probabilities)\n| group | n | hit % | model p % | spread-implied p % (a) | closing-spread p % (a') | power close p % (b) | hit - model p | hit - power close p |\n|---|---|---|---|---|---|---|---|---|")
for ph,lab in phs:
    for s in (2025,2026,'pooled'):
        L.append(Frow(f'{ph}_{s}',f'{lab} {s}'))
L.append("\n### Bands on F: hit - model p (pp) with n\n| group | 0.75-0.85 | 0.85-0.92 | 0.92+ |\n|---|---|---|---|")
for ph,lab in phs:
    for s in (2025,2026,'pooled'):
        L.append(f"| {lab} {s} | "+' | '.join(f"{R['F'][f'{ph}_{s}_band_{b}']['n']}: {ci(R['F'][f'{ph}_{s}_band_{b}']['hmp_m'])}" for b in ['0.75-0.85','0.85-0.92','0.92+'])+' |')
L.append("\n### Bands on F: hit - power close p (pp) with n\n| group | 0.75-0.85 | 0.85-0.92 | 0.92+ |\n|---|---|---|---|")
for ph,lab in phs:
    for s in (2025,2026,'pooled'):
        L.append(f"| {lab} {s} | "+' | '.join(f"{R['F'][f'{ph}_{s}_band_{b}']['n']}: {ci(R['F'][f'{ph}_{s}_band_{b}']['hmp_b'])}" for b in ['0.75-0.85','0.85-0.92','0.92+'])+' |')
L.append("\n## Log loss on favorite set F (lower is better; diff = model minus alternative, positive = alternative better)\n| group | model | (a) spread-implied | (a') closing spread | (b) power close | model-(a) [CI] | model-(a2 fitted sd) | model-(b) [CI] |\n|---|---|---|---|---|---|---|---|")
for ph,lab in phs:
    for s in (2025,2026,'pooled'):
        L.append(Lrow(f'{ph}_{s}',f'{lab} {s}'))
L.append("\n## Log loss on all games (set A, home-win outcome, same valid-close games)\n| group | n | model | (a) | (a') | (b) | model-(a) [CI] | model-(b) [CI] |\n|---|---|---|---|---|---|---|---|")
for ph,lab in phs:
    for s in (2025,2026,'pooled'):
        L.append(Arow(f'{ph}_{s}',f'{lab} {s}'))
L.append(f"""
Fitted-sd sensitivity (a2, leave-one-season-out sd per phase: {', '.join(f'{k} {v:.2f}' for k,v in M['loso_sd_fit'].items())}): model-(a2) on F all phases is {R['F']['ALL_2025']['dll_a2'][0]:+.4f} (2025) and {R['F']['ALL_2026']['dll_a2'][0]:+.4f} (2026); only 2026 clears 0.002, so it also fails the both-seasons rule (and it was not the preregistered switch candidate).

## Exploratory (NOT preregistered): why Jan-Mar favorites run short
Regression of actual home margin on model mean_margin (all games), from extra.json:
""")
L.append("| season_phase | n | slope | mean residual (pts) | residual sd | mean sd_margin used | fav mean predicted margin | fav mean actual margin |\n|---|---|---|---|---|---|---|---|")
for k,v in X.items():
    L.append(f"| {k} | {v['n']} | {v['slope_margin_on_mean_margin']:.3f} | {v['mean_resid']:+.2f} | {v['resid_sd']:.2f} | {v['mean_sd_margin_used']:.2f} | {v['fav_mean_pred_margin']:.2f} | {v['fav_mean_actual_margin']:.2f} |")
L.append("\nSlope < 1 in Jan-Mar means mean_margin is too extreme in the second half of the season, so favorites' margins (and win probabilities) are inflated. Slope > 1 in Nov-Dec means it is too compressed. A phase-dependent shrinkage of mean_margin toward the market spread is the natural follow-up (a new idea, not tested here).")
# 2027
a=S['all_fav']; v=S['fav_valid_close']
L.append(f"""
## 2027 shadow check (descriptive; NOT independent: same model family with a travel adjustment, scouts already looked at these games)
Latest pre-tip shadow forecast per game, pacific date >= 2026-12-01, finals from games.parquet. Latest game included starts {S['meta']['max_start_included']} (UTC). {S['meta']['latest_pretip_per_game_finals_joined_all_fav_or_not']} games joined to finals; favorites >= 0.75: {a['n']} on {a['n_dates']} dates.
| set | n | hit % | model p % | hit - model p | spread-implied p % | power close p % | hit - power close | log loss model / (a) / (b) |
|---|---|---|---|---|---|---|---|---|
| all shadow favorites | {a['n']} | {pc(a['hit'][0])} | {pc(a['p_m'][0])} | {ci(a['hmp_m'])} | {pc(a['p_a'][0])} | n/a | n/a | {a['ll_m'][0]:.4f} / {a['ll_a'][0]:.4f} / n/a |
| favorites with valid close | {v['n']} | {pc(v['hit'][0])} | {pc(v['p_m'][0])} | {ci(v['hmp_m'])} | {pc(v['p_a'][0])} | {pc(v['p_b'][0])} | {ci(v['hmp_b'])} | {v['ll_m'][0]:.4f} / {v['ll_a'][0]:.4f} / {v['ll_b'][0]:.4f} |""")
for b in ['0.75-0.85','0.85-0.92','0.92+']:
    w=S['band_'+b+'_valid']; z=S['band_'+b]
    L.append(f"| band {b}, valid close | {w['n']} | {pc(w['hit'][0])} | {pc(w['p_m'][0])} | {ci(w['hmp_m'])} | {pc(w['p_a'][0])} | {pc(w['p_b'][0])} | {ci(w['hmp_b'])} | {w['ll_m'][0]:.4f} / {w['ll_a'][0]:.4f} / {w['ll_b'][0]:.4f} |")
L.append(f"""
Reading: 2027 favorites are running {ci(a['hmp_m'])} pp below model p (all) and {ci(v['hmp_m'])} pp on the games with a close, where the power close itself is {ci(v['hmp_b'])} pp. That agrees in sign with scout #283 but is the opposite sign of the past-season Nov-Dec result ({ci(R['D']['ND_pooled']['hmp_m'])}). With {a['n_dates']} dates the CIs are wide and the 0.85-0.92 band alone ({S['band_0.85-0.92']['n']} games) is dominated by a few slates. Confidence: low.

## V-346a (NBA)
Searched: data/game_lines.db (NBA has closing rows only for season 2026-27: 28 per market, 2026-11-14 to 2026-12-08, no past seasons); data/_guardian_close_capture/nba and research/data_guardian/close_three_tier_nba_2026-27.csv (2026-27 only); models/v2/games/artifacts/nba_h2h_cv.csv (market p and model CV through 2025-06-22 but its ODDS_SOURCES.md says NBA closes end 2021-22 and none located for 2025-26; I did not audit whether its 2024-25 rows are out-of-sample or carry real closes, and its source notes say closes were located only through 2021-22, so I did not use it); research/gamelines_rebuild_2026_11_04/nba_walkforward_*.parquet (out-of-sample model ML p with finals for the 2024 and 2025 start-year seasons, but no closing moneylines). No file has an out-of-sample model p, finals and closing moneylines for past seasons, so the V-346a market comparison is SKIPPED.

Descriptive extra only (walkforward ML `p`, eligible_oos, favorites p >= 0.75; hit - p in pp):
| group | n | hit % | model p % | hit - p |
|---|---|---|---|---|""")
for k,lab in [('OctDec_pooled','Oct-Dec pooled'),('OctDec_2024','Oct-Dec 2024-25'),('OctDec_2025','Oct-Dec 2025-26'),('JanApr_pooled','Jan-Apr pooled'),('JanApr_2024','Jan-Apr 2024-25'),('JanApr_2025','Jan-Apr 2025-26'),('ALL_pooled','all pooled')]:
    v=R['NBA'][k]; L.append(f"| {lab} | {v['n']} | {pc(v['hit'][0])} | {pc(v['p_m'][0])} | {ci(v['hmp'])} |")
L.append("\nThese do not meet the -3 pp with CI below 0 bar in any pooled group (only one single-season Oct-Dec cell has a CI below 0, and it is one of nine cells). No NBA verdict beyond: skipped.")
L.append("\n## Independent second pass\nverify.py (plain-python loops, math.erf, bisection de-vig, separate bootstrap with seed 7 and B=4000) reproduces all 13 headline point estimates to 1e-6 (see verify_output.txt) and the same two verdicts. Its Nov-Dec decision-set CI is [+0.18, +2.67] pp vs [+0.19, +2.70] in results.json.")
L.append("\n## What this means for the live Dec 3-8 shortfall\nThe past-season model data does not support the idea that our favorites are overconfident in Nov-Dec, and spread-implied probabilities from the same mean do not help overall. The problem in past data sits in Jan-Mar, where mean_margin is too extreme. The 2027 shortfall is real in the descriptive sample but not explained by past Nov-Dec behavior, so it needs the settled 2027 games, not a switch.")
open(D+'REPORT.md','w').write('\n'.join(L)+'\n')
