#!/usr/bin/env python3
"""One NFL leg-pool builder: Kalshi KXNFL* markets + forecast PMF/quantiles -> pool.json.

Replaces the per-slate copies (nov28_scan/nfl1000x/cands.py, nov29_live500x/build.py)
so every NFL leg p goes through models/nfl_served_p.serve_nfl_leg, which reads
NFL_FLOOR_HAIRCUT (default 2pp, 0 disables).  Writes nothing but --out.  Places nothing.

  python3 scripts/nfl_pool.py --mkts mkts.json --pred data/predictions/nfl_DATE_v4.json \
      [--games data/predictions/games_DATE.json] [--sides yes|yes,no] --out pool.json

With NFL_FLOOR_HAIRCUT=0 and --sides yes the model_p column equals the legacy
nov29_live500x/build.py output (regression-tested).
"""
import argparse, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from models.nfl_served_p import (serve_nfl_leg, p_yes_from_quantiles, p_yes_from_pmf, nfl_floor_haircut)

SER = {'KXNFLRECYDS': 'player_reception_yds', 'KXNFLRSHYDS': 'player_rush_yds',
       'KXNFLREC': 'player_receptions', 'KXNFLPASSYDS': 'player_pass_yds'}
# Kalshi tickers use WAS/JAC/LAR. ESPN games files use WSH/JAX; nflverse event_ids use JAX and LA (Rams).
# BUG-038: without JAX/LA every Jaguars and Rams leg was silently dropped from the pool.
ABBR = {'WSH': 'WAS', 'JAX': 'JAC', 'LA': 'LAR'}


def canon(abbr):
    return ABBR.get(abbr, abbr)


def norm(n):
    return re.sub(r'[^a-z ]', '', n.lower().replace(' jr.', '').replace(' sr.', '').replace(' iii', '').replace(' ii', '')).strip()


def event_code(event_id):
    """'2026_12_NE_LAC' -> 'NELAC' (Kalshi suffix)."""
    return ''.join(canon(x) for x in event_id.split('_')[2:])


def build_pool(markets, pred, games=None, sides=('yes',), h=None):
    pl = {}
    for v in pred['players'].values():
        pl[(norm(v['display']), event_code(v['event_id']))] = v
    rows = []
    for m in markets:
        if m.get('status') != 'active':
            continue
        ser, evc = m['event_ticker'].split('-')[0], m['event_ticker'].split('-')[1][7:]
        ya = float(m['yes_ask_dollars']); na = float(m['no_ask_dollars'])
        yb = float(m['yes_bid_dollars'])
        base = dict(t=m['ticker'], ev=m['event_ticker'], ser=ser, game=evc)
        if ser in SER:
            name = m['yes_sub_title'].split(':')[0]
            v = pl.get((norm(name), evc))
            if not v or SER[ser] not in v['markets']:
                continue
            mk = v['markets'][SER[ser]]
            line = m.get('floor_strike')
            if line is None:
                continue
            if mk.get('quantiles'):
                py, src = p_yes_from_quantiles(mk['quantiles'], line), 'quantiles'
            elif mk.get('pmf'):
                py, src = p_yes_from_pmf(mk['pmf'], line), 'pmf'
            else:
                continue
            if py is None:
                continue
            base.update(player=name, team=v['team'], line=line, flags_src=list(mk.get('flags') or []),
                        inj=(((mk.get('inputs') or {}).get('current_injuries') or {}).get('own') or {}).get('status'))
        elif ser == 'KXNFLGAME' and games:
            g = [x for x in games if x['league'] == 'NFL' and evc == canon(x['away_abbr']) + canon(x['home_abbr'])]
            if not g:
                continue
            g = g[0]; team = m['ticker'].split('-')[-1]
            py = g['p_home_win'] if canon(team) == canon(g['home_abbr']) else 1 - g['p_home_win']
            src = 'game_moneyline'
            base.update(player=team + ' ML', team=team, line=None)
        else:
            continue
        for side in sides:
            ask = ya if side == 'yes' else na
            s = serve_nfl_leg(py, side, ask=ask, source=src, h=h)
            row = dict(base, side=side, ask=ask, bid=yb if side == 'yes' else float(m['no_bid_dollars']),
                       model_p=round(s['model_p'], 3), model_p_exact=s['model_p'])
            row.update({k: s[k] for k in ('model_pre_nfl_haircut', 'nfl_haircut', 'p_source', 'p_ev_ask_capped')})
            row['flags'] = list(base.get('flags_src') or []) + list(s['flags'])
            rows.append(row)
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--mkts', required=True); ap.add_argument('--pred', required=True)
    ap.add_argument('--games'); ap.add_argument('--sides', default='yes'); ap.add_argument('--out', required=True)
    a = ap.parse_args(argv)
    markets = json.load(open(a.mkts)); pred = json.load(open(a.pred))
    games = json.load(open(a.games))['games'] if a.games else None
    rows = build_pool(markets, pred, games, tuple(a.sides.split(',')))
    json.dump(rows, open(a.out, 'w'), indent=0)
    print(f'{len(rows)} NFL legs, haircut={nfl_floor_haircut():g}, out={a.out}')


if __name__ == '__main__':
    main()
