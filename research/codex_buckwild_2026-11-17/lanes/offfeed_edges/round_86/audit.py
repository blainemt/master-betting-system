"""Read-only audit of frozen W1a/W1c, using prior public settlement receipts."""
import collections, datetime as dt, json, math, sqlite3
from pathlib import Path
import numpy as np
P=Path(__file__).resolve().parent
receipt=json.loads((P.parent/'round_80/settlement_receipts.json').read_text())
START='2026-11-25T08:00:00Z'; END=receipt['cohort_cutoff']
con=sqlite3.connect('file:/workspace/master-betting/research/offfeed_edges/data/offfeed.db?mode=ro',uri=True,timeout=20)
con.row_factory=sqlite3.Row; con.execute('pragma query_only=ON')
def ts(v): return dt.datetime.fromisoformat(v.replace('Z','+00:00'))
def adjust(p):
 m=len(p); h=sum(1/i for i in range(1,m+1)); order=sorted(range(m),key=lambda i:p[i]); bh=[0]*m; by=[0]*m; a=b=1.
 for rank in range(m,0,-1):
  i=order[rank-1]; a=min(a,p[i]*m/rank);b=min(b,p[i]*m*h/rank);bh[i]=a;by[i]=b
 return bh,by
rows=[dict(x) for x in con.execute("select p.*,g.sport,g.kickoff_utc,g.away,g.home from paper p left join games g using(game_id) where p.hyp in ('W1a','W1c') and p.created_utc>=? and p.created_utc<=?",(START,END))]
R=receipt['settlements']; groups=collections.defaultdict(list); audits=collections.Counter(); details=[]
for r in rows:
 stat={}; m=R.get(r['ticker']); d=json.loads(r['detail'] or '{}')
 try: stat['pregame']=ts(r['created_utc'])<ts(r['kickoff_utc'])
 except (ValueError,TypeError,AttributeError):stat['pregame']=False
 try: stat['forecast_before_decision']=ts(d['wind_cap'])<=ts(r['created_utc'])
 except (KeyError,ValueError,TypeError,AttributeError):stat['forecast_before_decision']=None
 try: stat['capture_before_decision']=ts(d['ladder_cap'])<=ts(r['created_utc']); age=(ts(r['created_utc'])-ts(d['ladder_cap'])).total_seconds()/60
 except (KeyError,ValueError,TypeError,AttributeError):stat['capture_before_decision']=None; age=None
 q=con.execute('select * from kalshi_ladder where ticker=? and event_ticker=? and captured_utc=?',(r['ticker'],r['event_ticker'],d.get('ladder_cap'))).fetchall()
 stat['unique_exact_saved_capture']=len(q)==1
 q=dict(q[0]) if len(q)==1 else None
 key='no_ask' if r['side']=='no' else 'yes_ask'
 stat['same_side_price']=bool(q and q[key] is not None and abs(q[key]-r['price'])<1e-9)
 stat['listed_open']=bool(q and q['status'] in ('active','open'))
 stat['within_45m']=bool(age is not None and 0<=age<=45)
 stat['direct_side_size_positive']=None if r['side']=='no' else bool(q and q['yes_ask_size'] is not None and q['yes_ask_size']>0)
 stat['opposite_yes_bid_size_positive']=bool(q and q['yes_bid_size'] is not None and q['yes_bid_size']>0) if r['side']=='no' else None
 stat['ticker_receipt_event_match']=bool(m and m.get('ticker')==r['ticker'] and m.get('event_ticker')==r['event_ticker'])
 stat['binary_final']=bool(m and m.get('status') in ('settled','finalized') and m.get('result') in ('yes','no'))
 stat['independent_game_identity']=None # exact event string is not independent game-to-event verification
 for k,v in stat.items(): audits[f'{r["hyp"]}.{k}.{str(v).lower()}']+=1
 ok=stat['pregame'] and stat['ticker_receipt_event_match'] and stat['binary_final'] and r['side'] in ('yes','no') and 0<r['price']<1
 if ok:
  y=int(m['result']==r['side']); groups[(r['sport'],r['hyp'])].append((r,y));
 details.append({'id':r['id'],'sport':r['sport'],'flags':stat,'age_min':age,'settled_match':bool(ok)})
fee=lambda p:.07*p*(1-p)
rng=np.random.default_rng(8601); result=[]
for sport,hyp in [('nfl','W1a'),('nfl','W1c'),('ncaaf','W1a'),('ncaaf','W1c')]:
 vals=groups[(sport,hyp)]; group=collections.defaultdict(list)
 for r,y in vals:group[r['game_id']].append((r,y))
 o={'sport':sport,'hyp':hyp,'cohort_rows':sum(x['sport']==sport and x['hyp']==hyp for x in rows),'matched':len(vals),'games':len(group),'wins':sum(y for _,y in vals),'p_two_sided':1.0}
 if vals:
  n=sum(y-r['price']-fee(r['price']) for r,y in vals); cost=sum(r['price']+fee(r['price']) for r,y in vals)
  s=[(r,y) for r,y in vals if r['price']+.01<=1]; sp=sum(r['price']+.01+fee(r['price']+.01) for r,y in s)
  o.update(hit_rate=sum(y for r,y in vals)/len(vals),mean_saved_ask=sum(r['price'] for r,y in vals)/len(vals),roi=n/cost,stress_roi=sum(y-(r['price']+.01)-fee(r['price']+.01) for r,y in s)/sp if sp else None,stress_excluded=len(vals)-len(s),ask_logloss=sum(-math.log(r['price'] if y else 1-r['price']) for r,y in vals)/len(vals))
  if len(group)>=2:
   a=np.array([[sum(y-r['price']-fee(r['price']) for r,y in g),sum(r['price']+fee(r['price']) for r,y in g)] for g in group.values()]); n_games=len(a); z=rng.multinomial(n_games,[1/n_games]*n_games,size=10000)@a; rr=z[:,0]/z[:,1]
   o['roi_ci95']=np.quantile(rr,[.025,.975]).tolist();o['p_two_sided']=min(1,2*min((int((rr<=0).sum())+1)/10001,(int((rr>=0).sum())+1)/10001))
 result.append(o)
bh,by=adjust([x['p_two_sided'] for x in result])
for x,b,c in zip(result,bh,by):x['q_bh']=b;x['q_by']=c
out={'start':START,'cutoff':END,'source_receipts_observed_utc':receipt['observed_utc'],'rows':len(rows),'audits':dict(sorted(audits.items())),'cells':result,'details':details,'independent_identity_authenticated':0,'note':'Size on NO is not directly stored; yes-bid size is an unverified proxy. Receipt has no settlement value or rules.'}
(P/'audit_results.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({k:v for k,v in out.items() if k!='details'},indent=2))
