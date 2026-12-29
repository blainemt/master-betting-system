"""Consolidate matchup_2026-10-30 wave audits into one per-sport table (read-only)."""
import json,re
from pathlib import Path
D=Path(__file__).resolve().parents[1]/'research/loop_runs/matchup_2026-10-30'
def rows(f):
    d=json.loads((D/f).read_text()); return d if isinstance(d,list) else next(v for v in d.values() if isinstance(v,list))
def clean(s,n=110):
    s=re.sub(r'\s+',' ',str(s or '')).replace('|','/'); return s[:n]+('…' if len(s)>n else '')
src={'NBA':[('N_AUDIT.json',None)],'NHL':[('O2_AUDIT.json',None)],'NFL':[('P2_AUDIT.json',None)],'CFB':[('Q_AUDIT.json',None)]}
for w in ['C_AUDIT.json','E_AUDIT.json']:
    for sp in src: src[sp].append((w,sp.lower()))
order={'basic':0,'advanced':1,'super-advanced':2}
out=['# Master table-stakes audit — matchup waves 2026-10-30','','Consolidated from N (NBA), O2 (NHL, supersedes O), P2 (NFL, supersedes P), Q (CFB), C (calibration/market structure), E (early clinch). G intensity rows are in G_AUDIT.md. Status vocabulary: present-live / present-research-only / absent / tested-failed / blocked-no-data.','']
summary=[]
for sp,files in src.items():
    rs=[]
    for f,filt in files:
        for r in rows(f):
            if filt and str(r.get('sport','')).lower()!=filt: continue
            st=r.get('O2_status') or r.get('P2_status') or r.get('status')
            tr=r.get('O2_test_result') or r.get('P2_test_result') or r.get('test_result')
            ev=r.get('O2_evidence') or r.get('P2_evidence') or r.get('evidence')
            rs.append((order.get(r.get('level'),3),r.get('input'),r.get('level'),st,ev,tr,f.split('_')[0]))
    rs.sort(key=lambda x:x[0])
    from collections import Counter
    c=Counter(x[3] for x in rs); summary.append((sp,len(rs),c))
    out+=[f'## {sp} ({len(rs)} rows)','', '| Input | Tier | Status | Evidence | Test result | Wave |','|---|---|---|---|---|---|']
    out+=[f'| {clean(i,80)} | {l} | {s} | {clean(e,70)} | {clean(t,140)} | {w} |' for _,i,l,s,e,t,w in rs]
    out.append('')
hdr=['## Counts','','| Sport | Rows | present-live | research-only | tested-failed | absent | blocked-no-data |','|---|---|---|---|---|---|---|']
for sp,n,c in summary: hdr.append(f"| {sp} | {n} | {c['present-live']} | {c['present-research-only']} | {c['tested-failed']} | {c['absent']} | {c['blocked-no-data']} |")
out[4:4]=hdr+['']
(D/'MASTER_AUDIT.md').write_text('\n'.join(out)); print('\n'.join(hdr))
