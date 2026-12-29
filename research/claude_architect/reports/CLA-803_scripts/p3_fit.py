"""CLA-803 B: fit the team-script factor model (lam, rho_ot) per sport by simulated moments, walk-forward.

Why simulated moments: the permutation ratios (p3_coupling.py, pass 2b) condition on each game's miss count,
so an SS excess forces an OT deficit even when the two team factors are independent. Reading OT < 1 as a
negative team-factor correlation would double count. Here we simulate leg outcomes from the factor model on
the real panel (legs, teams, directions, mids), compute the SAME permutation statistics (obs / E, with E
analytic: N_pairs * M(M-1) / (n(n-1)) per game), and pick the (lam, rho_ot) whose simulated ratios match.
Fit on h1 (Dec 3-15), then check the h2 ratios predicted by the h1 fit against h2 observed.
"""
import json, math, os, random, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import p3_coupling as C  # noqa: E402
import cla803_team_factor as F  # noqa: E402

LAMS = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5]
RHOS = [-0.5, -0.25, 0.0, 0.25, 0.5]
NSIM = 150


def prep(games):
    """Per game: legs as (team_idx, s, p, ent) and the listed pair counts by category (same player excluded)."""
    out = []
    for g, rows in games.items():
        if len(rows) < 2:
            continue
        teams = sorted({r["team"] for r in rows})
        legs = [(min(teams.index(r["team"]), 1), 1 if r["dir"] == "over" else -1, r["m"], r["ent"], r["y"]) for r in rows]
        n_cat = collections.Counter()
        for i in range(len(legs)):
            for j in range(i + 1, len(legs)):
                a, b = legs[i], legs[j]
                if a[3] == b[3]:
                    continue
                n_cat["OT" if a[0] != b[0] else ("SS" if a[1] == b[1] else "SO")] += 1
        out.append((legs, n_cat))
    return out


def stats(panel, ys):
    """Sum over games of observed double misses and permutation expectation, by category."""
    obs = collections.Counter(); exp = collections.Counter()
    for (legs, n_cat), y in zip(panel, ys):
        n = len(legs)
        miss = [i for i in range(n) if y[i] == 0]
        M = len(miss)
        if M < 2:
            continue
        q = M * (M - 1) / (n * (n - 1))
        for k in ("SS", "SO", "OT"):
            exp[k] += n_cat[k] * q
        cell = collections.Counter((legs[i][0], legs[i][1]) for i in miss)
        ss = sum(v * (v - 1) // 2 for v in cell.values())
        so = sum(cell[(t, 1)] * cell[(t, -1)] for t in (0, 1))
        ents = collections.Counter(legs[i][3] for i in miss)
        same_player = sum(v * (v - 1) // 2 for v in ents.values())   # only SO pairs can share a player
        ot = sum(cell[(0, s1)] * cell[(1, s2)] for s1 in (1, -1) for s2 in (1, -1))
        obs["SS"] += ss; obs["SO"] += so - same_player; obs["OT"] += ot
    return {k: (obs[k], exp[k]) for k in ("SS", "SO", "OT")}


def ratio(st, k):
    o, e = st[k]
    return o / e if e else None


def simulate(panel, lam, rho, rng):
    ys = []
    q = math.sqrt(max(0.0, 1 - rho * rho))
    for legs, _ in panel:
        x = rng.gauss(0, 1)
        t = (x, rho * x + q * rng.gauss(0, 1))
        ys.append([1 if rng.random() < F._cond_hit(p, s, t[ti], lam) else 0 for ti, s, p, _, _ in legs])
    return ys


def fit(panel, label):
    rng = random.Random(8031)
    real = stats(panel, [[l[4] for l in legs] for legs, _ in panel])
    obs_r = {k: ratio(real, k) for k in ("SS", "OT")}
    grid = []
    for lam in LAMS:
        for rho in (RHOS if lam > 0 else [0.0]):
            acc = collections.defaultdict(list)
            for _ in range(NSIM):
                st = stats(panel, simulate(panel, lam, rho, rng))
                for k in ("SS", "SO", "OT"):
                    r_ = ratio(st, k)
                    if r_ is not None:
                        acc[k].append(r_)
            m = {k: sum(v) / len(v) for k, v in acc.items() if v}
            sd = {k: (sum((x - m[k]) ** 2 for x in v) / max(1, len(v) - 1)) ** 0.5 for k, v in acc.items() if v}
            loss = sum(((obs_r[k] - m[k]) / max(sd[k], 1e-6)) ** 2 for k in ("SS", "OT") if obs_r[k] is not None and k in m)
            grid.append({"lam": lam, "rho_ot": rho, "sim_ratio": {k: round(v, 3) for k, v in m.items()},
                         "sim_sd": {k: round(v, 3) for k, v in sd.items()}, "loss": round(loss, 3)})
    best = min(grid, key=lambda g: g["loss"])
    null = [g for g in grid if g["lam"] == 0][0]
    return {"cell": label, "games": len(panel), "legs": sum(len(l) for l, _ in panel),
            "obs_ratio": {k: round(v, 3) if v else None for k, v in obs_r.items()},
            "best": best, "null_lam0": null, "grid": grid}


def predict(panel, lam, rho, label):
    rng = random.Random(8032)
    real = stats(panel, [[l[4] for l in legs] for legs, _ in panel])
    acc = collections.defaultdict(list)
    for _ in range(NSIM * 2):
        st = stats(panel, simulate(panel, lam, rho, rng))
        for k in ("SS", "SO", "OT"):
            r_ = ratio(st, k)
            if r_ is not None:
                acc[k].append(r_)
    out = {"cell": label, "games": len(panel), "lam": lam, "rho_ot": rho}
    for k in ("SS", "SO", "OT"):
        if not acc[k]:
            continue
        v = sorted(acc[k])
        o = ratio(real, k)
        out[k] = {"obs": round(o, 3) if o is not None else None, "pred_mean": round(sum(v) / len(v), 3),
                  "pred_90": [round(v[int(0.05 * len(v))], 3), round(v[int(0.95 * len(v)) - 1], 3)],
                  "pct_rank_obs": round(sum(1 for x in v if x <= o) / len(v), 3) if o is not None else None}
    return out


if __name__ == "__main__":
    res = []
    cfg = [("nba", "tracker"), ("nhl", "tracker"), ("nba", "placed"), ("nhl", "placed"), ("nfl", "placed")]
    for sp, src in cfg:
        gf = C.tracker_games if src == "tracker" else C.placed_games
        p_all = prep(gf(sp))
        p_h1 = prep(gf(sp, "h1"))
        p_h2 = prep(gf(sp, "h2"))
        f_all = fit(p_all, f"{src}_{sp}_all")
        print(json.dumps({k: v for k, v in f_all.items() if k != "grid"}), flush=True)
        res.append(f_all)
        if p_h1:
            f1 = fit(p_h1, f"{src}_{sp}_h1")
            print(json.dumps({k: v for k, v in f1.items() if k != "grid"}), flush=True)
            res.append(f1)
            pr = predict(p_h2, f1["best"]["lam"], f1["best"]["rho_ot"], f"{src}_{sp}_h2_given_h1fit")
            pr0 = predict(p_h2, 0.0, 0.0, f"{src}_{sp}_h2_given_null")
            print(json.dumps(pr), flush=True); print(json.dumps(pr0), flush=True)
            res += [pr, pr0]
    json.dump(res, open(HERE + "/p3_fit.json", "w"), indent=1)
