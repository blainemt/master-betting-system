#!/usr/bin/env python3
"""GB200-010-R3 (NHL B_nearlocks refill pass 3): NEW discovery variant scan.

Discovery only (is_holdout == 0). New dimensions relative to R1 (48 atoms /
pairs) and R2 (l10/role/price_ticks/model flags/rest bins/player_multi_leg and
targeted 3-way): finer price ticks 85-94, schedule/placement-hour/weekend,
finer lead-hour bins, b2b combinations, slate/game context (games per date,
legs per slate/game, same-game high-price siblings, price rank within game),
extra joined l10 features (l10_ppp, n_prior, l10_mean bands, l10_reach bands),
model-gap/fallback structure, exact series, plus targeted 3-way extensions
from prior candidate bases.

Every variant logged; BH q=0.10 and Bonferroni applied on conservative
p_edge_cons (max of game-cluster, date-cluster, exact-binomial) and
p_hit_gt97. Masks identical to any prior GB200-010 variant (R1 697 + R2 1696)
are hash-dropped and counted. Holdout is not read in this script.
"""
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

import r3_atoms

ROOT = Path('/workspace/master-betting')
IN = ROOT / 'research/gb200_zero_miss/inputs'
WORK = ROOT / 'research/freebuff_runs/00_FBQ-GB200-010-R3_nhl_B_nearlo_work'
PRIOR_R1 = ROOT / 'research/freebuff_runs/00_FBQ-GB200-010_work'
PRIOR_R2 = ROOT / 'research/freebuff_runs/00_FBQ-GB200-010-R2_nhl_B_nearlo_work'
WORK.mkdir(parents=True, exist_ok=True)


def load_nhl():
    df = pd.read_parquet(IN / 'real_distinct_legs.parquet')
    nhl = df[df['sport'].str.lower() == 'nhl'].copy().reset_index(drop=True)
    st = pd.to_datetime(nhl['start'], utc=True).dt.tz_convert('America/New_York')
    nhl['slate_date_et'] = st.dt.strftime('%Y-%m-%d')
    nhl['start_hour_et'] = st.dt.hour
    nhl['weekday_et'] = st.dt.dayofweek
    nhl['weekend_et'] = nhl['weekday_et'] >= 5
    nhl['price_cent'] = (nhl['price'] * 100).round().astype(int)
    nhl['fallback_cal_eq_price'] = (nhl['cal_p'].notna()) & (np.isclose(nhl['cal_p'].fillna(-1), nhl['price']))
    nhl['has_model'] = nhl['model_p'].notna() | nhl['cal_p'].notna()

    # join preholdout feature rows (deduped per ticker|side; pregame rolling features)
    rows = []
    with open(IN / 'real_legs_preholdout.jsonl') as f:
        for line in f:
            r = json.loads(line)
            if str(r.get('sport', '')).lower() == 'nhl':
                rows.append(r)
    rl = pd.DataFrame(rows)
    rl['key'] = rl['ticker'].astype(str) + '|' + rl['side'].astype(str)
    feat_cols = ['l10_reach', 'l10_side_rate', 'l10_mean', 'l5_min', 'season_min',
                 'n_prior', 'pos', 'stat', 'line', 'live_state_reason', 'l10_ppp']
    rlg = (rl.sort_values('live_state_reason', na_position='last')
             .groupby('key').agg({c: 'first' for c in feat_cols}))
    extra = rl.groupby('key').agg(ticket_n_legs_ph=('ticket_n_legs', 'max'),
                                  placed_in_game_ph=('placed_in_game', 'max'))
    rlg = rlg.join(extra)
    nhl['key'] = nhl['market_ticker'].astype(str) + '|' + nhl['side'].astype(str)
    nhl = nhl.merge(rlg, left_on='key', right_index=True, how='left')
    for c in ['l10_reach', 'l10_side_rate', 'l10_mean', 'l5_min', 'season_min', 'n_prior', 'l10_ppp']:
        nhl[c] = pd.to_numeric(nhl[c], errors='coerce')
    nhl['has_live_state_text'] = nhl['live_state_reason'].notna()

    # player multi-leg context within same game
    pm = nhl[nhl['player'].notna()].groupby(['game_key', 'player']).size()
    multi_keys = set(pm[pm >= 2].index.tolist())
    nhl['player_multi_leg'] = [((g, p) in multi_keys) if pd.notna(p) else False
                               for g, p in zip(nhl['game_key'], nhl['player'])]
    return nhl


def add_context(d):
    """Slate/game context derived within this frame (dates are split-disjoint)."""
    games = d.groupby('slate_date_et')['game_key'].nunique()
    legs = d.groupby('slate_date_et').size()
    d['games_on_date'] = d['slate_date_et'].map(games)
    d['slate_legs'] = d['slate_date_et'].map(legs)
    d['same_game_legs'] = d.groupby('game_key')['game_key'].transform('size')
    gmax = d.groupby('game_key')['price'].transform('max')
    d['price_is_game_max'] = np.isclose(d['price'], gmax)
    d['price_below_game_max'] = d['price'] < gmax - 1e-9
    d['game_has_price_ge97'] = d.groupby('game_key')['price'].transform('max') >= 0.97
    # high-price sibling legs in same game (other legs)
    hp = d.assign(_hp=(d['price'] >= 0.90).astype(int), _hp95=(d['price'] >= 0.95).astype(int))
    gsum = hp.groupby('game_key')[['_hp', '_hp95']].transform('sum')
    d['same_game_highprice_other'] = (gsum['_hp'] - (d['price'] >= 0.90).astype(int)) >= 1
    d['same_game_highprice95_other'] = (gsum['_hp95'] - (d['price'] >= 0.95).astype(int)) >= 1
    return d


def _cluster_p(mask, codes, n_all, rvec):
    r = rvec[mask]
    n = len(r)
    if n < 2:
        return 1.0, 0
    mu = r.mean()
    cnt = np.bincount(codes[mask], minlength=n_all)
    u = np.bincount(codes[mask], weights=r - mu, minlength=n_all)
    present = cnt > 0
    G = int(present.sum())
    if G < 2:
        return 1.0, G
    uu = u[present]
    var = (G / (G - 1)) * float(np.sum(uu * uu)) / (n * n)
    if var <= 1e-18:
        return (0.0 if mu > 0 else 1.0), G
    t = mu / math.sqrt(var)
    return float(stats.t.sf(t, df=G - 1)), G


def main():
    nhl = load_nhl()

    # ---------- prior masks (R1 + R2) on discovery universe ----------
    disc_base = add_context(nhl[nhl['is_holdout'] == 0].copy().reset_index(drop=True))
    disc_base['fold'] = 0
    date_counts = disc_base.groupby('slate_date_et').size().sort_index()
    cum = date_counts.cumsum() / date_counts.sum()
    fold_of_date = {d: (1 if c <= 1 / 3 else (2 if c <= 2 / 3 else 3)) for d, c in cum.items()}
    disc_base['fold'] = disc_base['slate_date_et'].map(fold_of_date)
    fold_dates = {f: sorted([d for d, v in fold_of_date.items() if v == f]) for f in (1, 2, 3)}
    fold_sizes = {str(f): int((disc_base['fold'] == f).sum()) for f in (1, 2, 3)}
    disc = disc_base

    tok = r3_atoms.build_tokens(disc)

    def mhash(m):
        return hashlib.md5(np.asarray(m, dtype=bool).tobytes()).hexdigest()

    prior_hashes = set()
    r1_rules = []
    with open(PRIOR_R1 / 'discovery_variants_ledger.jsonl') as f:
        for line in f:
            r1_rules.append(json.loads(line)['rule'])
    for r in r1_rules:
        prior_hashes.add(mhash(r3_atoms.eval_rule(tok, r)))
    r2_led = pd.read_csv(PRIOR_R2 / 'refill2_variants_ledger.csv')
    r2_rules = r2_led['rule'].tolist()
    for r in r2_rules:
        prior_hashes.add(mhash(r3_atoms.eval_rule(tok, r)))

    # ---------- R3 new atom names ----------
    R1_NAMES = set(r3_atoms.R1_ATOMS.keys())
    R2_NAMES = {
        'l10_side_rate>=0.6', 'l10_side_rate>=0.7', 'l10_side_rate>=0.8', 'l10_side_rate>=0.9',
        'l10_side_rate<=0.5', 'l10_reach<=0.1', 'l10_reach>=0.5', 'l10_mean>=1.0', 'l10_mean>=1.5',
        'l5_min<15', 'l5_min>=20', 'season_min>=18', 'pos=C', 'pos=D', 'pos=wing',
        'stat=pts', 'stat=goals', 'has_model=True', 'fallback_cal_eq_price=True',
        'model_p-price>=0.05', 'cal_p-price>=0.05', 'model_p<price', 'price_cent=95',
        'price_cent=96', 'price_cent=97', 'price_band[0.95,0.96)', 'price_band[0.96,0.97)',
        'price_band[0.93,0.95)', 'has_live_state_text', 'lead_h<=1', 'lead_h(2,4]',
        'lead_h>12', 'rest_days==2', 'rest_days==3', 'rest_days>=4', 'n_tickets=1',
        'player_multi_leg',
    }
    BASE_NAMES = {k for k in tok if k.startswith('base_')}
    ALL_NAMES = set(tok.keys()) - BASE_NAMES
    R3_NAMES = ALL_NAMES - R1_NAMES - R2_NAMES
    # drop constant / empty atoms
    drop_const = []
    for name in list(tok.keys()):
        m = tok[name]
        if m.sum() == 0 or m.sum() == len(disc):
            drop_const.append(name)
            if name in R3_NAMES:
                R3_NAMES.discard(name)

    # ---------- statistics helpers ----------
    hit = disc['hit'].to_numpy(float)
    price = disc['price'].to_numpy(float)
    rvec = hit - price
    game_codes, _ = pd.factorize(disc['game_key'])
    date_codes, _ = pd.factorize(disc['slate_date_et'])
    G_all = game_codes.max() + 1
    D_all = date_codes.max() + 1
    fold_arr = disc['fold'].to_numpy(int)

    def fast_stats(mask):
        n = int(mask.sum())
        if n == 0:
            return dict(n=0, hits=0, hit=None, price=None, edge=None,
                        wilson_lo=None, wilson_hi=None, p_edge_game=None,
                        p_edge_date=None, p_edge_binom=None, p_edge_cons=None,
                        p_hit_gt97=None, n_games=0, n_dates=0)
        k = int(hit[mask].sum())
        h = k / n
        p = float(price[mask].mean())
        e = h - p
        z = 1.959963984540054
        den = 1 + z * z / n
        ctr = (h + z * z / (2 * n)) / den
        half = z * math.sqrt(h * (1 - h) / n + z * z / (4 * n * n)) / den
        wlo = max(0.0, ctr - half)
        whi = min(1.0, ctr + half)
        pg, ng = _cluster_p(mask, game_codes, G_all, rvec)
        pd_, nd = _cluster_p(mask, date_codes, D_all, rvec)
        p0 = min(max(p, 1e-9), 1 - 1e-9)
        pb = float(stats.binom.sf(k - 1, n, p0)) if k > 0 else 1.0
        p97 = float(stats.binom.sf(k - 1, n, 0.97)) if k > 0 else 1.0
        return dict(n=n, hits=k, hit=round(h, 6), price=round(p, 6),
                    edge=round(e, 6), wilson_lo=round(wlo, 6), wilson_hi=round(whi, 6),
                    p_edge_game=round(pg, 6), p_edge_date=round(pd_, 6),
                    p_edge_binom=round(pb, 6),
                    p_edge_cons=round(min(1.0, max(pg, pd_, pb)), 6),
                    p_hit_gt97=round(p97, 6), n_games=int(ng), n_dates=int(nd))

    # ---------- generate variants ----------
    variants = {}
    counts = dict(prior_mask_duplicates=0, empty_or_full=0, internal_duplicate=0)

    def add_variant(family, rule, m):
        m = np.asarray(m, dtype=bool)
        s = int(m.sum())
        if s == 0 or s == len(disc):
            counts['empty_or_full'] += 1
            return
        h = mhash(m)
        if h in prior_hashes:
            counts['prior_mask_duplicates'] += 1
            return
        if h in variants:
            counts['internal_duplicate'] += 1
            return
        variants[h] = (family, rule, m)

    # 1) new 1-way
    for name in sorted(R3_NAMES):
        add_variant('new_1way', name, tok[name])

    # 2) new x all (R3 new atoms vs every non-base atom)
    others = sorted(ALL_NAMES - R3_NAMES)
    for n1 in sorted(R3_NAMES):
        for n2 in others:
            add_variant('new_2way', f'{n1} & {n2}', tok[n1] & tok[n2])
    # new x new pairs
    r3s = sorted(R3_NAMES)
    for i in range(len(r3s)):
        for j in range(i + 1, len(r3s)):
            add_variant('new_2way', f'{r3s[i]} & {r3s[j]}', tok[r3s[i]] & tok[r3s[j]])

    # 3) candidate-base + single new atom (3-atom extensions)
    base_rules = {
        'base_price95': 'price>=0.95',
        'base_price93': 'price>=0.93',
        'base_price90': 'price>=0.90',
        'base_band80_95': 'price_band[0.80,0.95)',
        'base_band90_95': 'price_band[0.90,0.95)',
        'base_band85_90': 'price_band[0.85,0.90)',
        'base_price95_away': 'price>=0.95 & home_away=away',
        'base_price93_oppb2b': 'price>=0.93 & opp_b2b=True',
    }
    for bn, bm in [(k, tok[k]) for k in base_rules]:
        for n1 in r3s:
            if n1 in bn:
                continue
            add_variant('base_ext', f'{bn} & {n1}', bm & tok[n1])

    # 4) targeted 3-way: base & two curated atoms
    curated = [
        'home_away=away', 'home_away=home', 'side=no', 'side=yes', 'live=False',
        'opp_b2b=True', 'b2b=False', 'mtype=props', 'mtype=prop_pts', 'mtype=prop_goal',
        'mtype=game_lines', 'rest_days>=2', 'has_model=True', 'model_p>=0.90',
        'lead_h>=1', 'n_tickets>=2', 'start_hour_et>=20', 'games_on_date>=8',
        'l10_side_rate>=0.7', 'l10_mean>=1.0', 'price_cent=93', 'price_cent=94',
        'same_game_highprice_other', 'price_is_game_max', 'rest_days==2',
        'rest_days==3', 'stat=pts', 'stat=goals', 'pos=C', 'price_band[0.94,0.95)',
    ]
    curated = [c for c in curated if c in tok]
    for bn in list(base_rules):
        bm = tok[bn]
        for i in range(len(curated)):
            for j in range(i + 1, len(curated)):
                c1, c2 = curated[i], curated[j]
                add_variant('new_3way', f'{bn} & {c1} & {c2}', bm & tok[c1] & tok[c2])

    print('variants:', len(variants), 'counts:', counts, 'dropped const:', drop_const)

    # ---------- evaluate ----------
    records = []
    for idx, (h, (family, rule, mask)) in enumerate(variants.items()):
        s = fast_stats(mask)
        if s['n'] == 0:
            continue
        folds = {}
        for f in (1, 2, 3):
            folds[f] = fast_stats(mask & (fold_arr == f))
        eval_folds = [f for f in (1, 2, 3) if folds[f]['n'] >= 5]
        folds_same_sign = sum(1 for f in eval_folds if (folds[f]['edge'] or 0) > 0)
        fold_hits = [folds[f]['hit'] for f in eval_folds]
        rec = dict(variant_id=idx, family=family, rule=rule, **s,
                   folds_tested=len(eval_folds), folds_same_sign=folds_same_sign,
                   fold1_n=folds[1]['n'], fold1_hit=folds[1]['hit'], fold1_edge=folds[1]['edge'],
                   fold2_n=folds[2]['n'], fold2_hit=folds[2]['hit'], fold2_edge=folds[2]['edge'],
                   fold3_n=folds[3]['n'], fold3_hit=folds[3]['hit'], fold3_edge=folds[3]['edge'],
                   min_fold_hit=round(min(fold_hits), 4) if fold_hits else None,
                   max_fold_hit=round(max(fold_hits), 4) if fold_hits else None)
        records.append(rec)

    ledger = pd.DataFrame(records)

    for pcol, qcol, bcol in [
        ('p_edge_cons', 'q_bh_edge', 'bonf_sig_edge'),
        ('p_hit_gt97', 'q_bh_hit_gt97', 'bonf_sig_hit_gt97'),
    ]:
        m_all = len(ledger)
        p = ledger[pcol].fillna(1.0).to_numpy(float)
        order = np.argsort(p)
        q = np.empty(m_all)
        prev = 1.0
        for rank_pos in range(m_all - 1, -1, -1):
            i = order[rank_pos]
            rank = rank_pos + 1
            val = min(prev, p[i] * m_all / rank)
            q[i] = min(1.0, val)
            prev = val
        ledger[qcol] = np.round(q, 6)
        ledger[bcol] = p <= 0.10 / m_all

    ledger = ledger.sort_values(['n', 'hit'], ascending=[False, False]).reset_index(drop=True)
    ledger.to_csv(WORK / 'r3_variants_ledger.csv', index=False)

    cand_mask = (
        (ledger['n'] >= 20) & (ledger['hit'] >= 0.97) &
        (ledger['wilson_lo'] >= 0.85) & (ledger['folds_tested'] >= 2) &
        (ledger['min_fold_hit'] >= 0.93) & (ledger['folds_same_sign'] >= 2)
    )
    cands = ledger[cand_mask].sort_values(['n', 'hit', 'p_edge_cons'], ascending=[False, False, True])
    strict_cands = ledger[cand_mask & (ledger['wilson_lo'] >= 0.93)]

    summary = dict(
        discovery_n=int(len(disc)),
        discovery_dates=int(disc['slate_date_et'].nunique()),
        discovery_games=int(disc['game_key'].nunique()),
        fold_dates={str(k): v for k, v in fold_dates.items()},
        fold_sizes=fold_sizes,
        r1_variants=int(len(r1_rules)),
        r2_variants=int(len(r2_rules)),
        prior_masks_unique=int(len(prior_hashes)),
        r3_named_new_atoms=int(len(R3_NAMES)),
        new_atom_names=sorted(R3_NAMES),
        dropped_constant_atoms=drop_const,
        counts=counts,
        variant_count_total=int(len(ledger)),
        families=ledger['family'].value_counts().to_dict(),
        variants_n_ge_20=int((ledger['n'] >= 20).sum()),
        variants_n_ge_10=int((ledger['n'] >= 10).sum()),
        bh_sig_edge_q10_count=int((ledger['q_bh_edge'] <= 0.10).sum()),
        bonf_sig_edge_count=int(ledger['bonf_sig_edge'].sum()),
        bh_sig_hit_gt97_q10_count=int((ledger['q_bh_hit_gt97'] <= 0.10).sum()),
        bonf_sig_hit_gt97_count=int(ledger['bonf_sig_hit_gt97'].sum()),
        min_q_edge=float(ledger['q_bh_edge'].min()),
        min_p_cons=float(ledger['p_edge_cons'].min()),
        candidate_count=int(len(cands)),
        strict_candidate_count=int(len(strict_cands)),
        candidates=cands.to_dict('records'),
        strict_candidates=strict_cands.to_dict('records'),
        top_by_p=ledger.sort_values('p_edge_cons').head(40).to_dict('records'),
        bh_edge=ledger[ledger['q_bh_edge'] <= 0.10].to_dict('records'),
        bh_hit97=ledger[ledger['q_bh_hit_gt97'] <= 0.10].to_dict('records'),
        bonf_edge=ledger[ledger['bonf_sig_edge']].to_dict('records'),
        top_nearlock=ledger[(ledger['price'] >= 0.95) & (ledger['n'] >= 10)]
            .sort_values(['hit', 'n'], ascending=[False, False]).head(40).to_dict('records'),
    )
    with open(WORK / 'r3_scan_summary.json', 'w') as f:
        json.dump(summary, f, indent=1, default=str)

    cols = ['family', 'rule', 'n', 'hits', 'hit', 'price', 'edge', 'wilson_lo',
            'folds_tested', 'folds_same_sign', 'min_fold_hit', 'p_edge_cons',
            'q_bh_edge', 'q_bh_hit_gt97']
    print('\nsummary:', {k: summary[k] for k in [
        'variant_count_total', 'families', 'bh_sig_edge_q10_count',
        'bonf_sig_edge_count', 'bh_sig_hit_gt97_q10_count', 'bonf_sig_hit_gt97_count',
        'min_q_edge', 'min_p_cons', 'candidate_count', 'strict_candidate_count']})
    print('\nCandidates:', len(cands))
    if len(cands):
        print(cands[cols].head(40).to_string(index=False))
    print('\nTop by p_edge_cons:')
    print(ledger.sort_values('p_edge_cons')[cols].head(20).to_string(index=False))
    print('\nBH edge pass:')
    print(ledger[ledger['q_bh_edge'] <= 0.10][cols].head(20).to_string(index=False))
    print('\nNear-lock new variants (price>=0.95, n>=10, hit desc):')
    print(summary['top_nearlock'] and pd.DataFrame(summary['top_nearlock'])[cols].head(25).to_string(index=False))


if __name__ == '__main__':
    main()
