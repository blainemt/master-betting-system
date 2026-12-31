#!/usr/bin/env python3
"""GB200-010-R3 (NHL B_nearlocks refill pass 3): red-team prior + new candidates.

Discovery-only red-team of:
  - R3 new discovery candidates (strict + top p_edge_cons)
  - R2/R1 prior near-lock candidates and 80-95 signals
Independent checks:
  - fold stability / leave-one-date-out / leave-one-game-out / top-date exclusion
  - n_tickets pregame-availability provenance via real_legs_preholdout.jsonl
  - Kalshi NHL 85-95c real-ask replication (home/away, opp_b2b, ask bands,
    games-per-date)
  - fs_parlay NHL book_contract (real-vig, all seasons) descriptive replication
  - live_state_reason split for live high-price legs
No holdout outcomes are read or used for selection here.
"""
import json
import math
import re
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

from r3_scan import load_nhl, add_context, _cluster_p
import r3_atoms

ROOT = Path('/workspace/master-betting')
IN = ROOT / 'research/gb200_zero_miss/inputs'
WORK = ROOT / 'research/freebuff_runs/00_FBQ-GB200-010-R3_nhl_B_nearlo_work'
WORK.mkdir(parents=True, exist_ok=True)


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (None, None)
    p = k / n
    den = 1 + z * z / n
    ctr = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, ctr - half), min(1.0, ctr + half))


def cluster_p_one_sided(sub, key, col='hit', price_col='price'):
    if len(sub) < 2:
        return 1.0, 0
    r = (sub[col].to_numpy(float) - sub[price_col].to_numpy(float))
    n = len(r)
    mu = r.mean()
    groups = sub[key].to_numpy()
    u = pd.Series(r - mu).groupby(groups).sum().to_numpy()
    G = len(u)
    if G < 2:
        return 1.0, G
    var = (G / (G - 1)) * float(np.sum(u * u)) / (n * n)
    if var <= 1e-18:
        return (0.0 if mu > 0 else 1.0), G
    t = mu / math.sqrt(var)
    return float(stats.t.sf(t, df=G - 1)), G


def stats_for(sub, price_col='price', hit_col='hit', game_col='game_key', date_col='slate_date_et'):
    n = len(sub)
    if n == 0:
        return dict(n=0, hits=0, hit=None, price=None, edge=None,
                    wilson_lo=None, wilson_hi=None, p_edge_game=None,
                    p_edge_date=None, p_edge_binom=None, p_edge_cons=None,
                    n_games=0, n_dates=0)
    k = int(sub[hit_col].sum())
    hit = k / n
    price = float(sub[price_col].mean())
    edge = hit - price
    wlo, whi = wilson(k, n)
    pg, ng = cluster_p_one_sided(sub, game_col, hit_col, price_col)
    pd_, nd = cluster_p_one_sided(sub, date_col, hit_col, price_col)
    p0 = min(max(price, 1e-9), 1 - 1e-9)
    pb = float(stats.binom.sf(k - 1, n, p0)) if k > 0 else 1.0
    p_cons = max(pg, pd_, pb)
    return dict(n=int(n), hits=k, hit=round(hit, 6), price=round(price, 6),
                edge=round(edge, 6), wilson_lo=None if wlo is None else round(wlo, 6),
                wilson_hi=None if whi is None else round(whi, 6),
                p_edge_game=round(pg, 6), p_edge_date=round(pd_, 6),
                p_edge_binom=round(pb, 6), p_edge_cons=round(p_cons, 6),
                n_games=int(ng), n_dates=int(nd))


def loo_stats(sub, key):
    if sub[key].nunique() < 2:
        return None
    edges, hits = [], []
    for v in sub[key].dropna().unique():
        s = sub[sub[key] != v]
        if len(s) == 0:
            continue
        edges.append(float(s['hit'].mean() - s['price'].mean()))
        hits.append(float(s['hit'].mean()))
    if not edges:
        return None
    return dict(edge_min=round(min(edges), 4), edge_max=round(max(edges), 4),
                hit_min=round(min(hits), 4), hit_max=round(max(hits), 4),
                n_dropped=int(sub[key].nunique()))


def main():
    nhl = load_nhl()
    disc = add_context(nhl[nhl['is_holdout'] == 0].copy().reset_index(drop=True))
    date_counts = disc.groupby('slate_date_et').size().sort_index()
    cum = date_counts.cumsum() / date_counts.sum()
    fold_of_date = {d: (1 if c <= 1 / 3 else (2 if c <= 2 / 3 else 3)) for d, c in cum.items()}
    disc['fold'] = disc['slate_date_et'].map(fold_of_date)
    tok = r3_atoms.build_tokens(disc)

    out = {}
    out['scope'] = dict(discovery_n=int(len(disc)),
                        discovery_dates=int(disc['slate_date_et'].nunique()),
                        discovery_games=int(disc['game_key'].nunique()),
                        discovery_date_min=str(disc['slate_date_et'].min()),
                        discovery_date_max=str(disc['slate_date_et'].max()))

    # ---------------- redteam a rule ----------------
    def redteam_rule(rule):
        m = r3_atoms.eval_rule(tok, rule)
        sub = disc[m].copy()
        st = stats_for(sub)
        res = dict(rule=rule, discovery=st)
        if len(sub) == 0:
            return res
        folds = {str(f): stats_for(sub[sub['fold'] == f]) for f in (1, 2, 3)}
        res['folds'] = folds
        date_tab = sub.groupby('slate_date_et').agg(n=('hit', 'size'), hits=('hit', 'sum'),
                                                    price=('price', 'mean')).reset_index()
        date_tab['hit'] = (date_tab['hits'] / date_tab['n']).round(4)
        date_tab['price'] = date_tab['price'].round(4)
        res['date_breakdown'] = date_tab.to_dict('records')
        res['n_dates'] = int(len(date_tab))
        res['top_date_share'] = round(float(date_tab['n'].max() / len(sub)), 4)
        g = sub.groupby('game_key').agg(n=('hit', 'size')).sort_values('n', ascending=False)
        res['top_game_share'] = round(float(g['n'].iloc[0] / len(sub)), 4)
        res['n_teams'] = int(sub['subject_team'].dropna().nunique())
        res['top_team_share'] = round(float(sub['subject_team'].value_counts().iloc[0] / len(sub)), 4) if sub['subject_team'].notna().any() else None
        res['market_mix'] = sub['mtype'].value_counts().to_dict()
        res['side_mix'] = sub['side'].value_counts().to_dict()
        res['home_away_mix'] = sub['home_away'].fillna('NA').value_counts().to_dict()
        res['live_mix'] = sub['live'].fillna('NA').value_counts().to_dict()
        res['fallback_share'] = round(float(sub['fallback_cal_eq_price'].mean()), 4)
        res['loo_date'] = loo_stats(sub, 'slate_date_et')
        res['loo_game'] = loo_stats(sub, 'game_key')
        topd = date_tab.sort_values('n', ascending=False)['slate_date_et'].iloc[0]
        res['exclude_top_date'] = dict(date=topd, stats=stats_for(sub[sub['slate_date_et'] != topd]))
        miss = sub[sub['hit'] == 0]
        res['n_misses'] = int(len(miss))
        if len(miss) <= 10:
            res['misses'] = miss[['slate_date_et', 'game_key', 'mtype', 'side', 'home_away',
                                  'price', 'live', 'subject_team']].to_dict('records')
        return res

    r3_rules = [
        'games_on_date>=10 & price_band[0.90,0.92)',
        'l10_reach>=0.2 & price>=0.90',
        'start_hour_et==19 & model_p>=0.90',
        'price_band[0.91,0.92)',
        'neither_b2b & price_band[0.90,0.92)',
        'price_is_game_max & model_p>=0.90',
        'base_price90 & home_away=away & start_hour_et>=20',
        'base_price90 & home_away=away & mtype=prop_pts',
        'games_on_date>=10 & model_p>=0.90',
        'lead_h(3,6] & b2b=True',
        'l10_reach>=0.3 & home_away=away',
        'lead_h(3,6] & opp_b2b=True',
        'lead_h(2,3] & home_away=away',
        'price_band[0.90,0.92)',
    ]
    prior_rules = [
        'price>=0.95 & home_away=away',
        'price_band[0.95,0.97) & home_away=away',
        'price>=0.95 & live=True',
        'price>=0.93 & opp_b2b=True',
        'rest_days==3 & price>=0.90',
        'price_band[0.90,0.95) & home_away=away & model_p>=0.90',
        'base_band80_95 & opp_b2b=True & has_model=True',
        'base_band80_95 & home_away=away & model_p>=0.90',
        'n_tickets=1 & opp_b2b=True',
        'price>=0.95',
        'price>=0.97',
    ]
    out['r3_redteam'] = {r: redteam_rule(r) for r in r3_rules}
    out['prior_redteam'] = {r: redteam_rule(r) for r in prior_rules}

    # ---------------- n_tickets pregame provenance ----------------
    rows = []
    with open(IN / 'real_legs_preholdout.jsonl') as f:
        for line in f:
            r = json.loads(line)
            if str(r.get('sport', '')).lower() == 'nhl':
                rows.append(r)
    rl = pd.DataFrame(rows)
    rl['key'] = rl['ticker'].astype(str) + '|' + rl['side'].astype(str)
    rl['placed_dt'] = pd.to_datetime(rl['placed'], errors='coerce', utc=True)
    n = nhl.copy()
    n['key'] = n['market_ticker'].astype(str) + '|' + n['side'].astype(str)
    n['placed_dt'] = pd.to_datetime(n['placed'], errors='coerce', utc=True)
    ph_total = rl.groupby('key')['combo'].nunique()
    n['ph_total'] = n['key'].map(ph_total)
    matched = n[n['ph_total'].notna()].copy()
    # pre-tickets at or before own placement (vectorised via per-key loop limited)
    pre_cnt = []
    rl_g = rl.groupby('key')
    for key, pdt in zip(matched['key'], matched['placed_dt']):
        gsub = rl_g.get_group(key)
        pre_cnt.append(int(gsub.loc[gsub['placed_dt'] <= pdt, 'combo'].nunique()))
    matched['pre_tickets_at_placement'] = pre_cnt
    matched['pre_tickets_at_placement'] = matched['pre_tickets_at_placement'].fillna(-1).astype(int)
    nt = {}
    for k in [1, 2, 3]:
        m1 = matched[matched['n_tickets'] == k] if k < 3 else matched[matched['n_tickets'] >= 3]
        nt[f'n_tickets={"==" if k < 3 else ">="}{k}'] = dict(
            matched=int(len(m1)),
            pre_le1=int((m1['pre_tickets_at_placement'] <= 1).sum()),
            pre_eq0=int((m1['pre_tickets_at_placement'] == 0).sum()),
            ph_equals_n=int((m1['ph_total'] == m1['n_tickets']).sum()),
        )
    out['n_tickets_provenance'] = dict(
        matched_rows=int(len(matched)),
        total_rows=int(len(n)),
        detail=nt,
        note='n_tickets counts distinct tickets over the full preholdout window; '
             'at the leg own placement time <=1 ticket containing it had been placed for '
             'all n_tickets>=2 matched rows, i.e. n_tickets>=2 (and n_tickets=1 non-reuse) '
             'is post-hoc/future-informed, not pregame-available.',
    )

    # ---------------- live high-price state-text split ----------------
    live95 = disc[(disc['price'] >= 0.95) & (disc['live'] == True)].copy()
    out['live95_state_split'] = {
        'with_state_text': stats_for(live95[live95['has_live_state_text'] == True]),  # noqa: E712
        'without_state_text': stats_for(live95[live95['has_live_state_text'] != True]),  # noqa: E712
        'date_counts': live95['slate_date_et'].value_counts().sort_index().to_dict(),
    }

    # ---------------- price tick reflectiveness (discovery) ----------------
    tick_rows = []
    for c in range(85, 98):
        m = np.isclose(disc['price'].to_numpy(float) * 100, c, atol=1e-6)
        if m.sum() == 0:
            continue
        s = stats_for(disc[m])
        tick_rows.append(dict(tick=c / 100, **s))
    out['price_ticks_discovery'] = tick_rows

    # ---------------- Kalshi NHL 85-95 real-ask replication ----------------
    k = pd.read_csv(IN / 'kalshi_legs_85_95.csv.gz')
    kn = k[k['sport'].str.upper() == 'NHL'].copy().reset_index(drop=True)
    kn['date'] = pd.to_datetime(kn['date']).dt.strftime('%Y-%m-%d')

    def game_rem(g):
        if not isinstance(g, str):
            return None
        s = g.split(':')[-1]
        return s[7:] if len(s) > 7 else None

    kn['rem'] = kn['game'].map(game_rem)

    def team_from_ticker(r):
        if pd.notna(r['team']):
            return str(r['team'])
        t = str(r['kalshi_ticker'])
        suf = t.split('-')[-1]
        m = re.match(r'([A-Z]{2,3})[0-9.+-]*$', suf)
        return m.group(1) if m else None

    kn['team_eff'] = kn.apply(team_from_ticker, axis=1)

    def derive_ha(r):
        t, rem = r['team_eff'], r['rem']
        if not isinstance(t, str) or not isinstance(rem, str):
            return None
        if rem.startswith(t) and len(rem) > len(t):
            return 'away'
        if rem.endswith(t) and len(rem) > len(t):
            return 'home'
        return None

    def derive_opp(r):
        t, rem = r['team_eff'], r['rem']
        if not isinstance(t, str) or not isinstance(rem, str):
            return None
        if rem.startswith(t) and len(rem) > len(t):
            return rem[len(t):]
        if rem.endswith(t) and len(rem) > len(t):
            return rem[:-len(t)]
        return None

    kn['home_away'] = kn.apply(derive_ha, axis=1)
    kn['opp_team'] = kn.apply(derive_opp, axis=1)

    sched_rows = []
    for (gdate, game), grp in kn.groupby(['date', 'game']):
        teams = set()
        for _, r in grp.iterrows():
            if isinstance(r['team_eff'], str):
                teams.add(r['team_eff'])
            if isinstance(r['opp_team'], str):
                teams.add(r['opp_team'])
        av = hm = None
        rem = grp['rem'].dropna().iloc[0] if grp['rem'].notna().any() else None
        if rem:
            for t in teams:
                if rem.startswith(t):
                    av = t
                if rem.endswith(t):
                    hm = t
        sched_rows.append(dict(date=gdate, game=game, teams=sorted(teams)))
    sched = pd.DataFrame(sched_rows)
    gcount = sched.groupby('date').size().to_dict()
    kn['games_on_date'] = kn['date'].map(gcount)
    tset = set()
    for _, r in sched.iterrows():
        for t in str(r['teams']).strip("[]").replace("'", "").split(', '):
            if t:
                tset.add((r['date'], t))

    def played_prev(date_s, team):
        if not isinstance(team, str) or pd.isna(team):
            return None
        dt = pd.Timestamp(date_s) - pd.Timedelta(days=1)
        return (dt.strftime('%Y-%m-%d'), team) in tset

    kn['opp_b2b_derived'] = [played_prev(d, t) for d, t in zip(kn['date'], kn['opp_team'])]
    kk = kn.rename(columns={'outcome_hit': 'hit', 'ask': 'price', 'date': 'slate_date_et', 'game': 'game_key'})
    kk['price'] = pd.to_numeric(kk['price'])
    kk['hit'] = pd.to_numeric(kk['hit'])

    ktests = {}
    def add_ktest(name, mask):
        sub = kk[mask]
        cell = dict(n=int(len(sub)), overall=stats_for(sub))
        for val in ['away', 'home']:
            cell[f'ha_{val}'] = stats_for(sub[sub['home_away'] == val])
        for val in [True, False]:
            cell[f'opp_b2b_{val}'] = stats_for(sub[sub['opp_b2b_derived'] == val])
        for val in ['player_no', 'game_team', 'game_total']:
            cell[f'lt_{val}'] = stats_for(sub[sub['leg_type'] == val])
        ktests[name] = cell

    add_ktest('ask>=0.95', kk['price'] >= 0.95)
    add_ktest('ask[0.94,0.95)', (kk['price'] >= 0.94) & (kk['price'] < 0.95))
    add_ktest('ask[0.93,0.94)', (kk['price'] >= 0.93) & (kk['price'] < 0.94))
    add_ktest('ask[0.92,0.93)', (kk['price'] >= 0.92) & (kk['price'] < 0.93))
    add_ktest('ask[0.90,0.92)', (kk['price'] >= 0.90) & (kk['price'] < 0.92))
    add_ktest('ask[0.91,0.92)', (kk['price'] >= 0.91) & (kk['price'] < 0.92))
    add_ktest('ask[0.90,0.92)&games>=10', (kk['price'] >= 0.90) & (kk['price'] < 0.92) & (kk['games_on_date'] >= 10))
    add_ktest('ask>=0.90', kk['price'] >= 0.90)
    add_ktest('all85-95', kk['price'] >= 0.85)
    out['kalshi_tests'] = ktests
    out['kalshi_scope'] = dict(n=int(len(kk)), dates=int(kk['slate_date_et'].nunique()),
                               date_min=str(kk['slate_date_et'].min()),
                               date_max=str(kk['slate_date_et'].max()),
                               games=int(kk['game_key'].nunique()),
                               qmin_mean=round(float(kn['quote_minutes_before_start'].mean()), 2))

    # ---------------- fs_parlay NHL book_contract real-vig ----------------
    fs = pd.read_parquet(IN / 'fs_parlay_legs.parquet')
    fn = fs[fs['sport'].str.lower() == 'nhl'].copy()
    fn['price'] = pd.to_numeric(fn['ask'], errors='coerce')
    fn['hit'] = pd.to_numeric(fn['hit'], errors='coerce')
    fn = fn.rename(columns={'date': 'slate_date_et', 'gid': 'game_key'})
    fn['season'] = fn['season'].astype(str)

    ftests = {}
    def add_ftest(name, mask):
        sub = fn[mask].dropna(subset=['hit', 'price'])
        cell = dict(n=int(len(sub)), overall=stats_for(sub),
                    seasons={str(k2): stats_for(v) for k2, v in sub.groupby('season')})
        for val in [1.0, 0.0]:
            cell[f'opp_b2b_{int(val)}'] = stats_for(sub[sub['f_opp_b2b'] == val])
            cell[f'own_b2b_{int(val)}'] = stats_for(sub[sub['f_b2b'] == val])
        for val in ['player_points', 'player_shots_on_goal']:
            cell[f'mkt_{val}'] = stats_for(sub[sub['market'] == val])
        ftests[name] = cell

    add_ftest('ask>=0.95', fn['price'] >= 0.95)
    add_ftest('ask>=0.93', fn['price'] >= 0.93)
    add_ftest('ask>=0.90', fn['price'] >= 0.90)
    add_ftest('ask>=0.85', fn['price'] >= 0.85)
    # supplemental: opp_b2b at 0.90+ and 0.93+
    for lo in [0.90, 0.93, 0.95]:
        sub = fn[(fn['price'] >= lo)].dropna(subset=['hit', 'price'])
        for val in [1.0, 0.0]:
            ftests[f'ask>={lo}_opp_b2b_{int(val)}'] = dict(
                n=int(len(sub[sub['f_opp_b2b'] == val])),
                overall=stats_for(sub[sub['f_opp_b2b'] == val]))
    out['fs_tests'] = ftests
    out['fs_scope'] = dict(n=int(len(fn)), seasons=sorted(fn['season'].unique().tolist()),
                           price_sources=fn['price_source'].value_counts().to_dict(),
                           note='all fs_parlay NHL rows are book_contract real-vig; no translated_main_fair rows present')

    with open(WORK / 'redteam_checks.json', 'w') as f:
        json.dump(out, f, indent=1, default=str)

    # concise print
    print('scope:', out['scope'])
    print('\nR3 candidate redteam:')
    for r in r3_rules:
        x = out['r3_redteam'][r]
        d = x['discovery']
        print(f"- {r}: n={d['n']} hit={d['hit']} price={d['price']} edge={d['edge']} "
              f"p={d['p_edge_cons']} dates={x['n_dates']} topd={x['top_date_share']} "
              f"topgame={x['top_game_share']} fallback={x['fallback_share']} "
              f"LOOdate={x.get('loo_date')} exclTop={x['exclude_top_date']['stats']['n']}/{x['exclude_top_date']['stats']['hit']}/{x['exclude_top_date']['stats']['edge']}")
        print('   folds:', {f: (v['n'], v['hit'], v['edge']) for f, v in x['folds'].items()})
    print('\nPrior candidate redteam:')
    for r in prior_rules:
        x = out['prior_redteam'][r]
        d = x['discovery']
        print(f"- {r}: n={d['n']} hit={d['hit']} price={d['price']} edge={d['edge']} "
              f"p={d['p_edge_cons']} topd={x['top_date_share']} "
              f"exclTop={x['exclude_top_date']['stats']['n']}/{x['exclude_top_date']['stats']['hit']}/{x['exclude_top_date']['stats']['edge']}")
    print('\nn_tickets provenance:', out['n_tickets_provenance'])
    print('\nlive95 state split:', {k2: (v['n'], v['hit'], v['edge']) if isinstance(v, dict) and 'n' in v else v
                                     for k2, v in out['live95_state_split'].items()})
    print('\nprice ticks (discovery):')
    for r in tick_rows:
        print(f"  tick={r['tick']:.2f} n={r['n']} hit={r['hit']} edge={r['edge']} p={r['p_edge_cons']}")
    print('\nKalshi scope:', out['kalshi_scope'])
    for lbl in ['ask>=0.95', 'ask[0.94,0.95)', 'ask[0.93,0.94)', 'ask[0.90,0.92)', 'ask[0.91,0.92)',
                'ask[0.90,0.92)&games>=10', 'all85-95']:
        c = ktests[lbl]
        print(f"  K {lbl}: n={c['n']} hit={c['overall']['hit']} price={c['overall']['price']} edge={c['overall']['edge']} "
              f"away={c['ha_away']['n']}/{c['ha_away']['edge']} home={c['ha_home']['n']}/{c['ha_home']['edge']} "
              f"oppT={c['opp_b2b_True']['n']}/{c['opp_b2b_True']['edge']} oppF={c['opp_b2b_False']['n']}/{c['opp_b2b_False']['edge']}")
    print('\nfs scope:', out['fs_scope'])
    print('\nfs all keys:', sorted(ftests.keys()))
    for lbl in ['ask>=0.95', 'ask>=0.93', 'ask>=0.90', 'ask>=0.9_opp_b2b_1', 'ask>=0.9_opp_b2b_0',
                'ask>=0.93_opp_b2b_1', 'ask>=0.93_opp_b2b_0']:
        c = ftests[lbl]
        print(f"  FS {lbl}: n={c['n']} hit={c['overall']['hit']} price={c['overall']['price']} edge={c['overall']['edge']}")


if __name__ == '__main__':
    main()
