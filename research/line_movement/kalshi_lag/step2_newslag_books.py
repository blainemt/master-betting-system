import sys,json,time; sys.path.insert(0,'.')
from _ro import ro
c=ro('/workspace/master-betting/data/snapshots.db')
t=time.time()
r=c.execute("select book, substr(as_of,1,10) d, count(*), sum(first_move_at is not null) from news_lag where id>3000000 group by 1,2").fetchall()
print(time.time()-t,flush=True)
for x in r: print(x,flush=True)
json.dump(r,open('step2_newslag_books.json','w'))
