"""Dec 8 6:00 live driver (Grok Bot 5:11): sequential pp3 tickets until cash < 1.10 or nothing pregame."""
import subprocess,os,sys,json,time
sys.path.insert(0,'/tmp'); import kq
EXP="ryan shea,luca cagnoni,cam spencer,dyson daniels,onyeka okongwu,jalen johnson,isaiah stewart,robert thomas,david pastrnak,andre burakovsky,darnell nurse,porter martone,coward,jerami grant,scotty pippen,ja morant,jaylen wells,taylor hendricks"
def bal():
    for _ in range(10):
        s,b=kq.req('GET','/trade-api/v2/portfolio/balance')
        if s==200 and 'balance_breakdown' in b:
            return {x['exchange_index']:float(x['balance']) for x in b['balance_breakdown']}.get(1,-1)
        time.sleep(3)
    return -1
plan=[(34,12),(32,10),(30,9),(28,8),(26,6),(24,5),(22,4),(20,3),(18,3)]
n=int(os.environ.get('N0','0')); i=int(os.environ.get('I0','0')); fails=0
while i<len(plan) and n<12 and not os.path.exists('STOP_FW'):
    b=bal(); print(time.strftime('%T'),'cash',b,flush=True)
    if 0<=b<1.10: print('cash floor reached'); break
    if b<0: time.sleep(5); continue
    subprocess.run(["python3","fwpool.py"],env=dict(os.environ,EXPLAYERS=EXP,STALE_NBANHL="1"),capture_output=True)
    ml,mn=plan[i]; tag=f'FW{n+1}'
    env=dict(os.environ,MAXLEGS=str(ml),SORTASC='1',FWCAPS='0.85',MINPOSTED='5',MINALLIN=str(mn),WAIT='70',SHOP='25')
    env.pop('CAPS',None); env.pop('PROBE',None); env.pop('DRY',None); env.pop('QDBG',None)
    lf=open(f'pp3_{tag}_{int(time.time())}.log','w'); r=subprocess.run(['python3','-u','pp3.py',tag,'500','5000'],env=env,stdout=lf,stderr=subprocess.STDOUT,timeout=400); lf.close(); txt=open(lf.name).read(); r.stdout=txt; r.stderr=''
    out=[l for l in txt.splitlines() if not l.startswith('   ')]
    print(time.strftime('%T'),tag,ml,mn,'rc',r.returncode,' | '.join(x[:200] for x in out[-3:]),r.stderr[-300:],flush=True)
    if r.returncode==0 and 'FILLED' in r.stdout: n+=1; fails=0; continue
    if r.returncode==5: i+=1; continue
    fails+=1
    if fails>=2: i+=1; fails=0
print('done tickets',n,'cash',bal())
