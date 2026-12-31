#!/usr/bin/env python3
"""GB200-002 R3 — red-team diagnostics (new checks, not new filter variants).

Adds checks not done in R2 redteam:
  - cluster ICC / design effect & effective sample size for the 0.98 and 97+ pockets
  - point-in-time n_tickets availability from real_legs_preholdout.jsonl
  - multi-season NBA 97-99c descriptive base rates from fs_parlay_legs (NO ROI/EDGE claim;
    zero-vig translated_main_fair disclaimer)
  - Kalshi 85-95 NBA tick calibration (descriptive)
  - cross-check of T1 NBA sweep ledgers in outputs/
  - holdout composition / leave-one-ticket-out for R3 focal rules
"""
import glob
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

import r3_defs as D

ROOT = D.ROOT
OUT = ROOT / 'research/freebuff_runs/gb200_002_nba_nearlocks_refill3'
MAN = json.load(open(OUT / 'r3_frozen_manifest.json'))

nba = D.load_nba()
disc, hold = D.split_disc_hold(nba)
AD = dict(D.base_atoms(disc))
AD.update(D.r3_atoms(disc))
AH = dict(D.base_atoms(hold))
AH.update(D.r3_atoms(hold))


def cluster_p(sub, key):
    if len(sub) < 2:
        return 1.0
    r = sub['hit'].to_numpy(float) - sub['price'].to_numpy(float)
    n = len(r)
    mu = r.mean()
    u = pd.Series(r - mu).groupby(sub[key].to_numpy()).sum().to_numpy()
    G = len(u)
    if G < 2:
        return 1.0
    var = (G / (G - 1)) * float(np.sum(u * u)) / (n * n)
    if var <= 1e-18:
        return 0.0 if mu > 0 else 1.0
    t = mu / np.sqrt(var)
    return float(stats.t.sf(t, df=G - 1))


def stats_for(sub):
    n = len(sub)
    if n == 0:
        return dict(n=0, hits=0, hit=None, price=None, edge=None, wilson_lo=None,
                    p_edge_game=None, p_edge_date=None, p_edge_ticket=None,
                    p_edge_cons=None, n_games=0, n_dates=0, n_tickets=0)
    k = int(sub['hit'].sum())
    hit = k / n
    price = float(sub['price'].mean())
    wlo, _ = D.wilson(k, n)
    pg = cluster_p(sub, 'game_key')
    pd_ = cluster_p(sub, 'placed_date')
    pt = cluster_p(sub, 'ticket')
    pb = float(stats.binom.sf(k - 1, n, min(max(price, 1e-9), 1 - 1e-9))) if k > 0 else 1.0
    return dict(n=n, hits=k, hit=round(hit, 6), price=round(price, 6),
                edge=round(hit - price, 6), wilson_lo=round(wlo, 6),
                p_edge_game=round(pg, 6), p_edge_date=round(pd_, 6),
                p_edge_ticket=round(pt, 6), p_edge_binom=round(pb, 6),
                p_edge_cons=round(max(pg, pd_, pb), 6),
                n_games=int(sub['game_key'].nunique()),
                n_dates=int(sub['placed_date'].nunique()),
                n_tickets=int(sub['ticket'].nunique()))


def concentration(sub, key):
    n = len(sub)
    if n == 0:
        return {}
    vc = sub[key].value_counts()
    top = vc.index[0]
    out = dict(top_key=str(top), top_share=round(float(vc.iloc[0]) / n, 4),
               n_groups=int(len(vc)))
    rest = sub[sub[key] != top]
    if len(rest) > 0:
        out.update(drop_top_n=int(len(rest)),
                   drop_top_hit=round(float(rest['hit'].mean()), 6),
                   drop_top_price=round(float(rest['price'].mean()), 6))
    return out


def icc_hit(sub, key):
    g = sub.groupby(key)['hit']
    sizes = g.size()
    G = len(sizes)
    n = len(sub)
    if G < 2 or n <= G:
        return dict(icc=None, neff=None, G=G, m0=None)
    grand = sub['hit'].mean()
    means = g.mean()
    ssb = float((sizes * (means - grand) ** 2).sum())
    ssw = float(((sub['hit'] - sub.groupby(key)['hit'].transform('mean')) ** 2).sum())
    msb = ssb / (G - 1)
    msw = ssw / (n - G)
    m0 = (n - float((sizes ** 2).sum()) / n) / (G - 1)
    den = msb + (m0 - 1) * msw
    icc = (msb - msw) / den if den > 0 else 0.0
    icc = min(max(icc, 0.0), 1.0)
    deff = 1 + (m0 - 1) * icc
    return dict(icc=round(float(icc), 4), neff=round(float(n / deff), 2),
                deff=round(float(deff), 3), G=int(G), m0=round(float(m0), 2))


# ---------------- 1. focal rule details ----------------
focal = [
    'price==0.98',
    'price_band[0.98,0.99)',
    'price==0.99',
    'price>=0.97',
    'price==0.96',
    'price==0.95',
    'n_tickets>=3 & model_p>=0.95',
    'confirm_score>=3 & l10_minus_season>=1',
    'ticket_is_max_price & price_band[0.95,0.97)',
    'price>=0.975 & game_hi_other>=3 & live=False',
    'price>=0.97 & price_below_game_max & base_l5_min>=28',
    'model_p>=0.98',
    'cal_p>=0.97',
    'prot=True & price>=0.97',
]
focal_out = {}
for rule in focal:
    dm = D.eval_rule(AD, rule)
    hm = D.eval_rule(AH, rule)
    sd = disc[dm].reset_index(drop=True)
    sh = hold[hm].reset_index(drop=True)
    item = dict(rule=rule, disc=stats_for(sd), hold=stats_for(sh))
    item['disc_conc'] = dict(
        date=concentration(sd, 'placed_date'),
        game=concentration(sd, 'game_key'),
        ticket=concentration(sd, 'ticket'),
    )
    item['hold_conc'] = dict(
        date=concentration(sh, 'placed_date'),
        game=concentration(sh, 'game_key'),
        ticket=concentration(sh, 'ticket'),
    )
    item['icc'] = dict(
        disc_game=icc_hit(sd, 'game_key'),
        disc_ticket=icc_hit(sd, 'ticket'),
        hold_game=icc_hit(sh, 'game_key'),
        hold_ticket=icc_hit(sh, 'ticket'),
        combined_game=icc_hit(pd.concat([sd, sh], ignore_index=True), 'game_key'),
        combined_ticket=icc_hit(pd.concat([sd, sh], ignore_index=True), 'ticket'),
    )
    # holdout market mix
    if len(sh):
        mix = sh.groupby('mtype2').agg(n=('hit', 'size'), hits=('hit', 'sum'),
                                       price=('price', 'mean'))
        item['hold_mix'] = {k: dict(n=int(v['n']), hits=int(v['hits']),
                                    hit=round(v['hits'] / v['n'], 4),
                                    price=round(float(v['price']), 4))
                            for k, v in mix.iterrows()}
    # holdout leave-one-ticket-out edge range
    if len(sh) >= 2:
        lots = []
        for tix in sh['ticket'].unique():
            r = sh[sh['ticket'] != tix]
            if len(r):
                lots.append(round(float(r['hit'].mean() - r['price'].mean()), 4))
        if lots:
            item['hold_loto_edge_min'] = min(lots)
            item['hold_loto_edge_max'] = max(lots)
        else:
            item['hold_loto_edge_min'] = None
            item['hold_loto_edge_max'] = None
    focal_out[rule] = item

# ---------------- 2. point-in-time n_tickets provenance ----------------
pt_rows = [json.loads(l) for l in open(D.INP / 'real_legs_preholdout.jsonl')]
pj = pd.DataFrame(pt_rows)
pj = pj[pj['sport'] == 'nba'].copy()
pj['placed_ts'] = pd.to_datetime(pj['placed'], utc=True, format='ISO8601')
pj = pj.drop_duplicates(['combo', 'ticker', 'side'])
ticket_times = pj.groupby(['ticker', 'side'])['placed_ts'].apply(lambda s: sorted(set(s)))

disc['_placed_ts'] = pd.to_datetime(disc['placed'], utc=True, format='ISO8601')
key = list(zip(disc['market_ticker'], disc['side']))
disc['_total_combos'] = [len(ticket_times.get(k, [])) for k in key]
disc['_pt_combos'] = [sum(1 for t in ticket_times.get(k, []) if t <= pt)
                      for k, pt in zip(key, disc['_placed_ts'])]
disc['_matched'] = disc['_total_combos'] > 0
m = disc[['n_tickets', '_total_combos', '_pt_combos', '_matched']].copy()
prov = dict(
    matched_rows=int(m['_matched'].sum()),
    unmatched_rows=int((~m['_matched']).sum()),
    n_tickets_matches_total_share=round(float((m.loc[m['_matched'], 'n_tickets'] ==
                                              m.loc[m['_matched'], '_total_combos']).mean()), 4),
    mean_n_tickets_matched=round(float(m.loc[m['_matched'], 'n_tickets'].mean()), 3),
    mean_total_combos_matched=round(float(m.loc[m['_matched'], '_total_combos'].mean()), 3),
    mean_point_in_time_combos_matched=round(float(m.loc[m['_matched'], '_pt_combos'].mean()), 3),
)
rmask = D.eval_rule(AD, 'n_tickets>=3 & model_p>=0.95')
rule_rows = disc[rmask]
prov['rule_n_tickets3_model95'] = dict(
    n=int(len(rule_rows)),
    n_total_ge3=int((rule_rows['_total_combos'] >= 3).sum()),
    n_point_in_time_ge3=int((rule_rows['_pt_combos'] >= 3).sum()),
    n_point_in_time_eq2=int((rule_rows['_pt_combos'] == 2).sum()),
    n_point_in_time_eq1=int((rule_rows['_pt_combos'] == 1).sum()),
    n_point_in_time_ge3_hits=int(rule_rows.loc[rule_rows['_pt_combos'] >= 3, 'hit'].sum()),
    hit_all=round(float(rule_rows['hit'].mean()), 4),
)
# evaluate same rule using point-in-time count>=3 on discovery (diagnostic only)
pt_mask = rmask & (disc['_pt_combos'].to_numpy() >= 3)
s_pt = stats_for(disc[pt_mask].reset_index(drop=True))
prov['rule_point_in_time_ge3_eval_disc'] = s_pt
prov['note'] = ('real_legs_preholdout.jsonl covers only pre-holdout dates (no holdout rows). '
                'Point-in-time combo count = distinct tickets containing ticker+side with '
                'placed time <= this leg placed time. n_tickets may embed later tickets; '
                'if point-in-time count loses most rows, the rule is not deployable as stated.')

# ---------------- 3. multi-season NBA 97-99c descriptive base rates (NO ROI CLAIMS) ----------------
fs = pd.read_parquet(D.INP / 'fs_parlay_legs.parquet',
                     columns=['sport', 'season', 'price_source', 'ask', 'hit', 'market', 'date'])
fn = fs[fs['sport'] == 'NBA'].copy()
fn['ask'] = pd.to_numeric(fn['ask'], errors='coerce')
fn['hit'] = pd.to_numeric(fn['hit'], errors='coerce')
fn = fn[fn['ask'].notna() & fn['hit'].notna()]
fs_rows = []
for lo, hi, label in [(0.95, 0.96, '0.95'), (0.96, 0.97, '0.96'), (0.97, 0.98, '0.97'),
                      (0.98, 0.99, '0.98'), (0.99, 1.001, '0.99')]:
    x = fn[(fn['ask'] >= lo - 1e-9) & (fn['ask'] < hi - 1e-9)]
    if len(x):
        fs_rows.append(dict(band=label, n=int(len(x)), hit=round(float(x['hit'].mean()), 4),
                            ask=round(float(x['ask'].mean()), 4),
                            edge=round(float(x['hit'].mean() - x['ask'].mean()), 4),
                            seasons=int(x['season'].nunique())))
fs_season = []
for season, g in fn[fn['ask'] >= 0.97].groupby('season'):
    fs_season.append(dict(season=season, n=int(len(g)), hit=round(float(g['hit'].mean()), 4),
                          ask=round(float(g['ask'].mean()), 4),
                          edge=round(float(g['hit'].mean() - g['ask'].mean()), 4)))
fs_src = fn[fn['ask'] >= 0.97].groupby('price_source').agg(
    n=('hit', 'size'), hit=('hit', 'mean'), ask=('ask', 'mean')).reset_index()
fs_out = dict(
    disclaimer=('fs_parlay_legs NBA price_source is 99.99% translated_main_fair (fair==ask, zero-vig). '
                'These are DESCRIPTIVE hit-rate calibration rows only. NO ROI, NO EDGE claim, '
                'and not usable as a taker/maker edge per CoS-064 guardrail.'),
    band_rows=fs_rows, season_rows=fs_season,
    by_source=[dict(price_source=str(r['price_source']), n=int(r['n']),
                    hit=round(float(r['hit']), 4), ask=round(float(r['ask']), 4))
               for _, r in fs_src.iterrows()],
)

# ---------------- 4. Kalshi 85-95 NBA tick calibration (descriptive) ----------------
kk = pd.read_csv(D.INP / 'kalshi_legs_85_95.csv.gz')
kn = kk[kk['sport'] == 'NBA'].copy()
kn['hit'] = pd.to_numeric(kn['outcome_hit'], errors='coerce')
kn['ask'] = pd.to_numeric(kn['ask'], errors='coerce')
kn['bid'] = pd.to_numeric(kn['bid'], errors='coerce')
kal_rows = []
for ask_val, g in kn.groupby('ask'):
    kal_rows.append(dict(ask=round(float(ask_val), 2), n=int(len(g)),
                         hit=round(float(g['hit'].mean()), 4),
                         bid=round(float(g['bid'].mean()), 4),
                         mid=round(float(((g['bid'] + g['ask']) / 2).mean()), 4),
                         edge_vs_ask=round(float(g['hit'].mean() - g['ask'].mean()), 4),
                         edge_vs_mid=round(float(g['hit'].mean() - ((g['bid'] + g['ask']) / 2).mean()), 4)))
kal_out = dict(n=int(len(kn)), dates=int(kn['date'].nunique()),
               max_ask=float(kn['ask'].max()),
               note=('NBA-only 85-95c quote universe, 55 dates, no holdout rows. '
                     'A_band R2 already reported that most overpricing vs ask is bid-ask spread cost; '
                     'table is descriptive only, no new filter variants.'),
               ticks=kal_rows)

# ---------------- 5. T1 NBA sweep ledger cross-check ----------------
led_files = (sorted(glob.glob(str(ROOT / 'research/gb200_zero_miss/outputs/agent37/wave*/**/ledger_T1_NBA_w*.csv'),
                              recursive=True))
             + sorted(glob.glob(str(ROOT / 'research/gb200_zero_miss/outputs/runpod/T1_NBA_w*/ledger_T1_NBA_w*.csv'))))
frames = []
for f in led_files:
    try:
        d_ = pd.read_csv(f, usecols=lambda c: c in (
            'src', 'cell', 'n_disc', 'hit_disc', 'price_disc', 'disc_pass',
            'bh_pass', 'candidate', 'conf_edge'))
    except Exception:
        continue
    if 'candidate' in d_:
        frames.append(d_)
if frames:
    allc = pd.concat(frames, ignore_index=True)
    t1 = dict(
        ledger_files=len(led_files), cells=int(len(allc)),
        by_src={str(k): dict(cells=int(len(v)), disc_pass=int(v['disc_pass'].sum() if 'disc_pass' in v else 0),
                             candidates=int(v['candidate'].sum()))
                for k, v in allc.groupby('src')},
        note=('T1 NBA sweeps in outputs/ use fs_parlay_legs (hist, zero-vig translated_main_fair, '
              'no ROI/edge claim allowed), real_legs_preholdout (pre-holdout) and kalshi85_95. '
              'No real-source or kalshi85 source T1 NBA cell reached candidate status (0 candidates); '
              'hist candidate counts are synthetic-fair descriptive screens only. '
              'No T1 NBA real/kalshi candidate exists to re-score on holdout.'),
    )
else:
    t1 = dict(ledger_files=len(led_files), cells=0)

# ---------------- 6. candidate pool independence (unique holdout leg sets) ----------------
cand_rules = MAN['candidate_rules'] + MAN['new_reference_rules']
sets = {}
for r in cand_rules:
    hm = D.eval_rule(AH, r)
    sets[r] = hm.tobytes()
uniq = len(set(sets.values()))
# group candidates by identical holdout row set
from collections import defaultdict
groups = defaultdict(list)
for r, b in sets.items():
    groups[b].append(r)
cand_pool = dict(
    rules_considered=len(cand_rules),
    distinct_holdout_row_sets=uniq,
    largest_shared_holdout_groups=[dict(n_rules=len(v), example=v[0]) for v in
                                   sorted(groups.values(), key=len, reverse=True)[:8]],
)

# ---------------- 7. new candidate holdout composition / not-confirmed detail ----------------
hold_rule_mix = {}
for r in ['price>=0.975 & game_hi_other>=3 & live=False',
          'price>=0.97 & price_below_game_max & base_l5_min>=28',
          'price==0.96', 'n_tickets>=3 & model_p>=0.95']:
    hm = D.eval_rule(AH, r)
    sh = hold[hm]
    hold_rule_mix[r] = dict(
        n=int(len(sh)),
        rows=[dict(date=str(x['placed_date']), game=str(x['game_key']), ticket=str(x['ticket']),
                   mtype2=str(x['mtype2']), price=float(x['price']),
                   model_p=(None if pd.isna(x['model_p']) else round(float(x['model_p']), 4)),
                   n_tickets=int(x['n_tickets']), hit=int(x['hit']))
              for _, x in sh.iterrows()],
    )

out = dict(
    focal_rules=focal_out,
    n_tickets_provenance=prov,
    fs_multiseason_descriptive=fs_out,
    kalshi_85_95_descriptive=kal_out,
    t1_nba_sweep_crosscheck=t1,
    candidate_pool_independence=cand_pool,
    holdout_rule_rows=hold_rule_mix,
)
with open(OUT / 'r3_redteam.json', 'w') as f:
    json.dump(out, f, indent=1, default=str)

print('focal rules done:', len(focal_out))
print('n_tickets provenance:', json.dumps({k: v for k, v in prov.items() if k != 'note'}, default=str)[:700])
print('fs descriptive 0.97+:', [(r['band'], r['n'], r['hit'], r['ask']) for r in fs_rows])
print('kalshi ticks:', [(r['ask'], r['n'], r['hit'], r['mid']) for r in kal_rows])
print('T1:', t1.get('by_src'))
print('candidate pool:', {k: v for k, v in cand_pool.items() if k != 'largest_shared_holdout_groups'})
print('icc 0.98:', focal_out['price==0.98']['icc'])
print('icc 97+: hold game', focal_out['price>=0.97']['icc']['hold_game'],
      'hold ticket', focal_out['price>=0.97']['icc']['hold_ticket'])
