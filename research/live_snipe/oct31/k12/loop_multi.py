# Oct 31 9:23 AM PT: retry loop for THREE separate 70%+ NBA N+ Kalshi combos, $1.50 each, one fill max each.
# Blaine 8:52/8:59/9:04/9:22: K175 ~150-200x (<=19 legs), K250 ~250x+, KMAX ~400-450x. 1000x not attempted (unreachable at 70%+).
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,subprocess,time,os
from datetime import datetime
D='/workspace/master-betting/research/live_snipe/oct31/k12'; ROOT='/workspace/master-betting'; os.chdir(D)
uid='<redacted>'
KNOWN={'KXMVECROSSCATEGORY-S2026BYRNSGBH4754H76J-2TNCE2GFJ'}
START=time.strftime('%Y-%m-%dT%H:%M:%S',time.gmtime(time.time()-30))
T={'K175':dict(lo=['170','160','150'],nmax='19'),'K250':dict(lo=['275','255'],nmax='25'),'KMAX':dict(lo=['440','420','400','380'],nmax='25')}
done={}; att={k:0 for k in T}
while subprocess.run(['pgrep','-f','place_k70.py'],capture_output=True).stdout.strip(): time.sleep(5)
_G=json.load(open('placed.json'))
for _k,_v in _G.items():
    _n=_k.split('_')[0]
    if _n in T and isinstance(_v,dict) and _v.get('contracts'): done[_n]=_v; KNOWN.add(_v['market'])
    if _n in T and _k.count('_')==1 and _k.split('_')[1].isdigit(): att[_n]=max(att[_n],int(_k.split('_')[1]))
for _k,_v in _G.items():
    if _k.split('_')[0] in T and '_att' in _k: att[_k.split('_')[0]]=max(att[_k.split('_')[0]],int(_k.split('_')[1]))
print('resume done',list(done),'att',att,flush=True)
def P(*a): print(time.strftime('%H:%M:%S'),*a,flush=True)
def hm(): t=datetime.now(); return t.hour*60+t.minute
def receipt(name,tag):
    G=json.load(open('placed.json'))[tag]; L=json.load(open(G['legs_file']))['legs']
    legs=[dict(ticker=c['ticker'],event=c['event'],side='yes',player=c['player'],game=c['game'],leg=c['leg'],model=round(c['p'],4),ask=c.get('ask_now',c['price']),book_nb=c.get('book_nb'),start_utc=c['start_utc'],live=False) for c in L]
    b=f'{ROOT}/data/real_bets/kalshi_{name.lower()}_2026-10-31'
    json.dump(legs,open(b+'_legs.json','w'),indent=1); json.dump(dict(receipt=G,authorized_by='Blaine Oct 31 8:52/8:59/9:04/9:22 AM PT: big alt-line Kalshi parlays, 70%+ legs, $1.50'),open(b+'_receipt.json','w'),indent=1,default=str)
    subprocess.run(f'cd {ROOT} && git add {b}_legs.json {b}_receipt.json research/live_snipe/oct31/k12/placed.json research/live_snipe/oct31/k12/{os.path.basename(G["legs_file"])} && git commit -qm "Oct 31 {name} Kalshi 70%+ combo FILLED {G["mult"]}x, stake ${G["stake"]:.2f}, max payout ${G["max_payout"]:.2f}"',shell=True)
STOPALL=False
while hm()<15*60+40 and len(done)<len(T) and not STOPALL:
    for name,cfg in T.items():
        if name in done: continue
        if hm()>=15*60+40: break
        att[name]+=1; TAG=f'{name}_{att[name]}'
        try:
            f=req('GET','/trade-api/v2/portfolio/fills?limit=10')[1].get('fills',[])
            new=[x for x in f if x['created_time']>=START and x['market_ticker'] not in KNOWN]
            if new: P('UNKNOWN FILL - stop all',[(x['created_time'],x['market_ticker']) for x in new]); STOPALL=True; break
            o=req('GET','/trade-api/v2/portfolio/orders?status=resting&limit=10')[1].get('orders',[])
            if o: P('resting orders exist - stop all'); STOPALL=True; break
            for x in [x for x in req('GET',f'/trade-api/v2/communications/rfqs?creator_user_id={uid}&status=open&limit=20')[1].get('rfqs',[]) if x.get('status')=='open']:
                P('cancel own rfq',x['id'],req('DELETE','/trade-api/v2/communications/rfqs/'+x['id'])[0])
            subprocess.run(['python3','cands60.py'],check=True,capture_output=True)
            C=[c for c in json.load(open('cands60.json')) if c['p']>=0.70 and (c['emin'] or 0)>=25 and c['book_nb'] is not None and 'floor not stack-eligible' not in c['flags']]
            if hm()>=11*60+47: C=[c for c in C if c['game']!='POR@UTAH']
            big=name in ('K250','KMAX') and att[name]%2==0
            if big: C=[c for c in C if c['p']>=0.75]
            cap='8' if big else '4'; nmax='50' if big else cfg['nmax']
            cf=f'cands70_{name}.json'; json.dump(C,open(cf,'w')); out=f'chosen_{TAG}.json'; ok=False
            for lo in cfg['lo']:
                s=subprocess.run(['python3','solve.py',lo,cap,nmax,'-9',out],capture_output=True,text=True,env=dict(os.environ,CANDS=cf))
                P(TAG,'big' if big else 'std','LO',lo,(s.stdout.splitlines() or [''])[0])
                if s.returncode==0 and 'infeasible' not in s.stdout: ok=True; break
            if not ok: P(TAG,'infeasible'); continue
            p=subprocess.run(['python3','place_k70.py',D+'/'+out,TAG,'100','3'],capture_output=True,text=True,timeout=900)
            for l in (p.stdout+p.stderr[-1500:]).splitlines(): P(' ',l[:400])
            G=json.load(open('placed.json'))
            if isinstance(G.get(TAG),dict) and G[TAG].get('contracts'):
                done[name]=G[TAG]; KNOWN.add(G[TAG]['market']); P('FILLED',name,G[TAG]['mult'],'x'); receipt(name,TAG); time.sleep(75)
            elif TAG in G: P('guard existing for',TAG,'- stop all'); STOPALL=True; break
        except Exception as e: P('error',repr(e)[:300])
        time.sleep(5)
    if len(done)<len(T) and not STOPALL: time.sleep(9*60 if hm()<15*60+25 else 60)
P('LOOP END done=',json.dumps({k:dict(mult=v['mult'],stake=v['stake'],market=v['market']) for k,v in done.items()}))
