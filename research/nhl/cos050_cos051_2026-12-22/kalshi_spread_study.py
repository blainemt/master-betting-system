import json,glob,collections,datetime as dt,numpy as np,pandas as pd
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles')
def ts(s): return int(dt.datetime.fromisoformat(s.replace('Z','+00:00')).timestamp())
G=json.load(open('games_2026.json'))
for g in G:
    g['ptd']=dt.datetime.fromisoformat(g['startTimeUTC'].replace('Z','+00:00')).astimezone(PT).strftime('%y%b%d').upper()
    g['start']=ts(g['startTimeUTC'])
idx=collections.defaultdict(list)
for g in G: idx[g['ptd']].append(g)
def match(e):
    d,teams=e[:7],e[7:]
    c=[g for g in idx[d] if teams.startswith(g['awayTeam']['abbrev']) or teams.startswith(g['awayTeam']['abbrev'][:2])]
    c=[g for g in c if teams.endswith(g['homeTeam']['abbrev']) or teams.endswith(g['homeTeam']['abbrev'][:2])]
    # prefer exact
    ex=[g for g in c if teams==g['awayTeam']['abbrev']+g['homeTeam']['abbrev']]
    if ex: return ex[0]
    return c[0] if len(c)==1 else None
def quote(ticker,t):
    try: c=json.load(open(f'candles/{ticker}.json')).get('candlesticks',[])
    except Exception: return None
    best=None
    for x in c:
        if x['end_period_ts']<=t:
            yb=(x.get('yes_bid') or {}).get('close_dollars'); ya=(x.get('yes_ask') or {}).get('close_dollars')
            if yb is not None and ya is not None: best=(float(yb),float(ya),x['end_period_ts'])
    return best
sp=json.load(open('all_KXNHLSPREAD.json')); gm={x['ticker']:x for x in json.load(open('all_KXNHLGAME.json'))}
byev=collections.defaultdict(list)
for x in sp: byev[x['event_ticker'].split('-')[1]].append(x)
rows=[];unmatched=[]
for e,ms in byev.items():
    g=match(e)
    if g is None: unmatched.append(e); continue
    A,H=g['awayTeam']['abbrev'],g['homeTeam']['abbrev']
    sa,sh=g['awayTeam'].get('score'),g['homeTeam'].get('score')
    lpt=(g.get('gameOutcome') or {}).get('lastPeriodType')
    # moneyline
    ml={}
    for code in [e[7:]]:
        pass
    gev=[t for t in gm if t.startswith(f'KXNHLGAME-{e}-')]
    for t in gev:
        side=t.split('-')[-1]; q=quote(t,g['start']-60)
        ml[side]=(q, gm[t]['result'])
    sides=list(ml)
    if len(sides)!=2: unmatched.append(e+' noml'); continue
    mids={s:((ml[s][0][0]+ml[s][0][1])/2 if ml[s][0] else None) for s in sides}
    if any(v is None for v in mids.values()): unmatched.append(e+' noquote'); continue
    fav=max(sides,key=lambda s:mids[s]); dog=[s for s in sides if s!=fav][0]
    p_fav=mids[fav]/(mids[fav]+mids[dog])
    # map kalshi side code to home/away by result
    res={s:ml[s][1] for s in sides}
    win_home = sh>sa
    code_home=[s for s in sides if (res[s]=='yes')==win_home]
    if len(code_home)!=1: unmatched.append(e+' tie?'); continue
    code_home=code_home[0]; code_away=[s for s in sides if s!=code_home][0]
    score={code_home:sh, code_away:sa}
    m15={}
    for x in ms:
        if x.get('floor_strike')!=1.5: continue
        code=x['ticker'].split('-')[-1][:-1]
        m15[code]=x
    if fav not in m15 or dog not in m15: unmatched.append(e+' no15'); continue
    qd=quote(m15[dog]['ticker'],g['start']-60); qf=quote(m15[fav]['ticker'],g['start']-60)
    r=dict(event=e,gid=g['id'],date=g['_date'],start_pt=dt.datetime.fromtimestamp(g['start'],PT).strftime('%Y-%m-%d %H:%M'),
      away=A,home=H,score_away=sa,score_home=sh,last_period=lpt,fav=fav,dog=dog,p_fav_ml_mid=round(p_fav,4),
      fav_ml_ask=ml[fav][0][1],dog_ml_ask=ml[dog][0][1],
      fav_margin=score[fav]-score[dog],
      dog_m15_yes_bid=qd[0] if qd else None,dog_m15_yes_ask=qd[1] if qd else None,
      fav_m15_yes_bid=qf[0] if qf else None,fav_m15_yes_ask=qf[1] if qf else None,
      dog_m15_result=m15[dog]['result'],fav_m15_result=m15[fav]['result'],
      dog_m15_vol=float(m15[dog].get('volume_fp') or 0),fav_m15_vol=float(m15[fav].get('volume_fp') or 0),
      spread_open_time=m15[dog]['open_time'])
    rows.append(r)
df=pd.DataFrame(rows)
# synthetic fav +1.5 = NO on dog -1.5: NO ask = 1 - dog YES bid
df['fav_plus15_no_ask']=1-df.dog_m15_yes_bid
df['fav_plus15_no_bid']=1-df.dog_m15_yes_ask
df['fav_plus15_hit']=(df.fav_margin>=-1).astype(int)
df['dog_plus15_via_no_fav_m15_ask']=1-df.fav_m15_yes_bid
df['check_settle']=(df.dog_m15_result=='yes')==(df.fav_margin<=-2)
df.to_csv('kalshi_nhl_spread_2026_study.csv',index=False)
print('events',len(byev),'rows',len(df),'unmatched',unmatched)
print('settlement check dog -1.5 result == fav lost by 2+:',df.check_settle.mean(), (~df.check_settle).sum())
print('OT/SO share', df.last_period.isin(['OT','SO']).mean(), 'margins in OT/SO', df[df.last_period.isin(['OT','SO'])].fav_margin.abs().value_counts().to_dict())
