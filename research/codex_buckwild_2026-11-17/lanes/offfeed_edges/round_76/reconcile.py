"""Reconcile round 53 frozen cohort using public settlement; no orders, DB read-only."""
import collections, concurrent.futures, datetime as dt, json, math, sqlite3, time, urllib.parse, urllib.request
from pathlib import Path
import numpy as np
P=Path(__file__).resolve().parent
OLD=P.parent/'round_73/settlement_receipts.json'
START='2026-11-25T08:00:00Z'; END='2026-11-29T09:39:00Z'
H=['W1a','W1c','W1b','W1e','W1e2','W1a2','W1m','S1L','S1P','S1eL','S1eP','N1b']
c=sqlite3.connect('file:/workspace/master-betting/research/offfeed_edges/data/offfeed.db?mode=ro',uri=True,timeout=20);c.row_factory=sqlite3.Row;c.execute('pragma query_only=on')
rows=[dict(r) for r in c.execute('select p.*, g.sport, g.kickoff_utc from paper p left join games g using(game_id) where p.created_utc>=? and p.created_utc<=? and p.hyp in ('+','.join('?'*len(H))+')',(START,END,*H))]
follow=c.execute("select count(*) from n1_follow f join paper p on p.id=f.paper_id where p.hyp='N1b' and p.created_utc>=? and p.created_utc<=? and f.mid_30 is not null and f.mid_30_utc is not null",(START,END)).fetchone()[0]
def ts(s): return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
cut=dt.datetime.now(dt.timezone.utc)
planned=set()
for r in rows:
 try:
  if r['ticker'] and ts(r['created_utc'])<ts(r['kickoff_utc'])<=cut:planned.add(r['ticker'])
 except (ValueError,TypeError,AttributeError):pass
old=json.loads(OLD.read_text())['settlements']
receipts={k:v for k,v in old.items() if k in planned and v.get('status') in ('settled','finalized')}
# Previously queried unresolved markets remain labeled unresolved; only new tickers queried.
priority={r['ticker']: (0 if r['hyp'].startswith('W1') else 1 if r['hyp'] in ('S1P','S1eP') else 2, r['ticker']) for r in rows if r['ticker']}
pending=sorted(planned-set(receipts), key=lambda t: priority.get(t,(3,t)))
def fetch(t):
 try:
  req=urllib.request.Request('https://api.elections.kalshi.com/trade-api/v2/markets/'+urllib.parse.quote(t,safe=''),headers={'User-Agent':'offfeed-paper-research/1.0'})
  with urllib.request.urlopen(req,timeout=8) as response:m=json.load(response)['market']
  return t,{k:m.get(k) for k in ('ticker','event_ticker','status','result')}
 except Exception as e:return t,{'error':type(e).__name__}
total_pending=len(pending)
pending=pending[:250]  # bounded refresh, including formerly unresolved receipts
start=time.monotonic()
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
 for i,(t,m) in enumerate(ex.map(fetch,pending)):
  receipts[t]=m
  if (i+1)%100==0: print(f'queried {i+1}/{len(pending)}, seconds {time.monotonic()-start:.0f}',flush=True)
(P/'settlement_receipts.json').write_text(json.dumps({'observed_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'cohort_cutoff':END,'game_start_cutoff':cut.isoformat(),'planned':len(planned),'not_requeried_receipts':len(planned)-total_pending,'queried':len(pending),'unqueried':total_pending-len(pending),'settlements':receipts},separators=(',',':'))+'\n')
fee=lambda p:.07*p*(1-p)
groups=collections.defaultdict(list)
for r in rows:groups[(r['hyp'],r['sport'])].append(r)
rng=np.random.default_rng(540054);out=[]
for (hyp,sport),rr in sorted(groups.items(),key=lambda z:str(z[0])):
 valid=[];excluded=collections.Counter()
 for r in rr:
  try:
   if not r['game_id'] or not r['ticker'] or not r['event_ticker'] or r['side'] not in ('yes','no'):raise ValueError('identity')
   if ts(r['created_utc'])>=ts(r['kickoff_utc']):raise ValueError('not_pregame')
   if ts(r['kickoff_utc'])>cut:raise ValueError('future_at_cutoff')
   if r['price'] is None or not 0<r['price']<1:raise ValueError('invalid_price')
   m=receipts.get(r['ticker'])
   if m is None:raise ValueError('not_queried')
   if 'error' in m:raise ValueError('request_error')
   if m.get('ticker')!=r['ticker'] or m.get('event_ticker')!=r['event_ticker']:raise ValueError('identity_mismatch')
   if m.get('status') not in ('settled','finalized'):raise ValueError('not_final')
   if m.get('result') not in ('yes','no'):raise ValueError('final_nonbinary')
   if r['result'] in ('yes','no') and r['result']!=m['result']:raise ValueError('ledger_result_disagrees')
   valid.append((r,int(r['side']==m['result'])))
  except (ValueError,TypeError,AttributeError) as e:excluded[str(e)]+=1
 games=collections.defaultdict(list)
 for r,y in valid:games[r['game_id']].append((r,y))
 z={'hyp':hyp,'sport':sport,'entries':len(rr),'matched':len(valid),'games':len(games),'wins':sum(y for r,y in valid),'excluded':dict(excluded)}
 if valid and hyp not in ('S1L','S1eL'):
  net=lambda r,y:y-r['price']-fee(r['price'])
  z['roi']=sum(net(r,y) for r,y in valid)/sum(r['price'] for r,y in valid)
  ss=[(r,y) for r,y in valid if r['price']+.01<1];z['stress_excluded']=len(valid)-len(ss)
  z['stress_roi']=sum(y-(r['price']+.01)-fee(r['price']+.01) for r,y in ss)/sum(r['price']+.01 for r,y in ss) if ss else None
  if len(games)>=2:
   a=np.array([[sum(net(r,y) for r,y in v),sum(r['price'] for r,y in v)] for v in games.values()]);k=len(a);b=rng.multinomial(k,[1/k]*k,size=10000)@a
   z['roi_ci95']=np.quantile(b[:,0]/b[:,1],[.025,.975]).tolist()
 if hyp in ('S1L','S1eL','W1m'):
  v=[(r,y) for r,y in valid if r['model_p'] is not None and r['mid_p'] is not None and 0<r['model_p']<1 and 0<r['mid_p']<1]
  if v:
   ll=lambda p,y:-math.log(p if y else 1-p)
   z['prob_n']=len(v);z['model_mean']=sum(r['model_p'] for r,y in v)/len(v);z['market_mean']=sum(r['mid_p'] for r,y in v)/len(v);z['prob_hit']=sum(y for r,y in v)/len(v)
   z['model_logloss']=sum(ll(r['model_p'],y) for r,y in v)/len(v);z['market_logloss']=sum(ll(r['mid_p'],y) for r,y in v)/len(v)
   gg=collections.defaultdict(list)
   for r,y in v:gg[r['game_id']].append((r,y))
   if len(gg)>=2:
    a=np.array([[sum(ll(r['model_p'],y)-ll(r['mid_p'],y) for r,y in v),len(v)] for v in gg.values()]);k=len(a);b=rng.multinomial(k,[1/k]*k,size=10000)@a;z['ll_diff_ci95']=np.quantile(b[:,0]/b[:,1],[.025,.975]).tolist()
 out.append(z)
result={'cohort_start':START,'cohort_end':END,'game_start_cutoff':cut.isoformat(),'planned_tickers':len(planned),'not_requeried_receipts':len(planned)-total_pending,'queried':len(pending),'unqueried':total_pending-len(pending),'followups':follow,'inferential_tests_run':0,'planned_tests':5,'groups':out}
(P/'reconciliation.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
