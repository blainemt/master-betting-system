#!/usr/bin/env python3
"""P4 paper-only quote capture and sealed-window settlement grading; never places orders."""
import argparse, collections, datetime as dt, hashlib, json, math, os, sqlite3, sys, time, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
PT = ZoneInfo('America/Los_Angeles')
UTC = dt.timezone.utc
START = dt.datetime(2026, 11, 23, tzinfo=PT).astimezone(UTC)
END = dt.datetime(2026, 12, 22, tzinfo=PT).astimezone(UTC)
GRADE_AFTER = dt.datetime(2026, 12, 22, 16, tzinfo=UTC)
DB = '/workspace/master-betting/data/snapshots.db'

def parse(s):
    if not s: raise ValueError('missing timestamp')
    t = dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
    if t.tzinfo is None: raise ValueError('naive timestamp')
    return t.astimezone(UTC)

def select(rows, game, start):
    """Resolve latest pregame quote BEFORE filtering price, age and size."""
    by = collections.defaultdict(list); reasons = collections.Counter(); bad_tickers = set()
    for row in rows:
        r = dict(row)
        if r['league'] != 'nfl' or not (r['market'] or '').startswith('PROP:player_'):
            continue
        try:
            if not r['ticker'] or not r['kalshi_event'] or r['event_id'] != game or parse(r['start_utc']) != start:
                raise ValueError('identity')
            when = parse(r['fetched_at'])
        except (ValueError, TypeError):
            reasons['invalid_identity_or_time'] += 1
            if r['ticker']: bad_tickers.add(r['ticker'])
            continue
        if when >= start: continue
        by[r['ticker']].append((when, r))
    selected = []
    for ticker, quotes in sorted(by.items()):
        if ticker in bad_tickers:
            reasons['rejected_conflicting_ticker'] += 1; continue
        last = max(t for t, _ in quotes)
        latest = [r for t, r in quotes if t == last]
        # Identical data at the same time are harmless; differing data are ambiguous.
        keys = ('event_id', 'start_utc', 'kalshi_event', 'market', 'player', 'line', 'no_ask', 'no_ask_size')
        if len({tuple(r[k] for k in keys) for r in latest}) != 1:
            reasons['ambiguous_last_quote'] += 1; continue
        r = latest[0]
        age = (start-last).total_seconds()
        if age > 21600: reasons['stale'] += 1; continue
        try: ask = float(r['no_ask'])
        except (TypeError, ValueError): reasons['missing_price'] += 1; continue
        if not math.isfinite(ask) or not 0.90 <= ask < 0.98:
            reasons['outside_band'] += 1; continue
        selected.append({k: r[k] for k in ('ticker','kalshi_event','market','player','line','start_utc','fetched_at','no_ask','no_ask_size','event_id')})
    return selected, dict(reasons)

def exclusive_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    # Write a temp file and publish without overwriting an earlier capture.
    data = (json.dumps(obj, indent=2, sort_keys=True, allow_nan=False)+'\n').encode()
    tmp = path.parent / ('.tmp-%s-%s' % (os.getpid(), time.time_ns()))
    with open(tmp, 'xb') as f:
        f.write(data); f.flush(); os.fsync(f.fileno())
    try: os.link(tmp, path)
    except FileExistsError: pass
    # No deletion, including temp files: hard-link publishing leaves one small retained copy.

def capture(db=DB, directory=HERE/'captures', now=None, pregame_dir=HERE/'pregame'):
    now = now or dt.datetime.now(UTC)
    c = sqlite3.connect('file:'+str(db)+'?mode=ro', uri=True)
    c.row_factory = sqlite3.Row
    schedule = collections.defaultdict(set)
    for r in c.execute("SELECT DISTINCT event_id,start_utc FROM event_snapshot WHERE league='nfl' AND event_id IS NOT NULL AND start_utc IS NOT NULL"):
        try: st = parse(r['start_utc'])
        except (ValueError, TypeError): continue
        if START <= st < END and st <= now + dt.timedelta(hours=6) and str(r['event_id']).isdigit(): schedule[str(r['event_id'])].add(st)
    count = 0; conflicts = []
    for game, starts in sorted(schedule.items()):
        if len(starts) != 1: conflicts.append(game); continue
        start = next(iter(starts)); is_pregame = now < start
        path = (pregame_dir / (game + '-' + now.strftime('%Y%m%dT%H%M%S%fZ') + '.json')) if is_pregame else (directory / (game + '.json'))
        if path.exists(): continue
        q = "SELECT league,event_id,start_utc,ticker,kalshi_event,market,player,line,no_ask,no_ask_size,fetched_at FROM kalshi_ladder_snapshot WHERE event_id=?"
        rows = list(c.execute(q, (game,)))
        # At a pregame check, reject future-dated recorder rows.
        if is_pregame:
            safe=[]
            for row in rows:
                try:
                    if parse(row['fetched_at']) <= now: safe.append(row)
                except (ValueError, TypeError): pass
            rows=safe
        legs, reasons = select(rows, game, start)
        obj = {'protocol':'R101-P4', 'game':game, 'start_utc':start.isoformat(), 'captured_at':now.isoformat(), 'source':'recorder read-only', 'source_rows':len(rows), 'excluded':reasons, 'legs':legs}
        exclusive_json(path, obj); count += 1
    return {'checked_at':now.isoformat(),'games_in_scope':len(schedule),'new_captures':count,'conflicting_game_ids':conflicts}

def metrics(legs):
    if not legs: return {'n':0, 'hits':0, 'avg_ask':None, 'roi':None, 'lcb90_hit_minus_cost':None, 'sundays':0, 'go':False}
    n=len(legs); hits=sum(x['hit'] for x in legs); costs=[x['ask']+0.07*x['ask']*(1-x['ask']) for x in legs]
    ds=[x['hit']-v for x,v in zip(legs,costs)]; mean=sum(ds)/n
    clusters=collections.defaultdict(float)
    for x,d in zip(legs,ds): clusters[x['game']] += d-mean
    g=len(clusters); se=math.sqrt(g/(g-1)*sum(x*x for x in clusters.values()))/n if g>1 else None
    lcb=mean-1.2815515655*se if se is not None else None
    sundays=len({parse(x['start']).astimezone(PT).date().isoformat() for x in legs if parse(x['start']).astimezone(PT).weekday()==6})
    roi=(hits-sum(costs))/sum(costs)
    return {'n':n,'hits':hits,'games':g,'sundays':sundays,'avg_ask':sum(x['ask'] for x in legs)/n,'avg_cost':sum(costs)/n,'roi':roi,'hit_minus_cost':mean,'lcb90_hit_minus_cost':lcb,'statistical_gate_pass':n>=200 and sundays>=3 and roi>0 and lcb is not None and lcb>0, 'go':False, 'go_note':'Requires independent complete slate coverage and executable price/depth audit.'}

def fetch_event(ev):
    result={}; cursor=''
    while True:
        query=urllib.parse.urlencode({'event_ticker':ev,'limit':1000, **({'cursor':cursor} if cursor else {})})
        with urllib.request.urlopen('https://api.elections.kalshi.com/trade-api/v2/markets?'+query, timeout=30) as resp: data=json.load(resp)
        for m in data.get('markets',[]): result[m['ticker']]={'result':m.get('result'), 'status':m.get('status')}
        cursor=data.get('cursor') or ''
        if not cursor: return result

def grade(directory=HERE/'captures', now=None, fetch=fetch_event):
    now=now or dt.datetime.now(UTC)
    if now < GRADE_AFTER: raise RuntimeError('P4 window sealed; grading before 2026-12-22 16:00 UTC is forbidden')
    files=sorted(directory.glob('*.json')); captures=[]
    for f in files:
        raw=f.read_bytes(); d=json.loads(raw); d['_sha256']=hashlib.sha256(raw).hexdigest(); captures.append(d)
    if not captures: raise RuntimeError('no frozen game captures')
    unique={}; duplicate=[]
    for d in captures:
        st=parse(d['start_utc'])
        if not START <= st < END or not st <= parse(d['captured_at']) <= now: raise RuntimeError('invalid capture chronology')
        for x in d['legs']:
            v=dict(x,league='nfl')
            if len(select([v], d['game'], st)[0]) != 1: raise RuntimeError('invalid frozen leg')
            tk=x['ticker']
            if tk in unique: duplicate.append(tk)
            unique[tk]=(d,x)
    if duplicate: raise RuntimeError('duplicate ticker across games: '+','.join(duplicate[:5]))
    event_results={}; errors={}
    for ev in sorted({x['kalshi_event'] for d,x in unique.values()}):
        try: event_results[ev]=fetch(ev)
        except Exception as e: errors[ev]=str(e)
    unresolved=[]; legs=[]
    for tk,(d,x) in sorted(unique.items()):
        val=event_results.get(x['kalshi_event'],{}).get(tk,{})
        if val.get('status') not in ('settled','finalized') or val.get('result') not in ('yes','no'):
            unresolved.append({'ticker':tk,'settlement':val}); continue
        legs.append({'ticker':tk,'game':d['game'],'start':d['start_utc'],'market':x['market'],'ask':float(x['no_ask']), 'size':x['no_ask_size'], 'result':val['result'], 'status':val['status'], 'hit':int(val['result']=='no')})
    if errors or unresolved: return {'status':'BLOCKED','error_count':len(errors),'errors':errors,'unresolved':unresolved,'selected_count':len(unique),'grade':None}
    rec=[x for x in legs if x['market'].lower() in ('prop:player_receptions','prop:player_reception')]
    sized=[x for x in legs if isinstance(x['size'], (int,float)) and x['size']>0]
    return {'status':'COMPLETE','graded_at':now.isoformat(),'captures':[{'game':d['game'],'sha256':d['_sha256']} for d in captures], 'primary':metrics(legs),'receptions_exploratory':metrics(rec),'positive_size_diagnostic':metrics(sized),'legs':legs}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('action',choices=['capture','grade']); args=ap.parse_args()
    if args.action=='capture': out=capture()
    else: out=grade()
    print(json.dumps(out, indent=2, sort_keys=True))
    if args.action=='grade' and out['status']!='COMPLETE': sys.exit(2)
if __name__=='__main__': main()
