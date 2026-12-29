"""Immutable weekend football PAPER report. 0=written, 3=no inputs, 5=invalid."""
import argparse
from datetime import date, datetime, timedelta, timezone
import json
import math
from pathlib import Path
import subprocess
import sys
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from feeds.football_boards import Cache, dabble, kalshi
from feeds.dabble_board import norm
from engine.injury_gate import load as injury_load
from engine.pregame import pregame
from list_guard import safe_write
PT = ZoneInfo('America/Los_Angeles')
RUN = ROOT / 'research/loop_runs/nflcfb_2026-10-30'


def weekend(today=None):
    today = today or datetime.now(PT).date()
    saturday = today + timedelta(days=(5-today.weekday()) % 7)
    return saturday.isoformat(), [(saturday+timedelta(days=i)).isoformat() for i in (1,2)]


def probability(dist, line):
    """Strict over/under; integer strikes abstain until explicit push settlement exists."""
    if not math.isfinite(line) or line % 1 != .5: return None
    if dist.get('pmf'):
        pmf = dist['pmf']
        if any(not math.isfinite(p) or p < 0 for p in pmf) or abs(sum(pmf)-1) > .002: return None
        return max(0.,min(1.,1-sum(pmf[:max(0,math.floor(line)+1)])))
    q = dist.get('quantiles')
    if q and all(math.isfinite(v) for v in q) and q == sorted(q):
        # Match the current serving decoder; do not interpolate a new untested CDF.
        if line<q[0] or line>=q[-1]: return None
        n=len(q);below=sum(v<=line for v in q)
        return max(.5/(n+1),min(1-.5/(n+1),1-(below+.5)/(n+1)))
    return None


def incumbent_probability(dist, line, side='over'):
    reference=dist.get('model_incumbent',dist)
    prob=probability(reference,line) if isinstance(reference,dict) else None
    return None if prob is None else prob if side=='over' else 1-prob


def gate(league, market, family):
    path = RUN / ('N_GATE.json' if league == 'nfl' else 'C_GATE.json')
    if not path.exists(): return False
    try: doc = json.loads(path.read_text())
    except (ValueError,OSError): return False
    return any(r.get('market') == market and r.get('family') == family and r.get('decision') in ('PROMOTED','go')
               and r.get('evidence') and (ROOT/r['evidence']).is_file() for r in doc.get('markets', []))


def prediction(league, day, now, notes):
    path = ROOT / f'data/predictions/{league}_{day}.json'
    def fresh():
        candidates=[]
        for candidate in path.parent.glob(f'{league}_{day}*.json'):
            try:
                doc=json.loads(candidate.read_text())
                issued=datetime.fromisoformat(doc['generated'].replace('Z','+00:00'))
                script=ROOT/f'models/v2/{league}/predict_daily.py'
                if script.exists() and script.stat().st_mtime>issued.timestamp(): continue
                age=(datetime.now(timezone.utc)-issued).total_seconds()
                if 0<=age<=20*3600 and doc.get('date')==day and doc.get('league')==league:
                    candidates.append((issued,candidate,doc))
            except (OSError,ValueError,KeyError,TypeError): continue
        if not candidates: return None
        _,candidate,doc=max(candidates,key=lambda x:x[0])
        return dict(doc,prediction_source_path=str(candidate.relative_to(ROOT)))
    doc = fresh()
    if doc is None:
        script = ROOT / f'models/v2/{league}/predict_daily.py'
        if script.exists():
            try:
                cmd = [sys.executable,str(script),'--date',day]
                if league == 'nfl':
                    # Bugs Dec 9: NFL goes through the freshness gate (stale snaps were filled with 0; Issues 73a6955b1).
                    # Check-only: cron refreshes inputs every 4h; a stale input aborts (rc 3) and the slate abstains.
                    cmd = [sys.executable,str(ROOT/'scripts/nfl_predict_gated.py'),'--date',day,'--no-refresh']
                result = subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=240)
                notes.append(f'{league} {day} predictor rc={result.returncode}: {(result.stdout+result.stderr)[-1600:]}')
            except subprocess.TimeoutExpired: notes.append(f'{league} {day} predictor timed out')
        else: notes.append(f'{league} predictor unavailable')
        doc = fresh()
    if doc is None: notes.append(f'{league} {day}: no fresh prediction; abstain')
    return doc or {}


def refresh(cache, dates):
    games, injuries = [], []
    for lg, days in dates.items():
        slug = 'nfl' if lg == 'nfl' else 'college-football'
        base = f'https://site.api.espn.com/apis/site/v2/sports/football/{slug}'
        injuries.append(dict(league=lg, **cache.get(base+'/injuries')))
        for day in days:
            receipt = cache.get(base+'/scoreboard?dates='+day.replace('-','')+'&limit=1000'+('&groups=80' if lg=='cfb' else ''))
            doc = dict(receipt['data'],_fetched_at=receipt.get('fetched_at'))
            for e in doc.get('events', []):
                comps = e.get('competitions', [{}])[0]
                game = dict(league=lg, date=day, event_id=e['id'], game=e.get('name'), start_utc=e.get('date'), fetched_at=doc.get('_fetched_at'), state=e.get('status',{}).get('type',{}).get('state'), competitors=comps.get('competitors'), odds=comps.get('odds',[]), venue=comps.get('venue',{}))
                games.append(game)
                coords = game['venue'].get('address',{})
                lat, lon = coords.get('latitude'), coords.get('longitude')
                if lat is None:
                    venue = cache.get(f'https://sports.core.api.espn.com/v2/sports/football/leagues/{slug}/venues/{game["venue"].get("id", "unknown")}')['data']
                    lat,lon = venue.get('latitude'),venue.get('longitude')
                if lat is None:
                    from urllib.parse import urlencode
                    city=coords.get('city')
                    if city:
                        locations=cache.get('https://geocoding-api.open-meteo.com/v1/search?'+urlencode(dict(name=city,count=10,language='en',format='json')))['data'].get('results',[])
                        # A US city centroid is only a labeled venue-weather proxy.
                        state=coords.get('state','')
                        state_names={'MA':'Massachusetts','TX':'Texas','CA':'California','FL':'Florida','NY':'New York','PA':'Pennsylvania','OH':'Ohio','MI':'Michigan','NC':'North Carolina','SC':'South Carolina','GA':'Georgia','AL':'Alabama','LA':'Louisiana','MS':'Mississippi','TN':'Tennessee','KY':'Kentucky','AR':'Arkansas','OK':'Oklahoma','MO':'Missouri','KS':'Kansas','IA':'Iowa','WI':'Wisconsin','MN':'Minnesota','NE':'Nebraska','IN':'Indiana','IL':'Illinois','MD':'Maryland','VA':'Virginia','WV':'West Virginia','NJ':'New Jersey','CT':'Connecticut','RI':'Rhode Island','NV':'Nevada','AZ':'Arizona','CO':'Colorado','UT':'Utah','NM':'New Mexico','ID':'Idaho','MT':'Montana','WA':'Washington','OR':'Oregon','HI':'Hawaii','WY':'Wyoming','ND':'North Dakota','SD':'South Dakota','ME':'Maine','NH':'New Hampshire','VT':'Vermont','DE':'Delaware','DC':'District of Columbia'}
                        locations=[l for l in locations if l.get('country_code')=='US' and l.get('admin1')==state_names.get(state,state)]
                        if len(locations)==1:
                            lat,lon=locations[0]['latitude'],locations[0]['longitude']
                            game['weather_location_note']='Verified city/state centroid proxy, not stadium coordinates'
                weather_day=datetime.fromisoformat(game['start_utc'].replace('Z','+00:00')).astimezone(timezone.utc).date().isoformat()
                if game['venue'].get('indoor') is True:
                    game['weather']={'applicable':False,'reason':'Venue marked indoor; roof opening status unverified'}
                elif lat is not None and lon is not None:
                    game['weather'] = cache.get(f'https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&hourly=temperature_2m,precipitation_probability,wind_speed_10m,wind_gusts_10m&start_date={weather_day}&end_date={weather_day}&timezone=UTC')['data']
                else: game['weather_missing'] = 'No verified stadium coordinates'
    return games, injuries


def calls(board, predictions, dates, evidence, now):
    rows=[]
    for b in board:
        if b.get('stat') not in ('pass_yds','rush_yds','reception_yds','receptions','pass_tds'): continue
        lg=b['league']
        try: day=datetime.fromisoformat(b['start_utc'].replace('Z','+00:00')).astimezone(PT).date().isoformat()
        except (ValueError,TypeError,KeyError): continue
        if day not in dates[lg]: continue
        p=predictions.get((lg,day),{}).get('players',{}).get(norm(b['player']),{})
        market='player_'+b['stat']; dist=p.get('markets',{}).get(market,{})
        over=probability(dist,float(b['line']))
        for side in ('over','under'):
            if not b.get(side): continue
            prob = None if over is None else over if side=='over' else 1-over
            price=b.get(side+'_price')
            # Dabble multipliers are not standalone decimal sportsbook odds.
            row=dict(b, market=market, team=p.get('team'), selection=side, call='More' if side=='over' else 'Less', model=prob, model_incumbent=incumbent_probability(dist,float(b['line']),side), break_even=None, gap=None,
                     price_note='Entry-format payout needed; per-selection multiplier is not standalone break-even',
                     family=dist.get('family'), inputs=dist.get('inputs',p.get('inputs',{})), distribution=dist, eligible=False)
            row=evidence.annotate(row)
            reasons=[]
            if dist.get('admitted_to_picks') is False: reasons.append('Model explicitly research only')
            if prob is None: reasons.append('No supported fresh exact-strike model')
            if not gate(lg,market,dist.get('family')): reasons.append('No N/C market-family promotion gate')
            if not pregame(row,now): reasons.append('Not verified pregame')
            if not row.get('injury_soft_ok'): reasons.append('Injury gate not cleared')
            reasons.append('Dabble entry payout/break-even unspecified')
            row['research_reasons']=reasons
            rows.append(row)
    return rows


def kalshi_calls(markets, predictions, games, evidence, now):
    from recorder.kalshi_alt import parse_market, SERIES
    from picks import conflicting
    rows=[];eligible=[]
    for raw in markets:
        series=raw.get('series','')
        lg='nfl' if series.startswith('KXNFL') else 'cfb'
        if series in SERIES.get(lg,{}):
            parsed=parse_market(raw,series)
        else:
            # Reuse the exact >= settlement parser via a local CFB-to-NFL family alias.
            suffix=series.removeprefix('KXNCAAF').removeprefix('KXCFB')
            alias='KXNFL'+suffix
            parsed=parse_market(raw,alias) if lg=='cfb' and alias in SERIES['nfl'] else None
        if not parsed or not parsed.get('player'): continue
        market=parsed['market'].removeprefix('PROP:')
        candidates=[]
        for (plg,day),pred in predictions.items():
            if plg!=lg: continue
            player=pred.get('players',{}).get(norm(parsed['player']))
            if not player: continue
            for game in games:
                if game['league']!=lg or game['date']!=day: continue
                competitors=game.get('competitors') or []
                teams=[c.get('team',{}) for c in competitors]
                if not any(t.get('abbreviation')==player.get('team') for t in teams): continue
                # Require BOTH team identities, the ET date and the NFL ticker team codes.
                import re
                title=norm(raw.get('event_title',''))
                def named(team):
                    aliases=[team.get(k) for k in ('displayName','location','name','shortDisplayName')]
                    return any(v and re.search(r'(?<!\w)'+re.escape(norm(v))+r'(?!\w)',title) for v in aliases)
                if len(teams)!=2 or not all(named(t) for t in teams): continue
                token=datetime.fromisoformat(game['start_utc'].replace('Z','+00:00')).astimezone(ZoneInfo('America/New_York')).strftime('%y%b%d').upper()
                event_ticker=raw.get('event_ticker','')
                if token not in event_ticker: continue
                if lg=='nfl':
                    aliases={'LAR':('LAR','LA'),'WSH':('WSH','WAS'),'JAX':('JAX','JAC')}
                    matchup=event_ticker.split(token,1)[-1]
                    if not all(any(code in matchup for code in aliases.get(t.get('abbreviation'),(t.get('abbreviation') or 'MISSING',))) for t in teams): continue
                candidates.append((game,player))
        game,player=candidates[0] if len(candidates)==1 else ({},{})
        dist=player.get('markets',{}).get(market,{})
        prob=probability(dist,parsed['line']) if game else None
        ask=parsed.get('yes_ask')
        row=dict(league=lg,source='kalshi',ticker=raw['ticker'],event_id=game.get('event_id'),start_utc=game.get('start_utc'),state=game.get('state'),player=parsed['player'],team=player.get('team'),market=market,line=parsed['line'],selection='over',call='YES',model=prob,model_incumbent=incumbent_probability(dist,parsed['line']),break_even=ask,gap=prob-ask if prob is not None and ask is not None else None,family=dist.get('family'),inputs=dist.get('inputs',player.get('inputs',{})),distribution=dist,eligible=False)
        row=evidence.annotate(row);reasons=[]
        if dist.get('admitted_to_picks') is False: reasons.append('Model explicitly research only')
        if not game: reasons.append('Event/team/date mapping not certified')
        if prob is None: reasons.append('No supported fresh exact-strike prediction')
        if not gate(lg,market,dist.get('family')): reasons.append('No N/C promotion gate')
        if ask is None or not 0<ask<1 or prob is None or prob<=ask: reasons.append('No positive model-price gap')
        if not pregame(row,now): reasons.append('Not verified pregame')
        if not row.get('injury_soft_ok'): reasons.append('Injury gate not cleared')
        if any(conflicting(row,r) or (row.get('event_id')==r.get('event_id')) for r in eligible): reasons.append('Same-event/team conflict')
        row['research_reasons']=reasons;row['eligible']=not reasons
        if row['eligible']: eligible.append(row)
        rows.append(row)
    return rows,eligible


def espn_quotes(games, now):
    """Normalize free scoreboard game quotes; ESPN close slot means current receipt."""
    import re
    rows=[]
    for game in games:
        for odds in game.get('odds',[]):
            for key,market,sides in [('moneyline','ML',('home','away')),('pointSpread','SPREAD',('home','away')),('total','TOTAL',('over','under'))]:
                group=odds.get(key,{})
                for side in sides:
                    quote=group.get(side,{}).get('close',{})
                    try:
                        price=int(quote['odds']);line=None
                        if market!='ML':
                            value=str(quote['line']).lstrip('ou')
                            if not re.fullmatch(r'[+-]?\d+(?:\.\d+)?',value): continue
                            line=float(value)
                    except (KeyError,ValueError,TypeError): continue
                    rows.append(dict(event_id=game['event_id'],league=game['league'],start_utc=game['start_utc'],state=game.get('state'),game=game.get('game'),book=odds.get('provider',{}).get('name','ESPN'),market=market,selection=side,line=line,price=price,player=None,fetched_at=game.get('fetched_at'),source='espn_public_odds',quote_note='ESPN close field captured pregame; not a realized closing quote'))
    return rows


def game_contract_calls(quotes, predictions, now):
    """Game probabilities must be issued for this exact contract, never derived from price.

    Optional N/C daily handoff: game_contracts [{event_id,market,selection,line,
    family,probability,features_asof,inputs}]. No assumed score/margin variance.
    """
    rows=[]
    for q in quotes:
        if q.get('player'): continue
        if q.get('market') not in ('SPREAD','TOTAL','ML','TEAM_TOTAL','h2h','spreads','totals','team_totals'): continue
        day=datetime.fromisoformat(q['start_utc'].replace('Z','+00:00')).astimezone(PT).date().isoformat()
        matches=[c for c in predictions.get((q['league'],day),{}).get('game_contracts',[]) if str(c.get('event_id'))==str(q['event_id']) and c.get('market')==q['market'] and c.get('selection')==q['selection'] and c.get('line')==q.get('line')]
        contract=matches[0] if len(matches)==1 else {}
        prob=contract.get('probability')
        if not isinstance(prob,(int,float)) or not math.isfinite(prob) or not 0<prob<1: prob=None
        price=q.get('price');be=None
        if price and abs(price)>=100: be=100/(price+100) if price>0 else abs(price)/(abs(price)+100)
        row=dict(q,source='saved_dk',call='YES '+q['selection'],model=prob,model_incumbent=prob,break_even=be,gap=prob-be if prob is not None and be is not None else None,inputs=contract.get('inputs',{}),family=contract.get('family'),eligible=False)
        reasons=[]
        if contract.get('admitted_to_picks') is False: reasons.append('Model explicitly research only')
        if not gate(q['league'],q['market'],contract.get('family')): reasons.append('No N/C game-family promotion gate')
        if prob is None or be is None or prob<=be: reasons.append('No exact-contract positive model-price gap')
        if not contract.get('features_asof') or contract['features_asof']>=day: reasons.append('Feature provenance absent or not earlier PT date')
        try: fresh=0<=(now-datetime.fromisoformat(q['fetched_at'].replace('Z','+00:00'))).total_seconds()<=1200
        except (ValueError,TypeError): fresh=False
        if not fresh: reasons.append('Stale saved quote')
        if not pregame(row,now): reasons.append('Not verified pregame')
        row['research_reasons']=reasons;row['eligible']=not reasons;rows.append(row)
    return rows


def saved_dk(dates, path=None):
    import sqlite3
    path=path or ROOT/'data/master.db'
    rows=[]
    try:
        with sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=1) as c:
            c.row_factory=sqlite3.Row
            for original in c.execute("SELECT q.*,e.start_utc,e.home,e.away,e.home_abbr,e.away_abbr,e.state,e.completed FROM quotes q JOIN events e ON e.event_id=q.event_id WHERE lower(q.book) IN ('draftkings','dk') AND q.league IN ('nfl','cfb','ncaaf') ORDER BY q.fetched_at DESC,q.id DESC"):
                r=dict(original);lg='cfb' if r['league']=='ncaaf' else r['league']
                try: day=datetime.fromisoformat(r['start_utc'].replace('Z','+00:00')).astimezone(PT).date().isoformat()
                except (ValueError,TypeError): continue
                if day in dates[lg]: rows.append(dict(r,league=lg))
    except (sqlite3.Error,OSError): pass
    # Preserve most recent exact contract only; older quotes are not additional observations.
    out={}
    for r in rows: out.setdefault((r['event_id'],r['market'],r.get('player'),r['selection'],r['line']),r)
    return list(out.values())


def dk_calls(quotes, predictions, evidence, now):
    rows=[]
    for q in quotes:
        day=datetime.fromisoformat(q['start_utc'].replace('Z','+00:00')).astimezone(PT).date().isoformat()
        pred=predictions.get((q['league'],day),{})
        player=pred.get('players',{}).get(norm(q.get('player') or ''),{})
        market=q['market'].removeprefix('PROP:');dist=player.get('markets',{}).get(market,{})
        prob=probability(dist,float(q['line'])) if q.get('player') and q.get('line') is not None else None
        if prob is not None and q['selection']=='under': prob=1-prob
        if q['selection'] not in ('over','under'): prob=None
        price=q.get('price');be=None
        if price and abs(price)>=100: be=100/(price+100) if price>0 else abs(price)/(abs(price)+100)
        row=dict(q,source='saved_dk',market=market,team=player.get('team'),call='YES '+q['selection'],model=prob,model_incumbent=incumbent_probability(dist,float(q['line']),q['selection']) if q.get('line') is not None else None,break_even=be,gap=prob-be if prob is not None and be is not None else None,family=dist.get('family'),inputs=dist.get('inputs',player.get('inputs',{})),distribution=dist,eligible=False)
        row=evidence.annotate(row);reasons=[]
        if dist.get('admitted_to_picks') is False: reasons.append('Model explicitly research only')
        try: fresh=0<=(now-datetime.fromisoformat(q['fetched_at'].replace('Z','+00:00'))).total_seconds()<=1200
        except (ValueError,TypeError): fresh=False
        if not fresh: reasons.append('Saved DK quote stale or timestamp invalid')
        if not gate(q['league'],market,dist.get('family')): reasons.append('No N/C promotion gate')
        if prob is None or be is None or prob<=be: reasons.append('No verified positive model-price gap')
        if not pregame(row,now): reasons.append('Not verified pregame')
        if q.get('player') and not row.get('injury_soft_ok'): reasons.append('Injury gate not cleared')
        # Saved DK identity is only admitted when the predicted ESPN event explicitly agrees.
        if str(player.get('event_id'))!=str(q['event_id']): reasons.append('Prediction/quote event identity not certified')
        row['research_reasons']=reasons;row['eligible']=not reasons
        rows.append(row)
    return rows


def admit(rows):
    from picks import conflicting
    selected=[]
    for row in rows:
        if not row.get('eligible'): continue
        if any(conflicting(row,r) or row.get('event_id')==r.get('event_id') for r in selected):
            row['eligible']=False
            row.setdefault('research_reasons',[]).append('Same-event/team conflict')
        else: selected.append(row)
    return selected


def write_report(doc, day, directory=None):
    directory=(directory or ROOT/'data/lists').resolve()
    directory.mkdir(parents=True,exist_ok=True)
    version=1
    while True:
        stem=f'weekend_football_{day}'+(f'_v{version}' if version>1 else '')
        jp,mp=directory/(stem+'.json'),directory/(stem+'.md')
        if not jp.exists() and not mp.exists(): break
        version+=1
    doc['version']=version
    # Reserve names exclusively; never let list_guard's single rerender name overwrite a prior render.
    with jp.open('x') as f: json.dump(doc,f,indent=2,default=str,allow_nan=False)
    lines=['# Weekend football — PAPER ONLY', '', 'Research only, not eligible for picks unless explicitly admitted below.', '', 'Eligible legs: '+str(len(doc['eligible'])), '', '## Coverage', '', json.dumps(doc['counts']), '', '## Blockers', '']+['- '+s for s in doc['notes']]
    lines+=['','## Research only, not eligible for picks','', '| Sport | Player | Market | Line | Side | Model | Break-even / gap |','|---|---|---|---:|---|---:|---|']
    for r in doc['research']:
        model='unavailable' if r['model'] is None else f"{100*r['model']:.1f}%"
        price='unavailable' if r.get('break_even') is None else f"{100*r['break_even']:.1f}% / "+('unavailable' if r.get('gap') is None else f"{100*r['gap']:+.1f}pp")
        lines.append(f"| {r['league']} | {r.get('player') or r.get('game') or 'Game'} | {r['market']} | {r['line']} | {r['call']} | {model} | {price} |")
    lines+=['','## Eligible paper legs','']
    for r in doc['eligible']:
        lines.append(f"- {r['league']} {r.get('player','')} {r['market']} {r.get('line')} {r['call']}: model {r['model']:.4f}, break-even {r['break_even']:.4f}, gap {r['gap']:+.4f}")
    lines+=['','Full inputs, quote receipts, game lines and exclusion reasons are in the matching JSON.']
    safe_write(mp,'\n'.join(lines)+'\n')
    return jp,mp


def build(argv=None):
    default_cfb,default_nfl=weekend()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cfb-date',default=default_cfb)
    parser.add_argument('--nfl-dates',nargs='+',default=default_nfl)
    parser.add_argument('--output-dir',type=Path,help='Scratch report directory; existing files remain immutable')
    parser.add_argument('--dry-run',action='store_true',help='Paper report with free input refresh; never orders')
    try: args=parser.parse_args(argv)
    except SystemExit as ex: return 0 if ex.code==0 else 5
    try:
        dates={'cfb':[date.fromisoformat(args.cfb_date).isoformat()], 'nfl':[date.fromisoformat(d).isoformat() for d in args.nfl_dates]}
    except ValueError:
        print('invalid date');return 5
    now=datetime.now(timezone.utc);cache=Cache();notes=[]
    games,injuries=refresh(cache,dates)
    predictions={(lg,d):prediction(lg,d,now,notes) for lg,days in dates.items() for d in days}
    board=dabble(cache);markets=kalshi(cache)
    tokens={datetime.fromisoformat(g['start_utc'].replace('Z','+00:00')).astimezone(ZoneInfo('America/New_York')).strftime('%y%b%d').upper() for g in games if g.get('start_utc')}
    markets=[m for m in markets if any(token in m.get('event_ticker','') for token in tokens)]
    now=datetime.now(timezone.utc)
    evidence=injury_load(now=now)
    rows=calls(board,predictions,dates,evidence,now)
    krows,eligible=kalshi_calls(markets,predictions,games,evidence,now)
    rows+=krows
    dk=saved_dk(dates)
    rows+=dk_calls([q for q in dk if q.get('player')],predictions,evidence,now)
    rows+=game_contract_calls(dk,predictions,now)
    erows=game_contract_calls(espn_quotes(games,now),predictions,now)
    for row in erows: row['source']='espn_public_odds'
    rows+=erows
    eligible=admit(rows)
    for row in rows:
        inputs=row.get('inputs') or {}
        used=inputs.get('used',{}).get(row['market'],inputs)
        stat={'player_reception_yds':'receiving_yards','player_pass_yds':'passing_yards','player_rush_yds':'rushing_yards','player_receptions':'receptions'}.get(row['market'])
        form=inputs.get('form',{}).get(stat,{})
        row['handicapping_inputs']=dict(recent_form=form or {k:used.get(k) for k in ('l3','l5','season_mean')},opportunity={k:used.get(k) for k in ('role_share','role_trend','target_share','route_proxy')},snap_share={k:used.get(k) for k in ('snap_pct_L3','snap_pct_L8')},opponent_defense=used.get('opp_def_rank',used.get('opp_allowed')),rest=used.get('rest_days',used.get('rest')),home=used.get('home'),weather=inputs.get('weather'),qb_status=used.get('qb_change_reason','No verified current QB announcement'),injuries=used.get('injury_evidence'),selected_model_columns=used.get('selected_model_columns'),limitations=inputs.get('limitations',inputs.get('unpromoted_context_note')))
        row['handicapping_note']='Null fields are unavailable, not observed zero. Context is not automatically a probability adjustment.'
        row['refreshed_context_applied_to_probability']=False

    notes += ['No orders or tickets. All reports paper.', 'Kalshi YES prop calls require exact >= strike semantics, both team identities, NFL ticker team codes and ET date matching. Unmapped contracts retained as research.', 'Saved DK quotes read from master.db read-only; require <=20 minute quote age and explicit matching prediction event identity.', 'Refreshed context is descriptive; no unpromoted weather/injury adjustment applied to model.', 'At most one eligible leg per event; shared picks.conflicting check applied; no tickets constructed.']
    model_wave_status={}
    for lg in dates:
        summary=RUN/('N_SUMMARY.md' if lg=='nfl' else 'C_SUMMARY.md')
        if not summary.exists():
            notes.append(lg+' wave summary not ready')
            model_wave_status[lg]={'ready':False}
        else:
            model_wave_status[lg]=dict(ready=True,summary=str(summary.relative_to(ROOT)),excerpt=summary.read_text()[:1800])
            notes.append(lg+' wave summary available: '+str(summary.relative_to(ROOT))+'; only explicit approved gate admits picks')
    counts={}
    for lg in dates:
        cohort=[r for r in rows if r['league']==lg]
        counts[lg]=dict(games=sum(g['league']==lg for g in games),posted_prop_sides=sum(bool(r.get('player')) for r in cohort),posted_game_sides=sum(not r.get('player') for r in cohort),eligible=sum(r['league']==lg for r in eligible),markets={m:sum(r['market']==m for r in cohort) for m in sorted({r['market'] for r in cohort})})
    game_model_research=[]
    for lg,days in dates.items():
        for day in days:
            gp=ROOT/f'data/predictions/{lg}_games_{day}.json'
            if gp.exists():
                try: game_model_research.append(dict(path=str(gp.relative_to(ROOT)),payload=json.loads(gp.read_text())))
                except (ValueError,OSError): notes.append(f'{lg} game model payload invalid')
    doc=dict(model_wave_status=model_wave_status,game_model_research=game_model_research,paper=True,generated=now.isoformat(),dates=dates,counts=counts,eligible=eligible,research=[r for r in rows if not r.get('eligible')],games=games,injuries=injuries,saved_dk_quotes=dk,kalshi_research=markets,receipts=cache.receipts,notes=notes)
    if not games and not rows and not markets:
        print('No games/inputs; cached failures under data/raw/weekend_football');return 3
    paths=write_report(doc,args.cfb_date,args.output_dir)
    print(json.dumps(dict(status='written',paper=True,counts=counts,files=[str(p.relative_to(ROOT)) for p in paths])))
    return 0

def main(argv=None):
    try: return build(argv)
    except (OSError,ValueError,TypeError,KeyError,AttributeError) as ex:
        print(json.dumps(dict(status='invalid',reason=str(ex))))
        return 5

if __name__=='__main__': raise SystemExit(main())
