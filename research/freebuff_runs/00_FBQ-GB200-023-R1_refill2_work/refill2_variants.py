#!/usr/bin/env python3
"""GB200-023 refill2: NEW NCAAB minutes/role/rest/B2B/3-in-4/blowout variants.

Disjoint from the 185 unique rule names in the original 126-rule grid
(gb200_023_ncaab_minutes_rest_work ledgers) + refill1 59-rule red-team grid
(00_FBQ-GB200-023-R1_refill_work/redteam_ledger.csv). Collision-checked by name
AND asserted logically-distinct atoms (home/away asymmetry, dog-side role,
HHI concentration, interior bands, rest_diff_abs, exact rest==3/>=6).

Order of operations (holdout discipline):
  1) Evaluate rules on DISCOVERY universes only (real is_holdout==0 in
     80-95% band; kalshi pregame universe in band; fs supporting in band).
  2) Freeze candidate pool (BH q=0.10 within universe + fold-stable +
     n>=100/dates>=5/games>=30 + |edge|>=1pp) -> frozen_candidates.json
  3) ONLY THEN load holdout_priced_legs.parquet (>=2026-12-28 ET dates) and
     score the frozen rules once.

All features pregame-knowable (schedule prior games, prior-game role shares,
market line/price known at placement). No post-game fields in any mask.
No DB opened. Writes only inside WORK. Lightweight: column-subset loads of
the small derived caches (<=17k rows).
"""
import sys, os, json
import numpy as np
import pandas as pd

sys.path.insert(0, '/workspace/master-betting/research/freebuff_runs/gb200_023_ncaab_minutes_rest_work')
import common as C

WORK = '/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R1_refill2_work'
PREV = '/workspace/master-betting/research/freebuff_runs/gb200_023_ncaab_minutes_rest_work'
ROOT = '/workspace/master-betting'
BAND_LO, BAND_HI = 0.80, 0.95

GAME_COLS = ['fav_rest_days','dog_rest_days','fav_b2b','dog_b2b','any_b2b','both_b2b',
 'fav_three_in_four','dog_three_in_four','any_three_in_four','both_three_in_four',
 'fav_four_in_six','dog_four_in_six','any_four_in_six','min_rest_days','max_rest_days',
 'rest_diff_fav_minus_dog','rest_diff_abs','expected_blowout','expected_margin_fav',
 'expected_total','fav_starter_share_l5','dog_starter_share_l5','fav_top3_share_l5',
 'dog_top3_share_l5','fav_depth_l5','dog_depth_l5','fav_hhi_l5','dog_hhi_l5',
 'fav_starter_std_l5','dog_starter_std_l5','any_core_absent','any_star_absent',
 'fav_any_core_absent','dog_any_core_absent','fav_continuity','dog_continuity',
 'min_continuity','avg_starter_share_l5','avg_depth_l5',
 'rest_days_home','rest_days_away','b2b_home','b2b_away','three_in_four_home',
 'three_in_four_away','four_in_six_home','four_in_six_away','games_last_7_home',
 'games_last_7_away','games_last_14_home','games_last_14_away',
 'role_top1_share_l5_home','role_top1_share_l5_away','hhi_l5_home','hhi_l5_away',
 'role_starter_share_l5_home','role_starter_share_l5_away',
 'role_top3_share_l5_home','role_top3_share_l5_away','n_used_l5_home','n_used_l5_away',
 'neutral_site','conference_competition','fav_prior_win','dog_prior_win',
 'prior_win_pct_home','prior_win_pct_away']

def col(df, c):
    return df[c] if c in df.columns else pd.Series(np.nan, index=df.index)

def cond(df, c, op, v):
    s = col(df, c)
    if op == '==': return s == v
    if op == '>=': return s >= v
    if op == '<=': return s <= v
    if op == '>': return s > v
    if op == '<': return s < v
    raise ValueError(op)

def between(df, c, lo, hi):  # [lo, hi)
    return (cond(df, c, '>=', lo)) & (cond(df, c, '<', hi))

def mask_of(df, fn):
    m = fn(df)
    if not isinstance(m, pd.Series):
        m = pd.Series(m, index=df.index)
    return m.fillna(False).astype(bool)

NEW_RULES = []
def R(name, fam, fn): NEW_RULES.append((name, fam, fn))

# --- rest: exact values, extremes, asymmetry, home/away (NEW atoms) ---
R("fav rest_days == 3", "rest_exact", lambda df: cond(df,'fav_rest_days','==',3))
R("dog rest_days == 3", "rest_exact", lambda df: cond(df,'dog_rest_days','==',3))
R("fav rest_days >= 6", "rest_exact", lambda df: cond(df,'fav_rest_days','>=',6))
R("dog rest_days >= 6", "rest_exact", lambda df: cond(df,'dog_rest_days','>=',6))
R("max team rest_days >= 6", "rest_exact", lambda df: cond(df,'max_rest_days','>=',6))
R("max team rest_days <= 2", "rest_exact", lambda df: cond(df,'max_rest_days','<=',2))
R("rest_diff_abs >= 3 days", "rest_asym", lambda df: cond(df,'rest_diff_abs','>=',3))
R("rest_diff_abs >= 2 days", "rest_asym", lambda df: cond(df,'rest_diff_abs','>=',2))
R("home team b2b", "rest_homeaway", lambda df: cond(df,'b2b_home','==',1))
R("away team b2b", "rest_homeaway", lambda df: cond(df,'b2b_away','==',1))
R("home rest_days >= 5", "rest_homeaway", lambda df: cond(df,'rest_days_home','>=',5))
R("away rest_days >= 5", "rest_homeaway", lambda df: cond(df,'rest_days_away','>=',5))
R("home team three-in-four", "rest_homeaway", lambda df: cond(df,'three_in_four_home','==',1))
R("away team three-in-four", "rest_homeaway", lambda df: cond(df,'three_in_four_away','==',1))
R("dog four-in-six", "rest", lambda df: cond(df,'dog_four_in_six','==',1))
R("fav four_in_six == 0", "rest", lambda df: cond(df,'fav_four_in_six','==',0))
R("both teams >=2 games in last 7d", "rest_density", lambda df: (cond(df,'games_last_7_home','>=',2)) & (cond(df,'games_last_7_away','>=',2)))
R("either team >=3 games in last 14d", "rest_density", lambda df: (cond(df,'games_last_7_home','>=',1)) & (cond(df,'games_last_14_home','>=',3)) | (cond(df,'games_last_7_away','>=',1)) & (cond(df,'games_last_14_away','>=',3)))

# --- minutes/role: dog side, HHI concentration, top1, interior bands (NEW) ---
R("dog top3 share l5 >= 0.50", "minutes_role_dog", lambda df: cond(df,'dog_top3_share_l5','>=',0.50))
R("dog top3 share l5 <= 0.44", "minutes_role_dog", lambda df: cond(df,'dog_top3_share_l5','<=',0.44))
R("fav HHI l5 >= 0.13", "minutes_concentration", lambda df: cond(df,'fav_hhi_l5','>=',0.13))
R("fav HHI l5 <= 0.115", "minutes_concentration", lambda df: cond(df,'fav_hhi_l5','<=',0.115))
R("dog HHI l5 >= 0.13", "minutes_concentration", lambda df: cond(df,'dog_hhi_l5','>=',0.13))
R("dog HHI l5 <= 0.115", "minutes_concentration", lambda df: cond(df,'dog_hhi_l5','<=',0.115))
R("fav HHI exceeds dog HHI by >= 0.01", "minutes_concentration", lambda df: (col(df,'fav_hhi_l5') - col(df,'dog_hhi_l5')) >= 0.01)
R("dog HHI exceeds fav HHI by >= 0.01", "minutes_concentration", lambda df: (col(df,'dog_hhi_l5') - col(df,'fav_hhi_l5')) >= 0.01)
R("dog rotation depth l5 >= 11", "minutes_role_dog", lambda df: cond(df,'dog_depth_l5','>=',11))
R("dog rotation depth l5 <= 9.5", "minutes_role_dog", lambda df: cond(df,'dog_depth_l5','<=',9.5))
R("dog starter-share volatility l5 >= 0.08", "minutes_role_dog", lambda df: cond(df,'dog_starter_std_l5','>=',0.08))
R("dog starter-share volatility l5 <= 0.05", "minutes_role_dog", lambda df: cond(df,'dog_starter_std_l5','<=',0.05))
R("dog rotation continuity < 0.90", "minutes_role_dog", lambda df: cond(df,'dog_continuity','<',0.90))
R("dog rotation continuity >= 0.95", "minutes_role_dog", lambda df: cond(df,'dog_continuity','>=',0.95))
R("home top1 minutes share l5 >= 0.18", "minutes_top1", lambda df: cond(df,'role_top1_share_l5_home','>=',0.18))
R("away top1 minutes share l5 >= 0.18", "minutes_top1", lambda df: cond(df,'role_top1_share_l5_away','>=',0.18))
R("fav starter share l5 in [0.60,0.65)", "minutes_band", lambda df: between(df,'fav_starter_share_l5',0.60,0.65))
R("avg starter share l5 in [0.62,0.68)", "minutes_band", lambda df: between(df,'avg_starter_share_l5',0.62,0.68))
R("fav rotation depth l5 in [9.5,11)", "minutes_band", lambda df: between(df,'fav_depth_l5',9.5,11))
R("avg rotation depth l5 in [10,11)", "minutes_band", lambda df: between(df,'avg_depth_l5',10,11))

# --- blowout/total/line interior bands (NEW) ---
R("expected blowout proxy in [6,12)", "blowout_band", lambda df: between(df,'expected_blowout',6,12))
R("expected blowout proxy in [12,18)", "blowout_band", lambda df: between(df,'expected_blowout',12,18))
R("expected total proxy in [140,155)", "blowout_band", lambda df: between(df,'expected_total',140,155))
R("expected total proxy < 130", "blowout_band", lambda df: cond(df,'expected_total','<',130))
R("spread leg line in [5,10)", "blowout_band", lambda df: between(df,'spread_line',5,10))
R("spread leg line in [10,15)", "blowout_band", lambda df: between(df,'spread_line',10,15))
R("total leg line in [130,150)", "blowout_band", lambda df: between(df,'total_line',130,150))
R("total leg line in [150,160)", "blowout_band", lambda df: between(df,'total_line',150,160))

# --- interactions (NEW combos) ---
R("home b2b & away not b2b", "interaction_homeaway", lambda df: (cond(df,'b2b_home','==',1)) & (cond(df,'b2b_away','==',0)))
R("away b2b & home not b2b", "interaction_homeaway", lambda df: (cond(df,'b2b_away','==',1)) & (cond(df,'b2b_home','==',0)))
R("fav b2b & dog rest_days >= 4", "interaction_rest", lambda df: (cond(df,'fav_b2b','==',1)) & (cond(df,'dog_rest_days','>=',4)))
R("dog b2b & fav rest_days >= 4", "interaction_rest", lambda df: (cond(df,'dog_b2b','==',1)) & (cond(df,'fav_rest_days','>=',4)))
R("rest_diff_abs >= 2 & expected blowout in [6,12)", "interaction_rest_blowout", lambda df: (cond(df,'rest_diff_abs','>=',2)) & between(df,'expected_blowout',6,12))
R("fav HHI >= 0.13 & fav rest_days >= 4", "interaction_role_rest", lambda df: (cond(df,'fav_hhi_l5','>=',0.13)) & (cond(df,'fav_rest_days','>=',4)))
R("dog top3 share >= 0.50 & expected blowout >= 12", "interaction_role_blowout", lambda df: (cond(df,'dog_top3_share_l5','>=',0.50)) & (cond(df,'expected_blowout','>=',12)))
R("price 0.80-0.85 & dog continuity < 0.90", "interaction_price", lambda df: (cond(df,'price','<',0.85)) & (cond(df,'dog_continuity','<',0.90)))
R("price 0.90-0.95 & rest_diff_abs >= 2", "interaction_price", lambda df: (cond(df,'price','>=',0.90)) & (cond(df,'rest_diff_abs','>=',2)))
R("non-neutral site & any team b2b", "interaction_context", lambda df: (col(df,'neutral_site') == False) & (cond(df,'any_b2b','==',1)))
R("non-conference & any team three-in-four", "interaction_context", lambda df: (col(df,'conference_competition') == False) & (cond(df,'any_three_in_four','==',1)))
R("fav HHI exceeds dog HHI & no team b2b", "interaction_role_rest", lambda df: ((col(df,'fav_hhi_l5') - col(df,'dog_hhi_l5')) >= 0.01) & (cond(df,'any_b2b','==',0)))
R("both teams >=2 games in last 7d & no team fatigue flag", "interaction_density", lambda df: (cond(df,'games_last_7_home','>=',2)) & (cond(df,'games_last_7_away','>=',2)) & (cond(df,'any_b2b','==',0)) & (cond(df,'any_three_in_four','==',0)))

def load_cache(path, extra=()):
    import pyarrow.parquet as pq
    avail = set(pq.read_schema(path).names)
    cols = [c for c in dict.fromkeys(['game_key','slate_date','hit','price','fold','spread_line','total_line'] + GAME_COLS + list(extra)) if c in avail]
    d = pd.read_parquet(path, columns=cols)
    d = d[(d['price'] >= BAND_LO) & (d['price'] < BAND_HI)].copy()
    d['hit'] = pd.to_numeric(d['hit'], errors='coerce')
    d['price'] = pd.to_numeric(d['price'], errors='coerce')
    return d

def eval_universe(df, universe, folds):
    rows = []
    for i, (name, fam, fn) in enumerate(NEW_RULES, 1):
        mask = mask_of(df, fn)
        s = C.summarize(df, mask, cluster_game='game_key', cluster_date='slate_date', folds=folds)
        diff, p_diff = C.cluster_p_diff(df, mask, cluster='game_key')
        row = {'variant_id': f'{universe}_{i:03d}', 'universe': universe, 'sport': 'NCAAB',
               'rule': name, 'family': fam, 'n': s['n'], 'games': s['games'], 'dates': s['dates'],
               'hits': s['hits'], 'hit': s['hit'], 'price': s['price'], 'edge': s['edge'],
               'wilson_lo': s['wilson_lo'], 'p_game': s['p_game'], 'p_date': s['p_date'],
               'p_binom': s['p_binom'], 'p_cons': s['p_cons'], 'diff_vs_rest': diff, 'p_diff': p_diff,
               'fold_stable': s['fold_stable'], 'fold_n_valid': s['fold_n_valid'],
               'fold_same_sign': s['fold_same_sign'], 'fold_min_edge': s['fold_min_edge']}
        for f in folds:
            fd = s['folds'].get(str(f), {}) if isinstance(s['folds'], dict) else {}
            row[f'fold{int(f)}_n'] = fd.get('n', 0); row[f'fold{int(f)}_hit'] = fd.get('hit')
            row[f'fold{int(f)}_price'] = fd.get('price'); row[f'fold{int(f)}_edge'] = fd.get('edge')
        rows.append(row)
    led = pd.DataFrame(rows); m = len(led)
    qv, bh = C.bh_pass(led['p_cons'].values, q=0.10)
    led['bh_q'] = qv; led['bh_pass_q10'] = bh
    led['bonf_pass_05'] = pd.to_numeric(led['p_cons'], errors='coerce').values <= (0.05 / max(m,1))
    qd, bhd = C.bh_pass(led['diff_vs_rest'].values, q=0.10)
    led['diff_q'] = qd; led['diff_bh_pass_q10'] = bhd
    led['diff_bonf_pass_05'] = pd.to_numeric(led['diff_vs_rest'], errors='coerce').values <= (0.05 / max(m,1))
    def is_cand(r):
        return bool((r['n'] >= 100) and (r['dates'] >= 5) and (r['games'] >= 30)
                    and bool(r['bh_pass_q10']) and bool(r['fold_stable'])
                    and pd.notna(r['edge']) and abs(r['edge']) >= 0.01)
    led['candidate_pool'] = led.apply(is_cand, axis=1)
    return led

def load_holdout():
    h = pd.read_parquet(os.path.join(ROOT, 'research/gb200_zero_miss/ncaab/holdout_priced_legs.parquet'))
    h = h[(h['ask'] >= BAND_LO) & (h['ask'] < BAND_HI)].copy()
    h['game_key'] = h['gid'].astype(str); h['slate_date'] = h['gd'].astype(str)
    h['hit'] = pd.to_numeric(h['y'], errors='coerce'); h['price'] = pd.to_numeric(h['ask'], errors='coerce')
    g = pd.read_parquet(PREV + '/cache_games.parquet', columns=['game_id'] + GAME_COLS).drop_duplicates('game_id')
    g2 = g.rename(columns={'game_id': 'gid'}); g2['gid'] = g2['gid'].astype(str)
    h = h.merge(g2, on='gid', how='left')
    return h

def main():
    # collision check vs all prior rule names (185 unique)
    prior = set()
    for f in [PREV+'/discovery_ledger.csv', PREV+'/kalshi_discovery_ledger.csv',
              PREV+'/fs_supporting_ledger.csv',
              '/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R1_refill_work/redteam_ledger.csv']:
        d = pd.read_csv(f, usecols=['rule'])
        prior.update(d['rule'].astype(str).str.strip())
    new_names = [n for n,_,_ in NEW_RULES]
    coll = [n for n in new_names if n in prior]
    print('prior unique rule names:', len(prior), '| new rules:', len(new_names), '| collisions:', coll if coll else 'none')
    assert not coll, coll
    assert len(new_names) == len(set(new_names)), 'duplicate new rule names'

    # ---- DISCOVERY ONLY (holdout not loaded yet) ----
    real = load_cache(PREV+'/cache_real_cbb.parquet', extra=['is_holdout'])
    real_disc = real[real['is_holdout'] == 0].copy()
    kal = load_cache(PREV+'/cache_kalshi_cbb.parquet')
    fs = load_cache(PREV+'/cache_fs_cbb.parquet')
    # guardrail (1) check: fs fair vs ask (real-vig gate documentation)
    fs_raw = pd.read_parquet(PREV+'/cache_fs_cbb.parquet', columns=['fair','ask','price'])
    fs_raw = fs_raw[(fs_raw['price'] >= BAND_LO) & (fs_raw['price'] < BAND_HI)]
    fs_fair_lt_ask = float((fs_raw['fair'] < fs_raw['ask']).mean()) if len(fs_raw) else None
    print('discovery n: real_disc=%d kalshi=%d fs=%d | fs fair<ask frac=%.3f' % (len(real_disc), len(kal), len(fs), fs_fair_lt_ask))

    led_real = eval_universe(real_disc, 'real', (1,2,3))
    led_kal = eval_universe(kal, 'kalshi', (1,2,3))
    led_fs = eval_universe(fs, 'fs', (1,2))
    led = pd.concat([led_real, led_kal, led_fs], ignore_index=True)
    led.to_csv(os.path.join(WORK,'refill2_ledger.csv'), index=False)
    for u in ['real','kalshi','fs']:
        sub = led[led['universe']==u]
        print('%s: variants=%d bh_pass=%d bonf=%d fold_stable=%d candidates=%d' % (
            u, len(sub), int(sub['bh_pass_q10'].sum()), int(sub['bonf_pass_05'].sum()),
            int(sub['fold_stable'].sum()), int(sub['candidate_pool'].sum())))
        base_n = {'real': len(real_disc), 'kalshi': len(kal), 'fs': len(fs)}[u]
        dfu = {'real': real_disc, 'kalshi': kal, 'fs': fs}[u]
        print('  baseline %s n=%d hit=%.4f price=%.4f edge_pp=%.2f' % (u, base_n, dfu['hit'].mean(), dfu['price'].mean(), 100*(dfu['hit'].mean()-dfu['price'].mean())))

    # ---- FREEZE ----
    cand_rows = led[led['candidate_pool'] == True]
    frozen = cand_rows[['variant_id','universe','rule','family','n','games','dates','hit','price','edge']].to_dict('records')
    with open(os.path.join(WORK,'frozen_candidates.json'),'w') as f:
        json.dump({'criteria':'n>=100 & dates>=5 & games>=30 & BH q<=0.10 (within universe) & fold-stable & |edge|>=1pp',
                   'n_frozen': len(frozen), 'frozen': frozen}, f, indent=1)
    print('frozen candidates:', len(frozen))

    # ---- HOLDOUT scored once, after freeze ----
    hold = load_holdout()
    print('holdout band n=%d games=%d dates=%s hit=%.4f price=%.4f' % (
        len(hold), hold['game_key'].nunique(), sorted(hold['slate_date'].dropna().unique().tolist()),
        hold['hit'].mean(), hold['price'].mean()))
    rows = []
    for i,(name,fam,fn) in enumerate(NEW_RULES,1):
        s = C.summarize(hold, mask_of(hold,fn), cluster_game='game_key', cluster_date='slate_date', folds=())
        rows.append({'variant_id': f'hold_{i:03d}', 'rule': name, 'n': s['n'], 'games': s['games'],
                     'dates': s['dates'], 'hits': s['hits'], 'hit': s['hit'], 'price': s['price'],
                     'edge': s['edge'], 'p_cons': s['p_cons']})
    hold_stats = pd.DataFrame(rows)
    hold_stats.to_csv(os.path.join(WORK,'refill2_holdout.csv'), index=False)
    hold_map = {r['rule']: r for _,r in hold_stats.iterrows()}

    cand_out = []
    for _, r in cand_rows.iterrows():
        h = hold_map.get(r['rule'])
        rec = {'rule': r['rule'], 'family': r['family'], 'disc_universe': r['universe'],
               'disc_variant_id': r['variant_id'], 'disc_n': int(r['n']), 'disc_games': int(r['games']),
               'disc_dates': int(r['dates']), 'disc_hits': int(r['hits']), 'disc_hit': r['hit'],
               'disc_price': r['price'], 'disc_edge_pp': None if pd.isna(r['edge']) else round(r['edge']*100,3),
               'disc_fold_stable': bool(r['fold_stable']), 'disc_fold_n_valid': int(r['fold_n_valid']),
               'disc_fold_same_sign': int(r['fold_same_sign']), 'bh_q': None if pd.isna(r['bh_q']) else round(r['bh_q'],4),
               'bh_pass_q10': bool(r['bh_pass_q10']),
               'hold_n': None if h is None else int(h['n']), 'hold_games': None if h is None else int(h['games']),
               'hold_dates': None if h is None else int(h['dates']), 'hold_hits': None if h is None else int(h['hits']),
               'hold_hit': None if h is None else h['hit'], 'hold_price': None if h is None else h['price'],
               'hold_edge_pp': None if h is None or pd.isna(h['edge']) else round(h['edge']*100,3)}
        if h is None or h['n'] < 30 or h['dates'] < 2:
            rec['verdict'] = 'INCONCLUSIVE'
        elif pd.notna(r['edge']) and pd.notna(h['edge']) and np.sign(h['edge']) == np.sign(r['edge']) and abs(h['edge']) >= 0.005:
            rec['verdict'] = 'CONFIRMED'
        else:
            rec['verdict'] = 'NOT CONFIRMED'
        # positive-edge flag for bottom line (edge vs ask; no maker ROI claim)
        rec['disc_positive_edge'] = bool(pd.notna(r['edge']) and r['edge'] > 0)
        cand_out.append(rec)
    cands_df = pd.DataFrame(cand_out)
    cands_df.to_csv(os.path.join(WORK,'refill2_candidates.csv'), index=False)

    summary = {'lane':'GB200-023','run':'00_FBQ-GB200-023-R1_refill2','sport':'NCAAB','band':[BAND_LO,BAND_HI],
      'prior_unique_rule_names_checked': len(prior), 'new_rule_count': len(NEW_RULES),
      'collisions_with_prior': coll, 'total_variant_universe_evaluations': int(len(led)),
      'fs_fair_lt_ask_frac': fs_fair_lt_ask,
      'per_universe': {u:{'n_variants': int((led['universe']==u).sum()),
        'n_bh_pass_q10': int(led.loc[led['universe']==u,'bh_pass_q10'].sum()),
        'n_bonf_pass': int(led.loc[led['universe']==u,'bonf_pass_05'].sum()),
        'n_diff_bh_pass': int(led.loc[led['universe']==u,'diff_bh_pass_q10'].sum()),
        'n_fold_stable': int(led.loc[led['universe']==u,'fold_stable'].sum()),
        'n_candidate_pool': int(led.loc[led['universe']==u,'candidate_pool'].sum())} for u in ['real','kalshi','fs']},
      'discovery_n': {'real': int(len(real_disc)), 'kalshi': int(len(kal)), 'fs': int(len(fs))},
      'holdout_universe': {'n_rows': int(len(hold)), 'dates': sorted(hold['slate_date'].dropna().unique().tolist()),
                           'games': int(hold['game_key'].nunique())},
      'n_candidates_frozen': int(len(cands_df)),
      'candidate_verdict_counts': {v: int((cands_df['verdict']==v).sum()) for v in ['CONFIRMED','NOT CONFIRMED','INCONCLUSIVE']} if len(cands_df) else {},
      'n_candidates_positive_edge': int(cands_df['disc_positive_edge'].sum()) if len(cands_df) else 0,
      'new_rule_names': new_names}
    with open(os.path.join(WORK,'refill2_summary.json'),'w') as f:
        json.dump(C.clean_json(summary), f, indent=1)
    print('candidates table:')
    print(cands_df.to_string(index=False) if len(cands_df) else '(none)')
    print('done')

if __name__ == '__main__':
    main()
