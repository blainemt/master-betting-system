#!/usr/bin/env python3
import collections,gzip,hashlib,json,math,pathlib
D=pathlib.Path(__file__).resolve().parent
S=D.parent/'round_25/cohort.json.gz'; raw=json.load(gzip.open(S,'rt'))['legs']
groups=collections.defaultdict(list)
for x in raw:
 if x['date'] >= '2026-11-29': raise ValueError('date embargo')
 if x['series'] not in ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBAPRA'): continue
 t=x['ticker'].split('-')
 if len(t)!=4 or t[0]!=x['series'] or not t[-1].isdigit() or int(t[-1])<=0: continue
 if x['side'] not in ('yes','no') or x['y'] not in (0,1) or not all(isinstance(x[k],(int,float)) and math.isfinite(x[k]) and 0<x[k]<1 for k in ('p','ask')): continue
 groups[(x['date'],x['game'],x['player'],int(t[-1]))].append(x)
rows=[]; summary_groups=[]; skipped_duplicate=0
for key, group in sorted(groups.items()):
 if not any(x['series']=='KXNBAPRA' for x in group) or not any(x['series']!='KXNBAPRA' for x in group): continue
 if len({x['series'] for x in group})!=len(group): skipped_duplicate+=1; continue
 yes=lambda x:x['p'] if x['side']=='yes' else 1-x['p']
 agg=next(x for x in group if x['series']=='KXNBAPRA'); comps=[x for x in group if x['series']!='KXNBAPRA']
 a=yes(agg); above=sorted((yes(x) for x in comps if yes(x)>a),reverse=True)
 v=a
 for i,c in enumerate(above,1):
  candidate=(a+sum(above[:i]))/(i+1)
  if i==len(above) or candidate>=above[i]: v=candidate;break
 violations=sum(yes(x)>a for x in comps)
 for x in group:
  u=yes(x); projected=v if x is agg else min(u,v)
  q=projected if x['side']=='yes' else 1-projected
  rows.append({**x,'yes_p':u,'projected_yes_p':projected,'projected_side_p':q,'group':list(key)})
 summary_groups.append({'key':key,'raw_violations':violations,'changed':v!=a})
def metrics(k):
 if not rows:return None
 vals=[x[k] for x in rows]; ys=[x['y'] for x in rows]; n=len(rows)
 return {'mean_p':sum(vals)/n,'hits':sum(ys),'brier':sum((p-y)**2 for p,y in zip(vals,ys))/n,'log_loss':sum(-y*math.log(min(.999,max(.001,p)))-(1-y)*math.log(1-min(.999,max(.001,p))) for p,y in zip(vals,ys))/n}
result={'source_sha256':hashlib.sha256(S.read_bytes()).hexdigest(),'n_groups':len(summary_groups),'n_legs':len(rows),'n_games':len({x['game'] for x in rows}),'n_dates':len({x['date'] for x in rows}),'dates':sorted({x['date'] for x in rows}),'n_player_games':len({(x['date'],x['game'],x['player']) for x in rows}),'series_counts':dict(collections.Counter(x['series'] for x in rows)),'groups_with_violations':sum(g['raw_violations']>0 for g in summary_groups),'inequality_violations':sum(g['raw_violations'] for g in summary_groups),'changed_legs':sum(abs(x['p']-x['projected_side_p'])>1e-12 for x in rows),'max_abs_adjustment':max((abs(x['p']-x['projected_side_p']) for x in rows),default=0),'duplicate_series_groups_excluded':skipped_duplicate,'recorded_model':metrics('p'),'projected_model':metrics('projected_side_p'),'recorded_ask':metrics('ask')}
(D/'marginal_cohort.json').write_text(json.dumps(rows,indent=2)+'\n'); (D/'marginal_results.json').write_text(json.dumps(result,indent=2)+'\n'); print(json.dumps(result,indent=2))
