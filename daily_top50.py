"""Daily Top 50: the day's most-likely-to-hit pregame-frozen picks, frozen as a versioned list snapshot.

Presentation/report layer only. Inputs are pick_log rows written by the pregame freezer
(ranking_source='scheduled_pregame', shown_at < start_utc). Nothing is re-modelled here.
PAPER: no model has beaten closing lines; probabilities are unproven.

CLI:  python3 -m daily_top50 --date YYYY-MM-DD [--format md|json] [--no-freeze] [--grade]
      python3 -m daily_top50 --sport nba|nfl|nhl|mlb|all --list props50|all100|both|alt50   (per-sport lists, see top_lists.py)
"""
import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

TAG = 'list:daily_top50'
PT = ZoneInfo('America/Los_Angeles')
LIMIT = 50
MAX_PER_PLAYER = 2      # distinct markets per player (PRA / points / rebounds are correlated)
MAX_PER_EVENT = 6
PAPER = 'PAPER · unproven vs closing lines · not a recommendation'
ROOT = Path(__file__).resolve().parent

SCHEMA = '''CREATE TABLE IF NOT EXISTS list_snapshots(id INTEGER PRIMARY KEY, tag TEXT NOT NULL, list_date TEXT NOT NULL, version INTEGER NOT NULL,
  created_at TEXT NOT NULL, content_sha TEXT NOT NULL, n INTEGER NOT NULL, rows_json TEXT NOT NULL, params_json TEXT, UNIQUE(tag,list_date,version));
CREATE TABLE IF NOT EXISTS list_grades(snapshot_id INTEGER NOT NULL, idx INTEGER NOT NULL, result TEXT NOT NULL, graded_at TEXT NOT NULL, PRIMARY KEY(snapshot_id,idx));
CREATE TABLE IF NOT EXISTS list_row_voids(id INTEGER PRIMARY KEY, snapshot_id INTEGER, tag TEXT, list_date TEXT, version INTEGER, row_key TEXT, reason TEXT, voided_at TEXT, UNIQUE(snapshot_id,row_key));'''


from list_guard import safe_write


def registry_review(rows, now=None):
    """Final selected-population review; retains rejected comparator forecasts."""
    from research.calibration_registry.adapters import review
    return review(rows, 'daily_top50', now)

def ensure(c):
    for statement in SCHEMA.split(";"):
        if statement.strip(): c.execute(statement)


def row_key(row, idx):
    # Snapshot-local ordinal: stable even when duplicate legs exist.
    return str(idx)


def grades(c, snapshot_id):
    out = dict(c.execute('SELECT idx,result FROM list_grades WHERE snapshot_id=?', (snapshot_id,)).fetchall())
    for key, in c.execute('SELECT row_key FROM list_row_voids WHERE snapshot_id=?', (snapshot_id,)):
        out[int(key)] = 'void'
    return out


def _ts(s):
    return datetime.fromisoformat(str(s).replace('Z', '+00:00'))


def day_bounds(date):
    d = datetime.fromisoformat(date).replace(tzinfo=PT)
    return d.astimezone(timezone.utc).isoformat(), (d + timedelta(days=1)).astimezone(timezone.utc).isoformat()


def american(p):
    if p is None: return None
    try: p = float(p)
    except (TypeError, ValueError): return None
    return p if abs(p) >= 100 else None


def fmt_price(p):
    p = american(p)
    return '—' if p is None else f'{p:+.0f}'


def dec(p):
    return 1 + (p / 100 if p > 0 else 100 / -p)


def junk(r):
    """Rows that are not real bets: missing probabilities, placeholder 50%, Dabble game lines, penny Kalshi contracts."""
    if r.get('model_prob') is None or r.get('fair_prob') is None or r.get('blended_prob') is None: return 'missing model or market probability'
    if abs(r['blended_prob'] - .5) < 1e-9 and abs(r['model_prob'] - .5) < 1e-9: return 'placeholder 50%'
    if r.get('venue') == 'Dabble' and not r.get('player'): return 'Dabble game line (Dabble is props only)'
    if r.get('venue') == 'Kalshi' and r.get('venue_price') is not None and not (0.06 < float(r['venue_price']) < 0.97): return 'Kalshi contract priced outside 6¢–97¢'
    if any('model disagrees strongly' in f for f in (json.loads(r.get('flags') or '[]') if isinstance(r.get('flags'), str) else (r.get('flags') or []))): return 'model disagrees strongly with market (likely missing info)'
    return None


def best_price(r):
    """Best American price at the exact line and side across captured books (frozen with the pick)."""
    try: books = json.loads(r.get('book_prices_json') or '[]')
    except ValueError: books = []
    same = [b for b in books if b.get('selection') == r['selection'] and b.get('line') == r.get('line') and american(b.get('price')) is not None]
    if not same: return None, None
    b = max(same, key=lambda b: dec(american(b['price'])))
    return b['book'], american(b['price'])


def kalshi_alts(c, r, limit=3):
    """Kalshi alternate strikes for the same game market and side, captured at or before the pick was frozen."""
    if r.get('player') or r['market'] not in ('SPREAD', 'TOTAL'): return []
    last = c.execute("SELECT max(fetched_at) FROM quotes WHERE book='Kalshi' AND event_id=? AND market=? AND selection=? AND fetched_at<=?",
                     (r['event_id'], r['market'], r['selection'], r['shown_at'])).fetchone()[0]
    if not last: return []
    rows = c.execute("SELECT line,price FROM quotes WHERE book='Kalshi' AND event_id=? AND market=? AND selection=? AND fetched_at=? AND line IS NOT ?",
                     (r['event_id'], r['market'], r['selection'], last, r.get('line'))).fetchall()
    rows = sorted(rows, key=lambda q: abs((q[0] or 0) - (r.get('line') or 0)))[:limit]
    return [dict(line=q[0], price=q[1]) for q in rows]


def market_name(m):
    import picks_view
    return picks_view.market_name(m)


def reason(r):
    """One line, computed only from stored fields."""
    bits = []
    if r.get('projected_stat') is not None and r.get('line') is not None:
        bits.append(f"projects {r['projected_stat']:.1f} vs line {r['line']:g} ({r['projected_stat'] - r['line']:+.1f})")
    bits.append(f"no-vig {r['fair_prob']:.1%}" + (f" across {r['n_books']} book{'s' if r['n_books'] != 1 else ''}" if r.get('n_books') else ''))
    if r.get('confidence'): bits.append(f"{r['confidence']} confidence")
    flags = (json.loads(r.get('flags') or '[]') if isinstance(r.get('flags'), str) else (r.get('flags') or []))
    if any('non-standard Dabble multiplier' in f for f in flags): bits.append('Dabble multiplier non-standard (payout unknown)')
    return '; '.join(bits)


def candidates(c, date, now):
    lo, hi = day_bounds(date)
    rows = [dict(r) for r in c.execute("""SELECT p.*, e.home, e.away, e.home_abbr, e.away_abbr FROM pick_log p LEFT JOIN events e ON e.event_id=p.event_id
        WHERE p.ranking_source='scheduled_pregame' AND p.shown_at<p.start_utc AND p.start_utc>=? AND p.start_utc<? AND p.start_utc>? AND p.shown_at<=?""",
        (lo, hi, now.isoformat(), now.isoformat()))]
    latest = {}
    for r in rows:  # latest pregame freeze of each exact leg
        k = (r['event_id'], r.get('player') or '', r['market'], r['selection'], r.get('line'))
        if k not in latest or (r['shown_at'], r['id']) > (latest[k]['shown_at'], latest[k]['id']): latest[k] = r
    from engine import injury_gate
    return injury_gate.load(now).filter(list(latest.values()))


def build(c, date, now=None, limit=LIMIT):
    now = now or datetime.now(timezone.utc)
    rows = candidates(c, date, now)
    excluded = {}
    good = []
    for r in rows:
        why = junk(r)
        if not why and r.get('venue') == 'Kalshi':
            from top_lists import venue_eligibility
            why = venue_eligibility(c, r, now)
        if why: excluded[why] = excluded.get(why, 0) + 1
        else: good.append(r)
    good.sort(key=lambda r: (r['blended_prob'], r['model_prob']), reverse=True)
    out, seen, per_player, per_event = [], set(), {}, {}
    for r in good:
        pm = (r['event_id'], r.get('player') or '', r['market'] if r.get('player') else 'game:' + r['market'])
        if pm in seen: excluded['duplicate strike/side of same player-market'] = excluded.get('duplicate strike/side of same player-market', 0) + 1; continue
        if r.get('player') and per_player.get((r['event_id'], r['player']), 0) >= MAX_PER_PLAYER:
            excluded[f'over {MAX_PER_PLAYER} markets for one player'] = excluded.get(f'over {MAX_PER_PLAYER} markets for one player', 0) + 1; continue
        if per_event.get(r['event_id'], 0) >= MAX_PER_EVENT:
            excluded[f'over {MAX_PER_EVENT} legs from one game'] = excluded.get(f'over {MAX_PER_EVENT} legs from one game', 0) + 1; continue
        seen.add(pm); per_event[r['event_id']] = per_event.get(r['event_id'], 0) + 1
        if r.get('player'): per_player[(r['event_id'], r['player'])] = per_player.get((r['event_id'], r['player']), 0) + 1
        book, price = best_price(r)
        sel = r['selection']
        who = r['player'] or (r.get('home') if sel == 'home' else r.get('away') if sel == 'away' else f"{r.get('away')} @ {r.get('home')}")
        venue_price = r.get('venue_price')
        venue_txt = ("Dabble (pick'em)" if r.get('venue') == 'Dabble' else
                     f"Kalshi {float(venue_price)*100:.0f}¢" if r.get('venue') == 'Kalshi' and venue_price is not None else
                     f"{r.get('venue')} {fmt_price(venue_price)}" if r.get('venue') else '—')
        if r.get('venue') == 'Kalshi' and r.get('line_as_of'):
            venue_txt += ' · ' + _ts(r['line_as_of']).astimezone(PT).strftime('%-I:%M %p PT')
        out.append(dict(rank=len(out) + 1, pick_log_id=r['id'], pick_id=r.get('pick_id'), leg_key=r.get('leg_key'), league=r['league'], event_id=r['event_id'],
                        game=f"{r.get('away') or '?'} @ {r.get('home') or '?'}", start_utc=r['start_utc'],
                        start_pt=_ts(r['start_utc']).astimezone(PT).strftime('%-I:%M %p PT'), player=r.get('player'), who=who,
                        market=r['market'], market_label=market_name(r['market']), selection=sel, line=r.get('line'),
                        venue=r.get('venue'), venue_price=venue_price, venue_text=venue_txt, best_book=book, best_price=price,
                        kalshi_alts=kalshi_alts(c, r), hit_prob=r['blended_prob'], model_prob=r['model_prob'], market_prob=r['fair_prob'],
                        edge=r['blended_prob'] - r['fair_prob'], confidence=r.get('confidence'), reason=reason(r), frozen_at=r['shown_at'], shown_at=r['shown_at'],
                        model_version=r.get('model_version')))
        from models.history_metadata import snapshot
        out[-1].update(snapshot(r))
        if len(out) >= limit: break
    from engine import blowout
    from models.history_metadata import annotate
    from engine import injury_gate
    out = injury_gate.load(now).filter([annotate(blowout.annotate(r)) for r in out])
    out, registry_rejected = registry_review(out, now)
    return dict(registry_rejected=registry_rejected, tag=TAG, date=date, generated_at=now.isoformat(), status=PAPER+' · shared registry gate', rows=out, considered=len(rows), excluded=excluded,
                rules=dict(limit=limit, max_per_player=MAX_PER_PLAYER, max_per_event=MAX_PER_EVENT, source="pick_log scheduled_pregame, shown_at<start_utc, start_utc>generated_at",
                           sort='blended (calibrated) probability, descending'))


def content_sha(rows):
    keep = [{k: r.get(k) for k in ('event_id', 'player', 'market', 'selection', 'line', 'hit_prob', 'market_prob', 'best_price', 'venue_price', 'raw_model_prob', 'cal_p', 'market_nv', 'capture_probabilities')} for r in rows]
    from models.history_metadata import FIELDS
    for frozen, row in zip(keep, rows):
        frozen.update({k: row.get(k) for k in ('pregame_starter', 'in_lineup', 'lineup_evidence_source')})
        frozen.update({k: row.get(k) for k in FIELDS})
        if row.get('kalshi_ticker'):
            frozen.update(kalshi_ticker=row['kalshi_ticker'], flags=row.get('flags'), calibration=row.get('calibration'))
    return hashlib.sha256(json.dumps(keep, sort_keys=True, default=str).encode()).hexdigest()


def freeze(c, data):
    """Append-only: new version only when the content changed. Returns (snapshot_id, version, created)."""
    if data.get('diagnostic') or data.get('certified') is False or str(data.get('tag') or '').startswith('diagnostic:'):
        raise ValueError('refusing to freeze uncertified diagnostic lists into list_snapshots')
    ensure(c)
    from models.history_metadata import annotate
    from models.capture_probabilities import freeze as freeze_probabilities
    from engine.blowout import freeze_lineup
    stamp = datetime.now(timezone.utc)
    data['rows'] = [freeze_probabilities(annotate(freeze_lineup(r)), stamp) for r in data['rows']]
    if not data['rows'] and data.get('kind') not in ('alt50', 'unders', 'props50', 'placeable'): return None, None, False
    from period_markets import freeze_period_availability
    periods = freeze_period_availability(c, *day_bounds(data['date']),
                                       data['generated_at'], data.get('sport', 'all'))
    sha = content_sha(data['rows'])
    if data.get('kind') == 'unders':
        provenance = dict(replay_at=data.get('rules', {}).get('replay_at'),
                          lineup_status=[r.get('lineup_status') for r in data['rows']])
        sha = hashlib.sha256((sha + json.dumps(provenance, sort_keys=True)).encode()).hexdigest()
    # Coverage is frozen evidence: a changed count must survive an unchanged board.
    sha = hashlib.sha256((sha + json.dumps(periods, sort_keys=True)).encode()).hexdigest()
    if data.get('kind') in ('unders', 'props50', 'placeable') and not data['rows']:
        # An empty board's explanation is content, too; persist changed evidence.
        evidence = dict(readiness=data.get('rules', {}).get('readiness_counts'), excluded=data.get('excluded'), considered=data.get('considered'), empty_reason=data.get('rules', {}).get('empty_reason'),
                        qualifies=data.get('rules', {}).get('qualifies'),
                        qualification_rule=data.get('rules', {}).get('qualification_rule'))
        sha = hashlib.sha256((sha + json.dumps(evidence, sort_keys=True, default=str)).encode()).hexdigest()
    tag = data.get('tag') or TAG
    last = c.execute('SELECT id,version,content_sha FROM list_snapshots WHERE tag=? AND list_date=? ORDER BY version DESC LIMIT 1', (tag, data['date'])).fetchone()
    if last and last[2] == sha: return last[0], last[1], False
    v = (last[1] + 1) if last else 1
    cur = c.execute('INSERT INTO list_snapshots(tag,list_date,version,created_at,content_sha,n,rows_json,params_json) VALUES(?,?,?,?,?,?,?,?)',
                    (tag, data['date'], v, data['generated_at'], sha, len(data['rows']), json.dumps(data['rows'], default=str),
                     json.dumps(dict(rules=data['rules'], excluded=data['excluded'], considered=data['considered'], market_only=data.get('market_only', []), as_of=data.get('as_of'), verification=data.get('verification'), period_availability=periods), default=str)))
    return cur.lastrowid, v, True


def snapshots(c, date=None, tag=TAG):
    ensure(c)
    q = 'SELECT * FROM list_snapshots WHERE tag=?' + (' AND list_date=?' if date else '') + ' ORDER BY list_date DESC, version DESC'
    from engine import injury_gate
    evidence = injury_gate.load()
    today = datetime.now(PT).date().isoformat()
    out = [dict(r, rows=json.loads(r['rows_json']), params=json.loads(r['params_json'] or '{}')) for r in c.execute(q, (tag, date) if date else (tag,))]
    for snap in out:
        if snap['list_date'] >= today:
            snap['rows'] = evidence.filter([dict(r, _snapshot_index=i) for i, r in enumerate(snap['rows'])])
            snap['n'] = len(snap['rows'])
    return out


def official(c, tag=TAG):
    """Graded list per date = version 1 (first frozen list; later versions never replace it, so no cherry-picking).
    tag='*' returns v1 of every list:* tag (legacy Top 50 and the per-sport Props 50 / All 100 lists)."""
    ensure(c)
    if tag == '*':
        out = [dict(r, rows=json.loads(r['rows_json'])) for r in c.execute("SELECT * FROM list_snapshots WHERE tag LIKE 'list:%' AND version=1 ORDER BY list_date, tag")]
        # Per-sport top lists switched to our-model-only probabilities on 2026-10-21. Where v1 predates that, the FIRST version built under
        # the model-only rules (rows carry 'market_source') is also graded; deterministic, never a later or better-looking version.
        have = {(s['tag'], s['list_date']) for s in out if '"market_source"' in s['rows_json']}
        for r in c.execute("SELECT * FROM list_snapshots WHERE (tag LIKE 'list:top50_props:%' OR tag LIKE 'list:top100_all:%') AND version>1 AND rows_json LIKE ? ORDER BY list_date, tag, version", ('%"market_source"%',)):
            if (r['tag'], r['list_date']) not in have:
                have.add((r['tag'], r['list_date'])); out.append(dict(r, rows=json.loads(r['rows_json'])))
        return out
    return [dict(r, rows=json.loads(r['rows_json'])) for r in c.execute('SELECT * FROM list_snapshots WHERE tag=? AND version=1 ORDER BY list_date', (tag,))]


def grade(a):
    """Grade official lists from ESPN finals/box scores via app.grade. Unresolved stays ungraded (never assumed DNP)."""
    n = 0
    # Resolve results with no write transaction open: a.grade may fetch a box score, and fetch()
    # logs a receipt on its own connection, which deadlocks against an open write here.
    pending = []
    with a.db() as c:
        ensure(c)
        for s in official(c, '*'):
            done = grades(c, s['id'])
            pending += [(s['id'], i, 'void') for i, result in done.items() if result == 'void']
            for i, r in enumerate(s['rows']):
                if i in done: continue
                e = c.execute('SELECT * FROM events WHERE event_id=?', (r['event_id'],)).fetchone()
                if c.in_transaction: c.commit()
                res = a.grade(dict(market=r['market'], selection=r['selection'], line=r['line'], player=r['player'], venue=r.get('venue'), manual_result=None), e)
                if res in ('win', 'loss', 'push', 'void'):
                    pending.append((s['id'], i, res)); n += 1
    with a.db() as c:
        for sid, i, res in pending:
            c.execute('INSERT OR IGNORE INTO list_grades VALUES(?,?,?,?)', (sid, i, res, datetime.now(timezone.utc).isoformat()))
    with a.db() as c:
        try:
            import top_lists
            top_lists.write_calibration(c, Path(os.environ.get('MB_DATA_DIR', ROOT / 'data')) / 'iteration')
        except Exception as ex:
            print(f'model calibration report failed: {ex}', file=sys.stderr)
    return n


def scorecard(c, tag=TAG):
    """Running hit rate vs expected (mean frozen hit probability) over graded legs of official lists."""
    ensure(c)
    days, wins, losses, pushes, exp = [], 0, 0, 0, 0.0
    for s in official(c, tag):
        g = grades(c, s['id'])
        w = sum(v == 'win' for v in g.values()); l = sum(v == 'loss' for v in g.values()); p = sum(v == 'push' for v in g.values())
        e = sum(s['rows'][i]['hit_prob'] for i, v in g.items() if v in ('win', 'loss') and i < len(s['rows']))
        days.append(dict(date=s['list_date'], n=s['n'], graded=w + l + p, wins=w, losses=l, pushes=p, hit_rate=w / (w + l) if w + l else None, expected=e / (w + l) if w + l else None))
        wins += w; losses += l; pushes += p; exp += e
    n = wins + losses
    return dict(days=days, wins=wins, losses=losses, pushes=pushes, graded=n, hit_rate=wins / n if n else None, expected=exp / n if n else None)


def registry_empty_reason(data):
    """Distinguish certification rejection from missing or stale input data."""
    rejected = data.get('registry_rejected') or []
    if data.get('rows') or not rejected:
        return None
    from collections import Counter
    counts = Counter()
    for row in rejected:
        reasons = row.get('registry_reasons') or []
        primary = [x for x in reasons if x in (
            'registry_expired_or_evaluation_not_started',
            'no_operational_certificate_for_exact_selected_policy_scope',
            'activation_disabled_fail_closed') or x.startswith('registry_unavailable:')]
        counts.update(primary or reasons[:1] or [row.get('registry_reason') or 'unknown'])
    detail = '; '.join(f'{k}: {v}' for k, v in counts.most_common())
    return (f'No certified selected-policy probabilities: calibration registry rejected '
            f'{len(rejected)} eligible legs ({detail}).')


def to_md(data, version=None):
    L = [f"# Daily Top 50 — {data['date']}", '', f"**{PAPER}.** Sorted by our blended (calibrated) hit probability, most to least likely. "
         f"Generated {_ts(data['generated_at']).astimezone(PT).strftime('%a %b %-d %-I:%M %p PT')}" + (f" · frozen as `{TAG}` v{version}" if version else ' · not frozen') + '.', '',
         '| # | Sport | Game / time PT | Player / team | Market | Side & line | Venue | Best book price | Model % | No-vig | Edge | Reason |', '|' + '---|' * 12]
    for r in data['rows']:
        alts = '; Kalshi alts ' + ', '.join(f"{a['line']:+g} {fmt_price(a['price'])}" for a in r['kalshi_alts']) if r['kalshi_alts'] else ''
        line = '' if r['line'] is None else f" {r['line']:g}"
        L.append(f"| {r['rank']} | {r['league'].upper()} | {r['game']} · {r['start_pt']} | {r['who']} | {r['market_label']} | {r['selection'].title()}{line} | {r['venue_text']} | "
                 f"{(r['best_book'] + ' ' + fmt_price(r['best_price'])) if r['best_book'] else '—'}{alts} | {r['hit_prob']:.1%} | {r['market_prob']:.1%} | {r['edge']*100:+.1f} pts | {r['reason']} |")
    if not data['rows']: L.append('| — | ' + (registry_empty_reason(data) or 'No eligible pregame-frozen picks for games that have not started.') + ' |' + ' |' * 10)
    L += ['', f"Considered {data['considered']} frozen legs. Excluded: " + ('; '.join(f'{k}: {v}' for k, v in sorted(data['excluded'].items(), key=lambda x: -x[1])) or 'none') + '.',
          '', 'Rules: one bet per player-market (no alt strikes of the same prop), at most 2 markets per player and 6 legs per game; Dabble lists player props only. '
          'Hit probability is the frozen blended probability; edge = hit probability − no-vig market probability. Best book price is the best captured price at the exact line and side.']
    if data.get('kalshi_refresh'): L.insert(2, data['kalshi_refresh'] + '\n')
    return '\n'.join(L) + '\n'


def refresh_kalshi():
    try:
        from recorder.kalshi_refresh import refresh
        result = refresh()
        if result.get('skipped'): return 'Kalshi refresh skipped: ' + result['skipped']
        if result.get('errors'): return 'Kalshi refresh incomplete: public API capture failed'
        return 'Kalshi refreshed ' + _ts(result['refreshed_at']).astimezone(PT).strftime('%-I:%M %p PT')
    except Exception:
        return 'Kalshi refresh failed'


def main(argv=None):
    ap = argparse.ArgumentParser(description='Daily Top 50 list (paper).')
    ap.add_argument('--date', default=datetime.now(PT).date().isoformat())
    ap.add_argument('--format', choices=('md', 'json'), default='md')
    ap.add_argument('--no-freeze', action='store_true')
    ap.add_argument('--grade', action='store_true', help='grade official lists from finals/box scores (network: ESPN)')
    ap.add_argument('--limit', type=int, default=None)
    ap.add_argument('--sport', choices=('nba', 'nfl', 'nhl', 'mlb', 'all'), help='per-sport lists (Props 50 / All 100)')
    ap.add_argument('--list', dest='kind', choices=('props50', 'all100', 'both', 'legacy', 'alt50'), help='props50 = Dabble props; all100 = props + games; alt50 = live-verified Kalshi YES alts')
    args = ap.parse_args(argv)
    if args.kind == 'legacy' and args.sport:
        ap.error('--list legacy builds the all-sport Top 50; drop --sport (BUG-039: was KeyError in top_lists.build)')
    sys.path.insert(0, str(ROOT))
    import app
    if args.grade:
        print(f'graded {grade(app)} legs'); return 0
    if args.kind == 'alt50':
        return run_alt50(app, args)
    args.kalshi_refresh = refresh_kalshi()
    if args.sport or args.kind not in (None, 'legacy'):
        return per_sport(app, args)
    args.limit = args.limit or LIMIT
    with app.db() as c:
        data = build(c, args.date, limit=args.limit)
        data['kalshi_refresh'] = args.kalshi_refresh
        sid, version, created = (None, None, False) if args.no_freeze else freeze(c, data)
    out = ROOT / 'data' / 'lists'; out.mkdir(parents=True, exist_ok=True)
    path = out / f"top50_{args.date}.{args.format}"
    path = safe_write(path, to_md(data, version) if args.format == 'md' else json.dumps(dict(data, version=version), indent=2, default=str))
    print(f"{path} · {len(data['rows'])} rows · " + (f"v{version} {'created' if created else 'unchanged'}" if version else 'not frozen'))
    return 0


def run_alt50(app, args):
    import alt50
    sport = args.sport or 'all'
    with app.db() as c:
        data = alt50.build(c, args.date, sport=sport)
        sid, version, created = (None, None, False) if args.no_freeze else freeze(c, data)
    out = ROOT / 'data' / 'lists'
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"alt50_{sport}_{args.date}.{args.format}"
    path = safe_write(path, alt50.to_md(data, version) if args.format == 'md' else json.dumps(dict(data, version=version), indent=2))
    print(f"{path} · {data['tag']} · {len(data['rows'])} rows")
    print('Verification: ' + json.dumps(data['verification'], sort_keys=True))
    return 0


def per_sport(app, args):
    import top_lists as t
    sports = t.SPORTS if args.sport in (None, 'all') else (args.sport,)
    kinds = ('props50', 'all100') if args.kind in (None, 'both') else (args.kind,)
    out = ROOT / 'data' / 'lists'; out.mkdir(parents=True, exist_ok=True)
    with app.db() as c:
        for sport in sports:
            for kind in kinds:
                data = t.build(c, args.date, sport, kind, limit=args.limit)
                data['kalshi_refresh'] = getattr(args, 'kalshi_refresh', '')
                sid, version, created = (None, None, False) if args.no_freeze else freeze(c, data)
                c.commit()   # release the write lock before the next build opens its own connection
                path = out / f"{kind}_{sport}_{args.date}.{args.format}"
                safe_write(path, t.to_md(data, version) if args.format == 'md' else json.dumps(dict(data, version=version), indent=2, default=str))
                src = {}
                for r in data['rows']: src[r['prob_source']] = src.get(r['prob_source'], 0) + 1
                print(f"{path} · {data['tag']} · {len(data['rows'])} rows {src or ''} · " + (f"v{version} {'created' if created else 'unchanged'}" if version else 'not frozen'))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
