import json,re,sys,math
sys.path.insert(0,'/workspace/master-betting')
from engine.alt_ladder import cal_prob, load_params
from research.live_snipe.preplacement_check import kalshi_taker_fee
P=load_params()
V=json.load(open('/workspace/master-betting/data/predictions/nba_2026-12-01.json'))['players']
M=json.load(open('mkts.json'))
def norm(n): return re.sub(r'[^a-z ]','',n.lower().replace(' jr.','').replace(' sr.','').replace(' iii','').replace(' iv','').replace(' ii','')).strip()
VN={norm(v['display']):v for v in V.values()}
REP={}
for ln in open('rep.txt'):
    for m in re.finditer(r"([A-Z][A-Za-z'\.\- ]+?), ([A-Z][A-Za-z'\.\-]+(?: [A-Z][A-Za-z'\.\-]+)?)\s{2,}(Out|Questionable|Doubtful|Probable|Available)",ln):
        last=re.split(r'\s{2,}',m.group(1))[-1].strip(); REP[norm(m.group(2)+' '+last)]=m.group(3)
E=json.load(open('espn_nba_inj.json')); EI={norm(x['athlete']['displayName']):x.get('status') for t in E.get('injuries',[]) for x in t.get('injuries',[])}
print('REP statuses',{s:sum(1 for v in REP.values() if v==s) for s in set(REP.values())})
# stale teams: official Out/Q/D 20+min players the model counts as playing
stale={}
for n,st in REP.items():
    v=VN.get(n)
    if v and st in('Out','Doubtful','Questionable') and v['injury_status']!='Out' and (v.get('projected_minutes') or 0)>=15: stale.setdefault(v['team'],[]).append((v['display'],st,v['injury_status']))
print('STALE',stale)
MK={'KXNBAPTS':'player_points','KXNBAREB':'player_rebounds','KXNBAAST':'player_assists','KXNBA3PT':'player_threes'}
C=[];drop={}
def dr(r): drop[r]=drop.get(r,0)+1
for m in M:
    ser=m['event_ticker'].split('-')[0]
    if ser not in MK: continue
    ya=float(m['yes_ask_dollars'])
    if not(0.50<=ya<=0.99): dr('ask<.50 or >.99'); continue
    name=m['title'].split(':')[0].strip(); k=int(m['yes_sub_title'].split(':')[-1].strip().rstrip('+'))
    v=VN.get(norm(name))
    if v is None or not v['markets'].get(MK[ser],{}).get('pmf'): dr('unmodeled'); continue
    rs=REP.get(norm(name),'not listed'); es=EI.get(norm(name),'not listed')
    if v['team'] in stale: dr('stale team (post-model injury change)'); continue
    if not(rs in('not listed','Available') and es in('not listed','Active') and v.get('injury_status') in('Not listed','Available',None)): dr('injury Q/O/D/DTD'); continue
    mp=sum(v['markets'][MK[ser]]['pmf'][k:])
    cp=cal_prob(mp,ya,'nba','PROP_'+MK[ser],P)
    fee=kalshi_taker_fee(ya,1)
    C.append(dict(t=m['ticker'],game=m['event_ticker'].split('-')[1][7:],player=name,ser=ser,k=k,ask=ya,model_p=mp,cal_p=cp,fee=fee,passes=cp>=ya+fee+0.01))
print(len(C),drop)
print('pass gate',sum(c['passes'] for c in C))
json.dump(C,open('pool.json','w'))
import collections
print('model-ask>=.15:',sum(c['model_p']-c['ask']>=.15 for c in C), ' ask>=.5 & model>=ask+fee+.01:',sum(c['model_p']>=c['ask']+c['fee']+.01 for c in C))
for c in sorted(C,key=lambda c:-(c['cal_p']-c['ask']-c['fee']))[:8]: print(c)
