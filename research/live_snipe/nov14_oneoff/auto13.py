#!/usr/bin/env python3
"""Nov 13 ticket automation (Blaine t1019u). Usage: auto13.py TAG 'G1|G2|..' [refresh 0/1] [excl_tickers_csv] [place 0/1]
Refresh data -> build variants (all / -game TOTAL / -TEAMTOTAL) -> probe RFQs (no accept) -> pick the variant that reaches
>=100x all-in with the highest Kalshi-ask joint (else the highest all-in) -> place with accept."""
import subprocess,json,sys,os,math
TAG,GAMES=sys.argv[1],sys.argv[2]
REF=(sys.argv[3]=='1') if len(sys.argv)>3 else True
EXCL=sys.argv[4] if len(sys.argv)>4 else ''
PLACE=(sys.argv[5]=='1') if len(sys.argv)>5 else True
D=os.path.dirname(os.path.abspath(__file__)); os.chdir(D)
def run(*a):
    r=subprocess.run([sys.executable,*a],capture_output=True,text=True); return r
if REF:
    for s in ('fetch.py','fetch_aux.py','games_fc.py','score.py','pool13.py'):
        r=run(s); print(s,r.returncode,(r.stdout.strip().splitlines() or [''])[0][:150],flush=True)
        if r.returncode: print(r.stderr[-800:]); sys.exit(2)
G=json.load(open('placed.json')) if os.path.exists('placed.json') else {}
if G.get(TAG,{}).get('order_id'): print('already placed',TAG); sys.exit(0)
VARS={'all':'', 'noTot':'KXNBATOTAL', 'noTT':'KXNBATEAMTOTAL', 'noTotNHLp':'KXNBATOTAL,KXNHLPTS', 'noTTNHLp':'KXNBATEAMTOTAL,KXNHLPTS'}
if os.environ.get('VARS'): VARS={k:VARS[k] for k in os.environ['VARS'].split(',')}
X=float(os.environ.get('TARGET','100'))
res={}
k=0
for v,x in VARS.items():
    T=X*1.18
    for it in range(3):
        k+=1; tg=f'{TAG}_{v}_p{k}'
        b=run('build13.py',tg,str(T),GAMES,'0.97',EXCL,x); line=b.stdout.splitlines()[0]; print(line,flush=True)
        legs=json.load(open(f'legs_{tg}.json')); posted=1/math.prod(c['ask_now'] for c in legs)
        p=run('place13.py',tg,f'legs_{tg}.json','0.3','9','0','0'); 
        if p.returncode not in (6,):
            print('probe rc',p.returncode,p.stdout[-600:],flush=True)
            if p.returncode==8: sys.exit(8)
            break
        seen=json.load(open('placed.json')).get(tg+'_noquote',{}).get('seen',{})
        best=max([q['allin'] for q in seen.values()]+[0]); ratio=best/(posted*0.93) if best else 0
        print(f'  probe {tg}: posted {posted:.1f}x best all-in {best}x',flush=True)
        res[tg]=dict(v=v,posted=posted,best=best,n=len(legs),reached='reached=True' in line)
        if best>=X*1.01: break
        if 'reached=False' in line: break
        T=T*min(3.0,X*1.04/max(best,1))
ok=[(r['posted'],t) for t,r in res.items() if r['best']>=X]
if ok: tg=min(ok)[1]; minm=X
else: tg=max(res,key=lambda t:(res[t]['best'],-res[t]['posted'])); minm=round(res[tg]['best']*0.97,1)
print('CHOSEN',tg,res[tg],'min_mult',minm,flush=True)
json.dump(dict(chosen=tg,res=res,min_mult=minm),open(f'choice_{TAG}.json','w'),indent=1)
if not PLACE: sys.exit(0)
os.system(f'cp legs_{tg}.json legs_{TAG}.json')
p=subprocess.run([sys.executable,'place13.py',TAG,f'legs_{TAG}.json','0.3','20',str(minm),'1'],text=True)
print('place rc',p.returncode); sys.exit(p.returncode)
