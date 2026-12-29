"""Nov 29 ~12 PM PT one-time Blaine 750x attempt (five $1 parlays). ALL LEGS UNCALIBRATED / NOT 90/90."""
import json,re,math
from datetime import datetime
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles')
M=json.load(open('mkts.json')); V=json.load(open('/workspace/master-betting/data/predictions/nba_2026-11-29.json'))['players']
E=json.load(open('espn_nba_inj.json'))
def norm(n): return re.sub(r'[^a-z ]','',n.lower().replace(' jr.','').replace(' sr.','').replace(' iii','').replace(' ii','')).strip()
EI={norm(x['athlete']['displayName']):x.get('status') for t in E.get('injuries',[]) for x in t.get('injuries',[])}
REP={}
for ln in open('rep2.txt'):
    m=re.search(r"([A-Za-z'\.\- ]+?), ([A-Z][A-Za-z'\.\- ]+?)\s{2,}(Out|Questionable|Doubtful|Probable|Available)",ln)
    if m:
        last=re.split(r'\s{2,}',m.group(1))[-1]; REP[norm(m.group(2)+' '+last)]=m.group(3)
VN={norm(v['display']):v for v in V.values()}
TIP={'MIACLE':'12:30 PM','BOSSAS':'1:00 PM','LALMEM':'1:00 PM','PHXUTA':'2:00 PM','ATLNYK':'3:00 PM','DENTOR':'3:00 PM','NOPPOR':'3:00 PM','ORLDET':'3:00 PM','LACGSW':'5:30 PM','MINSAC':'6:00 PM'}
MK={'KXNBAPTS':'player_points','KXNBAREB':'player_rebounds','KXNBAAST':'player_assists','KXNBA3PT':'player_threes'}
REPT='NBA official injury report 2:15 PM ET (11:15 AM PT) Nov 29'; ESPNT='ESPN NBA injuries fetched 11:57 AM PT'
C=[]
for m in M:
    if m['status']!='active': continue
    ser=m['event_ticker'].split('-')[0]; g=m['event_ticker'].split('-')[1][7:]
    if g not in TIP: continue
    ya=float(m['yes_ask_dollars']); na=float(m['no_ask_dollars'])
    base=dict(t=m['ticker'],ev=m['event_ticker'],ser=ser,game=g,tip=f'Sun Nov 29 {TIP[g]} PT (ESPN)',title=m['title'])
    if ser in MK:
        name=m['title'].split(':')[0].strip(); k=int(m['yes_sub_title'].split(':')[-1].strip().rstrip('+'))
        v=VN.get(norm(name)); rs=REP.get(norm(name),'not listed'); es=EI.get(norm(name),'not listed')
        if v is None or MK[ser] not in v['markets']: continue
        pmf=v['markets'][MK[ser]].get('pmf');
        if not pmf: continue
        mp=sum(pmf[k:])
        ok= rs in('not listed','Available') and es in('not listed','Active') and v.get('injury_status') in ('Not listed','Available',None)
        if not ok: continue
        if not(0.45<=ya<=0.97): continue
        if mp<ya-0.08 or mp>ya+0.08: continue
        C.append(dict(base,kind='prop',player=name,side='yes',line=f'{k}+',ask=ya,model_p=round(mp,3),
            injury=f'{REPT}: {rs}; {ESPNT}: {es}; model file status: {v.get("injury_status")}'))
    elif ser in('KXNBATOTAL','KXNBASPREAD','KXNBAGAME'):
        for side,a in(('yes',ya),('no',na)):
            if 0.62<=a<=0.95 and not (ser=='KXNBAGAME' and side=='no'):
                C.append(dict(base,kind='gameline',player=m['title'],side=side,line=m['yes_sub_title'],ask=a,model_p=None,
                    injury=f'game line; team reports checked: {REPT} and {ESPNT}; listed outs assumed priced'))
json.dump(C,open('pool.json','w'),indent=0)
from collections import Counter
print(len(C),Counter((c['game'],c['kind']) for c in C))
print('report names parsed',len(REP))
