# Oct 31 9:42 AM PT. Phase A (Blaine 9:40 one-time override): 3 stacks of 70%+ legs (~175x/19, ~279x/21, ~440x/24), best real quote >=60% of posted.
# Phase B (Blaine 9:40 'keep working on b'): until 11:50 AM PT, more big stacks at the standard >=80% gate. Total new stake <= $7.50. One fill per stack.
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,subprocess,time,os
from datetime import datetime
D='/workspace/master-betting/research/live_snipe/oct31/k12'; ROOT='/workspace/master-betting'; os.chdir(D)
uid='<redacted>'
KNOWN={'KXMVECROSSCATEGORY-S2026BYRNSGBH4754H76J-2TNCE2GFJ'}
START=time.strftime('%Y-%m-%dT%H:%M:%S',time.gmtime(time.time()-30)); SPENT=0.0; BUDGET=7.50
def P(*a): print(time.strftime('%H:%M:%S'),*a,flush=True)
def hm(): t=datetime.now(); return t.hour*60+t.minute
def receipt(name,tag,note):
    G=json.load(open('placed.json'))[tag]; L=json.load(open(G['legs_file']))['legs']
    legs=[dict(ticker=c['ticker'],event=c['event'],side='yes',player=c['player'],game=c['game'],leg=c['leg'],model=round(c['p'],4),ask=c.get('ask_now',c['price']),book_nb=c.get('book_nb'),start_utc=c['start_utc'],live=False) for c in L]
    b=f'{ROOT}/data/real_bets/kalshi_{name.lower()}_2026-10-31'
    json.dump(legs,open(b+'_legs.json','w'),indent=1); json.dump(dict(receipt=G,authorized_by=note),open(b+'_receipt.json','w'),indent=1,default=str)
    subprocess.run(f'cd {ROOT} && git add {b}_legs.json {b}_receipt.json research/live_snipe/oct31/k12/placed.json research/live_snipe/oct31/k12/{os.path.basename(G["legs_file"])} research/live_snipe/oct31/k12/runner_ab.log && git commit -qm "Oct 31 {name} Kalshi combo FILLED {G["mult"]}x ({G["n_legs"]} legs), stake ${G["stake"]:.2f}, max payout ${G["max_payout"]:.2f}"',shell=True)
def safe():
    f=req('GET','/trade-api/v2/portfolio/fills?limit=10')[1].get('fills',[])
    new=[x for x in f if x['created_time']>=START and x['market_ticker'] not in KNOWN]
    if new: P('UNKNOWN FILL - stop',[(x['created_time'],x['market_ticker']) for x in new]); return False
    if req('GET','/trade-api/v2/portfolio/orders?status=resting&limit=10')[1].get('orders',[]): P('resting orders - stop'); return False
    for x in [x for x in req('GET',f'/trade-api/v2/communications/rfqs?creator_user_id={uid}&status=open&limit=20')[1].get('rfqs',[]) if x.get('status')=='open']:
        P('cancel own rfq',x['id'],req('DELETE','/trade-api/v2/communications/rfqs/'+x['id'])[0])
    return True
def attempt(name,TAG,los,cap,nmax,floor,ratio,note):
    global SPENT
    subprocess.run(['python3','cands60.py'],check=True,capture_output=True)
    C=[c for c in json.load(open('cands60.json')) if c['p']>=floor and (c['emin'] or 0)>=25 and c['book_nb'] is not None and 'floor not stack-eligible' not in c['flags']]
    if hm()>=11*60+47: C=[c for c in C if c['game']!='POR@UTAH']
    cf=f'cands_{name}.json'; json.dump(C,open(cf,'w')); out=f'chosen_{TAG}.json'
    for lo in los:
        s=subprocess.run(['python3','solve.py',str(lo),str(cap),str(nmax),'-9',out],capture_output=True,text=True,env=dict(os.environ,CANDS=cf))
        P(TAG,'LO',lo,(s.stdout.splitlines() or [''])[0])
        if s.returncode==0 and 'infeasible' not in s.stdout: break
    else: return 'infeasible'
    p=subprocess.run(['python3','place_ab.py',D+'/'+out,TAG,'100','3'],capture_output=True,text=True,timeout=900,env=dict(os.environ,AB_RATIO=str(ratio)))
    for l in (p.stdout+p.stderr[-1500:]).splitlines(): P(' ',l[:400])
    G=json.load(open('placed.json'))
    if isinstance(G.get(TAG),dict) and G[TAG].get('contracts'):
        KNOWN.add(G[TAG]['market']); SPENT+=float(G[TAG]['stake']); P('FILLED',name,G[TAG]['mult'],'x stake',G[TAG]['stake'],'spent',round(SPENT,2)); receipt(name,TAG,note); time.sleep(75); return 'filled'
    if TAG in G: P('guard existing',TAG); return 'stop'
    return 'nofill'
NA='Blaine Oct 31 9:40 AM PT: Take the real offers now even below 80% (one-time; floor 60%)'
NB='Blaine Oct 31 9:40 AM PT: keep working on b (80%+ quotes), big stacks'
A=[('A175',[170,160,150],4,19,0.70),('A250',[275,255],4,25,0.70),('AMAX',[440,420,400],4,25,0.70)]
stop=False
for name,los,cap,nmax,fl in A:
    for k in range(1,5):
        if not safe(): stop=True; break
        if SPENT+1.40>BUDGET: P('budget'); stop=True; break
        r=attempt(name,f'{name}_{k}',los,cap,nmax,fl,0.60,NA)
        if r in ('filled','infeasible'): break
        if r=='stop': stop=True; break
        time.sleep(5)
    if stop: break
B=[('B250BIG',[275,255],8,50,0.75),('BMAXBIG',[450,420,400],8,50,0.75),('B250',[275,255],4,25,0.70),('BMAX',[440,420,400],4,25,0.70),('B175',[170,160],4,19,0.70)]
bdone=set(); k=0
while not stop and hm()<11*60+50 and len(bdone)<len(B):
    k+=1
    for name,los,cap,nmax,fl in B:
        if name in bdone or hm()>=11*60+50: continue
        if not safe(): stop=True; break
        if SPENT+1.40>BUDGET: P('budget reached'); stop=True; break
        r=attempt(name,f'{name}_{k}',los,cap,nmax,fl,0.80,NB)
        if r=='filled': bdone.add(name)
        if r=='stop': stop=True; break
        time.sleep(5)
    if not stop: time.sleep(6*60)
P('RUNNER END spent',round(SPENT,2))
