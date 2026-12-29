"""Generic daily pregame panel freeze (from freeze_nov10.py). Usage: python3 freeze_panel.py YYYY-MM-DD <forecast json>. Read-only, no bets.
model p_yes = P(X >= ceil(line)) from fresh forecast pmf (nba_2026-11-10.fresh_20261110T0755PT.json, pinned).
market = latest pregame Kalshi over/under asks (no-vig) in master.db before freeze time.
recent3 = mean of last 3 same-team positive-minute ESPN boxes (data/raw/nba_v2/box) dated before 2026-11-10 (ET slate) — approximates round_32 history()."""
import json,glob,math,sqlite3,gzip,hashlib,datetime,unicodedata,re
ROOT='/workspace/master-betting'
import sys
DATE=sys.argv[1]; FC=sys.argv[2] if sys.argv[2].startswith('/') else f'{ROOT}/data/predictions/'+sys.argv[2]
CUT=DATE+'T12:00Z'
d=json.load(open(FC));P=d['players']
def norm(s):s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower();return re.sub(r'[^a-z ]','',s).replace(' jr','').replace(' iii','').replace(' ii','').strip()
byname={norm(v['display']):v for v in P.values()}
# box history
hist={}
for f in glob.glob(f'{ROOT}/data/raw/nba_v2/box/*.json'):
    try:b=json.load(open(f))
    except Exception:continue
    dt=b.get('date') or ''
    if not dt or dt>=CUT or b.get('season_type') not in (None,2,'2','regular'): pass
    if not dt or dt>=CUT:continue
    for t in b.get('players',[]):
        ab=t['team']['abbreviation']
        for st in t.get('statistics',[]):
            if 'minutes' not in st.get('keys',[]):continue
            i=st['keys'].index('minutes')
            for a in st.get('athletes',[]):
                s=a.get('stats') or []
                try:m=float(s[i])
                except Exception:continue
                if 0<m<=60:hist.setdefault((a['athlete']['id'],ab),[]).append((dt,m))
now=datetime.datetime.now(datetime.timezone.utc).isoformat()
c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True)
q={}
for eid,mk,sel,line,price,fa,pl in c.execute("select event_id,market,selection,line,price,fetched_at,player from quotes where book='Kalshi' and league='nba' and market like 'PROP:%' and fetched_at>=? and fetched_at<=? and pregame=1",(DATE+'T12',now)):
    k=(eid,mk,pl,line);q.setdefault(k,{});prev=q[k].get(sel)
    if prev is None or fa>prev[1]:q[k][sel]=(price,fa)
rows=[];miss=0
for (eid,mk,pl,line),s in q.items():
    if 'over' not in s or 'under' not in s:continue
    v=byname.get(norm(pl or ''))
    if not v or v['event_id']!=eid:miss+=1;continue
    m=v['markets'].get(mk.replace('PROP:',''))
    if not m or not m.get('pmf'):miss+=1;continue
    n=math.ceil(line);pm=m['pmf'];py=sum(pm[n:]) if n<len(pm) else 0.0
    o,u=s['over'][0],s['under'][0]
    if not(o and u and 0<o<1 and 0<u<1):continue
    h=sorted(hist.get((v['athlete_id'],v['team']),[]))[-3:]
    r3=sum(x[1] for x in h)/3 if len(h)==3 else None
    M=v.get('projected_minutes')
    rows.append(dict(g=eid,player=v['display'],team=v['team'],market=mk,line=line,p=py,m=o/(o+u),over_ask=o,under_ask=u,quote_at=max(s['over'][1],s['under'][1]),
        projected_minutes=M,recent3=r3,gap=(r3-M) if (r3 is not None and M) else None,injury=v.get('injury_status'),vacated_adj=m.get('vacated_adj'),vac_flags=[x for x in m.get('flags',[]) if x.startswith('vacated')]))
out=f'panel_{DATE}_frozen.jsonl.gz'
with gzip.open(out,'wt') as f:
    for r in rows:f.write(json.dumps(r)+'\n')
sha=hashlib.sha256(open(out,'rb').read()).hexdigest()
meta=dict(frozen_at_utc=now,rows=len(rows),games=len({r['g'] for r in rows}),with_gap=sum(r['gap'] is not None for r in rows),
 high_gap3=sum(r['gap'] is not None and abs(r['gap'])>=3 for r in rows),unmatched=miss,sha256=sha,forecast=FC)
json.dump(meta,open(f'panel_{DATE}_frozen.meta.json','w'),indent=1);print(meta)
