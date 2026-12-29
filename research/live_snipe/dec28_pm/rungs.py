import json,math,glob
B="/workspace/master-betting/"
D=B+"research/live_snipe/dec28_pm/"
for f in sorted(glob.glob(B+"data/real_bets/2026-12-28_D28_*.json")):
    j=json.load(open(f)); print(f.split('/')[-1], j.get('n_legs'), j.get('posted_mult'), j.get('fill_multiple'))
L=json.load(open(D+"pool_f.json"))["legs"]
def bp(l): return l.get("best_p") or l["side_ask"]
order=sorted(L,key=lambda l:-(l["side_ask"]+0.5*bp(l)))
TARGET={1000:1400,500:700,250:340,100:135,50:68}
use={}
out={}
for t in [1000,500,250,100,50]:
    ch=[];p=1;teamg=set()
    for l in order:
        k=l["market_ticker"]
        cap=4 if l["side_ask"]>=0.9 else 3
        if use.get(k,0)>=cap: continue
        if l["kind"]!="prot_prop":
            if l["game_key"] in teamg: continue
            teamg.add(l["game_key"])
        ch.append(l); p/=l["side_ask"]
        if p>=TARGET[t]: break
    for l in ch: use[l["market_ticker"]]=use.get(l["market_ticker"],0)+1
    out[t]=ch
    a=[l["side_ask"] for l in ch]
    print(t,len(ch),round(p,1),round(sum(a)/len(a),3),min(a))
    json.dump(ch,open(D+f"r{t}.json","w"))
