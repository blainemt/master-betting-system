import glob, json, re, unicodedata, pandas as pd, numpy as np
from zoneinfo import ZoneInfo
ET=ZoneInfo("America/New_York")
def norm_name(s):
    s=unicodedata.normalize("NFKD",str(s)).encode("ascii","ignore").decode().lower()
    s=re.sub(r"[^a-z ]"," ",s); s=re.sub(r"\b(jr|sr|ii|iii|iv|v)\b"," ",s)
    return " ".join([t for t in s.split() if t])
def parse_min(x):
    try:
        s=str(x)
        if ":" in s:
            mm,ss=s.split(":")[:2]; return float(mm)+float(ss)/60.0
        return float(s)
    except: return 0.0
def parse_num(x):
    try: return float(str(x).split("-")[0])
    except: return 0.0
rows=[]
seen=set()
for folder in ["data/raw/nba_v2/box","data/raw/nba_box"]:
    for p in sorted(glob.glob(folder+"/*.json")):
        try: d=json.load(open(p))
        except: continue
        gid=str(d.get("id"))
        raw=d.get("date")
        try:
            dt=pd.to_datetime(raw,utc=True); sd=dt.tz_convert(ET).strftime("%Y-%m-%d")
        except: sd=None
        for tm in d.get("players",[]) or []:
            team=str((tm.get("team") or {}).get("abbreviation") or "")
            for st in tm.get("statistics",[]) or []:
                names=st.get("names",[]) or []
                for ath in st.get("athletes",[]) or []:
                    a=ath.get("athlete",{}) or {}
                    nm=a.get("displayName") or a.get("shortName")
                    if not nm: continue
                    dct=dict(zip(names,ath.get("stats") or []))
                    pk=norm_name(nm)
                    key=(gid,pk)
                    if key in seen: continue
                    seen.add(key)
                    rows.append(dict(gid=gid, game_utc=str(raw), slate_date=sd, team=team, player=str(nm), pk=pk,
                        pid=str(a.get("id") or ""), min=parse_min(dct.get("MIN",0)),
                        pts=parse_num(dct.get("PTS",0)), reb=parse_num(dct.get("REB",0)),
                        ast=parse_num(dct.get("AST",0)), tpm=parse_num(dct.get("3PT",0)),
                        stl=parse_num(dct.get("STL",0)), blk=parse_num(dct.get("BLK",0))))
df=pd.DataFrame(rows)
print("rows",len(df),"gids",df.gid.nunique(),"dates",df.slate_date.nunique(),df.slate_date.min(),df.slate_date.max())
print(df.groupby("slate_date").size().tail(10).to_string())
print("Dec25 games:", df[df.slate_date=="2026-12-25"].gid.nunique(), df[df.slate_date=="2026-12-25"].team.unique()[:10])
df.to_parquet("research/freebuff_runs/fbq704_work_v2/nba_box_2026.parquet",index=False)
print("saved")
