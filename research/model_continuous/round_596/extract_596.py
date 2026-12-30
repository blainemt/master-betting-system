#!/usr/bin/env python3
"""Round 596 extraction + settlement mapper.

Cohort: fresh never-scored settled 2026-12-28 PT NCAAB residual legs
(round-589 previously-unsettled QTL candidates now final + official
forward-tracker 26DEC28 results residual), excluding tickers in prior scored
leg/event CSVs, forward_tracker/results.jsonl and chalk_capture settled.

Read-only on snapshots, prior-round files, scoreboards, forward_tracker files.
Writes only this round folder. Light local join (no fit/bootstrap).
"""
from __future__ import annotations

import collections
import glob
import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
LOG_DIR = ROOT / "research/model_continuous/quote_time_log/log"
FT_LOG = ROOT / "research/forward_tracker/log.jsonl"
FT_RESULTS = ROOT / "research/forward_tracker/results.jsonl"
CHALK_SETTLED = ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl"
R589_LEGS = ROOT / "research/model_continuous/round_589/legs_dec28_qtl_ncaab_residual.csv"
R591_LEGS = ROOT / "research/model_continuous/round_591/legs_dec28_qtl_ncaab_tracker.csv"
R592_LEGS = ROOT / "research/model_continuous/round_592/legs_dec28_qtl_nba_nhl_yes.csv"
SCOREBOARD = ROOT / "data/cbb/scoreboard_20261228.json"
DATE = "2026-12-28"
TAG = "-26DEC28"

# Round-555 Kalshi NCAAB code -> ESPN abbreviation table (frozen, reused)
NCAAB_ALIAS = {
    "CBAP": "CHCC", "ARPB": "UAPB", "CHAR": "CLT", "PIE": "PDMT", "LCHI": "LUC",
    "MIZZ": "MIZ", "IND": "IU", "GC": "GCU", "TFC": "TOCC", "NHC": "NHVN",
    "NIAG": "NIA", "SPC": "SPU", "LMC": "LEM", "LMD": "L-MD", "CAMP": "CAM",
    "WM": "W&M", "VALP": "VAL", "HP": "HPU", "UCRV": "UCR", "UTRGV": "RGV",
    "CCAR": "CCU", "JAC": "JAX", "ULL": "UL", "TOWS": "TOW", "UMKC": "KC",
    "BUFF": "BUF", "CHAT": "UTC", "AC": "ACU", "UWGA": "WGA", "UWFL": "UWF",
    "PRE": "PRES", "SCAR": "SC", "MHU": "MERC", "DET": "DETM", "EWU": "EAWE",
    "NEOM": "OMA", "MCNS": "MCN", "PEAY": "APSU", "TAS": "APPR", "CORNER": "CRST",
    "STON": "STBK", "CSB": "CSUB", "MOH": "M-OH", "STNH": "STO", "UST": "STMN",
    "UALR": "LR", "OKLA": "OU", "BUT": "BTLR",
}


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def parse_lead_code(sfx: str):
    if sfx.isdigit():
        return None, int(sfx)
    m = re.match(r"^(.*?)(\d+)$", sfx)
    if m:
        return m.group(1), int(m.group(2))
    return sfx, None


def load_scoreboard():
    d = json.load(open(SCOREBOARD))
    sb = {}
    for e in d.get("events", []):
        comp = e["competitions"][0]
        st = comp.get("status", {}).get("type", {})
        if not st.get("completed"):
            continue
        scores = {}
        teams = []
        for c in comp.get("competitors", []):
            t = c["team"]
            ab = t.get("abbreviation")
            sc = c.get("score")
            if ab is not None and sc is not None:
                scores[str(ab)] = float(sc)
            teams.append({
                "abbreviation": str(ab) if ab is not None else "",
                "shortDisplayName": str(t.get("shortDisplayName") or ""),
                "displayName": str(t.get("displayName") or ""),
                "name": str(t.get("name") or ""),
                "location": str(t.get("location") or ""),
            })
        if len(scores) == 2:
            sb[str(e["id"])] = {"scores": scores, "teams": teams}
    return sb


def resolve_team(code: str, title: str, teams: list, alias_log: list, gid: str):
    abbrs = [t["abbreviation"] for t in teams]
    if code in abbrs:
        return code, "abbr"
    al = NCAAB_ALIAS.get(code)
    if al in abbrs:
        alias_log.append({"game_id": gid, "code": code, "resolved": al, "method": "round555_alias"})
        return al, "round555_alias"
    m = re.match(r"^(.*?)\s+wins\b", str(title or ""))
    if m:
        s = norm(m.group(1))
        if s:
            hits = []
            for t in teams:
                cands = [norm(t["shortDisplayName"]), norm(t["displayName"]), norm(t["name"]),
                         norm(t["location"])]
                cands = [c for c in cands if c]
                ok = any(s == c or c.startswith(s) or s.startswith(c) for c in cands)
                if ok:
                    hits.append(t["abbreviation"])
            hits = sorted(set(hits))
            if len(hits) == 1:
                alias_log.append({"game_id": gid, "code": code, "resolved": hits[0],
                                  "method": "title_name", "title_team": m.group(1)})
                return hits[0], "title_name"
    return None, "unmatched"


def settle_ncaab(rec, sb: dict, alias_log: list):
    gid = str(rec["game_id"])
    info = sb.get(gid)
    if info is None:
        return 0, "", "", "no_completed_scoreboard_event"
    scores = info["scores"]
    teams = info["teams"]
    mk = str(rec["market"]).lower()
    sfx = str(rec["ticker"]).split("-")[-1]
    code, num = parse_lead_code(sfx)
    line = rec.get("line")
    try:
        line_val = float(line) if line not in (None, "") and str(line) != "nan" else None
    except Exception:
        line_val = None
    if mk == "total":
        if line_val is None:
            return 0, "", "", "missing_line"
        tot = sum(scores.values())
        if abs(tot - line_val) < 1e-9:
            return 0, "", "", "push"
        return 1, tot, (1 if tot > line_val else 0), ""
    team_code, method = resolve_team(str(code), rec.get("title", ""), teams, alias_log, gid)
    if team_code is None or team_code not in scores:
        return 0, "", "", f"team_code_unmatched:{code}"
    opp = [k for k in scores if k != team_code]
    if len(opp) != 1:
        return 0, "", "", "opponent_unmatched"
    opp = opp[0]
    ts, os_ = scores[team_code], scores[opp]
    if mk == "moneyline":
        if abs(ts - os_) < 1e-9:
            return 0, "", "", "tie"
        return 1, ts, (1 if ts > os_ else 0), ""
    if mk == "spread":
        if line_val is None:
            return 0, "", "", "missing_line"
        margin = ts - os_
        if abs(margin - line_val) < 1e-9:
            return 0, "", "", "push"
        return 1, margin, (1 if margin > line_val else 0), ""
    return 0, "", "", "unhandled_market"


def scan_qtl_dec28_ncaab():
    cols = ["snapshot_ts_utc", "game_date_pt", "ticker", "sport", "market_type",
            "game_id", "game_key", "side", "ask", "bid", "ask_valid", "pregame",
            "minutes_to_tip", "model_p", "player", "team", "line", "model_source",
            "kalshi_title", "yes_sub_title"]
    parts = []
    n_snaps = 0
    for f in sorted(glob.glob(str(LOG_DIR / "snap_*.parquet"))):
        n_snaps += 1
        try:
            d = pd.read_parquet(f, columns=cols)
        except Exception:
            continue
        d = d[(d["game_date_pt"].astype(str) == DATE) & (d["sport"].astype(str).str.upper() == "NCAAB")]
        if not len(d):
            continue
        for c in ("ask", "bid", "model_p", "minutes_to_tip", "line"):
            d[c] = pd.to_numeric(d[c], errors="coerce")
        d["side"] = d["side"].astype(str).str.lower()
        d = d[(d["pregame"] == True) & (d["ask_valid"] == True) & (d["minutes_to_tip"] > 0)
              & (d["ask"] > 0) & (d["ask"] < 1) & (d["model_p"] > 0) & (d["model_p"] < 1)
              & (d["side"].isin(["yes", "no"]))]
        if len(d):
            parts.append(d)
    q = pd.concat(parts, ignore_index=True)
    q = q.sort_values("snapshot_ts_utc").groupby(["ticker", "side"], as_index=False).tail(1)
    q["ticker"] = q["ticker"].astype(str)
    return q, n_snaps


def prior_scored_union():
    """Tickers scored (non-null y) in prior model_continuous leg/event CSVs."""
    union = set()
    n_files = 0
    for p in sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/legs*.csv"))) + \
            sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/events*.csv"))):
        if "/round_596/" in p:
            continue
        try:
            dd = pd.read_csv(p)
        except Exception:
            continue
        n_files += 1
        if "y" in dd.columns and "ticker" in dd.columns:
            union |= set(dd.loc[dd["y"].notna(), "ticker"].dropna().astype(str))
        else:
            for c in ("ticker", "ticker_ml", "ticker_sp"):
                if c in dd.columns:
                    union |= set(dd[c].dropna().astype(str))
    return union, n_files


def main():
    sb = load_scoreboard()
    q, n_snaps = scan_qtl_dec28_ncaab()
    title_map = {str(r["ticker"]): ("" if pd.isna(r.get("kalshi_title")) else str(r.get("kalshi_title")))
                 for _, r in q.iterrows()}
    alias_log = []

    # ---- Source A: round-589 excluded candidates now final (non-chalk)
    chalk = set()
    for line in open(CHALK_SETTLED):
        try:
            d = json.loads(line)
            t = str(d.get("ticker", ""))
            if TAG in t:
                chalk.add(t)
        except Exception:
            continue
    r589 = pd.read_csv(R589_LEGS)
    excl = r589[r589["y"].isna()].copy()
    src_a_candidates = excl[~excl["ticker"].astype(str).isin(chalk)].copy()
    rows = []
    for _, r in src_a_candidates.iterrows():
        t = str(r["ticker"])
        rec = {
            "ticker": t, "side": "yes", "sport": "ncaab",
            "market": str(r["market"]).lower(), "player": r.get("player"),
            "team": r.get("team"), "game_id": str(r["game_id"]),
            "date": DATE, "line": r.get("line"), "ask": r.get("ask"),
            "bid": r.get("bid"), "model_p": r.get("model_p"), "cal_p": r.get("cal_p"),
            "model_source": str(r.get("model_source")),
            "matched": 0, "stat_value": "", "settled_yes": "", "y": "",
            "exclude_reason": "", "source": "r589_qtl_excluded_now_final",
            "teams": "", "model_version": str(r.get("model_source", "")).replace("ncaab_shadow:", ""),
        }
        srec = {"ticker": t, "market": rec["market"], "game_id": rec["game_id"],
                "line": rec["line"], "title": title_map.get(t, "")}
        matched, sv, sy, reason = settle_ncaab(srec, sb, alias_log)
        if matched:
            rec.update({"matched": 1, "stat_value": sv, "settled_yes": sy, "y": sy})
        else:
            rec["exclude_reason"] = reason
        rows.append(rec)

    # ---- Source B: official forward-tracker residual (finalized NCAAB non-chalk)
    union_scored, n_leg_files = prior_scored_union()
    res = {}
    for line in open(FT_RESULTS):
        if TAG not in line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        res[str(d["ticker"])] = d
    logrows = []
    for line in open(FT_LOG):
        if TAG not in line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        logrows.append(d)
    ld = pd.DataFrame(logrows)
    ld["ticker"] = ld["ticker"].astype(str)
    ld = ld.sort_values("logged_at").groupby(["ticker", "side"], as_index=False).tail(1)
    ft_resid_t = {t for t in res if t not in union_scored}
    ld = ld[ld["ticker"].isin(ft_resid_t)].copy()
    ld["status"] = ld["ticker"].map(lambda t: res[t]["status"])
    ld = ld[(ld["status"] == "finalized") & (ld["sport"].astype(str).str.lower() == "ncaab")]
    ld = ld[~ld["ticker"].isin(chalk)]
    for _, r in ld.iterrows():
        t = str(r["ticker"])
        side = str(r["side"]).lower()
        result = str(res[t]["result"]).lower()
        y = 1 if result == side else 0
        mv = str(r.get("model_version", ""))
        rows.append({
            "ticker": t, "side": side, "sport": "ncaab",
            "market": str(r["market"]).lower(), "player": r.get("player"),
            "team": r.get("team"), "game_id": str(r["game_id"]),
            "date": DATE,
            "line": float(r["threshold"]) if not pd.isna(r.get("threshold")) else None,
            "ask": float(r["ask"]), "bid": float(r.get("bid")) if not pd.isna(r.get("bid")) else None,
            "model_p": float(r["model_p"]), "cal_p": float(r["cal_p"]) if not pd.isna(r.get("cal_p")) else None,
            "model_source": f"ncaab_shadow:{mv.split('@')[0]}",
            "matched": 1, "stat_value": "", "settled_yes": 1 if result == "yes" else 0,
            "y": y, "exclude_reason": "", "source": "ft_results_residual",
            "teams": str(r.get("teams", "")), "model_version": mv,
        })

    cols = ["ticker", "side", "sport", "market", "player", "team", "game_id", "date",
            "line", "ask", "bid", "model_p", "cal_p", "model_source", "matched",
            "stat_value", "settled_yes", "y", "exclude_reason", "source", "teams",
            "model_version"]
    out = pd.DataFrame(rows)[cols].sort_values("ticker").reset_index(drop=True)
    out["cal_p"] = out["cal_p"].fillna(out["model_p"])
    out.to_csv(ROUND / "legs_dec28_ncaab_residual_nonchalk_yes.csv", index=False)

    matched_df = out[out["matched"] == 1].copy()
    for c in ("y", "ask", "model_p"):
        matched_df[c] = pd.to_numeric(matched_df[c], errors="coerce")

    # ---- validation 1: QTL mapper on prior settled round 589/591 legs
    def validate_qtl(legs_path, label):
        dd = pd.read_csv(legs_path)
        if "matched" in dd.columns:
            dd = dd[dd["matched"] == 1]
        dd = dd[dd["y"].notna()].copy()
        n = 0
        ok = 0
        bad = []
        for _, r in dd.iterrows():
            t = str(r["ticker"])
            mk = str(r["market"]).lower()
            rec = {"ticker": t, "market": mk, "game_id": str(r["game_id"]),
                   "line": r.get("line"), "title": title_map.get(t, "")}
            m, sv, sy, reason = settle_ncaab(rec, sb, [])
            if not m:
                continue
            n += 1
            if int(sy) == int(round(float(r["y"]))):
                ok += 1
            else:
                bad.append(t)
        return {"label": label, "rows": int(len(dd)), "settleable": n,
                "matches_y": ok, "mismatches": n - ok, "bad": bad[:10]}

    val_qtl = {
        "r589_qtl_2026-12-28": validate_qtl(R589_LEGS, "round589 QTL NCAAB 2026-12-28"),
        "r591_qtl_2026-12-28": validate_qtl(R591_LEGS, "round591 QTL NCAAB 2026-12-28"),
    }

    # ---- validation 2: official forward_tracker results vs prior ESPN-derived y
    def validate_official(legs_path, label):
        dd = pd.read_csv(legs_path)
        dd = dd[dd["y"].notna()].copy()
        n = 0
        ok = 0
        bad = []
        for _, r in dd.iterrows():
            t = str(r["ticker"])
            d = res.get(t)
            if not d or d.get("status") != "finalized":
                continue
            side = str(r.get("side", "yes")).lower()
            oy = 1 if str(d.get("result", "")).lower() == side else 0
            n += 1
            if int(oy) == int(round(float(r["y"]))):
                ok += 1
            else:
                bad.append(t)
        return {"label": label, "rows": int(len(dd)), "in_official_results": n,
                "matches_y": ok, "mismatches": n - ok, "bad": bad[:10]}

    val_off = {
        "r591_ncaab_2026-12-28": validate_official(R591_LEGS, "round591 tracker NCAAB 2026-12-28"),
        "r592_nba_nhl_2026-12-28": validate_official(R592_LEGS, "round592 QTL NBA+NHL 2026-12-28"),
    }
    r589_in_off = sum(1 for t in r589["ticker"].astype(str) if t in res)

    meta = {
        "date_pt": DATE,
        "sport": "NCAAB",
        "sample_id": "shadow_fixes_post_dec28_tracker_qtl_ncaab_residual_nonchalk_yes_2026",
        "qtl_snapshots_scanned": int(n_snaps),
        "qtl_eligible_yes_tickers_dec28_ncaab": int(len(q[q["side"] == "yes"])),
        "prior_scored_union_tickers": int(len(union_scored)),
        "prior_leg_files_examined": int(n_leg_files),
        "ft_results_dec28_tickers": int(len(res)),
        "source_a_candidates_nonchalk": int(len(src_a_candidates)),
        "source_b_finalized_nonchalk_ncaab": int(len(ld)),
        "legs_raw_rows": int(len(out)),
        "settled_binary_legs": int(len(matched_df)),
        "excluded_rows": int(len(out) - len(matched_df)),
        "excluded_reasons": {str(k): int(v) for k, v in out.loc[out["matched"] == 0, "exclude_reason"].value_counts().items()},
        "games": int(matched_df["game_id"].nunique()),
        "dates": sorted(matched_df["date"].astype(str).unique().tolist()),
        "settled_by_source": {str(k): int(v) for k, v in matched_df["source"].value_counts().items()},
        "settled_by_market": {str(k): int(v) for k, v in matched_df["market"].value_counts().items()},
        "settled_by_side": {str(k): int(v) for k, v in matched_df["side"].value_counts().items()},
        "settled_by_game": {str(k): int(v) for k, v in matched_df.groupby(["game_id", "teams"]).size().items()},
        "ask_min": float(pd.to_numeric(matched_df["ask"]).min()),
        "ask_max": float(pd.to_numeric(matched_df["ask"]).max()),
        "model_p_min": float(pd.to_numeric(matched_df["model_p"]).min()),
        "model_p_max": float(pd.to_numeric(matched_df["model_p"]).max()),
        "y_ones": int(pd.to_numeric(matched_df["y"]).sum()),
        "y_mean": round(float(pd.to_numeric(matched_df["y"]).mean()), 6),
        "model_sources": sorted(matched_df["model_source"].astype(str).unique().tolist()),
        "alias_resolutions": alias_log,
        "settlement_validation_qtl_mapper": val_qtl,
        "settlement_validation_official_results": val_off,
        "r589_settled_tickers_in_official_results": int(r589_in_off),
    }
    (ROUND / "extract_596_meta.json").write_text(json.dumps(meta, indent=2, sort_keys=True, default=str) + "\n")
    print(json.dumps(meta, indent=2, sort_keys=True, default=str))


if __name__ == "__main__":
    main()
