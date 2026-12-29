#!/usr/bin/env python3
"""NFL defender sacks model (P(0 sacks) for 'Less 0.5 sacks'). Walk-forward backtest on nflverse weekly stats
2024-2026 (predict week w from weeks < w only), then freeze forward predictions for Dabble sacks legs on the
current board (cands.json from the Dabble builder). Paper only; deletes nothing.
Model: player any-sack rate, beta-shrunk to position-group prior (recency-weighted, prior seasons downweighted),
times opponent sack-allowed factor and team pass-rush factor on the log-odds scale. Caveat: nflverse weekly rows
exist only when a player records a stat, so rates are mildly overstated (conservative for Less)."""
import pandas as pd, numpy as np, json, sys, os, math, datetime as dt
H = os.path.dirname(os.path.abspath(__file__))
d = pd.concat([pd.read_csv(f'{H}/stats_player_week_{y}.csv.gz', low_memory=False) for y in (2024, 2025, 2026)])
d = d[d.season_type == 'REG'].copy()
d['t'] = d.season * 100 + d.week
d['any'] = (d.def_sacks.fillna(0) > 0).astype(int)
defn = d[d.position_group.isin(['DL', 'LB', 'DB'])].copy()
# team-level: sacks allowed by offense per game (from QB sacks_suffered summed per team-week)
off = d.groupby(['team', 't']).sacks_suffered.sum().reset_index()
K = 8.0; DECAY = 0.5  # prior-season weight

def predict_rows(tcut, rows):
    hist = defn[defn.t < tcut]
    season = tcut // 100
    w = np.where(hist.season == season, 1.0, DECAY ** (season - hist.season))
    hist = hist.assign(w=w)
    pos_prior = hist.groupby('position_group').apply(lambda g: np.average(g['any'], weights=g.w))
    pl = hist.groupby('player_id').apply(lambda g: pd.Series({'wa': (g['any'] * g.w).sum(), 'wn': g.w.sum()}))
    oh = off[(off.t < tcut)]; oh = oh.assign(w=np.where(oh.t // 100 == season, 1.0, DECAY))
    lg_rate = np.average(oh.sacks_suffered, weights=oh.w)
    of = oh.groupby('team').apply(lambda g: (np.average(g.sacks_suffered, weights=g.w) * g.w.sum() + lg_rate * 6) / (g.w.sum() + 6) / lg_rate)
    out = []
    for r in rows:
        pg = r['position_group']; pri = pos_prior.get(pg, 0.1)
        if r['player_id'] in pl.index:
            wa, wn = pl.loc[r['player_id']]
        else:
            wa, wn = 0.0, 0.0
        p = (wa + K * pri) / (wn + K)
        p = min(max(p, 1e-3), 0.95)
        lo = math.log(p / (1 - p)) + math.log(of.get(r.get('opponent_team'), 1.0))
        out.append(1 / (1 + math.exp(-lo)))
    return np.array(out)

def backtest():
    res = []
    for t in sorted(defn.t.unique()):
        if t < 202501: continue
        wk = defn[defn.t == t]
        p_any = predict_rows(t, wk.to_dict('records'))
        res.append(pd.DataFrame({'t': t, 'player': wk.player_display_name.values, 'pg': wk.position_group.values,
                                 'p_less': 1 - p_any, 'less_hit': 1 - wk['any'].values}))
    r = pd.concat(res)
    r.to_csv(f'{H}/sacks_backtest.csv.gz', index=False)
    r['b'] = pd.cut(r.p_less, [0, .7, .8, .85, .88, .9, .92, .94, .96, 1])
    tab = r.groupby('b', observed=True).agg(n=('less_hit', 'size'), pred=('p_less', 'mean'), hit=('less_hit', 'mean'))
    brier = ((r.p_less - r.less_hit) ** 2).mean()
    return r, tab, brier

def forward(cands_path):
    c = json.load(open(cands_path))
    legs = [x for x in c if x.get('league') == 'nfl' and x.get('stat') == 'sacks' and x.get('side') == 'under']
    d26 = d[d.season == 2026]
    names = d26.drop_duplicates('player_display_name').set_index('player_display_name')
    tcut = 2026 * 100 + int(d26.week.max()) + 1
    rows, keep = [], []
    for L in legs:
        if L['player'] not in names.index: continue
        n = names.loc[L['player']]
        # opponent from game short "AAA @ BBB"
        import re
        parts = [s.strip() for s in re.split(r'@| vs\.? ', L['short'])]
        if len(parts) != 2: continue
        a, b = parts
        opp = b if L['team'] == a else a
        rows.append({'player_id': n.player_id, 'position_group': n.position_group, 'opponent_team': opp}); keep.append(L)
    p_any = predict_rows(tcut, rows) if rows else []
    out = []
    for L, pa in zip(keep, p_any):
        out.append(dict(player=L['player'], team=L['team'], game=L['short'], start_utc=L['start_utc'], espn_event=L['espn_event'],
                        dabble_novig_less=L['novig'], model_less=round(1 - pa, 4), gap_pp=round(100 * (1 - pa - L['novig']), 2)))
    return sorted(out, key=lambda x: -x['gap_pp']), len(legs)

if __name__ == '__main__':
    r, tab, brier = backtest()
    print('WALK-FORWARD 2025-2026 defender Less-0.5-sacks calibration (n=%d, Brier %.4f)' % (len(r), brier))
    print(tab.to_string())
    hi = r[r.p_less >= 0.85]
    print('model>=85%%: n=%d pred %.4f hit %.4f' % (len(hi), hi.p_less.mean(), hi.less_hit.mean()))
    if len(sys.argv) > 1:
        fw, nlegs = forward(sys.argv[1])
        stamp = dt.datetime.now().strftime('%Y%m%d_%H%M')
        json.dump({'frozen_at_local': stamp, 'source': sys.argv[1], 'n_board_legs': nlegs, 'legs': fw},
                  open(f'{H}/sacks_forward_{stamp}.json', 'w'), indent=1)
        print('forward legs matched %d/%d; frozen to sacks_forward_%s.json' % (len(fw), nlegs, stamp))
        for x in fw[:15]: print(x)
