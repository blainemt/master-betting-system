#!/usr/bin/env python3
import gzip, hashlib, json, math, random, sys
from collections import Counter, defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from engine.alt_ladder import cal_prob, MODEL_CAP

params_path = ROOT / 'data/engine/alt_ladder_v1.json'
params = json.loads(params_path.read_text())
assert MODEL_CAP == .95
assert params['leg_prob']['nba|prop'] == {'w': .13, 'model_cap': .95}
assert params['leg_prob']['nfl|prop'] == {'w': 0.0, 'model_cap': .95}
def sha(b): return hashlib.sha256(b).hexdigest()
def valid(x): return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
def method(value):
    s = str(value or '').strip().lower().replace('_','-')
    if s in ('raw','raw-uncalibrated','uncalibrated'): return 'raw'
    if s in ('blend','blended'): return 'blend'
    if s in ('ask-fallback','market-fallback'): return 'ask-fallback'
    return 'unknown'
def game(r):
    bits=r['ticker'].split('-')
    return r['sport']+'|'+bits[1] if len(bits)>1 and bits[1] else None

def score(rows):
    dates=sorted({r['date'] for r in rows}); sums={}
    for d in dates:
        x=[r for r in rows if r['date']==d]
        acc=[len(x),0.,0.,0.,0.,0.,0.]
        for r in x:
            y,p,a,q=r['y'],r['p'],r['ask'],r['rule']
            def ll(v):
                v=max(.001,min(.999,v)); return -y*math.log(v)-(1-y)*math.log1p(-v)
            for i,v in enumerate(((p-y)**2,(a-y)**2,(q-y)**2,ll(p),ll(a),ll(q)),1): acc[i]+=v
        sums[d]=acc
    totals=[sum(sums[d][i] for d in dates) for i in range(7)]; n=totals[0]
    pairs={'p_minus_ask_brier':(1,2),'rule_minus_ask_brier':(3,2),'rule_minus_p_brier':(3,1),'p_minus_ask_ll':(4,5),'rule_minus_ask_ll':(6,5),'rule_minus_p_ll':(6,4)}
    rng=random.Random(26); boot={k:[] for k in pairs}
    if len(dates)>1:
        for _ in range(10000):
            sample=[sums[rng.choice(dates)] for d in dates]; count=sum(v[0] for v in sample)
            for k,(i,j) in pairs.items(): boot[k].append(sum(v[i]-v[j] for v in sample)/count)
    diffs={}
    for k,(i,j) in pairs.items():
        v=sorted(boot[k]); diffs[k]={'mean':(totals[i]-totals[j])/n,'ci95':[v[249],v[9749]] if v else None}
    games={game(r) for r in rows}; games.discard(None)
    return {'n':n,'games':len(games),'missing_game_ids':sum(game(r) is None for r in rows),'dates':dates,'hits':sum(r['y'] for r in rows),'mean_p':sum(r['p'] for r in rows)/n,'mean_ask':sum(r['ask'] for r in rows)/n,'mean_rule':sum(r['rule'] for r in rows)/n,'method_labels':dict(Counter(str(r['p_method']) for r in rows)),'comparisons':diffs}

inputs={str(params_path.relative_to(ROOT)):sha(params_path.read_bytes())}; selected=[]; day_info={}
for day in sorted((ROOT/'data/paper_trial_2026-11-06_to_2026-12-05/days').glob('2026-*')):
    if day.name>'2026-11-27': continue
    paths=sorted(day.glob('leg_grades_*.json.gz'))
    if not paths: continue
    path=paths[-1]; blob=path.read_bytes(); rel=str(path.relative_to(ROOT)); inputs[rel]=sha(blob)
    data=json.loads(gzip.decompress(blob)); best={}
    for index,row in enumerate(data):
        p,a,t=row.get('model_p'),row.get('ask'),row.get('ticker')
        if row.get('grade') not in ('win','loss') or not valid(p) or not 0<=p<=1 or not valid(a) or not 0<a<1 or not isinstance(t,str) or not t: continue
        if t not in best or p>best[t][1]['model_p']: best[t]=(index,row)
    for index,row in best.values():
        p=float(row['model_p']); a=float(row['ask']); sport=row.get('league'); market=str(row.get('market'))
        if not market.startswith('PROP'): continue
        if not (sport=='nba' and p>=.95 or sport=='nfl' and .80<=p<=.90): continue
        q=cal_prob(p,a,sport,market,params); assert q==a
        selected.append({'source':rel,'source_index':index,'date':day.name,'ticker':row['ticker'],'side':row.get('side'),'sport':sport,'market':market,'p':p,'ask':a,'y':int(row['grade']=='win'),'p_method':row.get('p_method'),'method':method(row.get('p_method')),'rule':q})
    day_info[day.name]={'source_rows':len(data),'valid_selected_tickers':len(best)}
results={'inputs_sha256':inputs,'daily_source_counts':day_info,'scores':{}}
for sport in ('nba','nfl'):
    group=[r for r in selected if r['sport']==sport]
    if not group: results['scores'][sport]={}; continue
    results['scores'][sport]={'all':score(group)}
    for m in ('raw','blend','ask-fallback','unknown'):
        sub=[r for r in group if r['method']==m]
        if sub: results['scores'][sport][m]=score(sub)
(OUT/'cohort.json.gz').write_bytes(gzip.compress(json.dumps(selected,sort_keys=True,separators=(',',':')).encode(),mtime=0))
(OUT/'results.json').write_text(json.dumps(results,sort_keys=True,indent=2)+'\n')
print(json.dumps(results['scores'],indent=2))
