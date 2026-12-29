#!/usr/bin/env python3
"""Frozen-gate chronological paper replay. Run train before score; no live inputs."""
import collections, gzip, hashlib, json, math, random, sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from engine.alt_ladder import load_params, cal_prob
from scripts.placer_gate import MARGIN
from research.live_snipe.preplacement_check import kalshi_taker_fee

ROOT = Path('research/model_continuous/round_228')
DAYS = Path('data/paper_trial_2026-11-06_to_2026-12-05/days')
PARAM = Path('data/engine/alt_ladder_v1.json')
P = load_params()

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024*1024), b''): h.update(chunk)
    return h.hexdigest()

def read(path):
    with (gzip.open(path,'rt') if str(path).endswith('.gz') else path.open()) as f: return json.load(f)

def load(lo, hi):
    rows=[]; hashes={}; counts=collections.Counter()
    for folder in sorted(DAYS.iterdir()):
        day=folder.name
        if not (folder.is_dir() and len(day)==10 and lo<=day<=hi): continue
        files=sorted(folder.glob('leg_grades_*.json.gz'))
        if not files: continue
        cp=folder/'candidates.json.gz'
        if not cp.exists(): cp=folder/'candidates.json'
        if not cp.exists(): raise FileNotFoundError(cp)
        gp=files[-1]
        for p in (cp,gp): hashes[str(p)]=digest(p)
        candidates={(x['ticker'],x['side']):x for x in read(cp).get('candidates_included',[])}
        for r in read(gp):
            if r.get('grade') not in ('win','loss') or r.get('model_p') is None or r.get('ask') is None: continue
            counts['binary_priced_model_rows']+=1
            p,ask=float(r['model_p']),float(r['ask'])
            if not math.isfinite(p) or not math.isfinite(ask) or not (0<=p<=1 and 0<ask<1):
                counts['invalid_probability_or_ask']+=1; continue
            ticker=r['ticker']; league=r.get('league'); side=r['side']
            mk='GAME' if ticker.split('-')[0] in ('KXNFLSPREAD','KXNFLTOTAL') else 'PROP'
            calc=cal_prob(p,ask,league,mk,P)
            if calc is None: continue
            fee=kalshi_taker_fee(ask,1)
            if calc < ask+fee+MARGIN: continue
            cell=f'{league}|{mk.lower()}'
            if cell not in P.get('leg_prob',{}): raise ValueError('unsupported gate-pass cell '+cell)
            c=candidates.get((ticker,side),{})
            ev=c.get('event_id'); fallback=not bool(ev)
            if not ev:
                parts=ticker.split('-'); ev=parts[1] if len(parts)>1 else None
            if not ev: raise ValueError('no event key for '+ticker)
            cap=float(P['leg_prob'][cell].get('model_cap',.95))
            rows.append(dict(day=day, ticker=ticker,side=side,league=league,cell=cell,y=int(r['grade']=='win'),p=p,ask=ask,old=calc,fee=fee,game=day+'|'+str(ev),event_fallback=fallback, x=(p-ask if p<cap else 0)))
    return rows,hashes,dict(counts)

def main():
    action=sys.argv[1]
    if action=='train':
        rows,hashes,counts=load('2026-11-06','2026-11-20')
        fits={}
        for cell in sorted({r['cell'] for r in rows}):
            rr=[r for r in rows if r['cell']==cell]
            den=sum(r['x']**2 for r in rr)
            if den<=0: raise ValueError('unidentifiable fit '+cell)
            num=sum(r['x']*(r['y']-r['ask']) for r in rr)
            fits[cell]={'n_train':len(rr),'original_w':float(P['leg_prob'][cell]['w']),'weight':max(0.,min(1.,num/den)),'unconstrained_weight':num/den,'numerator':num,'denominator':den}
        out={'date_split':'2026-11-21','fit':'least-squares w clipped [0,1], fixed original-gate membership', 'parameter_sha256':digest(PARAM),'hashes':hashes,'counts':counts,'fits':fits}
        (ROOT/'fit.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
        print(json.dumps(out,indent=2,sort_keys=True))
    elif action=='score':
        fit=read(ROOT/'fit.json')
        if fit['parameter_sha256'] != digest(PARAM): raise ValueError('model config changed since fit')
        for f,h in fit['hashes'].items():
            if digest(Path(f))!=h: raise ValueError('training source changed '+f)
        tr,_,_=load('2026-11-06','2026-11-20')
        test,hashes,counts=load('2026-11-21','2026-11-28')
        for r in tr+test:
            if r['cell'] not in fit['fits']: raise ValueError('unfitted test cell '+r['cell'])
            r['new']=r['ask']+fit['fits'][r['cell']]['weight']*r['x']
        def summary(rs):
            n=len(rs)
            if not n: return None
            def mean(k): return sum(r[k] for r in rs)/n
            def bs(k): return sum((r[k]-r['y'])**2 for r in rs)/n
            def ll(k):
                def loss(r):
                    p=max(.001,min(.999,r[k]));return -r['y']*math.log(p)-(1-r['y'])*math.log1p(-p)
                return sum(map(loss,rs))/n
            def ci(group):
                groups=collections.defaultdict(list)
                for r in rs: groups[r[group]].append(r)
                aggregates=[(len(v),sum(r['y']-r['new'] for r in v),sum(r['y']-r['ask']-r['fee'] for r in v)) for v in groups.values()]
                rng=random.Random(228); ds=[]; es=[]
                for _ in range(2000):
                    pick=[aggregates[rng.randrange(len(aggregates))] for _ in aggregates]
                    count=sum(x[0] for x in pick)
                    ds.append(sum(x[1] for x in pick)/count); es.append(sum(x[2] for x in pick)/count)
                ds.sort(); es.sort()
                return {'clusters':len(aggregates),'hit_minus_new':[ds[50],ds[1949]],'paper_net_per_contract':[es[50],es[1949]]}
            return {'n':n,'games_event_keys':len({r['game'] for r in rs}),'dates':len({r['day'] for r in rs}), 'fallback_event_rows':sum(r['event_fallback'] for r in rs), 'hits':sum(r['y'] for r in rs), 'mean':{k:mean(k) for k in ('y','p','ask','old','new','fee')},'brier':{k:bs(k) for k in ('p','ask','old','new')},'logloss':{k:ll(k) for k in ('p','ask','old','new')},'hit_minus_new':mean('y')-mean('new'),'paper_net_per_contract_dollars':sum(r['y']-r['ask']-r['fee'] for r in rs)/n,'bootstrap':{'day':ci('day'),'game':ci('game')}}
        out={'train':summary(tr),'test':summary(test),'test_by_cell':{c:summary([r for r in test if r['cell']==c]) for c in sorted({r['cell'] for r in test})},'test_hashes':hashes,'test_input_counts':counts,'fit_sha256':digest(ROOT/'fit.json'),'source_sha256':digest(Path(__file__))}
        (ROOT/'results.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
        print(json.dumps(out,indent=2,sort_keys=True))
    else: raise ValueError(action)
if __name__=='__main__': main()
