#!/usr/bin/env python3
"""Read-only public-GET scorer for R138/R139 after their frozen eight-hour gates.

Runs only on the exact committed cohorts; logs raw responses and refuses unknown,
nonfinal, nonbinary, ambiguous, tied or score-disagreeing observations. A displayed
book is not a fill. No prediction or trading endpoint is used.
"""
import argparse, base64, datetime as dt, gzip, hashlib, json, math, random
import urllib.parse, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
LANE = HERE.parent
SPECS = {
    138: ('round_138/cohort.json', '9df09f3aaf741b8355916a250a829fce14102aba3edc331eb4c71a7ff8c3ea06', 13802),
    139: ('round_139/cohort_v2.json', 'a334dfbc2ab3a0dc01d09380aa7226806dd9ac108db86b443f3f91353d963f36', 13902),
}

def iso(x): return dt.datetime.fromisoformat(x.replace('Z', '+00:00'))
def sha(x): return hashlib.sha256(x).hexdigest()
def receipt(url):
    start = dt.datetime.now(dt.timezone.utc).isoformat()
    req = urllib.request.Request(url, headers={'User-Agent':'nba-human-paper-grade/1.0'})
    with urllib.request.urlopen(req, timeout=20) as r:
        raw = r.read(4*1024*1024+1); status = r.status
    if len(raw)>4*1024*1024: raise ValueError('response too large')
    end = dt.datetime.now(dt.timezone.utc).isoformat()
    return {'url':url,'start_utc':start,'end_utc':end,'status':status,
            'sha256':sha(raw),'body_b64':base64.b64encode(raw).decode()}, json.loads(raw)

def validate(row, espn, market):
    errors=[]
    try:
        h=espn['header']; cs=h['competitions']
        if str(h['id'])!=str(row['espn_game_id']) or len(cs)!=1: raise ValueError('game identity or competition count')
        c=cs[0]; status=c['status']['type']
        if status.get('name')!='STATUS_FINAL' or status.get('completed') is not True: raise ValueError('not normal ESPN final')
        teams={}
        for z in c['competitors']:
            team=z['team']['abbreviation']; score=z['score']
            if isinstance(score,bool) or not str(score).isdigit() or team in teams: raise ValueError('invalid scores or teams')
            teams[team]=int(score)
        if len(teams)!=2 or set(teams)!={row['home'],row['away']} or row['team'] not in teams: raise ValueError('team identity mismatch')
        if len(set(teams.values()))!=2: raise ValueError('tied score')
        m=market['market']
        if m.get('ticker')!=row['ticker'] or m.get('status') not in ('settled','finalized') or m.get('result') not in ('yes','no'): raise ValueError('market not matching final binary')
        expected='yes' if teams[row['team']]>teams[row['away'] if row['team']==row['home'] else row['home']] else 'no'
        if m['result']!=expected: raise ValueError('venue disagrees with final winner')
        if row['direction'] not in ('YES','NO'): raise ValueError('direction invalid')
        return int((m['result']=='yes') == (row['direction']=='YES')), []
    except (KeyError,TypeError,ValueError,IndexError) as exc:
        errors.append(str(exc)); return None, errors

def cells(records, seed):
    output={}
    for factor in 'ABC':
        for direction in ('YES','NO'):
            rr=[r for r in records if r['factor']==factor and r['direction']==direction]
            n=len(rr); games=sorted({r['game'] for r in rr})
            costs=[r['ask']+.07*r['ask']*(1-r['ask']) for r in rr]
            stressed=[r for r in rr if r['ask']+.01<1]
            sc=[r['ask']+.01+.07*(r['ask']+.01)*(1-r['ask']-.01) for r in stressed]
            roi=lambda rs,cs: sum(r['y']-c for r,c in zip(rs,cs))/sum(cs) if cs else None
            def ci(stress):
                items=stressed if stress else rr; gs=sorted({x['game'] for x in items})
                if len(gs)<2:return None
                clusters={g:[r for r in items if r['game']==g] for g in gs}; rng=random.Random(seed); vals=[]; effects=[]
                for _ in range(10000):
                    sample=[x for _ in gs for x in clusters[rng.choice(gs)]]
                    cs=[(x['ask']+.01 if stress else x['ask']) for x in sample]
                    cs=[p+.07*p*(1-p) for p in cs]
                    vals.append(roi(sample,cs)); effects.append(sum(x['y']-c for x,c in zip(sample,cs))/len(sample))
                vals.sort(); effects.sort()
                return {'roi':[vals[249],vals[9749]],'hit_minus_cost':[effects[249],effects[9749]],'fragile_under_30_games':len(gs)<30}
            output[factor+'-'+direction]={'n':n,'games':len(games),'dates':int(bool(n)),
                'hits':sum(r['y'] for r in rr),'mean_ask':sum(r['ask'] for r in rr)/n if n else None,
                'hit_minus_ask':sum(r['y']-r['ask'] for r in rr)/n if n else None,
                'ask_log_loss':sum(-math.log(r['ask'] if r['y'] else 1-r['ask']) for r in rr)/n if n else None,
                'ask_brier':sum((r['y']-r['ask'])**2 for r in rr)/n if n else None,
                'roi':roi(rr,costs),'stress_roi':roi(stressed,sc),'stress_untradeable':n-len(stressed),
                'game_ci':ci(False),'stress_game_ci':ci(True),'date_ci':None,
                'p':1,'bh_q':1,'by_q':1,'p_reason':'one date; predeclared minimum not met'}
    return output

def run(round_no):
    rel, expected, seed=SPECS[round_no]; raw=(LANE/rel).read_bytes()
    if sha(raw)!=expected: raise SystemExit('cohort hash mismatch; no outcome query')
    cohort=json.loads(raw); rows=cohort['rows']
    if not rows: raise SystemExit('empty cohort')
    gate=max(iso(r['start_utc']) for r in rows)+dt.timedelta(hours=8)
    if dt.datetime.now(dt.timezone.utc)<gate: raise SystemExit('EMBARGO: no outcome query before '+gate.isoformat())
    receipts=[]; espn={}; markets={}; errors=[]
    for gid in sorted({r['espn_game_id'] for r in rows}):
        url='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?'+urllib.parse.urlencode({'event':gid})
        try: rec,obj=receipt(url);receipts.append(rec);espn[gid]=obj
        except Exception as e: errors.append({'source':'ESPN','id':gid,'error':str(e)[:200]})
    for ticker in sorted({r['ticker'] for r in rows}):
        url='https://api.elections.kalshi.com/trade-api/v2/markets/'+urllib.parse.quote(ticker,safe='')
        try: rec,obj=receipt(url);receipts.append(rec);markets[ticker]=obj
        except Exception as e: errors.append({'source':'Kalshi','id':ticker,'error':str(e)[:200]})
    records=[]; unresolved=[]
    for row in rows:
        gid=row['espn_game_id']; ticker=row['ticker']
        if gid not in espn or ticker not in markets: y,issues=None,['missing source response']
        else: y,issues=validate(row,espn[gid],markets[ticker])
        if issues: unresolved.append({'game':gid,'ticker':ticker,'factor':row['factor'],'direction':row['direction'],'issues':issues});continue
        a=row['ask']
        if not isinstance(a,(int,float)) or not 0<a<1: raise ValueError('invalid frozen ask')
        records.append({'game':gid,'ticker':ticker,'factor':row['factor'],'direction':row['direction'],'y':y,'ask':a})
    result={'round':round_no,'graded_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'gate_utc':gate.isoformat(),
       'cohort_sha256':sha(raw),'receipts':receipts,'errors':errors,'unresolved':unresolved,'records':records,
       'cells':cells(records,seed),'family_size':6,'model_scores':'unknown: no independent model forecast',
       'limitations':'One date; conditional binary paper results only. Displayed asks do not prove fills; fee is unrounded proxy. Independently audit settlement terms and outputs.'}
    path=HERE/('winner_grade_r'+str(round_no)+'_'+dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.json.gz')
    with path.open('xb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z:z.write(json.dumps(result,sort_keys=True).encode())
    print(json.dumps({'artifact':str(path),'records':len(records),'unresolved':len(unresolved),'errors':errors,'cells':result['cells']},indent=2))

def test():
    row={'espn_game_id':'1','home':'HOU','away':'TOR','team':'HOU','ticker':'T','direction':'YES'}
    e={'header':{'id':'1','competitions':[{'status':{'type':{'name':'STATUS_FINAL','completed':True}},'competitors':[{'team':{'abbreviation':'HOU'},'score':'110'},{'team':{'abbreviation':'TOR'},'score':'100'}]}]}}
    m={'market':{'ticker':'T','status':'settled','result':'yes'}}
    assert validate(row,e,m)==(1,[])
    e['header']['competitions'][0]['status']['type']['name']='STATUS_CANCELED';assert validate(row,e,m)[0] is None
    e['header']['competitions'][0]['status']['type']['name']='STATUS_FINAL';m['market']['result']='no';assert validate(row,e,m)[0] is None
    m['market']['result']='yes';e['header']['competitions'][0]['competitors'][0]['score']='100';assert validate(row,e,m)[0] is None
    e['header']['competitions'][0]['competitors'][0]['score']='110';m['market']['result']='scalar';assert validate(row,e,m)[0] is None
    rr=[{'game':'1','factor':'A','direction':'YES','ask':.6,'y':1},{'game':'2','factor':'A','direction':'YES','ask':.4,'y':0}]
    cell=cells(rr,13902)['A-YES'];cost=sum(p+.07*p*(1-p) for p in (.6,.4))
    assert abs(cell['roi']-(1-cost)/cost)<1e-12 and cell['games']==2 and cell['date_ci'] is None
    assert all(cells([],13802)[k]['p']==1 for k in ('A-YES','A-NO','B-YES','B-NO','C-YES','C-NO'))
    print('PASS: final, cancellation, disagreement, tie, nonbinary, ROI, game cluster, empty family')

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--round',type=int,choices=(138,139));p.add_argument('--self-test',action='store_true');a=p.parse_args()
    if a.self_test: test()
    elif a.round: run(a.round)
    else:p.error('choose --round or --self-test')
