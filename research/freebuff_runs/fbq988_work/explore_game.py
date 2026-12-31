import pandas as pd, numpy as np, re, unicodedata

ke=pd.read_parquet('research/freebuff_runs/fbq988_work/kalshi_game_events.parquet')
be=pd.read_parquet('research/freebuff_runs/fbq988_work/book_game_events.parquet')
ke['start']=pd.to_datetime(ke.game_start_utc,utc=True,errors='coerce')
be['comm']=pd.to_datetime(be.commence_time,utc=True,errors='coerce')
be=be.groupby('event_id',as_index=False).agg(sport=('sport','first'),comm=('comm','min'),home_team=('home_team','first'),away_team=('away_team','first'))
ke['start_ns']=ke['start'].dt.tz_convert('UTC').dt.tz_localize(None).astype('datetime64[ns]').astype('int64')
be['comm_ns']=be['comm'].dt.tz_convert('UTC').dt.tz_localize(None).astype('datetime64[ns]').astype('int64')
ke['sport_l']=ke.sport.str.lower()
ke['raw']=ke.event_ticker.str.split('-').str[-1]
ke['rest']=ke.raw.str[7:]

def norm(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode()
    return re.sub(r'[^A-Z0-9 ]',' ',s.upper()).strip()

def cns(code,name):
    code=re.sub(r'[^A-Z]','',str(code).upper()); words=[w for w in norm(name).split() if w]
    if not code or not words: return 0
    init=''.join(w[0] for w in words); full=''.join(words)
    if code==init: return 100
    if code in full: return 90
    def subseq(c,s):
        it=iter(s); return all(ch in it for ch in c)
    if subseq(code,init): return 80
    if subseq(code,full): return 65
    if code[0]==init[0]: return 35
    return 0

def best_split(s):
    return [(s[:i],s[i:]) for i in range(2,len(s)-1) if 2<=len(s[:i])<=5 and 2<=len(s[i:])<=5]

rows=[]
for r in ke.itertuples(index=False):
    if pd.isna(r.start_ns): continue
    cand=be[(be.sport==r.sport_l) & ((be.comm_ns-r.start_ns).abs()<=30*60*10**9)]
    if len(cand)==0: continue
    splits=best_split(r.rest)
    scored=[]
    for row in cand.itertuples(index=False):
        for a,b in splits:
            s1=cns(a,row.away_team)+cns(b,row.home_team)
            s2=cns(b,row.away_team)+cns(a,row.home_team)
            if s1>=s2:
                sc,ca,ch=s1,a,b
            else:
                sc,ca,ch=s2,b,a
            scored.append((sc,-abs(row.comm_ns-r.start_ns)/60e9,row.event_id,row.away_team,row.home_team,ca,ch,abs(row.comm_ns-r.start_ns)/60e9))
    if not scored: continue
    # best row per distinct book event
    by_eid={}
    for x in scored:
        if x[2] not in by_eid or x[0]>by_eid[x[2]][0]:
            by_eid[x[2]]=x
    ev=sorted(by_eid.values(),reverse=True)
    best=ev[0]
    second=ev[1][0] if len(ev)>1 else -1
    if best[0]>=130 and best[0]>second:
        rows.append((r.event_ticker,r.sport,r.start,best[2],best[3],best[4],best[5],best[6],best[7],best[0],second))
mt=pd.DataFrame(rows,columns=['event_ticker','sport','start','book_eid','book_away','book_home','code_away','code_home','dt_min','score','second_score'])
print('strict event map',len(mt),'by sport',mt.groupby('sport').size().to_dict(),'unique book eid',mt.book_eid.nunique())
mt.to_parquet('research/freebuff_runs/fbq988_work/kalshi_book_event_map_strict.parquet',index=False)

m=pd.read_parquet('research/freebuff_runs/fbq988_work/real_legs_time.parquet')
g=m[m.market_type.isin(['moneyline','spread','total']) & m.outcome.isin(['hit','miss']) & m.et_date.notna()].copy()
g['ask']=g.side_ask.fillna(g.fill_price)
g=g[g.ask.notna()].copy()
g=g.merge(mt[['event_ticker','book_eid','book_away','book_home','code_away','code_home','start','dt_min']],on='event_ticker',how='left')
print('game legs with ask',len(g),'mapped event',g.book_eid.notna().sum(),'dates',g[g.book_eid.notna()].et_date.dropna().astype(str).nunique())
# parse team code
def team_code(t,mtp):
    seg=str(t).split('-')[-1]
    if mtp=='moneyline': return seg
    if mtp=='spread':
        mre=re.match(r'^([A-Z]+)\d+$',seg)
        return mre.group(1) if mre else None
    return None
g['team_code']=g.apply(lambda r: team_code(r.market_ticker,r.market_type),axis=1)
# map team code to book outcome
def outcome_team(r):
    if pd.isna(r.book_eid): return None
    if r.market_type=='total': return None
    tc=r.team_code
    if tc==r.code_away: return r.book_away
    if tc==r.code_home: return r.book_home
    # try prefix match
    if r.code_away and r.code_home and tc:
        if tc.startswith(r.code_away) or r.code_away.startswith(tc): return r.book_away
        if tc.startswith(r.code_home) or r.code_home.startswith(tc): return r.book_home
    return None
g['book_outcome']=g.apply(outcome_team,axis=1)
print('team mapped',g.book_outcome.notna().sum(),'by market',g.groupby('market_type').apply(lambda d: pd.Series({'n':len(d),'event':d.book_eid.notna().sum(),'team':d.book_outcome.notna().sum()})).to_dict())
g.to_parquet('research/freebuff_runs/fbq988_work/game_legs_mapped_events.parquet',index=False)
print(g[['market_ticker','market_type','side','line','ask','outcome','et_date','book_eid','book_outcome']].head(15).to_string())
