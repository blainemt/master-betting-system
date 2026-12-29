"""Cumulative reliability table of OUR MODEL's own probabilities (not the market's).

Sources (pregame only, one grade per unique leg, pushes/voids excluded):
  lists     official frozen v1 lists (Props 50 / All 100 / Alt 50) rows with prob_source='model'.
            calibration='market_blend' rows are excluded (their hit_prob mixes in the market).
  forecasts locked model forecasts (forecasts table, y graded); side = the side the model favours,
            break-even from that side's best captured price.
  pick_log  app-surfaced picks with a model_prob, shown before start; prob = model_prob of the
            selected side; break-even = venue_implied (Dabble per-leg / Kalshi ask).
Market-implied / market-derived rows are excluded everywhere.
Buckets: 50-60, 60-70, 70-80, 80-90, 90-95, 95+ (rows <50% reported as '<50').
Run: python3 scripts/model_reliability.py  -> data/iteration/model_calibration.{md,json}
"""
import json, math, sqlite3, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / 'data' / 'master.db'
OUT = ROOT / 'data' / 'iteration'
BUCKETS = [(0, .5, '<50'), (.5, .6, '50-60'), (.6, .7, '60-70'), (.7, .8, '70-80'), (.8, .9, '80-90'), (.9, .95, '90-95'), (.95, 1.0001, '95+')]


def wilson(w, n, z=1.96):
    if not n: return None
    p = w / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [max(0., c - h), min(1., c + h)]


def calibration_curve(rows):
    """Fixed five-point bins; include p=1 in the last bin, retain empty bins."""
    rows = list(rows)
    result = []
    for i in range(20):
        lo, hi = i/20, (i+1)/20
        rs = [r for r in rows if lo <= r['p'] and (r['p'] < hi or i == 19 and r['p'] == 1)]
        n = len(rs); wins = sum(r['y'] for r in rs)
        result.append(dict(bucket=f'{i*5:02d}-{(i+1)*5:02d}', n=n, wins=wins,
                           mean_model=sum(r['p'] for r in rs)/n if n else None,
                           hit_rate=wins/n if n else None, wilson95=wilson(wins,n)))
    return result


def amer(p):
    if p is None: return None
    p = float(p)
    if -1 < p < 1 or p == 0: return None
    return 100 / (p + 100) if p > 0 else -p / (-p + 100)


def bucket(p):
    return next(lab for lo, hi, lab in BUCKETS if lo <= p < hi)


def mtype(market, alt):
    m = (market or '').removeprefix('PROP:').removeprefix('player_')
    return m + (' (alt)' if alt else '')


def model_source(row):
    """A populated model_prob can still be a copied or transformed book probability."""
    row=dict(row)
    if row.get('ranking_source') in ('paper_leads','paper:pinnacle_vs_dabble'):
        return False
    metadata=json.loads(row.get('entry_snapshot_json') or '{}')
    if isinstance(metadata,dict) and metadata.get('prob_source') not in (None,'model'):
        return False
    return True


def load(c):
    c.row_factory = sqlite3.Row
    out = []
    import daily_top50 as d
    for s in c.execute("SELECT id,tag,list_date,rows_json FROM list_snapshots WHERE version=1 AND (tag LIKE 'list:top50_props:%' OR tag LIKE 'list:top100_all:%' OR tag LIKE 'list:alt50:%')").fetchall():
        rows = json.loads(s['rows_json']); g = d.grades(c, s['id'])
        for i, v in g.items():
            if v not in ('win', 'loss') or i >= len(rows): continue
            r = rows[i]
            if r.get('prob_source') != 'model' or r.get('hit_prob') is None: continue
            if r.get('calibration') == 'market_blend': continue
            fz = r.get('frozen_at') or r.get('shown_at')
            if fz and r.get('start_utc') and fz >= r['start_utc']: continue
            out.append(dict(source='lists' if r.get('calibration') != 'market_blend' else 'lists(market_blend)', league=r['league'],
                            mtype=mtype(r['market'], r.get('alt') or s['tag'].startswith('list:alt50') or r.get('venue') == 'Kalshi'),
                            p=r['hit_prob'], y=int(v == 'win'), be=r.get('break_even'), date=s['list_date'],
                            key=('L', s['list_date'], r['event_id'], r.get('player') or '', r['market'], r['selection'], r.get('line'), r.get('venue')),
                            version=r.get('model_version')))
    for r in c.execute("SELECT * FROM forecasts WHERE y IS NOT NULL AND status='graded' AND locked_at<start_utc AND prob IS NOT NULL"):
        p = r['prob']; over = p >= .5
        out.append(dict(source='forecasts', league=r['league'], mtype=mtype(r['market'], False) + ' [' + r['model'] + ']',
                        p=p if over else 1 - p, y=int(r['y'] == 1) if over else int(r['y'] == 0), be=amer(r['best_over'] if over else r['best_under']),
                        date=r['locked_at'][:10], key=('F', r['id']), version=r['model']))
    seen = set()
    for r in c.execute("""SELECT p.*,e.start_utc AS est FROM pick_log p JOIN events e USING(event_id)
                          WHERE p.result IN ('win','loss') AND p.model_prob IS NOT NULL AND p.shown_at<e.start_utc
                          AND ifnull(p.flags,'') NOT LIKE '%placed_in_game%' ORDER BY p.shown_at,p.id"""):
        if not model_source(r): continue
        k = (r['event_id'], r['player'] or '', r['market'], r['selection'], r['line'], r['venue'])
        if k in seen: continue
        seen.add(k)
        alt = r['venue'] == 'Kalshi' and (r['player'] or r['market'] in ('SPREAD', 'TOTAL'))
        out.append(dict(source='pick_log', league=r['league'], mtype=mtype(r['market'], alt) + ' @' + r['venue'], p=r['model_prob'],
                        y=int(r['result'] == 'win'), be=r['venue_implied'], date=r['shown_at'][:10], key=('P',) + k, version=r['model_version']))
    unique = {}
    for r in out:
        unique.setdefault((r['source'], r['key']), r)
    # Receipt-only game/alt contracts can be unsupported by the app importer.
    # Keep their independently sourced raw model separate from market-only
    # stacks and from CDF/Platt adjusted p; repeated ticket exposure counts once.
    receipt_path = OUT / 'real_receipt_results_2026-11-05.json'
    if receipt_path.exists():
        from scripts.daily_real_receipts_20261105 import model_probability
        from zoneinfo import ZoneInfo
        for ticket in json.loads(receipt_path.read_text()).get('results', []):
            for leg in ticket['legs']:
                source = leg['source']; p = model_probability(source)
                start = source.get('start_utc'); placed = ticket['placed_at']
                if p is None or leg['result'] not in ('win', 'loss') or not start:
                    continue
                if datetime.fromisoformat(placed.replace('Z','+00:00')) >= datetime.fromisoformat(start.replace('Z','+00:00')):
                    continue
                key = ('R', leg['ticker'], leg['selection'])
                row = dict(source='real_kalshi', league=source.get('sport', 'unknown'),
                    mtype=mtype(source.get('market', source.get('kind')), source.get('line_class')!='normal'), p=p,
                    y=int(leg['result']=='win'), be=leg.get('market_ask'),
                    date=datetime.fromisoformat(placed.replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat(),
                    key=key, version=source.get('probability_source'))
                unique.setdefault((row['source'], key), row)
    # Add unique, settled, independently model-backed Nov 5 receipt contracts.
    # Market-mid fallback legs are expressly excluded; pending legs remain unknown.
    receipt_path = ROOT / 'research/overnight_nov3/queue/nov5_real_legs_grade_20261105_2009/nov5_kalshi_legs_graded.json'
    if receipt_path.exists():
        from datetime import datetime as _dt
        from zoneinfo import ZoneInfo as _ZoneInfo
        receipt_doc = json.loads(receipt_path.read_text())
        for leg in receipt_doc.get('legs', []):
            if leg.get('outcome') not in ('hit', 'miss') or 'model_backed_uncertified' not in leg.get('probability_groups', []):
                continue
            selection = next((x for x in leg.get('ticket_selections', []) if 'model_backed_uncertified' in x.get('probability_group', '')), None)
            src = selection.get('original_leg', {}) if selection else {}
            p = next((src.get(k) for k in ('model_prob', 'raw_model_p', 'raw_p', 'model_p', 'model') if src.get(k) is not None), None)
            if p is None or not 0 < float(p) < 1:
                continue
            placed = next((t.get('placed_at') for t in receipt_doc.get('tickets', []) if t.get('tag') in leg.get('tickets', [])), None)
            date = _dt.fromisoformat((placed or leg.get('start_utc')).replace('Z', '+00:00')).astimezone(_ZoneInfo('America/Los_Angeles')).date().isoformat()
            market = leg.get('market_family') or 'unknown'
            alt = src.get('line_class') not in ('normal', 'standard')
            market_label = market + (' (alt)' if alt else '') + ' @Kalshi'
            ask = next((src.get(k) for k in ('ask', 'ask_now', 'price') if src.get(k) is not None), None)
            key = ('R-NOV5', leg.get('ticker'), leg.get('side'))
            row = dict(source='real_kalshi', league=str(leg.get('sport', 'unknown')).lower(), mtype=market_label,
                       p=float(p), y=int(leg['outcome'] == 'hit'), be=float(ask) if ask is not None else None,
                       date=date, key=key, version=src.get('probability_source', 'model-backed receipt'))
            unique.setdefault((row['source'], key), row)
    return list(unique.values())


def table(rows, keys):
    groups = {}
    for r in rows: groups.setdefault(tuple(r[k] for k in keys) + (bucket(r['p']),), []).append(r)
    res = []
    for g, b in sorted(groups.items()):
        n = len(b); w = sum(r['y'] for r in b); bes = [r['be'] for r in b if r['be'] is not None]
        hr = w / n; be = sum(bes) / len(bes) if bes else None; ci = wilson(w, n)
        pr = [r for r in b if r['be'] is not None]  # price comparison only on rows that carry a real price
        hr_p = sum(r['y'] for r in pr) / len(pr) if pr else None; ci_p = wilson(sum(r['y'] for r in pr), len(pr)) if pr else None
        res.append(dict(zip(keys + ['bucket'], g), n=n, wins=w, pred_mean=sum(r['p'] for r in b) / n, hit_rate=hr, wilson95=ci,
                        break_even_mean=be, n_priced=len(bes), hit_rate_priced=hr_p, wilson95_priced=ci_p, gap_hit_vs_be=None if be is None else hr_p - be,
                        gap_pred_vs_hit=sum(r['p'] for r in b) / n - hr, ci_lo_above_be=None if be is None else ci_p[0] > be,
                        dates=[min(r['date'] for r in b), max(r['date'] for r in b)]))
    return res


def main():
    c = sqlite3.connect(f'file:{DB}?mode=ro', uri=True, timeout=60)
    sys.path.insert(0, str(ROOT))
    rows = load(c)
    detail = table(rows, ['source', 'league', 'mtype'])
    by_sport = table(rows, ['source', 'league'])
    notable = [t for t in detail + by_sport if t['bucket'] in ('80-90', '90-95', '95+') and t['n_priced'] >= 200 and t['ci_lo_above_be']
               and t['break_even_mean'] is not None and t['break_even_mean'] <= t['pred_mean'] - .05]
    notable_direct = [t for t in detail + by_sport if t['bucket'] in ('80-90', '90-95', '95+') and t['n_priced'] >= 200 and t['ci_lo_above_be']]
    data = dict(notable_direct_no_5pp=notable_direct, generated=datetime.now(timezone.utc).isoformat(), n_rows=len(rows),
                n_by_source={s: sum(r['source'] == s for r in rows) for s in sorted({r['source'] for r in rows})},
                rule=__doc__.strip(), by_sport=by_sport, detail=detail, notable_80plus=notable)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'model_calibration.json').write_text(json.dumps(data, indent=1, default=str))
    (OUT / 'model_calibration_2026-11-11.json').write_text(json.dumps(data, indent=1, default=str))
    pc = lambda v: '—' if v is None else f'{v:.1%}'
    L = ['# Our model calibration (model-source probabilities only, cumulative)', '', f"Generated {data['generated']} · {len(rows)} unique graded pregame legs · by source: {data['n_by_source']}", '',
         'Gap = realized hit rate − mean break-even of the price taken. CI = Wilson 95%. Market-blended list probabilities are excluded.', '',
         '## By source / sport', '', '| Source | Sport | Bucket | N | Pred mean | Hit rate | Wilson 95% | N priced | Mean BE | Hit − BE (priced) |', '|---|---|---|---|---|---|---|---|---|---|']
    for t in by_sport:
        L.append(f"| {t['source']} | {t['league']} | {t['bucket']} | {t['n']} | {pc(t['pred_mean'])} | {pc(t['hit_rate'])} | {pc(t['wilson95'][0])}–{pc(t['wilson95'][1])} | {t['n_priced']} | {pc(t['break_even_mean'])} | {pc(t['gap_hit_vs_be'])} |")
    L += ['', '## By source / sport / market type (N ≥ 20)', '', '| Source | Sport | Market | Bucket | N | Pred mean | Hit rate | Wilson 95% | N priced | Mean BE | Hit − BE (priced) |', '|---|---|---|---|---|---|---|---|---|---|---|']
    for t in detail:
        if t['n'] >= 20:
            L.append(f"| {t['source']} | {t['league']} | {t['mtype']} | {t['bucket']} | {t['n']} | {pc(t['pred_mean'])} | {pc(t['hit_rate'])} | {pc(t['wilson95'][0])}–{pc(t['wilson95'][1])} | {t['n_priced']} | {pc(t['break_even_mean'])} | {pc(t['gap_hit_vs_be'])} |")
    L += ['', f"Notability test (80%+ bucket, N≥200, Wilson lower bound > break-even, priced ≥5 pts below prediction): {len(notable)} cells" + (': ' + '; '.join(f"{t['source']} {t['league']} {t.get('mtype','all')} {t['bucket']} N={t['n']}" for t in notable) if notable else '.')]
    (OUT / 'model_calibration.md').write_text('\n'.join(L) + '\n')
    (OUT / 'model_calibration_2026-11-11.md').write_text('\n'.join(L) + '\n')
    print('\n'.join(L[:60]))


if __name__ == '__main__':
    main()
