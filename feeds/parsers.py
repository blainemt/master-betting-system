"""Read-only normalization of the saved public endpoint schemas.
Unsupported specials/periods are skipped rather than guessed.
"""
import re
from datetime import datetime, timezone

STATS = {
 'points, rebounds and assists':'points_rebounds_assists',
 'points and rebounds':'points_rebounds','points and assists':'points_assists',
 'rebounds and assists':'rebounds_assists',
 'made 3 points shots':'threes','made threes':'threes',
 'anytime td':'anytime_td', 'anytime goal scorer':'goals', 'points rebounds assists':'points_rebounds_assists', 'points rebounds':'points_rebounds', 'points assists':'points_assists', 'assists rebounds':'rebounds_assists', 'rebounds assists':'rebounds_assists', 'anytime touchdown':'anytime_td', 'passing completions':'pass_completions', 'passing attempts':'pass_attempts', 'rushing attempts':'rush_attempts', 'targets':'reception_targets', 'pts + rebs + asts':'points_rebounds_assists',
 'passing touchdowns':'pass_tds','passing tds':'pass_tds','passing yards':'pass_yds','pass yards':'pass_yds',
 'rushing yards':'rush_yds','rush yards':'rush_yds','receiving yards':'reception_yds','receiving yds':'reception_yds',
 'receptions':'receptions','shots on goal':'shots_on_goal','shots':'shots_on_goal',
 '3 pointers':'threes','three pointers':'threes','three point field goals':'threes','3pt made':'threes',
 'rebounds':'rebounds','assists':'assists','steals':'steals','blocks':'blocks','goals':'goals','points':'points','saves':'saves',
}

UNDERDOG_SKIP=re.compile(r'\b(period|1q|2q|3q|4q|1h|2h|1p|2p|3p|1st|2nd|3rd|4th|quarter|half|first|last|longest|long|fantasy|blocked)\b')

def stat(text):
    text=text.lower().replace('_',' ').replace('-',' ')
    for label in sorted(STATS,key=len,reverse=True):
        if label in text: return 'PROP:player_'+STATS[label], label
    return None, None

def american(value):
    if value == 'EVEN': return 100
    return int(str(value).replace('−','-').replace('+',''))

def decimal(value):
    d=float(value)
    return round((d-1)*100 if d>=2 else -100/(d-1))

def walk(data):
    if isinstance(data,dict):
        yield data
        for v in data.values(): yield from walk(v)
    elif isinstance(data,list):
        for v in data: yield from walk(v)

def subject_rejection(player, title=''):
    """Reject explicit non-individual subjects, without guessing athlete identity.

    Team/period totals and paired-player specials need separate contract types.
    Passing this check establishes neither roster membership nor availability.
    """
    if not isinstance(player, str) or not player.strip():
        return 'missing_player_subject'
    if '&' in player or re.search(r'\s\+\s', player):
        return 'multiple_player_subject'
    if re.search(r'\btotal\b', player, re.I):
        return 'aggregate_subject'
    normalize = lambda s: ' '.join(s.casefold().split())
    teams = re.split(r'\s+(?:@|at|v\.?|vs\.?)\s+', title or '', flags=re.I)
    if len(teams) == 2 and normalize(player) in {normalize(t) for t in teams}:
        return 'event_team_subject'
    return None

def parse(book, data, league, related=None):
    """Return provider event identity plus exact player contracts; no DB writes."""
    out=[]
    def emit(event, player, market, side, line, price, start, title):
        if not player or not market or side not in ('over','under') or line is None or price is None: return
        if subject_rejection(player, title) is not None: return
        try: line=float(line); price=american(price)
        except (ValueError,TypeError): return
        out.append(dict(source_event_id=str(event),player=player.strip(),market=market,selection=side,line=line,price=price,start_utc=start,title=title,league=league,book=book))
    if book=='Bovada':
        events=[d for d in walk(data) if d.get('type')=='GAMEEVENT' and 'displayGroups' in d]
        if isinstance(data,dict) and 'prop_group' in data:
            events=[dict(data['event'],displayGroups=[data['prop_group']])]
        for e in events:
            start=datetime.fromtimestamp(e['startTime']/1000,timezone.utc).isoformat()
            for g in e.get('displayGroups',[]):
                for m in g.get('markets',[]):
                    name=m.get('description',''); key,label=stat(name)
                    if not key or ' - ' not in name or not m.get('period',{}).get('main',True): continue
                    player=re.sub(r'\s*\([^)]*\)$','',name.split(' - ',1)[1])
                    for o in m.get('outcomes',[]):
                        if o.get('status','O')!='O': continue
                        p=o.get('price',{})
                        ladder=re.match(r'(\d+)\+ ',o.get('description',''))
                        emit(e['id'],player,key,'over' if ladder else {'O':'over','U':'under'}.get(o.get('type')),float(ladder[1])-.5 if ladder else p.get('handicap'),p.get('american'),start,e['description'])
    elif book=='DraftKings':
        events={str(e['id']):e for e in data.get('events',[data.get('event',{})]) if e}
        markets={str(m['id']):m for m in data.get('markets',[])}
        for o in data.get('selections',[]):
            m=markets.get(str(o.get('marketId')),{}); e=events.get(str(m.get('eventId')),{}); name=m.get('name','')
            key,label=stat(name)
            players=[p['name'] for p in o.get('participants',[]) if p.get('type')=='Player']
            if not key or not e: continue
            if len(players) > 1: continue
            player=players[0] if players else re.split(re.escape(label),name,flags=re.I)[0].strip(' -')
            emit(e['id'],player,key,o.get('outcomeType','').lower(),o.get('points'),o.get('displayOdds',{}).get('american'),e.get('startEventDate'),e.get('name',''))
    elif book=='FanDuel':
        nodes=list(walk(data));events={str(e['eventId']):e for e in nodes if 'openDate' in e and 'name' in e}
        fallback=data.get('event',{}) if isinstance(data,dict) else {}
        for m in nodes:
            if 'runners' not in m or m.get('inPlay') or m.get('marketStatus','OPEN')!='OPEN': continue
            name=m.get('marketName',''); key,label=stat(name)
            if not key or any(t in name.lower() for t in ('quarter','half','first goal','specials')): continue
            e=events.get(str(m.get('eventId')),fallback)
            for o in m['runners']:
                runner=o.get('runnerName','');side=o.get('result',{}).get('type','').lower()
                if side not in ('over','under'):
                    side='over' if re.search(r'\bOver\b',runner) else 'under' if re.search(r'\bUnder\b',runner) else None
                player=re.sub(r'\s+(Over|Under)$','',runner,flags=re.I)
                if player.lower() in ('over','under'):
                    if ' - ' not in name: continue
                    player=name.split(' - ')[0]
                line=o.get('handicap')
                if side is None:
                    ladder=re.search(r'(\d+)\+',runner) or re.search(r'(\d+)\+',name)
                    if ladder:
                        side='over';line=float(ladder[1])-.5
                        player=re.split(r'\s+\d+\+',runner)[0]
                    elif name=='Anytime Goal Scorer':side='over';line=.5
                    else:continue
                emit(m.get('eventId'),player,key,side,line,o.get('winRunnerOdds',{}).get('americanDisplayOdds',{}).get('americanOdds'),e.get('openDate',m.get('marketTime')),e.get('name',''))
    elif book=='Pinnacle':
        if isinstance(data,dict) and 'prop' in data: props=[data['prop']]; markets=data.get('prop_markets',[])
        else: props=data if isinstance(data,list) else []; markets=related or []
        for e in props:
            if e.get('type')!='special' or e.get('id') is None: continue
            name=e.get('special',{}).get('description','');key,label=stat(name)
            if not key: continue
            player=re.split(r'\s+Total\s+',name,flags=re.I)[0]
            parent=e.get('parent') or next((g for g in props if g.get('id')==e.get('parentId')),None) or (data.get('game',{}) if isinstance(data,dict) and data.get('game',{}).get('id')==e.get('parentId') else {}); teams=parent.get('participants',[])
            title=' @ '.join(p['name'] for p in sorted(teams,key=lambda p:p.get('alignment')=='home'))
            sides={p['id']:p.get('name','').lower() for p in e.get('participants',[]) if p.get('id') is not None}
            for m in markets:
                if m.get('matchupId')!=e['id'] or m.get('period',0)!=0: continue
                for o in m.get('prices',[]): emit(parent.get('id',e.get('parentId')),player,key,o.get('designation',sides.get(o.get('participantId'))),o.get('points'),o.get('price'),e.get('startTime'),title)
    elif book=='Dabble':
        # Exact resulting types prevent period props and blocked shots from
        # masquerading as full-game points/shots. Provider combo order differs.
        types={'points':'points','rebounds':'rebounds','assists':'assists',
               'three-made':'threes','steals':'steals','blocks':'blocks',
               'assists_points':'points_assists','points_rebounds':'points_rebounds',
               'assists_rebounds':'rebounds_assists',
               'assists_points_rebounds':'points_rebounds_assists',
               'goals':'goals','shots':'shots_on_goal','saves':'saves',
               'passing-yards':'pass_yds','passing_yards':'pass_yds',
               'rushing-yards':'rush_yds','rushing_yards':'rush_yds',
               'receiving-yards':'reception_yds','receiving_yards':'reception_yds',
               'receptions':'receptions','passing-touchdowns':'pass_tds'}
        fixtures=data.get('data',[]) if 'data' in data else [dict(data['fixture'],markets=[data['market']],selections=data['selections'],prices=data['prices'])] if 'fixture' in data else []
        for e in fixtures:
            selections={s['id']:s for s in e.get('selections',[])}
            prices={p['selectionId']:p for p in e.get('prices',[])}
            for m in e.get('markets',[]):
                if m.get('status','open').lower()!='open' or not m.get('isDisplayed',True): continue
                resulting=m.get('resultingType','')
                if resulting not in types: continue
                key='PROP:player_'+types[resulting]
                for sel in list(selections.values())+m.get('selections',[]):
                    price=prices.get(sel['id'],{})
                    if price.get('marketId')!=m['id'] or sel.get('isScratched') or not sel.get('isDisplayed',True):continue
                    match=re.match(r'(.+)\s+([\d.]+)\s+(over|under)$',sel.get('name',''))
                    if not match:continue
                    suffix=r'\s*\+\s*'.join(re.escape(part) for part in resulting.split('_'))
                    player=re.sub(r'\s+'+suffix+r'$','',match[1],flags=re.I)
                    # This path models single-player full-game stats only. Team
                    # totals and two-player specials need their own contract schema.
                    teams = re.split(r'\s+(?:v\.?|vs\.?|@)\s+', e.get('name', ''), flags=re.I)
                    if '&' in player or re.search(r'\btotal\b', player, re.I) or player in teams:
                        continue
                    allowed = {'nba': {'points','rebounds','assists','threes','steals','blocks','points_assists','points_rebounds','rebounds_assists','points_rebounds_assists'},
                               'nhl': {'points','assists','goals','shots_on_goal','saves','blocks'},
                               'nfl': {'pass_yds','rush_yds','reception_yds','receptions','pass_tds'}}
                    if league in allowed and types[resulting] not in allowed[league]:
                        continue
                    emit(e['id'],player,key,match[3],match[2],decimal(price['price']),e.get('advertisedStart'),e.get('name',''))
    elif book=='Underdog':
        lines=data.get('over_under_lines',[data['line']] if 'line' in data else [])
        appearances={str(a['id']):a for a in data.get('appearances',[data.get('appearance',{})]) if a}
        players={str(p['id']):p for p in data.get('players',[data.get('player',{})]) if p}
        games={str(g['id']):g for g in data.get('games',[data.get('game',{})]) if g}
        for l in lines:
            if l.get('status')!='active' or l.get('live_event'): continue
            asp=l.get('over_under',{}).get('appearance_stat',{});a=appearances.get(str(asp.get('appearance_id')),{});p=players.get(str(a.get('player_id')),{});g=games.get(str(a.get('match_id')),{} )
            if str(p.get('sport_id','')).lower()!=league: continue
            label=' '.join([str(asp.get('display_stat') or ''),str(asp.get('stat') or '')])
            # Period, first/last-scorer, longest, fantasy and blocked-shot lines are different
            # contracts; substring matching used to map e.g. '1st Period Shots on Goal' to full-game SOG.
            if UNDERDOG_SKIP.search(label.lower().replace('_',' ')): continue
            key,_=stat(asp.get('display_stat') or asp.get('stat',''))
            for o in l.get('options',[]): emit(g.get('id'),' '.join([p.get('first_name',''),p.get('last_name','')]),key,{'higher':'over','lower':'under'}.get(o.get('choice')),l.get('stat_value'),o.get('american_price'),g.get('scheduled_at'),g.get('full_team_names_title',''))
    return out
