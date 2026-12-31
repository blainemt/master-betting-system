"""Step 4: Strictly Pregame-Only Shadow Hypothesis Tests (Pre-Holdout < 2026-12-28).

Approved test order:
  1. Minutes redistribution when a teammate is out (pre-tip injury_snapshot + causal prior-game minutes)
  2. Pace and blowout risk (causal pregame expected spread, causal pregame pace/total, OT closeness, altitude)
  3. Fouls / referees / goalies (causal prior-game player foul rate, pre-tip goalie_snapshot, causal LOO ref effect)
  4. Defender matchups (causal prior-game opponent 3P defense & overall defense — zero Dec 30 future-season leakage)

Evaluated on ALL pre-holdout taken legs (research/leg_veto/pre_holdout_ge85.jsonl, n=3,311)
with game-clustered bootstrap p-values, chronological OOS log-loss/Brier delta, and BH-FDR.
Strictly SHADOW ONLY; sealed holdout (Dec 28 - Feb 25) untouched.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import math
import os
import re
import sqlite3
from collections import defaultdict
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
from scipy.optimize import minimize

REPO = Path("/workspace/master-betting")
OUT_DIR = REPO / "research" / "shadow_hypotheses"
OUT_DIR.mkdir(parents=True, exist_ok=True)
HOLDOUT_START = "2026-12-28"

_MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
_DATE_RE = re.compile(r"-(\d\d)([A-Z]{3})(\d\d)([A-Z0-9]+)-")

_ABBR_NORM = {
    "GS": "GSW", "NY": "NYK", "NO": "NOP", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS",
    "PHO": "PHX", "BRK": "BKN", "CHO": "CHA", "JAC": "JAX", "SJ": "SJS", "TB": "TBL",
    "LA": "LAK", "NJ": "NJD",
}
_ALTITUDE_TEAMS = {"DEN", "UTA", "COL"}
_OUT_STATUSES = {"out", "doubtful", "injured reserve", "ir"}


def norm_t(s: str | None) -> str:
    if not s:
        return ""
    u = re.sub(r"[^A-Z0-9]", "", str(s).upper())
    return _ABBR_NORM.get(u, u)


def norm_name(s: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(s or "").lower())


def brier(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.mean((y - p) ** 2))


def log_loss(y: np.ndarray, p: np.ndarray) -> float:
    pc = np.clip(p, 1e-6, 1.0 - 1e-6)
    return float(-np.mean(y * np.log(pc) + (1.0 - y) * np.log(1.0 - pc)))


def logit(p: np.ndarray) -> np.ndarray:
    pc = np.clip(p, 1e-5, 1.0 - 1e-5)
    return np.log(pc / (1.0 - pc))


def sigmoid(z: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(z, -20.0, 20.0)))


def game_cluster_diff_test(
    games: list[str], y: np.ndarray, exposed: np.ndarray, n_boot: int = 2000, seed: int = 123
) -> dict[str, Any]:
    """Game-clustered bootstrap for hit_rate(exposed) - hit_rate(unexposed)."""
    idx1 = np.where(exposed == 1)[0]
    idx0 = np.where(exposed == 0)[0]
    if len(idx1) < 5 or len(idx0) < 5:
        return {"diff": None, "ci": None, "p_value": 1.0, "n1": int(len(idx1)), "n0": int(len(idx0)), "g1": len({games[i] for i in idx1}), "g0": len({games[i] for i in idx0})}
    r1 = float(y[idx1].mean())
    r0 = float(y[idx0].mean())
    diff = r1 - r0
    by_g = defaultdict(list)
    for i, g in enumerate(games):
        by_g[g].append(i)
    gkeys = list(by_g.keys())
    rng = np.random.default_rng(seed)
    diffs = []
    for _ in range(n_boot):
        samp = rng.choice(len(gkeys), size=len(gkeys), replace=True)
        b_idx = np.array([i for gi in samp for i in by_g[gkeys[gi]]], dtype=int)
        be = exposed[b_idx]
        by = y[b_idx]
        m1 = be == 1
        m0 = be == 0
        if m1.sum() == 0 or m0.sum() == 0:
            continue
        diffs.append(float(by[m1].mean() - by[m0].mean()))
    if len(diffs) < 50:
        return {"diff": round(diff, 4), "ci": None, "p_value": 1.0, "n1": int(len(idx1)), "n0": int(len(idx0)), "g1": len({games[i] for i in idx1}), "g0": len({games[i] for i in idx0})}
    arr = np.array(diffs)
    lo, hi = np.percentile(arr, [2.5, 97.5])
    se = float(np.std(arr, ddof=1))
    if se < 1e-9:
        pval = 1.0
    else:
        z = abs(diff) / se
        pval = float(math.erfc(z / math.sqrt(2.0)))
    return {
        "r1": round(r1, 4),
        "r0": round(r0, 4),
        "diff": round(diff, 4),
        "ci": [round(float(lo), 4), round(float(hi), 4)],
        "p_value": round(pval, 6),
        "n1": int(len(idx1)),
        "n0": int(len(idx0)),
        "g1": len({games[i] for i in idx1}),
        "g0": len({games[i] for i in idx0}),
    }


def chronological_oos_delta(dates: list[str], y: np.ndarray, model_p: np.ndarray, feat: np.ndarray) -> dict[str, Any]:
    """Expanding chronological OOS evaluation of adding feat to logit(model_p) recalibration."""
    order = np.argsort(dates)
    dates_s = [dates[i] for i in order]
    y_s = y[order]
    lp_s = logit(model_p[order])
    f_s = feat[order].astype(float)
    uniq_d = sorted(set(dates_s))
    if len(uniq_d) < 4 or len(y_s) < 30:
        return {"oos_n": 0, "ll_delta": None, "brier_delta": None}

    split_idx = max(2, len(uniq_d) // 2)
    eval_dates = uniq_d[split_idx:]
    p_base_list, p_feat_list, y_eval_list = [], [], []
    for d in eval_dates:
        tr = np.array([dd < d for dd in dates_s])
        te = np.array([dd == d for dd in dates_s])
        if tr.sum() < 20 or te.sum() == 0 or y_s[tr].std() == 0:
            continue
        def loss_base(w):
            pr = sigmoid(w[0] + w[1] * lp_s[tr])
            return log_loss(y_s[tr], pr) + 0.05 * (w[0]**2 + (w[1]-1.0)**2)
        wb = minimize(loss_base, [0.0, 1.0], method="BFGS").x

        def loss_feat(w):
            pr = sigmoid(w[0] + w[1] * lp_s[tr] + w[2] * f_s[tr])
            return log_loss(y_s[tr], pr) + 0.05 * (w[0]**2 + (w[1]-1.0)**2) + 0.25 * (w[2]**2)
        wf = minimize(loss_feat, [wb[0], wb[1], 0.0], method="BFGS").x

        p_base_list.extend(sigmoid(wb[0] + wb[1] * lp_s[te]).tolist())
        p_feat_list.extend(sigmoid(wf[0] + wf[1] * lp_s[te] + wf[2] * f_s[te]).tolist())
        y_eval_list.extend(y_s[te].tolist())

    if len(y_eval_list) < 15:
        return {"oos_n": len(y_eval_list), "ll_delta": None, "brier_delta": None}
    ye = np.array(y_eval_list)
    pb = np.array(p_base_list)
    pf = np.array(p_feat_list)
    return {
        "oos_n": len(ye),
        "ll_base": round(log_loss(ye, pb), 5),
        "ll_feat": round(log_loss(ye, pf), 5),
        "ll_delta": round(log_loss(ye, pf) - log_loss(ye, pb), 5),
        "brier_base": round(brier(ye, pb), 5),
        "brier_feat": round(brier(ye, pf), 5),
        "brier_delta": round(brier(ye, pf) - brier(ye, pb), 5),
    }


def bh_fdr(pvals: list[float], alpha: float = 0.05) -> list[tuple[float, bool]]:
    m = len(pvals)
    idx = sorted(range(m), key=lambda i: pvals[i])
    q = [1.0] * m
    prev = 1.0
    for rank in range(m, 0, -1):
        i = idx[rank - 1]
        val = min(prev, pvals[i] * m / rank)
        q[i] = val
        prev = val
    return [(round(q[i], 6), q[i] <= alpha) for i in range(m)]


def load_taken_legs() -> list[dict[str, Any]]:
    rows = []
    for line in (REPO / "research/leg_veto/pre_holdout_ge85.jsonl").read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        tk = r["ticker"]
        m = _DATE_RE.search(tk.upper())
        gdate = r.get("game_date") or r.get("date")
        matchup = ""
        if m:
            mon = _MON.get(m.group(2), 1)
            gdate = f"20{m.group(1)}-{mon:02d}-{int(m.group(3)):02d}"
            matchup = m.group(4)
        if not gdate or gdate >= HOLDOUT_START:
            continue
        sp = str(r.get("sport") or "").upper()
        if sp in ("CBB", "NCAAMB"):
            sp = "NCAAB"
        rows.append({
            "ticker": tk,
            "side": str(r.get("side") or "").lower(),
            "sport": sp,
            "stat": str(r.get("stat") or r.get("market") or "").upper(),
            "date": gdate,
            "matchup": matchup,
            "game_id": f"{gdate}_{sp}_{matchup}",
            "model_p": float(r["model_p"]),
            "ask": float(r["side_ask"]) if r.get("side_ask") is not None else float(r["ask"]) if r.get("ask") is not None else None,
            "hit": int(r["hit"]),
            "player": r.get("player") or "",
        })
    return rows


def build_nba_causal_player_and_team_stats():
    con = duckdb.connect(":memory:")
    p_rows = con.execute(f"""
        SELECT CAST(game_date AS VARCHAR) AS gdate,
               athlete_display_name, team_abbreviation,
               CAST(minutes AS DOUBLE) AS mins,
               CAST(fouls AS DOUBLE) AS pf
        FROM read_parquet('data/lake/sport=nba/table=player_box/season=2027/part.parquet')
        WHERE CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
          AND minutes IS NOT NULL AND CAST(minutes AS DOUBLE) > 0
        ORDER BY gdate
    """).fetchall()

    t_rows = con.execute(f"""
        SELECT CAST(game_date AS VARCHAR) AS gdate,
               team_abbreviation, opponent_team_abbreviation,
               lower(team_home_away) AS ha,
               CAST(team_score AS DOUBLE) AS pts,
               CAST(opponent_team_score AS DOUBLE) AS opp_pts,
               CAST(three_point_field_goals_made AS DOUBLE) AS fg3m
        FROM read_parquet('data/lake/sport=nba/table=team_box/season=2027/part.parquet')
        WHERE CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
          AND team_score IS NOT NULL
        ORDER BY gdate
    """).fetchall()
    con.close()

    p_by_date = defaultdict(list)
    for gdate, pname, team, mins, pf in p_rows:
        p_by_date[gdate[:10]].append((norm_name(pname), norm_t(team), float(mins), float(pf or 0.0)))

    p_hist = defaultdict(list)
    p_causal = {}
    p_team_on_date = {}
    for d in sorted(p_by_date.keys()):
        for pn, tm, mins, pf in p_by_date[d]:
            p_team_on_date[(d, pn)] = tm
            h = p_hist[pn][-10:]
            if len(h) >= 3:
                ms = [x[0] for x in h]
                fs = [x[1] for x in h]
                p_causal[(d, pn)] = {
                    "min_mean": float(np.mean(ms)),
                    "min_std": float(np.std(ms, ddof=1)),
                    "pf_mean": float(np.mean(fs)),
                    "n_prior": len(h),
                }
        for pn, tm, mins, pf in p_by_date[d]:
            p_hist[pn].append((mins, pf))

    by_game_t = {}
    for gdate, tm, opp, ha, pts, opts, fg3m in t_rows:
        by_game_t[(gdate[:10], norm_t(tm), norm_t(opp))] = (ha, float(pts), float(opts), float(fg3m or 0.0))

    t_by_date = defaultdict(list)
    for (d, tm, opp), (ha, pts, opts, fg3m) in by_game_t.items():
        opp_rec = by_game_t.get((d, opp, tm))
        opp_fg3m = opp_rec[3] if opp_rec else 12.5
        t_by_date[d].append((tm, opp, ha, pts, opts, opp_fg3m))

    t_hist = defaultdict(list)
    t_causal = {}
    for d in sorted(t_by_date.keys()):
        for tm, opp, ha, pts, opts, opp_fg3m in t_by_date[d]:
            h = t_hist[tm][-12:]
            if len(h) >= 3:
                t_causal[(d, tm)] = {
                    "off": float(np.mean([x[0] for x in h])),
                    "def": float(np.mean([x[1] for x in h])),
                    "tot": float(np.mean([x[0] + x[1] for x in h])),
                    "opp_3pm": float(np.mean([x[2] for x in h])),
                }
        for tm, opp, ha, pts, opts, opp_fg3m in t_by_date[d]:
            t_hist[tm].append((pts, opts, opp_fg3m))

    return p_causal, p_team_on_date, t_causal


def build_pretip_injury_and_goalie_lookups():
    con = sqlite3.connect("file:data/snapshots.db?mode=ro", uri=True)
    tips = {}
    for lg, st, ha, aa in con.execute(
        "SELECT lower(league), start_utc, home_abbr, away_abbr FROM event_snapshot WHERE substr(start_utc,1,10) < ?",
        (HOLDOUT_START,),
    ):
        d = str(st)[:10]
        for ab in (ha, aa):
            if ab:
                k = (lg, d, norm_t(ab))
                if k not in tips or st < tips[k]:
                    tips[k] = st

    team_name_to_abbr = {
        "hawks": "ATL", "celtics": "BOS", "nets": "BKN", "hornets": "CHA", "bulls": "CHI",
        "cavaliers": "CLE", "mavericks": "DAL", "nuggets": "DEN", "pistons": "DET", "warriors": "GSW",
        "rockets": "HOU", "pacers": "IND", "clippers": "LAC", "lakers": "LAL", "grizzlies": "MEM",
        "heat": "MIA", "bucks": "MIL", "timberwolves": "MIN", "pelicans": "NOP", "knicks": "NYK",
        "thunder": "OKC", "magic": "ORL", "76ers": "PHI", "suns": "PHX", "blazers": "POR",
        "kings": "SAC", "spurs": "SAS", "raptors": "TOR", "jazz": "UTA", "wizards": "WAS",
    }
    inj_out = defaultdict(set)
    inj_dates_covered = set()
    for lg, tm, pl, st, fetched in con.execute(
        "SELECT lower(league), team, player, lower(status), fetched_at FROM injury_snapshot WHERE lower(league)='nba' AND substr(fetched_at,1,10) < ?",
        (HOLDOUT_START,),
    ):
        fdate = str(fetched)[:10]
        inj_dates_covered.add(fdate)
        if st not in _OUT_STATUSES:
            continue
        tlow = str(tm or "").lower()
        abbr = None
        for tok, ab in team_name_to_abbr.items():
            if tok in tlow:
                abbr = ab
                break
        if not abbr:
            continue
        tip = tips.get(("nba", fdate, abbr))
        if tip and str(fetched) < str(tip):
            inj_out[(fdate, abbr)].add(norm_name(pl))

    nhl_goalie = {}
    for ev, tm, gl, st, bkp, fetched in con.execute(
        "SELECT event_id, team, goalie, lower(status), backup, fetched_at FROM goalie_snapshot WHERE substr(fetched_at,1,10) < ? ORDER BY fetched_at DESC",
        (HOLDOUT_START,),
    ):
        fdate = str(fetched)[:10]
        ab = norm_t(tm)
        tip = tips.get(("nhl", fdate, ab))
        if tip and str(fetched) >= str(tip):
            continue
        k = (fdate, ab)
        if k not in nhl_goalie:
            nhl_goalie[k] = (st or "unknown", str(bkp or ""))
    con.close()
    return inj_out, inj_dates_covered, nhl_goalie


def extract_nba_player_and_team(leg: dict[str, Any]):
    parts = leg["ticker"].upper().split("-")
    team_ab = ""
    if len(parts) >= 3:
        seg = parts[2]
        for ab in ("ATL","BOS","BKN","CHA","CHI","CLE","DAL","DEN","DET","GSW","HOU","IND","LAC","LAL","MEM","MIA","MIL","MIN","NOP","NYK","OKC","ORL","PHI","PHX","POR","SAC","SAS","TOR","UTA","WAS","GS","NY","NO","SA","WSH"):
            if seg.startswith(ab):
                team_ab = norm_t(ab)
                break
    return norm_name(leg.get("player")), team_ab


def main():
    legs = load_taken_legs()
    print(f"Loaded {len(legs)} pre-holdout taken legs (< {HOLDOUT_START})")

    p_causal, p_team_on_date, t_causal = build_nba_causal_player_and_team_stats()
    inj_out, inj_dates_covered, nhl_goalie = build_pretip_injury_and_goalie_lookups()
    print(f"Causal NBA player records: {len(p_causal)}, team records: {len(t_causal)}, pre-tip injury dates: {sorted(inj_dates_covered)}")

    for leg in legs:
        d = leg["date"]
        mu = leg["matchup"]
        leg["altitude"] = any(a in mu for a in _ALTITUDE_TEAMS)
        if leg["sport"] == "NBA":
            pn, tm = extract_nba_player_and_team(leg)
            if not pn and tm:
                seg = leg["ticker"].upper().split("-")[2] if len(leg["ticker"].split("-")) >= 3 else ""
                raw_rest = seg
                for ab in ("ATL","BOS","BKN","CHA","CHI","CLE","DAL","DEN","DET","GSW","HOU","IND","LAC","LAL","MEM","MIA","MIL","MIN","NOP","NYK","OKC","ORL","PHI","PHX","POR","SAC","SAS","TOR","UTA","WAS","UTAH","GS","NY","NO","SA","WSH"):
                    if seg.startswith(ab):
                        raw_rest = seg[len(ab):]
                        break
                tail = re.sub(r"\d+$", "", raw_rest).lower()
                if len(tail) >= 3:
                    f_init, surname = tail[0], tail[1:]
                    for (dd, cand_pn), cand_tm in p_team_on_date.items():
                        if dd == d and cand_tm == tm:
                            if (tail in cand_pn) or (len(surname) >= 3 and cand_pn.startswith(f_init) and cand_pn.endswith(surname)):
                                pn = cand_pn
                                break
            leg["pnorm"] = pn
            leg["team"] = tm or p_team_on_date.get((d, pn), "")
            opp = ""
            if leg["team"] and leg["team"] in mu:
                opp = norm_t(mu.replace(leg["team"], "", 1))
            elif len(mu) == 6:
                t1, t2 = norm_t(mu[:3]), norm_t(mu[3:])
                opp = t2 if leg["team"] == t1 else (t1 if leg["team"] == t2 else "")
            leg["opp"] = opp
            leg["p_stats"] = p_causal.get((d, pn))
            leg["t_stats"] = t_causal.get((d, leg["team"]))
            leg["opp_stats"] = t_causal.get((d, opp))
            leg["pretip_teammate_out_n"] = len([x for x in inj_out.get((d, leg["team"]), set()) if x != pn]) if d in inj_dates_covered and leg["team"] else None
        elif leg["sport"] == "NHL":
            g_flags = []
            for ab_len in (3, 2):
                if len(mu) >= ab_len * 2:
                    t1, t2 = norm_t(mu[:ab_len]), norm_t(mu[ab_len:])
                    for t in (t1, t2):
                        if (d, t) in nhl_goalie:
                            g_flags.append(nhl_goalie[(d, t)])
                    if g_flags:
                        break
            leg["nhl_goalie_info"] = g_flags if g_flags else None

    game_refs = {}
    for r in csv.DictReader((REPO / "research/leg_veto/causal_postmortem_legs_2026-12-30.csv").open()):
        if r.get("refs") and r.get("sport") == "NBA":
            gk = f"{r['game_date']}_NBA_{r['game_code']}"
            game_refs[gk] = [x.strip() for x in r["refs"].split(";") if x.strip()]

    nba_by_date = defaultdict(list)
    for leg in legs:
        if leg["sport"] == "NBA" and leg["game_id"] in game_refs:
            nba_by_date[leg["date"]].append(leg)
    ref_hist = defaultdict(lambda: [0, 0])
    for d in sorted(nba_by_date.keys()):
        for leg in nba_by_date[d]:
            refs = game_refs[leg["game_id"]]
            prior_rates = [ref_hist[rf][0] / ref_hist[rf][1] for rf in refs if ref_hist[rf][1] >= 15]
            leg["causal_ref_prior_miss_rate"] = float(np.mean(prior_rates)) if prior_rates else None
        for leg in nba_by_date[d]:
            for rf in game_refs[leg["game_id"]]:
                ref_hist[rf][0] += (1 - leg["hit"])
                ref_hist[rf][1] += 1

    tests = []

    def run_hyp(order_grp: int, hid: str, desc: str, subset_fn, expose_fn):
        sub = [l for l in legs if subset_fn(l)]
        if len(sub) < 15:
            tests.append({"order": order_grp, "id": hid, "desc": desc, "n_sub": len(sub), "status": "insufficient_n", "p_value": 1.0})
            return
        y = np.array([l["hit"] for l in sub], dtype=float)
        mp = np.array([l["model_p"] for l in sub], dtype=float)
        exp = np.array([1 if expose_fn(l) else 0 for l in sub], dtype=int)
        gids = [l["game_id"] for l in sub]
        dates = [l["date"] for l in sub]
        ct = game_cluster_diff_test(gids, y, exp)
        oos = chronological_oos_delta(dates, y, mp, exp)
        tests.append({
            "order": order_grp,
            "id": hid,
            "desc": desc,
            "n_sub": len(sub),
            "games_sub": len(set(gids)),
            **ct,
            "oos": oos,
        })

    # === ORDER 1: Minutes redistribution when a teammate is out ===
    run_hyp(
        1, "H1a_pretip_teammate_out_no",
        "Order 1 (Minutes): NBA NO prop with >=1 confirmed pre-tip Out/Doubtful teammate (snapshots.db Dec 23-27, excludes coach DNP)",
        lambda l: l["sport"] == "NBA" and l["side"] == "no" and l.get("pretip_teammate_out_n") is not None,
        lambda l: l["pretip_teammate_out_n"] >= 1,
    )
    run_hyp(
        1, "H1b_causal_min_volatility_no",
        "Order 1 (Minutes): NBA NO prop with high causal prior-10g minutes volatility (std >= 5.5 min)",
        lambda l: l["sport"] == "NBA" and l["side"] == "no" and l.get("p_stats") is not None,
        lambda l: l["p_stats"]["min_std"] >= 5.5,
    )
    run_hyp(
        1, "H1c_causal_low_min_role_yes",
        "Order 1 (Minutes): NBA YES prop with low causal prior-10g mean minutes (< 24.0 min)",
        lambda l: l["sport"] == "NBA" and l["side"] == "yes" and l.get("p_stats") is not None,
        lambda l: l["p_stats"]["min_mean"] < 24.0,
    )

    # === ORDER 2: Pace and blowout risk ===
    run_hyp(
        2, "H2a_causal_blowout_spread_yes",
        "Order 2 (Pace/Blowout): NBA YES prop when causal pregame expected |spread| >= 8.5 pts",
        lambda l: l["sport"] == "NBA" and l["side"] == "yes" and l.get("t_stats") is not None and l.get("opp_stats") is not None,
        lambda l: abs((l["t_stats"]["off"] - l["t_stats"]["def"]) - (l["opp_stats"]["off"] - l["opp_stats"]["def"])) >= 8.5,
    )
    run_hyp(
        2, "H2b_causal_slow_pace_yes",
        "Order 2 (Pace/Blowout): NBA YES prop when causal pregame expected game total < 222 pts",
        lambda l: l["sport"] == "NBA" and l["side"] == "yes" and l.get("t_stats") is not None and l.get("opp_stats") is not None,
        lambda l: 0.5 * (l["t_stats"]["tot"] + l["opp_stats"]["tot"]) < 222.0,
    )
    run_hyp(
        2, "H2c_causal_close_spread_ot_no",
        "Order 2 (Pace/Blowout): NBA NO prop when causal pregame expected |spread| <= 3.0 pts (OT risk)",
        lambda l: l["sport"] == "NBA" and l["side"] == "no" and l.get("t_stats") is not None and l.get("opp_stats") is not None,
        lambda l: abs((l["t_stats"]["off"] - l["t_stats"]["def"]) - (l["opp_stats"]["off"] - l["opp_stats"]["def"])) <= 3.0,
    )
    run_hyp(
        2, "H2d_altitude_venue_all",
        "Order 2 (Pace/Blowout): Altitude venue (DEN/UTA/COL) across ALL pre-holdout taken legs",
        lambda l: True,
        lambda l: bool(l["altitude"]),
    )

    # === ORDER 3: Fouls / referees / goalies ===
    run_hyp(
        3, "H3a_causal_high_foul_rate_yes",
        "Order 3 (Fouls/Refs/Goalies): NBA YES prop when player causal prior-10g fouls/game >= 2.8",
        lambda l: l["sport"] == "NBA" and l["side"] == "yes" and l.get("p_stats") is not None,
        lambda l: l["p_stats"]["pf_mean"] >= 2.8,
    )
    run_hyp(
        3, "H3b_causal_ref_prior_miss_all_nba",
        "Order 3 (Fouls/Refs/Goalies): ALL NBA taken legs with causal prior-game ref crew miss rate >= 12%",
        lambda l: l["sport"] == "NBA" and l.get("causal_ref_prior_miss_rate") is not None,
        lambda l: l["causal_ref_prior_miss_rate"] >= 0.12,
    )
    run_hyp(
        3, "H3c_pretip_nhl_goalie_unconfirmed_or_backup",
        "Order 3 (Fouls/Refs/Goalies): NHL taken legs with pre-tip goalie_snapshot unconfirmed/backup (Dec 26-27)",
        lambda l: l["sport"] == "NHL" and l.get("nhl_goalie_info") is not None,
        lambda l: any(st != "confirmed" or bkp not in ("", "None", "0", "False") for st, bkp in l["nhl_goalie_info"]),
    )

    # === ORDER 4: Defender matchups ===
    run_hyp(
        4, "H4a_causal_opp_3pt_defense_yes",
        "Order 4 (Matchups): NBA 3PM YES prop vs top-quartile causal pregame opponent 3P defense (opp_3pm <= 12.2)",
        lambda l: l["sport"] == "NBA" and l["side"] == "yes" and "3PT" in l["ticker"] and l.get("opp_stats") is not None,
        lambda l: l["opp_stats"]["opp_3pm"] <= 12.2,
    )
    run_hyp(
        4, "H4b_causal_opp_overall_defense_yes",
        "Order 4 (Matchups): NBA YES prop vs top-quartile causal pregame opponent overall defense (opp_def <= 111.0 pts)",
        lambda l: l["sport"] == "NBA" and l["side"] == "yes" and l.get("opp_stats") is not None,
        lambda l: l["opp_stats"]["def"] <= 111.0,
    )

    pvals = [t.get("p_value", 1.0) for t in tests]
    bh = bh_fdr(pvals, alpha=0.05)
    for t, (q, passed) in zip(tests, bh):
        t["bh_q_value"] = q
        t["bh_fdr_pass"] = passed

    (OUT_DIR / "pregame_hypothesis_results.json").write_text(json.dumps({"generated_pt": "2026-12-30", "n_tests": len(tests), "tests": tests}, indent=2) + "\n")

    print("\n=== STEP 4 PREGAME-ONLY HYPOTHESIS TEST RESULTS (BH-FDR alpha=0.05) ===")
    for t in tests:
        oos = t.get("oos") or {}
        print(f"[O{t['order']}] {t['id']:42s} | n={t.get('n1',0)}/{t.get('n_sub',0)} | r1={t.get('r1')} vs r0={t.get('r0')} diff={t.get('diff')} CI={t.get('ci')} | p={t.get('p_value')} q={t.get('bh_q_value')} BH={t.get('bh_fdr_pass')} | OOS_LL_d={oos.get('ll_delta')} OOS_Br_d={oos.get('brier_delta')}")


if __name__ == "__main__":
    main()
