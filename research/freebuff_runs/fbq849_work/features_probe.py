import pandas as pd, numpy as np, re
ROOT='/workspace/master-betting'
WORK=ROOT+'/research/freebuff_runs/fbq849_work'
legs=pd.read_parquet(WORK+'/legs_parsed.parquet')
PROP={'KXNBAPTS','KXNBAREB','KXNBA3PT','KXNBAAST','KXNBAPRA','KXNBASTL','KXNBABLK','KXNBASTOCK','KXNBA2DPROT','KXNBAPTSPROT','KXNBAREBPROT','KXNBA3PTPROT','KXNBAASTPROT','KXNBAPRAPROT','KXNHLPTS','KXNHLGOAL','KXNHLAST','KXNFLPASSYDS','KXNFLRECYDS','KXNFLRSHYDS','KXNFLREC','KXNFLTD','KXNFLPASSCOMP','KXNFLPASSINT','KXNFLPASSTDS','KXNFLRRYDS','KXNFLPASSYDSPROT','KXNFLRECYDSPROT','KXNFLRSHYDSPROT','KXNFLRECPROT','KXNFLTDPROT','KXNFLPASSTDSPROT'}

def build_player_feats(box_path):
    b=pd.read_parquet(box_path).copy()
    b['jersey']=b.jersey.astype(str)
    b['date']=pd.to_datetime(b['date']).dt.date.astype(str)
    b['minutes']=pd.to_numeric(b['minutes'],errors='coerce').fillna(0.0)
    if 'dnp' in b.columns: b['dnp']=b['dnp'].fillna(False).astype(bool)
    b['starter']=b['starter'].astype(float) if 'starter' in b.columns else 0.0
    b=b.sort_values(['team','jersey','date']).reset_index(drop=True)
    g=b.groupby(['team','jersey'],sort=False)
    b['min_last3']=g['minutes'].transform(lambda s: s.shift(1).rolling(3,min_periods=2).mean())
    b['min_prev']=g['minutes'].transform(lambda s: s.shift(3).rolling(10,min_periods=1).mean())
    b['min_trend']=b['min_last3']-b['min_prev']
    b['min_std5']=g['minutes'].transform(lambda s: s.shift(1).rolling(5,min_periods=2).std())
    b['start_rate5']=g['starter'].transform(lambda s: s.shift(1).rolling(5,min_periods=1).mean())
    b['last']=b.player.astype(str).str.split().str[-1].str.upper().str.replace('.','',regex=False).str.replace("'",'',regex=False)
    return b

for box,sport in [('nba_box_player_games.parquet','NBA'),('nhl_box_player_games.parquet','NHL')]:
    bf=build_player_feats(ROOT+'/research/runpod_gpu/batch19_build/data/'+box)
    teams=sorted(bf.team.astype(str).unique(), key=len, reverse=True)
    sub=legs[(legs.sport==sport)&legs.series.isin(PROP)].copy()
    def split_tok(t):
        for tm in teams:
            if str(t).startswith(tm):
                rest=str(t)[len(tm):]
                m=re.match(r"^([A-Za-z\.\'-]*?)(\d+)$", rest)
                if m: return tm, m.group(1), m.group(2)
        return None,None,None
    parsed=sub.entity.map(split_tok)
    sub['tm']=[x[0] for x in parsed]; sub['nm']=[x[1] for x in parsed]; sub['num']=[x[2] for x in parsed]
    sub=sub[sub.tm.notna()].copy()
    key=bf.groupby(['team','jersey']).agg(player=('player','first'), last=('last','first')).reset_index()
    sub=sub.merge(key, left_on=['tm','num'], right_on=['team','jersey'], how='left')
    nm2=sub.nm.astype(str).str.upper().str.replace('.','',regex=False).str.replace("'",'',regex=False)
    ok=pd.Series(False,index=sub.index)
    for i,(nmm,ll) in enumerate(zip(nm2.values, sub.last.values)):
        if pd.isna(ll): continue
        ll=str(ll).upper().replace('.','').replace("'",'')
        n2=str(nmm).upper().replace('.','').replace("'",'')
        if ll and (n2.endswith(ll) or ll in n2 or n2 in ll): ok.iat[i]=True
    print(sport, 'prop legs', len(sub), 'team+jersey match', int(sub.player.notna().sum()), 'lastname ok', int(ok.sum()), 'unique matched', sub.loc[ok,['tm','num']].drop_duplicates().shape[0], 'of', sub[['tm','num']].drop_duplicates().shape[0])
    m=sub.merge(bf[['team','jersey','date','min_last3','min_prev','min_trend','min_std5','start_rate5','minutes']], left_on=['tm','num','game_date'], right_on=['team','jersey','date'], how='left')
    print('  leg-date matched box rows', int(m.date.notna().sum()), 'min_trend nonnull', int(m.min_trend.notna().sum()), 'start_rate5 nonnull', int(m.start_rate5.notna().sum()))
    print('  min_trend describe', m.min_trend.describe().round(2).to_dict())
    td=bf[['team','date']].drop_duplicates().sort_values(['team','date'])
    td['prev_date']=td.groupby('team')['date'].shift(1)
    td['rest_days']=(pd.to_datetime(td.date)-pd.to_datetime(td.prev_date)).dt.days
    td['b2b']=(td.rest_days<=1).astype(float)
    m2=sub.merge(td, left_on=['tm','game_date'], right_on=['team','date'], how='left')
    print('  rest matched', int(m2.rest_days.notna().sum()), 'b2b mean', round(m2.b2b.mean(),3), 'rest days mean', round(m2.rest_days.mean(),2))
