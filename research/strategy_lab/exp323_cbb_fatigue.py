#!/usr/bin/env python3
"""Exp 323: NCAAB Post-OT & Back-to-Back (1-Day Rest) Fatigue.
Spec: research/strategy_lab/exp323_spec.md (SHA-256: 3f653ea5a030251ae60c340afe8440ee3ffed6991405380531621652f71380cc).
PAPER ONLY, read-only.
"""
import os, sys, json, math, re, collections, warnings
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SL = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SL)
sys.path.insert(0, os.path.join(SL, "..", "bugs"))

SEED = 20261223
N_BOOT = 4000
SPEC_SHA = "3f653ea5a030251ae60c340afe8440ee3ffed6991405380531621652f71380cc"


def american_profit(odds, outcome):
    """outcome: 1 win, -1 loss, 0 push. Returns profit per $1 risked."""
    if outcome == 0:
        return 0.0
    if outcome < 0:
        return -1.0
    if odds is None or (isinstance(odds, float) and math.isnan(odds)) or odds == 0:
        odds = -110.0
    odds = float(odds)
    if odds < 0:
        return 100.0 / abs(odds)
    return odds / 100.0


def kalshi_taker_fee(p):
    return math.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def cluster_boot(values, clusters, seed=SEED, n_boot=N_BOOT, direction=0):
    """Cluster bootstrap by game_day. direction: +1 (H1 > 0), -1 (H1 < 0), 0 (two-sided)."""
    values = np.asarray(values, dtype=float)
    clusters = np.asarray(clusters)
    n = len(values)
    if n == 0:
        return dict(n=0, n_clusters=0, mean=None, ci95=[None, None], p_two=1.0, p_dir=1.0)
    uniq, inv = np.unique(clusters, return_inverse=True)
    G = len(uniq)
    # Pre-aggregate sum and count per cluster for O(G * B) speed!
    c_sum = np.bincount(inv, weights=values, minlength=G)
    c_cnt = np.bincount(inv, minlength=G)
    pt = float(c_sum.sum() / c_cnt.sum())
    if G < 2:
        return dict(n=int(n), n_clusters=int(G), mean=round(pt, 6), ci95=[None, None], p_two=1.0, p_dir=1.0)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(n_boot, G))
    b_means = c_sum[idx].sum(axis=1) / c_cnt[idx].sum(axis=1)
    lo, hi = np.percentile(b_means, [2.5, 97.5])
    p_le0 = float(np.mean(b_means <= 0.0))
    p_ge0 = float(np.mean(b_means >= 0.0))
    p_two = min(1.0, 2.0 * min(p_le0, p_ge0))
    if p_two == 0.0:
        p_two = 1.0 / (n_boot + 1)
    p_dir = p_le0 if direction > 0 else (p_ge0 if direction < 0 else p_two)
    if p_dir == 0.0:
        p_dir = 1.0 / (n_boot + 1)
    return dict(
        n=int(n),
        n_clusters=int(G),
        mean=round(pt, 6),
        ci95=[round(float(lo), 6), round(float(hi), 6)],
        p_two=round(float(p_two), 6),
        p_dir=round(float(p_dir), 6),
    )


def bh_and_holm(pvals):
    m = len(pvals)
    order = np.argsort(pvals)
    bh = np.ones(m)
    prev = 1.0
    for rank_idx in range(m - 1, -1, -1):
        i = order[rank_idx]
        q = min(prev, pvals[i] * m / (rank_idx + 1))
        bh[i] = q
        prev = q
    holm = np.ones(m)
    prev_h = 0.0
    for rank_idx in range(m):
        i = order[rank_idx]
        h = min(1.0, max(prev_h, pvals[i] * (m - rank_idx)))
        holm[i] = h
        prev_h = h
    return [round(float(x), 6) for x in bh], [round(float(x), 6) for x in holm]


def build_games():
    g = pd.read_parquet(os.path.join(ROOT, "data/cbb/games.parquet"))
    # Filter to completed games with valid scores and periods >= 2
    g = g[g["final"] == True].copy()
    g = g[g["home_score"].notna() & g["away_score"].notna()].copy()
    g = g[g["periods"] >= 2].copy()
    g["start_dt"] = pd.to_datetime(g["start_utc"], utc=True)
    g["gday"] = g["game_day"].astype(str)
    g = g.sort_values(["season", "start_dt", "game_id"]).reset_index(drop=True)

    # Strictly chronological per-team schedule features within season
    last_seen = {}  # (season, team_id) -> dict
    cols = [
        "h_rest", "a_rest", "h_prev_ot", "a_prev_ot",
        "h_prev_won", "a_prev_won", "h_prev_margin", "a_prev_margin",
        "h_prev_close_reg", "a_prev_close_reg",
    ]
    feats = {c: [] for c in cols}

    for row in g.itertuples(index=False):
        s = int(row.season)
        gd = pd.Timestamp(row.gday)
        hk = (s, int(row.home_id))
        ak = (s, int(row.away_id))
        hp = last_seen.get(hk)
        ap = last_seen.get(ak)

        for pref, prev in (("h", hp), ("a", ap)):
            if prev is None:
                feats[f"{pref}_rest"].append(np.nan)
                feats[f"{pref}_prev_ot"].append(False)
                feats[f"{pref}_prev_won"].append(False)
                feats[f"{pref}_prev_margin"].append(np.nan)
                feats[f"{pref}_prev_close_reg"].append(False)
            else:
                rd = int((gd - prev["gd"]).days)
                feats[f"{pref}_rest"].append(rd)
                feats[f"{pref}_prev_ot"].append(prev["periods"] > 2)
                feats[f"{pref}_prev_won"].append(prev["margin"] > 0)
                feats[f"{pref}_prev_margin"].append(prev["margin"])
                feats[f"{pref}_prev_close_reg"].append((prev["periods"] == 2) and (abs(prev["margin"]) <= 3))

        # Update AFTER recording pre-game features (zero leakage)
        hm = float(row.home_score - row.away_score)
        per = int(row.periods)
        last_seen[hk] = dict(gd=gd, periods=per, margin=hm)
        last_seen[ak] = dict(gd=gd, periods=per, margin=-hm)

    for c, v in feats.items():
        g[c] = v

    # Arm flags
    g["h_ot_s"] = g["h_prev_ot"] & (g["h_rest"] <= 3)
    g["a_ot_s"] = g["a_prev_ot"] & (g["a_rest"] <= 3)
    g["h_b2b"] = g["h_rest"] == 1
    g["a_b2b"] = g["a_rest"] == 1
    g["h_cr"] = g["h_prev_close_reg"] & (g["h_rest"] <= 3)
    g["a_cr"] = g["a_prev_close_reg"] & (g["a_rest"] <= 3)

    # Merge closing lines
    cl = pd.read_parquet(os.path.join(ROOT, "data/cbb/closing_lines.parquet"))
    cl = cl.sort_values(["game_id", "priority"]).drop_duplicates("game_id", keep="first")
    m = g.merge(
        cl[["game_id", "book", "home_spread", "away_spread", "home_spread_odds", "away_spread_odds", "total", "over_odds", "under_odds"]],
        on="game_id",
        how="inner",
    )
    m["home_margin"] = m["home_score"] - m["away_score"]
    m["actual_total"] = m["home_score"] + m["away_score"]
    m["home_ats_resid"] = m["home_margin"] + m["home_spread"]
    m["away_ats_resid"] = -m["home_margin"] + m["away_spread"]
    m["total_resid"] = m["actual_total"] - m["total"]
    # Half splits
    m["home_h2"] = m["home_score"] - m["home_h1"]
    m["away_h2"] = m["away_score"] - m["away_h1"]
    m["home_h1_margin"] = m["home_h1"] - m["away_h1"]
    m["home_h2_margin"] = m["home_h2"] - m["away_h2"]
    return g, m


def extract_opp_arrays(df, h_fat_mask, a_fat_mask):
    """For unilateral fatigue: when home is fatigued -> back away; when away is fatigued -> back home."""
    sub_h = df[h_fat_mask & (~a_fat_mask)].copy()
    sub_a = df[a_fat_mask & (~h_fat_mask)].copy()

    sub_h["opp_ats_resid"] = sub_h["away_ats_resid"]
    sub_h["opp_odds"] = sub_h["away_spread_odds"]
    sub_h["opp_spread"] = sub_h["away_spread"]
    sub_h["opp_margin"] = -sub_h["home_margin"]
    sub_h["opp_h1_m"] = -sub_h["home_h1_margin"]
    sub_h["opp_h2_m"] = -sub_h["home_h2_margin"]
    sub_h["fat_won"] = sub_h["h_prev_won"]
    sub_h["fat_side"] = "home"

    sub_a["opp_ats_resid"] = sub_a["home_ats_resid"]
    sub_a["opp_odds"] = sub_a["home_spread_odds"]
    sub_a["opp_spread"] = sub_a["home_spread"]
    sub_a["opp_margin"] = sub_a["home_margin"]
    sub_a["opp_h1_m"] = sub_a["home_h1_margin"]
    sub_a["opp_h2_m"] = sub_a["home_h2_margin"]
    sub_a["fat_won"] = sub_a["a_prev_won"]
    sub_a["fat_side"] = "away"

    out = pd.concat([sub_h, sub_a], ignore_index=True)
    out = out[out["opp_ats_resid"].notna()].copy()
    # Exact main-line ATS profit
    outcomes = np.where(out["opp_ats_resid"] > 0, 1, np.where(out["opp_ats_resid"] < 0, -1, 0))
    out["opp_ats_roi"] = [american_profit(o, y) for o, y in zip(out["opp_odds"], outcomes)]
    out["opp_odds_missing"] = out["opp_odds"].isna()
    return out


def extract_kalshi_cbb(games_df):
    """Read real pre-tip KXNCAAMBSPREAD and KXNCAAMBTOTAL quotes from exp265 REC, join by game_id."""
    try:
        import exp265_cbb_ml_resid as E65
        import datetime as _dt
    except Exception as e:
        return dict(error=str(e), spread_legs=[], total_legs=[])

    tip, gid = E65.tipmap()
    gmap = {}
    for row in games_df.itertuples(index=False):
        gmap[int(row.game_id)] = row

    runs = collections.defaultdict(lambda: {"SPREAD": collections.defaultdict(dict), "TOTAL": collections.defaultdict(dict)})
    lead = {}
    rec_path = E65.REC
    if not os.path.exists(rec_path):
        return dict(error=f"REC missing: {rec_path}", spread_legs=[], total_legs=[])

    with open(rec_path) as f:
        for line in f:
            if "KXNCAAMBSPREAD" not in line and "KXNCAAMBTOTAL" not in line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            se = r.get("series")
            if se not in ("KXNCAAMBSPREAD", "KXNCAAMBTOTAL") or r.get("floor_strike") is None:
                continue
            code = r["event_ticker"].split("-")[1]
            if code not in tip or code not in gid:
                continue
            obs_ts = _dt.datetime.fromisoformat(r["observed_at"].replace("Z", "+00:00")).timestamp(); ld = (tip[code] - obs_ts) / 3600.0
            if not (0 < ld <= 3.0):
                continue
            yb, ya = r.get("yb"), r.get("ya")
            if yb is None or ya is None or not (0 < yb < ya < 1):
                continue
            k = se[len("KXNCAAMB"):]
            runs[code][k][r["run_id"]][r["ticker"]] = (float(yb), float(ya), float(r["floor_strike"]))
            lead[(code, k, r["run_id"])] = ld

    spread_legs = []
    total_legs = []
    matched_events = 0
    unmatched_team_tickers = 0

    for code, rr in runs.items():
        g_id = int(gid[code])
        if g_id not in gmap:
            continue
        row = gmap[g_id]
        matched_events += 1
        h_abbr = re.sub(r"[^A-Z0-9]", "", str(row.home_abbr).upper())
        a_abbr = re.sub(r"[^A-Z0-9]", "", str(row.away_abbr).upper())

        # Determine unilateral fatigue (B2B_UNILAT or OT_UNILAT)
        h_fat = bool((row.h_b2b and (not row.a_b2b) and (not math.isnan(row.a_rest)) and row.a_rest >= 2) or (row.h_ot_s and not row.a_ot_s))
        a_fat = bool((row.a_b2b and (not row.h_b2b) and (not math.isnan(row.h_rest)) and row.h_rest >= 2) or (row.a_ot_s and not row.h_ot_s))
        unilat = (h_fat != a_fat)
        both_b2b = bool(row.h_b2b and row.a_b2b)
        any_ot_s = bool(row.h_ot_s or row.a_ot_s)

        # Latest pre-tip run
        if rr["SPREAD"] and unilat:
            ok = [(lead[(code, "SPREAD", rid)], rid) for rid, q in rr["SPREAD"].items() if len(q) >= 1]
            if ok:
                _, rid = min(ok)
                for tk, (yb, ya, strike) in rr["SPREAD"][rid].items():
                    # Ticker suffix like '...-DUKE5' -> team token before digits
                    suf = tk.split("-")[-1]
                    m_tok = re.match(r"([A-Z]+)", suf)
                    if not m_tok:
                        unmatched_team_tickers += 1
                        continue
                    tok = m_tok.group(1)
                    if tok == h_abbr or (len(tok) >= 3 and h_abbr.startswith(tok)):
                        tk_side = "home"
                        team_margin = float(row.home_score - row.away_score)
                    elif tok == a_abbr or (len(tok) >= 3 and a_abbr.startswith(tok)):
                        tk_side = "away"
                        team_margin = float(row.away_score - row.home_score)
                    else:
                        unmatched_team_tickers += 1
                        continue

                    yes_hit = 1 if team_margin > strike else 0
                    no_hit = 1 - yes_hit
                    no_ask = round(1.0 - yb, 4)

                    # If ticker is on the RESTED opponent -> C16 YES leg
                    rested_side = "away" if h_fat else "home"
                    fat_side = "home" if h_fat else "away"
                    if tk_side == rested_side:
                        fee = kalshi_taker_fee(ya)
                        roi = (1.0 - ya - fee) / (ya + fee) if yes_hit else -1.0
                        spread_legs.append(dict(
                            cell="C16_YES_RESTED", game_id=g_id, gday=row.gday, ticker=tk,
                            ask=ya, fee=fee, hit=yes_hit, roi=roi, e_pp=(yes_hit - ya - fee) * 100.0,
                        ))
                    elif tk_side == fat_side:
                        fee = kalshi_taker_fee(no_ask)
                        roi = (1.0 - no_ask - fee) / (no_ask + fee) if no_hit else -1.0
                        spread_legs.append(dict(
                            cell="C17_NO_FATIGUED", game_id=g_id, gday=row.gday, ticker=tk,
                            ask=no_ask, fee=fee, hit=no_hit, roi=roi, e_pp=(no_hit - no_ask - fee) * 100.0,
                        ))

        if rr["TOTAL"] and (both_b2b or any_ot_s):
            ok = [(lead[(code, "TOTAL", rid)], rid) for rid, q in rr["TOTAL"].items() if len(q) >= 1]
            if ok:
                _, rid = min(ok)
                act_tot = float(row.home_score + row.away_score)
                for tk, (yb, ya, strike) in rr["TOTAL"][rid].items():
                    no_ask = round(1.0 - yb, 4)
                    no_hit = 1 if act_tot <= strike else 0  # Kalshi total YES is > floor_strike (e.g. >145.5)
                    fee = kalshi_taker_fee(no_ask)
                    roi = (1.0 - no_ask - fee) / (no_ask + fee) if no_hit else -1.0
                    total_legs.append(dict(
                        cell="C18_TOTAL_NO_UNDER", game_id=g_id, gday=row.gday, ticker=tk,
                        ask=no_ask, fee=fee, hit=no_hit, roi=roi, e_pp=(no_hit - no_ask - fee) * 100.0,
                        arm="BOTH_B2B" if both_b2b else "OT_SHORT",
                    ))

    return dict(
        matched_events=matched_events,
        unmatched_team_tickers=unmatched_team_tickers,
        spread_legs=spread_legs,
        total_legs=total_legs,
    )


def main():
    g_all, m = build_games()
    print(f"Games completed: {len(g_all)} (seasons {sorted(g_all['season'].unique().tolist())})")
    print(f"Merged with closing_lines: {len(m)} (seasons {sorted(m['season'].unique().tolist())})")

    # Build arm DataFrames
    ot_df = extract_opp_arrays(m, m["h_ot_s"], m["a_ot_s"])
    ot_won_df = ot_df[ot_df["fat_won"] == True].copy()
    b2b_df = extract_opp_arrays(
        m,
        m["h_b2b"] & (m["a_rest"] >= 2),
        m["a_b2b"] & (m["h_rest"] >= 2),
    )
    both_b2b_df = m[m["h_b2b"] & m["a_b2b"] & m["total_resid"].notna()].copy()
    both_b2b_u_out = np.where(both_b2b_df["total_resid"] < 0, 1, np.where(both_b2b_df["total_resid"] > 0, -1, 0))
    both_b2b_df["under_roi"] = [american_profit(o, y) for o, y in zip(both_b2b_df["under_odds"], both_b2b_u_out)]

    any_ot_tot_df = m[(m["h_ot_s"] | m["a_ot_s"]) & m["total_resid"].notna()].copy()
    any_ot_u_out = np.where(any_ot_tot_df["total_resid"] < 0, 1, np.where(any_ot_tot_df["total_resid"] > 0, -1, 0))
    any_ot_tot_df["under_roi"] = [american_profit(o, y) for o, y in zip(any_ot_tot_df["under_odds"], any_ot_u_out)]

    cr_df = extract_opp_arrays(
        m,
        m["h_cr"] & (~m["h_ot_s"]) & (~m["a_ot_s"]),
        m["a_cr"] & (~m["h_ot_s"]) & (~m["a_ot_s"]),
    )

    # C11: H2 minus H1 differential for B2B_UNILAT vs non-B2B baseline
    b2b_h = b2b_df[b2b_df["opp_h1_m"].notna() & b2b_df["opp_h2_m"].notna()].copy()
    # Subtract expected margin split? Notice for a game with closing spread opp_spread,
    # opp_h2_m - opp_h1_m has mean ~ 0 in non-B2B games (since both halves are 20 min)!
    # Let's check exact non-B2B baseline mean of (h2_margin - h1_margin) for symmetry.
    non_b2b = m[(~m["h_b2b"]) & (~m["a_b2b"]) & m["home_h1_margin"].notna() & m["home_h2_margin"].notna()]
    base_h2_minus_h1 = float((non_b2b["home_h2_margin"] - non_b2b["home_h1_margin"]).mean())
    b2b_h["h2_minus_h1_adj"] = (b2b_h["opp_h2_m"] - b2b_h["opp_h1_m"]) - np.where(
        b2b_h["fat_side"] == "away", base_h2_minus_h1, -base_h2_minus_h1
    )

    # C12 & C13: Walk-Forward OOS (2025-2027) Synthetic Alt-Line at expanding-window p_base = 0.85
    # Normal z_0.85 = 1.0364333894937898
    Z85 = 1.0364333894937898
    wf_b2b_rows = []
    wf_tot_rows = []
    wf_sigmas = {}
    for test_s in [2025, 2026, 2027]:
        tr = m[m["season"] < test_s]
        sig_sp = float(tr["home_ats_resid"].dropna().std(ddof=1))
        sig_tot = float(tr["total_resid"].dropna().std(ddof=1))
        wf_sigmas[test_s] = dict(sigma_spread=round(sig_sp, 4), sigma_total=round(sig_tot, 4))

        sub_b = b2b_df[b2b_df["season"] == test_s]
        for r in sub_b.itertuples(index=False):
            # Opponent cushion line: opp_margin + opp_spread > -Z85 * sig_sp (hits 85% under N(0, sig_sp^2))
            hit = 1.0 if r.opp_ats_resid > (-Z85 * sig_sp) else 0.0
            wf_b2b_rows.append((r.gday, (hit - 0.85) * 100.0))

        sub_t = both_b2b_df[both_b2b_df["season"] == test_s]
        for r in sub_t.itertuples(index=False):
            # Alt-UNDER line: actual_total < close_total + Z85 * sig_tot (hits 85% under N(0, sig_tot^2))
            hit = 1.0 if r.total_resid < (Z85 * sig_tot) else 0.0
            wf_tot_rows.append((r.gday, (hit - 0.85) * 100.0))

    # Real Kalshi CBB extraction
    k_res = extract_kalshi_cbb(g_all)
    c16_legs = [x for x in k_res.get("spread_legs", []) if x["cell"] == "C16_YES_RESTED"]
    c17_legs = [x for x in k_res.get("spread_legs", []) if x["cell"] == "C17_NO_FATIGUED"]
    c18_legs = k_res.get("total_legs", [])

    # Formal 18 cells
    cells = [
        ("C01", "OT_UNILAT opp ATS resid (pts)", ot_df["opp_ats_resid"].values, ot_df["gday"].values, +1),
        ("C02", "OT_UNILAT opp ATS ROI (exact vig)", ot_df["opp_ats_roi"].values, ot_df["gday"].values, +1),
        ("C03", "OT_UNILAT_WON opp ATS resid (pts)", ot_won_df["opp_ats_resid"].values, ot_won_df["gday"].values, +1),
        ("C04", "B2B_UNILAT opp ATS resid (pts)", b2b_df["opp_ats_resid"].values, b2b_df["gday"].values, +1),
        ("C05", "B2B_UNILAT opp ATS ROI (exact vig)", b2b_df["opp_ats_roi"].values, b2b_df["gday"].values, +1),
        ("C06", "BOTH_B2B total resid (pts, H1<0)", both_b2b_df["total_resid"].values, both_b2b_df["gday"].values, -1),
        ("C07", "BOTH_B2B UNDER ROI (exact vig)", both_b2b_df["under_roi"].values, both_b2b_df["gday"].values, +1),
        ("C08", "ANY_OT_SHORT total resid (pts, H1<0)", any_ot_tot_df["total_resid"].values, any_ot_tot_df["gday"].values, -1),
        ("C09", "ANY_OT_SHORT UNDER ROI (exact vig)", any_ot_tot_df["under_roi"].values, any_ot_tot_df["gday"].values, +1),
        ("C10", "CLOSE_REG_CTRL falsification ATS resid (pts)", cr_df["opp_ats_resid"].values, cr_df["gday"].values, 0),
        ("C11", "B2B_UNILAT H2-minus-H1 opp margin (pts)", b2b_h["h2_minus_h1_adj"].values, b2b_h["gday"].values, +1),
        ("C12", "B2B_UNILAT WF-OOS 2025-27 synth alt-85 (pp)", [x[1] for x in wf_b2b_rows], [x[0] for x in wf_b2b_rows], +1),
        ("C13", "BOTH_B2B WF-OOS 2025-27 synth alt-UNDER-85 (pp)", [x[1] for x in wf_tot_rows], [x[0] for x in wf_tot_rows], +1),
        ("C14", "Held-out 2027 B2B_UNILAT opp ATS resid (pts)", b2b_df[b2b_df["season"] == 2027]["opp_ats_resid"].values, b2b_df[b2b_df["season"] == 2027]["gday"].values, +1),
        ("C15", "Held-out 2027 BOTH_B2B total resid (pts, H1<0)", both_b2b_df[both_b2b_df["season"] == 2027]["total_resid"].values, both_b2b_df[both_b2b_df["season"] == 2027]["gday"].values, -1),
        ("C16", "Kalshi KXNCAAMBSPREAD YES rested taker ROI", [x["roi"] for x in c16_legs], [x["gday"] for x in c16_legs], +1),
        ("C17", "Kalshi KXNCAAMBSPREAD NO fatigued taker ROI", [x["roi"] for x in c17_legs], [x["gday"] for x in c17_legs], +1),
        ("C18", "Kalshi KXNCAAMBTOTAL NO UNDER taker ROI", [x["roi"] for x in c18_legs], [x["gday"] for x in c18_legs], +1),
    ]

    results = []
    for i, (cid, desc, vals, clus, d) in enumerate(cells):
        st = cluster_boot(vals, clus, seed=SEED + i * 17, n_boot=N_BOOT, direction=d)
        st["id"] = cid
        st["desc"] = desc
        results.append(st)

    pvals = [r["p_two"] for r in results]
    bh_q, holm_p = bh_and_holm(pvals)
    for r, q, h in zip(results, bh_q, holm_p):
        r["bh_q"] = q
        r["holm_p"] = h

    # Per-season descriptive breakdown for primary arms
    by_season = {}
    for s in [2024, 2025, 2026, 2027]:
        by_season[s] = {
            "OT_UNILAT_ats": cluster_boot(ot_df[ot_df["season"] == s]["opp_ats_resid"].values, ot_df[ot_df["season"] == s]["gday"].values, seed=SEED + s, n_boot=1000),
            "B2B_UNILAT_ats": cluster_boot(b2b_df[b2b_df["season"] == s]["opp_ats_resid"].values, b2b_df[b2b_df["season"] == s]["gday"].values, seed=SEED + s + 1, n_boot=1000),
            "BOTH_B2B_tot": cluster_boot(both_b2b_df[both_b2b_df["season"] == s]["total_resid"].values, both_b2b_df[both_b2b_df["season"] == s]["gday"].values, seed=SEED + s + 2, n_boot=1000),
            "ANY_OT_tot": cluster_boot(any_ot_tot_df[any_ot_tot_df["season"] == s]["total_resid"].values, any_ot_tot_df[any_ot_tot_df["season"] == s]["gday"].values, seed=SEED + s + 3, n_boot=1000),
        }

    # Locked 16-spec V-308a sensitivity curve for BOTH_B2B total & B2B_UNILAT / OT_UNILAT ATS
    spec_curve = {"BOTH_B2B_total": [], "B2B_UNILAT_ats": [], "OT_UNILAT_ats": []}
    # Vary neutral, spread magnitude, total magnitude, season subsets
    for lbl, sub in [
        ("all", both_b2b_df),
        ("neutral_only", both_b2b_df[both_b2b_df["neutral"] == True]),
        ("non_neutral", both_b2b_df[both_b2b_df["neutral"] == False]),
        ("tot_ge_145", both_b2b_df[both_b2b_df["total"] >= 145]),
        ("tot_lt_145", both_b2b_df[both_b2b_df["total"] < 145]),
        ("spr_le_6", both_b2b_df[both_b2b_df["home_spread"].abs() <= 6]),
        ("spr_gt_6", both_b2b_df[both_b2b_df["home_spread"].abs() > 6]),
        ("s2024", both_b2b_df[both_b2b_df["season"] == 2024]),
        ("s2025", both_b2b_df[both_b2b_df["season"] == 2025]),
        ("s2026", both_b2b_df[both_b2b_df["season"] == 2026]),
        ("s2027", both_b2b_df[both_b2b_df["season"] == 2027]),
        ("nov_dec_mte", both_b2b_df[both_b2b_df["gday"].str.slice(5, 7).isin(["11", "12"])]),
        ("mar_conf_tourn", both_b2b_df[both_b2b_df["gday"].str.slice(5, 7) == "03"]),
        ("same_conf", both_b2b_df[both_b2b_df["home_conference"] == both_b2b_df["away_conference"]]),
        ("non_conf", both_b2b_df[both_b2b_df["home_conference"] != both_b2b_df["away_conference"]]),
        ("espn_bet_only", both_b2b_df[both_b2b_df["book"] == "ESPN BET"]),
    ]:
        st = cluster_boot(sub["total_resid"].values, sub["gday"].values, seed=SEED + 99, n_boot=1500, direction=-1)
        spec_curve["BOTH_B2B_total"].append(dict(spec=lbl, n=st["n"], mean=st["mean"], ci95=st["ci95"], clears0=(st["ci95"][1] is not None and st["ci95"][1] < 0)))

    for lbl, sub in [
        ("all", b2b_df),
        ("neutral_only", b2b_df[b2b_df["neutral"] == True]),
        ("non_neutral", b2b_df[b2b_df["neutral"] == False]),
        ("rest_opp_ge3", b2b_df[((b2b_df["fat_side"] == "home") & (b2b_df["a_rest"] >= 3)) | ((b2b_df["fat_side"] == "away") & (b2b_df["h_rest"] >= 3))]),
        ("fat_away", b2b_df[b2b_df["fat_side"] == "away"]),
        ("fat_home", b2b_df[b2b_df["fat_side"] == "home"]),
        ("s2024", b2b_df[b2b_df["season"] == 2024]),
        ("s2025", b2b_df[b2b_df["season"] == 2025]),
        ("s2026", b2b_df[b2b_df["season"] == 2026]),
        ("s2027", b2b_df[b2b_df["season"] == 2027]),
    ]:
        st = cluster_boot(sub["opp_ats_resid"].values, sub["gday"].values, seed=SEED + 101, n_boot=1500, direction=+1)
        spec_curve["B2B_UNILAT_ats"].append(dict(spec=lbl, n=st["n"], mean=st["mean"], ci95=st["ci95"], clears0=(st["ci95"][0] is not None and st["ci95"][0] > 0)))

    odds_missing = dict(
        OT_UNILAT=int(ot_df["opp_odds_missing"].sum()),
        B2B_UNILAT=int(b2b_df["opp_odds_missing"].sum()),
        BOTH_B2B_under=int(both_b2b_df["under_odds"].isna().sum()),
        ANY_OT_under=int(any_ot_tot_df["under_odds"].isna().sum()),
    )

    out = dict(
        spec_sha256=SPEC_SHA,
        n_games_completed=int(len(g_all)),
        n_games_with_close=int(len(m)),
        odds_missing_fallback_110=odds_missing,
        wf_sigmas=wf_sigmas,
        base_h2_minus_h1=round(base_h2_minus_h1, 4),
        kalshi_diag=dict(
            matched_events=k_res.get("matched_events", 0),
            unmatched_team_tickers=k_res.get("unmatched_team_tickers", 0),
            c16_n=len(c16_legs),
            c17_n=len(c17_legs),
            c18_n=len(c18_legs),
            c16_mean_e_pp=round(float(np.mean([x["e_pp"] for x in c16_legs])), 3) if c16_legs else None,
            c17_mean_e_pp=round(float(np.mean([x["e_pp"] for x in c17_legs])), 3) if c17_legs else None,
            c18_mean_e_pp=round(float(np.mean([x["e_pp"] for x in c18_legs])), 3) if c18_legs else None,
        ),
        formal_cells=results,
        by_season=by_season,
        spec_curve=spec_curve,
    )

    out_path = os.path.join(SL, "exp323_results.json")
    with open(out_path, "w") as f:
        json.dump(out, f, indent=2)

    print("\n=== EXP 323 FORMAL 18-CELL RESULTS ===")
    for r in results:
        print(f"{r['id']} | n={r['n']:4d} (d={r['n_clusters']:3d}) | mean={str(r['mean']):>9s} | CI95={str(r['ci95']):>22s} | p={r['p_two']:.4f} | BH_q={r['bh_q']:.4f} | Holm={r['holm_p']:.4f} | {r['desc']}")
    print("\n=== BY SEASON (mean [CI95]) ===")
    for s, d in by_season.items():
        print(f"Season {s}: OT_ATS={d['OT_UNILAT_ats']['mean']} (n={d['OT_UNILAT_ats']['n']}) | B2B_ATS={d['B2B_UNILAT_ats']['mean']} (n={d['B2B_UNILAT_ats']['n']}) | BOTH_B2B_TOT={d['BOTH_B2B_tot']['mean']} (n={d['BOTH_B2B_tot']['n']}) | ANY_OT_TOT={d['ANY_OT_tot']['mean']} (n={d['ANY_OT_tot']['n']})")
    print("\n=== KALSHI DIAG ===")
    print(json.dumps(out["kalshi_diag"], indent=2))
    print("\n=== SPEC CURVE BOTH_B2B_total ===")
    for sc in spec_curve["BOTH_B2B_total"]:
        print(f"  {sc['spec']:16s}: n={sc['n']:4d} mean={str(sc['mean']):>8s} CI95={sc['ci95']} clears0={sc['clears0']}")
    print("\n=== SPEC CURVE B2B_UNILAT_ats ===")
    for sc in spec_curve["B2B_UNILAT_ats"]:
        print(f"  {sc['spec']:16s}: n={sc['n']:4d} mean={str(sc['mean']):>8s} CI95={sc['ci95']} clears0={sc['clears0']}")


if __name__ == "__main__":
    main()
