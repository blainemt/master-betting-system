#!/usr/bin/env python3
"""GB200-021-R2 NCAAB E_live_state refill pass 2: discovery scan of NEW
variants: first-half (1H) state-outcome rules + 1H Kalshi markets, and new
full-game trajectory/price-microstructure variants. Discovery only (ET
2026-12-09..2026-12-27). No holdout outcomes used."""
import json, os
import numpy as np
import pandas as pd
from scipy.stats import binomtest
from common_r2 import (FOLDS, fold_of, bh, cluster_metrics, add_state_keys,
                       fit_prob_table, apply_state_spec, apply_price_spec,
                       prepare_quotes_r2, cushion_bucket, time_bucket)

HERE = os.path.dirname(os.path.abspath(__file__))
os.makedirs(f'{HERE}/results', exist_ok=True)
R1 = f'/workspace/master-betting/research/freebuff_runs/gb200_021_r1_ncaab_live_state_work/results'
PRIOR = f'/workspace/master-betting/research/freebuff_runs/GB200-021_ncaab_live_state_work/results'
prior_state = set(r['rule'] for r in json.load(open(f'{PRIOR}/state_rule_scan_discovery.json')))
prior_state |= set(r['rule'] for r in json.load(open(f'{R1}/state_refill_ledger.json')))
prior_price = set(r['label'] for r in json.load(open(f'{PRIOR}/price_discovery_variants.json')))
prior_price |= set(r['label'] for r in json.load(open(f'{R1}/price_refill_ledger.json')))
print('prior state names', len(prior_state), 'prior price names', len(prior_price))

s, q = prepare_quotes_r2(HERE)
disc = s[(s['is_holdout'] == 0) & (s['y'] >= 0)].copy()
disc = disc.sort_values(['event_id', 'fetched_at']).reset_index(drop=True)
hold = s[(s['is_holdout'] == 1) & (s['y'] >= 0)].copy()
print('discovery states', len(disc), 'events', disc['event_id'].nunique(),
      '| holdout states', len(hold), 'events', hold['event_id'].nunique())
disc_p1 = disc[(disc['period'] == 1) & (disc['y_1h'] >= 0)].copy()
hold_p1 = hold[(hold['period'] == 1) & (hold['y_1h'] >= 0)].copy()
print('discovery P1 states with 1H outcome', len(disc_p1), 'events', disc_p1['event_id'].nunique(),
      '| holdout P1', len(hold_p1), 'events', hold_p1['event_id'].nunique())

# ================= STATE VARIANTS =================
state_ledger = []
specs_by_label = {}
collisions = []


def add_state(rule, family, spec, outcome):
    if rule in prior_state or rule in specs_by_label:
        collisions.append(rule)
        return
    base = disc_p1 if outcome == '1h' else disc
    ycol = 'y_1h' if outcome == '1h' else 'y'
    sub = base[apply_state_spec(base, spec)]
    n = len(sub)
    if n == 0:
        return
    hits = int(sub[ycol].sum())
    hit = hits / n
    first = sub.groupby('event_id', sort=False).head(1)
    gn = len(first); ghits = int(first[ycol].sum()); ghit = ghits / gn
    dates = first['et_date'].nunique()
    fold_pass = 0; fold_n = 0; fold_detail = {}
    for fn, a, b in FOLDS:
        f = first[(first.et_date >= a) & (first.et_date <= b)]
        fold_detail[fn] = [len(f), None if len(f) == 0 else round(float(f[ycol].mean()), 4)]
        if len(f) >= 5:
            fold_n += 1
            if f[ycol].mean() >= 0.95:
                fold_pass += 1
    p95 = float(binomtest(ghits, gn, 0.95, alternative='greater').pvalue)
    p97 = float(binomtest(ghits, gn, 0.97, alternative='greater').pvalue)
    specs_by_label[rule] = spec
    state_ledger.append(dict(
        rule=rule, family=family, outcome=outcome, spec=spec, n=n, hits=hits,
        hit=round(hit, 6), games=gn, game_hits=ghits, game_hit=round(ghit, 6),
        dates=dates, fold_pass=fold_pass, fold_n=fold_n, fold_detail=fold_detail,
        p_vs_095=p95, p_vs_097=p97))


# ---- A. 1H winner rules (P1 state -> leader wins first half) ----
for M in [3, 5, 7, 10, 15, 20]:
    for T in [60, 120, 300, 600, 1200]:
        add_state(f'R2|1H|P1|m>={M}|remhalf<={T}', 'S2_1h_core',
                  dict(period_group='P1', margin_min=M, sec_max=T), '1h')
for M in [5, 7, 10, 15]:
    for T in [120, 300, 600, 1200]:
        for f in ['noshrank', 'wire', 'tr120clean', 'tr300clean', 'age120']:
            add_state(f'R2|1H|P1|m>={M}|remhalf<={T}|{f}', f'S2_1h_{f}',
                      dict(period_group='P1', margin_min=M, sec_max=T, filters=[f]), '1h')
for M in [5, 7, 10, 15]:
    for T in [300, 600, 1200]:
        for c in [('noshrank', 'wire'), ('wire', 'tr120clean')]:
            add_state(f'R2|1H|P1|m>={M}|remhalf<={T}|{"+".join(c)}', 'S2_1h_combo',
                      dict(period_group='P1', margin_min=M, sec_max=T, filters=list(c)), '1h')
for M in [5, 7, 10]:
    for D in [60, 120]:
        add_state(f'R2|1H|P1|m>={M}|sust>={D}', 'S2_1h_sust',
                  dict(period_group='P1', margin_min=M, sust=dict(M=M, D=D)), '1h')
for M in [5, 10, 15]:
    add_state(f'R2|1H|P1|m>={M}|remhalf<=1200|dm300>=0', 'S2_1h_trend',
              dict(period_group='P1', margin_min=M, sec_max=1200, filters=['dm300ge0']), '1h')
# negative controls for 1H outcome
add_state('R2|NEG1H|P1|m>=2|remhalf<=1200', 'S2_neg_control',
          dict(period_group='P1', margin_min=2, sec_max=1200), '1h')
add_state('R2|NEG1H|P1|m>=1|remhalf<=600', 'S2_neg_control',
          dict(period_group='P1', margin_min=1, sec_max=600), '1h')
add_state('R2|NEG1H|P1|m>=2|remhalf<=600', 'S2_neg_control',
          dict(period_group='P1', margin_min=2, sec_max=600), '1h')

# ---- B. full-game rules with new trajectory features ----
for M in [3, 5, 7, 10]:
    for T in [120, 300, 600]:
        add_state(f'R2|HTL|P2|m>={M}|sec<={T}|htlead', 'S2_htlead',
                  dict(period_group='P2', margin_min=M, sec_max=T, filters=['htlead']), 'fg')
for M in [3, 5, 7]:
    for T in [120, 300, 600]:
        add_state(f'R2|HTL|P2|m>={M}|sec<={T}|htlead+wire', 'S2_htlead_combo',
                  dict(period_group='P2', margin_min=M, sec_max=T, filters=['htlead', 'wire']), 'fg')
for M in [3, 5, 7]:
    for T in [300, 600]:
        add_state(f'R2|HTL|P2|m>={M}|sec<={T}|htlead+tr120clean', 'S2_htlead_combo',
                  dict(period_group='P2', margin_min=M, sec_max=T,
                       filters=['htlead', 'tr120clean']), 'fg')
for M in [2, 3, 5]:
    for T in [120, 300, 600]:
        add_state(f'R2|P2W|P2|m>={M}|sec<={T}|p2wire', 'S2_p2wire',
                  dict(period_group='P2', margin_min=M, sec_max=T, filters=['p2wire']), 'fg')
for M in [2, 3, 5]:
    for T in [300, 600]:
        add_state(f'R2|P2W|P2|m>={M}|sec<={T}|p2wire+tr120clean', 'S2_p2wire_combo',
                  dict(period_group='P2', margin_min=M, sec_max=T,
                       filters=['p2wire', 'tr120clean']), 'fg')
for M in [3, 5, 7]:
    for T in [120, 300, 600]:
        for f, tag in [('dm120ge0', 'dm120>=0'), ('dm300ge0', 'dm300>=0')]:
            add_state(f'R2|TREND|P2|m>={M}|sec<={T}|{tag}', 'S2_trend',
                      dict(period_group='P2', margin_min=M, sec_max=T, filters=[f]), 'fg')
for M in [3, 5, 7]:
    for T in [120, 300, 600]:
        for f, tag in [('trailDry120', 'trailDry>=120'), ('trailDry300', 'trailDry>=300')]:
            add_state(f'R2|DRY|P2|m>={M}|sec<={T}|{tag}', 'S2_dry',
                      dict(period_group='P2', margin_min=M, sec_max=T, filters=[f]), 'fg')
for M in [5, 7, 10]:
    for T in [300, 600]:
        for r, tag in [(0.6, 'ratio>=0.6'), (0.8, 'ratio>=0.8')]:
            add_state(f'R2|PEAK|P2|m>={M}|sec<={T}|{tag}', 'S2_peak',
                      dict(period_group='P2', margin_min=M, sec_max=T,
                           lead_ratio_min=r), 'fg')
for M in [3, 5]:
    for T in [120, 300]:
        for f, tag in [('age180', 'age180'), ('age300', 'age300')]:
            add_state(f'R2|AGE|P2|m>={M}|sec<={T}|{tag}', 'S2_age',
                      dict(period_group='P2', margin_min=M, sec_max=T, filters=[f]), 'fg')
for M in [3, 5]:
    for T in [120, 300, 600]:
        add_state(f'R2|HTL|P2|m>={M}|sec<={T}|htlead+p2wire', 'S2_htlead_combo',
                  dict(period_group='P2', margin_min=M, sec_max=T,
                       filters=['htlead', 'p2wire']), 'fg')

sres = pd.DataFrame(state_ledger)
if collisions:
    print('STATE COLLISIONS', collisions[:10], len(collisions))
print('new state variants with n>0:', len(sres), 'collisions dropped', len(collisions))
rej, qv = bh(sres['p_vs_095'].values, 0.10)
sres['bh_q'] = qv
sres['bh_pass'] = rej
sres['bonf_pass'] = sres['p_vs_095'].values <= (0.10 / len(sres))
elig = (sres['hit'] >= 0.97) & (sres['game_hit'] >= 0.97) & (sres['games'] >= 50) & \
       (sres['bh_q'] <= 0.10) & (sres['fold_pass'] >= sres['fold_n']) & (sres['fold_n'] >= 1)
print('state eligible:', int(elig.sum()), '| hit>=97%:', int((sres.hit >= 0.97).sum()),
      '| BH pass:', int(sres.bh_pass.sum()), '| Bonf pass:', int(sres.bonf_pass.sum()))
print(sres[elig].sort_values(['games', 'hit'], ascending=[False, False])
      [['rule', 'n', 'hit', 'games', 'game_hit', 'fold_pass', 'fold_n', 'bh_q']].head(15).to_string(index=False))
sres.to_json(f'{HERE}/results/state_ledger_r2.json', orient='records')


def rule_tag(sp):
    parts = list(sp.get('filters', []))
    if sp.get('sust'):
        parts.append(f"sust{sp['sust']['M']}_{sp['sust']['D']}")
    if sp.get('lead_ratio_min') is not None:
        parts.append(f"ratio{sp['lead_ratio_min']}")
    return '+'.join(parts) if parts else 'core'


frozen_rules = []
seen_tags = {}
cand = sres[elig].sort_values(['games', 'hit'], ascending=[False, False])
for _, row in cand.iterrows():
    sp = row['spec']
    tag = rule_tag(sp)
    if seen_tags.get(tag, 0) >= 3:
        continue
    seen_tags[tag] = seen_tags.get(tag, 0) + 1
    frozen_rules.append(dict(
        rule=row['rule'], family=row['family'], outcome=row['outcome'], spec=sp,
        discovery_n=int(row['n']), discovery_hit=float(row['hit']),
        discovery_games=int(row['games']), discovery_game_hit=float(row['game_hit']),
        discovery_folds=f"{int(row['fold_pass'])}/{int(row['fold_n'])}",
        discovery_bh_q=float(row['bh_q']), discovery_p95=float(row['p_vs_095']),
        neg_control=False))
frozen_labels = set(r['rule'] for r in frozen_rules)
for _, row in sres[sres['bonf_pass']].iterrows():
    if row['rule'] not in frozen_labels and len(frozen_rules) < 44:
        frozen_rules.append(dict(
            rule=row['rule'], family=row['family'], outcome=row['outcome'], spec=row['spec'],
            discovery_n=int(row['n']), discovery_hit=float(row['hit']),
            discovery_games=int(row['games']), discovery_game_hit=float(row['game_hit']),
            discovery_folds=f"{int(row['fold_pass'])}/{int(row['fold_n'])}",
            discovery_bh_q=float(row['bh_q']), discovery_p95=float(row['p_vs_095']),
            neg_control=False))
        frozen_labels.add(row['rule'])
for neg_name in ['R2|NEG1H|P1|m>=2|remhalf<=1200', 'R2|NEG1H|P1|m>=1|remhalf<=600',
                 'R2|NEG1H|P1|m>=2|remhalf<=600']:
    row = sres[sres['rule'] == neg_name]
    if len(row):
        row = row.iloc[0]
        frozen_rules.append(dict(
            rule=row['rule'], family=row['family'], outcome=row['outcome'], spec=row['spec'],
            discovery_n=int(row['n']), discovery_hit=float(row['hit']),
            discovery_games=int(row['games']), discovery_game_hit=float(row['game_hit']),
            discovery_folds=f"{int(row['fold_pass'])}/{int(row['fold_n'])}",
            discovery_bh_q=float(row['bh_q']), discovery_p95=float(row['p_vs_095']),
            neg_control=True))
print('\nfrozen state rules:', len(frozen_rules),
      '| positive:', sum(1 for r in frozen_rules if not r['neg_control']),
      '| 1H:', sum(1 for r in frozen_rules if r['outcome'] == '1h' and not r['neg_control']))
for r in frozen_rules[:20]:
    print(f"  {r['rule']:62s} n={r['discovery_n']:5d} hit={r['discovery_hit']:.4f} "
          f"g={r['discovery_games']:3d} folds={r['discovery_folds']} q={r['discovery_bh_q']:.2g}")
json.dump(dict(created_for='GB200-021-R2 NCAAB E_live_state refill 2',
               frozen_before_holdout_scoring=True,
               discovery_dates='2026-12-09..2026-12-27',
               rules=frozen_rules),
          open(f'{HERE}/results/frozen_state_rules_r2.json', 'w'), indent=1)

# ================= PRICE VARIANTS =================
disc_q = q[(q['is_holdout'] == 0)].copy()
print('\ndiscovery matched quote rows:', len(disc_q), 'events', disc_q['event_id'].nunique())

# --- 1H state win-prob model (out-of-fold for discovery; full table frozen) ---
p1_all = s[(s['period'] == 1) & (s['y_1h'] >= 0)].copy()
p1_disc = p1_all[p1_all['is_holdout'] == 0].copy()
p1_disc = add_state_keys(p1_disc)
p1_disc['fold'] = p1_disc['et_date'].map(fold_of)
prob_oof = pd.Series(np.nan, index=p1_disc.index, dtype=float)
for fn, a, b in FOLDS:
    tr = p1_disc[p1_disc['fold'] != fn]
    te_idx = p1_disc.index[p1_disc['fold'] == fn]
    if len(te_idx) == 0:
        continue
    tab, p0 = fit_prob_table(tr, k=10.0, ycol='y_1h')
    te = p1_disc.loc[te_idx]
    prob_oof.loc[te_idx] = [tab.get(k, p0) for k in te['skey'].values]
tab_full, p0_full = fit_prob_table(p1_disc, k=10.0, ycol='y_1h')
json.dump(dict(created_for='GB200-021-R2', kind='1h_win_prob', shrinkage_k=10.0,
               p0=float(p0_full), n_states=int(len(p1_disc)), table=tab_full),
          open(f'{HERE}/results/state_model_1h_full.json', 'w'))
prob_map = {(e, f): float(v) for e, f, v in
            zip(p1_disc['event_id'].values, p1_disc['fetched_at'].values, prob_oof.values)}

d1h = disc_q['series'].isin(['KXNCAAMB1H', 'KXNCAAMB1HSPREAD'])
disc_q['state_prob'] = np.nan
disc_q.loc[d1h, 'state_prob'] = [
    prob_map.get((e, f), np.nan) for e, f in
    zip(disc_q.loc[d1h, 'event_id'].values, disc_q.loc[d1h, 'state_fetched_at'].values)]
print('1H state_prob coverage on discovery 1H quotes:', round(float(disc_q.loc[d1h, 'state_prob'].notna().mean()), 4))

# --- 1H spread cover model (out-of-fold; full table frozen) ---
spr1h = disc_q[(disc_q['series'] == 'KXNCAAMB1HSPREAD') & disc_q['lead_match'] &
               disc_q['two_sided'] & disc_q['floor_strike'].notna()].copy()
spr1h['cover_hit'] = (spr1h['fml_1h'] > spr1h['floor_strike']).astype(float)
spr1h = spr1h.copy()
spr1h['c_bucket'] = spr1h['cushion'].map(cushion_bucket)
spr1h['t_bucket'] = spr1h['state_remhalf'].map(lambda x: time_bucket(float(x)))
spr1h['ckey'] = 'P1|' + spr1h['c_bucket'] + '|' + spr1h['t_bucket']
spr1h['fold'] = spr1h['et_date'].map(fold_of)
disc_q['cover_prob'] = np.nan
for fn, a, b in FOLDS:
    tr = spr1h[spr1h['fold'] != fn]
    te_idx = spr1h.index[spr1h['fold'] == fn]
    if len(te_idx) == 0:
        continue
    p0 = float(tr['cover_hit'].mean())
    g = tr.groupby('ckey')['cover_hit'].agg(['sum', 'count'])
    tab = {k: (float(r['sum']) + 10.0 * p0) / (float(r['count']) + 10.0) for k, r in g.iterrows()}
    te = spr1h.loc[te_idx]
    disc_q.loc[te_idx, 'cover_prob'] = [tab.get(k, p0) for k in te['ckey'].values]
cov_p0 = float(spr1h['cover_hit'].mean()) if len(spr1h) else 0.85
g = spr1h.groupby('ckey')['cover_hit'].agg(['sum', 'count'])
cover_tab = {k: (float(r['sum']) + 10.0 * cov_p0) / (float(r['count']) + 10.0)
             for k, r in g.iterrows()}
json.dump(dict(created_for='GB200-021-R2', kind='1h_spread_cover_prob', shrinkage_k=10.0,
               p0=cov_p0, n_rows=int(len(spr1h)), table=cover_tab),
          open(f'{HERE}/results/cover_model_1h_full.json', 'w'))
print('1H cover_prob coverage on discovery 1HSPREAD leader rows:',
      round(float(disc_q.loc[spr1h.index, 'cover_prob'].notna().mean()), 4),
      'n spr1h', len(spr1h))

q_leader = disc_q[disc_q['lead_match'] & disc_q['two_sided']].copy()
print('discovery leader two-sided: FG ML', int((q_leader.series == 'KXNCAAMBGAME').sum()),
      'FG SPR', int((q_leader.series == 'KXNCAAMBSPREAD').sum()),
      '1H ML', int((q_leader.series == 'KXNCAAMB1H').sum()),
      '1H SPR', int((q_leader.series == 'KXNCAAMB1HSPREAD').sum()))

price_ledger = []
price_specs = {}
p_collisions = []


def add_price(label, family, spec):
    if label in prior_price or label in price_specs:
        p_collisions.append(label)
        return
    price_specs[label] = spec
    sub = apply_price_spec(q_leader, spec)
    if spec.get('kind') == 'ml1h' or spec.get('kind') == 'spread1h':
        sub = sub[sub['y_1h'] >= 0]
    if len(sub) and spec.get('kind') in ('spread1h',):
        sub = sub[sub['floor_strike'].notna()]
    m = cluster_metrics(sub, label, family, spec.get('kind', 'spread'))
    if m is not None:
        m['spec'] = spec
        price_ledger.append(m)


# --- P10: 1H markets (KXNCAAMB1H winner, KXNCAAMB1HSPREAD) from P1 states ---
add_price('R2_1H_ML_80_95_all', 'R2_1H_base', dict(kind='ml1h', band_lo=0.80, band_hi=0.95))
add_price('R2_1H_ML_80_95_tight', 'R2_1H_base', dict(kind='ml1h', band_lo=0.80, band_hi=0.95, width_max=0.05))
add_price('R2_1H_SPR_80_95_all', 'R2_1H_base', dict(kind='spread1h', band_lo=0.80, band_hi=0.95))
add_price('R2_1H_SPR_80_95_tight', 'R2_1H_base', dict(kind='spread1h', band_lo=0.80, band_hi=0.95, width_max=0.05))
for th in [0.0, 0.02, 0.05]:
    add_price(f'R2_1H_ML_80_95_state_edge>={th:.2f}', 'R2_1H_state_model',
              dict(kind='ml1h', band_lo=0.80, band_hi=0.95, state_edge_min=th))
    add_price(f'R2_1H_SPR_80_95_tight_cover_edge>={th:.2f}', 'R2_1H_state_model',
              dict(kind='spread1h', band_lo=0.80, band_hi=0.95, width_max=0.05, cover_edge_min=th))
for th in [0.95, 0.97]:
    add_price(f'R2_1H_ML_80_95_state_prob>={th:.2f}', 'R2_1H_state_model',
              dict(kind='ml1h', band_lo=0.80, band_hi=0.95, state_prob_min=th))
    add_price(f'R2_1H_SPR_80_95_tight_cover>={th:.2f}', 'R2_1H_state_model',
              dict(kind='spread1h', band_lo=0.80, band_hi=0.95, width_max=0.05, cover_prob_min=th))
for f in ['noshrank', 'wire', 'tr120clean', 'age120']:
    add_price(f'R2_1H_ML_80_95_tight_{f}', 'R2_1H_traj',
              dict(kind='ml1h', band_lo=0.80, band_hi=0.95, width_max=0.05, filters=[f]))
    add_price(f'R2_1H_SPR_80_95_tight_{f}', 'R2_1H_traj',
              dict(kind='spread1h', band_lo=0.80, band_hi=0.95, width_max=0.05, filters=[f]))
for tag, kw in [('fresh<=60', dict(state_age_max=60)), ('stale>120', dict(state_age_gt=120))]:
    add_price(f'R2_1H_ML_80_95_{tag}', 'R2_1H_fresh', dict(kind='ml1h', band_lo=0.80, band_hi=0.95, **kw))
    add_price(f'R2_1H_SPR_80_95_tight_{tag}', 'R2_1H_fresh',
              dict(kind='spread1h', band_lo=0.80, band_hi=0.95, width_max=0.05, **kw))
add_price('R2_1H_ML_80_95_w<=0.04', 'R2_1H_width', dict(kind='ml1h', band_lo=0.80, band_hi=0.95, width_max=0.04))
add_price('R2_1H_SPR_80_95_w<=0.04', 'R2_1H_width', dict(kind='spread1h', band_lo=0.80, band_hi=0.95, width_max=0.04))
add_price('R2_1H_DEDUP_highest_ML_80_95', 'R2_1H_dedupe',
          dict(kind='ml1h', band_lo=0.80, band_hi=0.95, dedupe='highest'))
add_price('R2_1H_DEDUP_lowest_ML_80_95', 'R2_1H_dedupe',
          dict(kind='ml1h', band_lo=0.80, band_hi=0.95, dedupe='lowest'))
for lo, hi, tag in [(0.80, 0.85, '80_85'), (0.85, 0.90, '85_90'), (0.90, 0.95, '90_95')]:
    kw = dict(kind='ml1h', band_lo=lo, band_hi=(hi if tag == '90_95' else None),
              band_hi_open=(None if tag == '90_95' else hi))
    add_price(f'R2_1H_ML_{tag}', 'R2_1H_band', kw)
    kw2 = dict(kind='spread1h', band_lo=lo, band_hi=(hi if tag == '90_95' else None),
               band_hi_open=(None if tag == '90_95' else hi))
    add_price(f'R2_1H_SPR_{tag}', 'R2_1H_band', kw2)
add_price('R2_1H_ML_80_95_rule_P1_m>=15_remhalf<=600', 'R2_1H_rule_price',
          dict(kind='ml1h', band_lo=0.80, band_hi=0.95,
               state_spec=dict(period_group='P1', margin_min=15, sec_max=600)))
add_price('R2_1H_ML_80_95_rule_P1_m>=10_remhalf<=300', 'R2_1H_rule_price',
          dict(kind='ml1h', band_lo=0.80, band_hi=0.95,
               state_spec=dict(period_group='P1', margin_min=10, sec_max=300)))

# --- P11: full-game finer bands ---
for lo, hi, tag in [(0.80, 0.85, '80_85'), (0.85, 0.90, '85_90'), (0.90, 0.95, '90_95')]:
    add_price(f'R2_ML_{tag}', 'R2_FG_band',
              dict(kind='ml', band_lo=lo, band_hi=(hi if tag == '90_95' else None),
                   band_hi_open=(None if tag == '90_95' else hi)))
    add_price(f'R2_SPR_{tag}', 'R2_FG_band',
              dict(kind='spread', band_lo=lo, band_hi=(hi if tag == '90_95' else None),
                   band_hi_open=(None if tag == '90_95' else hi)))
    add_price(f'R2_SPR_tight_{tag}', 'R2_FG_band',
              dict(kind='spread', band_lo=lo, band_hi=(hi if tag == '90_95' else None),
                   band_hi_open=(None if tag == '90_95' else hi), width_max=0.05))

# --- P12: quote microstructure / new trajectory gates on full-game 80-95 ---
add_price('R2_ML_80_95_yb>=0.85', 'R2_micro', dict(kind='ml', band_lo=0.80, band_hi=0.95, yb_min=0.85))
add_price('R2_SPR_80_95_tight_yb>=0.85', 'R2_micro',
          dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05, yb_min=0.85))
add_price('R2_ML_80_95_w<=0.03', 'R2_micro', dict(kind='ml', band_lo=0.80, band_hi=0.95, width_max=0.03))
add_price('R2_SPR_80_95_tight_w<=0.03', 'R2_micro',
          dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.03))
add_price('R2_ML_80_95_mid>=0.90', 'R2_micro', dict(kind='ml', band_lo=0.80, band_hi=0.95, mid_min=0.90))
add_price('R2_SPR_80_95_tight_mid>=0.88', 'R2_micro',
          dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05, mid_min=0.88))
add_price('R2_ML_80_95_halfspread<=0.02', 'R2_micro',
          dict(kind='ml', band_lo=0.80, band_hi=0.95, halfspread_max=0.02))
add_price('R2_SPR_80_95_tight_halfspread<=0.02', 'R2_micro',
          dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05, halfspread_max=0.02))
add_price('R2_ML_80_95_zero_width', 'R2_micro', dict(kind='ml', band_lo=0.80, band_hi=0.95, zero_width=True))
add_price('R2_SPR_80_95_tight_zero_width', 'R2_micro',
          dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05, zero_width=True))
for f in ['htlead', 'p2wire', 'dm300ge0', 'trailDry300']:
    add_price(f'R2_ML_80_95_{f}', 'R2_FG_traj',
              dict(kind='ml', band_lo=0.80, band_hi=0.95, filters=[f]))
    add_price(f'R2_SPR_80_95_tight_{f}', 'R2_FG_traj',
              dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05, filters=[f]))
for f in ['home', 'away']:
    add_price(f'R2_ML_80_95_{f}', 'R2_FG_ctx', dict(kind='ml', band_lo=0.80, band_hi=0.95, filters=[f]))
    add_price(f'R2_SPR_80_95_tight_{f}', 'R2_FG_ctx',
              dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05, filters=[f]))
add_price('R2_ML_80_95_P2', 'R2_FG_ctx',
          dict(kind='ml', band_lo=0.80, band_hi=0.95, state_spec=dict(period_group='P2')))
add_price('R2_SPR_80_95_tight_P2', 'R2_FG_ctx',
          dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05,
               state_spec=dict(period_group='P2')))
# holdout-hint combinations (new combos forward test)
add_price('R2_SPR_80_95_tight_tr300clean_w(0.04,0.08]', 'R2_hint_combo',
          dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05,
               width_lo=0.04, width_hi=0.08, filters=['tr300clean']))
add_price('R2_SPR_80_95_tight_tr300clean_c[2,4)', 'R2_hint_combo',
          dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05,
               cushion_lo=2, cushion_hi=4, filters=['tr300clean']))
add_price('R2_SPR_80_95_tight_tr300clean_w0408_c24', 'R2_hint_combo',
          dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05,
               width_lo=0.04, width_hi=0.08, cushion_lo=2, cushion_hi=4, filters=['tr300clean']))
add_price('R2_SPR_80_95_w0408_tr300clean', 'R2_hint_combo',
          dict(kind='spread', band_lo=0.80, band_hi=0.95, width_lo=0.04, width_hi=0.08,
               filters=['tr300clean']))
add_price('R2_SPR_80_95_c24_tr300clean', 'R2_hint_combo',
          dict(kind='spread', band_lo=0.80, band_hi=0.95, cushion_lo=2, cushion_hi=4,
               filters=['tr300clean']))
add_price('R2_ML_80_95_rule_P2_m>=10_sec<=600_p2wire', 'R2_FG_rule_price',
          dict(kind='ml', band_lo=0.80, band_hi=0.95,
               state_spec=dict(period_group='P2', margin_min=10, sec_max=600, filters=['p2wire'])))
add_price('R2_ML_80_95_rule_P2_m>=5_sec<=300_htlead', 'R2_FG_rule_price',
          dict(kind='ml', band_lo=0.80, band_hi=0.95,
               state_spec=dict(period_group='P2', margin_min=5, sec_max=300, filters=['htlead'])))

pres = pd.DataFrame(price_ledger)
if p_collisions:
    print('PRICE COLLISIONS', p_collisions[:10], len(p_collisions))
print('\nnew price variants with n>0:', len(pres), 'collisions dropped', len(p_collisions))
if len(pres):
    rej, qv = bh(pres['p_game'].values, 0.10)
    pres['bh_q'] = qv
    pres['bh_pass'] = rej
    pres['bonf_pass'] = pres['p_game'].values <= (0.10 / len(pres))
    print('price BH passes:', int(pres['bh_pass'].sum()), 'Bonf passes:', int(pres['bonf_pass'].sum()))
    pd.set_option('display.width', 260)
    cols = ['label', 'family', 'n', 'games', 'hit', 'ask', 'edge_pp', 'roi_pre_pct',
            'roi_post_pct', 'p_game', 'p_date', 'fold_pass', 'fold_n', 'bh_q']
    print(pres.sort_values('p_game')[cols].head(25).to_string(index=False))
    pres.to_json(f'{HERE}/results/price_ledger_r2.json', orient='records')
    frozen_price = []
    for _, row in pres.iterrows():
        frozen_price.append(dict(
            label=row['label'], family=row['family'], kind=row['kind'], spec=row['spec'],
            discovery_n=int(row['n']), discovery_hit=float(row['hit']),
            discovery_ask=float(row['ask']), discovery_edge_pp=float(row['edge_pp']),
            discovery_roi_post_pct=float(row['roi_post_pct']),
            discovery_p_game=float(row['p_game']), discovery_bh_q=float(row['bh_q']),
            discovery_folds=f"{int(row['fold_pass'])}/{int(row['fold_n'])}"))
    json.dump(dict(created_for='GB200-021-R2 NCAAB E_live_state refill 2',
                   frozen_before_holdout_scoring=True,
                   discovery_dates='2026-12-09..2026-12-27',
                   variants=frozen_price),
              open(f'{HERE}/results/frozen_price_rules_r2.json', 'w'), indent=1)
    print('frozen price variants:', len(frozen_price))

print('\nDONE. state variants:', len(sres), 'price variants:', len(pres))
