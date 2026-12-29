#!/usr/bin/env python3
"""FBQ-668 probe: structural decomposition features, dispersion, rudimentary OOS check."""
import glob, importlib.util, json, math, time, warnings
from pathlib import Path
from datetime import datetime
import numpy as np
import pandas as pd
from scipy.special import gammaln, ndtr, ndtri, stdtr, stdtrit, gammainc
from scipy.stats import spearmanr, gamma as gamma_dist

warnings.filterwarnings("ignore")
T0 = time.time()
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ET = "America/New_York"
SPREAD_MAX = 0.05
NOV_EXCL = {"11-28", "11-29"}
QUOTE_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS_PATH = ROOT / "research" / "forward_tracker" / "results.jsonl"
FAMILIES = ["same_pts_ast_oo", "same_pts_reb_oo"]


def log(msg):
    print(f"[probe {time.time()-T0:6.1f}s] {msg}", flush=True)


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


F550 = load_mod("f550", HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py")
F587 = load_mod("f587", HERE / "fbq587_intellipickz_joint_pbp_10k_sim_correlated_sgp_nfl_nba.py")


def build_ext_features(pg_all, tg_all):
    pg = pg_all.copy()
    pg["gid"] = pg["gid"].astype(str)
    pg["pid"] = pg["pid"].astype(str)
    pg["date_ord"] = pd.to_numeric(pg["date_ord"], errors="coerce")
    pg = pg.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    for c in ["pts", "reb", "ast", "tpm", "min", "fga", "fgm", "fta", "ftm", "tpa", "tov", "pf", "blk", "stl"]:
        pg[c] = pd.to_numeric(pg[c], errors="coerce").fillna(0.0)
    played = pd.to_numeric(pg["played"], errors="coerce").fillna(0.0)
    pg["_played"] = played
    pg["non3"] = pg["pts"] - 3.0 * pg["tpm"]
    # per-game shares from played rows (team totals)
    pg["usg_raw"] = np.where(pg["_played"] == 1, pg["fga"] + 0.44 * pg["fta"] + pg["tov"], np.nan)
    for sm, nm in [("usg_raw", "usg_share"), ("ast", "ast_share"), ("reb", "reb_share"),
                   ("pts", "pts_share"), ("min", "min_share")]:
        if sm == "usg_raw":
            tot = pg.groupby(["gid", "team"], sort=False)["usg_raw"].transform("sum")
        else:
            tmp = pg[sm].where(pg["_played"] == 1)
            tot = tmp.groupby([pg["gid"], pg["team"]], sort=False).transform("sum")
        pg[nm] = np.where(pg["_played"] == 1, pg[sm] / tot.replace(0, np.nan), 0.0)
        pg[nm] = pd.to_numeric(pg[nm], errors="coerce").fillna(0.0)
    pg["miss_fg"] = np.where(pg["_played"] == 1, pg["fga"] - pg["fgm"], np.nan)
    team_miss = pg.groupby(["gid", "team"], sort=False)["miss_fg"].transform("sum")
    pg["miss_share"] = np.where(pg["_played"] == 1, pg["miss_fg"] / team_miss.replace(0, np.nan), 0.0)
    pg["miss_share"] = pd.to_numeric(pg["miss_share"], errors="coerce").fillna(0.0)

    pst = pd.DataFrame({"pid": pg["pid"], "gid": pg["gid"]})
    for c in ["pts", "reb", "ast", "tpm", "min", "non3", "fga", "fgm", "fta", "ftm", "tpa", "tov", "pf",
              "usg_share", "ast_share", "reb_share", "pts_share", "min_share", "miss_share"]:
        s = pd.to_numeric(pg[c], errors="coerce")
        gs = s.groupby(pg["pid"], sort=False)
        pst[f"p_{c}"] = gs.transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean()).to_numpy()
        if c in ("pts", "reb", "ast", "tpm", "min", "non3", "fga", "fta", "tov"):
            pst[f"p_{c}_sd"] = gs.transform(lambda x: x.shift(1).rolling(10, min_periods=3).std()).to_numpy()
    pst["p_n_prior"] = pd.to_numeric(pg["pts"], errors="coerce").groupby(pg["pid"], sort=False).transform(
        lambda x: x.shift(1).expanding().count()).to_numpy()
    pst["p_played_rate"] = pd.to_numeric(pg["_played"], errors="coerce").groupby(pg["pid"], sort=False).transform(
        lambda x: x.shift(1).rolling(10, min_periods=3).mean()).to_numpy()

    # team rolling context (strictly prior 10 team games)
    tg = tg_all.copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["date_ord"] = pd.to_numeric(tg["date_ord"], errors="coerce")
    for c in ["pace_est", "poss", "tmin", "pts", "reb", "ast", "fga", "fgm", "fta", "ftm", "tpm", "tpa"]:
        tg[c] = pd.to_numeric(tg[c], errors="coerce").fillna(0.0)
    oppmap = tg[["gid", "team", "pts", "reb", "ast"]].rename(
        columns={"team": "opp", "pts": "opp_pts", "reb": "opp_reb", "ast": "opp_ast"})
    tg = tg.merge(oppmap, on=["gid", "opp"], how="left")
    tg = tg.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    tspecs = [("own_pace10", "pace_est"), ("own_poss10", "poss"), ("own_tmin10", "tmin"),
              ("own_pts10", "pts"), ("own_pts_allowed10", "opp_pts"),
              ("own_ast10", "ast"), ("own_ast_allowed10", "opp_ast"),
              ("own_reb10", "reb"), ("own_reb_allowed10", "opp_reb"),
              ("own_fga10", "fga"), ("own_fgm10", "fgm"), ("own_fta10", "fta"),
              ("own_ftm10", "ftm"), ("own_tpm10", "tpm"), ("own_tpa10", "tpa")]
    for out_c, src in tspecs:
        s = pd.to_numeric(tg[src], errors="coerce")
        tg[out_c] = s.groupby(tg["team"], sort=False).transform(
            lambda x: x.shift(1).rolling(10, min_periods=3).mean()).to_numpy()
    tcols = ["gid", "team"] + [c for c, _ in tspecs]
    tt = tg[tcols].copy()
    opp_tt = tt.rename(columns={"team": "opp", **{c: c.replace("own_", "opp_") for c in tcols[2:]}})

    nf = F550.build_features(pg_all, tg_all)[0].copy()
    nf["gid"] = nf["gid"].astype(str)
    nf["pid"] = nf["pid"].astype(str)
    for c in list(tt.columns) + list(opp_tt.columns):
        if c in nf.columns and c not in ("gid", "team", "opp"):
            nf = nf.drop(columns=[c])
    nf = nf.merge(pst, on=["gid", "pid"], how="left")
    nf = nf.merge(tt, on=["gid", "team"], how="left")
    nf = nf.merge(opp_tt, on=["gid", "opp"], how="left")
    nf["date_et"] = nf["date_et"].astype(str)
    for c in nf.columns:
        if c not in ("gid", "pid", "date_et", "season", "team", "opp", "posg", "name", "nn"):
            nf[c] = pd.to_numeric(nf[c], errors="coerce")
    nf["non3"] = nf["pts"] - 3.0 * nf["tpm"]
    nf = nf[(nf["played"].fillna(0) == 1) & (nf["p_n_prior"] >= 3)].copy()
    need = ["p_pts", "p_reb", "p_ast", "p_tpm", "p_min", "p_non3",
            "p_usg_share", "p_ast_share", "p_reb_share", "p_pts_share", "p_min_share",
            "own_pts10", "own_ast10", "own_reb10", "own_fga10", "own_fgm10",
            "own_pace10", "own_poss10"]
    nf = nf.dropna(subset=need).reset_index(drop=True)
    log(f"ext features rows={len(nf):,} seasons={nf['season'].value_counts().to_dict()}")
    return nf


def pair_row(fam, ga, gb, with_ask=False):
    yA, yB = float(ga["y"]), float(gb["y"])
    rec = {
        "family": fam, "gid": str(ga["gid"]), "date": str(ga["date"]), "season": str(ga["season"]),
        "team": str(ga["team"]), "opp": str(ga.get("opp", "")),
        "A_pid": str(ga["pid"]), "B_pid": str(gb["pid"]),
        "A_player": str(ga.get("player", "")), "B_player": str(gb.get("player", "")),
        "A_market": str(ga["market"]), "B_market": str(gb["market"]),
        "A_line": float(ga["line"]), "B_line": float(gb["line"]),
        "pA_mkt": float(np.clip(ga["p_mkt"], 1e-4, 1 - 1e-4)),
        "pB_mkt": float(np.clip(gb["p_mkt"], 1e-4, 1 - 1e-4)),
        "yA": yA, "yB": yB, "y": yA * yB,
        "p_B1": float(np.clip(ga["p_mkt"], 1e-4, 1 - 1e-4) * np.clip(gb["p_mkt"], 1e-4, 1 - 1e-4)),
    }
    if with_ask:
        rec.update({
            "A_ticker": str(ga.get("ticker", "")), "B_ticker": str(gb.get("ticker", "")),
            "askA": float(ga.get("ask", np.nan)), "askB": float(gb.get("ask", np.nan)),
            "bidA": float(ga.get("bid", np.nan)), "bidB": float(gb.get("bid", np.nan)),
            "no_askA": float(ga.get("no_ask", np.nan)), "no_askB": float(gb.get("no_ask", np.nan)),
        })
    return rec


def build_hist_pairs(hist):
    rows = []
    for gid, lg in hist.groupby("gid", sort=False):
        lg = lg.reset_index(drop=True)
        for fam, ia, ib in F587.nba_select_pairs(lg):
            if fam in FAMILIES:
                rows.append(pair_row(fam, lg.loc[ia], lg.loc[ib]))
    return pd.DataFrame(rows)


def build_f3_main_pairs(f3):
    rows = []
    for gid, lg in f3.groupby("gid", sort=False):
        lg = lg.reset_index(drop=True)
        for fam, ia, ib in F587.nba_select_pairs(lg):
            if fam in FAMILIES:
                rows.append(pair_row(fam, lg.loc[ia], lg.loc[ib], with_ask=True))
    return pd.DataFrame(rows)


def load_f3_entries(pg_raw, nf):
    res, res_counts = F587.load_results_map()
    res_df = pd.DataFrame({"ticker": list(res.keys()), "y": list(res.values())})
    con = F587.duckdb.connect()
    con.register("res", res_df)
    q = f"""
        WITH q AS (
            SELECT q.ticker, q.side, q.series, q.line, q.player, q.team, q.game_key, q.game_id,
                   q.snapshot_ts_utc, q.game_start_utc, q.minutes_to_tip,
                   q.bid, q.ask, q.yes_bid, q.yes_ask, q.no_bid, q.no_ask, q.injury_status, res.y,
                   ROW_NUMBER() OVER (PARTITION BY q.ticker, q.side
                       ORDER BY abs(q.minutes_to_tip - 60), CAST(q.snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
            WHERE q.sport = 'NBA' AND q.series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
              AND q.side = 'yes' AND q.pregame AND q.ask_valid
              AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
              AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
              AND q.minutes_to_tip > 5 AND q.minutes_to_tip < 400
              AND q.game_start_utc IS NOT NULL
        )
        SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """
    entry = con.sql(q).fetchdf()
    con.close()
    entry["date"] = pd.to_datetime(entry["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    entry = entry[(entry["date"] >= "2026-12-01") & (entry["date"] <= "2026-12-31") &
                  ~entry["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    entry["mid"] = 0.5 * (pd.to_numeric(entry["bid"], errors="coerce") + pd.to_numeric(entry["ask"], errors="coerce"))
    entry["d50"] = (entry["mid"] - 0.5).abs()
    entry["team"] = entry["team"].fillna("").astype(str)
    entry["player"] = entry["player"].fillna("").astype(str)
    entry = entry.sort_values(["date", "game_key", "series", "player", "team", "d50", "line", "ticker"])
    entry["rk"] = entry.groupby(["date", "game_key", "series", "player", "team"]).cumcount() + 1
    entry["market"] = entry["series"].map(F587.NBA_SERIES)
    pg = pg_raw.copy()
    pg["nn"] = pg["name"].fillna("").map(F550.norm_name)
    pg["gid"] = pg["gid"].astype(str)
    pg["pid"] = pg["pid"].astype(str)
    by_gid, by_date = {}, {}
    for r in pg.itertuples(index=False):
        by_gid.setdefault((str(r.gid), str(r.nn)), r)
        by_date.setdefault((str(r.date_et), str(r.nn)), r)
    entry["nn"] = entry["player"].fillna("").map(F550.norm_name)
    rows, nu, nd = [], 0, 0
    for r in entry.itertuples(index=False):
        br = by_gid.get((str(r.game_id), str(r.nn))) or by_date.get((str(r.date), str(r.nn)))
        if br is None:
            nu += 1
            continue
        if int(float(getattr(br, "played", 0) or 0)) != 1:
            nd += 1
            continue
        rows.append({
            "ticker": str(r.ticker), "series": str(r.series), "market": str(r.market),
            "line": float(r.line), "player": str(r.player), "quote_team": str(r.team),
            "gid": str(br.gid), "date": str(r.date), "pid": str(br.pid),
            "team": str(br.team), "opp": str(br.opp), "posg": str(getattr(br, "posg", "")),
            "p_mkt": float(r.mid), "mid": float(r.mid), "ask": float(r.ask), "bid": float(r.bid),
            "no_ask": float(r.no_ask), "no_bid": float(r.no_bid), "y": float(r.y), "rk": int(r.rk),
        })
    ent = pd.DataFrame(rows)
    fcols = ["pid", "p_pts", "p_reb", "p_ast", "p_tpm", "p_min",
             "p_usg_share", "p_ast_share", "p_reb_share", "p_pts_share", "p_min_share",
             "own_pts10", "own_ast10", "own_reb10", "own_fga10", "own_fgm10", "own_pace10"]
    nf_sub = nf[["gid"] + fcols].drop_duplicates(["gid", "pid"])
    if len(ent):
        ent = ent.merge(nf_sub, on=["gid", "pid"], how="left")
        ent = ent.dropna(subset=["p_pts", "p_reb", "p_ast", "p_tpm", "p_min"]).reset_index(drop=True)
        ent["season"] = "2026-27"
    print_df = {"entry_rows_pre_box": int(len(entry)), "entry_unmatched_box": nu, "entry_dnp_excluded": nd,
                "entries_matched": int(len(ent)), "main_entries": int((ent["rk"] == 1).sum()) if len(ent) else 0,
                "alt_entries": int((ent["rk"] >= 2).sum()) if len(ent) else 0,
                "entry_dates": int(ent["date"].nunique()) if len(ent) else 0,
                "alt_dates": int(ent.loc[ent["rk"] >= 2, "date"].nunique()) if len(ent) else 0}
    return ent, print_df


def augment_f3_main(f3_main, entries):
    m = entries[entries["rk"] == 1][["ticker", "ask", "no_ask", "bid", "mid", "p_mkt", "y"]].copy()
    for c in ["ask", "no_ask", "bid", "mid", "p_mkt", "y"]:
        m[c] = pd.to_numeric(m[c], errors="coerce")
    m["ticker"] = m["ticker"].astype(str)
    ma = m.rename(columns={"ask": "askA_e", "no_ask": "no_askA_e", "bid": "bidA_e",
                           "mid": "midA_e", "p_mkt": "pA_e", "y": "yA_e"})
    mb = m.rename(columns={"ask": "askB_e", "no_ask": "no_askB_e", "bid": "bidB_e",
                           "mid": "midB_e", "p_mkt": "pB_e", "y": "yB_e"})
    f3 = f3_main.copy()
    f3["A_ticker"] = f3["A_ticker"].astype(str)
    f3["B_ticker"] = f3["B_ticker"].astype(str)
    f3 = f3.merge(ma, left_on="A_ticker", right_on="ticker", how="left").drop(columns=["ticker"])
    f3 = f3.merge(mb, left_on="B_ticker", right_on="ticker", how="left").drop(columns=["ticker"])
    f3["askA"] = pd.to_numeric(f3["askA"], errors="coerce").fillna(f3["askA_e"])
    f3["askB"] = pd.to_numeric(f3["askB"], errors="coerce").fillna(f3["askB_e"])
    f3["no_askA"] = f3["no_askA_e"]
    f3["no_askB"] = f3["no_askB_e"]
    f3["alt_flag"] = False
    log(f"F3 main pairs augmented n={len(f3):,} no_askA nonnull={f3['no_askA'].notna().mean():.4f}")
    return f3


def build_alt_pairs(entries):
    allowed = {(1, 2), (2, 1), (2, 2), (2, 3), (3, 2)}
    fam_pairs = [("same_pts_reb_oo", "pts", "reb"), ("same_pts_ast_oo", "pts", "ast")]
    rows = []
    ent = entries.copy()
    ent["gid"] = ent["gid"].astype(str)
    ent["pid"] = ent["pid"].astype(str)
    for (date, gid, pid), g in ent.groupby(["date", "gid", "pid"], sort=False):
        by_m = {}
        for r in g.itertuples(index=False):
            by_m.setdefault(str(r.market), {}).setdefault(int(r.rk), []).append(r)
        for fam, ma, mb in fam_pairs:
            pa, pb = by_m.get(ma, {}), by_m.get(mb, {})
            if not pa or not pb:
                continue
            for (ra, rb) in allowed:
                for a in pa.get(ra, []):
                    for b in pb.get(rb, []):
                        if str(a.ticker) == str(b.ticker):
                            continue
                        yA, yB = float(a.y), float(b.y)
                        rows.append({
                            "family": fam, "gid": gid, "date": str(date), "season": "2026-27",
                            "team": str(a.team), "opp": str(a.opp),
                            "A_pid": str(a.pid), "B_pid": str(b.pid),
                            "A_player": str(a.player), "B_player": str(b.player),
                            "A_market": str(a.market), "B_market": str(b.market),
                            "A_line": float(a.line), "B_line": float(b.line),
                            "pA_mkt": float(a.p_mkt), "pB_mkt": float(b.p_mkt),
                            "yA": yA, "yB": yB, "y": yA * yB,
                            "p_B1": float(a.p_mkt) * float(b.p_mkt),
                            "askA": float(a.ask), "askB": float(b.ask),
                            "no_askA": float(a.no_ask), "no_askB": float(b.no_ask),
                            "A_ticker": str(a.ticker), "B_ticker": str(b.ticker),
                            "alt_flag": True, "rkA": int(ra), "rkB": int(rb),
                        })
    df = pd.DataFrame(rows)
    if len(df):
        df = df[(df["askA"] > 0) & (df["askA"] < 1) & (df["askB"] > 0) & (df["askB"] < 1)]
        df = df.drop_duplicates(["A_ticker", "B_ticker"]).reset_index(drop=True)
    log(f"F3 alt pairs n={len(df):,} dates={df['date'].nunique() if len(df) else 0} fams={df['family'].value_counts().to_dict() if len(df) else {}}")
    return df


def attach_pair_features(pairs, nf):
    p = pairs.copy()
    p["gid"] = p["gid"].astype(str)
    p["A_pid"] = p["A_pid"].astype(str)
    p["B_pid"] = p["B_pid"].astype(str)
    cols = ["gid", "pid", "team", "opp", "posg", "pts", "reb", "ast", "tpm", "min", "fga", "fgm", "fta", "ftm", "tpa", "tov",
            "p_pts", "p_reb", "p_ast", "p_tpm", "p_min", "p_non3",
            "p_pts_sd", "p_reb_sd", "p_ast_sd", "p_tpm_sd", "p_min_sd",
            "p_usg_share", "p_ast_share", "p_reb_share", "p_pts_share", "p_min_share", "p_miss_share",
            "p_fga", "p_fgm", "p_fta", "p_ftm", "p_tov", "p_played_rate",
            "own_pts10", "own_pts_allowed10", "own_ast10", "own_ast_allowed10", "own_reb10", "own_reb_allowed10",
            "own_fga10", "own_fgm10", "own_fta10", "own_ftm10", "own_tpm10", "own_tpa10",
            "own_pace10", "own_poss10", "own_tmin10",
            "opp_pts10", "opp_pts_allowed10", "opp_ast10", "opp_ast_allowed10", "opp_reb10", "opp_reb_allowed10",
            "opp_fga10", "opp_fgm10", "opp_fta10", "opp_ftm10", "opp_tpm10", "opp_tpa10",
            "opp_pace10", "opp_poss10"]
    cols = [c for c in cols if c in nf.columns]
    nf_sub = nf[cols].copy()
    nf_sub = nf_sub.drop_duplicates(["gid", "pid"])
    aa = nf_sub.rename(columns={"pid": "A_pid", **{c: "A_" + c for c in cols if c not in ("gid", "pid", "A_pid")}})
    bb = nf_sub.rename(columns={"pid": "B_pid", **{c: "B_" + c for c in cols if c not in ("gid", "pid", "B_pid")}})
    p = p.merge(aa, on=["gid", "A_pid"], how="left")
    p = p.merge(bb, on=["gid", "B_pid"], how="left")
    # fill B_ from A_ for same-player pairs if missing
    for c in cols:
        if c in ("gid", "pid", "team", "opp", "posg"):
            continue
        if f"A_{c}" in p and f"B_{c}" in p:
            p[f"B_{c}"] = p[f"B_{c}"].fillna(p[f"A_{c}"])
    return p


def nb2_p0(mu, r):
    mu = np.clip(np.asarray(mu, float), 1e-4, None)
    r = np.clip(np.asarray(r, float), 0.2, 100)
    return (r / (r + mu)) ** r


def estimate_disp(x, mu):
    x = np.asarray(x, float)
    mu = np.clip(np.asarray(mu, float), 1e-3, None)
    ok = np.isfinite(x) & np.isfinite(mu)
    x, mu = x[ok], mu[ok]
    if len(x) < 10:
        return 10.0, 0.0
    a = mu ** 2
    b = (x - mu) ** 2 - mu
    r = float(np.clip(np.sum(a * a) / max(np.sum(a * b), 1e-9), 0.4, 50))
    p0_emp = float(np.mean(x == 0))
    p0_nb = float(np.mean(nb2_p0(mu, r)))
    pi0 = float(np.clip((p0_emp - p0_nb) / max(1 - p0_nb, 1e-6), 0.0, 0.45))
    return r, pi0


def family_taus(nf, train_seasons):
    s = nf[nf["season"].isin(train_seasons)].copy()
    for c in ["pts", "tpm", "non3", "reb", "ast"]:
        s["z_" + c] = (s[c] - s["p_" + c]) / s["p_" + c + "_sd"].clip(lower=0.5)
    out = {}
    def sp(a, b):
        z = np.isfinite(a) & np.isfinite(b)
        if z.sum() < 50:
            return 0.0
        return float(spearmanr(a[z], b[z]).statistic)
    out["same_pts_reb_oo"] = sp(s["z_pts"].to_numpy(float), s["z_reb"].to_numpy(float))
    out["same_pts_ast_oo"] = sp(s["z_pts"].to_numpy(float), s["z_ast"].to_numpy(float))
    return out


def structural_variance_decomp(nf, train_seasons):
    """Team-budget vs player-share variance and correlation terms on training box rows."""
    s = nf[nf["season"].isin(train_seasons)].copy()
    # team game totals from player rows
    tg = s.groupby(["gid", "team"], as_index=False).agg(
        team_pts=("pts", "sum"), team_ast=("ast", "sum"), team_reb=("reb", "sum"), team_min=("min", "sum"))
    s = s.merge(tg, on=["gid", "team"], how="left")
    out = {}
    for stat in ["pts", "ast", "reb"]:
        x = np.log(s[stat].to_numpy(float) + 0.5)
        tx = np.log(s["team_" + stat].to_numpy(float) + 0.5)
        share = x - tx
        out[stat] = {"var_log": float(np.var(x)), "var_team_log": float(np.var(tx)),
                     "var_share_log": float(np.var(share)),
                     "cov_team_share": float(np.cov(tx, share, ddof=0)[0, 1]) if len(x) > 1 else 0.0}
    # team game correlations
    tg2 = s.drop_duplicates(["gid", "team"])[["gid", "team", "team_pts", "team_ast", "team_reb"]]
    lt = np.log(tg2[["team_pts", "team_ast", "team_reb"]].to_numpy(float) + 0.5)
    ct = np.corrcoef(lt.T)
    out["rho_budget_pts_ast"] = float(ct[0, 1])
    out["rho_budget_pts_reb"] = float(ct[0, 2])
    # player share correlations (log shares)
    sh = {}
    for stat in ["pts", "ast", "reb"]:
        sh[stat] = np.log(s[stat].to_numpy(float) + 0.5) - np.log(s["team_" + stat].to_numpy(float) + 0.5)
    out["rho_share_pts_ast"] = float(np.corrcoef(sh["pts"], sh["ast"])[0, 1])
    out["rho_share_pts_reb"] = float(np.corrcoef(sh["pts"], sh["reb"])[0, 1])
    # minutes hazard stats
    lmin = np.log(s["min"].to_numpy(float) + 1.0)
    lpm = np.log(s["p_min"].to_numpy(float) + 1.0)
    zmin = lmin - lpm
    out["var_min_resid_log"] = float(np.var(zmin))
    out["corr_min_pts_share"] = float(np.corrcoef(zmin, sh["pts"])[0, 1])
    out["corr_min_ast_share"] = float(np.corrcoef(zmin, sh["ast"])[0, 1])
    out["corr_min_reb_share"] = float(np.corrcoef(zmin, sh["reb"])[0, 1])
    # structural correlations from exact covariance decomposition (total log covariance)
    for a, b, fam in [("pts", "ast", "same_pts_ast_oo"), ("pts", "reb", "same_pts_reb_oo")]:
        xa = np.log(s[a].to_numpy(float) + 0.5); xb = np.log(s[b].to_numpy(float) + 0.5)
        ta = np.log(s["team_" + a].to_numpy(float) + 0.5); tb = np.log(s["team_" + b].to_numpy(float) + 0.5)
        sa, sb = xa - ta, xb - tb
        cov_t = np.cov(ta, tb, ddof=0)[0, 1]
        cov_s = np.cov(sa, sb, ddof=0)[0, 1]
        cov_cross1 = np.cov(ta, sb, ddof=0)[0, 1]
        cov_cross2 = np.cov(sa, tb, ddof=0)[0, 1]
        vtot_a, vtot_b = np.var(xa), np.var(xb)
        out[f"{fam}_cov_terms"] = {"team": float(cov_t), "share": float(cov_s),
                                   "cross_ts": float(cov_cross1), "cross_st": float(cov_cross2),
                                   "total": float(cov_t + cov_s + cov_cross1 + cov_cross2),
                                   "pearson_log": float(np.corrcoef(xa, xb)[0, 1])}
        # shared-only structural correlation ignoring cross terms
        num = cov_t + cov_s
        out[f"{fam}_rho_struct_shared"] = float(num / np.sqrt(max(vtot_a * vtot_b, 1e-12)))
    return out


def cop_param(tau, kind):
    tau = float(np.clip(tau, -0.8, 0.8)) if np.isfinite(tau) else 0.0
    if kind == "indep":
        return 0.0
    if kind == "gauss":
        return float(np.clip(np.sin(np.pi * tau / 2.0), -0.85, 0.85))
    if kind in ("t4", "t8"):
        df = 4.0 if kind == "t4" else 8.0
        rho = float(np.clip(np.sin(np.pi * tau / 2.0), -0.85, 0.85))
        return (df, rho)
    if kind == "gumbel":
        return float(1.0 / (1.0 - tau)) if tau > 0 else 1.0
    return 0.0


def copula_uniform_grid(kind, tau_or_param, M=32):
    """Conditional-quantile grid (M x M) with exact marginal uniform nodes.
    Returns uA (M), uB_cond (M, M) with w_j=(j+0.5)/M."""
    uA = (np.arange(M) + 0.5) / M
    w = (np.arange(M) + 0.5) / M
    if kind == "indep":
        uB = np.broadcast_to(w[None, :], (M, M)).copy()
        return uA, uB
    if kind == "gauss":
        rho = float(cop_param(tau_or_param, "gauss")) if not isinstance(tau_or_param, tuple) else float(tau_or_param[1])
        a = ndtri(uA)[:, None]
        b = ndtri(w)[None, :]
        zB = rho * a + np.sqrt(max(1.0 - rho * rho, 1e-8)) * b
        uB = ndtr(zB)
        return uA, uB
    if kind in ("t4", "t8"):
        df = 4.0 if kind == "t4" else 8.0
        rho = float(cop_param(tau_or_param, kind)[1]) if not isinstance(tau_or_param, tuple) else float(tau_or_param[1])
        rho = float(np.clip(rho, -0.85, 0.85))
        tA = stdtrit(df, np.clip(uA, 1e-8, 1 - 1e-8))
        w_t = stdtrit(df + 1.0, np.clip(w, 1e-8, 1 - 1e-8))
        scale = np.sqrt((df + tA[:, None] ** 2) * (1.0 - rho * rho) / (df + 1.0))
        tB = rho * tA[:, None] + scale * w_t[None, :]
        uB = stdtr(df, tB)
        return uA, np.clip(uB, 1e-9, 1 - 1e-9)
    if kind == "gumbel":
        th = float(tau_or_param) if not isinstance(tau_or_param, tuple) else float(tau_or_param)
        th = max(th, 1.0)
        # conditional CDF of V given U via bivariate Gumbel; invert by bisection
        ua = np.clip(uA, 1e-8, 1 - 1e-8)
        # C(u,v)=exp(-(A_u + A_v)^(1/th)), A_u=(-ln u)^th
        Au = (-np.log(ua)) ** th
        v = np.clip(np.broadcast_to(w[None, :], (M, M)).copy(), 1e-9, 1 - 1e-9)
        lo = np.full((M, M), 1e-10); hi = np.ones((M, M)) - 1e-10
        # conditional CDF P(V<=v|U<=u)? We need conditional copula C(v|u) = dC/du.
        # dC/du = C * (A_u+A_v)^(1/th - 1) * A_u^(1-1/th) / u
        for _ in range(48):
            mid = 0.5 * (lo + hi)
            Av = (-np.log(mid)) ** th
            S = Au[:, None] + Av
            C = np.exp(-(S) ** (1.0 / th))
            dC = C * (S ** (1.0 / th - 1.0)) * (Au[:, None] ** (1.0 - 1.0 / th)) / ua[:, None]
            # CDF of V|U = dC/du evaluated at v=mid should equal w target
            too = dC < w[None, :]
            # dC/du increasing in v
            lo = np.where(too, mid, lo)
            hi = np.where(too, hi, mid)
        uB = 0.5 * (lo + hi)
        # fix boundary
        uB = np.clip(uB, 1e-8, 1 - 1e-8)
        return uA, uB
    raise ValueError(kind)


def cop_surv(u, v, kind="gauss", param=0.0):
    # copy of FBQ-623 cop_surv for baseline binary copula (uses exact integration)
    u = np.clip(np.asarray(u, float), 0.0, 1.0)
    v = np.clip(np.asarray(v, float), 0.0, 1.0)
    shape = np.broadcast_shapes(u.shape, v.shape)
    u = np.broadcast_to(u, shape); v = np.broadcast_to(v, shape)
    if kind == "indep":
        return np.clip((1.0 - u) * (1.0 - v), 0.0, 1.0)
    out = np.zeros(shape, float)
    out = np.where(v <= 0, 1.0 - u, out)
    out = np.where(u <= 0, 1.0 - v, out)
    out = np.where((u >= 1) | (v >= 1), 0.0, out)
    act = (u > 0) & (v > 0) & (u < 1) & (v < 1)
    if not np.any(act):
        return out
    ua = u[act].ravel(); va = v[act].ravel()
    if kind == "gumbel":
        th = max(float(param), 1.0)
        lu = -np.log(np.clip(ua, 1e-12, 1.0 - 1e-12)); lv = -np.log(np.clip(va, 1e-12, 1.0 - 1e-12))
        C = np.exp(-(lu ** th + lv ** th) ** (1.0 / th))
        D = 1.0 - ua - va + C
    elif kind == "gauss":
        rho = float(np.clip(param, -0.85, 0.85))
        a = ndtri(np.clip(ua, 1e-12, 1.0 - 1e-12)); b = ndtri(np.clip(va, 1e-12, 1.0 - 1e-12))
        s = np.sqrt(max(1.0 - rho * rho, 1e-8))
        L = 10.0
        GL_T, GL_W = np.polynomial.legendre.leggauss(28)
        GL_T = 0.5 * (GL_T + 1.0); GL_W = 0.5 * GL_W
        z = a[:, None] + L * GL_T[None, :]
        integ = np.exp(-0.5 * z * z) / np.sqrt(2.0 * np.pi) * ndtr((rho * z - b[:, None]) / s)
        D = L * (integ @ GL_W)
    else:
        df, rho = float(param[0]), float(param[1])
        rho = float(np.clip(rho, -0.85, 0.85))
        a = stdtrit(df, np.clip(ua, 1e-12, 1.0 - 1e-12))
        b = stdtrit(df, np.clip(va, 1e-12, 1.0 - 1e-12))
        L = 16.0
        GL_T, GL_W = np.polynomial.legendre.leggauss(28)
        GL_T = 0.5 * (GL_T + 1.0); GL_W = 0.5 * GL_W
        x = a[:, None] + L * GL_T[None, :]
        cst = np.exp(gammaln((df + 1.0) / 2.0) - gammaln(df / 2.0)) / np.sqrt(df * np.pi)
        pdf = cst * (1.0 + x * x / df) ** (-(df + 1.0) / 2.0)
        scale = np.sqrt((df + x * x) * (1.0 - rho * rho) / (df + 1.0))
        cond = stdtr(df + 1.0, (rho * x - b[:, None]) / np.maximum(scale, 1e-8))
        D = L * ((pdf * cond) @ GL_W)
    out[act] = np.clip(D, 0.0, 1.0)
    return out


def solve_share_gamma(target_p, pi0, mu_team, r, m, H1, M, lo=1e-4, hi=0.999, iters=34):
    """Solve share s so (1-pi0)*mean_q gammainc(m, s*mu_team*H1_q) = target_p."""
    target_p = np.clip(np.asarray(target_p, float), 1e-6, 1.0 - 1e-6)
    N = len(target_p)
    pi_eff = np.clip(np.asarray(pi0, float), 0.0, 0.45)
    # ensure target feasible under zero inflation
    max_tail = (1.0 - pi_eff)
    target_adj = np.minimum(target_p, max_tail * 0.9995)
    target_adj = np.clip(target_adj / np.maximum(1.0 - pi_eff, 1e-6), 1e-6, 1.0 - 1e-6)
    mu_team = np.clip(np.asarray(mu_team, float), 1.0, 250.0)
    m = np.asarray(m, int)
    H1 = np.asarray(H1, float)[None, :]
    lo_a = np.full(N, lo); hi_a = np.full(N, hi)
    for _ in range(iters):
        mid = 0.5 * (lo_a + hi_a)
        lam = mid[:, None] * mu_team[:, None] * H1
        tail = gammainc(m[:, None], lam).mean(axis=1)
        too = tail < target_adj
        lo_a = np.where(too, mid, lo_a)
        hi_a = np.where(too, hi_a, mid)
    s = 0.5 * (lo_a + hi_a)
    lam = s[:, None] * mu_team[:, None] * H1
    tail = (1.0 - pi_eff) * gammainc(m[:, None], lam).mean(axis=1)
    return s, tail


def predict_structural(pairs, fold_params, kind="gauss", M=32):
    """Return yy, nn probabilities + calibration audit for pairs."""
    N = len(pairs)
    disp = fold_params["disp"]
    taus = fold_params["tau"]
    yyb = np.zeros(N)
    audit = []
    # process per family
    for fam in FAMILIES:
        msk = (pairs["family"].astype(str) == fam).to_numpy()
        if msk.sum() == 0:
            continue
        sub = pairs.loc[msk].reset_index(drop=True)
        n = len(sub)
        # stat A = pts, stat B = ast or reb
        statB = "ast" if fam == "same_pts_ast_oo" else "reb"
        rA, piA = disp["pts"]["r"], disp["pts"]["pi0"]
        rB, piB = disp[statB]["r"], disp[statB]["pi0"]
        # team budgets
        muT = np.clip(0.65 * sub["A_own_pts10"].to_numpy(float) + 0.35 * sub["A_opp_pts_allowed10"].to_numpy(float), 75.0, 145.0)
        pace = np.clip(0.5 * (sub["A_own_pace10"].to_numpy(float) + sub["A_opp_pace10"].to_numpy(float)) /
                       np.maximum(sub["A_own_pace10"].to_numpy(float), 1.0), 0.85, 1.15)
        if statB == "ast":
            muB = np.clip((0.7 * sub["A_own_ast10"].to_numpy(float) +
                           0.3 * sub["A_opp_ast_allowed10"].to_numpy(float)) * pace, 14.0, 45.0)
        else:
            opp_miss = (sub["A_opp_fga10"].to_numpy(float) - sub["A_opp_fgm10"].to_numpy(float)) / np.maximum(sub["A_opp_fga10"].to_numpy(float), 1.0)
            muB = np.clip((0.7 * sub["A_own_reb10"].to_numpy(float) +
                           0.3 * sub["A_opp_reb_allowed10"].to_numpy(float)) * pace *
                          (0.5 + 0.5 * np.clip(opp_miss, 0.25, 0.75) / 0.53), 25.0, 65.0)
        mA = np.floor(sub["A_line"].to_numpy(float)).astype(int) + 1
        mB = np.floor(sub["B_line"].to_numpy(float)).astype(int) + 1
        pA_t = sub["pA_mkt"].to_numpy(float)
        pB_t = sub["pB_mkt"].to_numpy(float)
        tau = taus.get(fam, 0.0)
        param = cop_param(tau, kind)
        uA, uB = copula_uniform_grid(kind, param, M=M)
        # Gamma frailty quantile maps: marginal quantile grid for calibration, joint grid for dependence
        u_marg = (np.arange(M) + 0.5) / M
        HA1 = gamma_dist.ppf(np.clip(u_marg, 1e-9, 1 - 1e-9), a=rA, scale=1.0 / rA)
        HB1 = gamma_dist.ppf(np.clip(u_marg, 1e-9, 1 - 1e-9), a=rB, scale=1.0 / rB)
        # calibrate shares/marginal means
        sA, tailA = solve_share_gamma(pA_t, np.full(n, piA), muT, rA, mA, HA1, M)
        sB, tailB = solve_share_gamma(pB_t, np.full(n, piB), muB, rB, mB, HB1, M)
        muA = sA * muT
        muB_ = sB * muB
        # joint: mean over M x M grid of gammainc(mA, muA*HA_grid) * gammainc(mB, muB*HB_grid)
        HA2 = gamma_dist.ppf(np.clip(uA, 1e-9, 1 - 1e-9), a=rA, scale=1.0 / rA)[:, None]  # (M,1)
        HB2 = gamma_dist.ppf(np.clip(uB, 1e-9, 1 - 1e-9), a=rB, scale=1.0 / rB)       # (M,M)
        # evaluate chunked
        yy = np.empty(n)
        Bchunk = 2000
        for st in range(0, n, Bchunk):
            en = min(st + Bchunk, n)
            lamA = muA[st:en, None, None] * HA2[None, :, :]       # (b,M,1)
            lamB = muB_[st:en, None, None] * HB2[None, :, :]      # (b,M,M)
            ta = gammainc(mA[st:en, None, None], lamA)
            tb = gammainc(mB[st:en, None, None], lamB)
            yy[st:en] = (ta * tb).mean(axis=(1, 2))
        yy = (1.0 - piA) * (1.0 - piB) * yy
        yy = np.clip(yy, 1e-6, 1 - 1e-6)
        yyb[msk] = yy
        audit.append({"family": fam, "n": int(n),
                      "max_abs_tailA_mkt": float(np.max(np.abs(tailA - pA_t))),
                      "max_abs_tailB_mkt": float(np.max(np.abs(tailB - pB_t))),
                      "shareA_min": float(sA.min()), "shareA_med": float(np.median(sA)), "shareA_max": float(sA.max()),
                      "shareB_min": float(sB.min()), "shareB_med": float(np.median(sB)), "shareB_max": float(sB.max())})
    # NN via inclusion-exclusion with market marginals (calibrated)
    pA = pairs["pA_mkt"].to_numpy(float); pB = pairs["pB_mkt"].to_numpy(float)
    nnb = np.clip(1.0 - pA - pB + yyb, 1e-6, 1 - 1e-6)
    return yyb, nnb, audit


def main():
    cache = HERE / "_fbq668_probe_cache.pkl"
    if cache.exists():
        import pickle
        pf = pickle.load(open(cache, "rb"))
        nf, hist, hist_pairs, f3_main, f3_alt = pf["nf"], pf["hist"], pf["hist_pairs"], pf["f3_main"], pf["f3_alt"]
        log("loaded probe cache")
    else:
        pg_all, tg_all, pg_raw = F550.load_combined_box()
        nf = build_ext_features(pg_all, tg_all)
        hist, hist_audit = F587.load_nba_hist_legs(nf)
        f3_legs, f3_cov = F587.load_nba_f3_legs(nf, pg_raw)
        entries, entry_cov = load_f3_entries(pg_raw, nf)
        hist_pairs = build_hist_pairs(hist)
        f3_main = build_f3_main_pairs(f3_legs)
        f3_main = augment_f3_main(f3_main, entries)
        f3_alt = build_alt_pairs(entries)
        hist_pairs = attach_pair_features(hist_pairs, nf)
        f3_main = attach_pair_features(f3_main, nf)
        f3_alt = attach_pair_features(f3_alt, nf)
        import pickle
        pickle.dump({"nf": nf, "hist": hist, "hist_pairs": hist_pairs, "f3_main": f3_main, "f3_alt": f3_alt},
                    open(cache, "wb"))
    log(f"hist pairs after features n={len(hist_pairs):,} null p_pts={hist_pairs['A_p_pts'].isna().sum()}")
    log(f"f3 main after features n={len(f3_main):,} null p_pts={f3_main['A_p_pts'].isna().sum()}")
    log(f"f3 alt after features n={len(f3_alt):,} null p_pts={f3_alt['A_p_pts'].isna().sum()}")
    hist_pairs = hist_pairs.dropna(subset=["A_p_pts", "A_p_ast", "A_p_reb"]).reset_index(drop=True)
    f3_main = f3_main.dropna(subset=["A_p_pts", "A_p_ast", "A_p_reb"]).reset_index(drop=True)
    f3_alt = f3_alt.dropna(subset=["A_p_pts", "A_p_ast", "A_p_reb"]).reset_index(drop=True)
    # dispersion per fold (use hist legs market-specific rows as FBQ-623)
    stat_map = {"pts": ("pts", "p_pts"), "ast": ("ast", "p_ast"), "reb": ("reb", "p_reb")}
    hl = hist[["gid", "pid", "market", "season"]].drop_duplicates().copy()
    hl["gid"] = hl["gid"].astype(str); hl["pid"] = hl["pid"].astype(str)
    la = hl.merge(nf[["gid", "pid", "season", "pts", "ast", "reb", "p_pts", "p_ast", "p_reb"]],
                  on=["gid", "pid", "season"], how="left")
    fold_specs = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26"),
                  ("F3", ["2023-24", "2024-25", "2025-26"], "f3")]
    for fold, train_seasons, test_name in fold_specs:
        tr = la[la["season"].isin(train_seasons)]
        disp = {}
        for st, (xc, mc) in stat_map.items():
            sel = tr[tr["market"] == st]
            r, pi0 = estimate_disp(sel[xc].values, sel[mc].values)
            disp[st] = {"r": r, "pi0": pi0, "n": int(sel[xc].notna().sum())}
        taus = family_taus(nf, train_seasons)
        vd = structural_variance_decomp(nf, train_seasons)
        log(f"{fold} disp={ {k: (round(v['r'],2), round(v['pi0'],4)) for k,v in disp.items()} } tau={ {k: round(v,3) for k,v in taus.items()} }")
        log(f"{fold} vd team/share var: pts={vd['pts']['var_team_log']:.3f}/{vd['pts']['var_share_log']:.3f} "
            f"ast={vd['ast']['var_team_log']:.3f}/{vd['ast']['var_share_log']:.3f} "
            f"reb={vd['reb']['var_team_log']:.3f}/{vd['reb']['var_share_log']:.3f}; "
            f"rho_budget={vd['rho_budget_pts_ast']:.3f}/{vd['rho_budget_pts_reb']:.3f} "
            f"rho_share={vd['rho_share_pts_ast']:.3f}/{vd['rho_share_pts_reb']:.3f} "
            f"min_corr={vd['corr_min_pts_share']:.3f}/{vd['corr_min_reb_share']:.3f}")
        params = {"disp": disp, "tau": taus}
        if test_name == "f3":
            test_pairs = f3_main
        else:
            test_pairs = hist_pairs[hist_pairs["season"] == test_name].reset_index(drop=True)
        for fam in FAMILIES:
            sub = test_pairs[test_pairs["family"] == fam].reset_index(drop=True)
            if len(sub) < 20:
                continue
            t1 = time.time()
            y_prob, n_prob, audit = predict_structural(sub, params, "gauss", M=24)
            # baselines
            pA = sub["pA_mkt"].to_numpy(float); pB = sub["pB_mkt"].to_numpy(float)
            indep = np.clip(pA * pB, 1e-6, 1 - 1e-6)
            tau = taus.get(fam, 0.0)
            gauss_yy = np.clip(cop_surv(1.0 - pA, 1.0 - pB, "gauss", cop_param(tau, "gauss")), 1e-6, 1 - 1e-6)
            gumb_yy = np.clip(cop_surv(1.0 - pA, 1.0 - pB, "gumbel", cop_param(tau, "gumbel")), 1e-6, 1 - 1e-6)
            y = sub["y"].to_numpy(float)
            yn = (1 - sub["yA"].to_numpy(float)) * (1 - sub["yB"].to_numpy(float))
            indep_nn = np.clip((1 - pA) * (1 - pB), 1e-6, 1 - 1e-6)
            gauss_nn = np.clip((1 - pA) + (1 - pB) - 1 + gauss_yy, 1e-6, 1 - 1e-6)  # 1-pA-pB+gauss_yy
            b = lambda p, yy: float(np.mean((p - yy) ** 2))
            ll = lambda p, yy: float(np.mean(-(yy * np.log(p) + (1 - yy) * np.log(1 - p))))
            log(f"{fold} {fam} n={len(sub)} dt={time.time()-t1:.1f}s sharesA={audit[0]['shareA_med']:.3f} sharesB={audit[0]['shareB_med']:.3f} "
                f"tail_err={max(audit[0]['max_abs_tailA_mkt'], audit[0]['max_abs_tailB_mkt']):.2e}")
            log(f"   YY brier struct/gauss/indep={b(y_prob,y):.5f}/{b(gauss_yy,y):.5f}/{b(indep,y):.5f} "
                f"dBrier gauss={b(y_prob,y)-b(gauss_yy,y):+.5f} indep={b(y_prob,y)-b(indep,y):+.5f} "
                f"LL gauss={ll(y_prob,y)-ll(gauss_yy,y):+.5f}")
            log(f"   NN brier struct/gauss/indep={b(n_prob,yn):.5f}/{b(gauss_nn,yn):.5f}/{b(indep_nn,yn):.5f} "
                f"dBrier gauss={b(n_prob,yn)-b(gauss_nn,yn):+.5f} indep={b(n_prob,yn)-b(indep_nn,yn):+.5f}")
            # gumbel binary comparison
            log(f"   YY gumbel binary dBrier={b(y_prob,y)-b(gumb_yy,y):+.5f}")
    log("done probe")


if __name__ == "__main__":
    main()
