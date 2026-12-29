"""Paired, exposed forward paper replay; no orders; read-only source."""
import collections, datetime as dt, json, sqlite3
from pathlib import Path
import numpy as np
P=Path(__file__).resolve().parent
START='2026-11-25T08:00:00Z'; END='2026-11-29T01:24:00Z'
ts=lambda s:dt.datetime.fromisoformat(s.replace('Z','+00:00'))
c=sqlite3.connect('file:/workspace/master-betting/research/offfeed_edges/data/offfeed.db?mode=ro',uri=True,timeout=20);c.row_factory=sqlite3.Row;c.execute('pragma query_only=on')
rows=[dict(r) for r in c.execute("select p.id,p.hyp,p.created_utc,p.game_id,p.event_ticker,p.ticker,p.side,p.price,p.result,g.sport,g.kickoff_utc from paper p left join games g using(game_id) where p.created_utc>=? and p.created_utc<=? and p.hyp in ('W1a','W1c')",(START,END))]
receipts=json.loads((P.parent/'round_70/settlement_receipts.json').read_text())['settlements']
by=collections.defaultdict(lambda:collections.defaultdict(list)); exclusions=collections.Counter()
for r in rows:
 try:
  if r['sport'] not in ('nfl','ncaaf') or not all(r[k] for k in ('game_id','ticker','event_ticker')):raise ValueError('identity')
  if r['side'] != ('no' if r['hyp']=='W1a' else 'yes'):raise ValueError('side')
  if ts(r['created_utc'])>=ts(r['kickoff_utc']) or ts(r['kickoff_utc'])>ts(END):raise ValueError('time')
  by[(r['sport'],r['game_id'])][r['hyp']].append(r)
 except (ValueError,TypeError,AttributeError) as e:exclusions[str(e)]+=1
rng=np.random.default_rng(710071);sports={}
for sport in ('nfl','ncaaf'):
 games={k:v for k,v in by.items() if k[0]==sport};pairs=[];ex=collections.Counter()
 for (_,gid),v in sorted(games.items()):
  candidates=[(a,b) for a in v['W1a'] for b in v['W1c'] if all(a[k]==b[k] for k in ('ticker','event_ticker','created_utc'))]
  if not candidates:ex['no_matching_pair']+=1;continue
  a,b=min(candidates,key=lambda z:(z[0]['created_utc'],z[0]['id'],z[1]['id']))
  if not all(isinstance(z['price'],(int,float)) and 0<z['price']<1 for z in (a,b)):ex['bad_price']+=1;continue
  m=receipts.get(a['ticker'])
  if not m:ex['missing_receipt']+=1;continue
  if m.get('ticker')!=a['ticker'] or m.get('event_ticker')!=a['event_ticker']:ex['identity_mismatch']+=1;continue
  if m.get('status') not in ('settled','finalized') or m.get('result') not in ('yes','no'):ex['not_binary_final']+=1;continue
  if any(z['result'] in ('yes','no') and z['result']!=m['result'] for z in (a,b)):ex['conflicting_result']+=1;continue
  pairs.append({'game_id':gid,'ticker':a['ticker'],'created_utc':a['created_utc'],'under_ask':a['price'],'over_ask':b['price'],'under_won':int(m['result']=='no')})
 z={'candidate_games':len(games),'settled_games':len(pairs),'excluded_games':dict(ex),'pairs':pairs,'p_two_sided':None,'bh_q':None,'by_q':None}
 if pairs:
  arr=np.array([[x['under_won'],x['under_ask'],x['over_ask']] for x in pairs]);w,pu,po=arr.T
  fee=lambda p:.07*p*(1-p)
  nu=w-pu-fee(pu);no=1-w-po-fee(po);d=nu-no
  z.update({'under_wins':int(w.sum()),'under_ask_mean':float(pu.mean()),'over_ask_mean':float(po.mean()),'under_net_mean':float(nu.mean()),'over_net_mean':float(no.mean()),'difference_mean':float(d.mean()),'under_roi':float(nu.sum()/pu.sum()),'over_roi':float(no.sum()/po.sum())})
  mask=(pu+.01<1)&(po+.01<1);z['stress_excluded']=int((~mask).sum())
  if mask.any():
   su=pu[mask]+.01;so=po[mask]+.01;wu=w[mask];snu=wu-su-fee(su);sno=1-wu-so-fee(so)
   z.update({'stress_under_roi':float(snu.sum()/su.sum()),'stress_over_roi':float(sno.sum()/so.sum()),'stress_difference_mean':float((snu-sno).mean())})
  if len(pairs)>=2:
   ix=rng.integers(0,len(pairs),size=(10000,len(pairs)));bm=d[ix].mean(axis=1)
   z.update({'difference_ci95':np.quantile(bm,[.025,.975]).tolist(),'under_roi_ci95':np.quantile(nu[ix].sum(axis=1)/pu[ix].sum(axis=1),[.025,.975]).tolist(),'over_roi_ci95':np.quantile(no[ix].sum(axis=1)/po[ix].sum(axis=1),[.025,.975]).tolist(),'p_two_sided':float((1+(abs(bm-d.mean())>=abs(d.mean())).sum())/10001)})
 sports[sport]=z
p=[sports[s]['p_two_sided'] if sports[s]['p_two_sided'] is not None else 1 for s in ('nfl','ncaaf')];order=np.argsort(p);q=[1.,1.];running=1.
for i in range(1,-1,-1):
 j=int(order[i]);running=min(running,p[j]*2/(i+1));q[j]=running
for i,s in enumerate(('nfl','ncaaf')):
 if sports[s]['p_two_sided'] is not None:sports[s].update({'bh_q':q[i],'by_q':min(1.,q[i]*1.5)})
out={'cohort_start':START,'cohort_end':END,'row_exclusions':dict(exclusions),'tests_planned':2,'tests_run':sum(sports[s]['p_two_sided'] is not None for s in sports),'sports':sports,'note':'Exposed paper replay; no verified fills, no independent certification.'}
(P/'wind_sides_results.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
