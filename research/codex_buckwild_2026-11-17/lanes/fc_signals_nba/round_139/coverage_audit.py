#!/usr/bin/env python3
"""NBA Firecrawl custody attrition; bounded metadata only, no outcome or forward rows."""
import collections
import csv
import datetime as dt
import json
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo

OUT = Path(__file__).resolve().parent
PT = ZoneInfo('America/Los_Angeles')
WINDOWS = [('discovery','2026-10-21','2026-11-15'),('validation','2026-11-16','2026-11-23')]
LEADS = (90, 30, 5)
REASONS = ('flag','tip','known','known_late','close_only','receipt','receipt_late','qualified')

def parse(value):
    try:
        d = dt.datetime.fromisoformat(value.replace('Z','+00:00'))
        return d if d.tzinfo is not None and d.utcoffset() is not None else None
    except (ValueError, TypeError, AttributeError):
        return None

def known(r, table):
    if table == 'consensus':
        return parse(r['receipt'])
    quality = r['quality'] or ''
    if quality.startswith('meta:') or quality in ('exact','upload'):
        return parse(r['publish'])
    if quality.startswith('date_only:'):
        for fmt in ('%Y-%m-%d','%b %d, %Y','%B %d, %Y','%m/%d/%Y'):
            try:
                day = dt.datetime.strptime(quality.split(':',1)[1].strip(),fmt).date()
                return dt.datetime.combine(day,dt.time.max,PT)
            except ValueError:
                continue
        return None
    return parse(r['receipt'])

def reason(r,table,lead):
    if r['flag'] != 1: return 'flag'
    tip = parse(r['tip'])
    if tip is None: return 'tip'
    kt = known(r,table)
    if kt is None: return 'known'
    cutoff = tip - dt.timedelta(minutes=lead)
    if kt > cutoff: return 'known_late'
    if table == 'consensus' and r['source'] == 'actionnetwork_close' and lead != 5: return 'close_only'
    receipt = parse(r['receipt'])
    if receipt is None: return 'receipt'
    if receipt > cutoff: return 'receipt_late'
    return 'qualified'

def main():
    con = sqlite3.connect('file:research/firecrawl_sources/fc_signals.db?mode=ro',uri=True)
    con.row_factory = sqlite3.Row
    con.execute('BEGIN')
    summary = {'scope':'NBA schedule-linked metadata only; source rows are not independent events', 'windows':{}}
    daily=[]
    for window,start,end in WINDOWS:
        games=collections.Counter(r['game_date_pt'] for r in con.execute("SELECT game_date_pt FROM schedule WHERE sport='nba' AND game_date_pt BETWEEN ? AND ?",(start,end)))
        result={'start_pt':start,'end_pt':end,'scheduled_games':sum(games.values()),'tables':{}}
        for table in ('picks','mentions','consensus'):
            if table=='consensus':
                fields='x.game_key,x.tip_time AS tip,x.source,x.scrape_time AS receipt,x.scraped_before_tip AS flag,NULL AS publish,NULL AS quality'
                join=''
            else:
                fields='x.game_key,x.tip_time AS tip,d.source_type AS source,d.scrape_time AS receipt,x.published_before_tip AS flag,d.publish_time AS publish,d.publish_time_quality AS quality'
                join='LEFT JOIN docs d ON x.doc_id=d.doc_id'
            sql=f"SELECT s.game_date_pt,{fields} FROM {table} x JOIN schedule s ON s.game_key=x.game_key AND s.sport='nba' {join} WHERE x.sport='nba' AND s.game_date_pt BETWEEN ? AND ?"
            rows=[dict(r) for r in con.execute(sql,(start,end))]
            result['tables'][table]={'source_types':dict(collections.Counter(str(r['source']) for r in rows)),'leads':{}}
            byday=collections.defaultdict(list)
            for row in rows: byday[row['game_date_pt']].append(row)
            for lead in LEADS:
                counts=collections.Counter(reason(r,table,lead) for r in rows)
                qual={r['game_key'] for r in rows if reason(r,table,lead)=='qualified'}
                summary_row={'total':len(rows),'distinct_games':len({r['game_key'] for r in rows}),'qualified_games':len(qual),**{k:counts[k] for k in REASONS}}
                assert sum(summary_row[k] for k in REASONS)==len(rows)
                result['tables'][table]['leads'][str(lead)]=summary_row
                day=dt.date.fromisoformat(start)
                while day<=dt.date.fromisoformat(end):
                    daystr=day.isoformat(); dr=byday[daystr]
                    count=collections.Counter(reason(r,table,lead) for r in dr)
                    daily.append({'window':window,'date_pt':daystr,'table':table,'lead_min':lead,'scheduled_games':games[daystr], 'total':len(dr),'distinct_games':len({r['game_key'] for r in dr}), 'qualified_games':len({r['game_key'] for r in dr if reason(r,table,lead)=='qualified'}),**{k:count[k] for k in REASONS}})
                    day+=dt.timedelta(days=1)
                subset=[r for r in daily if r['window']==window and r['table']==table and r['lead_min']==lead]
                for key in ('total','distinct_games','qualified_games',*REASONS):
                    assert sum(r[key] for r in subset)==summary_row[key],(window,table,lead,key)
        summary['windows'][window]=result
    con.close()
    (OUT/'coverage.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
    with (OUT/'coverage_daily.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(daily[0]));w.writeheader();w.writerows(daily)
    print(json.dumps(summary,indent=2,sort_keys=True))

if __name__=='__main__': main()
