"""Leg-by-leg postmortem of Blaine's two 2026-10-21 Kalshi NBA combos (read-only).
Kalshi leg status/result from raw/leg_markets_live.json (refreshed by refresh_legs()),
box scores from ESPN via the recorder robots/backoff client. Re-runnable."""
import json, math, sys, unicodedata
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[2]; HERE = Path(__file__).parent
sys.path.insert(0, str(ROOT))
COMBOS = {'combo1': ('KXMVECROSSCATEGORY-S2026BXV5CLQUY7JKSPB4-DFQ2D4HKU', 'data/real_bets/kalshi_combo_2026-10-21_legs.json', 0.0011),
          'combo2': ('KXMVECROSSCATEGORY-S2026JZJBGDVIWPOA44TM-5OXOUV6ZF', 'data/real_bets/kalshi_combo2_2026-10-21_legs.json', 0.0013)}
KEYS = {'Rebounds': 'rebounds', 'Assists': 'assists', 'Threes': 'threePointFieldGoalsMade-threePointFieldGoalsAttempted', 'Points': 'points'}
def norm(s): return ''.join(c for c in unicodedata.normalize('NFKD', s).lower() if c.isalnum())

def refresh_legs(tickers):
    sys.path.insert(0, '/tmp'); from kal import call
    out = {}
    for t in tickers:
        s, d = call('GET', f'/trade-api/v2/markets/{t}')
        out[t] = {k: d['market'].get(k) for k in ('status', 'result', 'expiration_value', 'last_price_dollars')} if s == 200 else {'err': s}
    for name, (ct, _, _) in COMBOS.items():
        s, d = call('GET', f'/trade-api/v2/markets/{ct}')
        out[ct] = {k: d['market'].get(k) for k in ('status', 'result', 'last_price_dollars', 'yes_bid_dollars')} if s == 200 else {'err': s}
    return out

def espn(games_needed):
    from recorder.http import Client; from recorder.storage import connect; from recorder.sources import Sources
    at = datetime.now(timezone.utc); c = connect(); src = Sources(c, Client(limit=10, backoff=c), at, 'kalshi-postmortem')
    base = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/'; games = {}
    board = src.get('ESPN scoreboard', 'nba', base + 'scoreboard?dates=20261021')
    for e in board.get('events', []):
        comp = e['competitions'][0]; sides = {v['homeAway']: v for v in comp['competitors']}
        game = sides['away']['team']['displayName'] + ' @ ' + sides['home']['team']['displayName']
        if game not in games_needed: continue
        st = comp.get('status', {}); sc = {k: float(v.get('score') or 0) for k, v in sides.items()}
        g = dict(status=st.get('type', {}).get('description'), final=st.get('type', {}).get('completed', False), period=st.get('period'),
                 margin=abs(sc['home'] - sc['away']), scores=sc, players={})
        box = src.get('ESPN boxscore', 'nba', base + 'summary?event=' + e['id'])
        for team in box.get('boxscore', {}).get('players', []):
            for grp in team.get('statistics', []):
                for a in grp.get('athletes', []):
                    v = dict(zip(grp.get('keys', []), a.get('stats', [])))
                    v.update(id=a['athlete'].get('id'), dnp=a.get('didNotPlay', False), reason=a.get('reason'), active=a.get('active'), starter=a.get('starter'))
                    g['players'][norm(a['athlete']['displayName'])] = v
        games[game] = g
    c.commit(); c.close(); return games

def exp_minutes(raw, pid):
    d = raw[(raw.pid == str(pid)) & (raw.opportunity > 0)].sort_values('date').tail(20) if pid else raw.iloc[0:0]
    return round(float(d.opportunity.mean()), 1) if len(d) else None

def run(live=True):
    legs_all = {n: json.loads((ROOT / f).read_text()) for n, (_, f, _) in COMBOS.items()}
    tickers = sorted({l['kalshi_ticker'] for L in legs_all.values() for l in L})
    km = refresh_legs(tickers) if live else json.loads((HERE / 'raw/leg_markets_live.json').read_text())
    (HERE / 'raw/leg_markets_live.json').write_text(json.dumps(km, indent=1))
    games = espn({l['game'] for L in legs_all.values() for l in L}) if live else json.loads((HERE / 'raw/espn_games.json').read_text())
    (HERE / 'raw/espn_games.json').write_text(json.dumps(games, indent=1))
    raw = pd.read_pickle(ROOT / 'data/projection_cache/nba_raw.pkl')
    out = {}
    for name, (ct, _, fill) in COMBOS.items():
        rows = []
        for l in legs_all[name]:
            line, stat = l['strike'].split('+ '); line = int(line)
            g = games.get(l['game'], {}); p = g.get('players', {}).get(norm(l['who']))
            k = km.get(l['kalshi_ticker'], {})
            actual = None
            if p and not p.get('dnp') and p.get(KEYS[stat]) not in (None, '', '--'):
                actual = float(str(p[KEYS[stat]]).split('-')[0])
            mins = float(p['minutes']) if p and str(p.get('minutes', '')).replace('.', '').isdigit() else None
            fouls = float(p['fouls']) if p and str(p.get('fouls', '')).isdigit() else None
            res = k.get('result') or ''
            status = 'hit' if res == 'yes' else 'miss' if res == 'no' else 'void' if res in ('void', 'scalar') else \
                     ('hit*' if actual is not None and actual >= line else 'miss*' if g.get('final') and actual is not None else 'open')
            em = exp_minutes(raw, p.get('id')) if p else None
            rows.append(dict(player=l['who'], strike=l['strike'], game=l['game'], model=l['hit_prob'], price=l['yes_ask'] / 100,
                             in_game=l.get('placed_in_game', False), kalshi_status=k.get('status'), kalshi_result=res, status=status,
                             actual=actual, line=line, short=(line - actual) if actual is not None and actual < line else 0,
                             minutes=mins, exp_minutes=em, min_ratio=round(mins / em, 2) if mins and em else None, fouls=fouls,
                             dnp=bool(p and p.get('dnp')), dnp_reason=(p or {}).get('reason'), starter=(p or {}).get('starter'),
                             game_final=g.get('final'), game_status=g.get('status'), margin=g.get('margin'), blowout=bool(g.get('margin') and g['margin'] >= 15)))
        prod_price = math.prod(r['price'] for r in rows); prod_model = math.prod(r['model'] for r in rows)
        out[name] = dict(ticker=ct, combo_status=km.get(ct), fill_price=fill, legs=len(rows), product_of_leg_asks=prod_price,
                         product_of_model=prod_model, rfq_markup=fill / prod_price, model_over_fill=prod_model / fill,
                         same_game_share=max(pd.Series([r['game'] for r in rows]).value_counts()) / len(rows), rows=rows)
    out['as_of'] = datetime.now(timezone.utc).astimezone().isoformat()
    (HERE / 'postmortem.json').write_text(json.dumps(out, indent=1, default=str))
    return out

if __name__ == '__main__':
    o = run(live='--offline' not in sys.argv)
    for n in COMBOS:
        c = o[n]; print(n, c['combo_status'], 'legs', c['legs'], 'markup x%.2f' % c['rfq_markup'], 'model/fill %.2f' % c['model_over_fill'])
        for r in c['rows']:
            print(' ', r['status'], r['player'], r['strike'], r['actual'], 'min', r['minutes'], '/', r['exp_minutes'], 'PF', r['fouls'], 'margin', r['margin'], r['game_status'], 'dnp' if r['dnp'] else '', r['model'], r['price'])
