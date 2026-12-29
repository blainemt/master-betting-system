"""Leak-free NBA player-game feature builder (PPA engine).

Sources (read-only): data/nba_factors/player_features.pkl (2023-24..2025-26 box rows, players who played),
data/raw/nba_v2/summary/*.json (2026-27 ESPN summaries Oct 20 - Dec 16 2026).
Every feature is computed from games strictly BEFORE the row's game (shift(1) / prior team games).

Availability caveat: historical pregame injury reports are not on disk for 2023-26, so teammate-out pools have
two versions:
  *_known  : teammate absent this game AND already absent in the team's previous game (essentially always on the
             pregame injury report -> treated as pregame-known, used by all production variants)
  *_oracle : every absent rotation teammate (includes surprise late scratches -> mild lookahead, diagnostic only)
"""
import glob, json, bisect
import numpy as np, pandas as pd

ROOT = "/workspace/master-betting"
STATS = ["pts", "reb", "ast", "tpm"]


def _season_label(s):
    s = int(s); return f"{s}-{(s + 1) % 100:02d}"


def load_hist():
    cols = ["gid", "pid", "team", "opp", "date", "season", "home", "starter", "pos", "min", "pts", "reb", "ast",
            "tpm", "tpa", "fga", "fgm", "fta", "oreb", "dreb", "tov", "pf"]
    d = pd.read_pickle(f"{ROOT}/data/nba_factors/player_features.pkl")[cols].copy()
    d = d[d.season.isin([2023, 2024, 2025])]
    d["season"] = d.season.map(_season_label)
    return d


def _ms(x):
    try:
        a, b = x.split("-"); return float(a), float(b)
    except Exception:
        return np.nan, np.nan


def load_2026_27():
    rows = []
    for f in sorted(glob.glob(f"{ROOT}/data/raw/nba_v2/summary/*.json")):
        try:
            j = json.load(open(f))
            comp = j["header"]["competitions"][0]
            if not comp.get("status", {}).get("type", {}).get("completed"):
                continue
            if j["header"].get("season", {}).get("type") not in (2, None):
                continue
            dt = pd.Timestamp(comp["date"]).tz_convert("America/New_York").strftime("%Y-%m-%d")
            ha = {c["team"]["abbreviation"]: (1 if c["homeAway"] == "home" else 0) for c in comp["competitors"]}
            teams = list(ha)
            for t in j["boxscore"]["players"]:
                ab = t["team"]["abbreviation"]; opp = [x for x in teams if x != ab][0]
                st = t["statistics"][0]; lab = st.get("labels") or st.get("names")
                for a in st["athletes"]:
                    if a.get("didNotPlay") or not a.get("stats"):
                        continue
                    s = dict(zip(lab, a["stats"]))
                    try:
                        mn = float(s["MIN"])
                    except Exception:
                        continue
                    if mn <= 0:
                        continue
                    fgm, fga = _ms(s["FG"]); tpm, tpa = _ms(s["3PT"]); ftm, fta = _ms(s["FT"])
                    rows.append(dict(gid=int(j["header"]["id"]), pid=int(a["athlete"]["id"]), team=ab, opp=opp,
                                     date=dt, season="2026-27", home=ha[ab], starter=int(bool(a.get("starter"))),
                                     pos=(a["athlete"].get("position") or {}).get("abbreviation", "F")[:1],
                                     min=mn, pts=float(s["PTS"]), reb=float(s["REB"]), ast=float(s["AST"]),
                                     tpm=tpm, tpa=tpa, fga=fga, fgm=fgm, fta=fta, oreb=float(s["OREB"]),
                                     dreb=float(s["DREB"]), tov=float(s["TO"]), pf=float(s["PF"]),
                                     name=a["athlete"].get("displayName")))
        except Exception:
            continue
    return pd.DataFrame(rows)


def _ewm_prior(g, col, span):
    return g[col].transform(lambda x: x.shift(1).ewm(span=span, adjust=True, ignore_na=True).mean())


def build(include_2026=True):
    h = load_hist()
    parts = [h]
    names = None
    if include_2026:
        c = load_2026_27(); names = c[["pid", "name"]].drop_duplicates("pid"); parts.append(c.drop(columns="name"))
    G = pd.concat(parts, ignore_index=True)
    G["gid"] = G.gid.astype(np.int64); G["pid"] = G.pid.astype(np.int64)
    G["date"] = pd.to_datetime(G.date)
    G = G[G["min"] > 0].drop_duplicates(["gid", "pid"]).sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    G["pos"] = G.pos.fillna("F").astype(str).str[:1].replace({"P": "G", "S": "G"})
    G["usg"] = G.fga + 0.44 * G.fta + G.tov
    # ---------------- player history (strictly prior games) ----------------
    g = G.groupby("pid", sort=False)
    for s in (3, 5, 10, 20):
        G[f"min_ewm{s}"] = _ewm_prior(g, "min", s)
    G["min_last"] = g["min"].shift(1)
    G["min_trend"] = G.min_ewm3 - G.min_ewm20
    G["starter_lag"] = g["starter"].shift(1)
    G["starter_rate10"] = _ewm_prior(g, "starter", 10)
    G["n_prior"] = g.cumcount()
    G["days_since"] = (G.date - g["date"].shift(1)).dt.days
    G["pf36_ewm"] = _ewm_prior(g, "pf", 20) / G.min_ewm20.clip(lower=1) * 36
    G["min_sd10"] = g["min"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).std())
    for c in STATS + ["usg", "fga", "tpa", "fta", "oreb", "dreb"]:
        for s in (5, 20, 60):
            G[f"{c}_e{s}"] = _ewm_prior(g, c, s)
    m20 = G.min_ewm20.clip(lower=1)
    for c in STATS + ["usg", "tpa", "fta", "oreb"]:
        G[f"r_{c}_5"] = G[f"{c}_e5"] / G.min_ewm5.clip(lower=1)
        G[f"r_{c}_20"] = G[f"{c}_e20"] / m20
        G[f"r_{c}_60"] = G[f"{c}_e60"] / G.groupby("pid")["min"].transform(lambda x: x.shift(1).ewm(span=60, adjust=True).mean()).clip(lower=1)
    G["tpa_share"] = G.tpa_e20 / G.fga_e20.clip(lower=0.5)
    G["ftr_p"] = G.fta_e20 / G.fga_e20.clip(lower=0.5)
    # post-game EWMs (include the current game) - used only for teammates' values in LATER games
    for c in ["min", "usg", "ast", "reb"]:
        G[f"{c}_post"] = g[c].transform(lambda x: x.ewm(span=10, adjust=True).mean())
    # ---------------- team game table ----------------
    T = G.groupby(["gid", "team"]).agg(date=("date", "first"), season=("season", "first"), opp=("opp", "first"),
                                        home=("home", "first"), pts=("pts", "sum"), fga=("fga", "sum"),
                                        fgm=("fgm", "sum"), tpa=("tpa", "sum"), tpm=("tpm", "sum"),
                                        fta=("fta", "sum"), oreb=("oreb", "sum"), dreb=("dreb", "sum"),
                                        ast=("ast", "sum"), tov=("tov", "sum"), reb=("reb", "sum")).reset_index()
    T["poss"] = T.fga - T.oreb + T.tov + 0.44 * T.fta
    O = T[["gid", "team", "pts", "fga", "fgm", "tpa", "tpm", "fta", "oreb", "dreb", "ast", "tov", "reb", "poss"]].copy()
    O.columns = ["gid", "opp"] + ["o_" + c for c in O.columns[2:]]
    T = T.merge(O, on=["gid", "opp"], how="left")
    T["pace"] = (T.poss + T.o_poss) / 2
    T["ortg"] = T.pts / T.poss * 100; T["drtg"] = T.o_pts / T.o_poss * 100; T["net"] = T.ortg - T.drtg
    T["margin"] = T.pts - T.o_pts
    # offensive scheme proxies
    T["off_3par"] = T.tpa / T.fga; T["off_ftr"] = T.fta / T.fga; T["off_astfgm"] = T.ast / T.fgm
    T["off_tov"] = T.tov / T.poss; T["off_orebp"] = T.oreb / (T.oreb + T.o_dreb)
    T["off_2pa_share"] = 1 - T.off_3par  # paint+mid proxy (no shot zones on disk)
    # defensive scheme proxies (what the team ALLOWS)
    T["def_3par"] = T.o_tpa / T.o_fga; T["def_ftr"] = T.o_fta / T.o_fga; T["def_astfgm"] = T.o_ast / T.o_fgm
    T["def_tovf"] = T.o_tov / T.o_poss; T["def_drebp"] = T.dreb / (T.dreb + T.o_oreb)
    T["def_pts100"] = T.drtg; T["def_reb100"] = T.o_reb / T.o_poss * 100; T["def_ast100"] = T.o_ast / T.o_poss * 100
    T["def_tpm100"] = T.o_tpm / T.o_poss * 100; T["def_tpa100"] = T.o_tpa / T.o_poss * 100
    T["def_fta100"] = T.o_fta / T.o_poss * 100; T["def_2pfg"] = (T.o_fgm - T.o_tpm) / (T.o_fga - T.o_tpa)
    T = T.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    tg = T.groupby("team", sort=False)
    roll = ["pace", "ortg", "drtg", "net", "off_3par", "off_ftr", "off_astfgm", "off_tov", "off_orebp", "def_3par",
            "def_ftr", "def_astfgm", "def_tovf", "def_drebp", "def_pts100", "def_reb100", "def_ast100",
            "def_tpm100", "def_tpa100", "def_fta100", "def_2pfg"]
    for c in roll:
        T["tm_" + c] = tg[c].transform(lambda x: x.shift(1).ewm(span=15, adjust=True, ignore_na=True).mean())
    T["prev_date"] = tg["date"].shift(1)
    T["rest_days"] = (T.date - T.prev_date).dt.days.clip(upper=5)
    T["b2b"] = (T.rest_days == 1).astype(int)
    d2 = tg["date"].shift(2); T["three_in_four"] = ((T.date - d2).dt.days <= 3).astype(int)
    T["road_streak"] = tg["home"].transform(lambda x: (1 - x).groupby((x != x.shift()).cumsum()).cumcount() + (1 - x))
    T["tgi"] = tg.cumcount()
    # ---------------- teammate-out pools ----------------
    pres = G.groupby(["team", "gid"])["pid"].apply(set).to_dict()
    post = G.set_index(["pid", "gid"])[["min_post", "usg_post", "ast_post", "reb_post"]]
    post_d = {k: v for k, v in zip(post.index, post.values)}
    app = G.sort_values("date").groupby("pid")[["date", "team", "gid"]].apply(lambda x: (list(x.date), list(x.team), list(x.gid))).to_dict()
    recs = []
    for team, tt in T.groupby("team", sort=False):
        gids = list(tt.gid); dates = list(tt.date)
        for k in range(len(gids)):
            cur = pres.get((team, gids[k]), set()); prev = pres.get((team, gids[k - 1]), set()) if k else set()
            cand = set()
            for j in range(max(0, k - 7), k):
                cand |= pres.get((team, gids[j]), set())
            pk = np.zeros(4); po = np.zeros(4); star_k = 0.0; star_o = 0.0; nk = 0; no = 0
            ret = 0.0
            for p in cand - cur:
                ds, ts, gs = app[p]; i = bisect.bisect_left(ds, dates[k]) - 1
                if i < 0 or ts[i] != team:
                    continue  # traded / moved
                v = post_d[(p, gs[i])]
                if v[0] < 12:
                    continue  # not a rotation player
                po += v; no += 1; star_o = max(star_o, v[1])
                if p not in prev and k > 0:
                    pk += v; nk += 1; star_k = max(star_k, v[1])
            # teammates returning tonight after missing the previous game (oracle: presence is post-game)
            for p in (cur - prev) if k else set():
                ds, ts, gs = app[p]; i = bisect.bisect_left(ds, dates[k]) - 1
                if i >= 0 and ts[i] == team:
                    ret += post_d[(p, gs[i])][0]
            recs.append((gids[k], team, *pk, nk, star_k, *po, no, star_o, ret))
    P = pd.DataFrame(recs, columns=["gid", "team", "out_min_known", "out_usg_known", "out_ast_known", "out_reb_known",
                                    "n_out_known", "star_out_usg_known", "out_min_oracle", "out_usg_oracle",
                                    "out_ast_oracle", "out_reb_oracle", "n_out_oracle", "star_out_usg_oracle",
                                    "ret_min_oracle"])
    T = T.merge(P, on=["gid", "team"], how="left")
    keep = ["gid", "team", "rest_days", "b2b", "three_in_four", "road_streak", "tgi"] + ["tm_" + c for c in roll] + list(P.columns[2:])
    TT = T[keep].copy()
    OT = T[["gid", "team"] + ["tm_" + c for c in roll] + ["rest_days", "b2b", "out_min_known", "out_usg_known"]].copy()
    OT.columns = ["gid", "opp"] + ["op_" + c for c in roll] + ["op_rest_days", "op_b2b", "op_out_min_known", "op_out_usg_known"]
    F = G.merge(TT, on=["gid", "team"], how="left").merge(OT, on=["gid", "opp"], how="left")
    # matchup / spread proxy (pregame ratings; no historical Vegas spreads on disk)
    F["net_diff"] = F.tm_net - F.op_net
    F["exp_pace"] = (F.tm_pace + F.op_pace) / 2
    F["spread_proxy"] = (F.net_diff * F.exp_pace / 100) + np.where(F.home == 1, 2.5, -2.5)  # team expected margin
    F["abs_spread"] = F.spread_proxy.abs()
    F["is_star"] = (F.usg_e20 >= 18).astype(int)
    F["star_x_spread"] = F.is_star * F.abs_spread
    F["bench_x_spread"] = (1 - F.starter_lag.fillna(0)) * F.abs_spread
    F["foul_risk"] = F.pf36_ewm * F.op_off_ftr / 0.25
    # player-profile x opponent-scheme interactions
    F["x_3pa_opp3par"] = F.tpa_share * F.op_def_3par
    F["x_tpm_opp3pm"] = F.r_tpm_20 * F.op_def_tpm100
    F["x_oreb_oppdreb"] = F.r_oreb_20 * (1 - F.op_def_drebp)
    F["x_ast_oppast"] = F.r_ast_20 * F.op_def_astfgm
    F["x_ftr_oppftr"] = F.ftr_p * F.op_def_ftr
    F["x_usg_pace"] = F.r_usg_20 * F.exp_pace
    F["x_pts_opppts"] = F.r_pts_20 * F.op_def_pts100
    F["x_reb_oppreb"] = F.r_reb_20 * F.op_def_reb100
    F["share_out_usg"] = F.out_usg_known * F.r_usg_20
    F["share_out_ast"] = F.out_ast_known * F.r_ast_20
    F["share_out_reb"] = F.out_reb_known * F.r_reb_20
    F["pos_code"] = F.pos.map({"G": 0, "F": 1, "C": 2}).fillna(1)
    F["role_change"] = (F.min_ewm3 - F.min_ewm20).abs()
    # bounded versions (cumulative counters extrapolate across seasons -> found to hurt OOS by ~0.6 min MAE)
    F["n_prior_c"] = F.n_prior.clip(upper=60)
    F["tgi_s"] = F.groupby(["team", "season"]).gid.rank(method="dense") - 1
    F["days_since"] = F.days_since.clip(upper=30)
    return F.copy(), names


MIN_FEATS = ["min_ewm3", "min_ewm5", "min_ewm10", "min_ewm20", "min_last", "min_trend", "min_sd10", "starter_lag",
             "starter_rate10", "n_prior_c", "days_since", "pf36_ewm", "foul_risk", "rest_days", "b2b", "three_in_four",
             "road_streak", "home", "out_min_known", "out_usg_known", "n_out_known", "star_out_usg_known",
             "op_out_min_known", "abs_spread", "spread_proxy", "is_star", "star_x_spread", "bench_x_spread",
             "usg_e20", "pos_code", "exp_pace", "tgi_s"]
SCHEME = ["tm_pace", "tm_off_3par", "tm_off_ftr", "tm_off_astfgm", "tm_off_tov", "tm_off_orebp", "op_pace",
          "op_def_3par", "op_def_ftr", "op_def_astfgm", "op_def_tovf", "op_def_drebp", "op_def_pts100",
          "op_def_reb100", "op_def_ast100", "op_def_tpm100", "op_def_tpa100", "op_def_fta100", "op_def_2pfg",
          "x_3pa_opp3par", "x_tpm_opp3pm", "x_oreb_oppdreb", "x_ast_oppast", "x_ftr_oppftr", "x_usg_pace",
          "x_pts_opppts", "x_reb_oppreb", "net_diff", "exp_pace"]


def rate_feats(stat):
    base = [f"r_{stat}_5", f"r_{stat}_20", f"r_{stat}_60", "r_usg_20", "r_usg_5", "r_tpa_20", "r_fta_20", "r_oreb_20",
            "tpa_share", "ftr_p", "min_ewm10", "min_ewm3", "starter_lag", "n_prior_c", "pos_code", "is_star",
            "out_usg_known", "out_ast_known", "out_reb_known", "out_min_known", "star_out_usg_known",
            "share_out_usg", "share_out_ast", "share_out_reb", "op_out_usg_known", "b2b", "rest_days", "home",
            "abs_spread", "days_since"]
    return base + SCHEME
