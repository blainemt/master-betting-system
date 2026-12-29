import json, glob, os, re, pandas as pd
rows=[]; files=[]
srcs=[('/workspace/master-betting/data/raw/nba_v2/injuries/*.json','raw')]
for pat,src in srcs:
    for f in sorted(glob.glob(pat)):
        try: d=json.load(open(f))
        except Exception: files.append((os.path.basename(f),None,'bad')); continue
        ts=d.get('timestamp'); files.append((os.path.basename(f),ts,'ok'))
        for t in d.get('injuries',[]):
            for i in t.get('injuries',[]):
                m=re.search(r'/id/(\d+)/', json.dumps(i.get('athlete',{})))
                rows.append(dict(snap_ts=ts, team=t.get('displayName'), player=(i.get('athlete') or {}).get('displayName'),
                                 pid=m.group(1) if m else None, status=i.get('status'), item_date=i.get('date'), src_file=os.path.basename(f)))
R=pd.DataFrame(rows).drop_duplicates(['snap_ts','team','pid','status'])
R.to_parquet('data/nba_injury_snapshots.parquet', index=False)
F=pd.DataFrame(files, columns=['file','ts','ok'])
print(len(R), R.snap_ts.nunique(), R.snap_ts.min(), R.snap_ts.max(), R.pid.isna().sum())
print(F[F.ok=='bad'])
print(sorted(R.snap_ts.unique())[:5])
print(R.team.unique())
