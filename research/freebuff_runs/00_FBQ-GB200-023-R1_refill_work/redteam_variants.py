#!/usr/bin/env python3
"""GB200-023 refill pass: red-team new NCAAB (cbb/NCAAB) minutes/role/rest/B2B/3-in-4/blowout variants.

New rules only (no rule identical to the 126 already tested in
gb200_023_ncaab_minutes_rest_work ledgers). Discovery universes:
  real  = real_distinct_legs NCAAB rows in the 80-95% band (is_holdout==0)
  kalshi= kalshi_legs_85_95 NCAAB rows in the 80-95% band (pregame-only dates)
  fs    = fs_parlay_legs NCAAB rows in the 80-95% band (supporting, real-vig)
Holdout universe: ncaab/holdout_priced_legs.parquet rows in the 80-95% band
(ET game dates; 2 dates: 2026-12-28, 2026-12-29).
Research only. No DB opens. No writes outside WORK.
"""
import sys, os, json
import numpy as np
import pandas as pd

sys.path.insert(0, '/workspace/master-betting/research/freebuff_runs/gb200_023_ncaab_minutes_rest_work')
import common as C

WORK = '/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R1_refill_work'
PREV = '/workspace/master-betting/research/freebuff_runs/gb200_023_ncaab_minutes_rest_work'
BAND_LO, BAND_HI = 0.80, 0.95
ROOT = '/workspace/master-betting'

# ---------------------------------------------------------------- column helpers
def col(df, c):
    if c in df.columns:
        return df[c]
    return pd.Series(np.nan, index=df.index)

def cond(df, c, op, v):
    s = col(df, c)
    if op == '==': return s == v
    if op == '!=': return s != v
    if op == '>=': return s >= v
    if op == '<=': return s <= v
    if op == '>': return s > v
    if op == '<': return s < v
    raise ValueError(op)

def mask_of(df, fn):
    m = fn(df)
    if not isinstance(m, pd.Series):
        m = pd.Series(m, index=df.index)
    return m.fillna(False).astype(bool)

# ---------------------------------------------------------------- new rules
NEW_RULES = []
def R(name, fam, fn):
    NEW_RULES.append((name, fam, fn))

# rest / schedule family
R("fav rest_days == 1", "rest", lambda df: cond(df, 'fav_rest_days', '==', 1))
R("fav rest_days == 2", "rest", lambda df: cond(df, 'fav_rest_days', '==', 2))
R("fav rest_days >= 5", "rest", lambda df: cond(df, 'fav_rest_days', '>=', 5))
R("dog rest_days >= 5", "rest", lambda df: cond(df, 'dog_rest_days', '>=', 5))
R("no team b2b", "rest", lambda df: cond(df, 'any_b2b', '==', 0))
R("no team three-in_four", "rest", lambda df: cond(df, 'any_three_in_four', '==', 0))
R("no team four-in-six", "rest", lambda df: cond(df, 'any_four_in_six', '==', 0))
R("fav four_in_six == 1", "rest", lambda df: cond(df, 'fav_four_in_six', '==', 1))
R("either team >=1 game in last 7d", "rest", lambda df: (cond(df, 'games_last_7_home', '>=', 1)) | (cond(df, 'games_last_7_away', '>=', 1)))
R("either team >=4 games in last 7d", "rest", lambda df: (cond(df, 'games_last_7_home', '>=', 4)) | (cond(df, 'games_last_7_away', '>=', 4)))
R("either team >=1 game in last 14d", "rest", lambda df: (cond(df, 'games_last_14_home', '>=', 1)) | (cond(df, 'games_last_14_away', '>=', 1)))
R("either team >=4 games in last 14d", "rest", lambda df: (cond(df, 'games_last_14_home', '>=', 4)) | (cond(df, 'games_last_14_away', '>=', 4)))
R("rest edge fav >= +1 days", "rest", lambda df: cond(df, 'rest_diff_fav_minus_dog', '>=', 1))
R("rest edge fav <= -1 days", "rest", lambda df: cond(df, 'rest_diff_fav_minus_dog', '<=', -1))
R("min rest_days >= 4", "rest", lambda df: cond(df, 'min_rest_days', '>=', 4))
R("no fav b2b", "rest", lambda df: cond(df, 'fav_b2b', '==', 0))
R("no fav three_in_four", "rest", lambda df: cond(df, 'fav_three_in_four', '==', 0))
R("no dog b2b", "rest", lambda df: cond(df, 'dog_b2b', '==', 0))
R("no dog three_in_four", "rest", lambda df: cond(df, 'dog_three_in_four', '==', 0))
R("subject team b2b == 0", "rest", lambda df: cond(df, 'subj_b2b', '==', 0))
R("subject team three_in_four == 0", "rest", lambda df: cond(df, 'subj_three_in_four', '==', 0))
R("subject rest_days >= 5", "rest", lambda df: cond(df, 'subj_rest_days', '>=', 5))

# minutes / role family
R("fav top3 share l5 >= 0.5", "minutes_role", lambda df: cond(df, 'fav_top3_share_l5', '>=', 0.5))
R("fav top3 share l5 <= 0.25", "minutes_role", lambda df: cond(df, 'fav_top3_share_l5', '<=', 0.25))
R("fav depth l5 >= 5", "minutes_role", lambda df: cond(df, 'fav_depth_l5', '>=', 5))
R("fav depth l5 <= 5", "minutes_role", lambda df: cond(df, 'fav_depth_l5', '<=', 5))
R("fav depth l5 >= 15", "minutes_role", lambda df: cond(df, 'fav_depth_l5', '>=', 15))
R("avg depth l5 >= 15", "minutes_role", lambda df: cond(df, 'avg_depth_l5', '>=', 15))
R("fav starter share l5 >= 0.75", "minutes_role", lambda df: cond(df, 'fav_starter_share_l5', '>=', 0.75))
R("fav starter share l5 <= 0.55", "minutes_role", lambda df: cond(df, 'fav_starter_share_l5', '<=', 0.55))
R("avg starter share l5 >= 0.75", "minutes_role", lambda df: cond(df, 'avg_starter_share_l5', '>=', 0.75))
R("avg starter share l5 <= 0.55", "minutes_role", lambda df: cond(df, 'avg_starter_share_l5', '<=', 0.55))
R("fav starter-share volatility l5 >= 0.05", "minutes_role", lambda df: cond(df, 'fav_starter_std_l5', '>=', 0.05))
R("fav starter-share volatility l5 <= 0.01", "minutes_role", lambda df: cond(df, 'fav_starter_std_l5', '<=', 0.01))
R("fav rotation continuity < 0.80", "minutes_role", lambda df: cond(df, 'fav_continuity', '<', 0.80))
R("min team rotation continuity < 0.95", "minutes_role", lambda df: cond(df, 'min_continuity', '<', 0.95))
R("no team star absent in prior game", "minutes_role", lambda df: cond(df, 'any_star_absent', '==', 0))
R("no fav core player absent in prior game", "minutes_role", lambda df: cond(df, 'fav_any_core_absent', '==', 0))
R("no dog core player absent in prior game", "minutes_role", lambda df: cond(df, 'dog_any_core_absent', '==', 0))
R("subject top3 share l5 >= 0.5", "minutes_role", lambda df: cond(df, 'subj_role_top3_share_l5', '>=', 0.5))
R("subject top3 share l5 <= 0.25", "minutes_role", lambda df: cond(df, 'subj_role_top3_share_l5', '<=', 0.25))
R("no subject core player absent in prior game", "minutes_role", lambda df: cond(df, 'subj_any_core_absent_prev', '==', 0))

# blowout / total / line family
R("expected blowout proxy >= 3", "blowout_risk", lambda df: cond(df, 'expected_blowout', '>=', 3))
R("expected blowout proxy >= 18", "blowout_risk", lambda df: cond(df, 'expected_blowout', '>=', 18))
R("expected blowout proxy < 6", "blowout_risk", lambda df: cond(df, 'expected_blowout', '<', 6))
R("expected total proxy >= 140", "blowout_risk", lambda df: cond(df, 'expected_total', '>=', 140))
R("expected total proxy < 140", "blowout_risk", lambda df: cond(df, 'expected_total', '<', 140))
R("spread leg line >= 5", "blowout_risk", lambda df: cond(df, 'spread_line', '>=', 5))
R("total leg line >= 100", "blowout_risk", lambda df: cond(df, 'total_line', '>=', 100))

# interaction family (new combos)
R("fav b2b & no team three_in_four", "interaction", lambda df: (cond(df, 'fav_b2b', '==', 1)) & (cond(df, 'any_three_in_four', '==', 0)))
R("any team three_in_four & no team b2b", "interaction", lambda df: (cond(df, 'any_three_in_four', '==', 1)) & (cond(df, 'any_b2b', '==', 0)))
R("expected blowout proxy >= 9 & no core player absent in prior game", "interaction", lambda df: (cond(df, 'expected_blowout', '>=', 9)) & (cond(df, 'any_core_absent', '==', 0)))
R("fav_starter_share_l5>=0.65 & expected blowout proxy >= 12", "interaction", lambda df: (cond(df, 'fav_starter_share_l5', '>=', 0.65)) & (cond(df, 'expected_blowout', '>=', 12)))
R("price 0.90-0.95 & no team b2b", "interaction", lambda df: (cond(df, 'price', '>=', 0.90)) & (cond(df, 'any_b2b', '==', 0)))
R("subject rest_days >= 4 & no team b2b", "interaction", lambda df: (cond(df, 'subj_rest_days', '>=', 4)) & (cond(df, 'any_b2b', '==', 0)))
R("subject team three_in_four & no team b2b", "interaction", lambda df: (cond(df, 'subj_three_in_four', '==', 1)) & (cond(df, 'any_b2b', '==', 0)))
R("min rest_days >= 4 & no team b2b", "interaction", lambda df: (cond(df, 'min_rest_days', '>=', 4)) & (cond(df, 'any_b2b', '==', 0)))
R("both teams b2b & expected blowout proxy >= 9", "interaction", lambda df: (cond(df, 'both_b2b', '==', 1)) & (cond(df, 'expected_blowout', '>=', 9)))
R("rest equal (fav == dog) & any team b2b", "interaction", lambda df: (cond(df, 'rest_diff_fav_minus_dog', '==', 0)) & (cond(df, 'any_b2b', '==', 1)))

# ---------------------------------------------------------------- loaders
def load_real_cache():
    d = pd.read_parquet(PREV + '/cache_real_cbb.parquet')
    d = d[(d['price'] >= BAND_LO) & (d['price'] < BAND_HI)].copy()
    return d

def load_kalshi_cache():
    d = pd.read_parquet(PREV + '/cache_kalshi_cbb.parquet')
    d = d[(d['price'] >= BAND_LO) & (d['price'] < BAND_HI)].copy()
    return d

def load_fs_cache():
    d = pd.read_parquet(PREV + '/cache_fs_cbb.parquet')
    d = d[(d['price'] >= BAND_LO) & (d['price'] < BAND_HI)].copy()
    return d

def prep(df):
    df = df.copy()
    df['hit'] = pd.to_numeric(df['hit'], errors='coerce')
    df['price'] = pd.to_numeric(df['price'], errors='coerce')
    return df

def load_universes():
    real = prep(load_real_cache())
    real_disc = real[real['is_holdout'] == 0].copy()
    real_hold = real[real['is_holdout'] == 1].copy()
    kal = prep(load_kalshi_cache())
    fs = prep(load_fs_cache())
    return real_disc, real_hold, kal, fs

def load_holdout_universe():
    """Holdout: ncaab/holdout_priced_legs.parquet rows in the 80-95% band (ET dates)."""
    h = pd.read_parquet(os.path.join(ROOT, 'research/gb200_zero_miss/ncaab/holdout_priced_legs.parquet'))
    h = h[(h['ask'] >= BAND_LO) & (h['ask'] < BAND_HI)].copy()
    h['gid'] = h['gid'].astype(str)
    h['game_key'] = h['gid']
    h['slate_date'] = h['gd'].astype(str)
    h['hit'] = pd.to_numeric(h['y'], errors='coerce')
    h['price'] = pd.to_numeric(h['ask'], errors='coerce')
    g = pd.read_parquet(PREV + '/cache_games.parquet').drop_duplicates('game_id')
    GAME_COLS = ['fav_b2b','dog_b2b','any_b2b','both_b2b','fav_rest_days','dog_rest_days',
                 'min_rest_days','max_rest_days','fav_three_in_four','dog_three_in_four',
                 'any_three_in_four','both_three_in_four','fav_four_in_six','dog_four_in_six',
                 'any_four_in_six','expected_blowout','expected_total','fav_starter_share_l5',
                 'dog_starter_share_l5','avg_starter_share_l5','fav_depth_l5','avg_depth_l5',
                 'fav_top3_share_l5','fav_starter_std_l5','any_core_absent','any_star_absent',
                 'fav_any_core_absent','dog_any_core_absent','fav_continuity','min_continuity',
                 'rest_diff_fav_minus_dog']
    g2 = g[['game_id'] + GAME_COLS].rename(columns={'game_id': 'gid'})
    g2['gid'] = g2['gid'].astype(str)
    h = h.merge(g2, on='gid', how='left')
    return h

# ---------------------------------------------------------------- evaluation
def fold_labels(folds):
    return [str(f) for f in folds]

def eval_universe(df, universe, folds):
    rows = []
    for i, (name, fam, fn) in enumerate(NEW_RULES, 1):
        mask = mask_of(df, fn)
        s = C.summarize(df, mask, cluster_game='game_key', cluster_date='slate_date', folds=folds)
        diff, p_diff = C.cluster_p_diff(df, mask, cluster='game_key')
        row = {
            'variant_id': f'{universe}_{i:03d}',
            'universe': universe,
            'sport': 'NCAAB',
            'rule': name,
            'family': fam,
            'n': s['n'], 'games': s['games'], 'dates': s['dates'], 'hits': s['hits'],
            'hit': s['hit'], 'price': s['price'], 'edge': s['edge'],
            'wilson_lo': s['wilson_lo'],
            'p_game': s['p_game'], 'p_date': s['p_date'], 'p_binom': s['p_binom'],
            'p_cons': s['p_cons'],
            'diff_vs_rest': diff, 'p_diff': p_diff,
            'fold_stable': s['fold_stable'],
            'fold_n_valid': s['fold_n_valid'],
            'fold_same_sign': s['fold_same_sign'],
            'fold_min_edge': s['fold_min_edge'],
        }
        for f in folds:
            fd = s['folds'].get(str(f), {}) if isinstance(s['folds'], dict) else {}
            row[f'fold{int(f)}_n'] = fd.get('n', 0)
            row[f'fold{int(f)}_hit'] = fd.get('hit')
            row[f'fold{int(f)}_price'] = fd.get('price')
            row[f'fold{int(f)}_edge'] = fd.get('edge')
        rows.append(row)
    led = pd.DataFrame(rows)
    m = len(led)
    qv, bh = C.bh_pass(led['p_cons'].values, q=0.10)
    led['bh_q'] = qv
    led['bh_pass_q10'] = bh
    pc = pd.to_numeric(led['p_cons'], errors='coerce').values
    led['bonf_pass_05'] = pc <= (0.05 / max(m, 1))
    qd, bhd = C.bh_pass(led['diff_vs_rest'].values, q=0.10)
    led['diff_q'] = qd
    led['diff_bh_pass_q10'] = bhd
    pdv = pd.to_numeric(led['diff_vs_rest'], errors='coerce').values
    led['diff_bonf_pass_05'] = pdv <= (0.05 / max(m, 1))

    def is_cand(r):
        ok = (r['n'] >= 100) and (r['dates'] >= 5) and (r['games'] >= 30) \
            and bool(r['bh_pass_q10']) and bool(r['fold_stable'])
        e = r['edge']
        ok = ok and (pd.notna(e) and abs(e) >= 0.01)
        return bool(ok)
    led['candidate_pool'] = led.apply(is_cand, axis=1)
    return led

def eval_holdout(df_hold, folds=()):
    rows = []
    for i, (name, fam, fn) in enumerate(NEW_RULES, 1):
        mask = mask_of(df_hold, fn)
        s = C.summarize(df_hold, mask, cluster_game='game_key', cluster_date='slate_date', folds=folds)
        rows.append({
            'variant_id': f'hold_{i:03d}',
            'rule': name,
            'n': s['n'], 'games': s['games'], 'dates': s['dates'], 'hits': s['hits'],
            'hit': s['hit'], 'price': s['price'], 'edge': s['edge'],
            'p_cons': s['p_cons'],
        })
    return pd.DataFrame(rows)

def main():
    real_disc, real_hold, kal, fs = load_universes()
    hold = load_holdout_universe()
    real_disc = prep(real_disc)
    real_hold = prep(real_hold)
    kal = prep(kal)
    fs = prep(fs)

    print('universes: real_disc', len(real_disc), 'real_hold', len(hold),
          'kal', len(kal), 'fs', len(fs))

    # collision check vs prior 126 rule names
    prior_rules = set()
    for f in [PREV + '/discovery_ledger.csv', PREV + '/kalshi_discovery_ledger.csv', PREV + '/fs_supporting_ledger.csv']:
        try:
            d = pd.read_csv(f)
            for r in d['rule'].dropna().astype(str):
                prior_rules.add(r.strip())
        except Exception:
            pass
    new_names = [n for n, _, _ in NEW_RULES]
    coll = [n for n in new_names if n in prior_rules]
    print('rule collision with prior grid:', coll if coll else 'none')
    print('new rules:', len(new_names))

    led_real = eval_universe(real_disc, 'real', (1, 2, 3))
    led_kal = eval_universe(kal, 'kalshi', (1, 2, 3))
    led_fs = eval_universe(fs, 'fs', (1, 2))
    led = pd.concat([led_real, led_kal, led_fs], ignore_index=True)

    hold_stats = eval_holdout(hold)
    hold_map = {r['rule']: r for _, r in hold_stats.iterrows()}

    # candidate rows from real universe
    cand_rows = led[led['candidate_pool'] == True]
    print('real universe: variants=%d bh_pass=%d candidates=%d' % (
        len(led_real), int(led_real['bh_pass_q10'].sum()), int(led_real['candidate_pool'].sum())))
    print('kalshi: variants=%d bh_pass=%d candidates=%d' % (
        len(led_kal), int(led_kal['bh_pass_q10'].sum()), int(led_kal['candidate_pool'].sum())))
    print('fs: variants=%d bh_pass=%d candidates=%d' % (
        len(led_fs), int(led_fs['bh_pass_q10'].sum()), int(led_fs['candidate_pool'].sum())))

    # write ledgers
    led.to_csv(os.path.join(WORK, 'redteam_ledger.csv'), index=False)
    hold_stats.to_csv(os.path.join(WORK, 'redteam_holdout.csv'), index=False)

    # candidate table with holdout
    cand_out = []
    for _, r in cand_rows.iterrows():
        h = hold_map.get(r['rule'])
        rec = {
            'rule': r['rule'],
            'family': r['family'],
            'disc_variant_id': r['variant_id'],
            'disc_n': r['n'], 'disc_games': r['games'], 'disc_dates': r['dates'],
            'disc_hits': r['hits'], 'disc_hit': r['hit'], 'disc_price': r['price'],
            'disc_edge_pp': None if pd.isna(r['edge']) else round(r['edge'] * 100, 3),
            'disc_fold_stable': bool(r['fold_stable']),
            'disc_fold_n_valid': int(r['fold_n_valid']),
            'disc_fold_same_sign': int(r['fold_same_sign']),
            'disc_fold_min_edge_pp': None if pd.isna(r['fold_min_edge']) else round(r['fold_min_edge'] * 100, 3),
            'bh_q': None if pd.isna(r['bh_q']) else round(r['bh_q'], 4),
            'bh_pass_q10': bool(r['bh_pass_q10']),
            'hold_n': None if h is None else h['n'],
            'hold_games': None if h is None else h['games'],
            'hold_dates': None if h is None else h['dates'],
            'hold_hits': None if h is None else h['hits'],
            'hold_hit': None if h is None else h['hit'],
            'hold_price': None if h is None else h['price'],
            'hold_edge_pp': None if h is None or pd.isna(h['edge']) else round(h['edge'] * 100, 3),
        }
        if h is None:
            rec['verdict'] = 'INCONCLUSIVE'
        else:
            hn, hd = h['n'], h['dates']
            de, he = r['edge'], h['edge']
            if hn < 30 or hd < 2:
                rec['verdict'] = 'INCONCLUSIVE'
            elif pd.notna(de) and pd.notna(he) and np.sign(he) == np.sign(de) and abs(he) >= 0.005:
                rec['verdict'] = 'CONFIRMED'
            else:
                rec['verdict'] = 'NOT CONFIRMED'
        cand_out.append(rec)
    cands_df = pd.DataFrame(cand_out)
    cands_df.to_csv(os.path.join(WORK, 'redteam_candidates.csv'), index=False)

    # summary json
    summary = {
        'lane': 'GB200-023',
        'sport': 'NCAAB',
        'band': [BAND_LO, BAND_HI],
        'new_rule_count': len(NEW_RULES),
        'total_variants_tested': int(len(led)),
        'universoes': ['real', 'kalshi', 'fs'],
        'per_universe': {
            u: {
                'n_variants': int((led['universe'] == u).sum()),
                'n_bh_pass_q10': int(led.loc[led['universe'] == u, 'bh_pass_q10'].sum()),
                'n_diff_bh_pass_q10': int(led.loc[led['universe'] == u, 'diff_bh_pass_q10'].sum()),
                'n_fold_stable': int(led.loc[led['universe'] == u, 'fold_stable'].sum()),
                'n_candidate_pool': int(led.loc[led['universe'] == u, 'candidate_pool'].sum()),
            } for u in ['real', 'kalshi', 'fs']
        },
        'holdout_universe': {
            'n_rows': int(len(hold)),
            'dates': sorted(hold['slate_date'].dropna().unique().tolist()) if len(hold) else [],
            'games': int(hold['game_key'].nunique()) if len(hold) else 0,
        },
        'n_candidates': int(len(cands_df)),
        'candidate_verdict_counts': {v: int((cands_df['verdict'] == v).sum()) for v in ['CONFIRMED', 'NOT CONFIRMED', 'INCONCLUSIVE']},
        'new_rule_names': new_names,
    }
    with open(os.path.join(WORK, 'redteam_summary.json'), 'w') as f:
        json.dump(C.clean_json(summary), f, indent=1)

    # concise console output
    for u in ['real', 'kalshi', 'fs']:
        sub = led[led['universe'] == u]
        print(f'== {u}: n={len(sub)}')
        top = sub.sort_values('p_cons', na_position='last').head(8)
        cols = ['rule', 'n', 'hit', 'price', 'edge', 'p_cons', 'fold_stable', 'bh_pass_q10']
        print(top[cols].to_string(index=False))
    print('candidates:')
    if len(cands_df):
        print(cands_df.to_string(index=False))
    print('done')

if __name__ == '__main__':
    main()
