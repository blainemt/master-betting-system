"""NBA Cup group-play flags from ESPN public scoreboard notes (Oct 25 - Dec 5, 2023-2026)."""
import json, urllib.request, datetime as dt, csv, time
rows=[]
for y in [2023,2024,2025,2026]:
    d=dt.date(y,10,25)
    while d<=dt.date(y,12,5):
        u=f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={d:%Y%m%d}"
        try: j=json.load(urllib.request.urlopen(u,timeout=30))
        except Exception as e: print('fail',d,e); d+=dt.timedelta(1); continue
        for e in j.get('events',[]):
            c=e['competitions'][0]; n=' | '.join(x.get('headline','') for x in c.get('notes',[]))
            t={x['homeAway']:x['team']['abbreviation'] for x in c['competitors']}
            rows.append(dict(date=str(d),event_id=e['id'],home=t.get('home'),away=t.get('away'),note=n))
        d+=dt.timedelta(1); time.sleep(0.2)
w=csv.DictWriter(open('data/nba_cup_flags.csv','w'),fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
print(len(rows), sum('Cup' in r['note'] or 'Tournament' in r['note'] for r in rows))
