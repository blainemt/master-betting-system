#!/usr/bin/env python3
"""Exp 267/268 post-hoc (NOT in the locked spec; descriptive, 4 cells): realized residual sd (final - Kalshi fit) AGREE vs SPLIT, totals and spreads. -> exp267_posthoc_resid.json"""
import os, sys, json
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np, pandas as pd
import exp267_book_agree as B
E = json.load(open(B.LF))['events']; tags, _ = B.sbr_tags()
g = pd.read_parquet(os.path.join(B.E65.ROOT, 'data', 'cbb', 'games.parquet'), columns=['game_id', 'final', 'home_score', 'away_score']); g = g[g.final == True]
sc = {str(int(r.game_id)): (r.home_score, r.away_score) for r in g.itertuples()}; out = {}
for k, mk in (('total', 'totals'), ('spread', 'spread')):
    R = {'AGREE': [], 'SPLIT': []}
    for code, e in E.items():
        t = tags.get((mk, str(e.get('game_id'))))
        if k not in e or not t or t['tag'] not in R or str(e.get('game_id')) not in sc: continue
        h, a = sc[str(e['game_id'])]
        if k == 'total': R[t['tag']].append(h + a - e[k]['T'])
        else: fh = code.endswith(e[k]['fav']); R[t['tag']].append(((h - a) if fh else (a - h)) - e[k]['S'])
    rng = np.random.default_rng(20261209); A, S = np.array(R['AGREE']), np.array(R['SPLIT'])
    bs = [rng.choice(A, len(A)).std() - rng.choice(S, len(S)).std() for _ in range(2000)]
    out[k] = dict(n_agree=len(A), n_split=len(S), resid_sd_agree=round(float(A.std()), 2), resid_sd_split=round(float(S.std()), 2), diff=round(float(A.std() - S.std()), 2), CI95=[round(float(np.percentile(bs, 2.5)), 2), round(float(np.percentile(bs, 97.5)), 2)], mean_agree=round(float(A.mean()), 2), mean_split=round(float(S.mean()), 2))
json.dump(out, open(os.path.join(H, 'exp267_posthoc_resid.json'), 'w'), indent=1); print(json.dumps(out, indent=1))
