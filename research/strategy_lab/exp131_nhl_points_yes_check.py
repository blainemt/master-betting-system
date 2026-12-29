#!/usr/bin/env python3
"""Exp 131 (SL-3, Dec 2 2026 ~3:30 PM PT): is NHL player-points YES specifically overpriced?  Verifies Blindspots note 2026-12-02_hp-pool-nhl-points-yes-overpriced.md (commit 309274da0).
PAPER / READ-ONLY / EXPLORATORY.  Reads research/mass_search/data/k_legs.parquet (never written), exp43 via lpe2_load (second, independent ask source), placed_Ab/Bb.json (read-only).
Per-leg r = y - ask - 0.07*ask*(1-ask) (continuous fee as specified; a ceil-to-cent fee is shown as a sensitivity).  Game-clustered bootstrap (games = k_legs `game`), B=2000, seed 131.
Windows: PRIMARY Nov 6-27; BARRED Nov 28-29 (shown apart, never used for any pick); early = Nov 6-16, late = Nov 17-27.  Saturated rows (model_p_raw>=0.999 or <=0.001) excluded.
Sections: 1 verify numbers; 2 family comparison with multiple-comparison count; 3 frozen offsets; 4 descriptive in-sample EV impact on the two Dec 2 tickets."""
import os, sys, json, math, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '..')); sys.path.insert(0, H)
from lpe_common import holdout_line
rng = np.random.default_rng(131); B = 2000; OUT = {}
K = pd.read_parquet(os.path.join(R, 'mass_search/data/k_legs.parquet'))
sat = (K.model_p_raw >= 0.999) | (K.model_p_raw <= 0.001)
OUT['saturation'] = dict(rows_total=int(len(K)), rows_saturated_by_raw_rule=int(sat.sum()), model_p_saturated_flag_rows=int(K.model_p_saturated.sum()), day_min=K.day.min(), day_max=K.day.max())
K = K[~sat].copy(); K['fee'] = 0.07 * K.ask * (1 - K.ask); K['r'] = K.y - K.ask - K.fee; K['gap'] = K.y - K.ask
K['feec'] = np.ceil(0.07 * K.ask * (1 - K.ask) * 100 - 1e-9) / 100; K['r_ceil'] = K.y - K.ask - K.feec
K['fam'] = K.league + '|' + K.family + '|' + K.side
def wn(d): return 'barred_nov28_29' if d in ('2026-11-28', '2026-11-29') else 'primary_nov06_27'
K['win'] = K.day.map(wn); K['half'] = np.where(K.day <= '2026-11-16', 'early_nov06_16', 'late_nov17_27')
def stat(S, col='r', B=B):
    if len(S) == 0: return None
    g = S.groupby('game').agg(s=(col, 'sum'), n=(col, 'size'), a=('ask', 'sum'), f=('fee', 'sum'), y=('y', 'sum')); s, n = g.s.values, g.n.values
    idx = rng.integers(0, len(g), (B, len(g))); bm = s[idx].sum(1) / n[idx].sum(1); m = s.sum() / n.sum()
    roi = s.sum() / (g.a.sum() + g.f.sum()); broi = s[idx].sum(1) / (g.a.values[idx].sum(1) + g.f.values[idx].sum(1))
    p = max(2 * min(float((bm >= 0).mean()), float((bm <= 0).mean())), 1 / B)
    return dict(n=int(len(S)), n_games=int(len(g)), n_days=int(S.day.nunique()), date_min=S.day.min(), date_max=S.day.max(), mean_ask=round(float(S.ask.mean()), 4), hit=round(float(S.y.mean()), 4),
                mean_r=round(float(m), 4), ci95=[round(float(x), 4) for x in np.percentile(bm, [2.5, 97.5])], roi_per_dollar=round(float(roi), 4), roi_ci95=[round(float(x), 4) for x in np.percentile(broi, [2.5, 97.5])],
                p_boot_two_sided=round(p, 4), too_short=bool(S.day.nunique() < 14), _bm=bm)
def clean(d): return {k: v for k, v in d.items() if k != '_bm'} if d else d
LO, HI = 0.50, 0.94
Y = K[(K.side == 'yes') & (K.ask >= LO) & (K.ask <= HI)]
NP = Y[(Y.league == 'nhl') & (Y.family == 'player_points')]
# ---- 1. verify the note's NHL points YES row
v = {}
v['note_claim'] = dict(n=1122, games=137, hit=0.545, ask=0.592, y_minus_ask_minus_fee=-0.067, ci=[-0.101, -0.034], roi=-0.118, window='Nov 6-29, ask .50-.94')
raw = pd.read_parquet(os.path.join(R, 'mass_search/data/k_legs.parquet')); raw['fee'] = 0.07 * raw.ask * (1 - raw.ask); raw['r'] = raw.y - raw.ask - raw.fee
rr = raw[(raw.side == 'yes') & (raw.ask >= LO) & (raw.ask <= HI) & (raw.league == 'nhl') & (raw.family == 'player_points')]
v['repro_note_no_saturation_exclusion_nov06_29'] = dict(n=int(len(rr)), games=int(rr.game.nunique()), hit=round(float(rr.y.mean()), 4), ask=round(float(rr.ask.mean()), 4), mean_r=round(float(rr.r.mean()), 4), roi=round(float(rr.r.sum() / (rr.ask + rr.fee).sum()), 4))
v['excl_saturated_nov06_29'] = clean(stat(NP, 'r'))
for w, S in NP.groupby('win'): v[f'excl_saturated|{w}'] = clean(stat(S, 'r'))
for h, S in NP[NP.win == 'primary_nov06_27'].groupby('half'): v[f'primary|{h}'] = clean(stat(S, 'r'))
v['primary_fee_ceil_sensitivity'] = dict(mean_r_ceil=round(float(NP[NP.win == 'primary_nov06_27'].r_ceil.mean()), 4))
P = NP[NP.win == 'primary_nov06_27']
for lab, S in (('ask_all_0.01-0.99', K[(K.side == 'yes') & (K.league == 'nhl')]), ('quote_age_le_15min', P[P.quote_age_min <= 15]), ('quote_age_gt_15min', P[P.quote_age_min > 15]),
               ('thr_1plus', P[P.threshold == 1]), ('thr_2plus', P[P.threshold == 2]), ('thr_3plus', P[P.threshold >= 3]), ('ask_.50-.65', P[P.ask < .65]), ('ask_.65-.80', P[(P.ask >= .65) & (P.ask < .80)]), ('ask_.80-.94', P[P.ask >= .80]),
               ('main_rungs', P[P.mtype == 'main']), ('alt_rungs', P[P.mtype == 'alt'])):
    s = stat(S, 'r', 1000); v[f'primary_cut|{lab}'] = clean(s)
v['model_calibration_primary'] = dict(mean_model_p=round(float(P.model_p.mean()), 4), hit=round(float(P.y.mean()), 4), mean_ask=round(float(P.ask.mean()), 4), share_model_p_below_ask=round(float((P.model_p < P.ask).mean()), 3))
OUT['1_verify_nhl_points_yes'] = v
# ---- 2. family comparison (k_legs): every (league,family,side) cell with n>=200 at ask .50-.94, primary and barred
fam = {}
cells = [f for f, S in K[(K.ask >= LO) & (K.ask <= HI)].groupby('fam') if len(S[S.win == 'primary_nov06_27']) >= 200]
OUT['2_family_cells_tested_m'] = dict(m=len(cells), cells=cells)
res = []
for f in cells:
    S = K[(K.fam == f) & (K.ask >= LO) & (K.ask <= HI)]
    s = stat(S[S.win == 'primary_nov06_27'], 'r', 1000); sb = stat(S[S.win == 'barred_nov28_29'], 'r', 1000)
    e = stat(S[(S.win == 'primary_nov06_27') & (S.half == 'early_nov06_16')], 'r', 500); l = stat(S[(S.win == 'primary_nov06_27') & (S.half == 'late_nov17_27')], 'r', 500)
    fam[f] = dict(primary=clean(s), barred_nov28_29=clean(sb) if sb and sb['n'] >= 30 else (dict(n=int(len(S[S.win == 'barred_nov28_29']))) if len(S[S.win == 'barred_nov28_29']) else None), early=clean(e) if e else None, late=clean(l) if l else None)
    res.append((f, s['p_boot_two_sided'], s['mean_r']))
# Holm over m cells
order = sorted(res, key=lambda x: x[1]); m = len(order); holm = {}; prev = 0
for i, (f, p, mr) in enumerate(order):
    adj = min(1.0, max(prev, (m - i) * p)); prev = adj; holm[f] = round(adj, 4)
for f in fam: fam[f]['holm_adj_p'] = holm[f]
rank = sorted(res, key=lambda x: x[2]); OUT['2_family_table_k_legs_ask_050_094_yes_and_no'] = fam
OUT['2_rank_by_mean_r_worst_first'] = [(f, round(mr, 4)) for f, p, mr in rank]
# differences NHL points YES vs other YES families (independent game sets -> independent bootstraps)
def diff(a, b):
    sa = stat(K[(K.fam == a) & (K.win == 'primary_nov06_27') & (K.ask >= LO) & (K.ask <= HI)], 'r', 3000); sb = stat(K[(K.fam == b) & (K.win == 'primary_nov06_27') & (K.ask >= LO) & (K.ask <= HI)], 'r', 3000)
    d = sa['_bm'] - rng.permutation(sb['_bm']); return dict(delta=round(float(sa['mean_r'] - sb['mean_r']), 4), ci95=[round(float(x), 4) for x in np.percentile(d, [2.5, 97.5])])
OUT['2_diff_vs_nhl_points_yes_primary'] = {b: diff('nhl|player_points|yes', b) for b in ('nba|player_points|yes', 'nba|player_assists|yes', 'nba|player_rebounds|yes', 'nba|player_threes|yes', 'nba|player_points_rebounds_assists|yes', 'nhl|player_points|no') if b in cells}
OUT['2_selection_caveat'] = dict(note='The note ranked families post hoc and chose the worst of m; the expected worst-of-m shortfall under no true differences is not zero. Holm-adjusted p reported per cell; the NHL-vs-NBA-points difference CI is the cleaner test.')
# ---- 2c. ask-band confound: is the NHL shortfall just the 0.50-0.65 ask band that NBA legs rarely occupy?
band = {}
YY = K[(K.side == 'yes') & (K.win == 'primary_nov06_27') & (K.ask >= LO) & (K.ask <= HI)]
YY = YY.assign(grp=np.where(YY.league == 'nhl', 'NHL points YES', np.where(YY.league == 'nba', 'NBA all prop YES (5 families)', 'NFL props YES')))
for g, S in YY.groupby('grp'):
    for lo, hi in ((0.50, 0.65), (0.65, 0.80), (0.80, 0.9401)):
        T_ = S[(S.ask >= lo) & (S.ask < hi)]
        if len(T_) >= 100:
            st = stat(T_, 'r', 1000); band[f'{g}|ask_{lo:.2f}-{min(hi, .94):.2f}'] = {k: st[k] for k in ('n', 'n_games', 'mean_ask', 'hit', 'mean_r', 'ci95')}
OUT['2c_ask_band_split_primary'] = band
a_ = stat(YY[(YY.grp == 'NHL points YES') & (YY.ask < 0.65)], 'r', 3000); b_ = stat(YY[(YY.grp == 'NBA all prop YES (5 families)') & (YY.ask < 0.65)], 'r', 3000)
d_ = a_['_bm'] - rng.permutation(b_['_bm']); OUT['2c_nhl_minus_nba_yes_ask_050_065'] = dict(delta=round(float(a_['mean_r'] - b_['mean_r']), 4), ci95=[round(float(x), 4) for x in np.percentile(d_, [2.5, 97.5])], n_nhl=a_['n'], n_nba=b_['n'])
# NHL other props: k_legs holds NHL points only. Use Exp 43 (S-2h, different ask source) for NHL assists/goals/saves and NHL points YES/NO.
import lpe2_load
E = lpe2_load.load(); E = E[E.binary & (E.a >= LO) & (E.a <= HI)].copy(); E['fee'] = 0.07 * E.a * (1 - E.a); E['r'] = E.y - E.a - E.fee
E['fam'] = E.lg + '|' + E.series + '|' + E.side; E['win'] = E.day.map(lambda d: 'barred_nov28_29' if d in ('2026-11-28', '2026-11-29') else 'one_look_nov30' if d == '2026-11-30' else 'primary_nov06_27')
def stat43(S, B=1000):
    g = S.groupby('gm').agg(s=('r', 'sum'), n=('r', 'size')); s, n = g.s.values, g.n.values; idx = rng.integers(0, len(g), (B, len(g))); bm = s[idx].sum(1) / n[idx].sum(1)
    return dict(n=int(len(S)), n_games=int(len(g)), n_days=int(S.day.nunique()), mean_ask=round(float(S.a.mean()), 4), hit=round(float(S.y.mean()), 4), mean_r=round(float(s.sum() / n.sum()), 4), ci95=[round(float(x), 4) for x in np.percentile(bm, [2.5, 97.5])])
x43 = {}
for f in sorted(E.fam.unique()):
    for w in ('primary_nov06_27', 'barred_nov28_29'):
        S = E[(E.fam == f) & (E.win == w)]
        if len(S) >= 100: x43[f'{f}|{w}'] = stat43(S)
OUT['2b_exp43_s2h_other_nhl_and_nba_families'] = x43
OUT['2b_note'] = 'k_legs has NO NHL prop other than points (checked: family value_counts for nhl = player_points only). NHL assists/goals/saves come only from Exp 43 (S-2h hourly candle, a different ask source than k_legs, ask .50-.94).'
# ---- 3. frozen offsets through Nov 29 (as instructed), all (league,family,side) cells with n>=100 at ask .50-.94
off = {}
for f, S in K[(K.ask >= LO) & (K.ask <= HI)].groupby('fam'):
    if len(S) >= 100:
        s = stat(S, 'gap', 1000); off[f] = dict(n=int(len(S)), n_games=int(S.game.nunique()), mean_y_minus_ask=s['mean_r'], ci95_game_cluster=s['ci95'], mean_r_after_fee=round(float(S.r.mean()), 4))
OUT['3_frozen_offsets_through_nov29'] = dict(window='2026-11-06..2026-11-29 (frozen as asked; the -0.03 trigger and the family are the Blindspots/user rule, nothing here was tuned on Nov 28-29)', ask_range=[LO, HI], saturated_excluded=True, offsets=off)
json.dump(dict(window='k_legs 2026-11-06..11-29', ask_range=[LO, HI], offsets=off), open(os.path.join(H, 'exp131_nhl_points_yes_offsets_frozen.json'), 'w'), indent=1, sort_keys=True)
# ---- 3b. power of the frozen forward rule (resample whole games from the Nov 6-27 NHL points YES legs; shift r to a target true mean)
Pn = NP[NP.win == 'primary_nov06_27']; gg = {g: x.r.values for g, x in Pn.groupby('game')}; gk = list(gg); pw = {}
def rule_hits(ng, target, reps=600, inner=400):
    base = Pn.r.mean(); hit = 0; flag_mean = 0
    for _ in range(reps):
        pick = rng.integers(0, len(gk), ng); arrs = [gg[gk[i]] + (target - base) for i in pick]; s = np.array([a.sum() for a in arrs]); n = np.array([len(a) for a in arrs], float)
        ib = rng.integers(0, ng, (inner, ng)); bm = s[ib].sum(1) / n[ib].sum(1); m = s.sum() / n.sum()
        hit += int(m < -0.03 and np.percentile(bm, 97.5) < 0)
    return hit / reps
games_per_day = float(Pn.game.nunique() / Pn.day.nunique()); exp_games_8d = int(round(8 * games_per_day * 0.6))
OUT['3b_forward_power'] = dict(note='P(rule FLAGS) vs the TRUE family mean r; whole games resampled from Nov 6-27 NHL points YES legs (122 games, 998 legs). Dec 2-9 will have fewer NHL games per night than the k_legs average (3 NHL games on Dec 2), so I show 25, 40 and 60 games.',
    games_per_day_in_k_legs=round(games_per_day, 2), power={f'{ng}_games|true_mean_r={t}': round(rule_hits(ng, t), 3) for ng in (25, 40, 60) for t in (-0.055, -0.03, 0.0)})
# ---- 4. descriptive EV impact on the two Dec 2 tickets (IN-SAMPLE: offsets estimated on Nov 6-29 data, no holdout)
FAM = {'KXNHLPTS': 'nhl|player_points|yes', 'KXNBAPTS': 'nba|player_points|yes', 'KXNBA3PT': 'nba|player_threes|yes', 'KXNBAREB': 'nba|player_rebounds|yes', 'KXNBAAST': 'nba|player_assists|yes', 'KXNBAPRA': 'nba|player_points_rebounds_assists|yes'}
T = {}
for tag in ('Ab', 'Bb'):
    a = json.load(open(os.path.join(R, 'live_snipe/dec02_hp', f'placed_{tag}.json'))); legs = a['legs']; mult = a['payout_if_win'] / a['stake_allin']
    asks = np.array([l.get('ask_at_place', l['live_ask']) for l in legs]); fams = [FAM.get(l['ticker'].split('-')[0]) for l in legs]
    o_all = np.array([off[f]['mean_y_minus_ask'] if f in off else 0.0 for f in fams]); nh = np.array([f == FAM['KXNHLPTS'] for f in fams])
    o_nhl = np.where(nh, off[FAM['KXNHLPTS']]['mean_y_minus_ask'], 0.0); lo, hi = off[FAM['KXNHLPTS']]['ci95_game_cluster']
    j = lambda p: float(np.prod(np.clip(p, 0.01, 0.99)))
    gb = {'lo': float(NP[NP.ask < 0.65].gap.mean()), 'hi': float(NP[(NP.ask >= 0.65)].gap.mean())}
    o_band = np.where(nh, np.where(asks < 0.65, gb['lo'], gb['hi']), 0.0)
    cal = np.array([l['cal_use'] for l in legs]); mod = np.array([l['model_p'] for l in legs])
    T[tag] = dict(n_legs=len(legs), n_nhl_points_yes=int(nh.sum()), nhl_legs=[(l['leg'], l['ask_at_place'] if 'ask_at_place' in l else l['live_ask']) for l, h in zip(legs, nh) if h], unmapped_families=[l['ticker'] for l, f in zip(legs, fams) if f is None],
        payout_over_allin=round(mult, 2), EV_at_ask=round(j(asks) * mult, 3), EV_nhl_points_offset_only=round(j(asks + o_nhl) * mult, 3), EV_nhl_offset_ci=[round(j(asks + np.where(nh, hi_, 0)) * mult, 3) for hi_ in (lo, hi)],
        EV_nhl_band_offset=round(j(asks + o_band) * mult, 3), nhl_band_gap_offsets={k: round(v, 4) for k, v in gb.items()}, EV_at_live_ask_as_in_note=round(float(np.prod([l['live_ask'] for l in legs])) * mult, 3), EV_all_family_offsets=round(j(asks + o_all) * mult, 3), EV_stored_cal=round(j(cal) * mult, 3), EV_model_p=round(j(mod) * mult, 3), stored_cal_EV_in_record=a.get('cal_EV_filled'), mean_model_p_minus_ask_on_nhl_legs=round(float((mod - asks)[nh].mean()), 3),
        share_nhl_legs_model_below_ask=round(float((mod[nh] < asks[nh]).mean()), 2), note='IN-SAMPLE descriptive. Legs treated as independent (the note and Exp 94/103 say that is roughly right for ask-product hit rates on same-game sets). Offsets include only the Nov 6-29 sample; not a forecast.')
OUT['4_dec02_ticket_ev_descriptive_in_sample'] = T
json.dump(OUT, open(os.path.join(H, 'exp131_nhl_points_yes_check_results.json'), 'w'), indent=1, default=str)
for k in ('saturation', '1_verify_nhl_points_yes', '2_family_cells_tested_m', '2_rank_by_mean_r_worst_first', '2_diff_vs_nhl_points_yes_primary', '2c_ask_band_split_primary', '2c_nhl_minus_nba_yes_ask_050_065', '3b_forward_power', '2b_exp43_s2h_other_nhl_and_nba_families', '4_dec02_ticket_ev_descriptive_in_sample'): print(k, json.dumps(OUT[k], default=str)[:5000]); print()
