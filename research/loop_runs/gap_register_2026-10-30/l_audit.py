"""Read-only historical floor audit; output only L_* artifacts beside this file."""
import json, sqlite3, re, hashlib
from pathlib import Path
from datetime import datetime
from collections import Counter
import numpy as np
OUT=Path(__file__).parent
rng=np.random.default_rng(103030)

def canonical_game(game):
    code=game.replace('@','')
    return 'SACNOP' if code=='SACNO' else code

def load(p):
    text=p.read_text()
    return [json.loads(s) for s in text.splitlines() if s.strip()] if p.suffix=='.jsonl' else json.loads(text)

def stats(rows):
    if not rows: return dict(n=0,games=0,dates=[],rate=None,ci=None,ece=None,reliability=[])
    p=np.array([r['p'] for r in rows]);y=np.array([r['y'] for r in rows]);g=np.array([r['cluster'] for r in rows]);gs=sorted(set(g))
    sums=np.array([y[g==a].sum() for a in gs]);ns=np.array([(g==a).sum() for a in gs]);ix=rng.integers(0,len(gs),(5000,len(gs)))
    rates=sums[ix].sum(1)/ns[ix].sum(1)
    reliability=[];ece=0
    for k in range(10):
        mask=(p>=k/10)&((p<(k+1)/10) if k<9 else (p<=1))
        if mask.any():
            a,b=float(p[mask].mean()),float(y[mask].mean());n=int(mask.sum());ece+=n*abs(a-b)/len(p)
            reliability.append(dict(decile=k,n=n,pred=a,observed=b))
    return dict(n=len(rows),games=len(gs),dates=sorted(set(r['date'] for r in rows)),rate=float(y.mean()),ci=np.quantile(rates,[.025,.975]).tolist(),ece=ece,reliability=reliability,brier=float(((p-y)**2).mean()),logloss=float(-(y*np.log(np.clip(p,1e-12,1-1e-12))+(1-y)*np.log(np.clip(1-p,1e-12,1-1e-12))).mean()))

# Inventory every specified receipt/slip/grade text, even when not machine-joinable.
paths=set()
for directory in ['research/live_snipe','data/live_snipe','data/real_bets','research/postmortems','research/blowout','data/lists']:
    paths.update(p for p in Path(directory).rglob('*') if p.suffix in {'.json','.jsonl','.md','.txt'})
paths.add(Path('data/real_kalshi_combos.jsonl'))
paths.add(Path('data/real_entries.jsonl'))
for p in Path('research').rglob('*grade*.json'):
    if 'raw' not in p.parts: paths.add(p)
inventory=[]
def evidence_counts(obj):
    counts=Counter()
    if isinstance(obj,dict):
        result=str(obj.get('result','')).lower()
        if result in {'hit','miss','win','loss'}:
            counts['binary_result_records']+=1
            if any(isinstance(obj.get(k),(int,float)) for k in ['model','model_prob','hit_prob','p_model','p']): counts['result_with_numeric_model_field']+=1
        for v in obj.values(): counts.update(evidence_counts(v))
    elif isinstance(obj,list):
        for v in obj: counts.update(evidence_counts(v))
    return counts
for p in sorted(paths):
    text=p.read_text(errors='replace')
    try:
        coverage=dict(evidence_counts(load(p))) if p.suffix in {'.json','.jsonl'} else {}
    except (ValueError,TypeError): coverage={'unparsed':1}
    inventory.append(dict(coverage=coverage,path=str(p),bytes=p.stat().st_size,sha256=hashlib.sha256(text.encode()).hexdigest(),outcome_mentions=len(re.findall(r'\b(hit|miss|win|loss|graded|pending)\b',text,re.I)),model_mentions=len(re.findall(r'\b(model|hit_prob|model_prob)\b',text,re.I))))
(OUT/'L_INVENTORY.json').write_text(json.dumps(inventory,indent=2))
# Earliest immutable snapshot of each graded selected contract, explicit pregame model only.
c=sqlite3.connect('file:data/master.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
voided={(r[0],str(r[1])) for r in c.execute('select snapshot_id,row_key from list_row_voids')}
rows=[];seen=set();excluded=Counter()
query='select s.*,g.idx,g.result from list_snapshots s join list_grades g on s.id=g.snapshot_id order by s.created_at,s.id,g.idx'
for r in c.execute(query):
    if (r['id'],str(r['idx'])) in voided: excluded['void_row']+=1;continue
    d=json.loads(r['rows_json'])[r['idx']]
    if r['result'] not in {'win','loss','hit','miss'}: excluded['not_binary_final']+=1;continue
    if d.get('prob_source')!='model' or d.get('uncalibrated'): excluded['not_certified_model_source']+=1;continue
    p=d.get('hit_prob')
    if not isinstance(p,(int,float)) or not 0<=p<=1: excluded['missing_model']+=1;continue
    try:
        if datetime.fromisoformat(r['created_at'].replace('Z','+00:00'))>=datetime.fromisoformat(d['start_utc'].replace('Z','+00:00')): raise ValueError()
    except (KeyError,TypeError,ValueError): excluded['not_proven_pregame']+=1;continue
    game=d.get('event_id');player=d.get('player') or d.get('who');stat=d.get('market');side=d.get('selection') or d.get('side')
    if not all([game,player,stat,side]): excluded['missing_identity']+=1;continue
    key=(r['list_date'],str(game),str(player).lower(),stat,str(d.get('line')),side)
    if key in seen: excluded['duplicate_later_snapshot']+=1;continue
    seen.add(key)
    rows.append(dict(date=r['list_date'],cluster=r['list_date']+':'+str(game),game=str(game),player=player,stat=stat,side=side,sport=d.get('league'),p=p,y=int(r['result'] in {'hit','win'}),source=f"snapshot:{r['id']}:{r['idx']}"))
c.close()
(OUT/'L_ROWS.json').write_text(json.dumps(rows,indent=2))
results={'inventory_files':len(inventory),'exclusions':dict(excluded),'cohorts':{}}
for split,pool in [('development',[r for r in rows if r['date']<='2026-10-28']),('test',[r for r in rows if r['date']>='2026-10-29']),('all',rows)]:
    cohorts=results['cohorts'][split]={}
    cohorts['all']=stats(pool)
    for lo,hi in [(0,.6),(.6,1.01),(.6,.7),(.7,.8),(.8,.85),(.85,1.01)]: cohorts[f'{lo:g}-{hi:g}']=stats([r for r in pool if lo<=r['p']<hi])
    for sport in sorted(set(str(r['sport']) for r in pool)):
        for side in ['over','under']:
            sub=[r for r in pool if str(r['sport'])==sport and r['side']==side]
            cohorts[sport+':'+side]={'before':stats(sub),'after':stats([r for r in sub if r['p']>=.6])}
    cohorts['floor_candidates']={str(f):stats([r for r in pool if r['p']>=f]) for f in [.5,.6,.7,.8]}
# Same game draws for retained-minus-all hit rate: selection diagnostic, not proper-score gain.
for split in ['development','test','all']:
    pool=[r for r in rows if split=='all' or (r['date']<='2026-10-28' if split=='development' else r['date']>='2026-10-29')]
    gs=sorted(set(r['cluster'] for r in pool)); arr=[]
    for g in gs:
        a=[r for r in pool if r['cluster']==g];b=[r for r in a if r['p']>=.6]
        arr.append([sum(r['y'] for r in a),len(a),sum(r['y'] for r in b),len(b)])
    if arr:
        a=np.array(arr); ix=rng.integers(0,len(gs),(5000,len(gs)));z=a[ix].sum(1);mask=z[:,3]>0
        diff=z[mask,2]/z[mask,3]-z[mask,0]/z[mask,1]
        results['cohorts'][split]['paired_selection_gain_ci']=np.quantile(diff,[.025,.975]).tolist()
valid=[(float(f),s) for f,s in results['cohorts']['development']['floor_candidates'].items() if s['n']>=30 and s['games']>=5]
results['development_chosen_floor']=max(valid,key=lambda t:t[1]['rate'])[0] if valid else None
# Graded slips preserved separately: legacy saved Model, not current-incumbent calibration.
slips=[]
for filename in ['graded.json','kalshi_graded.json']:
    p=Path('research/postmortems/final_2026-10-29_work')/filename
    for name,legs in load(p).items():
        if name=='C5': continue # explicit live receipt
        usable=[x for x in legs if x.get('result') in {'hit','miss'} and str(x.get('state','')).startswith('Final') and isinstance(x.get('model'),(int,float)) and x.get('game')]
        if len(usable)!=len(legs):
            excluded['slip_incomplete_or_no_model']+=1;continue
        kept=[x for x in usable if x['model']>=.6]
        slips.append(dict(id=filename+':'+name,n=len(legs),games=sorted(set(canonical_game(x['game']) for x in legs)),removed=len(legs)-len(kept),before=int(all(x['result']=='hit' for x in legs)),after=int(all(x['result']=='hit' for x in kept)) if kept else None))
legacy=[];legacy_seen=set()
for filename in ['graded.json','kalshi_graded.json']:
    for name,legs in load(Path('research/postmortems/final_2026-10-29_work')/filename).items():
        if name=='C5': continue
        for x in legs:
            if x.get('result') not in {'hit','miss'} or not str(x.get('state','')).startswith('Final') or not isinstance(x.get('model'),(int,float)): continue
            game=canonical_game(x.get('game',''))
            key=(x.get('ticker') or (game,x.get('player'),x.get('stat'),x.get('line')),x.get('side'))
            if key in legacy_seen: continue
            legacy_seen.add(key)
            legacy.append(dict(date='2026-10-29',cluster='2026-10-29:'+game,p=x['model'],y=int(x['result']=='hit')))
results['legacy_oct29_legs']={label:stats([r for r in legacy if lo<=r['p']<hi]) for label,lo,hi in [('all',0,1.01),('below60',0,.6),('atleast60',.6,1.01)]}
# Resample game-connected components so shared-game slips never become independent.
components=[]
for s in slips:
    touching=[a for a in components if set(s['games'])&a['games']]
    joined={'games':set(s['games']),'slips':[s]}
    for a in touching: joined['games']|=a['games'];joined['slips']+=a['slips'];components.remove(a)
    components.append(joined)
if components:
    draws=[]
    for _ in range(5000):
        sampled=[s for i in rng.integers(0,len(components),len(components)) for s in components[i]['slips'] if s['after'] is not None]
        draws.append(np.mean([s['after']-s['before'] for s in sampled]))
    results['slip_removal']={'slips':slips,'components':len(components),'gain_ci':np.quantile(draws,[.025,.975]).tolist(),'warning':'Game-connected cluster bootstrap; one component is degenerate, not independent replication. Legacy Model and candidate receipts not certified current incumbent. Slip1/2/list B are recommendations, not proof of placement. Removal only; payout and replacement not identified.'}
# Join saved grade legs to immutable entry receipts; never backfill missing model from market.
real_entries=load(Path('data/real_entries.jsonl'))
byid={e['id']:e for e in real_entries}
dabble=[];dabble_exclusions=Counter()
for e in load(Path('research/blowout/dabble_grade_2026-10-21.json'))['entries']:
    receipt=byid.get(e['id'],{})
    for g in e['legs']:
        if g.get('result') not in {'hit','miss'}: dabble_exclusions['not_final']+=1;continue
        matches=[l for l in receipt.get('legs',[]) if l.get('player')==g.get('player') and l.get('line')==g.get('line') and (l.get('selection') or l.get('side'))==g.get('side')]
        if len(matches)!=1: dabble_exclusions['no_unique_receipt_match']+=1;continue
        l=matches[0];p=l.get('model_prob')
        if l.get('moved_line'): dabble_exclusions['moved_line_probability_not_certified']+=1;continue
        if not isinstance(p,(int,float)): dabble_exclusions['missing_model']+=1;continue
        dabble.append(dict(date='2026-10-21',cluster='2026-10-21:'+str(l['event_id']),p=p,y=int(g['result']=='hit')))
results['dabble_partial_graded_receipt_legs']={label:stats([r for r in dabble if lo<=r['p']<hi]) for label,lo,hi in [('all',0,1.01),('below60',0,.6),('atleast60',.6,1.01)]}
results['dabble_partial_exclusions']=dict(dabble_exclusions)
legacy28=[];legacy28_exclusions=Counter()
files={'soft_stack_$122':'data/real_bets/kalshi_soft_stack_2026-10-28_legs.json','soft_pg_2000x':'data/real_bets/kalshi_soft_pg_2026-10-28_legs.json'}
receipts28={tag:load(Path(file)) for tag,file in files.items()}
for g in load(Path('research/loop_runs/postmortem_wave27_2026-10-28/kalshi_legs_graded.json')):
    if g.get('live'): legacy28_exclusions['live']+=1;continue
    if g.get('result') not in {'win','loss'} or not isinstance(g.get('p'),(int,float)): legacy28_exclusions['missing_model_or_grade']+=1;continue
    matches=[l for l in receipts28.get(g['tag'],[]) if l.get('who')==g.get('who') and l.get('strike')==g.get('strike')]
    if len(matches)!=1: legacy28_exclusions['no_unique_receipt_match']+=1;continue
    legacy28.append(dict(date='2026-10-28',cluster='2026-10-28:'+matches[0]['game'],p=g['p'],y=int(g['result']=='win')))
results['legacy_oct28_legs']={label:stats([r for r in legacy28 if lo<=r['p']<hi]) for label,lo,hi in [('all',0,1.01),('below60',0,.6),('atleast60',.6,1.01)]}
results['legacy_oct28_exclusions']=dict(legacy28_exclusions)
results['exclusions']=dict(excluded)
(OUT/'L_RESULTS.json').write_text(json.dumps(results,indent=2))
for name in ['development','test','all']:
    print(name, {k:{x:v.get(x) for x in ['n','games','rate','ci','ece']} for k,v in results['cohorts'][name].items() if k in ['all','0-0.6','0.6-1.01']})
print('development selected',results['development_chosen_floor']);print('slips',results.get('slip_removal'));print('inventory',len(inventory),'exclusions',dict(excluded))
