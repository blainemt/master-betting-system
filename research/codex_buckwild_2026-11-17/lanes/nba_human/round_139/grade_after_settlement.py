#!/usr/bin/env python3
"""Future-only single-slate paper grader; no orders, no holdout access."""
import base64,datetime as dt,hashlib,json,math,random,urllib.parse,urllib.request
from pathlib import Path
P=Path(__file__).resolve().parent

def ts(x):return dt.datetime.fromisoformat(x.replace('Z','+00:00'))
def get(url):
    start=dt.datetime.now(dt.timezone.utc).isoformat()
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'nba-human-paper-grade/1.0'}),timeout=20) as r: raw=r.read(4*1024*1024+1); status=r.status
    if len(raw)>4*1024*1024:raise ValueError('oversized response')
    end=dt.datetime.now(dt.timezone.utc).isoformat()
    return {'url':url,'start_utc':start,'end_utc':end,'status':status,'sha256':hashlib.sha256(raw).hexdigest(),'body_b64':base64.b64encode(raw).decode()},json.loads(raw)
def main():
    cohort=json.loads((P/'cohort_v2.json').read_text());rows=cohort['rows']
    if not rows:raise SystemExit('no cohort')
    latest=max(ts(x['start_utc']) for x in rows)
    if dt.datetime.now(dt.timezone.utc)<latest+dt.timedelta(hours=8):raise SystemExit('time gate: at least eight hours after latest scheduled tip')
    receipts=[];finalgames=set();outcomes={};errors=[]
    for gid in sorted({x['espn_game_id'] for x in rows}):
        url='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?'+urllib.parse.urlencode({'event':gid})
        try:
            r,b=get(url);receipts.append(r)
            comp=b.get('header',{}).get('competitions',[{}])[0]
            if comp.get('status',{}).get('type',{}).get('completed') is True:finalgames.add(gid)
            else:errors.append('game not final '+gid)
        except Exception as e:errors.append('ESPN '+gid+' '+str(e)[:180])
    for ticker in sorted({x['ticker'] for x in rows}):
        try:
            r,b=get('https://api.elections.kalshi.com/trade-api/v2/markets/'+urllib.parse.quote(ticker,safe=''));receipts.append(r);m=b.get('market',{})
            if m.get('ticker')!=ticker or m.get('status') not in ('settled','finalized') or m.get('result') not in ('yes','no'):
                errors.append('market unsettled or nonbinary '+ticker)
            else:outcomes[ticker]=m['result']
        except Exception as e:errors.append('Kalshi '+ticker+' '+str(e)[:180])
    records=[]
    for row in rows:
        if row['espn_game_id'] not in finalgames or row['ticker'] not in outcomes:continue
        y=int((outcomes[row['ticker']]=='yes')==(row['direction']=='YES'))
        a=row['ask'];fee=.07*a*(1-a);s=row['stress_ask']
        records.append({'factor':row['factor'],'direction':row['direction'],'game':row['espn_game_id'],'y':y,'ask':a,'profit':y-a-fee,'stress_profit':None if s is None else y-s-.07*s*(1-s)})
    def game_ci(rr, stress=False):
        by={g:[z for z in rr if z['game']==g and (not stress or z['stress_profit'] is not None)] for g in {z['game'] for z in rr if not stress or z['stress_profit'] is not None}}
        keys=sorted(by)
        if len(keys)<2:return None
        rng=random.Random(13902); hits_cost=[]; rois=[]
        for _ in range(10000):
            sample=[z for _ in keys for z in by[rng.choice(keys)]]
            a=[z['ask']+.01 if stress else z['ask'] for z in sample]
            costs=[p+.07*p*(1-p) for p in a]
            profits=[z['y']-c for z,c in zip(sample,costs)]
            hits_cost.append(sum(profits)/len(sample));rois.append(sum(profits)/sum(costs))
        hits_cost.sort();rois.sort()
        return {'hit_minus_cost':[hits_cost[249],hits_cost[9749]],'roi':[rois[249],rois[9749]],'warning':'fewer than 30 physical games; fragile'}
    cells={}
    for f in 'ABC':
        for d in ('YES','NO'):
            rr=[x for x in records if x['factor']==f and x['direction']==d];n=len(rr);cost=sum(x['ask']+.07*x['ask']*(1-x['ask']) for x in rr)
            stress_cost=sum((x['ask']+.01)+.07*(x['ask']+.01)*(1-x['ask']-.01) for x in rr if x['stress_profit'] is not None)
            stress_rows=[x for x in rr if x['stress_profit'] is not None]
            cells[f+'-'+d]={'settled_binary_n':n,'games':len(set(x['game'] for x in rr)),'dates':1 if n else 0,'hits':sum(x['y'] for x in rr),'mean_ask':sum(x['ask'] for x in rr)/n if n else None,'hit_minus_ask':sum(x['y']-x['ask'] for x in rr)/n if n else None,'ask_log_loss':sum(-(x['y']*math.log(x['ask'])+(1-x['y'])*math.log1p(-x['ask'])) for x in rr)/n if n else None,'ask_brier':sum((x['y']-x['ask'])**2 for x in rr)/n if n else None,'roi':sum(x['profit'] for x in rr)/cost if cost else None,'stress_roi':sum(x['stress_profit'] for x in stress_rows)/stress_cost if stress_cost else None,'stress_untradeable':n-len(stress_rows),'game_ci':game_ci(rr),'stress_game_ci':game_ci(rr,True),'date_ci':None,'p':1,'bh_q':1,'by_q':1}
    out={'graded_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'cohort_sha256':hashlib.sha256((P/'cohort_v2.json').read_bytes()).hexdigest(),'receipts':receipts,'errors':errors,'records':records,'cells':cells,'note':'One day only: date CI and inferential tests unavailable; game intervals are fragile; nonbinary/unfinalized excluded and reported; conditional binary ROI only.'}
    name=P/('grade_'+dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.json')
    with name.open('x') as f:json.dump(out,f,indent=2);f.write('\n')
    print(json.dumps({'file':str(name),'errors':errors,'cells':cells}))
if __name__=='__main__':main()
