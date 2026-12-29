#!/usr/bin/env python3
"""Restricted F6 structural coverage and conservative timing proxy; no texts or outcomes."""
import csv, json, sqlite3
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote
P=Path(__file__).resolve().parent
DB=P.parents[3]/'firecrawl_sources/fc_signals.db'
con=sqlite3.connect('file:'+quote(str(DB))+'?mode=ro',uri=True,timeout=30)
con.execute('PRAGMA query_only=ON'); con.execute('BEGIN')
where="""s.sport='nba' AND ((s.game_date_pt BETWEEN '2026-10-21' AND '2026-11-15') OR (s.game_date_pt BETWEEN '2026-11-16' AND '2026-11-23'))"""
def split(d): return 'discovery' if d<='2026-11-15' else 'validation'
def ts(s):
    try:
        x=datetime.fromisoformat(s.replace('Z','+00:00'))
        return x.astimezone(timezone.utc) if x.tzinfo and x.utcoffset() is not None else None
    except (ValueError,AttributeError,TypeError,OverflowError): return None
def classify(raw):
    try: obj=json.loads(raw)
    except (ValueError,TypeError): return 'invalid_json'
    if not isinstance(obj,dict): return 'non_object_root'
    if 'injury_or_rotation_notes' not in obj: return 'field_absent'
    v=obj['injury_or_rotation_notes']
    if v is None: return 'null'
    if isinstance(v,str): return 'nonempty_string' if v.strip() else 'empty_string'
    if isinstance(v,(list,dict)): return 'nonempty_container' if v else 'empty_container'
    return 'other_scalar'
counts=defaultdict(Counter); daily=defaultdict(Counter); games=defaultdict(set); docs=defaultdict(set); note_games=defaultdict(set); note_docs=defaultdict(set)
scheduled=dict(con.execute("SELECT game_date_pt,count(*) FROM schedule s WHERE "+where+" GROUP BY game_date_pt"))
q="""SELECT s.game_date_pt,p.game_key,p.doc_id,p.raw,p.published_before_tip,p.publish_time,p.scrape_time,p.tip_time,d.doc_id,d.sport,d.publish_time,d.scrape_time,d.publish_time_quality FROM schedule s JOIN picks p ON p.game_key=s.game_key AND p.sport=s.sport LEFT JOIN docs d ON p.doc_id=d.doc_id WHERE """+where
for day,game,doc,raw,flag,pp,ps,tip,dd,dsport,dp,dr,quality in con.execute(q):
    sp=split(day); c=counts[sp]; d=daily[day]; typ=classify(raw)
    for x in (c,d): x['rows']+=1; x[typ]+=1
    games[day].add(game); docs[sp].add(doc)
    populated=typ in ('nonempty_string','nonempty_container','other_scalar')
    if not populated: continue
    note_games[day].add(game); note_docs[sp].add(doc)
    pub,rec,t,dp0,dr0=map(ts,(pp,ps,tip,dp,dr))
    for lead in (90,30,5):
        cutoff=t-timedelta(minutes=lead) if t else None
        basic=bool(flag==1 and pub and cutoff and pub<=cutoff)
        proxy=bool(basic and dd and dsport=='nba' and rec and dp0 and dr0 and rec<=cutoff and dp0<=cutoff and dr0<=cutoff and pub<=rec and dp0<=dr0 and pub==dp0)
        for x in (c,d): x['flag_pub_'+str(lead)]+=basic; x['receipt_proxy_'+str(lead)]+=proxy
    c['quality_'+str(quality or '<missing>')]+=1
cols=['split','date_pt','scheduled_games','pick_rows','distinct_games','nonempty_string','nonempty_container','other_scalar','note_games','flag_pub_90','flag_pub_30','flag_pub_5','receipt_proxy_90','receipt_proxy_30','receipt_proxy_5']
with (P/'f6_daily.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
    for start,end in ((date(2026,10,21),date(2026,11,15)),(date(2026,11,16),date(2026,11,23))):
        day=start
        while day<=end:
            s=day.isoformat(); v=daily[s]; row={k:v[k] for k in cols[5:]};row.update(split=split(s),date_pt=s,scheduled_games=scheduled.get(s,0),pick_rows=v['rows'],distinct_games=len(games[s]),note_games=len(note_games[s]));w.writerow(row);day+=timedelta(days=1)
out={k:{**dict(v),'distinct_documents':len(docs[k]),'distinct_note_documents':len(note_docs[k]),'distinct_note_games':sum(len(note_games[d]) for d in note_games if split(d)==k)} for k,v in counts.items()}
(P/'f6_summary.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps(out,indent=2,sort_keys=True))
con.close()
