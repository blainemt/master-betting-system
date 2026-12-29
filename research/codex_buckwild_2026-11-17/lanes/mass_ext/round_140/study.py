#!/usr/bin/env python3
"""R140 predeclared paper diagnostic. Never opens the forward holdout."""
import collections, csv, datetime as dt, glob, gzip, hashlib, json, math
from pathlib import Path
import numpy as np
from scipy import stats
H=Path(__file__).resolve().parent
ROOT=H.parents[4]
SRC=ROOT/'data/paper_trial_2026-11-06_to_2026-12-05/days'

def date(x):
 d=dt.datetime.fromisoformat(str(x).replace('Z','+00:00'))
 if d.tzinfo is None: raise ValueError('naive_time')
 return d

def load():
 rows=[]; excludes=collections.Counter(); files=[]
 for day in sorted(SRC.glob('2026-11-*')):
  if not '2026-11-06'<=day.name<='2026-11-28':continue
  cf=day/'candidates.json.gz'; gf=sorted(day.glob('leg_grades_*.json.gz'))
  if not cf.exists() or not gf:excludes['missing_day_file']+=1;continue
  cr=cf.read_bytes();gr=gf[-1].read_bytes();c=json.loads(gzip.decompress(cr));grades=json.loads(gzip.decompress(gr))
  files.append({'day':day.name,'candidate':cf.name,'candidate_sha256':hashlib.sha256(cr).hexdigest(),'grades':gf[-1].name,'grades_sha256':hashlib.sha256(gr).hexdigest()})
  by=collections.defaultdict(list);gg=collections.defaultdict(list)
  for r in c['candidates_included']:
   if r.get('league')=='nba' and str(r.get('market','')).startswith('PROP:'):by[(r.get('ticker'),str(r.get('side','')).lower())].append(r)
  for g in grades:gg[(g.get('ticker'),str(g.get('side','')).lower())].append(g)
  tickers=sorted({k[0] for k in by if k[0]})
  for ticker in tickers:
   try:
    a=by[(ticker,'yes')];b=by[(ticker,'no')];z=gg[(ticker,'yes')]
    if len(a)!=1 or len(b)!=1:raise ValueError('missing_or_duplicate_both_sides')
    if len(z)!=1 or z[0].get('grade') not in ('win','loss'):raise ValueError('missing_duplicate_or_nonbinary_grade')
    a=a[0];b=b[0];z=z[0]
    event=a.get('event_id') or a.get('game');event_b=b.get('event_id') or b.get('game')
    if not event or event!=event_b:raise ValueError('invalid_game')
    sa=date(a['start_pt']);sb=date(b['start_pt']);fr=date(c['frozen_at_pt']);fa=date(a['source_fetched_at']);fb=date(b['source_fetched_at'])
    if sa!=sb or not(fr<sa and fa<sa and fb<sa) or abs((fa-fb).total_seconds())>300:raise ValueError('clock_or_start')
    av=float(a['ask']);bv=float(b['ask']);p=float(a['model_p'])
    if not all(math.isfinite(x) for x in (av,bv,p)) or not(0<av<1 and 0<bv<1 and 0<p<1 and 1<=av+bv<=1.50):raise ValueError('probability_or_quote')
    w=av+bv-1;m=(av+1-bv)/2;f=m+(0.25 if w>=.04 else .75)*(p-m)
    if not 0<f<1:raise ValueError('invalid_forecast')
    rows.append(dict(day=day.name,game=day.name+':'+str(event),ticker=ticker,market=a['market'],a=av,b=bv,p=p,f=f,y=int(z['grade']=='win'),w=w))
   except (ValueError,TypeError,KeyError) as e:excludes[str(e) if isinstance(e,ValueError) else type(e).__name__]+=1
 return rows,dict(excludes),files

def ci(x,group,seed):
 if len(x)==0:return None
 _, inv=np.unique(group,return_inverse=True); G=int(inv.max())+1
 if G<2:return None
 s=np.bincount(inv,weights=x);n=np.bincount(inv);rng=np.random.default_rng(seed); out=[]
 for _ in range(2000):
  ix=rng.integers(0,G,G);out.append(s[ix].sum()/n[ix].sum())
 return [float(t) for t in np.quantile(out,[.025,.975])]

def test(x,group):
 if len(x)==0:return {'n':0,'games':0,'effect':None,'p':None,'ci95_game':None}
 mu=float(np.mean(x));_,inv=np.unique(group,return_inverse=True);G=int(inv.max())+1
 if G<2:return {'n':len(x),'games':G,'effect':mu,'p':1.,'ci95_game':None}
 u=np.bincount(inv,weights=x-mu);se=float(np.sqrt(G/(G-1)*np.sum(u*u))/len(x));p=float(2*stats.t.sf(abs(mu/se),G-1)) if se>0 else 1.
 return {'n':len(x),'games':G,'effect':mu,'p':p,'se_game':se,'ci95_game':ci(x,group,140)}

def fee(a):return .07*a*(1-a)
def econ(rows,slip=0,rounded=False):
 v=[];g=[]; costs=[];hits=[];fs=[];prices=[];side=collections.Counter();ex=0
 for r in rows:
  ye=r['f']-r['a']-fee(r['a']);ne=1-r['f']-r['b']-fee(r['b'])
  if max(ye,ne)<=0:continue
  yes=ye>=ne; a=(r['a'] if yes else r['b'])+slip
  if a>.99:ex+=1;continue
  y=r['y'] if yes else 1-r['y'];p=r['f'] if yes else 1-r['f'];ff=fee(a)
  if rounded:ff=math.ceil(round(100*ff,10))/100
  v.append(y-a-ff);costs.append(a+ff);g.append(r['game']);hits.append(y);fs.append(p);prices.append(a);side['yes' if yes else 'no']+=1
 if not v:return {'n':0,'stress_excluded':ex}
 v=np.array(v);costs=np.array(costs);_,inv=np.unique(g,return_inverse=True);G=int(inv.max())+1;S=np.bincount(inv,weights=v);C=np.bincount(inv,weights=costs);rng=np.random.default_rng(140);bs=[]
 if G>=2:
  for _ in range(2000):
   ix=rng.integers(0,G,G);bs.append(S[ix].sum()/C[ix].sum())
 return {'n':len(v),'games':G,'side_counts':dict(side),'hits':sum(hits),'hit_rate':float(np.mean(hits)),'mean_forecast':float(np.mean(fs)),'mean_ask':float(np.mean(prices)),'roi':float(v.sum()/costs.sum()),'roi_ci95_game':[float(t) for t in np.quantile(bs,[.025,.975])] if bs else None,'stress_excluded':ex}

def evaluate(rows):
 if not rows:return {'n':0,'comparisons':{},'economics':{'n':0}}
 y=np.array([r['y'] for r in rows]);p=np.array([r['p'] for r in rows]);f=np.array([r['f'] for r in rows]);a=np.array([r['a'] for r in rows]);g=np.array([r['game'] for r in rows]);days=np.array([r['day'] for r in rows]);loss=lambda x:-(y*np.log(x)+(1-y)*np.log1p(-x));d1=loss(a)-loss(f);d2=loss(p)-loss(f)
 r={'n':len(rows),'games':len(set(g)),'days':len(set(days)),'wins':int(y.sum()),'mean_y':float(y.mean()),'mean_ask':float(a.mean()),'mean_model':float(p.mean()),'mean_forecast':float(f.mean()),'ll_ask':float(loss(a).mean()),'ll_model':float(loss(p).mean()),'ll_forecast':float(loss(f).mean()),'brier_ask':float(np.mean((a-y)**2)),'brier_model':float(np.mean((p-y)**2)),'brier_forecast':float(np.mean((f-y)**2)),'comparisons':{'ask_minus_forecast':test(d1,g),'model_minus_forecast':test(d2,g)},'economics':econ(rows),'stress_1c':econ(rows,.01),'rounded_fee':econ(rows,0,True)}
 if len(set(days))>=8:r['date_cluster_sensitivity']={'ask_minus_forecast':test(d1,days),'model_minus_forecast':test(d2,days)}
 return r

def fdr(ps,by=False):
 m=len(ps);order=np.argsort(ps);fac=sum(1/i for i in range(1,m+1)) if by else 1.;v=np.array([ps[j]*m/(i+1)*fac for i,j in enumerate(order)]);v=np.minimum.accumulate(v[::-1])[::-1];out=np.ones(m)
 for i,j in enumerate(order):out[j]=min(1.,v[i])
 return out.tolist()

def main():
 rows,ex,files=load();out={'prereg_commit':'c62611c4a','rows':len(rows),'exclusions':ex,'files':files,'discovery':evaluate([r for r in rows if r['day']<='2026-11-19']),'validation':evaluate([r for r in rows if r['day']>='2026-11-20'])}
 comp=out['discovery'].get('comparisons',{});names=['ask_minus_forecast','model_minus_forecast'];ps=[comp.get(k,{}).get('p') for k in names];actual=sum(p is not None for p in ps);ps=[1 if p is None else p for p in ps];out['multiplicity']={'planned_slots':2,'executed_tests':actual,'names':names,'bh_q':fdr(ps),'by_q':fdr(ps,True),'policy':'p=1 for unavailable planned slots; q is uninformative when no tests executed'}
 with gzip.open(H/'slice.csv.gz','wt',newline='') as f:
  writer=csv.DictWriter(f,fieldnames=['day','game','ticker','market','a','b','p','f','y','w']);writer.writeheader();writer.writerows(rows)
 with (H/'results.json').open('x') as f:json.dump(out,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
 print(json.dumps({k:v for k,v in out.items() if k!='files'},indent=2))
if __name__=='__main__':main()
