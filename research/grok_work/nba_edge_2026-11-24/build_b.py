"""Build B: one row per (ticker, side) at the decision snapshot (last fetch in [tip-8h, tip-15m]), with pregame features.
Read-only on all sources. Output: b_bets.parquet (small)."""
import pandas as pd, numpy as np, sqlite3, re
from datetime import timedelta
R='/workspace/master-betting/data/'
ro=lambda db: sqlite3.connect(f'file:{R}{db}?mode=ro',uri=True,timeout=60)
E2K={'GS':'GSW','NO':'NOP','NY':'NYK','SA':'SAS','UTAH':'UTA','WSH':'WAS'}
ev=pd.read_sql("select event_id,start_utc,home,away,home_abbr,away_abbr,home_score,away_score,completed from events where league='nba' and start_utc>='2026-10-01' and start_utc<'2026-12-31'",ro('master.db'))
ev['start']=pd.to_datetime(ev.start_utc,utc=True,format='ISO8601'); ev['h']=ev.home_abbr.map(lambda x:E2K.get(x,x)); ev['a']=ev.away_abbr.map(lambda x:E2K.get(x,x))
ev['date_et']=(ev.start-pd.Timedelta(hours=5)).dt.strftime('%y%b%d').str.upper()
ev['code']=ev.date_et+ev.a+ev.h
ev['date_pt']=(ev.start-pd.Timedelta(hours=8)).dt.date.astype(str)
code2ev=ev.drop_duplicates('code').set_index('code')
lad=pd.read_parquet('ladder_nba.parquet')
lad['code']=lad.kalshi_event.str.split('-').str[1]
lad=lad[lad.code.isin(code2ev.index)].copy()
lad['eid']=lad.code.map(code2ev.event_id); lad['start']=lad.code.map(code2ev.start)
lad['f']=pd.to_datetime(lad.fetched_at,utc=True,format='ISO8601')
lad['mins_before']=(lad.start-lad.f).dt.total_seconds()/60
lad=lad.sort_values(['ticker','f'])
# last-change time of yes_ask per ticker (within all pregame history)
lad['chg']=(lad.groupby('ticker').yes_ask.diff()!=0)|(lad.groupby('ticker').cumcount()==0)
lad['last_change_f']=lad.f.where(lad.chg); lad['last_change_f']=lad.groupby('ticker').last_change_f.ffill()
win=lad[(lad.mins_before>=15)&(lad.mins_before<=480)]
dec=win.groupby('ticker').tail(1).copy()
early=lad[(lad.mins_before>=180)&(lad.mins_before<=480)].groupby('ticker').head(1)[['ticker','yes_bid','yes_ask']].rename(columns={'yes_bid':'e_yb','yes_ask':'e_ya'})
dec=dec.merge(early,on='ticker',how='left')
dec['kind']=np.where(dec.series=='KXNBASPREAD','spread',np.where(dec.series=='KXNBATOTAL','total','prop'))
ex=dec.code.map(code2ev.to_dict('index').get)
for c in ['home','away','h','a','home_score','away_score','date_pt']: dec[c]=[x[c] for x in ex]
dec['seg']=dec.ticker.str.split('-').str[2]
def team_of(r):
    if r.kind=='total': return None
    s=r.seg; a,h=r.a,r.h
    if s.startswith(a) and not s.startswith(h): return a
    if s.startswith(h) and not s.startswith(a): return h
    return a if len(a)>len(h) and s.startswith(a) else (h if s.startswith(h) else None)
dec['team']=dec.apply(team_of,axis=1)
dec['opp']=np.where(dec.team==dec.a,dec.h,np.where(dec.team==dec.h,dec.a,None))
dec['is_home']=np.where(dec.team==dec.h,1.0,np.where(dec.team==dec.a,0.0,np.nan))
dec['team_name']=np.where(dec.team==dec.h,dec.home,np.where(dec.team==dec.a,dec.away,None))
# game spread / total estimates from spread & total ladders at decision (mid closest to .5)
dec['mid']=(dec.yes_bid+dec.yes_ask)/2
def near50(df):
    df=df[(df.yes_ask>0)&(df.yes_ask<1)]
    if not len(df): return np.nan
    return df.iloc[(df.mid-.5).abs().argmin()].floor_strike
sp=dec[dec.kind=='spread'].groupby(['code','team']).apply(near50).reset_index(name='m')
spg=sp.groupby('code').m.max().rename('fav_margin')
tot=dec[dec.kind=='total'].groupby('code').apply(near50).rename('game_total')
dec=dec.join(spg,on='code').join(tot,on='code')
# schedule features
sched={}
for r in ev.itertuples():
    for t,o,isH in ((r.h,r.a,1),(r.a,r.h,0)):
        sched.setdefault(t,[]).append((r.start,o,r.home_score,r.away_score,isH,r.completed))
for t in sched: sched[t].sort()
def sched_feats(team,start):
    if team is None or team not in sched: return (np.nan,)*6
    prev=[x for x in sched[team] if x[0]<start-pd.Timedelta(hours=6)]
    if not prev: return (np.nan,)*6
    rest=(start.tz_convert('America/Los_Angeles').normalize()-prev[-1][0].tz_convert('America/Los_Angeles').normalize()).days-1
    n4=sum(1 for x in prev if x[0]>=start-pd.Timedelta(days=4))
    res=[]
    for x in prev:
        if x[2] is None or pd.isna(x[2]): continue
        my,th=(x[2],x[3]) if x[4] else (x[3],x[2]); res.append((x[1],my>th))
    lstreak=0; wstreak=0
    for o,w in reversed(res):
        if not w and wstreak==0: lstreak+=1
        elif w and lstreak==0: wstreak+=1
        else: break
    road_b2b=float(rest==0 and not any(x[4] for x in sched[team] if x[0]==min([y[0] for y in sched[team] if y[0]>=start-pd.Timedelta(hours=6)] or [start])))
    return float(rest), float(n4>=2), float(lstreak), float(wstreak), road_b2b, res
f=[sched_feats(t,s) for t,s in zip(dec.team,dec.start)]
dec['rest']=[x[0] for x in f]; dec['three_in_four']=[x[1] for x in f]; dec['lose_streak']=[x[2] for x in f]; dec['win_streak']=[x[3] for x in f]
dec['revenge']=[ (float(any((o==op and not w) for o,w in x[5])) if isinstance(x[5],list) else np.nan) for x,op in zip(f,dec.opp)]
fo=[sched_feats(t,s) for t,s in zip(dec.opp,dec.start)]; dec['opp_rest']=[x[0] for x in fo]
DIV={'ATL':0,'CHA':0,'MIA':0,'ORL':0,'WAS':0,'BOS':1,'BKN':1,'NYK':1,'PHI':1,'TOR':1,'CHI':2,'CLE':2,'DET':2,'IND':2,'MIL':2,
     'DEN':3,'MIN':3,'OKC':3,'POR':3,'UTA':3,'GSW':4,'LAC':4,'LAL':4,'PHX':4,'SAC':4,'DAL':5,'HOU':5,'MEM':5,'NOP':5,'SAS':5}
dec['division_game']=[float(DIV.get(a)==DIV.get(h)) for a,h in zip(dec.a,dec.h)]
# injuries: OUT teammates at decision (NBA PDF latest status per player within 24h), late news
inj=pd.read_sql("select team,player,status,fetched_at from injury_snapshot where league='nba' and source='NBA official injury PDF'",ro('snapshots.db'))
inj['f']=pd.to_datetime(inj.fetched_at,utc=True,format='ISO8601'); inj=inj.sort_values('f')
nev=pd.read_sql("select team,player,new_status,first_seen_at from news_event where sport='nba' and kind='injury_status'",ro('snapshots.db'))
nev['t']=pd.to_datetime(nev.first_seen_at,utc=True,format='ISO8601')
norm=lambda s: re.sub(r'[^a-z ]','',str(s).lower().replace('.','')).replace(' jr','').replace(' iii','').replace(' ii','').strip()
inj['pn']=inj.player.map(norm); nev['pn']=nev.player.map(norm)
dec['pn']=dec.player_norm.fillna('').map(norm)
dec['f_dec']=dec.f
firstpts=lad[lad.series=='KXNBAPTS'].assign(pn=lambda x: x.player_norm.fillna('').map(norm)).groupby('pn').start.min().to_dict()
outs=[]; outsig=[]; newsTm=[]; newsSelf=[]; selfstat=[]
igrp={t:g for t,g in inj.groupby('team')}; ngrp={t:g for t,g in nev.groupby('team')}
cache={}
for r in dec[['team_name','f_dec','pn','last_change_f','kind']].itertuples(index=False):
    tn,T,pn,lc,kd=r
    if tn is None or tn not in igrp: outs.append(np.nan); outsig.append(np.nan); newsTm.append(np.nan); newsSelf.append(np.nan); selfstat.append(None); continue
    key=(tn,T)
    if key not in cache:
        g=igrp[tn]; g=g[(g.f<=T)&(g.f>=T-pd.Timedelta(hours=24))]
        last=g.groupby('pn').tail(1); cache[key]=(set(last[last.status=='Out'].pn), dict(zip(last.pn,last.status)))
    o,st=cache[key]
    outs.append(float(len(o-{pn})) if kd=='prop' else float(len(o)))
    outsig.append(float(sum(1 for x in (o-{pn}) if x in firstpts and firstpts[x]<T-pd.Timedelta(hours=12))))
    selfstat.append(st.get(pn))
    n=ngrp.get(tn)
    if n is None or kd!='prop': newsTm.append(0.0); newsSelf.append(0.0); continue
    w=n[(n.t<=T)&(n.t>=T-pd.Timedelta(minutes=120))]
    tm=w[(w.pn!=pn)&(w.new_status.isin(['out','doubtful']))]
    newsTm.append(float(len(tm)>0 and (pd.isna(lc) or lc<tm.t.min())))
    sf=w[(w.pn==pn)&(w.new_status.isin(['out','doubtful','questionable']))]
    newsSelf.append(float(len(sf)>0))
dec['n_out_team']=outs; dec['n_out_sig']=outsig; dec['late_teammate_out_stale']=newsTm; dec['late_self_downgrade']=newsSelf; dec['self_status']=selfstat
# rung position & player main line
p=dec.kind=='prop'
dec.loc[p,'rung_rank']=dec[p].groupby(['code','pn','series']).yes_ask.rank(ascending=False,method='first')-1
ml=dec[p&(dec.series=='KXNBAPTS')].groupby(['code','pn']).apply(near50).rename('pts_main')
dec=dec.join(ml,on=['code','pn'])
dec['quote_stale_min']=(dec.f_dec-dec.last_change_f).dt.total_seconds()/60
# Pinnacle no-vig for matching player prop lines (Kalshi floor k.5 == book line k.5)
pin=pd.read_sql("select source,event_id,market,player,selection,line,price,fetched_at from line_snapshot where league='nba' and source in ('Pinnacle','FanDuel') and market like 'PROP%'",ro('snapshots.db'))
pin['f']=pd.to_datetime(pin.fetched_at,utc=True,format='ISO8601'); pin['pn']=pin.player.map(norm)
pin=pin.merge(ev[['event_id','start']],on='event_id'); pin=pin[pin.f<=pin.start-pd.Timedelta(minutes=15)]
pin=pin.sort_values('f').groupby(['source','event_id','market','pn','line','selection']).tail(1)
pv=pin.pivot_table(index=['source','event_id','market','pn','line'],columns='selection',values='price',aggfunc='last').dropna().reset_index()
dec_=lambda a: np.where(a>0,1+a/100,1+100/np.abs(a))
io,iu=1/dec_(pv.over),1/dec_(pv.under); pv['pin_over']=io/(io+iu)
pv['pri']=(pv.source!='Pinnacle').astype(int); pv=pv.sort_values('pri').drop_duplicates(['event_id','market','pn','line'])
dec=dec.merge(pv[['event_id','market','pn','line','pin_over']].rename(columns={'event_id':'eid','line':'floor_strike'}),on=['eid','market','pn','floor_strike'],how='left')
# settlement
import os
st=pd.read_parquet(os.environ.get('SETTLE','settle_nba.parquet'))
dec=dec.merge(st[['ticker','status','result']],on='ticker',how='left')
dec=dec[dec.result.isin(['yes','no'])]
# previous game same player/series/strike result (recency)
pp=dec[dec.kind=='prop'].sort_values('start')
prevmap={}
dec['prev_hit']=np.nan
last={}
for i,r in pp[['pn','series','floor_strike','start','result']].iterrows():
    key=(r.pn,r.series,r.floor_strike)
    if key in last and last[key][0]<r.start-pd.Timedelta(hours=12): dec.at[i,'prev_hit']=float(last[key][1]=='yes')
    last[key]=(r.start,r.result)
rows=[]
keep=['ticker','code','eid','date_pt','kind','series','floor_strike','team','opp','is_home','fav_margin','game_total','rest','opp_rest','three_in_four','lose_streak','win_streak','revenge','division_game',
      'n_out_team','n_out_sig','late_teammate_out_stale','late_self_downgrade','self_status','rung_rank','pts_main','quote_stale_min','pin_over','prev_hit','mins_before','yes_bid','e_ya','e_yb','yes_ask_size','no_ask_size']
for side in ['yes','no']:
    s=dec[keep].copy(); s['side']=side
    s['ask']=np.where(side=='yes',dec.yes_ask,dec.no_ask); s['ask_size']=np.where(side=='yes',dec.yes_ask_size,dec.no_ask_size)
    s['yes_ask']=dec.yes_ask.values; s['no_ask']=dec.no_ask.values
    s['y']=(dec.result==side).astype(int).values
    mid=(dec.yes_bid+dec.yes_ask)/2; emid=(dec.e_yb+dec.e_ya)/2
    s['move']=(mid-emid) if side=='yes' else (emid-mid)
    s['pin_p']=dec.pin_over if side=='yes' else 1-dec.pin_over
    rows.append(s)
b=pd.concat(rows,ignore_index=True)
b=b[(b.ask>=0.02)&(b.ask<=0.98)]
b['split']=np.where(b.date_pt<='2026-11-15','disc',np.where(b.date_pt<='2026-11-19','val',np.where(b.date_pt<='2026-11-23','hold','future')))
b=b[b.split!='future']
b.to_parquet(os.environ.get('BOUT','b_bets.parquet'),index=False)
print(len(b),b.eid.nunique(),b.groupby(['split']).eid.nunique().to_dict(),b.kind.value_counts().to_dict())
print(b[['fav_margin','game_total','rest','n_out_team','n_out_sig','late_teammate_out_stale','pin_p','prev_hit','move','quote_stale_min']].notna().mean().to_dict())
