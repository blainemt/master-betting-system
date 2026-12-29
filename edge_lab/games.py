"""Execute exactly the frozen 173 game tests, offline: python3 -m edge_lab.games."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import collections
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import subprocess
import numpy as np
from edge_lab.stats import bh, clustered
from edge_lab.games_data import DB,CUTOFF,load,features,regular,consensus
from edge_lab.games_rules import trigger

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'research/edge_lab'
REGISTRY_HASH='d2e9131669f1797c371f8e3efa9213a8216264d9d143cf2a75addb12f2331d3e'


def decimal(a):
    return 1+(a/100 if a>0 else 100/abs(a))


def no_vig(a,b):
    x,y=1/decimal(a),1/decimal(b)
    return x/(x+y)


def settle(home,away,line,market,side,price):
    if market=='moneyline':
        if home==away:return None # undocumented tie settlement never guessed
        d=(home-away)*(1 if side=='home' else -1)
    elif market=='spread':d=(home-away+line)*(1 if side=='home' else -1)
    elif market=='total':d=(home+away-line)*(1 if side=='over' else -1)
    else:raise ValueError('No synthetic half settlement')
    return 0. if d==0 else decimal(price)-1 if d>0 else -1.


def adjust(rows):
    assert len(rows)==173
    for r in rows:
        if r['N']<30 or r['price_assumed'] or not r['eligible']:r['p']=1.
    for r,q in zip(rows,bh([r['p'] for r in rows])):
        r['q']=q
        if r['price_assumed']:r['verdict']='price_assumed-report-only'
        elif not r['eligible']:r['verdict']='untestable'
        elif r['N']<300:r['verdict']='underpowered'
        elif q<=.1 and r['N_2025_plus']>0 and r['ROI_2025_plus']>0:r['verdict']='SURVIVES'
        else:r['verdict']='rejected'
    return rows


def metrics(bets,seed):
    values=[b['profit'] for b in bets];keys=[b['event_key'] for b in bets]
    result=clustered(values,keys,seed=seed)
    def subset(bs):return dict(N=len(bs),ROI=float(np.mean([b['profit'] for b in bs])) if bs else None)
    return dict(N=len(bets),N_games=len(set(keys)),ROI=result['roi'],ROI_CI95=result['ci'],p=result['p'],effect_vs_no_vig=float(np.mean([b['hit']-b['no_vig'] for b in bets if b['no_vig'] is not None and b['hit'] is not None])) if any(b['no_vig'] is not None and b['hit'] is not None for b in bets) else None,season_rows={str(y):subset([b for b in bets if b['season']==y]) for y in sorted({b['season'] for b in bets})},calendar_2025_plus=subset([b for b in bets if b['date']>='2025-01-01']),partial_2026=subset([b for b in bets if b['season']==2026]),**{k+'_2025_plus':v for k,v in subset([b for b in bets if b['season']>=2025]).items()})


def run():
    path=OUT/'game_tests.json';assert hashlib.sha256(path.read_bytes()).hexdigest()==REGISTRY_HASH
    registry=json.loads(path.read_text());assert [t['id'] for t in registry]==[f'G{i:03}' for i in range(1,174)]
    commit=subprocess.check_output(['git','log','-1','--format=%H','--',str(path.relative_to(ROOT))],cwd=ROOT,text=True).strip()
    assert subprocess.check_output(['git','show',commit+':research/edge_lab/game_tests.json'],cwd=ROOT)==path.read_bytes()
    events,lines=load();seasons=features(events)
    by=collections.defaultdict(list)
    for q in lines:
        if q['is_close']:by[q['sport'],q['market'],q['event_key']].append(q)
    streams=np.random.SeedSequence(20261021).spawn(173);rows=[]
    # No moneyline source in the snapshot documents OT/tie settlement. The mirror
    # also has no independently verified earlier NBA/NHL regular-season panel.
    models=[]
    model_coverage={}
    for sport in ('NBA','NFL','NHL'):
        qq=[q for q in lines if q['sport']==sport and q['market']=='moneyline']
        model_coverage[sport]=dict(stored_quotes=len(qq),closing_quotes=sum(q['is_close'] for q in qq),actual_two_sided_close_quotes=sum(bool(q['is_close'] and q['home_price'] is not None and q['away_price'] is not None) for q in qq),documented_settlement_close_quotes=0,eligible_OOS_games=0)
    for sport in ('NBA','NFL','NHL'):
        for model in ('market-only','logistic','ridge','XGBoost'):
            models.append(dict(sport=sport,model=model,N=0,log_loss=None,Brier=None,ROI_003=None,ROI_005=None,reason='No eligible documented-settlement two-sided moneyline training panel; untestable',season_rows={},N_2025_plus=0))
    for i,t in enumerate(registry):
        exclusions=collections.Counter();actual=[];assumed=[];matched=0
        for (sport,market,key),quotes in by.items():
            if sport!=t['sport'] or market!=t['market']:continue
            e=events[key]
            if not regular(e):exclusions['unknown or non-regular game type']+=1;continue
            if not e['completed'] or e['game_date']>CUTOFF or e['home_score'] is None:exclusions['unplayed, missing result or after cutoff']+=1;continue
            if not e.get('features',{}).get('fold_eligible'):exclusions['fewer than three verified earlier seasons']+=1;continue
            # NFL original spread/total convention is documented jointly with
            # game result/total in cached nflfastR NEWS and schedule dictionary.
            # Other sources never gain a settlement convention by assumption.
            eligible=[q for q in quotes if q['source']=='nflverse' and market in ('spread','total')]
            if not eligible:exclusions['source settlement/sign or chronological close not independently validated']+=1;continue
            qs=consensus(eligible)
            candidates=[]
            for q in qs:
                side,reason=trigger(t,e,q)
                if reason:exclusions[reason]+=1;continue
                if side is None:continue
                field=side+'_price';price=q[field];other={'home':'away','away':'home','over':'under','under':'over'}[side]
                candidates.append((q,side,price,q[other+'_price']))
            if not candidates:continue
            matched+=1
            # Lower median offered side price, retain its real pair.
            candidates.sort(key=lambda v:(v[2] is None,v[2] or 0,v[0]['source'],v[0]['book_or_source']))
            actual_candidates=[v for v in candidates if v[2] is not None]
            q,side,price,op=(actual_candidates[(len(actual_candidates)-1)//2] if actual_candidates else candidates[0])
            is_assumed=price is None;price=-110 if is_assumed else price
            ret=settle(e['home_score'],e['away_score'],q['line'],market,side,price)
            if ret is None:exclusions['ambiguous tie settlement']+=1;continue
            bet=dict(event_key=key,season=e['season'],date=e['game_date'],side=side,line=q['line'],price=price,source=q['source'],profit=ret,hit=None if ret==0 else float(ret>0),no_vig=no_vig(price,op) if not is_assumed and op is not None else None)
            (assumed if is_assumed else actual).append(bet)
        if t['market'].startswith('h'):exclusions['no verified half lines; proxy panel has no full-line overlap']+=1
        if t['family']=='market anchored model':exclusions['no eligible moneyline model training panel']+=1
        seed=streams[i];actual.sort(key=lambda b:b['event_key']);assumed.sort(key=lambda b:b['event_key'])
        stats=metrics(actual,seed)
        row={**t,'side':t['pick'],**stats,'eligible':bool(actual),'price_assumed':bool(assumed) and not actual,'matched_games':matched,'assumed_price_N':len(assumed),'assumed_price_ROI':float(np.mean([b['profit'] for b in assumed])) if assumed else None,'exclusions':dict(exclusions),'bets':actual}
        if not actual:row['p']=1.
        rows.append(row)
        print(t['id'],stats['N'],flush=True)
    adjust(rows)
    families=[]
    for family in dict.fromkeys(t['family'] for t in registry):
        rr=[r for r in rows if r['family']==family]; available=[r for r in rr if r['eligible']]
        best=min(available,key=lambda r:(r['q'],r['p'],r['id'])) if available else rr[0]
        families.append(dict(family=family,tests=len(rr),eligible=len(available),best_id=best['id'],N=best['N'],ROI=best['ROI'],q=best['q'],survivors=[r['id'] for r in rr if r['verdict']=='SURVIVES']))
    versions={p:importlib.metadata.version(p) for p in ('numpy','scipy','scikit-learn','xgboost','lightgbm')};versions['python']=platform.python_version()
    implementation={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((ROOT/'edge_lab').glob('games*.py'))}
    implementation['edge_lab/stats.py']=hashlib.sha256((ROOT/'edge_lab/stats.py').read_bytes()).hexdigest()
    with open(DB,'rb') as data_file:data_sha256=hashlib.file_digest(data_file,'sha256').hexdigest()
    result=dict(implementation_sha256=implementation,data_sha256=data_sha256,registry_sha256=REGISTRY_HASH,prereg_commit=commit,seed=20261021,bootstrap_reps=9999,BH_family=173,data_cutoff=CUTOFF,versions=versions,verified_seasons=seasons,model_coverage=model_coverage,rows=rows,families=families,models=models)
    (OUT/'results_games.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    report(result)


def fmt(v):return 'NA' if v is None else f'{v:.4f}'


def report(result):
    text=['# Game-market results: frozen 173-test family','',f"Offline snapshot cutoff {CUTOFF}; preregistration commit `{result['prereg_commit']}`. Registry hash `{REGISTRY_HASH}`. One global BH pass, q=0.10; 9,999 game-cluster bootstrap draws, PCG64 SeedSequence(20261021).spawn(173), sorted IDs and game keys.",'',
    'Implementation SHA256 hashes (games*.py and reused stats.py), database SHA256, model quote coverage, per-season splits and retained wager inputs are recorded in results_games.json.','',
    'Exclusions precede outcome evaluation: verified regular season, completed by cutoff, three earlier verified seasons, documented closing/settlement/sign, then verified trigger and side price. Counts by reason are in each JSON row (sequential gates, not additive independent reasons). NFL nflverse closes are accepted using cached nflfastR NEWS definitions of result, total and closing lines and nflreadr schedule dictionary. Full-game final scores include OT. nflverse has no book identity or quote timestamps. Mirror settlement is undocumented; NBA/NFL mirror spread sign is converter-inferred. No mirror settlement or ESPN open/close chronology is guessed. NBA lines end in 2021, its independently verified regular-season panel starts in 2021; NHL verified panel starts in 2023, after its lines end. Thus neither has an eligible OOS panel. NFL moneyline timing is unspecified in nflverse; mirrors and cached ESPN odds lack documented settlement. No moneyline panel qualifies for model fitting.', '',
    'Pregame weather, referee assignments, goalie announcements, travel and complete NBA/NHL schedule rest are unavailable. NFL native rest and regular schedules are used. Prior ratings use only preceding-season scores; schedule counts/rematch order use dates, never outcomes. Pace is unavailable. Half/bench tests have no market-panel overlap; 2022–23/2023–24 bench scoring findings were previously exposed and are not fresh evidence. Assumed -110 results, where possible, are separate report-only diagnostics, p=1; actual/assumed prices are never pooled. Effect is non-push observed win fraction minus matched no-vig probability; pushes remain in the ROI stake denominator. No extra variants or tests were introduced. Partial 2026 and calendar-2025 descriptive splits and season rows are in JSON. Missing values are NA, never zero evidence.','',f"Versions: `{json.dumps(result['versions'],sort_keys=True)}`.",'','| Family | Tests / eligible | Best ID | N | ROI | q | Survivors |','|---|---:|---|---:|---:|---:|---|']
    for f in result['families']:text.append(f"| {f['family']} | {f['tests']} / {f['eligible']} | {f['best_id']} | {f['N']} | {fmt(f['ROI'])} | {fmt(f['q'])} | {', '.join(f['survivors']) or 'none'} |")
    text+=['','Best means smallest global q, then p, then ID among actual-price rows; no independent family inference.','','| ID | Sport | Market | Side | N bets/games | Effect vs no-vig | Actual ROI [95% CI] | 2025+ N / ROI | p | Global q | Verdict |','|---|---|---|---|---:|---:|---|---|---:|---:|---|']
    for r in result['rows']:
        ci=r['ROI_CI95'];text.append(f"| {r['id']} | {r['sport']} | {r['market']} | {r['side']} | {r['N']}/{r['N_games']} | {fmt(r['effect_vs_no_vig'])} | {fmt(r['ROI'])} [{fmt(ci[0])}, {fmt(ci[1])}] | {r['N_2025_plus']} / {fmt(r['ROI_2025_plus'])} | {fmt(r['p'])} | {fmt(r['q'])} | {r['verdict']} |")
    text+=['','| Sport | Model | OOS N | Log loss | Brier | ROI edge .03 | ROI edge .05 |','|---|---|---:|---:|---:|---:|---:|']
    for m in result['models']:text.append(f"| {m['sport']} | {m['model']} | {m['N']} | NA | NA | NA | NA |")
    text+=['','Model quote coverage (quotes are not distinct games): `'+json.dumps(result['model_coverage'],sort_keys=True)+'`. Unverified timing quotes and missing/partial actual-price pairs are excluded before modeling.','','All model metrics are untestable because no documented-settlement closing moneyline training panel passes the frozen gates. No performance numbers are inferred from timing-unverified prices. The frozen offset-logistic, residual-ridge and offset-XGBoost implementation is in games_models.py; no fit is run on an ineligible panel.','', 'No paper wiring is authorized unless the complete frozen survivor rule passes. Reproduce: `OPENBLAS_NUM_THREADS=1 python3 -m edge_lab.games`. JSON includes retained bets for auditing settlement and exact resampling inputs.']
    (OUT/'RESULTS_GAMES.md').write_text('\n'.join(text)+'\n')
    negative=ROOT/'research/NEGATIVE_RESULTS.md';old=negative.read_text();marker='## Game lines: frozen 173 tests (2026-10-21)'
    block=[marker,'','Global BH denominator 173; actual closing prices only; no 2025 substitution.']
    for f in result['families']:
        if not f['survivors']:block.append(f"- {f['family']}: {f['eligible']}/{f['tests']} eligible; best {f['best_id']}, N={f['N']}, ROI={fmt(f['ROI'])}, q={fmt(f['q'])}; no survivor.")
    if marker not in old:negative.write_text(old.rstrip()+'\n\n'+'\n'.join(block)+'\n')


if __name__=='__main__':run()
