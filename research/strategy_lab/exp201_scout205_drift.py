#!/usr/bin/env python3
"""Exp 201: scout-2026-12-04-205 drift-absorption test (Foley et al. translation). PAPER, read-only.
beta: (late ask - early ask) ~ (p - early ask); gamma: (y - early ask) ~ (p - early ask).
Unique (ticker, side) legs from Dec live_snipe receipts; early/late asks from chalk_capture hourly snaps
(early = first snap of the day, late = last snap before receipt tip); y from chalk_capture settled.jsonl.
p = cal_p (and model_p as a sub-row). Game-clustered bootstrap B=2000 seed 20261207. Exploratory, TOO SHORT."""
import json,gzip,glob,collections,random,datetime as dt
random.seed(20261207)
def ts(s): return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
snaps=collections.defaultdict(list)
for f in sorted(glob.glob('research/strategy_lab/chalk_capture/data/snap_2026-12-*.jsonl.gz')):
    for l in gzip.open(f,'rt'):
        d=json.loads(l)
        if d.get('ask') is None: continue
        snaps[(d['ticker'],d['side'])].append((ts(d['fetch_ts']),float(d['ask'])))
res={}
for l in open('research/strategy_lab/chalk_capture/data/settled.jsonl'):
    d=json.loads(l)
    if d.get('result') in ('yes','no'): res[d['ticker']]=d['result']
legs={}
for r in sorted(glob.glob('research/live_snipe/dec0*/placed_*.json')):
    try: j=json.load(open(r))
    except Exception: continue
    for L in (j.get('legs') if isinstance(j,dict) else j) or []:
        k=(L.get('ticker'),(L.get('side') or '').lower())
        if k in legs or k not in snaps or not L.get('tip'): continue
        try: tip=ts(L['tip'])
        except Exception: continue
        s=sorted(x for x in snaps[k] if x[0]<tip)
        if len(s)<2 or (s[-1][0]-s[0][0]).total_seconds()<3*3600: continue
        if k[0] not in res: continue
        cp=L.get('cal_p') if L.get('cal_p') is not None else L.get('cal_use')
        if cp is None: continue
        legs[k]=dict(game=L.get('game') or L.get('ev'),sport=L.get('sport'),a0=s[0][1],a1=s[-1][1],
                     p=float(cp),pm=float(L['model_p']) if L.get('model_p') is not None else None,
                     y=1.0 if res[k[0]]==k[1] else 0.0,date=s[0][0].date().isoformat())
def slope(rows,yk,pk):
    xs=[r[pk]-r['a0'] for r in rows]; 
    ys=[(r['a1']-r['a0']) if yk=='d' else (r['y']-r['a0']) for r in rows]
    n=len(xs); mx=sum(xs)/n; my=sum(ys)/n
    sxx=sum((x-mx)**2 for x in xs)
    return None if sxx<=1e-12 else sum((x-mx)*(y-my) for x,y in zip(xs,ys))/sxx
def boot(rows,yk,pk,B=2000):
    g=collections.defaultdict(list)
    for r in rows: g[r['game']].append(r)
    keys=list(g); out=[]
    for _ in range(B):
        rr=[x for k in random.choices(keys,k=len(keys)) for x in g[k]]
        b=slope(rr,yk,pk)
        if b is not None: out.append(b)
    out.sort(); return (round(out[int(.05*len(out))],4),round(out[int(.95*len(out))],4)) if out else None
def row(name,rows,pk='p'):
    rows=[r for r in rows if r[pk] is not None]
    if len(rows)<20: return {'slice':name,'n':len(rows),'note':'n<20'}
    b=slope(rows,'d',pk); gm=slope(rows,'y',pk)
    return {'slice':name,'n_legs':len(rows),'n_games':len({r['game'] for r in rows}),'days':sorted({r['date'] for r in rows}),
            'mean_p_minus_a0':round(sum(r[pk]-r['a0'] for r in rows)/len(rows),4),
            'mean_drift':round(sum(r['a1']-r['a0'] for r in rows)/len(rows),4),
            'hit':round(sum(r['y'] for r in rows)/len(rows),4),'mean_a0':round(sum(r['a0'] for r in rows)/len(rows),4),
            'beta':None if b is None else round(b,4),'beta_ci90':boot(rows,'d',pk),
            'gamma':None if gm is None else round(gm,4),'gamma_ci90':boot(rows,'y',pk)}
L=list(legs.values())
out=[row('ALL cal_p',L),row('ALL model_p',L,'pm')]
for sp in sorted({r['sport'] for r in L}): out.append(row(f'{sp} cal_p',[r for r in L if r['sport']==sp]))
json.dump(out,open('research/strategy_lab/exp201_scout205_results.json','w'),indent=1)
for o in out: print(json.dumps(o))
# Placebo (added same run, before verdict): p replaced by the slice-mean early ask (no model info).
# A positive placebo beta means drift-toward-p is partly mean reversion of a noisy early ask.
for name,rows in [('ALL',L)]+[(sp,[r for r in L if r['sport']==sp]) for sp in sorted({r['sport'] for r in L})]:
    m=sum(r['a0'] for r in rows)/len(rows)
    rr=[dict(r,pl=m) for r in rows]
    o=row(f'{name} PLACEBO const',rr,'pl'); out.append(o); print(json.dumps({k:o.get(k) for k in ('slice','n_legs','beta','beta_ci90','gamma','gamma_ci90')}))
json.dump(out,open('research/strategy_lab/exp201_scout205_results.json','w'),indent=1)
