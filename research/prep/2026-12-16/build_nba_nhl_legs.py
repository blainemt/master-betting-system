#!/usr/bin/env python3
"""Draft NBA/NHL candidate legs for Wed Dec 16 2026 from standalone model runs (writes redirected into model_runs/).
Real model p only (pmf survival at the X+ line). Rules: raw p >= 0.50; skip bid/ask spread > 20c; skip players
questionable / out / doubtful / day-to-day (model status + ESPN injuries); flag legs on the main (closest-to-50%) line;
tag same-game NO scoring props for the max-3-per-ticket cap. Read-only Kalshi GETs. Writes only under research/prep/2026-12-16/."""
import sys, json, re, unicodedata, datetime as dt, urllib.request, collections
from zoneinfo import ZoneInfo
sys.path.insert(0, '/workspace/master-betting/research/live_snipe'); import kq
PT = ZoneInfo('America/Los_Angeles')
PREP = '/workspace/master-betting/research/prep/2026-12-16'
MR = PREP + '/model_runs'
PRED = {'nba': MR + '/nba/mirror/workspace/master-betting/data/predictions/nba_2026-12-16.json',
        'nhl': MR + '/nhl/mirror/workspace/master-betting/data/predictions/nhl_2026-12-16.json'}
SER = {'nba': {'KXNBAPTS': 'player_points', 'KXNBAREB': 'player_rebounds', 'KXNBAAST': 'player_assists', 'KXNBA3PT': 'player_threes'},
       'nhl': {'KXNHLPTS': 'player_points', 'KXNHLSOG': 'player_shots_on_goal'}}
NBA_K = {'NY': 'NYK', 'GS': 'GSW', 'SA': 'SAS', 'NO': 'NOP', 'UTAH': 'UTA', 'WSH': 'WAS'}
NHL_K = {'NJ': 'NJD', 'SJ': 'SJS', 'LA': 'LAK', 'TB': 'TBL'}
def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z]', '', s)
def get(u):
    return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=25).read())
# injuries
bad = {}  # (lg, norm name) -> status
for lg, path in (('nba', 'basketball/nba'), ('nhl', 'hockey/nhl')):
    try: d = get(f'https://site.api.espn.com/apis/site/v2/sports/{path}/injuries')
    except Exception: d = {}
    for t in d.get('injuries', []):
        for i in t.get('injuries', []):
            st = str(i.get('status') or '')
            if st.lower() in ('out', 'questionable', 'doubtful', 'day-to-day', 'injured reserve', 'suspension'):
                bad[(lg, norm(i.get('athlete', {}).get('displayName')))] = st
model = {}
for lg in ('nba', 'nhl'):
    d = json.load(open(PRED[lg]))
    for k, v in d['players'].items():
        model[(lg, norm(v.get('display') or k))] = v
        st = str(v.get('injury_effective_status') or '')
        if st.lower() in ('out', 'questionable', 'doubtful', 'day-to-day'):
            bad.setdefault((lg, norm(v.get('display') or k)), st + ' (model)')
# games
games = {}
for lg, ser in (('nba', 'KXNBAGAME'), ('nhl', 'KXNHLGAME')):
    cur = None
    for _ in range(10):
        s, m = kq.req('GET', f'/trade-api/v2/events?series_ticker={ser}&limit=200' + (f'&cursor={cur}' if cur else ''))
        for e in m.get('events', []):
            seg = e['event_ticker'].split('-')[1]
            if seg.startswith('26DEC16'): games[(lg, seg[7:])] = e.get('title')
        cur = m.get('cursor')
        if not cur: break
def teams_of(lg, g):
    codes = NBA_K if lg == 'nba' else NHL_K
    return g
rows, drops = [], collections.Counter()
for (lg, g) in sorted(games):
    for ser, mk in SER[lg].items():
        s, m = kq.req('GET', f'/trade-api/v2/markets?event_ticker={ser}-26DEC16{g}&status=open&limit=500')
        for x in m.get('markets', []):
            t = x['ticker']; sub = x.get('yes_sub_title') or ''
            mm = re.match(r'(.+?):\s*(\d+)\+', sub)
            if not mm: drops['not an X+ prop'] += 1; continue
            player, k = mm.group(1).strip(), int(mm.group(2))
            v = model.get((lg, norm(player)))
            if not v or mk not in v.get('markets', {}): drops['no model p'] += 1; continue
            team = str(v.get('team') or '').upper()
            tcode = (NBA_K if lg == 'nba' else NHL_K).get(team, team)
            if tcode not in g and team not in g: drops['team mismatch'] += 1; continue
            b = bad.get((lg, norm(player)))
            pmf = v['markets'][mk]['pmf']; py = sum(pmf[k:])
            tip = v.get('game_tip_utc')
            for sd in ('yes', 'no'):
                p = py if sd == 'yes' else 1 - py
                ask = float(x.get(f'{sd}_ask_dollars') or 0); bid = float(x.get(f'{sd}_bid_dollars') or 0)
                if p < 0.50: drops['raw p < 0.50'] += 1; continue
                if b: status = b
                else: status = None
                if b: drops['player Q/O/D/DTD'] += 1; continue
                if ask <= 0 or ask >= 1: drops['no usable ask'] += 1; continue
                if ask - bid > 0.20 + 1e-9: drops['spread > 20c'] += 1; continue
                tip_pt = None
                if x.get('expected_expiration_time'): pass
                rows.append({'ticker': t, 'league': lg, 'series': ser, 'game': g, 'player': player, 'team': team, 'stat': mk.replace('player_', ''),
                             'line': f'{k}+', 'k': k, 'side': sd, 'label': f"{player} {k}+ {mk.replace('player_', '')} {sd.upper()}",
                             'model_p': round(p, 4), 'p_yes': round(py, 4), 'model_src': f'standalone models/v2/{lg}/predict_daily.py run Dec 15 ~9:04 PM PT (redirected output)',
                             'bid': bid, 'ask': ask, 'spread': round(ask - bid, 2), 'model_minus_ask': round(p - ask, 4),
                             'main_line_dist': round(abs(py - 0.5), 4),
                             'no_scoring_prop': sd == 'no' and mk in ('player_points', 'player_threes')})
# main line = the X+ whose yes prob is closest to 0.5 within (player, series)
by = collections.defaultdict(list)
for r in rows: by[(r['league'], r['ticker'].rsplit('-', 1)[0])].append(r)
for key, L in by.items():
    best = min(abs(r['p_yes'] - 0.5) for r in L)
    for r in L: r['on_main_line'] = abs(abs(r['p_yes'] - 0.5) - best) < 1e-9
for r in rows: r.pop('main_line_dist', None)
rows.sort(key=lambda r: (r['on_main_line'], -r['model_p']))
json.dump({'slate': '2026-12-16', 'built_at': dt.datetime.now(PT).isoformat(timespec='seconds'), 'status': 'DRAFT - not for placing',
           'rules': ['real model p only', 'raw p >= 0.50', 'skip spread > 20c', 'skip players questionable/out/doubtful/day-to-day', 'prefer legs not on the main X+ line (on_main_line flag)', 'max 3 same-game NO scoring props per ticket (no_scoring_prop flag; apply when building)'],
           'games': {f'{lg}:{g}': t for (lg, g), t in games.items()}, 'drops': dict(drops), 'n': len(rows), 'legs': rows}, open(PREP + '/nba_nhl_legs_draft.json', 'w'), indent=1)
print('games', len(games), dict(collections.Counter(lg for lg, g in games)))
print('legs', len(rows), dict(collections.Counter((r['league'], r['series'], r['side']) for r in rows)))
print('drops', dict(drops))
print('off main line', sum(1 for r in rows if not r['on_main_line']))
