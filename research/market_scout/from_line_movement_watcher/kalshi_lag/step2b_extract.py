# extract news_lag rows (no payload) for sharp-ish books + Kalshi joined to news_event; write CSV
import sys,csv,time; sys.path.insert(0,'.')
from _ro import ro
c=ro('/workspace/master-betting/data/snapshots.db')
t=time.time()
rows=c.execute("""select l.id,l.news_event_id,l.book,l.player,l.market,l.selection,l.as_of,l.pre_quote_at,l.first_move_at,l.seconds,l.line_move,l.prob_move,
 e.sport,e.event_id,e.team,e.kind,e.old_status,e.new_status,e.first_seen_at,e.prev_seen_at
 from news_lag l join news_event e on e.id=l.news_event_id
 where l.book in ('Kalshi','Pinnacle','DraftKings','FanDuel','Bovada')""").fetchall()
print(len(rows),time.time()-t,flush=True)
with open('step2b_newslag_rows.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['id','news_event_id','book','player','market','selection','as_of','pre_quote_at','first_move_at','seconds','line_move','prob_move','sport','event_id','team','kind','old_status','new_status','first_seen_at','prev_seen_at'])
    w.writerows(rows)
