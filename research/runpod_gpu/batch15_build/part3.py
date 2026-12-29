
# ----------------------------------------------------------------------------- decision rows and maker orders
def build_decisions(W):
    W = W.sort_values(["ticker", "snap_ts"]).reset_index(drop=True)
    g = W.groupby("ticker", sort=False)
    W["n_path"] = g.snap_ts.transform("size")
    W["pos"] = g.cumcount()
    W["n_later"] = W.n_path - W.pos - 1
    for c in ["yes_bid", "yes_ask", "no_bid", "no_ask"]:
        W[c] = W[c].astype(float)
    W["yes_mid"] = (W.yes_bid + W.yes_ask) / 2
    W["prev_yes_mid"] = g.yes_mid.shift(1)
    W["prev2_yes_mid"] = g.yes_mid.shift(2)
    W["next_yes_mid"] = g.yes_mid.shift(-1)
    W["last_yes_mid"] = g.yes_mid.transform("last")
    W["k_vel1"] = W.yes_mid - W.prev_yes_mid
    W["k_vel2"] = W.yes_mid - W.prev2_yes_mid
    dt_prev = (W.snap_ts - g.snap_ts.shift(1)).dt.total_seconds() / 60
    W["mins_since_prev"] = dt_prev
    # future extrema over strictly later snapshots (reverse cumulative)
    def rev_cum(col, fn):
        out = np.full(len(W), np.nan)
        vals = W[col].values.astype(float)
        for t, ii in W.groupby("ticker", sort=False).indices.items():
            v = vals[ii]
            fut = np.full(len(v), np.nan)
            run = np.nan
            for j in range(len(v) - 1, -1, -1):
                fut[j] = run
                x = v[j]
                if np.isfinite(x):
                    run = x if not np.isfinite(run) else (min(run, x) if fn == "min" else max(run, x))
            out[ii] = fut
        return out
    for side in ["yes", "no"]:
        W[f"fut_min_{side}_ask"] = rev_cum(f"{side}_ask", "min")
        W[f"fut_min_{side}_bid"] = rev_cum(f"{side}_bid", "min")
    W["kind"] = W.series.map(market_kind)
    W["game"] = W.sport + ":" + W.event
    W["date"] = W.tdate
    return W

def make_orders(D):
    """One passive buy order per (decision snapshot with >=1 later snapshot, side, placement)."""
    D = D[D.n_later >= 1]
    rows = []
    for side in ["yes", "no"]:
        bid = D[f"{side}_bid"].values; ask = D[f"{side}_ask"].values
        spread = ask - bid
        mid = (bid + ask) / 2
        lims = {"bid": bid, "bid1": bid + 0.01, "mid": np.floor(mid * 100 + 1e-6) / 100, "askm1": ask - 0.01}
        for pl in PLACEMENTS:
            L = np.round(lims[pl], 4)
            ok = (bid > 0.005) & (ask < 0.995) & (ask > bid) & (L >= bid - 1e-9) & (L < ask - 1e-9) & (L >= 0.10 - 1e-9) & (L <= 0.90 + 1e-9)
            if pl == "bid1":
                ok &= spread >= 0.02 - 1e-9
            if not ok.any():
                continue
            sub = D[ok]
            Ls = L[ok]
            fa = sub[f"fut_min_{side}_ask"].values; fb = sub[f"fut_min_{side}_bid"].values
            touch = (fa <= Ls + 1e-9) | (fb < Ls - 1e-9)
            through = (fa < Ls - 1e-9) | (fb < Ls - 1e-9)
            win = sub.yes_won.values.astype(int) if side == "yes" else 1 - sub.yes_won.values.astype(int)
            o = pd.DataFrame({
                "ticker": sub.ticker.values, "sport": sub.sport.values, "kind": sub.kind.values, "series": sub.series.values,
                "game": sub.game.values, "date": sub.date.values, "snap_ts": sub.snap_ts.values, "side": side, "placement": pl,
                "limit": Ls, "bid": bid[ok], "ask": ask[ok], "spread": spread[ok], "minutes_to_tip": sub.minutes_to_tip.values,
                "fill_touch": touch.astype(int), "fill_through": through.astype(int), "win": win,
                "taker_ask": ask[ok],
                "p_book_side": (sub.p_book_yes.values if side == "yes" else 1 - sub.p_book_yes.values),
                "p_book_prev_side": (sub.p_book_prev.values if side == "yes" else 1 - sub.p_book_prev.values),
                "book_age_min": sub.book_age_min.values,
                "k_vel_side": (sub.k_vel1.values if side == "yes" else -sub.k_vel1.values),
                "k_vel2_side": (sub.k_vel2.values if side == "yes" else -sub.k_vel2.values),
                "ml_team_move": sub.ml_team_move.values, "main_line_move": sub.main_line_move.values,
                "book_nobs_before": sub.book_nobs_before.values, "settle_src": sub.settle_src.values,
                "decision_ix": sub.index.values,
            })
            rows.append(o)
    O = pd.concat(rows, ignore_index=True)
    O["book_gap_side"] = O.p_book_side - O.limit  # sportsbook no-vig minus our limit
    O["book_gap_vs_ask"] = O.p_book_side - O.taker_ask
    O["book_move_side"] = O.p_book_side - O.p_book_prev_side
    O["price_bucket"] = pd.cut(O.limit, [0.0999, 0.2, 0.4, 0.6, 0.8, 0.9001], labels=["10-20", "20-40", "40-60", "60-80", "80-90"]).astype(str)
    return O

def clustered_summ(d, pnl_col="pnl", cost_col="cost", win_col="win"):
    if len(d) == 0:
        return {"n": 0}
    v = d[pnl_col].values.astype(float)
    t, p = b9.min_cluster_t(v, d.game.values, d.date.values)
    cost = d[cost_col].values.astype(float)
    return {"n": int(len(d)), "wins": int((d[win_col].values == 1).sum()), "losses": int((d[win_col].values == 0).sum()),
            "hit_rate": float(d[win_col].mean()), "mean_price": float(np.nanmean(cost)),
            "ev_per_contract": float(v.mean()), "roi_on_cost": float(v.sum() / np.nansum(cost)) if np.nansum(cost) > 0 else None,
            "min_clustered_t": t, "p_one": p, "n_games": int(d.game.nunique()), "n_dates": int(d.date.nunique()),
            "n_tickers": int(d.ticker.nunique())}

def stage_a(W, fwd_start):
    """Cross-venue steam/lag: does sportsbook-minus-Kalshi gap and sportsbook movement predict Kalshi's subsequent move and settlement?"""
    A = W[W.p_book_yes.notna() & (W.n_later >= 1)].copy()
    A = A[(A.yes_ask > A.yes_bid) & (A.yes_bid > 0) & (A.yes_ask < 1)]
    A["gap"] = A.p_book_yes - A.yes_mid
    A["book_move"] = A.p_book_yes - A.p_book_prev
    A["next_move"] = A.next_yes_mid - A.yes_mid
    A["close_move"] = A.last_yes_mid - A.yes_mid
    A["main"] = A.sport.isin(MAIN)
    res = {"decision_rows_with_book": int(len(A)), "tickers": int(A.ticker.nunique()),
           "by_sport_kind": {f"{a}|{b}": int(v) for (a, b), v in A.groupby(["sport", "kind"]).size().items()},
           "book_src": {str(k): int(v) for k, v in A.book_src.value_counts().items()}}
    def corr_block(d, label):
        out = {"label": label, "n": int(len(d))}
        if len(d) < 10: return out
        for x in ["gap", "book_move", "ml_team_move", "main_line_move"]:
            for y in ["next_move", "close_move"]:
                m = d[x].notna() & d[y].notna()
                if m.sum() > 10 and d.loc[m, x].std() > 0 and d.loc[m, y].std() > 0:
                    out[f"corr_{x}_vs_{y}"] = float(np.corrcoef(d.loc[m, x], d.loc[m, y])[0, 1])
                    # slope of subsequent Kalshi move on signal, date-clustered t
                    xv = d.loc[m, x].values; yv = d.loc[m, y].values
                    beta = float(np.polyfit(xv, yv, 1)[0]) if len(xv) > 2 else None
                    out[f"slope_{y}_on_{x}"] = beta
                    out[f"n_{x}_vs_{y}"] = int(m.sum())
        # direction hit: sign(gap) predicts sign(next move) when |gap| >= 2c
        m = d.gap.abs() >= 0.02
        mm = m & (d.next_move != 0) & d.next_move.notna()
        if mm.sum():
            out["share_next_move_toward_book_when_gap_ge_2c"] = float((np.sign(d.loc[mm, "next_move"]) == np.sign(d.loc[mm, "gap"])).mean())
            out["n_gap_ge_2c_next_nonzero"] = int(mm.sum())
        mc = m & (d.close_move != 0)
        if mc.sum():
            out["share_close_move_toward_book_when_gap_ge_2c"] = float((np.sign(d.loc[mc, "close_move"]) == np.sign(d.loc[mc, "gap"])).mean())
        # settlement accuracy: Brier of book vs Kalshi mid vs ask
        y = d.yes_won.values.astype(float)
        out["brier_kalshi_mid"] = float(np.mean((d.yes_mid.values - y) ** 2))
        out["brier_book"] = float(np.mean((d.p_book_yes.values - y) ** 2))
        out["brier_kalshi_yes_ask"] = float(np.mean((d.yes_ask.values - y) ** 2))
        blend = 0.5 * d.yes_mid.values + 0.5 * d.p_book_yes.values
        out["brier_blend_50_50"] = float(np.mean((blend - y) ** 2))
        dl = -(y * np.log(b9.clip(d.p_book_yes.values)) + (1 - y) * np.log(1 - b9.clip(d.p_book_yes.values))) + \
             (y * np.log(b9.clip(d.yes_mid.values)) + (1 - y) * np.log(1 - b9.clip(d.yes_mid.values)))
        t, p = b9.min_cluster_t(dl, d.game.values, d.date.values)
        out["logloss_book_minus_kalshi_mid"] = float(dl.mean()); out["logloss_diff_min_cluster_t"] = t
        # gap buckets -> realized yes rate vs mid
        gb = pd.cut(d.gap, [-1, -0.06, -0.03, -0.01, 0.01, 0.03, 0.06, 1])
        tab = d.groupby(gb, observed=True).agg(n=("yes_won", "size"), yes_rate=("yes_won", "mean"), mid=("yes_mid", "mean"), book=("p_book_yes", "mean"),
                                               next_move=("next_move", "mean"), close_move=("close_move", "mean"))
        out["gap_buckets"] = {str(k): {kk: (None if pd.isna(vv) else float(vv)) for kk, vv in v.items()} for k, v in tab.iterrows()}
        return out
    res["ALL"] = corr_block(A, "ALL_incl_ncaab")
    res["MAIN"] = corr_block(A[A.main], "MAIN")
    res["MAIN_wf"] = corr_block(A[A.main & (A.date < fwd_start)], "MAIN_wf_segment")
    res["MAIN_forward"] = corr_block(A[A.main & (A.date >= fwd_start)], "MAIN_forward_segment")
    res["NCAAB_shadow"] = corr_block(A[~A.main], "NCAAB_shadow")
    for k in ["moneyline", "spread", "total", "prop"]:
        res[f"MAIN_{k}"] = corr_block(A[A.main & (A.kind == k)], f"MAIN_{k}")
    return res, A

def steam_taker_rows(A):
    """Side-level taker rows: buy YES at yes_ask or NO at no_ask when sportsbook no-vig exceeds that ask by a gap."""
    rows = []
    for side in ["yes", "no"]:
        ask = A[f"{side}_ask"].values
        pb = A.p_book_yes.values if side == "yes" else 1 - A.p_book_yes.values
        pprev = A.p_book_prev.values if side == "yes" else 1 - A.p_book_prev.values
        win = A.yes_won.values.astype(int) if side == "yes" else 1 - A.yes_won.values.astype(int)
        d = pd.DataFrame({"ticker": A.ticker.values, "sport": A.sport.values, "kind": A.kind.values, "game": A.game.values, "date": A.date.values,
                          "snap_ts": A.snap_ts.values, "side": side, "ask": ask, "p_book_side": pb, "win": win,
                          "minutes_to_tip": A.minutes_to_tip.values, "book_move_side": pb - pprev,
                          "k_vel_side": A.k_vel1.values if side == "yes" else -A.k_vel1.values})
        rows.append(d)
    S = pd.concat(rows, ignore_index=True)
    S = S[(S.ask >= 0.10) & (S.ask <= 0.90)]
    S["edge"] = S.p_book_side - S.ask - fee(S.ask, TAKER_K)
    S["gap"] = S.p_book_side - S.ask
    S["cost"] = S.ask + fee(S.ask, TAKER_K)
    S["pnl"] = S.win - S.cost
    return S

def stage_b(O):
    res = {}
    def block(d, label):
        out = {"label": label, "orders": int(len(d))}
        if not len(d): return out
        for fd in ["fill_touch", "fill_through"]:
            f = d[d[fd] == 1]; u = d[d[fd] == 0]
            r = {"fill_rate": float(d[fd].mean()), "n_filled": int(len(f)), "n_unfilled": int(len(u)),
                 "win_rate_filled": float(f.win.mean()) if len(f) else None,
                 "win_rate_unfilled": float(u.win.mean()) if len(u) else None,
                 "mean_limit": float(d.limit.mean()), "mean_limit_filled": float(f.limit.mean()) if len(f) else None}
            if len(f):
                r["adverse_selection_limit_minus_winrate_filled"] = float(f.limit.mean() - f.win.mean())
                r["ev_filled_maker_fee"] = float((f.win - f.limit - fee(f.limit, MAKER_K)).mean())
                r["ev_filled_taker_fee"] = float((f.win - f.limit - fee(f.limit, TAKER_K)).mean())
                r["ev_filled_zero_fee"] = float((f.win - f.limit).mean())
                tk = f.taker_ask.values
                r["taker_ev_same_decisions_taker_fee"] = float((f.win.values - tk - fee(tk, TAKER_K)).mean())
            if len(u):
                r["ev_unfilled_if_filled_at_limit_maker_fee"] = float((u.win - u.limit - fee(u.limit, MAKER_K)).mean())
            if len(f) and len(u):
                r["win_rate_filled_minus_unfilled"] = r["win_rate_filled"] - r["win_rate_unfilled"]
            out[fd] = r
        return out
    M = O[O.sport.isin(MAIN)]
    res["ALL_incl_ncaab"] = block(O, "ALL")
    for pl in PLACEMENTS:
        res[f"MAIN|{pl}"] = block(M[M.placement == pl], f"MAIN|{pl}")
        for side in ["yes", "no"]:
            res[f"MAIN|{pl}|{side}"] = block(M[(M.placement == pl) & (M.side == side)], f"MAIN|{pl}|{side}")
        for pb in ["10-20", "20-40", "40-60", "60-80", "80-90"]:
            res[f"MAIN|{pl}|{pb}"] = block(M[(M.placement == pl) & (M.price_bucket == pb)], f"MAIN|{pl}|{pb}")
    for k in ["moneyline", "spread", "total", "prop"]:
        res[f"MAIN|kind={k}"] = block(M[M.kind == k], f"MAIN|kind={k}")
    for sp in ["NBA", "NHL", "NFL", "NCAAF"]:
        res[f"sport={sp}"] = block(M[M.sport == sp], f"sport={sp}")
    res["NCAAB_shadow"] = block(O[~O.sport.isin(MAIN)], "NCAAB_shadow")
    # book-gap split for adverse selection filtering
    for pl in PLACEMENTS:
        d = M[(M.placement == pl) & M.book_gap_side.notna()]
        res[f"MAIN|{pl}|book_gap_ge_0.02"] = block(d[d.book_gap_side >= 0.02], f"MAIN|{pl}|book_gap_ge_0.02")
        res[f"MAIN|{pl}|book_gap_lt_-0.02"] = block(d[d.book_gap_side < -0.02], f"MAIN|{pl}|book_gap_lt_-0.02")
    return res
