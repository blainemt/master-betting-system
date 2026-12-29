"""Grade Dec 2 selected ticket sides and forward-tracker seed, read-only."""
import collections,hashlib,json,sys,time,gzip
from pathlib import Path
import numpy as np,requests
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent;sys.path.insert(0,str(R))
from engine.alt_ladder import cal_prob
from models.serve_cap import serve_p_or_none
P=json.loads((R/'data/engine/alt_ladder_v1.json').read_text());fs=sorted((R/'data/real_bets').glob('dec02*receipt.json'));rows={};inv=[]
for f in fs:
 d=json.loads(f.read_text());v=d.get('placed');v=v if isinstance(v,dict) else d;ls=v.get('legs',[]);inv.append({'file':str(f.relative_to(R)),'tag':v.get('tag'),'legs':len(ls)})
 for r in ls:
  if r.get('sport') not in ('nba','nhl'):continue # college has no cal_prob cell
  if not all(k in r for k in ('ticker','side','game','model_p','market')):continue
  # live_ask is stored for the selected side. ask_at_place in some NO receipts is the YES ask.
  a=r.get('live_ask',r.get('ask'))
  if not isinstance(a,(float,int)) or not 0<a<1:continue
  key=(r['ticker'],r['side']);rows.setdefault(key,{**r,'side_ask_used':a,'source':str(f.relative_to(R))})
seed=[json.loads(l) for l in (R/'research/forward_tracker/seed_2026-12-02.jsonl').open()];found={}
for line in (R/'research/forward_tracker/results.jsonl').open():
 z=json.loads(line);found[z['ticker']]={'status':z.get('status'),'result':z.get('result'),'settlement_ts':z.get('settled')}
cache=O/'cbb_prereg_receipts.json.gz'
if cache.exists():
 with gzip.open(cache,'rt') as f:found.update(json.load(f)['native_markets'])
alltickers=sorted({r['ticker'] for r in list(rows.values())+seed}-set(found));s=requests.Session();errors=[]
for i in range(0,len(alltickers),25):
 try:
  z=s.get('https://api.elections.kalshi.com/trade-api/v2/markets',params={'tickers':','.join(alltickers[i:i+25]),'limit':1000},timeout=20);z.raise_for_status()
  for m in z.json().get('markets',[]):found[m['ticker']]={k:m.get(k) for k in ('ticker','status','result','settlement_ts')}
 except Exception as e:errors.append([i,type(e).__name__])
 time.sleep(.2)
rng=np.random.default_rng(20261203)
def score(data):
 result={}
 for (sport,market),rs in sorted(data.items()):
  groups=sorted({r['game'] for r in rs});z=[]
  for g in groups:
   a=[r for r in rs if r['game']==g];y=np.array([r['y'] for r in a]);p=np.clip([r['production'] for r in a],.001,.999);ask=np.clip([r['ask'] for r in a],.001,.999);z.append([len(a),sum((p-y)**2-(ask-y)**2),sum(-y*np.log(p/ask)-(1-y)*np.log((1-p)/(1-ask)))])
  z=np.array(z);v=z.sum(0);ci=None
  if len(z)>1:
   b=z[rng.integers(0,len(z),(10000,len(z)))].sum(1);ci=np.quantile(b[:,1:]/b[:,0,None],[.025,.975],axis=0).T.tolist()
  result[sport+'|'+market]={'n':int(v[0]),'games':len(z),'brier':float(v[1]/v[0]),'ll':float(v[2]/v[0]),'game_ci95':ci}
 return result
outrows=[];skips=collections.Counter()
for r in rows.values():
 m=found.get(r['ticker'],{});result=m.get('result')
 if m.get('status') not in ('finalized','settled') or result not in ('yes','no'):skips['pending_or_unknown']+=1;continue
 try:p=serve_p_or_none(r['model_p']);q=cal_prob(p,r['side_ask_used'],r['sport'],'PROP:'+r['market'],P)
 except (ValueError,TypeError):skips['bad_p']+=1;continue
 if q is None:skips['missing_mapping']+=1;continue
 outrows.append({'ticker':r['ticker'],'side':r['side'],'game':str(r['game']),'sport':r['sport'],'market':r['market'],'raw_p':r['model_p'],'production':q,'ask':r['side_ask_used'],'y':int(result==r['side']),'source':r['source']})
groups=collections.defaultdict(list)
for r in outrows:groups[(r['sport'],r['market'])].append(r)
seedgroups=collections.defaultdict(list);seed_graded=[]
for r in seed:
 m=found.get(r['ticker'],{});result=m.get('result');
 if m.get('status') not in ('finalized','settled') or result not in ('yes','no'):continue
 if r.get('sport') not in ('nba','nhl','ncaab'):continue
 row={'ticker':r['ticker'],'game':str(r['game_id']),'sport':r['sport'],'market':r['market'],'production':r['cal_p'],'ask':r['ask'],'y':int(result==r['side'])};seed_graded.append(row);seedgroups[(row['sport'],row['market'])].append(row)
out={'receipt_inventory':inv,'unique_ticket_sides_nba_nhl':len(rows),'ticket_graded':len(outrows),'ticket_skips':dict(skips),'segments':score(groups),'forward_seed_rows':len(seed),'forward_seed_graded_count':len(seed_graded),'forward_seed_segments':score(seedgroups),'errors':errors,'source_hashes':{str(f.relative_to(R)):hashlib.sha256(f.read_bytes()).hexdigest() for f in fs},'notes':'Selected ticket replay under current cal_prob and serve_p_or_none; side ask uses live_ask, not NO ask_at_place. Time and model custody not established at each actual quote. Forward seed is separately selected, rounded prior pool probabilities and logged cal_p; CBB seed cal_p is a separate tracker reliability rule, not engine production; team identity remains unaudited.'}
(O/'ticket_results.json').write_text(json.dumps({**out,'graded':outrows,'forward_seed_graded':seed_graded,'native_markets':found},indent=2,allow_nan=False)+'\n');print(json.dumps(out,indent=2))
