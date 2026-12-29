# Nov 1 day2. Blaine [t639u] 8:49 AM PT: "Ok can you use this to make some more bets for $1.50 each maybe make like 3".
# Up to 3 Kalshi alt N+ YES combos (~$1.50 each, cc 15400), NFL + NBA legs, Model >=78% conservative, one leg per player,
# injury gate (fresh ESPN, no Q/D/O/IR, no NBA DTD/bench), pregame only. Solver prefers players NOT in this morning's 7 open combos
# and penalizes players already used in earlier day2 slips. Best real maker quote, absolute floors 500x/300x/250x, fill check before retry.
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,subprocess,time,os,collections,glob
D='/workspace/master-betting/research/live_snipe/nov1/day2'; ROOT='/workspace/master-betting'; os.chdir(D)
uid='<redacted>'
START=time.strftime('%Y-%m-%dT%H:%M:%S',time.gmtime(time.time()-30)); KNOWN=set()
def P(*a): print(time.strftime('%H:%M:%S'),*a,flush=True)
def bal(): return float(req('GET','/trade-api/v2/portfolio/balance')[1]['balance_dollars'])
AUTH='Blaine Nov 1 8:49 AM PT [t639u]: "Ok can you use this to make some more bets for $1.50 each maybe make like 3"'
USED=collections.Counter()
for f in glob.glob(ROOT+'/data/real_bets/kalshi_nfl_*_2026-11-01_legs.json'):
    for l in json.load(open(f)): USED[l['player']]+=1
DAY2=collections.Counter()
for f in glob.glob(ROOT+'/data/real_bets/kalshi_day2_*_2026-11-01_legs.json'):
    for l in json.load(open(f)): DAY2[l['player']]+=1
def receipt(name,tag):
    G=json.load(open('placed.json'))[tag]; L=json.load(open(G['legs_file']))['legs']
    legs=[dict(ticker=c['ticker'],event=c['event'],side='yes',player=c['player'],team=c['team'],game=c.get('game'),leg=c['leg'],model=round(c['p'],4),model_raw=round(c.get('p_raw',c['p']),4),
               model_source=('NBA all100 rerender Model % (conservative)' if c['ticker'].startswith('KXNBA') else 'NFL forecast conservative (not OOS validated)'),ask=c.get('ask_now',c['price']),start_utc=c['start_utc'],live=False) for c in L]
    b=f'{ROOT}/data/real_bets/kalshi_day2_{name.lower()}_2026-11-01'
    json.dump(legs,open(b+'_legs.json','w'),indent=1); json.dump(dict(receipt=G,authorized_by=AUTH),open(b+'_receipt.json','w'),indent=1,default=str)
    for l in legs: DAY2[l['player']]+=1
    rel='research/live_snipe/nov1/day2'
    subprocess.run(f'cd {ROOT} && git add {b}_legs.json {b}_receipt.json {rel}/runner_day2.py {rel}/place_ab.py {rel}/solve.py {rel}/cands_nfl.py {rel}/cands_nba.py {rel}/placed.json {rel}/{os.path.basename(G["legs_file"])} && git commit -qm "Nov 1 day2 {name} Kalshi combo FILLED {G["mult"]}x ({G["n_legs"]} legs), stake \\${G["stake"]:.2f}, max payout \\${G["max_payout"]:.2f}"',shell=True)
def safe():
    f=req('GET','/trade-api/v2/portfolio/fills?limit=10')[1].get('fills',[])
    new=[x for x in f if x['created_time']>=START and x['market_ticker'] not in KNOWN]
    if new: P('UNKNOWN FILL - stop',[(x['created_time'],x['market_ticker']) for x in new]); return False
    if req('GET','/trade-api/v2/portfolio/orders?status=resting&limit=10')[1].get('orders',[]): P('resting orders - stop'); return False
    for x in [x for x in req('GET',f'/trade-api/v2/communications/rfqs?creator_user_id={uid}&status=open&limit=20')[1].get('rfqs',[]) if x.get('status')=='open']:
        P('cancel own rfq',x['id'],req('DELETE','/trade-api/v2/communications/rfqs/'+x['id'])[0])
    return True
def run(script):
    for _ in range(5):
        r=subprocess.run(['python3',script],capture_output=True,text=True)
        if r.returncode==0: return
        time.sleep(5)
    raise SystemExit('cands failed '+script+r.stderr[-300:])
def build():
    run('cands_nfl.py'); run('cands_nba.py')
    C=[c for c in json.load(open('cands_nfl.json'))+json.load(open('cands_nba.json')) if c['p']>=0.78 and 0.50<=c['price']<=0.98]
    for c in C:
        c['p_true']=c['p']; u=USED[c['player']]
        w=1.06 if u==0 else (1.02 if u<=2 else (1.0 if u<=4 else 0.97))
        if DAY2[c['player']]: w*=0.95**DAY2[c['player']]
        c['p']=c['p']*w; c['gap']=c['p']-c['price']
    return C
P('START balance',bal())
T=[('A',500,[1800,2100,2400,2400],'15400','30'),('B',300,[1000,1200,1500,1800],'15400','30'),('C',250,[800,1000,1200,1500],'15400','30')]
for name,minm,los,cc,mins in T:
    G=json.load(open('placed.json'))
    if any(k.startswith(name+'_') and isinstance(v,dict) and v.get('contracts') for k,v in G.items()): continue
    k=0; t0=time.time()
    while k<6 and time.time()-t0<15*60:
        if not safe(): raise SystemExit
        b=bal(); need=int(cc)/10000*1.08
        if b<need+0.05: P(name,'balance too low',b); break
        k+=1; TAG=f'{name}_r{k}'; lo=los[min(k-1,len(los)-1)]
        C=build(); cf=f'cands_{name}.json'; json.dump(C,open(cf,'w')); out=f'chosen_{TAG}.json'
        s=subprocess.run(['python3','solve.py',str(lo),'7','50','-9',out],capture_output=True,text=True,env=dict(os.environ,CANDS=cf),timeout=600)
        P(TAG,'LO',lo,(s.stdout.splitlines() or [''])[0])
        if s.returncode!=0 or 'infeasible' in s.stdout: P(name,'infeasible at',lo); break
        ch=json.load(open(out))
        for c in ch['legs']: c['p']=c['p_true']
        json.dump(ch,open(out,'w'),indent=1)
        p=subprocess.run(['python3','place_ab.py',D+'/'+out,TAG,str(minm),'3'],capture_output=True,text=True,timeout=900,env=dict(os.environ,AB_RATIO='0.10',AB_CC=cc,AB_MINS=mins))
        for l in (p.stdout+p.stderr[-1500:]).splitlines(): P(' ',l[:400])
        G=json.load(open('placed.json'))
        if isinstance(G.get(TAG),dict) and G[TAG].get('contracts'):
            KNOWN.add(G[TAG]['market']); P('FILLED',name,G[TAG]['mult'],'x stake',G[TAG]['stake'])
            receipt(name,TAG); time.sleep(65); break
        if TAG in G: P('guard existing',TAG); raise SystemExit
        time.sleep(3)
P('RUNNER END balance',bal())
