#!/usr/bin/env python3
"""Independent preregistered early-tip public GET capture."""
import datetime as dt, gzip, json, urllib.parse, sys
import capture as c
H=c.H; UTC=c.UTC; ET=c.ET; PT=c.PT

def select(schedules,events,target,cutoff):
    games=[]; seen_games=set(); counts={'early_non_neutral_pregame':0,'date_events':0,'selected_games':0}; rows=[]; used=set();seen_events=set()
    for e in schedules:
        try:
            eid=str(e['id']);when=dt.datetime.fromisoformat(e['date'].replace('Z','+00:00'));local=when.astimezone(ET);comp=e['competitions'][0];teams=comp['competitors']
            if eid in seen_games: raise ValueError('duplicate schedule')
            seen_games.add(eid)
            if local.date()!=target or local.weekday()>=5 or local.hour>=18 or e.get('status',{}).get('type',{}).get('state')!='pre' or comp.get('neutralSite') is not False or len(teams)!=2:continue
            aliases={}
            for t in teams:
                side=t['homeAway']; names={c.norm(t['team'].get(k,'')) for k in ('displayName','shortDisplayName','location','name')};names.discard('')
                if side in aliases:raise ValueError('duplicate homeAway')
                aliases[side]=names
            if set(aliases)!={'home','away'}:continue
            games.append({'id':eid,'start':when,'aliases':aliases})
        except (KeyError,IndexError,TypeError):continue
    counts['early_non_neutral_pregame']=len(games)
    prefix='KXNCAAMBGAME-'+target.strftime('%y%b%d').upper()
    for e in events:
        ticker=e.get('event_ticker','')
        if not ticker.startswith(prefix):continue
        if ticker in seen_events:raise ValueError('duplicate event')
        seen_events.add(ticker);counts['date_events']+=1
        try:
            q=c.quotes(e);names=list(q);found=[]
            for g in games:
                home=[n for n in names if n in g['aliases']['home']];away=[n for n in names if n in g['aliases']['away']]
                if len(home)==len(away)==1 and home[0]!=away[0]:found.append((g,home[0],away[0]))
            if len(found)!=1:raise ValueError('no unique early home match')
            g,home,away=found[0]
            if g['id'] in used:raise ValueError('duplicate game')
            if (g['start']-cutoff).total_seconds()<7200:raise ValueError('too near start')
            p=q[home]['yes_ask']/(q[home]['yes_ask']+q[away]['yes_ask'])
            rows.append({'event_ticker':ticker,'schedule_id':g['id'],'scheduled_start':g['start'].isoformat(),'neutralSite':False,'home':q[home],'away':q[away],'forecasts':{'p0':p,'plus_015':c.adj(p,.15),'minus_015':c.adj(p,-.15)}});used.add(g['id'])
        except (ValueError,KeyError,TypeError) as err:
            key='excluded_'+str(err);counts[key]=counts.get(key,0)+1
    counts['selected_games']=len(rows);return rows,counts

def main(target):
    date=dt.date.fromisoformat(target);now=dt.datetime.now(PT)
    if date==dt.date(2026,12,2):valid=(now.date()==dt.date(2026,11,30) or now.date()==dt.date(2026,12,1) or (now.date()==date and now.time()<dt.time(10)))
    else:valid=(dt.date(2026,12,3)<=date<=dt.date(2026,12,15) and now.date()==date and now.time()<dt.time(10))
    if not valid:raise ValueError('outside prereg slot')
    c.write_once(H/('v2-'+target+'.claimed.json'),{'at':now.isoformat(),'target':target})
    reads=[];selected=[];counts={};errors=[]
    try:
        url='https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?'+urllib.parse.urlencode({'dates':date.strftime('%Y%m%d'),'limit':1000,'groups':50})
        r=c.get(url);reads.append(r);schedules=c.body(r)['events'];events=[];cursor='';seen=set();complete=False
        for _ in range(10):
            q={'series_ticker':'KXNCAAMBGAME','status':'open','with_nested_markets':'true','limit':200}
            if cursor:q['cursor']=cursor
            r=c.get(c.BASE+'events?'+urllib.parse.urlencode(q));reads.append(r);data=c.body(r)
            if not isinstance(data.get('events'),list):raise ValueError('events absent')
            events.extend(data['events']);cursor=data.get('cursor') or ''
            if not cursor:complete=True;break
            if cursor in seen:raise ValueError('repeated cursor')
            seen.add(cursor)
        if not complete:raise ValueError('incomplete pagination')
        selected,counts=select(schedules,events,date,dt.datetime.fromisoformat(reads[-1]['end']))
    except Exception as err:errors.append(f'{type(err).__name__}: {str(err)[:200]}');selected=[];counts={}
    receipt={'target':target,'reads':reads,'prereg_sha256':c.sha((H/'PREREG_v2.md').read_bytes()),'code_sha256':c.sha((H/'capture_v2.py').read_bytes()),'dependency_sha256':c.sha((H/'capture.py').read_bytes())}
    raw=json.dumps(receipt,sort_keys=True,separators=(',',':'),allow_nan=False).encode();path=H/('v2-'+target+'.receipt.json.gz')
    with path.open('xb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z:z.write(raw)
    summary={'target':target,'counts':counts,'selected':selected,'errors':errors,'receipt_sha256':c.sha(path.read_bytes()),'status':'NEEDS_FORWARD_DATA' if selected else 'COVERAGE_FAILURE'}
    c.write_once(H/('v2-'+target+'.cohort.json'),summary);print(json.dumps({k:v for k,v in summary.items() if k!='selected'},sort_keys=True))
if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('capture_v2.py YYYY-MM-DD')
    main(sys.argv[1])
