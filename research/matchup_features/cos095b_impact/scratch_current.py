
import os,json,glob,collections,urllib.request
B="/workspace/master-betting"
files={}
for pat in [f"{B}/data/raw/nba_v2/summary/*.json",f"{B}/research/nba_specialist/blowout_mixture/cache/summary/*.json",f"{B}/research/matchup_features/physicality/cache_espn_2026_27/summary_*.json"]:
 for fp in sorted(glob.glob(pat)):
  gid=os.path.basename(fp).replace("summary_","").replace(".json","")
  files.setdefault(gid,fp)
for ds in ["20261225","20261226"]:
 with open(f"{B}/data/raw/nba_v2/scoreboard/{ds[:4]}-{ds[4:6]}-{ds[6:]}.json") as f: d=json.load(f)
 print("scoreboard",ds)
 for e in d["events"]:
  c=e["competitions"][0]
  print(e["id"],e["date"],e["shortName"],e.get("status",{}).get("type",{}).get("name"), "local" if e["id"] in files else "MISSING", "odds",json.dumps(c.get("odds",[]))[:300])

d=json.load(open(f"{B}/data/raw/nba_v2/summary/401909101.json"))
print(d.keys())
t=d["boxscore"]["players"][0]
print(t["team"]["abbreviation"],t["statistics"][0]["names"])
print(json.dumps(t["statistics"][0]["athletes"][0])[:1200])
print(json.dumps(d.get("pickcenter"))[:1500])
print(json.dumps(d["header"]["competitions"][0].get("status")))
print("rosters",sorted(os.listdir(B+"/data/raw/nba_v2/rosters"))[-5:])
