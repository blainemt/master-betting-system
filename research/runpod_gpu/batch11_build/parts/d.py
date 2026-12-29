
# ----------------------------------------------------------------------------- stage 1: timing breakdowns
def lead_bucket(h):
    if pd.isna(h): return "unknown"
    if h < 0: return "in_game(<0h)"
    if h < 0.5: return "0-0.5h"
    if h < 2: return "0.5-2h"
    if h < 6: return "2-6h"
    if h < 24: return "6-24h"
    return ">=24h"

def leg_econ(d, price_col="ask"):
    p = d[price_col].astype(float)
    return d.hit - p - fee_of(p)

def summarize_group(d, label):
    if not len(d):
        return {"group": label, "n": 0}
    ev = leg_econ(d)
    return {"group": label, "n": int(len(d)), "hit": float(d.hit.mean()), "mean_ask": float(d.ask.mean()),
            "ev_after_fee_per_contract": float(np.mean(ev)), "roi_on_cost": float(np.sum(ev) / np.sum(d.ask + fee_of(d.ask))),
            "protected_share": float(d.prot.mean()), "n_games": int(d.event.nunique())}

def stage1(legs):
    d = legs.copy()
    d["lead_bucket"] = d.lead_h_use.map(lead_bucket)
    res = {"by_lead_time": [], "by_entry_type": [], "by_price_movement": [], "protected_by_lead_time": []}
    order = ["in_game(<0h)", "0-0.5h", "0.5-2h", "2-6h", "6-24h", ">=24h", "unknown"]
    for b in order:
        res["by_lead_time"].append(summarize_group(d[d.lead_bucket == b], b))
        res["protected_by_lead_time"].append(summarize_group(d[(d.lead_bucket == b) & (d.prot == 1)], "protected|" + b))
    main = d[d.sport != "NCAAB"]
    res["by_entry_type"].append(summarize_group(main[main.in_game == 1], "in_game_entry"))
    res["by_entry_type"].append(summarize_group(main[main.in_game == 0], "pregame_entry"))
    res["by_entry_type"].append(summarize_group(main[main.in_game.isna()], "entry_type_unknown"))
    res["by_entry_type"].append(summarize_group(d[d.sport == "NCAAB"], "ncaab_shadow_only"))
    pm = main[main.move_entry_to_close.notna()]
    for lab, m in [("adverse_move_ask_down_gt_1c", pm.move_entry_to_close < -0.01), ("flat_within_1c", pm.move_entry_to_close.abs() <= 0.01),
                   ("favorable_move_ask_up_gt_1c", pm.move_entry_to_close > 0.01)]:
        r = summarize_group(pm[m], lab)
        if m.sum():
            r["mean_move"] = float(pm[m].move_entry_to_close.mean())
            r["proxy_share"] = float(pm[m].snap_proxy.mean())
        res["by_price_movement"].append(r)
    hp = main[(main.ask >= 0.80) & (main.ask <= 0.95)]
    res["high_prob_80_95"] = summarize_group(hp, "high_prob_80_95")
    res["protected_80_95"] = summarize_group(hp[hp.prot == 1], "protected_80_95")
    return res

# ----------------------------------------------------------------------------- stage 3: execution strategies
def contract_pnl(win, price):
    price = np.asarray(price, float)
    return np.asarray(win, float) - price - fee_of(price)

def strategy_rows(legs):
    """Build per-leg outcomes for each predeclared execution strategy. Returns long DataFrame."""
    d = legs[(legs.sport != "NCAAB")].copy()
    rows = []
    def add(name, sub, price, win, real, note):
        if not len(sub): return
        t = pd.DataFrame({"strategy": name, "event_date": sub.event_date.values, "event": sub.event.values, "sport": sub.sport.values,
                          "prot": sub.prot.values, "price": np.asarray(price, float), "win": np.asarray(win, float),
                          "real_price": real, "note": note, "market_ticker": sub.market_ticker.values, "side": sub.side.values})
        rows.append(t)
    add("S0_buy_at_original_time", d, d.ask, d.hit, True, "recorded entry ask")
    # later snapshot: last pregame snapshot after placement; only legs with recorded path
    w = d[(d.later_n > 0) & d.later_ask.notna() & (d.in_game != 1)]
    add("S1_wait_later_pregame_snapshot", w, w.later_ask, w.hit, True, "recorded last pregame ask after placement (Protected: base-series proxy)")
    add("S1_baseline_same_legs_original", w, w.ask, w.hit, True, "original ask on the same legs as S1")
    for off in LIMIT_OFFSETS:
        L = d[(d.later_n > 0) & (d.in_game != 1)].copy()
        lim = (L.ask - off).clip(0.01, 0.99)
        filled = L.min_later_ask <= lim + 1e-9
        F = L[filled]
        add(f"S2_limit_minus_{int(off*100)}c", F, lim[filled], F.hit, True,
            "filled only if a later recorded pregame ask <= limit; fill at limit; unfilled = no trade")
        add(f"S2_baseline_same_legs_original_off{int(off*100)}c", F, F.ask, F.hit, True, "original ask on filled legs")
    # NO on overpriced Protected legs
    P = d[(d.prot == 1) & (d.ask >= NO_PROT_MIN_ASK) & (d.side == "yes")]
    Pr = P[P.no_entry_ask.notna()]
    add("S3_buy_NO_protected_recorded_no_ask", Pr, Pr.no_entry_ask, 1 - Pr.hit, True, "recorded NO ask at/before placement on base-series market (proxy for Protected contract)")
    Ph = P[P.no_entry_ask.isna()]
    add("S3_buy_NO_protected_hypothetical_1_minus_bid", Ph, (1 - (Ph.ask - 0.01)).clip(0.01, 0.99), 1 - Ph.hit, False,
        "HYPOTHETICAL: NO ask approximated as 1-(ask-1c); not promotable")
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()

def eval_strategy_table(S, n_tests_extra=0):
    out = []
    if not len(S): return out, 0
    names = list(S.strategy.unique())
    for nm in names:
        g = S[S.strategy == nm]
        pnl = contract_pnl(g.win, g.price)
        cost = g.price + fee_of(g.price)
        wf = g.event_date < FWD_START; fw = ~wf
        t_wf, p_wf = min_cluster_t(pnl[wf.values], g.event[wf].values, g.event_date[wf].astype(str).values) if wf.sum() else (None, None)
        t_fw, p_fw = min_cluster_t(pnl[fw.values], g.event[fw].values, g.event_date[fw].astype(str).values) if fw.sum() else (None, None)
        out.append({"strategy": nm, "n": int(len(g)), "wins": int(g.win.sum()), "losses": int((1 - g.win).sum()),
                    "hit": float(g.win.mean()), "mean_price": float(g.price.mean()),
                    "pnl_per_contract": float(np.mean(pnl)), "roi_on_cost": float(np.sum(pnl) / np.sum(cost)),
                    "real_price": bool(g.real_price.all()), "note": g.note.iloc[0],
                    "wf_n": int(wf.sum()), "wf_pnl": float(np.mean(pnl[wf.values])) if wf.sum() else None, "wf_clustered_t": t_wf,
                    "forward_n": int(fw.sum()), "forward_wins": int(g.win[fw].sum()), "forward_losses": int((1 - g.win[fw]).sum()),
                    "forward_pnl": float(np.mean(pnl[fw.values])) if fw.sum() else None, "forward_clustered_t": t_fw, "forward_p_one": p_fw})
    return out, len(out)

def apply_gate(cands, n_tests, real_required=True):
    praw = np.array([c["forward_p_one"] if c.get("forward_p_one") is not None else np.nan for c in cands])
    q = bh_qvalues(praw)
    for c, qq in zip(cands, q):
        pb = c.get("forward_p_one")
        c["bonferroni_p"] = min(1.0, pb * max(1, n_tests)) if pb is not None else None
        c["bh_q"] = float(qq) if np.isfinite(qq) else None
        fails = []
        if c["forward_n"] < GATE["forward_n_min"]: fails.append("forward_n<50")
        if c["forward_wins"] < GATE["forward_wins_min"]: fails.append("forward_wins<3")
        if c["forward_losses"] < GATE["forward_losses_min"]: fails.append("forward_losses<3")
        if c["wf_clustered_t"] is None or c["wf_clustered_t"] < 2.0: fails.append("wf_clustered_t<2")
        if c["forward_clustered_t"] is None or c["forward_clustered_t"] < 3.0: fails.append("forward_clustered_t<3")
        if c["bonferroni_p"] is None or c["bonferroni_p"] >= 0.05: fails.append("bonferroni")
        if c["bh_q"] is None or c["bh_q"] >= 0.05: fails.append("bh_q")
        fp = c.get("forward_pnl", c.get("forward_roi"))
        if fp is None or fp <= 0: fails.append("forward_ev<=0")
        if real_required and not c.get("real_price", False): fails.append("not_real_market_price")
        if c.get("has_ncaab", False): fails.append("ncaab")
        c["gate_failures"] = fails
        allroi = c.get("pnl_per_contract", c.get("roi_after_fee"))
        if not fails: c["status"] = "PROMOTE"
        elif fp is not None and fp > 0 and allroi is not None and allroi > 0 and "ncaab" not in fails and "not_real_market_price" not in fails:
            c["status"] = "SHADOW"
        else: c["status"] = "REJECT"
    return cands
