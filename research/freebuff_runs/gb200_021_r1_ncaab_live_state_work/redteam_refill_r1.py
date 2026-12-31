#!/usr/bin/env python3
"""GB200-021-R1 NCAAB E_live_state refill pass 1: red-team checks.
- Reproduce prior 14 frozen state rules on new panel (discovery + holdout).
- Trajectory-filter increment on prior core 2H rules (does no-shrink / no-recent-
  trailing-score / wire-to-wire / lead-age remove misses?).
- Holdout miss diagnostics for new frozen rules.
- Red-team the discovery stale-quote signal (date/game concentration, LOO, by period/time).
- Prior 80-95 price base with freshness/width/dedupe splits.
No holdout-based selection is performed here.
"""
import json, os, collections
import numpy as np
import pandas as pd
from common_r1 import (FOLDS, cluster_metrics, apply_state_spec, prepare_quotes)

HERE = os.path.dirname(os.path.abspath(__file__))
PRIOR_DIR = '/workspace/master-betting/research/freebuff_runs/GB200-021_ncaab_live_state_work/results'
s, q = prepare_quotes(HERE)
s = s[s['period'] >= 1].copy()
disc = s[(s['is_holdout'] == 0) & (s['y'] >= 0)].copy().sort_values(['event_id', 'fetched_at']).reset_index(drop=True)
hold = s[(s['is_holdout'] == 1) & (s['y'] >= 0)].copy().sort_values(['event_id', 'fetched_at']).reset_index(drop=True)
out = {}

# ---------- 1) reproduce prior 14 state rules ----------
prior_rules = json.load(open(f'{PRIOR_DIR}/frozen_state_rules.json'))['rules']
prior_hold = json.load(open(f'{PRIOR_DIR}/holdout_results.json'))
prior_hold_by_rule = {x['rule']: x for x in prior_hold['state_rule_results']}
repro = []
max_disc_diff = 0.0; max_hold_diff = 0.0
for r in prior_rules:
    pg = r['period_group']
    pg = 'P2OT' if pg == 'P2_OT' else pg
    spec = dict(period_group=pg, margin_min=r['margin_min'], sec_max=r['sec_max'])
    sub = disc[apply_state_spec(disc, spec)]
    n = len(sub); hit = float(sub['y'].mean()) if n else None
    first = sub.groupby('event_id', sort=False).head(1)
    gn = len(first); ghit = float(first['y'].mean()) if gn else None
    subh = hold[apply_state_spec(hold, spec)]
    hn = len(subh); hhit = float(subh['y'].mean()) if hn else None
    fh = subh.groupby('event_id', sort=False).head(1)
    hgn = len(fh); hghit = float(fh['y'].mean()) if hgn else None
    ph = prior_hold_by_rule.get(r['rule'], {})
    if n: max_disc_diff = max(max_disc_diff, abs(n - r['n']), abs(hit - r['hit']))
    if hn and ph.get('holdout_hit'):
        max_hold_diff = max(max_hold_diff, abs(hn - ph['holdout_n']), abs(hhit - ph['holdout_hit']))
    repro.append(dict(rule=r['rule'], prior_disc_n=r['n'], now_disc_n=n,
                      prior_disc_hit=r['hit'], now_disc_hit=hit,
                      prior_disc_games=r['games'], now_disc_games=gn,
                      prior_disc_game_hit=r['game_hit'], now_disc_game_hit=ghit,
                      prior_hold_n=ph.get('holdout_n'), now_hold_n=hn,
                      prior_hold_hit=ph.get('holdout_hit'), now_hold_hit=hhit,
                      prior_hold_games=ph.get('holdout_games'), now_hold_games=hgn,
                      prior_hold_game_hit=ph.get('holdout_game_hit'), now_hold_game_hit=hghit))
out['prior_state_repro'] = dict(max_disc_diff=max_disc_diff, max_hold_diff=max_hold_diff, rows=repro)
print('prior state repro max_disc_diff', max_disc_diff, 'max_hold_diff', max_hold_diff)

# ---------- 2) trajectory-filter increment on prior core 2H rules ----------
core = {
    'P2|m>=3|sec<=120': dict(period_group='P2', margin_min=3, sec_max=120),
    'P2|m>=5|sec<=300': dict(period_group='P2', margin_min=5, sec_max=300),
    'P2|m>=10|sec<=600': dict(period_group='P2', margin_min=10, sec_max=600),
    'P2|m>=15|sec<=1200': dict(period_group='P2', margin_min=15, sec_max=1200),
}
inc = []
for label, base in core.items():
    for filt in [None, 'noshrank', 'wire', 'tr120clean', 'tr300clean', 'age120']:
        sp = dict(base)
        if filt:
            sp['filters'] = [filt]
        dsub = disc[apply_state_spec(disc, sp)]
        hsub = hold[apply_state_spec(hold, sp)]
        dfirst = dsub.groupby('event_id', sort=False).head(1)
        hfirst = hsub.groupby('event_id', sort=False).head(1)
        inc.append(dict(rule=label, filter=(filt or 'base'),
                        disc_n=len(dsub), disc_hit=round(float(dsub['y'].mean()), 6),
                        disc_misses=int((dsub['y'] == 0).sum()),
                        disc_games=len(dfirst), disc_game_hit=round(float(dfirst['y'].mean()), 6),
                        hold_n=len(hsub), hold_hit=(round(float(hsub['y'].mean()), 6) if len(hsub) else None),
                        hold_misses=int((hsub['y'] == 0).sum()),
                        hold_games=len(hfirst),
                        hold_game_hit=(round(float(hfirst['y'].mean()), 6) if len(hfirst) else None)))
out['trajectory_increment'] = inc
print('\ntrajectory increment on prior core rules:')
for x in inc:
    print(f"{x['rule']:20s} {x['filter']:12s} D n={x['disc_n']:5d} hit={x['disc_hit']:.4f} miss={x['disc_misses']:3d} | "
          f"H n={x['hold_n']:4d} hit={x['hold_hit']} miss={x['hold_misses']} g={x['hold_games']}")

# ---------- 3) holdout miss diagnostics ----------
frozen_state = json.load(open(f'{HERE}/results/frozen_state_rules_refill.json'))['rules']
top_rules = sorted([r for r in frozen_state if not r.get('neg_control')],
                   key=lambda z: -z['discovery_n'])[:12]
miss_games = collections.Counter()
miss_rows = []
for r in top_rules:
    sub = hold[apply_state_spec(hold, r['spec'])]
    miss = sub[sub['y'] == 0]
    for ev in miss['event_id'].unique():
        miss_games[ev] += 1
    for _, row in miss.head(50).iterrows():
        miss_rows.append(dict(rule=r['rule'], event_id=row['event_id'], et_date=row['et_date'],
                              period=int(row['period']), sec_remaining=float(row['sec_remaining']),
                              abs_margin=int(row['abs_margin']), home_score=int(row['home_score']),
                              away_score=int(row['away_score']), lead_shrank=int(row['lead_shrank']),
                              trail_scored_120=int(row['trail_scored_120']),
                              lead_age_s=float(row['lead_age_s'])))
# overall holdout leader-loss states
loss_states = hold[hold['y'] == 0]
loss_events = loss_states.groupby(['event_id', 'et_date']).size().sort_values(ascending=False)
out['holdout_misses'] = dict(
    top_rules=[r['rule'] for r in top_rules],
    miss_games=dict(miss_games.most_common(20)),
    miss_rows=miss_rows[:80],
    holdout_leader_loss_states=int(len(loss_states)),
    holdout_leader_loss_events=int(loss_events.shape[0]),
    top_loss_events=[dict(event_id=k[0], et_date=k[1], y0_states=int(v)) for k, v in loss_events.head(10).items()],
)
print('\nholdout leader-loss states', len(loss_states), 'events', len(loss_events),
      'top', out['holdout_misses']['top_loss_events'][:3])
print('top new-rule holdout miss games:', dict(miss_games.most_common(5)))

# ---------- 4) red-team stale-quote discovery signal ----------
q_leader = q[q['lead_match'] & q['two_sided']].copy()
dq = q_leader[q_leader['is_holdout'] == 0].copy()
hq = q_leader[q_leader['is_holdout'] == 1].copy()


def band_metrics(df, kind):
    return cluster_metrics(df, 'x', 'rt', kind)


def stale_profile(df, kind, label):
    m = band_metrics(df, kind)
    if m is None:
        return None
    # date LOO and concentration
    df2 = df.copy()
    df2['hit'] = df2['y'].astype(float) if kind == 'ml' else (df2['final_margin_leader'] > df2['floor_strike']).astype(float)
    df2['edge'] = df2['hit'] - df2['ya']
    by_date = df2.groupby('et_date')['edge'].agg(['count', 'mean']).sort_values('count', ascending=False)
    top_date = by_date.index[0]
    top_date_share = float(by_date.iloc[0]['count'] / len(df2))
    loo = []
    for dte in by_date.index:
        sub = df2[df2['et_date'] != dte]
        if len(sub):
            loo.append(float((sub['hit'] - sub['ya']).mean() * 100))
    by_game = df2.groupby('event_id')['edge'].agg(['count', 'mean']).sort_values('count', ascending=False)
    top_game_share = float(by_game.iloc[0]['count'] / len(df2))
    return dict(label=label, n=m['n'], games=m['games'], dates=m['dates'], hit=m['hit'],
                ask=m['ask'], edge_pp=m['edge_pp'], p_game=m['p_game'], p_date=m['p_date'],
                folds=f"{m['fold_pass']}/{m['fold_n']}",
                top_date=top_date, top_date_share=round(top_date_share, 3),
                loo_edge_min=round(min(loo), 2) if loo else None,
                loo_edge_max=round(max(loo), 2) if loo else None,
                top_game_share=round(top_game_share, 3),
                by_date={str(k): [int(v['count']), round(float(v['mean']) * 100, 2)]
                         for k, v in by_date.iterrows()},
                period_counts=df2['period'].value_counts().to_dict(),
                sec_median=float(df2['sec_remaining'].median()),
                age_median=float(df2['state_age_s'].median()))


spr_d = dq[dq['series'] == 'KXNCAAMBSPREAD']
ml_d = dq[dq['series'] == 'KXNCAAMBGAME']
spr_band_d = spr_d[(spr_d['ya'] >= 0.80) & (spr_d['ya'] <= 0.95) & (spr_d['width'] <= 0.05)]
ml_band_d = ml_d[(ml_d['ya'] >= 0.80) & (ml_d['ya'] <= 0.95)]
stale_profiles = []
for label, df, kind in [
    ('DISC_SPR_tight_all', spr_band_d, 'spread'),
    ('DISC_SPR_tight_stale>120', spr_band_d[spr_band_d['state_age_s'] > 120], 'spread'),
    ('DISC_SPR_tight_stale>120_P2', spr_band_d[(spr_band_d['state_age_s'] > 120) & (spr_band_d['period'] == 2)], 'spread'),
    ('DISC_SPR_tight_stale>120_sec<=300', spr_band_d[(spr_band_d['state_age_s'] > 120) & (spr_band_d['sec_remaining'] <= 300)], 'spread'),
    ('DISC_SPR_tight_stale>120_sec>300', spr_band_d[(spr_band_d['state_age_s'] > 120) & (spr_band_d['sec_remaining'] > 300)], 'spread'),
    ('DISC_SPR_tight_fresh<=60', spr_band_d[spr_band_d['state_age_s'] <= 60], 'spread'),
    ('DISC_SPR_tight_fresh60_120', spr_band_d[(spr_band_d['state_age_s'] > 60) & (spr_band_d['state_age_s'] <= 120)], 'spread'),
    ('DISC_ML_band_stale>120', ml_band_d[ml_band_d['state_age_s'] > 120], 'ml'),
    ('DISC_ML_band_all', ml_band_d, 'ml'),
]:
    pr = stale_profile(df, kind, label)
    if pr:
        stale_profiles.append(pr)
out['stale_redteam'] = stale_profiles
print('\nstale red-team:')
for p in stale_profiles:
    print(f"{p['label']:36s} n={p['n']:4d} g={p['games']:3d} d={p['dates']:2d} hit={p['hit']:.4f} ask={p['ask']:.4f} "
          f"edge={p['edge_pp']:6.2f} p={p['p_game']:.4g} folds={p['folds']} topdate={p['top_date']}({p['top_date_share']}) "
          f"LOO[{p['loo_edge_min']},{p['loo_edge_max']}] topgame={p['top_game_share']}")

# ---------- 5) prior 80-95 base red-team splits (discovery + holdout) ----------
base_rt = []
for split, f_d, f_h in [
    ('all', lambda d: d, lambda d: d),
    ('fresh<=60', lambda d: d[d['state_age_s'] <= 60], lambda d: d[d['state_age_s'] <= 60]),
    ('fresh<=30', lambda d: d[d['state_age_s'] <= 30], lambda d: d[d['state_age_s'] <= 30]),
    ('stale>120', lambda d: d[d['state_age_s'] > 120], lambda d: d[d['state_age_s'] > 120]),
    ('width<=0.02', lambda d: d[d['width'] <= 0.02], lambda d: d[d['width'] <= 0.02]),
    ('width(0.02,0.04]', lambda d: d[(d['width'] > 0.02) & (d['width'] <= 0.04)],
     lambda d: d[(d['width'] > 0.02) & (d['width'] <= 0.04)]),
    ('one_rung_highest', None, None),
    ('one_rung_lowest', None, None),
]:
    for kind, band_d, band_h in [('SPR', spr_d[(spr_d['ya'] >= 0.80) & (spr_d['ya'] <= 0.95)],
                                  hq[(hq['series'] == 'KXNCAAMBSPREAD') & (hq['ya'] >= 0.80) & (hq['ya'] <= 0.95)]),
                                 ('ML', ml_d[(ml_d['ya'] >= 0.80) & (ml_d['ya'] <= 0.95)],
                                  hq[(hq['series'] == 'KXNCAAMBGAME') & (hq['ya'] >= 0.80) & (hq['ya'] <= 0.95)])]:
        if split == 'one_rung_highest':
            f_d = lambda d: d.sort_values(['event_id', 'observed_at', 'ya']).groupby(['event_id', 'observed_at'], as_index=False).tail(1)
            f_h = lambda d: d.sort_values(['event_id', 'observed_at', 'ya']).groupby(['event_id', 'observed_at'], as_index=False).tail(1)
        elif split == 'one_rung_lowest':
            f_d = lambda d: d.sort_values(['event_id', 'observed_at', 'ya']).groupby(['event_id', 'observed_at'], as_index=False).head(1)
            f_h = lambda d: d.sort_values(['event_id', 'observed_at', 'ya']).groupby(['event_id', 'observed_at'], as_index=False).head(1)
        sd = f_d(band_d)
        sh = f_h(band_h)
        md = cluster_metrics(sd, 'x', 'rt', 'spread' if kind == 'SPR' else 'ml')
        mh = cluster_metrics(sh, 'x', 'rt', 'spread' if kind == 'SPR' else 'ml')
        base_rt.append(dict(series=kind, split=split,
                            disc_n=(md['n'] if md else 0), disc_hit=(md['hit'] if md else None),
                            disc_ask=(md['ask'] if md else None), disc_edge_pp=(md['edge_pp'] if md else None),
                            disc_p=(md['p_game'] if md else None),
                            hold_n=(mh['n'] if mh else 0), hold_hit=(mh['hit'] if mh else None),
                            hold_ask=(mh['ask'] if mh else None), hold_edge_pp=(mh['edge_pp'] if mh else None),
                            hold_p=(mh['p_game'] if mh else None)))
out['prior_base_redteam'] = base_rt
print('\nprior 80-95 base red-team splits:')
for x in base_rt:
    print(f"{x['series']} {x['split']:18s} D n={x['disc_n']:4d} edge={x['disc_edge_pp']} | H n={x['hold_n']:4d} edge={x['hold_edge_pp']} p={x['hold_p']}")

json.dump(out, open(f'{HERE}/results/redteam_checks.json', 'w'), indent=1, default=str)
print('\nsaved redteam_checks.json')
