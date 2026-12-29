import json,re,sys
sys.path.insert(0,'/workspace/master-betting'); sys.path.insert(0,'/workspace/master-betting/research/live_snipe')
import kq
from engine.alt_ladder import cal_prob, load_params
from research.live_snipe.preplacement_check import kalshi_taker_fee
P=load_params()
H=json.load(open('/workspace/master-betting/data/predictions/nhl_2026-12-01.json'))['players']
print(list(next(iter(H.values()))['markets']))
def norm(n): return re.sub(r'[^a-z ]','',n.lower())
HN={}
for v in H.values(): HN.setdefault(norm(v['display']),[]).append(v)
E=json.load(open('espn_nhl_inj.json')); EH={norm(x['athlete']['displayName']):x.get('status') for t in E.get('injuries',[]) for x in t.get('injuries',[])}
out=[];n=0
for ser,mk in [('KXNHLPTS','player_points'),('KXNHLSOG','player_shots'),('KXNHLAST','player_assists'),('KXNHLGOAL','player_goals')]:
    cur=''
    while True:
        s,j=kq.req('GET','/trade-api/v2'+f'/markets?series_ticker={ser}&status=open&limit=1000'+(f'&cursor={cur}' if cur else ''))
        ms=j.get('markets',[])
        for m in ms:
            if '-26DEC01' not in m['event_ticker']: continue
            n+=1
            ya=float(m['yes_ask_dollars'])
            if ya<0.5 or ya>0.99: continue
            name=m['title'].split(':')[0].strip(); v=HN.get(norm(name),[])
            if len(v)!=1 or not v[0]['markets'].get(mk,{}).get('pmf'): continue
            if EH.get(norm(name),'not listed') not in('not listed','Active'): continue
            k=int(m['yes_sub_title'].split(':')[-1].strip().rstrip('+'))
            mp=sum(v[0]['markets'][mk]['pmf'][k:]); cp=cal_prob(mp,ya,'nhl','PROP_'+mk,P); fee=kalshi_taker_fee(ya,1)
            out.append((cp-ya-fee-.01,m['ticker'],ya,round(mp,3),cp))
        cur=j.get('cursor')
        if not cur or not ms: break
print('markets today',n,'candidates ask>=.5 modeled',len(out),'pass',sum(1 for o in out if o[0]>=0))
for o in sorted(out,reverse=True)[:5]: print(o)
