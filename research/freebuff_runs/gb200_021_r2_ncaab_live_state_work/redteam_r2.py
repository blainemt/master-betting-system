#!/usr/bin/env python3
"""GB200-021-R2 NCAAB E_live_state refill pass 2: red-team checks.
- Reproduce R1 frozen state rules on the rebuilt R2 panel (drift check).
- Red-team the 3 R1 holdout-positive SPR cells (overlap, per-game/per-date,
  leave-one-date-out, top-date share).
- Wire-to-wire lookahead audit.
- Cluster lower bounds for confirmed state rules.
- Live-price coverage diagnostic for confirmed 97%+ state regions.
- 1H outcome derivation audit + holdout miss listing.
"""
import json, os, collections, math
import numpy as np
import pandas as pd
from common_r2 import (FOLDS, cluster_metrics, add_state_keys, apply_state_spec,
                       apply_price_spec, prepare_quotes_r2)

HERE = os.path.dirname(os.path.abspath(__file__))
R1 = '/workspace/master-betting/research/freebuff_runs/gb200_021_r1_ncaab_live_state_work/results'
PRIOR = '/workspace/master-betting/research/freebuff_runs/GB200-021_ncaab_live_state_work/results'
s, q = prepare_quotes_r2(HERE)
disc = s[(s['is_holdout'] == 0) & (s['y'] >= 0)].copy().sort_values(['event_id', 'fetched_at'])
hold = s[(s['is_holdout'] == 1) & (s['y'] >= 0)].copy().sort_values(['event_id', 'fetched_at'])
disc_p1 = disc[(disc['period'] == 1) & (disc['y_1h'] >= 0)].copy()
hold_p1 = hold[(hold['period'] == 1) & (hold['y_1h'] >= 0)].copy()
out = {}

# ---------- 1) reproduce R1 frozen state rules ----------
r1_frozen = json.load(open(f'{R1}/frozen_state_rules_refill.json'))['rules']
r1_led = {r['rule']: r for r in json.load(open(f'{R1}/state_refill_ledger.json'))}
r1_hold = {r['rule']: r for r in json.load(open(f'{R1}/holdout_results_refill.json'))['state_rule_results']}
diffs_d = []
diffs_h = []
repro = []
for r in r1_frozen:
    sub = disc[apply_state_spec(disc, r['spec'])]
    dn = len(sub); dh = float(sub['y'].mean())
    first = sub.groupby('event_id', sort=False).head(1)
    dgh = float(first['y'].mean())
    hsub = hold[apply_state_spec(hold, r['spec'])]
    hn = len(hsub); hh = float(hsub['y'].mean())
    hfirst = hsub.groupby('event_id', sort=False).head(1)
    hgh = float(hfirst['y'].mean())
    led = r1_led[r['rule']]
    hol = r1_hold[r['rule']]
    diffs_d.append(max(abs(dn - led['n']), abs(dh - led['hit']), abs(dgh - led['game_hit'])))
    diffs_h.append(max(abs(hn - hol['holdout_n']), abs(hh - hol['holdout_hit']),
                       abs(hgh - hol['holdout_game_hit'])))
    repro.append(dict(rule=r['rule'], r2_dn=dn, r1_dn=led['n'], r2_dh=round(dh, 6),
                      r2_hn=hn, r1_hn=hol['holdout_n'], r2_hh=round(hh, 6),
                      r1_hh=hol['holdout_hit']))
out['repro_r1_state_rules'] = dict(n_rules=len(r1_frozen), max_discovery_diff=float(max(diffs_d)),
                                   max_holdout_diff=float(max(diffs_h)))
print('R1 frozen state rules reproduced on R2 panel: n=', len(r1_frozen),
      'max D diff', max(diffs_d), 'max H diff', max(diffs_h))

# ---------- 2) red-team the 3 R1 holdout-positive SPR cells ----------
q_leader = q[q['lead_match'] & q['two_sided']].copy()
q_disc = q_leader[q_leader['is_holdout'] == 0].copy()
q_hold = q_leader[q_leader['is_holdout'] == 1].copy()
r1_price = {v['label']: v for v in json.load(open(f'{R1}/frozen_price_rules_refill.json'))['variants']}
hint_labels = ['SPR_80_95_tight_tr300clean', 'SPR_80_95_w(0.04,0.08]', 'SPR_80_95_tight_c[2,4)']
hint = {}
sets = {}
for lab in hint_labels:
    v = r1_price[lab]
    sd = apply_price_spec(q_disc, v['spec'])
    sh = apply_price_spec(q_hold, v['spec'])
    sets[lab] = set(sd.index)
    # one row per event (first chronological) and per date
    def one_per(df, keys):
        d = df.sort_values(['event_id', 'observed_at'])
        return d.groupby(keys, as_index=False).head(1)
    def sub_metrics(df):
        m = cluster_metrics(df, lab, 'rt', v['kind'])
        if m is None:
            return {}
        # LOO date min edge
        edges = []
        for dt in sorted(df['et_date'].unique()):
            f = df[df['et_date'] != dt]
            if len(f):
                h = (f['final_margin_leader'] > f['floor_strike']).astype(float)
                edges.append(100 * float((h - f['ya']).mean()))
        topd = df.groupby('et_date').size() / max(1, len(df))
        topg = df.groupby('event_id').size() / max(1, len(df))
        return dict(n=m['n'], games=m['games'], dates=m['dates'], hit=m['hit'], ask=m['ask'],
                    edge_pp=m['edge_pp'], post_fee=m['roi_post_pct'], p_game=m['p_game'],
                    p_date=m['p_date'], folds=f"{m['fold_pass']}/{m['fold_n']}",
                    loo_date_edge_min=round(min(edges), 2) if edges else None,
                    loo_date_edge_max=round(max(edges), 2) if edges else None,
                    top_date_share=round(float(topd.max()), 3) if len(topd) else None,
                    top_game_share=round(float(topg.max()), 3) if len(topg) else None)
    hint[lab] = dict(
        discovery=sub_metrics(sd), holdout=sub_metrics(sh),
        per_event_discovery=sub_metrics(one_per(sd, ['event_id'])),
        per_event_holdout=sub_metrics(one_per(sh, ['event_id'])),
    )
overlap = {}
# holdout overlap
sets_h = {lab: set(apply_price_spec(q_hold, r1_price[lab]['spec']).index) for lab in hint_labels}
for i, a in enumerate(hint_labels):
    for b in hint_labels[i + 1:]:
        overlap[f'{a} & {b}'] = dict(discovery=len(sets[a] & sets[b]), holdout=len(sets_h[a] & sets_h[b]))
out['r1_holdout_positive_spr_redteam'] = dict(cells=hint, overlap=overlap)
print('\nR1 holdout-positive SPR red-team:')
for lab in hint_labels:
    d = hint[lab]['discovery']; h = hint[lab]['holdout']
    pe = hint[lab]['per_event_holdout']
    print(f"  {lab:34s} D n={d.get('n')} edge={d.get('edge_pp')} p={d.get('p_game')} | "
          f"H n={h.get('n')} edge={h.get('edge_pp')} p={h.get('p_game')} | "
          f"H per-event n={pe.get('n')} edge={pe.get('edge_pp')} | LOO {h.get('loo_date_edge_min')}..{h.get('loo_date_edge_max')} topdate={h.get('top_date_share')}")
print('  overlap:', overlap)

# ---------- 3) wire-to-wire lookahead audit ----------
w = {}
for name, df in [('discovery', disc), ('holdout', hold)]:
    p2 = df[(df['period'] == 2)].copy()
    w[name] = dict(
        wire_states=int((p2['wire_to_wire'] == 1).sum()),
        nonwire_states=int((p2['wire_to_wire'] == 0).sum()),
        wire_win_rate=round(float(p2.loc[p2['wire_to_wire'] == 1, 'y'].mean()), 6),
        nonwire_win_rate=round(float(p2.loc[p2['wire_to_wire'] == 0, 'y'].mean()), 6),
        wire_loss_states=int(((p2['wire_to_wire'] == 1) & (p2['y'] == 0)).sum()),
        wire_loss_games=int(p2.loc[(p2['wire_to_wire'] == 1) & (p2['y'] == 0), 'event_id'].nunique()),
    )
# direct definition check: reconstruct a random sample of events and verify wire only uses past
chk_n = 0
bad = 0
for e, grp in hold.groupby('event_id'):
    grp = grp.sort_values('fetched_at')
    seen_lead = {'home': False, 'away': False}
    for _, r in grp.iterrows():
        mh = int(r['home_score']) - int(r['away_score'])
        if r['period'] >= 2:
            if mh > 0:
                seen_lead['home'] = True
            elif mh < 0:
                seen_lead['away'] = True
            lead = r['lead_side']
            if lead:
                exp = 1 if not seen_lead['away' if lead == 'home' else 'home'] else 0
                if int(r['p2_wire']) != exp:
                    bad += 1
            chk_n += 1
w['audit'] = dict(holdout_p2_states_checked=chk_n, p2wire_mismatches=bad,
                  note='wire_to_wire/p2_wire use only states at or before the state time')
out['wire_audit'] = w
print('\nwire audit:', w['audit'], 'holdout wire win rate', w['holdout']['wire_win_rate'],
      'loss states', w['holdout']['wire_loss_states'])

# ---------- 4) cluster lower bounds for confirmed state rules ----------
hr = {r['rule']: r for r in json.load(open(f'{HERE}/results/holdout_results_r2.json'))['state_rule_results']}
r2_frozen = json.load(open(f'{HERE}/results/frozen_state_rules_r2.json'))['rules']
def wilson_lb(h, n, z=1.96):
    if n == 0:
        return 0.0
    p = h / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - m) / d
lb = []
for r in r2_frozen:
    if r['neg_control']:
        continue
    x = hr[r['rule']]
    base = hold_p1 if r['outcome'] == '1h' else hold
    ycol = 'y_1h' if r['outcome'] == '1h' else 'y'
    sub = base[apply_state_spec(base, r['spec'])]
    first = sub.groupby('event_id', sort=False).head(1)
    lb.append(dict(rule=r['rule'], outcome=r['outcome'], holdout_n=int(x['holdout_n']),
                   holdout_hit=x['holdout_hit'], holdout_games=int(x['holdout_games']),
                   holdout_game_hit=x['holdout_game_hit'],
                   wilson_lb_state=x['holdout_wilson_lb_state'],
                   wilson_lb_game=x['holdout_wilson_lb_game'],
                   wilson_lb_game_heldout=round(float(wilson_lb(int(first[ycol].sum()), len(first))), 6) if len(first) else None))
lb_sorted = sorted([x for x in lb if x['holdout_games'] >= 10], key=lambda z: -(z['wilson_lb_game'] or 0))
out['confirmed_rule_lower_bounds'] = dict(n_confirmed=len(lb), worst_game_hit=min(x['holdout_game_hit'] for x in lb),
                                           top10=lb_sorted[:10])
print('\nconfirmed rules:', len(lb), 'worst holdout game_hit:',
      min(x['holdout_game_hit'] for x in lb),
      'min wilson_lb_game:', min(x['wilson_lb_game'] for x in lb))

# ---------- 5) live-price coverage for confirmed 97%+ state regions ----------
regions = {
    'PRIOR|P2_m>=10_sec<=600': (dict(period_group='P2', margin_min=10, sec_max=600), 'fg'),
    'R1|TRAJ_P2_m>=3_sec<=600_wire': (dict(period_group='P2', margin_min=3, sec_max=600, filters=['wire']), 'fg'),
    'R2|1H_P1_m>=10_remhalf<=600_wire': (dict(period_group='P1', margin_min=10, sec_max=600, filters=['wire']), '1h'),
    'R2|HTL_P2_m>=5_sec<=300_htlead': (dict(period_group='P2', margin_min=5, sec_max=300, filters=['htlead']), 'fg'),
    'R2|AGE_P2_m>=5_sec<=120_age180': (dict(period_group='P2', margin_min=5, sec_max=120, filters=['age180']), 'fg'),
}
cov = {}
for name, (spec, outcome) in regions.items():
    res = {}
    for tag, states, qq in [('discovery', disc_p1 if outcome == '1h' else disc,
                             q_disc), ('holdout', hold_p1 if outcome == '1h' else hold, q_hold)]:
        ycol = 'y_1h' if outcome == '1h' else 'y'
        st = states[apply_state_spec(states, spec)].copy()
        keys = set(zip(st['event_id'], st['fetched_at']))
        matched = qq[qq.apply(lambda r: (r['event_id'], r['state_fetched_at']) in keys, axis=1)]
        ml_band = matched[(matched['series'] == 'KXNCAAMBGAME') & (matched['ya'] >= 0.80) & (matched['ya'] <= 0.95)]
        ml_ge96 = matched[(matched['series'] == 'KXNCAAMBGAME') & (matched['ya'] >= 0.96)]
        spr_band = matched[(matched['series'] == 'KXNCAAMBSPREAD') & (matched['ya'] >= 0.80) & (matched['ya'] <= 0.95)]
        spr_all = matched[matched['series'] == 'KXNCAAMBSPREAD']
        # leader-side quotes only
        ml_band = ml_band[ml_band['lead_match'] & ml_band['two_sided']]
        ml_ge96 = ml_ge96[ml_ge96['lead_match'] & ml_ge96['two_sided']]
        spr_band = spr_band[spr_band['lead_match'] & spr_band['two_sided']]
        spr_all = spr_all[spr_all['lead_match'] & spr_all['two_sided']]
        def brief(m):
            if m is None:
                return dict(n=0)
            return {k: m[k] for k in ['n', 'games', 'hit', 'ask', 'edge_pp', 'roi_post_pct', 'p_game']}
        res[tag] = dict(
            states=int(len(st)), state_games=int(st['event_id'].nunique()),
            state_hit=round(float(st[ycol].mean()), 4) if len(st) else None,
            states_with_any_leader_quote=int(len(set(zip(matched['event_id'], matched['state_fetched_at'])))),
            quote_rows_total=int(len(matched)),
            ml_ask_0_98_0_95=brief(cluster_metrics(ml_band, name, 'cov', 'ml1h' if outcome == '1h' else 'ml')),
            ml_ask_ge_0_96=brief(cluster_metrics(ml_ge96, name, 'cov', 'ml1h' if outcome == '1h' else 'ml')),
            ml_ask_ge_0_96_mean_ask=(round(float(ml_ge96['ya'].mean()), 4) if len(ml_ge96) else None),
            spr_all=brief(cluster_metrics(spr_all, name, 'cov', 'spread1h' if outcome == '1h' else 'spread')),
            spr_ask_0_80_0_95=brief(cluster_metrics(spr_band, name, 'cov', 'spread1h' if outcome == '1h' else 'spread')),
        )
    cov[name] = res
out['live_price_coverage_97pct_regions'] = cov
print('\nlive-price coverage for 97%+ regions:')
for name, res in cov.items():
    h = res['holdout']
    print(f"  {name:36s} H states={h['states']:4d} g={h['state_games']:3d} hit={h['state_hit']} | "
          f"ML 80-95 n={h['ml_ask_0_98_0_95']['n']} edge={h['ml_ask_0_98_0_95'].get('edge_pp')} | "
          f"ML>=96 n={h['ml_ask_ge_0_96']['n']} | SPR 80-95 n={h['spr_ask_0_80_0_95']['n']} edge={h['spr_ask_0_80_0_95'].get('edge_pp')}")

# ---------- 6) 1H outcome derivation audit + holdout misses ----------
audit = {}
by_ev = collections.defaultdict(list)
for r in s[s['y'] >= 0].itertuples():
    by_ev[r.event_id].append(r)
mismatch = 0; checked = 0
for e, rows in by_ev.items():
    rows = sorted(rows, key=lambda x: x.fetched_at)
    p1 = [x for x in rows if x.period == 1]
    p2 = [x for x in rows if x.period >= 2]
    if p1 and p2:
        checked += 1
        lastp1 = (int(p1[-1].home_score), int(p1[-1].away_score))
        firstp2 = (int(p2[0].home_score), int(p2[0].away_score))
        if lastp1 != firstp2:
            mismatch += 1
audit['events_with_p1_p2'] = checked
audit['events_last_p1_ne_first_p2'] = mismatch
audit['share'] = round(mismatch / max(1, checked), 4)
# 1H confirmed rules holdout misses
miss1h = []
for r in r2_frozen:
    if r['outcome'] != '1h' or r['neg_control']:
        continue
    sub = hold_p1[apply_state_spec(hold_p1, r['spec'])]
    ms = sub[sub['y_1h'] == 0]
    if len(ms):
        miss1h.append(dict(rule=r['rule'], holdout_miss_states=int(len(ms)),
                           holdout_miss_games=sorted(ms['event_id'].unique().tolist()),
                           holdout_n=int(len(sub)), holdout_hit=round(float(sub['y_1h'].mean()), 4)))
audit['1h_rule_holdout_misses'] = miss1h
out['oneh_audit'] = audit
print('\n1H audit: events with P1+P2 states', checked, 'last P1 != first P2:', mismatch,
      '| 1H confirmed rules with holdout misses:', len(miss1h))
for x in miss1h[:8]:
    print(' ', x)

json.dump(out, open(f'{HERE}/results/redteam_r2.json', 'w'), indent=1, default=str)
print('\nsaved redteam_r2.json')
