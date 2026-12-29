"""Outcome joins and closing-proxy calibration. Puller remains stdlib-only.
Scientific dependencies are imported only by the offline model evaluation.
"""
import csv
import json
import math
import re
import sqlite3
import unicodedata
from collections import defaultdict, Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
from .pull import data_dir, window, database, parse, nhl_regular

ROOT = Path(__file__).resolve().parents[1]
SPORTS = {'basketball_nba':'nba','americanfootball_nfl':'nfl','icehockey_nhl':'nhl'}
STATS = {'nba':{'player_points':'points','player_rebounds':'rebounds','player_assists':'assists','player_threes':'threes','player_points_rebounds_assists':'pra'},'nfl':{'player_reception_yds':'receiving_yards','player_receptions':'receptions','player_rush_yds':'rushing_yards'},'nhl':{'player_points':'points','player_shots_on_goal':'sog'}}


ALIASES = {'zonovanknight':'bamknight',
 'cameronward':'camward',
 'davidsillsv':'davidsills',
 'alexandernewhook': 'alexnewhook',
 'alexanderovechkin': 'alexovechkin',
 'alexsarr': 'alexandresarr',
 'alfredjoelhorfordreynoso': 'alhorford',
 'bjboston': 'brandonboston',
 'bojanbogdanovich': 'bojanbogdanovic',
 'boneshyland': 'nahshonhyland',
 'brookrobertlopez': 'brooklopez',
 'cameronpayne': 'campayne',
 'camjohnson': 'cameronjohnson',
 'camthomas': 'cameronthomas',
 'carltoncarrington': 'bubcarrington',
 'chigoziemokonkwo': 'chigokonkwo',
 'christianjamesmccollum': 'cjmccollum',
 'danilogalinari': 'danilogallinari',
 'deontehardy': 'deonteharty',
 'dmitriorlov': 'dmitryorlov',
 'dmitrivoronkov': 'dmitryvoronkov',
 'ericambrosegordon': 'ericgordon',
 'gabrieldavis': 'gabedavis',
 'ggjackson': 'gregoryjackson',
 'herbjones': 'herbertjones',
 'hollywoodbrown': 'marquisebrown',
 'ishmailwainright': 'ishwainright',
 'johnjasonpeterka': 'jjpeterka',
 'joshuagiddey': 'joshgiddey',
 'joshuakelley': 'joshkelley',
 'joshuamorrissey': 'joshmorrissey',
 'joshuanorris': 'joshnorris',
 'joshuapalmer': 'joshpalmer',
 'kengainwell': 'kennygainwell',
 'kennethgainwell': 'kennygainwell',
 'kenyonmartin': 'kjmartin',
 'kevindevonknox': 'kevinknox',
 'matthewboldy': 'mattboldy',
 'michaelmatheson': 'mikematheson',
 'mikeyeyssimont': 'michaeleyssimont',
 'mitchellmarner': 'mitchmarner',
 'mitchelltrubisky': 'mitchtrubisky',
 'moewagner': 'moritzwagner',
 'mohamedbamba': 'mobamba',
 'nathanieldell': 'tankdell',
 'nicclaxton': 'nicolasclaxton',
 'nicholasbatum': 'nicolasbatum',
 'nicholaspaul': 'nickpaul',
 'nicholasrichards': 'nickrichards',
 'nicholasrobertson': 'nickrobertson',
 'nicholassuzuki': 'nicksuzuki',
 'obadiahtoppin': 'obitoppin',
 'ronholland': 'ronaldholland',
 'willyhernangomez': 'guillermohernangomez',
 'yegorchinakhov': 'egorchinakhov',
 'zacharywerenski': 'zachwerenski'}


def norm(name):
    name = unicodedata.normalize('NFKD',name).encode('ascii','ignore').decode().lower()
    name = re.sub(r'\([^)]*\)','',name)
    name = re.sub(r'\b(jr|sr|ii|iii|iv)\b','',name)
    name = re.sub('[^a-z0-9]','',name)
    return ALIASES.get(name,name)


def utc(value):
    return datetime.fromisoformat(value.replace('Z','+00:00')).astimezone(timezone.utc)


def local_date(value):
    return utc(value).astimezone(ZoneInfo('America/New_York')).date().isoformat()


def outcomes(root, lg):
    """Read raw outcomes for joins only; forecast features live in separate prior panels."""
    rows = []
    seen = set()
    if lg == 'nba':
        for folder in ('nba_v2/box','nba_box'):
            for path in sorted((root/'raw'/folder).glob('*.json')):
                d=json.loads(path.read_text()); gid=str(d['id'])
                if gid in seen: continue
                seen.add(gid)
                for team in d.get('players',[]):
                    for s in team.get('statistics',[])[:1]:
                        for a in s.get('athletes',[]):
                            v=dict(zip(s.get('keys',[]),a.get('stats',[])))
                            if a.get('didNotPlay') or not v or not a.get('athlete',{}).get('id'): continue
                            try:
                                minute_parts=str(v.get('minutes','0')).split(':')
                                minutes=float(minute_parts[0])+(float(minute_parts[1])/60 if len(minute_parts)>1 else 0)
                                if minutes<=0:continue
                                vals={k:float(v[k]) for k in ('points','rebounds','assists')}
                                vals['threes']=float(v.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted','0-0').split('-')[0])
                                vals['pra']=sum(vals[k] for k in ('points','rebounds','assists'))
                            except (ValueError,KeyError): continue
                            rows.append(dict(gid=gid,pid=str(a['athlete']['id']),name=a['athlete']['displayName'],start=d['date'],date=d['date'][:10],**vals))
    elif lg == 'nfl':
        games={r['game_id']:r for r in csv.DictReader((root/'raw/nfl_games.csv').open())}
        for path in sorted((root/'raw').glob('nfl_week_*.csv')):
            for r in csv.DictReader(path.open()):
                g=games.get(r['game_id'])
                if not g or r['season_type']!='REG':continue
                start=datetime.fromisoformat(g['gameday']+'T'+(g['gametime'] or '13:00')).replace(tzinfo=ZoneInfo('America/New_York')).astimezone(timezone.utc).isoformat()
                vals={k:float(r.get(k) or 0) for k in ('receptions','receiving_yards','rushing_yards')}
                rows.append(dict(gid=r['game_id'],pid=r['player_id'],name=r['player_display_name'],start=start,date=g['gameday'],**vals))
    else:
        names={}
        for folder in ('nhl_v2/stats','nhl_v2/complete_stats'):
            for path in (root/'raw'/folder).glob('*.json'):
                for r in json.loads(path.read_text()).get('data',[]):
                    if r.get('skaterFullName'): names[str(r['playerId'])]=r['skaterFullName']
        np=root/'raw/nhl_names.json'
        if np.exists():
            for k,v in json.loads(np.read_text()).items():names.setdefault(k,v)
        for path in (root/'raw/nhl_v2/rosters').glob('*.json'):
            for group in json.loads(path.read_text()).values():
                if not isinstance(group,list):continue
                for p in group:
                    names.setdefault(str(p['id']),p['firstName']['default']+' '+p['lastName']['default'])
        for folder in ('nhl_v2/box','nhl_box'):
            for path in sorted((root/'raw'/folder).glob('*.json')):
                d=json.loads(path.read_text());gid=str(d['id'])
                if gid in seen or not nhl_regular(d) or d.get('gameState') not in ('OFF','FINAL'):continue
                seen.add(gid)
                for side in ('homeTeam','awayTeam'):
                    for group in ('forwards','defense'):
                        for p in d.get('playerByGameStats',{}).get(side,{}).get(group,[]):
                            if p.get('toi') in (None,'0:00','00:00','0:00:00'):continue
                            pid=str(p['playerId']);name=names.get(pid,p.get('name',{}).get('default',''))
                            rows.append(dict(gid=gid,pid=pid,name=name,start=d['startTimeUTC'],date=d['gameDate'],sog=p.get('sog',0),points=p.get('points',p.get('goals',0)+p.get('assists',0))))
    return rows


def decimal(price):
    return 1+price/100 if price>0 else 1+100/(-price)


def devig(over, under):
    a,b=1/decimal(over),1/decimal(under)
    return a/(a+b)


def wilson(w,n):
    if not n:return None
    z=1.95996398454;p=w/n;den=1+z*z/n
    c=(p+z*z/(2*n))/den;h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [c-h,c+h]


def calibration(rows, key='market_p'):
    if not rows:return {'n':0}
    n=len(rows)
    bins=[]
    for lo in range(10):
        b=[r for r in rows if lo/10<=r[key]<(lo+1)/10 or (lo==9 and r[key]==1)]
        if b:bins.append(dict(lo=lo/10,hi=(lo+1)/10,n=len(b),pred=sum(r[key] for r in b)/len(b),actual=sum(r['y'] for r in b)/len(b)))
    return dict(n=n,games=len({r['event_id'] for r in rows}),mean_p_over=sum(r[key] for r in rows)/n,actual_over=sum(r['y'] for r in rows)/n,brier=sum((r[key]-r['y'])**2 for r in rows)/n,logloss=sum(-math.log(max(1e-9,r[key] if r['y'] else 1-r[key])) for r in rows)/n,bins=bins)


def paper(rows, min_edge=0):
    bets=[]
    for r in rows:
        if r.get('model_p') is None:continue
        edge=r['model_p']-r['market_p']
        if abs(edge)<min_edge or edge==0:continue
        over=edge>0;win=bool(r['y'])==over
        price=r['actual_over_decimal'] if over else r['actual_under_decimal']
        consensus=r['over_decimal'] if over else r['under_decimal']
        bets.append(dict(win=win,profit=price-1 if win else -1,consensus_profit=consensus-1 if win else -1,be=1/price,event_id=r['event_id']))
    n=len(bets);w=sum(r['win'] for r in bets)
    return dict(n=n,games=len({r['event_id'] for r in bets}),wins=w,hit_rate=w/n if n else None,wilson95=wilson(w,n),break_even=sum(r['be'] for r in bets)/n if n else None,roi=sum(r['profit'] for r in bets)/n if n else None,consensus_roi=sum(r['consensus_profit'] for r in bets)/n if n else None)


def contracts(db,root,sport,markets,start=None,end=None,event_ids=None,include_quotes=False,*,include_pushes=False):
    lg=SPORTS[sport];actual=outcomes(root,lg);by=defaultdict(list)
    for a in actual:
        a['_start']=utc(a['start']).timestamp()
        by[norm(a['name'])].append(a)
    db.row_factory=sqlite3.Row
    lines=[dict(r) for r in db.execute('SELECT * FROM prop_lines WHERE sport=?',(sport,)) if (event_ids is None or r['event_id'] in event_ids) and r['market'] in markets and (not start or str(start)<=local_date(r['commence_time'])<=str(end))]
    unsafe=[r for r in lines if utc(r['snapshot_ts'])>utc(r['commence_time'])-timedelta(minutes=5)]
    lines=[r for r in lines if utc(r['snapshot_ts'])<=utc(r['commence_time'])-timedelta(minutes=5)]
    # A resume/reparse must never turn a book into a second vote.
    latest={}
    for r in lines:
        k=(r['event_id'],r['market'],norm(r['player']),r['book'])
        if k not in latest or latest[k]['snapshot_ts']<r['snapshot_ts']:latest[k]=r
    # Anchor event identity from at least two exact athlete identities near tipoff.
    # This permits conservative initials matching inside one verified game, never fuzzy global matching.
    votes=defaultdict(Counter);names_by_event=defaultdict(set);times={}
    for r in latest.values():
        names_by_event[r['event_id']].add(norm(r['player']))
        times[r['event_id']]=utc(r['commence_time']).timestamp()
    for eid,names in names_by_event.items():
        for name in names:
            for gid in {a['gid'] for a in by.get(name,[]) if abs(a['_start']-times[eid])<18*3600}:votes[eid][gid]+=1
    event_map={}
    for eid,count in votes.items():
        top=count.most_common(2)
        if top[0][1]>=2 and (len(top)==1 or top[0][1]>top[1][1]):event_map[eid]=top[0][0]
    by_game=defaultdict(list)
    for a in actual:by_game[a['gid']].append(a)
    def tokens(name):
        value=unicodedata.normalize('NFKD',re.sub(r'\([^)]*\)','',name)).encode('ascii','ignore').decode().lower()
        return [x for x in re.findall('[a-z]+',value) if x not in ('jr','sr','ii','iii','iv')]
    def equivalent(description,full):
        a,b=tokens(description),tokens(full)
        if sorted(a)==sorted(b) or norm(' '.join(a[::-1]))==norm(full):return True
        # An abbreviated first name plus an exact surname, only within an anchored event.
        return len(a)==2 and len(b)>=2 and len(a[0])<=3 and b[0].startswith(a[0]) and a[1]==b[-1]
    resolved={};identity_outcomes={};canonical={}
    for r in latest.values():
        eid=r['event_id'];name=norm(r['player']);memo=(eid,name)
        if memo not in resolved:
            candidates=[a for a in by.get(name,[]) if abs(a['_start']-times[eid])<18*3600 and (eid not in event_map or a['gid']==event_map[eid])]
            if not candidates and eid in event_map:
                candidates=[a for a in by_game[event_map[eid]] if equivalent(r['player'],a['name'])]
            unique={(a['gid'],a['pid']):a for a in candidates}
            resolved[memo]=(next(iter(unique.values())) if len(unique)==1 else None,'ambiguous' if unique else 'no played outcome (DNP/alias/missing box)')
        a,reason=resolved[memo]
        identity=a['pid'] if a else 'unmatched:'+name
        identity_outcomes[(eid,identity)]=(a,reason)
        key=(eid,r['market'],identity,r['book'])
        if key not in canonical or canonical[key]['snapshot_ts']<r['snapshot_ts']:canonical[key]=r
    groups=defaultdict(list)
    for (eid,market,identity,book),r in canonical.items():groups[(eid,market,identity,r['line'])].append(r)
    # Freeze the paper strike before observing outcomes, including possible pushes.
    selected={}
    for key,quotes in groups.items():
        eid,market,name,line=key
        p=sum(devig(q['over_price'],q['under_price']) for q in quotes)/len(quotes)
        rank=(-len(quotes),abs(p-.5),line)
        player_key=(eid,market,name)
        if player_key not in selected or rank<selected[player_key][0]:selected[player_key]=(rank,key)
    selected_keys={x[1] for x in selected.values()}
    matched=[];unmatched=[];pushes=0;push_by=Counter();push_refs=[];push_contracts=[]
    for (eid,market,name,line),quotes in groups.items():
        r=quotes[0]
        a,reason=identity_outcomes[(eid,name)]
        if a is None:
            unmatched.append(dict(event_id=eid,player=r['player'],market=market,line=line,reason=reason));continue
        value=a[STATS[lg][market]]
        if value==line:
            pushes+=1;push_by[market]+=1
            if include_quotes:
                push_row=dict(event_id=eid,pid=a['pid'],gid=a['gid'],date=a['date'],market=market,line=line,actual=value,y=None,books=len(quotes),market_p=sum(devig(q['over_price'],q['under_price']) for q in quotes)/len(quotes),over_decimal=sum(decimal(q['over_price']) for q in quotes)/len(quotes),under_decimal=sum(decimal(q['under_price']) for q in quotes)/len(quotes),quotes=quotes)
                push_contracts.append(push_row)
                if (eid,market,name,line) in selected_keys:push_refs.append(push_row)
            if not include_pushes:continue
        chosen=sorted(quotes,key=lambda q:(q['book']!='draftkings',q['book']))[0]
        matched.append(dict(event_id=eid,market=market,player=a['name'],line=line,gid=a['gid'],pid=a['pid'],date=a['date'],actual=value,y=int(value>line),books=len(quotes),market_p=sum(devig(q['over_price'],q['under_price']) for q in quotes)/len(quotes),over_decimal=sum(decimal(q['over_price']) for q in quotes)/len(quotes),under_decimal=sum(decimal(q['under_price']) for q in quotes)/len(quotes),actual_book=chosen['book'],actual_over_decimal=decimal(chosen['over_price']),actual_under_decimal=decimal(chosen['under_price'])))
        if include_quotes:matched[-1]['quotes']=quotes
    modal=[r for r in matched if (r['event_id'],r['market'],r['pid'],r['line']) in selected_keys]
    coverage={}
    for book in sorted({r['book'] for r in lines}):
        z=[r for r in lines if r['book']==book];coverage[book]=dict(rows=len(z),games=len({r['event_id'] for r in z}))
    by_market={}
    for mk in markets:
        n=sum(k[1]==mk for k in groups)
        found=sum(r['market']==mk for r in matched)
        z=[r for r in lines if r['market']==mk]
        by_market[mk]=dict(rows=len(z),games=len({r['event_id'] for r in z}),contracts=n,matched=found,pushes=push_by[mk],unmatched=sum(r['market']==mk for r in unmatched),match_rate=(found+push_by[mk])/n if n else None)
    coverage_result=dict(excluded_unsafe_rows=len(unsafe),excluded_unsafe_events=len({r['event_id'] for r in unsafe}),anchored_events=len(event_map),join_policy='Exact normalized names within 18 hours; reversed token/unique first-name abbreviation matches only inside events anchored by >=2 exact athletes',markets=by_market,raw_rows=len(lines),games=len({r['event_id'] for r in lines}),contracts=len(groups),matched=len(matched),pushes=pushes,unmatched=unmatched,match_rate=(len(matched)+pushes)/len(groups) if groups else None,books=coverage)
    if include_quotes:
        coverage_result['push_modal_references']=push_refs
        coverage_result['push_contracts']=push_contracts
    return matched,modal,coverage_result


def evaluate(args):
    root=data_dir();db=sqlite3.connect(root/'odds_hist.db')
    start,end=window(args)
    event_ids=None
    manifest=None
    if args.event_ids_file:
        manifest=json.loads(Path(args.event_ids_file).read_text())
        event_ids=set(manifest['event_ids'] if isinstance(manifest,dict) else manifest)
        if isinstance(manifest,dict) and manifest.get('cache_files'):
            # An immutable pilot must not inherit later market-set/snapshot pulls.
            db.close();db=database(root,':memory:')
            for name in manifest['cache_files']:
                parse(db,args.sport,json.loads((root/name).read_text()))
    rows,modal,coverage=contracts(db,root,args.sport,args.markets.split(','),start,end,event_ids)
    from .models import forecast
    diagnostics=forecast(SPORTS[args.sport],rows)
    result=dict(sport=args.sport,season=args.season,pull_manifest=manifest,coverage=coverage,models=diagnostics,markets={})
    for mk in args.markets.split(','):
        r=[x for x in rows if x['market']==mk];m=[x for x in modal if x['market']==mk and x.get('model_p') is not None]
        result['markets'][mk]=dict(market=calibration(r),model=calibration([x for x in r if x.get('model_p') is not None],'model_p'),paper=paper(m),edge5=paper(m,.05))
    write_report(root,args.output,result)
    print(json.dumps({k:v for k,v in result.items() if k not in ('models','coverage')},indent=2))
    print('Coverage:',json.dumps({k:v for k,v in coverage.items() if k!='unmatched'}))


def write_report(root,stem,result):
    folder=root/'iteration';folder.mkdir(parents=True,exist_ok=True)
    (folder/(stem+'.json')).write_text(json.dumps(result,indent=2,allow_nan=False))
    notes='''Snapshots requested five minutes before scheduled start; the API returns the nearest earlier snapshot. These are real pregame closing proxies, not guaranteed final executable closes. Market probabilities use the latest valid snapshot per book, devig each paired quote multiplicatively, then average only books at the same strike. Discrete model probabilities condition on no push; continuous yardage CDFs retain the production no-atom approximation. Pushes are excluded. Paper bets use the modal strike (coverage, then closest to 50%), one per player/game/market; side has model probability above market no-vig. Edge 5 means five probability percentage points. Actual-price ROI uses DraftKings if present, otherwise first alphabetical book; consensus ROI averages decimal quotes and is not executable. No best-price selection or staking optimization. Quotes later than five minutes before the start recorded in their own historical response are excluded; stale event-list start estimates can otherwise introduce in-play quotes. Wilson intervals treat bets as independent and are optimistic with correlated player/game outcomes; inferential tests cluster by date.

Models refit the current production family using prior dates only (NBA/NHL monthly, NFL prior season); no operational fitted pickle is used retrospectively. Frozen feature panels require asof < game date. Inputs lacking historical publication timestamps remain unverified. Model-family and clue specifications were previously selected using some of these seasons: 2023/2024 diagnostics are not untouched OOS; 2025 onward is the post-selection temporal diagnostic, also previously examined by the app. No fresh blind validation or profit claim. NBA earliest season has no pre-season training panel; cold starts and missing features are excluded. Player-name joins require a unique played outcome within 18 hours; DNPs/missing boxes and ambiguous names are reported, never scored as unders. All player-line contracts count in calibration; these are correlated observations, not independent trials.
'''
    text='# Historical prop-line report\n\n'+notes+'\n```json\n'+json.dumps(result,indent=2,allow_nan=False)+'\n```\n'
    (folder/(stem+'.md')).write_text(text)
