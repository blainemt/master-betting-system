"""Nov 30 2026 ~2:05 PM PT Blaine 'I added $10' + standing 'place as you see fit, nothing < $1'. Pool builder. UNCALIBRATED / NOT 90/90."""
import json,re
from datetime import datetime
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles'); NOW=datetime.now(PT).strftime('%I:%M %p PT')
B='/workspace/master-betting/data/predictions/'
M=json.load(open('mkts.json')); V=json.load(open(B+'nba_2026-11-30.json'))['players']
H=json.load(open(B+'nhl_2026-11-30.json'))['players']; D=json.load(open(B+'nfl_2026-11-30_v4.json'))['players']
def norm(n): return re.sub(r'[^a-z ]','',n.lower().replace(' jr.','').replace(' sr.','').replace(' iii','').replace(' iv','').replace(' ii','')).strip()
def espn(f): 
    E=json.load(open(f)); return {norm(x['athlete']['displayName']):x.get('status') for t in E.get('injuries',[]) for x in t.get('injuries',[])}
EI=espn('espn_nba_inj.json'); EH=espn('espn_nhl_inj.json'); EF=espn('espn_nfl_inj.json')
REP={}
for ln in open('rep.txt'):
    for m in re.finditer(r"([A-Z][A-Za-z'\.\- ]+?), ([A-Z][A-Za-z'\.\-]+(?: [A-Z][A-Za-z'\.\-]+)?)\s{2,}(Out|Questionable|Doubtful|Probable|Available)",ln):
        last=re.split(r'\s{2,}',m.group(1))[-1].strip(); REP[norm(m.group(2)+' '+last)]=m.group(3)
VN={norm(v['display']):v for v in V.values()}
# stale teams: report Out/Q/D for a 20+ min player the model file still counts as playing
STALE={}
for n,st in REP.items():
    v=VN.get(n)
    if v and st in('Out','Doubtful','Questionable') and v['injury_status']!='Out' and (v.get('projected_minutes') or 0)>=20: STALE.setdefault(v['team'],[]).append((v['display'],st,v['injury_status']))
print('STALE',STALE)
TEAMFIX={'SAS':'SA','NOP':'NO','WAS':'WSH'}
TIP={'WASCHA':'4:00 PM','DENDET':'4:00 PM','OKCBKN':'4:30 PM','LALHOU':'4:30 PM','BOSDAL':'5:00 PM','SASMIL':'5:00 PM','NOPSAC':'7:00 PM',
     'CARNYR':'4:00 PM','CBJPIT':'4:00 PM','PHITOR':'4:30 PM','CHIWPG':'4:30 PM','MTLUTA':'6:30 PM','CARTB':'5:15 PM'}
# whole games excluded: key changes the model file (built 6:11 PM PT Nov 29) misses
XG={'SASMIL':'Wembanyama/Harper OUT not in model file (SAS); MIL opp stale','BOSDAL':'Paul George OUT (rest) not in model; DAL Martin Doubtful','DENDET':'DEN Murray/Gordon/Braun/DeRozan Q; DET Duren OUT, Huerter/Robinson/Reed Q'}
MK={'KXNBAPTS':'player_points','KXNBAREB':'player_rebounds','KXNBAAST':'player_assists','KXNBA3PT':'player_threes'}
C=[]; drop={}
def dr(r): drop[r]=drop.get(r,0)+1
for m in M:
    if m['status']!='active': continue
    ser=m['event_ticker'].split('-')[0]; g=m['event_ticker'].split('-')[1][7:]
    if g not in TIP: dr('not today game'); continue
    if g in XG: dr('excluded game'); continue
    ya=float(m['yes_ask_dollars']); yb=float(m['yes_bid_dollars'])
    if not(0.50<=ya<=0.99): dr('ask range'); continue
    name=m['title'].split(':')[0].strip()
    if ser in MK:
        k=int(m['yes_sub_title'].split(':')[-1].strip().rstrip('+'))
        v=VN.get(norm(name)); rs=REP.get(norm(name),'not listed'); es=EI.get(norm(name),'not listed')
        if v is None or MK[ser] not in v['markets'] or not v['markets'][MK[ser]].get('pmf'): dr('unmodeled'); continue
        if v['team'] in STALE: dr('stale team'); continue
        mp=sum(v['markets'][MK[ser]]['pmf'][k:])
        if not(rs in('not listed','Available') and es in('not listed','Active') and v.get('injury_status') in('Not listed','Available',None)): dr('injury'); continue
        inj=f'NBA official report 5:00 PM ET (2:00 PM PT) Nov 30: {rs}; ESPN NBA injuries {NOW}: {es}; model file: {v.get("injury_status")}'; line=f'{k}+'; sport='NBA'
    elif ser=='KXNHLPTS':
        k=int(m['yes_sub_title'].split(':')[-1].strip().rstrip('+'))
        v=[q for q in H.values() if norm(q['display'])==norm(name)]
        if len(v)!=1 or not v[0]['markets'].get('player_points',{}).get('pmf'): dr('unmodeled'); continue
        es=EH.get(norm(name),'not listed')
        if es not in('not listed','Active'): dr('injury'); continue
        mp=sum(v[0]['markets']['player_points']['pmf'][k:]); inj=f'ESPN NHL injuries {NOW}: {es}'; line=f'{k}+'; sport='NHL'
    elif ser in('KXNFLRECYDS','KXNFLREC','KXNFLRSHYDS'):
        SM={'KXNFLRECYDS':'player_reception_yds','KXNFLRSHYDS':'player_rush_yds','KXNFLREC':'player_receptions'}[ser]
        v=[q for q in D.values() if norm(q['display'])==norm(name) and q['event_id']=='2026_12_CAR_TB']
        if not v or SM not in v[0]['markets']: dr('unmodeled'); continue
        mk=v[0]['markets'][SM]; ls=m['floor_strike']
        if mk.get('quantiles'): mp=sum(1 for z in mk['quantiles'] if z>ls)/len(mk['quantiles'])
        elif mk.get('pmf'): mp=sum(mk['pmf'][int(ls)+1:])
        else: dr('unmodeled'); continue
        own=(((mk.get('inputs') or v[0].get('inputs') or {}).get('current_injuries') or {}).get('own') or {}).get('status')
        es=EF.get(norm(name),'not listed')
        if own not in(None,'','Active','None') or es not in('not listed','Active'): dr('nfl inj'); continue
        k=ls; line=f'>{ls}'; inj=f'ESPN NFL injuries {NOW}: {es}; model own injury: {own}'; sport='NFL'
    else: dr('series unmodeled'); continue
    C.append(dict(t=m['ticker'],ev=m['event_ticker'],ser=ser,sport=sport,game=g,tip=f'Mon Nov 30 {TIP[g]} PT (ESPN)',player=name,side='yes',line=line,k=k,ask=ya,bid=yb,model_p=round(mp,4),injury=inj))
json.dump(C,open('pool.json','w'),indent=0)
from collections import Counter
print(len(C),'drop',drop)
for th in (0.8,0.9,0.95): print(th,Counter(c['game'] for c in C if c['model_p']>=th),' ask<=model:',Counter(c['game'] for c in C if c['model_p']>=th and c['ask']<=c['model_p']))
