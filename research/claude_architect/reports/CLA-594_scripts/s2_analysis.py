"""CLA-594 stage 2: steam / staleness x time-to-throw-pressure tests on NFL.

Inputs (all files, no database):
  nfl_lines_v2.jsonl                      stage-1 line timelines (games before 2026-12-27)
  ../CLA-130_scripts/tf.jsonl             strictly-prior team-game windows (listed starter sq, previous starter eqb)
  ../CLA-130_scripts/legs_qb.jsonl        walk-forward QB legs with baseline p0 (uses nflverse close itt) and features F
  ../CLA-130_scripts/legs_tt.jsonl        tail-total / alt-spread legs with game pressure features G
  ../CLA-315_scripts/nfl_graded_legs.jsonl real graded Kalshi NFL passing/receiving legs (Oct 4 - Dec 26)
Writes results_s2.json and team_game_moves.jsonl.
"""
import json, math, statistics as st, collections

D = "/workspace/master-betting/research/claude_architect/reports/"
OUT = D + "CLA-594_scripts/"


def rd(p):
    return [json.loads(l) for l in open(p)]


def Phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def line_at(path, hmin):
    """last snapshot with hours-to-kick >= hmin (path is sorted by descending h)."""
    best = None
    for h, sp, tl in path:
        if h >= hmin and sp is not None and tl is not None:
            best = (h, sp, tl)
    return best


def logit(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def sig(x):
    return 1 / (1 + math.exp(-x))


def fit_offset(rows, feats, iters=25, ridge=1e-6):
    """logistic y ~ offset logit(p0) + a + sum b_j x_j by Newton; returns coef list [a, b...]."""
    k = len(feats) + 1
    w = [0.0] * k
    for _ in range(iters):
        g = [0.0] * k
        H = [[0.0] * k for _ in range(k)]
        for r in rows:
            x = [1.0] + [r[f] for f in feats]
            eta = logit(r["p0"]) + sum(a * b for a, b in zip(w, x))
            p = sig(eta)
            for i in range(k):
                g[i] += (r["y"] - p) * x[i]
                for j in range(k):
                    H[i][j] += p * (1 - p) * x[i] * x[j]
        for i in range(k):
            H[i][i] += ridge
        # solve H d = g (Gauss-Jordan)
        M = [H[i][:] + [g[i]] for i in range(k)]
        for c in range(k):
            piv = max(range(c, k), key=lambda r_: abs(M[r_][c]))
            M[c], M[piv] = M[piv], M[c]
            pv = M[c][c]
            if abs(pv) < 1e-12:
                continue
            M[c] = [v / pv for v in M[c]]
            for r_ in range(k):
                if r_ != c:
                    fct = M[r_][c]
                    M[r_] = [a - fct * b for a, b in zip(M[r_], M[c])]
        d = [M[i][k] for i in range(k)]
        w = [a + b for a, b in zip(w, d)]
    return w


def pred(r, w, feats):
    x = [1.0] + [r[f] for f in feats]
    return sig(logit(r["p0"]) + sum(a * b for a, b in zip(w, x)))


def clustered_mean(vals, keys):
    """mean and cluster-robust SE of vals clustered by keys."""
    n = len(vals)
    if n == 0:
        return None, None, 0, 0
    m = sum(vals) / n
    cl = collections.defaultdict(float)
    for v, k in zip(vals, keys):
        cl[k] += v - m
    G = len(cl)
    se = math.sqrt(sum(s * s for s in cl.values())) / n * (math.sqrt(G / (G - 1)) if G > 1 else 1)
    return m, se, n, G


def main():
    res = {}
    L = [r for r in rd(OUT + "nfl_lines_v2.jsonl") if "g" in r and r.get("hs") is not None]
    # --- horizon lines
    G = {}
    for r in L:
        e = line_at(r["path"], 40.0)
        b = line_at(r["path"], 2.0)
        c = (r["path"][-1][0], r["sp_c"], r["tl_c"])
        if e is None or b is None:
            continue
        G[r["g"]] = dict(g=r["g"], s=r["s"], w=r["w"], gday=r["gday"], home=r["home"], away=r["away"],
                         sp_e=e[1], tl_e=e[2], sp_b=b[1], tl_b=b[2], h_b=b[0], sp_c=c[1], tl_c=c[2],
                         fin_tot=r["hs"] + r["as"], fin_mar=r["hs"] - r["as"], jump=r["jump"], jump_h=r["jump_h"])
    res["n_games_with_horizons"] = len(G)
    mv = [abs(x["sp_c"] - x["sp_e"]) for x in G.values()]
    mb = [abs(x["sp_c"] - x["sp_b"]) for x in G.values()]
    tv = [abs(x["tl_c"] - x["tl_e"]) for x in G.values()]
    tb = [abs(x["tl_c"] - x["tl_b"]) for x in G.values()]
    res["move_dist"] = {
        "sp_early_to_close_ge1": sum(v >= 1 for v in mv), "sp_early_to_close_ge2_5": sum(v >= 2.5 for v in mv),
        "sp_build_to_close_ge1": sum(v >= 1 for v in mb), "sp_build_to_close_ge2_5": sum(v >= 2.5 for v in mb),
        "tl_early_to_close_ge1_5": sum(v >= 1.5 for v in tv), "tl_early_to_close_ge3": sum(v >= 3 for v in tv),
        "tl_build_to_close_ge1_5": sum(v >= 1.5 for v in tb), "tl_build_to_close_ge3": sum(v >= 3 for v in tb),
        "median_h_build": st.median(x["h_b"] for x in G.values()),
    }
    # --- T1 tail-leg pass-through: residual SD from strictly earlier seasons (nflverse file, close lines)
    import csv
    nv = [r for r in csv.DictReader(open("/workspace/master-betting/data/raw/nfl_games.csv")) if r["gameday"] < "2026-12-27"]
    def sd_before(season, kind):
        xs = []
        for r in nv:
            if r["home_score"] == "" or r["total_line"] == "" or r["spread_line"] == "":
                continue
            if int(r["season"]) < season and int(r["season"]) >= season - 6:
                if kind == "tot":
                    xs.append(int(r["home_score"]) + int(r["away_score"]) - float(r["total_line"]))
                else:
                    xs.append(int(r["home_score"]) - int(r["away_score"]) - float(r["spread_line"]))
        return st.pstdev(xs)
    SD = {s: {"tot": sd_before(s, "tot"), "mar": sd_before(s, "mar")} for s in (2024, 2025, 2026)}
    res["sd_prior"] = SD
    legs = []
    for x in G.values():
        for lv in (0.85, 0.90, 0.95):
            z = -st.NormalDist().inv_cdf(1 - lv)  # z such that P = lv
            for hz in ("e", "b"):
                tl0, sp0 = x["tl_" + hz], x["sp_" + hz]
                s_t, s_m = SD[x["s"]]["tot"], SD[x["s"]]["mar"]
                # total under: line U = tl0 + z*s ; hit if fin < U
                U = tl0 + z * s_t
                legs.append(dict(c="tot_under", lv=lv, hz=hz, g=x["g"], w=f'{x["s"]}_{x["w"]}', y=int(x["fin_tot"] < U),
                                 p0=Phi((U - tl0) / s_t), pc=Phi((U - x["tl_c"]) / s_t), mv=-(x["tl_c"] - tl0)))
                O = tl0 - z * s_t
                legs.append(dict(c="tot_over", lv=lv, hz=hz, g=x["g"], w=f'{x["s"]}_{x["w"]}', y=int(x["fin_tot"] > O),
                                 p0=1 - Phi((O - tl0) / s_t), pc=1 - Phi((O - x["tl_c"]) / s_t), mv=(x["tl_c"] - tl0)))
                # home alt spread: expected home margin = -sp ; home covers alt line if margin > -sp - z*s
                mu0, muc = -sp0, -x["sp_c"]
                A = mu0 - z * s_m
                legs.append(dict(c="home_alt", lv=lv, hz=hz, g=x["g"], w=f'{x["s"]}_{x["w"]}', y=int(x["fin_mar"] > A),
                                 p0=1 - Phi((A - mu0) / s_m), pc=1 - Phi((A - muc) / s_m), mv=(muc - mu0)))
                B = mu0 + z * s_m
                legs.append(dict(c="away_alt", lv=lv, hz=hz, g=x["g"], w=f'{x["s"]}_{x["w"]}', y=int(x["fin_mar"] < B),
                                 p0=Phi((B - mu0) / s_m), pc=Phi((B - muc) / s_m), mv=-(muc - mu0)))
    t1 = {}
    for hz in ("e", "b"):
        for cut, lab in ((-1.0, "against_ge1"), (1.0, "with_ge1")):
            for lvset in ((0.85, 0.90, 0.95), (0.90, 0.95)):
                sel = [l for l in legs if l["hz"] == hz and l["lv"] in lvset and ((l["mv"] <= cut) if cut < 0 else (l["mv"] >= cut))]
                if not sel:
                    continue
                r0 = [l["y"] - l["p0"] for l in sel]
                rc = [l["y"] - l["pc"] for l in sel]
                m0, se0, n, g = clustered_mean(r0, [l["g"] for l in sel])
                mc, sec, _, _ = clustered_mean(rc, [l["g"] for l in sel])
                t1[f"{hz}|{lab}|{min(lvset)}+"] = dict(n=n, games=g, hit=round(sum(l['y'] for l in sel) / n, 4),
                                                      p_stale=round(sum(l['p0'] for l in sel) / n, 4), p_close=round(sum(l['pc'] for l in sel) / n, 4),
                                                      resid_stale=round(m0, 4), se_stale=round(se0, 4), resid_close=round(mc, 4), se_close=round(sec, 4))
        sel = [l for l in legs if l["hz"] == hz and abs(l["mv"]) < 1.0 and l["lv"] >= 0.85]
        m0, se0, n, g = clustered_mean([l["y"] - l["p0"] for l in sel], [l["g"] for l in sel])
        t1[f"{hz}|flat|0.85+"] = dict(n=n, games=g, hit=round(sum(l['y'] for l in sel) / n, 4), p_stale=round(sum(l['p0'] for l in sel) / n, 4), resid_stale=round(m0, 4), se_stale=round(se0, 4))
        # Brier stale vs close
        sel = [l for l in legs if l["hz"] == hz]
        res[f"t1_brier_{hz}"] = dict(n=len(sel), stale=round(sum((l['y'] - l['p0']) ** 2 for l in sel) / len(sel), 5),
                                     close=round(sum((l['y'] - l['pc']) ** 2 for l in sel) / len(sel), 5))
    res["t1_tail_pass_through"] = t1
    # per-class against moves at build horizon
    t1c = {}
    for c in ("tot_under", "tot_over", "home_alt", "away_alt"):
        for hz in ("e", "b"):
            sel = [l for l in legs if l["c"] == c and l["hz"] == hz and l["mv"] <= -1.0]
            if sel:
                m0, se0, n, g = clustered_mean([l["y"] - l["p0"] for l in sel], [l["g"] for l in sel])
                mc, sec, _, _ = clustered_mean([l["y"] - l["pc"] for l in sel], [l["g"] for l in sel])
                t1c[f"{c}|{hz}"] = dict(n=n, games=g, resid_stale=round(m0, 4), se=round(se0, 4), resid_close=round(mc, 4), se_c=round(sec, 4))
    res["t1_by_class_against_ge1"] = t1c

    # --- team-game moves joined to CLA-130 features
    tf = rd(D + "CLA-130_scripts/tf.jsonl")
    qb = rd(D + "CLA-130_scripts/legs_qb.jsonl")
    F = {}
    for r in qb:
        F.setdefault((r["g"], r["tm"]), r["F"])
    TG = []
    for r in tf:
        x = G.get(r["g"])
        if x is None:
            continue
        home = r["tm"] == x["home"]
        def itt(sp, tl):
            return tl / 2 - sp / 2 if home else tl / 2 + sp / 2
        f = F.get((r["g"], r["tm"]))
        qchg = (r["sq"] is not None and r["eqb"] is not None and r["sq"] != r["eqb"])
        row = dict(g=r["g"], s=r["s"], w=r["w"], tm=r["tm"], itt_e=itt(x["sp_e"], x["tl_e"]), itt_b=itt(x["sp_b"], x["tl_b"]),
                   itt_c=itt(x["sp_c"], x["tl_c"]), qchg=qchg, jump=x["jump"], jump_h=x["jump_h"],
                   hold=None if f is None else f["hold"], dpr=None if f is None else f["dpr"],
                   olp=None if f is None else f["olp"], mis=None if f is None else f["mis"],
                   py=(r["cur"] or {}).get("py"))
        TG.append(row)
    with open(OUT + "team_game_moves.jsonl", "w") as fh:
        for row in TG:
            fh.write(json.dumps(row) + "\n")
    res["n_team_games"] = len(TG)
    # T2a: do pressure features predict the late itt move (are sharps pricing it late)?
    def corr(a, b):
        ma, mb_ = st.mean(a), st.mean(b)
        va = sum((x - ma) ** 2 for x in a); vb = sum((y - mb_) ** 2 for y in b)
        return sum((x - ma) * (y - mb_) for x, y in zip(a, b)) / math.sqrt(va * vb)
    T2a = {}
    for f_ in ("hold", "dpr", "olp", "mis"):
        rows = [r for r in TG if r[f_] is not None and not r["qchg"]]
        for lab, a, b in (("e2c", "itt_e", "itt_c"), ("b2c", "itt_b", "itt_c")):
            xs = [r[f_] for r in rows]; ys = [r[b] - r[a] for r in rows]
            c = corr(xs, ys)
            T2a[f"{f_}|{lab}"] = dict(n=len(rows), r=round(c, 4), z=round(c * math.sqrt(len(rows) - 3), 2))
    res["t2a_feature_predicts_move"] = T2a
    # QB change and line jumps
    qc = [r for r in TG if r["qchg"]]
    nq = [r for r in TG if not r["qchg"]]
    res["t2c_qb_change"] = dict(
        n_qchg=len(qc), n_other=len(nq),
        mean_itt_move_e2c_qchg=round(st.mean(r["itt_c"] - r["itt_e"] for r in qc), 3) if qc else None,
        mean_abs_itt_move_e2c_qchg=round(st.mean(abs(r["itt_c"] - r["itt_e"]) for r in qc), 3) if qc else None,
        mean_abs_itt_move_e2c_other=round(st.mean(abs(r["itt_c"] - r["itt_e"]) for r in nq), 3),
        mean_abs_itt_move_b2c_qchg=round(st.mean(abs(r["itt_c"] - r["itt_b"]) for r in qc), 3) if qc else None,
        mean_abs_itt_move_b2c_other=round(st.mean(abs(r["itt_c"] - r["itt_b"]) for r in nq), 3),
        share_jump_ge2_5_qchg=round(sum(r["jump"] >= 2.5 for r in qc) / len(qc), 3) if qc else None,
        share_jump_ge2_5_other=round(sum(r["jump"] >= 2.5 for r in nq) / len(nq), 3),
    )
    # T2b: passing legs; p0 is built on nflverse close itt. Does the early->close itt move or the build->close move
    # carry anything beyond p0, alone or with the pressure features? walk-forward by season.
    TGk = {(r["g"], r["tm"]): r for r in TG}
    legs_py = []
    for r in qb:
        if r["mk"] not in ("py", "cmp") or r["ty"] not in ("floor", "ceil"):
            continue
        t = TGk.get((r["g"], r["tm"]))
        if t is None or t["mis"] is None:
            continue
        sgn = 1.0 if r["ty"] == "floor" else -1.0  # a rising team total helps floors, hurts ceilings (NO)
        legs_py.append(dict(y=r["y"], p0=r["p0"], s=r["s"], wk=f'{r["s"]}_{r["w"]}', ty=r["ty"], mk=r["mk"], qchg=t["qchg"],
                            dE=sgn * (t["itt_c"] - t["itt_e"]) / 3.0, dB=sgn * (t["itt_c"] - t["itt_b"]) / 3.0,
                            mis=sgn * -t["mis"], hold=sgn * -t["hold"], dpr=sgn * -t["dpr"],
                            misxdE=(sgn * -t["mis"]) * (sgn * (t["itt_c"] - t["itt_e"]) / 3.0)))
    res["n_pass_legs"] = len(legs_py)
    T2b = {}
    for feats in (["dE"], ["dB"], ["mis"], ["mis", "dE", "misxdE"], ["hold", "dpr", "dE"]):
        key = "+".join(feats)
        out = {}
        dl = []
        cl = []
        for ts in (2025, 2026):
            tr = [r for r in legs_py if r["s"] < ts]
            te = [r for r in legs_py if r["s"] == ts]
            w = fit_offset(tr, feats)
            for r in te:
                p1 = pred(r, w, feats)
                dl.append((r["y"] - p1) ** 2 - (r["y"] - r["p0"]) ** 2)
                cl.append(r["wk"])
            out[str(ts)] = [round(v, 4) for v in w]
        m, se, n, g = clustered_mean(dl, cl)
        T2b[key] = dict(coef_by_test_season=out, d_brier=round(m, 6), se=round(se, 6), t=round(m / se, 2) if se else None, n=n, weeks=g)
    res["t2b_pass_legs_walkforward"] = T2b
    # high-probability subset residuals by move direction
    hp = [r for r in legs_py if r["p0"] >= 0.85]
    cells = {}
    for lab, cond in (("move_against_ge1pt", lambda r: r["dE"] <= -1 / 3.0), ("move_with_ge1pt", lambda r: r["dE"] >= 1 / 3.0),
                      ("flat", lambda r: abs(r["dE"]) < 1 / 3.0), ("qchg", lambda r: r["qchg"]),
                      ("heat_and_against", lambda r: r["mis"] <= -1 and r["dE"] <= -1 / 3.0),
                      ("heat_only", lambda r: r["mis"] <= -1 and r["dE"] > -1 / 3.0)):
        sel = [r for r in hp if cond(r)]
        if sel:
            m, se, n, g = clustered_mean([r["y"] - r["p0"] for r in sel], [r["wk"] for r in sel])
            cells[lab] = dict(n=n, weeks=g, hit=round(sum(r['y'] for r in sel) / n, 4), p0=round(sum(r['p0'] for r in sel) / n, 4), resid=round(m, 4), se=round(se, 4))
    res["t2b_cells_p0_85plus"] = cells

    # --- T3 real Kalshi NFL legs joined to game move
    KL = rd(D + "CLA-315_scripts/nfl_graded_legs.jsonl")
    ab_fix = {"JAC": "JAX", "LAR": "LA"}
    byday = collections.defaultdict(list)
    for x in G.values():
        byday[(x["home"], x["away"])].append(x)
    t3 = []
    for k in KL:
        off = ab_fix.get(k["off"], k["off"])
        # find game in G: same teams and month-day match
        mon = {"OCT": "10", "NOV": "11", "DEC": "12"}.get(k["d"][2:5])
        if mon is None:
            continue
        day = f"20{k['d'][:2]}-{mon}-{k['d'][5:7]}"
        gm = None
        for x in G.values():
            if x["gday"] == day and off in (x["home"], x["away"]):
                gm = x
                break
        if gm is None:
            continue
        home = off == gm["home"]
        itt = lambda sp, tl: tl / 2 - sp / 2 if home else tl / 2 + sp / 2
        d_e = itt(gm["sp_c"], gm["tl_c"]) - itt(gm["sp_e"], gm["tl_e"])
        d_b = itt(gm["sp_c"], gm["tl_c"]) - itt(gm["sp_b"], gm["tl_b"])
        # YES floor helped by rising itt; NO (ceiling) hurt
        sgn = 1 if k["side"] == "yes" else -1
        t3.append(dict(tk=k["tk"], g=gm["g"], y=k["y"], ask=k["ask"], prot=k["prot"], fam=k["fam"], side=k["side"],
                       dE=sgn * d_e, dB=sgn * d_b, svh=k["svh"], st=k["st"]))
    res["t3_joined"] = len(t3)
    c3 = {}
    for lab, cond in (("all", lambda r: True), ("against_e_ge1", lambda r: r["dE"] <= -1), ("with_e_ge1", lambda r: r["dE"] >= 1),
                      ("flat_e", lambda r: abs(r["dE"]) < 1), ("against_b_ge0_5", lambda r: r["dB"] <= -0.5),
                      ("svh", lambda r: r["svh"]), ("svh_and_against_e", lambda r: r["svh"] and r["dE"] <= -1)):
        sel = [r for r in t3 if cond(r) and r["ask"] is not None]
        if sel:
            m, se, n, g = clustered_mean([r["y"] - r["ask"] for r in sel], [r["g"] for r in sel])
            c3[lab] = dict(n=n, games=g, hit=round(sum(r['y'] for r in sel) / n, 4), ask=round(sum(r['ask'] for r in sel) / n, 4), resid=round(m, 4), se=round(se, 4))
    res["t3_real_kalshi_cells"] = c3
    json.dump(res, open(OUT + "results_s2.json", "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
