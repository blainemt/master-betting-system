"""Best 20 Dabble pick'em picks of the day (main-line More/Less props), ranked by HONEST %.
Kalshi soft floors are excluded unless --include-kalshi is passed.

Honest % = calibrated probability corrected by graded history of the same cohort
(league · market · side · venue · Model-% bucket, falling back to broader cohorts):
    honest = w * (model + (hit_rate - mean_model)) + (1 - w) * calibrated,  w = n / (n + K)
Paper only: never fetches quotes or places orders. Frozen append-only as tag list:best20
(v1 is the graded official list; daily_top50.grade grades every list:* v1 automatically).

    python3 scripts/best20.py --date 2026-10-29 [--no-freeze] [--include-kalshi] [--min-honest 0.60]
"""
import argparse, json, sys
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
TAG = 'list:best20'
from zoneinfo import ZoneInfo
PT = ZoneInfo("America/Los_Angeles")  # DST-aware (was fixed UTC-7)
K = 40
LIMIT, MAX_PER_GAME, MAX_PER_PLAYER = 20, 4, 2
MIN_HONEST = .60
BUCKETS = (0, .5, .6, .7, .8, .9, .95, 1.0001)
BAD_INJ = ('Out', 'Doubtful', 'IR', 'Injured', 'Questionable', 'Day-To-Day', 'Suspended')


from list_guard import safe_write
from research.dabble_tracking.mainline_markets import allowed as allowed_dabble_market
from research.dabble_tracking.app_offers import load_offers, offered


def registry_review(rows, now=None):
    """Final selected-population review; retains rejected comparator forecasts."""
    from research.calibration_registry.adapters import review
    return review(rows, 'best20', now)

def bucket(p):
    return next(f'{lo:.2f}-{hi:.2f}' for lo, hi in zip(BUCKETS, BUCKETS[1:]) if lo <= p < hi)


def stat_of(market):
    return str(market).removeprefix('PROP:player_')


def history(c):
    """Graded pregame rows: (league, stat, side, venue, p, y). pick_log + official lists + Kalshi soft-leg ledger."""
    import unders_tracking as t
    out = []
    for side in ('under', 'over'):
        for r in t.rows(c, side):
            out.append((r['league'], stat_of(r['market']), side, r.get('venue') or '?', r['p'], r['y']))
    led = ROOT / 'data/iteration/soft_leg_ledger.jsonl'
    if led.exists():
        for line in led.read_text().splitlines():
            r = json.loads(line)
            if r.get('model') is None or r.get('result') not in ('win', 'loss'): continue
            lg = next((l for l in ('nba', 'nhl', 'nfl', 'mlb') if str(r.get('ticker', '')).upper().startswith('KX' + l.upper())), '?')
            out.append((lg, stat_of(r['market']), 'over', 'Kalshi', r['model'], int(r['result'] == 'win')))
    return out


def cohort_table(hist):
    tab = defaultdict(lambda: [0, 0, 0.0])
    for lg, st, side, venue, p, y in hist:
        b = bucket(p)
        for key in ((lg, st, side, venue, b), (lg, st, side, b), (lg, side, venue, b), (side, venue, b), (side, b)):
            t = tab[key]; t[0] += 1; t[1] += y; t[2] += p
    return tab


def honest(tab, lg, st, side, venue, model, cal, min_n=25):
    b = bucket(model)
    for key in ((lg, st, side, venue, b), (lg, st, side, b), (lg, side, venue, b), (side, venue, b), (side, b)):
        n, k, sp = tab.get(key, (0, 0, 0))
        if n >= min_n:
            hit, mp = k / n, sp / n; w = n / (n + K)
            h = w * min(max(model + (hit - mp), .01), .995) + (1 - w) * cal
            return h, dict(cohort='·'.join(map(str, key)), n=n, hit=round(hit, 4), mean_model=round(mp, 4))
    return cal, dict(cohort='none', n=0)


def flags_of(r):
    f = r.get('flags') or []
    return json.loads(f) if isinstance(f, str) else f


def dabble_rows(c, date, now):
    import unders_list as u
    from engine import parlay_rules as rules, cal_blend, matchup_terms
    from engine.pregame import pregame
    out = []
    observations = load_offers()
    for r in u.candidates(c, date, now):
        if r.get('venue') != 'Dabble' or not r.get('player') or r.get('selection') not in ('over', 'under'): continue
        if not allowed_dabble_market(r.get('league'), stat_of(r.get('market', '')), r.get('period')): continue
        if r.get('league') == 'nhl' and stat_of(r.get('market', '')) == 'goals' and r.get('selection') == 'under': continue
        observation = offered(r, observations, now)
        if not observation: continue
        r = dict(r, app_offer=observation, app_multiplier=observation.get('app_multiplier'))
        p = rules.model_probability(r)
        if p is None or not 0 < p < 1 or not pregame(r, now): continue
        fs = ' | '.join(flags_of(r)); nb = r.get('n_books') or 0
        if 'no Dabble line' in fs or nb == 0: continue
        if 'model disagrees strongly' in fs and nb < 2: continue
        if any(x in (r.get('injury_status') or '') for x in BAD_INJ) or r.get('injury_blocked'): continue
        mnv = next((r[k] for k in ('market_nv', 'fair_prob') if isinstance(r.get(k), (int, float)) and 0 < r[k] < 1), None)
        if mnv is None: continue
        if p - mnv >= .08: continue
        cal = cal_blend.cal_prob(p, mnv, r['selection'], r['league'], ctx=matchup_terms.ctx_from_row(r))
        how = 'cal_blend'
        if abs(cal - p) < 1e-12: cal, how = (p + mnv) / 2, 'avg(model,book)'
        notes = []
        mult = observation.get('app_multiplier')
        if isinstance(mult, (int, float)) and not isinstance(mult, bool) and mult > 0: notes.append(f'app {mult:g}x' + (' shield' if mult < 1 else ''))
        else: notes.append('app multiplier unknown')
        if 'model disagrees strongly' in fs: notes.append(f'big gap, {nb} books confirm')
        if 'stale line' in fs: notes.append('verify Dabble line')
        out.append(dict(r, model_prob=p, cal_p=cal, cal_method=how, market_nv=mnv, price_text=f'{mnv:.1%}', _notes=notes))
    return out


def kalshi_rows(date, now):
    from engine import cal_blend, book_floor
    path = ROOT / f'research/plans/plan_{date}.json'
    if not path.exists(): return []
    plan = json.loads(path.read_text()); out = []
    for r in plan.get('list_a_soft', []):
        if not book_floor.gate_passes(r): continue
        if r.get('injury_blocked') or any(x in (r.get('injury_status') or '') for x in BAD_INJ): continue
        st = datetime.fromisoformat(r['start_utc'])
        if st <= now: continue
        ask = r.get('yes_ask'); p = r.get('model')
        if p is None or ask is None or not .80 <= ask <= .97: continue
        # Floor Model % is already the easy-floor refit (fit_floor_cal); the main-line Platt in cal_blend
        # does not apply to floors, so Calibrated % = Model % and history does the correcting.
        cal = p
        notes = [f"quote {datetime.fromisoformat(r['fetched_at']).astimezone(PT):%-I:%M %p} PT, reprice first"]
        out.append(dict(league=r['league'], event_id=r['event_id'], player=r['player'], market='PROP:player_' + r['stat'],
                        selection='over', line=r['k'] - .5, venue='Kalshi', venue_price=ask, kalshi_ticker=r['ticker'],
                        start_utc=r['start_utc'], game=r['game'], shown_at=r['fetched_at'], frozen_at=r['fetched_at'],
                        book_nb=r.get('book_nb'), book_nb_anchor=r.get('book_nb_anchor'), book_nb_provenance=r.get('book_nb_provenance'),
                        model_prob=p, model_incumbent=r.get('model_incumbent', p), model_source=r.get('model_source', 'model'), raw_model_prob=r.get('model_raw'), cal_p=cal, cal_method='floor refit (model)',
                        market_nv=None, price_text=f'Kalshi {ask*100:.0f}¢', injury_status=r.get('injury_status'),
                        strike=r['strike'], _notes=notes))
    return out


def game_label(r):
    if r.get('away_abbr') and r.get('home_abbr'): return f"{r['away_abbr']}@{r['home_abbr']}"
    return r.get('game') or str(r.get('event_id'))


def board_filter(cands, board):
    """Drop Dabble picks that are not on Dabble's live board at the same line/side. Unknown board -> keep + note."""
    from feeds import dabble_board as dbd
    ix = dbd.index(board) if board else None
    keep, dropped = [], []
    for r in cands:
        if r['venue'] != 'Dabble': keep.append(r); continue
        r = dbd.annotate_line_shift(r, board, ix)
        if r.get('dabble_line_note'):
            r['_notes'] = list(r.get('_notes', [])) + [r['dabble_line_note']]
        st, why = dbd.check(r, board, ix)
        r['dabble_board'] = dict(status=st, detail=why, fetched_at=(board or {}).get('fetched_at'))
        if st == 'on': keep.append(r)
        elif st == 'unknown': r['_notes'].append('Dabble board unchecked: verify in app'); keep.append(r)
        else: dropped.append(dict(player=r['player'], market=r['market'], selection=r['selection'], line=r['line'], status=st, detail=why,
                                  **{k: v for k, v in r.items() if k.startswith('dabble_line')}))
    return keep, dropped


def build(c, date, now=None, include_kalshi=False, min_honest=MIN_HONEST, board_check=True, board=None):
    now = now or datetime.now(timezone.utc)
    tab = cohort_table(history(c))
    cands = dabble_rows(c, date, now) + (kalshi_rows(date, now) if include_kalshi else [])
    for r in cands:
        h, info = honest(tab, r['league'], stat_of(r['market']), r['selection'], r['venue'], r['model_prob'], r['cal_p'])
        r.update(honest_prob=h, hit_prob=h, honest_cohort=info, prob_source='model', game_label=game_label(r))
        if r['venue'] == 'Kalshi' and r['venue_price'] >= h: r['_notes'].append(f"ask {r['venue_price']*100:.0f}¢ ≥ Honest: no edge")
    cands = [r for r in cands if r['honest_prob'] >= min_honest]
    off_board = []
    if board_check:
        if board is None:
            from feeds import dabble_board as dbd
            board = dbd.latest()
        cands, off_board = board_filter(cands, board)
    cands.sort(key=lambda r: (r['honest_prob'], r['cal_p']), reverse=True)
    rows, seen, per_game, per_player = [], set(), defaultdict(int), defaultdict(int)
    for r in cands:
        pm = (r['event_id'], r['player'], r['market'])
        if pm in seen or per_game[r['event_id']] >= MAX_PER_GAME or per_player[r['player']] >= MAX_PER_PLAYER: continue
        seen.add(pm); per_game[r['event_id']] += 1; per_player[r['player']] += 1
        r = {k: v for k, v in r.items() if not k.startswith('_')} | dict(notes=r['_notes'])
        r.update(rank=len(rows) + 1, start_pt=datetime.fromisoformat(r['start_utc']).astimezone(PT).strftime('%-I:%M %p PT'))
        rows.append(r)
        if len(rows) >= LIMIT: break
    rows, registry_rejected = registry_review(rows, now)
    return dict(registry_rejected=registry_rejected, probability_status='SHARED GATE: unsupported/diagnostic rates cannot certify delivery', tag=TAG, kind='best20', date=date, generated_at=now.isoformat(), rows=rows, considered=len(cands), excluded=dict(off_board=off_board),
                rules=dict(venues=['Dabble'] + (['Kalshi'] if include_kalshi else []), min_honest=min_honest, limit=LIMIT, max_per_game=MAX_PER_GAME, max_per_player=MAX_PER_PLAYER, K=K,
                           honest='w*(model+(cohort_hit-cohort_mean_model))+(1-w)*calibrated, w=n/(n+K); cohort fallback league·stat·side·venue·bucket → … → side·bucket',
                           sources='Dabble: unders_list.candidates (pregame pick_log + frozen lists); Kalshi: plan list_a_soft (ask 80–97¢)',
                           injury='drop Out/Doubtful/IR/Questionable/Day-To-Day',
                           dabble_board=('live board check (api.dabble.com public): drop off-board / different line / side not offered; board at ' + str((board or {}).get('fetched_at'))) if board_check else 'off'))


def render(data):
    pc = lambda v: '—' if v is None else f'{v*100:.1f}'
    L = [f"# Best 20 — {data['date']}", '', f"**PAPER · not placed.** Frozen as `{TAG}` v{data.get('version')} at "
         f"{datetime.fromisoformat(data['generated_at']).astimezone(PT):%-I:%M %p} PT. Shared selected-policy gate; only certified probabilities may be delivered. Raw and legacy Honest % are diagnostics. Venues: {', '.join(data['rules']['venues'])}; Honest ≥ {data['rules']['min_honest']:.0%}; {len(data['rows'])} qualify.", '',
         '| # | Venue | Player | Sport | Pick | Model % | Pre-blend % | Book-NB % | Calibrated % | Honest % | Book implied | Gap | Game · start | Note |', '|---|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---|']
    L += ['', data.get('probability_status', 'Historical diagnostic list; certification unverified'), f"Registry rejections: {len(data.get('registry_rejected', []))}.", '']
    for r in data['rows']:
        st = stat_of(r['market']).replace('_', ' ')
        pick = (r['strike'] if r.get('strike') else f"{'Less' if r['selection']=='under' else 'More'} {r['line']:g} {st}")
        if r.get('strike'): pick = f"YES {r['strike']}"
        ci = r['honest_cohort']
        note = '; '.join(r.get('notes', []) + ([f"hist {ci['hit']*100:.0f}% n={ci['n']} ({ci['cohort']})"] if ci.get('n') else []))
        L.append(f"| {r['rank']} | {r['venue']} | {r['player']} | {r['league'].upper()} | {pick} | {pc(r['model_prob'])} | {pc(r.get('model_incumbent', r['model_prob']))} | {pc(r.get('book_nb'))} | {pc(r['cal_p'])} | {pc(r['honest_prob'])} | {r['price_text']} | {'—' if r.get('market_nv') is None else f"{(r['model_prob']-r['market_nv'])*100:+.1f}"} | {r['game_label']} {r['start_pt']} | {note} |")
    return '\n'.join(L) + '\n'


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--date', default=datetime.now(PT).date().isoformat())
    ap.add_argument('--no-freeze', action='store_true')
    ap.add_argument('--include-kalshi', action='store_true', help='also rank Kalshi soft floors (off by default: Dabble only)')
    ap.add_argument('--no-board-check', action='store_true', help='skip the live Dabble board filter')
    ap.add_argument('--min-honest', type=float, default=MIN_HONEST)
    a = ap.parse_args()
    import app, daily_top50 as d
    with app.db() as c:
        data = build(c, a.date, include_kalshi=a.include_kalshi, min_honest=a.min_honest, board_check=not a.no_board_check)
        if not a.no_freeze:
            sid, v, created = d.freeze(c, data); data.update(snapshot_id=sid, version=v, created=created)
    # --no-freeze is a dry run: never overwrite the frozen official list files.
    out = ROOT / 'data/lists' / (f'best20_{a.date}.md' if not a.no_freeze else f'best20_{a.date}.dryrun.md')
    safe_write(out, render(data))
    safe_write(out.with_suffix('.json'), json.dumps(data, indent=2, default=str) + '\n')
    print(json.dumps(dict(off_board=len(data['excluded'].get('off_board', [])), rows=len(data['rows']), version=data.get('version'), snapshot_id=data.get('snapshot_id'), considered=data['considered'])))


if __name__ == '__main__':
    main()
