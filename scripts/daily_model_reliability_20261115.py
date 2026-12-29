"""Cumulative reliability table of OUR MODEL's own probabilities (not the market's).

Sources (pregame only, one grade per unique leg, pushes/voids excluded):
  lists     official frozen v1 lists (Props 50 / All 100 / Alt 50) rows with prob_source='model'.
            calibration='market_blend' rows are excluded (their hit_prob mixes in the market).
  forecasts locked model forecasts (forecasts table, y graded); side = the side the model favours,
            break-even from that side's best captured price.
  pick_log  app-surfaced picks with a model_prob, shown before start; prob = model_prob of the
            selected side; break-even = venue_implied (Dabble per-leg / Kalshi ask).
  real_kalshi  placed Kalshi ticket legs from data/real_kalshi_combos.jsonl joined to
            stored per-leg model p (plus data/real_bets receipts when jsonl lacks leg
            detail). The Nov 5 hardcoded receipt files are kept only as a gap-fill
            for legs the jsonl join does not already cover.
Market-implied / market-derived rows are excluded everywhere.
The daily run exits non-zero if the newest real_kalshi row is more than 3 days older
than the newest settled ticket in data/real_kalshi_combos.jsonl.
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


def require_seal_safe_sources():
    """Fail closed until the monitor's complete input set is independently cleared.

    The gate table's date filter runs after ingestion. The database and receipt
    caches can contain outcomes from protected prospective cohorts, so it is
    not a source-access boundary. Do not replace this guard with a date filter
    on already-loaded rows or an operator override.
    """
    raise RuntimeError(
        'Reliability monitor disabled: mixed outcome sources require independent '
        'seal/source review before ingestion; a post-load date filter is not safe.'
    )


def load(c):
    require_seal_safe_sources()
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
    # Primary real-ticket source: jsonl + receipt legs joined to stored model p.
    # The Nov 5 hardcoded files below stay as a gap-fill for tickers the join misses.
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from scripts.real_kalshi_leg_loader import load_real_kalshi_rows_for_reliability
    have = set()
    for row in load_real_kalshi_rows_for_reliability(pregame_only=True):
        unique.setdefault((row['source'], row['key']), row)
        if isinstance(row.get('key'), tuple) and len(row['key']) >= 2:
            have.add(str(row['key'][1]).lower())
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
                if str(leg.get('ticker') or '').lower() in have:
                    continue
                key = ('R', leg['ticker'], leg['selection'])
                row = dict(source='real_kalshi', league=source.get('sport', 'unknown'),
                    mtype=mtype(source.get('market', source.get('kind')), source.get('line_class')!='normal'), p=p,
                    y=int(leg['result']=='win'), be=leg.get('market_ask'),
                    date=datetime.fromisoformat(placed.replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat(),
                    key=key, version=source.get('probability_source'))
                unique.setdefault((row['source'], key), row)
                have.add(str(leg.get('ticker') or '').lower())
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
            ticker = leg.get('ticker')
            if str(ticker or '').lower() in have:
                continue
            placed = next((t.get('placed_at') for t in receipt_doc.get('tickets', []) if t.get('tag') in leg.get('tickets', [])), None)
            date = _dt.fromisoformat((placed or leg.get('start_utc')).replace('Z', '+00:00')).astimezone(_ZoneInfo('America/Los_Angeles')).date().isoformat()
            market = leg.get('market_family') or 'unknown'
            alt = src.get('line_class') not in ('normal', 'standard')
            market_label = market + (' (alt)' if alt else '') + ' @Kalshi'
            ask = next((src.get(k) for k in ('ask', 'ask_now', 'price') if src.get(k) is not None), None)
            key = ('R-NOV5', ticker, leg.get('side'))
            row = dict(source='real_kalshi', league=str(leg.get('sport', 'unknown')).lower(), mtype=market_label,
                       p=float(p), y=int(leg['outcome'] == 'hit'), be=float(ask) if ask is not None else None,
                       date=date, key=key, version=src.get('probability_source', 'model-backed receipt'))
            unique.setdefault((row['source'], key), row)
            have.add(str(ticker or '').lower())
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


# The source's cached outcomes may overlap still-sealed prospective studies.
# Do not extend this date without an explicit, independent seal review.
GATE_LAST_DATE = '2026-11-20'
# Off until independent review confirms paper source files cannot contain sealed pools.
PAPER_GATE_ENABLED = False
GATE_PROP_SERIES = {
    'KXNBA2DPROT', 'KXNBA3PT', 'KXNBAAST', 'KXNBAPRA', 'KXNBAPTS',
    'KXNBAREB', 'KXNHLGOAL', 'KXNHLPTS', 'KXNHLSOG', 'KXNHLASSIST',
}

def gate_pass_table(rows, params, *, draws=2000, seed=929):
    """Counterfactual today's gate on known pregame receipt rows, not fills.

    Only explicit ask fields count. Both placement and game dates are capped
    until seals are reviewed. Week is based on PT placement date.
    """
    from collections import Counter, defaultdict
    from datetime import date, timedelta
    from engine.alt_ladder import cal_prob
    from research.live_snipe.preplacement_check import kalshi_taker_fee
    from scripts.placer_gate import MARGIN
    from scripts.real_kalshi_leg_loader import parse_dt
    from random import Random

    exclusions = Counter()
    groups = defaultdict(list)
    seen = set()
    for r in rows:
        if r.get('source') != 'real_kalshi':
            continue
        key = r.get('key')
        if not isinstance(key, (list, tuple)) or len(key) != 3 or key[0] != 'R-JSONL':
            exclusions['unsupported_source'] += 1; continue
        ticker, side = str(key[1]), str(key[2]).lower()
        if side not in ('yes', 'no') or ticker.split('-')[0] not in GATE_PROP_SERIES:
            exclusions['unsupported_market_or_side'] += 1; continue
        placed, start = parse_dt(r.get('gate_placed_at')), parse_dt(r.get('gate_start_utc'))
        if not placed or not start or placed >= start or r.get('gate_in_game'):
            exclusions['missing_or_nonpregame_time'] += 1; continue
        day = r.get('gate_game_day')
        try:
            game_day = date.fromisoformat(day)
        except (ValueError, TypeError):
            exclusions['missing_game_date'] += 1; continue
        if placed.date().isoformat() > GATE_LAST_DATE or game_day.isoformat() > GATE_LAST_DATE:
            exclusions['outside_seal_safe_window'] += 1; continue
        try:
            p, ask = float(r['p']), float(r['gate_ask'])
        except (ValueError, TypeError, KeyError):
            exclusions['missing_model_or_explicit_ask'] += 1; continue
        if not (math.isfinite(p) and math.isfinite(ask) and 0 < p < 1 and 0 < ask < 1 and r.get('y') in (0, 1)):
            exclusions['invalid_probability_or_grade'] += 1; continue
        sport = str(r.get('league') or '').lower()
        if sport not in ('nba', 'nhl') or not ticker.startswith('KX' + sport.upper()):
            exclusions['sport_mismatch'] += 1; continue
        if (ticker, side) in seen:
            exclusions['duplicate_ticker_side'] += 1; continue
        seen.add((ticker, side))
        cp = cal_prob(p, ask, sport, 'PROP', params)
        if cp is None or not math.isfinite(cp) or not 0 <= cp <= 1:
            exclusions['missing_or_invalid_calibration'] += 1; continue
        fee = kalshi_taker_fee(ask, 1)
        passed = cp >= ask + fee + MARGIN
        week = (placed.date() - timedelta(days=placed.weekday())).isoformat()
        game = r.get('game')
        rec = dict(y=r['y'], p=p, ask=ask, cp=cp, fee=fee, game=game)
        groups[(week, sport, 'all')].append(rec)
        groups[(week, sport, 'pass')]  # Keep a visible zero-pass row.
        if passed:
            groups[(week, sport, 'pass')].append(rec)

    result = []
    for (week, sport, selection), rs in sorted(groups.items()):
        n = len(rs); wins = sum(r['y'] for r in rs)
        if not n:
            result.append(dict(week=week, sport=sport, selection=selection, n=0, wins=0, games=0,
                hit=None, model=None, cal_p=None, ask=None, hit_minus_cal_p=None,
                cost_dollars=0., net_dollars=0., roi=None, ev_per_contract=None, ev_ci95=None))
            continue
        cost = sum(r['ask'] + r['fee'] for r in rs)
        net = wins - cost
        # Ticker suffixes are not validated physical-game identifiers.
        # Suppress inferred game counts and intervals until a validated join exists.
        ci = None
        result.append(dict(week=week, sport=sport, selection=selection, n=n, wins=wins,
            games=None, hit=wins/n, model=sum(r['p'] for r in rs)/n,
            cal_p=sum(r['cp'] for r in rs)/n, ask=sum(r['ask'] for r in rs)/n,
            hit_minus_cal_p=wins/n-sum(r['cp'] for r in rs)/n,
            cost_dollars=cost, net_dollars=net, roi=net/cost,
            ev_per_contract=net/n, ev_ci95=ci))
    return {'rows': result, 'exclusions': dict(exclusions), 'last_date': GATE_LAST_DATE,
            'draws': draws, 'seed': seed, 'method': 'counterfactual current gate, one contract; recorded ask, no verified fill'}


def main():
    require_seal_safe_sources()
    c = sqlite3.connect(f'file:{DB}?mode=ro', uri=True, timeout=60)
    sys.path.insert(0, str(ROOT))
    rows = load(c)
    from scripts.real_kalshi_leg_loader import check_real_kalshi_freshness
    check_real_kalshi_freshness(rows)
    detail = table(rows, ['source', 'league', 'mtype'])
    by_sport = table(rows, ['source', 'league'])
    notable = [t for t in detail + by_sport if t['bucket'] in ('80-90', '90-95', '95+') and t['n_priced'] >= 200 and t['ci_lo_above_be']
               and t['break_even_mean'] is not None and t['break_even_mean'] <= t['pred_mean'] - .05]
    notable_direct = [t for t in detail + by_sport if t['bucket'] in ('80-90', '90-95', '95+') and t['n_priced'] >= 200 and t['ci_lo_above_be']]
    from engine.alt_ladder import load_params
    gate_params = load_params()
    gate_table = (gate_pass_table(rows, gate_params) if gate_params is not None else
                  {'rows': [], 'exclusions': {}, 'last_date': GATE_LAST_DATE,
                   'error': 'missing alt_ladder parameters; gate table unavailable'})
    if PAPER_GATE_ENABLED:
        from scripts.paper_gate_reliability import paper_gate_table
        paper_gate = paper_gate_table(ROOT / 'data/paper_trial_2026-11-06_to_2026-12-05/days', gate_params)
    else:
        paper_gate = {'rows': [], 'error': 'disabled pending independent seal/source review'}
    data = dict(gate_pass=gate_table, paper_gate_pass=paper_gate, notable_direct_no_5pp=notable_direct, generated=datetime.now(timezone.utc).isoformat(), n_rows=len(rows),
                n_by_source={s: sum(r['source'] == s for r in rows) for s in sorted({r['source'] for r in rows})},
                rule=__doc__.strip(), by_sport=by_sport, detail=detail, notable_80plus=notable)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'model_calibration.json').write_text(json.dumps(data, indent=1, default=str))
    (OUT / 'model_calibration_2026-11-15.json').write_text(json.dumps(data, indent=1, default=str))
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
    L += ['', '## Counterfactual current gate on selected real-ticket legs', '',
          'Live-tier only, understates historical loss (-$2.8k lifetime). Recorded asks and model provenance are unverified; one-contract costs are hypothetical, not actual fills. Historical parameters are not reconstructed. No sealed cohorts or independent OOS inference.', '',
          '| Week (PT Monday) | Sport | Selection | N | Games | Hit | Model | Gate p | Ask | Hit − gate p | Cost $ | Net $ | ROI | EV/contract 95% game CI |',
          '|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|']
    for t in gate_table['rows']:
        ci = t['ev_ci95']
        interval = '—' if ci is None else f'[{ci[0]:+.4f}, {ci[1]:+.4f}]'
        L.append(f"| {t['week']} | {t['sport']} | {t['selection']} | {t['n']} | {t['games']} | {pc(t['hit'])} | {pc(t['model'])} | {pc(t['cal_p'])} | {pc(t['ask'])} | {pc(t['hit_minus_cal_p'])} | {t['cost_dollars']:.2f} | {t['net_dollars']:+.2f} | {pc(t['roi'])} | {interval} |")
    L += ['', f"Gate exclusions: {gate_table['exclusions']}; placement and game dates capped at {GATE_LAST_DATE} pending seal review."]
    if gate_table.get('error'):
        L.append('Gate table unavailable: ' + gate_table['error'])
    L += ['', '## Counterfactual current gate on exposed paper-trial legs', '',
          'Separate from real-ticket legs. Exposed historical paper prices; hypothetical one-contract fee and return, not verified fills or OOS evidence.', '',
          '| Week (PT Monday) | Sport | Selection | N | Games | Hit | Model | Gate p | Ask | Hit − gate p | Cost $ | Net $ | ROI | EV/contract 95% game CI |',
          '|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|']
    for t in paper_gate['rows']:
        ci = t['ev_ci95']
        interval = '—' if ci is None else f'[{ci[0]:+.4f}, {ci[1]:+.4f}]'
        L.append(f"| {t['week']} | {t['sport']} | {t['selection']} | {t['n']} | {t['games']} | {pc(t['hit'])} | {pc(t['model'])} | {pc(t['cal_p'])} | {pc(t['ask'])} | {pc(t['hit_minus_cal_p'])} | {t['cost_dollars']:.2f} | {t['net_dollars']:+.2f} | {pc(t['roi'])} | {interval} |")
    if paper_gate.get('error'):
        L.append('Paper gate table unavailable: ' + paper_gate['error'])
    else:
        L.append(f"Paper gate exclusions: {paper_gate['exclusions']}; allowed slate and ticker dates {paper_gate['first_date']}–{paper_gate['last_date']}.")
    (OUT / 'model_calibration.md').write_text('\n'.join(L) + '\n')
    (OUT / 'model_calibration_2026-11-15.md').write_text('\n'.join(L) + '\n')
    print('\n'.join(L[:60]))


if __name__ == '__main__':
    main()
