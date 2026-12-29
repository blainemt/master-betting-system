import sys, json, resource
sys.path.insert(0, 'research/freebuff_runs')
import numpy as np
import xres_live_2136465547822838217_stick_or_switch_gate as g

delta_ref = g.load_delta_control_reference()
fav, audit = g.load_favored_f1f2()
ctrl_daily = g.daily_arm_metrics(fav, "p_model")
parts = []; series = {}
for vname, spec in g.SELECTION_VARIANTS.items():
    mask = spec["fn"](fav).fillna(False).astype(bool)
    sub = fav[mask]
    if len(sub) == 0:
        continue
    vd = g.daily_arm_metrics(sub, "p_model")
    j = ctrl_daily.join(vd, lsuffix="_ctrl", rsuffix="_var", how="inner").sort_index()
    if len(j) == 0:
        continue
    d = (j["roi_post_fee_var"] - j["roi_post_fee_ctrl"]).to_numpy(float)
    ok = np.isfinite(d)
    series[vname] = d[ok] - np.mean(d[ok])
    parts.append(d[ok] - np.mean(d[ok]))
pool = np.concatenate(parts)
out = {"pool_size": int(len(pool)), "pool_sd": float(np.std(pool)), "series_lengths": {k: int(len(v)) for k, v in series.items()}}

def acf(x, lag):
    x = np.asarray(x, float)
    if len(x) <= lag + 2: return None
    a, b = x[:-lag], x[lag:]
    if a.std() == 0 or b.std() == 0: return None
    return float(np.corrcoef(a, b)[0, 1])
out["acf"] = {k: {"lag1": acf(v, 1), "lag2": acf(v, 2), "lag5": acf(v, 5), "n": int(len(v))} for k, v in series.items()}

# Reproduce iid sign-flip null
iid = g.simulate_null_replay(pool, seed=g.SEED, n_replays=g.N_REPLAYS, t_max=g.T_MAX_REPLAY, k_list=g.K_LIST, alpha_family=g.ALPHA_FAMILY)
out["iid_repro_k25"] = {m: iid["25"][m]["fwer"] for m in iid["25"]}
out["iid_repro_all"] = {K: {m: iid[K][m]["fwer"] for m in iid[K]} for K in iid}

# Block sign-flip null: preserve serial dependence by flipping contiguous blocks of slate differences.
def block_null(pool, block, seed, n_replays=1000, t_max=100, K=25, alpha_family=0.05):
    rng = np.random.default_rng(seed)
    pool = np.asarray(pool, float)
    n = len(pool)
    nb = int(np.ceil(t_max / block))
    starts = rng.integers(0, n, size=(n_replays, K, nb))
    offs = np.arange(block)
    idx = (starts[..., None] + offs) % n
    Y = pool[idx].reshape(n_replays, K, nb * block)[:, :, :t_max]
    signs = rng.choice([-1.0, 1.0], size=(n_replays, K, nb))
    S = np.repeat(signs, block, axis=2)[:, :, :t_max]
    Y = Y * S
    import scipy.stats as sps, math
    t_min = g.MIN_SLATES
    cs = np.cumsum(Y, axis=2); cs2 = np.cumsum(Y * Y, axis=2)
    tarr = np.arange(1, t_max + 1, dtype=float)
    mean = cs / tarr
    var = (cs2 - cs * cs / tarr) / np.maximum(tarr - 1.0, 1.0)
    sd = np.sqrt(np.maximum(var, 1e-18))
    tstat = mean / (sd / np.sqrt(tarr))
    tv = tarr[t_min - 1:]
    pvals = sps.t.sf(tstat[:, :, t_min - 1:], df=np.maximum(tv - 1.0, 1.0))
    zvals = tstat[:, :, t_min - 1:]
    fw = lambda m: float(np.mean(np.any(m, axis=(1, 2))))
    alpha_v = alpha_family / K
    res = {"naive_peek_unadjusted": fw(pvals < 0.05)}
    zgrid = np.arange(t_min, t_max + 1, dtype=float)
    m_obf = zvals >= g.obf_boundary(zgrid, t_max, alpha_v)
    res["obf_alpha_spending_bonferroni"] = fw(m_obf)
    x = (np.clip(Y, -1, 1) + 1) / 2.0
    lw = g.betting_log_wealth_at_m(x, 0.5, axis=2)
    res["anytime_valid_betting_bonferroni"] = fw(lw[:, :, t_min - 1:] >= -math.log(alpha_v))
    ah = alpha_v / 2.0
    m_obf_c = zvals >= g.obf_boundary(zgrid, t_max, ah)
    m_bet_c = lw[:, :, t_min - 1:] >= -math.log(ah)
    res["combined_primary_split_alpha"] = fw(m_obf_c | m_bet_c)
    res["combined_from_obf_only_share"] = float(np.mean(np.any(m_obf_c & ~m_bet_c, axis=(1, 2))))
    return res

out["block_null_k25"] = {}
for b in (1, 3, 5, 10):
    out["block_null_k25"][str(b)] = block_null(pool, b, seed=20261225 + b)
print(json.dumps(out, indent=1, default=float))
print("rss MB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, file=sys.stderr)
