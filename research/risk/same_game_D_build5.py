#!/usr/bin/env python3
"""Same-game overdispersion D under build5's real placement limits, with a game-level bootstrap CI.

Read-only. No Kalshi calls. Legs cache = same_game_model.DEFAULT_LEGS (sweep-2 export).

build5 limits (research/live_snipe/dec03_hp/build5.py, read Dec 4 2026):
  * universe: NBA/NHL player props (pool.json) and NCAAB ML/spread/total (cbbpool.json). No NFL, NCAAF, NBA/NHL team markets.
  * ladder: ONE rung per market group. NBA/NHL group = (sport, game, player, series); CBB group = (game, 'ST' for ML+spread | 'TOT').
    The group does not include side, so one rung total, either side. Pick = highest model p_adj, tie -> higher ask.
  * per player (NBA/NHL only): at most 2 legs, all on the SAME side (pkey = sport, game, player).
  * NHL YES banned; ask band 0.50-0.94 (YES 0.25-0.95); no per-game leg cap (MAXPG=99, Rule 7).
The cache has no model p, so the pick rule is the leg's ask (market-implied p; picks never use outcomes).

Usage: python3 research/risk/same_game_D_build5.py [--reps 5000] [--write]
"""
from __future__ import annotations
import argparse, json, random, re, sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import same_game_model as sgm

PT = ZoneInfo("America/Los_Angeles")
OUT = Path(__file__).resolve().parent / "same_game_D_build5_results.json"
SEED = 20261204


def load_legs(path=sgm.DEFAULT_LEGS):
    """Unique (leg, side) per true game, same filter as same_game_model.unique_game_legs."""
    tickets = json.loads(Path(path).read_text())
    legs = {}
    for t in tickets:
        for L in t.get("legs") or []:
            ev = L.get("event") or ""; side = L.get("side"); res = L.get("result"); ask = L.get("ask")
            if res not in ("yes", "no") or side not in ("yes", "no") or ask is None:
                continue
            ask = float(ask)
            if not (0 < ask < 1):
                continue
            legs[(L["leg"], side)] = dict(leg=L["leg"], side=side, ask=ask, miss=int(res != side), ev=ev,
                                         sport=sgm.sport_of(ev), game=sgm.game_key(ev), series=ev.split("-")[0])
    return list(legs.values())


def is_prop(l):
    return len(l["leg"].split("-")) >= 4


def player_key(l):
    p = l["leg"].split("-")
    return (l["game"], re.sub(r"\d+$", "", p[2])) if is_prop(l) else None


def grp_blindspots(l):  # Blindspots' market group: ticker minus rung
    p = l["leg"].split("-")
    return (l["game"], "-".join(p[:-1])) if len(p) >= 3 else (l["game"], l["leg"])


def grp_build5(l):
    """build5 ladder group: props -> (game, player, series); CBB -> (game, ST|TOT); other team markets -> (game, series)."""
    if is_prop(l):
        return (l["game"], player_key(l)[1], l["series"])
    if l["sport"] == "NCAAB":
        return (l["game"], "ST" if re.search(r"GAME|SPREAD", l["series"]) else "TOT")
    return (l["game"], l["series"])


def build5_universe(l):
    """Legs build5 could ever place: NBA/NHL props + NCAAB markets; NHL YES banned; ask 0.50-0.94."""
    if l["sport"] == "NCAAB":
        pass
    elif l["sport"] in ("NBA", "NHL") and is_prop(l):
        if l["sport"] == "NHL" and l["side"] == "yes":
            return False
    else:
        return False
    return 0.50 <= l["ask"] <= 0.94


def pick_key(rule, rng=None):
    if rule == "hi_p":   return lambda l: (-l["ask"], l["leg"], l["side"])      # build5-like: highest p, tie -> higher ask
    if rule == "lo_p":   return lambda l: (l["ask"], l["leg"], l["side"])
    if rule == "random": return lambda l: (rng.random(),)
    raise ValueError(rule)


def one_per_group(L, gfun, rule, rng=None):
    best = {}
    k = pick_key(rule, rng)
    for l in sorted(L, key=lambda l: (l["leg"], l["side"])):   # sorted first so random draws are reproducible
        g = gfun(l); s = k(l)
        if g not in best or s < best[g][0]:
            best[g] = (s, l)
    return [v[1] for v in best.values()]


def per_player_cap(L, rule, rng=None, cap=2):
    """build5 loop: walk legs in pick order; keep if player count < cap and same side as the player's first kept leg."""
    k = pick_key(rule, rng); cnt = defaultdict(int); side = {}; out = []
    for l in sorted(sorted(L, key=lambda l: (l["leg"], l["side"])), key=k):
        pk = player_key(l)
        if pk is None:
            out.append(l); continue
        if cnt[pk] >= cap or side.get(pk, l["side"]) != l["side"]:
            continue
        out.append(l); cnt[pk] += 1; side[pk] = l["side"]
    return out


def one_per_player(L, rule, rng=None):
    best = {}; k = pick_key(rule, rng); out = []
    for l in sorted(L, key=lambda l: (l["leg"], l["side"])):
        pk = player_key(l) or ("T", l["game"], grp_blindspots(l)[1])
        s = k(l)
        if pk not in best or s < best[pk][0]:
            best[pk] = (s, l)
    return [v[1] for v in best.values()]


def build5_set(L, rule, rng=None, universe=False):
    if universe:
        L = [l for l in L if build5_universe(l)]
    L = one_per_group(L, grp_build5, rule, rng)
    return per_player_cap(L, rule, rng)


def arrays(L):
    """Games with >=2 legs -> flat arrays (game idx, q_raw, miss)."""
    G = defaultdict(list)
    for l in L:
        G[l["game"]].append(l)
    G = {g: v for g, v in G.items() if len(v) >= 2}
    gi, q, m = [], [], []
    for i, (g, v) in enumerate(sorted(G.items(), key=lambda kv: str(kv[0]))):
        for l in v:
            gi.append(i); q.append(1 - l["ask"]); m.append(l["miss"])
    return np.array(gi), np.array(q), np.array(m, float), len(G)


def D_from(gi, q, m, ng, w=None):
    """Pooled D with one global additive mean-shift (same as same_game_model.observed_d). w = per-game multiplicity."""
    wl = np.ones(len(gi)) if w is None else w[gi]
    sh = (wl * m).sum() / wl.sum() - (wl * q).sum() / wl.sum()
    p = np.clip(q + sh, 1e-9, 1 - 1e-9)
    M = np.bincount(gi, m, ng); E = np.bincount(gi, p, ng); V = np.bincount(gi, p * (1 - p), ng)
    wg = np.ones(ng) if w is None else w
    return float((wg * (M - E) ** 2).sum() / (wg * V).sum())


def boot(arr, reps, seed):
    gi, q, m, ng = arr
    rng = np.random.default_rng(seed)
    W = rng.multinomial(ng, np.ones(ng) / ng, size=reps)   # game resample counts
    return np.array([D_from(gi, q, m, ng, W[r].astype(float)) for r in range(reps)]), W


def ci(x):
    return [round(float(np.percentile(x, 2.5)), 4), round(float(np.percentile(x, 97.5)), 4)]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--reps", type=int, default=5000); ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    L = load_legs()
    res = {"seed": SEED, "reps": a.reps, "legs_cache": str(sgm.DEFAULT_LEGS)}

    # 1. reproduce 1.5165 two ways (this script, and same_game_model's own code)
    arr_all = arrays(L)
    d_old = D_from(*arr_all)
    recs = sgm.build_d_dataset(json.loads(Path(sgm.DEFAULT_LEGS).read_text()), "true")
    d_model = sgm.observed_d(recs)[0]
    res["reproduce"] = dict(this_script=round(d_old, 4), same_game_model_py=round(d_model, 4), games=arr_all[3], legs=len(arr_all[1]))
    print(f"[1] old definition: this script D={d_old:.4f} | same_game_model.py D={d_model:.4f} | {arr_all[3]} games, {len(arr_all[1])} legs")

    # 3. D under each constraint set
    sets = {}
    def add(name, Lset):
        arr = arrays(Lset); sets[name] = arr
        return D_from(*arr), arr[3], len(arr[1])
    rows = {}
    rows["old: all unique (leg,side)"] = add("old", L)
    # Blindspots definitions (deterministic hi_p pick)
    rows["BS one per market group (hi_p)"] = add("bs_grp", one_per_group(L, grp_blindspots, "hi_p"))
    rows["BS one per player (hi_p)"] = add("bs_player", one_per_player(L, "hi_p"))
    # build5 structural limits on the full cache
    rows["build5 limits, all sports (hi_p)  [PRIMARY]"] = add("b5_all", build5_set(L, "hi_p"))
    rows["build5 limits + build5 universe (hi_p)"] = add("b5_uni", build5_set(L, "hi_p", universe=True))
    for k, v in rows.items():
        print(f"[3] {k:48s} D={v[0]:.4f} games={v[1]} legs={v[2]}")
    res["point"] = {k: dict(D=round(v[0], 4), games=v[1], legs=v[2]) for k, v in rows.items()}

    # sensitivity: pick rule + 30 random dedupes
    sens = {}
    for nm, uni in (("b5_all", False), ("b5_uni", True)):
        for rule in ("hi_p", "lo_p"):
            sens[f"{nm}/{rule}"] = round(D_from(*arrays(build5_set(L, rule, universe=uni))), 4)
        rs = [D_from(*arrays(build5_set(L, "random", random.Random(s), universe=uni))) for s in range(30)]
        sens[f"{nm}/random30"] = dict(median=round(float(np.median(rs)), 4), min=round(min(rs), 4), max=round(max(rs), 4))
    for nm, fn in (("bs_grp", lambda r, s: one_per_group(L, grp_blindspots, r, s)), ("bs_player", lambda r, s: one_per_player(L, r, s))):
        for rule in ("hi_p", "lo_p"):
            sens[f"{nm}/{rule}"] = round(D_from(*arrays(fn(rule, None))), 4)
        rs = [D_from(*arrays(fn("random", random.Random(s)))) for s in range(30)]
        sens[f"{nm}/random30"] = dict(median=round(float(np.median(rs)), 4), min=round(min(rs), 4), max=round(max(rs), 4))
    # by sport for the primary set
    by_sport = {}
    prim = build5_set(L, "hi_p")
    for sp in sorted({l["sport"] for l in prim}):
        Ls = [l for l in prim if l["sport"] == sp]; arr = arrays(Ls)
        if arr[3]:
            by_sport[sp] = dict(D=round(D_from(*arr), 4), games=arr[3], legs=len(arr[1]))
    res["sensitivity"] = sens; res["primary_by_sport_own_shift"] = by_sport
    for k, v in sens.items():
        print("[3s]", k, v)
    print("[3s] primary by sport (own mean-shift):", by_sport)

    # 4. game-bootstrap CIs
    out = {}
    base, _ = boot(arr_all, a.reps, SEED)
    for name, key in (("old", "old"), ("bs_grp", "bs_grp"), ("bs_player", "bs_player"), ("b5_all", "b5_all"), ("b5_uni", "b5_uni")):
        arr = sets[key]
        bs, W = boot(arr, a.reps, SEED)
        pt = D_from(*arr)
        out[name] = dict(D=round(pt, 4), ci95=ci(bs), boot_mean=round(float(bs.mean()), 4), boot_sd=round(float(bs.std(ddof=1)), 4),
                         P_boot_ge_1p5165=round(float((bs >= 1.5165).mean()), 4), games=arr[3])
        print(f"[4] {name:10s} D={pt:.4f} 95% CI {ci(bs)} (reps {a.reps}, seed {SEED}) P(boot D>=1.5165)={out[name]['P_boot_ge_1p5165']}")
    # paired difference: resample the same games (by game ticker) in old and primary sets
    def keyed(Lset):
        G = defaultdict(list)
        for l in Lset: G[l["game"]].append(l)
        return sorted((g for g, v in G.items() if len(v) >= 2), key=str)
    # paired boot over all games in old set; b5 games that drop out simply get weight 0 there
    games_old = sorted({l["game"] for l in L}, key=str)
    def arr_on(Lset, games):
        idx = {g: i for i, g in enumerate(games)}
        G = defaultdict(list)
        for l in Lset: G[l["game"]].append(l)
        gi, q, m = [], [], []
        for g in games:
            v = G.get(g, [])
            if len(v) >= 2:
                for l in v: gi.append(idx[g]); q.append(1 - l["ask"]); m.append(l["miss"])
        return np.array(gi), np.array(q), np.array(m, float), len(games)
    rng = np.random.default_rng(SEED); n = len(games_old)
    W = rng.multinomial(n, np.ones(n) / n, size=a.reps).astype(float)
    pairs = {}
    for nm, Lset in (("b5_all", build5_set(L, "hi_p")), ("b5_uni", build5_set(L, "hi_p", universe=True)), ("bs_grp", one_per_group(L, grp_blindspots, "hi_p")), ("bs_player", one_per_player(L, "hi_p"))):
        A = arr_on(L, games_old); B = arr_on(Lset, games_old)
        dd = np.array([D_from(*A, W[r]) - D_from(*B, W[r]) for r in range(a.reps)])
        dB = np.array([D_from(*B, W[r]) for r in range(a.reps)])
        pairs[nm] = dict(old_minus_new=round(float(D_from(*A) - D_from(*B)), 4), ci95=ci(dd), share_reps_old_gt_new=round(float((dd > 0).mean()), 4), new_ci95_same_resamples=ci(dB))
        print(f"[4p] paired old-minus-{nm}: {pairs[nm]}")
    res["bootstrap"] = out; res["paired"] = pairs

    # 5. decision on the PRIMARY (build5 limits, all sports) and the build5-universe set
    prim_ci = out["b5_all"]["ci95"]; uni_ci = out["b5_uni"]["ci95"]
    excl = prim_ci[1] < 1.5165 and uni_ci[1] < 1.5165
    res["decision"] = dict(rule="retire 1.52 only if the upper 95% bound is below 1.5165 for BOTH build5 sets (limits on the full cache AND build5 universe)", primary_ci=prim_ci, universe_ci=uni_ci, retire=bool(excl))
    print("[5] decision:", res["decision"])
    res["run_pt"] = datetime.now(PT).strftime("%Y-%m-%d %I:%M %p PT")
    if a.write:
        OUT.write_text(json.dumps(res, indent=1)); print("wrote", OUT)


if __name__ == "__main__":
    main()
