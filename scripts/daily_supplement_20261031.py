"""Audit saved Oct30 proposals and exact Kalshi settlements without creating wagers."""
import json,os,sys,sqlite3
from pathlib import Path
from collections import Counter
os.environ['SCHEDULER']='0'
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import app,daily_top50
from scripts import fit_cal_blend as fc
from scripts.postmortem_boxlib import games,nba_expected
OUT=ROOT/'data/iteration';DATE='2026-10-30'
def main():
 c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
 doc=json.loads((OUT/f'postmortem_{DATE}.json').read_text());groups=doc['groups']
 prior=fc.fit([r for r in fc.load() if r['slate']<DATE]);eids=set()
 def row(r):
  r=dict(r)
  if r.get('ticker') or r.get('kalshi_ticker'):
   from models.real_kalshi import normalized_leg
   normalized=normalized_leg(c,r)
   if normalized:r={**normalized,**r}
  eid=r.get('event_id');player=r.get('player',r.get('who'))
  if not eid:
   game=r.get('game','').replace(' @ ','@');parts=game.split('@')
   aliases={'GS':'GSW','PHO':'PHX','NY':'NYK','WSH':'WAS','SA':'SAS'}
   matches=[dict(e) for e in c.execute("SELECT * FROM events WHERE league='nba' AND substr(start_utc,1,10) IN ('2026-10-30','2026-10-31')") if len(parts)==2 and aliases.get(parts[0],parts[0])==aliases.get(e['away_abbr'],e['away_abbr']) and aliases.get(parts[1],parts[1])==aliases.get(e['home_abbr'],e['home_abbr'])]
   if len(matches)==1:eid=matches[0]['event_id']
  event=c.execute('SELECT * FROM events WHERE event_id=?',(eid,)).fetchone() if eid else None
  stat=r.get('stat');market=r.get('market') or ('PROP:player_'+stat if stat else None)
  side=r.get('selection') or r.get('side') or ('under' if r.get('pick')=='Less' else 'over')
  if side.upper() in ('YES','NO'):side='over' if side.upper()=='YES' else 'under'
  line=r.get('line');line=(r.get('k')-.5) if line is None and r.get('k') else line
  p=r.get('hit_prob',r.get('model_live',r.get('model_raw',r.get('model',r.get('model_prob')))));m=r.get('market_nv',r.get('book_no_vig',r.get('book_nv')))
  if isinstance(m,dict):m=None
  actual=app.box_stat(event,player,market[5:]) if event and market and market.startswith('PROP:') else None
  result=app.grade(dict(event_id=eid,player=player,market=market,selection=side,line=line,manual_result=None),event) if event and market and line is not None else None
  if event:eids.add(str(eid))
  exp=nba_expected(player,eids,DATE) if event and event['league']=='nba' and player else None
  box=games({str(eid):app._box[str(eid)]}).get(str(eid),{}) if str(eid) in app._box else {}
  from models.harness import norm_name
  playerbox=box.get('players',{}).get(norm_name(player or ''),{})
  mins=playerbox.get('min') or playerbox.get('toi');expected=r.get('exp_min') or (exp or {}).get('emin')
  cause,evidence=None,None
  if result=='loss':
   cause,evidence='noise','One outcome; no demonstrated systematic cause.'
   if mins is not None and expected and ((side=='under' and mins>=1.15*expected) or (side=='over' and mins<=.85*expected)):
    cause,evidence='minutes/TOI',f'Observed {mins:.1f} vs prior expected {expected:.1f}; association only.'
   elif p is not None and m is not None and p-m>=.15:cause,evidence='market qualification',f'Model-book gap {p-m:.1%}; bias hypothesis requires OOS validation.'
  return dict(event_id=eid,league=event['league'] if event else r.get('league','nba'),player=player,market=market,selection=side,line=line,model_prob=p,calibrated_prob=fc.apply(prior,dict(p=p,m=m,side=side,league=event['league'])) if p is not None and event else None,saved_calibrated=r.get('calibrated',r.get('cal')),book_prob=m,venue_ask=r.get('yes_ask'),actual=actual,result=result,root_cause=cause,evidence=evidence,minutes=mins,expected_minutes=expected)
 # Saved proposals are graded descriptively. They cannot establish submitted wagers.
 f=ROOT/'research/live_snipe/oct30/dabble_slips.json';saved=json.loads(f.read_text())
 handoff_path=Path(saved['source']);handoff=json.loads(handoff_path.read_text())
 def restore(r):
  matches=[x for x in handoff if x['player']==r['player'] and x['stat']==r['stat'] and x['line']==r['line'] and x['game']==r['game'] and x['selection']==('under' if r['pick']=='Less' else 'over')]
  return dict(matches[0],**r) if len(matches)==1 else r
 for key in ('slip1','slip2','prizepicks_flex'):
  groups['saved_proposal:'+key]=[row(restore(r)) for r in saved[key]['picks']]
  if key.startswith('slip'):groups['saved_proposal:'+key+'_intended_top16']=groups['saved_proposal:'+key][:16]
 f2=ROOT/'research/loop_runs/slips_2026-10-30/slips.json';saved2=json.loads(f2.read_text())
 for key in ('alt','regular'):
  groups['saved_proposal:dk_'+key]=[row(r) for r in saved2['draftkings'][key]['legs']]
 # Retain all distinct frozen Less contracts; the first version was empty.
 seen=set();less=[]
 for snap in c.execute("SELECT * FROM list_snapshots WHERE list_date=? AND tag LIKE 'list:unders%' ORDER BY id",(DATE,)):
  for r in json.loads(snap['rows_json']):
   key=tuple(r.get(k) for k in ('event_id','player','market','selection','line'))
   if key in seen:continue
   seen.add(key);less.append(row(r))
 groups['all_frozen_less_contracts']=less
 official=json.loads((OUT/'venue_settlements_2026-10-31.json').read_text())
 combos=json.loads((OUT/'real_kalshi.json').read_text());audit=[]
 for combo in combos:
  if '20261030' not in combo['id'] and '20261029' not in combo['id']:continue
  market=official['markets'].get(combo['market_ticker'],{});record=dict(id=combo['id'],ticker=combo['market_ticker'],box_status=combo['status'],official_result=market.get('result'),official_status=market.get('status'),payout_confirmed=None,legs=[])
  # A binary combo NO proves a YES-held combo pays zero; scalar needs account settlement.
  from models.real_kalshi import official_payout
  record['payout_confirmed']=official_payout(combo,market)
  record['settlement_value_dollars']=market.get('settlement_value_dollars')
  legs=json.load(open(ROOT/combo['legs_file']));legs=legs.get('legs',[]) if isinstance(legs,dict) else legs
  rs=[]
  for saved,settled in zip(legs,combo['legs']):
   r=row(saved);r.update(result=settled['result'],actual=settled['actual'])
   ticker=saved.get('ticker',saved.get('kalshi_ticker'));m=official['markets'].get(ticker,{})
   r.update(ticker=ticker,official_result=m.get('result'),official_status=m.get('status'))
   if r['result']=='loss' and r['root_cause'] is None:r.update(root_cause='noise',evidence='Official contract outcome / final box; no stronger causal evidence.')
   rs.append(r)
  record['legs']=rs;audit.append(record)
  if '20261030' in combo['id']:groups['real_receipt:'+combo['id']]=rs
 for rs in groups.values():
  for r in rs:
   if r.get('root_cause') in ('injury/lineup','stale line'):
    r.update(root_cause='noise',evidence='No verified injury/lineup or comparable stale-line evidence; causal diagnosis withheld.')
 doc.update(groups=groups,summary={k:dict(n=len(rs),results=dict(Counter(r.get('result') for r in rs)),miss_causes=dict(Counter(r.get('root_cause') for r in rs if r.get('result')=='loss'))) for k,rs in groups.items()},real_combos=audit,
  submission_evidence='decisions and parlay_legs have zero rows. Oct30 real_entries.jsonl contains no Dabble/DK/PrizePicks entries. Saved DFS files are proposals, not confirmed wagers; payout remains unverified.',
  systematic_decision='No distribution change justified. Fixed real combo grading to use exact finalized Kalshi settlement, including scalar values times recorded contracts; unknown/nonfinal settlement still abstains. Existing model/market qualification gates retained.')
 doc['sources'] += [str(f.relative_to(ROOT)),str(f2.relative_to(ROOT)),str(handoff_path.relative_to(ROOT)),'data/iteration/venue_settlements_2026-10-31.json']
 doc['sources']=list(dict.fromkeys(doc['sources']))
 (OUT/f'postmortem_{DATE}.json').write_text(json.dumps(doc,indent=1)+'\n')
 pc=lambda p:'—' if p is None else f'{p:.1%}'
 lines=[f'# Miss post-mortem — {DATE} PT','',doc['calibration'],'',doc['submission_evidence'],'',doc['systematic_decision'],'','Causes are hypotheses. Missing participation alone does not prove injury. Missing or incomparable entry/close prices do not prove a stale line. Proposals and overlapping cohorts are not independent wagers.','']
 for k,rs in groups.items():
  lines += [f'## {k}','',json.dumps(doc['summary'][k]),'','| Player / market / side / line | Model | Prior calibrated | Saved calibrated | Book | Actual | Cause / evidence |','|---|---:|---:|---:|---:|---:|---|']
  for r in rs:
   if r.get('result')!='loss':continue
   lines.append(f"| {r.get('player')} / {r.get('market')} / {r.get('selection')} {r.get('line')} | {pc(r.get('model_prob'))} | {pc(r.get('calibrated_prob'))} | {pc(r.get('saved_calibrated'))} | {pc(r.get('book_prob'))} | {r.get('actual')} | {r.get('root_cause')} / {r.get('evidence')} |")
 lines += ['','## Official Kalshi combo results','','| Combo | Box status | Official result | Confirmed payout |','|---|---|---|---:|']
 for r in audit:lines.append(f"| {r['id']} | {r['box_status']} | {r['official_result']} | {r['payout_confirmed']} |")
 (OUT/f'postmortem_{DATE}.md').write_text('\n'.join(lines)+'\n')
 print(json.dumps(doc['summary'],indent=1))
if __name__=='__main__':main()
