#!/usr/bin/env python3
"""Grade the frozen Dec 1 price cohort, no earlier than eight hours after last tip.
Public GET only. Never updates or rewrites the captured cohort or preregistration.
"""
import base64,collections,datetime as dt,gzip,hashlib,json,math,random,statistics,time,urllib.parse,urllib.request
from pathlib import Path
P=Path(__file__).resolve().parent
API='https://api.elections.kalshi.com/trade-api/v2/markets?'
def parse(s):return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
def now():return dt.datetime.now(dt.timezone.utc)
def get(url):
    start=now();m=time.monotonic_ns();out={'url':url,'start_utc':start.isoformat()}
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'paper-ladder-grade/1.0'})
        with urllib.request.urlopen(req,timeout=15) as f:raw=f.read(12_000_001);out['status']=f.status
        if len(raw)>12_000_000:raise ValueError('response too large')
        out['body_b64']=base64.b64encode(raw).decode();out['sha256']=hashlib.sha256(raw).hexdigest()
    except Exception as e:out['error']=f'{type(e).__name__}: {e}'[:200]
    out['end_utc']=now().isoformat();out['elapsed_ns']=time.monotonic_ns()-m
    return out

def score(pairs,markets):
    valid=[];counts=collections.Counter()
    for x in pairs:
        lo=markets.get(x['easy_yes']);hi=markets.get(x['hard_no'])
        if not lo or not hi:counts['missing_market']+=1;continue
        if lo.get('status') not in ('settled','finalized') or hi.get('status') not in ('settled','finalized'):
            counts['unsettled']+=1;continue
        if lo.get('result') not in ('yes','no') or hi.get('result') not in ('yes','no'):
            counts['nonbinary_or_void']+=1;continue
        y1=int(lo['result']=='yes');y2=int(hi['result']=='no')
        if y1+y2<1:counts['nesting_violation']+=1;continue
        a,b=x['ask_yes'],x['ask_no'];fee=lambda v:.07*v*(1-v);cost=a+b+fee(a)+fee(b)
        a2,b2=min(.99,a+.01),min(.99,b+.01);stress=a2+b2+fee(a2)+fee(b2)
        valid.append({'family':x['family'],'game_id':x['game_id'],'y1':y1,'y2':y2,'a1':a,'a2':b,'cost':cost,'profit':y1+y2-cost,'stress_cost':stress,'stress_profit':y1+y2-stress})
    counts['binary_pairs']=len(valid);out={}
    for fam in ('KXNBASPREAD','KXNBATOTAL','KXNBAPTS'):
        group=[z for z in valid if z['family']==fam]
        if not group:out[fam]={'n':0};continue
        by=collections.defaultdict(list)
        for z in group:by[z['game_id']].append(z)
        games=sorted(by);rng=random.Random(13700);draw=[]
        for _ in range(10000):
            sample=[row for _ in games for row in by[rng.choice(games)]]
            draw.append(sum(z['profit'] for z in sample)/sum(z['cost'] for z in sample))
        draw.sort();out[fam]={'n':len(group),'games':len(games),'hit_rate':sum(z['y1']+z['y2'] for z in group)/(2*len(group)),
            'ask_mean':sum(z['a1']+z['a2'] for z in group)/(2*len(group)),
            'ask_log_loss':sum(-y*math.log(a)-(1-y)*math.log1p(-a) for z in group for y,a in ((z['y1'],z['a1']),(z['y2'],z['a2'])))/(2*len(group)),
            'ask_brier':sum((y-a)**2 for z in group for y,a in ((z['y1'],z['a1']),(z['y2'],z['a2'])))/(2*len(group)),
            'roi':sum(z['profit'] for z in group)/sum(z['cost'] for z in group),
            'roi_ci_game':[draw[249],draw[9749]],
            'stress_roi':sum(z['stress_profit'] for z in group)/sum(z['stress_cost'] for z in group),
            'p_value':1.0,'bh_q':1.0,'by_q':1.0,'reason':'one game date; preregistered >=10 dates unavailable'}
    return {'counts':dict(counts),'families':out,'planned_tests':6,'settlement_tests_passing_minimum':0,'interpretation':'Paper asks, not fills; nonbinary cases excluded and counted; quote cohort covers one date only.'}

def main():
    path=P/'2026-12-01.screen.json';cohort=json.loads(path.read_text());pairs=cohort['pairs']
    earliest=max(parse(x['start']) for x in pairs)+dt.timedelta(hours=8)
    if now()<earliest:raise SystemExit('Not fetching results before '+earliest.isoformat())
    reads=[];markets={};errors=[]
    for event in sorted({x['event'] for x in pairs}):
        cursor='';seen=set()
        for page in range(20):
            q={'event_ticker':event,'limit':1000}
            if cursor:q['cursor']=cursor
            r=get(API+urllib.parse.urlencode(q));reads.append(r)
            if r.get('status')!=200:errors.append(event+': '+r.get('error','HTTP error'));break
            obj=json.loads(base64.b64decode(r['body_b64']))
            if not isinstance(obj.get('markets'),list):errors.append(event+': malformed markets');break
            for item in obj['markets']:
                if item.get('ticker') in markets:errors.append(event+': duplicate ticker')
                else:markets[item.get('ticker')]=item
            cursor=obj.get('cursor') or ''
            if not cursor:break
            if cursor in seen:errors.append(event+': repeated cursor');break
            seen.add(cursor)
        else:errors.append(event+': page cap')
        time.sleep(.15)
    result=score(pairs,markets);result.update({'retrieval_errors':errors,'cohort_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'generated_at':now().isoformat()})
    stamp=now().strftime('%Y%m%dT%H%M%SZ');dest=P/('settlement_'+stamp+'.json.gz')
    with dest.open('xb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as g:g.write(json.dumps({'reads':reads,'result':result},sort_keys=True,separators=(',',':'),allow_nan=False).encode())
    print(json.dumps(result,sort_keys=True))
if __name__=='__main__':main()
