KMAX = 60
_KG = np.arange(0, KMAX + 1)

def _nb_surv(mu, alpha):
    from scipy.stats import nbinom
    mu = max(mu, 1e-3); alpha = max(alpha, 1e-6)
    n = 1.0 / alpha; p = n / (n + mu)
    # S[k] = P(X >= k) = sf(k-1)
    S = np.ones(KMAX + 1)
    S[1:] = nbinom.sf(_KG[1:] - 1, n, p)
    return S

def _pois_surv(mu):
    from scipy.stats import poisson
    S = np.ones(KMAX + 1); S[1:] = poisson.sf(_KG[1:] - 1, max(mu, 1e-3))
    return S

def _zip_surv(mu, pi):
    from scipy.stats import poisson
    S = np.ones(KMAX + 1)
    S[1:] = (1 - pi) * poisson.sf(_KG[1:] - 1, max(mu, 1e-3))
    return S

def _gamma_pois_surv(shape, scale):
    # Gamma-Poisson mixture == NB
    mu = shape * scale
    alpha = 1.0 / max(shape, 1e-6)
    return _nb_surv(mu, alpha)

_MU_GRID = np.exp(np.linspace(np.log(0.05), np.log(50), 70))
_AL_GRID = np.concatenate([[1e-6], np.exp(np.linspace(np.log(0.01), np.log(5), 22))])
_PI_GRID = np.linspace(0, 0.6, 13)
_NB_TABLE = None
_POIS_TABLE = None
_ZIP_TABLE = None

def _tables():
    global _NB_TABLE, _POIS_TABLE, _ZIP_TABLE
    if _NB_TABLE is None:
        _NB_TABLE = np.stack([np.stack([_nb_surv(m, a) for a in _AL_GRID]) for m in _MU_GRID])  # [mu, al, k]
        _POIS_TABLE = np.stack([_pois_surv(m) for m in _MU_GRID])
        _ZIP_TABLE = np.stack([np.stack([_zip_surv(m, pi) for pi in _PI_GRID]) for m in _MU_GRID])
    return _NB_TABLE, _POIS_TABLE, _ZIP_TABLE

def _fit_family(ks, ps, fam):
    NB, PO, ZP = _tables()
    y = logit(ps)
    ks = np.asarray(ks, int)
    if fam == "nb":
        pred = NB[:, :, ks]  # [mu, al, rungs]
        err = ((logit(pred) - y) ** 2).mean(-1)
        i, j = np.unravel_index(np.argmin(err), err.shape)
        return float(err[i, j]), ("nb", float(_MU_GRID[i]), float(_AL_GRID[j]))
    if fam == "pois":
        pred = PO[:, ks]
        err = ((logit(pred) - y) ** 2).mean(-1)
        i = int(np.argmin(err))
        return float(err[i]), ("pois", float(_MU_GRID[i]), 0.0)
    pred = ZP[:, :, ks]
    err = ((logit(pred) - y) ** 2).mean(-1)
    i, j = np.unravel_index(np.argmin(err), err.shape)
    return float(err[i, j]), ("zip", float(_MU_GRID[i]), float(_PI_GRID[j]))

def _surv_of(params, k):
    fam, a, b = params
    if fam == "nb":
        S = _nb_surv(a, b)
    elif fam == "pois":
        S = _pois_surv(a)
    else:
        S = _zip_surv(a, b)
    k = int(min(max(k, 0), KMAX))
    return float(S[k])

def ladder_loo(ks, mids):
    """Leave-one-rung-out implied survival probability for each rung of a ladder (>=3 rungs)."""
    ks = np.asarray(ks, int); mids = np.asarray(mids, float)
    n = len(ks)
    out = np.full(n, np.nan); fams = [None] * n; disp = np.full(n, np.nan)
    if n < 3:
        return out, fams, disp
    for j in range(n):
        o = [i for i in range(n) if i != j]
        kk = ks[o]; pp = np.clip(mids[o], 0.005, 0.995)
        ok = np.isfinite(pp)
        kk, pp = kk[ok], pp[ok]
        if len(kk) < 2:
            continue
        best = None
        for fam in ("pois", "nb", "zip"):
            e, prm = _fit_family(kk, pp, fam)
            # small complexity penalty for 2-parameter families when only 2 other rungs
            pen = 0.0 if fam == "pois" else (0.02 if len(kk) <= 2 else 0.005)
            if best is None or e + pen < best[0]:
                best = (e + pen, prm)
        prm = best[1]
        out[j] = _surv_of(prm, ks[j]); fams[j] = prm[0]
        disp[j] = prm[2] if prm[0] != "pois" else 0.0
    return out, fams, disp

def ladder_full_fit(ks, mids):
    ks = np.asarray(ks, int); mids = np.clip(np.asarray(mids, float), 0.005, 0.995)
    ok = np.isfinite(mids)
    if ok.sum() < 2:
        return None, np.nan
    best = None
    for fam in ("pois", "nb", "zip"):
        e, prm = _fit_family(ks[ok], mids[ok], fam)
        if best is None or e < best[0]:
            best = (e, prm)
    return best[1], best[0]

def mid_prob(ya, yb):
    ya = np.asarray(ya, float); yb = np.asarray(yb, float)
    m = (ya + yb) / 2
    bad = ~(yb > 0) | ~(ya < 1)
    m = np.where(bad, ya, m)
    return m

def rung_bucket(a):
    a = np.asarray(a, float)
    return np.select([a >= 0.80, a >= 0.60, a >= 0.35, a >= 0.10], ["safe_ge80", "upper_mid_60_79", "core_mid_35_59", "right_tail_10_34"], "longshot_lt10")


# -----------------------------------------------------------------------------
# Stage A: monotonicity, arbitrage, middles at every pregame snapshot
