
import os, json, math, fcntl, sqlite3, subprocess, warnings, functools
from datetime import datetime, timezone
import numpy as np
import pandas as pd
from scipy import stats

print = functools.partial(print, flush=True)
warnings.filterwarnings("ignore")
ROOT = "/workspace/master-betting"
os.chdir(ROOT)
OUT = "research/creative/work/gb206"
HOLDOUT_START = "2026-12-28"

def cluster_edge(df, ask_col="ask", y_col="y_side", gcol="game_key"):
    n = len(df)
    if n < 10: return None
    g = df.groupby(gcol, observed=True).agg(sr=(y_col, "sum"), sa=(ask_col, "sum"), c=(y_col, "size"))
    G = len(g)
    if G < 3: return None
    hit = g["sr"].sum() / n
    ask = g["sa"].sum() / n
    diff = hit - ask
    resid = (g["sr"] - g["sa"]) - g["c"] * diff
    se = math.sqrt(max((G / max(G - 1, 1)) * float((resid ** 2).sum()) / (n ** 2), 1e-12))
    return dict(n=int(n), G=int(G), ask=float(ask), hit=float(hit), edge_pp=float(diff*100), se_pp=float(se*100),
                edge_per_risk=float(diff / max(1.0 - ask, 0.01)))

def test_veto_rule(df, keep_mask, ask_col="ask", y_col="y_side", gcol="game_key"):
    """Compare kept vs dropped on excess = y - ask with game-clustered SE."""
    k = df[keep_mask]
    d = df[~keep_mask]
    sk = cluster_edge(k, ask_col, y_col, gcol)
    sd = cluster_edge(d, ask_col, y_col, gcol)
    if not sk or not sd:
        return None
    lift_pp = sk["edge_pp"] - sd["edge_pp"]
    se_diff = math.sqrt(sk["se_pp"]**2 + sd["se_pp"]**2)
    z = lift_pp / max(se_diff, 1e-6)
    p_one = float(stats.norm.sf(z))
    return dict(
        n_kept=sk["n"], hit_kept=round(sk["hit"]*100, 2), ask_kept=round(sk["ask"]*100, 2), edge_kept_pp=round(sk["edge_pp"], 2),
        n_drop=sd["n"], hit_drop=round(sd["hit"]*100, 2), ask_drop=round(sd["ask"]*100, 2), edge_drop_pp=round(sd["edge_pp"], 2),
        lift_pp=round(lift_pp, 2), z=round(z, 2), p_one=p_one,
        epr_kept=round(sk["edge_per_risk"], 3), epr_drop=round(sd["edge_per_risk"], 3)
    )

# ==============================================================================
# LOAD PRE-HOLDOUT DATASETS (< 2026-12-28)
# ==============================================================================
klegs = pd.read_parquet(f"{OUT}/stage2_kalshi_legs.parquet")
klegs = klegs[(klegs["ask"] >= 0.85) & (klegs["ask"] <= 0.98)].copy()

# Compute buffer_z for NBA
klegs["l10_stat"] = np.select(
    [klegs["market_type"]=="prop_points", klegs["market_type"]=="prop_rebounds",
     klegs["market_type"]=="prop_assists", klegs["market_type"]=="prop_threes"],
    [klegs["l10_pts"], klegs["l10_reb"], klegs["l10_ast"], klegs["l10_fg3m"]], default=np.nan
)
klegs["l10_stat_sd"] = np.select(
    [klegs["market_type"]=="prop_points", klegs["market_type"]=="prop_rebounds",
     klegs["market_type"]=="prop_assists", klegs["market_type"]=="prop_threes"],
    [klegs["l10_pts_sd"], klegs["l10_reb_sd"], klegs["l10_ast_sd"], klegs["l10_fg3m_sd"]], default=np.nan
)
klegs["buffer_z"] = np.where(
    klegs["side"] == "yes",
    (klegs["l10_stat"] - klegs["line"]) / klegs["l10_stat_sd"].clip(lower=0.5),
    (klegs["line"] - klegs["l10_stat"]) / klegs["l10_stat_sd"].clip(lower=0.5)
)

nba_pre = klegs[klegs["sport"] == "NBA"].copy()
nhl_pre = klegs[klegs["sport"] == "NHL"].copy()

# NCAAB settled_last_pretip (split strictly into pre-holdout vs holdout!)
ncaab_raw = pd.read_parquet("research/ncaab/capture/settled_last_pretip.parquet")
ncaab_raw["obs_date"] = ncaab_raw["observed_at"].astype(str).str.slice(0, 10)
def prep_ncaab(df):
    ny = df.copy(); ny["side_bet"] = "yes"; ny["ask"] = pd.to_numeric(ny["ya"], errors="coerce"); ny["bid"] = pd.to_numeric(ny["yb"], errors="coerce")
    ny["y_side"] = ny["outcome"].astype(str).str.lower().isin(["yes","1","true","win"]).astype(float)
    nn = df.copy(); nn["side_bet"] = "no"; nn["ask"] = pd.to_numeric(nn["na"], errors="coerce"); nn["bid"] = pd.to_numeric(nn["nb"], errors="coerce")
    nn["y_side"] = nn["outcome"].astype(str).str.lower().isin(["no","0","false","loss"]).astype(float)
    out = pd.concat([ny, nn], ignore_index=True)
    out["spread_side"] = out["ask"] - out["bid"]
    out["game_key"] = out["game_id"].astype(str)
    return out[(out["ask"] >= 0.85) & (out["ask"] <= 0.98) & (out["bid"] > 0)].copy()

ncaab_pre = prep_ncaab(ncaab_raw[ncaab_raw["obs_date"] < HOLDOUT_START])
ncaab_ho  = prep_ncaab(ncaab_raw[ncaab_raw["obs_date"] >= HOLDOUT_START])

# Real tickets pre-holdout vs holdout
rlegs = pd.read_parquet(f"{OUT}/stage1_real_legs.parquet")
rlegs["y_side"] = rlegs["leg_won"].astype(float)
rlegs_pre = rlegs[(rlegs["game_date"].fillna("") < HOLDOUT_START) & (rlegs["ask"].notna()) & (rlegs["ask"] >= 0.85)].copy()
rlegs_ho  = rlegs[(rlegs["game_date"].fillna("") >= HOLDOUT_START) & (rlegs["ask"].notna()) & (rlegs["ask"] >= 0.85)].copy()
print(f"Holdout sizes available: NCAAB settled_last_pretip={len(ncaab_ho):,} legs ({ncaab_ho['game_key'].nunique()} games), Real tickets >=Dec28={len(rlegs_ho):,} legs")

# ==============================================================================
# TEST ALL 10 CANDIDATE RULES ON PRE-HOLDOUT + BENJAMINI-HOCHBERG CORRECTION
# ==============================================================================
tests = [
    ("R1a_NBA_CAP_MAX_ASK_95",    "NBA",   nba_pre,   nba_pre["ask"] <= 0.95),
    ("R1b_NCAAB_CAP_MAX_ASK_95",  "NCAAB", ncaab_pre, ncaab_pre["ask"] <= 0.95),
    ("R1c_NHL_CAP_MAX_ASK_95",    "NHL",   nhl_pre,   nhl_pre["ask"] <= 0.95),
    ("R2_NCAAB_VETO_TOTAL_YES",   "NCAAB", ncaab_pre, ~((ncaab_pre["series"].str.contains("TOTAL")) & (ncaab_pre["side_bet"] == "yes"))),
    ("R3_NCAAB_MAX_SPREAD_04",    "NCAAB", ncaab_pre, ncaab_pre["spread_side"] <= 0.04),
    ("R4_NBA_YES_MIN_FLOOR",      "NBA",   nba_pre[nba_pre["side"]=="yes"], ~((nba_pre[nba_pre["side"]=="yes"]["l10_min"] < 24) | (nba_pre[nba_pre["side"]=="yes"]["l10_min_cv"] > 0.20))),
    ("R5_NBA_BUFFER_Z_GE_075",    "NBA",   nba_pre[nba_pre["buffer_z"].notna()], nba_pre[nba_pre["buffer_z"].notna()]["buffer_z"] >= 0.75),
    ("R6_NBA_NO_BENCH_VETO",      "NBA",   nba_pre[nba_pre["side"]=="no"], ~((nba_pre[nba_pre["side"]=="no"]["l10_min"] < 26) | (nba_pre[nba_pre["side"]=="no"]["l10_min_cv"] > 0.20))),
    ("R7a_NBA_MP_ASK_GAP_GE_M02", "NBA",   nba_pre,   nba_pre["mp_minus_ask"] >= -0.02),
    ("R7b_NHL_MP_ASK_GAP_GE_M02", "NHL",   nhl_pre,   nhl_pre["mp_minus_ask"] >= -0.02),
    ("R8_REAL_MAX3_PER_GAME",     "ALL",   rlegs_pre, rlegs_pre["same_game_legs"] <= 3),
    ("R9_REAL_VETO_NHL_AST_NO",   "NHL",   rlegs_pre[rlegs_pre["sport"]=="NHL"], ~((rlegs_pre[rlegs_pre["sport"]=="NHL"]["mtype"]=="AST") & (rlegs_pre[rlegs_pre["sport"]=="NHL"]["side"]=="no"))),
]

results = []
for rid, sp, df_t, mask in tests:
    res = test_veto_rule(df_t, mask)
    if res:
        results.append(dict(rule_id=rid, sport=sp, **res))

res_df = pd.DataFrame(results).sort_values("p_one").reset_index(drop=True)
m = len(res_df)
res_df["q_bh"] = np.minimum.accumulate((res_df["p_one"] * m / (np.arange(m) + 1))[::-1])[::-1].clip(0, 1)
print("\n=== PRE-HOLDOUT MULTIPLE-TESTING TABLE (BENJAMINI-HOCHBERG FDR, m={}) ===".format(m))
print(res_df[["rule_id","sport","n_kept","edge_kept_pp","n_drop","edge_drop_pp","lift_pp","z","p_one","q_bh","epr_kept","epr_drop"]].to_string(index=False))

# ==============================================================================
# ONE-SHOT HOLDOUT CHECK (date >= 2026-12-28) — RUN EXACTLY ONCE!
# ==============================================================================
print("\n=== ONE-SHOT HOLDOUT VALIDATION (date >= 2026-12-28) ===")
ho_tests = [
    ("R1b_NCAAB_CAP_MAX_ASK_95", ncaab_ho, ncaab_ho["ask"] <= 0.95),
    ("R2_NCAAB_VETO_TOTAL_YES",  ncaab_ho, ~((ncaab_ho["series"].str.contains("TOTAL")) & (ncaab_ho["side_bet"] == "yes"))),
    ("R3_NCAAB_MAX_SPREAD_04",   ncaab_ho, ncaab_ho["spread_side"] <= 0.04),
]
# Combined NCAAB live policy check on holdout: ask <= 0.95 & spread <= 0.04 & not TOTAL YES
ho_comb_mask = (ncaab_ho["ask"] <= 0.95) & (ncaab_ho["spread_side"] <= 0.04) & (~((ncaab_ho["series"].str.contains("TOTAL")) & (ncaab_ho["side_bet"] == "yes")))
ho_tests.append(("COMBINED_NCAAB_V2_LIVE", ncaab_ho, ho_comb_mask))

ho_rows = []
for rid, df_h, mask in ho_tests:
    r = test_veto_rule(df_h, mask)
    if r: ho_rows.append(dict(rule_id=rid, **r))
print(pd.DataFrame(ho_rows)[["rule_id","n_kept","hit_kept","ask_kept","edge_kept_pp","n_drop","hit_drop","ask_drop","edge_drop_pp","lift_pp","z","p_one"]].to_string(index=False))

# ==============================================================================
# APPEND TO EXPERIMENT LEDGER (research/freebuff_runs/experiment_log.jsonl)
# ==============================================================================
ledger_path = "research/freebuff_runs/experiment_log.jsonl"
git_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).decode().strip()
ts_pt = datetime.now().isoformat(timespec="seconds")

with open(ledger_path, "a") as lf:
    fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
    for row in res_df.itertuples(index=False):
        status = "keep" if (row.q_bh <= 0.15 and row.lift_pp > 0) else "discard"
        entry = {
            "ts_pt": ts_pt,
            "study_id": "GB-206_win_loss_tier_attribution",
            "variant_id": row.rule_id,
            "parent_variant": "leg_policy_v2_baseline",
            "family": f"attribution_{row.sport.lower()}",
            "git_commit": git_sha,
            "harness_version": "gb206_v1",
            "preds_sha256": None,
            "oos_metric": {
                "edge_kept_pp": row.edge_kept_pp,
                "edge_drop_pp": row.edge_drop_pp,
                "lift_pp": row.lift_pp,
                "q_bh": round(float(row.q_bh), 5),
                "epr_kept": row.epr_kept,
                "epr_drop": row.epr_drop,
            },
            "brier": None,
            "log_loss": None,
            "roi_pre_fee": round(row.edge_kept_pp / 100.0, 5),
            "roi_post_fee": round(row.edge_kept_pp / 100.0, 5),
            "p_value": round(float(row.p_one), 6),
            "n": int(row.n_kept + row.n_drop),
            "status": status,
            "description": f"GB-206 {row.rule_id} ({row.sport}): lift={row.lift_pp:+.2f}pp, z={row.z:.2f}, p={row.p_one:.4g}, q_bh={row.q_bh:.4g}",
            "preds_path": "research/creative/work/gb206/stage4_results.csv",
            "note": "pre-holdout (<2026-12-28) game-clustered BH-FDR test; holdout >=2026-12-28 checked one-shot separately"
        }
        lf.write(json.dumps(entry) + "\n")
    lf.flush()
    os.fsync(lf.fileno())
    fcntl.flock(lf.fileno(), fcntl.LOCK_UN)

res_df.to_csv(f"{OUT}/stage4_results.csv", index=False)
pd.DataFrame(ho_rows).to_csv(f"{OUT}/stage4_holdout_oneshot.csv", index=False)
print(f"\nLogged {len(res_df)} variants to {ledger_path} and saved CSVs.")
