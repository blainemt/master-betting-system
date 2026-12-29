import sys, json, time
sys.path.insert(0,'/workspace/master-betting')
from datetime import datetime, timezone
import app, alt50
t0=time.time()
with app.db() as c:
    pool=alt50.candidates(c,'2026-11-20',datetime.now(timezone.utc),'nba')
keep=['event_id','game','start_utc','start_pt','player','market','line','kalshi_ticker','venue_price','hit_prob','raw_p','model_incumbent','book_nb','core','b2b','blowout_high','uncalibrated','calibration','strike','who','shown_at','home','away','home_abbr','away_abbr']
json.dump([{k:r.get(k) for k in keep} for r in pool],open('/workspace/master-betting/research/live_snipe/nov20_50x/pool.json','w'),default=str)
print(len(pool), time.time()-t0)
