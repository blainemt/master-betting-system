#!/usr/bin/env python3
"""Screen only fresh, same-response native order books. No writes to services."""
import collections, datetime as dt, gzip, hashlib, json, math, re, urllib.parse
from pathlib import Path
import capture as c
P=Path(__file__).resolve().parent
DAY='2026-12-01'

# ESPN and Kalshi use a few different team abbreviations.
ALIASES={'GS':'GSW','NY':'NYK','NO':'NOP','SA':'SAS','UTAH':'UTA','PHO':'PHX','WSH':'WAS'}
def norm(t):return ALIASES.get(t,t)
def when(s):return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
def rulekey(s):return re.sub(r'-?\d+(?:\.\d+)?','#',s or '')
def fields(m,series,event):
    ticker=m.get('ticker','');sub=m.get('yes_sub_title','');strike=m.get('floor_strike')
    if m.get('event_ticker')!=event or m.get('status') not in ('active','open') or m.get('strike_type')!='greater' or m.get('cap_strike') is not None:return None
    try: z=float(strike)
    except (TypeError,ValueError):return None
    if not math.isfinite(z) or abs((z-math.floor(z))-.5)>1e-7:return None
    if series=='KXNBASPREAD':
        a=re.fullmatch(r'(.+?) wins by over (-?\d+(?:\.\d+)?) points',sub)
        if not a or abs(float(a.group(2))-z)>1e-7:return None
        key=a.group(1)
    elif series=='KXNBATOTAL':
        a=re.fullmatch(r'Over (-?\d+(?:\.\d+)?) points',sub)
        if not a or abs(float(a.group(1))-z)>1e-7:return None
        key='total'
    else:
        a=re.fullmatch(r'(.+?): (\d+)\+',sub)
        prefix=ticker.rsplit('-',1)[0]
        if not a or abs(float(a.group(2))-.5-z)>1e-7 or not ticker.endswith('-'+a.group(2)):return None
        key=(prefix,a.group(1))
    if not m.get('rules_primary') or not m.get('rules_secondary'):return None
    return {'ticker':ticker,'strike':z,'key':key,'primary':rulekey(m['rules_primary']),'secondary':m['rules_secondary']}

def book(b,side):
    fp=b.get('orderbook_fp',{});lev=fp.get(side+'_dollars') or []
    try:
        levels=[(float(p),float(sz)) for p,sz in lev if math.isfinite(float(p)) and math.isfinite(float(sz)) and 0<float(p)<1 and float(sz)>0]
    except (ValueError,TypeError):return None
    if not levels:return None
    px=max(p for p,_ in levels);size=sum(q for p,q in levels if p==px)
    return (px,size) if size>=1 else None

def main():
    src=P/(DAY+'.metadata.json.gz'); data=json.load(gzip.open(src,'rt')); target=dt.date.fromisoformat(DAY)
    wall=dt.datetime.now(c.PT)
    if wall.date()+dt.timedelta(days=1)!=target or not dt.time(18)<=wall.time()<dt.time(23,59,59,999999):raise SystemExit('outside preregistered window')
    if data['errors'] or not all(data['pagination_complete'].values()):raise SystemExit('incomplete metadata')
    marker=P/(DAY+'.screen.claimed.json')
    with marker.open('x') as f:json.dump({'at':c.now()},f)
    sd=data['receipts'][0]['body']['events']; schedules={}
    for e in sd:
        try:
            cs=e['competitions'][0]['competitors'];names=frozenset(norm(z['team']['abbreviation']) for z in cs)
            if len(names)!=2 or e['status']['type']['state']!='pre':continue
            game={'id':str(e['id']),'start':e['date']};schedules.setdefault(names,[]).append(game)
        except (KeyError,TypeError,IndexError):continue
    counts=collections.Counter();pairs=[]
    for rec in data['receipts'][1:]:
        for ev in rec['body']['events']:
            series=ev.get('series_ticker'); et=ev.get('event_ticker','');sub=ev.get('sub_title','')
            if series not in c.SERIES or not et.startswith(series+'-26DEC01'):continue
            m=re.fullmatch(r'([A-Z]+) vs ([A-Z]+) \(Dec 1\)',sub)
            if not m:counts['event_name_ambiguous']+=1;continue
            games=schedules.get(frozenset(norm(x) for x in m.groups()),[])
            if len(games)!=1:counts['schedule_not_unique']+=1;continue
            game=games[0]; counts['events_matched']+=1
            groups=collections.defaultdict(list)
            for market in ev.get('markets',[]):
                row=fields(market,series,et)
                if row:groups[row['key']].append(row)
                else:counts['market_ineligible']+=1
            for key,rows in groups.items():
                rows.sort(key=lambda z:(z['strike'],z['ticker']))
                if len({z['strike'] for z in rows})!=len(rows):counts['duplicate_strike_group']+=1;continue
                for i in range(0,len(rows)-1,2):
                    low,high=rows[i:i+2]
                    if low['primary']!=high['primary'] or low['secondary']!=high['secondary']:
                        counts['rule_mismatch']+=1;continue
                    pairs.append({'family':series,'direction':'increasing','game':game,'event':et,'easy_yes':low,'hard_no':high})
    counts['candidate_pairs']=len(pairs); reads=[];qualified=[]
    for i in range(0,len(pairs),20):
        chunk=pairs[i:i+20];ticks=[z[leg]['ticker'] for z in chunk for leg in ('easy_yes','hard_no')]
        url=c.BASE+'markets/orderbooks?'+urllib.parse.urlencode([('tickers',t) for t in ticks]);r=c.get(url);reads.append(r)
        elapsed=(r['end_mono_ns']-r['start_mono_ns'])/1e9
        try:
            raw=r['body']['orderbooks'];books={x['ticker']:x for x in raw}
            if r.get('status')!=200 or len(books)!=len(raw) or set(books)!=set(ticks):raise ValueError('incomplete or duplicate book')
            if elapsed>5 or abs((when(r['end_utc'])-when(r['start_utc'])).total_seconds()-elapsed)>2:raise ValueError('slow or discontinuous clock')
        except (KeyError,TypeError,ValueError):counts['batch_failed_pairs']+=len(chunk);continue
        for pair in chunk:
            if (when(pair['game']['start'])-when(r['end_utc'])).total_seconds()<3600:counts['late_pair']+=1;continue
            lo=books[pair['easy_yes']['ticker']];hi=books[pair['hard_no']['ticker']]
            ln,ly=book(lo,'no'),book(lo,'yes');hn,hy=book(hi,'no'),book(hi,'yes')
            if not all((ln,ly,hn,hy)):counts['missing_size_pair']+=1;continue
            if ly[0]+ln[0]>1.000000001 or hy[0]+hn[0]>1.000000001:counts['crossed_book']+=1;continue
            a1=1-ln[0];a2=1-hy[0]
            fee=lambda a:.07*a*(1-a)
            cost=a1+a2+fee(a1)+fee(a2);s1=min(.99,a1+.01);s2=min(.99,a2+.01);stress=s1+s2+fee(s1)+fee(s2)
            qualified.append({'family':pair['family'],'direction':pair['direction'],'game_id':pair['game']['id'],'start':pair['game']['start'],'event':pair['event'],'easy_yes':pair['easy_yes']['ticker'],'hard_no':pair['hard_no']['ticker'],'ask_yes':a1,'ask_no':a2,'size_yes':ln[1],'size_no':hy[1],'read_start':r['start_utc'],'read_end':r['end_utc'],'read_sha256':r.get('sha256'),'margin':1-cost,'stress_margin':1-stress})
    counts['qualified_pairs']=len(qualified)
    out={'date':DAY,'counts':dict(counts),'pairs':qualified,'outcomes_accessed':False,'warning':'Displayed prices are not fills; payoff bound conditional on binary settlement; cancellations or DNP may settle at fair value.'}
    artifact={'meta_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'screen_sha256':hashlib.sha256((P/'screen.py').read_bytes()).hexdigest(),'reads':reads,'results':out}
    raw=json.dumps(artifact,sort_keys=True,separators=(',',':'),allow_nan=False).encode();dest=P/(DAY+'.books.json.gz')
    with dest.open('xb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as g:g.write(raw)
    out['receipt_sha256']=hashlib.sha256(dest.read_bytes()).hexdigest()
    with (P/(DAY+'.screen.json')).open('x') as f:json.dump(out,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
    print(json.dumps({'counts':dict(counts),'receipt_sha256':out['receipt_sha256'],'compressed_bytes':dest.stat().st_size}))
if __name__=='__main__':main()
