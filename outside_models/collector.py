"""Public-board collector. Capture time is our first observation, never backdated."""
import hashlib
import json
import urllib.request
import threading
import time
from datetime import datetime,timezone,timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
from .parsers import board,norm

ROOT=Path(__file__).resolve().parent.parent
RAW=ROOT/'data/raw/outside_models'
SOURCES={'sam_nba':('sam','nba','https://samthemodelman.smmodel.workers.dev/nba/index.html'),'sam_nfl':('sam','nfl','https://samthemodelman.smmodel.workers.dev/nfl/index.html'),'sasser_nfl':('sasser','nfl','https://davidsasser.com/nfl')}

_FETCH_LOCK=threading.Lock()
_LAST_FETCH=None
MIN_FETCH_SECONDS=2.0

class PublicRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if newurl not in {v[2] for v in SOURCES.values()}:
            raise ValueError('Redirect outside public board allowlist')
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def fetch(url):
    if url not in {v[2] for v in SOURCES.values()}:raise ValueError('Public board allowlist required')
    global _LAST_FETCH
    with _FETCH_LOCK:
        if _LAST_FETCH is not None:
            time.sleep(max(0,MIN_FETCH_SECONDS-(time.monotonic()-_LAST_FETCH)))
        try:
            opener=urllib.request.build_opener(PublicRedirect())
            with opener.open(urllib.request.Request(url,headers={'User-Agent':'master-betting/1.0 (+personal research)'}),timeout=20) as r:return r.read()
        finally:
            _LAST_FETCH=time.monotonic()

def at(s):return datetime.fromisoformat(s.replace('Z','+00:00'))

def freeze(app,capper,league,url,picks,stamp,sha):
    import edge_log
    import request_data
    legs=[];unmatched=0
    with app.db() as c:
        c.execute('BEGIN IMMEDIATE')
        events=[dict(r) for r in c.execute('SELECT * FROM events WHERE league=?',(league,))]
        for p in picks:
            found=[]
            for e in events:
                if at(e['start_utc'])<=stamp:continue
                if p.get('event_id'):
                    if str(e['event_id'])!=str(p['event_id']):continue
                else:
                    if norm(p['home']) not in {norm(e.get(k) or '') for k in ('home','home_abbr')} or norm(p['away']) not in {norm(e.get(k) or '') for k in ('away','away_abbr')}:continue
                    local=at(e['start_utc']).astimezone(ZoneInfo('America/New_York'))
                    if p.get('day') and p['day']!=local.strftime('%B ')+str(local.day):continue
                    if not p.get('day'):continue
                sides=[s for s in ('home','away') if norm(p['team']) in {norm(e.get(s) or ''),norm(e.get(s+'_abbr') or '')}]
                if len(sides)==1:found.append((e,sides[0]))
            if len(found)!=1:unmatched+=1;continue
            e,side=found[0];line=p['line']
            if c.execute('SELECT 1 FROM capper_picks WHERE capper=? AND event_id=? AND market=? AND selection=? AND line=?',(capper,e['event_id'],'SPREAD',side,line)).fetchone():continue
            now=stamp.isoformat();notes=json.dumps(dict(source_stamp=p.get('source_stamp'),model_line=p.get('model_line'),model_team=p.get('model_team'),edge=p.get('edge'),raw_sha256=sha,provenance='live first-seen capture; no observed ticket price'))
            c.execute("INSERT INTO capper_picks(created_at,capper,source_url,league,event_id,player,market,selection,line,price,stake_units,posted_at,result,notes) VALUES(?,?,?,?,?,?,'SPREAD',?,?,NULL,1,?,'pending',?)",(now,capper,url,league,e['event_id'],e[side],side,line,now,notes))
            quotes=request_data.quotes(c,e['event_id']).get(('SPREAD',''),[]);latest={}
            for q in quotes:
                if q.get('pregame') and at(q['fetched_at'])<=stamp and at(q['fetched_at'])<at(e['start_utc']) and q['line']==(line if q['selection']==side else -line):latest.setdefault((q['book'],q['selection']),q)
            probabilities=[];prices=[]
            from .score import implied
            for (book,selection),q in latest.items():
                if selection!=side:continue
                other=latest.get((book,'away' if side=='home' else 'home'))
                if not other or q['fetched_at']!=other['fetched_at'] or not q.get('price') or not other.get('price'):continue
                probabilities.append(implied(q['price'])/(implied(q['price'])+implied(other['price'])))
                prices.extend(dict(v) for v in (q,other))
            prob=sum(probabilities)/len(probabilities) if probabilities else None
            legs.append(dict(league=league,event_id=e['event_id'],player='',team=e[side],market='SPREAD',selection=side,line=line,start_utc=e['start_utc'],ranking_source='capper:'+capper,flags=['capper:'+capper,'outside_model'],venue='capper:'+capper,p_model=None,p_market=prob,p=prob,book_prices=prices,page='outside-models'))
    edge_log.log_legs(app,legs)
    app.slog('outside-models',f'{capper}/{league}: frozen={len(legs)} unmatched_or_started={unmatched}')
    return len(legs)

def run(app,now=None):
    fixed_now=now is not None
    now=now or datetime.now(timezone.utc);local=now.astimezone(ZoneInfo('America/Los_Angeles'))
    for key,(capper,league,url) in SOURCES.items():
        if league=='nba' and not 8<=local.hour<19:continue
        # Commit a claim before network I/O to serialize overlapping workers.
        with app.db() as c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute('SELECT v FROM meta WHERE k=?',('outside_models:'+key,)).fetchone();state=json.loads(row[0]) if row else {}
            if state.get('retry_after') and at(state['retry_after'])>now:continue
            interval=timedelta(minutes=90) if league=='nba' else timedelta(hours=6)
            if state.get('last_run') and now-at(state['last_run'])<interval:continue
            state['last_run']=now.isoformat()
            state['status']='running'
            c.execute('INSERT OR REPLACE INTO meta(k,v) VALUES(?,?)',('outside_models:'+key,json.dumps(state)))
        try:
            raw=fetch(url);captured=now if fixed_now else datetime.now(timezone.utc);sha=hashlib.sha256(raw).hexdigest();RAW.mkdir(parents=True,exist_ok=True)
            stem=key+'_'+captured.strftime('%Y%m%dT%H%M%S%fZ')
            (RAW/(stem+'.html')).write_bytes(raw)
            (RAW/(stem+'.json')).write_text(json.dumps(dict(source_url=url,sha256=sha,fetched_at=captured.isoformat(),first_seen_at=captured.isoformat(),timestamp_basis='collector observation; source publication time unverified')))
            picks=board(raw.decode('utf-8'),capper)
            if not picks:raise ValueError('No parseable picks on board')
            n=freeze(app,capper,league,url,picks,captured,sha)
            state.update(status='ok',raw_path=str(RAW/(stem+'.html')),raw_sha256=sha,parsed_last=len(picks),failures=0,retry_after=None,last_success=captured.isoformat(),frozen_last=n,frozen_total=state.get('frozen_total',0)+n,error=None)
        except Exception as ex:
            # Do not echo remote content, credentials or arbitrary exception bodies.
            state['status']='error';state['failures']=state.get('failures',0)+1;state['error']=type(ex).__name__
            if state['failures']>=3:state['retry_after']=(now+timedelta(hours=6)).isoformat()
            app.slog('outside-models-error',key+': '+type(ex).__name__)
        with app.db() as c:c.execute('INSERT OR REPLACE INTO meta(k,v) VALUES(?,?)',('outside_models:'+key,json.dumps(state)))

def view(app):
    with app.db() as c:states=[(r[0],json.loads(r[1])) for r in c.execute("SELECT k,v FROM meta WHERE k LIKE 'outside_models:%'")]
    body='<h2>Outside models</h2><p>Candidate inputs only. Capture time is first seen. <a href="/research/OUTSIDE_MODELS.md">Research report: research/OUTSIDE_MODELS.md</a></p>'
    for k,s in states:body+='<p>'+app.E(f"{k}: last run {s.get('last_run')}; frozen {s.get('frozen_total',0)}; failures {s.get('failures',0)}")+'</p>'
    path=ROOT/'data/iteration/outside_models.json'
    if path.exists():
        data=json.loads(path.read_text())
        for capper,status in data.get('go_status',{}).items():
            r=data.get('results',{}).get(capper+'/all/A',{})
            body+='<p>'+app.E(f"{capper}: {status}. Historical tier A: N={r.get('n',0)}, hit={r.get('hit_rate')}, ROI -110={r.get('roi_minus110')}, CLV beat={r.get('clv_beat_rate')}")+'</p>'
    else:body+='<p>Historical report not generated yet; NO-GO.</p>'
    return body
