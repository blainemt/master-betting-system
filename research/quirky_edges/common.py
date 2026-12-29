import numpy as np, pandas as pd, math, os
from zoneinfo import ZoneInfo
HT='/workspace/master-betting/research/historical_trends'; H=os.path.dirname(os.path.abspath(__file__))
NBA_MAP={'GS':'GSW','NY':'NYK','NO':'NOP','SA':'SAS','UTAH':'UTA','WSH':'WAS','Atlanta':'ATL','Boston':'BOS','Brooklyn':'BKN','Charlotte':'CHA','Chicago':'CHI','Cleveland':'CLE','Dallas':'DAL','Denver':'DEN','Detroit':'DET','Golden State':'GSW','GoldenState':'GSW','Houston':'HOU','Indiana':'IND','LAClippers':'LAC','LALakers':'LAL','Memphis':'MEM','Miami':'MIA','Milwaukee':'MIL','Minnesota':'MIN','NewOrleans':'NOP','NewYork':'NYK','OklahomaCity':'OKC','Orlando':'ORL','Philadelphia':'PHI','Phoenix':'PHX','Portland':'POR','Sacramento':'SAC','SanAntonio':'SAS','Toronto':'TOR','Utah':'UTA','Washington':'WAS','NewJersey':'BKN','Seattle':'OKC','Charlotte Bobcats':'CHA','LA Clippers':'LAC','LA Lakers':'LAL'}
NBA_TZ={**{t:'America/Los_Angeles' for t in ['LAL','LAC','GSW','SAC','POR']},'DEN':'America/Denver','UTA':'America/Denver','PHX':'America/Phoenix',
        **{t:'America/Chicago' for t in ['CHI','DAL','HOU','MEM','MIL','MIN','NOP','OKC','SAS']}}
def nba_tz(t): return NBA_TZ.get(t,'America/New_York')
NHL_MAP={'Anaheim':'ANA','Arizona':'ARI','Boston':'BOS','Buffalo':'BUF','Calgary':'CGY','Carolina':'CAR','Chicago':'CHI','Colorado':'COL','Columbus':'CBJ','Dallas':'DAL','Detroit':'DET','Edmonton':'EDM','Florida':'FLA','LosAngeles':'LA','Minnesota':'MIN','Montreal':'MTL','NYIslanders':'NYI','NYRangers':'NYR','Nashville':'NSH','NewJersey':'NJ','Ottawa':'OTT','Philadelphia':'PHI','Pittsburgh':'PIT','SanJose':'SJ','Seattle':'SEA','SeattleKraken':'SEA','St.Louis':'STL','TampaBay':'TB','Toronto':'TOR','Vancouver':'VAN','Vegas':'VGK','Washington':'WSH','Winnipeg':'WPG'}
NHL_TZ={**{t:'America/Los_Angeles' for t in ['ANA','LA','SJ','SEA','VAN','VGK']},**{t:'America/Denver' for t in ['CGY','EDM','COL','UTA']},'ARI':'America/Phoenix',
        **{t:'America/Chicago' for t in ['CHI','DAL','MIN','NSH','STL','WPG']}}
MLB_TZ={**{t:'America/Los_Angeles' for t in ['LAA','LAD','OAK','ATH','SD','SF','SEA']},'COL':'America/Denver','ARI':'America/Phoenix',
        **{t:'America/Chicago' for t in ['CHC','CHW','CWS','HOU','KC','MIL','MIN','STL','TEX']}}
def season_era(s, sport='x'):
    if s<=2014: return 'CONTEXT_OLD'
    if 2021<=s<=2024: return 'PRIMARY'
    if s==2025: return 'OOS_2025'
    if s==2026: return 'HOLDOUT_2026'
    return 'OTHER'
def profit(win, odds):
    if np.isnan(odds) or odds==0: odds=-110
    return (odds/100 if odds>0 else 100/-odds) if win else -1.0
TOTAL_RANGE={'mlb':(4,16),'nba':(170,275),'nhl':(4,9),'cfb':(20,95),'cbb':(90,200),'nfl':(25,70)}
def grade(df, kind, side, odds_col=None):
    """df rows = one bet per game. kind total: side 'over'/'under'; kind ats: side 'home'/'away'. returns win(1/0/nan push), profit"""
    if kind=='total':
        diff=(df.hs+df.as_)-df.total
        sp=str(df['sport'].iloc[0]) if 'sport' in df and len(df) else ''
        lo,hi=TOTAL_RANGE.get(sp,(-1e9,1e9))
        bad=diff.isna()|(df.total<lo)|(df.total>hi)|(df.total<=0)
        w=np.where(diff==0,np.nan,(diff>0) if side=='over' else (diff<0)).astype(float); w[bad.values]=np.nan
        oc=df.get('over_odds' if side=='over' else 'under_odds')
    else:
        m=df.hs+df.spread-df.as_
        w=np.where(m==0,np.nan,(m>0) if side=='home' else (m<0)).astype(float); w[(m.isna()|(df.spread.abs()>60)).values]=np.nan
        oc=None
    od=(oc.astype(float).values if oc is not None else np.full(len(df),-110.0))
    p=np.array([0.0 if np.isnan(x) else profit(x==1, o if (o is not None and not np.isnan(o) and abs(o)>=100) else -110) for x,o in zip(w,od)])
    return w,p
def summarize(w,p):
    m=~np.isnan(w); n=int(m.sum())
    if n==0: return dict(n=0)
    wr=w[m].mean(); z=(wr-0.5)/math.sqrt(0.25/n); pv=math.erfc(abs(z)/math.sqrt(2))
    return dict(n=n,wins=int(w[m].sum()),rate=round(wr,4),roi=round(p[m].mean(),4),z=round(z,3),p=pv)
def bh(ps):
    ps=np.asarray(ps,float); n=len(ps); o=np.argsort(ps); q=np.empty(n); prev=1
    for r,i in list(enumerate(o))[::-1]:
        prev=min(prev, ps[i]*n/(r+1)); q[i]=prev
    return q
def welch(a,b):
    a=np.asarray(a,float); b=np.asarray(b,float); a=a[~np.isnan(a)]; b=b[~np.isnan(b)]
    if len(a)<5 or len(b)<5: return dict(n1=len(a),n2=len(b))
    d=a.mean()-b.mean(); se=math.sqrt(a.var(ddof=1)/len(a)+b.var(ddof=1)/len(b)); z=d/se
    return dict(n1=len(a),n2=len(b),diff=round(d,3),z=round(z,3),p=math.erfc(abs(z)/math.sqrt(2)))
def local_time(utc_str, tz):
    t=pd.Timestamp(utc_str)
    if t.tzinfo is None: t=t.tz_localize('UTC')
    return t.tz_convert(ZoneInfo(tz))
