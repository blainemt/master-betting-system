#!/usr/bin/env python3
"""Post-embargo paper-only settlement scorer for R140's frozen validation slate."""
import datetime as dt, hashlib, json, math, subprocess, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

P=Path(__file__).resolve().parent; ROOT=P.parents[4]; PT=ZoneInfo('America/Los_Angeles')
def get(url):
    req=urllib.request.Request(url,headers={'User-Agent':'paper-research/1.0','Accept':'application/json'})
    with urllib.request.urlopen(req,timeout=20) as r:return json.load(r)
def committed(path):
    rel=str(path.relative_to(ROOT));rev=subprocess.check_output(['git','log','-1','--format=%H','--',rel],cwd=ROOT,text=True).strip()
    if not rev or subprocess.check_output(['git','show',rev+':'+rel],cwd=ROOT)!=path.read_bytes():raise ValueError('uncommitted or changed frozen file: '+rel)
    return rev
def loss(y,p):return -y*math.log(p)-(1-y)*math.log1p(-p)
def main():
    if dt.datetime.now(PT)<dt.datetime(2026,12,2,10,tzinfo=PT):raise RuntimeError('sealed until Dec 2 10:00 PT')
    if (P/'graded.json').exists() or (P/'settlement_receipt.json').exists():raise RuntimeError('existing grade retained')
    revisions={n:committed(P/n) for n in ('PREREG.md','capture.py','summary.json','receipt.json.gz','verification.json')}
    summary=json.loads((P/'summary.json').read_text());verification=json.loads((P/'verification.json').read_text())
    if hashlib.sha256((P/'receipt.json.gz').read_bytes()).hexdigest()!=summary['receipt_sha256'] or verification['receipt_sha256']!=summary['receipt_sha256'] or verification['result']!='PASS':raise ValueError('receipt verification mismatch')
    legs=summary['selections'];ids={x['event_id'] for x in legs}
    if not legs or not summary['clock_valid']:raise ValueError('empty or invalid frozen cohort')
    data=get('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261201&limit=100')
    games=[e for e in data['events'] if str(e['id']) in ids]
    if len(games)!=len(ids) or any(not e['competitions'][0]['status']['type'].get('completed') for e in games):raise RuntimeError('enrolled game not final')
    markets={}
    for row in legs:
        t=row['ticker']; m=get('https://api.elections.kalshi.com/trade-api/v2/markets/'+urllib.parse.quote(t,safe=''))['market']
        if m.get('ticker')!=t or m.get('status') not in ('settled','finalized'):raise RuntimeError('market not final: '+t)
        markets[t]=m
    binary=[];other=[]
    for row in legs:
        m=markets[row['ticker']];result=m.get('result');value=m.get('settlement_value_dollars',m.get('settlement_value'))
        try:
            scalar=float(value) if value is not None else None
            expected=(1.0 if result=='yes' else 0.0) if m.get('settlement_value_dollars') is not None else (100.0 if result=='yes' else 0.0)
            valid_value=scalar is None or abs(scalar-expected)<1e-9
        except (ValueError,TypeError):valid_value=False
        if result not in ('yes','no') or not valid_value:
            other.append({'ticker':row['ticker'],'result':result,'settlement_value':value});continue
        binary.append((row,int(result=='yes')))
    def metrics(key):
        if not binary:return None
        return {'mean_forecast':sum(r[key] for r,y in binary)/len(binary),'mean_outcome':sum(y for r,y in binary)/len(binary),'log_loss':sum(loss(y,r[key]) for r,y in binary)/len(binary),'brier':sum((y-r[key])**2 for r,y in binary)/len(binary),'deciles':[{'decile':i,'n':len(z),'mean_forecast':sum(r[key] for r,y in z)/len(z),'mean_outcome':sum(y for r,y in z)/len(z)} for i in range(10) if (z:=[(r,y) for r,y in binary if i/10<=r[key]<(i+1)/10])]}
    def economics(stress):
        bets=[]
        for r,y in binary:
            if len(r['adjusted_screen'])!=1:continue
            side=r['adjusted_screen'][0];ask=r[side+'_ask']+stress
            if ask>=1:continue
            cost=ask+.07*ask*(1-ask);bets.append((y if side=='yes' else 1-y,cost))
        if not bets:return {'n':0,'roi':None,'ci95':None}
        return {'n':len(bets),'hits':sum(y for y,c in bets),'roi':sum(y-c for y,c in bets)/sum(c for y,c in bets),'ci95':None}
    n_games=len({r['event_id'] for r,y in binary})
    # This one-game protocol cannot estimate between-game uncertainty or multiplicity-adjusted significance.
    if n_games>=30:raise RuntimeError('registered clustered inference required; descriptive scorer refuses this cohort')
    # Blend fitted on this validation cohort is descriptive and overfit, not an OOS forecast.
    blends=[(sum(loss(y,min(1-1e-8,max(1e-8,(1-w)*r['mid']+w*r['p_sim']))) for r,y in binary),w) for w in [i/100 for i in range(101)]] if binary else []
    blends_ask=[(sum(loss(y,min(1-1e-8,max(1e-8,(1-w)*r['yes_ask']+w*r['p_sim']))) for r,y in binary),w) for w in [i/100 for i in range(101)]] if binary else []
    differences={name: {'brier':sum((y-r['p_adjusted'])**2-(y-r[key])**2 for r,y in binary)/len(binary), 'log_loss':sum(loss(y,r['p_adjusted'])-loss(y,r[key]) for r,y in binary)/len(binary)} for name,key in [('versus_baseline','p_sim'),('versus_ask','yes_ask'),('versus_mid','mid')]} if binary else {}
    result={'paired_mixture_minus_comparator':differences,'descriptive_blend_weight_mid':min(blends)[1] if blends else None,'descriptive_blend_weight_ask':min(blends_ask)[1] if blends_ask else None,'graded_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'receipt_sha256':summary['receipt_sha256'],'revisions':revisions,'enrolled':len(legs),'binary':len(binary),'games':n_games,'other':other,'scores':{k:metrics(k) for k in ('mid','yes_ask','p_sim','p_adjusted')},'economics':{'ask':economics(0),'ask_plus_1c':economics(.01)},'game_cluster_ci':None,'p_values':None,'bh_q':None,'by_q':None,'planned_tests':2,'tests_run':0,'reason':'fewer than 30 physical games; preregistration forbids inference','promotion':'NOT ELIGIBLE','roi_conditional_on_binary_settlement':True}
    receipt={'games':[{'id':str(e['id']),'completed':True} for e in games],'markets':{k:{field:v.get(field) for field in ('ticker','status','result','settlement_value','settlement_value_dollars')} for k,v in markets.items()}}
    (P/'settlement_receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');(P/'graded.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
