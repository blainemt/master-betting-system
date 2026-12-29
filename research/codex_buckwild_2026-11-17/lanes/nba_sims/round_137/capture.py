#!/usr/bin/env python3
"""One paper-only Dec 1 capture. Public GETs and a read-only lineup database."""
import base64, collections, datetime as dt, gzip, hashlib, importlib.util, json, math, re, sqlite3, subprocess, time, unicodedata, urllib.parse, urllib.request
from pathlib import Path

H = Path(__file__).resolve().parent
ROOT = H.parents[4]
MAIN = H.parents[2]
UTC = dt.timezone.utc

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

w = load('watch37', MAIN/'round_37/watch.py')
c = load('capture62', MAIN/'round_62/capture.py')
f = load('followup183', MAIN/'round_183/followup.py')

def now(): return dt.datetime.now(UTC)
def digest(b): return hashlib.sha256(b).hexdigest()
def norm(s): return re.sub(r'[^a-z0-9]+', '', unicodedata.normalize('NFKD', s or '').encode('ascii','ignore').decode().lower())
def sigmoid(v): return 1/(1+math.exp(-v))

def main():
    prereg = H/'PREREG.md'; rel = str(prereg.relative_to(ROOT))
    commit = subprocess.check_output(['git','log','-1','--format=%H','--',rel],cwd=ROOT,text=True).strip()
    if not commit.startswith('a862fe6d7') or subprocess.check_output(['git','show',commit+':'+rel],cwd=ROOT) != prereg.read_bytes(): raise ValueError('prereg not committed unchanged')
    addendum=H/'PREREG_ADDENDUM.md'; reladd=str(addendum.relative_to(ROOT))
    addcommit=subprocess.check_output(['git','log','-1','--format=%H','--',reladd],cwd=ROOT,text=True).strip()
    if not addcommit or subprocess.check_output(['git','show',addcommit+':'+reladd],cwd=ROOT)!=addendum.read_bytes():raise ValueError('addendum not committed unchanged')
    if any((H/x).exists() for x in ('retry.claim','retry_receipt.json.gz','retry_summary.json')): raise ValueError('retry already attempted')
    (H/'retry.claim').write_text(now().isoformat()+'\n')
    start=now(); mono=time.monotonic(); reads=[]; total=0
    out={'started_utc':start.isoformat(),'prereg_commit':commit,'addendum_commit':addcommit,'prereg_sha256':digest(prereg.read_bytes()),'capture_sha256':digest(Path(__file__).read_bytes()),'coverage':[],'selections':[],'errors':[],'settlement_read':False,'fills':None,'combo_quotes':None}
    def fetch(url):
        nonlocal total
        begin=now(); t=time.monotonic(); rec={'url':url,'start_utc':begin.isoformat()}
        try:
            request=urllib.request.Request(url,headers={'User-Agent':'paper-research/1.0','Accept':'application/json'})
            with urllib.request.urlopen(request,timeout=10) as response:
                raw=response.read(12000001);rec['status']=response.status
            total+=len(raw)
            if len(raw)>12000000 or total>36000000: raise ValueError('response byte cap')
            rec.update(body=base64.b64encode(raw).decode(),sha256=digest(raw)); data=json.loads(raw)
        except Exception as e:
            rec['error']=type(e).__name__+': '+str(e)[:200]; raise
        finally:
            rec['end_utc']=now().isoformat();rec['seconds']=time.monotonic()-t;reads.append(rec)
        if rec['seconds']>10 or abs((w.parse(rec['end_utc'])-begin).total_seconds()-rec['seconds'])>2: raise ValueError('slow or discontinuous clock')
        return data
    try:
        db=sqlite3.connect('file:'+str(ROOT/'data/lineups.db')+'?mode=ro',uri=True)
        source=[]
        for day,captured,team,paywalled,name,url,minutes in db.execute("SELECT snapshot_day,captured_at,team,paywalled,name,player_url,minutes FROM rw_proj_minutes WHERE sport='nba' AND snapshot_day <= '2026-11-30' AND captured_at >= ? AND captured_at <= ? ORDER BY captured_at DESC",((start-dt.timedelta(hours=48)).isoformat(),start.isoformat())):
            try:
                t=w.parse(captured); v=float(minutes)
                if paywalled!=0 or not name or not team or not math.isfinite(v) or not 0<=v<=48 or not (start-dt.timedelta(hours=48)<=t<=start):continue
                source.append({'snapshot_day':day,'captured_at':captured,'team':team,'name':name,'player_url':url,'minutes':v})
            except (ValueError,TypeError):continue
        db.close();out['eligible_source_rows']=len(source)
        raw_source=json.dumps(source,sort_keys=True,separators=(',',':')).encode();out['source_sha256']=digest(raw_source)
        byname=collections.defaultdict(list)
        for row in source:byname[norm(row['name'])].append(row)
        schedule=fetch('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261201&limit=100')
        games,reject=w.eligible_games(schedule,'nba',w.parse(reads[-1]['end_utc']));out['schedule_rejects']=reject;out['eligible_games']=games
        events,pages=w.pages('KXNBAPTS',fetch);out['event_pages']=pages
        for game in games:
            ent={'game':game['event_id'],'start':game['start']};out['coverage'].append(ent)
            try:
                found=[e for e in events if w.match(e,game,'KXNBAPTS')];ent['event_matches']=len(found)
                if len(found)!=1:raise ValueError('event match count')
                rows=c.fields(found[0],'KXNBAPTS',game);ent['market_rows']=len(rows)
                nick={norm(game['home_name'].split()[-1]),norm(game['away_name'].split()[-1])}
                candidates=[]
                for row in rows:
                    candidates_for_name=byname.get(norm(row['player']),[])
                    if not candidates_for_name:continue
                    latest=max(z['captured_at'] for z in candidates_for_name)
                    latest_rows=[z for z in candidates_for_name if z['captured_at']==latest]
                    if len({(z['name'],z['team'],z['minutes'],z['player_url']) for z in latest_rows})!=1:continue
                    src=latest_rows[0]
                    if norm(src['team']) not in nick:continue
                    candidates.append((row,src))
                ent['identity_matched_rungs']=len(candidates)
                if not candidates:continue
                names=collections.defaultdict(set);tokens=collections.defaultdict(set)
                for row,_ in candidates:names[row['player_token']].add(norm(row['player']));tokens[norm(row['player'])].add(row['player_token'])
                candidates=[(r,s) for r,s in candidates if len(names[r['player_token']])==len(tokens[norm(r['player'])])==1]
                if len(candidates)>200:raise ValueError('candidate cap')
                bookmap={}; request_stamps={}
                for off in range(0,len(candidates),40):
                    chunk=candidates[off:off+40];q=urllib.parse.urlencode([('tickers',r['ticker']) for r,_ in chunk]);obj=fetch('https://api.elections.kalshi.com/trade-api/v2/markets/orderbooks?'+q);rec=reads[-1]
                    if w.parse(rec['end_utc'])+dt.timedelta(minutes=95)>w.parse(game['start']):raise ValueError('book inside cutoff')
                    for book in obj['orderbooks']:
                        if book['ticker'] in bookmap:raise ValueError('duplicate book')
                        bookmap[book['ticker']]=book;request_stamps[book['ticker']]={'start':rec['start_utc'],'end':rec['end_utc']}
                grouped=collections.defaultdict(list)
                for row,src in candidates:
                    try:
                        book=bookmap[row['ticker']]; ya,ys=f.best(book,'no');na,ns=f.best(book,'yes')
                        if not (0<ya<1 and 0<na<1 and ya+na>=1-1e-9):continue
                        mid=(ya+1-na)/2; x=max(-1,min(1,(src['minutes']-25)/10)); logit=math.log(mid/(1-mid))
                        selected={'ticker':row['ticker'],'player':row['player'],'threshold':row['threshold'],'event_id':game['event_id'],'event_ticker':row['event_ticker'],'tip':game['start'],'source':src,'yes_ask':ya,'yes_size':ys,'no_ask':na,'no_size':ns,'mid':mid,'x':x,'p_plus':sigmoid(logit+.2*x),'p_minus':sigmoid(logit-.2*x),'quote_receipt':request_stamps[row['ticker']]}
                        for arm in ('plus','minus'):
                            p=selected['p_'+arm]; selected['screen_'+arm]=[side for side,prob,ask in [('yes',p,ya),('no',1-p,na)] if prob>ask+.07*ask*(1-ask)]
                        grouped[row['player_token']].append(selected)
                    except (KeyError,TypeError,ValueError,OverflowError):continue
                chosen=[sorted(z,key=lambda r:(abs(r['mid']-.5),r['ticker']))[0] for z in grouped.values()]
                out['selections'].extend(chosen);ent['selected']=len(chosen)
            except Exception as e:ent['error']=type(e).__name__+': '+str(e)[:200]
    except Exception as e:out['errors'].append(type(e).__name__+': '+str(e)[:200])
    out['finished_utc']=now().isoformat();out['clock_valid']=abs((now()-start).total_seconds()-(time.monotonic()-mono))<=2
    if not out['clock_valid']:out['selections']=[];out['errors'].append('clock discontinuity')
    packed=json.dumps({'reads':reads,'source_rows':source if 'source' in locals() else [],'result':out},sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    with (H/'retry_receipt.json.gz').open('xb') as fraw:
        with gzip.GzipFile(fileobj=fraw,mode='wb',mtime=0) as z:z.write(packed)
    out['receipt_sha256']=digest((H/'retry_receipt.json.gz').read_bytes())
    (H/'retry_summary.json').write_text(json.dumps(out,indent=2,sort_keys=True,allow_nan=False)+'\n')
    print(json.dumps({'eligible_games':len(out.get('eligible_games',[])),'source_rows':out.get('eligible_source_rows',0),'coverage':out['coverage'],'selected':len(out['selections']),'screens_plus':sum(bool(x['screen_plus']) for x in out['selections']),'screens_minus':sum(bool(x['screen_minus']) for x in out['selections']),'errors':out['errors']}))

if __name__=='__main__':main()
