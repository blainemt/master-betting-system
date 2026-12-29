"""Load /tmp/nfl_graded.pkl (from extract_nfl_graded.py), keep first pre-kickoff forecast per (venue, leg_key), add fields."""
import pandas as pd, numpy as np
def load():
    df=pd.read_pickle('/tmp/nfl_graded.pkl')
    df['start']=pd.to_datetime(df.start_utc,utc=True,errors='coerce',format='mixed')
    df['shown']=pd.to_datetime(df.shown_at,utc=True,errors='coerce',format='mixed')
    df=df[df.shown<df.start]
    df=df.sort_values(['shown','id']).drop_duplicates(['venue','leg_key'],keep='first').copy()
    df['pt']=df.start.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
    df['y']=(df.result=='win').astype(int)
    df['mtype']=df.market.str.replace('PROP:player_','',regex=False)
    # NFL week bucket: Thu-Mon window -> label by the Sunday of that week
    d=pd.to_datetime(df.pt)
    df['week']=(d+pd.to_timedelta((6-d.dt.weekday)%7,unit='D')).where(d.dt.weekday!=0, d-pd.Timedelta(days=1)).dt.strftime('%Y-%m-%d')
    df['mkt_p']=np.where(df.venue=='Dabble',df.market_nv,df.venue_implied)
    return df
