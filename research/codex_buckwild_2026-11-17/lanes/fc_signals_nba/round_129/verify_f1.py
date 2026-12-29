#!/usr/bin/env python3
"""Independent SQLite arithmetic cross-check; permitted dates only."""
from pathlib import Path
import csv,json,sqlite3
from urllib.parse import quote
here=Path(__file__).resolve().parent
con=sqlite3.connect('file:'+quote(str(here.parents[3]/'firecrawl_sources/fc_signals.db'))+'?mode=ro',uri=True,timeout=30)
con.row_factory=sqlite3.Row
con.execute('PRAGMA query_only=ON')
q='''SELECT COUNT(*) n,COUNT(DISTINCT p.game_key) games,COUNT(DISTINCT p.doc_id) documents,
SUM(p.published_before_tip=1) flag,
SUM(p.published_before_tip=1 AND unixepoch(p.publish_time)<=unixepoch(p.tip_time)-5400) basic90,
SUM(p.published_before_tip=1 AND unixepoch(p.publish_time)<=unixepoch(p.tip_time)-1800) basic30,
SUM(p.published_before_tip=1 AND unixepoch(p.publish_time)<=unixepoch(p.tip_time)-300) basic5,
SUM(p.published_before_tip=1 AND unixepoch(p.publish_time)<=unixepoch(p.tip_time)-300 AND unixepoch(p.scrape_time)>unixepoch(p.tip_time)-300) flag_pub_5_and_pick_receipt_late,
SUM(p.published_before_tip=1 AND unixepoch(p.publish_time)<=unixepoch(p.tip_time)-300 AND unixepoch(d.scrape_time)>unixepoch(p.tip_time)-300) flag_pub_5_and_doc_receipt_late,
SUM(instr(COALESCE(p.selection,''),'|')=0) missing_delimiter,
SUM(instr(COALESCE(p.selection,''),'|')>0 AND trim(substr(p.selection,1,instr(p.selection,'|')-1))='') empty_subject,
SUM(instr(COALESCE(p.selection,''),'|')>0 AND trim(substr(p.selection,instr(p.selection,'|')+1))='') empty_side,
SUM(p.line IS NULL) null_line,
SUM(p.line=0) zero_line
FROM schedule s JOIN picks p ON p.sport=s.sport AND p.game_key=s.game_key LEFT JOIN docs d ON d.doc_id=p.doc_id
WHERE s.sport='nba' AND s.game_date_pt BETWEEN ? AND ?'''
out={}
for label,start,end in [('discovery','2026-10-21','2026-11-15'),('validation','2026-11-16','2026-11-23')]:
    out[label]=dict(con.execute(q,(start,end)).fetchone())
con.close()
with (here/'f1_daily.csv').open() as f: rows=list(csv.DictReader(f))
summary=json.loads((here/'f1_summary.json').read_text())['summary']
for label,r in out.items():
    daily=[x for x in rows if x['split']==label]
    assert sum(int(x['pick_rows']) for x in daily)==r['n']==summary[label]['rows']
    assert sum(int(x['distinct_games']) for x in daily)==r['games']
    for lead in (90,30,5):
        assert sum(int(x['basic_'+str(lead)]) for x in daily)==r['basic'+str(lead)]==summary[label]['basic_'+str(lead)]
        assert sum(int(x['proxy_'+str(lead)]) for x in daily)==summary[label]['proxy_'+str(lead)]==0
    assert r['flag_pub_5_and_pick_receipt_late']==r['basic5']
    assert r['flag_pub_5_and_doc_receipt_late']==r['basic5']
(here/'verification.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps(out,indent=2,sort_keys=True))
