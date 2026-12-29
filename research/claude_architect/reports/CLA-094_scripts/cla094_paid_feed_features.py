#!/usr/bin/env python3
"""CLA-094 prototype: leak-guarded feature extraction from the Evolving-Hockey and
KenPom snapshot folders, plus a shadow-row builder for NHL and NCAAB tail legs.

STATUS: NOT EXECUTED. Python is refused in the research runner, so every number in
the report came from the jq programs in README.md. Run `--selftest` first: it
checks this code against golden values measured with jq on the 2026-12-26 snapshot.

Read-only on data/. Writes only the file named by --out. Opens no database, makes
no network call and imports no production module. Nothing here places a bet.

Usage:
  python3 cla094_paid_feed_features.py --selftest
  python3 cla094_paid_feed_features.py --sport nhl   --games nhl_games.json   --decision-utc 2026-12-27T22:30:00Z --out nhl_shadow.jsonl
  python3 cla094_paid_feed_features.py --sport ncaab --games ncaab_games.json --decision-utc 2026-12-27T22:30:00Z --out ncaab_shadow.jsonl \
      --crosswalk research/claude_architect/reports/CLA-051_scripts/kenpom_wide_2026-12-26.jsonl

Input games file: a JSON list.
  NHL row:   {"game_id", "away", "home", "away_goalie", "home_goalie",
              "away_goalie_status", "home_goalie_status"}          (NHL three-letter codes)
  NCAAB row: {"game_id", "fav_espn_id", "dog_espn_id", "site": "fav_home"|"dog_home"|"neutral",
              "close_total", "close_spread"}                       (spread = points the favourite gives, positive)
Any other keys (ticker, side, rung, ask, p_base) are copied through to the shadow row.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import unicodedata
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path
from typing import Any, Dict, List, Optional

FEED_ROOT = Path("data/_guardian_paid_feeds")
SCHEMA = "cla094.v1"
MAX_AGE_H = 36.0            # a snapshot older than this at decision time is logged but marked stale
GOALIE_SHRINK_FA = 4200.0   # unblocked shots of shrinkage, CLA-049 section 3.2
BACKUP_GP_SHARE = 0.50      # same cut as tail_total_boosters.NHL_BACKUP_GP_SHARE
BP88_PAIR_CUT = 0.05        # same cut as tail_total_boosters.NHL_XG_RAPM_MAX_COMBINED
BP88_TOP_N = 5              # same as tail_total_boosters.NHL_XG_TOP_N_SHOOTOUT
NCAAB_HOME_PTS = 3.3        # CLA-085 section 6.3
EH_TEAM = {"L.A": "LAK", "S.J": "SJS", "T.B": "TBL", "N.J": "NJD"}
MISSING = {"", "NA", "NULL", "NaN", "nan", "None"}


# ----------------------------------------------------------------- helpers
def norm_name(s: Any) -> str:
    """Letters only, lower case, accents removed, parenthesised suffix dropped.
    'Daniil Tarasov (G)' and 'Daniil Tarasov' both give 'daniiltarasov'."""
    t = unicodedata.normalize("NFKD", str(s or ""))
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    t = re.sub(r"\(.*?\)", " ", t)
    return re.sub(r"[^a-z]+", "", t)


def num(v: Any) -> Optional[float]:
    if v is None:
        return None
    s = str(v).strip()
    if s in MISSING:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def parse_utc(s: Any) -> datetime:
    d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _one(folder: Path, pattern: str) -> Path:
    hits = sorted(folder.glob(pattern))
    if len(hits) != 1:
        raise FileNotFoundError(f"expected exactly one {pattern} in {folder}, found {len(hits)}")
    return hits[0]


def _rows(path: Path) -> List[Dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


# ---------------------------------------------------------- snapshot guard
def pick_snapshot(source: str, decision_utc: datetime, root: Path = FEED_ROOT,
                  max_age_h: float = MAX_AGE_H) -> Optional[Dict[str, Any]]:
    """Latest snapshot whose manifest capture time is strictly before decision_utc.
    A snapshot captured after the decision time is never returned (leak guard)."""
    best = None
    base = root / source
    for d in sorted(base.glob("20??-??-??")) if base.is_dir() else []:
        man = d / "manifest.json"
        if not man.is_file():
            continue
        try:
            cap = parse_utc(json.loads(man.read_text())["captured_at_utc"])
        except Exception:
            continue
        if cap < decision_utc and (best is None or cap > best[1]):
            best = (d, cap)
    if best is None:
        return None
    d, cap = best
    age_h = (decision_utc - cap).total_seconds() / 3600.0
    return {"dir": d, "captured_at_utc": cap.isoformat(), "age_h": round(age_h, 2),
            "stale": age_h > max_age_h, "snapshot_id": f"{source}:{d.name}"}


# ------------------------------------------------------- Evolving-Hockey
def eh_team_table(snap_dir: Path) -> Dict[str, Dict[str, float]]:
    """Per team, from skater even-strength RAPM.
    ev_bp88 : TOI-weighted mean of (xGF/60 + xGA/60). This is the number BP-88 vetoes on.
    xgf5, xga5, cf5, ca5 : five-skater sums, league mean removed (CLA-049 section 2.3 rule 5).
    evt5 : xgf5 + xga5 (xG event level; positive = more expected goals both ways)."""
    cols = ("xGF/60", "xGA/60", "CF/60", "CA/60")
    acc: Dict[str, List[float]] = {}
    lg = [0.0] * 5
    for r in _rows(_one(snap_dir, "EH_rapm_sk_stats_ev_regular_*.csv")):
        team = EH_TEAM.get(r["Team"], r["Team"])
        toi = num(r["TOI"])
        vals = [num(r[c]) for c in cols]
        if not toi or any(v is None for v in vals):
            continue
        a = acc.setdefault(team, [0.0] * 5)
        a[0] += toi
        lg[0] += toi
        for i, v in enumerate(vals, 1):
            a[i] += toi * v
            lg[i] += toi * v
    lgm = [lg[i] / lg[0] for i in range(1, 5)]
    out: Dict[str, Dict[str, float]] = {}
    for team, a in acc.items():
        m = [a[i] / a[0] for i in range(1, 5)]
        row = {"ev_bp88": m[0] + m[1],
               "xgf5": 5 * (m[0] - lgm[0]), "xga5": 5 * (m[1] - lgm[1]),
               "cf5": 5 * (m[2] - lgm[2]), "ca5": 5 * (m[3] - lgm[3])}
        row["evt5"] = row["xgf5"] + row["xga5"]
        out[team] = row
    return out


def eh_goalie_table(snap_dir: Path) -> Dict[str, Any]:
    """Per goalie stint: games-played share of the team's busiest goalie, BP-88 role label,
    shrunk quality per unblocked even-strength shot, and unblocked shots faced per 60."""
    raw = []
    for r in _rows(_one(snap_dir, "EH_gar_gl_stats_regular_*.csv")):
        gp, toi, fa, evd = num(r["GP"]), num(r["TOI_EV"]), num(r["FA_EV"]), num(r["EVD_GAR"])
        if gp is None or not toi or not fa or evd is None:
            continue
        raw.append({"name": r["Player"], "key": norm_name(r["Player"]),
                    "team": EH_TEAM.get(r["Team"], r["Team"]), "gp": gp, "toi_ev": toi, "fa_ev": fa, "evd": evd})
    lg = sum(x["evd"] for x in raw) / sum(x["fa_ev"] for x in raw)
    top: Dict[str, float] = {}
    for x in raw:
        top[x["team"]] = max(top.get(x["team"], 0.0), x["gp"])
    rows: Dict[tuple, Dict[str, Any]] = {}
    busiest: Dict[str, Dict[str, Any]] = {}
    for x in raw:
        share = x["gp"] / top[x["team"]]
        rec = {"name": x["name"], "team": x["team"], "gp": x["gp"], "team_top_gp": top[x["team"]],
               "share": share, "role": "starter" if share >= BACKUP_GP_SHARE else "backup",
               "fa_ev": x["fa_ev"],
               "q_shr": (x["evd"] - lg * x["fa_ev"]) / (x["fa_ev"] + GOALIE_SHRINK_FA),
               "fa60_ev": 60.0 * x["fa_ev"] / x["toi_ev"]}
        rows[(x["team"], x["key"])] = rec
        if x["team"] not in busiest or x["gp"] > busiest[x["team"]]["gp"]:
            busiest[x["team"]] = rec
    sums = sorted(a["q_shr"] + b["q_shr"] for a, b in combinations(busiest.values(), 2))
    return {"rows": rows, "league_evd_per_fa": lg, "teams": set(top),
            "gq_pair_cut_low": sums[len(sums) // 3] if sums else None}


def goalie_features(gt: Dict[str, Any], team: str, name: Any) -> Dict[str, Any]:
    """A named starter with no row for this team is 'absent' (the export drops goalies with
    one game). 'absent' counts as a backup for the dual-backup flag: fail closed."""
    if not name:
        return {"role": "unnamed", "share": None, "q_shr": None, "fa_ev": None}
    rec = gt["rows"].get((team, norm_name(name)))
    if rec is None:
        return {"role": "absent", "share": None, "q_shr": None, "fa_ev": None}
    return {k: rec[k] for k in ("role", "share", "q_shr", "fa_ev")}


def nhl_shadow_rows(games: List[Dict[str, Any]], snap: Dict[str, Any], decision_utc: datetime) -> List[Dict[str, Any]]:
    tt = eh_team_table(snap["dir"])
    gt = eh_goalie_table(snap["dir"])
    pair: Dict[str, Optional[float]] = {}
    for g in games:
        a, h = tt.get(g["away"]), tt.get(g["home"])
        pair[str(g["game_id"])] = None if a is None or h is None else a["ev_bp88"] + h["ev_bp88"]
    ranked = sorted((k for k, v in pair.items() if v is not None), key=lambda k: -pair[k])
    rank = {k: i + 1 for i, k in enumerate(ranked)}
    out = []
    for g in games:
        gid = str(g["game_id"])
        a, h = tt.get(g["away"]), tt.get(g["home"])
        ga = goalie_features(gt, g["away"], g.get("away_goalie"))
        gh = goalie_features(gt, g["home"], g.get("home_goalie"))
        gq = None if ga["q_shr"] is None or gh["q_shr"] is None else ga["q_shr"] + gh["q_shr"]
        shares = [s for s in (ga["share"], gh["share"]) if s is not None]
        row = dict(g)
        row.update(_common(snap, decision_utc, "nhl"))
        row.update({
            "eh_ev_pair_bp88": pair[gid],
            "eh_ev_rank_on_slate": rank.get(gid),
            "eh_slate_games": len(ranked),
            "eh_evt5_pair": None if a is None or h is None else a["evt5"] + h["evt5"],
            "eh_cf5_ca5_pair": None if a is None or h is None else a["cf5"] + a["ca5"] + h["cf5"] + h["ca5"],
            "eh_away_role": ga["role"], "eh_home_role": gh["role"],
            "eh_away_gp_share": ga["share"], "eh_home_gp_share": gh["share"],
            "eh_max_gp_share": max(shares) if len(shares) == 2 else None,
            "eh_gq_pair": gq, "eh_gq_cut_low": gt["gq_pair_cut_low"],
            "eh_min_fa_ev": min((x for x in (ga["fa_ev"], gh["fa_ev"]) if x is not None), default=None),
            # shadow flags: logged, never applied by this script
            "flag_eh_high_event": None if pair[gid] is None else pair[gid] > BP88_PAIR_CUT,
            "flag_eh_top5": (rank.get(gid, 99) <= BP88_TOP_N) if len(ranked) > BP88_TOP_N else False,
            "flag_dual_backup": ga["role"] in ("backup", "absent") and gh["role"] in ("backup", "absent"),
            "flag_goalie_absent": "absent" in (ga["role"], gh["role"]),
            "flag_goalie_quality_low": None if gq is None or gt["gq_pair_cut_low"] is None else gq < gt["gq_pair_cut_low"],
        })
        out.append(row)
    return out


# ------------------------------------------------------------------ KenPom
KP_FILES = (("summary", ""), ("offense", "off_"), ("defense", "def_"), ("misc", ""), ("height", ""), ("pointdist", ""))


def kenpom_table(snap_dir: Path) -> Dict[str, Any]:
    """One dict per TeamName. Rank columns and DFP dropped, 'NA'/'NULL' -> None,
    offense/defense four factors prefixed, steal rates rescaled to percent."""
    wide: Dict[str, Dict[str, Optional[float]]] = {}
    for stem, prefix in KP_FILES:
        for r in _rows(_one(snap_dir, stem + "*.csv")):
            w = wide.setdefault(r["TeamName"], {})
            for k, v in r.items():
                if k in ("Season", "TeamName", "DFP") or "Rank" in k:
                    continue
                w[prefix + k] = num(v)
    for w in wide.values():
        for k in ("StlRate", "OppStlRate"):
            if w.get(k) is not None:
                w[k] *= 100.0
    n = len(wide)
    league = {k: sum(w[k] for w in wide.values()) / n for k in ("AdjTempo", "AdjOE", "AdjDE")}
    return {"teams": wide, "league": league}


def load_crosswalk(path: Path) -> Dict[str, str]:
    """ESPN team id -> KenPom TeamName, from any JSONL with TeamName and espn_id keys."""
    out = {}
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                r = json.loads(line)
                if r.get("espn_id") is not None and r.get("TeamName"):
                    out[str(r["espn_id"])] = r["TeamName"]
    return out


def ncaab_features(kp: Dict[str, Any], fav: str, dog: str, site: str,
                   close_total: Optional[float], close_spread: Optional[float]) -> Dict[str, Any]:
    f, d, lg = kp["teams"].get(fav), kp["teams"].get(dog), kp["league"]
    if f is None or d is None:
        return {"kp_matched": False}
    poss = f["AdjTempo"] * d["AdjTempo"] / lg["AdjTempo"]
    pf = f["AdjOE"] * d["AdjDE"] / lg["AdjOE"]
    pd = d["AdjOE"] * f["AdjDE"] / lg["AdjOE"]
    hca = NCAAB_HOME_PTS if site == "fav_home" else (-NCAAB_HOME_PTS if site == "dog_home" else 0.0)
    total = poss * (pf + pd) / 100.0
    margin = poss * (pf - pd) / 100.0 + hca
    return {
        "kp_matched": True,
        "kp_pace_exp": poss,
        "kp_tempo_mismatch": abs(f["AdjTempo"] - d["AdjTempo"]),
        "kp_total": total,
        "kp_total_gap": None if close_total is None else total - close_total,
        "kp_em_gap": f["AdjEM"] - d["AdjEM"],
        "kp_margin": margin,
        "kp_margin_gap": None if close_spread is None else margin - close_spread,
        "kp_fav_to": f.get("off_TOPct"), "kp_dog_forced_to": d.get("def_TOPct"),
        "kp_3par_sum": None if f.get("FG3Rate") is None or d.get("FG3Rate") is None else f["FG3Rate"] + d["FG3Rate"],
        "kp_ftr_sum": None if f.get("off_FTRate") is None or d.get("off_FTRate") is None else f["off_FTRate"] + d["off_FTRate"],
        "kp_fav_exp": f.get("Exp"), "kp_fav_continuity": f.get("Continuity"),
    }


def ncaab_shadow_rows(games: List[Dict[str, Any]], snap: Dict[str, Any], decision_utc: datetime,
                      xwalk: Dict[str, str]) -> List[Dict[str, Any]]:
    kp = kenpom_table(snap["dir"])
    out = []
    for g in games:
        row = dict(g)
        row.update(_common(snap, decision_utc, "ncaab"))
        fav, dog = xwalk.get(str(g.get("fav_espn_id"))), xwalk.get(str(g.get("dog_espn_id")))
        row.update(ncaab_features(kp, fav, dog, g.get("site", "neutral"),
                                  num(g.get("close_total")), num(g.get("close_spread"))))
        out.append(row)
    return out


# ------------------------------------------------------------ shadow rows
def _common(snap: Dict[str, Any], decision_utc: datetime, sport: str) -> Dict[str, Any]:
    return {"schema": SCHEMA, "sport": sport, "decision_utc": decision_utc.isoformat(),
            "snapshot_id": snap["snapshot_id"], "snapshot_captured_utc": snap["captured_at_utc"],
            "snapshot_age_h": snap["age_h"], "snapshot_stale": snap["stale"],
            "features_eligible": not snap["stale"],
            "outcome": None, "graded_utc": None}


def write_jsonl(rows: List[Dict[str, Any]], path: Path) -> None:
    with path.open("a", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, sort_keys=True, default=str) + "\n")


# ---------------------------------------------------------------- selftest
def selftest(root: Path = FEED_ROOT) -> int:
    """Golden values measured with jq on the 2026-12-26 snapshot (report sections 2 and 3)."""
    fails: List[str] = []

    def check(label: str, got: Any, want: Any, tol: float = 0.0) -> None:
        ok = (got == want) if tol == 0.0 else (got is not None and abs(got - want) <= tol)
        if not ok:
            fails.append(f"{label}: got {got!r}, want {want!r}")

    before = parse_utc("2026-12-26T17:00:00Z")
    after = parse_utc("2026-12-27T00:00:00Z")
    check("no snapshot before capture", pick_snapshot("evolving_hockey", before, root), None)
    eh = pick_snapshot("evolving_hockey", after, root)
    check("eh snapshot id", eh and eh["snapshot_id"], "evolving_hockey:2026-12-26")
    tt = eh_team_table(eh["dir"])
    check("eh teams", len(tt), 32)
    check("CAR ev_bp88", tt["CAR"]["ev_bp88"], 0.0993, 0.0002)
    check("EDM ev_bp88", tt["EDM"]["ev_bp88"], -0.0814, 0.0002)
    vals = [v["ev_bp88"] for v in tt.values()]
    check("mean ev_bp88", sum(vals) / 32, 0.006712, 0.00002)
    check("pairs above 0.05", sum(1 for a, b in combinations(vals, 2) if a + b > BP88_PAIR_CUT), 129)
    gt = eh_goalie_table(eh["dir"])
    check("goalie rows", len(gt["rows"]), 77)
    check("league EVD per FA", gt["league_evd_per_fa"], 0.005904, 0.000002)
    check("starters", sum(1 for r in gt["rows"].values() if r["role"] == "starter"), 55)
    check("Tarasov found", goalie_features(gt, "DET", "Daniil Tarasov")["role"] != "absent", True)
    check("one-game goalie absent", goalie_features(gt, "NYR", "James Reimer")["role"], "absent")
    kp_snap = pick_snapshot("kenpom", after, root)
    kp = kenpom_table(kp_snap["dir"])
    check("kenpom teams", len(kp["teams"]), 365)
    check("league AdjTempo", kp["league"]["AdjTempo"], 68.4269, 0.0002)
    check("league AdjOE", kp["league"]["AdjOE"], 107.7009, 0.0002)
    check("DFP dropped", any("DFP" in w for w in kp["teams"].values()), False)
    check("rank columns dropped", any("Rank" in k for w in kp["teams"].values() for k in w), False)
    check("West Florida continuity null", kp["teams"]["West Florida"]["Continuity"], None)
    check("steal rate in percent", 5.0 < kp["teams"]["Air Force"]["StlRate"] < 20.0, True)
    for f in fails:
        print("FAIL", f)
    print("selftest:", "PASS" if not fails else f"{len(fails)} failure(s)")
    return 1 if fails else 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--sport", choices=("nhl", "ncaab"))
    ap.add_argument("--games", type=Path)
    ap.add_argument("--decision-utc")
    ap.add_argument("--crosswalk", type=Path)
    ap.add_argument("--feed-root", type=Path, default=FEED_ROOT)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest(a.feed_root)
    if not (a.sport and a.games and a.decision_utc and a.out):
        ap.error("--sport, --games, --decision-utc and --out are required")
    decision = parse_utc(a.decision_utc)
    games = json.loads(a.games.read_text())
    source = "evolving_hockey" if a.sport == "nhl" else "kenpom"
    snap = pick_snapshot(source, decision, a.feed_root)
    if snap is None:
        print(f"no {source} snapshot captured before {decision.isoformat()}; nothing written", file=sys.stderr)
        return 2
    if a.sport == "nhl":
        rows = nhl_shadow_rows(games, snap, decision)
    else:
        if not a.crosswalk:
            ap.error("--crosswalk is required for ncaab")
        rows = ncaab_shadow_rows(games, snap, decision, load_crosswalk(a.crosswalk))
    write_jsonl(rows, a.out)
    print(f"wrote {len(rows)} rows to {a.out} from {snap['snapshot_id']} (age {snap['age_h']} h, stale={snap['stale']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
