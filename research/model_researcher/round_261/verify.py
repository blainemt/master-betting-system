#!/usr/bin/env python3
"""Independent arithmetic and receipt checks; reads saved evidence only."""
import collections,hashlib,json,math
from pathlib import Path
D=Path('research/model_researcher/round_261'); ROOT=Path('.')
read=lambda p:json.loads(p.read_text()); lines=lambda p:[json.loads(x) for x in p.read_text().splitlines()]
old=lines(D/'rows.jsonl'); new=lines(D/'dec1_rows.jsonl'); ref=lines(Path('research/model_continuous/round_225/paired.jsonl')); candidates=read(D/'dec1_candidates.json')['candidates'];markets=read(D/'markets_dec1.json'); a=read(D/'results.json'); b=read(D/'dec1_results.json')
assert len(old)==14 and len(new)==4
for x in old:
 matches=[r for r in ref if all(r[k]==x[k] for k in ('ticker','side','p','ask','hit','game','ticket'))];assert len(matches)==1 and x['group']=='control'
for x in new:
 matches=[r for r in candidates if all(r[k]==x[k] for k in ('ticker','side','p','ask','game','ticket'))];assert len(matches)==1
 m=markets[x['ticker']]; assert m['ticker']==x['ticker'] and m['status'] in ('settled','finalized') and m['result'] in ('yes','no') and x['hit']==int(x['side']==m['result'])
 meta=b['team_classification'][x['game']+'-'+x['team']];assert meta['status']==x['group']; box=read(D/'receipts'/f"{meta['event_id']}.json");assert box['header']['competitions'][0]['status']['type']['name']=='STATUS_FINAL'
 p=[p for t in box['boxscore']['players'] for block in t['statistics'] for p in block['athletes'] if p['athlete']['id']==x['player_id']];assert len(p)==1
 if x['group']=='false_out': assert x['player_id'] not in {z['id'] for z in meta['outs'] if z['false_out']}
for row in b['team_classification']['26DEC01INDCLE-IND']['outs']:
 if row['name']=='Tyrese Haliburton':assert row['false_out'] and row['minutes']=='16' and row['effective_status']=='Questionable'

def check(rows,out):
 for group in ('false_out','control'):
  rs=[x for x in rows if x['group']==group]; m=out['occurrences'][group]; assert len(rs)==m['n']
  if not rs:continue
  n=len(rs); mean=lambda vals:sum(vals)/n
  ll=lambda p,y:-y*math.log(max(.001,min(.999,p)))-(1-y)*math.log1p(-max(.001,min(.999,p)))
  vals={'hits':sum(x['hit'] for x in rs),'mean_p':mean([x['p'] for x in rs]),'mean_ask':mean([x['ask'] for x in rs]),'hit_minus_ask':mean([x['hit']-x['ask'] for x in rs]),'p_minus_hit':mean([x['p']-x['hit'] for x in rs]),'brier_p_minus_ask':mean([(x['p']-x['hit'])**2-(x['ask']-x['hit'])**2 for x in rs]),'ll_p_minus_ask':mean([ll(x['p'],x['hit'])-ll(x['ask'],x['hit']) for x in rs])}
  for k,v in vals.items():assert math.isclose(v,m[k],abs_tol=1e-12)
check(old,a);check(new,b)
assert b['occurrences']['bootstrap']['ci'] is None
assert sum(a['exclusions'].values())+len(old)==282
assert b['counts']['candidate_occurrences']==sum(b['counts'][k] for k in ('game_not_final_or_unmatched','market_not_terminal_binary','unresolved_out_participation_control'))+len(new)==36
manifest={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [D/'dec1_candidates.json',D/'markets_dec1.json',D/'rows.jsonl',D/'dec1_rows.jsonl',D/'results.json',D/'dec1_results.json',*sorted((D/'receipts').glob('*.json'))]}
print(json.dumps({'verified':True,'old_occurrences':len(old),'dec1_occurrences':len(new),'source_counts_reconcile':True,'saved_sha256':manifest},indent=2))
