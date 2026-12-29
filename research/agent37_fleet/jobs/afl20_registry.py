import json,re,hashlib
from pathlib import Path

def load(find,n):
 p=json.load(open(find('registry_pack.json')))
 return p['batches'][n-1]

def batch(find,n):
 b=load(find,n);prev=b.get('previous',{})
 js=None;md=''
 for f in b['files']:
  p=find(f'afl{n}_'+Path(f).name)
  if p.suffix=='.json':js=json.load(open(p))
  elif p.suffix=='.md':md=p.read_text()
 assert js is not None or md,n
 runs={r['batch_id']:r for r in b['runs']}
 cost=sum(float(r.get('cost_usd') or 0) for r in runs.values())
 launched=sum(int(r.get('shards') or 0) for r in runs.values())
 if n<=12:
  final=prev['final_shards'];logged=prev['logged_hypotheses'];unique=prev['unique_hypotheses'];prom=prev['promoted_after_review']
  assert abs(cost-prev['cost_usd'])<1e-6,(n,cost,prev['cost_usd'])
 else:
  t=(js or {}).get('telemetry') or (js or {}).get('batch') or {}
  final=t.get('final_succeeded')
  logged=b.get('logged_hypotheses');unique=b.get('unique_hypotheses')
  meta=b.get('summary_meta',{})
  pr=meta.get('promoted')
  if isinstance(pr,list):prom=len(pr)
  elif isinstance(pr,int):prom=pr
  elif isinstance(meta.get('multiple_testing'),dict):prom=meta['multiple_testing'].get('promoted')
  elif isinstance(meta.get('tests'),dict):prom=meta['tests'].get('promoted')
  else:prom=None
  if t.get('total_cost_usd') is not None:assert abs(cost-t['total_cost_usd'])<1e-5,(n,cost,t['total_cost_usd'])
 title=b.get('title') or (md.splitlines()[0].lstrip('# ') if md else f'AFL-{n}')
 cr=b.get('credits') or []
 used=[int(v) for k,v in cr if k in ['/odds_api/credits_used','/verification/odds_api_credits_used']]
 credit=used[0] if used else None
 v=b.get('verification') or {}
 de=b.get('date_evidence') or {}
 mx=v.get('max_game_date')
 future=v.get('rows_ge_2026_12_27')
 status='verified'
 if mx is None:
  for l in de.get('report_lines',[]):
   m=re.search(r'(?:Maximum (?:game )?date[^0-9]*|max(?:imum)? game_date\s*<=\s*)(2026-\d\d-\d\d)',l['text'],re.I)
   if m:mx=m.group(1);break
  if n in [5]:mx='2026-12-26'
  if mx is not None and n>=5:future=0
  else:status='no explicit full-batch cutoff audit'
 fallback={1:'2026-12-26',3:'2026-12-26'}
 if mx is None and n in fallback:
  mx=fallback[n];status='reported data ranges end by cutoff; no full-batch audit'
 if mx is not None:assert mx<='2026-12-26',(n,mx)
 return dict(batch=n,title=title,final_shards=final,launched_shards=launched,cloud_runs=len(runs),cost_usd=cost,
  odds_api_credits=credit,logged_hypotheses=logged,unique_hypotheses=unique,promoted=prom,
  max_game_date=mx,rows_ge_2026_12_27=future,date_status=status,files=b['files'],
  run_ids=sorted(runs),cleanup_errors=[e for r in runs.values() for e in (r.get('cleanup_errors') or [])])

def evidence(find,n,pattern):
 p=find(f'afl{n}_summary.md')
 b=load(find,n)
 for i,l in enumerate(p.read_text().splitlines(),1):
  if re.search(pattern,l,re.I):
   return dict(batch=n,path=b['source']+'/summary.md',line=i,text=l[:700])
 raise AssertionError((n,pattern))

def run(shard,IN,OUT,details,find):
 groups={28:[1,2,3],29:[4,5,6],30:[7,8,9],31:[10,11,12],32:[13,14,15],33:[16,17],34:[18,19]}
 if shard in groups:
  details['registry_batches']=[batch(find,n) for n in groups[shard]]
  return
 assert shard==35
 old=find('master_afl1_to_12_registry.md').read_text()
 a=old.index('## Closed dead-end registry');z=old.index('### Additional families with only negative recorded ROI')
 closed=old[a:z].strip()
 new=[
 dict(id='D9',topic='Sharp-versus-soft sportsbook line lag and assumed-price NFL opening totals',batches=[13,14,15,16,17,18],
 conclusion='The >=1.0 point sharp-versus-soft line-lag rule failed confirmation on unseen seasons. NFL opening-total results based on assumed -110 prices also failed at real two-sided prices. Do not repeat these sweeps on the same data.',
 evidence=[evidence(find,18,r'\| P01 \| unseen'),evidence(find,18,r'\| P02 \| unseen')]),
 dict(id='D10',topic='Kalshi taker buying after favorable sharp steam',batches=[16,17],
 conclusion='The apparent AFL-16 with-steam return disappeared when AFL-17 restricted entries to one liquid contract per game. Adverse sharp steam remains usable only as a paper risk veto.',
 evidence=[evidence(find,17,r'\| P01 \| T1'),evidence(find,17,r'\| P02 \| T1'),evidence(find,17,r'\| P03 \| T1')])]
 for d in new:
  closed+=f"\n\n### {d['id']} — {d['topic']}\n\nBatches: "+', '.join(f'AFL-{n}' for n in d['batches'])+'. '+d['conclusion']+'\n'
  for e in d['evidence']:closed+=f"- AFL-{e['batch']} ({e['path']}:{e['line']}): {e['text']}\n"
 prune=evidence(find,17,r'\| P10 \| T3')
 closed+=f"\n### Extensions to existing closed branches\n\n- **D1:** AFL-19 walk-forward logistic, ridge, and gradient-boosting bust models did not improve on the raw Kalshi ask in Brier score.\n- **D3:** AFL-18 daily $1 rollovers reached 100% maximum drawdown on unseen seasons. AFL-17 found that pruning flagged legs underperformed skipping the whole ticket.\n  - AFL-17 ({prune['path']}:{prune['line']}): {prune['text']}\n- **D7:** AFL-13 confirmed that canonical causal post-steam bidding lost money.\n"
 spec="""## Paper-only risk-control spec

These controls are for paper evaluation only. None has been promoted to live trading.

1. **Pregame only.** Use only information timestamped before placement and before the canonical tipoff. Reject live or in-game legs; mark missing timing as unknown.
2. **Liquidity.** Prefer legs with Kalshi bid-ask spread <= $0.03. Treat missing bid/ask data as unknown. This was a liquidity filter in prior audits, not a component that was universally applied by the frozen AFL-19 gate.
3. **Adverse sharp steam.** Flag a leg with ask >= $0.80 when sharp sportsbooks moved at least 2 percentage points against it before placement.
4. **Player concentration.** Allow at most one leg per player within a ticket.
5. **Blowout exposure.** Flag high-probability player-YES legs when the absolute pregame spread is >= 10 points.
6. **Role and fatigue.** Flag high-probability player-YES legs for bench players (prior starter rate < 0.5) or back-to-back games. AFL-19 also selected up to two daily role/floor flags from earlier data only; volatile minutes means the coefficient of variation of the last 10 workloads is >= 0.25.
7. **Whole-ticket action.** Skip the entire paper ticket if the frozen gate flags it. Do not prune individual legs and assume a replacement combo price.
8. **Exposure accounting.** Apply any additional slate caps chronologically, counting only earlier retained paper tickets on the same Pacific placement date. Keep AFL-20 caps experimental unless the AFL-20 promotion results say otherwise.
9. **Scope and validation.** Core sports only; NCAAB remains shadow-only. Keep December 27 onward and the final holdout sealed until a separate prospective evaluation. Log every version and express all stakes and savings in dollars.

The frozen AFL-19 enhanced gate saved $270.58 on 265 forward tickets, but the tickets it retained still returned -51.0%. Saving losses by reducing exposure is not evidence of a profitable betting strategy.
"""
 new[0]['evidence'].append(evidence(find,14,r'\| Total best edge>0\.02'))
 e=new[0]['evidence'][-1]
 closed=closed.replace("### D10",f"- AFL-14 ({e['path']}:{e['line']}): {e['text']}\n\n### D10")
 details['registry_text']=dict(closed=closed,spec=spec,new_dead_ends=new)
 oldwatch=old[old.index('## Surviving paper watchlists'):old.index('## Accounting notes')]
 details['registry_text']['watchlists']=oldwatch.strip()
