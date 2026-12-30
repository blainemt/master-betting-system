#!/usr/bin/env python3
"""Round 603 extraction + settlement mapper.

Cohort: fresh never-scored settled 2026-12-29 PT NCAAB quote-time-log canonical-
YES slice (tracker + residual combined), excluding tickers in prior scored
leg/event CSVs, forward_tracker/results.jsonl and chalk_capture settled.

Settles from data/cbb/scoreboard_20261229.json completed events with the frozen
round-589/591/596 NCAAB mapper. Also validates the mapper against already-
settled prior NCAAB legs (rounds 555, 544, 589, 591, 596) - NOT this cohort.

Read-only on snapshots, prior-round files, scoreboards. Writes only this round
folder. Light local join (no fit/bootstrap).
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
SCOREBOARD = ROOT / "data/cbb/scoreboard_20261229.json"
DATE = "2026-12-29"
TAG = "-26DEC29"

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


def load_scoreboard(date_digits: str):
    f = ROOT / f"data/cbb/scoreboard_{date_digits}.json"
    d = json.load(open(f))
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


def load_all_scoreboards():
    sb = {}
    for dt in ["20261218", "20261219", "20261221", "20261222", "20261223", "20261228", "20261229"]:
        sb[dt] = load_scoreboard(dt)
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


def settle_ncaab(rec, sb_date: dict, alias_log: list):
    gid = str(rec["game_id"])
    info = sb_date.get(gid)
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


def build_quote_rows():
    cols = ["snapshot_ts_utc", "game_date_pt", "ticker", "sport", "market_type",
            "game_id", "game_key", "side", "ask", "bid", "ask_valid", "pregame",
            "minutes_to_tip", "model_p", "player", "team", "line", "model_source",
            "kalshi_title", "yes_sub_title"]
    parts = []
    n_snaps = 0
    for f in sorted(glob.glob(str(LOG_DIR / "snap_*.parquet"))):
        n_snaps += 1
        d = pd.read_parquet(f, columns=cols)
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
    q["game_date_pt"] = q["game_date_pt"].astype(str)
    return q, n_snaps


def build_exclusion_union():
    excl = {}
    # forward_tracker/log.jsonl is NOT an exclusion: trajectory tickers are not
    # settled results; both tracker and residual tickers are fresh and unscored.
    for name, path in [("ft_results", FT_RESULTS)]:
        s = set()
        with open(path) as fh:
            for line in fh:
                if '"ticker"' in line:
                    try:
                        s.add(str(json.loads(line)["ticker"]))
                    except Exception:
                        pass
        excl[name] = s
    chalk = set()
    with open(CHALK_SETTLED) as fh:
        for line in fh:
            try:
                chalk.add(str(json.loads(line)["ticker"]))
            except Exception:
                pass
    excl["chalk"] = chalk
    leg_files = sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/legs*.csv")))
    leg_files += sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/events*.csv")))
    for p in leg_files:
        if "/round_603/" in p:
            continue
        try:
            d = pd.read_csv(p)
        except Exception:
            continue
        s = set()
        for c in ("ticker", "ticker_ml", "ticker_sp"):
            if c in d.columns:
                s |= set(d[c].dropna().astype(str))
        if s:
            excl[p.split("/round_")[-1]] = s
    union = set().union(*excl.values())
    return union, {k: len(v) for k, v in excl.items()}, len(leg_files)


def validate_legs(dd: pd.DataFrame, digits: str, label: str, title_map: dict):
    """Re-settle already-settled legs against one scoreboard; return counts."""
    detail = collections.Counter()
    n_tot = 0
    n_settle = 0
    n_match = 0
    for it in dd.to_dict(orient="records"):
        n_tot += 1
        t = str(it["ticker"])
        rec = {
            "ticker": t,
            "market": str(it.get("market") if not pd.isna(it.get("market")) else it.get("market_type")),
            "game_id": str(it.get("game_id")) if not pd.isna(it.get("game_id")) else "",
            "line": it.get("line"),
            "title": title_map.get(t, ""),
        }
        if not rec["game_id"]:
            # round 544 has no game_id column; use game_key suffix match map below
            detail["no_game_id"] += 1
            continue
        matched, sv, sy, reason = settle_ncaab(rec, SB[digits], [])
        if not matched:
            detail[reason] += 1
            continue
        n_settle += 1
        side = str(it.get("side", "yes")).lower() if "side" in dd.columns else "yes"
        exp_y = int(sy) if side == "yes" else 1 - int(sy)
        if exp_y == int(round(float(it["y"]))):
            n_match += 1
        else:
            detail["mismatch"] += 1
    return {"label": label, "rows": n_tot, "settleable": n_settle,
            "matches_y": n_match, "mismatches": n_settle - n_match, "details": dict(detail)}


def main():
    global SB
    SB = load_all_scoreboards()
    q_all, n_snaps = build_quote_rows()
    q_yes = q_all[q_all["side"] == "yes"].copy()
    q_yes["market_type"] = q_yes["market_type"].astype(str).str.lower()
    q_yes["date"] = q_yes["game_date_pt"].astype(str)
    title_map = {str(r["ticker"]): ("" if pd.isna(r.get("kalshi_title")) else str(r.get("kalshi_title")))
                 for _, r in q_yes.iterrows()}

    tracker_tickers = set()
    with open(FT_LOG) as fh:
        for line in fh:
            if TAG not in line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = o.get("ticker")
            if t:
                tracker_tickers.add(str(t))

    union, excl_sizes, n_leg_files = build_exclusion_union()
    cand = q_yes[~q_yes["ticker"].isin(union)].copy()
    cand["source"] = ["tracker" if t in tracker_tickers else "residual" for t in cand["ticker"]]

    alias_log = []
    rows = []
    excl_reason = collections.Counter()
    for rec in cand.to_dict(orient="records"):
        t = str(rec["ticker"])
        out = {
            "ticker": t, "side": "yes", "sport": "ncaab",
            "market": str(rec["market_type"]), "player": rec.get("player"),
            "team": rec.get("team"), "game_id": str(rec["game_id"]),
            "date": DATE, "line": rec.get("line"), "ask": rec.get("ask"),
            "bid": rec.get("bid"), "model_p": rec.get("model_p"),
            "model_source": str(rec.get("model_source")),
            "matched": 0, "stat_value": "", "settled_yes": "", "y": "",
            "exclude_reason": "", "source": rec["source"],
            "game_key": str(rec.get("game_key")),
            "title": title_map.get(t, ""),
        }
        matched, sv, sy, reason = settle_ncaab(
            {"ticker": t, "market": out["market"], "game_id": out["game_id"],
             "line": out["line"], "title": title_map.get(t, "")}, SB["20261229"], alias_log)
        if matched:
            out.update({"matched": 1, "stat_value": sv, "settled_yes": sy, "y": sy})
        else:
            out["exclude_reason"] = reason
            excl_reason[reason] += 1
        rows.append(out)

    out = pd.DataFrame(rows)
    out["cal_p"] = pd.to_numeric(out["model_p"], errors="coerce")
    out.to_csv(ROUND / "legs_dec29_qtl_ncaab_yes.csv", index=False)

    matched_df = out[out["matched"] == 1].copy()
    for c in ("y", "ask", "model_p"):
        matched_df[c] = pd.to_numeric(matched_df[c], errors="coerce")

    # ---- validation on already-settled prior NCAAB legs (NOT this cohort)
    val = {}
    r555 = pd.read_csv(ROOT / "research/model_continuous/round_555/legs_dec18_19_21_22_23_qtl_ncaab_nfl_residual.csv")
    r555_nc = r555[(r555["sport"].astype(str).str.lower() == "ncaab") & (r555["matched"] == 1)].copy()
    for dt, grp in r555_nc.groupby(r555_nc["date"].astype(str)):
        digits = dt.replace("-", "")
        if digits in SB:
            val[f"r555_ncaab_{digits}"] = validate_legs(grp, digits, f"round555 NCAAB {dt}", title_map)
    r544 = pd.read_csv(ROOT / "research/model_continuous/round_544/legs_residual.csv")
    r544_nc = r544[r544["sport"].astype(str).str.upper() == "NCAAB"].copy()
    # round 544 has no game_id column; skip (validator needs game_id) and disclose
    val["r544_ncaab_note"] = {"rows": int(len(r544_nc)),
                              "note": "no game_id column in round 544 legs_residual.csv; not re-settled here"}
    for path, label, gcol in [
        (ROOT / "research/model_continuous/round_589/legs_dec28_qtl_ncaab_residual.csv", "round589 NCAAB 2026-12-28", "date"),
        (ROOT / "research/model_continuous/round_591/legs_dec28_qtl_ncaab_tracker.csv", "round591 NCAAB 2026-12-28", "date"),
        (ROOT / "research/model_continuous/round_596/legs_dec28_ncaab_residual_nonchalk_yes.csv", "round596 NCAAB 2026-12-28", "date"),
    ]:
        dd = pd.read_csv(path)
        dd = dd[dd["matched"] == 1].copy() if "matched" in dd.columns else dd
        dd = dd[dd["y"].notna()].copy()
        for dt, grp in dd.groupby(dd[gcol].astype(str)):
            digits = dt.replace("-", "")
            if digits in SB:
                val[f"{label.split()[0]}_ncaab_{digits}_{dt}"] = validate_legs(grp, digits, label, title_map)

    meta = {
        "date_pt": DATE,
        "sport": "NCAAB",
        "sample_id": "shadow_fixes_post_dec29_qtl_ncaab_yes_2026",
        "qtl_snapshots_scanned": int(n_snaps),
        "valid_yes_rows_dec29_ncaab": int(len(q_yes)),
        "exclusion_set_union_size": len(union),
        "leg_files_examined": n_leg_files,
        "overlap_with_scored_union": int(len(set(cand["ticker"]) & union)),
        "candidates_unscored_yes": int(len(cand)),
        "settled_binary_legs": int(len(matched_df)),
        "excluded_legs": int(len(out) - len(matched_df)),
        "excluded_reasons": dict(excl_reason),
        "settled_by_market": {str(k): int(v) for k, v in matched_df["market"].value_counts().items()},
        "settled_by_source": {str(k): int(v) for k, v in matched_df["source"].value_counts().items()},
        "settled_by_source_market": {f"{k[0]}|{k[1]}": int(v) for k, v in matched_df.groupby(["source", "market"]).size().items()},
        "games_settled": int(matched_df["game_id"].nunique()),
        "games_by_source": {str(k): int(v) for k, v in matched_df.groupby("source")["game_id"].nunique().items()},
        "y_ones": int(pd.to_numeric(matched_df["y"]).sum()),
        "y_mean": round(float(pd.to_numeric(matched_df["y"]).mean()), 6),
        "ask_min": float(pd.to_numeric(matched_df["ask"]).min()),
        "ask_max": float(pd.to_numeric(matched_df["ask"]).max()),
        "model_p_min": float(pd.to_numeric(matched_df["model_p"]).min()),
        "model_p_max": float(pd.to_numeric(matched_df["model_p"]).max()),
        "alias_resolutions": alias_log,
        "model_sources": sorted(set(matched_df["model_source"].astype(str))),
        "settlement_validation": val,
    }
    (ROUND / "extract_603_meta.json").write_text(json.dumps(meta, indent=2, sort_keys=True, default=str) + "\n")
    print(json.dumps(meta, indent=2, sort_keys=True, default=str))


if __name__ == "__main__":
    main()
