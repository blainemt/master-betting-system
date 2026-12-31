#!/usr/bin/env python3
"""Round 606 outcome-free preflight.

Cohort: fresh never-scored 2026-12-29 PT NCAAB forward-tracker-log-only
game-line tickers (present in forward_tracker/results.jsonl 26DEC29, NOT in
round 603/604 candidate leg files, NOT in chalk_capture/data/settled.jsonl at
the 06:22:31 PT freeze). Uses only ticker metadata, model_p/ask from
forward_tracker/log.jsonl, and outcome-FREE completion/team metadata from
data/cbb/scoreboard_20261229.json (no scores, no y, no metrics).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
FT_LOG = ROOT / "research/forward_tracker/log.jsonl"
FT_RESULTS = ROOT / "research/forward_tracker/results.jsonl"
SCOREBOARD = ROOT / "data/cbb/scoreboard_20261229.json"
DATE = "2026-12-29"
TAG = "26DEC29"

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


def norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def load_scoreboard_meta():
    d = json.load(open(SCOREBOARD))
    comp_events = {}
    n_events = 0
    n_completed = 0
    for e in d.get("events", []):
        n_events += 1
        comp = e["competitions"][0]
        st = comp.get("status", {}).get("type", {})
        done = bool(st.get("completed"))
        teams = []
        for c in comp.get("competitors", []):
            t = c.get("team") or {}
            teams.append({
                "abbreviation": str(t.get("abbreviation") or ""),
                "shortDisplayName": str(t.get("shortDisplayName") or ""),
                "displayName": str(t.get("displayName") or ""),
                "name": str(t.get("name") or ""),
                "location": str(t.get("location") or ""),
            })
        if done:
            n_completed += 1
            comp_events[str(e["id"])] = teams
    return comp_events, n_events, n_completed


def resolve_team(rec, teams):
    tn = norm(rec.get("team", ""))
    hits = []
    for t in teams:
        for attr in ("shortDisplayName", "displayName", "name", "location", "abbreviation"):
            c = norm(t[attr])
            if not c:
                continue
            if tn and (tn == c or c.startswith(tn) or tn.startswith(c)):
                hits.append(t["abbreviation"])
                break
    hits = sorted(set(hits))
    if len(hits) == 1:
        return hits[0], "team_name"
    sfx = str(rec["ticker"]).split("-")[-1]
    m = re.match(r"^(.*?)(\d+)$", sfx)
    code = m.group(1) if m else sfx
    abbrs = [t["abbreviation"] for t in teams]
    if code in abbrs:
        return code, "abbr"
    al = NCAAB_ALIAS.get(code)
    if al in abbrs:
        return al, "alias"
    return None, "unmatched"


def main():
    cohort = [x.strip() for x in open(ROUND / "frozen_cohort_tickers_606.txt") if x.strip()]
    cohort_set = set(cohort)
    freeze = json.load(open(ROUND / "chalk_settled_freeze_meta_606.json"))

    best = {}
    n_logrows = 0
    with open(FT_LOG) as fh:
        for line in fh:
            if TAG not in line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = o.get("ticker")
            if t in cohort_set:
                n_logrows += 1
                if t not in best or str(o.get("logged_at", "")) > str(best[t].get("logged_at", "")):
                    best[t] = o

    ft_results = {}
    with open(FT_RESULTS) as fh:
        for line in fh:
            if '"ticker"' in line and TAG in line:
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                if o.get("ticker") in cohort_set:
                    ft_results[o["ticker"]] = o

    rows = []
    for t in sorted(cohort_set):
        o = best.get(t, {})
        r = ft_results.get(t, {})
        rows.append({
            "ticker": t, "sport": o.get("sport"), "market": o.get("market"),
            "side": o.get("side"), "team": o.get("team"), "teams": o.get("teams"),
            "ask": o.get("ask"), "bid": o.get("bid"),
            "model_p": o.get("model_p"), "cal_p": o.get("cal_p"),
            "logged_at": o.get("logged_at"), "tip": o.get("tip"),
            "model_generated": o.get("model_generated"),
            "game_id": str(o.get("game_id")), "threshold": o.get("threshold"),
            "model_version": o.get("model_version"),
            "ft_result": r.get("result"), "ft_status": r.get("status"),
        })
    d = pd.DataFrame(rows)
    for c in ("ask", "bid", "model_p", "cal_p", "threshold"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    dt = pd.to_datetime(d["tip"], utc=True, errors="coerce")
    lg = pd.to_datetime(d["logged_at"], utc=True, errors="coerce")
    mg = pd.to_datetime(d["model_generated"], utc=True, errors="coerce")

    comp_events, n_sb_events, n_sb_completed = load_scoreboard_meta()
    res_counts = {}
    res_unmatched = []
    for rec in d.to_dict(orient="records"):
        gid = str(rec["game_id"])
        teams = comp_events.get(gid)
        if teams is None:
            res_counts["no_completed_scoreboard_event"] = res_counts.get("no_completed_scoreboard_event", 0) + 1
            continue
        if str(rec["market"]).lower() == "total":
            res_counts["total"] = res_counts.get("total", 0) + 1
            continue
        team, meth = resolve_team(rec, teams)
        if team is None:
            res_counts["unmatched"] = res_counts.get("unmatched", 0) + 1
            res_unmatched.append(rec["ticker"])
        else:
            res_counts[meth] = res_counts.get(meth, 0) + 1

    meta = {
        "date_pt": DATE,
        "sport": "NCAAB",
        "source": "forward_tracker/log.jsonl 26DEC29 rows absent from quote_time_log round-603/604 candidate files",
        "freeze": freeze,
        "cohort_n": int(len(d)),
        "ft_log_rows_for_cohort": int(n_logrows),
        "ft_results_matched_cohort": int(len(ft_results)),
        "ft_result_statuses": d["ft_status"].value_counts().to_dict(),
        "ft_results_outcomes_present": int(d["ft_result"].notna().sum()),
        "all_logged_before_tip": bool((lg < dt).all()),
        "all_model_generated_before_tip": bool((mg < dt).all()),
        "min_minutes_logged_before_tip": round(float(((dt - lg).dt.total_seconds() / 60).min()), 3),
        "games": int(d["game_id"].nunique()),
        "games_in_completed_scoreboard": int(len(set(d["game_id"]) & set(comp_events))),
        "scoreboard_events": int(n_sb_events),
        "scoreboard_completed_events": int(n_sb_completed),
        "by_market": d["market"].value_counts().to_dict(),
        "by_side": d["side"].value_counts().to_dict(),
        "by_market_side": {f"{k[0]}|{k[1]}": int(v) for k, v in d.groupby(["market", "side"]).size().items()},
        "ask_min": float(d["ask"].min()), "ask_max": float(d["ask"].max()),
        "model_p_min": float(d["model_p"].min()), "model_p_max": float(d["model_p"].max()),
        "line_min": float(d["threshold"].dropna().min()), "line_max": float(d["threshold"].dropna().max()),
        "model_p_bands": {
            "p<=0.50": int((d["model_p"] <= 0.50).sum()),
            "0.50<p<=0.80": int(((d["model_p"] > 0.50) & (d["model_p"] <= 0.80)).sum()),
            "0.80<p<=0.90": int(((d["model_p"] > 0.80) & (d["model_p"] <= 0.90)).sum()),
            "p>0.90": int((d["model_p"] > 0.90).sum()),
            "0.80<=p<=0.99": int(((d["model_p"] >= 0.80) & (d["model_p"] <= 0.99)).sum()),
        },
        "model_sources": sorted(d["model_version"].astype(str).unique().tolist()),
        "team_resolution_feasibility_counts": res_counts,
        "team_resolution_unmatched_examples": res_unmatched[:5],
        "note": "outcome-free preflight: no scores, no y, no Brier/LL/ROI arithmetic",
    }
    out = ROUND / "preflight_606.json"
    out.write_text(json.dumps(meta, indent=2, sort_keys=True, default=str) + "\n")
    print(json.dumps(meta, indent=2, sort_keys=True, default=str))


if __name__ == "__main__":
    main()
