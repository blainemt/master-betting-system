#!/usr/bin/env python3
"""Offline NBA steals/blocks shadow model. No live writes, no orders."""
import os
os.environ.setdefault("OMP_NUM_THREADS","2")
os.environ.setdefault("OPENBLAS_NUM_THREADS","2")
import json, math, re, unicodedata, urllib.request, datetime as dt
from pathlib import Path
from collections import defaultdict, deque
from zoneinfo import ZoneInfo
import numpy as np
import duckdb
from scipy.stats import poisson

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
DATE="2026-12-30"
STATS={"steals":"KXNBASTLPROT","blocks":"KXNBABLKPROT","stocks":"KXNBASTOCKPROT"}
K=np.arange(16)

def norm(s):
    s=unicodedata.normalize("NFKD",str(s)).encode("ascii","ignore").decode().lower()
    s=re.sub(r"[^a-z0-9 ]","",s.replace("-"," "))
    return " ".join(w for w in s.split() if w not in ("jr","sr","ii","iii","iv"))

def get(url):
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(req,timeout=30) as r:
        return json.load(r)

def fetch_markets(series):
    from urllib.parse import urlencode
    out=[]; cursor=""
    while True:
        q={"series_ticker":series,"status":"open","limit":1000}
        if cursor:q["cursor"]=cursor
        d=get("https://api.elections.kalshi.com/trade-api/v2/markets?"+urlencode(q))
        out += [m for m in d.get("markets",[]) if "-26DEC30" in m["ticker"]]
        cursor=d.get("cursor")
        if not cursor:return out

c=duckdb.connect()
c.execute("SET threads=2")
df=c.sql(f"""SELECT game_id, season, game_date, athlete_id, athlete_display_name,
team_abbreviation, opponent_team_abbreviation, minutes, steals, blocks
FROM read_parquet('{ROOT}/data/lake/sport=nba/table=player_box/**/*.parquet')
WHERE season >= 2025 AND season_type=2 AND is_holdout=0 AND game_date < DATE '{DATE}'
AND minutes > 0 AND steals IS NOT NULL AND blocks IS NOT NULL
ORDER BY game_date, game_id, athlete_id""").df()
df=df.drop_duplicates(["game_id","athlete_id"])
df["stocks"]=df.steals+df.blocks
hist=defaultdict(lambda:deque(maxlen=60))
opp=defaultdict(lambda:deque(maxlen=20))
total=defaultdict(float)

def forecast(pid, opponent):
    h=list(hist[pid])
    if len(h)<10:return None
    a=np.asarray(h,dtype=float)
    mins=a[:,0]
    out={}
    for j,s in enumerate(STATS,1):
        vals=a[:,j]
        league=total[s]/total["minutes"] if total["minutes"] else .02
        # Recent games receive more weight; rates shrink toward league average.
        w=np.power(.97,np.arange(len(a)-1,-1,-1))
        rate=(float(np.sum(w*vals))+150*league)/(float(np.sum(w*mins))+150)
        o=list(opp[opponent])
        factor=1.
        if o and league>0:
            oa=np.asarray(o)
            orate=(oa[:,j].sum()+480*league)/(oa[:,0].sum()+480)
            factor=float(np.clip(orate/league,.85,1.15))
        pmfs=poisson.pmf(K[None,:],(mins[-10:,None]*rate*factor))
        pmf=pmfs.mean(axis=0)
        pmf=pmf/pmf.sum()
        base=(np.bincount(np.minimum(vals[-20:].astype(int),15),minlength=16)+.1)
        base=base/base.sum()
        out[s]=(pmf,base,float(mins[-10:].mean()*rate*factor))
    return out

# Evaluate each date before updating with that date's results.
records={s:{"date":[],"pmf":[],"base":[],"y":[],"minutes":[]} for s in STATS}
for day,g in df.groupby("game_date",sort=True):
    ds=str(day.date())
    teams=defaultdict(lambda:np.zeros(4))
    rows=list(g.itertuples(index=False))
    for r in rows:
        if ds>="2026-01-01":
            f=forecast(int(r.athlete_id),r.opponent_team_abbreviation)
            if f:
                for s,(pmf,base,_) in f.items():
                    q=records[s]
                    q["date"].append(ds);q["pmf"].append(pmf);q["base"].append(base)
                    q["y"].append(int(getattr(r,s)));q["minutes"].append(float(r.minutes))
        v=np.array([r.minutes,r.steals,r.blocks,r.stocks],dtype=float)
        hist[int(r.athlete_id)].append(v.tolist())
        teams[r.opponent_team_abbreviation]+=v
        for j,s in enumerate(["minutes",*STATS]):total[s]+=float(v[j])
    for team,v in teams.items():opp[team].append(v.tolist())

def wilson(k,n):
    if not n:return [None,None]
    z=1.96;p=k/n;den=1+z*z/n
    mid=(p+z*z/(2*n))/den
    half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [round(mid-half,4),round(mid+half,4)]

results={}
weights={}
for s in STATS:
    q=records[s]
    dates=np.array(q["date"]); P=np.array(q["pmf"]); B=np.array(q["base"]); Y=np.array(q["y"])
    val=(dates>="2026-01-01")&(dates<="2026-04-12")
    test=dates>="2026-10-20"
    thresholds=[1,2,3] if s!="stocks" else [1,2,3,4,5]
    def surv(A):return np.stack([A[:,k:].sum(axis=1) for k in thresholds],axis=1)
    ps,bs=surv(P),surv(B)
    ys=np.stack([Y>=k for k in thresholds],axis=1).astype(float)
    # Blend weight fixed using only previous season's validation window.
    best=min([0,.25,.5,.75,1],key=lambda w:float(np.mean((w*ps[val]+(1-w)*bs[val]-ys[val])**2)))
    weights[s]=best
    blended=best*P+(1-best)*B
    fs=surv(blended)[test]; yy=ys[test]
    # Approximate 50/50 line: choose the threshold whose forecast is closest to .5 for each player-game.
    idx=np.argmin(np.abs(fs-.5),axis=1)
    rows=np.arange(len(fs))
    mp=fs[rows,idx]; my=yy[rows,idx]
    close=np.abs(mp-.5)<=.10
    correct=((mp>=.5)==(my>=.5))
    alt=[]
    for side in ["yes","no"]:
        prob=fs if side=="yes" else 1-fs
        actual=yy if side=="yes" else 1-yy
        same=(mp>=.5) if side=="yes" else (mp<.5)
        mask=(prob>=.85)&(prob<=.97)&same[:,None]
        n=int(mask.sum()); k=int(actual[mask].sum())
        alt.append(dict(side=side,n=n,mean_predicted=round(float(prob[mask].mean()),4) if n else None,
                        hit_rate=round(k/n,4) if n else None,wilson95=wilson(k,n)))
    results[s]=dict(
        validation_player_games=int(val.sum()),test_player_games=int(test.sum()),
        test_start=str(min(dates[test])),test_end=str(max(dates[test])),weight_on_rate_model=best,
        brier_baseline=round(float(np.mean((bs[test]-yy)**2)),5),
        brier_rate_model=round(float(np.mean((ps[test]-yy)**2)),5),
        brier_blend=round(float(np.mean((fs-yy)**2)),5),
        near_even=dict(n=int(close.sum()),accuracy=round(float(correct[close].mean()),4) if close.any() else None),
        high_probability_alts=alt,
        thresholds={str(k):dict(predicted=round(float(fs[:,i].mean()),4),actual=round(float(yy[:,i].mean()),4)) for i,k in enumerate(thresholds)}
    )

# Fresh current injury data, kept only in this research output.
now=dt.datetime.now(dt.timezone.utc)
inj_error=None
current_inj={}
try:
    inj=get("https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries")
    for t in inj["injuries"]:
        for item in t.get("injuries",[]):
            current_inj[norm(item.get("athlete",{}).get("displayName",""))]=item.get("status","Unknown")
except Exception as e:
    inj_error=repr(e)

base=json.loads((ROOT/f"data/predictions/nba_{DATE}.json").read_text())
players=defaultdict(list)
for p in base["players"].values():players[norm(p["display"])].append(p)

sb=json.loads((ROOT/f"data/raw/nba_v2/scoreboard/{DATE}.json").read_text())
opponents={}
for e in sb.get("events",[]):
    cs=e["competitions"][0]["competitors"]
    if len(cs)==2:
        a,b=[x["team"]["abbreviation"] for x in cs]
        opponents[str(e["id"])]={a:b,b:a}

allf={}
for ps_ in players.values():
 for p in ps_:
    pid=int(p["athlete_id"])
    opponent=opponents.get(str(p["event_id"]),{}).get(p["team"])
    if opponent is None:continue
    f=forecast(pid,opponent)
    if not f:continue
    statuses=[str(p.get("injury_status") or ""),current_inj.get(norm(p["display"]),"")]
    allf[str(pid)]=dict(player=p["display"],team=p["team"],opponent=opponent,game_tip_utc=p["game_tip_utc"],
        injury_statuses=statuses,markets={s:dict(mean=f[s][2],pmf=(weights[s]*f[s][0]+(1-weights[s])*f[s][1]).tolist()) for s in STATS})

priced=[]; unmatched=[]; counts={}
for s,series in STATS.items():
    ms=fetch_markets(series); counts[series]=len(ms)
    for m in ms:
        label=m.get("yes_sub_title") or m.get("no_sub_title") or ""
        mm=re.match(r"(.+):\s*(\d+)\+",label)
        if not mm or m.get("floor_strike") is None:
            unmatched.append(dict(ticker=m["ticker"],reason="unparsed market"));continue
        name=norm(mm.group(1)); k=int(mm.group(2))
        if abs(float(m["floor_strike"])-(k-.5))>1e-6:
            unmatched.append(dict(ticker=m["ticker"],reason="threshold mismatch"));continue
        candidates=players.get(name,[])
        parts=m["ticker"].split("-")
        aliases={"UTAH":"UTA","WSH":"WAS","NO":"NOP","NY":"NYK","GS":"GSW","SA":"SAS"}
        candidates=[p for p in candidates if len(parts)>2 and parts[2].startswith(aliases.get(p["team"],p["team"]))]
        if len(candidates)!=1 or str(candidates[0]["athlete_id"]) not in allf:
            unmatched.append(dict(ticker=m["ticker"],reason="player unmatched or insufficient history"));continue
        p=candidates[0]; f=allf[str(p["athlete_id"])]
        yes=float(sum(f["markets"][s]["pmf"][k:]))
        priced.append(dict(ticker=m["ticker"],series=series,stat=s,player=p["display"],team=p["team"],
            game_tip_utc=p["game_tip_utc"],threshold=k,model_yes=round(yes,6),
            yes_ask=float(m.get("yes_ask_dollars") or 0),no_ask=float(m.get("no_ask_dollars") or 0),
            yes_bid=float(m.get("yes_bid_dollars") or 0),no_bid=float(m.get("no_bid_dollars") or 0),
            injury_statuses=f["injury_statuses"]))

groups=defaultdict(list)
for r in priced:groups[(r["player"],r["stat"])].append(r)
candidates=[]
for key,rs in groups.items():
    quoted=[r for r in rs if 0<=r["yes_bid"]<=r["yes_ask"]<=1 and (r["yes_ask"]>0 or r["yes_bid"]>0)]
    if not quoted:continue
    main=min(quoted,key=lambda r:(abs((r["yes_ask"]+r["yes_bid"])/2-.5),r["threshold"]))
    if abs((main["yes_ask"]+main["yes_bid"])/2-.5)>.25 or main["model_yes"]==.5:continue
    side="yes" if main["model_yes"]>.5 else "no"
    chosen=[]
    for r in rs:
        if side=="yes" and r["threshold"]>=main["threshold"]:continue
        if side=="no" and r["threshold"]<=main["threshold"]:continue
        prob=r["model_yes"] if side=="yes" else 1-r["model_yes"]
        ask=r["yes_ask"] if side=="yes" else r["no_ask"]
        bid=r["yes_bid"] if side=="yes" else r["no_bid"]
        fee=math.ceil(.07*ask*(1-ask)*100-1e-10)/100 if 0<ask<1 else 0
        statuses=" ".join(r["injury_statuses"]).lower()
        bad=bool(re.search(r"\b(out|doubtful|questionable|day.to.day|gtd|dtd)\b",statuses))
        minutes=float(players[norm(r["player"])][0].get("projected_minutes") or 0)
        tip=dt.datetime.fromisoformat(r["game_tip_utc"].replace("Z","+00:00"))
        if (not inj_error and not bad and minutes>=25 and tip>dt.datetime.now(dt.timezone.utc)
            and prob>=.85 and .85<=ask<=.95 and prob>=ask+fee):
            chosen.append(dict(ticker=r["ticker"],player=r["player"],team=r["team"],stat=r["stat"],
                threshold=r["threshold"],side=side,model_p=round(prob,4),ask=ask,bid=bid,
                fee_one_contract=fee,edge=round(prob-ask-fee,4),main_threshold=main["threshold"],
                main_model_yes=main["model_yes"],projected_minutes=round(minutes,1)))
    if chosen:candidates.append(max(chosen,key=lambda x:x["edge"]))
candidates.sort(key=lambda x:-x["edge"])

meta=dict(generated_pt=dt.datetime.now(ZoneInfo("America/Los_Angeles")).isoformat(),shadow_only=True,
    history_start=str(df.game_date.min().date()),history_end=str(df.game_date.max().date()),
    history_rows=len(df),holdout_excluded=True,conditional_on_playing=True,injury_error=inj_error)
(OUT/"evaluation.json").write_text(json.dumps(dict(meta=meta,results=results),indent=2))
(OUT/"forecast_2026-12-30.json").write_text(json.dumps(dict(meta=meta,players=allf),indent=2))
(OUT/"markets_2026-12-30.json").write_text(json.dumps(dict(meta=meta,market_counts=counts,priced=priced,unmatched=unmatched,screening_candidates=candidates),indent=2))
print(json.dumps(dict(meta=meta,results=results,forecast_players=len(allf),market_counts=counts,priced=len(priced),
    unmatched=unmatched,candidates=candidates),indent=2))
