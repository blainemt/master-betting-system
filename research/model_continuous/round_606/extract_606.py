#!/usr/bin/env python3
"""Round 606 extraction + settlement mapper.

Cohort: frozen 122 fresh never-scored settled 2026-12-29 PT NCAAB
forward-tracker-log-only game-line tickers (see PREREG.md).

Settles from data/cbb/scoreboard_20261229.json completed events with the
round-603 NCAAB mapper extended to use the forward-tracker log `team` display
name. Cross-checks all 122 side outcomes against forward_tracker/results.jsonl
and validates the mapper on prior settled NCAAB legs (rounds 555, 589, 591,
596, 603) - NOT this cohort. Read-only on all inputs; writes only this round
folder. Light local join (no fit/bootstrap).
"""
from __future__ import annotations

import collections
import csv
import json
import re
from pathlib import Path

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
FT_LOG = ROOT / "research/forward_tracker/log.jsonl"
FT_RESULTS = ROOT / "research/forward_tracker/results.jsonl"
DATE = "2026-12-29"
TAG = "26DEC29"
SAMPLE_ID = "shadow_fixes_post_dec29_trackeronly_ncaab_gamelines_yes_2026"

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


def parse_lead_code(sfx: str):
    if sfx.isdigit():
        return None, int(sfx)
    m = re.match(r"^(.*?)(\d+)$", sfx)
    if m:
        return m.group(1), int(m.group(2))
    return sfx, None


def load_scoreboard(digits: str):
    f = ROOT / f"data/cbb/scoreboard_{digits}.json"
    if not f.exists():
        return {}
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
                "abbreviation": str(ab or ""),
                "shortDisplayName": str(t.get("shortDisplayName") or ""),
                "displayName": str(t.get("displayName") or ""),
                "name": str(t.get("name") or ""),
                "location": str(t.get("location") or ""),
            })
        if len(scores) == 2:
            sb[str(e["id"])] = {"scores": scores, "teams": teams}
    return sb


def resolve_team(code, team_name, title, teams, alias_log, gid):
    tn = norm(team_name or "")
    if tn:
        hits = []
        for t in teams:
            for attr in ("shortDisplayName", "displayName", "name", "location", "abbreviation"):
                c = norm(t[attr])
                if not c:
                    continue
                if tn == c or c.startswith(tn) or tn.startswith(c):
                    hits.append(t["abbreviation"])
                    break
        hits = sorted(set(hits))
        if len(hits) == 1:
            return hits[0], "team_name"
    abbrs = [t["abbreviation"] for t in teams]
    if code and code in abbrs:
        return code, "abbr"
    al = NCAAB_ALIAS.get(code) if code else None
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
                return hits[0], "title_name"
    return None, "unmatched"


def settle_one(rec, sb_date, alias_log):
    """rec: ticker, market, game_id, line, team, side, title. Returns dict."""
    gid = str(rec["game_id"])
    info = sb_date.get(gid)
    if info is None:
        return {"matched": 0, "exclude_reason": "no_completed_scoreboard_event"}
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
            return {"matched": 0, "exclude_reason": "missing_line"}
        tot = sum(scores.values())
        if abs(tot - line_val) < 1e-9:
            return {"matched": 0, "exclude_reason": "push"}
        return {"matched": 1, "stat_value": tot, "settled_yes": 1 if tot > line_val else 0,
                "exclude_reason": ""}
    team_code, method = resolve_team(code, rec.get("team"), rec.get("title"), teams, alias_log, gid)
    if team_code is None or team_code not in scores:
        return {"matched": 0, "exclude_reason": f"team_code_unmatched:{code}"}
    opp = [k for k in scores if k != team_code]
    if len(opp) != 1:
        return {"matched": 0, "exclude_reason": "opponent_unmatched"}
    opp = opp[0]
    ts, os_ = scores[team_code], scores[opp]
    if mk == "moneyline":
        if abs(ts - os_) < 1e-9:
            return {"matched": 0, "exclude_reason": "tie"}
        return {"matched": 1, "stat_value": ts, "settled_yes": 1 if ts > os_ else 0,
                "exclude_reason": ""}
    if mk == "spread":
        if line_val is None:
            return {"matched": 0, "exclude_reason": "missing_line"}
        margin = ts - os_
        if abs(margin - line_val) < 1e-9:
            return {"matched": 0, "exclude_reason": "push"}
        return {"matched": 1, "stat_value": margin, "settled_yes": 1 if margin > line_val else 0,
                "exclude_reason": ""}
    return {"matched": 0, "exclude_reason": "unhandled_market"}


def side_outcome(settled_yes, side):
    sy = int(settled_yes)
    return sy if str(side).lower() == "yes" else 1 - sy


def read_csv_rows(path):
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def validate_prior(path, digits, sb_date, label, filter_fn=None):
    rows = read_csv_rows(path)
    n_tot = 0
    n_settle = 0
    n_match = 0
    detail = collections.Counter()
    for it in rows:
        if filter_fn is not None and not filter_fn(it):
            continue
        n_tot += 1
        if "matched" in it and str(it["matched"]) != "1":
            detail["not_matched_in_prior"] += 1
            continue
        if str(it.get("y", "")) in ("", "nan", "None"):
            detail["no_y"] += 1
            continue
        if str(it.get("sport", "ncaab")).lower() not in ("ncaab", ""):
            detail["not_ncaab"] += 1
            continue
        rec = {
            "ticker": str(it["ticker"]),
            "market": str(it.get("market") or it.get("market_type")),
            "game_id": str(it.get("game_id", "")),
            "line": it.get("line"),
            "team": it.get("team", ""),
            "title": it.get("title", ""),
        }
        if not rec["game_id"] or rec["game_id"] in ("nan", "None"):
            detail["no_game_id"] += 1
            continue
        out = settle_one(rec, sb_date, [])
        if not out.get("matched"):
            detail[out.get("exclude_reason", "unmatched")] += 1
            continue
        n_settle += 1
        side = str(it.get("side", "yes")).lower() or "yes"
        exp_y = side_outcome(out["settled_yes"], side)
        if exp_y == int(round(float(it["y"]))):
            n_match += 1
        else:
            detail["mismatch"] += 1
    return {"label": label, "rows": n_tot, "settleable": n_settle,
            "matches_y": n_match, "mismatches": n_settle - n_match, "details": dict(detail)}


def main():
    cohort = [x.strip() for x in open(ROUND / "frozen_cohort_tickers_606.txt") if x.strip()]
    cohort_set = set(cohort)

    best = {}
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

    sb = {d: load_scoreboard(d) for d in
          ["20261218", "20261219", "20261221", "20261222", "20261223", "20261228", "20261229"]}

    alias_log = []
    rows = []
    excl_reason = collections.Counter()
    ft_cross = {"checked": 0, "agree": 0, "mismatch": 0, "examples": []}
    for t in sorted(cohort_set):
        o = best.get(t)
        r = ft_results.get(t, {})
        if o is None:
            excl_reason["missing_ft_log_row"] += 1
            continue
        market = str(o.get("market", "")).lower()
        side = str(o.get("side", "")).lower()
        threshold = o.get("threshold")
        line_val = threshold if market in ("total", "spread") else ""
        rec = {
            "ticker": t, "market": market, "game_id": str(o.get("game_id")),
            "line": line_val, "team": o.get("team"), "side": side, "title": "",
        }
        out = settle_one(rec, sb["20261229"], alias_log)
        mv = str(o.get("model_version") or "")
        base_ver = mv.split("@")[0]
        outrow = {
            "ticker": t, "side": side, "sport": "ncaab", "market": market,
            "player": o.get("player"), "team": o.get("team"), "game_id": str(o.get("game_id")),
            "date": DATE, "line": line_val, "ask": o.get("ask"), "bid": o.get("bid"),
            "model_p": o.get("model_p"),
            "model_source": f"ncaab_shadow:{base_ver}" if base_ver else "",
            "matched": out.get("matched", 0), "stat_value": out.get("stat_value", ""),
            "settled_yes": out.get("settled_yes", ""), "y": "",
            "exclude_reason": out.get("exclude_reason", ""),
            "source": "tracker_log_only", "game_key": str(o.get("event") or o.get("teams") or ""),
            "title": str(o.get("teams") or ""), "cal_p": o.get("cal_p"),
            "model_version": mv, "logged_at": o.get("logged_at"), "tip": o.get("tip"),
            "model_generated": o.get("model_generated"),
        }
        if out.get("matched"):
            y = side_outcome(out["settled_yes"], side)
            outrow["y"] = y
            ft_cross["checked"] += 1
            res = str(r.get("result", "")).lower()
            exp_win = 1 if ((side == "yes" and res == "yes") or (side == "no" and res == "no")) else 0
            if res in ("yes", "no") and exp_win == y:
                ft_cross["agree"] += 1
            else:
                ft_cross["mismatch"] += 1
                ft_cross["examples"].append({"ticker": t, "side": side, "y": y, "ft_result": res})
        else:
            excl_reason[out.get("exclude_reason", "excluded")] += 1
        rows.append(outrow)

    cols = ["ticker", "side", "sport", "market", "player", "team", "game_id", "date", "line",
            "ask", "bid", "model_p", "model_source", "matched", "stat_value", "settled_yes",
            "y", "exclude_reason", "source", "game_key", "title", "cal_p", "model_version",
            "logged_at", "tip", "model_generated"]
    out_csv = ROUND / "legs_dec29_trackeronly_ncaab_gamelines.csv"
    with open(out_csv, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for row in rows:
            w.writerow(row)

    # ---- prior settlement mapper validations (NOT this cohort) ----
    val = {}
    r555 = ROOT / "research/model_continuous/round_555/legs_dec18_19_21_22_23_qtl_ncaab_nfl_residual.csv"
    for dt in ["2026-12-18", "2026-12-19", "2026-12-21", "2026-12-22", "2026-12-23"]:
        digits = dt.replace("-", "")
        val[f"r555_ncaab_{digits}"] = validate_prior(
            r555, digits, sb[digits], f"round555 NCAAB {dt}",
            filter_fn=lambda it, dt=dt: str(it.get("sport", "")).lower() == "ncaab"
            and str(it.get("date", "")) == dt)
    for path, digits, label in [
        (ROOT / "research/model_continuous/round_589/legs_dec28_qtl_ncaab_residual.csv", "20261228", "round589 NCAAB 2026-12-28"),
        (ROOT / "research/model_continuous/round_591/legs_dec28_qtl_ncaab_tracker.csv", "20261228", "round591 NCAAB 2026-12-28"),
        (ROOT / "research/model_continuous/round_596/legs_dec28_ncaab_residual_nonchalk_yes.csv", "20261228", "round596 NCAAB 2026-12-28"),
        (ROOT / "research/model_continuous/round_603/legs_dec29_qtl_ncaab_yes.csv", "20261229", "round603 NCAAB 2026-12-29"),
    ]:
        val[label] = validate_prior(path, digits, sb[digits], label)

    total_val = sum(v["matches_y"] for v in val.values())
    total_mis = sum(v["mismatches"] for v in val.values())

    # ---- summary meta ----
    settled = [r for r in rows if r["matched"] == 1]
    meta = {
        "date_pt": DATE,
        "sport": "NCAAB",
        "sample_id": SAMPLE_ID,
        "source": "forward_tracker/log.jsonl 26DEC29 trailer-only tickers (frozen cohort)",
        "frozen_cohort_n": len(cohort),
        "settled_binary_legs": len(settled),
        "excluded_legs": len(rows) - len(settled),
        "excluded_reasons": dict(excl_reason),
        "candidates_unscored_yes": len(cohort),
        "games_settled": len({r["game_id"] for r in settled}),
        "dates": [DATE],
        "settled_by_market": dict(collections.Counter(r["market"] for r in settled)),
        "settled_by_side": dict(collections.Counter(r["side"] for r in settled)),
        "settled_by_market_side": {f"{k[0]}|{k[1]}": v for k, v in
                                   collections.Counter((r["market"], r["side"]) for r in settled).items()},
        "y_ones": int(sum(int(r["y"]) for r in settled)),
        "y_mean": round(float(sum(int(r["y"]) for r in settled) / max(len(settled), 1)), 6),
        "ask_min": min(float(r["ask"]) for r in settled),
        "ask_max": max(float(r["ask"]) for r in settled),
        "model_p_min": min(float(r["model_p"]) for r in settled),
        "model_p_max": max(float(r["model_p"]) for r in settled),
        "model_sources": sorted({r["model_source"] for r in settled}),
        "model_versions": sorted({r["model_version"] for r in settled}),
        "alias_resolutions_cohort": alias_log,
        "ft_results_cross_check": ft_cross,
        "settlement_validation": val,
        "settlement_validation_total_matches": total_val,
        "settlement_validation_total_mismatches": total_mis,
        "validation_failed": bool(ft_cross["mismatch"] > 0 or total_mis > 0),
    }
    (ROUND / "extract_606_meta.json").write_text(json.dumps(meta, indent=2, sort_keys=True, default=str) + "\n")
    print(json.dumps(meta, indent=2, sort_keys=True, default=str))


if __name__ == "__main__":
    main()
