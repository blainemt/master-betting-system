import glob, json, re, unicodedata, pandas as pd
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
rows=[]; seen=set()
for folder in ["data/raw/nba_v2/box","data/raw/nba_box"]:
    for p in sorted(glob.glob(folder+"/*.json")):
        try: d=json.load(open(p))
        except Exception: continue
        gid=str(d.get("id")); raw=d.get("date")
        try:
            dt=pd.to_datetime(raw,utc=True); sd=dt.tz_convert(ET).strftime("%Y-%m-%d")
        except Exception: sd=None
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
                    if (gid,pk) in seen: continue
                    seen.add((gid,pk))
                    rows.append(dict(gid=gid,game_utc=str(raw),slate_date=sd,team=team,player=str(nm),pk=pk,
                        starter=bool(ath.get("starter")),dnp=bool(ath.get("didNotPlay")),min=parse_min(dct.get("MIN",0))))
df=pd.DataFrame(rows)
print(len(df), df.gid.nunique(), df.slate_date.min(), df.slate_date.max())
df.to_parquet("research/model_researcher/mr89_nba_minutes_floor_gate_2026-12-26/nba_box_minutes.parquet",index=False)
