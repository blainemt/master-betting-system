# Oct 31 ~9:50 AM PT. Blaine 9:23 ('50+ picks'), 9:45 ($1.50-$2 for the 50-leg 500x+; 'maybe do an around 1000x'; keep balance >= ~$2).
# C500: many 75%+ legs (cap 8/game, up to 50), accept best real quote with ACCEPTED >= 500x (ratio floor 40%), stake ~$1.80.
# C1000: same leg pool, ACCEPTED >= 900x, stake ~$1.39. One fill each. Ignore maker <redacted>. Stop 11:47 AM PT.
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,subprocess,time,os
from datetime import datetime
D='/workspace/master-betting/research/live_snipe/oct31/k12'; ROOT='/workspace/master-betting'; os.chdir(D)
uid='<redacted>'
while subprocess.run(['pgrep','-f','place_ab.py'],capture_output=True).stdout.strip(): time.sleep(3)
time.sleep(2)
START=time.strftime('%Y-%m-%dT%H:%M:%S',time.gmtime(time.time()-30))
G0=json.load(open('placed.json')); KNOWN={'KXMVECROSSCATEGORY-S2026BYRNSGBH4754H76J-2TNCE2GFJ'}|{v['market'] for v in G0.values() if isinstance(v,dict) and v.get('contracts')}
def P(*a): print(time.strftime('%H:%M:%S'),*a,flush=True)
def hm(): t=datetime.now(); return t.hour*60+t.minute
def bal(): return float(req('GET','/trade-api/v2/portfolio/balance')[1]['balance_dollars'])
def receipt(name,tag,note):
    G=json.load(open('placed.json'))[tag]; L=json.load(open(G['legs_file']))['legs']
    legs=[dict(ticker=c['ticker'],event=c['event'],side='yes',player=c['player'],game=c['game'],leg=c['leg'],model=round(c['p'],4),ask=c.get('ask_now',c['price']),book_nb=c.get('book_nb'),start_utc=c['start_utc'],live=False) for c in L]
    b=f'{ROOT}/data/real_bets/kalshi_{name.lower()}_2026-10-31'
    json.dump(legs,open(b+'_legs.json','w'),indent=1); json.dump(dict(receipt=G,authorized_by=note),open(b+'_receipt.json','w'),indent=1,default=str)
    subprocess.run(f'cd {ROOT} && git add {b}_legs.json {b}_receipt.json research/live_snipe/oct31/k12/placed.json research/live_snipe/oct31/k12/{os.path.basename(G["legs_file"])} && git commit -qm "Oct 31 {name} Kalshi combo FILLED {G["mult"]}x ({G["n_legs"]} legs), stake ${G["stake"]:.2f}, max payout ${G["max_payout"]:.2f}"',shell=True)
def safe():
    f=req('GET','/trade-api/v2/portfolio/fills?limit=10')[1].get('fills',[])
    new=[x for x in f if x['created_time']>=START and x['market_ticker'] not in KNOWN]
    if new: P('UNKNOWN FILL - stop',[(x['created_time'],x['market_ticker']) for x in new]); return False
    if req('GET','/trade-api/v2/portfolio/orders?status=resting&limit=10')[1].get('orders',[]): P('resting orders - stop'); return False
    for x in [x for x in req('GET',f'/trade-api/v2/communications/rfqs?creator_user_id={uid}&status=open&limit=20')[1].get('rfqs',[]) if x.get('status')=='open']:
        P('cancel own rfq',x['id'],req('DELETE','/trade-api/v2/communications/rfqs/'+x['id'])[0])
    return True
NA='Blaine Oct 31 9:40 AM PT: Take the real offers now even below 80% (one-time; floor 60%)'
N='Blaine Oct 31 10:07 AM PT: Both. Just go before it ends, stop asking me (gate off; ~40-leg accept ~800x+, ~34-40 leg accept ~500x+)'
N0='Blaine Oct 31 9:23/9:45 AM PT: 50+ easy alt legs; 50-leg 500x+ ($1.50-$2) and ~1000x ($1.50); accept best real quote at target'
T=[('D800',800,[2600,2400,2800],'13900',0.75,8,50,'0.30',0),('D500',500,[1300,1400,1200],'13900',0.75,8,50,'0.30',0)]
for name,minm,los,cc,fl,cap,nmax,ratio,pmin in T:
    k=max([int(x.split('_')[1]) for x in json.load(open('placed.json')) if x.startswith(name+'_') and x.split('_')[1].isdigit()]+[0])
    if any((k.startswith(name+'_') or (name=='AMAXB' and k.startswith('AMAX_'))) and isinstance(v,dict) and v.get('contracts') for k,v in json.load(open('placed.json')).items()): continue
    K0=k
    while hm()<11*60+47 and k-K0<10:
        if not safe(): raise SystemExit
        b=bal(); need=(int(cc)/10000)*1.07
        if b-need<2.0: P(name,'balance guard',b); break
        k+=1; TAG=f'{name}_{k}'; lo=los[min(k-1-K0,len(los)-1)]
        subprocess.run(['python3','cands60.py'],check=True,capture_output=True)
        C=[c for c in json.load(open('cands60.json')) if c['p']>=fl and c['price']>=pmin and (c['emin'] or 0)>=25 and c['book_nb'] is not None and 'floor not stack-eligible' not in c['flags']]
        if hm()>=11*60+45: C=[c for c in C if c['game']!='POR@UTAH']
        cf=f'cands_{name}.json'; json.dump(C,open(cf,'w')); out=f'chosen_{TAG}.json'
        s=subprocess.run(['python3','solve.py',str(lo),str(cap),str(nmax),'-9',out],capture_output=True,text=True,env=dict(os.environ,CANDS=cf),timeout=400)
        P(TAG,'LO',lo,(s.stdout.splitlines() or [''])[0])
        if s.returncode!=0 or 'infeasible' in s.stdout: P(name,'infeasible at',lo); break
        p=subprocess.run(['python3','place_ab.py',D+'/'+out,TAG,str(minm),'3'],capture_output=True,text=True,timeout=900,env=dict(os.environ,AB_RATIO=ratio,AB_CC=cc,AB_MINS='8'))
        for l in (p.stdout+p.stderr[-1500:]).splitlines(): P(' ',l[:400])
        G=json.load(open('placed.json'))
        if isinstance(G.get(TAG),dict) and G[TAG].get('contracts'):
            KNOWN.add(G[TAG]['market']); P('FILLED',name,G[TAG]['mult'],'x stake',G[TAG]['stake']); receipt(name,TAG,N); time.sleep(75); break
        if TAG in G: P('guard existing',TAG); raise SystemExit
        time.sleep(5)
P('RUNNER_C END bal',bal())
