#!/usr/bin/env python3
"""Round 593 extraction + settlement mapper.

Cohort: fresh never-scored 2026-12-28 PT NFL quote-time-log residual YES
tickers (served new alt_dist-v1 model_p, ask; prior scored tickers excluded).
Settles from data/raw/nfl_games.csv season 2026 final row. Also validates the
settlement mapper against 117 prior settled NFL legs (rounds 551/553/544/540;
NOT scored here).

Read-only on snapshots, prior-round files, nfl_games.csv. Writes only this
round folder. Light local join (no fit/bootstrap; scoring runs off-box).
"""
from __future__ import annotations

import glob
import json
import re
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
LOG_DIR = ROOT / "research/model_continuous/quote_time_log/log"
MANIFEST = LOG_DIR / "manifest.jsonl"
FT_LOG = ROOT / "research/forward_tracker/log.jsonl"
FT_RESULTS = ROOT / "research/forward_tracker/results.jsonl"
CHALK_SETTLED = ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl"
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
DATE = "2026-12-28"
SAMPLE_ID = "shadow_fixes_post_dec28_qtl_nfl_yes_2026"

MARKET_MAP = {"moneyline": "moneyline", "spread": "spread", "total": "total"}
NFL_ALIAS = {"LAR": "LA", "WSH": "WAS", "JAX": "JAC"}


def nfl_snapshot_files():
    files = []
    with open(MANIFEST) as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            rbs = o.get("rows_by_sport", {}) or {}
            if int(rbs.get("NFL", 0)) > 0:
                files.append(str(LOG_DIR / o["file"]))
    return sorted(files)


def load_nfl_games():
    d = pd.read_csv(NFL_GAMES)
    d = d[d["season"] == 2026]
    rows = {}
    for x in d.itertuples(index=False):
        gd = str(x.gameday)[:10]
        key = (gd, str(x.away_team) + str(x.home_team))
        rows[key] = {
            "away": str(x.away_team), "home": str(x.home_team),
            "away_score": x.away_score, "home_score": x.home_score,
            "gameday": gd, "game_id": str(x.game_id),
        }
    return rows


def event_to_date(ev: str) -> Optional[str]:
    m = re.match(r"^\d{2}([A-Z]{3})(\d{2})", ev)
    if not m:
        return None
    mon = {"JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
           "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12"}.get(m.group(1))
    if not mon:
        return None
    return f"2026-{mon}-{m.group(2)}"


def parse_lead_code(s: str) -> Tuple[str, Optional[int]]:
    m = re.match(r"^([A-Za-z]+)(\d+)?$", str(s))
    if not m:
        return str(s), None
    return m.group(1), int(m.group(2)) if m.group(2) else None


def settle_nfl(rec: Dict[str, Any], nfl_rows) -> Tuple[bool, Optional[float], Optional[int], str]:
    ticker = str(rec["ticker"])
    parts = ticker.split("-")
    ev = parts[1]
    dt = event_to_date(ev)
    rest = ev[7:]
    row = nfl_rows.get((dt, rest))
    if row is None:
        for a, b in NFL_ALIAS.items():
            if a in rest:
                row = nfl_rows.get((dt, rest.replace(a, b)))
                if row is not None:
                    break
    if row is None:
        return False, None, None, "no_final_nfl_game_row"
    if row["away_score"] is None or row["home_score"] is None or pd.isna(row["away_score"]) or pd.isna(row["home_score"]):
        return False, None, None, "missing_score"
    scores = {row["away"]: float(row["away_score"]), row["home"]: float(row["home_score"])}
    mk = str(rec["market"]).lower()
    sfx = parts[-1]
    code, _num = parse_lead_code(sfx)
    line = rec.get("line")
    try:
        line_val = float(line) if line not in (None, "") and str(line) != "nan" and not pd.isna(line) else None
    except Exception:
        line_val = None
    if mk == "total":
        if line_val is None:
            return False, None, None, "missing_line"
        tot = sum(scores.values())
        if abs(tot - line_val) < 1e-9:
            return False, tot, None, "push"
        return True, tot, (1 if tot > line_val else 0), ""
    team_code = NFL_ALIAS.get(str(code), str(code))
    if team_code not in scores:
        return False, None, None, f"team_code_unmatched:{code}"
    opp = [k for k in scores if k != team_code][0]
    ts, os_ = scores[team_code], scores[opp]
    if mk == "moneyline":
        return True, ts - os_, (1 if ts > os_ else 0), ""
    if mk == "spread":
        if line_val is None:
            return False, None, None, "missing_line"
        margin = ts - os_
        if abs(margin - line_val) < 1e-9:
            return False, margin, None, "push"
        return True, margin, (1 if margin > line_val else 0), ""
    return False, None, None, "unhandled_market"


def build_cohort() -> Tuple[pd.DataFrame, int]:
    cols = ["snapshot_ts_utc", "snapshot_ts_pt", "game_date_pt", "ticker", "sport",
            "market_type", "game_id", "game_key", "event_ticker", "game_start_utc",
            "side", "ask", "bid", "ask_valid", "pregame", "minutes_to_tip", "model_p",
            "model_p_raw", "model_source", "model_version", "line", "player", "team",
            "kalshi_title", "yes_sub_title"]
    parts = []
    n_files = 0
    for f in nfl_snapshot_files():
        n_files += 1
        d = pd.read_parquet(f, columns=cols)
        d = d[(d["game_date_pt"].astype(str) == DATE)
              & (d["sport"].astype(str).str.upper() == "NFL")]
        if not len(d):
            continue
        for c in ("ask", "bid", "model_p", "model_p_raw", "minutes_to_tip", "line"):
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

    # prior scored union (same rule as preflight)
    union = set()
    with open(FT_RESULTS) as fh:
        for line in fh:
            if '"ticker"' in line:
                try:
                    union.add(str(json.loads(line)["ticker"]))
                except Exception:
                    pass
    with open(CHALK_SETTLED) as fh:
        for line in fh:
            try:
                union.add(str(json.loads(line)["ticker"]))
            except Exception:
                pass
    leg_files = sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/legs*.csv")))
    leg_files += sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/events*.csv")))
    for p in leg_files:
        if "/round_593/" in p:
            continue
        try:
            dd = pd.read_csv(p)
        except Exception:
            continue
        for c in ("ticker", "ticker_ml", "ticker_sp"):
            if c in dd.columns:
                union |= set(dd[c].dropna().astype(str))

    qy = q[q["side"] == "yes"].copy()
    qy = qy[~qy["ticker"].isin(union)].copy()
    qy["sport"] = qy["sport"].astype(str).str.upper()
    qy["market"] = [MARKET_MAP.get(mk, mk) for mk in qy["market_type"].astype(str).str.lower()]
    qy["date"] = DATE
    qy["threshold"] = qy["line"]
    qy["cal_p"] = qy["model_p"]

    # tracker membership (descriptive)
    trk = set()
    with open(FT_LOG) as fh:
        for line in fh:
            if "26DEC28" not in line:
                continue
            try:
                o = json.loads(line)
                t = o.get("ticker")
                if t:
                    trk.add(str(t))
            except Exception:
                pass
    qy["in_tracker"] = qy["ticker"].isin(trk)
    return qy, n_files


def settle_frame(df: pd.DataFrame, nfl_rows) -> pd.DataFrame:
    matched, vals, ys, reasons = [], [], [], []
    for _, r in df.iterrows():
        m, sv, y, reason = settle_nfl(r, nfl_rows)
        matched.append(m); vals.append(sv); ys.append(y); reasons.append(reason)
    out = df.copy()
    out["matched"] = matched
    out["stat_value"] = vals
    out["y"] = ys
    out["exclude_reason"] = reasons
    return out


def validate_prior(nfl_rows) -> Dict[str, Any]:
    res = {}
    sets = [
        ("r551_dec25", ROOT / "research/model_continuous/round_551/legs_dec25_qtl_espn_residual.csv"),
        ("r553_dec23_24", ROOT / "research/model_continuous/round_553/legs_dec23_24_qtl_espn_residual.csv"),
        ("r544_dec18_23", ROOT / "research/model_continuous/round_544/legs_residual.csv"),
        ("r540_dec24", ROOT / "research/model_continuous/round_540/legs_dec24.csv"),
    ]
    total_mapped = 0
    total_agree = 0
    total_mism = 0
    for name, path in sets:
        d = pd.read_csv(path)
        if "sport" in d.columns:
            v = d[d["sport"].astype(str).str.upper() == "NFL"].copy()
        else:
            v = d.copy()
            v["sport"] = "NFL"
        if "market" not in v.columns and "market_type" in v.columns:
            v["market"] = v["market_type"]
        if "market" not in v.columns:
            v["market"] = v["ticker"].astype(str).map(
                lambda t: "spread" if t.startswith("KXNFLSPREAD") else ("total" if t.startswith("KXNFLTOTAL") else "moneyline"))
        if "matched" in v.columns:
            v = v[v["matched"] == 1].copy()
        v = v[v["y"].notna()].copy()
        sv = settle_frame(v, nfl_rows)
        mapped = sv[sv["y"].notna()].copy()
        expected = pd.to_numeric(v.loc[mapped.index, "y"], errors="coerce")
        got = pd.to_numeric(mapped["y"], errors="coerce")
        mism = mapped[got.astype(int) != expected.astype(int)]
        res[name] = {
            "rows_input": int(len(v)),
            "mapped": int(len(mapped)),
            "agree": int(len(mapped) - len(mism)),
            "mismatches": int(len(mism)),
            "unmapped_reasons": sv[sv["y"].isna()]["exclude_reason"].value_counts().to_dict(),
            "mismatch_examples": mism[["ticker", "market", "line", "stat_value", "y"]].head(10).to_dict("records"),
        }
        total_mapped += len(mapped)
        total_agree += len(mapped) - len(mism)
        total_mism += len(mism)
    res["total"] = {"mapped": int(total_mapped), "agree": int(total_agree), "mismatches": int(total_mism)}
    return res


def main():
    cohort, n_files = build_cohort()
    nfl_rows = load_nfl_games()
    settled = settle_frame(cohort, nfl_rows)
    settled["settled_yes"] = settled["y"]
    cols_order = ["ticker", "side", "sport", "market", "player", "team", "game_id", "date",
                  "threshold", "line", "ask", "bid", "model_p", "cal_p", "model_source",
                  "model_version", "event_ticker", "kalshi_title", "yes_sub_title",
                  "snapshot_ts_utc", "minutes_to_tip", "in_tracker", "matched",
                  "stat_value", "settled_yes", "y", "exclude_reason"]
    out = settled[cols_order].copy()
    out.to_csv(ROUND / "legs_dec28_qtl_nfl_yes.csv", index=False)

    val = validate_prior(nfl_rows)
    matched = settled[settled["y"].notna()].copy()
    matched["y"] = matched["y"].astype(int)
    meta = {
        "sample_id": SAMPLE_ID,
        "date_pt": DATE,
        "snapshot_files_scanned": int(n_files),
        "candidate_unscored_yes_tickers": int(len(cohort)),
        "candidate_by_market": {str(k): int(v) for k, v in cohort["market"].value_counts().items()},
        "candidate_games": int(cohort["game_id"].nunique()),
        "candidate_in_tracker": int(cohort["in_tracker"].sum()),
        "candidate_not_tracker": int((~cohort["in_tracker"]).sum()),
        "settled_binary_legs": int(len(matched)),
        "settled_tickers": int(matched["ticker"].nunique()),
        "settled_games": int(matched["game_id"].nunique()),
        "settled_by_market": {str(k): int(v) for k, v in matched["market"].value_counts().items()},
        "settled_by_model_source": {str(k): int(v) for k, v in matched["model_source"].value_counts().items()},
        "exclusion_reasons": settled[settled["y"].isna()]["exclude_reason"].value_counts().to_dict(),
        "y_ones": int(matched["y"].sum()),
        "y_mean": round(float(matched["y"].mean()), 6) if len(matched) else None,
        "ask_min": float(matched["ask"].min()) if len(matched) else None,
        "ask_max": float(matched["ask"].max()) if len(matched) else None,
        "model_p_min": float(matched["model_p"].min()) if len(matched) else None,
        "model_p_max": float(matched["model_p"].max()) if len(matched) else None,
        "band_080_099": int(((matched["model_p"] >= 0.80) & (matched["model_p"] <= 0.99)).sum()),
        "settlement_validation_prior": val,
    }
    with open(ROUND / "extract_593_meta.json", "w") as fh:
        json.dump(meta, fh, indent=2, sort_keys=True)
    print(json.dumps(meta, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
