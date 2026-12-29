"""Reproducible cached ESPN study. Network is opt-in; no paid feeds or app imports."""
import argparse
import collections
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
from pathlib import Path
import time
import threading
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
CACHE = OUT / 'cache'
ET = ZoneInfo('America/New_York')
_LOCAL = threading.local()
_RATE_LOCK = threading.Lock()
_LAST_REQUEST = 0.


def utc(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')).astimezone(timezone.utc)


def get(url, path, refresh=False):
    """Only public ESPN hosts; calls, including failures, sleep >=0.2 seconds."""
    import requests
    global _LAST_REQUEST
    from urllib.parse import urlparse
    if urlparse(url).hostname not in {'site.api.espn.com', 'sports.core.api.espn.com'}:
        raise ValueError('ESPN hosts only')
    if path.exists() and not refresh:
        return json.loads(path.read_text())['data']
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        if not hasattr(_LOCAL, 'session'):
            _LOCAL.session = requests.Session()
        with _RATE_LOCK:
            time.sleep(max(0., .2-(time.monotonic()-_LAST_REQUEST)))
            _LAST_REQUEST=time.monotonic()
        response = _LOCAL.session.get(url, timeout=20)
        response.raise_for_status()
        data = response.json()
        envelope = dict(url=url, captured_at=datetime.now(timezone.utc).isoformat(), data=data)
        temp=path.with_suffix('.tmp')
        temp.write_text(json.dumps(envelope, separators=(',', ':')))
        temp.replace(path)
        return data
    finally:
        time.sleep(.2)


def prefetch():
    """Overlap response latency with three workers; global start rate <=5/sec."""
    from concurrent.futures import ThreadPoolExecutor
    todo=[e for e in schedules().values() if game(e)['final'] and e['season']['year']<=2026
          and not (CACHE/('odds_'+e['id']+'.json')).exists()]
    todo.sort(key=lambda e:e['date'])
    def fetch(e):
        eid=e['id']
        url=f'https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/{eid}/competitions/{eid}/odds'
        try:
            get(url,CACHE/('odds_'+eid+'.json'))
            return None
        except Exception as ex:
            return dict(event_id=eid,season=e['season']['year'],error=type(ex).__name__)
    errors=[]
    print('ESPN uncached games',len(todo),flush=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for i,error in enumerate(pool.map(fetch,todo),1):
            if error:errors.append(error)
            if i%100==0:print('fetched',i,'/',len(todo),'errors',len(errors),flush=True)
    (OUT/'fetch_errors.json').write_text(json.dumps(errors,indent=2))


def schedules():
    events = {}
    files = list((ROOT / 'data/raw/games_v2').glob('espn_nba_*.json'))
    files += list((ROOT / 'data/raw/nba_v2/scoreboard').glob('*.json'))
    for p in sorted(files):
        for e in json.loads(p.read_text()).get('events', []):
            if regular_event(e):
                events[e['id']] = e
    for p in sorted(CACHE.glob('schedule_??????.json')):
        for e in json.loads(p.read_text())['data'].get('events', []):
            if regular_event(e):
                events[e['id']] = e
    return events


def regular_event(e):
    """ESPN also tags All-Star and Cup championship events as season type 2."""
    c=e['competitions'][0]
    return (e.get('season',{}).get('type')==2 and c.get('type',{}).get('abbreviation')=='STD'
            and all(1<=int(t['team']['id'])<=30 for t in c['competitors']))


def number(v):
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def spread_number(value):
    # ESPN's 2022–23 close.pointSpread sometimes duplicates American price
    # (-110) instead of the handicap. American prices have magnitude >=100.
    v=number(value)
    return v if v is not None and abs(v)<100 else None


def quote(items):
    # Preregistered preference for labeled close, then fixed provider order.
    # ESPN's priority-0 provider 200 can instead contain live handicaps.
    def key(x):
        close=spread_number(x.get('pointSpread',{}).get('home',{}).get('close',{}).get('line'))
        if close is None:close=spread_number(x.get('homeTeamOdds',{}).get('close',{}).get('pointSpread',{}).get('american'))
        return (close is None,int(x.get('provider',{}).get('priority',999)),str(x.get('provider',{}).get('id','')))
    for q in sorted(items,key=key):
        home = q.get('homeTeamOdds', {})
        ps = q.get('pointSpread', {}).get('home', {})
        close = spread_number(ps.get('close', {}).get('line'))
        opening = spread_number(ps.get('open', {}).get('line'))
        if close is None:
            close = spread_number(home.get('close', {}).get('pointSpread', {}).get('american'))
            opening = spread_number(home.get('open', {}).get('pointSpread', {}).get('american'))
        explicit = close is not None
        if close is None:
            close = spread_number(home.get('current', {}).get('pointSpread', {}).get('american'))
        if close is None:
            close = spread_number(q.get('spread'))
            if close is not None:
                # Some ESPN summary formats give absolute spread; flags fix sign.
                if home.get('favorite') is True:
                    close = -abs(close)
                elif q.get('awayTeamOdds', {}).get('favorite') is True:
                    close = abs(close)
                elif close != 0:
                    continue  # ambiguous sign
        if close is not None:
            return dict(handicap=close, opening=opening if explicit else None,
                        book=q.get('provider', {}).get('id'),
                        closing_status='espn_labeled_close' if explicit else 'historical_current_proxy')
    return None


def game(e):
    c = e['competitions'][0]
    teams = {t['homeAway']: t for t in c['competitors']}
    status = c.get('status', e.get('status', {}))['type']
    complete = status.get('completed', False)
    return dict(id=e['id'], season=e['season']['year'], start=e['date'],
                date=utc(e['date']).astimezone(ET).date().isoformat(),
                home=teams['home']['team']['abbreviation'], away=teams['away']['team']['abbreviation'],
                final=complete, state=status.get('state'),
                home_score=float(teams['home']['score']) if complete else None,
                away_score=float(teams['away']['score']) if complete else None,
                margin=float(teams['home']['score'])-float(teams['away']['score']) if complete else None)


def collect(fetch=False):
    ev = schedules()
    openings = {}
    for e in ev.values():
        g = game(e)
        openings[g['season']] = min(openings.get(g['season'], g['date']), g['date'])
    rows = []
    counts = collections.defaultdict(collections.Counter)
    for i, e in enumerate(sorted(ev.values(), key=lambda e: e['date'])):
        g = game(e)
        if not g['final'] or g['season'] > 2026:
            continue
        is_early=(datetime.fromisoformat(g['date'])-datetime.fromisoformat(openings[g['season']])).days<21
        counts[g['season']]['schedule_final'] += 1
        counts[g['season']]['schedule_early' if is_early else 'schedule_rest'] += 1
        p = CACHE / ('odds_' + e['id'] + '.json')
        url = f"https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/{e['id']}/competitions/{e['id']}/odds"
        items = e['competitions'][0].get('odds', [])
        # Existing summary odds can fill coverage without any requests.
        summary = ROOT / 'data/raw/nba_v2/summary' / (e['id'] + '.json')
        if not items and summary.exists():
            items = json.loads(summary.read_text()).get('pickcenter', [])
        if not items and (fetch or p.exists()):
            try:
                items = get(url, p).get('items', [])
            except Exception as ex:
                counts[g['season']]['fetch_error'] += 1
                if counts[g['season']]['fetch_error'] <= 2:
                    print('ESPN fetch unavailable', g['season'], type(ex).__name__, flush=True)
        q = quote(items)
        if q:
            g.update(q)
            g.update(early=is_early,
                     source_url=url)
            if p.exists():
                raw=p.read_bytes()
                g.update(captured_at=json.loads(raw)['captured_at'],response_sha256=hashlib.sha256(raw).hexdigest())
            rows.append(g)
            counts[g['season']]['with_line'] += 1
            counts[g['season']]['lines_early' if is_early else 'lines_rest'] += 1
            counts[g['season']][q['closing_status']] += 1
            counts[g['season']]['opening_pairs'] += q['opening'] is not None
        else:
            counts[g['season']]['missing_line'] += 1
        if fetch and counts[g['season']]['schedule_final'] % 100 == 0:
            print('progress', g['season'], dict(counts[g['season']]), flush=True)
    return rows, {str(k):dict(v, opening_date=openings[k]) for k,v in sorted(counts.items())}


def bh(tests):
    valid = sorted([t for t in tests if t['p'] is not None], key=lambda t:t['p'])
    prev = 1.
    for rank in range(len(valid), 0, -1):
        t = valid[rank-1]
        prev = min(prev, t['p'] * len(valid) / rank)
        t['q'] = prev
        t['survived'] = prev <= .10
    return len(valid)


def analyze(rows):
    import numpy as np
    from scipy import stats
    tests, desc = [], {}
    groups = [('pooled', rows)] + [(str(y), [r for r in rows if r['season']==y]) for y in sorted({r['season'] for r in rows})]
    for season, rs in groups:
        desc[season] = {}
        periods = [[r for r in rs if r['early']==flag] for flag in (True, False)]
        for name, arr in zip(('early','rest'), periods):
            ats = [r for r in arr if r['margin']+r['handicap'] != 0]
            desc[season][name] = dict(n=len(arr), pushes=len(arr)-len(ats),
                mean_absolute_error=float(np.mean([abs(r['margin']+r['handicap']) for r in arr])) if arr else None)
        for side in ('favorite','home','big_favorite'):
            values=[]
            for name, arr in zip(('early','rest'),periods):
                arr=[r for r in arr if r['margin']+r['handicap'] != 0 and (side=='home' or r['handicap']!=0) and (side!='big_favorite' or abs(r['handicap'])>=8)]
                wins=sum((r['margin']+r['handicap']>0) if side=='home' or r['handicap']<0 else (r['margin']+r['handicap']<0) for r in arr)
                n=len(arr); rate=wins/n if n else None;values.append((wins,n))
                desc[season][name][side] = dict(n=n,wins=wins,rate=rate,complement_rate=1-rate if rate is not None else None)
                tests.append(dict(season=season,test=f'{side}_{name}_vs_half',n=[n],estimate=rate,
                    p=float(stats.binomtest(wins,n,.5).pvalue) if n else None,q=None,survived=False))
            (w1,n1),(w2,n2)=values
            p=None; delta=None
            if min(n1,n2)>=2:
                pooled=(w1+w2)/(n1+n2);var=pooled*(1-pooled)*(1/n1+1/n2);delta=w1/n1-w2/n2
                if var>0:p=float(2*stats.norm.sf(abs(delta/math.sqrt(var))))
            tests.append(dict(season=season,test=f'{side}_early_vs_rest',n=[n1,n2],estimate=delta,p=p,q=None,survived=False))
        for kind in ('absolute_error','absolute_movement'):
            vs = [[abs(r['margin']+r['handicap']) if kind=='absolute_error' else abs(r['handicap']-r['opening']) for r in arr if kind=='absolute_error' or r['opening'] is not None] for arr in periods]
            p=None;delta=None
            if min(map(len,vs))>=2:
                delta=float(np.mean(vs[0])-np.mean(vs[1]))
                raw=float(stats.ttest_ind(*vs,equal_var=False).pvalue)
                if math.isfinite(raw):p=raw
            tests.append(dict(season=season,test=kind+'_early_vs_rest',n=list(map(len,vs)),estimate=delta,p=p,q=None,survived=False))
    m=bh(tests)
    return dict(descriptive=desc,tests=tests,fdr_tests=m,survivors=[t for t in tests if t['survived']])


def report(result):
    lines=['# NBA early-season spreads results','',
           'Retrospective ESPN closing/current proxies; no independently timestamp-verified closes. Early = first 21 Eastern calendar days. Pushes excluded only from ATS. All available season and pooled tests share BH q=0.10. ATS must exceed 52.4% to beat -110. No trading promotion.', '',
           'Data validation: ESPN 2022–23 close.pointSpread can duplicate American prices (e.g. -110); reject magnitudes >=100 and use the available current handicap as a labeled proxy. Roster turnover: skipped; no validated pre-season continuity measure. Opening movement unavailable where same-source open/close fields are absent. Full schedules were cached from October onward; opening dates are the first regular-season events, not preseason calendar start. ESPN season type 2 also includes exhibitions: All-Star teams and Cup championship games are excluded. Missing quotes can bias results. Season labels use ending year. Current 2026–27 excluded from historical tests. Pooled and season tests overlap; complementary sides are descriptive, not duplicate tests.', '',
           '| Season | Opening | Final schedule N | Spread N | Early N | Rest N | Pushes |','|---|---|---:|---:|---:|---:|---:|']
    for y,c in result['coverage'].items():
        d=result['descriptive'].get(y,{});a=d.get('early',{});b=d.get('rest',{})
        lines.append(f"| {y} | {c['opening_date']} | {c['schedule_final']} | {c.get('with_line',0)} | {a.get('n',0)} | {b.get('n',0)} | {a.get('pushes',0)+b.get('pushes',0)} |")
    lines += ['',f"BH family: {result['fdr_tests']} available tests; survivors: {len(result['survivors'])}.", '', '| Season | Period | Side | N | ATS rate | Complement (dog/road) |','|---|---|---|---:|---:|---:|']
    for y,ds in result['descriptive'].items():
        for period,d in ds.items():
            for side in ('favorite','home','big_favorite'):
                v=d[side];lines.append(f"| {y} | {period} | {side} | {v['n']} | {v['rate']} | {v['complement_rate']} |")
    lines += ['', '| Season | Early mean absolute error | Rest mean absolute error |', '|---|---:|---:|']
    for y,d in result['descriptive'].items():
        lines.append(f"| {y} | {d['early']['mean_absolute_error']} | {d['rest']['mean_absolute_error']} |")
    lines += ['', '| Season | Test | N | Estimate (early − rest for comparisons) | p | q | Survived |','|---|---|---|---:|---:|---:|---|']
    for t in result['tests']:
        lines.append('| '+' | '.join(str(t[k]) for k in ('season','test','n','estimate','p','q','survived'))+' |')
    lines += ['', 'Reproduce: `python3 -m research.early_season_spreads.run` (offline); add `--fetch` to fill ESPN odds cache. `--paper-date 2026-10-21` refreshes that date, grades prior frozen entries, and records observations. Paper ledger is separate from player-prop pick_log because its identity/settlement schema is player-specific. Scheduler calls this explicit game-spread ledger with failures isolated.','']
    (OUT/'RESULTS.md').write_text('\n'.join(lines))


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--fetch',action='store_true');parser.add_argument('--rebuild',action='store_true');parser.add_argument('--paper-date');args=parser.parse_args()
    if args.fetch:
        prefetch()
    if not args.fetch and not args.rebuild and (OUT/'panel.json').exists() and (OUT/'results.json').exists():
        rows=json.loads((OUT/'panel.json').read_text())
        coverage=json.loads((OUT/'results.json').read_text())['coverage']
    else:
        rows,coverage=collect(False)
    result=analyze(rows);result.update(coverage=coverage,generated_at=datetime.now(timezone.utc).isoformat(),
        panel_sha256=hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest(),
        skipped_roster='No validated preseason roster continuity measure')
    (OUT/'panel.json').write_text(json.dumps(rows,indent=2))
    (OUT/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False));report(result)
    print(json.dumps(dict(coverage=coverage,tests=result['fdr_tests'],survivors=result['survivors']),indent=2),flush=True)
    if args.paper_date:
        from research.early_season_spreads.paper import run
        print(json.dumps(run(date=args.paper_date,force_retro=args.paper_date=='2026-10-21'),indent=2))


if __name__=='__main__':main()
