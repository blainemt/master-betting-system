
# -----------------------------------------------------------------------------
# Stage 3: replacement strategies
# -----------------------------------------------------------------------------
STRATS = ["keep", "skip", "repl_same_player_safer_else_keep", "repl_same_player_safer_else_skip",
          "repl_other_similar_else_keep", "repl_other_similar_else_skip", "switch_to_standard_same_line_else_keep"]

def apply_strategy(df, strat, gate=None):
    """Returns (pnl, played_mask, replaced_mask, alt_ask). gate: boolean array; if given, strategy only applied where gate True."""
    n = len(df)
    keep_pnl = leg_pnl(df["ask"], df["hit"])
    pnl = keep_pnl.copy(); played = np.ones(n, bool); replaced = np.zeros(n, bool); alt_ask = df["ask"].values.astype(float).copy()
    if strat == "keep":
        return pnl, played, replaced, alt_ask
    g = np.ones(n, bool) if gate is None else np.asarray(gate, bool)
    if strat == "skip":
        pnl[g] = 0.0; played[g] = False; alt_ask[g] = np.nan
        return pnl, played, replaced, alt_ask
    if strat.startswith("repl_same_player_safer"):
        ak, hk, else_skip = "sp_ask", "sp_hit", strat.endswith("else_skip")
    elif strat.startswith("repl_other_similar"):
        ak, hk, else_skip = "op_ask", "op_hit", strat.endswith("else_skip")
    else:
        ak, hk, else_skip = "ss_ask", "ss_hit", False
    has = df[ak].notna().values if ak in df else np.zeros(n, bool)
    use = g & has
    if use.any():
        a = df.loc[use, ak].values.astype(float); h = df.loc[use, hk].values.astype(float)
        pnl[use] = leg_pnl(a, h); replaced[use] = True; alt_ask[use] = a
    miss = g & ~has
    if else_skip:
        pnl[miss] = 0.0; played[miss] = False; alt_ask[miss] = np.nan
    return pnl, played, replaced, alt_ask

def within_slice_threshold(prev_scores, frac):
    prev_scores = np.asarray(prev_scores, float)
    prev_scores = prev_scores[np.isfinite(prev_scores)]
    if len(prev_scores) < 10:
        return np.nan
    return float(np.quantile(prev_scores, 1 - frac))

def strategy_eval(prot_oos):
    """Walk-forward strategy evaluation on deduped protected legs with OOS bust-risk scores.
    Veto thresholds are within-slice quantiles of OOS scores from strictly earlier folds."""
    results = []
    folds = sorted(prot_oos["fold_order"].unique())
    per_leg = []
    for slice_name, sl in [("protected_main", prot_oos[prot_oos["sport"].isin(MAIN)]),
                           ("protected_nba", prot_oos[prot_oos["sport"] == "NBA"]),
                           ("protected_nfl", prot_oos[prot_oos["sport"] == "NFL"]),
                           ("protected_ncaab_shadow", prot_oos[prot_oos["sport"] == "NCAAB"])]:
        for fo in folds:
            cur = sl[sl["fold_order"] == fo].copy()
            if len(cur) == 0:
                continue
            prev = sl[sl["fold_order"] < fo]
            kind = cur["kind"].iloc[0]
            # ungated
            for strat in STRATS:
                pnl, played, replaced, aa = apply_strategy(cur, strat)
                t = cur[["leg_key", "sport", "date", "game", "ask", "hit", "kind"]].copy()
                t["pnl"] = pnl; t["played"] = played; t["replaced"] = replaced
                results.append({"slice": slice_name, "fold_order": int(fo), "kind": kind, "rule": "always", "strategy": strat,
                                "n_slice": int(len(cur)), "n_flagged": int(len(cur)) if strat != "keep" else 0,
                                "frac_flagged": 1.0 if strat != "keep" else 0.0, "n_replaced": int(replaced.sum()),
                                "n_skipped": int((~played).sum()), "threshold": None, "rows": t})
            for frac in DROP_FRACS:
                thr = within_slice_threshold(prev["p_ens_bust"].values, frac)
                if not np.isfinite(thr):
                    continue
                flag = cur["p_ens_bust"].values >= thr
                for strat in STRATS[1:]:
                    pnl, played, replaced, aa = apply_strategy(cur, strat, gate=flag)
                    t = cur[["leg_key", "sport", "date", "game", "ask", "hit", "kind"]].copy()
                    t["pnl"] = pnl; t["played"] = played; t["replaced"] = replaced
                    results.append({"slice": slice_name, "fold_order": int(fo), "kind": kind, "rule": f"veto_top_{int(frac*100)}pct",
                                    "strategy": strat, "n_slice": int(len(cur)), "n_flagged": int(flag.sum()),
                                    "frac_flagged": float(flag.mean()), "n_replaced": int(replaced.sum()),
                                    "n_skipped": int((~played).sum()), "threshold": thr, "rows": t})
    # aggregate by slice/rule/strategy over wf and forward
    agg = []
    groups = {}
    for r in results:
        groups.setdefault((r["slice"], r["rule"], r["strategy"]), []).append(r)
    for (sl, rule, strat), rs in groups.items():
        rec = {"slice": sl, "rule": rule, "strategy": strat}
        for kind in ["wf", "forward"]:
            parts = [r for r in rs if r["kind"] == kind]
            if not parts:
                rec[kind] = {"n": 0}; continue
            rows = pd.concat([p["rows"] for p in parts], ignore_index=True)
            keep_rows = [p for p in rs if p["kind"] == kind]
            n_slice = sum(p["n_slice"] for p in parts)
            s = summarize_pnl(rows, "pnl")
            s.update({"n_slice": int(n_slice), "n_flagged": int(sum(p["n_flagged"] for p in parts)),
                      "actual_frac_flagged": float(sum(p["n_flagged"] for p in parts) / max(1, n_slice)),
                      "n_replaced": int(sum(p["n_replaced"] for p in parts)), "n_skipped": int(sum(p["n_skipped"] for p in parts)),
                      "actual_frac_removed_or_replaced": float((sum(p["n_replaced"] for p in parts) + sum(p["n_skipped"] for p in parts)) / max(1, n_slice)),
                      "played_n": int(rows["played"].sum()),
                      "played_hit_rate": float(rows.loc[rows["played"], "hit"].mean()) if rows["played"].any() else float("nan"),
                      "wins": int(((rows["pnl"] > 0)).sum()), "losses": int(((rows["pnl"] < 0)).sum()),
                      "thresholds": [p["threshold"] for p in parts]})
            # delta vs keep on same legs
            kp = [g for g in groups.get((sl, "always", "keep"), []) if g["kind"] == kind]
            if kp:
                krows = pd.concat([p["rows"] for p in kp], ignore_index=True).set_index("leg_key")
                d = rows.set_index("leg_key")
                common = d.index.intersection(krows.index)
                delta = d.loc[common, "pnl"].values - krows.loc[common, "pnl"].values
                tm, dfree, tg, td = min_cluster_t(delta, d.loc[common, "game"].values, d.loc[common, "date"].values)
                s.update({"delta_vs_keep_mean": float(np.mean(delta)) if len(delta) else float("nan"), "delta_t_min_cluster": tm,
                          "delta_df": dfree, "keep_mean_pnl": float(krows.loc[common, "pnl"].mean()) if len(common) else float("nan")})
            rec[kind] = s
        agg.append(rec)
    return agg

# -----------------------------------------------------------------------------
# Stage 4: correlated parlay Monte Carlo
# -----------------------------------------------------------------------------
def nearest_pd_chol(C):
    C = np.asarray(C, float)
    w, v = np.linalg.eigh(C)
    w = np.clip(w, 1e-6, None)
    C2 = v @ np.diag(w) @ v.T
    d = np.sqrt(np.diag(C2)); C2 = C2 / np.outer(d, d)
    return np.linalg.cholesky(C2 + 1e-8 * np.eye(len(C)))

def ticket_corr(games, rho_same, rho_diff):
    n = len(games)
    C = np.eye(n)
    for i in range(n):
        for j in range(i + 1, n):
            C[i, j] = C[j, i] = rho_same if games[i] == games[j] else rho_diff
    return C

def estimate_rhos(tickets_legs):
    acc = {"same": [0.0, 0.0, 0.0, 0], "diff": [0.0, 0.0, 0.0, 0]}
    for t, g in tickets_legs.groupby("ticket"):
        g = g[g["hit"].notna() & g["ask"].notna()]
        n = len(g)
        if n < 2 or n > 80:
            continue
        r = g["hit"].values - g["ask"].values
        gm = g["game"].values
        for i in range(n):
            for j in range(i + 1, n):
                k = "same" if gm[i] == gm[j] else "diff"
                a = acc[k]; a[0] += r[i] * r[j]; a[1] += r[i] ** 2; a[2] += r[j] ** 2; a[3] += 1
    out = {}
    for k, a in acc.items():
        rho = a[0] / math.sqrt(a[1] * a[2]) if a[3] > 10 and a[1] > 0 and a[2] > 0 else 0.0
        out[k] = {"pairs": a[3], "rho": float(np.clip(rho, -0.3, 0.8))}
    return out

def sim_joint(C, p, trials, device, seed, chunk=250000):
    import torch
    n = len(p)
    if n == 0:
        return 1.0
    L = torch.tensor(nearest_pd_chol(C), dtype=torch.float32, device=device)
    pt = torch.tensor(np.asarray(p, np.float32), device=device)
    gen = torch.Generator(device=device); gen.manual_seed(int(seed) % (2**31 - 1))
    wins = 0; done = 0
    while done < trials:
        b = min(chunk, trials - done)
        z = torch.randn(b, n, generator=gen, device=device)
        u = torch.special.ndtr(z @ L.T)
        wins += int((u <= pt[None, :]).all(dim=1).sum().item())
        done += b
    return wins / trials

def ticket_strategy_legs(g, strat, alt_lookup, gate_flags):
    """Modify ticket legs. Returns list of (leg_key, game, ask, hit, void) for remaining legs, cost multiplier ratio."""
    out = []; ratio = 1.0; n_prot = 0; n_changed = 0
    for r in g.itertuples(index=False):
        is_p = r.protected == 1
        void = (r.result == "void")
        if not is_p or strat == "keep" or void:
            if not void:
                out.append((r.leg_key, r.game, r.ask, r.hit))
            continue
        n_prot += 1
        flagged = gate_flags.get(r.leg_key, True)
        if not flagged:
            out.append((r.leg_key, r.game, r.ask, r.hit)); continue
        if strat == "skip":
            ratio *= r.ask; n_changed += 1; continue
        alt = alt_lookup.get(r.leg_key, {})
        key = "sp" if strat.startswith("repl_same_player_safer") else ("op" if strat.startswith("repl_other_similar") else "ss")
        if f"{key}_ask" in alt and alt[f"{key}_ask"] is not None and np.isfinite(alt[f"{key}_ask"]):
            a = alt[f"{key}_ask"]; h = alt[f"{key}_hit"]
            ratio *= r.ask / a; n_changed += 1
            out.append((alt[f"{key}_key"], r.game, a, h))
        elif strat.endswith("else_skip"):
            ratio *= r.ask; n_changed += 1
        else:
            out.append((r.leg_key, r.game, r.ask, r.hit))
    return out, ratio, n_prot, n_changed
