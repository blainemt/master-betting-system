#!/usr/bin/env python3
"""Exp 223 V-292b: IDEA-292/226 cushion legs split conference vs non-conference (spec exp223_SPEC.md). PAPER, read-only.
Reuses exp221_forward.legs292/arm_stats/log_rows/results unchanged. Conference flag = Scout #230: games.parquet home_conference == away_conference.
  python3 exp223_idea292b.py retro    descriptive split of the Dec 3-8 cushion legs (cannot pass) -> exp223_idea292b_retro_results.json
  python3 exp223_idea292b.py ledger   forward arms, legdate >= 2026-12-09, one state row per run in exp223_idea292b_log.jsonl
"""
import os, sys, json, datetime
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np, pandas as pd
import exp217_lib as L, exp218_lib as M, exp221_lib as Z, exp221_forward as F
ROOT = L.ROOT
def conf_map():
    g = pd.read_parquet(os.path.join(ROOT, 'data', 'cbb', 'games.parquet')); s = pd.read_parquet(os.path.join(ROOT, 'data', 'cbb', 'schedule_2027.parquet'))
    g['game_id'] = g.game_id.astype(str); s['game_id'] = s.game_id.astype(str)
    c = {r.game_id: bool(pd.notna(r.home_conference) and r.home_conference == r.away_conference) for r in g.itertuples()}
    x = {r.game_id: bool(r.conference_competition) for r in s.itertuples()}
    return c, x
def split_legs(d, q, cm):
    gid = dict(zip(d.ticker, d.game_id)); q = q.copy(); q['game_id'] = [gid.get(t) for t in q.ticker]
    q['grp'] = [None if g not in cm else ('conference' if cm[g] else 'nonconf') for g in q.game_id]
    return q
def per_group(q):
    o = {}
    for gname in ('conference', 'nonconf'):
        x = q[q.grp == gname]
        if len(x) == 0: o[gname] = dict(dog_n=0, fav_n=0); continue
        a, _ = F.arm_stats(x); o[gname] = a
    return o
def retro():
    cm, xm = conf_map(); sp, _ = Z.book_cbb(); out = dict(ts=F.now_pt(), note='descriptive retro, cannot pass')
    parts = []
    for lab, (a, b, sc) in {'dec3_7': ('2026-12-03', '2026-12-07', False), 'dec8_scout': ('2026-12-08', '2026-12-08', True)}.items():
        tr, v = Z.load_feat_tr(a, b, scout_dec8=sc); d = tr[(tr.sport == 'cbb') & (tr.fam == 'spread')].copy(); d['home_spread'] = np.nan
        q, cov = F.legs292(d, sp); q = split_legs(d, q, cm); parts.append(q)
        gids = set(d.game_id); out[lab] = dict(cushion_legs=int(len(q)), no_group=int(q.grp.isna().sum()), flag_agree_with_schedule=dict(
            games=int(sum(1 for g in gids if g in cm and g in xm)), agree=int(sum(1 for g in gids if g in cm and g in xm and cm[g] == xm[g]))))
    q = pd.concat(parts, ignore_index=True); q1 = q[(q.legdate >= '2026-12-03')]
    out['pooled_dec3_8_primary_abs_s_lt_5'] = per_group(q1[q1.abs_s < 5]); out['pooled_dec3_7_only_primary'] = per_group(q[(q.legdate <= '2026-12-07') & (q.abs_s < 5)])
    out['all_cushion_legs_by_group'] = {g: int((q.grp == g).sum()) for g in ('conference', 'nonconf')}
    out['all_primary_by_group_class'] = {f'{g}|{c}': int(n) for (g, c), n in q[q.abs_s < 5].groupby(['grp', 'cls']).size().items()}
    json.dump(out, open(os.path.join(H, 'exp223_idea292b_retro_results.json'), 'w'), indent=1, default=float); print(json.dumps(out, indent=1, default=float))
def ledger():
    cm, _ = conf_map(); sp, _ = Z.book_cbb(); last = F.log_rows(F.D9); res, cp = F.results(); d0 = F.to_df(last, res)
    d0 = d0[(d0.sport == 'cbb') & (d0.fam == 'spread')] if len(d0) else d0
    state = dict(ts=F.now_pt(), idea='292b', n_cbb_spread_pool_legs=int(len(d0)))
    if len(d0):
        F.settle_public([t for t, tp in zip(d0.ticker, d0.tip) if tp and tp < F.now_pt() and t not in res], res, cp); d0 = F.to_df(last, res); d0 = d0[(d0.sport == 'cbb') & (d0.fam == 'spread')]
    ds = F.settled(d0) if len(d0) else d0
    q, cov = F.legs292(ds.assign(home_spread=np.nan) if len(ds) else ds, sp) if len(ds) else (pd.DataFrame(), {})
    state['classification_coverage'] = cov; arms = {}
    if len(q):
        q = split_legs(ds, q, cm); pg = {}
        for g in ('conference', 'nonconf'):
            x = q[q.grp == g]
            if len(x) == 0: pg[g] = dict(dog_n=0, fav_n=0); continue
            a, _ = F.arm_stats(x); pg[g] = a
        ps = {g: (pg[g].get('dog_minus_fav_e') or {}).get('p_one_sided_gt0', 1.0) for g in pg}; s = sorted(ps.items(), key=lambda kv: kv[1]); hp = {}; prev = 0.0
        for i, (k, v) in enumerate(s): a_ = min(1.0, max(prev, (2 - i) * v)); hp[k] = round(a_, 4); prev = a_
        for g, a in pg.items():
            gp = a.get('dog_minus_fav_e')
            if a['dog_n'] >= 100 and a['fav_n'] >= 100 and a['dates'] >= 14 and gp:
                lf = os.path.join(H, f'exp223_idea292b_LOOK_{g}.json')
                if os.path.exists(lf): a['verdict'] = 'LOOK ALREADY TAKEN; refuse second look'
                else:
                    v = 'PASS' if gp['gap_pp'] >= 5 and gp['CI95_pp'][0] > 0 and hp[g] < 0.05 else ('KILL' if gp['CI95_pp'][1] < 0 else 'INCONCLUSIVE')
                    a['verdict'] = v; a['holm_adj_p'] = hp[g]; json.dump(dict(ts=F.now_pt(), arm=g, verdict=v, result=a, holm_adj_p=hp), open(lf, 'w'), indent=1, default=float)
            else: a['verdict'] = f"NO LOOK (dog {a['dog_n']} / fav {a['fav_n']} / dates {a.get('dates', 0)}; trigger 100 / 100 / 14)"
            arms[g] = a
        if all((pg[g].get('dog_minus_fav_e') for g in pg)): state['gap_diff_nonconf_minus_conf_pp'] = round(pg['nonconf']['dog_minus_fav_e']['gap_pp'] - pg['conference']['dog_minus_fav_e']['gap_pp'], 2)
    state['arms'] = arms
    open(os.path.join(H, 'exp223_idea292b_log.jsonl'), 'a').write(json.dumps(state, default=float) + '\n'); print(json.dumps(state, default=float, indent=1))
if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'retro': retro()
    elif cmd == 'ledger': ledger()
    else: print(__doc__)
