# Step 1b: cadence of Kalshi ladder rows and line_snapshot rows, via PK id windows (read-only)
import sys,json,statistics as st; sys.path.insert(0,'.')
from datetime import datetime
from collections import defaultdict
from _ro import ro
c=ro('/workspace/master-betting/data/snapshots.db')
def ts(s): return datetime.fromisoformat(s).timestamp()
def pct(a,p): a=sorted(a); return a[min(len(a)-1,int(p*len(a)))]
res={}
def run(name,sql,keyf,windows):
    for lo,hi in windows:
        d=defaultdict(set); n=0; sl=defaultdict(int); mn=mx=None
        for row in c.execute(sql,(lo,hi)):
            n+=1; d[keyf(row)].add(row[-2]); sl[row[-1]]+=1
        gaps=[]; nsnap=[]
        for k,v in d.items():
            t=sorted(ts(x) for x in v); nsnap.append(len(t))
            gaps+= [b-a for a,b in zip(t,t[1:]) if b-a>0]
        allt=sorted(ts(x) for v in d.values() for x in v)
        r=dict(rows=n,keys=len(d),first=min(min(v) for v in d.values()),last=max(max(v) for v in d.values()),
          median_snaps_per_key=st.median(nsnap),gap_median_s=st.median(gaps) if gaps else None,gap_p90_s=pct(gaps,.9) if gaps else None,gap_p10_s=pct(gaps,.1) if gaps else None,slots=dict(sl))
        # distinct global fetch times cadence
        gt=sorted(set(allt)); gg=[b-a for a,b in zip(gt,gt[1:])]
        r['global_distinct_fetch_times']=len(gt); r['global_gap_median_s']=st.median(gg) if gg else None; r['global_gap_p90_s']=pct(gg,.9) if gg else None
        res[f'{name}@{lo}']=r; print(name,lo,json.dumps(r),flush=True)
        json.dump(res,open('step1_cadence.json','w'),indent=1)
kw=[(5000000,5030000),(5400000,5430000),(6100000,6130000),(1000000,1030000)]
run('ladder',"select ticker,fetched_at,slot from kalshi_ladder_snapshot where id>=? and id<?",lambda r:r[0],kw)
lw=[(5000000,5060000),(5500000,5560000),(2000000,2060000),(900000,960000)]
run('line',"select source||'|'||event_id||'|'||ifnull(player,'')||'|'||market||'|'||selection||'|'||ifnull(line,''),fetched_at,slot from line_snapshot where id>=? and id<?",lambda r:r[0],lw)
