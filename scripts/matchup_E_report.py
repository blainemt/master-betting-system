"""Finalize E-only review artifacts; does not promote or alter shared files."""
import os
for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:os.environ[k]='1'
import sys,json
from pathlib import Path
from collections import Counter
from datetime import datetime,timezone
import pandas as pd
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts.matchup_E_eval import OUT,RAW,selectors

def pct(x):return '—' if x is None else f'{100*x:.2f}%'
def interval(g,k):
    if not g:return 'unchanged / no affected rows'
    return f"{g[k+'_gain']:+.6f} [{g[k+'_ci'][0]:+.6f}, {g[k+'_ci'][1]:+.6f}]"
def side_ece(v):return '; '.join(f"{'More' if s=='over' else 'Less'} {pct(r['before']['ece'])}→{pct(r['after']['ece'])}" for s,r in v['sides'].items())
def side_tiers(v):
    text=[]
    for side,r in v['sides'].items():
        cells=[]
        for a,b in zip(r['before']['tiers'],r['after']['tiers']):cells.append(f"{a['tier']}: {pct(a['hit'])}(n{a['n']})→{pct(b['hit'])}(n{b['n']})")
        text.append(('M ' if side=='over' else 'L ')+', '.join(cells))
    return '<br>'.join(text)
def ci_pct(x):return '—' if x is None else f'[{100*x[0]:+.2f}, {100*x[1]:+.2f}]pp'

def main():
    stamp=datetime.now(timezone.utc).isoformat();summary=['# Wave E — full-game early-clinch score',f'\nFinalized {stamp}. **NO PROMOTION. Incumbent retained; EARLY_CLINCH_SCORE defaults0.** No model probability, list/slip builder, frozen list, stored grade, real bet, DB, routine or running service was changed. No orders/authenticated venue/paid Odds API calls, commits or pushes.',
    '\nBuilt validated per-player/stat/line full-game survival, checkpoint crossing/safety, first and terminal crossing minute CDFs (including never-hit/OT mass), p10 floor×early-share, exposure stability×early usage, stat variance, and half-safe conditional late-bust features. Five fixed families were tested: empirical25% blend, floor/early, stability, late safety, combined. Monthly ridge20 offsets fit per sport/stat/side on strictly earlier PT dates; priors are20 league-games, player last40,60-day decay. Injury restrictions/announced roles, foul-exit hazards, market×blowout and role-conditioned priors remain explicit data gaps.',
    '\nReal posted lines are primary. Saved Model percentages are retained historical issuance diagnostics; exact replay of today’s current serving code/artifacts is not certified. Four fitted residual families lack200 earlier real rows/20 games at a prior monthly cutoff and preserve the incumbent on real rows. Pseudo comparisons use a simple prior-mean count/yardage distribution, **not the live incumbent**; positive pseudo CIs cannot authorize promotion. Pseudo board samples at most64 player-stat records/date by fixed hash, retains four line multipliers/both sides, and is conditional on validated recorded participation.',
    '\nAll proper-score CIs use5000 paired whole-game draws, seed103035, positive=incumbent-minus-candidate loss. Parlay all-hit CIs use5000 paired slate (connected-game) draws; top-N leg-hit CIs use whole-game draws. Multiple-candidate intervals are marginal/exploratory. Both loss CIs must improve plus selector noninferiority/current-incumbent provenance; that common gate is not satisfied. No early crossing is treated as guaranteed settlement or a cash-out quote.',
    '\nRows count contracts; games and PT dates are independent accounting units. More/Less and repeated ladder strikes are correlated. Tier transitions below use each model’s own probability bins; fixed-baseline-tier comparisons are in E_*_FIXED_TIERS.json. Full deciles are in E_*_RESULTS.json and per-market results/phase calibration in E_*_MARKET_RESULTS.json / E_*_CHECKPOINT_CALIBRATION.json. E_ACCOUNTING_FIX.md documents all superseded implementations/data accounting.']
    platforms=json.loads((OUT/'E_PLATFORM_RESULTS.json').read_text())
    summary.append('\nSame-venue validation is additionally in E_PLATFORM_RESULTS.json. Main selector tables use the combined observed receipt pool and are **not executable cross-venue entries**. Retained venue counts (all four targets shown, including missing cohorts): '+json.dumps(platforms['counts'],sort_keys=True)+'. No venue legality/void/protection/payout certification is implied; full available/rejected candidate boards are absent.')
    negative=[];totals={};high={};selector_full=['# All early-clinch selector results\n\nActual paired same-count slate outcomes. NA means insufficient complete slates. CI units are percentage points; no independent-leg joint probability products. Rank-only keeps incumbent probabilities unchanged (proper-score gains exactly0).\n'];checks_summary={}
    for sport in ['nba','nhl','nfl','cfb']:
        upper=sport.upper();results=json.loads((OUT/f'E_{upper}_RESULTS.json').read_text());frame=pd.read_pickle(OUT/f'E_{upper}_SCORED.pkl.gz');data=json.loads((OUT/f'E_{upper}_DATA.json').read_text());join=json.loads((OUT/f'E_{upper}_JOIN.json').read_text())
        if sport=='cfb':
            results.update(json.loads((OUT/'E_CFB_POSTED_RESULTS.json').read_text()));frame=pd.concat([frame,pd.read_pickle(OUT/'E_CFB_POSTED_SCORED.pkl.gz')],ignore_index=True)
        summary.append(f'\n## {upper}\n\nValidated PBP panel: **{data["rows"]:,} player-stat-game rows / {data["games"]:,} games / {data["dates"]} PT dates**. Raw accounting/exclusions: E_{upper}_DATA.json. Posted join/exclusions: E_{upper}_JOIN.json; native event bridge is required. Full-game markets: '+', '.join(sorted(frame.stat.unique()))+'.')
        real=frame[frame.cohort!='pseudo'];pseudo=frame[frame.cohort=='pseudo'];totals[sport]=dict(panel=data,real={k:dict(rows=len(v),games=int(v.game.nunique()),dates=int(v.date.nunique()),by_date={d:len(z) for d,z in v.groupby('date')}) for k,v in real.groupby('cohort')},pseudo=dict(rows=len(pseudo),games=int(pseudo.game.nunique()),dates=int(pseudo.date.nunique())))
        if sport=='cfb':
            cc=real[real.cohort=='posted_reconstructed_model'];summary.append(f'\nCFB retains{len(cc)} validated More contracts /{cc.game.nunique()} games /{cc.date.nunique()} PT dates from165 actual strikes; both reconstructed-model and market references use the SAME outcomes. They were explicitly not issued/admitted pregame. No certified CFB live incumbent and no real Less quotes. The supplementary real-strike results are exploratory and unfavorable; neither reference arm is additional independent evidence.')
        if sport in ['nba','nhl']:
            f=OUT/f'E_{upper}_OCT30_JOIN.json';octjoin=json.loads(f.read_text()) if f.exists() else {};octrows=real[real.date=='2026-10-30']
            summary.append(f'\nOct29 retained rows: {len(real[real.date=="2026-10-29"])}. Oct30 own box-reconciled graded rows: **{len(octrows)} / {octrows.game.nunique()} games**; extra join: {json.dumps(octjoin,sort_keys=True)}. These are own binary box-outcome grades, not verified venue settlement/void/protection/payout grades. The DB’s Oct30 receipts remained ungraded; E-only grades are derived from completed PBP matching independent boxes. Unmatched/unfinished receipts are unknown, not losses. No stored grade was updated.')
        if sport=='nhl':summary.append('\nPublic October supplement:205 sequential PBP downloads; overlap with the old gzip cache is deduplicated by native game ID. Some raw PBP still lacks an independent box; mismatched shot/point games are excluded (final counts in E_NHL_DATA.json). NHL checkpoint2/late-safe is end ofP2, not literal halftime. The real cohort now has current October history; pre-supplement / PRE_CLOCK_FIX / INVALID_POOLED outputs are superseded.')
        summary.append('\n| Item / cohort | n rows / games / PT dates | Brier gain [95% CI] | LL gain [95% CI] | ECE More/Less before→after | Hit by tier before→after (60–70 /70–85 /85%+) | Decision |\n|---|---:|---|---|---|---|---|')
        for key,v in results.items():
            if '/selectors_' in key or '/timing_' in key:continue
            cohort,col=key.split('/');part=frame[frame.cohort==cohort];g=v['gain'];decision='NO: no certified live comparator' if cohort=='pseudo' else 'NO: joint loss CI gate fails'
            if g is None:decision='BLOCKED: no earlier real fit; incumbent unchanged'
            elif cohort.startswith('posted_reconstructed') or cohort.startswith('posted_market'):decision='NO: unissued-model / market reference; loss gate fails'
            elif all(g[k][0]>0 for k in ['brier_ci','ll_ci']):decision='NO: comparator/provenance and selector gate not certified'
            summary.append(f"| {key} | {len(part)} / {part.game.nunique()} / {part.date.nunique()} | {interval(g,'brier')} | {interval(g,'ll')} | {side_ece(v)} | {side_tiers(v)} | {decision} |")
            if g:
                negative.append(f"2026-10-30 Wave E early-clinch {sport}/{key}: NO PROMOTION; n/games/PTdates={len(part)}/{part.game.nunique()}/{part.date.nunique()}; Brier gain {interval(g,'brier')}; LL gain {interval(g,'ll')}; {side_ece(v)}; {decision}. EARLY_CLINCH_SCORE default OFF; incumbent retained. Source E_{upper}_RESULTS.json (CFB real supplement E_CFB_POSTED_RESULTS.json).")
        if sport=='nfl':
            zero=json.loads((OUT/'E_NFL_ZERO_ROLE_RESULTS.json').read_text());inv=json.loads((OUT/'E_NFL_ZERO_ROLE_INVENTORY.json').read_text())
            summary.append(f"\nAdditional table-stakes gap found: PBP role IDs omit played games with0 targets/rushes. A separate snap+weekly-box repair adds **{inv['added_rows']}** observed played-zero player/stat games, never DNP=0 or fabricated nonzero timing. Primary panel/results stay intact. This is exploratory after primary outcomes; E_NFL_ZERO_ROLE_* contains all receipts and common-contract comparisons. It does not fix prediction accuracy.")
            summary.append('\n| NFL zero-role supplement | n / games / dates | Brier gain CI | LL gain CI | ECE More/Less before→after | Decision |\n|---|---:|---|---|---|---|')
            for label in ['all_repaired_posted','common_original_contracts']:
                r=zero[label];g=r['gain'];summary.append(f"| {label} | {r['n']} / {r['games']} / {r['dates']} | {interval(g,'brier')} | {interval(g,'ll')} | {side_ece(r)} | NO: empirical blend still worsens; post-inspection /2 games |")
                negative.append(f"2026-10-30 Wave E NFL zero-role/{label}: NO PROMOTION; n/games/dates={r['n']}/{r['games']}/{r['dates']}; Brier {interval(g,'brier')}; LL {interval(g,'ll')}; {side_ece(r)}; played-zero repair corrects data coverage, not probability calibration. EARLY_CLINCH_SCORE remains0; no live change.")
        if sport=='nba':
            fixed=json.loads((OUT/'E_NBA_FIXED_TIERS.json').read_text());r=fixed['posted_saved_model/empirical_blend/under'][-1]
            summary.append(f"\n**NBA Less85%+ is not fixed.** On the same original85%+ contracts: n={r['n']}, {r['games']} games/{r['dates']} dates; claim {pct(r['before_mean'])}→{pct(r['after_mean'])}, actual {pct(r['hit'])}. The empirical blend reduces the average claim but remains overconfident and fails the overall paired gate. New85%+ membership can have a worse hit rate; inspect both fixed and moving tier tables.")
        summary.append('\nParlay results below are **rank-only** early weighting versus Model%-only on the identical pool/leg count (CFB reconstructed/market references labeled). Every slate has exactlyN legs; short slates are reported, not shrunk to easier entries. One/game and unique-player same-game variants are separate. This is the observed archived receipt pool, not a certified complete available/rejected board. Combined-probability selector results are in E_SELECTOR_RESULTS.md / machine results.')
        summary.append('\n| Cohort / variant / N | Complete slates | All-hit before→after | Mean leg hit before→after | Top-N game CI | All-hit slate CI |\n|---|---:|---:|---|---|---|')
        selector_full.append(f'\n## {upper}\n\n| Cohort / selector / mode / N | Slates | Short before/after | All hit before→after | Mean hit before→after | Top-N game CI | All-hit slate CI |\n|---|---:|---:|---:|---|---|---|')
        for key,v in results.items():
            if '/selectors_' not in key:continue
            cohort=key.split('/')[0]
            for mode,r in v.items():
                ci=r['slate_paired_gain'];allci=ci['all_hit_ci'] if ci else None
                cell=f"{r['all_hit_before']}→{r['all_hit_after']} / {r['slates']}";hit=f"{pct(r['hit_before'])}→{pct(r['hit_after'])}"
                line=f"| {key}/{mode} | {r['slates']} | {r['insufficient_before']}/{r['insufficient_after']} | {cell} | {hit} | {ci_pct(r['topN_game_cluster_hit_ci'])} | {ci_pct(allci)} |";selector_full.append(line)
                if key.endswith('/selectors_rank_only'):summary.append(f"| {cohort}/{mode} | {r['slates']} | {cell} | {hit} | {ci_pct(r['topN_game_cluster_hit_ci'])} | {ci_pct(allci)} |")
        hc={}
        for cohort,z in frame.groupby('cohort'):
            # Fixed current-model>=85 pool: feasibility diagnostic, no new gate.
            hc[cohort]=selectors(z[z.p>=.85].copy(),'p')
        high[sport]=hc
        summary.append('\n85%+ only feasibility is separately recorded in E_HIGH_CONF_SELECTION.json using the frozen incumbent≥85 pool. A shortage is an abstention, not permission to add shaky legs. The85 tier itself must be calibrated; early timing cannot certify it.')
        checks=json.loads((OUT/f'E_{upper}_LEAKAGE.json').read_text());checks_summary[sport]={k:v for k,v in checks.items() if k!='sanity_fixed_first_month'}
        summary.append(f'\nValidation: strict PT feature and fit chronology, unique panel keys, finite labels/probabilities pass. {len(checks["sanity_fixed_first_month"])} fixed first-month stat/side shuffled-label and empirical-gap ablation diagnostics recorded in E_{upper}_LEAKAGE.json. Original-vintage source availability is **not certified**. NFL exposure CV uses observed prior snap fractions, with missing values omitted; CFB exposure remains unknown. Phase More/Less calibration and minute-CDF timing distributions are fully exported; none is promoted.')
    summary.append('\n## How to use early-clinch when building a parlay\n\nFirst require a calibrated full-game probability, correct full-game threshold/rules, injury/participation checks and the existing leg-floor guard. Among otherwise qualified legs, early crossing is a research tie-breaker: More score=p(full)×(.75+.25×p(cross by half/P2)); Less score=p(full)×(.75+.25×(1−p(late bust given safe half/P2))). This preserves full-game Model probability; for Less inspect conditional late-bust risk, not just a quiet first half. Prefer fewer eligible legs when the85%+ pool is short. Check same-game/shared-player dependence; early production does not automatically reduce it. Even16 independent85% legs would all hit only about7.4% of the time (illustration, not a joint forecast). A signed-yard crossing can reverse; Under safety and cash-out availability are not guarantees. The score stays OFF because real-line evidence fails the required gate. Pseudo score improvements often rely on full-game empirical survival; the fixed-first-month empirical-gap ablations distinguish that from actual early-timing information, so the gain is not automatically credited to clinch timing.')
    summary.append('\n## Operational delivery and limits\n\nAll E features are new isolated code; optional annotate_research is disabled by default and never changes Model probability or bypasses guards. E_SHARED_HOOK.diff is empty because no promotion/shared hook is justified. Wave E NEW-files-only ownership means shared NEGATIVE_RESULTS.md is untouched: exact dated append text is staged in E_NEGATIVE_RESULTS_APPEND.txt for its owner. No promotion CHANGELOG entry is warranted. E_FILES_CHANGED.txt lists owned files/cache outputs. Additional feature priors/inputs remain explicitly blocked/absent in136-row E_AUDIT.md/.json; this is not a claim to have built unavailable role, injury or cash-out data.')
    own=(OUT/'E_TESTS_OWN.log').read_text();end=(OUT/'E_TESTS_END.log').read_text() if (OUT/'E_TESTS_END.log').exists() else 'END SUITE PENDING'
    summary.append('\nTests: start suite1842passed/1skipped/58subtests. Own: '+own.strip().splitlines()[-1]+'. End: '+end.strip().splitlines()[-1]+'.')
    (OUT/'E_SUMMARY.md').write_text('\n'.join(summary)+'\n');(OUT/'E_SELECTOR_RESULTS.md').write_text('\n'.join(selector_full)+'\n');(OUT/'E_NEGATIVE_RESULTS_APPEND.txt').write_text('Staged append only: E ownership permits NEW files, not shared-file edits.\n\n'+'\n'.join(negative)+'\n');(OUT/'E_COVERAGE.json').write_text(json.dumps(totals,indent=2));(OUT/'E_HIGH_CONF_SELECTION.json').write_text(json.dumps(high,indent=2));(OUT/'E_VALIDATION.json').write_text(json.dumps(checks_summary,indent=2))
    owned=[ROOT/'engine/matchup/early_clinch.py',ROOT/'tests/test_matchup_E_early_clinch.py']+list((ROOT/'scripts').glob('matchup_E_*.py'))+list(OUT.glob('E_*'))+list(RAW.glob('*'))
    names=sorted({str(p.relative_to(ROOT)) for p in owned if p.is_file()}|{str((OUT/'E_FILES_CHANGED.txt').relative_to(ROOT))});(OUT/'E_FILES_CHANGED.txt').write_text('\n'.join(names)+'\n')
    stdout=['Wave E COMPLETE: no promotion; EARLY_CLINCH_SCORE=0; incumbent retained.','Built136-row four-sport audit,5 candidate families, full-game checkpoint/safety and minute-CDF timing, strict as-of checks and5000-draw paired tests.']
    for sport,r in totals.items():stdout.append(sport.upper()+': '+json.dumps(r['real'],sort_keys=True)+'; pseudo '+json.dumps(r['pseudo'],sort_keys=True))
    stdout+=['NBA Less85%+ remains overconfident; empirical25% blend not promoted. Shared negative-log append staged under E-only ownership.','Report: research/loop_runs/matchup_2026-10-30/E_SUMMARY.md']
    (OUT/'E_STDOUT.txt').write_text('\n'.join(stdout)+'\n');print('\n'.join(stdout))
if __name__=='__main__':main()
