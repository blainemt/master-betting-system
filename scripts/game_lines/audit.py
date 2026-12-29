"""Read-only quote/schema/metadata audit. Does not query outcomes against lines."""
import sqlite3,json,pathlib,collections
c=sqlite3.connect('file:/workspace/master-betting/data/game_lines.db?mode=ro',uri=True)
a={}
a['line_ranges']=[list(r) for r in c.execute('select sport,market,min(line),max(line),count(*) from game_lines group by 1,2')]
a['summary']=[list(r) for r in c.execute('select sport,market,is_open,is_close,price_assumed,count(*),count(distinct event_key),min(season),max(season) from game_lines group by 1,2,3,4,5')]
a['invalid_price_count']=c.execute('select count(*) from game_lines where (home_price is not null and abs(home_price)<100) or (away_price is not null and abs(away_price)<100)').fetchone()[0]
a['duplicate_event_identities']=[list(r) for r in c.execute("select sport,source_event_id,count(*) from game_events where source_event_id not like 'mirror:%' group by 1,2 having count(*)>1")]
a['by_source']=[list(r) for r in c.execute('select source,count(*) from game_lines group by 1')]
a['nhl_teams']=[r[0] for r in c.execute("select distinct home from game_events where sport='NHL' order by home")]
a['nba_mirror_teams']=[r[0] for r in c.execute("select distinct home from game_lines where sport='NBA' and source='finned_mirror' order by home")]
pathlib.Path('research/edge_lab/game_lines_audit.json').write_text(json.dumps(a,indent=2)+'\n')
print(json.dumps({k:a[k] for k in ['line_ranges','invalid_price_count','by_source','nhl_teams','nba_mirror_teams']}))
