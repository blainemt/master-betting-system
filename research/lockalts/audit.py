"""Read-only audit of saved extreme claims, exact asks, and large paper tickets.

Run: python3 research/lockalts/audit.py
All source databases are opened mode=ro and query_only. No trading code imported.
"""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
import argparse
import csv
import gzip
import json
import math
import re

import numpy as np

from common import (ROOT, HERE, VERSION, day, now, stamp, norm, market, number, ro,
                    read, write, jsonl, digest, wilson, distance_bin, prob_bin, stats, devig, american)
from tail import fit, certify, unique_games

FLOORS = {'nba': 12., 'nhl': 2., 'nfl': 14., 'cfb': 17., 'cbb': 13., 'mlb': 3.}
SERIES_MARKET = {'PTS': 'player_points', 'REB': 'player_rebounds', 'AST': 'player_assists',
    '3PT': 'player_threes', 'PRA': 'player_points_rebounds_assists', 'PASSYDS': 'player_pass_yds',
    'RUSHYDS': 'player_rush_yds', 'RECYDS': 'player_reception_yds', 'REC': 'player_receptions',
    'GOAL': 'player_goals', 'POINTS': 'player_points', 'SOG': 'player_shots_on_goal',
    'SPREAD': 'spread', 'TOTAL': 'total', 'TEAMTOTAL': 'team_total', 'GAME': 'ml'}


def ticker_info(ticker):
    parts = str(ticker).split('-')
    series = parts[0]
    sport, kind = 'unknown', 'unknown'
    for prefix, league in [('KXNCAAMB','cbb'), ('KXNCAAWB','wbb'), ('KXNCAAF','cfb'),
                           ('KXNBA','nba'), ('KXNHL','nhl'), ('KXNFL','nfl'), ('KXMLB','mlb'), ('KXWNBA','wnba')]:
        if series.startswith(prefix):
            sport = league; kind = SERIES_MARKET.get(series[len(prefix):], 'unknown'); break
    event_date = None
    if len(parts) > 1:
        try: event_date = datetime.strptime(parts[1][:7], '%y%b%d').date().isoformat()
        except ValueError: pass
    return dict(sport=sport, market=kind, ticker_date=event_date,
                ticker_game='-'.join(parts[1:2]), series=series)


def contract(row):
    return '|'.join(str(row.get(k) or '') for k in
                    ('sport','event_id','market','player_key','side','line'))


def normalize(raw, source, events, provenance='saved', issued=None, fallback_p=None):
    ticker = raw.get('ticker') or raw.get('kalshi_ticker') or raw.get('market_ticker')
    ti = ticker_info(ticker) if ticker else {}
    sport = str(raw.get('sport') or raw.get('league') or ti.get('sport') or 'unknown').lower()
    eid = str(raw.get('event_id') or '')
    e = events.get((sport,eid), {})
    mk = market(raw.get('market') or raw.get('kind') or ti.get('market'))
    side = str(raw.get('selection') or raw.get('side') or 'over').lower()
    side = {'more':'over','less':'under'}.get(side,side)
    exchange_side = raw.get('exchange_side') or (side if side in ('yes','no') else 'no' if side=='under' else 'yes')
    if side in ('yes','no'):
        side = 'over' if side=='yes' else 'under'
        if mk == 'spread': side = 'selected_team' if exchange_side=='yes' else 'opponent'
        if mk == 'ml': side = 'selected_team' if exchange_side=='yes' else 'opponent'
    p = next((number(raw[k]) for k in ('model_prob','model_p','p_model','raw_p','raw','p','prob')
              if number(raw.get(k)) is not None), fallback_p)
    if p is None or not .8 <= p <= 1:
        return None
    issued_at = issued or raw.get('issued_at') or raw.get('shown_at') or raw.get('locked_at')
    start = raw.get('start_utc') or e.get('start_utc')
    # Some old live packets use 2099 as an executor bypass sentinel. It is
    # neither a game time nor proof of pregame issuance.
    if start and str(start)[:4].isdigit() and int(str(start)[:4])>=2030:start=e.get('start_utc')
    timing = ('proven_pregame' if stamp(issued_at) is not None and stamp(start) is not None
              and stamp(issued_at)<stamp(start) else 'post_start' if stamp(issued_at) is not None
              and stamp(start) is not None else 'unproven')
    mode = raw.get('mode') or ('live' if 'live' in source.lower() else 'pregame')
    if mode == 'live': timing = 'live'
    player = raw.get('player') or raw.get('who') or ''
    is_prop = mk.startswith('player_') or mk == 'targets6'
    if not is_prop: player = ''
    independent = raw.get('independent_model', True)
    ps = str(raw.get('prob_source') or raw.get('probability_source') or raw.get('model_source') or '')
    if ps and ('market' in ps.lower() or 'book' in ps.lower()) and 'no odds inputs' not in ps.lower():
        independent = False
    if raw.get('market_probability_fallback'): independent = False
    result = str(raw.get('result') or raw.get('grade') or '').lower()
    y = {'win':1,'loss':0,'yes':1,'no':0}.get(result)
    if raw.get('y') in (0,1): y = int(raw['y'])
    actual = number(raw.get('actual'))
    line = number(raw.get('line'))
    mean = number(raw.get('projected_stat') if raw.get('projected_stat') is not None else raw.get('mean'))
    sd = number(raw.get('predictive_sd'))
    margin_sd = number(raw.get('projection_margin_sd'))
    distance = None
    if margin_sd is not None:
        distance = abs(margin_sd) if p >= .5 else -abs(margin_sd)
    elif mean is not None and line is not None and sd is not None and sd>0:
        distance = (mean-line)/sd * (-1 if side=='under' else 1)
    flags = str(raw.get('flags') or '')
    injury = str(raw.get('injury_status') or '')
    elevated = any(s in (flags+' '+injury).lower() for s in ['questionable','out','doubtful','restricted','bench','rookie','cold_start'])
    model_version = str(raw.get('model_version') or raw.get('probability_source') or raw.get('model') or 'unknown')
    # Preserve exact versions: an unrelated later model cannot inherit a certificate.
    date = ti.get('ticker_date') or day(start) or day(issued_at) or 'unknown'
    row = dict(sport=sport,event_id=eid,market=mk,side=side,exchange_side=exchange_side,
        player=player,player_key=norm(player),team=raw.get('team') or '',line=line,p=p,
        issued_at=issued_at or '',start_utc=start,timing=timing,mode=mode,date=date,
        ticker=ticker,source=source,provenance=provenance,model_version=model_version,
        independent_model=independent,y=y,actual=actual,result=result,
        distance_sd=distance,distance_bin=distance_bin(distance),elevated_risk=elevated,
        context_certified=False,event_mapping_certified=bool(e),flags=flags,
        exact_ask=None,book_nv=None,price_claim=number(raw.get('venue_price') or raw.get('price') or raw.get('ask')))
    row['game_key'] = sport+':'+(eid or ti.get('ticker_game') or source)
    row['contract_key'] = contract(row) if eid else f'{ticker}:{exchange_side}' if ticker else contract(row)+'|'+source
    return row


def grade(row, events, actuals, settlements):
    """Prefer exact terminal exchange settlement, then actual statistic/final score."""
    m = settlements.get(row.get('ticker'), {})
    if m.get('status') in ('settled','finalized') and m.get('result') in ('yes','no'):
        value = number(m.get('settlement_value_dollars'))
        if value is None: value = float(m['result']=='yes')
        value = value if row['exchange_side']=='yes' else 1-value
        row['y'] = int(value) if value in (0,1) else None
        row['grade_basis'] = 'exact_public_market_settlement' if value in (0,1) else 'scalar_not_binary'
        return
    if row['result']=='void':
        row['y']=None;row['grade_basis']='saved_void_not_a_success'
        return
    e = events.get((row['sport'],row['event_id']),{})
    value = row['actual']
    if value is None and row['player_key']:
        values = actuals.get((row['sport'],row['event_id'],row['player_key'],row['market']), set())
        if len(values)==1: value = next(iter(values))
    h,a = number(e.get('home_score')),number(e.get('away_score'))
    if row['market'] in ('ml','spread','total') and e.get('completed') and h is not None and a is not None:
        value = h+a if row['market']=='total' else h-a if row['side']=='home' else a-h if row['side']=='away' else None
    y = None
    if value is not None and row['line'] is not None:
        if row['market']=='spread' and row['side'] in ('home','away'):
            score = value+row['line']; y = int(score>0) if score else None
        elif row['market']=='ml' and row['side'] in ('home','away'):
            y = int(value>0) if value else None
        elif row['side'] in ('over','under'):
            y = int(value>row['line']) if row['side']=='over' else int(value<row['line'])
            if value==row['line']: y=None; row['result']='push'
    if y is not None:
        if row['y'] is not None and row['y'] != y: row['grade_conflict']=True
        row['y']=y;row['actual']=value;row['grade_basis']='actual_or_final_score'
    else:
        row['grade_basis']='saved_grade' if row['y'] is not None else 'void_push_pending_or_unsupported'


def extract():
    c=ro('data/master.db')
    events={(r['league'],str(r['event_id'])):dict(r) for r in c.execute('select * from events')}
    picks=[dict(r) for r in c.execute('select * from pick_log where model_prob>=.8')]
    actuals=defaultdict(set)
    for r in c.execute('select league,event_id,player,market,actual from pick_log where actual is not null'):
        r=dict(r)
        if number(r.get('actual')) is not None:
            actuals[(str(r['league']),str(r['event_id']),norm(r['player']),market(r['market']))].add(float(r['actual']))
    candidates=[]; inventory=Counter()
    for r in picks:
        row=normalize(r,'master.pick_log:'+str(r['id']),events,'issued_pick')
        if row: candidates.append(row)
    inventory['pick_log_rows']=c.execute('select count(*) from pick_log').fetchone()[0]
    for r in c.execute('select * from forecasts'):
        raw=dict(r);raw['selection']='over'
        row=normalize(raw,'master.forecasts:'+str(r['id']),events,'locked_forecast')
        if row: candidates.append(row)
    grades={(r['snapshot_id'],r['idx']):r['result'] for r in c.execute('select * from list_grades')}
    for s in c.execute('select * from list_snapshots order by id'):
        rows=json.loads(s['rows_json']);inventory['frozen_list_rows']+=len(rows)
        for i,raw in enumerate(rows):
            raw=dict(raw)
            if not any(number(raw.get(k)) is not None for k in ('model_prob','model_p','p_model','raw_p','p','prob')):
                if str(raw.get('prob_source','')).lower()=='model':raw['model_prob']=raw.get('hit_prob')
                elif number(raw.get('hit_prob')) is not None:
                    raw['model_prob']=raw['hit_prob'];raw['independent_model']=False
            raw['result']=grades.get((s['id'],i),raw.get('result'))
            row=normalize(raw,f'master.list_snapshots:{s["id"]}:{i}',events,'frozen_list',issued=s['created_at'])
            if row:candidates.append(row)
    # Independent decision ledger often lacks athlete identity. Inventory every
    # tail row, and reconcile by timestamp/contract to the named pick records.
    inventory['decision_ledger_tail']=c.execute("select count(*) from p0_ledger where json_extract(payload,'$.p_independent')>=.95").fetchone()[0]
    inventory['decision_ledger_tail_without_player_identity']=c.execute("select count(*) from p0_ledger where json_extract(payload,'$.p_independent')>=.95 and json_extract(payload,'$.athlete_id') is null").fetchone()[0]
    c.close()
    print('issued records normalized',flush=True)
    settlements={}
    path=ROOT/'research/codex_scale_plan_2026-11-04/settlements.json.gz'
    if path.exists():
        data=read(path);settlements=data['markets'];inventory['public_settlement_markets']=len(settlements)
    # Receipt-timed real packets are audit inputs only; never written.
    tickets_path=ROOT/'research/codex_scale_plan_2026-11-04/kalshi_tickets.json'
    times={t['id']:t.get('placed_at') for t in read(tickets_path)} if tickets_path.exists() else {}
    legs_path=ROOT/'research/codex_scale_plan_2026-11-04/kalshi_legs.json.gz'
    if legs_path.exists():
        for i,r in enumerate(read(legs_path)):
            raw=dict(r); raw['model_prob']=r.get('model_p');raw['selection']=r.get('side','yes')
            ti=ticker_info(raw['ticker']);raw['market']=ti['market'];raw['league']=ti['sport']
            meta=settlements.get(raw['ticker'],{})
            raw['line']=number(meta.get('floor_strike'))
            row=normalize(raw,'audited_receipt:'+r['ticket']+':'+str(i),events,'receipt',issued=times.get(r['ticket']))
            if row:candidates.append(row)
    # A parallel game-lines rebuild has recovered older issued JSONL packets.
    # Freeze that read-only extraction once, with its checksum, so subsequent
    # audit reruns cannot silently inherit a changing neighboring experiment.
    archive=ROOT/'research/gamelines_rebuild_2026_11_04/issued_forecasts.parquet'
    saved_archive=HERE/'issued_archive_input.jsonl.gz'
    if not saved_archive.exists() and archive.exists():
        import pyarrow.parquet as pq
        archive_rows=pq.read_table(archive).to_pylist()
        jsonl(saved_archive,archive_rows)
        write(HERE/'issued_archive_provenance.json',dict(source=str(archive.relative_to(ROOT)),
            source_sha256=digest(archive),captured_at=now(),rows=len(archive_rows),
            note='Read-only recovered issued archive. Saved issuance remains required; no independent sample implied.'))
    if saved_archive.exists():
        with gzip.open(saved_archive,'rt') as stream:
            for i,line in enumerate(stream):
                r=json.loads(line)
                r.update(event_id=r.get('gid'),mode=r.get('phase') or 'pregame',result=r.get('outcome'),
                    independent_model=r.get('source_type')=='model',
                    exchange_side='no' if r.get('complement') else 'yes')
                row=normalize(r,'recovered_issued_archive:'+str(i),events,'recovered_issued_archive')
                if row:candidates.append(row)
    # Saved research candidates preserve extreme claims even when issue timing
    # cannot be proven. Their capture timestamps alone are NOT issuance proof.
    files=[]
    for p in sorted((ROOT/'research').rglob('*.json')):
        if p.is_relative_to(HERE) or not (p.name.startswith(('chosen_','cands','candidates','legs_'))):continue
        if p.stat().st_size>30_000_000:continue
        files.append(p)
        try:
            data=read(p);rows=data if isinstance(data,list) else data.get('legs',data.get('candidates',[])) if isinstance(data,dict) else []
        except (ValueError,OSError): inventory['unreadable_candidate_files']+=1;continue
        if not isinstance(rows,list):continue
        for i,raw in enumerate(rows):
            if not isinstance(raw,dict):continue
            row=normalize(raw,str(p.relative_to(ROOT))+':'+str(i),events,'saved_candidate')
            if row:candidates.append(row)
    inventory['candidate_files_scanned']=len(files)
    # PMFs have no finite line claim. Inventory them without fabricating past
    # picks by generating easy synthetic thresholds after the outcomes.
    pmf_files=[]
    for p in sorted((ROOT/'data/predictions').glob('*.json')):
        try:
            d=read(p);n=len(d.get('players',{}));pmf_files.append(dict(path=str(p.relative_to(ROOT)),sha256=digest(p),players=n,generated=d.get('generated'),line_claims='not invented from PMFs'))
        except (ValueError,OSError):continue
    write(HERE/'pmf_inventory.json',pmf_files)
    # All other research prediction exports are separately inventoried; they
    # are experiments/reconstructions, not extra prospectively issued claims.
    exports=[]
    for p in sorted((ROOT/'research').rglob('*')):
        if p.is_file() and not p.is_relative_to(HERE) and any(w in p.name.lower() for w in ('forecast','prediction','graded')) and p.suffix in ('.json','.gz','.parquet','.csv'):
            exports.append(dict(path=str(p.relative_to(ROOT)),bytes=p.stat().st_size,classification='research_export_not_pooled_with_issued_forecasts'))
    write(HERE/'research_export_inventory.json',exports)
    for row in candidates:grade(row,events,actuals,settlements)
    inventory['all_claim_rows_ge80']=len(candidates)
    inventory['all_claim_rows_ge95']=sum(r['p']>=.95 for r in candidates)
    inventory['source_categories']=dict(Counter(r['provenance'] for r in candidates))
    # Earliest 95% claim per physical contract; otherwise earliest >=80 claim.
    # Prioritize proven issuance over an untimed reconstruction of that claim.
    candidates.sort(key=lambda r:(r['timing']!='proven_pregame',r['p']<.95,r['issued_at'],r['source']))
    seen={}
    for row in candidates:seen.setdefault(row['contract_key'],row)
    unique=list(seen.values())
    inventory['unique_contracts_ge80']=len(unique)
    inventory['grade_conflicts']=sum(bool(r.get('grade_conflict')) for r in candidates)
    jsonl(HERE/'claims.jsonl.gz',candidates)
    return unique,events,inventory


def match_prices(rows,events,inventory):
    """Exact contract, same/earlier timestamp, maximum 30-minute quote age."""
    from bisect import bisect_right
    c=ro('data/snapshots.db')
    ladders=defaultdict(list);bycontract=defaultdict(list);coverage=Counter()
    wanted_tickers={r['ticker'] for r in rows if r.get('ticker')}
    wanted_keys={(r['sport'],r['event_id'],r['market'],r['player_key'],r['line']) for r in rows}
    wanted_events={r['event_id'] for r in rows if r['event_id']}
    time_cache={}
    def cached_stamp(value):
        if value not in time_cache:time_cache[value]=stamp(value)
        return time_cache[value]
    aliases={'NO':'NOP','NY':'NYK','GS':'GSW','SA':'SAS','UTAH':'UTA','WSH':'WAS','PHO':'PHX'}
    def abbr(x):return aliases.get(str(x).upper(),str(x).upper())
    for r in c.execute("select id,league,event_id,ticker,market,player,line,yes_ask,no_ask,yes_ask_size,no_ask_size,fetched_at,json_extract(raw_json,'$.floor_strike') strike from kalshi_ladder_snapshot"):
        r=dict(r);coverage[(r['league'],market(r['market']))]+=1
        if r['ticker'] not in wanted_tickers and str(r['event_id']) not in wanted_events:continue
        ts=cached_stamp(r['fetched_at'])
        if ts is None:continue
        if r['ticker'] in wanted_tickers:ladders[r['ticker']].append((ts,r))
        if not r['event_id']:continue
        mk=market(r['market']);eid=str(r['event_id']);e=events.get((r['league'],eid),{})
        if mk.startswith('player_') or mk=='total':
            for side in ('over','under'):
                k=(r['league'],eid,mk,norm(r['player']) if mk.startswith('player_') else '',side,r['line'])
                if (k[0],k[1],k[2],k[3],k[5]) in wanted_keys:bycontract[k].append((ts,r,'yes' if side=='over' else 'no'))
        elif mk=='spread' and e:
            suffix=r['ticker'].split('-')[-1];selected=re.match(r'[A-Z]+',suffix)
            if not selected:continue
            target=selected.group();home=abbr(e.get('home_abbr'));away=abbr(e.get('away_abbr'))
            selectedside='home' if abbr(target)==home else 'away' if abbr(target)==away else None
            if not selectedside:continue
            strike=number(r['strike'])
            if strike is None:continue
            for side,line,exchange in [(selectedside,-strike,'yes'),('away' if selectedside=='home' else 'home',strike,'no')]:
                if (r['league'],eid,mk,'',line) in wanted_keys:bycontract[(r['league'],eid,mk,'',side,line)].append((ts,r,exchange))
    for values in ladders.values():values.sort(key=lambda v:v[0])
    for values in bycontract.values():values.sort(key=lambda v:v[0])
    # Read sportsbook pairs once. Never treat a one-sided quote as no-vig.
    books=defaultdict(dict)
    for r in c.execute("select id,source,league,event_id,market,player,selection,line,price,fetched_at from line_snapshot where lower(source) not like '%kalshi%' and lower(source) not like '%dabble%'"):
        r=dict(r);side=r['selection'].lower();mk=market(r['market'])
        if side not in ('over','under','home','away'):continue
        # Both spread sides share a HOME handicap key; selected away has its
        # sign inverted. Opposite signed rungs must be paired, never +3/+3.
        canonical_line=-r['line'] if mk=='spread' and side=='away' and r['line'] is not None else r['line']
        wanted_line=r['line']
        if (r['league'],str(r['event_id']),mk,norm(r['player']),wanted_line) not in wanted_keys and (r['league'],str(r['event_id']),mk,norm(r['player']),-wanted_line if wanted_line is not None else None) not in wanted_keys:continue
        k=(r['league'],str(r['event_id']),mk,norm(r['player']),canonical_line,r['source'],r['fetched_at'])
        books[k][side]=r['price']
    bookpairs=defaultdict(list)
    for k,sides in books.items():
        for first,second in [('over','under'),('under','over'),('home','away'),('away','home')]:
            if first not in sides or second not in sides:continue
            q=devig(sides[first],sides[second])
            ts=cached_stamp(k[-1])
            if q is not None and ts is not None:
                selected_line=-k[4] if k[2]=='spread' and first=='away' and k[4] is not None else k[4]
                key=(k[0],k[1],k[2],k[3],first,selected_line);bookpairs[key].append((ts,q,k[5],sides[first],sides[second]))
    for values in bookpairs.values():values.sort(key=lambda v:v[0])
    for row in rows:
        ts=stamp(row['issued_at'])
        if ts is None:continue
        series=ladders.get(row['ticker'],[]) if row.get('ticker') else []
        if series:
            index=bisect_right([x[0] for x in series],ts)-1
            if index>=0 and 0<=ts-series[index][0]<=1800:
                qt,r=series[index];exchange=row['exchange_side']
                ask=number(r[exchange+'_ask'])
                if ask is not None and 0<ask<1:
                    row.update(exact_ask=ask,ask_at=r['fetched_at'],ask_age_seconds=ts-qt,
                        quote_id=r['id'],quote_basis='exact_ticker_snapshot',ask_size=number(r[exchange+'_ask_size']))
        k=(row['sport'],row['event_id'],row['market'],row['player_key'],row['side'],row['line'])
        series=bycontract.get(k,[])
        if row['exact_ask'] is None and series:
            index=bisect_right([x[0] for x in series],ts)-1
            if index>=0 and 0<=ts-series[index][0]<=1800:
                qt,r,exchange=series[index];ask=number(r[exchange+'_ask'])
                if ask is not None and 0<ask<1:
                    row.update(exact_ask=ask,ask_at=r['fetched_at'],ask_age_seconds=ts-qt,
                        quote_id=r['id'],quote_basis='exact_contract_snapshot',ticker=r['ticker'],
                        exchange_side=exchange,ask_size=number(r[exchange+'_ask_size']))
        pairs=bookpairs.get(k,[])
        if pairs:
            index=bisect_right([x[0] for x in pairs],ts)-1
            if index>=0 and 0<=ts-pairs[index][0]<=1800:
                qt,q,book,price,opposite=pairs[index]
                row.update(book_nv=q,book=book,book_price=price,book_opposite_price=opposite,
                           book_at=datetime.fromtimestamp(qt,timezone.utc).isoformat())
    c.close()
    print('price matching: exact asks and sportsbook pairs joined',flush=True)
    inventory['ladder_coverage']=[dict(sport=k[0],market=k[1],snapshots=v) for k,v in sorted(coverage.items())]
    inventory['exact_ask_matches_ge80']=sum(r['exact_ask'] is not None for r in rows)
    inventory['paired_sportsbook_matches_ge80']=sum(r['book_nv'] is not None for r in rows)
    inventory['sportsbook_pair_groups']=len(books)
    # game_lines and odds_hist are primary odds sources too, inventoried with
    # timestamp restrictions. Their historical prices cannot be backdated.
    for db,table in [('data/game_lines.db','game_lines'),('data/raw/gap_capture/game_lines.sqlite3','game_lines')]:
        con=ro(db)
        inventory[db]=[dict(r) for r in con.execute(f'select sport,market,count(*) rows,sum(price_assumed) assumed,min(game_date) first,max(game_date) last from {table} group by 1,2')]
        source_events={r['event_key']:str(r['source_event_id']) for r in con.execute('select event_key,source_event_id from game_events')}
        actual_pairs=0;retrospective=0
        indexed_rows=defaultdict(list)
        for row in rows:
            if row['book_nv'] is None:
                indexed_rows[(row['sport'],row['event_id'],row['market'],row['side'],row['line'])].append(row)
        for raw in con.execute('select * from game_lines where price_assumed=0'):
            r=dict(raw);mk=market(r['market']);sport=r['sport'].lower();eid=source_events.get(r['event_key'],'')
            ts=cached_stamp(r['fetched_at'])
            if ts is None:continue
            if 'unverified' in str(r.get('closing_status')):retrospective+=1;continue
            for side,first,second in [('over','over_price','under_price'),('under','under_price','over_price'),('home','home_price','away_price'),('away','away_price','home_price')]:
                if mk=='total' and side in ('home','away') or mk!='total' and side in ('over','under'):continue
                line=-r['line'] if mk=='spread' and side=='away' and r['line'] is not None else r['line']
                q=devig(r[first],r[second])
                if q is None:continue
                for row in indexed_rows.get((sport,eid,mk,side,line),[]):
                    if row['book_nv'] is not None:continue
                    issue=stamp(row['issued_at'])
                    if issue is not None and 0<=issue-ts<=1800:
                        row.update(book_nv=q,book=r['book_or_source'],book_price=r[first],book_opposite_price=r[second],book_at=r['fetched_at'],book_source=db);actual_pairs+=1
        inventory[db+'_matched_pairs']=actual_pairs
        inventory[db+'_unverified_timing_rows_excluded']=retrospective
        con.close()
    con=ro('data/odds_hist.db')
    inventory['odds_hist']=[dict(r) for r in con.execute('select sport,market,count(*) rows,min(snapshot_ts) first,max(snapshot_ts) last from prop_lines group by 1,2')]
    # Exact paired old prop lines can extend comparisons without synthetic alts.
    hist=defaultdict(list)
    for r in con.execute('select * from prop_lines'):
        r=dict(r);sport={'basketball_nba':'nba','icehockey_nhl':'nhl','americanfootball_nfl':'nfl'}.get(r['sport'],r['sport'])
        if (sport,str(r['event_id']),market(r['market']),norm(r['player']),r['line']) not in wanted_keys:continue
        for side,first,second in [('over','over_price','under_price'),('under','under_price','over_price')]:
            q=devig(r[first],r[second]);ts=stamp(r['snapshot_ts'])
            if q is not None and ts is not None:hist[(sport,str(r['event_id']),market(r['market']),norm(r['player']),side,r['line'])].append((ts,q,r['book'],r[first],r[second]))
    for v in hist.values():v.sort(key=lambda x:x[0])
    for row in rows:
        if row['book_nv'] is not None:continue
        k=(row['sport'],row['event_id'],row['market'],row['player_key'],row['side'],row['line'])
        values=hist.get(k,[]);ts=stamp(row['issued_at'])
        if not values or ts is None:continue
        i=bisect_right([v[0] for v in values],ts)-1
        if i>=0 and 0<=ts-values[i][0]<=1800:
            qt,q,book,price,opp=values[i];row.update(book_nv=q,book=book,book_price=price,book_opposite_price=opp,book_at=datetime.fromtimestamp(qt,timezone.utc).isoformat())
    con.close()


def group_report(rows):
    out=[]
    for dim in ('all','sport','market','side','distance_bin','probability_bin','sport_market_side','sport_market_side_distance','timing','independent_model','model_version','date'):
        groups=defaultdict(list)
        for row in rows:
            if row['p']<.95:continue
            value = ('all' if dim=='all' else prob_bin(row['p']) if dim=='probability_bin' else
                     '|'.join(row[k] for k in ('sport','market','side')) if dim=='sport_market_side' else
                     '|'.join(row[k] for k in ('sport','market','side','distance_bin')) if dim=='sport_market_side_distance' else str(row[dim]))
            groups[value].append(row)
        for key,group in sorted(groups.items()):
            s=stats(group);s.update(dimension=dim,value=key,claims=len(group),ungraded=len(group)-s['n'],
                voids=sum(r['result']=='void' for r in group),pushes=sum(r['result']=='push' for r in group),
                game_representative=stats(unique_games([r for r in group if r['y'] in (0,1)])))
            out.append(s)
    return out


def price_report(rows):
    out=[]
    for name,predicate in [
        ('all_saved_95_exact_85_93',lambda r:r['p']>=.95 and r['exact_ask'] is not None and .85<=r['exact_ask']<=.93),
        ('proven_independent_95_exact_85_93',lambda r:r['p']>=.95 and r['timing']=='proven_pregame' and r['independent_model'] and r['exact_ask'] is not None and .85<=r['exact_ask']<=.93),
        ('proven_independent_97_exact_85_93',lambda r:r['p']>=.97 and r['timing']=='proven_pregame' and r['independent_model'] and r['exact_ask'] is not None and .85<=r['exact_ask']<=.93),
        ('corrected_97_exact_85_93',lambda r:r.get('corrected_p',0)>=.97 and r['exact_ask'] is not None and .85<=r['exact_ask']<=.93),
        ('proven_independent_95_sportsbook_nv_85_93',lambda r:r['p']>=.95 and r['timing']=='proven_pregame' and r['independent_model'] and r['book_nv'] is not None and .85<=r['book_nv']<=.93)]:
        selected=[r for r in rows if predicate(r)];scored=[r for r in selected if r['y'] in (0,1)]
        s=stats(selected);s.update(cohort=name,claims=len(selected))
        asks=[r for r in scored if r['exact_ask'] is not None]
        s.update(mean_ask=sum(r['exact_ask'] for r in asks)/len(asks) if asks else None,
                 realized_probability_edge=sum(r['y']-r['exact_ask'] for r in asks)/len(asks) if asks else None,
                 realized_unit_contract_pnl=sum(r['y']-r['exact_ask'] for r in asks),
                 realized_equal_stake_roi=sum(r['y']/r['exact_ask']-1 for r in asks)/len(asks) if asks else None,
                 fee_basis='gross before unknown historical fees; not executable ROI',
                 mean_book_nv=sum(r['book_nv'] for r in scored if r['book_nv'] is not None)/sum(r['book_nv'] is not None for r in scored) if any(r['book_nv'] is not None for r in scored) else None)
        out.append(s)
    return out


def simulations(rows,registry):
    rng=np.random.default_rng(381991);out=[]
    for cohort in ('raw97_diagnostic','certified97'):
        eligible=[r for r in rows if r['timing']=='proven_pregame' and r['independent_model']
                  and r['y'] in (0,1) and r['exact_ask'] is not None and .85<=r['exact_ask']<=.93
                  and r['p']>=.97]
        if cohort=='certified97':
            from tail import cell
            eligible=[r for r in eligible if registry['cells'].get(cell(r),{}).get('certified')]
        bydate=defaultdict(list)
        for r in eligible:bydate[r['date']].append(r)
        for size in (20,40,60,100):
            hits=0;trials=0;factors=[];profits={str(d):[] for d in (.8,.85,.9)}
            supported_dates=[];candidate_tickets=[]
            for date,group in sorted(bydate.items()):
                # One deterministic raw-probability-ranked leg per game. No
                # duplicated draws, future dates, or stitching of small slates.
                pergame={}
                for r in sorted(group,key=lambda x:(-x['p'],x['contract_key'])):pergame.setdefault(r['game_key'],r)
                pool=list(pergame.values())
                if len(pool)<size:continue
                supported_dates.append(date)
                for _ in range(500):
                    chosen=[pool[i] for i in rng.choice(len(pool),size,replace=False)]
                    hit=int(all(r['y']==1 for r in chosen));pa=math.prod(r['exact_ask'] for r in chosen)
                    hits+=hit;trials+=1;factors.append(1/pa)
                    for discount in (.8,.85,.9):profits[str(discount)].append(hit*discount/pa-1)
                    candidate_tickets.append((date,hit,1/pa))
            out.append(dict(cohort=cohort,legs=size,supported_dates=supported_dates,eligible_legs=len(eligible),
                resampled_tickets=trials,hits=hits,hit_rate=hits/trials if trials else None,
                independent_sample_size=len(supported_dates),wilson95=None,
                interval_note='Resampled overlapping tickets are dependent. No binomial CI over the 500 draws.',
                posted_multiplier_median=float(np.median(factors)) if factors else None,
                mean_gross_roi_by_payout_retention={k:float(np.mean(v)) if v else None for k,v in profits.items()},
                status='historical_outcome_resampling' if trials else 'unsupported: not enough distinct same-date games'))
    # Explicitly illustrative math, not historical performance or certificates.
    math_rows=[]
    for p in (.97,.98,.99):
        for price in (.85,.89,.93):
            for n in (20,40,60,100):
                math_rows.append(dict(p=p,ask=price,legs=n,independent_hit_probability=p**n,
                    dependence_free_lower=max(0.,1-n*(1-p)),dependence_free_upper=p,
                    posted_multiplier=price**(-n),maker80_multiplier=.8*price**(-n),
                    iid_beta_mixture_hit_probability={str(rho):float(__import__('scipy').special.beta(p*(1/rho-1)+n,(1-p)*(1/rho-1))/__import__('scipy').special.beta(p*(1/rho-1),(1-p)*(1/rho-1))) for rho in (.01,.05)}))
    return dict(historical=out,illustrative_only=math_rows,
        maker_discount='Multiply gross posted payout ONCE by .80/.85/.90, never once per leg. Unknown parent fees excluded.',
        dependence='Actual same-date outcomes preserve realized game-script dependence. Minimum one game per leg; larger slates never manufactured.')


def run():
    print('extracting issued claims and research inventory',flush=True)
    rows,events,inventory=extract()
    print('matching strictly prior exact prices',len(rows),flush=True)
    match_prices(rows,events,inventory)
    fits,tail_summary,eligible=fit(rows)
    registry=certify(eligible,fits)
    reports=group_report(rows);prices=price_report(rows);sim=simulations(rows,registry)
    jsonl(HERE/'contracts.jsonl.gz',rows)
    write(HERE/'inventory.json',inventory);write(HERE/'tail_groups.json',reports)
    write(HERE/'tail_model.json',dict(version=VERSION,generated_at=now(),families=fits,split_summary=tail_summary))
    write(HERE/'certificates.json',registry);write(HERE/'price_results.json',prices)
    write(HERE/'parlays.json',sim)
    write(HERE/'audit_manifest.json',dict(marker=VERSION,generated_at=now(),
        sources={str(p.relative_to(ROOT)):digest(p) for p in [
            ROOT/'research/codex_scale_plan_2026-11-04/settlements.json.gz',
            ROOT/'research/codex_scale_plan_2026-11-04/kalshi_legs.json.gz',
            ROOT/'research/codex_scale_plan_2026-11-04/kalshi_tickets.json'] if p.exists()},
        database_access='mode=ro; PRAGMA query_only=ON. Different source databases are not an atomic joint snapshot.',
        outputs={p.name:digest(p) for p in HERE.glob('*.json*') if p.name not in ('audit_manifest.json','initial_state.json')},
        correction='Scalar Student-t/inflation/adverse-regime correction; no claim of a validated physical injury/minutes model.'))
    print(json.dumps(dict(unique_contracts=len(rows),tail=sum(r['p']>=.95 for r in rows),certified=registry['certified_count'])),flush=True)


if __name__=='__main__':
    run()
