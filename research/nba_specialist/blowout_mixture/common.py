"""Shared loaders for the Dec 2026 paper-only NBA blowout / teammate-mixture test.

Reads only: data/leg_prob_sidecar.jsonl (archived Kalshi alt-leg snapshots),
data/predictions/nba_<date>*.json (archived pregame forecast snapshots), and a
local ESPN summary cache under research/nba_specialist/blowout_mixture/cache/.
Never opens any *.db file.
"""
import json, os, re, math, glob, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
PRED = ROOT / 'data/predictions'
SIDECAR = ROOT / 'data/leg_prob_sidecar.jsonl'
CACHE = HERE / 'cache'
SERIES = {'KXNBAPTS': 'player_points', 'KXNBAREB': 'player_rebounds',
          'KXNBAAST': 'player_assists', 'KXNBA3PT': 'player_threes'}
STAT_KEY = {'player_points': 'PTS', 'player_rebounds': 'REB',
            'player_assists': 'AST', 'player_threes': '3PT'}


def norm(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'\b(jr|sr|ii|iii|iv)\b\.?', '', s)
    return re.sub(r'[^a-z]', '', s)


def load_legs():
    """Latest pre-tip snapshot per (ticker, side) for NBA Kalshi alt props."""
    legs = {}
    with open(SIDECAR) as f:
        for line in f:
            if '"nba"' not in line:
                continue
            d = json.loads(line)
            if d.get('sport') != 'nba' or d.get('kind') != 'snapshot':
                continue
            if d['computed_at'] >= d['tip']:
                continue
            k = (d['ticker'], d['side'])
            if k not in legs or d['computed_at'] > legs[k]['computed_at']:
                legs[k] = d
    return list(legs.values())


def parse_ticker(t):
    # KXNBAPTS-26DEC04SASDAL-DALMCHRISTIE0-15 ; strike = YES threshold (X >= strike)
    series, game, who, strike = t.split('-')
    m = re.match(r'([A-Z]{2,4}?)([A-Z])([A-Z]+?)(\d*)$', who)
    return dict(series=series, market=SERIES.get(series), game=game, who=who,
                strike=int(strike))


_pred_index = None


def pred_index():
    """Map generated-timestamp -> file path for every archived NBA prediction snapshot."""
    global _pred_index
    if _pred_index is None:
        _pred_index = {}
        for p in sorted(PRED.glob('nba_2026-1[12]-*.json')):
            if 'provenance' in p.name:
                continue
            try:
                with open(p) as f:
                    head = f.read(400)
                g = re.search(r'"generated":\s*"([^"]+)"', head)
                if g:
                    _pred_index.setdefault(g.group(1), str(p))
            except OSError:
                pass
    return _pred_index


_pred_cache = {}


def load_pred(path):
    if path not in _pred_cache:
        if len(_pred_cache) > 6:
            _pred_cache.clear()
        _pred_cache[path] = json.load(open(path))
    return _pred_cache[path]


def find_player(players, event_id, who):
    """Match Kalshi code TEAM + first initial + surname [+ position] [+ jersey] within one event."""
    cands = [(k, p) for k, p in players.items() if str(p.get('event_id')) == str(event_id)]
    code = re.sub(r'\d+$', '', who).lower()
    hits = []
    for k, p in cands:
        nm = (p.get('display') or k).split()
        if len(nm) < 2:
            continue
        key = norm(nm[0])[:1] + norm(' '.join(nm[1:]))
        for tl in (2, 3, 4):
            rest = code[tl:]
            if rest == key or (rest.startswith(key) and rest[len(key):] in ('pg', 'sg', 'sf', 'pf', 'c', 'g', 'f')):
                hits.append((k, p)); break
    if len(hits) > 1:
        team = [h for h in hits if code.startswith(str(h[1].get('team', '')).lower())]
        hits = team if len(team) == 1 else hits
    return hits[0] if len(hits) == 1 else None


def cdf_lt(pmf, x):
    """P(X < x) for a PMF on 0..n, with x possibly non-integer (linear CDF interpolation).

    For integer x this is sum(pmf[:x]). Scaling: P(sX < s0) = P(X < s0/s)."""
    if x <= 0:
        return 0.0
    n = len(pmf)
    cum = [0.0]
    for v in pmf:
        cum.append(cum[-1] + v)
    # cum[i] = P(X < i) = P(X <= i-1)
    if x >= n:
        return min(1.0, cum[-1])
    i = int(math.floor(x)); fr = x - i
    return cum[i] + fr * (cum[min(i + 1, n)] - cum[i])


def p_no(pmf, strike, scale=1.0):
    """P(stat < strike) when the stat distribution is mean-scaled by 'scale'."""
    tot = sum(pmf)
    if tot <= 0:
        return None
    pmf = [v / tot for v in pmf]
    if scale <= 0:
        return 1.0
    # continuity: integer strike boundary sits at strike-0.5 on a continuous scale
    return cdf_lt(pmf, (strike - 0.5) / scale + 0.5)


def summary(event_id):
    p = CACHE / 'summary' / f'{event_id}.json'
    return json.load(open(p)) if p.exists() else None


def box_lines(event_id):
    """{(team_abbr, norm_name): dict(min, PTS, REB, AST, 3PT, starter, dnp, athlete_id)} from cached ESPN summary."""
    d = summary(event_id)
    if not d:
        return None, None
    st = d.get('header', {}).get('competitions', [{}])[0].get('status', {}).get('type', {}).get('name')
    out = {}
    for team in d.get('boxscore', {}).get('players', []):
        ab = team['team']['abbreviation']
        for s in team.get('statistics', [])[:1]:
            names = s['names']
            for a in s.get('athletes', []):
                row = dict(team=ab, name=a['athlete']['displayName'], athlete_id=str(a['athlete']['id']),
                           starter=bool(a.get('starter')), dnp=bool(a.get('didNotPlay')) or not a.get('stats'))
                if a.get('stats'):
                    v = dict(zip(names, a['stats']))
                    try:
                        row['min'] = float(v.get('MIN') or 0)
                    except ValueError:
                        row['min'] = 0.0
                    for key in ('PTS', 'REB', 'AST'):
                        row[key] = int(v.get(key) or 0)
                    row['3PT'] = int(str(v.get('3PT', '0-0')).split('-')[0] or 0)
                else:
                    row['min'] = 0.0
                out[row['athlete_id']] = row
    return st, out
