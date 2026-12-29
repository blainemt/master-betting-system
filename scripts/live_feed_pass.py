"""One rate-limited feed pass; never invokes core refresh or Odds API."""
import sys, os, json, time, urllib.request
from pathlib import Path
from datetime import datetime, timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ['SCHEDULER']='0'
import app, feeds, app_picks
DATE='2026-10-21'
OUT=Path('research/FEEDS_LIVE_TEST.md')
class AuditedClient(feeds.Client):
    def __init__(self):
        super().__init__(app,opener=self.open);self.calls=[]
    def open(self,req,timeout):
        try:
            response=urllib.request.urlopen(req,timeout=timeout)
            self.calls.append((req.full_url,str(response.status)))
            return response
        except Exception as ex:
            self.calls.append((req.full_url,str(getattr(ex,'code',type(ex).__name__))))
            raise
    def get(self,book,url,ttl=1800):
        before=len(self.calls);data=super().get(book,url,ttl)
        if len(self.calls)==before:self.calls.append((url,'cache' if data is not None else 'skipped (backoff/block/disabled)'))
        return data

def main():
    app.init();client=AuditedClient();games=app_picks.events(app,DATE)
    games=[g for g in games if g['league'] in ('nba','nhl')]
    OUT.write_text('# Direct feed live pass · 2026-10-21 PT\n\nStarted '+datetime.now(timezone.utc).isoformat()+'; one pass, persistent cache/backoff and ≥1 second per host preserved.\nCounts are newly inserted quote rows and distinct matched events in this pass; cache is not a new HTTP response.\n\n| Feed | League | HTTP/status | Events | Quotes | Error | Blocked | Seconds |\n|---|---|---|---:|---:|---|---|---:|\n')
    evidence={}
    for book in feeds.HOSTS:
        for league in ('nba','nhl'):
            started=time.monotonic();first=len(client.calls)
            with app.db() as c: before=c.execute('select coalesce(max(id),0) from quotes').fetchone()[0]
            endpoints=feeds.urls(book,league);data=client.get(book,endpoints[0]);related=None
            if data is not None:
                if book=='Pinnacle':related=client.get(book,endpoints[1])
                if book=='Dabble':
                    for comp in feeds.walk(data):
                        if str(comp.get('code',comp.get('name',''))).upper() not in (league.upper(),'US '+league.upper()) or not comp.get('id'):continue
                        url='https://api.dabble.com/frontend-api/competitions/'+str(comp['id'])+'/sport-fixtures'
                        fixtures=client.get(book,url)
                        evidence[league]={'competition':comp['id'],'url':url,'data':fixtures}
                        if fixtures is not None:feeds.store(app,book,league,fixtures,[g for g in games if g['league']==league],url)
                else:
                    if book=='DraftKings':
                        for sub in data.get('subcategories',[]):
                            if not feeds.stat(sub.get('name',''))[0] or not sub.get('categoryId'):continue
                            url=endpoints[0]+'/categories/'+str(sub['categoryId'])+'/subcategories/'+str(sub['id'])
                            props=client.get(book,url)
                            if props is not None:feeds.store(app,book,league,props,[g for g in games if g['league']==league],url)
                    if book!='Pinnacle' or related is not None:feeds.store(app,book,league,data,[g for g in games if g['league']==league],endpoints[-1],related)
            with app.db() as c:
                counts=c.execute('select count(distinct event_id),count(*) from quotes where id>? and book=? and league=?',(before,book,league)).fetchone()
                state=dict(c.execute('select * from direct_feed_state where book=?',(book,)).fetchone())
                status=', '.join(dict.fromkeys(s for _,s in client.calls[first:]))
                blocked=state['blocked_until']>time.time();elapsed=time.monotonic()-started
                c.execute('INSERT OR REPLACE INTO direct_feed_audit VALUES(?,?,?,?,?,?,?,?,?)',(book,league,datetime.now(timezone.utc).isoformat(),status,*counts,state['last_error'],blocked,elapsed))
            with OUT.open('a') as f:f.write(f"| {book} | {league.upper()} | {status} | {counts[0]} | {counts[1]} | {state['last_error'] or 'none'} | {blocked} | {elapsed:.2f} |\n")
            print(book,league,status,tuple(counts),state['last_error'],flush=True)
    Path('research/feed_pass_evidence.json').write_text(json.dumps({'games':games,'dabble':evidence,'requests':client.calls},indent=2))
if __name__=='__main__':main()
