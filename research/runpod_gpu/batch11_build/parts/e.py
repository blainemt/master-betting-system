
# ----------------------------------------------------------------------------- stage 4: combos
def build_combo_table(lg, tk_export, mult_rows):
    g = lg[lg.outcome.isin(["hit", "miss"])].copy()
    g["hit"] = (g.outcome == "hit").astype(int)
    rows = []
    for t, gg in g.groupby("ticker"):
        if len(gg) < 2: continue
        asks = gg.ask.values.astype(float)
        rows.append({"ticker": t, "n_legs": len(gg), "all_hit": int(gg.hit.min() == 1), "ask_cov": float(np.mean(np.isfinite(asks))),
                     "prod_ask": float(np.prod(np.clip(asks[np.isfinite(asks)], 1e-3, 1))) if np.isfinite(asks).any() else np.nan,
                     "slate_date": gg.event_date.min(), "last_date": gg.event_date.max(),
                     "n_sports": int(gg.sport.nunique()), "has_ncaab": bool((gg.sport == "NCAAB").any()),
                     "prot_share": float(gg.prot.mean()), "in_game_share": float(gg.in_game.fillna(0).mean()),
                     "mean_lead_h": float(gg.lead_h_use.mean()) if gg.lead_h_use.notna().any() else np.nan})
    C = pd.DataFrame(rows)
    te = tk_export.set_index("key")
    C["mult_paid"] = C.ticker.map(te.fill_price_or_mult) if "fill_price_or_mult" in te else np.nan
    C["stake"] = C.ticker.map(te.stake_usd) if "stake_usd" in te else np.nan
    C["fees_usd"] = C.ticker.map(te.fees_usd) if "fees_usd" in te else np.nan
    C["ticket_result"] = C.ticker.map(te.result) if "result" in te else None
    C["price_paid"] = 1.0 / C.mult_paid
    C["fee_paid_per_contract"] = C.fees_usd / (C.stake * C.mult_paid)
    return C, g

def combo_price_comparison(C):
    d = C[(C.ask_cov == 1.0) & C.price_paid.notna() & (C.ticket_result != "cashed_out")].copy()
    res = {"tickets_with_paid_price_and_full_leg_asks": int(len(d))}
    if not len(d): return res
    d["paid_minus_prod"] = d.price_paid - d.prod_ask
    d["paid_over_prod"] = d.price_paid / d.prod_ask
    res.update({"realized_all_hit": float(d.all_hit.mean()), "mean_price_paid": float(d.price_paid.mean()),
                "mean_prod_leg_asks": float(d.prod_ask.mean()), "median_paid_over_prod": float(d.paid_over_prod.median()),
                "share_paid_above_prod": float((d.price_paid > d.prod_ask).mean()),
                "mean_fee_paid_per_contract": float(d.fee_paid_per_contract.mean()),
                "roi_at_paid_price": float(np.mean((d.all_hit - d.price_paid - d.fee_paid_per_contract.fillna(fee_of(d.price_paid))) / (d.price_paid + d.fee_paid_per_contract.fillna(fee_of(d.price_paid))))),
                "roi_at_prod_leg_asks": float(np.mean((d.all_hit - d.prod_ask - fee_of(d.prod_ask)) / (d.prod_ask + fee_of(d.prod_ask))))})
    bins = [1, 3, 5, 9, 17, 33, 200]
    d["leg_bin"] = pd.cut(d.n_legs, bins, right=False).astype(str)
    res["by_leg_count"] = []
    for b, gg in d.groupby("leg_bin"):
        res["by_leg_count"].append({"leg_bin": b, "n": int(len(gg)), "wins": int(gg.all_hit.sum()), "realized": float(gg.all_hit.mean()),
                                    "mean_paid": float(gg.price_paid.mean()), "mean_prod_ask": float(gg.prod_ask.mean()),
                                    "median_paid_over_prod": float(gg.paid_over_prod.median())})
    return res

def shorten_split(g, C, rng, smoke):
    """Counterfactual smaller tickets built from legs of real combos. Price = prod(leg asks) APPROXIMATION (no combo quotes recorded)."""
    out = []
    paid = C.set_index("ticker")
    tickets = {t: gg for t, gg in g.groupby("ticker") if len(gg) >= 2 and gg.ask.notna().all()}
    per = 20 if smoke else 200
    for t, gg in tickets.items():
        n = len(gg)
        base_paid = paid.price_paid.get(t, np.nan) if t in paid.index else np.nan
        for k in [2, 3, 4]:
            if n < k: continue
            # split: partition legs into chunks of k (random order), evaluate each chunk
            for rep in range(3 if smoke else 10):
                idx = rng.permutation(n)
                for s in range(0, n - k + 1, k):
                    sub = gg.iloc[idx[s:s + k]]
                    price = float(np.prod(sub.ask.values))
                    out.append({"orig_ticker": t, "orig_n": n, "k": k, "mode": "split_chunks", "slate_date": sub.event_date.min(),
                                "price_approx": price, "win": int(sub.hit.min() == 1), "has_ncaab": bool((sub.sport == "NCAAB").any()),
                                "orig_paid": base_paid})
            # shorten: random k-subsets
            for rep in range(3 if smoke else 10):
                sub = gg.iloc[rng.choice(n, size=k, replace=False)]
                price = float(np.prod(sub.ask.values))
                out.append({"orig_ticker": t, "orig_n": n, "k": k, "mode": "random_subset", "slate_date": sub.event_date.min(),
                            "price_approx": price, "win": int(sub.hit.min() == 1), "has_ncaab": bool((sub.sport == "NCAAB").any()),
                            "orig_paid": base_paid})
    R = pd.DataFrame(out)
    if len(R):
        R = R[(R.price_approx > 0.005) & (R.price_approx < 0.995)]
        R["pnl"] = np.where(R.win == 1, 1.0 / (R.price_approx + fee_of(R.price_approx)) - 1.0, -1.0)
    return R

def summarize_short(R):
    res = []
    if not len(R): return res
    for (mode, k), gg in R.groupby(["mode", "k"]):
        for scope, d in [("all", gg), ("ex_ncaab", gg[~gg.has_ncaab]), ("orig_long_ge8", gg[gg.orig_n >= 8])]:
            if not len(d): continue
            fw = d[d.slate_date >= FWD_START]
            t, p = min_cluster_t(d.pnl.values, d.orig_ticker.values, d.slate_date.astype(str).values)
            res.append({"mode": mode, "k": int(k), "scope": scope, "tickets": int(len(d)), "wins": int(d.win.sum()),
                        "realized_hit": float(d.win.mean()), "mean_price_approx": float(d.price_approx.mean()),
                        "roi_after_fee": float(d.pnl.mean()), "clustered_t": t,
                        "forward_n": int(len(fw)), "forward_roi": float(fw.pnl.mean()) if len(fw) else None,
                        "pricing": "APPROXIMATION prod(leg asks); actual combo quotes for counterfactual sub-tickets not recorded"})
    return res

# ----------------------------------------------------------------------------- stage 5: MC bootstrap on real tickets
def mc_bootstrap(pnl_sets, device, target, seed=11):
    """Each trial resamples realized PnL of REAL tickets (nonparametric bootstrap of ROI); returns per-set summaries."""
    import torch
    res = {}
    total = 0
    sets = {k: np.asarray(v, float) for k, v in pnl_sets.items() if len(v) >= 5}
    if not sets: return res, 0
    per_set = int(math.ceil(target / len(sets)))
    gen = torch.Generator(device=device); gen.manual_seed(seed)
    for k, v in sets.items():
        vt = torch.tensor(v, dtype=torch.float32, device=device)
        n = len(v)
        B = 2000
        means = []
        done = 0
        while done < per_set:
            b = min(B, int(math.ceil((per_set - done) / n)) + 1)
            idx = torch.randint(0, n, (b, n), generator=gen, device=device)
            means.append(vt[idx].mean(dim=1).cpu().numpy())
            done += b * n
        m = np.concatenate(means)[: max(1, per_set // n)]
        total += len(m) * n
        res[k] = {"n_real_tickets": int(n), "mean_pnl": float(v.mean()), "boot_p05": float(np.quantile(m, 0.05)),
                  "boot_p95": float(np.quantile(m, 0.95)), "boot_prob_positive": float(np.mean(m > 0)), "mc_trials": int(len(m) * n)}
    return res, int(total)
