# Nov 1 NFL Kalshi combos. Blaine [t622u] Oct 31 5:07 PM PT "nfl bets $1.50 each, the way that I like it"; 5:11 PM stake $1.50-$2.25, 3 bets.
# Three combos: N1000 (accept >=600x), N500 (>=300x), N250 (>=150x). Legs: one per player, Model >=78% (conservative), pregame, injury-gated (no Q/D/O/IR).
# Accept best real quote fast (ratio floor 30%), ignore maker <redacted>, rebuild + requote on leg change / short quotes. One fill each.
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,subprocess,time,os
D='/workspace/master-betting/research/live_snipe/nov1/nfl'; ROOT='/workspace/master-betting'; os.chdir(D)
uid='<redacted>'
START=time.strftime('%Y-%m-%dT%H:%M:%S',time.gmtime(time.time()-30)); KNOWN=set()
def P(*a): print(time.strftime('%H:%M:%S'),*a,flush=True)
def bal(): return float(req('GET','/trade-api/v2/portfolio/balance')[1]['balance_dollars'])
N='Blaine Oct 31 5:07 PM PT [t622u]: "Can you make some nfl bets for $1.50 each, the way that I like it"; 5:11 PM: $1.50-$2.25 per parlay, 3 bets'
def receipt(name,tag):
    G=json.load(open('placed.json'))[tag]; L=json.load(open(G['legs_file']))['legs']
    legs=[dict(ticker=c['ticker'],event=c['event'],side='yes',player=c['player'],team=c['team'],game=c['game'],leg=c['leg'],model=round(c['p'],4),model_raw=round(c['p_raw'],4),ask=c.get('ask_now',c['price']),proj_mean=c.get('mean'),start_utc=c['start_utc'],live=False) for c in L]
    b=f'{ROOT}/data/real_bets/kalshi_nfl_{name.lower()}_2026-11-01'
    json.dump(legs,open(b+'_legs.json','w'),indent=1); json.dump(dict(receipt=G,authorized_by=N),open(b+'_receipt.json','w'),indent=1,default=str)
    subprocess.run(f'cd {ROOT} && git add {b}_legs.json {b}_receipt.json research/live_snipe/nov1/nfl/*.py research/live_snipe/nov1/nfl/placed.json research/live_snipe/nov1/nfl/{os.path.basename(G["legs_file"])} && git commit -qm "Nov 1 NFL {name} Kalshi combo FILLED {G["mult"]}x ({G["n_legs"]} legs), stake \\${G["stake"]:.2f}, max payout \\${G["max_payout"]:.2f}"',shell=True)
def safe():
    f=req('GET','/trade-api/v2/portfolio/fills?limit=10')[1].get('fills',[])
    new=[x for x in f if x['created_time']>=START and x['market_ticker'] not in KNOWN]
    if new: P('UNKNOWN FILL - stop',[(x['created_time'],x['market_ticker']) for x in new]); return False
    if req('GET','/trade-api/v2/portfolio/orders?status=resting&limit=10')[1].get('orders',[]): P('resting orders - stop'); return False
    for x in [x for x in req('GET',f'/trade-api/v2/communications/rfqs?creator_user_id={uid}&status=open&limit=20')[1].get('rfqs',[]) if x.get('status')=='open']:
        P('cancel own rfq',x['id'],req('DELETE','/trade-api/v2/communications/rfqs/'+x['id'])[0])
    return True
P('START balance',bal())
# 5:22 PM: NFL makers capped at 588.2x (91e827a3) even at 2300-3800x posted -> big accept floor 550x, start at smaller posted.
# 5:28 PM: ratio floor 10% of posted (brief: no %-of-posted gate; absolute floors 550x/300x/150x).
T=[('N1000',550,[2400,2400,3000,3000]),('N500',300,[1000,1200,1500,1800,2100]),('N250',150,[450,550,650,800,1000])]
for name,minm,los in T:
    G=json.load(open('placed.json'))
    if any(k.startswith(name+'_') and isinstance(v,dict) and v.get('contracts') for k,v in G.items()): continue
    k=0; t0=time.time()
    while k<12 and time.time()-t0<35*60:
        if not safe(): raise SystemExit
        b=bal()
        if b<2.30: P(name,'balance too low',b); break
        k+=1; TAG=f'{name}_r{k}'; lo=los[min(k-1,len(los)-1)]
        for _ in range(5):
            if os.path.exists('cands_nfl.json'): os.remove('cands_nfl.json')
            r=subprocess.run(['python3','cands_nfl.py'],capture_output=True,text=True)
            if r.returncode==0: break
            time.sleep(5)
        P('cands',r.stdout.strip().splitlines()[0] if r.stdout else r.stderr[-300:])
        C=[c for c in json.load(open('cands_nfl.json')) if c['p']>=0.78 and 0.50<=c['price']<=0.98]
        for c in C: c['gap']=c['p']-c['price']
        cf=f'cands_{name}.json'; json.dump(C,open(cf,'w')); out=f'chosen_{TAG}.json'
        s=subprocess.run(['python3','solve.py',str(lo),'7','50','-9',out],capture_output=True,text=True,env=dict(os.environ,CANDS=cf),timeout=600)
        P(TAG,'LO',lo,(s.stdout.splitlines() or [''])[0])
        if s.returncode!=0 or 'infeasible' in s.stdout: P(name,'infeasible at',lo); break
        p=subprocess.run(['python3','place_ab.py',D+'/'+out,TAG,str(minm),'3'],capture_output=True,text=True,timeout=900,env=dict(os.environ,AB_RATIO='0.10',AB_CC='19500',AB_MINS='8' if name=='N1000' else '30'))
        for l in (p.stdout+p.stderr[-1500:]).splitlines(): P(' ',l[:400])
        G=json.load(open('placed.json'))
        if isinstance(G.get(TAG),dict) and G[TAG].get('contracts'):
            KNOWN.add(G[TAG]['market']); P('FILLED',name,G[TAG]['mult'],'x stake',G[TAG]['stake']); receipt(name,TAG); time.sleep(20); break
        if TAG in G: P('guard existing',TAG); raise SystemExit
        time.sleep(3)
P('RUNNER END balance',bal())
