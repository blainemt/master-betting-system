"""Exposed forward-cohort diagnostic; no hypothetical or actual orders."""
import collections, datetime as dt, json, sqlite3
from pathlib import Path
import numpy as np
P=Path(__file__).resolve().parent
START='2026-11-25T08:00:00Z'; END='2026-11-29T01:24:00Z'
def ts(s): return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
c=sqlite3.connect('file:/workspace/master-betting/research/offfeed_edges/data/offfeed.db?mode=ro',uri=True,timeout=20)
c.row_factory=sqlite3.Row;c.execute('pragma query_only=on')
rows=[dict(r) for r in c.execute("select p.id,p.hyp,p.created_utc,p.game_id,p.event_ticker,p.ticker,p.side,p.price,g.sport,g.kickoff_utc from paper p left join games g using(game_id) where p.created_utc>=? and p.created_utc<=? and p.hyp in ('W1e','W1a')",(START,END))]
receipts=json.loads((P/'settlement_receipts.json').read_text())['settlements']
by=collections.defaultdict(lambda:collections.defaultdict(list));excluded=collections.Counter()
for r in rows:
 try:
  if r['sport'] not in ('nfl','ncaaf') or not r['game_id'] or not r['ticker'] or not r['event_ticker'] or r['side']!='no': raise ValueError('invalid_identity')
  if ts(r['created_utc'])>=ts(r['kickoff_utc']) or ts(r['kickoff_utc'])>ts(END): raise ValueError('not_eligible_time')
  by[(r['sport'],r['game_id'])][r['hyp']].append(r)
 except (ValueError,TypeError,AttributeError):excluded['invalid_identity_or_time']+=1
rng=np.random.default_rng(700070);out={}
for sport in ['nfl','ncaaf']:
 games={k:v for k,v in by.items() if k[0]==sport};paired=[];ex=collections.Counter()
 for (sp,g),v in sorted(games.items()):
  candidates=[(a,b) for a in v['W1e'] for b in v['W1a'] if a['ticker']==b['ticker'] and a['event_ticker']==b['event_ticker'] and ts(a['created_utc'])<ts(b['created_utc'])]
  if not candidates:
   ex['no_same_contract_pair']+=1;continue
  a,b=min(candidates,key=lambda z:(z[0]['created_utc'],z[0]['id'],z[1]['created_utc'],z[1]['id']))
  if not all(isinstance(z['price'],(float,int)) and 0<z['price']<1 for z in (a,b)):
   ex['invalid_price']+=1;continue
  m=receipts.get(a['ticker'])
  if not m:ex['missing_receipt']+=1;continue
  if m.get('ticker')!=a['ticker'] or m.get('event_ticker')!=a['event_ticker']:ex['identity_mismatch']+=1;continue
  if m.get('status') not in ('settled','finalized') or m.get('result') not in ('yes','no'):ex['not_final']+=1;continue
  paired.append({'game_id':g,'ticker':a['ticker'],'early_price':a['price'],'late_price':b['price'],'win':int(m['result']=='no')})
 z={'games_with_papers':len(games),'paired_settled_games':len(paired),'excluded_games':dict(ex),'pairs':paired,'minimum_formal':20,'p_two_sided':None,'bh_q':None,'by_q':None}
 if paired:
  arr=np.array([[x['win'],x['early_price'],x['late_price']] for x in paired]);win=arr[:,0];pe=arr[:,1];pl=arr[:,2]
  fee=lambda p:.07*p*(1-p)
  ne=win-pe-fee(pe);nl=win-pl-fee(pl);d=ne-nl
  z.update({'wins':int(sum(win)),'early_avg_ask':float(pe.mean()),'late_avg_ask':float(pl.mean()),'early_roi':float(ne.sum()/pe.sum()),'late_roi':float(nl.sum()/pl.sum()),'early_minus_late_mean_net':float(d.mean())})
  if len(arr)>=2:
   ix=rng.integers(0,len(arr),size=(10000,len(arr)));z['difference_ci95']=np.quantile(d[ix].mean(axis=1),[.025,.975]).tolist()
  stress=(pe+.01<1)&(pl+.01<1);z['stress_excluded']=int((~stress).sum())
  if stress.any():
   w=win[stress];e=pe[stress]+.01;l=pl[stress]+.01;z['stress_early_roi']=float((w-e-fee(e)).sum()/e.sum());z['stress_late_roi']=float((w-l-fee(l)).sum()/l.sum());z['stress_early_minus_late']=float(((w-e-fee(e))-(w-l-fee(l))).mean())
  if len(arr)>=20:
   means=d[rng.integers(0,len(d),size=(10000,len(d)))].mean(axis=1)-d.mean();z['p_two_sided']=float((1+(abs(means)>=abs(d.mean())).sum())/10001)
 out[sport]=z
# Correct over the fixed two-sport family, treating uncomputable p as 1.
pvals=[out[x]['p_two_sided'] if out[x]['p_two_sided'] is not None else 1.0 for x in ('nfl','ncaaf')];order=np.argsort(pvals);bh=np.ones(2);byq=np.ones(2);prev=1.
for i in range(1,-1,-1):
 idx=order[i];prev=min(prev,pvals[idx]*2/(i+1));bh[idx]=prev
for i,x in enumerate(('nfl','ncaaf')):
 if out[x]['p_two_sided'] is not None:out[x]['bh_q']=float(bh[i]);out[x]['by_q']=float(min(1,bh[i]*1.5))
res={'cohort_start':START,'cohort_end':END,'global_row_exclusions':dict(excluded),'tests_run':sum(out[x]['p_two_sided'] is not None for x in out),'planned_tests':2,'uncomputable_family_p_assumed_one':True,'sports':out}
(P/'paired_wind_results.json').write_text(json.dumps(res,indent=2)+'\n');print(json.dumps(res,indent=2))
