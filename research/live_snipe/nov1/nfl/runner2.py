# Nov 1 AM PST. Blaine [t626u] 3:11 AM "See if you can do a touchdown one for a lot $3 max" -> ONE NFL anytime-TD combo, stake <= $3.00 (cc 27000).
# Blaine [t627u] 3:12 AM "more big and safe parlays ... around $2 each" (+ "make it safe make it big and make it hit") -> up to 2 NFL alt N+ combos, ~$1.90, accept >=300x.
# TD legs: KXNFLTD 1+, one per TEAM (avoid teammates splitting TDs), Prob = Kalshi mid (we have no TD model). Accept >=100x.
# Alt legs: Model >=78% (conservative), one per player; solver prefers players NOT used in last night's N250/N500/N1000 (and not in slip A for slip B).
# TD slip only: leg floor 0.48 (explicit user TD request; anytime-TD legs are ~50-68% by nature; Model % there = Kalshi mid, disclosed).
# Fresh ESPN injuries (no Q/D/O/IR), pregame only. Best real maker quote, absolute floors, fill check before retry, rebuild on leg change.
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,subprocess,time,os,collections
D='/workspace/master-betting/research/live_snipe/nov1/nfl'; ROOT='/workspace/master-betting'; os.chdir(D)
uid='<redacted>'
START=time.strftime('%Y-%m-%dT%H:%M:%S',time.gmtime(time.time()-30)); KNOWN=set()
def P(*a): print(time.strftime('%H:%M:%S'),*a,flush=True)
def bal(): return float(req('GET','/trade-api/v2/portfolio/balance')[1]['balance_dollars'])
AUTH={'TD':'Blaine Nov 1 3:11 AM PST [t626u]: "See if you can do a touchdown one for a lot $3 max"',
      'ALT':'Blaine Nov 1 3:12 AM PST [t627u]: "Can you put some more big and safe parlays in for around $2 each"; "could be anything but make it safe make it big and make it hit"'}
USED=collections.Counter()
for t in ['n1000','n500','n250']:
    for l in json.load(open(f'{ROOT}/data/real_bets/kalshi_nfl_{t}_2026-11-01_legs.json')): USED[l['player']]+=1
def receipt(name,tag,kind):
    G=json.load(open('placed.json'))[tag]; L=json.load(open(G['legs_file']))['legs']
    legs=[dict(ticker=c['ticker'],event=c['event'],side='yes',player=c['player'],team=c['team'],game=c.get('game_real',c['game']),leg=c['leg'],model=round(c['p'],4),model_raw=round(c.get('p_raw',c['p']),4),model_source=('Kalshi mid (no TD model)' if kind=='TD' else 'NFL forecast conservative'),ask=c.get('ask_now',c['price']),start_utc=c['start_utc'],live=False) for c in L]
    b=f'{ROOT}/data/real_bets/kalshi_nfl_{name.lower()}_2026-11-01'
    json.dump(legs,open(b+'_legs.json','w'),indent=1); json.dump(dict(receipt=G,authorized_by=AUTH[kind]),open(b+'_receipt.json','w'),indent=1,default=str)
    subprocess.run(f'cd {ROOT} && git add {b}_legs.json {b}_receipt.json research/live_snipe/nov1/nfl/runner2.py research/live_snipe/nov1/nfl/td_cands.py research/live_snipe/nov1/nfl/placed.json research/live_snipe/nov1/nfl/{os.path.basename(G["legs_file"])} && git commit -qm "Nov 1 NFL {name} Kalshi combo FILLED {G["mult"]}x ({G["n_legs"]} legs), stake \\${G["stake"]:.2f}, max payout \\${G["max_payout"]:.2f}"',shell=True)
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
        if r.returncode==0: return r.stdout.splitlines()[:1]
        time.sleep(5)
    raise SystemExit('cands failed '+r.stderr[-300:])
SLIP_A=set()
# 3:20 AM: balance <redacted> covers a 3rd alt slip (brief: max 3, keep a few cents) -> ALTC, penalize players used in ALTA and ALTB.
import glob
for f in glob.glob(ROOT+'/data/real_bets/kalshi_nfl_alt[ab]_2026-11-01_legs.json'): SLIP_A.update(l['player'] for l in json.load(open(f)))
def build(kind,name,cf):
    if kind=='TD':
        run('td_cands.py'); C=[c for c in json.load(open('td_cands.json')) if c['p']>=0.50]
        for c in C: c['game_real']=c['game']; c['game']=c['team']; c['gap']=0
        return C
    run('cands_nfl.py'); C=[c for c in json.load(open('cands_nfl.json')) if c['p']>=0.78 and 0.50<=c['price']<=0.98]
    for c in C:
        c['p_true']=c['p']; w=1.06 if USED[c['player']]==0 else (1.0 if USED[c['player']]<3 else 0.97)
        if name in ('ALTB','ALTC') and c['player'] in SLIP_A: w*=0.96
        c['p']=c['p']*w; c['gap']=c['p']-c['price']
    return C
P('START balance',bal())
T=[('TD','TD1',100,[350,450,600,800],'27000',1,'30'),('ALT','ALTA',300,[1800,2100,2400,2400],'19500',7,'8'),('ALT','ALTB',300,[1000,1200,1500,1800],'19500',7,'30'),('ALT','ALTC',300,[1300,1500,1800,2100],'18500',7,'30')]
for kind,name,minm,los,cc,cap,mins in T:
    G=json.load(open('placed.json'))
    if any(k.startswith(name+'_') and isinstance(v,dict) and v.get('contracts') for k,v in G.items()): continue
    k=0; t0=time.time()
    while k<10 and time.time()-t0<35*60:
        if not safe(): raise SystemExit
        b=bal(); need=int(cc)/10000*1.08
        if b<need+0.05: P(name,'balance too low',b); break
        k+=1; TAG=f'{name}_r{k}'; lo=los[min(k-1,len(los)-1)]
        C=build(kind,name,None); cf=f'cands_{name}.json'; json.dump(C,open(cf,'w')); out=f'chosen_{TAG}.json'
        s=subprocess.run(['python3','solve.py',str(lo),str(cap),'50','-9',out],capture_output=True,text=True,env=dict(os.environ,CANDS=cf),timeout=600)
        P(TAG,'LO',lo,(s.stdout.splitlines() or [''])[0])
        if s.returncode!=0 or 'infeasible' in s.stdout: P(name,'infeasible at',lo); break
        if kind=='ALT':
            ch=json.load(open(out))
            for c in ch['legs']: c['p']=c['p_true']
            json.dump(ch,open(out,'w'),indent=1)
        p=subprocess.run(['python3','place_ab.py',D+'/'+out,TAG,str(minm),'3'],capture_output=True,text=True,timeout=900,env=dict(os.environ,AB_RATIO='0.10',AB_CC=cc,AB_MINS=mins,**({'LEG_FLOOR_DK_KALSHI':'0.48'} if kind=='TD' else {})))
        for l in (p.stdout+p.stderr[-1500:]).splitlines(): P(' ',l[:400])
        G=json.load(open('placed.json'))
        if isinstance(G.get(TAG),dict) and G[TAG].get('contracts'):
            KNOWN.add(G[TAG]['market']); P('FILLED',name,G[TAG]['mult'],'x stake',G[TAG]['stake'])
            if name=='ALTA': SLIP_A.update(c['player'] for c in json.load(open(G[TAG]['legs_file']))['legs'])
            receipt(name,TAG,kind); time.sleep(65); break
        if TAG in G: P('guard existing',TAG); raise SystemExit
        time.sleep(3)
P('RUNNER2 END balance',bal())
