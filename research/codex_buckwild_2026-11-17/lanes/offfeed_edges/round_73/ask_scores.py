"""Descriptive proper scores for eligible paper entries; no inferential test."""
import collections,datetime as dt,json,math,sqlite3
from pathlib import Path
import numpy as np
P=Path(__file__).resolve().parent
start='2026-11-25T08:00:00Z';end='2026-11-29T01:24:00Z'
def ts(s):return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
c=sqlite3.connect('file:/workspace/master-betting/research/offfeed_edges/data/offfeed.db?mode=ro',uri=True,timeout=20);c.row_factory=sqlite3.Row;c.execute('pragma query_only=on')
rows=c.execute("select p.*,g.sport,g.kickoff_utc from paper p left join games g using(game_id) where p.created_utc>=? and p.created_utc<=? and p.hyp in ('W1m','S1P')",(start,end)).fetchall()
saved=json.loads((P/'settlement_receipts.json').read_text());receipts=saved['settlements'];cut=dt.datetime.fromisoformat(saved['game_start_cutoff']);groups=collections.defaultdict(list);excluded=collections.Counter()
for r in rows:
 try:
  if not r['game_id'] or not r['ticker'] or not r['event_ticker'] or r['side'] not in ('yes','no'):raise ValueError('identity')
  if ts(r['created_utc'])>=ts(r['kickoff_utc']) or ts(r['kickoff_utc'])>cut:raise ValueError('time')
  if r['price'] is None or not 0<r['price']<1 or r['model_p'] is None or not 0<r['model_p']<1:raise ValueError('probability')
  m=receipts.get(r['ticker'])
  if not m or 'error' in m:raise ValueError('missing')
  if m.get('ticker')!=r['ticker'] or m.get('event_ticker')!=r['event_ticker']:raise ValueError('identity')
  if m.get('status') not in ('settled','finalized') or m.get('result') not in ('yes','no'):raise ValueError('not_final')
  if r['result'] in ('yes','no') and r['result']!=m['result']:raise ValueError('conflict')
  groups[(r['hyp'],r['sport'])].append((r['game_id'],r['price'],r['model_p'],int(r['side']==m['result'])))
 except (ValueError,TypeError,AttributeError) as e:excluded[str(e)]+=1
out={};rng=np.random.default_rng(700071)
for (hyp,sport),records in sorted(groups.items()):
 a=np.array([[p,m,y] for _,p,m,y in records]);p,m,y=a.T
 ll=lambda q:-(y*np.log(q)+(1-y)*np.log(1-q))
 by=collections.defaultdict(list)
 for game,pa,pm,win in records:by[game].append((pa,pm,win))
 z={'n':len(a),'games':len(by),'hit':float(y.mean()),'ask_mean':float(p.mean()),'model_mean':float(m.mean()),'ask_logloss':float(ll(p).mean()),'model_logloss':float(ll(m).mean()),'ask_brier':float(((p-y)**2).mean()),'model_brier':float(((m-y)**2).mean())}
 if len(by)>=2:
  q=[]
  for v in by.values():
   ar=np.array(v);pa,pm,yy=ar.T;d=-(yy*np.log(pm)+(1-yy)*np.log(1-pm))+yy*np.log(pa)+(1-yy)*np.log(1-pa);q.append([d.sum(),len(v)])
  q=np.array(q);n=len(q);draw=rng.multinomial(n,[1/n]*n,size=10000)@q;z['model_minus_ask_ll_ci95']=np.quantile(draw[:,0]/draw[:,1],[.025,.975]).tolist()
 out[f'{hyp}|{sport}']=z
res={'groups':out,'row_exclusions':dict(excluded),'inferential_tests':0,'note':'Paper ask is not verified execution; model may use market mid as input. No independent promotion.'}
(P/'ask_scores.json').write_text(json.dumps(res,indent=2)+'\n');print(json.dumps(res,indent=2))
