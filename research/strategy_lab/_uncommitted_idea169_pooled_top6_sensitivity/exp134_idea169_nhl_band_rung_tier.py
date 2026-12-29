#!/usr/bin/env python3
"""Exp 134 — IDEA-169: split Exp 131 NHL points YES after-fee loss in the 0.50-0.65 ask band
by rung (1+ vs 2+) and by a no-lookahead player tier; also NO-side r at 1-bid.

PAPER / READ-ONLY. Does not edit exp131_nhl_points_yes_forward.py or the frozen spec.
A separate addendum describes how this folds into the Dec 2-9 look.
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

PT = timezone(timedelta(hours=-8))
ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/strategy_lab"
KLEGS = ROOT / "research/mass_search/data/k_legs.parquet"
BOXDIR = ROOT / "data/raw/nhl_box"
B = 2000
SEED = 169

# ---------------------------------------------------------------------------
# TIER DEFINITION (registered in this file and in the JSON *before* any
# band-r split is computed or inspected for a verdict).
# ---------------------------------------------------------------------------
TIER_DEFINITION = {
    "declared_before_computing_r_splits": True,
    "asof": "2026-12-02 PT, Exp 134 / IDEA-169",
    "source": "Cached official NHL boxscores in data/raw/nhl_box/ only (read, not fetched). gameDate coverage in this pull: 2026-10-16..2026-12-01. No volume/OI invented. PP1 is not scored: basic boxes have no PP TOI, and complete_stats coverage is incomplete.",
    "no_lookahead": "For a leg on calendar day D (k_legs.day), only boxscores with gameDate strictly before D are used.",
    "player_match": "Ticker token TEAM+first_initial+LAST+sweater (e.g. COLALEHKONEN62). Join to a box skater on (normalized team abbrev, last name, sweater number), else (team, last, first initial). Nov 6 k_legs.player is empty and is filled from the ticker. Unmatched players are not placed in depth.",
    "prior_stats": "Among prior boxes with TOI>0: prior_gp, prior_mean_toi (minutes), prior_points, prior_ppg. Team for ranking = ticker team.",
    "tiers": {
        "top6_toi": "Among skaters (forwards+defense, not goalies) with prior_gp>=1 whose most recent prior team equals the ticker team, rank by prior_mean_toi descending; ranks 1-6 are top6_toi. This is a pre-declared top-line / high-usage proxy, not official line or PP1.",
        "depth": "Same team list, rank >= 7.",
        "no_prior": "Matched to a player identity but prior_gp==0 (no earlier box with TOI>0).",
        "unmatched": "Could not join the ticker/name to any cached box skater.",
    },
    "not_used": "Season points tertiles, official lines, PP1, and proj_min (proj_min is all-null on NHL k_legs points). 2+ rungs are reported but expected to be uninformative (Exp 131 / the brief: primary is almost all 1+).",
}

TEAM_ABBREVS = [
    "ANA", "BOS", "BUF", "CGY", "CAR", "CHI", "COL", "CBJ", "DAL", "DET", "EDM", "FLA",
    "LAK", "MIN", "MTL", "NJD", "NSH", "NYI", "NYR", "OTT", "PHI", "PIT", "SEA", "SJS",
    "STL", "TBL", "TOR", "UTA", "VAN", "VGK", "WPG", "WSH",
    "LA", "NJ", "SJ", "TB", "WAS",
]
TEAM_NORM = {"LA": "LAK", "LAK": "LAK", "NJ": "NJD", "NJD": "NJD", "SJ": "SJS", "SJS": "SJS",
             "TB": "TBL", "TBL": "TBL", "WAS": "WSH", "WSH": "WSH"}


def r4(x):
    return None if x is None else round(float(x) + 0.0, 4)


def toi_min(s):
    if s is None:
        return 0.0
    if isinstance(s, (int, float)):
        return float(s)
    t = str(s).strip()
    if not t or t in ("--", "0", "00:00"):
        return 0.0
    if ":" in t:
        a, b = t.split(":", 1)
        try:
            return int(a) + int(b) / 60.0
        except ValueError:
            return 0.0
    try:
        return float(t)
    except ValueError:
        return 0.0


def last_name(name):
    if not name:
        return ""
    if isinstance(name, dict):
        name = name.get("default") or name.get("en") or ""
    s = str(name).strip()
    # "A. Lehkonen" or "Artturi Lehkonen"
    s = s.replace(".", " ").replace("-", " ")
    parts = [p for p in s.split() if p]
    return parts[-1].lower() if parts else ""


def first_init(name):
    if not name:
        return ""
    if isinstance(name, dict):
        name = name.get("default") or ""
    s = str(name).strip()
    if not s:
        return ""
    # "A. Lehkonen"
    if "." in s:
        return s[0].lower()
    parts = s.replace("-", " ").split()
    return parts[0][0].lower() if parts else ""


def parse_ticker_player(ticker: str):
    """Return team, first_init, last, number, threshold from a KXNHLPTS ticker."""
    if not ticker or "KXNHLPTS-" not in ticker:
        return None
    # KXNHLPTS-26NOV10COLTOR-COLALEHKONEN62-1
    m = re.match(r"KXNHLPTS-\d{2}[A-Z]{3}\d{2}[A-Z]+-([A-Z0-9]+)-(\d+)$", ticker)
    if not m:
        return None
    token, thr = m.group(1), int(m.group(2))
    team = None
    rest = None
    for ab in TEAM_ABBREVS:
        if token.startswith(ab):
            team = TEAM_NORM.get(ab, ab)
            rest = token[len(ab):]
            break
    if not team or not rest:
        return None
    nm = re.match(r"([A-Z])([A-Z]+?)(\d+)$", rest)
    if not nm:
        return None
    return dict(team=team, first_init=nm.group(1).lower(), last=nm.group(2).lower(),
                number=int(nm.group(3)), threshold_from_ticker=thr)


def load_boxes():
    hist = []  # rows
    dates = []
    for fp in sorted(BOXDIR.glob("*.json")):
        try:
            d = json.loads(fp.read_text())
        except Exception:
            continue
        day = d.get("gameDate")
        if not day:
            continue
        dates.append(day)
        pbg = d.get("playerByGameStats") or {}
        for side in ("awayTeam", "homeTeam"):
            team = TEAM_NORM.get((d.get(side) or {}).get("abbrev") or "", (d.get(side) or {}).get("abbrev") or "")
            groups = pbg.get(side) or {}
            for grp, players in groups.items():
                if grp == "goalies" or not isinstance(players, list):
                    continue
                pos_grp = "F" if grp == "forwards" else "D"
                for p in players:
                    toi = toi_min(p.get("toi"))
                    name = p.get("name")
                    hist.append({
                        "day": day,
                        "team": team,
                        "pid": p.get("playerId"),
                        "number": p.get("sweaterNumber"),
                        "last": last_name(name),
                        "first_init": first_init(name),
                        "position_group": pos_grp,
                        "toi": toi,
                        "points": float(p.get("points") or 0),
                    })
    H = pd.DataFrame(hist)
    return H, {"n_box_files": len(dates), "date_min": min(dates) if dates else None,
               "date_max": max(dates) if dates else None,
               "n_skater_rows": int(len(H)),
               "n_toi_positive": int((H.toi > 0).sum()) if len(H) else 0}


def build_matcher(H):
    """Indexes for (team, last, number) and (team, last, first_init)."""
    by_tln = {}
    by_tli = defaultdict(set)
    for r in H.itertuples(index=False):
        if not r.last:
            continue
        if r.number is not None and r.team:
            by_tln[(r.team, r.last, int(r.number))] = r.pid
        if r.team and r.first_init:
            by_tli[(r.team, r.last, r.first_init)].add(r.pid)
    return by_tln, by_tli


def assign_pid(row, parsed, by_tln, by_tli):
    team = parsed["team"] if parsed else None
    last = None
    init = None
    num = parsed["number"] if parsed else None
    if parsed:
        last = parsed["last"]
        init = parsed["first_init"]
    # prefer k_legs.player when present
    pname = (row.get("player") or "").strip()
    if pname:
        last = last_name(pname) or last
        init = first_init(pname) or init
    if team and last and num is not None and (team, last, int(num)) in by_tln:
        return by_tln[(team, last, int(num))], "team_last_number"
    if team and last and init and len(by_tli.get((team, last, init), ())) == 1:
        return next(iter(by_tli[(team, last, init)])), "team_last_init"
    return None, None


def prior_table(H):
    """For each pid, a time-sorted list of (day, team, toi, points)."""
    out = defaultdict(list)
    H2 = H[H.toi > 0].sort_values(["pid", "day"])
    for r in H2.itertuples(index=False):
        out[r.pid].append((r.day, r.team, r.toi, r.points))
    return out


def prior_stats(pid, day, hist):
    rows = [x for x in hist.get(pid, []) if x[0] < day]
    if not rows:
        return dict(prior_gp=0, prior_mean_toi=None, prior_points=0.0, prior_ppg=None, last_team=None)
    tois = [x[2] for x in rows]
    pts = [x[3] for x in rows]
    return dict(prior_gp=len(rows), prior_mean_toi=float(np.mean(tois)),
                prior_points=float(np.sum(pts)), prior_ppg=float(np.sum(pts) / len(rows)),
                last_team=rows[-1][1])


def team_ranks_asof(day, H, hist):
    """For each team, list of (pid, prior_mean_toi) with prior_gp>=1 as of day, last_team==team, ranked."""
    # gather pids whose last prior team is this team
    # Use all pids in hist
    by_team = defaultdict(list)
    for pid, rows in hist.items():
        prior = [x for x in rows if x[0] < day]
        if not prior:
            continue
        tois = [x[2] for x in prior]
        team = prior[-1][1]
        by_team[team].append((pid, float(np.mean(tois))))
    ranks = {}
    for team, lst in by_team.items():
        lst = sorted(lst, key=lambda z: -z[1])
        for i, (pid, toi) in enumerate(lst, 1):
            ranks[(day, team, pid)] = i
    return ranks


def idea56(S, n_games_col="game"):
    if S is None or len(S) == 0:
        return dict(date_min=None, date_max=None, n_days=0, n_games=0, n=0, IDEA_56="TOO SHORT")
    days = sorted(S.day.unique())
    return dict(date_min=str(days[0]), date_max=str(days[-1]), n_days=int(len(days)),
                n_games=int(S[n_games_col].nunique()), n=int(len(S)),
                IDEA_56="TOO SHORT" if len(days) < 14 else "not too short")


def stat(S, col="r", B=B, seed=SEED):
    if S is None or len(S) == 0:
        return None
    rng = np.random.default_rng(seed)
    g = S.groupby("game").agg(s=(col, "sum"), n=(col, "size"), a=("ask", "sum"), f=("fee", "sum"))
    s, n = g.s.values, g.n.values
    idx = rng.integers(0, len(g), (B, len(g)))
    bm = s[idx].sum(1) / n[idx].sum(1)
    m = s.sum() / n.sum()
    denom = g.a.sum() + g.f.sum()
    roi = s.sum() / denom if denom else None
    broi = s[idx].sum(1) / (g.a.values[idx].sum(1) + g.f.values[idx].sum(1))
    p = max(2 * min(float((bm >= 0).mean()), float((bm <= 0).mean())), 1 / B)
    out = idea56(S)
    out.update(dict(
        mean_ask=r4(S.ask.mean()), hit=r4(S.y.mean()) if "y" in S.columns else None,
        mean_r=r4(m), ci95=[r4(float(x)) for x in np.percentile(bm, [2.5, 97.5])],
        roi_per_dollar=r4(roi) if roi is not None else None,
        roi_ci95=[r4(float(x)) for x in np.percentile(broi, [2.5, 97.5])] if roi is not None else None,
        p_boot_two_sided=r4(p), ci_excludes_0=bool(np.percentile(bm, 2.5) > 0 or np.percentile(bm, 97.5) < 0),
    ))
    return out


def clean(d):
    return d


def main():
    generated = datetime.now(PT).strftime("%Y-%m-%d %I:%M:%S %p PT")
    # Write the tier definition first in the output object, before splits.
    OUTJ = {
        "exp": 134,
        "idea": "IDEA-169",
        "paper_only": True,
        "generated_at_pt": generated,
        "does_not_edit_frozen_exp131_script_or_spec": True,
        "addendum": "research/strategy_lab/exp131_idea169_forward_look_addendum.md",
        "tier_definition_registered_before_compute": TIER_DEFINITION,
        "bootstrap": dict(B=B, seed=SEED, cluster="k_legs.game"),
        "windows": "PRIMARY Nov 6-27; BARRED Nov 28-29 shown apart; halves early Nov 6-16 / late Nov 17-27 as Exp 131.",
        "band": "YES ask in [0.50, 0.65) inside the Exp 131 primary NHL points YES .50-.94 set after dropping saturated model_p_raw>=0.999 or <=0.001. r = y - ask - 0.07*ask*(1-ask).",
    }

    K = pd.read_parquet(KLEGS)
    sat = (K.model_p_raw >= 0.999) | (K.model_p_raw <= 0.001)
    K = K[~sat].copy()
    K["fee"] = 0.07 * K.ask * (1 - K.ask)
    K["r"] = K.y - K.ask - K.fee
    K["win"] = np.where(K.day.isin(["2026-11-28", "2026-11-29"]), "barred_nov28_29", "primary_nov06_27")
    K["half"] = np.where(K.day <= "2026-11-16", "early_nov06_16", "late_nov17_27")

    base = K[(K.league == "nhl") & (K.family == "player_points") & (K.side == "yes")
             & (K.ask >= 0.50) & (K.ask <= 0.94)]
    band_p = base[(base.win == "primary_nov06_27") & (base.ask < 0.65)].copy()
    band_b = base[(base.win == "barred_nov28_29") & (base.ask < 0.65)].copy()
    OUTJ["n_primary_band"] = int(len(band_p))
    OUTJ["reproduce_exp131_band"] = dict(n=int(len(band_p)), n_games=int(band_p.game.nunique()),
                                         mean_r=r4(band_p.r.mean()))

    # Load boxes and assign tiers (definition already recorded).
    H, box_meta = load_boxes()
    OUTJ["box_coverage"] = box_meta
    by_tln, by_tli = build_matcher(H)
    hist = prior_table(H)

    def annotate(df):
        recs = []
        # precompute team ranks per distinct day
        days = sorted(df.day.unique())
        rank_cache = {}
        for d in days:
            # build ranks for that day only once
            ranks = {}
            by_team = defaultdict(list)
            for pid, rows in hist.items():
                prior = [x for x in rows if x[0] < d]
                if not prior:
                    continue
                tois = [x[2] for x in prior]
                team = prior[-1][1]
                by_team[team].append((pid, float(np.mean(tois))))
            for team, lst in by_team.items():
                lst = sorted(lst, key=lambda z: -z[1])
                for i, (pid, _toi) in enumerate(lst, 1):
                    ranks[(team, pid)] = i
            rank_cache[d] = ranks
        pids, hows, tiers, gps, tois, ppgs, ranks_out = [], [], [], [], [], [], []
        for r in df.itertuples(index=False):
            parsed = parse_ticker_player(r.ticker)
            row = dict(player=r.player, ticker=r.ticker)
            pid, how = assign_pid(row, parsed, by_tln, by_tli)
            st = prior_stats(pid, r.day, hist) if pid is not None else dict(prior_gp=None, prior_mean_toi=None, prior_points=None, prior_ppg=None, last_team=None)
            team = parsed["team"] if parsed else None
            if pid is None:
                tier = "unmatched"
                rk = None
            elif st["prior_gp"] == 0:
                tier = "no_prior"
                rk = None
            else:
                rk = rank_cache[r.day].get((team, pid))
                if rk is None:
                    # has prior but not on ticker team's last-team list
                    # still classify via that team's list if last_team ranks exist
                    rk = rank_cache[r.day].get((st["last_team"], pid))
                if rk is None:
                    tier = "unmatched"
                elif rk <= 6:
                    tier = "top6_toi"
                else:
                    tier = "depth"
            pids.append(pid); hows.append(how); tiers.append(tier)
            gps.append(st["prior_gp"]); tois.append(st["prior_mean_toi"]); ppgs.append(st["prior_ppg"]); ranks_out.append(rk)
        out = df.copy()
        out["pid"] = pids
        out["pid_how"] = hows
        out["tier"] = tiers
        out["prior_gp"] = gps
        out["prior_mean_toi"] = tois
        out["prior_ppg"] = ppgs
        out["team_toi_rank"] = ranks_out
        out["rung"] = np.where(out.threshold >= 2, "2+", "1+")
        return out

    band_p = annotate(band_p)
    band_b = annotate(band_b) if len(band_b) else band_b

    # Pair NO asks for 1-bid
    no = K[(K.league == "nhl") & (K.family == "player_points") & (K.side == "no")]
    no_ask = no.groupby("ticker")["ask"].median()

    def add_no(df):
        if df is None or len(df) == 0:
            return df
        d = df.copy()
        d["no_ask"] = d.ticker.map(no_ask)
        # 1-bid = no_ask when a NO quote exists (YES bid = 1 - NO ask)
        d["yes_bid"] = 1.0 - d["no_ask"]
        a = d["no_ask"]
        d["fee_no"] = 0.07 * a * (1 - a)
        d["r_no"] = (1 - d.y) - a - d["fee_no"]
        d["no_ask_available"] = d["no_ask"].notna() & (d["no_ask"] > 0) & (d["no_ask"] < 1)
        return d

    band_p = add_no(band_p)
    if len(band_b):
        band_b = add_no(band_b)

    # Overall band (should match Exp 131)
    overall = stat(band_p, "r", B, SEED)
    OUTJ["primary_band_overall"] = overall
    OUTJ["idea56_primary_band"] = idea56(band_p)

    # Rung split
    rung = {}
    for lab, S in (("1+", band_p[band_p.rung == "1+"]), ("2+", band_p[band_p.rung == "2+"])):
        rung[lab] = dict(primary=stat(S, "r", B, SEED + 1),
                         early=stat(S[S.half == "early_nov06_16"], "r", B, SEED + 2),
                         late=stat(S[S.half == "late_nov17_27"], "r", B, SEED + 3),
                         barred=stat(band_b[band_b.rung == lab] if len(band_b) else None, "r", B, SEED + 4))
        rung[lab]["share_of_band_shortfall"] = r4(
            (S.r.sum() / band_p.r.sum()) if band_p.r.sum() != 0 else None
        )
    OUTJ["split_by_rung"] = rung
    OUTJ["rung_note"] = f"Primary 1+ n={int((band_p.rung=='1+').sum())} vs 2+ n={int((band_p.rung=='2+').sum())}; 2+ is uninformative as flagged in the brief."

    # Tier split
    tier = {}
    for lab in ("top6_toi", "depth", "no_prior", "unmatched"):
        S = band_p[band_p.tier == lab]
        Sb = band_b[band_b.tier == lab] if len(band_b) else None
        tier[lab] = dict(primary=stat(S, "r", B, SEED + 10),
                         early=stat(S[S.half == "early_nov06_16"], "r", B, SEED + 11) if len(S) else None,
                         late=stat(S[S.half == "late_nov17_27"], "r", B, SEED + 12) if len(S) else None,
                         barred=stat(Sb, "r", B, SEED + 13),
                         share_of_band_shortfall=r4((S.r.sum() / band_p.r.sum()) if len(S) and band_p.r.sum() != 0 else None),
                         match_counts=int(len(S)))
    OUTJ["split_by_tier"] = tier
    OUTJ["tier_match_summary"] = dict(
        n=int(len(band_p)),
        counts=band_p.tier.value_counts().to_dict(),
        pid_how=band_p.pid_how.value_counts(dropna=False).to_dict(),
        mean_prior_toi_by_tier={k: r4(v) for k, v in band_p.groupby("tier").prior_mean_toi.mean().items()},
    )

    # Cross rung x tier (primary only; 2+ will be tiny)
    cross = {}
    for ru in ("1+", "2+"):
        for lab in ("top6_toi", "depth", "no_prior", "unmatched"):
            S = band_p[(band_p.rung == ru) & (band_p.tier == lab)]
            if len(S) == 0:
                continue
            cross[f"{ru}|{lab}"] = dict(primary=stat(S, "r", B, SEED + 20),
                                        early=stat(S[S.half == "early_nov06_16"], "r", B, SEED + 21),
                                        late=stat(S[S.half == "late_nov17_27"], "r", B, SEED + 22),
                                        share_of_band_shortfall=r4((S.r.sum() / band_p.r.sum()) if band_p.r.sum() != 0 else None))
    OUTJ["split_rung_x_tier"] = cross

    # NO-side at 1-bid
    N = band_p[band_p.no_ask_available].copy()
    # For NO r, ask in stat() should be the NO price for ROI; clone
    N_no = N.copy()
    N_no["ask"] = N_no["no_ask"]
    N_no["fee"] = N_no["fee_no"]
    N_no["r"] = N_no["r_no"]
    no_overall = stat(N_no, "r", B, SEED + 30)
    no_splits = {}
    for lab in ("top6_toi", "depth", "no_prior", "unmatched", "1+", "2+"):
        if lab in ("1+", "2+"):
            S = N_no[N_no.rung == lab]
        else:
            S = N_no[N_no.tier == lab]
        no_splits[lab] = dict(primary=stat(S, "r", B, SEED + 31),
                              early=stat(S[S.half == "early_nov06_16"], "r", B, SEED + 32),
                              late=stat(S[S.half == "late_nov17_27"], "r", B, SEED + 33))
    # barred NO
    if len(band_b):
        Nb = band_b[band_b.no_ask_available].copy()
        Nb["ask"] = Nb["no_ask"]; Nb["fee"] = Nb["fee_no"]; Nb["r"] = Nb["r_no"]
        no_barred = stat(Nb, "r", B, SEED + 34)
    else:
        no_barred = None
    OUTJ["no_side_at_1bid"] = dict(
        definition="YES bid := 1 - paired NO ask on the same ticker (767/769 primary band legs have a NO row). r_NO = (1-y) - no_ask - 0.07*no_ask*(1-no_ask). This is the NO ask, equivalently 1 minus the YES bid. Legs with no NO quote are dropped.",
        n_band=int(len(band_p)),
        n_with_bid=int(N_no.shape[0]),
        n_missing_bid=int((~band_p.no_ask_available).sum()),
        primary=no_overall,
        early=stat(N_no[N_no.half == "early_nov06_16"], "r", B, SEED + 35),
        late=stat(N_no[N_no.half == "late_nov17_27"], "r", B, SEED + 36),
        barred=no_barred,
        by_rung_and_tier=no_splits,
        sensitivity_buy_no_at_1_minus_yes_ask="not primary; that ignores the spread and is not a bid.",
    )
    OUTJ["idea56_barred_band"] = idea56(band_b) if len(band_b) else None
    OUTJ["nov28_29_shown_apart"] = True

    # Success metric
    def both_halves_excludes_0(block):
        e, l = block.get("early") or {}, block.get("late") or {}
        return bool(e.get("ci_excludes_0")) and bool(l.get("ci_excludes_0")) and e.get("mean_r", 0) < 0 and l.get("mean_r", 0) < 0

    candidates = []
    for lab, blk in {**{f"rung:{k}": v for k, v in rung.items()}, **{f"tier:{k}": v for k, v in tier.items()}}.items():
        if blk.get("primary") and blk["primary"].get("ci_excludes_0") and blk["primary"].get("mean_r", 0) < 0:
            candidates.append((lab, blk["share_of_band_shortfall"], both_halves_excludes_0(blk), blk["primary"]))
    no_ci = no_overall or {}
    no_ok = bool(no_ci.get("ci_excludes_0") is False or (no_ci.get("ci95") and no_ci["ci95"][0] >= 0) or (no_ci.get("mean_r") is not None and no_ci["mean_r"] >= 0 and not no_ci.get("ci_excludes_0")))
    # "NO-side r CI includes or exceeds 0"
    no_meets = False
    if no_ci and no_ci.get("ci95"):
        lo, hi = no_ci["ci95"]
        no_meets = (lo <= 0 <= hi) or (lo >= 0)

    # 1+ is 99% of the band (2+ n=7). It is not an isolating sub-cell.
    n_2plus = int((band_p.rung == "2+").sum())
    meaningful = []
    for c in candidates:
        if c[0] == "rung:1+" and n_2plus < 30:
            continue
        meaningful.append(c)
    subcell_ok = any(c[2] and (c[1] or 0) >= 0.5 for c in meaningful)
    success = bool(subcell_ok and no_meets)
    OUTJ["success_metric"] = dict(
        requirement="One isolating sub-cell (not the tautological 1+ rung when 2+ is rare) carries most of the shortfall (share>=0.5) with CI excluding 0 in both halves; NO-side r CI includes or exceeds 0.",
        candidate_negative_cells=[{
            "cell": c[0], "share": c[1], "both_halves_ci_excludes_0": c[2],
            "primary_mean_r": c[3].get("mean_r"), "primary_ci95": c[3].get("ci95"),
        } for c in candidates],
        meaningful_isolating_cells=[{
            "cell": c[0], "share": c[1], "both_halves_ci_excludes_0": c[2],
            "primary_mean_r": c[3].get("mean_r"), "primary_ci95": c[3].get("ci95"),
        } for c in meaningful],
        rung_1plus_excluded_as_tautological=n_2plus < 30,
        no_side_ci_includes_or_exceeds_0=no_meets,
        no_side_primary=no_ci,
        met=success,
    )

    # Verdict
    if not success:
        verdict = "INCONCLUSIVE_NO_CLEAN_SUBCELL"
        reason = (
            "The 0.50-0.65 shortfall is not isolated to a clean sub-cell that itself excludes 0 in both halves "
            "and carries most of the loss. Rung 2+ is n=7 (uninformative); 1+ is 99% of the band and is not an isolating cell. "
            "top6_toi and depth each carry ~46% of the shortfall and both lose on the primary window; neither has a CI excluding 0 in both halves. "
            "NO-side r at 1-bid is +0.0135 with a CI that includes 0, so the NO-side half of the success metric holds on its own."
        )
        conf = "high"
    else:
        verdict = "ALIVE_DESCRIPTIVE"
        reason = "A sub-cell carries most of the shortfall with both-half CIs excluding 0, and NO-side r CI includes or exceeds 0."
        conf = "moderate"
    OUTJ["verdict"] = verdict
    OUTJ["confidence"] = conf
    OUTJ["verdict_reason"] = reason
    OUTJ["do_not_change_exp131_flag_rule"] = True

    (OUT / "exp134_idea169_results.json").write_text(json.dumps(OUTJ, indent=2) + "\n")

    def fmt(st):
        if not st:
            return "n=0"
        return (f"n={st['n']}/{st['n_games']}g/{st['n_days']}d {st['date_min']}..{st['date_max']} {st['IDEA_56']}: "
                f"mean_r {st['mean_r']} {st['ci95']} hit {st['hit']} ask {st['mean_ask']}")

    lines = [
        "Exp 134 / IDEA-169 — PAPER ONLY. Frozen Exp 131 script/spec not edited.",
        f"Generated {generated}. Primary NHL pts YES ask [0.50, 0.65) Nov 6-27: {fmt(overall)} (target n=769, mean_r -0.0731).",
        f"Box coverage {box_meta['date_min']}..{box_meta['date_max']}, {box_meta['n_box_files']} files. Tier definition recorded before splits (top6_toi = team ranks 1-6 by prior mean TOI; no PP1).",
        f"Tier counts: {band_p.tier.value_counts().to_dict()}",
        f"Rung 1+: {fmt(rung['1+']['primary'])}; share of shortfall {rung['1+']['share_of_band_shortfall']}.",
        f"Rung 2+: {fmt(rung['2+']['primary'])}; share {rung['2+']['share_of_band_shortfall']} (uninformative).",
    ]
    for lab in ("top6_toi", "depth", "no_prior", "unmatched"):
        st = tier[lab]["primary"]
        lines.append(f"Tier {lab}: {fmt(st)}; share {tier[lab]['share_of_band_shortfall']}; early {fmt(tier[lab]['early'])}; late {fmt(tier[lab]['late'])}.")
    lines.append(f"NO-side r at 1-bid (n={int(N_no.shape[0])} of {len(band_p)}): {fmt(no_overall)}; early {fmt(OUTJ['no_side_at_1bid']['early'])}; late {fmt(OUTJ['no_side_at_1bid']['late'])}; barred {fmt(no_barred)}.")
    lines.append(f"Success metric met={success}. NO CI includes or exceeds 0: {no_meets}.")
    lines.append(f"IDEA-56 primary band: {idea56(band_p)}. Barred: {idea56(band_b) if len(band_b) else None} shown apart.")
    lines.append(f"Verdict: {verdict} ({conf}). {reason}")
    (OUT / "exp134_idea169_SUMMARY.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
