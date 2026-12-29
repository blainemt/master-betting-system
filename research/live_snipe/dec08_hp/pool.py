"""Dec 2 2026 high-payout parlays: pool of unstarted-game prop legs (NBA+NHL), YES side, our model p only, saturation-guarded, injury-filtered.
Rebuild any time (reads newest forecast + official PDF + ESPN). Writes pool.json."""
import json,re,sys,math,urllib.request,subprocess,time
from datetime import datetime,timezone,timedelta
from zoneinfo import ZoneInfo
sys.path.insert(0,'/workspace/master-betting'); sys.path.insert(0,'/tmp')
import kq
from engine.alt_ladder import cal_prob, load_params
from models.serve_cap import serve_p_or_none
from research.live_snipe.preplacement_check import kalshi_taker_fee
OFF=json.load(open('family_offsets.json')); import shrink; import main_line_log; import leg_diag_log; P=load_params(); API='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles'); ET=ZoneInfo('America/New_York'); DATE='2026-12-08'; D8='20261208'
def J(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30))
def norm(n): return re.sub(r'[^a-z ]','',n.lower().replace(' jr.','').replace(' sr.','').replace(' iii','').replace(' iv','').replace(' ii','')).strip()
FX={'NY':'NYK','UTAH':'UTA','GS':'GSW','SJ':'SJS','NJ':'NJD','TB':'TBL','SA':'SAS','NO':'NOP','WSH':'WAS'}
KX={'TBL':'TB'}  # kalshi nhl uses TB
NOW=datetime.now(timezone.utc)
GAMES={}  # code -> dict(lg,tip_utc,event_id)
for sp,lg in [('basketball/nba','nba'),('hockey/nhl','nhl')]:
    for e in J(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/scoreboard?dates={D8}')['events']:
        c=e['competitions'][0]; t={x['homeAway']:x['team']['abbreviation'] for x in c['competitors']}
        a,h=t['away'],t['home']
        if lg=='nba': code=FX.get(a,a)+FX.get(h,h)
        else: code=(a if a!='TB' else 'TB')+(FX.get(h,h) if h not in('UTAH',) else 'UTA'); code=a+('UTA' if h=='UTAH' else h)
        tip=datetime.fromisoformat(e['date'].replace('Z','+00:00'))
        GAMES[(lg,code)]=dict(lg=lg,code=code,eid=e['id'],tip=tip.isoformat(),state=e['status']['type']['state'],pre=(e['status']['type']['state']=='pre' and tip>NOW-timedelta(minutes=25)),away=a,home=h)
# official NBA PDF newest
rep=None; REP={}
t0=datetime.now(ET).replace(second=0,microsecond=0); t0-=timedelta(minutes=t0.minute%15)
for i in range(0,40):
    t=(t0-timedelta(minutes=15*i)); s=t.strftime('%I_%M%p')
    try:
        d=urllib.request.urlopen(urllib.request.Request(f'https://ak-static.cms.nba.com/referee/injury/Injury-Report_{DATE}_{s}.pdf',headers={'User-Agent':'Mozilla/5.0'}),timeout=20).read(); open('rep.pdf','wb').write(d); rep=s; break
    except Exception: continue
if rep:
    subprocess.run(['pdftotext','-layout','rep.pdf','rep.txt'])
    for ln in open('rep.txt'):
        for m in re.finditer(r"([A-Z][A-Za-z'\.\- ]+?), ([A-Z][A-Za-z'\.\-]+(?: [A-Z][A-Za-z'\.\-]+)?)\s{2,}(Out|Questionable|Doubtful|Probable|Available)",ln):
            last=re.split(r'\s{2,}',m.group(1))[-1].strip(); REP[norm(m.group(2)+' '+last)]=m.group(3)
print('official NBA PDF edition (ET)',rep,'players parsed',len(REP))
EN=J('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries'); EHN=J('https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/injuries')
FETCH=datetime.now(PT).isoformat(timespec='seconds')
EI={norm(x['athlete']['displayName']):x.get('status') for t in EN.get('injuries',[]) for x in t.get('injuries',[])}
EH={norm(x['athlete']['displayName']):x.get('status') for t in EHN.get('injuries',[]) for x in t.get('injuries',[])}
F=json.load(open('/workspace/master-betting/data/predictions/nba_2026-12-08.json')); V=F['players']
VN={}
for v in V.values(): VN.setdefault(norm(v['display']),[]).append(v)
Hn=json.load(open('/workspace/master-betting/data/predictions/nhl_2026-12-08.json'))['players']; HN={}
for v in Hn.values(): HN.setdefault(norm(v['display']),[]).append(v)
# newest raw snapshot cross-check
import glob,os
snaps=sorted(glob.glob('/workspace/master-betting/data/raw/nba_v2/injuries/2026-12-08_T*.json'),key=os.path.getmtime); SN=json.load(open(snaps[-1])); SNAP=os.path.basename(snaps[-1])
SNS={norm(x['athlete']['displayName']):x.get('status') for t in SN['injuries'] for x in t.get('injuries',[])}
# event_id -> team set for NBA games, to map forecast team to game code
SER=[('KXNBAPTS','nba','player_points'),('KXNBAREB','nba','player_rebounds'),('KXNBAAST','nba','player_assists'),('KXNBA3PT','nba','player_threes'),
     ('KXNHLPTS','nhl','player_points')]  # NHL YES excluded (Blindspots); NHL points NO side allowed by Blaine 4:09 PM; was excluded 2026-12-08 3:21 PM PT (Blindspots: NHL points YES -4.7pp vs ask; NHL assists/goals have no history)
_MLX=main_line_log.load_index([g.get('eid') for g in GAMES.values() if g.get('eid')])
C=[];drop={}
def dr(r): drop[r]=drop.get(r,0)+1
for ser,lg,mk in SER:
    cur=''
    while True:
        s,j=kq.req('GET',API+f'/markets?series_ticker={ser}&status=open&limit=1000'+(f'&cursor={cur}' if cur else '')); ms=j.get('markets',[])
        for m in ms:
            if '-26DEC08' not in m['event_ticker']: continue
            g=m['event_ticker'].split('-')[1][7:]; G=GAMES.get((lg,g))
            if not G or not G['pre']: dr('game not pre/unknown'); continue
            ya=float(m['yes_ask_dollars']); yb=float(m['yes_bid_dollars'] or 0)
            na=float(m.get('no_ask_dollars') or 0); nb=float(m.get('no_bid_dollars') or 0); yband=0.50<=ya<=0.94; nband=0.50<=na<=0.94 and (na-nb)<=0.03
            if not(yband or nband): dr('ask band'); continue
            name=m['title'].split(':')[0].strip(); k=int(m['yes_sub_title'].split(':')[-1].strip().rstrip('+')); n=norm(name)
            if lg=='nba':
                vs=[v for v in VN.get(n,[]) if str(v.get('event_id'))==str(G['eid'])]
                if len(vs)!=1 or not vs[0]['markets'].get(mk,{}).get('pmf'): dr('unmodeled/not in game'); continue
                v=vs[0]; rs=REP.get(n,'not listed'); es=EI.get(n,'not listed'); ss=SNS.get(n,'not listed')
                eff=v.get('injury_effective_status') or v.get('injury_status')
                if not(rs in('not listed','Available') and es in('not listed','Active') and ss in('not listed','Active') and eff in('Not listed','Available',None)): dr('injury'); continue
                age=v.get('injury_age_min_at_tip')
                pass  # Dec 3: forecast predates game-day report (age>90); binding check = fresh official pull within 2 min of accept (place2 recheck)
                if (v.get('projected_minutes') or 0)<12: dr('low minutes'); continue
                fa=v.get('injury_fetched_at'); team=v['team']
            else:
                vs=HN.get(n,[]); vs=[x for x in vs if x['markets'].get(mk,{}).get('pmf')]
                if len(vs)!=1: dr('unmodeled'); continue
                v=vs[0]; rs='n/a'; es=EH.get(n,'not listed'); ss='n/a'; age=None; fa=None; team=v.get('team')
                if es not in('not listed','Active'): dr('injury'); continue
            raw=min(1.0,max(0.0,sum(v['markets'][mk]['pmf'][k:])))
            fo=OFF.get(f'{lg}|{mk}')
            if fo is None: dr('no family history'); continue
            for side,pr,ask,bid,band in (('yes',raw,ya,yb,yband),('no',1-raw,na,nb,nband)):
                if not band: continue
                if lg=='nhl' and side=='yes': continue
                mp=serve_p_or_none(pr)
                if mp is None: dr('saturated model p'); continue
                if mp<ask-0.05: dr('model < ask-0.05'); continue
                cp=cal_prob(mp,ask,lg,'PROP_'+mk,P) if side=='yes' else mp; cu=min(cp,ask) if (side=='yes' and mp-ask>0.08) else cp
                off=fo['off'] if side=='yes' else -fo['off']
                ph=min(0.99,max(0.01,ask+off))
                p_adj,mult,cell=shrink.adj(lg,mk,side,mp)
                C.append(dict(p_adj=p_adj,shrink_mult=mult,shrink_cell=cell,side=side,p_hist=ph,fam_off=off,t=m['ticker'],ev=m['event_ticker'],lg=lg,game=g,tip=G['tip'],player=name,team=team,ser=ser,mk=mk,k=k,ask=ask,bid=bid,model_p=mp,cal_p=cp,cal_use=cu,fee=kalshi_taker_fee(ask,1),
                  yes_ask=ya,ask_size=float((m.get('yes_ask_size_fp') if side=='yes' else m.get('yes_bid_size_fp')) or 0),proj_min=(v.get('projected_minutes') if lg=='nba' else None),flip_no=bool(side=='no' and lg=='nba' and ya<=0.25 and mp>=0.85 and (v.get('projected_minutes') or 0)>=28),tag=('flip_no' if (side=='no' and lg=='nba' and ya<=0.25 and mp>=0.85 and (v.get('projected_minutes') or 0)>=28) else None),off_status=rs,espn_status=es,snap_status=ss,fc_status=(v.get('injury_effective_status') if lg=='nba' else 'n/a'),inj_age_min_at_tip=age,fc_injury_fetched_at=fa,status=m['status'],**main_line_log.fields_from_index(_MLX,lg,G['eid'],name,mk,k,G['tip'],FETCH),**leg_diag_log.for_pool_leg(dict(lg=lg,game=g,player=name,mk=mk,k=k,tip=G['tip'],side=side,model_p=mp,yes_model_p=serve_p_or_none(raw),ts_quote=FETCH),_MLX,games={f"{lg}:{g}":G},asof=FETCH,slate_date=DATE,default_ts_quote=FETCH)))
        cur=j.get('cursor')
        if not cur or not ms: break
print(len(C),drop)
# Model Researcher fix 2 (commit 7aaf1ff06/aa33417fa): NBA role-player points (main line <15) at p>=.80 are ~2.6pp overconfident.
# Flat -0.02604 on p_adj; kill switch NBA_ROLE_PTS_CUT=0; audit pre_fix_p / role_pts_cut.
if os.environ.get('NBA_ROLE_PTS_CUT','1')!='0':
    for c in C:
        ml=c.get('main_line')
        if c.get('lg')=='nba' and c.get('mk')=='player_points' and ml is not None and float(ml)<15 and c['p_adj']>=0.80:
            c['pre_fix_p']=c['p_adj']; c['p_adj']=c['p_adj']-0.02604; c['role_pts_cut']=-0.02604
out=dict(built_pt=FETCH,rep=rep,snap=SNAP,fc_fetched_at=F.get('fetched_at'),games={f'{a}:{b}':c for (a,b),c in GAMES.items()},legs=C)
json.dump(out,open('pool.json','w'),default=str)
import collections; print(collections.Counter((c['lg'],c['game']) for c in C))
print({f'{a}:{b}':(c['tip'][11:16],c['pre']) for (a,b),c in GAMES.items()})
