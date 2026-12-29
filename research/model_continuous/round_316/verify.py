import collections,datetime as dt,gzip,hashlib,json,math
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_316');R=Path('research/model_continuous/round_315/rows.jsonl');Q=Path('research/model_continuous/round_313/quote_receipts.jsonl');P=Path('research/codex_manager/cbb_market_identity/score_market_identity.json')
def read(p):
 with p.open() as f:return [json.loads(s) for s in f if s.strip()]
src={r['ticker']:r for r in read(R)};qq=collections.defaultdict(list)
for q in read(Q):qq[q['ticker']].append(q['current'])
rows=read(D/'rows.jsonl');out=json.loads((D/'results.json').read_text());assert len(rows)==len(src)==681 and len({r['ticker'] for r in rows})==681
for r in rows:
 s=src[r['ticker']];q,=qq[r['ticker']];assert all(r[k]==s[k] for k in ('game','date','family','p','ask','y','prior_at','observed_at','start_utc','settlement_ts'))
 assert str(q['game_id'])==r['game'] and q['ticker']==r['ticker'] and q['observed_at']==r['observed_at'] and q['start_utc']==r['start_utc'] and q['yes_ask']==r['ask'] and q['model_p']==r['p']
 parse=lambda t:dt.datetime.fromisoformat(t.replace('Z','+00:00'))
 assert parse(r['prior_at'])<parse(r['observed_at'])<parse(r['start_utc'])<parse(r['settlement_ts'])
 home=len({tuple(p) for p in s['reported'] if p[0]=='home'});away=len({tuple(p) for p in s['reported'] if p[0]=='away'});assert (home,away)==(r['home_out'],r['away_out'])
 x=abs(home-away)/(1+home+away);bid=q['yes_bid_size'];ask=q['yes_ask_size'];assert bid>=0 and ask>=0 and bid+ask>0
 z=(bid-ask)/(bid+ask);assert abs(r['x']-x)<1e-12 and abs(r['z']-z)<1e-12 and abs(r['interaction']-x*z)<1e-12
 base=math.log(r['p']/(1-r['p']))+.05*x+.05*z
 for k,c in [('control',0),('plus',.25),('minus',-.25)]:assert abs(r[k]-1/(1+math.exp(-base-c*x*z)))<1e-12
for family in ('all','spread','total'):
 rr=[r for r in rows if family=='all' or r['family']==family];v=out['results'][family];games=sorted({r['game'] for r in rr});assert v['n']==len(rr) and v['hits']==sum(r['y'] for r in rr) and v['games']==len(games) and v['nonzero_interaction']==sum(r['interaction']!=0 for r in rr)
 loss={}
 for k in ('p','ask','control','plus','minus'):
  a=[]
  for r in rr:
   p=r[k];y=r['y'];pc=min(.999,max(.001,p));a.append(((p-y)**2,-y*math.log(pc)-(1-y)*math.log1p(-pc)))
  loss[k]=np.array(a); assert abs(v['metrics'][k]['brier']-sum(z[0] for z in a)/len(a))<1e-12 and abs(v['metrics'][k]['logloss']-sum(z[1] for z in a)/len(a))<1e-12
 groups=[[i for i,r in enumerate(rr) if r['game']==g] for g in games];rng=np.random.default_rng(316);draws=[[j for ix in rng.integers(len(games),size=len(games)) for j in groups[ix]] for _ in range(5000)]
 for pair,res in v['paired'].items():
  a,b=pair.split('-'); diff=loss[a]-loss[b]; ci=np.percentile([diff[ix].mean(axis=0) for ix in draws],[2.5,97.5],axis=0)
  assert abs(diff[:,0].mean()-res['brier'])<1e-12 and abs(diff[:,1].mean()-res['logloss'])<1e-12 and np.allclose(ci[:,0],res['brier_ci'],atol=1e-12) and np.allclose(ci[:,1],res['logloss_ci'],atol=1e-12)
poll=json.loads((D/'poll_overlap.json').read_text());old=json.loads(P.read_text()); prior={r['game_id']:r for r in old['new_rows']};assert len(poll['delta'])==2 and len(prior)==2 and all(r==prior[r['game_id']] for r in poll['delta'])
assert old['checked_at_utc']<poll['checked_at_utc'];assert len(old['combined_priced_rows'])==41
for name,digest in out['source_sha256'].items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==digest
assert poll['prior_identity_correction_sha256']==hashlib.sha256(P.read_bytes()).hexdigest()
(D/'verification.json').write_text(json.dumps({'verified_sides':len(rows),'all_join_and_feature_checks':'pass','all_metrics_and_game_bootstrap_intervals':'pass','poll_overlap_with_previously_scored_correction':len(poll['delta']),'source_settlement_custody':'inherited from round 315; not independently authenticated','poll_overlap_evidence':'poll_overlap.json and existing identity correction'},indent=2)+'\n')
print((D/'verification.json').read_text())
