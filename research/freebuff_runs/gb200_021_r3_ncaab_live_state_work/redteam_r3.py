#!/usr/bin/env python3
"""GB200-021-R3 NCAAB E_live_state refill pass 3: red-team checks.
- Reproduce R1/R2 frozen state rules on the rebuilt R3 panel.
- Holdout date split of R1/R2 holdout-positive SPR hints and R3 top hints.
- Threshold-neighbour scan (1H m=3/4/5; P2 m=3/4/5) discovery vs holdout.
- Post-hoc discovery+holdout coverage diagnostics for top R3 confirmed regions.
- Pregame-market feature audit (spread/prob vs final result).
- Holdout contamination / new-date availability audit.
"""
import json, os, glob
import numpy as np
import pandas as pd
from common_r3 import (apply_state_spec, apply_price_spec, prepare_quotes_r3, cluster_metrics)
from model_r3 import predict_logit

HERE = os.path.dirname(os.path.abspath(__file__))
R1 = '/workspace/master-betting/research/freebuff_runs/gb200_021_r1_ncaab_live_state_work/results'
R2 = '/workspace/master-betting/research/freebuff_runs/gb200_021_r2_ncaab_live_state_work/results'
s, q = prepare_quotes_r3(HERE)
disc = s[(s['is_holdout'] == 0) & (s['y'] >= 0)].copy()
hold = s[(s['is_holdout'] == 1) & (s['y'] >= 0)].copy()
disc_p1 = disc[(disc['period'] == 1) & (disc['y_1h'] >= 0)].copy()
hold_p1 = hold[(hold['period'] == 1) & (hold['y_1h'] >= 0)].copy()
q_disc = q[q['is_holdout'] == 0].copy()
q_hold = q[q['is_holdout'] == 1].copy()
ql_d = q_disc[q_disc['lead_match'] & q_disc['two_sided']].copy()
ql_h = q_hold[q_hold['lead_match'] & q_hold['two_sided']].copy()
models = json.load(open(f'{HERE}/results/models_r3.json'))

# ---------- 1) prior frozen state rules reproduction ----------
rep = []
for tag, path, hold_path in [
        ('R1', f'{R1}/frozen_state_rules_refill.json', f'{R1}/holdout_results_refill.json'),
        ('R2', f'{R2}/frozen_state_rules_r2.json', f'{R2}/holdout_results_r2.json')]:
    rules = json.load(open(path))['rules']
    hres = {x['rule']: x for x in json.load(open(hold_path))['state_rule_results']}
    max_dn = max_dh = max_hn = max_hh = 0.0
    n_rep = 0
    for r in rules:
        outcome = r.get('outcome', 'fg')
        base_d = disc_p1 if outcome == '1h' else disc
        base_h = hold_p1 if outcome == '1h' else hold
        ycol = 'y_1h' if outcome == '1h' else 'y'
        sd = base_d[apply_state_spec(base_d, r['spec'])]
        sh = base_h[apply_state_spec(base_h, r['spec'])]
        dn = len(sd); dh = float(sd[ycol].mean()) if dn else None
        hn = len(sh); hh = float(sh[ycol].mean()) if hn else None
        max_dn = max(max_dn, abs(dn - r['discovery_n']))
        max_dh = max(max_dh, abs(dh - r['discovery_hit']))
        if r['rule'] in hres:
            hr = hres[r['rule']]
            max_hn = max(max_hn, abs(hn - hr['holdout_n']))
            if hh is not None and hr.get('holdout_hit') is not None:
                max_hh = max(max_hh, abs(hh - hr['holdout_hit']))
        n_rep += 1
    rep.append(dict(pass_tag=tag, rules=n_rep, max_abs_diff_discovery_n=max_dn,
                    max_abs_diff_discovery_hit=round(max_dh, 9),
                    max_abs_diff_holdout_n=max_hn,
                    max_abs_diff_holdout_hit=round(max_hh, 9)))
print('prior state reproduction:', rep)

# ---------- 2) holdout date split of prior/R3 price hints ----------
def date_split_metrics(sub, kind):
    out = {}
    for d in ['2026-12-28', '2026-12-29']:
        f = sub[sub['et_date'] == d]
        if len(f) == 0:
            out[d] = dict(n=0, hit=None, ask=None, edge_pp=None)
        else:
            m = cluster_metrics(f, d, 'split', kind)
            out[d] = dict(n=m['n'], games=m['games'], hit=m['hit'], ask=m['ask'],
                          edge_pp=m['edge_pp'], roi_post_pct=m['roi_post_pct'])
    return out


hint_labels = [
    ('R1', 'SPR_80_95_tight_tr300clean'),
    ('R1', 'SPR_80_95_w(0.04,0.08]'),
    ('R1', 'SPR_80_95_tight_c[2,4)'),
    ('R2', 'R2_SPR_80_95_tight_tr300clean_w(0.04,0.08]'),
    ('R2', 'R2_SPR_80_95_tight_tr300clean_c[2,4)'),
    ('R2', 'R2_SPR_80_95_c24_tr300clean'),
    ('R2', 'R2_SPR_80_95_w0408_tr300clean'),
    ('R2', 'R2_SPR_80_95_tight_tr300clean_w(0.04,0.08]'),
]
specs = {}
for p in [f'{R1}/frozen_price_rules_refill.json', f'{R2}/frozen_price_rules_r2.json']:
    for v in json.load(open(p))['variants']:
        specs[v['label']] = v
hint_res = []
for ptag, lab in hint_labels:
    if lab not in specs:
        continue
    v = specs[lab]
    kind = v['kind']
    sub_h = apply_price_spec(ql_h, v['spec'])
    sub_d = apply_price_spec(ql_d, v['spec'])
    if kind in ('spread', 'spread1h'):
        sub_h = sub_h[sub_h['floor_strike'].notna()]; sub_d = sub_d[sub_d['floor_strike'].notna()]
    if kind in ('ml1h', 'spread1h'):
        sub_h = sub_h[sub_h['y_1h'] >= 0]; sub_d = sub_d[sub_d['y_1h'] >= 0]
    mh = cluster_metrics(sub_h, lab, 'hint', kind) if len(sub_h) else None
    md = cluster_metrics(sub_d, lab, 'hint', kind) if len(sub_d) else None
    hint_res.append(dict(label=lab, pass_tag=ptag, kind=kind,
                         discovery=(None if md is None else {k: md[k] for k in ['n', 'games', 'hit', 'ask', 'edge_pp', 'roi_post_pct', 'p_game']}),
                         holdout=(None if mh is None else {k: mh[k] for k in ['n', 'games', 'hit', 'ask', 'edge_pp', 'roi_post_pct', 'p_game']}),
                         holdout_by_date=date_split_metrics(sub_h, kind) if len(sub_h) else None))
print('\nholdout hint date splits:')
for x in hint_res:
    print(' ', x['label'], 'D', x['discovery'], '| H', x['holdout'], '| dates', x['holdout_by_date'])

# R3 logistic top discovery winner per-date split
sp_h = ql_h[(ql_h['series'] == 'KXNCAAMBSPREAD') & ql_h['floor_strike'].notna() &
            (ql_h['ya'] >= 0.80) & (ql_h['ya'] <= 0.95) & (ql_h['width'] <= 0.05)].copy()
sp_h['cover_prob'] = predict_logit(sp_h, models['fg_cover'])
sp_h['model_prob'] = sp_h['cover_prob']
sub_lr = sp_h[sp_h['model_prob'] >= 0.95]
lr95_h = dict(overall={k: cluster_metrics(sub_lr, 'lr95', 'lr', 'spread')[k] for k in ['n', 'games', 'hit', 'ask', 'edge_pp', 'roi_post_pct', 'p_game']} if len(sub_lr) else None,
              by_date=date_split_metrics(sub_lr, 'spread') if len(sub_lr) else None)
print('\nR3 SPR lr_prob>=0.95 holdout:', lr95_h)

# R3 price variants with holdout-positive n>=10 (to show per-date)
r3_hold = json.load(open(f'{HERE}/results/holdout_results_r3.json'))
r3_pos = []
for v in json.load(open(f'{HERE}/results/frozen_price_rules_r3.json'))['variants']:
    hr = next((x for x in r3_hold['price_rule_results'] if x['label'] == v['label']), None)
    if hr and hr['holdout']['n'] >= 10 and hr['holdout']['edge_pp'] is not None and hr['holdout']['edge_pp'] > 0:
        kind = v['kind']
        r3_pos.append(dict(label=v['label'], kind=kind, spec=v['spec'],
                           holdout=hr['holdout'], discovery_n=v['discovery_n'],
                           discovery_edge_pp=v['discovery_edge_pp'],
                           discovery_bh_q=v['discovery_bh_q']))

# compute holdout model_prob on ql_h for date splits of R3 positive variants
ql_h['win_prob'] = np.nan
m_ml = ql_h['series'] == 'KXNCAAMBGAME'
if m_ml.any():
    ql_h.loc[m_ml, 'win_prob'] = predict_logit(ql_h.loc[m_ml], models['fg_win'])
m_1ml = ql_h['series'] == 'KXNCAAMB1H'
if m_1ml.any():
    ql_h.loc[m_1ml, 'win_prob'] = predict_logit(ql_h.loc[m_1ml], models['h1_win'])
ql_h['cover_prob'] = np.nan
m_spr = (ql_h['series'] == 'KXNCAAMBSPREAD') & ql_h['floor_strike'].notna()
if m_spr.any():
    ql_h.loc[m_spr, 'cover_prob'] = predict_logit(ql_h.loc[m_spr], models['fg_cover'])
m_1spr = (ql_h['series'] == 'KXNCAAMB1HSPREAD') & ql_h['floor_strike'].notna()
if m_1spr.any():
    ql_h.loc[m_1spr, 'cover_prob'] = predict_logit(ql_h.loc[m_1spr], models['h1_cover'])
sm = ql_h['series'].isin(['KXNCAAMBSPREAD', 'KXNCAAMB1HSPREAD'])
ql_h['model_prob'] = np.where(sm, ql_h['cover_prob'], ql_h['win_prob'])
r3_pos_dates = []
for x in r3_pos:
    sub = apply_price_spec(ql_h, x['spec'])
    kind = x['kind']
    if kind in ('spread', 'spread1h'):
        sub = sub[sub['floor_strike'].notna()]
    if kind in ('ml1h', 'spread1h'):
        sub = sub[sub['y_1h'] >= 0]
    r3_pos_dates.append(dict(label=x['label'], holdout=x['holdout'],
                             discovery_n=x['discovery_n'],
                             discovery_edge_pp=x['discovery_edge_pp'],
                             discovery_bh_q=x['discovery_bh_q'],
                             by_date=date_split_metrics(sub, kind)))
print('\nR3 holdout-positive price variants n>=10:')
for x in r3_pos_dates:
    print(f"  {x['label']:50s} D n={x['discovery_n']} edge={x['discovery_edge_pp']} q={x['discovery_bh_q']:.3g} | H n={x['holdout']['n']} edge={x['holdout']['edge_pp']} p={x['holdout']['p_game']} | dates {x['by_date']}")

# ---------- 3) threshold-neighbour scan ----------
def state_metrics(base, spec, ycol):
    sub = base[apply_state_spec(base, spec)]
    if len(sub) == 0:
        return dict(n=0, hit=None, games=0, game_hit=None)
    first = sub.groupby('event_id', sort=False).head(1)
    return dict(n=int(len(sub)), hit=round(float(sub[ycol].mean()), 4),
                games=int(len(first)), game_hit=round(float(first[ycol].mean()), 4))


neighbors = []
for name, pg, ms, ts, ycol, base_d, base_h in [
        ('1H m>=3 remhalf<=120', 'P1', 3, 120, 'y_1h', disc_p1, hold_p1),
        ('1H m>=4 remhalf<=120', 'P1', 4, 120, 'y_1h', disc_p1, hold_p1),
        ('1H m>=5 remhalf<=120', 'P1', 5, 120, 'y_1h', disc_p1, hold_p1),
        ('1H m>=3 remhalf<=300', 'P1', 3, 300, 'y_1h', disc_p1, hold_p1),
        ('1H m>=4 remhalf<=300', 'P1', 4, 300, 'y_1h', disc_p1, hold_p1),
        ('1H m>=5 remhalf<=300', 'P1', 5, 300, 'y_1h', disc_p1, hold_p1),
        ('P2 m>=3 sec<=120', 'P2', 3, 120, 'y', disc, hold),
        ('P2 m>=4 sec<=120', 'P2', 4, 120, 'y', disc, hold),
        ('P2 m>=5 sec<=120', 'P2', 5, 120, 'y', disc, hold),
        ('P2 m>=3 sec<=300', 'P2', 3, 300, 'y', disc, hold),
        ('P2 m>=4 sec<=300', 'P2', 4, 300, 'y', disc, hold),
        ('P2 m>=5 sec<=300', 'P2', 5, 300, 'y', disc, hold),
]:
    sp = dict(period_group=pg, margin_min=ms, sec_max=ts)
    neighbors.append(dict(name=name, discovery=state_metrics(base_d, sp, ycol),
                          holdout=state_metrics(base_h, sp, ycol)))
print('\nthreshold neighbours:')
for x in neighbors:
    print(' ', x['name'], 'D', x['discovery'], '| H', x['holdout'])

# ---------- 4) post-hoc coverage diagnostics (R3 confirmed regions) ----------
diag_rules = [
    ('R3|MOM|P2|m>=10|sec<=600|trailpts300le4', 'fg',
     dict(period_group='P2', margin_min=10, sec_max=600, filters=['trailpts300le4'])),
    ('R3|MOM|P2|m>=10|sec<=600|trailpts300le2', 'fg',
     dict(period_group='P2', margin_min=10, sec_max=600, filters=['trailpts300le2'])),
    ('R3|MOM|P2|m>=7|sec<=300|trailpts300le2', 'fg',
     dict(period_group='P2', margin_min=7, sec_max=300, filters=['trailpts300le2'])),
]
posthoc = []
for label, outcome, spec in diag_rules:
    for pooled in ['all', 'tight']:
        res = {}
        for tag, ql in [('discovery', ql_d), ('holdout', ql_h)]:
            ser = 'KXNCAAMBSPREAD' if outcome == 'fg' else 'KXNCAAMB1HSPREAD'
            sub = ql[(ql['series'] == ser) & (ql['ya'] >= 0.80) & (ql['ya'] <= 0.95) &
                     ql['floor_strike'].notna() & apply_state_spec(ql, spec)]
            if pooled == 'tight':
                sub = sub[sub['width'] <= 0.05]
            m = cluster_metrics(sub, label, 'posthoc', 'spread' if outcome == 'fg' else 'spread1h') if len(sub) else None
            res[tag] = None if m is None else {k: m[k] for k in ['n', 'games', 'dates', 'hit', 'ask', 'edge_pp', 'roi_post_pct', 'p_game']}
        posthoc.append(dict(rule=label, width=pooled, discovery=res['discovery'], holdout=res['holdout']))
print('\npost-hoc SPR 80-95 coverage diagnostics (not frozen price rules):')
for x in posthoc:
    print(f"  {x['rule']} [{x['width']}] D {x['discovery']} | H {x['holdout']}")

# ---------- 5) pregame feature audit ----------
finals = {}
for fn in ['/workspace/master-betting/research/gb200_zero_miss/inputs/live_states_preholdout.jsonl',
           '/workspace/master-betting/research/live_game/capture/2026-12-28.jsonl',
           '/workspace/master-betting/research/live_game/capture/2026-12-29.jsonl']:
    with open(fn) as f:
        for line in f:
            d = json.loads(line)
            if d.get('league') != 'ncaab':
                continue
            if d.get('is_final') and d.get('home_score') is not None and d.get('away_score') is not None and d['home_score'] != d['away_score']:
                finals[str(d['event_id'])] = (int(d['home_score']), int(d['away_score']))
ev = s.groupby('event_id').agg(preg_home_prob=('preg_home_prob', 'first'),
                               preg_home_margin=('preg_home_margin', 'first'),
                               preg_total=('preg_total', 'first'),
                               is_holdout=('is_holdout', 'first')).reset_index()
ev['home_margin'] = [finals.get(e, (np.nan, np.nan))[0] - finals.get(e, (np.nan, np.nan))[1] for e in ev['event_id']]
ev['home_win'] = (ev['home_margin'] > 0).astype(float)
ev = ev[ev['home_margin'].notna()].copy()
cov = ev['preg_home_prob'].notna()
evc = ev[cov].copy()
logloss = float(-np.mean(evc['home_win'] * np.log(np.clip(evc['preg_home_prob'], 1e-4, 1 - 1e-4)) +
                         (1 - evc['home_win']) * np.log(np.clip(1 - evc['preg_home_prob'], 1e-4, 1 - 1e-4))))
brier = float(np.mean((evc['preg_home_prob'] - evc['home_win']) ** 2))
evm = evc[evc['preg_home_margin'].notna()].copy()
mae = float(np.mean((evm['preg_home_margin'] - evm['home_margin']).abs()))
corr = float(np.corrcoef(evm['preg_home_margin'], evm['home_margin'])[0, 1])
sign_acc = float(np.mean(np.sign(evm['preg_home_margin']) == np.sign(evm['home_margin'])))
preg_audit = dict(games_with_final=int(len(ev)), with_prob=int(cov.sum()),
                  with_spread=int(ev['preg_home_margin'].notna().sum()),
                  with_total=int(ev['preg_total'].notna().sum()),
                  prob_logloss=round(logloss, 4), prob_brier=round(brier, 4),
                  spread_mae=round(mae, 3), spread_corr=round(corr, 4),
                  spread_sign_acc=round(sign_acc, 4),
                  spread_gap_mean=round(float((evm['preg_home_margin'] - evm['home_margin']).mean()), 3))
print('\npregame audit:', preg_audit)

# ---------- 6) holdout contamination / new-date audit ----------
contam = dict(holdout_dates=['2026-12-28', '2026-12-29'],
              passes_scored_on_same_holdout=dict(
                  R1=dict(state_rules=65, price_rules=78),
                  R2=dict(state_rules=68, price_rules=69),
                  R3=dict(state_rules=74, price_rules=71)),
              note='Holdout 2026-12-28..29 has been scored in R1, R2 and R3; R3 is a third look, not a pristine first look.')
# Dec 30 capture status (not used as holdout)
rows30 = finals30 = 0
try:
    with open('/workspace/master-betting/research/live_game/capture/2026-12-30.jsonl') as f:
        for line in f:
            d = json.loads(line)
            if d.get('league') != 'ncaab':
                continue
            rows30 += 1
            if d.get('is_final'):
                finals30 += 1
except FileNotFoundError:
    pass
contam['dec30_capture'] = dict(rows=rows30, final_rows=finals30,
                               used_as_holdout=False,
                               reason='partial in-progress day; not a complete final date')
print('\ncontamination audit:', contam)

out = dict(prior_state_reproduction=rep, hint_date_splits=hint_res,
           r3_lr95_holdout=lr95_h, r3_positive_price_variants=r3_pos_dates,
           threshold_neighbors=neighbors, posthoc_coverage=posthoc,
           preg_audit=preg_audit, contamination_audit=contam)
json.dump(out, open(f'{HERE}/results/redteam_r3.json', 'w'), indent=1, default=str)
print('\nsaved redteam_r3.json')
