#!/usr/bin/env python3
"""Build compact panels for FBQ-FS-20261228-1812-0026 (goalie fatigue / B2B unders).

Local, lightweight, read-only derived files only. No SQLite opened, no writes outside
research/freebuff_runs/fbq_gfat_b2b_unders_work/.
"""
import glob, importlib.util, json, math, os, re, time, unicodedata
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
SRC = os.path.join(HERE, "fbq_gfat_alt_totals_work")
WORK = os.path.join(HERE, "fbq_gfat_b2b_unders_work")
os.makedirs(WORK, exist_ok=True)
T0 = time.time()
ET = "America/New_York"

def log(m):
    print(f"[{time.time()-T0:6.1f}s] {m}", flush=True)

NAME_TO_ABBREV = {
 'Anaheim Ducks':'ANA','Arizona Coyotes':'ARI','Boston Bruins':'BOS','Buffalo Sabres':'BUF',
 'Calgary Flames':'CGY','Carolina Hurricanes':'CAR','Chicago Blackhawks':'CHI','Colorado Avalanche':'COL',
 'Columbus Blue Jackets':'CBJ','Dallas Stars':'DAL','Detroit Red Wings':'DET','Edmonton Oilers':'EDM',
 'Florida Panthers':'FLA','Los Angeles Kings':'LAK','Minnesota Wild':'MIN','Montréal Canadiens':'MTL',
 'Montreal Canadiens':'MTL','Nashville Predators':'NSH','New Jersey Devils':'NJD','New York Islanders':'NYI',
 'New York Rangers':'NYR','Ottawa Senators':'OTT','Philadelphia Flyers':'PHI','Pittsburgh Penguins':'PIT',
 'San Jose Sharks':'SJS','Seattle Kraken':'SEA','St Louis Blues':'STL','St. Louis Blues':'STL',
 'Tampa Bay Lightning':'TBL','Toronto Maple Leafs':'TOR','Utah Hockey Club':'UTA','Utah Mammoth':'UTA',
 'Vancouver Canucks':'VAN','Vegas Golden Knights':'VGK','Washington Capitals':'WSH','Winnipeg Jets':'WPG',
}

def norm_name(x):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return ""
    s = unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9 ]", " ", s.lower())
    return re.sub(r"\s+", " ", s).strip()

def toi_to_sec(x):
    try:
        parts = str(x).split(":")
        return int(parts[0]) * 60 + int(parts[1])
    except Exception:
        return 0

def load_starter_and_appearance():
    log("building unified causal goalie starter/appearance logs")
    st_parts, ap_parts = [], []
    tg = pd.read_pickle(os.path.join(ROOT, "data", "projection_cache", "nhl_situ", "team_games.pkl"))
    t23 = tg[tg["season"] == 2023].copy()
    t23["gid"] = t23["gid"].astype(str)
    t23["date"] = pd.to_datetime(t23["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    sa = pd.to_numeric(t23["goalie_sa"], errors="coerce")
    ga = pd.to_numeric(t23["ga"], errors="coerce")
    en = pd.to_numeric(t23.get("en_ga"), errors="coerce").fillna(0.0)
    ga_ex = (ga - en).clip(lower=0.0)
    z = pd.DataFrame({
        "gid": t23["gid"], "date": t23["date"], "season": "2023-24",
        "team": t23["team"].astype(str), "opp": t23["opp"].astype(str),
        "starter": t23["goalie"].astype(str), "starter_name": np.nan,
        "saves": (sa - ga_ex).clip(lower=0.0),
        "shotsAgainst": sa, "goalsAgainst": ga_ex,
        "source": "team_games_2023",
    })
    st_parts.append(z)
    ap_parts.append(z[["gid", "date", "team", "starter"]].assign(source="team_games_2023"))

    cache_dir = os.path.join(ROOT, "research", "nhl", "goalie_features_cache")
    for tag, seas in [("20242025", "2024-25"), ("20252026", "2025-26"), ("20262027", "2026-27")]:
        d = pd.DataFrame(json.load(open(os.path.join(cache_dir, f"goalie_games_{tag}.json"))))
        d["gid"] = d["gameId"].astype(str)
        d["date"] = pd.to_datetime(d["gameDate"], errors="coerce").dt.strftime("%Y-%m-%d")
        d["starter"] = d["playerId"].astype(str)
        d["team"] = d["teamAbbrev"].astype(str)
        d["opp"] = d["opponentTeamAbbrev"].astype(str)
        gp = pd.to_numeric(d["gamesPlayed"], errors="coerce").fillna(0.0)
        gs = pd.to_numeric(d["gamesStarted"], errors="coerce").fillna(0.0)
        ap = d[gp >= 1][["gid", "date", "team", "starter"]].copy()
        ap["source"] = f"goalie_json_{seas}"
        ap_parts.append(ap)
        s = d[gs == 1].copy()
        z = pd.DataFrame({
            "gid": s["gid"], "date": s["date"], "season": seas,
            "team": s["team"], "opp": s["opp"], "starter": s["starter"],
            "starter_name": s["goalieFullName"].astype(str),
            "saves": pd.to_numeric(s["saves"], errors="coerce"),
            "shotsAgainst": pd.to_numeric(s["shotsAgainst"], errors="coerce"),
            "goalsAgainst": pd.to_numeric(s["goalsAgainst"], errors="coerce"),
            "source": f"goalie_json_{seas}",
        })
        st_parts.append(z)

    have_gids = set(pd.concat(st_parts, ignore_index=True)["gid"].astype(str))
    box_rows = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "raw", "nhl_box", "*.json"))):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        gid = str(o.get("id"))
        st_utc = o.get("startTimeUTC")
        if not st_utc or gid in have_gids:
            continue
        dt_et = pd.to_datetime(st_utc, utc=True, errors="coerce").tz_convert(ET)
        if pd.isna(dt_et):
            continue
        date = dt_et.strftime("%Y-%m-%d")
        if date < "2026-10-21" or date > "2026-12-26":
            continue
        pbg = o.get("playerByGameStats", {})
        for side_key, side_key2 in [("homeTeam", "awayTeam"), ("awayTeam", "homeTeam")]:
            tm = o.get(side_key, {}).get("abbrev")
            opp = o.get(side_key2, {}).get("abbrev")
            if not tm:
                continue
            gl = (pbg.get(side_key, {}) or {}).get("goalies", []) or []
            if not gl:
                continue
            starter_pid = None
            for g in gl:
                if g.get("starter") is True:
                    starter_pid = str(g.get("playerId"))
                    break
            if starter_pid is None:
                best = max(gl, key=lambda g: toi_to_sec(g.get("toi", "00:00")))
                starter_pid = str(best.get("playerId"))
            for g in gl:
                pid = str(g.get("playerId"))
                toi = toi_to_sec(g.get("toi", "00:00"))
                if toi <= 0 and pid != starter_pid:
                    continue
                nm = (g.get("name") or {}).get("default")
                rec = {
                    "gid": gid, "date": date, "season": "2026-27", "team": tm, "opp": opp,
                    "starter": pid, "starter_name": nm,
                    "saves": pd.to_numeric(g.get("saves"), errors="coerce"),
                    "shotsAgainst": pd.to_numeric(g.get("shotsAgainst"), errors="coerce"),
                    "goalsAgainst": pd.to_numeric(g.get("goalsAgainst"), errors="coerce"),
                    "source": "box_json_ext",
                }
                if pid == starter_pid:
                    box_rows.append(rec)
                ap_parts.append(pd.DataFrame([{"gid": gid, "date": date, "team": tm,
                                               "starter": pid, "source": "box_json_ext"}]))
    if box_rows:
        st_parts.append(pd.DataFrame(box_rows))

    st = pd.concat(st_parts, ignore_index=True, sort=False)
    ap = pd.concat(ap_parts, ignore_index=True, sort=False)
    st = st.drop_duplicates(["gid", "team"], keep="first").reset_index(drop=True)
    ap = ap.drop_duplicates(["gid", "team", "starter"], keep="first").reset_index(drop=True)
    st["date_dt"] = pd.to_datetime(st["date"], errors="coerce")
    ap["date_dt"] = pd.to_datetime(ap["date"], errors="coerce")
    log(f"starter_log rows={len(st):,} games={st['gid'].nunique():,} dates={st['date'].min()}..{st['date'].max()} "
        f"seasons={st['season'].value_counts().to_dict()}; appearance rows={len(ap):,}")
    return st, ap

def add_causal_flags(st, ap):
    log("computing causal team/goalie flags from prior games only")
    st = st.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    out = []
    for team, g in st.groupby("team", sort=False):
        g = g.reset_index()
        n = len(g)
        dates = g["date_dt"].to_numpy()
        starters = g["starter"].astype(str).to_numpy()
        gids = g["gid"].astype(str).to_numpy()
        for i in range(n):
            d = dates[i]
            prior10 = starters[max(0, i - 10):i]
            if len(prior10) == 0:
                backup = 0.0
            else:
                vals, cnt = np.unique(prior10, return_counts=True)
                mx = cnt.max()
                tied = set(vals[cnt == mx])
                mode = None
                for s in prior10[::-1]:
                    if s in tied:
                        mode = s
                        break
                backup = 1.0 if starters[i] != mode else 0.0
            if i == 0:
                share = np.nan
            else:
                prior_rows = g.iloc[max(0, i - 82):i]
                pdt = pd.to_datetime(prior_rows["date_dt"]).to_numpy()
                mask = (pd.Timestamp(d) - pd.to_datetime(pdt)).days < 200
                pr = prior_rows[mask]
                share = float((pr["starter"].astype(str) == starters[i]).mean()) if len(pr) else np.nan
            tb2b = 0.0
            if i > 0:
                prev = pd.Timestamp(dates[i - 1])
                if (pd.Timestamp(d) - prev).days == 1:
                    tb2b = 1.0
            starter_changed = 0.0
            if i > 0:
                starter_changed = 1.0 if starters[i] != starters[i - 1] else 0.0
            out.append((gids[i], team, starters[i], backup, share, tb2b, starter_changed))
    fl = pd.DataFrame(out, columns=["gid", "_team", "starter_key", "backup", "start_share",
                                    "team_b2b", "starter_changed"])
    fl["team"] = fl["_team"]
    st["starter_key"] = st["starter"].astype(str)
    st = st.merge(fl[["gid", "team", "starter_key", "backup", "start_share", "team_b2b", "starter_changed"]],
                  on=["gid", "team", "starter_key"], how="left")
    st = st.drop(columns=["starter_key"])

    ap = ap.drop_duplicates(["starter", "gid", "date"]).copy()
    ap = ap.sort_values(["starter", "date_dt", "gid"]).reset_index(drop=True)
    ga = ap.groupby("starter", sort=False)
    ap["prev_app_date"] = ga["date_dt"].shift(1)
    ap["g_rest"] = (ap["date_dt"] - ap["prev_app_date"]).dt.days
    ap["g_rest"] = ap["g_rest"].where(ap["g_rest"].notna(), 30.0).clip(lower=0)
    ap["g_b2b"] = np.where(ap["prev_app_date"].notna() &
                           ((ap["date_dt"] - ap["prev_app_date"]).dt.days == 1), 1.0, 0.0)
    apk = ap[["gid", "team", "starter", "g_rest", "g_b2b"]].rename(columns={"starter": "starter_key"})
    apk["starter_key"] = apk["starter_key"].astype(str)
    st["starter_key"] = st["starter"].astype(str)
    st = st.merge(apk, on=["gid", "team", "starter_key"], how="left")
    st["g_rest"] = pd.to_numeric(st["g_rest"], errors="coerce").fillna(30.0)
    st["g_b2b"] = pd.to_numeric(st["g_b2b"], errors="coerce").fillna(0.0)
    st = st.sort_values(["starter", "date_dt", "gid"]).reset_index(drop=True)
    st["prev5_saves_mean"] = (st.groupby("starter", sort=False)["saves"]
                              .transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean()))
    st["season"] = st["season"].astype(str)
    log(f"flags computed: backup_mean={st['backup'].mean():.4f} team_b2b={st['team_b2b'].mean():.4f} "
        f"g_b2b={st['g_b2b'].mean():.4f} start_share_nn={st['start_share'].notna().mean():.3f}")
    return st

def add_variant_flags(g):
    d = g.copy()
    def num(c):
        if c not in d.columns:
            return pd.Series(np.nan, index=d.index, dtype=float)
        return pd.to_numeric(d[c], errors="coerce")
    bin_cols = ["bk_backup_h", "bk_backup_a", "bk_gb2b_h", "bk_gb2b_a",
                "bk_team_b2b_h", "bk_team_b2b_a"]
    for c in bin_cols:
        d[c] = num(c).fillna(0.0)
    for c in ["bk_rest_h", "bk_rest_a"]:
        d[c] = num(c).fillna(30.0)
    sh_h = num("bk_share_h"); sh_a = num("bk_share_a")
    bh, ba = d["bk_backup_h"].to_numpy(float), d["bk_backup_a"].to_numpy(float)
    gh, ga_ = d["bk_gb2b_h"].to_numpy(float), d["bk_gb2b_a"].to_numpy(float)
    th, ta = d["bk_team_b2b_h"].to_numpy(float), d["bk_team_b2b_a"].to_numpy(float)
    shv, sav = sh_h.to_numpy(float), sh_a.to_numpy(float)
    rh, ra = d["bk_rest_h"].to_numpy(float), d["bk_rest_a"].to_numpy(float)
    d["V0_b2b_goalie"] = ((gh >= 1) | (ga_ >= 1)).astype(float)
    d["V1_backup_any"] = ((bh >= 1) | (ba >= 1)).astype(float)
    d["V2_backup_both"] = ((bh >= 1) & (ba >= 1)).astype(float)
    d["V3_team_b2b"] = ((th >= 1) | (ta >= 1)).astype(float)
    d["V4_team_b2b_backup"] = (((th >= 1) & (bh >= 1)) | ((ta >= 1) & (ba >= 1))).astype(float)
    d["V5_team_b2b_starter"] = (((th >= 1) & (bh < 1)) | ((ta >= 1) & (ba < 1))).astype(float)
    sh_lt = (np.isfinite(shv) & (shv < 0.5)) | (np.isfinite(sav) & (sav < 0.5))
    d["V6_backup_share_lt50"] = sh_lt.astype(float)
    d["V7_backup_on_goalie_b2b"] = (((bh >= 1) & (gh >= 1)) | ((ba >= 1) & (ga_ >= 1))).astype(float)
    d["V8_backup_home"] = (bh >= 1).astype(float)
    d["V9_backup_away"] = (ba >= 1).astype(float)
    d["V10_rested_nonbackup_both"] = (((rh >= 3) & (bh < 1)) & ((ra >= 3) & (ba < 1))).astype(float)
    d["V11_backup_or_b2b_goalie"] = (((bh >= 1) | (ba >= 1) | (gh >= 1) | (ga_ >= 1))).astype(float)
    return d

VARIANT_IDS = [
    "V0_b2b_goalie", "V1_backup_any", "V2_backup_both", "V3_team_b2b",
    "V4_team_b2b_backup", "V5_team_b2b_starter", "V6_backup_share_lt50",
    "V7_backup_on_goalie_b2b", "V8_backup_home", "V9_backup_away",
    "V10_rested_nonbackup_both", "V11_backup_or_b2b_goalie",
]
PRIMARY_VARIANT = "V4_team_b2b_backup"

def add_side_flags(df, team_col, sfx):
    cols = ["gid", "team", "backup", "g_b2b", "team_b2b", "g_rest", "start_share", "starter", "starter_name"]
    m = st_flags[cols].copy()
    m["team"] = m["team"].astype(str)
    m = m.rename(columns={"backup": f"bk_backup_{sfx}", "g_b2b": f"bk_gb2b_{sfx}", "team_b2b": f"bk_team_b2b_{sfx}", "g_rest": f"bk_rest_{sfx}", "start_share": f"bk_share_{sfx}", "starter": f"bk_starter_{sfx}", "starter_name": f"bk_starter_name_{sfx}"})
    out = df.merge(m, left_on=["gid", team_col], right_on=["gid", "team"], how="left")
    if "team" in out.columns and team_col != "team":
        out = out.drop(columns=["team"])
    return out

log("STEP 1: starter/appearance logs")
st_raw, ap_raw = load_starter_and_appearance()
st_flags = add_causal_flags(st_raw, ap_raw)
st_flags.to_parquet(os.path.join(WORK, "goalie_starter_flags.parquet"), index=False)
log(f"starter flags saved rows={len(st_flags):,}")

log("validating flags against research/nhl/goalie_features_cache/team_goalie_flags.pkl")
try:
    ref = pd.read_pickle(os.path.join(ROOT, "research", "nhl", "goalie_features_cache", "team_goalie_flags.pkl"))
    ref["gid"] = ref["gameId"].astype(str)
    ours = st_flags[st_flags["season"].isin(["2024-25", "2025-26", "2026-27"])]
    mm = ref.merge(ours[["gid", "team", "backup", "g_b2b", "team_b2b", "g_rest"]], on=["gid", "team"],
                   suffixes=("_ref", "_our"), how="inner")
    valid = {
        "ref_rows": int(len(ref)), "ours_rows_2024plus": int(len(ours)), "overlap_rows": int(len(mm)),
        "backup_ref_mean": float(pd.to_numeric(mm["backup_ref"], errors="coerce").mean()),
        "backup_our_mean": float(pd.to_numeric(mm["backup_our"], errors="coerce").mean()),
        "backup_agree": float((pd.to_numeric(mm["backup_ref"], errors="coerce") == pd.to_numeric(mm["backup_our"], errors="coerce")).mean()),
        "team_b2b_agree": float((pd.to_numeric(mm["team_b2b_ref"], errors="coerce") == pd.to_numeric(mm["team_b2b_our"], errors="coerce")).mean()),
        "g_b2b_agree": float((pd.to_numeric(mm["g_b2b_ref"], errors="coerce") == pd.to_numeric(mm["g_b2b_our"], errors="coerce")).mean()),
        "g_b2b_ref_mean": float(pd.to_numeric(mm["g_b2b_ref"], errors="coerce").mean()),
        "g_b2b_our_mean": float(pd.to_numeric(mm["g_b2b_our"], errors="coerce").mean()),
    }
    log(f"validation: {valid}")
except Exception as e:
    valid = {"error": str(e)}
    log(f"validation error: {e}")
json.dump(valid, open(os.path.join(WORK, "flags_validation.json"), "w"), indent=2)

log("STEP 2: hist_games + variant flags")
hg = pd.read_parquet(os.path.join(SRC, "hist_games.parquet"))
hg["gid"] = hg["gid"].astype(str)
hg["date"] = hg["date"].astype(str)
hg["team_h"] = hg["team_h"].astype(str); hg["team_a"] = hg["team_a"].astype(str)
hg = add_side_flags(hg, "team_h", "h")
hg = add_side_flags(hg, "team_a", "a")
cov_h = float(hg["bk_backup_h"].notna().mean()); cov_a = float(hg["bk_backup_a"].notna().mean())
log(f"hist flag merge coverage h={cov_h:.4f} a={cov_a:.4f} by_season={hg.groupby('season')['bk_backup_h'].apply(lambda s: s.notna().mean()).round(4).to_dict()}")
for c in ["bk_backup_h", "bk_backup_a", "bk_gb2b_h", "bk_gb2b_a", "bk_team_b2b_h", "bk_team_b2b_a"]:
    hg[c] = pd.to_numeric(hg[c], errors="coerce").fillna(0.0)
for c in ["bk_rest_h", "bk_rest_a"]:
    hg[c] = pd.to_numeric(hg[c], errors="coerce").fillna(30.0)
hg = add_variant_flags(hg)
keep = (["gid", "date", "season", "team_h", "team_a", "total", "close_tot", "close_p_over"]
        + [c for c in hg.columns if c.startswith("bk_")] + VARIANT_IDS)
hg_out = hg[keep].copy()
hg_out.to_parquet(os.path.join(WORK, "hist_games_b2b.parquet"), index=False)
log(f"hist_games_b2b {hg_out.shape} trigger shares={ {v: round(float(hg_out[v].mean()),4) for v in VARIANT_IDS} }")

log("STEP 3: hist_alt_totals + variant flags")
ha = pd.read_parquet(os.path.join(SRC, "hist_alt_totals.parquet"))
ha["gid"] = ha["gid"].astype(str); ha["date"] = ha["date"].astype(str)
vmap = hg_out[["gid"] + VARIANT_IDS]
ha = ha.merge(vmap, on="gid", how="left")
for v in VARIANT_IDS:
    ha[v] = pd.to_numeric(ha[v], errors="coerce").fillna(0.0)
ha.to_parquet(os.path.join(WORK, "hist_alt_totals_b2b.parquet"), index=False)
log(f"hist_alt_totals_b2b {ha.shape} games={ha['gid'].nunique()} seasons={ha['season'].value_counts().to_dict()} "
    f"trigger_games={ {v: int(ha.loc[ha[v]>=1,'gid'].nunique()) for v in [PRIMARY_VARIANT,'V0_b2b_goalie','V3_team_b2b']} }")

log("STEP 4: F3 KXNHLTOTAL panel + variant flags")
f3_all = pd.read_parquet(os.path.join(SRC, "f3_panel.parquet"))
f3 = f3_all[f3_all["market"] == "total"].copy().reset_index(drop=True)
if "total" not in f3.columns:
    f3["total"] = pd.to_numeric(f3.get("total_map"), errors="coerce")
f3["gid"] = f3["gid"].astype(str)
f3["date"] = f3["date"].astype(str)
f3["sd"] = f3["sd"].astype(str)
f3["team_h_map"] = f3["team_h_map"].astype(str)
f3["team_a_map"] = f3["team_a_map"].astype(str)
f3 = add_side_flags(f3, "team_h_map", "h")
f3 = add_side_flags(f3, "team_a_map", "a")
cov_h3 = float(f3["bk_backup_h"].notna().mean()); cov_a3 = float(f3["bk_backup_a"].notna().mean())
log(f"F3 total rows={len(f3)} games={f3['gid'].nunique()} dates={f3['sd'].nunique()} "
    f"flag merge h={cov_h3:.4f} a={cov_a3:.4f} date_mismatch={(f3['date']!=f3['sd']).sum()}")
for c in ["bk_backup_h", "bk_backup_a", "bk_gb2b_h", "bk_gb2b_a", "bk_team_b2b_h", "bk_team_b2b_a"]:
    f3[c] = pd.to_numeric(f3[c], errors="coerce").fillna(0.0)
for c in ["bk_rest_h", "bk_rest_a"]:
    f3[c] = pd.to_numeric(f3[c], errors="coerce").fillna(30.0)
f3 = add_variant_flags(f3)
f3_cols = ["ticker", "series", "line", "gk", "sd", "snapshot_ts", "mtt", "game_start_utc",
           "yb", "ya", "nb", "na", "sp_yes", "sp_no", "mid_yes", "mid_no", "fair_mid_yes",
           "fair_b1_yes", "gid", "date", "team_h_map", "team_a_map", "total", "main_line",
           "conf_h", "conf_a", "conf_ticker"] + [c for c in f3.columns if c.startswith("bk_")] + VARIANT_IDS
f3_cols = [c for c in f3_cols if c in f3.columns]
f3_out = f3[f3_cols].copy()
f3_out.to_parquet(os.path.join(WORK, "f3_panel_b2b.parquet"), index=False)
f3g = f3_out.drop_duplicates("gid")
log(f"F3 total games={len(f3g)} trigger_games={ {v: int((f3g[v]>=1).sum()) for v in VARIANT_IDS} }")

log("STEP 5: saves outcome panel")
so = st_flags[st_flags["season"].isin(["2024-25", "2025-26", "2026-27"])].copy()
so = so[so["saves"].notna()].copy()
so_cols = ["gid", "date", "season", "team", "opp", "starter", "starter_name", "saves",
           "shotsAgainst", "goalsAgainst", "backup", "g_b2b", "team_b2b", "g_rest",
           "start_share", "starter_changed", "prev5_saves_mean", "source"]
so = so[[c for c in so_cols if c in so.columns]].copy()
so["date"] = so["date"].astype(str)
so.to_parquet(os.path.join(WORK, "saves_outcome.parquet"), index=False)
log(f"saves_outcome rows={len(so):,} seasons={so['season'].value_counts().to_dict()} mean_saves={so['saves'].mean():.2f}")

log("STEP 6: Dabble saves-prop board panel")
rows = []
for f in sorted(glob.glob(os.path.join(ROOT, "data", "dabble_board", "*.json"))):
    try:
        d = json.load(open(f))
    except Exception:
        continue
    ts = d.get("fetched_at")
    for r in d.get("rows", []):
        if str(r.get("league", "")).lower() != "nhl":
            continue
        if str(r.get("stat", "")).lower() != "saves":
            continue
        rr = dict(r)
        rr["board_ts"] = ts
        rr["board_file"] = os.path.basename(f)
        rows.append(rr)
raw = pd.DataFrame(rows)
raw["board_dt"] = pd.to_datetime(raw["board_ts"], utc=True, errors="coerce")
raw["start_dt"] = pd.to_datetime(raw["start_utc"], utc=True, errors="coerce")
raw = raw[raw["board_dt"] < raw["start_dt"]].copy()
raw["et_date"] = raw["start_dt"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
raw["line"] = pd.to_numeric(raw["line"], errors="coerce")
raw["over_price"] = pd.to_numeric(raw["over_price"], errors="coerce")
raw["under_price"] = pd.to_numeric(raw["under_price"], errors="coerce")
log(f"dabble saves raw pregame rows={len(raw)} files={raw['board_file'].nunique()} fixtures={raw['fixture_id'].nunique()}")
agg = (raw.groupby(["fixture_id", "game", "start_utc", "et_date", "player", "line", "board_dt"], as_index=False)
       .agg(over_price=("over_price", "mean"), under_price=("under_price", "mean"),
            board_file=("board_file", "last")))
agg = agg.sort_values(["fixture_id", "player", "board_dt", "line"])
latest = agg.groupby(["fixture_id", "player"], as_index=False).tail(1).copy()
latest["away_name"] = latest["game"].str.split(" @ ").str[0].str.strip()
latest["home_name"] = latest["game"].str.split(" @ ").str[1].str.strip()
latest["away"] = latest["away_name"].map(NAME_TO_ABBREV)
latest["home"] = latest["home_name"].map(NAME_TO_ABBREV)
latest["player_norm"] = latest["player"].map(norm_name)

st_flags["starter_norm"] = st_flags["starter_name"].map(norm_name)
matched = []
dnp = 0
for _, r in latest.iterrows():
    hit = None
    for tm in [r["away"], r["home"]]:
        if not isinstance(tm, str):
            continue
        cand = st_flags[(st_flags["date"] == r["et_date"]) & (st_flags["team"] == tm)]
        if len(cand) and (cand["starter_norm"] == r["player_norm"]).any():
            hit = cand[cand["starter_norm"] == r["player_norm"]].iloc[0]
            break
    if hit is None:
        dnp += 1
        continue
    z = {
        "fixture_id": r["fixture_id"], "game": r["game"], "et_date": r["et_date"],
        "player": r["player"], "team": hit["team"], "opp": hit["opp"],
        "gid": hit["gid"], "line": r["line"], "over_price": r["over_price"],
        "under_price": r["under_price"], "board_dt": r["board_dt"].isoformat(),
        "actual_saves": float(hit["saves"]), "shotsAgainst": float(hit["shotsAgainst"]),
        "goalsAgainst": float(hit["goalsAgainst"]),
        "backup": float(hit["backup"]), "g_b2b": float(hit["g_b2b"]),
        "team_b2b": float(hit["team_b2b"]), "g_rest": float(hit["g_rest"]),
        "start_share": (float(hit["start_share"]) if pd.notna(hit["start_share"]) else np.nan),
        "starter_changed": float(hit["starter_changed"]),
    }
    oc = st_flags[(st_flags["gid"] == hit["gid"]) & (st_flags["team"] == hit["opp"])]
    if len(oc):
        z["opp_backup"] = float(oc.iloc[0]["backup"])
        z["opp_g_b2b"] = float(oc.iloc[0]["g_b2b"])
        z["opp_team_b2b"] = float(oc.iloc[0]["team_b2b"])
    else:
        z["opp_backup"] = np.nan; z["opp_g_b2b"] = np.nan; z["opp_team_b2b"] = np.nan
    matched.append(z)
sv = pd.DataFrame(matched)
if len(sv):
    sv["y_over"] = (sv["actual_saves"] > sv["line"]).astype(float)
    sv["y_under"] = (sv["actual_saves"] < sv["line"]).astype(float)
    sv["push"] = (sv["actual_saves"] == sv["line"]).astype(float)
    sv["over_roi"] = np.where(sv["y_over"] == 1, sv["over_price"] - 1.0, -1.0)
    sv["under_roi"] = np.where(sv["y_under"] == 1, sv["under_price"] - 1.0, -1.0)
    sv["bias_saves_minus_line"] = sv["actual_saves"] - sv["line"]
    sv["imp_over"] = 1.0 / sv["over_price"]
    sv["imp_under"] = 1.0 / sv["under_price"]
    sv["fair_p_over"] = sv["imp_over"] / (sv["imp_over"] + sv["imp_under"])
sv.to_parquet(os.path.join(WORK, "saves_dabble.parquet"), index=False)
log(f"dabble saves matched starters={len(sv)} dnp_void={dnp} games={sv['fixture_id'].nunique() if len(sv) else 0} "
    f"dates={sv['et_date'].nunique() if len(sv) else 0} backup_share={(sv['backup'].mean() if len(sv) else None)}")
if len(sv):
    log(sv[["et_date", "player", "team", "line", "actual_saves", "backup", "team_b2b", "g_b2b"]].head(20).to_string())

log("STEP 7: global F3 coverage audit <= 2026-12-26")
import duckdb
files = sorted(glob.glob(os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")))
farr = "['" + "','".join(files) + "']"
con = duckdb.connect()
con.execute("SET memory_limit='512MB'")
con.execute("SET threads=2")
q_all = con.execute(f"""
 SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
   count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
   min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
   max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
 FROM read_parquet({farr}, union_by_name=True)""").df().iloc[0].to_dict()
q_cut = con.execute(f"""
 SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
   count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
   min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
   max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
 FROM read_parquet({farr}, union_by_name=True)
 WHERE CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) <= DATE '2026-12-26'""").df().iloc[0].to_dict()
con.close()
n_res = 0; res_dates_all = set(); res_dates_cut = set()
for line in open(os.path.join(ROOT, "research", "forward_tracker", "results.jsonl"), encoding="utf-8"):
    line = line.strip()
    if not line:
        continue
    try:
        o = json.loads(line)
    except Exception:
        continue
    n_res += 1
    ts = o.get("settled") or o.get("fetched_at")
    if ts:
        try:
            dt = pd.Timestamp(ts).tz_convert(ET).date()
            res_dates_all.add(str(dt))
            if str(dt) <= "2026-12-26":
                res_dates_cut.add(str(dt))
        except Exception:
            pass
def _clean(d):
    return {k: (str(v) if str(type(v)).startswith("<class 'pandas") else
                (int(v) if hasattr(v, 'item') and not isinstance(v, str) else v)) for k, v in d.items()}
full_gate = bool(int(q_cut["et_dates"]) >= 15 and int(q_cut["legs"]) >= 23000 and n_res >= 23000 and len(res_dates_cut) >= 15)
cov = {
    "quote_time_log_all": _clean(q_all),
    "quote_time_log_le_2026_12_26": _clean(q_cut),
    "results_jsonl_all": {"n_rows": n_res, "unique_settled_dates": len(res_dates_all),
                          "date_min": min(res_dates_all) if res_dates_all else None,
                          "date_max": max(res_dates_all) if res_dates_all else None},
    "results_jsonl_le_2026_12_26": {"n_rows": n_res, "unique_settled_dates": len(res_dates_cut),
                                    "date_min": min(res_dates_cut) if res_dates_cut else None,
                                    "date_max": max(res_dates_cut) if res_dates_cut else None},
    "full_f3_coverage_gate": full_gate,
    "f3_panel_coverage": {
        "rows": int(len(f3_out)), "tickers": int(f3_out["ticker"].nunique()),
        "games": int(f3_out["gid"].nunique()), "dates": int(f3_out["sd"].nunique()),
        "date_min": str(f3_out["sd"].min()), "date_max": str(f3_out["sd"].max()),
        "flag_merge_h": cov_h3, "flag_merge_a": cov_a3,
        "date_mismatch": int((f3_out["date"] != f3_out["sd"]).sum()),
        "trigger_game_counts": {v: int((f3g[v] >= 1).sum()) for v in VARIANT_IDS},
        "conf_pretip_ticker_share": float(pd.to_numeric(f3_out.get("conf_ticker"), errors="coerce").fillna(0).mean()),
        "note": "F3 panel restricted to ET slate_date <= 2026-12-26; KXNHLTOTAL real asks spread<=0.05",
    },
    "hist_coverage": {
        "rows": int(len(hg_out)), "games": int(hg_out["gid"].nunique()),
        "seasons": {str(k): int(v) for k, v in hg_out["season"].value_counts().items()},
        "date_min": str(hg_out["date"].min()), "date_max": str(hg_out["date"].max()),
        "flag_merge_h": cov_h, "flag_merge_a": cov_a,
        "trigger_game_counts": {v: int((hg_out[v] >= 1).sum()) for v in VARIANT_IDS},
        "alt_odds_rows": int(len(ha)), "alt_odds_games": int(ha["gid"].nunique()),
        "alt_odds_seasons": {str(k): int(v) for k, v in ha["season"].value_counts().items()},
    },
    "saves_prop_coverage": {
        "dabble_board_files": len(glob.glob(os.path.join(ROOT, "data", "dabble_board", "*.json"))),
        "raw_pregame_rows": int(len(raw)),
        "matched_starter_rows": int(len(sv)),
        "dnp_or_void_rows": int(dnp),
        "games": int(sv["fixture_id"].nunique()) if len(sv) else 0,
        "et_dates": sorted(sv["et_date"].unique().tolist()) if len(sv) else [],
        "outcome_rows_2024plus": int(len(so)),
        "kalshi_saves_series_present": False,
        "historical_sportsbook_saves_odds_present": False,
        "note": ("Real saves-prop lines/prices exist only on the Dabble board (Nov 10-14 2026 ET, 5 dates); "
                 "quote_time_log has no saves series and odds_api_historical/odds_hist have no goalie saves market."),
    },
    "flags_validation": valid,
}
json.dump(cov, open(os.path.join(WORK, "coverage_audit.json"), "w"), indent=2, default=str)
log(f"coverage gate={full_gate} Q<=cut={cov['quote_time_log_le_2026_12_26']}")

log("STEP 8: maker_fill_simulator on shadow_sim.parquet")
try:
    mspec = importlib.util.spec_from_file_location("mfs", os.path.join(HERE, "fbq732_work", "maker_fill_simulator.py"))
    ms = importlib.util.module_from_spec(mspec); mspec.loader.exec_module(ms)
    sdf = ms.standardize_shadow_cache(os.path.join(HERE, "fbq404_work", "shadow_sim.parquet"))
    sdf["series"] = sdf["series"].astype(str)
    sdf["ticker"] = sdf["ticker"].astype(str)
    nhl = sdf[sdf["sport"].astype(str).str.upper() == "NHL"].copy()
    f3_tot_tickers = set(f3_out["ticker"].astype(str))
    overlap = int(nhl["ticker"].isin(f3_tot_tickers).sum())
    maker = {
        "source": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
        "simulator": "research/freebuff_runs/fbq732_work/maker_fill_simulator.py",
        "n_rows_total": int(len(sdf)),
        "n_rows_nhl": int(len(nhl)),
        "nhl_series_counts": {str(k): int(v) for k, v in nhl["series"].value_counts().items()},
        "f3_total_tickers": int(len(f3_tot_tickers)),
        "overlap_rows_nhl_total_panel": overlap,
        "target_series": ["KXNHLTOTAL"],
        "maker_claim_allowed": bool(overlap > 0),
        "note": ("shadow_sim.parquet has zero KXNHLTOTAL rows; fill-conditional maker simulation cannot be run on "
                 "the target total panel. Diagnostic on available NHL KXNHLPTS shadow legs only; no maker ROI/EDGE claim."),
    }
    if len(nhl) > 0:
        try:
            stt = ms.cell_stats(nhl, "L_bid", "fill_bid", B=300, seed=20261228, include_date=True)
            pt = (stt or {}).get("point", {}) or {}
            maker["nhl_pts_fill_diagnostic_bid"] = {
                k: (float(v) if isinstance(v, (int, float, np.number)) and np.isfinite(v) else None)
                for k, v in pt.items()
                if k in ["n", "n_games", "n_dates", "fill_rate", "y_all", "y_fill",
                         "adverse_vs_all", "adverse_vs_unfilled", "realized_minus_ask",
                         "roi_uncond_ceil", "roi_fill_ceil"]
            }
        except Exception as e:
            maker["diagnostic_error"] = str(e)
except Exception as e:
    maker = {"available": False, "error": str(e)}
json.dump(maker, open(os.path.join(WORK, "maker_sim.json"), "w"), indent=2, default=str)
log(f"maker overlap={maker.get('overlap_rows_nhl_total_panel')} claim_allowed={maker.get('maker_claim_allowed')}")
log("DONE build_panels")
