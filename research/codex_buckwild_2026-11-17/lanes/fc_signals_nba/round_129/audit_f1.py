#!/usr/bin/env python3
"""Bounded, read-only NBA pick metadata audit. No raw text, prices or outcomes."""
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import csv, json, sqlite3
from urllib.parse import quote
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
DB=ROOT/'firecrawl_sources/fc_signals.db'
con=sqlite3.connect('file:'+quote(str(DB))+'?mode=ro',uri=True,timeout=30)
con.execute('PRAGMA query_only=ON')

def timestamp(v):
    try:
        t=datetime.fromisoformat(v.replace('Z','+00:00'))
        return t.astimezone(timezone.utc) if t.tzinfo is not None and t.utcoffset() is not None else None
    except (AttributeError,TypeError,ValueError,OverflowError): return None

def split(day):
    if '2026-10-21'<=day<='2026-11-15': return 'discovery'
    if '2026-11-16'<=day<='2026-11-23': return 'validation'
    raise ValueError('date outside permitted windows')

# A transaction provides a consistent database snapshot without writing.
con.execute('BEGIN')
games=Counter()
for day,n in con.execute("""SELECT game_date_pt,count(*) FROM schedule WHERE sport='nba' AND ((game_date_pt BETWEEN '2026-10-21' AND '2026-11-15') OR (game_date_pt BETWEEN '2026-11-16' AND '2026-11-23')) GROUP BY game_date_pt"""):
    split(day); games[day]=n
rows=con.execute("""SELECT s.game_date_pt,p.game_key,p.published_before_tip,p.publish_time,p.scrape_time,p.tip_time,p.selection,p.line,p.market,p.doc_id,d.doc_id,d.sport,d.source_type,d.publish_time_quality,d.publish_time,d.scrape_time,s.tip_time FROM schedule s JOIN picks p ON p.game_key=s.game_key AND p.sport=s.sport LEFT JOIN docs d ON p.doc_id=d.doc_id WHERE s.sport='nba' AND ((s.game_date_pt BETWEEN '2026-10-21' AND '2026-11-15') OR (s.game_date_pt BETWEEN '2026-11-16' AND '2026-11-23'))""")
summary=defaultdict(Counter); days=defaultdict(Counter); game_sets=defaultdict(set); types=defaultdict(Counter); qualities=defaultdict(Counter)
for day,game,flag,pp,ps,ptip,selection,line,market,pdoc,ddoc,dsport,stype,quality,dp,ds,stip in rows:
    sp=split(day); z=summary[sp]; d=days[day]; game_sets[day].add(game)
    for v in (z,d): v['rows']+=1; v['flag_1']+=flag==1
    ppub,prec,tip,dpub,drec,sched=map(timestamp,(pp,ps,ptip,dp,ds,stip))
    parent=bool(ddoc); same_sport=parent and dsport=='nba'
    fields={'parent_missing':not parent,'parent_sport_mismatch':parent and not same_sport,'pick_publish_invalid':ppub is None,'pick_receipt_invalid':prec is None,'pick_tip_invalid':tip is None,'doc_publish_invalid':dpub is None,'doc_receipt_invalid':drec is None,'schedule_tip_invalid':sched is None,'pick_doc_publish_disagree':bool(ppub and dpub and ppub!=dpub),'pick_doc_receipt_disagree':bool(prec and drec and prec!=drec),'pick_schedule_tip_disagree':bool(tip and sched and tip!=sched),'pick_publish_after_receipt':bool(ppub and prec and ppub>prec),'doc_publish_after_receipt':bool(dpub and drec and dpub>drec),'selection_empty':not isinstance(selection,str) or not selection.strip(),'line_null':line is None,'market_empty':not isinstance(market,str) or not market.strip(),'quality_missing':not isinstance(quality,str) or not quality.strip()}
    for name,val in fields.items(): z[name]+=bool(val)
    types[sp][str(stype) if stype else '<missing>']+=1
    qualities[sp][str(quality) if quality else '<missing>']+=1
    for lead in (90,30,5):
        cutoff=tip-timedelta(minutes=lead) if tip else None
        basic=bool(flag==1 and ppub and cutoff and ppub<=cutoff)
        proxy=bool(basic and same_sport and prec and dpub and drec and prec<=cutoff and dpub<=cutoff and drec<=cutoff and ppub<=prec and dpub<=drec and ppub==dpub and prec==drec)
        for v in (z,d): v['basic_'+str(lead)]+=basic; v['proxy_'+str(lead)]+=proxy
con.close()
columns=['split','date_pt','scheduled_games','pick_rows','distinct_games','flag_1','basic_90','basic_30','basic_5','proxy_90','proxy_30','proxy_5']
with (HERE/'f1_daily.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=columns); w.writeheader()
    for start,end in ((date(2026,10,21),date(2026,11,15)),(date(2026,11,16),date(2026,11,23))):
        day=start
        while day<=end:
            s=day.isoformat(); q=days[s]
            row={'split':split(s),'date_pt':s,'scheduled_games':games[s],'pick_rows':q['rows'],'distinct_games':len(game_sets[s])}
            row.update({k:q[k] for k in columns[5:]});w.writerow(row);day+=timedelta(days=1)
out={'summary':{k:dict(v) for k,v in summary.items()},'source_types':{k:dict(v) for k,v in types.items()},'publish_time_quality':{k:dict(v) for k,v in qualities.items()},'scope':'NBA picks joined to schedule in permitted dates; no independent authentication or outcomes'}
(HERE/'f1_summary.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps(out,indent=2,sort_keys=True))
