#!/usr/bin/env python3
"""GB200-021-R3 NCAAB E_live_state refill pass 3: discovery scan of NEW
variants: pregame-market context, pace, momentum/lead-quality, OT-only family,
logistic state win-prob / spread-cover models, and new live-price variants.
Discovery only (ET 2026-12-09..2026-12-27). No holdout outcomes used.
"""
import json, os
import numpy as np
import pandas as pd
from scipy.stats import binomtest
from common_r3 import (FOLDS, fold_of, bh, cluster_metrics, apply_state_spec,
                       apply_price_spec, prepare_quotes_r3)
from model_r3 import fit_logit, predict_logit, oof_state_probs, oof_quote_probs

HERE = os.path.dirname(os.path.abspath(__file__))
os.makedirs(f'{HERE}/results', exist_ok=True)
R1 = f'/workspace/master-betting/research/freebuff_runs/gb200_021_r1_ncaab_live_state_work/results'
R2 = f'/workspace/master-betting/research/freebuff_runs/gb200_021_r2_ncaab_live_state_work/results'
PRIOR = f'/workspace/master-betting/research/freebuff_runs/GB200-021_ncaab_live_state_work/results'
prior_state = set(r['rule'] for r in json.load(open(f'{PRIOR}/state_rule_scan_discovery.json')))
prior_state |= set(r['rule'] for r in json.load(open(f'{R1}/state_refill_ledger.json')))
prior_state |= set(r['rule'] for r in json.load(open(f'{R2}/state_ledger_r2.json')))
prior_price = set(r['label'] for r in json.load(open(f'{PRIOR}/price_discovery_variants.json')))
prior_price |= set(r['label'] for r in json.load(open(f'{R1}/price_refill_ledger.json')))
prior_price |= set(r['label'] for r in json.load(open(f'{R2}/price_ledger_r2.json')))
print('prior state names', len(prior_state), 'prior price names', len(prior_price))

s, q = prepare_quotes_r3(HERE)
disc = s[(s['is_holdout'] == 0) & (s['y'] >= 0)].copy()
disc = disc.sort_values(['event_id', 'fetched_at']).reset_index(drop=True)
hold = s[(s['is_holdout'] == 1) & (s['y'] >= 0)].copy()
disc_p1 = disc[(disc['period'] == 1) & (disc['y_1h'] >= 0)].copy()
hold_p1 = hold[(hold['period'] == 1) & (hold['y_1h'] >= 0)].copy()
print('discovery states', len(disc), 'events', disc['event_id'].nunique(),
      '| holdout states', len(hold), 'events', hold['event_id'].nunique())
print('discovery P1 states with 1H outcome', len(disc_p1), 'events', disc_p1['event_id'].nunique(),
      '| holdout P1', len(hold_p1), 'events', hold_p1['event_id'].nunique())
print('pregame coverage discovery events:',
      int(disc.groupby('event_id')['preg_home_prob'].first().notna().sum()), '/',
      disc['event_id'].nunique())

# ================= STATE VARIANTS =================
state_ledger = []
specs_by_label = {}
collisions = []


def add_state(rule, family, spec, outcome='fg'):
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


# ---- A. pregame-market context (full game) ----
for M in [3, 5, 7, 10, 15]:
    for T in [120, 300, 600]:
        for f in ['fav', 'dog']:
            add_state(f'R3|PREG|P2|m>={M}|sec<={T}|{f}', 'R3_preg_core',
                      dict(period_group='P2', margin_min=M, sec_max=T, filters=[f]))
for M in [3, 5, 7, 10]:
    for T in [300, 600]:
        for f in ['fav', 'dog']:
            for extra in ['wire', 'noshrank', 'age180']:
                add_state(f'R3|PREGC|P2|m>={M}|sec<={T}|{f}+{extra}', 'R3_preg_combo',
                          dict(period_group='P2', margin_min=M, sec_max=T,
                               filters=[f, extra]))
for M in [5, 7, 10]:
    for T in [300, 600]:
        for f in ['pregclose', 'pregbigfav', 'abovepreg']:
            add_state(f'R3|PREGX|P2|m>={M}|sec<={T}|{f}', 'R3_preg_context',
                      dict(period_group='P2', margin_min=M, sec_max=T, filters=[f]))
        for f in ['fav', 'dog']:
            add_state(f'R3|PREGX|P2|m>={M}|sec<={T}|{f}+abovepreg', 'R3_preg_context',
                      dict(period_group='P2', margin_min=M, sec_max=T,
                           filters=[f, 'abovepreg']))

# ---- B. pace / projected total vs pregame total ----
for M in [3, 5, 7, 10]:
    for T in [300, 600]:
        for f in ['pace_slow', 'pace_fast']:
            add_state(f'R3|PACE|P2|m>={M}|sec<={T}|{f}', 'R3_pace',
                      dict(period_group='P2', margin_min=M, sec_max=T, filters=[f]))
        for f in [('pace_slow', 'wire'), ('pace_slow', 'noshrank'), ('pace_fast', 'wire')]:
            add_state(f"R3|PACEC|P2|m>={M}|sec<={T}|{'+'.join(f)}", 'R3_pace_combo',
                      dict(period_group='P2', margin_min=M, sec_max=T, filters=list(f)))

# ---- C. momentum / lead-quality features ----
for M in [3, 5, 7, 10]:
    for T in [120, 300, 600]:
        for f in ['trailpts300le2', 'trailpts300le4', 'maxdefle3', 'leadsharege70']:
            add_state(f'R3|MOM|P2|m>={M}|sec<={T}|{f}', f'R3_mom_{f}',
                      dict(period_group='P2', margin_min=M, sec_max=T, filters=[f]))
for M in [5, 7, 10]:
    for T in [300, 600]:
        for f in [('maxdefle3', 'wire'), ('leadsharege80', 'noshrank'),
                  ('trailpts300le2', 'wire')]:
            add_state(f"R3|MOMC|P2|m>={M}|sec<={T}|{'+'.join(f)}", 'R3_mom_combo',
                      dict(period_group='P2', margin_min=M, sec_max=T, filters=list(f)))

# ---- D. first-half (1H winner) with pregame / momentum context ----
for M in [5, 7, 10]:
    for T in [120, 300, 600]:
        for f in ['fav', 'dog']:
            add_state(f'R3|1H|P1|m>={M}|remhalf<={T}|{f}', 'R3_1h_preg',
                      dict(period_group='P1', margin_min=M, sec_max=T, filters=[f]), '1h')
for M in [5, 7, 10]:
    for T in [300, 600]:
        for f in [('fav', 'wire'), ('dog', 'wire'), ('fav', 'noshrank'), ('fav', 'age120')]:
            add_state(f"R3|1HC|P1|m>={M}|remhalf<={T}|{'+'.join(f)}", 'R3_1h_combo',
                      dict(period_group='P1', margin_min=M, sec_max=T, filters=list(f)), '1h')
for M in [5, 7]:
    for T in [120, 300]:
        for f in ['leadsharege70', 'maxdefle3', 'trailpts120le0']:
            add_state(f'R3|1HM|P1|m>={M}|remhalf<={T}|{f}', f'R3_1hm_{f}',
                      dict(period_group='P1', margin_min=M, sec_max=T, filters=[f]), '1h')

# ---- E. OT-only family (period >= 3; distinct from prior P2OT which includes P2) ----
for M in [3, 5, 7, 10]:
    for T in [120, 180, 300]:
        add_state(f'R3|OT|P3|m>={M}|sec<={T}', 'R3_ot_core',
                  dict(period_group='OT', margin_min=M, sec_max=T))
for M in [3, 5, 7]:
    for T in [120, 300]:
        for f in ['wire', 'noshrank', 'age120', 'fav']:
            add_state(f'R3|OT|P3|m>={M}|sec<={T}|{f}', 'R3_ot_filter',
                      dict(period_group='OT', margin_min=M, sec_max=T, filters=[f]))

# ---- F. red-team threshold-neighbour variants ----
add_state('R3|RT|1H|P1|m>=4|remhalf<=120', 'R3_rt_neighbor',
          dict(period_group='P1', margin_min=4, sec_max=120), '1h')
add_state('R3|RT|1H|P1|m>=4|remhalf<=300', 'R3_rt_neighbor',
          dict(period_group='P1', margin_min=4, sec_max=300), '1h')
add_state('R3|RT|1H|P1|m>=4|remhalf<=600', 'R3_rt_neighbor',
          dict(period_group='P1', margin_min=4, sec_max=600), '1h')
add_state('R3|RT|P2|m>=4|sec<=120', 'R3_rt_neighbor',
          dict(period_group='P2', margin_min=4, sec_max=120))
add_state('R3|RT|P2|m>=4|sec<=300', 'R3_rt_neighbor',
          dict(period_group='P2', margin_min=4, sec_max=300))

# ---- G. negative controls ----
add_state('R3|NEG|P2|m>=2|sec<=600|fav', 'R3_neg_control',
          dict(period_group='P2', margin_min=2, sec_max=600, filters=['fav']))
add_state('R3|NEG|P2|m>=2|sec<=600|dog', 'R3_neg_control',
          dict(period_group='P2', margin_min=2, sec_max=600, filters=['dog']))
add_state('R3|NEGOT|P3|m>=1|sec<=300', 'R3_neg_control',
          dict(period_group='OT', margin_min=1, sec_max=300))
add_state('R3|NEGOT|P3|m>=2|sec<=120', 'R3_neg_control',
          dict(period_group='OT', margin_min=2, sec_max=120))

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
pd.set_option('display.width', 240)
print(sres[elig].sort_values(['games', 'hit'], ascending=[False, False])
      [['rule', 'n', 'hit', 'games', 'game_hit', 'fold_pass', 'fold_n', 'bh_q']].head(20).to_string(index=False))
print('\nOT family summary:')
for _, row in sres[sres['family'].str.startswith('R3_ot')].sort_values(['games', 'hit'], ascending=[False, False]).head(8).iterrows():
    print(f"  {row['rule']:40s} n={row['n']:5d} hit={row['hit']:.4f} games={row['games']:3d} ghit={row['game_hit']:.4f} bhq={row['bh_q']:.3g}")
sres.to_json(f'{HERE}/results/state_ledger_r3.json', orient='records')


def rule_tag(sp):
    parts = list(sp.get('filters', []))
    if sp.get('sust'):
        parts.append(f"sust{sp['sust']['M']}_{sp['sust']['D']}")
    if sp.get('lead_ratio_min') is not None:
        parts.append(f"ratio{sp['lead_ratio_min']}")
    return '+'.join(parts) if parts else 'core'


frozen_rules = []
seen_tags = {}
cand = sres[elig & ~sres['family'].str.contains('neg_control')].sort_values(['games', 'hit'], ascending=[False, False])
for _, row in cand.iterrows():
    sp = row['spec']
    tag = row['family'] + ':' + rule_tag(sp)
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
for _, row in sres[sres['bonf_pass'] & ~sres['family'].str.contains('neg_control')].iterrows():
    if row['rule'] not in frozen_labels and len(frozen_rules) < 55:
        frozen_rules.append(dict(
            rule=row['rule'], family=row['family'], outcome=row['outcome'], spec=row['spec'],
            discovery_n=int(row['n']), discovery_hit=float(row['hit']),
            discovery_games=int(row['games']), discovery_game_hit=float(row['game_hit']),
            discovery_folds=f"{int(row['fold_pass'])}/{int(row['fold_n'])}",
            discovery_bh_q=float(row['bh_q']), discovery_p95=float(row['p_vs_095']),
            neg_control=False))
        frozen_labels.add(row['rule'])
for _, row in sres[sres['family'].str.contains('neg_control')].iterrows():
    frozen_rules.append(dict(
        rule=row['rule'], family=row['family'], outcome=row['outcome'], spec=row['spec'],
        discovery_n=int(row['n']), discovery_hit=float(row['hit']),
        discovery_games=int(row['games']), discovery_game_hit=float(row['game_hit']),
        discovery_folds=f"{int(row['fold_pass'])}/{int(row['fold_n'])}",
        discovery_bh_q=float(row['bh_q']), discovery_p95=float(row['p_vs_095']),
        neg_control=True))
print('\nfrozen state rules:', len(frozen_rules),
      '| positive:', sum(1 for r in frozen_rules if not r['neg_control']))
for r in frozen_rules[:25]:
    print(f"  {r['rule']:58s} n={r['discovery_n']:5d} hit={r['discovery_hit']:.4f} "
          f"g={r['discovery_games']:3d} folds={r['discovery_folds']} q={r['discovery_bh_q']:.2g}")
json.dump(dict(created_for='GB200-021-R3 NCAAB E_live_state refill 3',
               frozen_before_holdout_scoring=True,
               discovery_dates='2026-12-09..2026-12-27',
               rules=frozen_rules),
          open(f'{HERE}/results/frozen_state_rules_r3.json', 'w'), indent=1)

# ================= LOGISTIC MODELS =================
print('\n--- logistic models ---')
fg_model = fit_logit(disc, 'fg_win', 'y')
h1_model = fit_logit(disc_p1, 'h1_win', 'y_1h')
fg_oof = oof_state_probs(disc, fold_of, 'fg_win', 'y')
h1_oof = oof_state_probs(disc_p1, fold_of, 'h1_win', 'y_1h')
# out-of-fold AUC-like sanity check
from sklearn.metrics import roc_auc_score, log_loss
print('FG win model AUC', round(float(roc_auc_score(disc['y'], fg_oof)), 4),
      'logloss', round(float(log_loss(disc['y'], np.clip(fg_oof, 1e-4, 1 - 1e-4))), 4),
      'coef n', len(fg_model['coef']))
print('1H win model AUC', round(float(roc_auc_score(disc_p1['y_1h'], h1_oof)), 4),
      'logloss', round(float(log_loss(disc_p1['y_1h'], np.clip(h1_oof, 1e-4, 1 - 1e-4))), 4))

fg_oof_map = {(e, f): float(v) for e, f, v in
              zip(disc['event_id'].values, disc['fetched_at'].values, fg_oof.values)}
h1_oof_map = {(e, f): float(v) for e, f, v in
              zip(disc_p1['event_id'].values, disc_p1['fetched_at'].values, h1_oof.values)}

# ================= PRICE VARIANTS =================
disc_q = q[q['is_holdout'] == 0].copy()
q_leader = disc_q[disc_q['lead_match'] & disc_q['two_sided']].copy()
print('\ndiscovery matched quote rows:', len(disc_q), 'events', disc_q['event_id'].nunique())
print('discovery leader two-sided: FG ML', int((q_leader.series == 'KXNCAAMBGAME').sum()),
      'FG SPR', int((q_leader.series == 'KXNCAAMBSPREAD').sum()),
      '1H ML', int((q_leader.series == 'KXNCAAMB1H').sum()),
      '1H SPR', int((q_leader.series == 'KXNCAAMB1HSPREAD').sum()))

# win_prob by series
q_leader['win_prob'] = np.nan
m_ml = q_leader['series'] == 'KXNCAAMBGAME'
q_leader.loc[m_ml, 'win_prob'] = [fg_oof_map.get((e, f), np.nan) for e, f in
                                  zip(q_leader.loc[m_ml, 'event_id'].values,
                                      q_leader.loc[m_ml, 'state_fetched_at'].values)]
m_1ml = q_leader['series'] == 'KXNCAAMB1H'
q_leader.loc[m_1ml, 'win_prob'] = [h1_oof_map.get((e, f), np.nan) for e, f in
                                   zip(q_leader.loc[m_1ml, 'event_id'].values,
                                       q_leader.loc[m_1ml, 'state_fetched_at'].values)]

# cover models (quote-level, out-of-fold by fold)
q_leader['cover_prob'] = np.nan
spr = q_leader[(q_leader['series'] == 'KXNCAAMBSPREAD') & q_leader['floor_strike'].notna()].copy()
spr['cover_hit'] = (spr['final_margin_leader'] > spr['floor_strike']).astype(float)
if len(spr):
    fg_cover_model = fit_logit(spr, 'fg_cover', 'cover_hit')
    q_leader.loc[spr.index, 'cover_prob'] = oof_quote_probs(spr, fold_of, 'fg_cover', 'cover_hit')
    print('FG cover model n', fg_cover_model['n'], 'base', round(fg_cover_model['base_rate'], 4),
          'AUC', round(float(roc_auc_score(spr['cover_hit'], q_leader.loc[spr.index, 'cover_prob'])), 4))
else:
    fg_cover_model = None
spr1 = q_leader[(q_leader['series'] == 'KXNCAAMB1HSPREAD') & q_leader['floor_strike'].notna() &
                (q_leader['y_1h'] >= 0)].copy()
spr1['cover_hit'] = (spr1['fml_1h'] > spr1['floor_strike']).astype(float)
if len(spr1):
    h1_cover_model = fit_logit(spr1, 'h1_cover', 'cover_hit')
    q_leader.loc[spr1.index, 'cover_prob'] = oof_quote_probs(spr1, fold_of, 'h1_cover', 'cover_hit')
    print('1H cover model n', h1_cover_model['n'], 'base', round(h1_cover_model['base_rate'], 4),
          'AUC', round(float(roc_auc_score(spr1['cover_hit'], q_leader.loc[spr1.index, 'cover_prob'])), 4))
else:
    h1_cover_model = None
json.dump(dict(created_for='GB200-021-R3', fg_win=fg_model, h1_win=h1_model,
               fg_cover=fg_cover_model, h1_cover=h1_cover_model),
          open(f'{HERE}/results/models_r3.json', 'w'), indent=1)

spread_mask = q_leader['series'].isin(['KXNCAAMBSPREAD', 'KXNCAAMB1HSPREAD'])
q_leader['model_prob'] = np.where(spread_mask, q_leader['cover_prob'], q_leader['win_prob'])

price_ledger = []
price_specs = {}
p_collisions = []


def add_price(label, family, spec):
    if label in prior_price or label in price_specs:
        p_collisions.append(label)
        return
    price_specs[label] = spec
    kind = spec.get('kind', 'spread')
    sub = apply_price_spec(q_leader, spec)
    if kind in ('ml1h', 'spread1h'):
        sub = sub[sub['y_1h'] >= 0]
    if kind in ('spread', 'spread1h'):
        sub = sub[sub['floor_strike'].notna()]
    m = cluster_metrics(sub, label, family, kind)
    if m is not None:
        m['spec'] = spec
        price_ledger.append(m)


# --- P20: pregame-context splits on live 80-95 (full game) ---
for f in ['fav', 'dog', 'pregclose', 'pregbigfav', 'pace_slow', 'pace_fast',
          'trailpts300le2', 'trailpts300le4', 'maxdefle3', 'leadsharege70']:
    add_price(f'R3_ML_80_95_{f}', 'R3_ML_ctx',
              dict(kind='ml', band_lo=0.80, band_hi=0.95, filters=[f]))
    add_price(f'R3_SPR_80_95_tight_{f}', 'R3_SPR_ctx',
              dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05, filters=[f]))
for f in ['fav', 'dog']:
    add_price(f'R3_ML_80_95_wire_{f}', 'R3_ML_ctx',
              dict(kind='ml', band_lo=0.80, band_hi=0.95, filters=['wire', f]))
    add_price(f'R3_SPR_80_95_tight_wire_{f}', 'R3_SPR_ctx',
              dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05,
                   filters=['wire', f]))
    add_price(f'R3_SPR_80_95_tight_age180_{f}', 'R3_SPR_ctx',
              dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05,
                   filters=['age180', f]))
    add_price(f'R3_SPR_80_95_all_{f}', 'R3_SPR_ctx',
              dict(kind='spread', band_lo=0.80, band_hi=0.95, filters=[f]))
    add_price(f'R3_ML_80_95_wl0.04_{f}', 'R3_ML_ctx',
              dict(kind='ml', band_lo=0.80, band_hi=0.95, width_max=0.04, filters=[f]))
    add_price(f'R3_SPR_80_95_tight_wl0.04_{f}', 'R3_SPR_ctx',
              dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.04, filters=[f]))
add_price('R3_ML_80_95_fav_abovepreg', 'R3_ML_ctx',
          dict(kind='ml', band_lo=0.80, band_hi=0.95, filters=['fav', 'abovepreg']))
add_price('R3_SPR_80_95_tight_fav_abovepreg', 'R3_SPR_ctx',
          dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05,
               filters=['fav', 'abovepreg']))
for th in [0.0, -0.02]:
    tag = 'ask<=preg' if th == 0.0 else 'ask<preg-0.02'
    add_price(f'R3_ML_80_95_{tag}', 'R3_ML_ctx',
              dict(kind='ml', band_lo=0.80, band_hi=0.95, ask_minus_preg_max=th))
    add_price(f'R3_SPR_80_95_tight_{tag}', 'R3_SPR_ctx',
              dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05,
                   ask_minus_preg_max=th))

# --- P21: logistic model edge / prob filters ---
for th in [0.00, 0.02, 0.05]:
    add_price(f'R3_ML_80_95_lr_edge>={th:.2f}', 'R3_ML_lr',
              dict(kind='ml', band_lo=0.80, band_hi=0.95, model_edge_min=th))
    add_price(f'R3_SPR_80_95_tight_lr_edge>={th:.2f}', 'R3_SPR_lr',
              dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05,
                   model_edge_min=th))
add_price('R3_SPR_80_95_lr_edge>=0.03', 'R3_SPR_lr',
          dict(kind='spread', band_lo=0.80, band_hi=0.95, model_edge_min=0.03))
for th in [0.93, 0.95, 0.97]:
    add_price(f'R3_ML_80_95_lr_prob>={th:.2f}', 'R3_ML_lr',
              dict(kind='ml', band_lo=0.80, band_hi=0.95, model_prob_min=th))
for th in [0.90, 0.93, 0.95]:
    add_price(f'R3_SPR_80_95_tight_lr_prob>={th:.2f}', 'R3_SPR_lr',
              dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05,
                   model_prob_min=th))

# --- P22: new state-rule cells vs live 80-95 ---
add_price('R3_ML_80_95_rule_P2_m>=10_sec<=600_fav', 'R3_rule_price',
          dict(kind='ml', band_lo=0.80, band_hi=0.95,
               state_spec=dict(period_group='P2', margin_min=10, sec_max=600, filters=['fav'])))
add_price('R3_ML_80_95_rule_P2_m>=5_sec<=300_wire', 'R3_rule_price',
          dict(kind='ml', band_lo=0.80, band_hi=0.95,
               state_spec=dict(period_group='P2', margin_min=5, sec_max=300, filters=['wire'])))
add_price('R3_ML_80_95_rule_P2_m>=5_sec<=300_pace_slow', 'R3_rule_price',
          dict(kind='ml', band_lo=0.80, band_hi=0.95,
               state_spec=dict(period_group='P2', margin_min=5, sec_max=300, filters=['pace_slow'])))
add_price('R3_SPR_80_95_tight_rule_P2_m>=10_sec<=600', 'R3_rule_price',
          dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05,
               state_spec=dict(period_group='P2', margin_min=10, sec_max=600)))
add_price('R3_SPR_80_95_tight_rule_P2_m>=5_sec<=300_wire', 'R3_rule_price',
          dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05,
               state_spec=dict(period_group='P2', margin_min=5, sec_max=300, filters=['wire'])))
add_price('R3_SPR_80_95_tight_rule_P2_m>=5_sec<=300_pace_slow', 'R3_rule_price',
          dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05,
               state_spec=dict(period_group='P2', margin_min=5, sec_max=300, filters=['pace_slow'])))
add_price('R3_ML_80_95_rule_P2_m>=10_sec<=600_abovepreg', 'R3_rule_price',
          dict(kind='ml', band_lo=0.80, band_hi=0.95,
               state_spec=dict(period_group='P2', margin_min=10, sec_max=600, filters=['abovepreg'])))
add_price('R3_SPR_80_95_tight_rule_P2_m>=10_sec<=600_abovepreg', 'R3_rule_price',
          dict(kind='spread', band_lo=0.80, band_hi=0.95, width_max=0.05,
               state_spec=dict(period_group='P2', margin_min=10, sec_max=600, filters=['abovepreg'])))

# --- P23: 1H market variants with pregame / model context ---
for f in ['fav', 'dog', 'pregclose']:
    add_price(f'R3_1H_ML_80_95_{f}', 'R3_1H_ctx',
              dict(kind='ml1h', band_lo=0.80, band_hi=0.95, filters=[f]))
    add_price(f'R3_1H_SPR_80_95_tight_{f}', 'R3_1H_ctx',
              dict(kind='spread1h', band_lo=0.80, band_hi=0.95, width_max=0.05, filters=[f]))
for th in [0.02, 0.05]:
    add_price(f'R3_1H_ML_80_95_lr_edge>={th:.2f}', 'R3_1H_lr',
              dict(kind='ml1h', band_lo=0.80, band_hi=0.95, model_edge_min=th))
    add_price(f'R3_1H_SPR_80_95_tight_lr_edge>={th:.2f}', 'R3_1H_lr',
              dict(kind='spread1h', band_lo=0.80, band_hi=0.95, width_max=0.05,
                   model_edge_min=th))
add_price('R3_1H_ML_80_95_rule_P1_m>=7_remhalf<=300_wire', 'R3_1H_rule_price',
          dict(kind='ml1h', band_lo=0.80, band_hi=0.95,
               state_spec=dict(period_group='P1', margin_min=7, sec_max=300, filters=['wire'])))
add_price('R3_1H_SPR_80_95_tight_rule_P1_m>=7_remhalf<=300', 'R3_1H_rule_price',
          dict(kind='spread1h', band_lo=0.80, band_hi=0.95, width_max=0.05,
               state_spec=dict(period_group='P1', margin_min=7, sec_max=300)))
add_price('R3_1H_ML_80_95_ask<=preg', 'R3_1H_ctx',
          dict(kind='ml1h', band_lo=0.80, band_hi=0.95, ask_minus_preg_max=0.0))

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
    cols = ['label', 'family', 'n', 'games', 'hit', 'ask', 'edge_pp', 'roi_pre_pct',
            'roi_post_pct', 'p_game', 'p_date', 'fold_pass', 'fold_n', 'bh_q']
    print(pres.sort_values('p_game')[cols].head(25).to_string(index=False))
    print('\nmain cells:')
    for _, row in pres[pres['n'] >= 30].sort_values('n', ascending=False).head(15).iterrows():
        print(f"  {row['label']:48s} n={row['n']:4d} hit={row['hit']:.4f} ask={row['ask']:.4f} "
              f"edge={row['edge_pp']:7.2f}pp post={row['roi_post_pct']:6.2f}% p={row['p_game']:.3g} q={row['bh_q']:.3g}")
    pres.to_json(f'{HERE}/results/price_ledger_r3.json', orient='records')
    frozen_price = []
    for _, row in pres.iterrows():
        frozen_price.append(dict(
            label=row['label'], family=row['family'], kind=row['kind'], spec=row['spec'],
            discovery_n=int(row['n']), discovery_hit=float(row['hit']),
            discovery_ask=float(row['ask']), discovery_edge_pp=float(row['edge_pp']),
            discovery_roi_post_pct=float(row['roi_post_pct']),
            discovery_p_game=float(row['p_game']), discovery_bh_q=float(row['bh_q']),
            discovery_folds=f"{int(row['fold_pass'])}/{int(row['fold_n'])}"))
    json.dump(dict(created_for='GB200-021-R3 NCAAB E_live_state refill 3',
                   frozen_before_holdout_scoring=True,
                   discovery_dates='2026-12-09..2026-12-27',
                   variants=frozen_price),
              open(f'{HERE}/results/frozen_price_rules_r3.json', 'w'), indent=1)
    print('frozen price variants:', len(frozen_price))

print('\nDONE. state variants:', len(sres), 'price variants:', len(pres))
