#!/usr/bin/env python3
"""GB-210: fit the deployable NBA_PROP_3PM_HYBRID parliament for live scoring.

Replays the Round 2 hybrid society walk-forward (same code path, same seeds) through every
pre-holdout era, then forms the next-era government exactly as run_hybrid_society would:
train = all eras except the last, validation (election) = last era. Saves the elected
64-agent parliament (neural agents + LightGBM/CatBoost members), vote weights and the
train-era imputation/standardisation so the live gate can score new rows.
Also scores the fresh Round 3 eras (20240, 20241) with the replayed parliament to confirm
the replay reproduces the recorded fresh-era predictions.
"""
import json, pickle, sys, time
from pathlib import Path
import numpy as np, pandas as pd, torch
BASE = Path('/workspace/bettor_society')
sys.path.insert(0, str(BASE))
import evolve_society_r2_gpu as E

def prep_stats(df_tr, feats):
    raw = df_tr[feats].to_numpy(dtype=np.float32)
    med = np.nanmedian(raw, axis=0)
    med = np.where(np.isnan(med), 0.0, med)
    imp = np.where(np.isnan(raw), med, raw)
    mu = imp.mean(axis=0)
    sd = np.where(imp.std(axis=0) < 1e-6, 1.0, imp.std(axis=0))
    return med, mu, sd

def prep(d, feats, med, mu, sd):
    raw = d[feats].to_numpy(dtype=np.float32)
    imp = np.where(np.isnan(raw), med, raw)
    std = np.clip((imp - mu) / sd, -5.0, 5.0)
    dev = E.DEVICE
    return (imp, torch.tensor(std, dtype=torch.float32, device=dev),
            torch.tensor(d['y'].to_numpy(dtype=np.float32), device=dev),
            torch.tensor(d['market_p'].to_numpy(dtype=np.float32), device=dev),
            torch.tensor(d['alt_hit_pos'].to_numpy(dtype=np.float32), device=dev),
            torch.tensor(d['alt_hit_neg'].to_numpy(dtype=np.float32), device=dev))

def train_trees_keep(X_tr, y_tr, feat_names):
    import lightgbm as lgb
    from catboost import CatBoostClassifier
    fams = [E.classify_feature(c) for c in feat_names]
    all_idx = list(range(len(feat_names)))
    mkt_min_idx = [i for i, f in enumerate(fams) if f in ('market_sharp', 'minutes_role', 'rest_travel_officials')]
    if len(mkt_min_idx) < 5: mkt_min_idx = all_idx
    match_form_idx = [i for i, f in enumerate(fams) if f in ('matchup_physicality', 'form_momentum', 'market_sharp')]
    if len(match_form_idx) < 5: match_form_idx = all_idx
    lgb_cfgs = [
        {'max_depth': 3, 'num_leaves': 7, 'learning_rate': 0.03, 'n_estimators': 140, 'colsample_bytree': 0.6, 'reg_lambda': 5.0, 'cols': all_idx},
        {'max_depth': 4, 'num_leaves': 15, 'learning_rate': 0.03, 'n_estimators': 160, 'colsample_bytree': 0.5, 'reg_lambda': 8.0, 'cols': all_idx},
        {'max_depth': 5, 'num_leaves': 23, 'learning_rate': 0.025, 'n_estimators': 180, 'colsample_bytree': 0.4, 'reg_lambda': 12.0, 'cols': all_idx},
        {'max_depth': 3, 'num_leaves': 7, 'learning_rate': 0.04, 'n_estimators': 120, 'colsample_bytree': 0.8, 'reg_lambda': 6.0, 'cols': mkt_min_idx},
        {'max_depth': 4, 'num_leaves': 12, 'learning_rate': 0.03, 'n_estimators': 140, 'colsample_bytree': 0.7, 'reg_lambda': 6.0, 'cols': match_form_idx},
        {'max_depth': 2, 'num_leaves': 4, 'learning_rate': 0.05, 'n_estimators': 160, 'colsample_bytree': 0.5, 'reg_lambda': 10.0, 'cols': all_idx},
    ]
    cb_cfgs = [
        {'depth': 4, 'iterations': 220, 'learning_rate': 0.035, 'l2_leaf_reg': 6.0, 'cols': all_idx},
        {'depth': 5, 'iterations': 240, 'learning_rate': 0.03, 'l2_leaf_reg': 10.0, 'cols': all_idx},
        {'depth': 6, 'iterations': 220, 'learning_rate': 0.025, 'l2_leaf_reg': 15.0, 'cols': all_idx},
        {'depth': 4, 'iterations': 200, 'learning_rate': 0.04, 'l2_leaf_reg': 8.0, 'cols': mkt_min_idx},
        {'depth': 4, 'iterations': 200, 'learning_rate': 0.04, 'l2_leaf_reg': 8.0, 'cols': match_form_idx},
        {'depth': 3, 'iterations': 260, 'learning_rate': 0.03, 'l2_leaf_reg': 12.0, 'cols': all_idx},
    ]
    models = []
    for i, cfg in enumerate(lgb_cfgs):
        clf = lgb.LGBMClassifier(max_depth=cfg['max_depth'], num_leaves=cfg['num_leaves'], learning_rate=cfg['learning_rate'],
            n_estimators=cfg['n_estimators'], colsample_bytree=cfg['colsample_bytree'], subsample=0.8, subsample_freq=1,
            reg_lambda=cfg['reg_lambda'], min_child_samples=40, random_state=100 + i, n_jobs=4, verbose=-1)
        clf.fit(X_tr[:, cfg['cols']], y_tr)
        models.append(('lgb', cfg['cols'], clf))
    for i, cfg in enumerate(cb_cfgs):
        cb = CatBoostClassifier(depth=cfg['depth'], iterations=cfg['iterations'], learning_rate=cfg['learning_rate'],
            l2_leaf_reg=cfg['l2_leaf_reg'], random_seed=200 + i, thread_count=4, verbose=0)
        cb.fit(X_tr[:, cfg['cols']], y_tr)
        models.append(('cb', cfg['cols'], cb))
    return models

def elect(society, df_tr, df_val, feats):
    med, mu, sd = prep_stats(df_tr, feats)
    Xtr_imp, Xtr, ytr, mptr, aptr, antr = prep(df_tr, feats, med, mu, sd)
    Xva_imp, Xva, yva, mpva, apva, anva = prep(df_val, feats, med, mu, sd)
    society.grow_up(Xtr, ytr, mptr, aptr, antr, steps=28)
    with torch.no_grad():
        pv_neural = society.forward_probs(Xva, mpva)
    models = train_trees_keep(Xtr_imp, df_tr['y'].to_numpy(dtype=np.int32), feats)
    pv_tree = torch.tensor(np.stack([m.predict_proba(Xva_imp[:, cols])[:, 1] for _, cols, m in models]), dtype=torch.float32, device=E.DEVICE)
    pv = torch.cat([pv_neural, pv_tree], dim=0)
    parties = [E.NEURAL_PARTIES[i // E.POP_PER_PARTY] for i in range(E.NEURAL_POP)] + ['GBDT_LIGHTGBM_GUILD'] * 6 + ['CATBOOST_ORDER_GUILD'] * 6
    with torch.no_grad():
        N = Xva.shape[0]
        preds = (pv >= 0.5).float()
        correct = (preds == yva.unsqueeze(0)).float()
        acc_all = correct.mean(dim=1)
        conf = torch.abs(pv - 0.5)
        k35 = max(10, int(0.35 * N))
        top_idx = torch.topk(conf, k=k35, dim=1).indices
        acc_35 = torch.gather(correct, 1, top_idx).mean(dim=1)
        alt_hit = torch.where(preds >= 0.5, apva.unsqueeze(0), anva.unsqueeze(0))
        alt_35 = torch.gather(alt_hit, 1, top_idx).mean(dim=1)
        brier = ((pv - yva.unsqueeze(0)) ** 2).mean(dim=1)
        mkt_brier = ((mpva - yva) ** 2).mean()
        brier_skill = (mkt_brier - brier) / torch.clamp(mkt_brier, min=0.05)
        pr = preds.mean(dim=1)
        collapse_pen = torch.where((pr < 0.05) | (pr > 0.95), 0.10, 0.0)
        fitness = 0.40 * acc_all + 0.35 * acc_35 + 0.20 * brier_skill + 0.15 * alt_35 - 0.25 * brier - collapse_pen
        order = torch.argsort(fitness, descending=True).tolist()
        parl, cnt = [], {}
        for idx in order:
            pn = parties[idx]
            if cnt.get(pn, 0) < 10:
                parl.append(idx); cnt[pn] = cnt.get(pn, 0) + 1
                if len(parl) >= 64: break
        sc = fitness[parl]
        w = torch.softmax((sc - sc.max()) * 20.0, dim=0).cpu().numpy()
    return dict(parl=parl, w=w, fitness=fitness, models=models, med=med, mu=mu, sd=sd, parties=parties, president=parties[order[0]])

def score(society, gov, df, feats):
    imp, X, _, mp, _, _ = prep(df, feats, gov['med'], gov['mu'], gov['sd'])
    with torch.no_grad():
        pn = society.forward_probs(X, mp)
    pt = torch.tensor(np.stack([m.predict_proba(imp[:, cols])[:, 1] for _, cols, m in gov['models']]), dtype=torch.float32, device=E.DEVICE)
    pall = torch.cat([pn, pt], dim=0)
    idx = torch.tensor(gov['parl'], device=E.DEVICE)
    w = torch.tensor(gov['w'], dtype=torch.float32, device=E.DEVICE)
    return (pall[idx] * w.unsqueeze(1)).sum(dim=0).cpu().numpy()

def main():
    t0 = time.time()
    name = 'NBA_PROP_3PM_HYBRID'
    man = json.load(open(BASE / 'data/manifest.json'))
    feats = man['NBA_PROP_3PM']['features']
    df = pd.read_parquet(BASE / 'data/NBA_PROP_3PM.parquet')
    eras = sorted(df['era'].unique().tolist())
    out = BASE / 'round3/deploy'
    out.mkdir(parents=True, exist_ok=True)
    society = E.NeuralBettorSocietyGPU(feats, seed=100 + abs(hash(name)) % 1000)
    # Replay the fresh-era run (era <= 20241, start_k = 2) to confirm reproducibility.
    dff = df[df.era <= 20241]
    ef = sorted(dff.era.unique().tolist())
    repro = {}
    for k in range(2, len(ef)):
        tr, va, te = ef[:k-1], ef[k-1], ef[k]
        gov = elect(society, dff[dff.era.isin(tr)], dff[dff.era == va], feats)
        p = score(society, gov, dff[dff.era == te], feats)
        repro[int(te)] = p.astype(np.float32)
        with torch.no_grad():
            society.reproduce(gov['fitness'][:E.NEURAL_POP])
        print('replay fresh test era', te, 'n', len(p), flush=True)
    rec = pd.read_parquet(BASE / 'round3/out/oos_NBA_PROP_3PM_HYBRID.parquet')
    chk = {}
    for e, p in repro.items():
        r = rec[rec.era == e]['p_parl'].to_numpy()
        chk[str(e)] = {'n': int(len(p)), 'n_rec': int(len(r)), 'max_abs_diff': float(np.max(np.abs(p - r))) if len(p) == len(r) else None,
                       'corr': float(np.corrcoef(p, r)[0, 1]) if len(p) == len(r) else None}
    print('REPRO', json.dumps(chk), flush=True)
    # Deployment: replay full history from a fresh society, then elect the next-era government.
    society = E.NeuralBettorSocietyGPU(feats, seed=100 + abs(hash(name)) % 1000)
    start_k = max(2, len(eras) - 8)
    for k in range(start_k, len(eras)):
        tr, va = eras[:k-1], eras[k-1]
        gov = elect(society, df[df.era.isin(tr)], df[df.era == va], feats)
        with torch.no_grad():
            society.reproduce(gov['fitness'][:E.NEURAL_POP])
        print('deploy replay era', eras[k], flush=True)
    gov = elect(society, df[df.era.isin(eras[:-1])], df[df.era == eras[-1]], feats)
    members = []
    soc = society
    for j, idx in enumerate(gov['parl']):
        if idx < E.NEURAL_POP:
            members.append({'kind': 'neural', 'party': gov['parties'][idx], 'w': float(gov['w'][j]),
                            'mask': soc.mask[idx].cpu().numpy(), 'W': soc.W[idx].cpu().numpy(), 'U': soc.U[idx].cpu().numpy(),
                            'V': soc.V[idx].cpu().numpy(), 'b': float(soc.b[idx].cpu()), 'alpha': float(soc.alpha[idx].cpu()),
                            'log_temp': float(soc.log_temp[idx].cpu())})
        else:
            kind, cols, m = gov['models'][idx - E.NEURAL_POP]
            members.append({'kind': kind, 'party': gov['parties'][idx], 'w': float(gov['w'][j]), 'cols': list(cols), 'model': m})
    art = {'version': 'gb210_nba_prop_3pm_hybrid_parl_v1', 'features': feats, 'med': gov['med'], 'mu': gov['mu'], 'sd': gov['sd'],
           'members': members, 'train_eras': [int(e) for e in eras[:-1]], 'election_era': int(eras[-1]),
           'president': gov['president'], 'party_counts': {p: sum(1 for m in members if m['party'] == p) for p in set(m['party'] for m in members)},
           'reproduction_check': chk, 'max_game_date': str(pd.to_datetime(df.game_date).max().date())}
    with open(out / 'nba_prop_3pm_hybrid_parl_v1.pkl', 'wb') as f:
        pickle.dump(art, f)
    # in-sample sanity on election era
    pe = score(society, gov, df[df.era == eras[-1]], feats)
    ye = df[df.era == eras[-1]]['y'].to_numpy()
    meta = {k: art[k] for k in ('version', 'train_eras', 'election_era', 'president', 'party_counts', 'reproduction_check', 'max_game_date')}
    meta['election_era_acc'] = float(np.mean((pe >= 0.5) == ye))
    meta['n_members'] = len(members)
    meta['tree_weight_share'] = float(sum(m['w'] for m in members if m['kind'] != 'neural'))
    meta['elapsed_s'] = round(time.time() - t0, 1)
    json.dump(meta, open(out / 'deploy_meta.json', 'w'), indent=2)
    print('META', json.dumps(meta), flush=True)

if __name__ == '__main__':
    main()
