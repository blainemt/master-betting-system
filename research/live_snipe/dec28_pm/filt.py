import json,glob,re,collections,unicodedata
B="/workspace/master-betting/"
D=B+"research/live_snipe/dec28_pm/"
I=B+"research/live_snipe/dec28_inj/"
def norm(s): return re.sub(r"[^a-z ]","",unicodedata.normalize("NFKD",s).encode("ascii","ignore").decode().lower()).replace(" jr","").replace(" iii","").strip()
txt=open(I+"inj_slate.txt").read()
inj=set(); flagged_teams=collections.Counter()
for line in txt.splitlines():
    m=re.match(r"\s+([^|]+)\|\s*([^|]+?)\s*\|",line)
    if m:
        st=m.group(1).strip()
        if st!="Active":
            inj.add(norm(m.group(2)))
d=json.load(open(D+"prewarm/placer_compat_pool.json")); L=d["legs"] if isinstance(d,dict) else d
# morning usage
use=collections.Counter()
for f in glob.glob(B+"data/real_bets/2026-12-28_D28_*.json"):
    for l in json.load(open(f)).get("legs",[]): use[(l.get("market_ticker") or l.get("ticker"),l.get("side"))]+=1
BAD_TEAM_GAMES={"26DEC28MINDEN","26DEC28GSWPHX","26DEC28NOPTOR","26DEC28NYGDET"}
keep=[];drops=collections.Counter()
for l in L:
    if l["sport"] not in ("NBA","NFL","NHL"): drops["sport"]+=1;continue
    if l.get("phase")!="pregame": drops["phase"]+=1;continue
    if l["side_ask"]<0.85: drops["lt85"]+=1;continue
    if l["kind"]=="prot_prop":
        if not l.get("protected"): drops["unprot"]+=1;continue
        name=norm(l["title"].split(":")[0])
        if name in inj: drops["injured"]+=1;continue
    else:
        if l["sport"]=="NHL": drops["nhl_team_goalie"]+=1;continue
        if l["game_key"] in BAD_TEAM_GAMES: drops["team_inj_game"]+=1;continue
    u=use[(l["market_ticker"],l["side"])]
    if u>=99 and not ((l.get("best_p") or 0)-l["side_ask"]>=0.05): drops["morning_cap"]+=1;continue
    keep.append(l)
json.dump({"legs":keep},open(D+"pool_f.json","w"))
print("kept",len(keep),dict(drops),"inj names",len(inj))
print(collections.Counter((l["sport"],l["kind"]) for l in keep), collections.Counter(l["game_key"] for l in keep))
import math
print("ask>=.90",sum(1 for l in keep if l["side_ask"]>=0.9),"posted_all",round(math.prod(1/l["side_ask"] for l in keep),1))
