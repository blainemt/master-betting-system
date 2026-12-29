"""Retrospective CBB moneyline check, Nov 5-9 2026 PT: refreshed-sandbox model p_home_win vs Kalshi
pregame mid (last hourly candle closing >=30 min before tip). GET-only public API. Pre-stated success:
model log loss < market log loss on per-game home-team contracts, with game bootstrap CI excluding 0."""
import json, sys, math, time, urllib.request
import numpy as np, pandas as pd
SB='/workspace/grok_sandboxes/cbb_20261110'; sys.path[:0]=[SB+'/research/cbb',SB]
from score_kalshi import resolve_game, team_direction
API='https://api.elections.kalshi.com/trade-api/v2'
def get(p):
    for i in range(4):
        try: return json.load(urllib.request.urlopen(API+p,timeout=30))
        except Exception as e: time.sleep(2*(i+1)); err=e
    raise err
cp=pd.read_parquet(SB+'/data/cbb/current_predictions.parquet')
evs=[];cur=''
while True:
    d=get(f'/events?series_ticker=KXNCAAMBGAME&status=settled&limit=200&with_nested_markets=true'+(f'&cursor={cur}' if cur else ''))
    evs+=d['events'];cur=d.get('cursor')
    if not cur or not d['events'] or min(e['event_ticker'].split('-')[1][:7] for e in d['events'])<'26NOV05': break
evs=[e for e in evs if '26NOV05'<=e['event_ticker'].split('-')[1][:7]<='26NOV09']
rows=[];skip={}
for e in evs:
    ms=e['markets']
    try: g=resolve_game(e['event_ticker'],ms,cp)
    except Exception as x: skip['match']=skip.get('match',0)+1; continue
    if not g.final or pd.isna(g.home_score): skip['nofinal']=skip.get('nofinal',0)+1; continue
    def dirn(t):
        try: return team_direction(t,g)
        except ValueError: return 0
    ds=[dirn(m['yes_sub_title']) for m in ms]
    m=None
    if len(ms)==2 and sorted(ds) in ([-1,1],[0,1]): m=ms[ds.index(1)]
    elif len(ms)==2 and sorted(ds)==[-1,0]: m=ms[ds.index(0)]
    if m is None or m.get('result') not in('yes','no'): skip['nomkt']=skip.get('nomkt',0)+1; continue
    st=int(pd.Timestamp(g.start_utc).timestamp()); cut=st-1800
    c=get(f"/series/KXNCAAMBGAME/markets/{m['ticker']}/candlesticks?start_ts={st-6*3600}&end_ts={cut}&period_interval=60").get('candlesticks',[])
    c=[k for k in c if k['end_period_ts']<=cut and k.get('yes_bid',{}).get('close_dollars') is not None and k.get('yes_ask',{}).get('close_dollars') is not None]
    if not c: skip['nocandle']=skip.get('nocandle',0)+1; continue
    k=c[-1]; b,a=float(k['yes_bid']['close_dollars'])*100,float(k['yes_ask']['close_dollars'])*100
    if a-b>10 or a<=0: skip['wide']=skip.get('wide',0)+1; continue
    y=1 if m['result']=='yes' else 0
    rows.append(dict(event=e['event_ticker'],game_id=int(g.game_id),day=g.game_day,model=float(g.p_home_win),mkt=(a+b)/200,spread=(a-b)/100,y=y,
        home_win_actual=int(g.home_score>g.away_score),candle_end=k['end_period_ts'],start=st))
print('skips',skip,'rows',len(rows));df=pd.DataFrame(rows); assert (df.y==df.home_win_actual).all()
ll=lambda p,y:-(y*np.log(np.clip(p,1e-4,1-1e-4))+(1-y)*np.log(np.clip(1-p,1e-4,1-1e-4)))
df['ll_model']=ll(df.model,df.y);df['ll_mkt']=ll(df.mkt,df.y);df['ll_blend']=ll(.5*df.model+.5*df.mkt,df.y)
d=(df.ll_model-df.ll_mkt).values;rng=np.random.default_rng(7);bs=[rng.choice(d,len(d)).mean() for _ in range(5000)]
out=dict(n=len(df),skips=skip,events_considered=len(evs),ll_model=df.ll_model.mean(),ll_mkt=df.ll_mkt.mean(),ll_blend=df.ll_blend.mean(),
  brier_model=((df.model-df.y)**2).mean(),brier_mkt=((df.mkt-df.y)**2).mean(),diff_model_minus_mkt=d.mean(),ci95=[float(np.percentile(bs,2.5)),float(np.percentile(bs,97.5))],
  mean_abs_gap=float((df.model-df.mkt).abs().mean()),by_day=df.groupby('day')[['ll_model','ll_mkt']].mean().round(4).to_dict('index'))
out['success']=bool(out['ci95'][1]<0)
df.to_csv('rows.csv',index=False);json.dump(out,open('result.json','w'),indent=1,default=float);print(json.dumps(out,indent=1,default=float))
