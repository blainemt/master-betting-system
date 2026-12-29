#!/usr/bin/env python3
"""Bounded metadata only; no prices, outcome fields, or 2026-27 rows."""
import json, sqlite3, time
from pathlib import Path
R=Path('/workspace/master-betting')
OUT=Path(__file__).with_name('coverage.json')
# Wide UTC bounds cover each fixed PT game-date window; PT filter is in SQL.
WINDOWS=[('discovery','2024-10-01','2025-06-30','2024-10-01T07:00:00','2025-07-01T07:00:00'),('validation','2025-10-01','2026-06-30','2025-10-01T07:00:00','2026-07-01T07:00:00')]
# SQLite's UTC boundaries above are correct for these PDT start/end days.
def connect(name):
    db=sqlite3.connect('file:'+str(R/'data'/name)+'?mode=ro',uri=True,timeout=10)
    start=time.monotonic()
    db.set_progress_handler(lambda: int(time.monotonic()-start>25),10000)
    return db
out={'scope':'historical metadata only; no prices, outcomes or holdout','windows_pt':{a:[b,c] for a,b,c,_,_ in WINDOWS},'tables':{}}
for name,table,datefield in [('odds_hist.db','events','commence_time'),('pm.db','pm_markets','game_start')]:
    with connect(name) as db:
        out['tables'][name]={}
        for label,lo,hi,utc_lo,utc_hi in WINDOWS:
            # Dates are YYYY-MM-DD...; no conversion or inferred outcome fields.
            # Restrict datetime to seconds after 'T' normalization in Python-free SQL.
            sql=f"SELECT sport, COUNT(*) FROM {table} WHERE {datefield} >= ? AND {datefield} < ? GROUP BY sport ORDER BY sport"
            try:
                rows=db.execute(sql,(utc_lo,utc_hi)).fetchall()
                out['tables'][name][label]=[{'sport':sport,'count':n} for sport,n in rows]
            except sqlite3.OperationalError as e:
                out['tables'][name][label]={'error':str(e)}
# Additional discovery/validation metadata: venue, kind and rules-link coverage.
with connect('pm.db') as db:
    out['nba_market_metadata']={}
    for label,_,_,utc_lo,utc_hi in WINDOWS:
        sql="""SELECT venue, kind, COUNT(*), SUM(CASE WHEN rules_url IS NOT NULL AND rules_url != '' THEN 1 ELSE 0 END)
               FROM pm_markets WHERE sport='NBA' AND game_start>=? AND game_start<? GROUP BY venue,kind ORDER BY venue,kind"""
        try:
            out['nba_market_metadata'][label]=[{'venue':v,'kind':k,'markets':n,'rules_url_nonempty':rules} for v,k,n,rules in db.execute(sql,(utc_lo,utc_hi))]
        except sqlite3.OperationalError as e: out['nba_market_metadata'][label]={'error':str(e)}
OUT.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps(out,indent=2))
