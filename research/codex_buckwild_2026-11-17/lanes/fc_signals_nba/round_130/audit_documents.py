#!/usr/bin/env python3
"""Pick-linked F6 document-note structural coverage; no note text or outcomes."""
import csv,json,sqlite3
from collections import Counter,defaultdict
from datetime import datetime,timedelta,timezone,date
from pathlib import Path
from urllib.parse import quote
P=Path(__file__).resolve().parent; db=P.parents[3]/'firecrawl_sources/fc_signals.db'
c=sqlite3.connect('file:'+quote(str(db))+'?mode=ro',uri=True,timeout=30);c.execute('pragma query_only=on');c.execute('begin')
where="""s.sport='nba' and ((s.game_date_pt between '2026-10-21' and '2026-11-15') or (s.game_date_pt between '2026-11-16' and '2026-11-23'))"""
def t(x):
    try:
        x=datetime.fromisoformat(x.replace('Z','+00:00')); return x.astimezone(timezone.utc) if x.utcoffset() is not None else None
    except (AttributeError,TypeError,ValueError,OverflowError): return None
def typ(raw):
    try: v=json.loads(raw)
    except (ValueError,TypeError): return 'invalid_meta'
    if not isinstance(v,dict) or not isinstance(v.get('json'),dict): return 'missing_response_object'
    v=v['json']
    if 'injury_or_rotation_notes' not in v: return 'field_absent'
    v=v['injury_or_rotation_notes']
    if v is None:return 'null'
    if isinstance(v,str):return 'nonempty_string' if v.strip() else 'empty_string'
    if isinstance(v,(list,dict)):return 'nonempty_container' if v else 'empty_container'
    return 'other_scalar'
split=lambda d:'discovery' if d<='2026-11-15' else 'validation'
summary=defaultdict(Counter); daily=defaultdict(Counter); documents=defaultdict(set); notes=defaultdict(set); games=defaultdict(set)
q="""SELECT s.game_date_pt,s.game_key,s.tip_time,p.doc_id,MAX(p.published_before_tip),d.sport,d.publish_time,d.scrape_time,d.meta_json,d.publish_time_quality FROM schedule s JOIN picks p ON p.game_key=s.game_key AND p.sport=s.sport LEFT JOIN docs d ON p.doc_id=d.doc_id WHERE """+where+" GROUP BY s.game_date_pt,s.game_key,s.tip_time,p.doc_id,d.sport,d.publish_time,d.scrape_time,d.meta_json,d.publish_time_quality"
for day,game,tip,doc,flag,sport,pub,rec,meta,qual in c.execute(q):
    sp=split(day);v=summary[sp];w=daily[day];kind=typ(meta)
    documents[sp].add(doc)
    for a in (v,w):a['associations']+=1;a[kind]+=1
    if kind not in ('nonempty_string','nonempty_container','other_scalar'):continue
    notes[sp].add(doc);games[sp].add(game)
    for lead in (90,30,5):
        ti,pu,re=map(t,(tip,pub,rec));limit=ti-timedelta(minutes=lead) if ti else None
        basic=bool(flag==1 and pu and limit and pu<=limit)
        prox=bool(basic and sport=='nba' and re and re<=limit and pu<=re)
        for a in (v,w):a['flag_pub_'+str(lead)]+=basic;a['receipt_proxy_'+str(lead)]+=prox
    v['quality_'+str(qual or '<missing>')]+=1
out={s:{**dict(k),'distinct_documents':len(documents[s]),'distinct_note_documents':len(notes[s]),'distinct_note_games':len(games[s])} for s,k in summary.items()}
(P/'document_summary.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
fields=['split','date_pt','associations','nonempty_string','nonempty_container','other_scalar','flag_pub_90','flag_pub_30','flag_pub_5','receipt_proxy_90','receipt_proxy_30','receipt_proxy_5']
with (P/'document_daily.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
    for a,b in ((date(2026,10,21),date(2026,11,15)),(date(2026,11,16),date(2026,11,23))):
        while a<=b:
            d=a.isoformat(); row={k:daily[d][k] for k in fields[2:]};row.update(split=split(d),date_pt=d);w.writerow(row);a+=timedelta(days=1)
print(json.dumps(out,indent=2,sort_keys=True)); c.close()
