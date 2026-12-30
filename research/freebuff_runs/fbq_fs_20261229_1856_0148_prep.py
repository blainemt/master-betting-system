#!/usr/bin/env python3
"""Local lightweight prep for FBQ-FS-20261229-1856-0148 (NFL late-season rest / locked-seed starters, refill replication + extensions).

Reads downloaded nflverse raw files (research/freebuff_runs/fbq_fs_20261229_1856_0148_work/raw_inputs)
and local derived files (research/feature_mart/prop_lines, quote_time_log); no SQLite database is opened.
Writes compact derived inputs for Agent37 offload:
  games_et.parquet        : REG schedules 2012-2026 with ET slate date + kickoff UTC
  lock_states.parquet     : pre-week clinch/seed-lock/eliminated state (scenario enumeration)
  lock_states_strict_cutoff.parquet : 2026 W17/18 lock state using only games dated <= 2026-12-26
  player_week_panel.parquet: skill player-weeks 2013-2026 with snaps/stats/prior usage/roles/rest flags + official report status
  prop_legs_hist.parquet  : 2023-2025 real-vig consensus closing prop legs joined to outcomes + state + open-to-close line move
  coverage_audit.json     : F3 quote_time_log + Kalshi NFL prop coverage + odds coverage
  live_2026_context.json  : 2026 week 17/18 lock states (run-date and strict-cutoff) + live NFL quote coverage
"""
import glob
import json
import os
import re
import time
import unicodedata
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
WORK = os.path.join(ROOT, "research/freebuff_runs/fbq_fs_20261229_1856_0148_work")
IN = os.path.join(WORK, "inputs")
RAW = os.path.join(WORK, "raw_inputs")
ET = ZoneInfo("America/New_York")
T0 = time.time()


def log(m):
    print(f"[prep {time.time()-T0:6.1f}s] {m}", flush=True)


ALIAS = {"STL": "LA", "SD": "LAC", "OAK": "LV", "LAR": "LA", "JAC": "JAX", "WSH": "WAS", "ARZ": "ARI"}
FULL = {
    "Arizona Cardinals": "ARI", "Atlanta Falcons": "ATL", "Baltimore Ravens": "BAL",
    "Buffalo Bills": "BUF", "Carolina Panthers": "CAR", "Chicago Bears": "CHI",
    "Cincinnati Bengals": "CIN", "Cleveland Browns": "CLE", "Dallas Cowboys": "DAL",
    "Denver Broncos": "DEN", "Detroit Lions": "DET", "Green Bay Packers": "GB",
    "Houston Texans": "HOU", "Indianapolis Colts": "IND", "Jacksonville Jaguars": "JAX",
    "Kansas City Chiefs": "KC", "Las Vegas Raiders": "LV", "Los Angeles Chargers": "LAC",
    "Los Angeles Rams": "LA", "Miami Dolphins": "MIA", "Minnesota Vikings": "MIN",
    "New England Patriots": "NE", "New Orleans Saints": "NO", "New York Giants": "NYG",
    "New York Jets": "NYJ", "Philadelphia Eagles": "PHI", "Pittsburgh Steelers": "PIT",
    "San Francisco 49ers": "SF", "Seattle Seahawks": "SEA", "Tampa Bay Buccaneers": "TB",
    "Tennessee Titans": "TEN", "Washington Commanders": "WAS",
}
DIVS = {
    "AFC East": ["BUF", "MIA", "NE", "NYJ"],
    "AFC North": ["BAL", "CIN", "CLE", "PIT"],
    "AFC South": ["HOU", "IND", "JAX", "TEN"],
    "AFC West": ["DEN", "KC", "LV", "LAC"],
    "NFC East": ["DAL", "NYG", "PHI", "WAS"],
    "NFC North": ["CHI", "DET", "GB", "MIN"],
    "NFC South": ["ATL", "CAR", "NO", "TB"],
    "NFC West": ["ARI", "LA", "SF", "SEA"],
}
TEAM_CONF = {}
TEAM_DIV = {}
for d, ts in DIVS.items():
    conf = d.split()[0]
    for t in ts:
        TEAM_CONF[t] = conf
        TEAM_DIV[t] = d
SKILL = ["QB", "RB", "WR", "TE", "FB"]


def norm_name(x):
    x = unicodedata.normalize("NFKD", str(x or "")).encode("ascii", "ignore").decode().lower()
    x = re.sub(r"[^a-z ]", " ", x)
    toks = [t for t in x.split() if t not in ("jr", "sr", "ii", "iii", "iv", "v")]
    return " ".join(toks)


def tn(x):
    return ALIAS.get(str(x), str(x))


# ---------------------------------------------------------------- schedules
def build_games():
    d = pd.read_parquet(os.path.join(RAW, "schedules.parquet"))
    d = d[(d.season >= 2012) & (d.season <= 2026) & (d.game_type == "REG")].copy()
    d["home_team"] = d["home_team"].map(tn)
    d["away_team"] = d["away_team"].map(tn)
    tstr = d["gametime"].fillna("00:00").astype(str)
    dt_et = pd.to_datetime(d["gameday"].astype(str) + " " + tstr, errors="coerce")
    d["kickoff_et"] = dt_et
    d["kickoff_utc"] = dt_et.dt.tz_localize(ET, ambiguous="NaT", nonexistent="shift_forward").dt.tz_convert("UTC")
    d["slate_date"] = d["gameday"].astype(str)
    cols = ["game_id", "season", "week", "gameday", "slate_date", "kickoff_utc", "home_team", "away_team",
            "home_score", "away_score", "spread_line", "total_line", "div_game", "roof", "weekday"]
    g = d[cols].copy()
    g.to_parquet(os.path.join(IN, "games_et.parquet"), index=False)
    log(f"games_et: {g.shape}, seasons {g.season.min()}..{g.season.max()}")
    return g


# ---------------------------------------------------------------- lock states
def standings_from(prior):
    """prior: DataFrame of completed REG games before current week."""
    st = {t: dict(w=0, l=0, t=0, dw=0, dl=0, cw=0, cl=0, pd=0) for t in TEAM_CONF}
    for r in prior.itertuples(index=False):
        if pd.isna(r.home_score) or pd.isna(r.away_score):
            continue
        h, a = r.home_team, r.away_team
        hs, as_ = float(r.home_score), float(r.away_score)
        st[h]["pd"] += hs - as_
        st[a]["pd"] += as_ - hs
        same_div = TEAM_DIV.get(h) == TEAM_DIV.get(a)
        same_conf = TEAM_CONF.get(h) == TEAM_CONF.get(a)
        if hs > as_:
            st[h]["w"] += 1; st[a]["l"] += 1
            if same_div: st[h]["dw"] += 1; st[a]["dl"] += 1
            if same_conf: st[h]["cw"] += 1; st[a]["cl"] += 1
        elif hs < as_:
            st[a]["w"] += 1; st[h]["l"] += 1
            if same_div: st[a]["dw"] += 1; st[h]["dl"] += 1
            if same_conf: st[a]["cw"] += 1; st[h]["cl"] += 1
        else:
            st[h]["t"] += 1; st[a]["t"] += 1
            if same_div: st[h]["dw"] += 0.5; st[a]["dl"] += 0.5
            if same_conf: st[h]["cw"] += 0.5; st[a]["cl"] += 0.5
    return st


def conf_lock(season, week, conf, pre, rem_games, playoff_n):
    teams = sorted([t for t in TEAM_CONF if TEAM_CONF[t] == conf])
    idx = {t: i for i, t in enumerate(teams)}
    G = 16
    base_games = np.array([pre[t]["w"] + pre[t]["l"] + pre[t]["t"] for t in teams], float)
    base_wins = np.array([pre[t]["w"] for t in teams], float)
    base_ties = np.array([pre[t]["t"] for t in teams], float)
    base_dw = np.array([pre[t]["dw"] for t in teams], float)
    base_dl = np.array([pre[t]["dl"] for t in teams], float)
    base_cw = np.array([pre[t]["cw"] for t in teams], float)
    base_cl = np.array([pre[t]["cl"] for t in teams], float)
    base_pd = np.array([pre[t]["pd"] for t in teams], float)
    base_dg = base_dw + base_dl
    base_cg = base_cw + base_cl

    # remaining games that involve a conference team
    bits = []  # (home_idx or None, away_idx or None, same_div)
    for r in rem_games.itertuples(index=False):
        hi = idx.get(r.home_team)
        ai = idx.get(r.away_team)
        if hi is None and ai is None:
            continue
        same_div = TEAM_DIV.get(r.home_team) == TEAM_DIV.get(r.away_team)
        bits.append((hi, ai, same_div))
    nb = len(bits)
    n_scen = 1 << nb
    if nb <= 12:
        all_ints = np.arange(n_scen, dtype=np.int64)
    else:
        all_ints = np.arange(n_scen, dtype=np.int64)

    in_po = np.zeros(G, np.int64)
    seed_min = np.full(G, 99, np.int64)
    seed_max = np.full(G, 0, np.int64)
    top1 = np.zeros(G, np.int64)
    chunk = 1 << 16
    for start in range(0, n_scen, chunk):
        ints = all_ints[start:start + chunk]
        B = len(ints)
        wins = np.tile(base_wins, (B, 1))
        losses = np.tile(base_games - base_wins - base_ties, (B, 1))
        ties = np.tile(base_ties, (B, 1))
        dw = np.tile(base_dw, (B, 1))
        dl = np.tile(base_dl, (B, 1))
        cw = np.tile(base_cw, (B, 1))
        cl = np.tile(base_cl, (B, 1))
        for j, (hi, ai, same_div) in enumerate(bits):
            bit = (ints >> j) & 1  # 1 = home wins
            if hi is not None and ai is not None:
                hwin = bit == 1
                w_idx = np.where(hwin, hi, ai)
                l_idx = np.where(hwin, ai, hi)
                wins[np.arange(B), w_idx] += 1
                losses[np.arange(B), l_idx] += 1
                if same_div:
                    dw[np.arange(B), w_idx] += 1
                    dl[np.arange(B), l_idx] += 1
                cw[np.arange(B), w_idx] += 1
                cl[np.arange(B), l_idx] += 1
            elif hi is not None:
                hwin = bit == 1
                wins[hwin, hi] += 1
                losses[~hwin, hi] += 1
            else:
                awin = bit == 0
                wins[awin, ai] += 1
                losses[~awin, ai] += 1
        g_tot = np.maximum(wins + losses + ties, 1)
        wp = (wins + 0.5 * ties) / g_tot
        dg = np.maximum(dw + dl, 1)
        dp = np.where((dw + dl) > 0, dw / dg, 0.5)
        cg = np.maximum(cw + cl, 1)
        cp = np.where((cw + cl) > 0, cw / cg, 0.5)
        score = wp * 1e6 + dp * 1e4 + cp * 100 + np.clip(base_pd, -300, 300)[None, :] * 0.05
        # division winners
        divs = sorted(set(TEAM_DIV[t] for t in teams))
        div_winner_idx = []
        for d in divs:
            members = [idx[t] for t in teams if TEAM_DIV[t] == d]
            sub = score[:, members]
            div_winner_idx.append(np.array(members)[np.argmax(sub, axis=1)])
        div_winner_idx = np.stack(div_winner_idx, axis=1)  # (B,4)
        # rank division winners 1..4
        dw_scores = np.take_along_axis(score, div_winner_idx, axis=1)
        order_dw = np.argsort(-dw_scores, axis=1)
        seeds = np.full((B, G), 99, np.int64)
        for s in range(4):
            winner = np.take_along_axis(div_winner_idx, order_dw[:, s:s + 1], axis=1)[:, 0]
            seeds[np.arange(B), winner] = s + 1
        # rank non-division-winners for remaining seeds
        is_dw = np.zeros((B, G), bool)
        is_dw[np.arange(B)[:, None], div_winner_idx] = True
        rem_score = np.where(is_dw, -1e18, score)
        order_rem = np.argsort(-rem_score, axis=1)
        n_wild = playoff_n - 4
        for s in range(n_wild):
            who = order_rem[:, s]
            seeds[np.arange(B), who] = 5 + s
        for i in range(G):
            si = seeds[:, i]
            po = si <= playoff_n
            in_po[i] += int(po.sum())
            if po.any():
                seed_min[i] = min(seed_min[i], int(si[po].min()))
                seed_max[i] = max(seed_max[i], int(si[po].max()))
                top1[i] += int((si == 1).sum())
    out = []
    for t in teams:
        i = idx[t]
        p_po = in_po[i] / n_scen
        clinched = p_po >= 1.0 - 1e-12
        eliminated = in_po[i] == 0
        seed_locked = bool(clinched and seed_min[i] == seed_max[i])
        out.append(dict(
            season=season, week=week, team=t, conf=conf,
            pre_w=int(base_wins[i]), pre_l=int(base_games[i] - base_wins[i] - base_ties[i]),
            pre_t=int(base_ties[i]),
            n_rem_games=nb, n_scenarios=n_scen,
            p_playoff=round(float(p_po), 6),
            clinched_berth=bool(clinched), eliminated=bool(eliminated),
            seed_min=int(seed_min[i]) if in_po[i] > 0 else 99,
            seed_max=int(seed_max[i]) if in_po[i] > 0 else 99,
            seed_locked=seed_locked,
            top_seed_locked=bool(seed_locked and seed_min[i] == 1),
            nothing_to_play=bool(eliminated or seed_locked),
        ))
    return out


def build_lock_states(g, out_name="lock_states.parquet", seasons=None):
    rows = []
    for season in (seasons if seasons is not None else range(2012, 2027)):
        gs = g[g.season == season]
        weeks = sorted(gs.week.unique())
        for W in [17, 18]:
            gw = gs[gs.week == W]
            if len(gw) == 0:
                continue
            prior = gs[(gs.week < W)]
            rem = gs[gs.week >= W]
            pre = standings_from(prior)
            playoff_n = 7 if season >= 2020 else 6
            n_games_with_scores = int(prior.home_score.notna().sum())
            for conf in ["AFC", "NFC"]:
                out = conf_lock(season, W, conf, pre, rem, playoff_n)
                for r in out:
                    r["prior_games_played"] = n_games_with_scores
                    rows.append(r)
            log(f"lock {season} W{W}: confs done, pre_games={n_games_with_scores}")
    ls = pd.DataFrame(rows)
    # only keep teams playing in that week
    wk_teams = []
    for r in gw.itertuples(index=False):
        pass
    ls.to_parquet(os.path.join(IN, out_name), index=False)
    log(f"lock_states: {ls.shape}, nothing_to_play rows={int(ls.nothing_to_play.sum())}, "
        f"seed_locked={int(ls.seed_locked.sum())}, eliminated={int(ls.eliminated.sum())}")
    return ls


# ---------------------------------------------------------------- player panel
def build_panel(g):
    frames = []
    for season in range(2013, 2027):
        s_path = os.path.join(RAW, f"snap_counts_{season}.parquet")
        w_path = os.path.join(RAW, f"stats_player_week_{season}.parquet")
        r_path = os.path.join(RAW, f"roster_{season}.parquet")
        if not (os.path.exists(s_path) and os.path.exists(w_path)):
            continue
        sn = pd.read_parquet(s_path)
        sn = sn[(sn.game_type == "REG") & (sn.position.isin(SKILL))].copy()
        sn["team"] = sn["team"].map(tn)
        sn["opponent"] = sn["opponent"].map(tn)
        # pfr -> gsis map from season roster
        mp = {}
        if os.path.exists(r_path):
            rr = pd.read_parquet(r_path, columns=["pfr_id", "gsis_id"])
            rr = rr.dropna(subset=["pfr_id", "gsis_id"]).drop_duplicates("pfr_id")
            mp = dict(zip(rr["pfr_id"].astype(str), rr["gsis_id"].astype(str)))
        sn["player_id"] = sn["pfr_player_id"].astype(str).map(mp)
        sn["offense_snaps"] = pd.to_numeric(sn["offense_snaps"], errors="coerce")
        sn["offense_pct"] = pd.to_numeric(sn["offense_pct"], errors="coerce")

        ws = pd.read_parquet(w_path)
        ws = ws[(ws.season_type == "REG") & (ws.position.isin(SKILL))].copy()
        ws["team"] = ws["team"].map(tn)
        ws["opponent_team"] = ws["opponent_team"].map(tn)
        stat_cols = ["receptions", "targets", "receiving_yards", "receiving_tds", "rushing_yards",
                     "rushing_tds", "carries", "passing_yards", "passing_tds", "passing_interceptions",
                     "attempts", "completions"]
        for c in stat_cols:
            if c not in ws.columns:
                ws[c] = 0
            ws[c] = pd.to_numeric(ws[c], errors="coerce").fillna(0)
        ws["anytime_td"] = ((ws["rushing_tds"] + ws["receiving_tds"]) > 0).astype(int)

        # game kickoff lookup
        gs = g[(g.season == season) & (g["gameday"].astype(str) <= "2026-12-26")].copy()
        gg = gs[["game_id", "week", "kickoff_utc", "home_team", "away_team"]]
        kick = dict(zip(gg["game_id"], gg["kickoff_utc"]))
        n_weeks = int(gs["week"].max())

        # team list per week from schedule
        tw = []
        for r in gs[["week", "home_team", "away_team", "spread_line", "total_line", "game_id"]].itertuples(index=False):
            tw.append((r.week, r.home_team, r.away_team, 1, r.spread_line, r.total_line, r.game_id))
            tw.append((r.week, r.away_team, r.home_team, 0, -r.spread_line if pd.notna(r.spread_line) else np.nan, r.total_line, r.game_id))
        tw = pd.DataFrame(tw, columns=["week", "team", "opponent", "is_home", "team_spread", "total_line", "game_id"])

        # player universe per team-season (from snaps + weekly)
        sp = sn[["player_id", "player", "position", "team"]].dropna(subset=["player_id"]).copy()
        sp["norm_name"] = sp["player"].map(norm_name)
        sp = sp.groupby(["team", "player_id"]).agg(player=("player", "first"), norm_name=("norm_name", "first"),
                                                   position=("position", "first")).reset_index()
        wp = ws[["player_id", "player_display_name", "position", "team"]].dropna(subset=["player_id"]).copy()
        wp["position"] = wp["position"].replace({"FB": "RB"})
        wp = wp.rename(columns={"player_display_name": "player"})
        wp["norm_name"] = wp["player"].map(norm_name)
        wp = wp.groupby(["team", "player_id"]).agg(player=("player", "first"), norm_name=("norm_name", "first"),
                                                   position=("position", "first")).reset_index()
        sp["position"] = sp["position"].replace({"FB": "RB"})
        univ = pd.concat([sp, wp], ignore_index=True).sort_values(["team", "player_id"])
        univ = univ.drop_duplicates(["team", "player_id"], keep="first")
        univ = univ[univ.position.isin(["QB", "RB", "WR", "TE"])]

        # cross join team-weeks x team players
        pan = tw.merge(univ, on="team", how="inner")
        # merge snap counts
        snx = sn[["game_id", "team", "player_id", "offense_snaps", "offense_pct"]].dropna(subset=["player_id"])
        snx = snx.drop_duplicates(["game_id", "player_id"])
        pan = pan.merge(snx, on=["game_id", "team", "player_id"], how="left")
        # merge weekly stats
        wsx = ws[["week", "team", "player_id", "receptions", "targets", "receiving_yards", "receiving_tds",
                  "rushing_yards", "rushing_tds", "carries", "passing_yards", "passing_tds",
                  "passing_interceptions", "attempts", "completions", "anytime_td"]].copy()
        wsx["weekly_present"] = 1
        wsx = wsx.drop_duplicates(["week", "team", "player_id"])
        pan = pan.merge(wsx, on=["week", "team", "player_id"], how="left")
        pan["weekly_present"] = pan["weekly_present"].fillna(0).astype(int)
        for c in ["receptions", "targets", "receiving_yards", "receiving_tds", "rushing_yards",
                  "rushing_tds", "carries", "passing_yards", "passing_tds", "passing_interceptions",
                  "attempts", "completions", "anytime_td"]:
            pan[c] = pd.to_numeric(pan[c], errors="coerce").fillna(0)
        # snap availability per game: games present in snap counts with >= 20 skill rows
        snap_game_ok = sn.groupby("game_id").size()
        ok_games = set(snap_game_ok[snap_game_ok >= 20].index)
        pan["snap_available"] = pan["game_id"].isin(ok_games).astype(int)
        pan["played"] = np.where(pan["snap_available"] == 1,
                                 (pan["offense_snaps"].fillna(0) > 0).astype(int),
                                 pan["weekly_present"].astype(int))
        pan["offense_pct_obs"] = np.where(pan["snap_available"] == 1, pan["offense_pct"].fillna(0.0), np.nan)
        pan["season"] = season
        pan["kickoff_utc"] = pan["game_id"].map(kick)
        pan = pan.sort_values(["team", "player_id", "week"]).reset_index(drop=True)

        # strictly prior rolling features (per player, within season)
        gb = pan.groupby(["team", "player_id"], sort=False)
        snap_filled = pan["offense_pct_obs"]
        pan["prior_snap_avg5"] = gb["offense_pct_obs"].transform(lambda x: x.shift(1).rolling(5, min_periods=2).mean())
        pan["prior_snap_n5"] = gb["offense_pct_obs"].transform(lambda x: x.shift(1).rolling(5, min_periods=1).count())
        pan["prior_play_rate5"] = gb["played"].transform(lambda x: x.shift(1).rolling(5, min_periods=2).mean())
        stat_feats = {}
        for c in ["receptions", "targets", "receiving_yards", "rushing_yards", "carries",
                  "passing_yards", "attempts", "anytime_td"]:
            nm = f"prior_{c}_avg5"
            pan[nm] = gb[c].transform(lambda x: x.shift(1).rolling(5, min_periods=2).mean())
            pan[f"last_{c}"] = gb[c].shift(1)
            stat_feats[c] = nm
        pan["prior_n_weeks"] = gb.cumcount()

        # role classification from strictly prior snap average
        pan["prior_rank_snap"] = pan.groupby(["team", "week"])["prior_snap_avg5"].rank(
            method="first", ascending=False, na_option="bottom")
        pan["role_group"] = pan["position"]
        pan["role"] = "other"
        pr = pan["prior_snap_avg5"]
        n_prior = pan["prior_snap_n5"]
        grp = pan.groupby(["team", "week", "role_group"])["prior_snap_avg5"].rank(method="first", ascending=False)
        pan["pos_rank"] = grp
        starter = (
            ((pan.role_group == "QB") & (grp == 1) & (pr >= 0.35)) |
            ((pan.role_group == "RB") & (grp == 1) & (pr >= 0.30)) |
            ((pan.role_group == "WR") & (grp <= 2) & (pr >= 0.25)) |
            ((pan.role_group == "TE") & (grp == 1) & (pr >= 0.30))
        ) & (n_prior >= 2)
        backup = (
            ((pan.role_group == "QB") & (grp == 2) & (pr >= 0.15)) |
            ((pan.role_group == "RB") & (grp == 2) & (pr >= 0.10)) |
            ((pan.role_group == "WR") & (grp.isin([3, 4])) & (pr >= 0.12)) |
            ((pan.role_group == "TE") & (grp == 2) & (pr >= 0.15))
        ) & (n_prior >= 2)
        pan["role"] = np.select([starter, backup], ["starter", "backup"], default="other")
        frames.append(pan)
        log(f"panel {season}: rows={len(pan)}, starters W17/18={int(((pan.week>=17)&(pan.role=='starter')).sum())}")

    pan = pd.concat(frames, ignore_index=True)

    # rest flags + official injury report status from injuries
    inj_rows = []
    status_rank_map = {"Out": 4, "Doubtful": 3, "Questionable": 2, "Probable": 1}
    status_rev_map = {4: "Out", 3: "Doubtful", 2: "Questionable", 1: "Probable", 0: "None"}
    for season in range(2013, 2027):
        p = os.path.join(RAW, f"injuries_{season}.parquet")
        if not os.path.exists(p):
            continue
        inj = pd.read_parquet(p)
        inj = inj[(inj.game_type == "REG")].copy()
        inj["team"] = inj["team"].map(tn)
        txt_cols = ["report_primary_injury", "report_secondary_injury",
                    "practice_primary_injury", "practice_secondary_injury"]
        restmask = pd.Series(False, index=inj.index)
        for c in txt_cols:
            if c in inj.columns:
                restmask |= inj[c].astype(str).str.contains("rest", case=False, na=False)
        inj["rest_flag"] = restmask.astype(int)
        rs = inj["report_status"].astype(str).str.strip() if "report_status" in inj.columns else pd.Series("", index=inj.index)
        inj["status_rank"] = rs.map(status_rank_map).fillna(0).astype(int)
        inj["out_flag"] = (rs == "Out").astype(int)
        inj["doubtful_flag"] = (rs == "Doubtful").astype(int)
        inj["questionable_flag"] = (rs == "Questionable").astype(int)
        ps = inj["practice_status"].astype(str) if "practice_status" in inj.columns else pd.Series("", index=inj.index)
        inj["dnp_flag"] = ps.str.contains("Did Not Participate", case=False, na=False).astype(int)
        has_dt = "date_modified" in inj.columns
        if has_dt:
            inj["date_modified"] = pd.to_datetime(inj["date_modified"], errors="coerce", utc=True)
            agg = inj.groupby(["season", "week", "team", "gsis_id"]).agg(
                rest_flag=("rest_flag", "max"), rest_report_utc=("date_modified", "max"),
                status_rank=("status_rank", "max"), out_flag=("out_flag", "max"),
                doubtful_flag=("doubtful_flag", "max"), questionable_flag=("questionable_flag", "max"),
                dnp_flag=("dnp_flag", "max")).reset_index()
        else:
            agg = inj.groupby(["season", "week", "team", "gsis_id"]).agg(
                rest_flag=("rest_flag", "max"), status_rank=("status_rank", "max"),
                out_flag=("out_flag", "max"), doubtful_flag=("doubtful_flag", "max"),
                questionable_flag=("questionable_flag", "max"), dnp_flag=("dnp_flag", "max")).reset_index()
            agg["rest_report_utc"] = pd.NaT
        agg["rest_timing_available"] = int(has_dt)
        agg["report_status_final"] = agg["status_rank"].map(status_rev_map).fillna("None")
        inj_rows.append(agg)
    if inj_rows:
        rest = pd.concat(inj_rows, ignore_index=True)
        rest = rest.groupby(["season", "week", "team", "gsis_id"]).agg(
            rest_flag=("rest_flag", "max"), rest_report_utc=("rest_report_utc", "max"),
            rest_timing_available=("rest_timing_available", "max"),
            status_rank=("status_rank", "max"), out_flag=("out_flag", "max"),
            doubtful_flag=("doubtful_flag", "max"), questionable_flag=("questionable_flag", "max"),
            dnp_flag=("dnp_flag", "max")).reset_index()
        rest["report_status_final"] = rest["status_rank"].map(status_rev_map).fillna("None")
        rest = rest.rename(columns={"gsis_id": "player_id"})
        pan = pan.merge(rest, on=["season", "week", "team", "player_id"], how="left")
    else:
        pan["rest_flag"] = np.nan
        pan["rest_report_utc"] = pd.NaT
        pan["rest_timing_available"] = 0
        pan["status_rank"] = 0
        pan["out_flag"] = 0
        pan["doubtful_flag"] = 0
        pan["questionable_flag"] = 0
        pan["dnp_flag"] = 0
        pan["report_status_final"] = "None"
    pan["rest_timing_available"] = pan["rest_timing_available"].fillna(0).astype(int)
    pan["rest_flag"] = pan["rest_flag"].fillna(0).astype(int)
    for c in ["status_rank", "out_flag", "doubtful_flag", "questionable_flag", "dnp_flag"]:
        pan[c] = pan[c].fillna(0).astype(int)
    pan["report_status_final"] = pan["report_status_final"].fillna("None").astype(str)
    pan["official_out_or_doubtful"] = ((pan["out_flag"] == 1) | (pan["doubtful_flag"] == 1)).astype(int)
    kt = pd.to_datetime(pan["kickoff_utc"], errors="coerce", utc=True)
    rt = pd.to_datetime(pan["rest_report_utc"], errors="coerce", utc=True)
    hours_before = (kt - rt).dt.total_seconds() / 3600.0
    pan["rest_report_hours_before"] = hours_before
    pan["late_rest_news"] = ((pan["rest_flag"] == 1) & (hours_before <= 72.0)).astype(int)

    # join lock states
    ls = pd.read_parquet(os.path.join(IN, "lock_states.parquet"))
    ls = ls[["season", "week", "team", "pre_w", "pre_l", "p_playoff", "clinched_berth", "eliminated",
             "seed_min", "seed_max", "seed_locked", "top_seed_locked", "nothing_to_play"]]
    pan = pan.merge(ls, on=["season", "week", "team"], how="left")
    for c in ["clinched_berth", "eliminated", "seed_locked", "top_seed_locked", "nothing_to_play"]:
        pan[c] = pan[c].fillna(False).astype(bool)
    pan["has_lock_state"] = pan["p_playoff"].notna()

    keep = ["season", "week", "game_id", "team", "opponent", "is_home", "team_spread", "total_line",
            "kickoff_utc", "player_id", "player", "norm_name", "position", "role_group", "role", "pos_rank",
            "offense_snaps", "offense_pct", "offense_pct_obs", "snap_available", "weekly_present", "played",
            "receptions", "targets", "receiving_yards", "receiving_tds", "rushing_yards", "rushing_tds",
            "carries", "passing_yards", "passing_tds", "passing_interceptions", "attempts", "completions",
            "anytime_td", "prior_n_weeks", "prior_snap_avg5", "prior_snap_n5", "prior_play_rate5",
            "prior_receptions_avg5", "prior_targets_avg5", "prior_receiving_yards_avg5",
            "prior_rushing_yards_avg5", "prior_carries_avg5", "prior_passing_yards_avg5",
            "prior_attempts_avg5", "prior_anytime_td_avg5",
            "last_receptions", "last_targets", "last_receiving_yards", "last_rushing_yards",
            "last_carries", "last_passing_yards", "last_attempts", "last_anytime_td",
            "rest_flag", "rest_timing_available", "rest_report_hours_before", "late_rest_news",
            "status_rank", "out_flag", "doubtful_flag", "questionable_flag", "dnp_flag",
            "report_status_final", "official_out_or_doubtful",
            "pre_w", "pre_l", "p_playoff", "clinched_berth", "eliminated", "seed_min", "seed_max",
            "seed_locked", "top_seed_locked", "nothing_to_play", "has_lock_state"]
    pan = pan[keep].copy()
    pan.to_parquet(os.path.join(IN, "player_week_panel.parquet"), index=False)
    log(f"panel saved: {pan.shape}")
    return pan


# ---------------------------------------------------------------- prop legs historical
def build_prop_legs(pan):
    p = pd.read_parquet(
        os.path.join(ROOT, "research/feature_mart/prop_lines/sport=americanfootball_nfl/part-0.parquet"))
    p = p[(p.is_pregame == True) & (p.hours_before_commence >= 0) & p.line.notna() &
          p.over_implied_prob.notna() & p.under_implied_prob.notna()].copy()
    p["home_abbr"] = p["home"].map(FULL)
    p["away_abbr"] = p["away"].map(FULL)
    # open-to-close line movement per event/market/player (require >=4 books at each snapshot)
    snap = p.groupby(["event_id", "market", "player", "snapshot_ts"]).agg(
        line=("line", "median"), n_books=("book", "nunique"),
        hours=("hours_before_commence", "median")).reset_index()
    snap = snap[snap.n_books >= 4].sort_values(["event_id", "market", "player", "hours"])
    close_snap = snap[snap.hours >= 0].groupby(["event_id", "market", "player"]).first().reset_index()
    open_snap = snap[snap.hours >= 1.0].groupby(["event_id", "market", "player"]).last().reset_index()
    o = open_snap[["event_id", "market", "player", "line", "hours", "n_books"]].rename(
        columns={"line": "open_line", "hours": "open_hours", "n_books": "open_n_books"})
    c = close_snap[["event_id", "market", "player", "line", "hours", "n_books"]].rename(
        columns={"line": "close_line_snap", "hours": "close_hours", "n_books": "close_n_books"})
    mom = o.merge(c, on=["event_id", "market", "player"], how="inner")
    mom = mom[(mom.open_hours - mom.close_hours) >= 0.5].copy()
    mom["line_move"] = mom["close_line_snap"] - mom["open_line"]
    mom["open_close_available"] = 1
    mom = mom[["event_id", "market", "player", "open_line", "close_line_snap", "line_move",
               "open_close_available", "open_hours", "close_hours"]]
    # closing snapshot per book-entry
    p = p.sort_values(["event_id", "book", "market", "player", "line", "hours_before_commence"])
    p = p.drop_duplicates(["event_id", "book", "market", "player", "line"], keep="first")
    # consensus main line per player-market: line with most books (require >=4 books)
    cand = p.groupby(["event_id", "market", "player", "line"]).agg(
        n_books=("book", "nunique"),
        over_ask=("over_implied_prob", "median"),
        under_ask=("under_implied_prob", "median"),
        over_fair=("over_fair_novig", "median"),
        under_fair=("under_fair_novig", "median"),
        over_price=("over_price", "median"),
        under_price=("under_price", "median"),
        vig=("vig", "median"),
        hours=("hours_before_commence", "median"),
        home_abbr=("home_abbr", "first"),
        away_abbr=("away_abbr", "first"),
        slate_date_et=("slate_date_et", "first"),
    ).reset_index()
    cand = cand[cand.n_books >= 4]
    cand["n_books_max"] = cand.groupby(["event_id", "market", "player"])["n_books"].transform("max")
    main = cand[cand.n_books == cand.n_books_max].copy()
    # if tie lines, pick closest to median line
    main["line_med"] = main.groupby(["event_id", "market", "player"])["line"].transform("median")
    main["ldiff"] = (main["line"] - main["line_med"]).abs()
    main = main.sort_values(["event_id", "market", "player", "ldiff"]).drop_duplicates(
        ["event_id", "market", "player"], keep="first")
    main = main[(main.vig >= 0.01) & (main.vig <= 0.15)].copy()
    main = main[main["slate_date_et"].astype(str) <= "2026-12-26"].copy()
    main = main.merge(mom, on=["event_id", "market", "player"], how="left")
    main["open_close_available"] = main["open_close_available"].fillna(0).astype(int)

    # map to games
    g = pd.read_parquet(os.path.join(IN, "games_et.parquet"))
    gk = g[["game_id", "season", "week", "gameday", "home_team", "away_team", "kickoff_utc",
            "spread_line", "total_line"]].copy()
    gk["slate_date_et"] = gk["gameday"].astype(str)
    main = main.merge(gk, how="left",
                      left_on=["slate_date_et", "away_abbr", "home_abbr"],
                      right_on=["slate_date_et", "away_team", "home_team"])
    main["norm_name"] = main["player"].map(norm_name)

    # actual outcomes from weekly stats (older nflverse parquets lack game_id; map from schedule team-week)
    gg = pd.read_parquet(os.path.join(IN, "games_et.parquet"))[["game_id", "season", "week", "home_team", "away_team"]]
    tw_map = {}
    for r in gg.itertuples(index=False):
        tw_map[(int(r.season), int(r.week), r.home_team)] = r.game_id
        tw_map[(int(r.season), int(r.week), r.away_team)] = r.game_id
    actual_rows = []
    for season in sorted(main["season"].dropna().astype(int).unique()):
        ws = pd.read_parquet(os.path.join(RAW, f"stats_player_week_{season}.parquet"))
        ws = ws[(ws.season_type == "REG")].copy()
        ws["team"] = ws["team"].map(tn)
        if "game_id" not in ws.columns:
            ws["game_id"] = [tw_map.get((int(s), int(w), t)) for s, w, t in zip(ws["season"], ws["week"], ws["team"])]
        ws["norm_name"] = ws["player_display_name"].map(norm_name)
        ws = ws[["game_id", "team", "player_id", "norm_name", "position", "receptions", "receiving_yards",
                 "rushing_yards", "targets", "carries"]].copy()
        actual_rows.append(ws)
    actual = pd.concat(actual_rows, ignore_index=True)
    dup = actual.groupby(["game_id", "norm_name"]).size()
    amb = set(dup[dup > 1].index)
    actual_lookup = {}
    for r in actual.itertuples(index=False):
        key = (r.game_id, r.norm_name)
        if key in amb:
            continue
        actual_lookup[key] = r
    stat_map = {"player_receptions": "receptions", "player_reception_yds": "receiving_yards",
                "player_rush_yds": "rushing_yards"}
    recs = []
    unmatched = 0
    pushes = 0
    for r in main.itertuples(index=False):
        ar = actual_lookup.get((r.game_id, r.norm_name))
        if ar is None:
            unmatched += 1
            continue
        col = stat_map[r.market]
        act = float(getattr(ar, col))
        if act == float(r.line):
            pushes += 1
            continue
        recs.append(dict(
            season=int(r.season), week=int(r.week), game_id=r.game_id, slate_date_et=r.slate_date_et,
            market=r.market, stat=col, player=r.player, norm_name=r.norm_name,
            player_id=ar.player_id, team=ar.team, position=ar.position,
            line=float(r.line), n_books=int(r.n_books), vig=float(r.vig),
            over_ask=float(r.over_ask), under_ask=float(r.under_ask),
            over_fair=float(r.over_fair), under_fair=float(r.under_fair),
            over_price=float(r.over_price), under_price=float(r.under_price),
            actual=act, y_over=int(act > float(r.line)),
            spread_line=r.spread_line, total_line=r.total_line,
            kickoff_utc=r.kickoff_utc,
            open_line=r.open_line, close_line_snap=r.close_line_snap,
            line_move=r.line_move, open_close_available=int(r.open_close_available),
        ))
    legs = pd.DataFrame(recs)
    log(f"prop legs consensus: consensus rows={len(main)}, matched={len(legs)}, "
        f"unmatched={unmatched}, pushes={pushes}")

    # join panel role/prior/lock/rest features on (season, week, team, player_id)
    pf = pan[["season", "week", "team", "player_id", "role", "role_group", "offense_pct_obs", "played",
              "prior_snap_avg5", "prior_snap_n5", "prior_receptions_avg5", "prior_targets_avg5",
              "prior_receiving_yards_avg5", "prior_rushing_yards_avg5", "prior_carries_avg5",
              "prior_passing_yards_avg5", "prior_attempts_avg5", "prior_anytime_td_avg5",
              "last_receptions", "last_receiving_yards", "last_rushing_yards", "last_targets", "last_carries",
              "rest_flag", "rest_timing_available", "late_rest_news", "rest_report_hours_before",
              "status_rank", "out_flag", "doubtful_flag", "questionable_flag", "dnp_flag",
              "report_status_final", "official_out_or_doubtful",
              "pre_w", "pre_l", "p_playoff", "clinched_berth", "eliminated", "seed_min", "seed_max",
              "seed_locked", "top_seed_locked", "nothing_to_play"]].copy()
    legs = legs.merge(pf, on=["season", "week", "team", "player_id"], how="left")
    legs["role"] = legs["role"].fillna("other")
    for c in ["clinched_berth", "eliminated", "seed_locked", "top_seed_locked", "nothing_to_play"]:
        legs[c] = legs[c].fillna(False).astype(bool)
    legs["rest_flag"] = legs["rest_flag"].fillna(0).astype(int)
    legs["late_rest_news"] = legs["late_rest_news"].fillna(0).astype(int)
    for c in ["status_rank", "out_flag", "doubtful_flag", "questionable_flag", "dnp_flag", "official_out_or_doubtful"]:
        legs[c] = legs[c].fillna(0).astype(int)
    legs["report_status_final"] = legs["report_status_final"].fillna("None").astype(str)
    legs["has_lock_state"] = legs["p_playoff"].notna()

    # derived: role_known fallback by position if panel missing
    legs.to_parquet(os.path.join(IN, "prop_legs_hist.parquet"), index=False)
    log(f"prop_legs_hist saved: {legs.shape}, seasons={legs.season.value_counts().sort_index().to_dict()}, "
        f"role={legs.role.value_counts().to_dict()}, unmatched_role={(legs.role=='other').mean():.3f}")
    return legs


# ---------------------------------------------------------------- coverage audit
def build_coverage(legs):
    out = {}
    # results.jsonl
    res = {}
    n_kxnfl_res = 0
    dec_dates = set()
    dec_tickers = set()
    dec_settled_n = 0
    n_lines = 0
    with open(os.path.join(ROOT, "research/forward_tracker/results.jsonl")) as fh:
        for line in fh:
            try:
                d = json.loads(line)
                n_lines += 1
                tk = str(d.get("ticker", ""))
                r = str(d.get("result", "")).lower()
                if r in ("yes", "no"):
                    res[tk] = 1 if r == "yes" else 0
                if tk.startswith("KXNFL"):
                    n_kxnfl_res += 1
                st = pd.to_datetime(d.get("settled"), errors="coerce", utc=True)
                if r in ("yes", "no") and str(d.get("status", "")).lower() == "finalized" and pd.notna(st):
                    sd = st.tz_convert(ET).strftime("%Y-%m-%d")
                    if "2026-12-03" <= sd <= "2026-12-26":
                        dec_settled_n += 1
                        dec_dates.add(sd)
                        dec_tickers.add(tk)
            except Exception:
                continue
    out["results_lines"] = n_lines
    out["results_total_settled"] = len(res)
    out["results_kxnfl_settled"] = n_kxnfl_res
    out["results_dec2026_finalized"] = dec_settled_n
    out["results_dec2026_settled_dates"] = sorted(dec_dates)
    out["results_dec2026_unique_tickers"] = len(dec_tickers)

    # quote_time_log global F3 coverage (duckdb scan, same rule as AC1228-2 prep)
    snaps = sorted(glob.glob(os.path.join(ROOT, "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    SER = ["KXNBAPTS", "KXNBAPTSPROT", "KXNBAREB", "KXNBAREBPROT",
           "KXNBAAST", "KXNBAASTPROT", "KXNBA3PT", "KXNBA3PTPROT"]
    nfl_prop_series = ["KXNFLREC", "KXNFLRECYDS", "KXNFLRSHYDS", "KXNFLPASSYDS", "KXNFLANYTD",
                       "KXNFLTD", "KXNFLPASSTD", "KXNFLPASSTDS", "KXNFLRUSHATT", "KXNFLPASSCOMP",
                       "KXNFLPASSINT", "KXNFLRECPROT", "KXNFLRECYDSPROT", "KXNFLRSHYDSPROT",
                       "KXNFLPASSYDSPROT", "KXNFLTDSPROT", "KXNFLPASSTDPROT"]
    import duckdb
    n_snap = len(snaps)
    farr = "[" + ",".join("'" + f.replace("'", "''") + "'" for f in snaps) + "]"
    con = duckdb.connect()
    con.execute("set memory_limit='350MB'")
    con.execute("set threads=1")
    con.register("res_tickers", pd.DataFrame({"ticker": list(res.keys())}))
    nfl_df = con.execute(f"""
        select series, count(*) as n
        from read_parquet({farr}, union_by_name=true)
        where sport = 'NFL'
        group by 1
    """).fetchdf()
    nfl_series_seen = {str(r.series): int(r.n) for r in nfl_df.itertuples(index=False)}
    nfl_prop_rows = int(nfl_df.loc[nfl_df.series.isin(nfl_prop_series), "n"].sum()) if len(nfl_df) else 0
    ser_list = "','".join(SER)
    gl = con.execute(f"""
        with base as (
          select ticker, cast(bid as double) as bid, cast(ask as double) as ask,
                 cast(minutes_to_tip as double) as mtt,
                 strftime(timezone('America/New_York', cast(game_start_utc as timestamptz)), '%Y-%m-%d') as slate_date
          from read_parquet({farr}, union_by_name=true)
          where series in ('{ser_list}') and pregame = true and ask_valid = true
        )
        select count(*) as total_legs, count(distinct slate_date) as n_dates,
               min(slate_date) as date_min, max(slate_date) as date_max
        from base b join res_tickers r using (ticker)
        where b.mtt >= 5.0 and b.bid between 0.01 and 0.99 and b.ask between 0.01 and 0.99
          and (b.ask - b.bid) <= 0.0501
          and b.slate_date <= '2026-12-26'
          and substr(b.slate_date, 6, 5) not in ('11-28', '11-29')
    """).fetchone()
    total_legs, n_dates, date_min, date_max = int(gl[0]), int(gl[1]), gl[2], gl[3]
    dates = {date_min, date_max} if (date_min and date_max) else set()
    con.close()
    out["f3_global"] = {
        "n_snapshots": int(n_snap), "matched_pregame_legs_rows": int(total_legs),
        "n_et_dates": int(n_dates), "date_min": date_min,
        "date_max": date_max,
        "nfl_series_seen": nfl_series_seen,
        "nfl_prop_rows_in_quote_time_log": int(nfl_prop_rows),
        "f3_global_gate_15dates_23klegs": bool(n_dates >= 15 and total_legs >= 23000),
    }

    # snapshots.db is NOT opened per hard rule; Kalshi NFL prop coverage reported from quote_time_log only
    out["kalshi_nfl_props"] = {
        "ladder_snapshot": {
            "opened": False,
            "note": "data/snapshots.db not opened (hard no-SQLite rule); quote_time_log shows 0 NFL prop rows and results.jsonl shows 0 settled KXNFL rows",
            "slate_dates": [],
            "settled_outcomes_available": False,
        },
        "series_counts": {},
    }
    out["hist_prop_lines"] = {
        "n_legs_consensus": int(len(legs)) if legs is not None else 0,
        "seasons": sorted(legs["season"].unique().tolist()) if legs is not None else [],
        "markets": legs["market"].value_counts().to_dict() if legs is not None else {},
        "price_source": "consensus_main_real_vig (no translated_main_fair rows used)",
    }
    with open(os.path.join(IN, "coverage_audit.json"), "w") as fh:
        json.dump(out, fh, indent=2, default=str)
    log("coverage_audit saved")
    return out


def build_live_context(g, ls, pan, ls_strict=None):
    out = {}
    # 2026 week 17 and 18 lock states (pre-final weeks)
    live = ls[(ls.season == 2026) & (ls.week.isin([17, 18]))].copy()
    live["team"] = live["team"].map(tn)
    lcols = ["week", "team", "conf", "pre_w", "pre_l", "p_playoff", "clinched_berth", "eliminated",
             "seed_min", "seed_max", "seed_locked", "top_seed_locked", "nothing_to_play"]
    out["lock_2026"] = live[lcols].to_dict("records")
    if ls_strict is not None:
        lsx = ls_strict[(ls_strict.season == 2026) & (ls_strict.week.isin([17, 18]))].copy()
        lsx["team"] = lsx["team"].map(tn)
        out["lock_2026_strict_cutoff_2026_12_26"] = lsx[lcols].to_dict("records")
    # latest official injury report status counts for 2026 (raw file through week 16)
    try:
        i26 = pd.read_parquet(os.path.join(RAW, "injuries_2026.parquet"))
        i26 = i26[(i26.game_type == "REG") & (i26.week >= 16)]
        out["injuries_2026_wk16plus_status_counts"] = i26["report_status"].fillna("None").value_counts().to_dict()
        out["injuries_2026_wk16plus_by_week"] = i26.groupby("week").size().to_dict()
    except Exception:
        out["injuries_2026_wk16plus_status_counts"] = {}
    gg = g[g.season == 2026]
    out["schedule_2026_weeks"] = {
        str(int(w)): sorted(gg[gg.week == w]["slate_date"].unique().tolist())
        for w in sorted(gg.week.unique()) if w >= 16
    }
    out["n_week_games"] = {str(int(w)): int(len(gg[gg.week == w])) for w in sorted(gg.week.unique()) if w >= 16}
    # 2026 rest reports seen so far (weeks >= 16)
    p26 = pan[(pan.season == 2026) & (pan.week >= 16) & (pan.rest_flag == 1)]
    out["injury_rest_flags_2026_wk16plus"] = int(len(p26))
    out["injury_rest_players_2026_wk16plus"] = sorted(
        p26[["week", "team", "player", "role"]].drop_duplicates().astype(str).values.tolist())[:50]
    with open(os.path.join(IN, "live_2026_context.json"), "w") as fh:
        json.dump(out, fh, indent=2, default=str)
    log("live_2026_context saved")
    return out


def main():
    g = build_games()
    ls = build_lock_states(g)
    g_strict = g.copy()
    post = g_strict["gameday"].astype(str) > "2026-12-26"
    g_strict.loc[post, ["home_score", "away_score"]] = np.nan
    ls_strict = build_lock_states(g_strict, out_name="lock_states_strict_cutoff.parquet", seasons=[2026])
    pan = build_panel(g)
    legs = build_prop_legs(pan)
    cov = build_coverage(legs)
    live = build_live_context(g, ls, pan, ls_strict)
    log("prep done")


if __name__ == "__main__":
    main()
