"""Uncertified diagnostic pick lists, kept fully separate from the certified registry.

These lists are filled from current model output and captured quotes so the
app and 11 AM paper runs can show All100 / Props50 / Unders / Alt50 rows
while the probability registry still admits zero certified picks.

Every list and every row is labelled:

    UNCERTIFIED — diagnostic, not proven edge

They are never marked certified, never written to list_snapshots, and never
merged into research/calibration_registry. Official build() / freeze() paths
are unchanged.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import daily_top50 as d
import top_lists as t
import unders_list
import alt50

UNCERTIFIED = 'UNCERTIFIED — diagnostic, not proven edge'
TAG_PREFIX = 'diagnostic:'
OUT_DIR = Path(__file__).resolve().parent / 'data' / 'lists' / 'diagnostic'


def mark_diagnostic(rows):
    labelled = []
    for row in rows or []:
        item = dict(row)
        item['certified'] = False
        item['diagnostic'] = True
        item['uncertified_label'] = UNCERTIFIED
        note = item.get('reason') or item.get('note') or ''
        if UNCERTIFIED not in str(note):
            item['reason'] = (UNCERTIFIED + ('; ' + note if note else ''))
        labelled.append(item)
    return labelled


def wrap(data, kind, sport, date):
    """Attach the diagnostic banner and a non-certified tag. Never a list: tag."""
    data = dict(data)
    sport = sport or data.get('sport') or 'all'
    data['rows'] = mark_diagnostic(data.get('rows') or [])
    if 'market_only' in data:
        data['market_only'] = mark_diagnostic(data.get('market_only') or [])
    data.update(
        certified=False,
        diagnostic=True,
        uncertified_label=UNCERTIFIED,
        banner=UNCERTIFIED,
        status=f'{UNCERTIFIED}. PAPER only. Not a certified selected-policy list.',
        tag=f'{TAG_PREFIX}{kind}:{sport}',
        kind=kind,
        sport=sport,
        date=date,
        registry_rejected=[],
        empty_reason=None if data.get('rows') else (data.get('empty_reason') or 'No diagnostic candidates after eligibility filters.'),
    )
    rules = dict(data.get('rules') or {})
    rules['diagnostic'] = True
    rules['certified'] = False
    rules['uncertified_label'] = UNCERTIFIED
    rules['source'] = (str(rules.get('source') or '') +
                       ' · diagnostic path: registry gate skipped; not proven edge').strip(' ·')
    data['rules'] = rules
    return data


def dabble_quote_candidates(c, date, now=None, sport=None):
    """Build pick_log-shaped rows from the latest pregame Dabble quotes.

    Official Props50 / Unders read only ranking_source='scheduled_pregame'
    pick_log rows, which the scheduler writes at T-6h. Today's first NBA
    tip is 4:30 PM PT, so that pool is empty all morning even though Dabble
    quotes are already stored. This quote pool is used only by the
    diagnostic path and is never inserted into pick_log.
    """
    now = now or datetime.now(timezone.utc)
    lo, hi = d.day_bounds(date)
    sql = """SELECT q.event_id, q.league, q.player, q.market, q.selection, q.line,
                    q.price, q.fetched_at, e.home, e.away, e.home_abbr, e.away_abbr, e.start_utc
             FROM quotes q
             JOIN events e ON e.event_id = q.event_id
             WHERE q.book='Dabble' AND q.player IS NOT NULL AND q.pregame=1
               AND q.fetched_at IS NOT NULL AND e.start_utc>=? AND e.start_utc<?
               AND e.start_utc>? AND q.fetched_at<=? AND q.fetched_at<e.start_utc"""
    args = [lo, hi, now.isoformat(), now.isoformat()]
    if sport:
        sql += ' AND q.league=?'
        args.append(sport)
    latest = {}
    for row in c.execute(sql, args):
        r = dict(row)
        key = (r['event_id'], r.get('player') or '', r['market'], r['selection'], r.get('line'))
        if key not in latest or r['fetched_at'] > latest[key]['fetched_at']:
            latest[key] = r
    out = []
    for r in latest.values():
        out.append(dict(
            event_id=r['event_id'], league=r['league'], player=r['player'],
            market=r['market'], selection=r['selection'], line=r['line'],
            venue='Dabble', venue_price=r['price'], shown_at=r['fetched_at'],
            start_utc=r['start_utc'], home=r['home'], away=r['away'],
            home_abbr=r['home_abbr'], away_abbr=r['away_abbr'],
            book_prices_json='[]', n_books=0, fair_prob=None, model_prob=None,
            blended_prob=None, flags='[]', ranking_source='diagnostic_dabble_quote',
            candidate_source='dabble_quote',
        ))
    return out


def _merge(existing, extra):
    latest = {}
    for r in list(existing or []) + list(extra or []):
        key = (r.get('event_id'), r.get('player') or '', r.get('market'), r.get('selection'), r.get('line'), r.get('venue'))
        prev = latest.get(key)
        if prev is None or str(r.get('shown_at') or '') > str(prev.get('shown_at') or ''):
            latest[key] = r
    return list(latest.values())


def score_model(rows, date, now=None):
    """Attach current model probabilities to quote-built candidates."""
    now = now or datetime.now(timezone.utc)
    out = []
    as_of = now.isoformat()
    for r in rows:
        item = dict(r)
        if item.get('model_prob') is None:
            mp = t.model_prob(item, date, as_of=as_of)
            prob = (mp or {}).get('prob')
            if prob is not None:
                item['model_prob'] = float(prob)
                item['p_model'] = float(prob)
                item['model_p'] = float(prob)
                if item.get('blended_prob') is None:
                    item['blended_prob'] = float(prob)
        out.append(item)
    return out


def build_all100(c, date, sport='nba', now=None):
    extra = dabble_quote_candidates(c, date, now, sport)
    data = t.build(c, date, sport, 'all100', now=now, diagnostic=True, extra_candidates=extra)
    return wrap(data, 'all100', sport, date)


def build_props50(c, date, sport='nba', now=None):
    extra = dabble_quote_candidates(c, date, now, sport)
    data = t.build(c, date, sport, 'props50', now=now, diagnostic=True, extra_candidates=extra)
    return wrap(data, 'props50', sport, date)


def build_unders(c, date, now=None, sport='nba'):
    extra = score_model(dabble_quote_candidates(c, date, now, sport if sport and sport != 'all' else None), date, now)
    data = unders_list.build(c, date, now=now, diagnostic=True, extra_candidates=extra)
    data = filter_unders_sport(data, sport)
    return wrap(data, 'unders', sport or 'all', date)


def filter_unders_sport(data, sport):
    """Keep only the requested sport's unders in a per-sport diagnostic file.

    unders_list.build has no sport argument: its pool is every league's
    scheduled_pregame unders. build_unders labelled that all-sport board with
    the requested sport, so unders_nfl / unders_nhl files carried NBA rows
    (Dec 11, 16 and 25). sport 'all' (or empty) keeps every league.
    """
    if not sport or sport == 'all':
        return data
    data = dict(data)
    want = str(sport).lower()
    kept = [r for r in (data.get('rows') or []) if str(r.get('league') or '').lower() == want]
    dropped = len(data.get('rows') or []) - len(kept)
    data['rows'] = [dict(r, rank=i + 1) for i, r in enumerate(kept)]
    if dropped:
        data['sport_filter'] = dict(sport=want, dropped_other_sport_rows=dropped)
    if not kept:
        data['empty_reason'] = data.get('empty_reason') or f'No diagnostic {want} unders after the sport filter.'
    return data


def build_alt50(c, date, sport='nba', now=None):
    data = alt50.build(c, date, now=now, sport=sport, diagnostic=True)
    return wrap(data, 'alt50', sport, date)


def build_all(c, date, now=None, sports=('nba',)):
    lists = {}
    for sport in sports:
        lists[f'all100:{sport}'] = build_all100(c, date, sport, now)
        lists[f'props50:{sport}'] = build_props50(c, date, sport, now)
        lists[f'alt50:{sport}'] = build_alt50(c, date, sport, now)
    lists['unders'] = build_unders(c, date, now, sports[0] if len(sports) == 1 else 'all')
    return lists


def to_md(data):
    banner = f"**{UNCERTIFIED}.** Not a certified list. Not proven edge. PAPER only."
    kind = data.get('kind')
    rows = data.get('rows') or []
    title = f"{str(data.get('sport') or '').upper()} {kind} — {data.get('date')}"
    lines = [f"# {title}", '', banner, '',
             f"Generated {data.get('generated_at')} · tag `{data.get('tag')}` · {len(rows)} rows.", '']
    if not rows:
        lines += [data.get('empty_reason') or 'No diagnostic rows.', '']
        return "\n".join(lines) + "\n"
    lines += ['| # | Game / time PT | Who | Market | Side & line | Venue | Model % | Note |',
              '|---|---|---|---|---|---|---|---|']
    for r in rows:
        line = '' if r.get('line') is None else f" {r['line']}"
        who = r.get('who') or r.get('player') or ''
        start_pt = r.get('start_pt') or ''
        strike = r.get('strike')
        side = strike or f"{r.get('selection') or ''}{line}".strip()
        prob = r.get('hit_prob') if r.get('hit_prob') is not None else r.get('cal_p') or r.get('model_prob')
        prob_s = '—' if prob is None else f'{prob:.1%}'
        lines.append(f"| {r.get('rank') or ''} | {r.get('game') or ''} · {start_pt} | {who} | "
                     f"{r.get('market_label') or r.get('market') or ''} | {side} | "
                     f"{r.get('venue') or r.get('venue_label') or ''} | {prob_s} | {UNCERTIFIED} |")
    return "\n".join(lines) + "\n"


def _json_ready(value):
    if isinstance(value, dict):
        return {k: _json_ready(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_ready(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def write(lists, outdir=OUT_DIR):
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    written = []
    for key, data in lists.items():
        kind = data['kind']
        sport = data.get('sport') or 'all'
        date = data['date']
        stem = f'{kind}_{sport}_{date}'
        json_path = outdir / f'{stem}.json'
        md_path = outdir / f'{stem}.md'
        json_path.write_text(json.dumps(_json_ready(data), indent=2) + '\n')
        md_path.write_text(to_md(data))
        written.append(dict(key=key, tag=data['tag'], n=len(data.get('rows') or []), json=str(json_path), md=str(md_path)))
    summary = outdir / f'summary_{next(iter(lists.values()))["date"]}.json'
    summary.write_text(json.dumps(dict(banner=UNCERTIFIED, certified=False, lists=written), indent=2) + '\n')
    return written


def load_saved(kind, sport, date, outdir=OUT_DIR):
    path = Path(outdir) / f'{kind}_{sport}_{date}.json'
    if not path.exists() and kind == 'unders':
        path = Path(outdir) / f'unders_all_{date}.json'
        if not path.exists():
            path = Path(outdir) / f'unders_{sport}_{date}.json'
    if not path.exists():
        return None
    return json.loads(path.read_text())


def connect(db='data/master.db'):
    root = Path(__file__).resolve().parent
    path = Path(db) if Path(db).is_absolute() else root / db
    c = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
    c.row_factory = sqlite3.Row
    return c


def main(date=None, sports=('nba',)):
    date = date or datetime.now(d.PT).date().isoformat()
    c = connect()
    try:
        lists = build_all(c, date, sports=sports)
        written = write(lists)
    finally:
        c.close()
    for row in written:
        print(f"{row['tag']}: {row['n']} rows -> {row['json']}")
    return written


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser(description='Build uncertified diagnostic pick lists')
    p.add_argument('--date')
    p.add_argument('--sport', default='nba')
    args = p.parse_args()
    main(args.date, sports=(args.sport,))
