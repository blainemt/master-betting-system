"""Re-score frozen forecasts and paper tickets; all databases opened read-only."""
from collections import Counter,defaultdict
from pathlib import Path
import json
import re
import unicodedata
import numpy as np
import pandas as pd
from .core import scores, grouped_scores, losses, block_ci, write_json, reliability
from .data import ROOT, readonly
from .finance import kalshi_settle, dabble_settle, pnl_summary


def norm(x):return re.sub('[^a-z0-9]','',unicodedata.normalize('NFKD',str(x)).lower())


def frozen_forecasts(out):
 c=readonly(ROOT/'data/master.db')
 sql="""SELECT id,model,league,event_id,player,market,line,prob,locked_at,start_utc,actual,y,graded_at,nv_prob,source
 FROM forecasts WHERE y IN (0,1) AND locked_at<'2026-11-05' ORDER BY locked_at,id"""
 d=pd.read_sql_query(sql,c);c.close();reasons=Counter();valid=[]
 for r in d.to_dict('records'):
  try:
   locked=pd.Timestamp(r['locked_at']);start=pd.Timestamp(r['start_utc']);graded=pd.Timestamp(r['graded_at'])
   if any(t.tzinfo is None for t in (locked,start,graded)):reasons['naive_timestamp']+=1;continue
   if locked>=start:reasons['forecast_after_start']+=1;continue
   if graded<=start:reasons['label_published_before_start']+=1;continue
   if not 0<r['prob']<1:reasons['invalid_probability']+=1;continue
   if r['actual'] is None or int(r['actual']>r['line'])!=r['y']:reasons['label_mismatch_or_missing']+=1;continue
  except (ValueError,TypeError):reasons['invalid_timestamp']+=1;continue
  r.update(row_id='forecast:'+str(r['id']),sport=r['league'],side='over',captured_at=r['locked_at'],
   evidence='observed_prediction_feature_lineage_missing',date=r['locked_at'][:10])
  valid.append(r)
 d=pd.DataFrame(valid);metrics={}
 for model,a in d.groupby('model'):
  q=a.prob.to_numpy();m=scores(a.y,q);m['by_sport_market_side']=grouped_scores(a,q)
  matched=a[a.nv_prob.notna() & a.nv_prob.between(.000001,.999999)]
  if len(matched):
   delta=losses(matched.y,matched.prob)-losses(matched.y,matched.nv_prob)
   m['vs_logged_market']={'n':len(matched),'delta_log_loss':float(delta.mean()),
    'date_block_ci95':block_ci(delta,matched.date),'note':'Logged nv_prob has no per-feature provenance; descriptive benchmark only.'}
  m['promotion']='BLOCKED: feature availability, fit cutoff and family-selection history not established'
  metrics[model]=m
 d.to_parquet(out/'production_forecasts.parquet',index=False)
 write_json(out/'production_metrics.json',{'source_rows':len(valid)+sum(reasons.values()),'accepted':len(d),
  'rejected':dict(reasons),'models':metrics,'promoted':[],
  'note':'Issuance timing is verified. Predictor lineage is NOT established by a locked forecast alone. Current mutable model outputs are not substituted.'})
 return d


def captured_kalshi(d,out):
 c=readonly(ROOT/'data/snapshots.db');rows=[];reject=Counter();matched_ids=set()
 for event,a in d.groupby('event_id'):
  # Indexed event query, selected columns only, one event in RAM.
  q=pd.read_sql_query("""SELECT ticker,market,player,line,yes_bid,yes_ask,yes_ask_size,fetched_at,start_utc
  FROM kalshi_ladder_snapshot WHERE event_id=? AND fetched_at>=? AND fetched_at<? ORDER BY fetched_at""",c,
  params=(str(event),a.locked_at.min()[:10],a.start_utc.max()))
  if not len(q):reject['no_event_quote']+=len(a);continue
  q['key']=q.player.map(norm)+'|'+q.market.str.replace('PROP:','',regex=False)+'|'+q.line.astype(str)
  groups={k:v for k,v in q.groupby('key')}
  for r in a.to_dict('records'):
   key=norm(r['player'])+'|'+r['market']+'|'+str(float(r['line']))
   b=groups.get(key)
   if b is None:reject['no_exact_player_market_strike']+=1;continue
   b=b.copy();b['ts']=pd.to_datetime(b.fetched_at,utc=True)
   lock=pd.Timestamp(r['locked_at']);start=pd.Timestamp(r['start_utc'])
   entry=b[b.ts.le(lock)&b.ts.lt(start)]
   if not len(entry):reject['no_preissuance_quote']+=1;continue
   tickers=entry.ticker.unique()
   if len(tickers)!=1:reject['ambiguous_contract']+=1;continue
   e=entry.iloc[-1]
   if (lock-e.ts).total_seconds()>900:reject['quote_older_than_15_minutes']+=1;continue
   if not pd.notna(e.yes_ask) or not 0<e.yes_ask<1:reject['invalid_ask']+=1;continue
   if pd.isna(e.yes_ask_size) or e.yes_ask_size<1:reject['missing_or_insufficient_ask_size']+=1;continue
   # One simulated contract per forecast. Models are alternatives, never pooled
   # as a portfolio; same model/contract appears at most once in forecasts.
   pnl=kalshi_settle(ask=float(e.yes_ask),size=float(e.yes_ask_size),contracts=1,y=r['y'],multiplier=1.)
   cl=b[b.ts.gt(lock)&b.ts.lt(start)&b.ticker.eq(e.ticker)]
   clv=None
   if len(cl):
    close=cl.iloc[-1]
    if (start-close.ts).total_seconds()<=1800 and pd.notna(close.yes_bid) and pd.notna(close.yes_ask) and 0<=close.yes_bid<=close.yes_ask<=1:
     clv=float((close.yes_bid+close.yes_ask)/2-e.yes_ask)
   rows.append({'forecast_id':int(r['id']),'model':r['model'],'sport':r['sport'],'market':r['market'],
    'event_id':r['event_id'],'date':r['date'],'ticker':e.ticker,'ask':float(e.yes_ask),'quote_at':e.fetched_at,
    'p':r['prob'],'y':r['y'],'clv':clv,'fee_multiplier':1.,'fee_multiplier_historically_verified':False,
    'positive_model_edge':bool(r['prob']>pnl['cost']),**pnl})
   matched_ids.add(r['id'])
 c.close();metrics={}
 for model in sorted({r['model'] for r in rows}):
  a=[r for r in rows if r['model']==model];edge=[r for r in a if r['positive_model_edge']];cl=[r for r in a if r['clv'] is not None]
  metrics[model]={'all_matched':pnl_summary(a),'model_edge_positive':pnl_summary(edge),
   'clv':{'n':len(cl),'mean':float(np.mean([r['clv'] for r in cl])) if cl else None,
          'date_ci95':block_ci([r['clv'] for r in cl],[r['date'] for r in cl]) if cl else [None,None]}}
 write_json(out/'kalshi_pnl.json',{'n_forecasts':len(d),'matched':len(rows),'rejected':dict(reject),'models':metrics,
  'fee_schedule':'https://kalshi.com/docs/kalshi-fee-schedule.pdf effective July 7 2026; M=1 scenario',
  'clv_definition':'last prestart midpoint within 30 minutes minus captured executable entry ask; identical ticker',
  'limitations':['Displayed liquidity is not guaranteed fill; one contract per forecast.',
                'Historical per-series fee multipliers were not recorded: M=1 scenario only.',
                'Missing observations are not losses and no synthetic asks replace them.',
                'Models have missing feature lineage, so no executable-profit certification.']})
 pd.DataFrame(rows).to_parquet(out/'kalshi_matches.parquet',index=False)
 return rows


def paper_tickets(out):
 c=readonly(ROOT/'data/master.db');tickets=[dict(r) for r in c.execute("SELECT * FROM ticket_log WHERE shown_at<'2026-11-05' ORDER BY shown_at,id")]
 rows=[];reject=Counter()
 for t in tickets:
  ids=json.loads(t['legs_ids_json'] or '[]');keys=json.loads(t['legs_keys_json'] or '[]')
  legs=[]
  if ids:
   for i in ids:
    r=c.execute('SELECT * FROM pick_log WHERE id=?',(i,)).fetchone()
    if r:legs.append(dict(r))
  else:
   for key in keys:
    r=c.execute('SELECT * FROM pick_log WHERE leg_key=? AND shown_at<=? ORDER BY shown_at DESC,id DESC LIMIT 1',(key,t['shown_at'])).fetchone()
    if r:legs.append(dict(r))
  if len(legs)!=int(t['size'] or 0) or not legs:reject['incomplete_exact_leg_join']+=1;continue
  if len({r['leg_key'] for r in legs})!=len(legs):reject['duplicate_contract']+=1;continue
  if any(pd.Timestamp(r['shown_at'])>pd.Timestamp(t['shown_at']) for r in legs):reject['leg_logged_after_ticket']+=1;continue
  if any(not r['start_utc'] or pd.Timestamp(t['shown_at'])>=pd.Timestamp(r['start_utc']) for r in legs):reject['late_or_unverifiable_ticket']+=1;continue
  if any(r['result'] not in ('win','loss','void','push') for r in legs):reject['unresolved_legs']+=1;continue
  outcomes=[1 if r['result']=='win' else 0 if r['result']=='loss' else None for r in legs]
  row={'id':t['id'],'date':t['shown_at'][:10],'venue':t['venue'],'size':len(legs),'joint_p_logged':t['p_joint'],
       'hit':int(all(x==1 for x in outcomes)),'wins':outcomes.count(1),'losses':outcomes.count(0)}
  if t['venue']=='Dabble':
   try:row.update(dabble_settle(outcomes,stake=float(t['stake']),payout_table=json.loads(t['payout_table_json']) if t['payout_table_json'] else None))
   except (ValueError,TypeError):reject['unknown_payout_stake_or_void_adjustment']+=1;continue
  else:
   # No ticket-level executable Kalshi ask/fee in this schema. A product of
   # marginal asks is not a combo price. Hit rate remains observable.
   row.update(net=None,cost=None)
  rows.append(row)
 c.close();metrics={}
 for venue in ('Kalshi','Dabble'):
  a=[r for r in rows if r['venue']==venue];by_size={}
  for size in sorted({r['size'] for r in a}):
   u=[r for r in a if r['size']==size];wins=sum(r['hit'] for r in u)
   by_size[str(size)]={'n':len(u),'hits':wins,'hit_rate':wins/len(u),'wilson_descriptive':__import__('research.harness.core',fromlist=['wilson']).wilson(wins,len(u)),
    'note':'Overlapping tickets are dependent; Wilson interval is descriptive only.'}
  metrics[venue]={'by_size':by_size,'pnl':pnl_summary([r for r in a if r['net'] is not None])}
 write_json(out/'paper_tickets.json',{'source_tickets':len(tickets),'accepted':len(rows),'rejected':dict(reject),
  'venues':metrics,'rows':rows,'note':'Saved paper tickets, NOT actual wagers. No compounded independent-leg estimate. Kalshi combo P&L requires captured combo price and fees.'})


def run(out):
 out.mkdir(parents=True,exist_ok=False)
 d=frozen_forecasts(out);print('frozen forecasts',len(d),flush=True)
 captured_kalshi(d,out);paper_tickets(out)
 print('production audit complete',flush=True)

if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);a=p.parse_args();run(a.out)
