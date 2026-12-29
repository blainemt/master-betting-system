import collections, hashlib, json, sys, time
from pathlib import Path
import numpy as np, requests
R=Path(__file__).resolve().parents[2]; O=Path(__file__).resolve().parent; sys.path.insert(0,str(R))
from engine.alt_ladder import cal_prob
P=json.loads((R/'data/engine/alt_ladder_v1.json').read_text()); fs=sorted((R/'data/real_bets').glob('dec01*receipt.json')); rows={}
for f in fs:
 for r in json.loads(f.read_text())['legs']:rows.setdefault((r['ticker'],r['side']),r)
tickers=sorted({r['ticker'] for r in rows.values()}); found={}; errors=[]
s=requests.Session()
for i in range(0,len(tickers),25):
 try:
  q=s.get('https://api.elections.kalshi.com/trade-api/v2/markets',params={'tickers':','.join(tickers[i:i+25]),'limit':1000},timeout=20);q.raise_for_status()
  for m in q.json().get('markets',[]):found[m['ticker']]={k:m.get(k) for k in ('ticker','status','result','settlement_ts')}
 except Exception as e:errors.append(type(e).__name__)
 time.sleep(.25)
rng=np.random.default_rng(20261202);graded=[];cnt=collections.Counter()
for r in rows.values():
 m=found.get(r['ticker'],{});result=m.get('result');
 if m.get('status') not in ('settled','finalized') or result not in ('yes','no'):cnt['missing_pending_nonbinary']+=1;continue
 p,a=r['model_p'],r['live_ask'];y=int(result==r['side']);sport='nhl' if r['ticker'].startswith('KXNHL') else 'nba';q=cal_prob(p,a,sport,'PROP:'+r['market'],P)
 graded.append(dict(ticker=r['ticker'],game=r['game'],market=r['market'],sport=sport,stored_cal=r.get('cal_p'),ask=a,model_p=p,production=q,y=y,settlement_ts=m.get('settlement_ts')))
res={}
for market in sorted({r['market'] for r in graded}):
 a=[r for r in graded if r['market']==market];groups=sorted({r['game'] for r in a});z=[]
 for g in groups:
  v=[r for r in a if r['game']==g];y=np.array([r['y'] for r in v]);p=np.array([r['production'] for r in v]);ask=np.array([r['ask'] for r in v]);pc=np.clip(p,.001,.999);ac=np.clip(ask,.001,.999)
  z.append([len(v),sum((p-y)**2-(ask-y)**2),sum(-y*np.log(pc/ac)-(1-y)*np.log((1-pc)/(1-ac)))])
 z=np.array(z);t=z.sum(axis=0);ci=None
 if len(z)>1:
  b=z[rng.integers(0,len(z),(10000,len(z)))].sum(1);ci=np.quantile(b[:,1:]/b[:,0,None],[.025,.975],axis=0).T.tolist()
 res[market]={'n':int(t[0]),'games':len(groups),'brier':t[1]/t[0],'ll':t[2]/t[0],'game_ci95':ci}
out={'source_hashes':{str(f.relative_to(R)):hashlib.sha256(f.read_bytes()).hexdigest() for f in fs},'unique_sides':len(rows),'returned':len(found),'eligible':len(graded),'counts':dict(cnt),'errors':errors,'segments':res,'graded':graded,'market_receipts':found,'note':'Distinct ticket sides, overlapping tickets deduplicated. Current production mapping replayed, not issued on tickets. Combination fills are not individual leg fills.'};(O/'ticket_results.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({k:v for k,v in out.items() if k not in ('graded','market_receipts')},indent=2))
