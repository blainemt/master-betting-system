"""Model-minus-market gap among model>=80% prop picks (pick_log, graded, dedup by contract). Read-only."""
import sqlite3,math,json
from collections import defaultdict
m=sqlite3.connect('file:data/master.db?mode=ro',uri=True)
q="""select league,event_id,player,market,selection,line,avg(model_prob),avg(coalesce(market_nv,fair_prob)),max(result),min(start_utc),group_concat(distinct venue) from pick_log
where result in ('win','loss') and model_prob>=0.8 and coalesce(market_nv,fair_prob) is not null and market like 'PROP:%' and start_utc>='2026-10-01'
group by league,event_id,player,market,selection,line"""
rows=m.execute(q).fetchall()
def w(k,n):
    p=k/n;z=1.96;d=1+z*z/n;c=p+z*z/(2*n);h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n));return [round((c-h)/d,3),round((c+h)/d,3)]
def summ(s):
    n=len(s);k=sum(r[8]=='win' for r in s)
    return dict(n=n,hit=round(k/n,3),model=round(sum(r[6] for r in s)/n,3),market=round(sum(r[7] for r in s)/n,3),wilson=w(k,n)) if n else dict(n=0)
out=dict(by_league={},by_period={})
for lg in ('nba','nhl','nfl','all'):
    for lo,hi,lab in ((-1,.08,'gap<8'),(.08,.15,'gap8-15'),(.15,1,'gap>=15')):
        out['by_league'][f'{lg}|{lab}']=summ([r for r in rows if (lg=='all' or r[0]==lg) and lo<=r[6]-r[7]<hi])
for per,a,b in (('Oct',"2026-10-01","2026-11-01"),('Nov1-5',"2026-11-01","2026-11-06T08"),('Nov6-11',"2026-11-06T08","2026-11-12T08"),('Nov12',"2026-11-12T08","2026-11-13T08")):
    for lo,hi,lab in ((-1,.08,'gap<8'),(.08,1,'gap>=8')):
        out['by_period'][f'{per}|{lab}']=summ([r for r in rows if a<=r[9]<b and lo<=r[6]-r[7]<hi])
json.dump(out,open('research/daily_grading_2026-11-13/rules_track/gap_confident.json','w'),indent=1)
for k,v in out['by_period'].items():print(k,v)
