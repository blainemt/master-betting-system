"""Conservative full-game contracts alongside feeds.parsers' player props."""
from datetime import datetime,timezone
from feeds.parsers import walk,american

def parse_games(book,data,league,related=None):
    out=[]
    def emit(e,market,side,line,price):
        try:
            if side is None or price is None:return
            out.append(dict(source_event_id=str(e['id']),title=e['title'],start_utc=e['start'],market=market,selection=side,player='',line=float(line) if line is not None else None,price=american(price)))
        except (ValueError,TypeError,KeyError):return
    def market_type(name):
        name=name.lower().replace('_',' ')
        if name in ('moneyline','money line','match betting','match betting 2 way','head to head'):return 'ML'
        if name in ('spread','point spread','handicap','puck line','run line'):return 'SPREAD'
        if name in ('total','total points','total goals','total runs','total score'):return 'TOTAL'
    if book=='Bovada':
        for g in walk(data):
            if g.get('type')!='GAMEEVENT' or not g.get('startTime'):continue
            e=dict(id=g['id'],title=g['description'],start=datetime.fromtimestamp(g['startTime']/1000,timezone.utc).isoformat())
            for group in g.get('displayGroups',[]):
                for m in group.get('markets',[]):
                    mk=market_type(m.get('description',''))
                    if not mk or not m.get('period',{}).get('main',True):continue
                    for o in m.get('outcomes',[]):
                        if o.get('status','O')!='O':continue
                        p=o.get('price',{});side={'H':'home','A':'away','O':'over','U':'under'}.get(o.get('type'))
                        emit(e,mk,side,p.get('handicap') if mk!='ML' else None,p.get('american'))
    elif book=='DraftKings':
        events={str(e['id']):e for e in data.get('events',[]) if e}
        markets={str(m['id']):m for m in data.get('markets',[])}
        for o in data.get('selections',[]):
            m=markets.get(str(o.get('marketId')),{});g=events.get(str(m.get('eventId')),{});mk=market_type(m.get('name',''))
            if not mk or not g:continue
            side=o.get('outcomeType','').lower()
            if side not in ('home','away','over','under'):continue
            emit(dict(id=g['id'],title=g.get('name',''),start=g.get('startEventDate')),mk,side,o.get('points'),o.get('displayOdds',{}).get('american'))
    elif book=='Pinnacle':
        games={g['id']:g for g in data if g.get('type')!='special' and g.get('id') is not None} if isinstance(data,list) else {}
        for m in related or []:
            g=games.get(m.get('matchupId'));mk={'moneyline':'ML','spread':'SPREAD','total':'TOTAL'}.get(m.get('type'))
            if not g or not mk or m.get('period',0)!=0:continue
            teams=g.get('participants',[]);mapping={t['id']:t.get('alignment') for t in teams if t.get('id') is not None}
            e=dict(id=g['id'],title=' @ '.join(t['name'] for t in sorted(teams,key=lambda t:t.get('alignment')=='home')),start=g.get('startTime'))
            for p in m.get('prices',[]):emit(e,mk,p.get('designation') or mapping.get(p.get('participantId')),p.get('points'),p.get('price'))
    elif book=='FanDuel':
        nodes=list(walk(data));games={str(g['eventId']):g for g in nodes if 'openDate' in g and 'name' in g}
        for m in nodes:
            if m.get('inPlay') or m.get('marketStatus','OPEN')!='OPEN':continue
            mk=market_type(m.get('marketName',''));g=games.get(str(m.get('eventId')))
            if not mk or not g:continue
            for p in m.get('runners',[]):
                side=p.get('result',{}).get('type','').lower()
                if side not in ('home','away','over','under'):continue
                emit(dict(id=g['eventId'],title=g['name'],start=g['openDate']),mk,side,p.get('handicap') if mk!='ML' else None,p.get('winRunnerOdds',{}).get('americanDisplayOdds',{}).get('americanOdds'))
    return out
