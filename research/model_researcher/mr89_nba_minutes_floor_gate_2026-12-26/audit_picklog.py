import sqlite3, pandas as pd, numpy as np
c=sqlite3.connect('file:data/master.db?mode=ro',uri=True)
df=pd.read_sql_query("select id,shown_at,page,ticket_key,leg_key,league,event_id,player,market,selection,line,venue,venue_price,venue_implied,fair_prob,model_prob,blended_prob,result,start_utc,model_version,cal_p,paper_only,angle,ranking_source from pick_log where shown_at>='2026-11-15'",c)
for col in ['shown_at','start_utc']:
    df[col+'_pt']=pd.to_datetime(df[col],utc=True,errors='coerce').dt.tz_convert('America/Los_Angeles').dt.date.astype(str)
df['p']=df.cal_p.fillna(df.model_prob)
df.to_parquet('research/model_researcher/mr89_nba_minutes_floor_gate_2026-12-26/picklog_raw.parquet')
print(len(df))
for dcol in ['start_utc_pt','shown_at_pt']:
  for lo,hi,lab in [('2026-12-19','2026-12-25','7d'),('2026-11-26','2026-12-25','30d')]:
    s=df[(df[dcol]>=lo)&(df[dcol]<=hi)]
    g=s[s.result.isin(['win','loss'])&s.p.notna()]
    b=g[(g.p>=0.80)&(g.p<0.85)]
    print(dcol,lab,'rows',len(s),'graded_p',len(g),'band n',len(b),'hit',round((b.result=='win').mean(),4),'meanp',round(b.p.mean(),4))
    b2=g[(g.p>=0.85)&(g.p<0.90)]
    print('   85-90 n',len(b2),'hit',round((b2.result=='win').mean(),4),'meanp',round(b2.p.mean(),4))
