#!/usr/bin/env python3
"""One paper-only Dec 1 downside-minutes capture. Public GETs and a read-only lineup database."""
import base64, collections, datetime as dt, gzip, hashlib, importlib.util, json, math, re, sqlite3, subprocess, time, unicodedata, urllib.parse, urllib.request
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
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
    if not commit.startswith('ad152c03e') or subprocess.check_output(['git','show',commit+':'+rel],cwd=ROOT) != prereg.read_bytes(): raise ValueError('prereg not committed unchanged')
    if any((H/x).exists() for x in ('capture.claim','receipt.json.gz','summary.json')): raise ValueError('capture already attempted')
    (H/'capture.claim').write_text(now().isoformat()+'\n')
    start=now(); mono=time.monotonic(); reads=[]; total=0
    out={'started_utc':start.isoformat(),'prereg_commit':commit,'prereg_sha256':digest(prereg.read_bytes()),'capture_sha256':digest(Path(__file__).read_bytes()),'coverage':[],'selections':[],'errors':[],'settlement_read':False,'fills':None,'combo_quotes':None}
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
        historical=H.parent/'round_50/game_logs_2025-26.parquet'
        hist_hash=digest(historical.read_bytes())
        h=pd.read_parquet(historical,columns=['game_id','game_date','player_id','player_name','minutes','pts'])
        h=h[(h.game_date >= '2025-10-01') & (h.game_date <= '2026-06-30') & h.game_id.astype(str).str.fullmatch(r'002\d{7}')].copy()
        h['seconds']=np.rint((h.minutes-np.floor(h.minutes))*100)
        h['mins']=np.floor(h.minutes)+h.seconds/60
        badids=set(h.loc[h.duplicated(['player_id','game_id'],keep=False),'player_id'])
        h=h[(~h.player_id.isin(badids)) & (h.seconds>=0) & (h.seconds<60) & (h.mins>0) & (h.mins<=53) & (h.pts>=0)].copy()
        hist={}
        for name,z in h.groupby('player_name'):
            if z.player_id.nunique()!=1 or len(z)<10: continue
            key=norm(name)
            hist.setdefault(key,[]).append({'historical_name':name,'player_id':str(z.player_id.iloc[0]),'games':len(z),'minutes_sum':float(z.mins.sum()),'points_sum':int(z.pts.sum()),'rate':float(z.pts.sum()/z.mins.sum())})
        out['historical_sha256']=hist_hash
        prior=fetch('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261130&limit=100')
        prior_teams=set(); prior_counts=collections.Counter()
        for e in prior.get('events',[]):
            try:
                if w.parse(e['date']).astimezone(ZoneInfo('America/Los_Angeles')).date()!=dt.date(2026,11,30): continue
                comp=e['competitions'][0]
                if comp['status']['type']['state']!='post': continue
                for side in comp['competitors']:
                    key=str(side['team']['id']); prior_counts[key]+=1
                    prior_teams.add(key)
            except (KeyError,TypeError,ValueError,IndexError): continue
        out['prior_final_team_counts']=dict(prior_counts)
        schedule=fetch('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261201&limit=100')
        current_ids={}
        for e in schedule.get('events',[]):
            try:
                current_ids[str(e['id'])]={norm(x['team']['displayName'].split()[-1]):str(x['team']['id']) for x in e['competitions'][0]['competitors']}
            except (KeyError,IndexError,TypeError): continue
        games,reject=w.eligible_games(schedule,'nba',w.parse(reads[-1]['end_utc']));games=[g for g in games if w.parse(g['start']).astimezone(ZoneInfo('America/Los_Angeles')).date()==dt.date(2026,12,1)];out['schedule_rejects']=reject;out['eligible_games']=games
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
                    if not candidates_for_name or len(hist.get(norm(row['player']),[]))!=1:continue
                    latest=max(z['captured_at'] for z in candidates_for_name)
                    latest_rows=[z for z in candidates_for_name if z['captured_at']==latest]
                    if len({(z['name'],z['team'],z['minutes'],z['player_url']) for z in latest_rows})!=1:continue
                    src=latest_rows[0]
                    if norm(src['team']) not in nick:continue
                    tid=current_ids.get(str(game['event_id']),{}).get(norm(src['team']))
                    if not tid: continue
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
                        selected={'historical':hist[norm(row['player'])][0],'ticker':row['ticker'],'player':row['player'],'threshold':row['threshold'],'event_id':game['event_id'],'event_ticker':row['event_ticker'],'tip':game['start'],'source':src,'yes_ask':ya,'yes_size':ys,'no_ask':na,'no_size':ns,'mid':mid,'quote_receipt':request_stamps[row['ticker']]}
                        grouped[row['player_token']].append(selected)
                    except (KeyError,TypeError,ValueError,OverflowError):continue
                chosen=[sorted(z,key=lambda r:(abs(r['mid']-.5),r['ticker']))[0] for z in grouped.values()]
                seed=(140+int.from_bytes(hashlib.sha256(str(game['event_id']).encode()).digest()[:8],'big')) % (2**64)
                rng=np.random.default_rng(seed); G=np.exp(.08*rng.standard_normal(100000)-.5*.08**2)
                for z in sorted(chosen,key=lambda v:v['ticker']):
                    raw_minutes=z['source']['minutes']+4*rng.standard_normal(100000)
                    M=np.clip(raw_minutes,0,48)
                    V=rng.gamma(8,1/8,100000)
                    points=rng.poisson(z['historical']['rate']*M*G*V)
                    adjusted_minutes=np.clip(raw_minutes-8*(rng.random(100000)<.15),0,48)
                    adjusted_points=rng.poisson(z['historical']['rate']*adjusted_minutes*G*V)
                    adjusted_hits=int(np.sum(adjusted_points>=z['threshold']))
                    hits=int(np.sum(points>=z['threshold'])); prob=(hits+.5)/100001
                    adjusted_prob=(adjusted_hits+.5)/100001
                    z.update(p_adjusted=adjusted_prob, adjusted_hits=adjusted_hits, game_seed=seed, adjusted_screen=[side for side,p,a in [('yes',adjusted_prob,z['yes_ask']),('no',1-adjusted_prob,z['no_ask'])] if p>a+.07*a*(1-a)])
                    z.update(p_sim=prob,sim_hits=hits,n_sim=100000,mc_se=math.sqrt(prob*(1-prob)/100000))
                    z['screen']=[side for side,p,a in [('yes',prob,z['yes_ask']),('no',1-prob,z['no_ask'])] if p>a+.07*a*(1-a)]
                out['selections'].extend(chosen);ent['selected']=len(chosen)
            except Exception as e:ent['error']=type(e).__name__+': '+str(e)[:200]
    except Exception as e:out['errors'].append(type(e).__name__+': '+str(e)[:200])
    out['finished_utc']=now().isoformat();out['clock_valid']=abs((now()-start).total_seconds()-(time.monotonic()-mono))<=2
    if not out['clock_valid']:out['selections']=[];out['errors'].append('clock discontinuity')
    packed=json.dumps({'reads':reads,'source_rows':source if 'source' in locals() else [],'result':out},sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    with (H/'receipt.json.gz').open('xb') as fraw:
        with gzip.GzipFile(fileobj=fraw,mode='wb',mtime=0) as z:z.write(packed)
    out['receipt_sha256']=digest((H/'receipt.json.gz').read_bytes())
    (H/'summary.json').write_text(json.dumps(out,indent=2,sort_keys=True,allow_nan=False)+'\n')
    print(json.dumps({'eligible_games':len(out.get('eligible_games',[])),'source_rows':out.get('eligible_source_rows',0),'coverage':out['coverage'],'selected':len(out['selections']),'screens':sum(bool(x['screen']) for x in out['selections']),'errors':out['errors']}))

if __name__=='__main__':main()
