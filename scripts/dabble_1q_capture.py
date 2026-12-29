#!/usr/bin/env python3
"""Public pregame snapshots. Stop daemon with kill $(cat data/nba_1q/capture.pid).

Bugs QA-0750 #2 (Dec 23 2026): persistent HTTP 403s (Cloudflare "Attention Required" block on
api.dabble.com) used to be printed as a bare repr every 20 min with no backoff and no status.
Now 403s (and other failures) back off exponentially, every attempt writes a structured JSON
status line, and the current state is kept in data/nba_1q/capture_status.json. Creating
data/nba_1q/capture.pause makes the loop skip fetches (clean pause) without stopping it.
"""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import argparse, fcntl, json, os, re, time, urllib.error
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from feeds.dabble_board import _get, API
OUT=ROOT/'data/nba_1q'
def instant(s): return datetime.fromisoformat(s.replace('Z','+00:00'))
def parse(data, now):
    rows=[]
    for e in data.get('data',[]):
        start=e.get('advertisedStart')
        if not start or instant(start)<=now or e.get('actualStart'): continue
        if str(e.get('status','open')).lower() not in ('open','scheduled','not_started','prematch'): continue
        markets={m['id']:m for m in e.get('markets',[]) if 'first-quarter-' in m.get('resultingType','')}
        prices={p['selectionId']:p for p in e.get('prices',[])}
        for s in e.get('selections',[]):
            p=prices.get(s['id'],{}); m=markets.get(p.get('marketId'))
            if not m: continue
            raw=m['resultingType']; match=re.match(r'(.+)\s+([\d.]+)\s+(over|under)$',s.get('name',''),re.I)
            if not match: continue
            player=re.sub(r'\s+'+re.escape(raw)+r'$','',match[1],flags=re.I).strip()
            rows.append(dict(captured_at=now.isoformat(),fixture_id=e['id'],game=e.get('name'),start_utc=start,player=player,stat=raw.removeprefix('first-quarter-'),line=float(match[2]),side=match[3].lower(),price=p.get('price'),raw_market=m,raw_selection=s,raw_price=p))
    return rows

def last_pregame(rows):
    """Last snapshot per fixture/player/stat/side (old strikes are superseded)."""
    latest={}; selected={}
    for r in rows:
        if instant(r['captured_at'])>=instant(r['start_utc']): continue
        k=tuple(r[x] for x in ('fixture_id','player','stat','side'))
        ts=instant(r['captured_at'])
        if k not in latest or ts>latest[k]:
            latest[k]=ts; selected[k]={r['line']:r}
        elif ts==latest[k]: selected[k][r['line']]=r
    return [dict(r,is_last_pregame=True) for strikes in selected.values() for r in strikes.values()]

def grade(rows, finals):
    """Finals keyed (fixture_id, player, stat); missing actuals stay pending."""
    out=[]
    for r in last_pregame(rows):
        actual=finals.get((r['fixture_id'],r['player'],r['stat']))
        result='pending' if actual is None else 'push' if actual==r['line'] else 'hit' if ((actual>r['line'])==(r['side']=='over')) else 'miss'
        out.append(dict(r,actual=actual,result=result))
    return out

def capture():
    OUT.mkdir(parents=True,exist_ok=True)
    now=datetime.now(timezone.utc); comps=_get(API+'/competitions/active',timeout=REQUEST_TIMEOUT)['data']['activeCompetitions']; rows=[]
    for c in comps:
        if str(c.get('code','')).upper()!='NBA': continue
        time.sleep(1.1)
        obj=_get(f"{API}/frontend-api/competitions/{c['id']}/sport-fixtures",timeout=REQUEST_TIMEOUT)
        rows+=parse(obj,datetime.now(timezone.utc))
        raw=OUT/'raw'; raw.mkdir(exist_ok=True)
        (raw/(now.strftime('%Y%m%dT%H%M%SZ')+'_'+str(c['id'])+'.json')).write_text(json.dumps(obj))
    # Partition by each row's actual capture time: a fetch can cross Pacific midnight.
    dest=OUT/'lines'; dest.mkdir(exist_ok=True)
    groups={}
    for r in rows:
        groups.setdefault(_day(instant(r['captured_at'])),[]).append(r)
    if not groups:
        groups[_day(datetime.now(timezone.utc))]=[]
    for day,dayrows in groups.items():
        path=dest/(day+'.jsonl')
        with path.open('a') as f:
            for r in dayrows: f.write(json.dumps(r)+'\n')
        allrows=[json.loads(x) for x in path.read_text().splitlines() if x.strip()]
        (dest/(day+'_last_pregame.json')).write_text(json.dumps(last_pregame(allrows),indent=2))
        entry=dict(at=now.isoformat(),rows=len(dayrows),path=str(path))
        if not dayrows:
            entry.update(event='capture_empty',reason='no open pregame first-quarter markets')
        print(json.dumps(entry),flush=True)
    return len(rows)

REQUEST_TIMEOUT=30
def _day(t): return t.astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()

BASE_SLEEP=1200          # normal loop cadence (unchanged)
BACKOFF_BASE=1200       # first failure waits one cadence
BACKOFF_CAP=6*3600      # never wait more than 6 h between attempts while failing
ALERT_AFTER=3           # consecutive failures before status level becomes "alert"

def _status_line(event, **kw):
    row=dict(at=datetime.now(timezone.utc).isoformat(),event=event,**kw)
    print(json.dumps(row),flush=True)
    return row

def _write_status(row):
    try:
        tmp=OUT/'capture_status.json.tmp'
        tmp.write_text(json.dumps(row,indent=1)); os.replace(tmp,OUT/'capture_status.json')
    except Exception:
        pass

def backoff_seconds(consecutive_failures, base=BACKOFF_BASE, cap=BACKOFF_CAP):
    if consecutive_failures<=0: return base
    return min(cap, base*2**min(consecutive_failures-1, 20))

def classify_error(e):
    if isinstance(e, urllib.error.HTTPError):
        kind='http_%d'%e.code
        server=None
        try: server=e.headers.get('Server') if e.headers else None
        except Exception: pass
        return kind, dict(http_status=e.code, reason=str(e.reason), server=server)
    return type(e).__name__, dict(error=repr(e)[:300])

class LoopState:
    def __init__(self):
        self.consecutive_failures=0; self.consecutive_403=0; self.next_attempt=0.0
        self.last_success=None; self.alerted=False

def loop_step(state, now_epoch=None, capture_fn=None, in_window=None):
    """One loop iteration. Returns seconds to sleep before the next iteration."""
    capture_fn = capture_fn or capture
    now_epoch = time.time() if now_epoch is None else now_epoch
    now=datetime.now(ZoneInfo('America/Los_Angeles')); minute=now.hour*60+now.minute
    off_hours=not (600<=minute<=1170)
    if in_window is None:
        # CoS-099: pregame markets also exist overnight and before morning games.
        # Keep capturing at the same low rate; pause and failure backoff still apply.
        in_window=True
    else:
        off_hours=False
    if (OUT/'capture.pause').exists():
        _write_status(_status_line('paused', reason='capture.pause present', consecutive_failures=state.consecutive_failures))
        return BASE_SLEEP
    if not in_window:
        _write_status(_status_line('off_hours', reason='capture window disabled by caller', day=_day(now),
                                   last_success=state.last_success, consecutive_failures=state.consecutive_failures))
        return BASE_SLEEP
    if now_epoch < state.next_attempt:
        _status_line('backoff_skip', retry_in_s=int(state.next_attempt-now_epoch),
                     consecutive_failures=state.consecutive_failures, consecutive_403=state.consecutive_403)
        return BASE_SLEEP
    try:
        captured=capture_fn()
    except Exception as e:
        state.consecutive_failures+=1
        kind, info = classify_error(e)
        if kind=='http_403': state.consecutive_403+=1
        else: state.consecutive_403=0
        wait = backoff_seconds(state.consecutive_failures)
        state.next_attempt = now_epoch + wait
        level = 'alert' if state.consecutive_failures>=ALERT_AFTER else 'warning'
        row = _status_line('capture_failed', level=level, kind=kind, consecutive_failures=state.consecutive_failures,
                           consecutive_403=state.consecutive_403, next_attempt_in_s=wait, last_success=state.last_success,
                           hint=('Dabble API returning 403 (Cloudflare block); backing off' if kind=='http_403' else None), **info)
        _write_status(row)
        return BASE_SLEEP
    recovered = state.consecutive_failures>0
    state.consecutive_failures=0; state.consecutive_403=0; state.next_attempt=0.0; state.alerted=False
    state.last_success=datetime.now(timezone.utc).isoformat()
    details={}
    if isinstance(captured,int): details['rows']=captured
    if recovered:
        _write_status(_status_line('capture_recovered', last_success=state.last_success,**details))
    elif off_hours or captured==0:
        _write_status(_status_line('capture_heartbeat', last_success=state.last_success, off_hours=off_hours,
                                   day=_day(datetime.now(timezone.utc)),**details))
    else:
        _write_status(dict(at=state.last_success, event='capture_ok', last_success=state.last_success,**details))
    return BASE_SLEEP

def sleep_until_next_cycle(delay, now=None):
    # Wake just after Pacific midnight so the new day file starts promptly.
    now=datetime.now(ZoneInfo('America/Los_Angeles')) if now is None else now.astimezone(ZoneInfo('America/Los_Angeles'))
    midnight=datetime.combine(now.date()+timedelta(days=1),datetime.min.time(),tzinfo=ZoneInfo('America/Los_Angeles'))
    remaining=midnight.timestamp()-now.timestamp()
    return min(delay,max(1.0,remaining+1.0))

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--loop',action='store_true'); args=ap.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/'capture.lock').open('w') as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: return
        if not args.loop:
            try: capture(); return 0
            except Exception as e:
                kind, info = classify_error(e)
                _status_line('capture_failed', level='warning', kind=kind, **info)
                return 3 if kind=='http_403' else 1
        (OUT/'capture.pid').write_text(str(os.getpid()))
        state=LoopState()
        while True:
            time.sleep(sleep_until_next_cycle(loop_step(state)))
if __name__=='__main__': main()
