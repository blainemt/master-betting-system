"""Nov 29 5:44 PM PT Blaine: two $1 tickets 250x+. Pool: MINSAC pregame, LACGSW live, LVCLE live. UNCALIBRATED / NOT 90/90."""
import json,re,glob
from datetime import datetime
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles'); NOW=datetime.now(PT).strftime('%I:%M %p PT')
M=json.load(open('mkts.json')); V=json.load(open('/workspace/master-betting/data/predictions/nba_2026-11-29.json'))['players']
D=json.load(open('/workspace/master-betting/data/predictions/nfl_2026-11-29_v4.json'))
E=json.load(open('espn_nba_inj.json')); ES=json.load(open('espn_live.json'))
def norm(n): return re.sub(r'[^a-z ]','',n.lower().replace(' jr.','').replace(' sr.','').replace(' iii','').replace(' iv','').replace(' ii','')).strip()
EI={norm(x['athlete']['displayName']):x.get('status') for t in E.get('injuries',[]) for x in t.get('injuries',[])}
REP={}
for ln in open('rep.txt'):
    for m in re.finditer(r"([A-Z][A-Za-z'\.\- ]+?), ([A-Z][A-Za-z'\.\-]+(?: [A-Z][A-Za-z'\.\-]+)?)\s{2,}(Out|Questionable|Doubtful|Probable|Available)",ln):
        last=re.split(r'\s{2,}',m.group(1))[-1].strip(); REP[norm(m.group(2)+' '+last)]=m.group(3)
VN={norm(v['display']):v for v in V.values()}
EXIST=set()
for f in glob.glob('/workspace/master-betting/data/real_bets/*nov29*'):
    EXIST|=set(re.findall(r'KX[A-Z0-9]+-26NOV29[A-Z0-9\-\.]+',open(f).read()))
for ln in open('/workspace/master-betting/data/real_kalshi_combos.jsonl'):
    if '26NOV29' in ln: EXIST|=set(re.findall(r'KX[A-Z0-9]+-26NOV29[A-Z0-9\-\.]+',ln))
TIP={'LACGSW':'5:30 PM','MINSAC':'6:00 PM','LVCLE':'5:20 PM'}
MK={'KXNBAPTS':'player_points','KXNBAREB':'player_rebounds','KXNBAAST':'player_assists','KXNBA3PT':'player_threes'}
COL={'KXNBAPTS':'PTS','KXNBAREB':'REB','KXNBAAST':'AST','KXNBA3PT':'3PT'}
BAN={'rudy gobert','gui santos'}
LVOUT={norm(x) for x in ["Dont'e Thornton Jr.",'Darrell Luter Jr.','Dalton Johnson','Adam Butler','Brock Bowers','JJ Pegues','Tonka Hemingway','Dillon Gabriel','Denzel Boston','Taylen Green','Noah Igbinoghene','Parker Brailsford','Jamree Kromah','Derek Barnett']}
C=[]; drop={}
def dr(r): drop[r]=drop.get(r,0)+1
for m in M:
    if m['status']!='active': continue
    ser=m['event_ticker'].split('-')[0]; g=m['event_ticker'].split('-')[1][7:]
    if g not in TIP: continue
    ya=float(m['yes_ask_dollars']); yb=float(m['yes_bid_dollars'])
    if not(0.50<=ya<=0.99): dr('ask range'); continue
    x=ES['games'][g]; live=x['state']=='in'
    if x['state']=='post': dr('final'); continue
    if ser in MK:
        name=m['title'].split(':')[0].strip(); k=int(m['yes_sub_title'].split(':')[-1].strip().rstrip('+'))
        if norm(name) in BAN: dr('ban'); continue
        v=VN.get(norm(name)); rs=REP.get(norm(name),'not listed'); es=EI.get(norm(name),'not listed')
        if v is None or MK[ser] not in v['markets'] or not v['markets'][MK[ser]].get('pmf'): dr('unmodeled'); continue
        mp=sum(v['markets'][MK[ser]]['pmf'][k:])
        if not(rs in('not listed','Available') and es in('not listed','Active') and v.get('injury_status') in ('Not listed','Available',None)): dr('injury'); continue
        cur=None
        if live:
            d={norm(n):q for n,q in x['players'].items()}.get(norm(name))
            if d is None or d.get('didNotPlay'): dr('live no box'); continue
            try: cur=float(str(d.get(COL[ser],'0')).split('-')[0] or 0)
            except: cur=0
            if cur<=0: dr('live at 0'); continue
        line=f'{k}+'; inj=f'NBA official report 8:30 PM ET (5:30 PM PT) Nov 29: {rs}; ESPN NBA injuries {NOW}: {es}; model file: {v.get("injury_status")}'
    elif ser in('KXNFLRECYDS','KXNFLREC','KXNFLRSHYDS'):
        SM={'KXNFLRECYDS':'player_reception_yds','KXNFLRSHYDS':'player_rush_yds','KXNFLREC':'player_receptions'}[ser]
        name=m['yes_sub_title'].split(':')[0]
        if norm(name) in LVOUT: dr('inactive'); continue
        v=[q for q in D['players'].values() if norm(q['display'])==norm(name) and q['event_id']=='2026_12_LV_CLE']
        if not v or SM not in v[0]['markets'] or not v[0]['markets'][SM].get('quantiles'): dr('unmodeled'); continue
        mk=v[0]['markets'][SM]; q=mk['quantiles']; line=m['floor_strike']; mp=sum(1 for z in q if z>line)/len(q)
        own=(((mk.get('inputs') or {}).get('current_injuries') or {}).get('own') or {}).get('status')
        if own not in(None,'','Active','None'): dr('nfl inj'); continue
        P=x['players'].get(name) or {}
        cat={'KXNFLRECYDS':('receiving','YDS'),'KXNFLREC':('receiving','REC'),'KXNFLRSHYDS':('rushing','YDS')}[ser]
        try: cur=float((P.get(cat[0]) or {}).get(cat[1],0))
        except: cur=0
        if cur<=0: dr('live at 0'); continue
        k=line; line=f'>{line}'; inj=f'Raiders.com week 12 inactives (3:53 PM PT): not inactive; model own injury: {own}'
    else: dr('series'); continue
    C.append(dict(t=m['ticker'],ev=m['event_ticker'],ser=ser,game=g,tip=f'Sun Nov 29 {TIP[g]} PT (ESPN)',player=name,side='yes',line=line,k=k,ask=ya,bid=yb,model_p=round(mp,3),exist=m['ticker'] in EXIST,live_stat=cur,espn=x['status'],injury=inj))
json.dump(C,open('pool.json','w'),indent=0)
from collections import Counter
print(len(C),'drop',drop,'exist',sum(c['exist'] for c in C))
for th in (0.75,0.8,0.9): print(th,Counter(c['game'] for c in C if c['model_p']>=th and not c['exist'] and c['ask']<=c['model_p']+0.05))
