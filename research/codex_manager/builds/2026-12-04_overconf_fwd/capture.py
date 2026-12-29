#!/usr/bin/env python3
"""Paper-only prospective capture. GET public feeds; never calls trading endpoints."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys
import time
import threading
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE / 'freeze'))
from recal import fit, predict
from nfl_served_p import p_yes_from_pmf, p_yes_from_quantiles, serve_nfl_leg

UTC = timezone.utc
PT = ZoneInfo('America/Los_Angeles')
BEGIN = datetime(2026, 12, 4, tzinfo=PT)
API = 'https://api.elections.kalshi.com/trade-api/v2'
ESPN = 'https://site.api.espn.com/apis/site/v2/sports/'
SPORTS = {'nba': 'basketball/nba', 'nhl': 'hockey/nhl', 'nfl': 'football/nfl', 'ncaab': 'basketball/mens-college-basketball'}
SERIES = {'nba': {'KXNBAPTS':'player_points','KXNBAREB':'player_rebounds','KXNBAAST':'player_assists','KXNBA3PT':'player_threes','KXNBAPRA':'player_points_rebounds_assists'},
          'nhl': {'KXNHLPTS':'player_points','KXNHLSOG':'player_shots_on_goal','KXNHLSHOTS':'player_shots_on_goal','KXNHLGOAL':'player_goals','KXNHLAST':'player_assists','KXNHLASSIST':'player_assists'},
          'nfl': {'KXNFLRECYDS':'player_reception_yds','KXNFLRSHYDS':'player_rush_yds','KXNFLREC':'player_receptions','KXNFLPASSYDS':'player_pass_yds'}, 'ncaab': {}}
ALIASES = {'NY':'NYK', 'UTAH':'UTA', 'GS':'GSW', 'SJ':'SJS', 'NJ':'NJD', 'TB':'TBL', 'SA':'SAS', 'NO':'NOP', 'WSH':'WAS', 'LA':'LA', 'LV':'LV'}
CAPTURES = HERE / 'forward_captures.jsonl'
COVERAGE = HERE / 'coverage.jsonl'
GRADES = HERE / 'forward_grades.jsonl'
IO_LOCK = threading.RLock()
SERVING = json.loads((HERE/'freeze/serving.json').read_text())


def now(): return datetime.now(UTC)
def stamp(x): return x.astimezone(UTC).isoformat()
def dt(x):
    if not isinstance(x, str): return None
    try:
        v = datetime.fromisoformat(x.replace('Z', '+00:00'))
        return v.astimezone(UTC) if v.tzinfo else None
    except ValueError: return None

def get(url):
    with urlopen(Request(url, headers={'User-Agent':'paper-prospective-capture/1.0', 'Accept':'application/json'}), timeout=20) as r:
        return json.load(r)

def append(path, rows):
    if not rows: return
    with IO_LOCK, path.open('a', encoding='utf-8') as f:
        for row in rows: f.write(json.dumps(row, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n')
        f.flush(); os.fsync(f.fileno())

def read_jsonl(path):
    if not path.exists(): return []
    with IO_LOCK, path.open(encoding='utf-8') as f: return [json.loads(line) for line in f if line.strip()]

def norm(s):
    s = re.sub(r'\b(jr|sr|iii|iv|ii)\b', '', (s or '').lower())
    return re.sub(r'[^a-z0-9]', '', s)

def canon(s): return ALIASES.get((s or '').upper(), (s or '').upper())

def schedule(sport, slate):
    # ESPN's date is Eastern, but our slate is Pacific: include both calendar days.
    d = datetime.fromisoformat(slate).date()
    out = {}
    for date in (d, d + timedelta(days=1)):
        url = ESPN + SPORTS[sport] + '/scoreboard?' + urlencode({'dates': date.strftime('%Y%m%d'), 'limit': 500})
        for e in get(url).get('events', []):
            t = dt(e.get('date'))
            if not t or t.astimezone(PT).date() != d: continue
            comps = e.get('competitions', [{}])[0].get('competitors', [])
            teams = {v.get('homeAway'):v.get('team', {}).get('abbreviation') for v in comps}
            if not teams.get('home') or not teams.get('away'): continue
            out[str(e['id'])] = {'id':str(e['id']), 'start_utc':stamp(t), 'state':e.get('status',{}).get('type',{}).get('state'),
                'status':e.get('status',{}).get('type',{}).get('name'), 'completed':bool(e.get('status',{}).get('type',{}).get('completed')), 'away':teams['away'], 'home':teams['home'], 'name':e.get('name'), 'source':url}
    return sorted(out.values(), key=lambda x:x['start_utc'])

def fetch_markets(series):
    cursor = ''; rows = []
    while True:
        q = {'series_ticker':series, 'status':'open', 'limit':1000}
        if cursor: q['cursor'] = cursor
        result = get(API + '/markets?' + urlencode(q))
        rows.extend(result.get('markets', []))
        nxt = result.get('cursor')
        if not nxt: break
        if nxt == cursor: raise ValueError('repeated market cursor')
        cursor = nxt
    return rows

def forecast_path(sport, slate):
    # v4 is the NFL served source; no inference from an unrelated date.
    names = [f'{sport}_{slate}_v4.json', f'{sport}_{slate}.json'] if sport == 'nfl' else [f'{sport}_{slate}.json']
    return next((ROOT/'data/predictions'/n for n in names if (ROOT/'data/predictions'/n).is_file()), None)

def training(issue, captures=None, grades=None):
    cutoff = issue.replace(hour=0, minute=0, second=0, microsecond=0)
    rows = [x for x in read_jsonl(HERE/'freeze/initial_training.jsonl') if dt(x['issue']) < cutoff and dt(x['grade']) < cutoff]
    cs = {x['capture_id']: x for x in (read_jsonl(CAPTURES) if captures is None else captures)}
    seen = set()
    for g in (read_jsonl(GRADES) if grades is None else grades):
        cid = g.get('capture_id'); r = cs.get(cid); gt = dt(g.get('graded_at_utc'))
        if cid in seen or not r or g.get('outcome') not in ('win','loss') or not gt or gt >= cutoff: continue
        it = dt(r.get('issue_utc')); start = dt(r.get('start_utc')); p = r.get('p_raw')
        if not it or not start or not it < start < gt or it >= cutoff or not isinstance(p,(float,int)) or not 0 < p < 1: continue
        rows.append({'sport':r['sport'], 'market':r['market'], 'side':r['side'], 'p':p, 'y':int(g['outcome']=='win')}); seen.add(cid)
    return rows

def event_for_market(m, games, slate):
    token = (m.get('event_ticker') or '').split('-')
    if len(token)<2 or token[1][:7].upper() != datetime.fromisoformat(slate).strftime('%y%b%d').upper(): return None
    code = token[1][7:].upper()
    hits = [g for g in games if canon(g['away'])+canon(g['home']) == ''.join(canon_code(code, g))]
    return hits[0] if len(hits)==1 else None

def canon_code(code, game):
    # Compare provider abbreviations on both sides, including known aliases.
    a, h = game['away'].upper(), game['home'].upper()
    for aa in {a, canon(a), *(k for k,v in ALIASES.items() if v == canon(a))}:
        for hh in {h, canon(h), *(k for k,v in ALIASES.items() if v == canon(h))}:
            if code == aa+hh: return (canon(a),canon(h))
    return ('?', '?')

def key(r): return (r['sport'],r['venue'],r['event_id'],r['player_id'],r['market'],r['side'],str(r['line']))

def build_rows(sport, slate, games, forecast, markets, issue, existing=()):
    """Pure matching/model logic. Counts exclusions without selecting on p or price."""
    counts = Counter(); rows = []; known = set(existing)
    players = defaultdict(list)
    for v in forecast.get('players',{}).values(): players[norm(v.get('display'))].append(v)
    train = training(issue); ns = Counter(x['sport'] for x in train); model = fit(train)
    generated = dt(forecast.get('generated'))
    if not generated or generated > issue: raise ValueError('forecast generated time absent or after decision')
    if forecast.get('model_version') != SERVING['forecast_model_versions'].get(sport): raise ValueError('forecast model version differs from frozen cohort')
    if not games or any(g['state'] != 'pre' or not dt(g['start_utc']) or dt(g['start_utc']) <= issue for g in games): raise ValueError('slate not fully pregame')
    for ser, ms in markets.items():
        mk = SERIES[sport][ser]
        for m in ms:
            if m.get('status') != 'active': continue
            g = event_for_market(m, games, slate)
            if not g: counts['event_unmatched_or_other_date'] += 1; continue
            counts['contracts_seen'] += 1
            title = m.get('yes_sub_title') or m.get('title') or ''
            name = title.split(':')[0].strip()
            candidates = [v for v in players.get(norm(name),[]) if canon(v.get('team')) in {canon(g['away']),canon(g['home'])}]
            if sport == 'nba': candidates = [v for v in candidates if str(v.get('event_id')) == g['id']]
            if sport == 'nfl':
                candidates = [v for v in candidates if [canon(t) for t in str(v.get('event_id','')).split('_')[-2:]] == [canon(g['away']),canon(g['home'])]]
            if len(candidates)!=1:
                counts['unmatched_or_ambiguous_player'] += 1; continue
            v = candidates[0]; prop = v.get('markets',{}).get(mk,{})
            built = dt(v.get('forecast_built_at'))
            if built and built > issue:
                counts['forecast_built_after_decision'] += 1; continue
            line = m.get('floor_strike')
            if m.get('strike_type') != 'greater' or not isinstance(line, (float,int)):
                counts['unsupported_strike'] += 1; continue
            if sport == 'nfl':
                if prop.get('quantiles'): py = p_yes_from_quantiles(prop['quantiles'],line); ps = 'quantiles'
                elif prop.get('pmf'): py = p_yes_from_pmf(prop['pmf'],line); ps = 'pmf'
                else: py = None; ps = None
            else:
                pmf=prop.get('pmf'); k=math.floor(line)+1; ps='pmf'
                py = min(1.,max(0.,sum(pmf[k:]))) if pmf and k>=0 else None
            if py is None or not math.isfinite(py) or not 0<=py<=1:
                counts['no_valid_model_probability'] += 1; continue
            for side in ('YES','NO'):
                p = serve_nfl_leg(py,side.lower(),source=ps,h=SERVING['nfl_haircut'])['model_p'] if sport=='nfl' else (py if side=='YES' else 1-py)
                r = {'sport':sport, 'slate':slate, 'venue':'kalshi', 'event_id':g['id'], 'event_name':g['name'], 'event_ticker':m['event_ticker'],
                     'player':name, 'forecast_player':v.get('display'), 'player_id':str(v.get('athlete_id') or norm(name)), 'team':v.get('team'),
                     'market':mk, 'line':line, 'side':side, 'ticker':m['ticker'], 'p_raw':p,
                     'p_recal':predict(p,sport,mk,side,model) if 0<p<1 and ns[sport]>=100 else None,
                     'recal_status':'ok' if 0<p<1 and ns[sport]>=100 else ('cold_start' if ns[sport]<100 else 'boundary_probability'),
                     'train_sport_n':ns[sport], 'train_cutoff_utc':stamp(issue.replace(hour=0,minute=0,second=0,microsecond=0)),
                     'issue_utc':stamp(issue), 'capture_utc':stamp(issue), 'start_utc':g['start_utc'], 'schedule_source':g['source'],
                     'forecast_generated_utc':stamp(generated), 'forecast_player_built_utc':stamp(built) if built else None, 'market_source':API+'/markets?series_ticker='+ser, 'nfl_haircut':SERVING['nfl_haircut'] if sport=='nfl' else None, 'forecast_model_version':forecast.get('model_version'), 'p_source':('models.nfl_served_p:'+ps if sport=='nfl' else 'forecast_pmf_tail:pool.py'),
                     'market_rules_primary':m.get('rules_primary'), 'market_rules_secondary':m.get('rules_secondary'), 'strike_type':m.get('strike_type'),
                     'main_line':None, 'main_line_source':None, 'main_line_observed_utc':None}
                k = key(r)
                if k in known: counts['duplicate_exact_contract'] += 1; continue
                r['capture_id'] = hashlib.sha256(json.dumps([*k,r['issue_utc']],separators=(',',':')).encode()).hexdigest()
                known.add(k); rows.append(r)
                if r['recal_status']!='ok': counts[r['recal_status']] += 1
    counts['captured_rows'] = len(rows)
    return rows, dict(counts)

def already_done():
    return ({(x['sport'],x['slate']) for x in read_jsonl(COVERAGE) if x.get('terminal')} | {(x['sport'],x['slate']) for x in read_jsonl(CAPTURES)})

def capture_slate(sport, slate, initial_games):
    started = now(); first = dt(initial_games[0]['start_utc'])
    report = {'sport':sport,'slate':slate,'target_utc':stamp(first-timedelta(hours=1)), 'attempt_started_utc':stamp(started),
              'initial_games':initial_games, 'terminal':True, 'missed_games':[], 'source_errors':{}, 'aliases':ALIASES}
    if started > first-timedelta(hours=1)+timedelta(minutes=5):
        report.update(status='missed_decision_window',missed_games=[g['id'] for g in initial_games]); append(COVERAGE,[report]); return
    if started >= first or any(g['state']!='pre' for g in initial_games):
        report.update(status='missed_already_started',missed_games=[g['id'] for g in initial_games]); append(COVERAGE,[report]); return
    path=forecast_path(sport,slate)
    if not path or not SERIES[sport]:
        report.update(status='no_forecast_or_supported_contract_source',missed_games=[g['id'] for g in initial_games]); append(COVERAGE,[report]); return
    raw=path.read_bytes(); forecast=json.loads(raw); markets={}; observed={}
    for ser in SERIES[sport]:
        try:
            markets[ser]=fetch_markets(ser); observed[ser]=stamp(now())
        except Exception as e: report['source_errors'][ser]=f'{type(e).__name__}: {e}'
    try: final_games=schedule(sport,slate)
    except Exception as e:
        report.update(status='schedule_recheck_failed',error=str(e),missed_games=[g['id'] for g in initial_games]); append(COVERAGE,[report]); return
    issue=now(); report['decision_utc']=stamp(issue); report['final_games']=final_games
    if not final_games or issue > first-timedelta(hours=1)+timedelta(minutes=10) or issue >= min(dt(g['start_utc']) for g in final_games) or any(g['state']!='pre' for g in final_games):
        report.update(status='missed_or_changed_schedule',missed_games=[g['id'] for g in initial_games]); append(COVERAGE,[report]); return
    report['start_changes']=[{'id':g['id'],'was':old['start_utc'],'now':g['start_utc']} for g in final_games for old in initial_games if g['id']==old['id'] and g['start_utc']!=old['start_utc']]
    report['forecast_path']=str(path.relative_to(ROOT)); report['forecast_sha256']=hashlib.sha256(raw).hexdigest()
    report['market_snapshot_started_utc']=stamp(started); report['market_snapshot_completed_utc']=stamp(issue); report['series_observed_utc']=observed; report['decision_late_seconds']=(issue-(first-timedelta(hours=1))).total_seconds()
    try:
        rows, counts = build_rows(sport,slate,final_games,forecast,markets,issue,{key(r) for r in read_jsonl(CAPTURES)})
        write_time=now()
        if write_time >= min(dt(g['start_utc']) for g in final_games) or write_time.date()!=issue.date(): raise ValueError('calculation finished after start or UTC day changed')
        for r in rows:
            r['capture_utc']=stamp(write_time)
            r['forecast_sha256']=report['forecast_sha256']; r['forecast_path']=report['forecast_path']; r['target_utc']=report['target_utc']; r['market_observed_utc']=observed[r['ticker'].split('-')[0]]
        append(CAPTURES, rows)
        captured={r['event_id'] for r in rows}; report.update(status='partial' if report['source_errors'] or len(captured)<len(final_games) else 'captured', counts=counts,
             missed_games=[g['id'] for g in final_games if g['id'] not in captured], captured_by_game=dict(Counter(r['event_id'] for r in rows)))
    except Exception as e: report.update(status='capture_error',error=f'{type(e).__name__}: {e}',missed_games=[g['id'] for g in final_games])
    append(COVERAGE,[report]); print(json.dumps({'coverage':report},sort_keys=True),flush=True)

def run_loop():
    last_grade = 0; grade_thread = None
    while True:
        t=now(); done=already_done(); nexts=[]
        if t < BEGIN.astimezone(UTC): time.sleep(60); continue
        slate=t.astimezone(PT).date().isoformat()
        for sport in SPORTS:
            if (sport,slate) in done: continue
            try: games=schedule(sport,slate)
            except Exception as e: print(f'{stamp(now())} schedule {sport} error: {e}',flush=True); continue
            if not games: continue
            target=dt(games[0]['start_utc'])-timedelta(hours=1)
            if now() >= target:
                try: capture_slate(sport,slate,games)
                except Exception as e:
                    append(COVERAGE,[{'sport':sport,'slate':slate,'terminal':True,'status':'capture_exception','error':f'{type(e).__name__}: {e}','missed_games':[g['id'] for g in games],'recorded_utc':stamp(now())}])
                    print(f'{stamp(now())} capture {sport} error: {type(e).__name__}: {e}',flush=True)
            else: nexts.append((stamp(target),sport,slate))
        print(json.dumps({'checked_utc':stamp(now()),'next_capture_times':sorted(nexts)},sort_keys=True),flush=True)
        if time.monotonic()-last_grade >= 1800 and (grade_thread is None or not grade_thread.is_alive()):
            def grade_worker():
                try:
                    import grade
                    grade.grade_once()
                except Exception as e: print(f'{stamp(now())} grade error: {type(e).__name__}: {e}',flush=True)
            grade_thread=threading.Thread(target=grade_worker,daemon=True); grade_thread.start(); last_grade=time.monotonic()
        time.sleep(120)

if __name__ == '__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--loop',action='store_true'); args=parser.parse_args()
    if args.loop: run_loop()
    else: parser.error('use --loop')
