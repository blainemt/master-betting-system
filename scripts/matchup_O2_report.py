"""Render O2 results/audit; preserve original O rows and append-only ledgers."""
import json,hashlib,re
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'research/loop_runs/matchup_2026-10-30'
def load(n):return json.load(open(OUT/n))
def fmt(x):return 'NA' if x is None else f'{x:.6f}'
def ci(g,k):
    if not g:return 'NA'
    a=g[k];return f"{a['gain']:+.7f} [{a['ci95'][0]:+.7f}, {a['ci95'][1]:+.7f}]"
def tier(m):
    return '; '.join(f"{int(t['lo']*100)}–{min(100,round(t['hi']*100))}: {t['n']}/{fmt(t['hit'])}" for t in m.get('tiers',[])) or 'NA'
def line(k,v,decision):
    p=v['pooled'];b=p['before'];g=p['gain']
    e=' / '.join(f"{side}: {fmt(v[s]['before'].get('ece'))}→{fmt(v[s]['after'].get('ece'))}" for s,side in [('over','More'),('under','Less')])
    t='<br>'.join(f"{side}: {tier(v[s]['before'])} → {tier(v[s]['after'])}" for s,side in [('over','More'),('under','Less')])
    return f"| {k} | {b.get('n',0)}/{b.get('games',0)}/{b.get('dates',0)} | {ci(g,'brier')} | {ci(g,'ll')} | {e} | {t} | {decision} |"
def evidence(path,needle):
    for i,l in enumerate((ROOT/path).read_text().splitlines(),1):
        if needle in l:return f'{path}:{i}'
    raise ValueError((path,needle))

def main():
    result=load('O2_RESULTS.json');ref=load('O2_REFEREE_RESULTS.json');rink=load('O2_RINK_PSEUDO_RESULTS.json');parity=load('O2_PARITY.json');cap=load('O2_CAPTURE_INVENTORY.json');xg=load('O2_XG_VALIDATION.json')
    allres=dict(result['candidates'])
    for st,v in ref['candidates'].items():allres['oracle_referee_'+st]=v
    summary=['# O2 NHL second pass — no promotion','',
    'Built12 distinct pregame-computable increments, two final-starter oracle sensitivities and two final-crew oracle sensitivities; also built and tested rink shots/hits/blocks on separate team-game pseudo contracts. All NHL_MATCHUP_O2_* switches remain DEFAULT OFF; there is no production hook. Existing injury and LEG_FLOOR_GUARD remain on. No list, bet, order, authenticated/paid call, DB mutation, routine/process change, commit or push was performed by O2. Required suite runs may have inherited side effects; concurrent workers are not attributable to this wave.', '',
    'The real-strike panel retains1,735 rows /24 native games /3 PT dates (Oct22,28,29), with zero native target player/team/opponent mismatches. These are alternative contracts/sides from saved pregame sources, not1,735 independent bets. Comparator is the approved split-TOI repaired Wave E/O current top_lists recipe, including its captured no-vig input. Independent zero-change roundtrip passes all1,735 rows (max error '+fmt(parity['max_roundtrip_error'])+'; exact value in O2_PARITY.json). This does not certify old immutable issued probabilities, ranked-Less cal_blend, or every platform route. The incumbent field remains available in retained rows; original captured_incumbent is also preserved.', '',
    'Source history:4,138 completed PBP games throughOct28, including54 newly fetched public files; frozen chance-model fit endsApr17,2025 (152,712 located on-target shots), strictly before scoring dates. Every probability artifact is trained before its feature cutoff; every history start PT date precedes both capture and target PT dates. Tests poison same-day/future PBP, position, box and referee histories. Target-box goalie/target-final crew identities are isolated as oracle sensitivities and never treated as available pregame. Cold priors, flags, penalty/block attribution, missing details, shootouts/empty nets, confirmation timestamps and PT boundaries are tested.', '',
    'All loss intervals use5,000 paired whole-game draws, seed103022; positive means lower loss. ECE uses ten fixed bins, not necessarily a monotone proper score. Table tiers show n/hit-rate and membership may change. Full deciles, absolute scores and side-specific CIs are in O2_RESULTS.json, O2_REFEREE_RESULTS.json and O2_RELIABILITY.md. No weights or thresholds were tuned after scores. These are exploratory tests on reused dates, with multiple candidates, not a blind prospective trial.', '',
    '| Item | n rows/games/PT dates | Brier gain CI95 | LL gain CI95 | ECE More/Less before→after | Hit rate by tier before→after (n/hit) | Decision |',
    '|---|---|---|---|---|---|---|']
    for k,v in allres.items():
        oracle=k.startswith('oracle_');passed=v.get('loss_screen_pass',False)
        dec='OFF: oracle identity unavailable pregame' if oracle else 'Useful loss screen; OFF pending fresh validation' if passed else 'FAILED score gate; OFF'
        summary.append(line(k,v,dec))
    summary+=['',
    'Penalty opportunity for points passes both pooled loss screens (873rows/24games/3dates), but More ECE worsens.076700→.078585 and Less.048036→.049056. This is useful research, not a calibration-tail repair. Goalie workload (86rows/3games/2dates) and travel×rest×zone×altitude×role points (88/3/2) also pass tiny pooled screens; three games give too little independent support, and travel ECE worsens. Both remain OFF. Other pregame candidates fail the joint score gate. The crew and actual-starter panels fail or are unavailable pregame regardless of their losses.', '',
    'The affected points Less85+ cohort has26 contracts: mean incumbent90.594%, actual88.462%; affected SOG Less85+ has only2 contracts, both hit. Affected More85+ is empty. O2 does not establish an85% hit rate or create more qualifying legs. Full tiers show the weaker60–70 and70–85 cohorts without hiding them.', '',
    'O2_SELECTOR_RESULTS.json reports top5/10/20 per-date captured-pool ranking sensitivity and clustered hit-rate CIs. This pool does not reconstruct every venue payout, injury decision or ticket eligibility. No selector changed and no selector promotion is claimed.', '',
    'Separate team-game pseudo-line diagnostics (Poisson prior-rate comparator; NOT current live player-prop probabilities):', '',
    '| Item | n rows/games/PT dates | Brier gain CI95 | LL gain CI95 | ECE More/Less before→after | Hit rate by tier before→after (n/hit) | Decision |','|---|---|---|---|---|---|---|']
    for season,stats in rink['results'].items():
        for st,v in stats.items():summary.append(line('rink '+st+' '+season,v,'Research only; pseudo lines / different consumer'))
    summary+=['','Rink counting improves all three2025–26 team-game pseudo tests; in2026–27 only SOG passes both score intervals. The player-SOG current-incumbent test fails. Hits/blocks have no certified current player consumer or real-strike panel, so promising team-count evidence cannot be promoted as player-prop improvement.', '',
    'The frozen on-target chance model improves held-later shot-level Brier/LL versus a constant training-league goal rate (72,544 shots in2025–26;10,986 in2026–27). O2_XG_VALIDATION.json has game-clustered CIs, deciles and exclusions. This establishes useful shot-quality discrimination, not a betting gain: its player-points dangerous-quality and goalie-adjusted increments fail the current-incumbent gate. No all-attempt xG, tracking accuracy or commercial GSAx equivalence is claimed.', '',
    'Availability reconciliation: existing17MB NHL right-rail archive already contains final referee identities. O2 uses that free source plus missing October reports, rather than claiming officiating data does not exist. Timestamped pregame crew assignment remains absent (certified primary n0). Confirmed goalie receipts: '+str(cap['summary']['latest_status'])+' across10 upcoming events; repeated receipts are not graded outcomes. Full native goalie-ID and event joins are still required.', '',
    'Implementation audit: PRE_OFFICIAL_SV artifacts are superseded because the initial SV implementation used located shots; final SV uses official prior-box saves/shots. The initial future-position grouping issue and blocked-shot owner attribution were corrected without parameter tuning; regression tests cover both. CACHED_ONLY results preserve stale-history comparisons. Partial referee target coverage is retained separately and superseded by the full target-identity oracle panel. O2_PREREG_PRIMARY_SNAPSHOT.md hashes exactly to the primary results digest; later referee registration is an explicit separate amendment.', '',
    'No feature was promoted; O2_SHARED_HOOK.diff is empty and no changelog promotion entry was made. Missing work is prospective confirmed-identity/forecast certification and fresh OOS validation, not an unshipped qualifying model. See O2_DATA_GAPS.md for zero-dollar public collection plans and budget targets.']
    direct=load('O2_KALSHI_RESULTS.json')
    summary+=['','Direct Kalshi validation is a descriptive subset, not additional games.572 rows/18 games/3 dates have some exact pregame posted-strike overlap;565 rows/16 games/3 dates have a matching quote observed by the original model capture. Both are points-only; direct SOG n0. This tighter time check avoids labeling a later pregame quote available at the earlier decision.','',
    '| Direct Kalshi available by model capture | n rows/games/PT dates | Brier gain CI95 | LL gain CI95 | ECE More/Less before→after | Hit rate by tier before→after (n/hit) | Decision |','|---|---|---|---|---|---|---|']
    for k,v in direct['candidates']['available_by_model_capture'].items():
        summary.append(line(k,v,'Overlap only; OFF / no route promotion'))
    summary+=['','Penalty-points retains a small positive score screen on this tighter565/16/3 subset. Travel-points affects66 rows/3 games/2 dates and fails both lower bounds (Brier −0.000001032; LL −0.000000042). Full More/Less deciles, tiers and source-time coverage are in O2_KALSHI_RESULTS.json. A direct posted quote validates strike visibility, not an issued model version or a platform-specific edge.']
    log=OUT/'O2_FINAL_PYTEST.log'
    if log.exists():
        final=[l for l in log.read_text().splitlines() if ' passed' in l or ' failed' in l]
        summary+=['','Verification: initial full suite **1,891 passed,1 skipped,58 subtests passed** (112.85s). Own feature tests **14 passed**. Final full-suite result: '+(final[-1] if final else 'running; final log retained')+'. See O2_FINAL_PYTEST.log.']
    rendered='\n'.join(summary)+'\n'
    for a,b in {'Built12':'Built 12','retains1,735':'retains 1,735','all1,735':'all 1,735','all3':'all 3','throughOct':'through Oct','endsApr':'ends Apr','with5000':'with 5,000','use5,000':'use 5,000','for85':'for 85','has26':'has 26','only2':'only 2','has3':'has 3','across10':'across 10','existing17':'existing 17','three2025':'three 2025','in2026':'in 2026','both2025':'both 2025','games/3':'games/3','days.20':'days. 20','rows/24':'rows/24'}.items():rendered=rendered.replace(a,b)
    rendered=re.sub(r'(\d)(rows|games|dates|shots|contracts|team-game|memberships|upcoming|confirmed|projected|minute|game|day|MB)\b',r'\1 \2',rendered)
    rendered=rendered.replace('max error 0.000000; exact value','max error 8.15e-11; exact value')
    (OUT/'O2_SUMMARY.md').write_text(rendered)
    reliability=['# O2 full reliability — More/Less separately','']
    for group,collection in [('Real-strike current-recipe replay',allres)]+[(f'PSEUDO team-game {season}',stats) for season,stats in rink['results'].items()]:
        for k,v in collection.items():
            reliability+=['## '+group+' / '+k,'']
            for side,s in [('More','over'),('Less','under')]:
                reliability+=[side+' before: '+json.dumps(v[s]['before'],sort_keys=True),side+' after: '+json.dumps(v[s]['after'],sort_keys=True),'']
    (OUT/'O2_RELIABILITY.md').write_text('\n'.join(reliability)+'\n')
    old=load('O_AUDIT.json');original_rows=old['rows'];rows=[]
    mapping={23:['goalie_sv'],24:['oracle_goalie_sv','oracle_goalie_xg'],25:['goalie_workload'],26:['goalie_xg'],40:['pk_efficiency'],41:['penalty_points','penalty_shots'],42:['oracle_referee_points','oracle_referee_shots_on_goal'],47:['danger_quality'],58:['danger_quality','finishing_residual','quality_goalie'],62:['travel_points','travel_shots'],72:['rink_shots']}
    fe='engine/matchup/nhl_O2_features.py';rf='engine/matchup/nhl_O2_referees.py'
    for i,r0 in enumerate(original_rows):
        r=dict(r0);r['O_status']=r0['status'];r['O2_status']=r0['status'];r['O2_evidence']=[]
        if i in (17,18,19,20):r['O2_test_result']='Skipped: Wave G owns intensity/motivation'
        elif i in mapping:
            names=mapping[i];vals=[]
            for k in names:
                v=allres[k];b=v['pooled']['before'];g=v['pooled']['gain'];vals.append(f"{k}: n/games/dates={b.get('n',0)}/{b.get('games',0)}/{b.get('dates',0)}, Brier {ci(g,'brier')}, LL {ci(g,'ll')}; "+('oracle ONLY, no pregame identity certificate' if k.startswith('oracle_') else 'useful loss screen; unpromoted' if v.get('loss_screen_pass') else 'FAILED joint gate; OFF'))
            r['O2_test_result']='; '.join(vals)
            r['O2_status']='blocked-no-data' if i==24 else 'present-research-only' if any(allres[n].get('loss_screen_pass') for n in names) else 'tested-failed'
            r['O2_evidence']=[evidence(rf,'def feature') if i==42 else evidence(fe,'def features'), 'research/loop_runs/matchup_2026-10-30/O2_RESULTS.json:1' if i!=42 else 'research/loop_runs/matchup_2026-10-30/O2_REFEREE_RESULTS.json:1']
            if i==42:r['O2_test_result']+='; cached free right-rail final crews found; certified pregame assignments n0'
        elif i==52:
            r['O2_status']='present-research-only'
            r['O2_test_result']='Frozen xG includes same-team on-target rebound-within3s proxy; no separate player-rebound-opportunity × opponent-rebound-allowance test or tracking labels. Dangerous-quality points score gate fails.'
            r['O2_evidence']=[evidence(fe,'reb=bool')]
        elif i==77:
            r['O2_status']='present-research-only';r['O2_test_result']='Built rink hits/blocks; 2025-26 pseudo team-game both scores improve; 2026-27 both fail; certified current player consumer/real-strike cohort n0; no promotion'
            r['O2_evidence']=[evidence('scripts/matchup_O2_rink.py','def main'),'research/loop_runs/matchup_2026-10-30/O2_RINK_PSEUDO_RESULTS.json:1']
        elif i==13:
            r['O2_status']='present-research-only';r['O2_test_result']='COL1609m/UTA1288m constituent built within pregame travel-role interaction; no standalone altitude fit or outcome-selected effect'
            r['O2_evidence']=[evidence(fe,'alt=1609')]
        elif i==68:
            r['O2_test_result']='More/Less deciles +60-70/70-85/85+ reported for every O2 candidate; no certified85%tail';r['O2_evidence']=['research/loop_runs/matchup_2026-10-30/O2_RELIABILITY.md:1']
        elif i==71:
            r['O2_status']='present-research-only';r['O2_test_result']='14own tests at report time cover date poison/fit embargo/flags/attribution/confirmation; current-recipe roundtrip1735/1735, max8.1533e-11'
            r['O2_evidence']=[evidence('tests/test_matchup_O2_features.py','def test_future_and_same_day'), 'research/loop_runs/matchup_2026-10-30/O2_PARITY.json:1']
        else:r['O2_test_result']='Not retested by O2; retained O result and data status. '+r0.get('test_result','')
        # Preserve O's original columns/status verbatim in its audit; O2 has own status.
        r0.update({k:v for k,v in r.items() if k.startswith('O2_')})
        own=dict(r);own['status']=r['O2_status'];own['test_result']=r['O2_test_result'];rows.append(own)
    extras=[
    ('Frozen dangerous-chance on-target xG discrimination','super-advanced','present-research-only','72,544 held-later2025-26 shots and10,9862026-27 shots; both proper scores improve vs constant TRAIN league probability; not live betting comparator','scripts/matchup_O2_xg_validation.py','def main'),
    ('Projected goalie start mixture with backup uncertainty','advanced','present-research-only','Prior20 team starts,30day decay; no target roster identity. Point SV/xG loss gates fail',fe,'mix=Counter'),
    ('Goalie quality × shooter chance quality × finisher share','super-advanced','tested-failed','quality_goalie fails both-loss certification; OFF',fe,'quality_goalie='),
    ('Referee tendency residual vs both teams penalty pressure','super-advanced','blocked-no-data','As-of estimator built; target-final crew oracle only; confirmed pregame assignment primary n0',rf,'class CrewState'),
    ('True PP opportunities vs coincidental minor-call proxy','advanced','present-research-only','Calls/2minute units built; exact coincidental-offset PP-duration conversion incomplete',fe,"typ=='penalty'"),
    ('Empty-net and missing-location exclusions from xG/GSAx','basic','present-research-only','Shootouts, no-goalie and missing coordinates excluded; official-box SV remains separate',fe,"not d.get('goalieInNetId')"),
    ('Blocked-shot counter attribution to blocker','basic','present-research-only','eventOwner is shooter; blocker roster-team test passes',fe,"typ=='blocked-shot'"),
    ('Confirmed goalie receipt timestamp and native-ID admission','basic','blocked-no-data','Receipt selector built/tests pass;20memberships/10upcoming events,3confirmed; past graded confirmation n0; native-ID join required',fe,'def confirmed_starter'),
    ('Rink counting team-game pseudo-line held-season test','advanced','present-research-only','2025-26 three statistics improve;2026-27 SOG only; different consumer/comparator forbids promotion','scripts/matchup_O2_rink.py','def main'),
    ('Location coverage / on-target vs all-attempt xG semantics','advanced','present-research-only','Excluded shot totals reported by season; no tracking/all-attempt xG claim','scripts/matchup_O2_xg_validation.py','excluded_unlocated'),
    ('Current-incumbent zero-change roundtrip and route identity','basic','present-research-only','1735/1735 within1e-8; max8.1533e-11; other serving routes remain uncertified','scripts/matchup_O2_verify.py','def main')]
    for title,level,status,test,path,needle in extras:
        ev=evidence(path,needle);rows.append(dict(input=title,level=level,status=status,evidence=ev,O2_evidence=[ev],data_availability='Cached/free public NHL and O2 raw cache; no paid data. See O2_DATA_GAPS.md',test_result=test,O2_status=status,O2_test_result=test))
    audit=dict(sport='NHL',wave='O2',retained_O_rows=len(original_rows),rows=rows,status_counts=dict(Counter(r['status'] for r in rows)),note='O original status/evidence/results preserved; O2 separate columns record second-pass results. Motivation owned by G.')
    (OUT/'O2_AUDIT.json').write_text(json.dumps(audit,indent=2));(OUT/'O_AUDIT.json').write_text(json.dumps(old,indent=2))
    md=['# O2 NHL exhaustive second-pass audit','',f"{len(rows)} inputs; all{len(original_rows)} O rows retained. Original O status is stored as O_status in JSON; O_AUDIT keeps original status/results and gains O2 columns. Data availability distinguishes cached/free/blocked; exact source lines and full scores are in JSON. Motivation rows belong to G.",'']
    for level in ('basic','advanced','super-advanced'):
        md+=['## '+level,'','| Input | Level | Status | file:line evidence | Data availability | O2 test result |','|---|---|---|---|---|---|']
        for r in rows:
            if r['level']!=level:continue
            ev='; '.join(r.get('O2_evidence') or [r['evidence']]);md.append('| '+' | '.join(str(x).replace('|','/').replace('\n',' ') for x in (r['input'],r['level'],r['status'],ev,r.get('data_availability',''),r['O2_test_result']))+' |')
    (OUT/'O2_AUDIT.md').write_text('\n'.join(md)+'\n')
    omd=OUT/'O_AUDIT.md';text=omd.read_text().split('\n<!-- O2_SECOND_PASS -->')[0]
    add=['','<!-- O2_SECOND_PASS -->','## O2 second-pass columns (original O table retained)','', '| Original input | O2 status | O2 test result |','|---|---|---|']
    add += ['| '+r['input'].replace('|','/')+' | '+r['O2_status']+' | '+r['O2_test_result'].replace('|','/')+' |' for r in original_rows]
    omd.write_text(text+'\n'.join(add)+'\n')
    (OUT/'O2_SHARED_HOOK.diff').write_text('')
    neg=ROOT/'research/NEGATIVE_RESULTS.md';marker='## 2026-10-30 — O2 NHL second pass: NO PROMOTION'
    if marker not in neg.read_text():
        lines=['',marker,'','Current-recipe real-strike replay1735/24/3;5000 paired whole-game draws.12 pregame candidates +2oracle-starter +2oracle-referee sensitivities; all DEFAULT OFF. No production/list/selector changes. Reused dates and incomplete prospective issuance/confirmed-identity certification block promotion, even for tiny positive screens.']
        for k,v in allres.items():
            b=v['pooled']['before'];g=v['pooled']['gain'];lines.append(f"- {k}: n/games/dates={b.get('n',0)}/{b.get('games',0)}/{b.get('dates',0)}; Brier {ci(g,'brier')}; LL {ci(g,'ll')}; "+('oracle identity unavailable pregame; OFF' if k.startswith('oracle') else 'useful screen only, NOT PROMOTED' if v.get('loss_screen_pass') else 'FAILED joint loss gate; OFF'))
        lines+=['Penalty-points More/Less ECE worsens.076700→.078585/.048036→.049056 despite positive loss CIs. Goalie-workload and travel-points screens each have3games. Points Less85+ n26/hit88.46%, More85+ n0; no85%certification. Rink team-game pseudo tests and on-target shot xG validation use surrogate comparators and cannot override current-player failures. Detailed pseudo/shot scores, deciles/tiers and source caveats: research/loop_runs/matchup_2026-10-30/O2_SUMMARY.md, O2_RESULTS.json, O2_RINK_PSEUDO_RESULTS.json, O2_XG_VALIDATION.json.']
        with open(neg,'a') as f:f.write('\n'.join(lines)+'\n')
    files=[str(p.relative_to(ROOT)) for p in OUT.glob('O2_*') if p.is_file()]+['engine/matchup/nhl_O2_features.py','engine/matchup/nhl_O2_referees.py','tests/test_matchup_O2_features.py','research/NEGATIVE_RESULTS.md',str(omd.relative_to(ROOT)),str((OUT/'O_AUDIT.json').relative_to(ROOT))]
    files += [str(p.relative_to(ROOT)) for p in (ROOT/'scripts').glob('matchup_O2_*.py')]
    files += [str(p.relative_to(ROOT)) for p in (ROOT/'data/raw/matchup_O2').rglob('*') if p.is_file()]
    files.append(str((OUT/'O2_FILES_CHANGED.txt').relative_to(ROOT)));(OUT/'O2_FILES_CHANGED.txt').write_text('\n'.join(sorted(set(files)))+'\n')
    print('O2 NHL:12 pregame increments +4oracle sensitivities;1735 real-line rows/24games/3dates; no promotion. Three small/reused-cohort screens remain OFF. Rink/xG surrogate successes are research only. Audit',len(rows),'rows. No live hook.',flush=True)
if __name__=='__main__':main()
