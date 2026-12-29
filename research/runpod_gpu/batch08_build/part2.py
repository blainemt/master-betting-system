
# -----------------------------------------------------------------------------
# Stage 1: diagnosis of the Protected gap (matched comparisons)
# -----------------------------------------------------------------------------
def matched_gap(legs, label):
    d = legs[legs["hit"].notna() & legs["ask"].notna() & (legs["ask"] > 0) & (legs["ask"] < 1)].copy()
    d["pnl"] = leg_pnl(d["ask"], d["hit"])
    keys = ["sport", "market_family", "side", "ask_band"]
    P = d[d["protected"] == 1]; N = d[d["protected"] == 0]
    out = {"label": label, "protected_n": int(len(P)), "nonprotected_n": int(len(N))}
    if len(P) == 0:
        return out
    out["protected_raw"] = {"n": int(len(P)), "hit": float(P["hit"].mean()), "mean_ask": float(P["ask"].mean()),
                            "ev_after_fee": float(P["pnl"].mean())}
    out["nonprotected_raw"] = {"n": int(len(N)), "hit": float(N["hit"].mean()), "mean_ask": float(N["ask"].mean()),
                               "ev_after_fee": float(N["pnl"].mean())}
    ns = N.groupby(keys).agg(n_np=("hit", "size"), hit_np=("hit", "mean"), ask_np=("ask", "mean"), pnl_np=("pnl", "mean")).reset_index()
    ps = P.groupby(keys).agg(n_p=("hit", "size"), hit_p=("hit", "mean"), ask_p=("ask", "mean"), pnl_p=("pnl", "mean")).reset_index()
    m = ps.merge(ns, on=keys, how="left")
    mm = m[m["n_np"].notna() & (m["n_np"] > 0)].copy()
    w = mm["n_p"].values.astype(float)
    out["matched_strata"] = int(len(mm)); out["protected_in_matched_strata"] = int(w.sum())
    out["protected_match_coverage"] = float(w.sum() / len(P))
    if len(mm):
        out["matched"] = {
            "protected_hit": float(np.average(mm["hit_p"], weights=w)),
            "nonprotected_hit_matched": float(np.average(mm["hit_np"], weights=w)),
            "protected_ask": float(np.average(mm["ask_p"], weights=w)),
            "nonprotected_ask_matched": float(np.average(mm["ask_np"], weights=w)),
            "protected_ev": float(np.average(mm["pnl_p"], weights=w)),
            "nonprotected_ev_matched": float(np.average(mm["pnl_np"], weights=w)),
        }
        out["matched"]["hit_gap_protected_minus_nonprotected"] = out["matched"]["protected_hit"] - out["matched"]["nonprotected_hit_matched"]
        out["matched"]["ask_gap_protected_minus_nonprotected"] = out["matched"]["protected_ask"] - out["matched"]["nonprotected_ask_matched"]
        out["matched"]["ev_gap_protected_minus_nonprotected"] = out["matched"]["protected_ev"] - out["matched"]["nonprotected_ev_matched"]
        # clustered test of matched gap: protected pnl minus matched nonprotected stratum mean pnl
        Pm = P.merge(ns[keys + ["pnl_np", "hit_np"]], on=keys, how="inner")
        diff = Pm["pnl"].values - Pm["pnl_np"].values
        tm, dfree, tg, td = min_cluster_t(diff, Pm["game"].values, Pm["date"].values)
        out["matched"]["pnl_diff_t_min_cluster"] = tm
        out["matched"]["pnl_diff_p_two_sided"] = float(min(1.0, 2 * (1 - p_one_sided(-abs(tm), dfree)))) if np.isfinite(tm) else float("nan")
    strata = m.copy()
    for c in ["hit_p", "ask_p", "pnl_p", "hit_np", "ask_np", "pnl_np"]:
        strata[c] = strata[c].astype(float)
    out["strata_table"] = strata.sort_values("n_p", ascending=False).head(40).to_dict("records")
    # by sport / side / band
    out["protected_by_sport"] = {s: {"n": int(len(g)), "hit": float(g["hit"].mean()), "ask": float(g["ask"].mean()), "ev": float(g["pnl"].mean())} for s, g in P.groupby("sport")}
    out["protected_by_family"] = {s: {"n": int(len(g)), "hit": float(g["hit"].mean()), "ask": float(g["ask"].mean()), "ev": float(g["pnl"].mean())} for s, g in P.groupby("market_family")}
    out["protected_by_band"] = {s: {"n": int(len(g)), "hit": float(g["hit"].mean()), "ask": float(g["ask"].mean()), "ev": float(g["pnl"].mean())} for s, g in P.groupby("ask_band")}
    out["protected_by_side"] = {s: {"n": int(len(g)), "hit": float(g["hit"].mean()), "ask": float(g["ask"].mean()), "ev": float(g["pnl"].mean())} for s, g in P.groupby("side")}
    # cause decomposition of busts
    def causes(g):
        b = g[g["hit"] == 0]
        vc = b["cause"].value_counts().to_dict()
        return {"n": int(len(g)), "busts": int(len(b)), "bust_rate": float(len(b) / len(g)) if len(g) else float("nan"),
                "postgame_coverage_of_busts": float(b["has_postgame"].mean()) if len(b) else float("nan"),
                "cause_counts": {k: int(v) for k, v in vc.items()},
                "cause_share_of_legs": {k: float(v / len(g)) for k, v in vc.items()} if len(g) else {}}
    out["protected_bust_causes"] = causes(P)
    matched_np = N.merge(mm[keys], on=keys, how="inner")
    out["matched_nonprotected_bust_causes"] = causes(matched_np)
    out["void_rates"] = {"protected_void_share_all_results": None}
    return out

def same_line_pairs(legs, label):
    """Same player/game/stat/threshold/side: Protected vs standard listing, both graded with real prices."""
    d = legs[legs["subj"].notna() & legs["thr"].notna() & legs["hit"].notna() & legs["ask"].notna()]
    P = d[d["protected"] == 1]; N = d[d["protected"] == 0]
    k = ["base", "game_code", "subj", "thr", "side"]
    m = P.merge(N[k + ["ask", "hit", "leg_key"]], on=k, suffixes=("_p", "_n"))
    r = {"label": label, "pairs": int(len(m))}
    if len(m):
        m["pnl_p"] = leg_pnl(m["ask_p"], m["hit_p"]); m["pnl_n"] = leg_pnl(m["ask_n"], m["hit_n"])
        r.update({"prot_ask": float(m["ask_p"].mean()), "std_ask": float(m["ask_n"].mean()),
                  "premium_prot_minus_std": float((m["ask_p"] - m["ask_n"]).mean()),
                  "prot_hit": float(m["hit_p"].mean()), "std_hit": float(m["hit_n"].mean()),
                  "outcome_disagreements": int((m["hit_p"] != m["hit_n"]).sum()),
                  "prot_ev": float(m["pnl_p"].mean()), "std_ev": float(m["pnl_n"].mean()),
                  "prot_void_or_saved": int(((m["hit_p"] == 1) & (m["hit_n"] == 0)).sum())})
    return r

# -----------------------------------------------------------------------------
# Alternatives that existed pregame
# -----------------------------------------------------------------------------
def build_alt_pool(graded, listings, price_map):
    """Pool of real Kalshi legs observed pregame in exports. Graded legs carry outcomes; listings carry prices only."""
    pool = graded[graded["subj"].notna() & graded["ask"].notna()].copy()
    pool["graded"] = pool["hit"].notna()
    extra = []
    if listings is not None and len(listings):
        L = listings[~listings["leg_key"].isin(set(pool["leg_key"]))].drop_duplicates("leg_key").copy()
        tc = _tick_cols(L["ticker"].tolist())
        L = pd.concat([L.reset_index(drop=True), tc], axis=1)
        L["protected"] = L["series"].astype(str).str.contains("PROT").astype(int)
        L["base"] = L["series"].astype(str).str.replace("PROT", "", regex=False)
        L["market_family"] = [market_family(s) for s in L["series"]]
        L["ask"] = L["price"]
        L["hit"] = np.nan; L["graded"] = False
        L["date"] = L["ev_date"]
        L = L[L["date"].notna() & (L["date"] < CUTOFF)]
        extra.append(L[["leg_key", "ticker", "side", "sport", "date", "series", "base", "game_code", "subj", "thr",
                        "market_family", "protected", "ask", "hit", "graded"]])
    cols = ["leg_key", "ticker", "side", "sport", "date", "series", "base", "game_code", "subj", "thr",
            "market_family", "protected", "ask", "hit", "graded"]
    pool = pd.concat([pool[cols]] + extra, ignore_index=True)
    pool = pool[pool["ask"].notna() & (pool["ask"] > 0) & (pool["ask"] < 1)]
    return pool.reset_index(drop=True)

def find_alternatives(prot, pool):
    """For each protected leg: (a) same player/stat/side standard line that is safer (YES: lower thr; NO: higher thr)
    and priced >= protected ask - 0.02; (b) other nonprotected leg in the same game at a similar price (+/- band),
    graded. Only alternatives observed in pregame exports."""
    by_player = {k: g for k, g in pool.groupby(["base", "game_code", "subj", "side"])}
    by_game = {k: g for k, g in pool.groupby(["game_code"])}
    rows = []
    for r in prot.itertuples(index=False):
        rec = {"leg_key": r.leg_key}
        # (a) same player safer line
        cand = by_player.get((r.base, r.game_code, r.subj, r.side))
        best = None
        if cand is not None and pd.notna(r.thr):
            c = cand[(cand["protected"] == 0) & cand["graded"] & cand["thr"].notna() & (cand["leg_key"] != r.leg_key)]
            if r.side == "yes":
                c = c[c["thr"] < r.thr]
            else:
                c = c[c["thr"] > r.thr]
            c = c[c["ask"] >= r.ask - 0.02]
            if len(c):
                c = c.assign(_d=(c["ask"] - r.ask).abs()).sort_values(["_d", "thr"])
                best = c.iloc[0]
        if best is not None:
            rec.update({"sp_key": best["leg_key"], "sp_ask": float(best["ask"]), "sp_hit": float(best["hit"]), "sp_thr": float(best["thr"])})
        # (a2) same player same line standard (switch protection off) -- reported as reference
        same = None
        if cand is not None and pd.notna(r.thr):
            c = cand[(cand["protected"] == 0) & cand["graded"] & (cand["thr"] == r.thr)]
            if len(c):
                same = c.iloc[0]
        if same is not None:
            rec.update({"ss_key": same["leg_key"], "ss_ask": float(same["ask"]), "ss_hit": float(same["hit"])})
        # (b) other nonprotected similar price same game
        g = by_game.get(r.game_code)
        ob = None
        if g is not None:
            c = g[(g["protected"] == 0) & g["graded"] & (g["subj"] != r.subj) & ((g["ask"] - r.ask).abs() <= SIM_PRICE_BAND)]
            c = c[~((c["base"] == r.base) & (c["subj"] == r.subj))]
            if len(c):
                c = c.assign(_d=(c["ask"] - r.ask).abs()).sort_values(["_d", "ask"], ascending=[True, False])
                ob = c.iloc[0]
        if ob is not None:
            rec.update({"op_key": ob["leg_key"], "op_ask": float(ob["ask"]), "op_hit": float(ob["hit"])})
        rows.append(rec)
    return pd.DataFrame(rows)
