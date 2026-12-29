"""CLA-535 shadow writer: cross-sport possession-type state (schema cla535.ptype_xsport.v1).

Shadow only. Nothing here is read by production, the placer, the gate or Dabble builders.
Inputs: nhl_types_games.jsonl (S1) and nfl_tempo_games.jsonl (S3) in this folder. NBA/NCAAB rows are NOT rebuilt
here; use the CLA-254 feed (cla254.ptype.v1) for those sports.

Usage:
  python3 cla535_shadow.py --asof 2026-12-26 --out shadow_cla535_2026-12-26.jsonl
  python3 cla535_shadow.py --selftest

Rows use only games with Pacific date strictly before --asof + 1 day (i.e. through --asof inclusive), so a row
written for the slate of D must be built with --asof D-1.
"""
import argparse, json, collections, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA = 'cla535.ptype_xsport.v1'
# shrinkage pseudo-counts (attempts for NHL shares, games for NFL rates)
K_NHL_SHARE = 300.0
K_NFL_GAMES = 3.0
# Shadow lead thresholds (frozen 2026-12-28; see report section 7)
NFL_NH_HI = 0.159    # game no-huddle index (sum of both teams' raw as-of no-huddle shares) top-tercile cut, s5 / report 4.3


def nhl_rows(games, asof):
    lg = collections.Counter(); T = collections.defaultdict(collections.Counter)
    for g in games:
        if g['d'] > asof:
            continue
        a, b = g['teams']
        for me, op in ((a, b), (b, a)):
            t = T[me['ab']]
            t['n'] += 1; t['att'] += me['att']; t['rush8'] += me['rush8']; t['fc'] += me['fc']; t['reb'] += me['reb']
            t['attA'] += op['att']; t['rush8A'] += op['rush8']; t['fcA'] += op['fc']
            lg['att'] += me['att']; lg['rush8'] += me['rush8']; lg['fc'] += me['fc']; lg['reb'] += me['reb']
    if not lg['att']:
        return []
    m = {k: lg[k] / lg['att'] for k in ('rush8', 'fc', 'reb')}
    out = []
    for ab, t in sorted(T.items()):
        sh = lambda k, den: (t[k] + K_NHL_SHARE * m[k.rstrip('A')]) / (t[den] + K_NHL_SHARE)
        out.append({'schema': SCHEMA, 'sport': 'NHL', 'asof': asof, 'team': ab, 'games': t['n'],
                    'rush_share_for': round(sh('rush8', 'att'), 5), 'rush_share_against': round(sh('rush8A', 'attA'), 5),
                    'forecheck_share_for': round(sh('fc', 'att'), 5), 'forecheck_share_against': round(sh('fcA', 'attA'), 5),
                    'rebound_share_for': round(sh('reb', 'att'), 5),
                    'att_pg_for': round(t['att'] / t['n'], 3), 'att_pg_against': round(t['attA'] / t['n'], 3),
                    'flags': [], 'status': 'shadow_null',
                    'note': 'rush/forecheck/rebound shares failed persistence or walk-forward (CLA-535 s4); ranking context only'})
    return out


def nfl_rows(games, asof):
    T = collections.defaultdict(list)
    for g in games:
        if g['d'] > asof:
            continue
        for ab, v in g['T'].items():
            T[ab].append(v)
    allv = [v for h in T.values() for v in h]
    if not allv:
        return []
    lg_nh = sum(v['nohuddle_txt'] for v in allv) / sum(v['snaps'] for v in allv)
    gaps = [v['gap_mean'] for v in allv if v['gap_mean']]
    lg_gap = sum(gaps) / len(gaps)
    out = []
    for ab, h in sorted(T.items()):
        n = len(h)
        nh = sum(v['nohuddle_txt'] for v in h) / max(sum(v['snaps'] for v in h), 1)
        gp = [v['gap_mean'] for v in h if v['gap_mean']]
        gap = (sum(gp) + K_NFL_GAMES * lg_gap) / (len(gp) + K_NFL_GAMES)
        out.append({'schema': SCHEMA, 'sport': 'NFL', 'asof': asof, 'team': ab, 'games': n,
                    'nohuddle_share': round((nh * n + K_NFL_GAMES * lg_nh) / (n + K_NFL_GAMES), 5),
                    'nohuddle_share_raw': round(nh, 5),
                    'neutral_gap_s': round(gap, 3), 'snaps_pg': round(sum(v['snaps'] for v in h) / n, 2),
                    'flags': [], 'status': 'shadow',
                    'note': 'game nh index = sum of the two teams nohuddle_share; NH_HI shadow lead on game totals only (report 7)'})
    return out


def game_flag_nfl(rows_by_team, home, away):
    """Shadow lead S-NFL-NH: game no-huddle index >= NFL_NH_HI. Returns a dict for a game row (shadow only)."""
    h, a = rows_by_team.get(home), rows_by_team.get(away)
    if not h or not a:
        return None
    idx = h['nohuddle_share_raw'] + a['nohuddle_share_raw']  # raw shares, as in s5 (cut frozen there)
    return {'schema': SCHEMA, 'sport': 'NFL', 'kind': 'game', 'home': home, 'away': away, 'nh_index': round(idx, 5),
            'flags': ['NFL_NH_HI'] if idx >= NFL_NH_HI else [], 'status': 'shadow',
            'action': 'log only: never veto, never promote; candidate tilt against NO Over tail-total boosters'}


def load(name):
    p = os.path.join(HERE, name)
    return [json.loads(l) for l in open(p)] if os.path.exists(p) else []


def selftest():
    g1 = {'d': '2026-12-01', 'teams': [{'ab': 'AAA', 'att': 50, 'rush8': 5, 'fc': 2, 'reb': 5},
                                       {'ab': 'BBB', 'att': 40, 'rush8': 2, 'fc': 3, 'reb': 4}]}
    g2 = dict(g1, d='2026-12-05')
    r = nhl_rows([g1, g2], '2026-12-01')
    assert len(r) == 2 and r[0]['games'] == 1, r
    assert nhl_rows([g1, g2], '2026-12-05')[0]['games'] == 2
    assert nhl_rows([g1], '2026-11-30') == []
    f1 = {'d': '2026-12-01', 'T': {'AAA': {'nohuddle_txt': 10, 'snaps': 60, 'gap_mean': 30.0},
                                   'BBB': {'nohuddle_txt': 2, 'snaps': 70, 'gap_mean': 40.0}}}
    rr = {x['team']: x for x in nfl_rows([f1], '2026-12-01')}
    assert rr['AAA']['nohuddle_share'] > rr['BBB']['nohuddle_share']
    gf = game_flag_nfl(rr, 'AAA', 'BBB')
    assert gf['nh_index'] > 0 and isinstance(gf['flags'], list)
    assert game_flag_nfl(rr, 'AAA', 'ZZZ') is None
    print('selftest ok')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--asof'); ap.add_argument('--out'); ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args()
    if a.selftest:
        selftest(); sys.exit(0)
    if a.asof >= '2026-12-27':
        sys.exit('refusing: Dec 27+ holdout is sealed for research')
    rows = nhl_rows(load('nhl_types_games.jsonl'), a.asof) + nfl_rows(load('nfl_tempo_games.jsonl'), a.asof)
    with open(a.out, 'w') as fo:
        for r in rows:
            fo.write(json.dumps(r) + '\n')
    print('wrote', len(rows), 'rows to', a.out)
