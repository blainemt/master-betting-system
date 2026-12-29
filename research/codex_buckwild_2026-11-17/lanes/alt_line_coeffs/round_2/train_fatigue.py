#!/usr/bin/env python3
"""Fit A2 on archived NBA game-line quotes and final box scores, never settlements.
Uses only game lines, excluding the ledger's closed player samples and R803 CBB.
Coverage uses the independent game-lines schedule as a completeness check; it is
never used as a source of historical pregame game timing or quoted probability.
"""
import datetime as dt
import gzip
import hashlib
import json
import math
import re
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo
from forward_logger import ROOT, timestamp, fatigue, team_for_leg
from fit_betas import fit
HERE=Path(__file__).resolve().parent
PT=ZoneInfo('America/Los_Angeles')
UTC=dt.timezone.utc

def main():
    cutoff=dt.datetime(2026,12,3,tzinfo=PT).astimezone(UTC)
    now=dt.datetime.now(UTC)
    if now >= dt.datetime(2026,12,3,tzinfo=PT).astimezone(UTC):
        raise SystemExit('coefficient freeze deadline has passed')
    con=sqlite3.connect('file:'+str(ROOT/'data/master.db')+'?mode=ro',uri=True,timeout=10);con.row_factory=sqlite3.Row
    snaps=sqlite3.connect('file:'+str(ROOT/'data/snapshots.db')+'?mode=ro',uri=True,timeout=10);snaps.row_factory=sqlite3.Row
    ref=sqlite3.connect('file:'+str(ROOT/'data/game_lines.db')+'?mode=ro',uri=True);ref.row_factory=sqlite3.Row
    # 2026-11-06 is the beginning of recorded Kalshi ladders. Game-only,
    # so none of the closed NBA player/prop samples is reused.
    fixtures=[dict(r) for r in ref.execute("SELECT source_event_id,game_date,home,away FROM game_events WHERE sport='NBA' AND season=2026 AND game_date >= '2026-10-21' AND game_date < '2026-12-03'") if r['source_event_id']]
    games={str(r['event_id']):dict(r) for r in con.execute("SELECT event_id,start_utc,home,away,home_abbr,away_abbr,updated_at,completed,home_score,away_score FROM events WHERE league='nba' AND start_utc >= '2026-10-21T00:00:00+00:00' AND start_utc < ?",(cutoff.isoformat(),))}
    rows=[];source_events=set()
    for eid,g in games.items():
        tip=timestamp(g['start_utc'])
        if tip < dt.datetime(2026,11,6,tzinfo=PT).astimezone(UTC) or tip >= cutoff: continue
        if not g['completed'] or g['home_score'] is None or g['away_score'] is None or timestamp(g['updated_at'])<=tip or timestamp(g['updated_at'])>now:continue
        day=tip.astimezone(PT).date()
        seen_tickers=set()
        for q0 in snaps.execute("WITH latest AS (SELECT ticker,max(fetched_at) AS at FROM kalshi_ladder_snapshot INDEXED BY kalshi_ladder_event_time WHERE event_id=? AND fetched_at<=? AND (ticker LIKE 'KXNBASPREAD-%' OR ticker LIKE 'KXNBATOTAL-%') GROUP BY ticker) SELECT k.ticker,k.market,k.yes_ask,k.no_ask,k.yes_ask_size,k.no_ask_size,k.yes_bid_size,k.fetched_at,k.start_utc,k.raw_json FROM latest l CROSS JOIN kalshi_ladder_snapshot k INDEXED BY kalshi_ladder_event_time WHERE k.event_id=? AND k.fetched_at=l.at AND k.ticker=l.ticker AND k.market IN ('SPREAD','TOTAL')",(eid,(tip-dt.timedelta(minutes=30)).isoformat(),eid)):
            q=dict(q0)
            if q['ticker'] in seen_tickers:continue
            seen_tickers.add(q['ticker'])
            decision=timestamp(q['fetched_at'])
            try:
                if timestamp(q['start_utc']) != tip: continue
            except ValueError:continue
            if decision>tip-dt.timedelta(minutes=30):continue
            try: raw=json.loads(q['raw_json'] or '{}')
            except ValueError:continue
            if raw.get('status') not in ('active','open'):continue
            title=raw.get('yes_sub_title','');market=q['market']; yes_team=None
            if market=='SPREAD':
                name,sep,amt=title.partition(' wins by over ')
                if not sep:continue
                yes_team=team_for_leg(q,g,None)
                if not yes_team:continue
                match=re.fullmatch(r'\s*(\d+(?:\.\d+)?)\s+points\s*',amt,re.I)
                if not match:continue
                threshold=float(match.group(1))
                margin=(g['home_score']-g['away_score']) * (1 if yes_team==g['home_abbr'] else -1)
                y=int(margin>threshold)
            else:
                match=re.fullmatch(r'\s*over\s+(\d+(?:\.\d+)?)\s+points\s*',title,re.I)
                if not match:continue
                threshold=float(match.group(1))
                y=int(g['home_score']+g['away_score']>threshold)
            # Keep only the first pregame quote for each exact contract.
            for side in ('yes','no'):
                try: ask=float(q[side+'_ask']); size=q[side+'_ask_size']
                except (ValueError,TypeError):continue
                if side=='no' and size is None:size=q['yes_bid_size']
                if size is None or float(size)<=0 or not .60<=ask<=.95:continue
                team=(yes_team if side=='yes' else (g['away_abbr'] if yes_team==g['home_abbr'] else g['home_abbr'])) if market=='SPREAD' else g['home_abbr']
                full=g['home'] if team==g['home_abbr'] else g['away']
                # Require all independent schedule fixtures for this team from
                # the prior 30 dates to be in the archived master by decision.
                prior=sorted([f for f in fixtures if (f['home']==full or f['away']==full) and day-dt.timedelta(days=30)<=dt.date.fromisoformat(f['game_date'])<day],key=lambda f:f['game_date'],reverse=True)
                needed=[]; found_home=(g['home_abbr']==team)
                for f in prior:
                    if dt.date.fromisoformat(f['game_date'])<day-dt.timedelta(days=6) and found_home: break
                    needed.append(f)
                    if f['home']==full: found_home=True
                if not found_home:continue
                schedule=[];valid=True
                for f in needed:
                    h=games.get(str(f['source_event_id']))
                    if not h or not h['completed'] or timestamp(h['updated_at'])>decision:
                        valid=False;break
                    schedule.append({'start_utc':h['start_utc'],'home_abbr':h['home_abbr'],'away_abbr':h['away_abbr'],'known_at':h['updated_at'],'completed':True})
                if not valid or not needed:continue
                event=dict(g,schedule_complete_since=(day-dt.timedelta(days=6)).isoformat())
                try: feature=fatigue(team,event,schedule,decision)
                except ValueError:continue
                if feature is None:continue
                rows.append({'factor':'A2','side':side,'feature':feature['value'],'base_p':ask,'y':y if side=='yes' else 1-y,
                    'ticker':q['ticker'],'event_id':eid,'tip_utc':tip.isoformat(),'decision_at':decision.isoformat(),
                    'feature_at':max(h['known_at'] for h in schedule),'base_at':decision.isoformat(),
                    'quote_at':decision.isoformat(),'outcome_available_at':g['updated_at'],
                    'schedule_event_ids':[f['source_event_id'] for f in needed],
                    'source_eligible':True,'closed_or_embargoed':False})
                source_events.add(eid)
    result=fit(rows)
    for k in result:
        if not k.startswith('A2_'): result[k]={'status':'NOT_FITTED','n':0,'reason':'eligible input history unavailable'}
    result_doc={'status':'PARTIAL','ridge_lambda':1.0,'fit_started_at':now.isoformat(),
        'training':'Archived NBA game spreads/totals; Nov 6-Dec 2 PT, final scores available at fit time; first admitted ticker/side; observed pregame actual asks; final game scores; schedule as-of and independent completeness cross-check.',
        'excluded':'Closed player samples; CBB R803 and all other sealed cohorts; games without point-in-time complete schedule, quote, and final score.',
        'event_count':len(source_events),'coefficients':result}
    if not any(v['status']=='FITTED' for v in result.values()):raise SystemExit('no eligible fit; no artifact changed')
    training=HERE/'training_rows.jsonl.gz'
    with gzip.open(training,'wt',encoding='utf-8') as f:
        for r in rows: f.write(json.dumps(r,sort_keys=True,allow_nan=False)+'\n')
    result_doc['training_sha256']=hashlib.sha256(training.read_bytes()).hexdigest()
    result_doc['fit_completed_at']=dt.datetime.now(UTC).isoformat()
    out=HERE/'betas.json'
    out.write_text(json.dumps(result_doc,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'status':'PARTIAL','games':len(source_events),'training_legs':len(rows),'fitted':[k for k,v in result.items() if v['status']=='FITTED']}))
if __name__=='__main__':main()
