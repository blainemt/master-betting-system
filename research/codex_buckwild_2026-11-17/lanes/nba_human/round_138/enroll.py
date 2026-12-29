#!/usr/bin/env python3
"""Reconstruct prospective enrollment exclusively from immutable exact-byte receipt."""
import base64,datetime as dt,gzip,hashlib,json,math,urllib.parse
from pathlib import Path
from zoneinfo import ZoneInfo
P=Path(__file__).resolve().parent; PT=ZoneInfo('America/Los_Angeles'); TARGET=dt.date(2026,12,1)
ALIASES={'NY':'NYK','GS':'GSW','UTAH':'UTA','NO':'NOP','SA':'SAS','WSH':'WAS'}
def canon(x):return ALIASES.get(x,x)
def ts(s):return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
def body(r):
    raw=base64.b64decode(r['body_b64'],validate=True)
    assert hashlib.sha256(raw).hexdigest()==r['sha256']
    return json.loads(raw)
def game(e):
    c=e['competitions'][0]
    by={x['homeAway']:x for x in c['competitors']}
    return c,by,ts(e['date'])
def main():
    data=json.load(gzip.open(P/'receipt.json.gz','rt'))
    assert data['protocol_sha256']==hashlib.sha256((P/'PREREG.md').read_bytes()).hexdigest()
    assert data['pagination_complete'] and not data['errors']
    schedules={}; events=[]; books={}
    for r in data['receipts']:
        b=body(r); u=r['url']
        if 'scoreboard?' in u:
            day=urllib.parse.parse_qs(urllib.parse.urlparse(u).query)['dates'][0];schedules[day]=b['events']
        elif '/events?' in u:events.extend(b['events'])
        elif '/orderbook?' in u:books[u.split('/markets/')[1].split('/orderbook')[0]]=(r,b)
    assert set(schedules)=={'20261128','20261129','20261130','20261201'}
    previous={}; unresolved=set()
    for day in ('20261128','20261129','20261130'):
        for e in schedules[day]:
            c,teams,start=game(e); local=start.astimezone(PT).date()
            for x in teams.values():
                k=canon(x['team']['abbreviation']);key=(k,local)
                if e.get('status',{}).get('type',{}).get('completed') is True:previous[key]=True
                else:unresolved.add(key)
    byevent={e['event_ticker']:e for e in events if '26DEC01' in e.get('event_ticker','')}
    rows=[]; exclusions=[]; counts={'schedule_target':len(schedules['20261201']),'matched_games':0,'unmatched_games':0,'eligible_factor_teams':{'A':0,'B':0,'C':0}}
    for e in schedules['20261201']:
        c,teams,start=game(e)
        home=canon(teams['home']['team']['abbreviation']);away=canon(teams['away']['team']['abbreviation'])
        key='KXNBAGAME-26DEC01'+away+home
        if start.astimezone(PT).date()!=TARGET or e.get('status',{}).get('type',{}).get('state')!='pre' or key not in byevent:
            counts['unmatched_games']+=1;exclusions.append([e['id'],'schedule/status/event mismatch']);continue
        event=byevent[key]
        if event.get('series_ticker')!='KXNBAGAME' or event.get('product_metadata',{}).get('competition_scope')!='Game':
            counts['unmatched_games']+=1;exclusions.append([e['id'],'scope']);continue
        counts['matched_games']+=1
        for side in ('away','home'):
            team=canon(teams[side]['team']['abbreviation'])
            days=[TARGET-dt.timedelta(days=i) for i in (1,2,3)]
            if any((team,d) in unresolved for d in days):
                exclusions.append([e['id'],team,'unfinished prior game']);continue
            hits=[d for d in days if (team,d) in previous]
            conditions=[]
            if days[0] in hits:conditions.append('A')
            if len(hits)>=2:conditions.append('B')
            if side=='away' and home in ('DEN','UTA') and c.get('neutralSite') is False:
                city=c.get('venue',{}).get('address',{}).get('city','').lower()
                if (home=='DEN' and city=='denver') or (home=='UTA' and city=='salt lake city'):conditions.append('C')
                else:exclusions.append([e['id'],team,'altitude venue uncertain'])
            if not conditions:continue
            markets=[m for m in event.get('markets',[]) if m.get('ticker')==key+'-'+team]
            if len(markets)!=1:exclusions.append([e['id'],team,'market identity']);continue
            m=markets[0];subtitle=m.get('yes_sub_title','')
            # Canonical suffix identifies team; winner wording must agree with the contract subtitle.
            if m.get('title')!=subtitle+' wins' or not m.get('rules_primary','').startswith('If '+subtitle+' wins ') or m.get('market_type')!='binary' or m.get('status')!='active':
                exclusions.append([e['id'],team,'winner terms']);continue
            for f in conditions:counts['eligible_factor_teams'][f]+=1
            if m['ticker'] not in books:exclusions.append([e['id'],team,'missing book']);continue
            rec,book=books[m['ticker']]
            if ts(rec['end_utc'])>start-dt.timedelta(minutes=60):exclusions.append([e['id'],team,'late book']);continue
            ob=book.get('orderbook_fp',{})
            for direction,opposite in (('YES','no_dollars'),('NO','yes_dollars')):
                levels=ob.get(opposite) or []
                try:
                    bid,size=max((float(v[0]),float(v[1])) for v in levels)
                    ask=round(1-bid,8)
                    if not(0<ask<1 and size>=1):raise ValueError('invalid ask/depth')
                except (ValueError,TypeError):exclusions.append([e['id'],team,direction,'invalid ask/depth']);continue
                for factor in conditions:
                    rows.append({'factor':factor,'direction':direction,'espn_game_id':e['id'],'target_date':str(TARGET),'start_utc':start.isoformat(),'team':team,'home':home,'away':away,'prior_game_dates':[str(d) for d in hits], 'ticker':m['ticker'],'subtitle':subtitle,'rules_primary':m['rules_primary'],'rules_secondary':m['rules_secondary'],'ask':ask,'depth':size,'fee_proxy':.07*ask*(1-ask),'stress_ask':round(ask+.01,8) if ask+.01<1 else None,'book_start_utc':rec['start_utc'],'book_end_utc':rec['end_utc'],'book_sha256':rec['sha256']})
    counts['enrolled']={f+'-'+d:sum(x['factor']==f and x['direction']==d for x in rows) for f in 'ABC' for d in ('YES','NO')}
    out={'counts':counts,'rows':rows,'exclusions':exclusions,'receipt_sha256':hashlib.sha256((P/'receipt.json.gz').read_bytes()).hexdigest()}
    (P/'cohort.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'counts':counts,'exclusions':exclusions,'unique_games':len(set(x['espn_game_id'] for x in rows))}))
if __name__=='__main__':main()
