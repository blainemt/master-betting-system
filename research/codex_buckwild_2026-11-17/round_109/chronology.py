#!/usr/bin/env python3
"""R109: quote-only, post-24h P4 chronology audit. Never reads outcomes."""
import collections, datetime as dt, hashlib, importlib.util, json, sqlite3, sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
R101 = BASE.parent / 'round_101'
SCHEDULE = BASE.parent / 'round_106' / 'coverage_result.json'
spec = importlib.util.spec_from_file_location('r101_p4', R101 / 'p4.py')
p4 = importlib.util.module_from_spec(spec); spec.loader.exec_module(p4)
FIELDS = ('ticker','kalshi_event','market','player','line','start_utc','fetched_at','no_ask','no_ask_size','event_id')
QUERY = 'SELECT league,event_id,start_utc,ticker,kalshi_event,market,player,line,no_ask,no_ask_size,fetched_at FROM kalshi_ladder_snapshot WHERE event_id=?'

def key(leg):
    return tuple(leg[k] for k in FIELDS)

def validate_capture(obj, game, start, now, pregame=False):
    if obj['protocol'] != 'R101-P4' or str(obj['game']) != game or p4.parse(obj['start_utc']) != start:
        raise ValueError('protocol/game/start mismatch')
    at = p4.parse(obj['captured_at'])
    if at > now or (at >= start if pregame else at < start):
        raise ValueError('invalid capture clock')
    legs = obj['legs']
    if not isinstance(legs, list) or len({x['ticker'] for x in legs}) != len(legs):
        raise ValueError('invalid/duplicate legs')
    for x in legs:
        if p4.parse(x['fetched_at']) > at:
            raise ValueError('quote after receipt')
        if len(p4.select([dict(x, league='nfl')], game, start)[0]) != 1:
            raise ValueError('invalid selected leg')
    return legs

def audit(game, start, now, capture_dir, pregame_dir, db):
    if now < start + dt.timedelta(hours=24):
        raise ValueError('24-hour guard')
    out = {'protocol':'R109-P4-CHRONO','game':game,'start_utc':start.isoformat(),'audited_at':now.isoformat()}
    path = capture_dir / (game + '.json')
    if not path.is_file(): return dict(out,status='missing_capture')
    try:
        raw = path.read_bytes(); frozen = validate_capture(json.loads(raw), game, start, now)
        out['capture_sha256'] = hashlib.sha256(raw).hexdigest()
    except (ValueError, KeyError, TypeError, OSError) as e:
        return dict(out,status='invalid_capture',error=str(e))
    proof = set(); invalid = 0; valid = 0
    for f in sorted(pregame_dir.glob(game + '-*.json')):
        try:
            obj = json.loads(f.read_bytes()); legs = validate_capture(obj, game, start, now, pregame=True)
            proof.update(key(x) for x in legs); valid += 1
        except (ValueError, KeyError, TypeError, OSError): invalid += 1
    try:
        c = sqlite3.connect('file:'+str(db)+'?mode=ro',uri=True); c.row_factory=sqlite3.Row
        try: rows = list(c.execute(QUERY,(game,)))
        finally: c.close()
        current, reasons = p4.select(rows,game,start)
    except (sqlite3.Error, ValueError, TypeError, KeyError) as e:
        return dict(out,status='database_error',error=str(e))
    old={x['ticker']:key(x) for x in frozen}; new={x['ticker']:key(x) for x in current}
    added=sorted(new.keys()-old.keys()); removed=sorted(old.keys()-new.keys())
    changed=sorted(t for t in old.keys() & new.keys() if old[t]!=new[t])
    missing_proof=sorted(t for t,v in old.items() if v not in proof)
    return dict(out,status='audited',frozen_count=len(old),current_count=len(new),added=len(added),removed=len(removed),changed=len(changed),missing_pregame_proof=len(missing_proof),valid_pregame_receipts=valid,invalid_pregame_receipts=invalid,current_exclusions=reasons,examples={'added':added[:5],'removed':removed[:5],'changed':changed[:5],'missing_pregame_proof':missing_proof[:5]})

def run(now=None, schedule=SCHEDULE, capture_dir=R101/'captures', pregame_dir=R101/'pregame', db=p4.DB, out_dir=BASE/'audits'):
    now=now or dt.datetime.now(dt.timezone.utc)
    schedule_data=json.loads(Path(schedule).read_bytes()); games=schedule_data['games']; seen=set(); due=[]
    for item in games:
        game=str(item['game']); start=p4.parse(item['start_utc'])
        if game in seen: raise ValueError('duplicate game in schedule')
        seen.add(game)
        if now >= start+dt.timedelta(hours=24): due.append((game,start))
    written=0
    for game,start in due:
        dest=out_dir/(game+'.json')
        if dest.exists(): continue
        result=audit(game,start,now,capture_dir,pregame_dir,db)
        # p4.exclusive_json publishes a hard link without removing any files.
        p4.exclusive_json(dest,result); written+=1
    return {'checked_at':now.isoformat(),'schedule_sha256':hashlib.sha256(Path(schedule).read_bytes()).hexdigest(),'schedule_games':len(games),'due_games':len(due),'new_audits':written,'last_start_utc':max(p4.parse(x['start_utc']) for x in games).isoformat()}

if __name__=='__main__': print(json.dumps(run(),sort_keys=True))
