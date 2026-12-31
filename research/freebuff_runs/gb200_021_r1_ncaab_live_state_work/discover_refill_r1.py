#!/usr/bin/env python3
"""GB200-021-R1 NCAAB E_live_state refill pass 1: discovery scan of NEW state
variants (trajectory/sustained/momentum/time-window/context/exact-margin) and
NEW live-price variants (state-implied fair value, cover model, freshness,
width, time, cushion, dedupe, trajectory-gated), plus freezing for holdout.
Discovery only (ET 2026-12-09..2026-12-27). No holdout outcomes are used.
"""
import json, os, sys
import numpy as np
import pandas as pd
from scipy.stats import binomtest
from common_r1 import (FOLDS, fold_of, bh, cluster_metrics, add_state_keys,
                       fit_prob_table, apply_prob_table, fit_cover_table,
                       apply_cover_table, apply_state_spec, apply_price_spec, prepare_quotes)

HERE = os.path.dirname(os.path.abspath(__file__))
os.makedirs(f'{HERE}/results', exist_ok=True)
PRIOR = f'/workspace/master-betting/research/freebuff_runs/GB200-021_ncaab_live_state_work/results'
prior_state_names = set(r['rule'] for r in json.load(open(f'{PRIOR}/state_rule_scan_discovery.json')))
prior_price_names = set(r['label'] for r in json.load(open(f'{PRIOR}/price_discovery_variants.json')))
print('prior state names', len(prior_state_names), 'prior price names', len(prior_price_names))

s, q = prepare_quotes(HERE)
s = s[s['period'] >= 1].copy()
disc = s[s['is_holdout'] == 0].copy().sort_values(['event_id', 'fetched_at']).reset_index(drop=True)
print('panel: discovery states', len(disc), 'events', disc['event_id'].nunique(),
      'holdout states', int((s['is_holdout'] == 1).sum()),
      'holdout events', s.loc[s['is_holdout'] == 1, 'event_id'].nunique())
print('holdout dates', sorted(s.loc[s['is_holdout'] == 1, 'et_date'].unique()))

FOLDS_MAP = {fn: (a, b) for fn, a, b in FOLDS}
for r in [disc]:
    r['fold'] = r['et_date'].map(fold_of)


# ================= STATE VARIANTS =================
state_ledger = []
specs_by_label = {}
collisions = []


def add_state(rule, family, spec):
    if rule in prior_state_names or rule in specs_by_label:
        collisions.append(rule)
        return
    sub = disc[apply_state_spec(disc, spec)]
    n = len(sub)
    if n == 0:
        return
    hits = int(sub['y'].sum())
    hit = hits / n
    first = sub.groupby('event_id', sort=False).head(1)
    gn = len(first); ghits = int(first['y'].sum()); ghit = ghits / gn
    dates = first['et_date'].nunique()
    fold_pass = 0; fold_n = 0; fold_detail = {}
    for fn, a, b in FOLDS:
        f = first[(first.et_date >= a) & (first.et_date <= b)]
        fold_detail[fn] = [len(f), None if len(f) == 0 else round(float(f['y'].mean()), 4)]
        if len(f) >= 5:
            fold_n += 1
            if f['y'].mean() >= 0.95:
                fold_pass += 1
    p95 = float(binomtest(ghits, gn, 0.95, alternative='greater').pvalue)
    p97 = float(binomtest(ghits, gn, 0.97, alternative='greater').pvalue)
    specs_by_label[rule] = spec
    state_ledger.append(dict(
        rule=rule, family=family, spec=spec, n=n, hits=hits, hit=round(hit, 6),
        games=gn, game_hits=ghits, game_hit=round(ghit, 6), dates=dates,
        fold_pass=fold_pass, fold_n=fold_n, fold_detail=fold_detail,
        p_vs_095=p95, p_vs_097=p97,
    ))


# core 45 cells (same base grid as prior, only used gated by NEW filters)
core = []
for M in [3, 5, 7, 10, 15]:
    for T in [60, 120, 300, 600]:
        core.append((f'P2|m>={M}|sec<={T}',
                     dict(period_group='P2', margin_min=M, sec_max=T)))
for M in [7, 10, 15]:
    for T in [300, 600, 1200]:
        core.append((f'P1|m>={M}|remhalf<={T}',
                     dict(period_group='P1', margin_min=M, sec_max=T)))
for M in [3, 5, 7, 10]:
    for T in [60, 120, 300, 600]:
        core.append((f'P2OT|m>={M}|sec<={T}',
                     dict(period_group='P2OT', margin_min=M, sec_max=T)))

SINGLE = ['noshrank', 'wire', 'tr120clean', 'tr300clean', 'age60', 'age120',
          'home', 'away', 'nolc']
for base_label, base_spec in core:
    for f in SINGLE:
        sp = dict(base_spec); sp['filters'] = [f]
        add_state(f'TRAJ|{base_label}|{f}', f'S_traj_{f}', sp)
COMBOS = [('noshrank', 'tr120clean'), ('noshrank', 'wire'),
          ('noshrank', 'age120'), ('tr120clean', 'age120'),
          ('wire', 'tr120clean'), ('noshrank', 'tr300clean')]
for base_label, base_spec in core:
    for c in COMBOS:
        sp = dict(base_spec); sp['filters'] = list(c)
        add_state(f'TRAJCOMBO|{base_label}|{"+".join(c)}', 'S_traj_combo', sp)

# sustained-margin cells
for pg, ptag in [('P2', 'P2'), ('P1', 'P1'), ('P2OT', 'P2OT')]:
    for M in [2, 3, 5, 7, 10]:
        for D in [60, 120, 300]:
            sp = dict(period_group=pg, margin_min=M, sust=dict(M=M, D=D))
            if pg == 'P2OT':
                sp['sec_max'] = 600
            add_state(f'SUS|{ptag}|m>={M}|sust>={D}', 'S_sustain', sp)

# new time-window cells
for M in [3, 5, 7, 10, 15]:
    for lo, hi in [(0, 60), (60, 120), (120, 180), (180, 300),
                   (300, 480), (480, 600), (600, 900)]:
        sp = dict(period_group='P2', margin_min=M, sec_lo=(None if lo == 0 else lo), sec_hi=hi)
        add_state(f'WIN|P2|m>={M}|sec({lo},{hi}]', 'S_time_window', sp)
for M in [7, 10, 15]:
    for lo, hi in [(0, 120), (120, 300), (300, 600), (600, 900)]:
        sp = dict(period_group='P1', margin_min=M, sec_lo=(None if lo == 0 else lo), sec_hi=hi)
        add_state(f'WIN|P1|m>={M}|remhalf({lo},{hi}]', 'S_time_window', sp)

# context cells
for M in [5, 10]:
    for name, kw in [('tot<=110', dict(total_max=110)), ('tot<=120', dict(total_max=120)),
                     ('tot>=130', dict(total_min=130)), ('tot>=140', dict(total_min=140))]:
        sp = dict(period_group='P2', margin_min=M, sec_max=1200, **kw)
        add_state(f'CTX|P2|m>={M}|{name}', 'S_context', sp)
    for hl, htag in [(1, 'home'), (0, 'away')]:
        sp = dict(period_group='P2', margin_min=M, sec_max=1200, home_leader=hl)
        add_state(f'CTX|P2|m>={M}|leader={htag}', 'S_context', sp)
for M in [5, 10]:
    sp = dict(period_group='P2', margin_min=M, sec_max=300, total_max=120)
    add_state(f'CTX|P2|m>={M}|sec<=300|tot<=120', 'S_context', sp)
    sp = dict(period_group='P2', margin_min=M, sec_max=300, total_min=130)
    add_state(f'CTX|P2|m>={M}|sec<=300|tot>=130', 'S_context', sp)
for name, kw in [('tot<=100', dict(total_max=100)), ('tot>=130', dict(total_min=130))]:
    sp = dict(period_group='P1', margin_min=7, sec_max=600, **kw)
    add_state(f'CTX|P1|m>=7|remhalf<=600|{name}', 'S_context', sp)

# exact-margin cells
for V in [3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 15, 20]:
    for T in [120, 300, 600]:
        sp = dict(period_group='P2', margin_eq=V, sec_max=T)
        add_state(f'EXACT|P2|m=={V}|sec<={T}', 'S_exact_margin', sp)
for V in [5, 7, 10, 15]:
    sp = dict(period_group='P1', margin_eq=V, sec_max=1200)
    add_state(f'EXACT|P1|m=={V}|remhalf<=1200', 'S_exact_margin', sp)

# negative controls (new small-margin cells)
add_state('NEG|P1|m>=2|remhalf<=1200', 'S_neg_control', dict(period_group='P1', margin_min=2, sec_max=1200))
add_state('NEG|P1|m>=2|remhalf<=600', 'S_neg_control', dict(period_group='P1', margin_min=2, sec_max=600))
add_state('NEG|P2|m>=1|sec<=1200', 'S_neg_control', dict(period_group='P2', margin_min=1, sec_max=1200))
add_state('NEG|P2|m>=1|sec<=600', 'S_neg_control', dict(period_group='P2', margin_min=1, sec_max=600))
add_state('NEG|P2|m>=2|sec<=1200', 'S_neg_control', dict(period_group='P2', margin_min=2, sec_max=1200))
add_state('NEG|P2OT|m>=1|sec<=600', 'S_neg_control', dict(period_group='P2OT', margin_min=1, sec_max=600))

sres = pd.DataFrame(state_ledger)
if collisions:
    print('COLLISIONS', collisions[:10], len(collisions))
print('\nstate variants with n>0:', len(sres), 'collisions dropped', len(collisions))
rej, qv = bh(sres['p_vs_095'].values, 0.10)
sres['bh_q'] = qv
sres['bh_pass'] = rej
sres['bonf_pass'] = sres['p_vs_095'].values <= (0.10 / len(sres))
elig = (sres['hit'] >= 0.97) & (sres['game_hit'] >= 0.97) & (sres['games'] >= 50) & \
       (sres['bh_q'] <= 0.10) & (sres['fold_pass'] >= sres['fold_n']) & (sres['fold_n'] >= 1)
print('state eligible >=97%, games>=50, BH, all folds:', int(elig.sum()),
      '| hit>=97%:', int((sres.hit >= 0.97).sum()),
      '| BH passes:', int(sres.bh_pass.sum()), '| Bonf passes:', int(sres.bonf_pass.sum()))
print(sres[elig].sort_values(['games', 'hit'], ascending=[False, False])
      [['rule', 'n', 'hit', 'games', 'game_hit', 'fold_pass', 'fold_n', 'bh_q']].head(15).to_string(index=False))

sres.to_json(f'{HERE}/results/state_refill_ledger.json', orient='records')

# ---- freeze representative state rules (discovery-only selection) ----
def rule_tag(sp):
    parts = list(sp.get('filters', []))
    if sp.get('sust'):
        parts.append(f"sust{sp['sust']['M']}_{sp['sust']['D']}")
    if sp.get('total_max') is not None:
        parts.append(f"totmax{sp['total_max']}")
    if sp.get('total_min') is not None:
        parts.append(f"totmin{sp['total_min']}")
    if sp.get('home_leader') is not None:
        parts.append('hl' + str(sp['home_leader']))
    if not parts:
        if sp.get('sec_lo') is not None:
            return 'window'
        if sp.get('margin_eq') is not None:
            return 'exact'
        return 'core'
    return '+'.join(parts)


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
        rule=row['rule'], family=row['family'], spec=sp,
        discovery_n=int(row['n']), discovery_hit=float(row['hit']),
        discovery_games=int(row['games']), discovery_game_hit=float(row['game_hit']),
        discovery_folds=f"{int(row['fold_pass'])}/{int(row['fold_n'])}",
        discovery_bh_q=float(row['bh_q']), discovery_p95=float(row['p_vs_095']),
        neg_control=False))
# include all Bonferroni pass not already frozen
frozen_labels = set(r['rule'] for r in frozen_rules)
for _, row in sres[sres['bonf_pass']].iterrows():
    if row['rule'] not in frozen_labels and len(frozen_rules) < 44:
        frozen_rules.append(dict(
            rule=row['rule'], family=row['family'], spec=row['spec'],
            discovery_n=int(row['n']), discovery_hit=float(row['hit']),
            discovery_games=int(row['games']), discovery_game_hit=float(row['game_hit']),
            discovery_folds=f"{int(row['fold_pass'])}/{int(row['fold_n'])}",
            discovery_bh_q=float(row['bh_q']), discovery_p95=float(row['p_vs_095']),
            neg_control=False))
        frozen_labels.add(row['rule'])
# two negative controls explicitly frozen for holdout check
for neg_name in ['NEG|P1|m>=2|remhalf<=1200', 'NEG|P2|m>=1|sec<=600']:
    row = sres[sres['rule'] == neg_name]
    if len(row):
        row = row.iloc[0]
        frozen_rules.append(dict(
            rule=row['rule'], family=row['family'], spec=row['spec'],
            discovery_n=int(row['n']), discovery_hit=float(row['hit']),
            discovery_games=int(row['games']), discovery_game_hit=float(row['game_hit']),
            discovery_folds=f"{int(row['fold_pass'])}/{int(row['fold_n'])}",
            discovery_bh_q=float(row['bh_q']), discovery_p95=float(row['p_vs_095']),
            neg_control=True))
print('\nfrozen state rules:', len(frozen_rules))
for r in frozen_rules[:20]:
    print(f"  {r['rule']:60s} n={r['discovery_n']:5d} hit={r['discovery_hit']:.4f} g={r['discovery_games']:3d} folds={r['discovery_folds']} q={r['discovery_bh_q']:.2g}")
json.dump(dict(created_for='GB200-021-R1 NCAAB E_live_state refill 1',
               frozen_before_holdout_scoring=True,
               discovery_dates='2026-12-09..2026-12-27',
               criterion='hit>=0.97, game_hit>=0.97, games>=50, BH q<=0.10, all folds with >=5 games pass; representative per feature tag (max 3) + Bonferroni passes + 2 negative controls',
               rules=frozen_rules),
          open(f'{HERE}/results/frozen_state_rules_refill.json', 'w'), indent=1)

# ================= PRICE VARIANTS =================
disc_q = q[q['is_holdout'] == 0].copy()
print('\ndiscovery matched quote rows:', len(disc_q),
      'events', disc_q['event_id'].nunique())

# out-of-fold state win-prob model (fit on discovery states, predict held-out fold)
s_disc = disc.copy()
s_disc = add_state_keys(s_disc)
state_prob_map = {}
for fn, a, b in FOLDS:
    test = s_disc[(s_disc.et_date >= a) & (s_disc.et_date <= b)]
    train = s_disc[(s_disc.et_date < a) | (s_disc.et_date > b)]
    if len(test) == 0:
        continue
    tab, p0 = fit_prob_table(train, k=10.0)
    probs = apply_prob_table(test, tab, p0)
    for ev, ft, pr in zip(test['event_id'].values, test['fetched_at'].values, probs):
        state_prob_map[(ev, ft)] = float(pr)
state_prob_map_univ = state_prob_map
# full discovery-frozen table for holdout scoring
tab_full, p0_full = fit_prob_table(s_disc, k=10.0)
json.dump(dict(created_for='GB200-021-R1', kind='state_win_prob',
               shrinkage_k=10.0, p0=float(p0_full), n_states=int(len(s_disc)),
               table=tab_full),
          open(f'{HERE}/results/state_model_full.json', 'w'))

disc_q['state_prob'] = [state_prob_map_univ.get((ev, sf), np.nan)
                        for ev, sf in zip(disc_q['event_id'].values, disc_q['state_fetched_at'].values)]
print('state_prob coverage on discovery quotes:', float(disc_q['state_prob'].notna().mean()))

# out-of-fold spread cover model (fit on discovery leader SPREAD rows)
disc_q['cover_prob'] = np.nan
spr_disc_all = disc_q[(disc_q['series'] == 'KXNCAAMBSPREAD') & disc_q['lead_match'] & disc_q['two_sided']].copy()
spr_disc_all['cover_hit'] = (spr_disc_all['final_margin_leader'] > spr_disc_all['floor_strike']).astype(float)
# build fold-aware keys using common helper logic via fit_cover_table on frames
def add_cover_keys(d):
    p = d['period'].astype(int)
    d = d.copy()
    d['pgrp'] = np.where(p == 1, 'P1', np.where(p == 2, 'P2', 'OT'))
    from common_r1 import cushion_bucket, time_bucket
    d['c_bucket'] = d['cushion'].map(cushion_bucket)
    d['t_bucket'] = d['state_sec'].map(lambda x: time_bucket(x, 2))
    d['ckey'] = d['pgrp'] + '|' + d['c_bucket'] + '|' + d['t_bucket']
    return d
spr_disc_all = add_cover_keys(spr_disc_all)
spr_disc_all['fold'] = spr_disc_all['et_date'].map(fold_of)
for fn, a, b in FOLDS:
    tr = spr_disc_all[spr_disc_all['fold'] != fn]
    te_idx = spr_disc_all.index[spr_disc_all['fold'] == fn]
    if len(te_idx) == 0:
        continue
    p0 = float(tr['cover_hit'].mean())
    g = tr.groupby('ckey')['cover_hit'].agg(['sum', 'count'])
    tab = {k: (float(r['sum']) + 10.0 * p0) / (float(r['count']) + 10.0) for k, r in g.iterrows()}
    te = spr_disc_all.loc[te_idx]
    probs = [tab.get(k, p0) for k in te['ckey'].values]
    disc_q.loc[te_idx, 'cover_prob'] = probs
# full cover table
cov_full_p0 = float(spr_disc_all['cover_hit'].mean())
g = spr_disc_all.groupby('ckey')['cover_hit'].agg(['sum', 'count'])
cover_tab_full = {k: (float(r['sum']) + 10.0 * cov_full_p0) / (float(r['count']) + 10.0)
                  for k, r in g.iterrows()}
json.dump(dict(created_for='GB200-021-R1', kind='spread_cover_prob',
               shrinkage_k=10.0, p0=cov_full_p0, n_rows=int(len(spr_disc_all)),
               table=cover_tab_full),
          open(f'{HERE}/results/cover_model_full.json', 'w'))
print('cover_prob coverage on discovery SPR rows:',
      float(disc_q.loc[spr_disc_all.index, 'cover_prob'].notna().mean()))

q_leader = disc_q[disc_q['lead_match'] & disc_q['two_sided']].copy()
ml = q_leader[q_leader['series'] == 'KXNCAAMBGAME']
spr = q_leader[q_leader['series'] == 'KXNCAAMBSPREAD']
print('discovery leader two-sided: ML', len(ml), 'SPR', len(spr))

price_ledger = []
price_specs = {}
p_collisions = []


def add_price(label, family, spec):
    if label in prior_price_names or label in price_specs:
        p_collisions.append(label)
        return
    price_specs[label] = spec
    sub = apply_price_spec(q_leader, spec)
    m = cluster_metrics(sub, label, family, spec.get('kind', 'spread'))
    if m is not None:
        m['spec'] = spec
        price_ledger.append(m)


# --- P1: state-implied fair value vs live ML ask (80-95 band) ---
for th in [0.0, 0.01, 0.02, 0.03, 0.05]:
    add_price(f'ML_state_80_95_edge>={th:.2f}', 'P1_state_model_ML',
              dict(kind='ml', band_lo=0.80, band_hi=0.95, state_edge_min=th))
add_price('ML_state_80_95_prob>=0.97', 'P1_state_model_ML',
          dict(kind='ml', band_lo=0.80, band_hi=0.95, state_prob_min=0.97))
add_price('ML_state_80_95_prob>=0.95', 'P1_state_model_ML',
          dict(kind='ml', band_lo=0.80, band_hi=0.95, state_prob_min=0.95))
add_price('ML_state_80_95_edge>=0.02_tight<=0.05', 'P1_state_model_ML',
          dict(kind='ml', band_lo=0.80, band_hi=0.95, state_edge_min=0.02, width_max=0.05))
add_price('ML_state_80_95_edge>=0.03_fresh<=60', 'P1_state_model_ML',
          dict(kind='ml', band_lo=0.80, band_hi=0.95, state_edge_min=0.03, state_age_max=60))

# --- P1b: cover-prob model vs live SPR ask (80-95 band) ---
for th in [0.0, 0.01, 0.02, 0.03, 0.05]:
    add_price(f'SPR_state_80_95_tight_edge>={th:.2f}', 'P1_state_model_SPR',
              dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05, cover_edge_min=th))
for th in [0.02, 0.05]:
    add_price(f'SPR_state_80_95_all_edge>={th:.2f}', 'P1_state_model_SPR',
              dict(kind='spread', band_lo=0.80, band_hi=0.95, cover_edge_min=th))
add_price('SPR_state_80_95_tight_cover>=0.97', 'P1_state_model_SPR',
          dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05, cover_prob_min=0.97))
add_price('SPR_state_80_95_all_cover>=0.97', 'P1_state_model_SPR',
          dict(kind='spread', band_lo=0.80, band_hi=0.95, cover_prob_min=0.97))

# --- P2: trajectory-gated price (80-95) ---
for f in ['noshrank', 'wire', 'tr120clean', 'tr300clean', 'age120', 'home', 'away', 'nolc']:
    add_price(f'ML_80_95_tight<=0.05_{f}', 'P2_traj_price',
              dict(kind='ml', band_lo=0.80, band_hi=0.95, width_max=0.05, filters=[f]))
for f in ['noshrank', 'wire', 'tr120clean', 'tr300clean', 'age120']:
    add_price(f'SPR_80_95_tight_{f}', 'P2_traj_price',
              dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05, filters=[f]))
add_price('ML_80_95_tight_noshrank+tr120clean', 'P2_traj_price',
          dict(kind='ml', band_lo=0.80, band_hi=0.95, width_max=0.05, filters=['noshrank', 'tr120clean']))
add_price('ML_80_95_tight_wire+tr120clean', 'P2_traj_price',
          dict(kind='ml', band_lo=0.80, band_hi=0.95, width_max=0.05, filters=['wire', 'tr120clean']))
add_price('ML_80_95_tight_age120_fresh<=60', 'P2_traj_price',
          dict(kind='ml', band_lo=0.80, band_hi=0.95, width_max=0.05, filters=['age120'], state_age_max=60))

# --- P3: new state-rule cells vs live leader ML ask<=0.95 ---
new_rules = {
    'P2_m>=5_sec<=300_noshrank': dict(period_group='P2', margin_min=5, sec_max=300, filters=['noshrank']),
    'P2_m>=10_sec<=600_wire': dict(period_group='P2', margin_min=10, sec_max=600, filters=['wire']),
    'P2_m>=3_sec<=120_tr120clean': dict(period_group='P2', margin_min=3, sec_max=120, filters=['tr120clean']),
    'P1_m>=15_remhalf<=1200_noshrank': dict(period_group='P1', margin_min=15, sec_max=1200, filters=['noshrank']),
    'P2_m>=7_sec<=420_tr300clean': dict(period_group='P2', margin_min=7, sec_max=420, filters=['tr300clean']),
    'P2_m>=20_sec<=1200_noshrank': dict(period_group='P2', margin_min=20, sec_max=1200, filters=['noshrank']),
}
for nm, sp in new_rules.items():
    add_price(f'NEWRULE|{nm}|ML_ask<=0.95', 'P3_newrule_price',
              dict(kind='ml', band_lo=0.0, band_hi=0.95, state_spec=sp))

# --- P4: freshness / staleness ---
for tag, kw in [('fresh<=30', dict(state_age_max=30)), ('fresh<=60', dict(state_age_max=60)),
                ('fresh<=120', dict(state_age_max=120)), ('stale>120', dict(state_age_gt=120))]:
    add_price(f'ML_80_95_{tag}', 'P4_freshness', dict(kind='ml', band_lo=0.80, band_hi=0.95, **kw))
for tag, kw in [('fresh<=60', dict(state_age_max=60)), ('stale>60', dict(state_age_gt=60)),
                ('stale>120', dict(state_age_gt=120))]:
    add_price(f'ML_80_95_tight_{tag}', 'P4_freshness',
              dict(kind='ml', band_lo=0.80, band_hi=0.95, width_max=0.05, **kw))
    add_price(f'SPR_80_95_tight_{tag}', 'P4_freshness',
              dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05, **kw))

# --- P5: quote width fine bands ---
for tag, kw in [('w<=0.02', dict(width_max=0.02)), ('w(0.02,0.04]', dict(width_lo=0.02, width_hi=0.04)),
                ('w(0.04,0.08]', dict(width_lo=0.04, width_hi=0.08)), ('w>0.08', dict(width_lo=0.08))]:
    add_price(f'ML_80_95_{tag}', 'P5_width', dict(kind='ml', band_lo=0.80, band_hi=0.95, **kw))
    add_price(f'SPR_80_95_{tag}', 'P5_width', dict(kind='spread', band_lo=0.80, band_hi=0.95, **kw))

# --- P6: new time caps / windows ---
for T in [60, 90, 180, 240, 480]:
    add_price(f'ML_80_95_tight_sec<={T}', 'P6_time',
              dict(kind='ml', band_lo=0.80, band_hi=0.95, width_max=0.05,
                   state_spec=dict(sec_max=T)))
add_price('ML_80_95_tight_sec(120,300]', 'P6_time',
          dict(kind='ml', band_lo=0.80, band_hi=0.95, width_max=0.05,
               state_spec=dict(sec_lo=120, sec_hi=300)))
for T in [60, 90, 180, 240]:
    add_price(f'SPR_80_95_tight_sec<={T}', 'P6_time',
              dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05,
                   state_spec=dict(sec_max=T)))

# --- P7: cushion cells ---
for tag, kw in [('c<0', dict(cushion_hi=0)), ('c[0,2)', dict(cushion_lo=0, cushion_hi=2)),
                ('c[2,4)', dict(cushion_lo=2, cushion_hi=4)), ('c[4,6)', dict(cushion_lo=4, cushion_hi=6)),
                ('c[6,8)', dict(cushion_lo=6, cushion_hi=8)), ('c>=8', dict(cushion_min=8))]:
    add_price(f'SPR_80_95_tight_{tag}', 'P7_cushion',
              dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05, **kw))
for C in [1, 3, 5, 7, 10]:
    add_price(f'SPR_80_95_all_cushion>={C}', 'P7_cushion',
              dict(kind='spread', band_lo=0.80, band_hi=0.95, cushion_min=C))

# --- P8: one-rung-per-state dedupe ---
add_price('DEDUP_highest_ML_80_95', 'P8_dedupe',
          dict(kind='ml', band_lo=0.80, band_hi=0.95, dedupe='highest'))
add_price('DEDUP_lowest_ML_80_95', 'P8_dedupe',
          dict(kind='ml', band_lo=0.80, band_hi=0.95, dedupe='lowest'))
add_price('DEDUP_highest_SPR_80_95_tight', 'P8_dedupe',
          dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05, dedupe='highest'))
add_price('DEDUP_lowest_SPR_80_95_tight', 'P8_dedupe',
          dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05, dedupe='lowest'))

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
    print(pres.sort_values('p_game')[cols].head(20).to_string(index=False))
    pres.to_json(f'{HERE}/results/price_refill_ledger.json', orient='records')
    # freeze all n>0 price variants (single holdout look, like prior)
    frozen_price = []
    for _, row in pres.iterrows():
        frozen_price.append(dict(
            label=row['label'], family=row['family'], kind=row['kind'], spec=row['spec'],
            discovery_n=int(row['n']), discovery_hit=float(row['hit']),
            discovery_ask=float(row['ask']), discovery_edge_pp=float(row['edge_pp']),
            discovery_roi_post_pct=float(row['roi_post_pct']),
            discovery_p_game=float(row['p_game']), discovery_bh_q=float(row['bh_q']),
            discovery_folds=f"{int(row['fold_pass'])}/{int(row['fold_n'])}"))
    json.dump(dict(created_for='GB200-021-R1 NCAAB E_live_state refill 1',
                   frozen_before_holdout_scoring=True,
                   discovery_dates='2026-12-09..2026-12-27',
                   variants=frozen_price),
              open(f'{HERE}/results/frozen_price_rules_refill.json', 'w'), indent=1)
    print('frozen price variants:', len(frozen_price))

print('\nDONE. state variants:', len(sres), 'price variants:', len(pres))
