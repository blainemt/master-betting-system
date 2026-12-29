import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
import csv, json, hashlib, math, re, urllib.request, urllib.parse
from datetime import datetime
from zoneinfo import ZoneInfo
from collections import Counter
import numpy as np
import pyarrow.parquet as pq

ROOT = "/workspace/master-betting/"
K = ROOT + "data/_guardian_paid_feeds/kenpom/2026-12-26/"
CW = ROOT + "research/matchup_features/cos100_paid_feeds/normalized/2026-12-26/crosswalk_teams_2026-12-26.csv"

def readcsv(p):
    with open(p, newline="") as f:
        return list(csv.DictReader(f))

def num(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None

print("Scout #400 exploratory diagnostic; all computed numbers are exploratory.")
print("KenPom snapshot captured 2026-12-26 09:25:38 PT.")
for p in [K+"height27.csv", K+"summary27.csv", CW, ROOT+"data/cbb/games.parquet", ROOT+"data/cbb/closing_lines.parquet"]:
    with open(p, "rb") as f:
        print("sha256", p.replace(ROOT, ""), hashlib.sha256(f.read()).hexdigest())

height = {r["TeamName"]: r for r in readcsv(K+"height27.csv")}
summary = {r["TeamName"]: r for r in readcsv(K+"summary27.csv")}
teams = {}
for r in readcsv(CW):
    if r["source"] != "kenpom" or r["mapping_status"] != "mapped":
        continue
    n = r["vendor_name"]
    h, s = height.get(n), summary.get(n)
    if not h or not s:
        continue
    vals = [num(h["Exp"]), num(h["Continuity"]), num(s["AdjEM"])]
    if any(v is None for v in vals):
        continue
    teams[int(r["canonical_id"])] = dict(name=n, exp=vals[0], cont=vals[1], em=vals[2])

exps = np.array([t["exp"] for t in teams.values()])
sd = float(exps.std(ddof=0))
print(f"KenPom teams: height={len(height)}, summary={len(summary)}, mapped usable={len(teams)}")
print(f"Experience: mean={exps.mean():.3f}, sd={sd:.3f}, min={exps.min():.3f}, max={exps.max():.3f}")
print(f"Team correlations: experience vs continuity={np.corrcoef(exps,[t['cont'] for t in teams.values()])[0,1]:+.3f}; experience vs AdjEM={np.corrcoef(exps,[t['em'] for t in teams.values()])[0,1]:+.3f}")
ordered = sorted(teams.values(), key=lambda t: t["exp"])
print("Least experienced:", "; ".join(f"{t['name']} {t['exp']:.3f}" for t in ordered[:5]))
print("Most experienced:", "; ".join(f"{t['name']} {t['exp']:.3f}" for t in ordered[-5:]))

games = pq.read_table(ROOT+"data/cbb/games.parquet", filters=[("season","=",2027)]).to_pylist()
closes = pq.read_table(ROOT+"data/cbb/closing_lines.parquet", filters=[("season","=",2027)]).to_pylist()
cm = {r["game_id"]: r for r in closes}
rows = []
for g in games:
    if not g["final"] or g["game_day"] >= "2026-12-26":
        continue
    c = cm.get(g["game_id"])
    if not c or num(c["home_spread"]) is None:
        continue
    h, a = teams.get(g["home_id"]), teams.get(g["away_id"])
    if not h or not a or g["home_score"] is None or g["away_score"] is None:
        continue
    margin = float(g["home_score"]) - float(g["away_score"])
    spread = float(c["home_spread"])
    rows.append(dict(
        id=g["game_id"], day=g["game_day"],
        y=margin+spread, spread=spread,
        young=(a["exp"]-h["exp"])/sd,
        em=(h["em"]-a["em"])/10,
        cont=(h["cont"]-a["cont"])/10,
        home=0.0 if g["neutral"] else 1.0,
        conf=1.0 if g["home_conference"] and g["home_conference"]==g["away_conference"] else 0.0,
        h=g["home_id"], a=g["away_id"]
    ))
rows.sort(key=lambda r:(r["day"],r["id"]))
print(f"Matched completed games={len(rows)}; dates={rows[0]['day']} to {rows[-1]['day']}; unique games={len(set(r['id'] for r in rows))}")
print("Outcome: home margin + home closing spread (points). Young: (away Exp - home Exp) / team SD.")

def fit(label, data, cols):
    X=np.array([[1.0]+[r[c] for c in cols] for r in data],float)
    y=np.array([r["y"] for r in data],float)
    n,k=X.shape
    inv=np.linalg.pinv(X.T@X)
    b=inv@X.T@y
    e=y-X@b
    # One row per game, so game-clustered covariance equals HC1.
    cov=inv@(X.T@(X*(e**2)[:,None]))@inv * n/(n-k)
    se=np.sqrt(np.maximum(np.diag(cov),0))
    # Additional two-way clustering by home and away team, as a sensitivity check.
    def cluster(key):
        groups={}
        for i,r in enumerate(data):
            groups.setdefault(key(r),np.zeros(k))
            groups[key(r)] += X[i]*e[i]
        m=sum(np.outer(v,v) for v in groups.values())
        G=len(groups)
        return inv@m@inv * (G/(G-1))*((n-1)/(n-k))
    two=cluster(lambda r:("h",r["h"]))+cluster(lambda r:("a",r["a"]))-inv@(X.T@(X*(e**2)[:,None]))@inv
    print(f"{label}: n={n}")
    for j,c in enumerate(["intercept"]+cols):
        extra=""
        if c=="young" and two[j,j]>0:
            extra=f"; home/away-team two-way clustered SE={math.sqrt(two[j,j]):.3f}"
        print(f"  {c}: coef={b[j]:+.3f}, game-clustered SE={se[j]:.3f}, t={b[j]/se[j]:+.2f}{extra}")
    return b

controls=["young","spread","em","cont","home"]
fit("Unadjusted, all matched games",rows,["young"])
fit("Pregame-close control only, all matched games",rows,["young","spread"])
fit("Pregame-close control only, November", [r for r in rows if r["day"]<"2026-12-01"], ["young","spread"])
fit("Pregame-close control only, December 1-23", [r for r in rows if r["day"]>="2026-12-01"], ["young","spread"])
fit("Controlled, all matched games",rows,controls)
early=[r for r in rows if r["day"]<"2026-12-01"]
late=[r for r in rows if r["day"]>="2026-12-01"]
fit("Controlled, November",early,controls)
fit("Controlled, December 1-23",late,controls)
for r in rows:
    r["dec"]=1.0 if r["day"]>="2026-12-01" else 0.0
    r["young_dec"]=r["young"]*r["dec"]
fit("Controlled interaction with December",rows,controls+["dec","young_dec"])

def group(label,data):
    if not data:
        print(label+": n=0")
        return
    y=np.array([r["y"] for r in data])
    nz=y[y!=0]
    se=y.std(ddof=1)/math.sqrt(len(y)) if len(y)>1 else float("nan")
    print(f"{label}: n={len(y)}, mean ATS residual={y.mean():+.3f}, game-clustered SE={se:.3f}, covers={int((nz>0).sum())}/{len(nz)} ({(nz>0).mean():.3f}), pushes={int((y==0).sum())}")

for label,data in [("all",rows),("November",early),("December 1-23",late)]:
    oriented=[]
    for r in data:
        if abs(r["young"])>=1:
            sign=1 if r["young"]>0 else -1
            oriented.append(dict(y=sign*r["y"]))
    group(f"Younger team when experience gap >= 1 SD, {label}",oriented)

future=[]
for g in games:
    if g["final"] or g["game_day"]<"2026-12-27":
        continue
    h,a=teams.get(g["home_id"]),teams.get(g["away_id"])
    if h and a:
        future.append((g,h,a))
print(f"Scheduled post-Dec-26 games between mapped teams={len(future)}; with experience gap >= 1 SD={sum(abs(a['exp']-h['exp'])/sd>=1 for g,h,a in future)}")

# Public read-only Kalshi GET requests; preserve the exact quotes used.
SNAP = ROOT + "research/web_scout/scout400_kenpom_experience_kalshi_snapshot.json"
events=[]
cursor=""
for page in range(10):
    params={"series_ticker":"KXNCAAMBGAME","status":"open","limit":200,"with_nested_markets":"true"}
    if cursor:
        params["cursor"]=cursor
    url="https://api.elections.kalshi.com/trade-api/v2/events?"+urllib.parse.urlencode(params)
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0","Accept":"application/json"})
    with urllib.request.urlopen(req,timeout=30) as resp:
        payload=json.load(resp)
    for e in payload.get("events",[]):
        events.append({
            "event_ticker":e.get("event_ticker"),"title":e.get("title"),
            "markets":[{k:m.get(k) for k in ["ticker","yes_sub_title","yes_bid_dollars","yes_ask_dollars","status"]} for m in e.get("markets",[])]
        })
    cursor=payload.get("cursor") or ""
    if not cursor:
        break
captured=datetime.now(ZoneInfo("America/Los_Angeles"))
with open(SNAP,"x") as f:
    json.dump({"captured_at_pt":captured.isoformat(),"source":"https://api.elections.kalshi.com/trade-api/v2/events","events":events,"pagination_complete":not cursor},f,indent=2)

def norm(x):
    return re.sub(r"[^a-z0-9]","",str(x or "").lower().replace("&","and"))

aliases={}
for g in games:
    for side in ["home","away"]:
        tid=g[side+"_id"]
        if tid in teams:
            al=aliases.setdefault(tid,set())
            for v in [teams[tid]["name"],g[side+"_name"],g[side+"_display"]]:
                if v:
                    al.add(norm(v))

live=[]
for e in events:
    ms=e["markets"]
    if len(ms)!=2:
        continue
    tick=e["event_ticker"] or ""
    try:
        day=datetime.strptime(tick.split("-")[1][:7],"%y%b%d").strftime("%Y-%m-%d")
    except (IndexError,ValueError):
        continue
    if day<"2026-12-27":
        continue
    matches=[]
    for g,h,a in future:
        if g["game_day"]!=day:
            continue
        hi,ai=g["home_id"],g["away_id"]
        n0,n1=norm(ms[0]["yes_sub_title"]),norm(ms[1]["yes_sub_title"])
        if n0 in aliases[hi] and n1 in aliases[ai]:
            matches.append((g,h,a,ms[0],ms[1]))
        elif n1 in aliases[hi] and n0 in aliases[ai]:
            matches.append((g,h,a,ms[1],ms[0]))
    if len(matches)!=1:
        continue
    g,h,a,hm,am=matches[0]
    if g["start_utc"]<=captured:
        continue
    quotes=[]
    valid=True
    for m in [hm,am]:
        bid,ask=num(m["yes_bid_dollars"]),num(m["yes_ask_dollars"])
        if bid is None or ask is None or not (0<=bid<=ask<=1) or ask-bid>0.100001:
            valid=False
            break
        quotes.append((bid,ask,(bid+ask)/2))
    if not valid:
        continue
    total=quotes[0][2]+quotes[1][2]
    if total<=0:
        continue
    hp=quotes[0][2]/total
    live.append(dict(day=day,id=g["game_id"],h=h,a=a,
                     young=(a["exp"]-h["exp"])/sd,
                     market=100*(hp-0.5),
                     em=(h["em"]-a["em"])/10,
                     cont=(h["cont"]-a["cont"])/10,
                     home=0.0 if g["neutral"] else 1.0,
                     hq=quotes[0],aq=quotes[1]))

print(f"Kalshi KXNCAAMBGAME snapshot: {captured.strftime('%Y-%m-%d %I:%M %p PT')}; open events={len(events)}; pagination complete={not cursor}")
print(f"Matched future Kalshi games with both bid-ask spreads <= 10c={len(live)}")

def fit_live(label,data,cols):
    if len(data)<=len(cols)+2:
        print(label+f": insufficient games n={len(data)}")
        return
    X=np.array([[1.0]+[r[c] for c in cols] for r in data],float)
    y=np.array([r["market"] for r in data],float)
    n,k=X.shape
    inv=np.linalg.pinv(X.T@X)
    b=inv@X.T@y
    e=y-X@b
    cov=inv@(X.T@(X*(e**2)[:,None]))@inv*n/(n-k)
    print(f"{label}: n={n}")
    for j,c in enumerate(["intercept"]+cols):
        print(f"  {c}: coef={b[j]:+.3f}, game-clustered SE={math.sqrt(max(cov[j,j],0)):.3f}")

print("Live outcome: normalized Kalshi home win probability minus 50, in percentage points.")
fit_live("Live Kalshi home probability vs experience, controlling for AdjEM, continuity and home",live,["young","em","cont","home"])

band=[]
for r in live:
    if r["young"]==0:
        continue
    yh=r["young"]>0
    q=r["hq"] if yh else r["aq"]
    oq=r["aq"] if yh else r["hq"]
    p=q[2]/(q[2]+oq[2])
    if abs(r["young"])>=1 and 0.35<=p<=0.65:
        band.append((r,yh,p,q))
print(f"Live games with experience gap >= 1 SD and younger team at 35-65c={len(band)}")
for r,yh,p,q in sorted(band,key=lambda z:(z[0]["day"],z[0]["id"]))[:10]:
    ytm=r["h"] if yh else r["a"]
    otm=r["a"] if yh else r["h"]
    print(f"  {r['day']} {ytm['name']} (Exp {ytm['exp']:.3f}, AdjEM {ytm['em']:+.2f}) vs {otm['name']} (Exp {otm['exp']:.3f}, AdjEM {otm['em']:+.2f}): younger Kalshi bid={100*q[0]:.1f}c ask={100*q[1]:.1f}c normalized mid={100*p:.1f}c")

big=[r for r in live if abs(r["young"])>=1]
if big:
    ps=[]
    for r in big:
        hp=r["market"]/100+0.5
        ps.append(hp if r["young"]>0 else 1-hp)
    print(f"Live games with experience gap >= 1 SD: n={len(big)}; younger team mean normalized Kalshi win probability={100*np.mean(ps):.1f}%; younger team favored={sum(p>0.5 for p in ps)}")
