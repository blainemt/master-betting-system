"""Fetch NBA regular-season results (ESPN scoreboard) and per-book final pregame lines (ESPN core odds).
Public ESPN endpoints already used elsewhere in this project. Only compact parsed rows are written. Resumable."""
import json, sys, time, random, datetime as dt, os, urllib.request, concurrent.futures as cf
D=os.path.dirname(os.path.abspath(__file__)); OUT=f'{D}/data'
SB='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=%s'
OD='https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/%s/competitions/%s/odds'
def get(url,tries=6):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=25) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code==404: return None
            time.sleep(2+random.random()*3*(i+1))
        except Exception: time.sleep(2+random.random()*3*(i+1))
    return 'ERR'
def day_list(y):
    a=dt.date(y,10,15); b=dt.date(y+1,4,20) if y<2026 else dt.date(2026,12,8)
    while a<=b: yield a; a+=dt.timedelta(1)
def sb_day(d):
    j=get(SB%d.strftime('%Y%m%d'))
    if j=='ERR': return d,None
    rows=[]
    for e in (j or {}).get('events',[]):
        c=e['competitions'][0]; st=c['status']['type']
        if (e.get('season') or {}).get('type')!=2 or not st.get('completed'): continue
        h=[x for x in c['competitors'] if x['homeAway']=='home'][0]; a=[x for x in c['competitors'] if x['homeAway']=='away'][0]
        rows.append(dict(gid=e['id'],sbdate=d.isoformat(),start=e['date'],season=(d.year if d.month>=9 else d.year-1),
            home_id=h['team']['id'],home=h['team']['abbreviation'],away_id=a['team']['id'],away=a['team']['abbreviation'],
            hs=float(h['score']),as_=float(a['score']),nper=c['status'].get('period')))
    return d,rows
def am(x):
    try: return float(str(x).replace('+','')) 
    except Exception: return None
def odds_game(gid):
    j=get(OD%(gid,gid))
    if j=='ERR': return gid,None
    rows=[]
    for it in (j or {}).get('items',[]):
        p=it['provider']; h=it.get('homeTeamOdds',{}); a=it.get('awayTeamOdds',{})
        cl=it.get('close') or {}; hc=(h.get('close') or {}); ac=(a.get('close') or {})
        def g(d,*ks):
            for k in ks:
                d=(d or {}).get(k) if isinstance(d,dict) else None
            return d
        rows.append(dict(gid=gid,prov=p['id'],name=p['name'],live=int('live' in p['name'].lower()),
            ml_h=h.get('moneyLine'),ml_a=a.get('moneyLine'),spread=it.get('spread'),sp_h=h.get('spreadOdds'),sp_a=a.get('spreadOdds'),
            total=it.get('overUnder'),over=it.get('overOdds'),under=it.get('underOdds'),has_close=int(bool(cl or hc)),
            c_ml_h=am(g(hc,'moneyLine','american')),c_ml_a=am(g(ac,'moneyLine','american')),c_sp=am(g(hc,'pointSpread','american')),
            c_sp_h=am(g(hc,'spread','american')),c_sp_a=am(g(ac,'spread','american')),c_total=am(g(cl,'total','american')),
            c_over=am(g(cl,'over','american')),c_under=am(g(cl,'under','american'))))
    return gid,rows
def main():
    seasons=[int(x) for x in sys.argv[1:]]
    for y in seasons:
        f=f'{OUT}/games_{y}.jsonl'
        if not os.path.exists(f+'.done'):
            res={}
            with cf.ThreadPoolExecutor(3) as ex:
                for d,rows in ex.map(sb_day,list(day_list(y))):
                    if rows is None: print('SB FAIL',d,flush=True); continue
                    for r in rows: res[r['gid']]=r
            with open(f,'w') as fh:
                for r in res.values(): fh.write(json.dumps(r)+'\n')
            open(f+'.done','w').write(str(len(res))); print('games',y,len(res),flush=True)
        games=[json.loads(l)['gid'] for l in open(f)]
        of=f'{OUT}/odds_{y}.jsonl'; done=set()
        if os.path.exists(of): done={json.loads(l)['gid'] for l in open(of) if l.strip() and json.loads(l).get('_g')}
        todo=[g for g in games if g not in done]; print('odds todo',y,len(todo),flush=True)
        with open(of,'a') as fh, cf.ThreadPoolExecutor(4) as ex:
            for n,(gid,rows) in enumerate(ex.map(odds_game,todo)):
                if rows is None: print('ODDS FAIL',gid,flush=True); continue
                for r in rows: fh.write(json.dumps(r)+'\n')
                fh.write(json.dumps({'gid':gid,'_g':1,'n':len(rows)})+'\n')
                if n%200==0: fh.flush(); print(y,n,flush=True)
        print('odds done',y,flush=True)
main()
