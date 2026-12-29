"""Read-only, prequential calibration of the model probabilities actually issued.

All three graded stores are inventoried. Model-source rows are scored; market
copies/blends, post-start issues, pushes and voids are counted and excluded.
Earliest issue per sport/event/player/market/side/line/venue is retained across
sources. Calibration can use only grades timestamped before the issue date.
"""
import json
import math
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import numpy as np
from models.harness import norm_name
from models.sport_priors.core import fit_cdf, transform
from models.sport_priors.validation import metrics, kalshi_cost, cluster_interval
OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
SPORTS = {'nhl','nfl','cfb','ncaaf'}


def timestamp(s):
    try:
        d = datetime.fromisoformat(s.replace('Z','+00:00'))
        return d.astimezone(timezone.utc) if d.tzinfo else None
    except (AttributeError, ValueError, TypeError):
        return None


def american(x):
    try:
        x = float(x)
        return 100/(100+x) if x > 1 else -x/(100-x) if x < -1 else None
    except (ValueError, TypeError):
        return None


def source_ok(r):
    if r.get('ranking_source') in ('paper_leads', 'paper:pinnacle_vs_dabble'):
        return False
    try:
        meta = json.loads(r.get('entry_snapshot_json') or '{}')
    except (ValueError, TypeError):
        return False
    return not isinstance(meta, dict) or meta.get('prob_source') in (None, 'model')


def load():
    conn = sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True, timeout=60)
    conn.row_factory = sqlite3.Row
    events = {r['event_id']: dict(r) for r in conn.execute('select * from events')}
    excluded, inventory = Counter(), Counter()
    collected = []

    def add(r):
        sport = r.get('sport', '').lower()
        if sport not in SPORTS:
            return
        inventory[sport+':'+r['source']] += 1
        if r.get('result') not in ('win', 'loss'):
            excluded['push_void_ungraded'] += 1
            return
        if r.get('actual') is not None and r.get('line') is not None and r['market'].startswith('player_') and r['actual']==r['line']:
            excluded['incorrectly_graded_push'] += 1
            return
        p = r.get('p')
        if p is None or not 0 < p < 1 or not r.get('model_source', True):
            excluded['missing_or_non_model_probability'] += 1
            return
        issue, start = timestamp(r.get('issued')), timestamp(r.get('start'))
        if issue is None or start is None or issue >= start:
            excluded['missing_time_or_not_pregame'] += 1
            return
        r.update(sport='cfb' if sport == 'ncaaf' else sport, y=int(r['result']=='win'), day=issue.date().isoformat())
        r['key'] = (sport, r['event'], norm_name(r.get('player') or ''), r['market'], r['side'], r.get('line'), r['venue'])
        collected.append(r)

    for row in conn.execute("select p.*, e.start_utc as event_start from pick_log p left join events e using(event_id) where p.league in ('nhl','nfl','cfb','ncaaf') and p.result is not null order by p.shown_at,p.id"):
        r = dict(row)
        add(dict(source='pick_log', sport=r['league'], event=r['event_id'], player=r['player'], market=r['market'].removeprefix('PROP:'),
                 side=r['selection'], line=r['line'], venue=r['venue'], price=r['venue_price'], be=r['venue_implied'],
                 p=r['model_prob'], result=r['result'], issued=r['shown_at'], start=r['event_start'] or r['start_utc'],
                 graded=r['graded_at'], actual=r['actual'], model_source=source_ok(r), raw_id=r['id']))
    for row in conn.execute("select * from forecasts where league in ('nhl','nfl','cfb','ncaaf') and y is not null"):
        r = dict(row)
        over = (r['prob'] or 0) >= .5
        # Forecasts contain Over probability; evaluate the issued favored side.
        add(dict(source='forecasts', sport=r['league'], event=r['event_id'], player=r['player'], market=r['market'],
                 side='over' if over else 'under', line=r['line'], venue='recorded_best_book', price=r['best_over'] if over else r['best_under'],
                 be=american(r['best_over'] if over else r['best_under']), p=r['prob'] if over else 1-r['prob'] if r['prob'] is not None else None,
                 result='win' if (r['y']==1 if over else r['y']==0) else 'loss', issued=r['locked_at'], start=r['start_utc'],
                 graded=r['graded_at'], actual=r['actual'], model_source=r['source'] not in ('market','market_derived','market_blend'), raw_id=r['id']))
    grades = defaultdict(dict)
    for g in conn.execute('select * from list_grades'):
        grades[g['snapshot_id']][g['idx']] = dict(g)
    for s in conn.execute('select * from list_snapshots order by created_at,id'):
        for i, r in enumerate(json.loads(s['rows_json'])):
            g = grades.get(s['id'], {}).get(i)
            if not g or r.get('league') not in SPORTS:
                continue
            e = events.get(r.get('event_id'), {})
            own = r.get('model_prob')
            if own is None and r.get('prob_source') == 'model' and r.get('calibration') != 'market_blend':
                own = r.get('hit_prob')
            add(dict(source='lists', sport=r['league'], event=r['event_id'], player=r.get('player'), market=r['market'].removeprefix('PROP:'),
                     side=r['selection'], line=r.get('line'), venue=r.get('venue'), price=r.get('venue_price'), be=r.get('break_even'), p=own,
                     result=g['result'], issued=r.get('frozen_at') or r.get('shown_at') or s['created_at'], start=r.get('start_utc') or e.get('start_utc'),
                     graded=g['graded_at'], model_source=r.get('prob_source') in (None,'model'), raw_id=f"{s['id']}:{i}"))
    unique = {}
    for r in sorted(collected, key=lambda r: (timestamp(r['issued']), r['source'])):
        unique.setdefault(r['key'], r)
    excluded['duplicates_across_versions_sources'] = len(collected)-len(unique)
    return list(unique.values()), dict(inventory), dict(excluded)


def price(r):
    venue = r['venue'] or ''
    be, x = r.get('be'), r.get('price')
    if venue == 'Kalshi':
        # Venue_price in old rows can be American; venue_implied stores ask.
        ask = x if x is not None and 0 < x < 1 else be
        if ask is not None and 0 < ask < 1:
            cost = kalshi_cost(ask)
            return dict(kind='Kalshi assumed general taker / 1 contract / cent ceiling', be=cost,
                        pnl=r['y']-cost, predicted=r['after']-cost, unit='dollars per $1 contract')
    if venue in ('DraftKings', 'recorded_best_book'):
        implied = american(x)
        if implied:
            return dict(kind=venue+' recorded American odds', be=implied, pnl=r['y']/implied-1,
                        predicted=r['after']/implied-1, unit='return per unit stake; vig included')
    if venue == 'Dabble':
        # Legacy venue_implied may describe another ticket size. It is not a
        # standalone wager or proof of adjusted leg payouts. Report reference only.
        return dict(kind='Dabble standard two-pick 3x reference ONLY', be=1/math.sqrt(3), pnl=None,
                    predicted=r['after']-1/math.sqrt(3), unit='probability margin; no single-leg ROI')
    return None


def run():
    rows, inventory, excluded = load()
    history = defaultdict(list)
    grouped = defaultdict(list)
    for r in rows:
        grouped[r['day']].append(r)
        history[(r['sport'],r['market'])].append(r)
    for day, group in sorted(grouped.items()):
        models = {}
        cutoff = timestamp(day+'T00:00:00+00:00')
        for r in group:
            key = (r['sport'], r['market'])
            if key not in models:
                past = [x for x in history[key] if timestamp(x.get('graded')) and timestamp(x['graded']) < cutoff and timestamp(x['issued']) < cutoff]
                # Need multiple games as well as rows before fitting.
                fit_ok = len(past) >= 100 and len({x['event'] for x in past}) >= 10
                coef = fit_cdf([x['p'] for x in past], [x['y'] for x in past]) if fit_ok else [1.,0.]
                models[key] = (coef, len(past), fit_ok)
            coef, n, ok = models[key]
            r.update(after=float(transform(r['p'], coef)), calibration_prior_n=n, calibration_applied=ok)
            r['price_evaluation'] = price(r)
    groups = defaultdict(list)
    for r in rows:
        groups[(r['sport'],r['market'],r['side'])].append(r)
    summaries = []
    for key, group in sorted(groups.items()):
        p, after, y = [np.array([r[k] for r in group]) for k in ('p','after','y')]
        ids = [r['event'] for r in group]
        summaries.append(dict(sport=key[0],market=key[1],side=key[2],before=metrics(p,y,ids),after=metrics(after,y,ids),
                              calibrated_n=sum(r['calibration_applied'] for r in group)))
    priced = defaultdict(list)
    for r in rows:
        if r['price_evaluation']:
            priced[(r['sport'], r['market'], r['side'], r['price_evaluation']['kind'])].append(r)
    price_summary = []
    for key, group in sorted(priced.items()):
        v = [r['price_evaluation'] for r in group]
        pnls = [x['pnl'] for x in v if x['pnl'] is not None]
        price_summary.append(dict(sport=key[0],market=key[1],side=key[2],venue_assumption=key[3],n=len(group),
            hit_rate=float(np.mean([r['y'] for r in group])),mean_break_even=float(np.mean([x['be'] for x in v])),
            mean_predicted_edge=float(np.mean([x['predicted'] for x in v])),
            mean_realized_pnl=float(np.mean(pnls)) if pnls else None,
            game_cluster_95=cluster_interval(pnls,[r['event'] for r in group]) if pnls else None,
            unit=v[0]['unit']))
    out = dict(inventory=inventory,excluded=excluded,unique_model_rows=len(rows),summary=summaries,prices=price_summary,
               sport_summary={s:dict(before=metrics([r['p'] for r in rows if r['sport']==s],[r['y'] for r in rows if r['sport']==s]),
                                     after=metrics([r['after'] for r in rows if r['sport']==s],[r['y'] for r in rows if r['sport']==s])) for s in ('nhl','nfl','cfb')})
    (OUT/'graded_results.json').write_text(json.dumps(out,indent=2))
    import gzip
    with gzip.open(OUT/'graded_rows.jsonl.gz','wt') as f:
        for r in rows:
            f.write(json.dumps({k:v for k,v in r.items() if k!='key'})+'\n')
    print(json.dumps({k:out[k] for k in ('inventory','excluded','unique_model_rows','sport_summary')},indent=2))


if __name__ == '__main__':
    run()
