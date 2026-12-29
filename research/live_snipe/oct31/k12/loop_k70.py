# Oct 31 9:10 AM PT: retry loop for ONE 70%+ NBA N+ combo >=250x posted (Blaine 8:52/8:59/9:04). One attempt every ~12 min; stop on first fill or 3:40 PM PT.
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,subprocess,time,os,math
from datetime import datetime
D='/workspace/master-betting/research/live_snipe/oct31/k12'; os.chdir(D)
uid='<redacted>'; K85B='KXMVECROSSCATEGORY-S2026BYRNSGBH4754H76J-2TNCE2GFJ'
START=time.strftime('%Y-%m-%dT%H:%M:%S',time.gmtime(time.time()-30))
def P(*a): print(time.strftime('%H:%M:%S'),*a,flush=True)
def hm(): t=datetime.now(); return t.hour*60+t.minute
def state():
    f=req('GET','/trade-api/v2/portfolio/fills?limit=5')[1].get('fills',[])
    new=[x for x in f if x['created_time']>=START and x['market_ticker']!=K85B]
    o=[x for x in req('GET','/trade-api/v2/portfolio/orders?status=resting&limit=10')[1].get('orders',[])]
    r=[x for x in req('GET',f'/trade-api/v2/communications/rfqs?creator_user_id={uid}&status=open&limit=20')[1].get('rfqs',[]) if x.get('status')=='open']
    return new,o,r
n=0
while hm()<15*60+40:
    n+=1; TAG=f'K70L{n}'
    try:
        new,o,r=state()
        for x in r: P('cancel own rfq',x['id'],req('DELETE','/trade-api/v2/communications/rfqs/'+x['id'])[0])
        if new: P('FILL SEEN - stop',[(x['created_time'],x['market_ticker']) for x in new]); break
        if o: P('resting orders exist - stop',len(o)); break
        G=json.load(open('placed.json'))
        if any(k.startswith('K70L') and isinstance(v,dict) and v.get('contracts') for k,v in G.items()): P('guard shows fill - stop'); break
        subprocess.run(['python3','cands60.py'],check=True,capture_output=True)
        C=json.load(open('cands60.json'))
        C=[c for c in C if c['p']>=0.70 and (c['emin'] or 0)>=25 and c['book_nb'] is not None and 'floor not stack-eligible' not in c['flags']]
        if hm()>=11*60+47: C=[c for c in C if c['game']!='POR@UTAH']
        json.dump(C,open('cands70_loop.json','w'))
        out=f'chosen_{TAG}.json'
        s=subprocess.run(['python3','solve.py','275','4','25','-9',out],capture_output=True,text=True,env=dict(os.environ,CANDS='cands70_loop.json'))
        P(TAG,'solve:',s.stdout.splitlines()[0] if s.stdout else s.stderr[-200:])
        if 'infeasible' in s.stdout or not os.path.exists(out):
            s=subprocess.run(['python3','solve.py','255','4','25','-9',out],capture_output=True,text=True,env=dict(os.environ,CANDS='cands70_loop.json')); P(TAG,'solve255:',s.stdout.splitlines()[0] if s.stdout else '')
            if 'infeasible' in s.stdout: P('infeasible >=255x now; wait'); time.sleep(600); continue
        p=subprocess.run(['python3','place_k70.py',D+'/'+out,TAG,'200','3'],capture_output=True,text=True,timeout=900)
        for l in (p.stdout+p.stderr[-1500:]).splitlines(): P(' ',l[:400])
        G=json.load(open('placed.json'))
        if isinstance(G.get(TAG),dict) and G[TAG].get('contracts'): P('FILLED',TAG); break
        if TAG in G: P('guard set for',TAG,'(existing) - stop'); break
    except Exception as e: P('error',repr(e)[:300])
    time.sleep(12*60 if hm()<15*60+25 else 60)
P('LOOP END')
