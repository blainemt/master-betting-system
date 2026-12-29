"""Read-only historical admission harvest. No model fitting or production writes."""
import hashlib
import json
import sqlite3
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from engine import parlay_rules as rules
from research.cal89.wave10_backtest import ROOT, load, load_live, numeric, date_of

DEST = ROOT / 'research/loop_runs/confident_picks_wave18_2026-10-28'


def main():
    DEST.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True) as c:
        c.row_factory = sqlite3.Row
        c.execute('BEGIN')
        rows, conflicts = load(c)
        forecasts = [dict(r) for r in c.execute('SELECT * FROM forecasts WHERE prob>=.89 ORDER BY id')]
        quota = dict(c.execute('SELECT * FROM oa_log ORDER BY id DESC LIMIT 1').fetchone())
        inventory = {t: c.execute(f'SELECT count(*) FROM {t}').fetchone()[0]
                     for t in ('forecasts', 'list_snapshots', 'pick_log')}
    live, coverage = load_live()
    rows += live
    archive = json.loads((ROOT/'research/cal89/results.json').read_text())
    rows += [dict(r, p=r.get('model_p'), ask=r.get('price'), date=date_of(r.get('start_utc')))
             for r in archive['rows'] if r['source'] == 'real_kalshi']
    receipts = []
    attempts = []
    # Only unresolved numeric qualifiers: outcomes never affect candidate selection.
    for r in rows:
        if not numeric(r) or r.get('y') is not None:
            continue
        a = dict(source=r['source'], source_id=r['source_id'], event_id=r.get('event_id'),
                 player=r.get('player'), result=None)
        if r.get('league') != 'nba' or not r.get('event_id'):
            a['reason'] = 'unsupported free grade mapping'; attempts.append(a); continue
        url = f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={r['event_id']}"
        a['url'] = url
        try:
            body = urllib.request.urlopen(url, timeout=20).read()
            j = json.loads(body)
            sha = hashlib.sha256(body).hexdigest()
            path = DEST / f"W3_espn_{r['event_id']}.json"
            path.write_bytes(body)
            receipts.append(dict(url=url, sha256=sha, path=str(path.relative_to(ROOT)),
                                 fetched_at=datetime.now(timezone.utc).isoformat()))
            competition = j['header']['competitions'][0]
            a['completed'] = competition['status']['type'].get('completed') is True
            a['event_matches'] = (str(competition['id']) == str(r['event_id']) and
                date_of(competition.get('date')) == r['date'])
            from models.harness import norm_name
            matches = []
            for team in j.get('boxscore', {}).get('players', []):
                for group in team.get('statistics', []):
                    for athlete in group.get('athletes', []):
                        if norm_name(athlete['athlete']['displayName']) == norm_name(r.get('player') or ''):
                            matches.append(dict(zip(group['keys'], athlete.get('stats') or [])))
            if not a['completed'] or not a['event_matches']:
                a['reason'] = 'event not final or identity/date mismatch'
            elif len(matches) != 1:
                a['reason'] = 'player absent or ambiguous; no DNP-to-win inference'
            elif r.get('market') != 'PROP:player_points':
                a['reason'] = 'unsupported stat mapping'
            else:
                actual = float(matches[0]['points'])
                a['actual'] = actual
                if actual == r['line']:
                    a['reason'] = 'push; not binary'
                else:
                    r['y'] = int(actual < r['line']) if r.get('selection') == 'under' else int(actual > r['line'])
                    r['grade_provenance'] = dict(url=url, sha256=sha, actual=actual)
                    a['result'] = r['y']; a['reason'] = 'ESPN final exact player/stat/line'
        except Exception as exc:
            a['reason'] = f'{type(exc).__name__}: {exc}'
        attempts.append(a)
    nights = defaultdict(list)
    for r in rows:
        nights[(r['source'], r.get('date', 'unknown'))].append(r)
    night_report = {}
    for k, rs in sorted(nights.items()):
        ns = [r for r in rs if numeric(r)]
        admitted = [r for r in rs if rules.admit(r)[0]]
        night_report['/'.join(k)] = dict(captures=len(rs), numeric_qualifiers=len(ns),
            numeric_graded=sum(type(r.get('y')) is int and r['y'] in (0, 1) for r in ns),
            full_admitted=len(admitted), full_admitted_graded=sum(type(r.get('y')) is int and r['y'] in (0, 1) for r in admitted))
    candidates = []
    for r in rows:
        if numeric(r):
            ok, reasons = rules.admit(r)
            candidates.append(dict(r, full_admitted=ok, exclusion_reasons=reasons))
    for r in forecasts:
        r.update(date=date_of(r['start_utc']), ask=None, admitted=False,
                 exclusion='No captured exact Kalshi targets6 contract/ask; study probability is not production admission evidence')
    baseline = json.loads((ROOT/'research/loop_runs/confident_picks_wave15_2026-10-28/W3_backtest.json').read_text())
    previous = {(r['source'], str(r.get('source_id'))) for r in baseline['rows']
                if rules.admit(r)[0] and type(r.get('y')) is int and r['y'] in (0, 1)}
    admitted = [r for r in candidates if r['full_admitted'] and type(r.get('y')) is int and r['y'] in (0, 1)]
    report = dict(status='NOT-READY', created_at=datetime.now(timezone.utc).isoformat(),
        filters=dict(model_min=.89, ask_min_exclusive=0, ask_max=.90, model_minus_ask_max=.15,
                     full_production_admission=True, model_source='our captured model probability only'),
        inventory=inventory, input_rows=len(rows), conflicts=conflicts, live_coverage=coverage,
        night_coverage=night_report, numeric_candidates=candidates, forecast_near_misses=forecasts,
        espn_grade_attempts=attempts, receipts=receipts, new_binary_grades=sum(a['result'] is not None for a in attempts),
        new_full_admitted_graded=sum((r['source'],str(r.get('source_id'))) not in previous for r in admitted),
        full_admitted_graded=len(admitted), admitted_nights=sorted({r['date'] for r in admitted}),
        odds_api_calls=0, odds_api_latest_logged=quota, orders=0,
        source_rows_sha256=hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest(),
        production_rules_sha256=hashlib.sha256((ROOT/'engine/parlay_rules.py').read_bytes()).hexdigest(),
        limitations=['No regenerated historical probabilities or reconstructed historical asks.',
          'Missing role confirmation cannot be filled from postgame starters or player appearance.',
          'Earliest contract selection and conflicting-grade exclusions inherited unchanged.',
          'Captured execution-price proxies retain their historical provenance limitations.',
          'Study forecasts without an exact contemporaneous Kalshi contract are excluded.',
          'No additional admitted night found; repeated audits are not new independent observations.'])
    (DEST/'W3_harvest.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:report[k] for k in ('input_rows','new_binary_grades','new_full_admitted_graded','full_admitted_graded','admitted_nights')}))
    print(json.dumps(attempts))


if __name__ == '__main__':
    main()
