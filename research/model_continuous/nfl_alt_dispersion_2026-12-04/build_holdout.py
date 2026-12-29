# Step 2: build the 2026 holdout frames (anchors, rungs, actuals). Read-only DBs. No model p computed except LIVE mu.
import sys,csv,sqlite3,json,collections; sys.path.insert(0,'.')
import numpy as np,pandas as pd
from datetime import datetime,timezone,timedelta
from zoneinfo import ZoneInfo
from models.harness import norm_name
from models import nfl
from scripts.fit_nfl_floor_diagnostic import reception_mean
OUT='research/model_continuous/nfl_alt_dispersion_2026-12-04/'
ET=ZoneInfo('America/New_York'); ALIAS={'WSH':'WAS','LA':'LAR','JAC':'JAX','OAK':'LV','SD':'LAC','STL':'LAR'}
def al(t): return ALIAS.get(t,t)
def P(s): 
    d=datetime.fromisoformat(s.replace('Z','+00:00')); return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
c=sqlite3.connect('file:data/snapshots.db?mode=ro',uri=True); c.row_factory=sqlite3.Row
games=[g for g in csv.DictReader(open('data/raw/nfl_games.csv')) if g['season']=='2026']
gmap={(g['gameday'],al(g['home_team']),al(g['away_team'])):g for g in games}
evs={}
for r in c.execute("select event_id,start_utc,home_abbr,away_abbr from event_snapshot where league='nfl'"):
    if r['event_id'] in evs and len(r['start_utc'])<len(evs[r['event_id']]['start_utc']): pass
    evs.setdefault(r['event_id'],dict(r))
cov=collections.Counter(); E={}
for eid,e in evs.items():
    st=P(e['start_utc']); day=st.astimezone(ET).strftime('%Y-%m-%d')
    g=gmap.get((day,al(e['home_abbr']),al(e['away_abbr'])))
    if g is None:
        for dd in (-1,1):  # late games after midnight ET boundary
            g=gmap.get(((st.astimezone(ET)+timedelta(days=dd)).strftime('%Y-%m-%d'),al(e['home_abbr']),al(e['away_abbr'])))
            if g: break
    if g is None: cov['event_unmapped']+=1; print('unmapped',eid,e); continue
    if g['home_score'] in ('','NA'): cov['no_final_score']+=1; continue
    E[eid]=dict(gid=g['game_id'],start=st,home=al(g['home_team']),away=al(g['away_team']),week=int(g['week']))
cov['events_mapped_final']=len(E); print(dict(cov))
# box rows
box=[r for r in csv.DictReader(open('data/raw/nfl_week_2026.csv'))]
f=lambda r,k: float(r[k]) if r.get(k) not in (None,'','NA') else 0.0
bx={}; team_names=collections.defaultdict(set)
for r in box:
    k=(r['game_id'],norm_name(r['player_display_name']),al(r['team']))
    bx[k]=dict(rec=f(r,'receptions'),ry=f(r,'receiving_yards'),ru=f(r,'rushing_yards'))
    team_names[al(r['team'])].add(norm_name(r['player_display_name']))
byg=collections.defaultdict(dict)
for (gid,nm,tm),v in bx.items(): byg[gid][nm]=(tm,v)
MK={'PROP:player_receptions':'player_receptions','PROP:player_reception_yds':'player_reception_yds','PROP:player_rush_yds':'player_rush_yds'}
def actual(gid,nm,e):
    t=byg[gid].get(nm)
    if t and t[0] in (e['home'],e['away']): return t[0],t[1],'box'
    for tm in (e['home'],e['away']):
        if nm in team_names[tm]: return tm,None,'dnp0'
    return None,None,'none'
MAXLINE={'player_receptions':9.8,'player_reception_yds':125.0,'player_rush_yds':132.0}
def devig(po,pu):
    return po/(po+pu)
def imp(a): return 100/(100+a) if a>0 else -a/(100-a)
anch=[]; d3=[]
for eid,e in E.items():
    q=c.execute("select source,market,player,selection,line,price,fetched_at,slot from line_snapshot where league='nfl' and event_id=? and source in ('Pinnacle','Bovada') and market in (?,?,?) and selection in ('over','under')",(eid,*MK)).fetchall()
    pairs=collections.defaultdict(dict)
    for r in q:
        if P(r['fetched_at'])>=e['start'] or r['price'] in (None,0): continue
        pairs[(r['source'],MK[r['market']],norm_name(r['player']),r['player'])].setdefault((r['fetched_at'],r['line']),{})[r['selection']]=imp(r['price'])
    best={}
    for (src,mk,nm,pl),d in pairs.items():
        ok=[(ft,ln,s) for (ft,ln),s in d.items() if len(s)==2]
        if not ok: continue
        mx=max(x[0] for x in ok); ok=[x for x in ok if x[0]==mx]
        # D2 (outcome-blind): several two-sided lines at the same fetch -> take the one nearest p=.5 (main line)
        ft,ln,s=min(ok,key=lambda x:(abs(devig(x[2]['over'],x[2]['under'])-.5),x[1]))
        best.setdefault((mk,nm,pl),[]).append(dict(book=src,ft=ft,line=ln,p=devig(s['over'],s['under'])))
    for (mk,nm,pl),L in best.items():
        L=[x for x in L if abs(x['line']%1-.5)<1e-8 and x['line']>0 and x['line']<=MAXLINE[mk]]  # D1: drop mislabelled Bovada QB passing-yards lines in the rush market (train max 115.5)
        if not L: continue
        # D3 (outcome-blind data-quality, added after PREREG): Bovada sometimes files a different stat (e.g. RB rushing yards) under reception yds.
        # If both books quote and lines differ by > max(10, 35% of the smaller) drop the Bovada quote and keep Pinnacle.
        pin=[x for x in L if x['book']=='Pinnacle']; bov=[x for x in L if x['book']=='Bovada']
        if pin and bov and abs(pin[0]['line']-bov[0]['line'])>max(10,.35*min(pin[0]['line'],bov[0]['line'])): L=pin; d3.append((mk,nm))
        by=collections.defaultdict(list)
        for x in L: by[x['line']].append(x)
        ln=min(by,key=lambda x:(-len(by[x]),abs(np.mean([y['p'] for y in by[x]])-.5),x))
        qq=by[ln]; p=float(np.mean([y['p'] for y in qq]))
        lead=min((e['start']-P(y['ft'])).total_seconds()/60 for y in qq)
        tm,v,src=actual(e['gid'],nm,e)
        a=None
        if v is not None: a=dict(player_receptions=v['rec'],player_reception_yds=v['ry'],player_rush_yds=v['ru'])[mk]
        elif src=='dnp0': a=0.0
        anch.append(dict(line_pin=next((y['line'] for y in L if y['book']=='Pinnacle'),np.nan),line_bov=next((y['line'] for y in L if y['book']=='Bovada'),np.nan),event_id=eid,gid=e['gid'],week=e['week'],start=e['start'],market=mk,pnorm=nm,player=pl,line=ln,p=p,n_books=len(qq),books_all=len(L),lead_min=lead,team=tm,actual=a,asrc=src))
print('D3 dropped Bovada quotes:',collections.Counter(m for m,_ in d3)); A=pd.DataFrame(anch); print(A.groupby(['market','asrc']).size())
# Kalshi rungs
rungs=[]
for eid,e in E.items():
    last={}
    for r in c.execute("select ticker,market,player,player_norm,threshold,floor_strike,line,yes_bid,yes_ask,fetched_at from kalshi_ladder_snapshot where league='nfl' and event_id=? and market in (?,?,?) and player!='' order by fetched_at",(eid,*MK)):
        if P(r['fetched_at'])>=e['start']: break
        last[r['ticker']]=dict(r)
    for t,r in last.items():
        if r['yes_ask'] is None or not 0<r['yes_ask']<1: continue
        nm=norm_name(r['player']); mk=MK[r['market']]
        thr=int(round(r['threshold'])) if r['threshold'] is not None else int(np.floor(r['floor_strike'])+1)
        tm,v,src=actual(e['gid'],nm,e); a=None
        if v is not None: a=dict(player_receptions=v['rec'],player_reception_yds=v['ry'],player_rush_yds=v['ru'])[mk]
        elif src=='dnp0': a=0.0
        rungs.append(dict(event_id=eid,gid=e['gid'],start=e['start'],market=mk,pnorm=nm,player=r['player'],thr=thr,ask=r['yes_ask'],bid=r['yes_bid'],k_lead_min=(e['start']-P(r['fetched_at'])).total_seconds()/60,ticker=t,team=tm,actual=a,asrc=src))
R=pd.DataFrame(rungs); print(len(R)); print(R.groupby(['market','asrc']).size())
# LIVE mu (receptions) prior-only
rows,_=nfl.load(list(range(2020,2027))); by=collections.defaultdict(list)
for r in rows: by[norm_name(r['name'])].append(r)
def live_mu(nm,e):
    h=[x for x in by.get(nm,[]) if x['ko']<e['start']]
    if not h or h[-1]['pos'] not in ('WR','TE','RB'): return None
    if al(h[-1]['team']) not in (e['home'],e['away']): return None
    row=dict(ko=e['start'],team=h[-1]['team']); return reception_mean(row,h), sum(x['season']==2026 for x in h)
for D in (A,R):
    mus=[];cur=[]
    for _,r in D.iterrows():
        if r['market']!='player_receptions': mus.append(np.nan);cur.append(np.nan);continue
        x=live_mu(r['pnorm'],E[r['event_id']])
        mus.append(np.nan if x is None or x[0] is None else x[0]); cur.append(np.nan if x is None else x[1])
    D['live_mu']=mus; D['live_cur']=cur
A.to_pickle(OUT+'holdout_anchors.pkl'); R.to_pickle(OUT+'holdout_rungs.pkl')
json.dump(dict(cov),open(OUT+'holdout_cov.json','w'))
print(A.groupby('market').agg(n=('p','size'),games=('gid','nunique'),lead_med=('lead_min','median')))
print(R.groupby('market').agg(n=('ask','size'),games=('gid','nunique'),kl=('k_lead_min','median')))
print(A[A.market=='player_receptions'].live_mu.notna().mean())
