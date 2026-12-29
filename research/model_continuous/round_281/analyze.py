#!/usr/bin/env python3
import collections, datetime, hashlib, json, math, gzip
from pathlib import Path
import numpy as np
from scipy.optimize import minimize_scalar
D=Path('research/model_continuous/round_281')
S=D
def digest(p): return hashlib.sha256(gzip.decompress(p.read_bytes())).hexdigest()
def dt(s): return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
def read(p):
    with gzip.open(p,'rt') as f: return [json.loads(x) for x in f if x.strip()]
fpath=S/'forecasts.jsonl.gz'; gpath=S/'grades.jsonl.gz'
f=read(fpath); g=read(gpath); fc=collections.Counter(x.get('ticker') for x in f); gc=collections.Counter(x.get('ticker') for x in g)
fd={x.get('ticker'):x for x in f if fc[x.get('ticker')]==1}; gd={x.get('ticker'):x for x in g if gc[x.get('ticker')]==1}
counts=collections.Counter(); rows=[]
for t in sorted(set(fc)|set(gc)):
    if fc[t]!=1 or gc[t]!=1:
        counts['ambiguous_or_missing_ticker']+=1; continue
    x,z=fd[t],gd[t]
    if z.get('result') not in ('yes','no'):
        counts['nonbinary']+=1; continue
    try:
        if dt(x['issued_at'])>=dt(x['start_utc']): counts['issued_not_prestart']+=1;continue
        if x['event_id']!=z['event_id']: counts['event_mismatch']+=1; continue
        date=datetime.date.fromisoformat(x['game_date_pt']); assert x['event_id']
        assert z['native_market']['status']=='finalized'
        assert dt(z['graded_at'])>dt(x['start_utc']) and dt(z['native_market']['settlement_ts'])>dt(x['start_utc'])
        qr=max((r.get('received','') for r in x.get('source_pages',[])),default=''); assert qr and dt(qr)<=dt(x['issued_at'])
    except (KeyError,ValueError,TypeError,AssertionError): counts['invalid_identity_or_time']+=1;continue
    for side in ('yes','no'):
        try:
            p=float(x[side+'_model_p']);a=float(x[side+'_ask']);assert math.isfinite(p) and math.isfinite(a) and 0<=p<=1 and 0<=a<=1
        except (KeyError,ValueError,TypeError,AssertionError): counts['invalid_side']+=1;continue
        rows.append({'ticker':t,'game':x['event_id'],'date':str(date),'series':x['series'],'side':side,'p':p,'ask':a,'y':int(z['result']==side),'issued_at':x['issued_at'],'start_utc':x['start_utc'],'graded_at':z.get('graded_at'),'settlement_ts':z.get('native_market',{}).get('settlement_ts'),'status':z.get('native_market',{}).get('status'),'quote_received':max((r.get('received','') for r in x.get('source_pages',[])),default='')})
prior=json.loads(gzip.decompress(Path('research/model_continuous/round_280/cohort.json.gz').read_bytes()))
prior_by_key={(r['ticker'],r['side']):r for r in prior}
assert len(prior_by_key)==len(prior)
shared_fields=('ticker','game','date','series','side','p','ask','y','issued_at','start_utc','graded_at','settlement_ts','status','quote_received')
current={(r['ticker'],r['side']):r for r in rows}
changed=[k for k in current.keys() & prior_by_key.keys() if any(current[k][v]!=prior_by_key[k][v] for v in shared_fields)]
missing=[k for k in prior_by_key if k not in current]
assert not changed, ('changed prior rows',changed[:10])
assert not missing, ('missing prior rows', missing[:10])
new_rows=[r for r in rows if (r['ticker'],r['side']) not in prior_by_key]
train=[x for x in rows if x['date']<='2026-11-27'];test=[x for x in rows if x['date']>='2026-11-28']
new_test=[x for x in new_rows if x['date']>='2026-11-28']
def stats(a):
 return {'n':len(a),'games':len({x['game'] for x in a}),'dates':len({x['date'] for x in a}),'date_values':sorted({x['date'] for x in a}),'hits':sum(x['y'] for x in a),'mean_p':float(np.mean([x['p'] for x in a])) if a else None,'hit_rate':float(np.mean([x['y'] for x in a])) if a else None,'mean_ask':float(np.mean([x['ask'] for x in a])) if a else None}
def ll(p,y):
 p=np.clip(p,.001,.999);return -(y*np.log(p)+(1-y)*np.log1p(-p))
w=None
if len({r['game'] for r in train})>=30 and len({r['y'] for r in train})==2:
 p=np.array([x['p'] for x in train]);y=np.array([x['y'] for x in train]);opt=minimize_scalar(lambda v:float(np.mean(ll(.5+v*(p-.5),y))),bounds=(0,1),method='bounded',options={'xatol':1e-12}); candidates=[(float(opt.fun),float(opt.x)),(float(np.mean(ll(np.full(len(p),.5),y))),0.),(float(np.mean(ll(p,y))),1.)];w=min(candidates)[1]
for x in rows:x['cal']=None if w is None else .5+w*(x['p']-.5)
def score(a):
 if not a:return None
 y=np.array([x['y'] for x in a]); pred={'raw':np.array([x['p'] for x in a]),'ask':np.array([x['ask'] for x in a])}
 if w is not None:pred['cal']=np.array([x['cal'] for x in a])
 out={}
 losses={}
 for k,p in pred.items():
  b=(p-y)**2;l=ll(p,y);losses[k]=(b,l);out[k]={'brier':float(b.mean()),'ll':float(l.mean())}
 pairs=[('raw','ask')]+([('cal','raw'),('cal','ask')] if w is not None else [])
 for k,j in pairs:
  delta=np.stack([losses[k][0]-losses[j][0],losses[k][1]-losses[j][1]],axis=1)
  res={'brier':float(delta[:,0].mean()),'ll':float(delta[:,1].mean())}
  for cluster in ('game','date'):
   labels=sorted({x[cluster] for x in a});idx={k:i for i,k in enumerate(labels)}
   if len(labels)<2:res[cluster+'_ci']=None;continue
   sums=np.zeros((len(labels),2));sizes=np.zeros(len(labels))
   for i,x in enumerate(a): q=idx[x[cluster]];sums[q]+=delta[i];sizes[q]+=1
   rng=np.random.default_rng(192);boots=np.empty((10000,2))
   for batch in range(0,10000,500):
    pick=rng.integers(0,len(labels),size=(min(500,10000-batch),len(labels)))
    boots[batch:batch+len(pick)]=sums[pick].sum(axis=1)/sizes[pick].sum(axis=1)[:,None]
   res[cluster+'_ci']=np.quantile(boots,[.025,.975],axis=0).T.tolist()
  out[k+'_minus_'+j]=res
 return out
buckets=[('0–10%',0,.1),('10–30%',.1,.3),('30–50%',.3,.5),('50–70%',.5,.7),('70–80%',.7,.8),('80–90%',.8,.9),('90–95%',.9,.95),('95–100%',.95,1.000001),('70–90%',.7,.9)]
result={'source_sha256':{'forecasts':digest(fpath),'grades':digest(gpath)},'source_rows':{'forecasts':len(f),'grades':len(g)},'ticker_diagnostics':{'duplicate_forecast_tickers':sum(v>1 for v in fc.values()),'duplicate_grade_tickers':sum(v>1 for v in gc.values()),'forecast_only':len(set(fc)-set(gc)),'grade_only':len(set(gc)-set(fc))},'exclusions':dict(counts),'train':stats(train),'test':stats(test),'w':w,'scores':score(test),'buckets':{n:stats([x for x in test if lo<=x['p']<hi]) for n,lo,hi in buckets},'markets':{s:{'stats':stats(a),'scores':score(a)} for s in sorted({x['series'] for x in test}) if (a:=[x for x in test if x['series']==s])},'audit':{'nonfinal_status':sum(x['status']!='finalized' for x in rows),'grade_before_start':sum(bool(x['graded_at']) and dt(x['graded_at'])<=dt(x['start_utc']) for x in rows),'missing_grade_time':sum(not x['graded_at'] for x in rows),'settlement_at_or_before_start':sum(bool(x['settlement_ts']) and dt(x['settlement_ts'])<=dt(x['start_utc']) for x in rows),'missing_settlement_time':sum(not x['settlement_ts'] for x in rows),'missing_quote_receipt':sum(not x['quote_received'] for x in rows),'quote_after_issue':sum(bool(x['quote_received']) and dt(x['quote_received'])>dt(x['issued_at']) for x in rows)}}
result['comparison_to_round_280']={'prior_sides':len(prior),'retained':len(prior_by_key)-len(missing),'missing_prior':len(missing),'changed_prior':len(changed),'new_all':stats(new_rows),'new_test':stats(new_test),'new_test_scores':score(new_test),'new_test_buckets':{n:stats([x for x in new_test if lo<=x['p']<hi]) for n,lo,hi in buckets},'new_test_markets':{s:{'stats':stats(a),'scores':score(a)} for s in sorted({x['series'] for x in new_test}) if (a:=[x for x in new_test if x['series']==s])}}
with gzip.open(D/'cohort.json.gz','wt') as out: json.dump(rows,out,separators=(',',':'))
(D/'results.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
