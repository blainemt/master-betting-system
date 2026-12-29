"""Offline, read-only snapshot and deterministic pregame feature construction."""
import collections
import json
import sqlite3
import numpy as np

DB = '/workspace/master-betting/data/game_lines.db'
CUTOFF = '2026-10-21'


def regular(e):
    return e['context'].get('game_type') == 'REG' if e['sport'] == 'NFL' else e['context'].get('season_type') == 2


def load(db=DB):
    c = sqlite3.connect('file:' + str(db) + '?mode=ro', uri=True)
    c.row_factory = sqlite3.Row
    events = {}
    for r in c.execute('SELECT e.*, c.features_json, r.home_score,r.away_score,r.ot FROM game_events e JOIN game_context c USING(event_key) LEFT JOIN game_results r USING(event_key) ORDER BY event_key'):
        e = dict(r); e['context'] = json.loads(e.pop('features_json')); events[e['event_key']] = e
    lines = [dict(r) for r in c.execute('SELECT * FROM game_lines ORDER BY event_key,market,source,book_or_source')]
    c.close()
    return events, lines


def features(events):
    """No current-season outcomes enter ratings. Schedule counts use only dates."""
    valid = [e for e in events.values() if regular(e)]
    seasons = {s: sorted({e['season'] for e in valid if e['sport'] == s and e['completed']}) for s in ('NBA','NFL','NHL')}
    stats = collections.defaultdict(list)
    for e in valid:
        if e['completed'] and e['home_score'] is not None and e['game_date'] <= CUTOFF:
            margin = e['home_score'] - e['away_score']; total = e['home_score'] + e['away_score']
            stats[e['sport'], e['season'], e['home']].append((margin,total))
            stats[e['sport'], e['season'], e['away']].append((-margin,total))
    counts = collections.Counter(); meetings = collections.Counter()
    for e in sorted(valid, key=lambda e:(e['game_date'],e['event_key'])):
        s,y = e['sport'],e['season']; ctx = e['context']; f = {}
        f['fold_eligible'] = sum(t < y for t in seasons[s]) >= 3
        for side in ('home','away'):
            key = (s,y,e[side]); counts[key] += 1; f[side+'_count'] = counts[key]
            # NFL native rest is scheduled elapsed days, never incomplete-cache gaps.
            f[side+'_rest'] = float(ctx[side+'_rest']) if s == 'NFL' and ctx.get(side+'_rest') else None
            prior = stats.get((s,y-1,e[side]), [])
            if prior:
                league = [v for (sp,sy,_),vs in stats.items() if sp == s and sy == y-1 for v in vs]
                league_total = np.mean([v[1] for v in league]); weight = 8 if s == 'NFL' else 20
                f[side+'_margin'] = sum(v[0] for v in prior)/(len(prior)+weight)
                f[side+'_total'] = (sum(v[1] for v in prior)+weight*league_total)/(len(prior)+weight)
        pair = (s,y,*sorted((e['home'],e['away'])))
        meetings[pair] += 1
        f['division_second'] = str(ctx.get('div_game')) == '1' and meetings[pair] == 2
        if all(k in f for k in ('home_margin','away_margin','home_total','away_total')):
            f['pred_margin'] = f['home_margin']-f['away_margin']+{'NBA':2,'NFL':2,'NHL':.15}[s]
            f['pred_total'] = (f['home_total']+f['away_total'])/2
        e['features'] = f
    return seasons


def consensus(quotes):
    """Select an offered line then a real quote pair; never synthesize prices."""
    if not quotes:
        return None
    # Original nflverse and its mirror are a single feed; original wins.
    if any(q['source'] == 'nflverse' for q in quotes):
        quotes = [q for q in quotes if q['source'] != 'finned_mirror']
    quotes = sorted(quotes,key=lambda q:(q['source'],q['book_or_source']))
    values = [q['line'] for q in quotes if q['line'] is not None]
    if values:
        med = float(np.median(values))
        chosen = min(values,key=lambda v:(abs(v-med),abs(v)))
        quotes = [q for q in quotes if q['line'] == chosen]
    return quotes
