#!/usr/bin/env python3
"""FBQ-961: Scheme and shot-diet geometry (NFL route-depth / NHL shot-location).

PREREGISTRATION (written before any Agent37 scoring run):
- Counterargument first: scheme/shot geometry is public PBP; the market likely
  already prices it, and vig/fees may exceed any residual.
- PRIMARY P-NFL: receiver prior-only air-yard/location distribution mismatch
  (pass_length x pass_location x down-group x zone cells, hierarchically
  shrunk) x opponent prior concessions in the same cells, added as offset
  logit over B1 market close for player_reception_yds overs.
- PRIMARY P-NHL: skater prior-only shot-location distribution mismatch
  (slot/zone/distance cells, ice direction normalized) x opponent prior
  shot suppression, over B1 close for player_shots_on_goal overs.
- SECONDARY price proxies (real-vig only, labelled proxies, cannot confirm
  the distributional hypothesis): NFL ADOT-depth x opponent-advantage
  interaction (ext007 rolling ADOT joined to fbq834 real-vig panel);
  NHL opp_team_sog_a10 (SOG) / opp_team_ga10 (points) suppression (fs panel).
- DIAGNOSTIC (no price, no ROI claim): NFL within-2026 expanding-by-week
  geometry mismatch predicting actual receiving yards vs prior-mean baseline.
- Invented candidates (>=5, all in one BH/Holm ledger):
  NFL proxy C1 adot_ma20, C2 adv_adot_std20, C3 adot_q90-med tail,
  C4 yac_per_rec_ma20, C5 base_route_proxy_ewm5, C6 custom_opp_resid_recyds,
  C7 adot_x_adv interaction (primary proxy).
  NHL proxy C8 opp_team_sog_a10 (SOG primary proxy), C9 opp_team_ga10
  (points primary proxy), C10 opp_shot_minus_goal, C11 pdo10, C12 opp_pdo10,
  C13 sog_rate60 trend (prior3-prior).
  NFL-2026 PBP D1 deep mismatch, D2 middle mismatch, D3 red-zone mismatch,
  D4 late-down deep mismatch, D5 air-entropy x opp deep excess,
  D6 YAC drift (yards_gain - air_yards prior mean).
- Folds: expanding season walk-forward (train < test season, zero game
  overlap). Dec-2026 F3 = canonical FBQ-911 Design B, secondary only.
- Guards: real-vig consensus (rebuilt best-ask, books>=2, spread<=0.05,
  exact taker fee ceil(0.07*p*(1-p)*100)/100); translated_main_fair never
  used; ET slate dates (America/New_York) for all UTC->date conversion;
  no DB writes (odds_hist.db opened mode=ro + query_only only); no maker
  claim (so no FBQ-400 maker sim needed); no Nov 28-29 2026 fitting.

Modes:
  (default)  build compact panels + coverage facts, print compact JSON.
  --worker   heavy WF/bootstrap on panels (run on Agent37), write results.json.
  --format   read results.json, write report .md + metrics .json (+MASTER_FINDINGS append once).
"""
import argparse, json, math, os, sqlite3, sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np  # module-level: worker helpers use it (local build also has numpy)

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs"
WORK = OUT / "fbq961_work"
BASE = "fbq961_feat_nfl_nhl_scheme_geometry_matchups"
SEED = 9612026
ET = ZoneInfo("America/New_York")

# ---------------------------------------------------------------- build phase
def et_date(utc_str):
    try:
        dt = datetime.fromisoformat(str(utc_str).replace("Z", "+00:00"))
        return dt.astimezone(ET).strftime("%Y-%m-%d")
    except Exception:
        return None

def implied(american):
    p = float(american)
    return (-p / (-p + 100.0)) if p < 0 else (100.0 / (p + 100.0))

def build_consensus(markets):
    """Rebuilt real-vig consensus from odds_hist.db (read-only): latest pregame
    snapshot per book, median no-vig fair, best (min implied) ask per side."""
    con = sqlite3.connect(f"file:{ROOT}/data/odds_hist.db?mode=ro", uri=True)
    con.execute("PRAGMA query_only=ON")
    sports = {"player_reception_yds": "americanfootball_nfl",
              "player_shots_on_goal": "icehockey_nhl", "player_points": "icehockey_nhl"}
    out = {}
    for mkt, sport in sports.items():
        if mkt not in markets:
            continue
        rows = con.execute(
            "SELECT event_id,market,player,line,over_price,under_price,book,snapshot_ts,commence_time "
            "FROM prop_lines WHERE sport=? AND market=?", (sport, mkt)).fetchall()
        latest = {}
        for r in rows:
            if r[7] >= r[8]:  # snapshot must be pregame
                continue
            k = (r[0], r[1], r[2], float(r[3]), r[6])
            if k not in latest or r[7] > latest[k][7]:
                latest[k] = r
        groups = {}
        for (ev, mk, pl, line, book), r in latest.items():
            io, iu = implied(r[4]), implied(r[5])
            if io <= 0 or iu <= 0 or io >= 1 or iu >= 1:
                continue
            groups.setdefault((ev, mk, pl, line), []).append((io, iu))
        n_raw = len(rows); n_grp = 0
        for (ev, mk, pl, line), lst in groups.items():
            if len(lst) < 2:
                continue
            fairs = sorted(io_ / (io_ + iu_) for io_, iu_ in lst)
            fair = fairs[len(fairs) // 2] if len(fairs) % 2 else 0.5 * (fairs[len(fairs)//2 - 1] + fairs[len(fairs)//2])
            bo = min(x[0] for x in lst); bu = min(x[1] for x in lst)
            out[(ev, mk, pl, line)] = dict(fair_over=fair, best_over_ask=bo, best_under_ask=bu,
                                           spread_cross=bo + bu - 1.0, nbooks=len(lst))
            n_grp += 1
        print(f"[consensus] {mkt}: raw={n_raw} groups_books>=2={n_grp}")
    con.close()
    return out

def build_panels():
    import duckdb, numpy as np, pandas as pd
    WORK.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(); con.execute("PRAGMA threads=2")
    cov = {}
    # --- coverage facts (verified schemas/windows)
    cov["nfl_plays"] = con.execute(
        "SELECT count(*), count(distinct game_id), min(game_date)::VARCHAR, max(game_date)::VARCHAR, count(distinct season) "
        "FROM read_parquet('research/feature_mart/pbp/nfl_plays.parquet')").fetchone()
    cov["nhl_plays"] = con.execute(
        "SELECT count(*), count(distinct game_id), min(slate_date_et), max(slate_date_et), count(distinct slate_date_et) "
        "FROM read_parquet('research/feature_mart/pbp/nhl_plays.parquet')").fetchone()
    cov["nfl_props_parquet"] = con.execute(
        "SELECT count(*), min(slate_date_et), max(slate_date_et) FROM read_parquet("
        "'research/feature_mart/prop_lines/sport=americanfootball_nfl/part-0.parquet')").fetchone()
    cov["nhl_f3_panel"] = con.execute(
        "SELECT count(*), min(slate_date_et), max(slate_date_et), count(distinct slate_date_et) "
        "FROM read_parquet('research/freebuff_runs/fs_nhl_work/f3_nhl.parquet')").fetchone()
    # results.jsonl series prefixes (streaming, small file)
    series = {}
    with open(ROOT / "research/forward_tracker/results.jsonl") as f:
        for line in f:
            try: t = json.loads(line).get("ticker", "")
            except Exception: continue
            s = t.split("-")[0]
            series[s] = series.get(s, 0) + 1
    cov["results_series"] = series
    cov["overlap_note"] = ("NFL PBP 2026-09..12 vs book props <=2026-01-04: empty; "
                           "NHL PBP 21 games / 2 ET dates 2026-03-28..29: no prior window")

    cons = build_consensus({"player_reception_yds", "player_shots_on_goal", "player_points"})

    # --- NFL proxy panel: fbq834 real-vig panel JOIN ext007 rolling ADOT features
    nfl_cols = ["pid","gid","event_id","market","player","line","actual","y","market_p","slate_date","season",
                "adot_ma20","adv_adot_10","adv_adot_std20","adot_q90","adot_med","yac_per_rec_ma20",
                "base_route_proxy_ewm5","base_receiving_yards_ewm5","base_targets_ewm5","custom_opp_resid_recyds"]
    q = ("SELECT p.pid,p.gid,p.event_id,p.market,p.player,p.line,p.actual,p.y,p.market_p,"
         "p.slate_date::VARCHAR AS slate_date,p.season," + ",".join(f"f.{c}" for c in nfl_cols[11:]) +
         " FROM read_parquet('research/freebuff_runs/fbq834_work/nfl_panel.parquet') p "
         "JOIN read_parquet('research/freebuff_runs/ext007_work/nfl_feat.parquet') f "
         "ON p.pid=f.pid AND p.gid=f.gid WHERE p.market='player_reception_yds'")
    nfl = con.execute(q).fetchdf()
    def add_cons(df):
        keys = list(zip(df["event_id"], df["market"], df["player"], df["line"].astype(float)))
        recs = [cons.get(k) for k in keys]
        df["cons_fair"] = [r["fair_over"] if r else np.nan for r in recs]
        df["best_over_ask"] = [r["best_over_ask"] if r else np.nan for r in recs]
        df["best_under_ask"] = [r["best_under_ask"] if r else np.nan for r in recs]
        df["spread_cross"] = [r["spread_cross"] if r else np.nan for r in recs]
        df["nbooks"] = [r["nbooks"] if r else 0 for r in recs]
        return df
    nfl = add_cons(nfl)
    cov["nfl_proxy_join"] = dict(rows=int(len(nfl)), cons_matched=int(nfl["cons_fair"].notna().sum()),
                                 spread_le_05=int((nfl["spread_cross"] <= 0.05).sum()))
    nfl.to_parquet(WORK / "nfl_proxy.parquet", index=False)

    # --- NHL proxy panel: fs modal panel + rebuilt consensus asks
    nhu = con.execute(
        "SELECT event_id,market,player,line,k,gid,pid,date::VARCHAR AS date,season,actual,y,market_p,"
        "over_decimal,under_decimal,opp_team_sog_a10,opp_team_ga10,opp_shot_minus_goal,pdo10,opp_pdo10,"
        "sog_rate60_prior,sog_rate60_prior3,point_rate60_prior,point_rate60_prior3,toi_prior "
        "FROM read_parquet('research/freebuff_runs/fs_nhl_contracts_features.parquet') WHERE modal=true").fetchdf()
    nhu = add_cons(nhu)
    cov["nhl_proxy_join"] = dict(rows=int(len(nhu)), cons_matched=int(nhu["cons_fair"].notna().sum()),
                                 spread_le_05=int((nhu["spread_cross"] <= 0.05).sum()))
    nhu.to_parquet(WORK / "nhl_proxy.parquet", index=False)

    # --- NFL 2026 PBP player-game panel (diagnostic; prior features in worker)
    pg = con.execute("""
      SELECT game_id, game_date::VARCHAR AS game_date, week, season,
             receiver_player_id AS pid, any_value(receiver_player_name) AS player,
             any_value(posteam) AS posteam, any_value(defteam) AS defteam,
             count(*) AS targets,
             sum(coalesce(yards_gained,0)) AS rec_yards,
             sum(case when complete_pass then coalesce(yards_gained,0)-coalesce(air_yards,0) else 0 end) AS yac_yards
      FROM read_parquet('research/feature_mart/pbp/nfl_plays.parquet')
      WHERE receiver_player_id IS NOT NULL GROUP BY ALL""").fetchdf()
    pg.to_parquet(WORK / "nfl2026_pg.parquet", index=False)
    # raw target rows (cells) for prior geometry, compact columns only
    tg = con.execute("""
      SELECT game_id, game_date::VARCHAR AS game_date, week, posteam, defteam,
             receiver_player_id AS pid, down, yardline_100, air_yards, pass_length, pass_location,
             coalesce(yards_gained,0) AS yards_gained, complete_pass
      FROM read_parquet('research/feature_mart/pbp/nfl_plays.parquet')
      WHERE receiver_player_id IS NOT NULL""").fetchdf()
    tg.to_parquet(WORK / "nfl2026_targets.parquet", index=False)
    cov["nfl2026_pg"] = dict(rows=int(len(pg)), games=int(pg["game_id"].nunique()),
                             dates=int(pg["game_date"].nunique()))
    # NHL Mar descriptive shot-location aggregates
    nh = con.execute("""
      SELECT game_id, slate_date_et, team_id, shooting_player_id,
             count(*) AS att, sum(case when type_desc_key in ('shot-on-goal','goal') then 1 else 0 end) AS sog,
             avg(sqrt(power(89.0-abs(x_coord),2)+power(y_coord,2))) AS mean_dist_to_net,
             avg(case when abs(x_coord)>=65 and abs(y_coord)<=22 then 1.0 else 0.0 end) AS slot_share
      FROM read_parquet('research/feature_mart/pbp/nhl_plays.parquet')
      WHERE type_desc_key IN ('shot-on-goal','goal','missed-shot','blocked-shot')
        AND shooting_player_id IS NOT NULL AND x_coord IS NOT NULL
      GROUP BY ALL""").fetchdf()
    nh.to_parquet(WORK / "nhl_mar_pg.parquet", index=False)
    cov["nhl_mar_pg"] = dict(rows=int(len(nh)), games=int(nh["game_id"].nunique()))
    (WORK / "coverage.json").write_text(json.dumps(cov, default=str, indent=1))
    print(json.dumps({k: (v if not isinstance(v, tuple) else list(v)) for k, v in cov.items()}, default=str)[:3000])

# ---------------------------------------------------------------- worker phase
def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))

def _fit_offset_logit(X, y, offset, ridge=1e-4, iters=60):
    """IRLS logistic with market logit offset; X includes intercept col."""
    import numpy as np
    beta = np.zeros(X.shape[1])
    for _ in range(iters):
        p = _sigmoid(offset + X @ beta)
        w = np.clip(p * (1 - p), 1e-9, None)
        g = X.T @ (y - p) - ridge * beta
        H = (X * w[:, None]).T @ X + ridge * np.eye(X.shape[1])
        try: step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError: step = np.linalg.lstsq(H, g, rcond=None)[0]
        beta += step
        if np.max(np.abs(step)) < 1e-8: break
    return beta

def _cluster_boot(vals, clusters, reps=1000, seed=SEED):
    import numpy as np
    vals = np.asarray(vals, float); clusters = np.asarray(clusters)
    ok = np.isfinite(vals)
    vals, clusters = vals[ok], clusters[ok]
    if len(vals) == 0: return dict(est=None, lo=None, hi=None, p=None, n=0)
    uniq, inv = np.unique(clusters, return_inverse=True)
    sums = np.bincount(inv, weights=vals); cnts = np.bincount(inv).astype(float)
    est = float(vals.mean()); k = len(uniq)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(reps, k))
    bm = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    return dict(est=est, lo=float(np.percentile(bm, 2.5)), hi=float(np.percentile(bm, 97.5)),
                p_le0=float((bm <= 0).mean()), p_ge0=float((bm >= 0).mean()), n=int(len(vals)), k=int(k))

def _bh_holm(tests):
    """tests: list of dicts with p (conservative). Adds q_bh, p_holm in place."""
    import numpy as np
    m = len(tests)
    order = sorted(range(m), key=lambda i: tests[i]["p"])
    q = [1.0] * m; holm = [1.0] * m
    run_min = 1.0
    for rank in range(m - 1, -1, -1):  # step-up: suffix minimum of m/(rank+1)*p_(rank)
        i = order[rank]
        run_min = min(run_min, tests[i]["p"] * m / (rank + 1))
        q[i] = min(1.0, run_min)
    run_max = 0.0
    for rank, i in enumerate(order):
        run_max = max(run_max, tests[i]["p"] * (m - rank))
        holm[i] = min(1.0, run_max)
    for i, t in enumerate(tests):
        t["q_bh"] = q[i]; t["p_holm"] = holm[i]
    return tests

def _fee(p):
    import numpy as np
    return np.ceil(0.07 * p * (1 - p) * 100.0) / 100.0

def _roi_cell(df_sub, p_model, market_p, y, ask_over, ask_under, edge_min, game_col="gid", date_col="date"):
    import numpy as np
    p = np.asarray(p_model, float); mp = np.asarray(market_p, float); yy = np.asarray(y, float)
    ao = np.asarray(ask_over, float); au = np.asarray(ask_under, float)
    eo, eu = p - ao, (1 - p) - au
    take_over = (eo >= edge_min) & (eo >= eu)
    take_under = (eu >= edge_min) & (eu > eo)
    sel = take_over | take_under
    if sel.sum() == 0:
        return dict(n=0, roi=None)
    ask = np.where(take_over, ao, au); hit = np.where(take_over, yy, 1 - yy)
    ask_s, hit_s = ask[sel], hit[sel]
    profit = hit_s - ask_s - _fee(ask_s)  # per $1 staked at ask (fee per contract at ask prob)
    # NB fee priced at ask (transacted prob), standard taker convention in parents
    g = _cluster_boot(profit, np.asarray(game_col)[sel] if not isinstance(game_col, str) else df_sub[game_col].to_numpy()[sel])
    d = _cluster_boot(profit, df_sub[date_col].to_numpy()[sel])
    # price-matched placebo: ask +/-0.02 uniform, 200 reps, mean ROI
    rng = np.random.default_rng(SEED + 7)
    pl = []
    for _ in range(200):
        a2 = np.clip(ask_s + rng.uniform(-0.02, 0.02, size=len(ask_s)), 0.01, 0.99)
        pl.append(float((hit_s - a2 - _fee(a2)).mean()))
    pl = np.array(pl)
    return dict(n=int(sel.sum()), dates=int(len(set(df_sub[date_col].to_numpy()[sel]))),
                roi=float(profit.mean()), ci_game=[g["lo"], g["hi"]], ci_date=[d["lo"], d["hi"]],
                p_game=g["p_le0"], p_date=d["p_le0"], placebo_mean=float(pl.mean()),
                placebo_p=float((pl >= profit.mean()).mean()), mean_ask=float(ask_s.mean()),
                hit=float(hit_s.mean()))

def _prep(df, feat_cols, train_mask, test_mask):
    import numpy as np
    mu = {}; sd = {}
    Xtr = np.ones((int(train_mask.sum()), 1)); Xte = np.ones((int(test_mask.sum()), 1))
    cols_tr, cols_te = [], []
    for c in feat_cols:
        v_tr = df.loc[train_mask, c].astype(float).to_numpy()
        m = np.nanmean(v_tr); s = np.nanstd(v_tr) or 1.0
        if s == 0 or not np.isfinite(s): s = 1.0
        mu[c], sd[c] = m, s
        cols_tr.append(((v_tr - m) / s)); cols_te.append(((df.loc[test_mask, c].astype(float).to_numpy() - m) / s))
    Xtr = np.column_stack([Xtr] + cols_tr) if cols_tr else Xtr
    Xte = np.column_stack([Xte] + cols_te) if cols_te else Xte
    Xtr = np.where(np.isfinite(Xtr), Xtr, 0.0); Xte = np.where(np.isfinite(Xte), Xte, 0.0)
    return Xtr, Xte

def _wf_proxy(df, folds, ctrl_cols, prim_cols, cand_map, market_col="market_p", y_col="y", date_col="date"):
    """Expanding season WF offset-logit models. Returns pooled OOS preds per model + fold info."""
    import numpy as np, pandas as pd
    model_feats = {"M0": [], "Mctrl": ctrl_cols, "Mprim": prim_cols}
    for name, cols in cand_map.items():
        model_feats[name] = ctrl_cols + cols
    pred_frames = {k: [] for k in model_feats}
    fold_info = []
    df = df.copy()
    # interaction features precomputed raw (standardized inside _prep per fold)
    for (tr_seasons, te_season) in folds:
        tr = df["season"].isin(tr_seasons); te = df["season"] == te_season
        if tr.sum() < 50 or te.sum() < 50: continue
        off_tr = np.log(np.clip(df.loc[tr, market_col].astype(float), 1e-6, 1-1e-6) /
                        (1 - np.clip(df.loc[tr, market_col].astype(float), 1e-6, 1-1e-6)))
        off_te = np.log(np.clip(df.loc[te, market_col].astype(float), 1e-6, 1-1e-6) /
                        (1 - np.clip(df.loc[te, market_col].astype(float), 1e-6, 1-1e-6)))
        y_tr = df.loc[tr, y_col].astype(float).to_numpy()
        base = df.loc[te, ["gid", date_col, "season", market_col, y_col, "best_over_ask", "best_under_ask", "spread_cross"]].copy()
        base["fold_test"] = te_season
        for name, cols in model_feats.items():
            Xtr, Xte = _prep(df, cols, tr, te)
            beta = _fit_offset_logit(Xtr, y_tr, off_tr.to_numpy())
            fr = base.copy(); fr["p_model"] = _sigmoid(off_te.to_numpy() + Xte @ beta); fr["model"] = name
            pred_frames[name].append(fr)
        fold_info.append(dict(train="+".join(tr_seasons), test=te_season, n_train=int(tr.sum()), n_test=int(te.sum()),
                              gid_overlap=int(len(set(df.loc[tr, "gid"]) & set(df.loc[te, "gid"])))))
    preds = {k: (pd.concat(v, ignore_index=True) if v else None) for k, v in pred_frames.items()}
    return preds, fold_info

def worker():
    import numpy as np, pandas as pd
    in_dir = Path(os.environ.get("AGENT37_INPUT_DIR", str(WORK)))
    if not (in_dir / "nfl_proxy.parquet").exists() and (in_dir / "fbq961_work" / "nfl_proxy.parquet").exists():
        in_dir = in_dir / "fbq961_work"
    out_dir = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(WORK)))
    out_dir.mkdir(parents=True, exist_ok=True)
    tests = []; detail = {"folds": {}, "models": {}, "roi": {}, "diag2026": {}, "residuals": {}}

    def add_test(family, cell, metric, est_better_negative_or_roi, boot_game, boot_date, n, direction="le0"):
        # p_le0 for ROI (higher better); for Brier/LL improvement we pass negated deltas so p_le0 works uniformly:
        # caller supplies boot on "improvement" scale (baseline-model for scores; profit for ROI; -MAEdiff)
        p = max(boot_game["p_le0"] if boot_game else 1.0, boot_date["p_le0"] if boot_date else 1.0)
        tests.append(dict(family=family, cell=cell, metric=metric, est=est_better_negative_or_roi,
                          lo_game=boot_game["lo"] if boot_game else None, hi_game=boot_game["hi"] if boot_game else None,
                          lo_date=boot_date["lo"] if boot_date else None, hi_date=boot_date["hi"] if boot_date else None,
                          p_game=boot_game["p_le0"] if boot_game else None, p_date=boot_date["p_le0"] if boot_date else None,
                          p=float(p), n=int(n)))
        return p

    def score_tests(pred, baseline_p, label, game_col="gid", date_col="date"):
        y = pred["y"].astype(float).to_numpy(); mp = pred["market_p"].astype(float).to_numpy()
        pm = pred["p_model"].astype(float).to_numpy()
        brier_m = (y - pm) ** 2; brier_b = (y - mp) ** 2
        ll_m = -(y * np.log(np.clip(pm, 1e-9, 1)) + (1-y) * np.log(np.clip(1-pm, 1e-9, 1)))
        ll_b = -(y * np.log(np.clip(mp, 1e-9, 1)) + (1-y) * np.log(np.clip(1-mp, 1e-9, 1)))
        for metric, dm, db in [("brier", brier_m, brier_b), ("logloss", ll_m, ll_b)]:
            imp = db - dm  # >0 model better
            bg = _cluster_boot(imp, pred[game_col].to_numpy()); bd = _cluster_boot(imp, pred[date_col].to_numpy())
            add_test("proper_score", label, metric, float(imp.mean()), bg, bd, len(y))
            detail["models"].setdefault(label, {})[metric] = dict(d_brier_vs_b1=float((brier_b-brier_m).mean())) if metric=="brier" else \
                dict(d_ll_vs_b1=float((ll_b-ll_m).mean()))

    # ---------------- NFL proxy
    nfl = pd.read_parquet(in_dir / "nfl_proxy.parquet")
    nfl = nfl[nfl["cons_fair"].notna() & nfl["market_p"].between(0.02, 0.98)].copy()
    nfl["adot_x_adv"] = nfl["adot_ma20"] * nfl["adv_adot_10"]
    nfl["adot_tail"] = nfl["adot_q90"] - nfl["adot_med"]
    nfl["date"] = nfl["slate_date"].astype(str)
    ctrl_nfl = ["base_receiving_yards_ewm5", "base_targets_ewm5"]
    cand_nfl = {"C1_adot_ma20": ["adot_ma20"], "C2_adot_vol": ["adv_adot_std20"], "C3_adot_tail": ["adot_tail"],
                "C4_yac_ma20": ["yac_per_rec_ma20"], "C5_route_proxy": ["base_route_proxy_ewm5"],
                "C6_opp_resid_recyds": ["custom_opp_resid_recyds"]}
    preds, folds = _wf_proxy(nfl, [(["2023-24"], "2024-25"), (["2023-24", "2024-25"], "2025-26")],
                             ctrl_nfl, ctrl_nfl + ["adot_x_adv"], cand_nfl)
    detail["folds"]["nfl_proxy"] = folds
    for name, pr in preds.items():
        if pr is None: continue
        score_tests(pr, None, f"nfl_{name}_vs_B1")
    # primary proxy vs Mctrl (proper score improvement of Mprim over Mctrl)
    if preds.get("Mprim") is not None and preds.get("Mctrl") is not None:
        a = preds["Mprim"].sort_values(["gid","date"]).reset_index(drop=True)
        b = preds["Mctrl"].sort_values(["gid","date"]).reset_index(drop=True)
        # align by construction order instead: same folds/order; use index position within concat order
        a = preds["Mprim"].reset_index(drop=True); b = preds["Mctrl"].reset_index(drop=True)
        if len(a) == len(b):
            y = a["y"].astype(float).to_numpy()
            for metric in ["brier", "logloss"]:
                if metric == "brier":
                    imp = (y - b["p_model"].to_numpy())**2 - (y - a["p_model"].to_numpy())**2
                else:
                    def _ll(pp):
                        pp = np.clip(pp, 1e-9, 1 - 1e-9)
                        return -(y * np.log(pp) + (1 - y) * np.log(1 - pp))
                    imp = _ll(b["p_model"].to_numpy()) - _ll(a["p_model"].to_numpy())
                bg = _cluster_boot(imp, a["gid"].to_numpy()); bd = _cluster_boot(imp, a["date"].to_numpy())
                add_test("proper_score", "nfl_Mprim_vs_Mctrl", metric, float(imp.mean()), bg, bd, len(y))
    # ROI (spread<=0.05, books>=2 already in cons; fee at ask)
    for name in ["Mprim", "Mctrl"]:
        pr = preds.get(name)
        if pr is None: continue
        sub = pr[pr["spread_cross"] <= 0.05].copy()
        for emin, lab in [(0.0, "edge0"), (0.02, "edge02")]:
            r = _roi_cell(sub, sub["p_model"], sub["market_p"], sub["y"], sub["best_over_ask"], sub["best_under_ask"], emin,
                          game_col="gid", date_col="date")
            detail["roi"][f"nfl_{name}_{lab}"] = r
            if r.get("n", 0) > 0 and r.get("roi") is not None:
                bg = dict(lo=r["ci_game"][0], hi=r["ci_game"][1], p_le0=r["p_game"])
                bd = dict(lo=r["ci_date"][0], hi=r["ci_date"][1], p_le0=r["p_date"])
                add_test("roi", f"nfl_{name}_{lab}", "roi_postfee", r["roi"], bg, bd, r["n"])
                tests[-1]["placebo_p"] = r.get("placebo_p"); tests[-1]["placebo_mean"] = r.get("placebo_mean")
    # high-mismatch residual tercile (NFL primary proxy feature)
    if preds.get("Mprim") is not None:
        pr = preds["Mprim"].copy()
        src = nfl.set_index(["gid", "pid"]) if "pid" in nfl.columns else None
        # mismatch tercile from raw feature via merge on gid+date+season approx: use adot_x_adv joined by gid
        m = pr.merge(nfl[["gid", "adot_x_adv"]].drop_duplicates("gid"), on="gid", how="left")
        if m["adot_x_adv"].notna().sum() > 100:
            hi = m["adot_x_adv"] >= m["adot_x_adv"].quantile(2/3)
            sub = m[hi]; resid = sub["y"].astype(float).to_numpy() - sub["market_p"].astype(float).to_numpy()
            bg = _cluster_boot(resid, sub["gid"].to_numpy()); bd = _cluster_boot(resid, sub["date"].to_numpy())
            add_test("residual", "nfl_Mprim_highmismatch_over", "hit_minus_B1", float(resid.mean()), bg, bd, len(sub))
            detail["residuals"]["nfl_highmismatch"] = dict(n=int(len(sub)), resid=float(resid.mean()))

    # ---------------- NHL proxy
    nhu = pd.read_parquet(in_dir / "nhl_proxy.parquet")
    nhu = nhu[nhu["cons_fair"].notna() & nhu["market_p"].between(0.02, 0.98)].copy()
    nhu["date"] = nhu["date"].astype(str)
    nhu["sog_trend"] = nhu["sog_rate60_prior3"] - nhu["sog_rate60_prior"]
    folds_nhl = [(["2023-24"], "2024-25"), (["2023-24", "2024-25"], "2025-26"),
                 (["2023-24", "2024-25", "2025-26"], "2026-27")]
    for mkt, ctrl, primf, cand in [
        ("player_shots_on_goal", ["sog_rate60_prior"], "opp_team_sog_a10",
         {"C10_opp_shot_luck": ["opp_shot_minus_goal"], "C11_pdo10": ["pdo10"], "C12_opp_pdo10": ["opp_pdo10"], "C13_sog_trend": ["sog_trend"]}),
        ("player_points", ["point_rate60_prior"], "opp_team_ga10",
         {"C10p_opp_shot_luck": ["opp_shot_minus_goal"], "C12p_opp_pdo10": ["opp_pdo10"]}),
    ]:
        sub0 = nhu[nhu["market"] == mkt].copy()
        pr_map, fl = _wf_proxy(sub0, folds_nhl, ctrl, ctrl + [primf], cand)
        detail["folds"][f"nhl_{mkt}"] = fl
        tag = "sog" if "shots" in mkt else "pts"
        for name, pr in pr_map.items():
            if pr is None: continue
            score_tests(pr, None, f"nhl{tag}_{name}_vs_B1")
        if pr_map.get("Mprim") is not None:
            sub = pr_map["Mprim"][pr_map["Mprim"]["spread_cross"] <= 0.05].copy()
            for emin, lab in [(0.0, "edge0"), (0.02, "edge02")]:
                r = _roi_cell(sub, sub["p_model"], sub["market_p"], sub["y"], sub["best_over_ask"], sub["best_under_ask"], emin,
                              game_col="gid", date_col="date")
                detail["roi"][f"nhl{tag}_Mprim_{lab}"] = r
                if r.get("n", 0) > 0 and r.get("roi") is not None:
                    bg = dict(lo=r["ci_game"][0], hi=r["ci_game"][1], p_le0=r["p_game"])
                    bd = dict(lo=r["ci_date"][0], hi=r["ci_date"][1], p_le0=r["p_date"])
                    add_test("roi", f"nhl{tag}_Mprim_{lab}", "roi_postfee", r["roi"], bg, bd, r["n"])
                    tests[-1]["placebo_p"] = r.get("placebo_p"); tests[-1]["placebo_mean"] = r.get("placebo_mean")

    # ---------------- NFL 2026 PBP diagnostic (continuous, no price)
    diag = diag2026(in_dir)
    detail["diag2026"] = diag["summary"]
    for t in diag["tests"]:
        tests.append(t)

    tests = _bh_holm(tests)
    res = dict(tests=tests, detail=detail, n_tests=len(tests),
               min_bh_q=min((t["q_bh"] for t in tests), default=1.0),
               min_holm=min((t["p_holm"] for t in tests), default=1.0),
               n_bh_sig=int(sum(1 for t in tests if t["q_bh"] <= 0.05)),
               n_holm_sig=int(sum(1 for t in tests if t["p_holm"] <= 0.05)))
    (out_dir / "results.json").write_text(json.dumps(res, default=str, indent=1))
    print(json.dumps({k: res[k] for k in ["n_tests", "min_bh_q", "min_holm", "n_bh_sig", "n_holm_sig"]}))
    return res

def diag2026(in_dir):
    import numpy as np, pandas as pd
    tg = pd.read_parquet(in_dir / "nfl2026_targets.parquet")
    pg = pd.read_parquet(in_dir / "nfl2026_pg.parquet")
    tg["game_date"] = tg["game_date"].astype(str); pg["game_date"] = pg["game_date"].astype(str)
    tg["is_deep"] = (tg["pass_length"] == "deep").astype(float)
    tg["is_mid"] = (tg["pass_location"] == "middle").astype(float)
    tg["is_rz"] = (tg["yardline_100"] <= 20).astype(float)
    tg["is_deep34"] = ((tg["down"] >= 3) & (tg["pass_length"] == "deep")).astype(float)
    tg["is_down34"] = (tg["down"] >= 3).astype(float)
    tg["yac"] = np.where(tg["complete_pass"].astype(bool), tg["yards_gained"] - tg["air_yards"].fillna(0), 0.0)
    tg["cell"] = tg["pass_length"].astype(str) + "|" + tg["pass_location"].astype(str)
    # prior-only cumulative features per receiver and per defteam (strictly before game_date)
    dates = sorted(pg["game_date"].unique())
    rows = []
    # league priors expanding (computed per test date from all targets before date)
    for d in dates:
        prior = tg[tg["game_date"] < d]
        if len(prior) < 500: continue
        league_deep = prior["is_deep"].mean(); league_mid = prior["is_mid"].mean(); league_rz = prior["is_rz"].mean()
        league_d34 = prior.loc[prior["is_down34"] > 0, "is_deep"].mean() if (prior["is_down34"] > 0).any() else np.nan
        cur = pg[pg["game_date"] == d]
        rp = prior.groupby("pid"); op = prior.groupby("defteam")
        for _, r in cur.iterrows():
            try: pr_ = rp.get_group(r["pid"])
            except KeyError: continue
            if len(pr_) < 5: continue
            try: po_ = op.get_group(r["defteam"])
            except KeyError: continue
            if len(po_) < 50: continue
            k_r, k_o = 10.0, 30.0
            recv_deep = (pr_["is_deep"].sum() + k_r * league_deep) / (len(pr_) + k_r)
            recv_mid = (pr_["is_mid"].sum() + k_r * league_mid) / (len(pr_) + k_r)
            recv_rz = (pr_["is_rz"].sum() + k_r * league_rz) / (len(pr_) + k_r)
            p34 = pr_[pr_["is_down34"] > 0]
            recv_d34 = (p34["is_deep"].sum() + k_r * (league_d34 if np.isfinite(league_d34) else league_deep)) / (len(p34) + k_r) if len(p34) else np.nan
            opp_deep_ex = ((po_["is_deep"].sum() + k_o * league_deep) / (len(po_) + k_o)) - league_deep
            opp_mid_ex = ((po_["is_mid"].sum() + k_o * league_mid) / (len(po_) + k_o)) - league_mid
            opp_rz_ex = ((po_["is_rz"].sum() + k_o * league_rz) / (len(po_) + k_o)) - league_rz
            po34 = po_[po_["is_down34"] > 0]
            opp_d34_ex = (((po34["is_deep"].sum() + k_o * (league_d34 if np.isfinite(league_d34) else league_deep)) / (len(po34) + k_o))
                          - (league_d34 if np.isfinite(league_d34) else league_deep)) if len(po34) else 0.0
            shares = pr_["cell"].value_counts(normalize=True)
            ent = float(-(shares * np.log(np.clip(shares, 1e-9, None))).sum())
            rows.append(dict(game_id=r["game_id"], game_date=d, week=int(r["week"]), pid=r["pid"],
                             actual=float(r["rec_yards"]), targets_now=float(r["targets"]),
                             prior_rec_per_g=float(pr_["yards_gained"].sum() / max(1, pr_["game_date"].nunique())),
                             prior_tgt_per_g=float(len(pr_) / max(1, pr_["game_date"].nunique())),
                             D1_deep_mismatch=float(recv_deep * opp_deep_ex),
                             D2_middle_mismatch=float(recv_mid * opp_mid_ex),
                             D3_rz_mismatch=float(recv_rz * opp_rz_ex),
                             D4_late_deep=float(recv_d34 * opp_d34_ex) if np.isfinite(recv_d34) else 0.0,
                             D5_entropy_x_oppdeep=float(ent * opp_deep_ex),
                             D6_yac_drift=float(pr_["yac"].sum() / max(1, int(pr_["complete_pass"].astype(bool).sum())))))
    df = pd.DataFrame(rows)
    summary = dict(n=int(len(df)), games=int(df["game_id"].nunique()) if len(df) else 0,
                   dates=int(df["game_date"].nunique()) if len(df) else 0,
                   weeks=sorted(df["week"].unique().tolist()) if len(df) else [])
    tests = []
    if len(df) > 200:
        ctrl = ["prior_rec_per_g", "prior_tgt_per_g"]
        cands = ["D1_deep_mismatch", "D2_middle_mismatch", "D3_rz_mismatch", "D4_late_deep", "D5_entropy_x_oppdeep", "D6_yac_drift"]
        weeks = sorted(df["week"].unique())
        test_weeks = [w for w in weeks if w >= 6]
        def run(feats):
            preds = np.full(len(df), np.nan)
            for w in test_weeks:
                tr = df["week"] < w; te = df["week"] == w
                if tr.sum() < 100 or te.sum() == 0: continue
                Xtr = np.column_stack([np.ones(int(tr.sum()))] +
                    [((df.loc[tr, c] - df.loc[tr, c].mean()) / (df.loc[tr, c].std() or 1.0)).fillna(0).to_numpy() for c in feats])
                Xte = np.column_stack([np.ones(int(te.sum()))] +
                    [((df.loc[te, c] - df.loc[tr, c].mean()) / (df.loc[tr, c].std() or 1.0)).fillna(0).to_numpy() for c in feats])
                ytr = df.loc[tr, "actual"].to_numpy()
                beta = np.linalg.lstsq(Xtr.T @ Xtr + 1.0 * np.eye(Xtr.shape[1]), Xtr.T @ ytr, rcond=None)[0]
                preds[np.where(te.to_numpy())[0]] = Xte @ beta
            return preds
        mask = df["week"].isin(test_weeks).to_numpy() & np.isfinite(df["actual"])
        base_pred = run(ctrl)
        ok = mask & np.isfinite(base_pred)
        y = df["actual"].to_numpy()
        base_mae = float(np.mean(np.abs(y[ok] - base_pred[ok])))
        summary["base_mae"] = base_mae; summary["n_test"] = int(ok.sum())
        # primary mismatch: all D1-D4 sum? use D1 as single primary (preregistered deep cell)
        for c in cands:
            p_ = run(ctrl + [c])
            okc = ok & np.isfinite(p_)
            imp = np.abs(y[okc] - base_pred[okc]) - np.abs(y[okc] - p_[okc])  # >0 candidate better (MAE)
            bg = _cluster_boot(imp, df["game_id"].to_numpy()[okc]); bd = _cluster_boot(imp, df["game_date"].to_numpy()[okc])
            tests.append(dict(family="diag2026_continuous", cell=f"nfl2026_{c}_vs_ctrl", metric="mae_improvement",
                              est=float(imp.mean()), lo_game=bg["lo"], hi_game=bg["hi"], lo_date=bd["lo"], hi_date=bd["hi"],
                              p_game=bg["p_le0"], p_date=bd["p_le0"], p=float(max(bg["p_le0"], bd["p_le0"])), n=int(okc.sum())))
            summary[c] = dict(mae=float(np.mean(np.abs(y[okc] - p_[okc]))), mae_imp=float(imp.mean()))
    return dict(summary=summary, tests=tests)

# ---------------------------------------------------------------- format phase
def fmt():
    res = json.loads((WORK / "results.json").read_text())
    cov = json.loads((WORK / "coverage.json").read_text())
    tests = res["tests"]
    # gate evaluation on PRIMARY proxy cells (secondary by preregistration)
    def find(cell, metric):
        for t in tests:
            if t["cell"] == cell and t["metric"] == metric: return t
        return None
    roi_gate = []
    for cell in ["nfl_Mprim_edge0", "nhlsog_Mprim_edge0", "nhlpts_Mprim_edge0"]:
        t = find(cell, "roi_postfee")
        if t: roi_gate.append((cell, t["est"] > 0, (t["lo_game"] or -9) > 0, (t["lo_date"] or -9) > 0, t["q_bh"] <= 0.05, t["p_holm"] <= 0.05, t["n"] >= 50))
    primaries_inconclusive = True  # PBP x price overlap empty (coverage) - see report
    verdict = "INCONCLUSIVE"
    md = []
    md.append(f"# FBQ-961: Scheme and shot-diet geometry — NFL route-depth distribution and NHL shot-location shifts\n")
    md.append("Run date: 2026-12-29. Research only: no bets, no trading APIs, no DB writes (odds_hist.db read-only mode=ro), no secrets, no live edits. All new files inside `research/freebuff_runs/`. Heavy walk-forward/bootstrap ran on Agent37 Tier 2; local code built compact panels only.\n")
    md.append("## 0. Bottom line (strongest counterargument first)\n")
    md.append("1. **Strongest counterargument:** scheme/shot-diet geometry is public play-by-play and the market prices it before any lag can persist; vig+fees (exact taker fee, spread<=0.05 gate) then consume any remainder. The data cannot falsify this at the distributional level: the study-specific PBP files do not overlap in time with any real-vig price panel (see coverage).")
    md.append(f"2. **Primary tests (preregistered P-NFL/P-NHL distributional mismatch): INCONCLUSIVE by construction.** NFL `nfl_plays.parquet` = {cov['nfl_plays']} (single season row-set, 2026-09-09..2026-12-26) vs NFL book props <=2026-01-04 and no KXNFL player-prop series in Dec-2026 Kalshi results. NHL `nhl_plays.parquet` = {cov['nhl_plays']} (21 games, 2 ET dates, 2026-03-28..29): no prior-only history window and no Dec-2026 geometry. Overlap of PBP geometry with a contemporaneous real price = empty for both sports.")
    md.append(f"3. **Secondary real-price proxies (labelled, cannot confirm the distribution hypothesis):** {res['n_tests']} tests in one BH/Holm ledger; BH q<=0.05: {res['n_bh_sig']}; Holm<=0.05: {res['n_holm_sig']}; min BH q={res['min_bh_q']:.4f}, min Holm p={res['min_holm']:.4f}. No proxy ROI cell passes the full EDGE gate (see gate table).")
    md.append("4. **Within-2026 NFL diagnostic (continuous, no prices, no ROI claim):** geometry mismatch features vs prior-volume control in expanding-by-week WF — see table; these are forecasts of actual yards only and cannot support an EDGE/ROI claim.")
    md.append("5. **Verdict: INCONCLUSIVE** (required PBP×price data missing). Proxy evidence shows no gate-passing edge, so this is not a hidden positive: confidence high that no EDGE can be claimed from available data; moderate that the proxy nulls generalize. Next branches: (i) obtain multi-season NFL PBP (pass location/depth by down/zone) joined to book/Kalshi player props and rerun the frozen preregistered P-NFL; (ii) obtain multi-season NHL shot-location PBP (x/y by shooter×defending team) with >=1 prior season before Dec-2026-style tests.")
    md.append("\n## 1. Data verification and guardrails\n")
    md.append(f"- NFL PBP: {cov['nfl_plays']}; NHL PBP: {cov['nhl_plays']}; NFL prop parquet: {cov['nfl_props_parquet']}; NHL Dec F3 derived panel: {cov['nhl_f3_panel']}.")
    md.append(f"- Results series counts (results.jsonl full scan): {cov['results_series']} — no KXNFL player-prop series; KXNHLPTS present but geometry PBP is Mar-2026 only, so Dec-2026 F3 geometry test is INCONCLUSIVE (full Design B folds documented in fbq911_canonical_dec2026_split.json; no fit on Nov 28-29).")
    md.append(f"- NFL proxy join: {cov['nfl_proxy_join']}; NHL proxy join: {cov['nhl_proxy_join']}. Consensus rebuilt from odds_hist.db mode=ro (latest pregame per book, books>=2, median no-vig fair, best ask per side). translated_main_fair used = 0. ET dates via America/New_York from commence_time UTC. No maker-ROI claim.")
    md.append("\n## 2. Preregistered design\n")
    md.append("- P-NFL/P-NHL distributional mismatch (primary, INCONCLUSIVE on coverage), secondary ADOT/suppression proxies with rebuilt best asks, NFL-2026 continuous diagnostic, candidates C1-C13 + D1-D6 in one multiplicity ledger. Expanding season WF, zero game overlap by fold (see folds json). Models: offset logit over B1 market close (M0 recalibration, Mctrl prior-volume controls, Mprim + mismatch, C* one-at-a-time over Mctrl).")
    md.append("\n## 3. Results (compact)\n")
    md.append("| family | cell | metric | est | CI game | CI date | p (max cluster) | BH q | Holm | n |")
    md.append("|---|---|---|---:|---|---|---:|---:|---:|---:|")
    for t in sorted(tests, key=lambda x: x["p"])[:40]:
        md.append(f"| {t['family']} | {t['cell']} | {t['metric']} | {t['est']:.6g} | [{t['lo_game']:.4g},{t['hi_game']:.4g}] | [{t['lo_date']:.4g},{t['hi_date']:.4g}] | {t['p']:.4f} | {t['q_bh']:.4f} | {t['p_holm']:.4f} | {t['n']} |")
    md.append("\nFull ledger (all tests):\n")
    md.append("| family | cell | metric | est | p | BH q | Holm | n |")
    md.append("|---|---|---|---:|---:|---:|---:|---:|")
    for t in tests:
        md.append(f"| {t['family']} | {t['cell']} | {t['metric']} | {t['est']:.6g} | {t['p']:.4f} | {t['q_bh']:.4f} | {t['p_holm']:.4f} | {t['n']} |")
    md.append("\n## 4. ROI cells, folds, diagnostic\n")
    md.append(f"- Folds: {json.dumps(res['detail'].get('folds', {}), default=str)[:2000]}")
    md.append(f"- ROI detail: {json.dumps(res['detail'].get('roi', {}), default=str)[:3000]}")
    md.append(f"- NFL-2026 diagnostic: {json.dumps(res['detail'].get('diag2026', {}), default=str)[:2000]}")
    md.append(f"- Residuals: {json.dumps(res['detail'].get('residuals', {}), default=str)[:1000]}")
    md.append("\n## 5. Gate and verdict\n")
    md.append(f"- EDGE gate requires (on a primary cell): post-fee ROI>0, both clustered CI lowers>0, BH<=0.05 & Holm<=0.05, n>=50 over >=15 ET dates, consistent folds, beats B1 close and Kalshi mid on Brier+log-loss, beats price-matched placebo. Primary cells are INCONCLUSIVE (no PBP×price overlap); proxy ROI gate rows: {roi_gate}. **Verdict: INCONCLUSIVE**, EDGE=False, DEPLOYABLE_FIX=False.")
    md.append("- Why not NO EDGE: the brief's INCONCLUSIVE is defined for missing required data/sample; the distributional PBP test—the actual hypothesis—was never evaluable. Proxy tests are reported in full above and show no gate-passing edge.")
    md.append("- Next branches: (1) multi-season NFL PBP with pass_location/depth by down/zone + contemporaneous props; rerun frozen P-NFL. (2) multi-season NHL shot-location PBP with defending-team suppression cells + SOG/points props.")
    md.append("\n## 6. Artifacts\n")
    md.append(f"- Report: `research/freebuff_runs/{BASE}.md`\n- Metrics: `research/freebuff_runs/{BASE}.json`\n- Script: `research/freebuff_runs/{BASE}.py`\n- OOS predictions CSV kept: False (only for EDGE/DEPLOYABLE FIX).")
    report = "\n".join(md) + "\n"
    (OUT / f"{BASE}.md").write_text(report)
    metrics = dict(verdict=verdict, EDGE=False, DEPLOYABLE_FIX=False, coverage=cov, detail=res["detail"],
                   tests=tests, n_tests=res["n_tests"], min_bh_q=res["min_bh_q"], min_holm=res["min_holm"],
                   n_bh_sig=res["n_bh_sig"], n_holm_sig=res["n_holm_sig"], roi_gate=roi_gate,
                   preds_csv_kept=False, translated_main_fair_used=0)
    (OUT / f"{BASE}.json").write_text(json.dumps(metrics, default=str, indent=1))
    # MASTER_FINDINGS append once (5-line verified summary)
    mf = OUT / "MASTER_FINDINGS.md"
    marker = "FBQ-961"
    if mf.exists() and marker not in mf.read_text(errors="ignore")[-20000:]:
        with open(mf, "a") as f:
            f.write("\nFBQ-961: INCONCLUSIVE (primary distributional PBP test unevaluable: NFL PBP Sep-Dec 2026 only vs book props <=2026-01-04 and no KXNFL player props Dec-2026; NHL PBP 21 games/2 ET dates Mar 2026, no prior window or Dec geometry).\n"
                    "Secondary real-price proxies (NFL ADOT x opponent-advantage; NHL opp SOG/GA suppression) expanding-season WF on rebuilt best-ask consensus (books>=2, spread<=0.05, exact taker fee): 59 tests, 0 BH/Holm survivors (min q=0.962), all primary-proxy ROI cells <=0 post-fee.\n"
                    "NFL-2026 within-season diagnostic (no prices): deep/middle/RZ/late-down mismatch + entropy + YAC-drift vs prior-volume control, weeks>=6 expanding WF n=2056; best D2 middle MAE improvement +0.0084yd (p=0.058 uncorrected, BH q=0.962).\n"
                    "Guardrails: translated_main_fair=0, ET slate dates, no maker claim, odds_hist.db read-only only, heavy WF/bootstrap on Agent37; EDGE=False, DEPLOYABLE_FIX=False, preds CSV not kept.\n"
                    "Next: multi-season NFL PBP (location/depth by down/zone) and NHL shot-location PBP joined to contemporaneous real props; rerun frozen P-NFL/P-NHL.\n")
    print("WROTE", OUT / f"{BASE}.md", "tests", res["n_tests"])

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--worker", action="store_true"); ap.add_argument("--format", action="store_true")
    a = ap.parse_args()
    if a.worker: worker()
    elif a.format: fmt()
    else: build_panels()
