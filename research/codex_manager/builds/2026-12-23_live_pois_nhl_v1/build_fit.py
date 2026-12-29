"""Build dataset, fit live_pois_nhl_v1 on 2026-27 NHL regular season (<=2026-12-22 PT), write params.json & FREEZE.json."""
from __future__ import annotations

import datetime as dt
import gzip
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW_DIR = HERE / "nhl_raw"
CUTOFF_END_BEFORE_UTC = "2026-12-23T08:00:00Z"
RULE_ID = "live_pois_nhl_v1"
PERIOD_S = 1200.0
REG_PERIODS = 3
REG_TOTAL_S = 3600.0


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def parse_clock_sec(clock_str: str | None, clock_val: float | None) -> float | None:
    if clock_val is not None:
        return float(clock_val)
    if not clock_str:
        return None
    parts = clock_str.strip().split(":")
    if len(parts) != 2:
        return None
    return float(int(parts[0]) * 60 + float(parts[1]))


def load_games() -> tuple[list[dict], dict]:
    games = []
    skipped = {}
    def skip(reason: str) -> None:
        skipped[reason] = skipped.get(reason, 0) + 1

    files = sorted(RAW_DIR.glob("*.json.gz"))
    for fp in files:
        with gzip.open(fp, "rt", encoding="utf-8") as fh:
            g = json.load(fh)
        meta = g.get("meta") or {}
        comps = g.get("competitors") or []
        home_c = next((c for c in comps if c.get("homeAway") == "home"), None)
        away_c = next((c for c in comps if c.get("homeAway") == "away"), None)
        if not home_c or not away_c:
            skip("missing_competitors")
            continue
        try:
            final_h = int(home_c["score"])
            final_a = int(away_c["score"])
        except Exception:
            skip("bad_final_score")
            continue
        if final_h == final_a:
            skip("final_tie")
            continue
        if g.get("n_plays_raw", 0) < 20:
            skip("too_few_plays")
            continue
        last_wc = g.get("last_wallclock")
        hdr_date = g.get("header_date") or meta.get("date")
        if last_wc and last_wc >= CUTOFF_END_BEFORE_UTC:
            skip("after_cutoff_wallclock")
            continue
        if not last_wc and hdr_date and hdr_date >= CUTOFF_END_BEFORE_UTC:
            skip("after_cutoff_header")
            continue

        # Parse regulation scoring events (periods 1..3 only)
        reg_goals = []
        ot_goals = []
        for p in g.get("plays") or []:
            if not p.get("scoringPlay"):
                continue
            per = p.get("period")
            if per is None:
                continue
            per = int(per)
            csec = parse_clock_sec(p.get("clock"), p.get("clock_sec"))
            if csec is None:
                continue
            ah = int(p["homeScore"]) if p.get("homeScore") is not None else None
            aa = int(p["awayScore"]) if p.get("awayScore") is not None else None
            if ah is None or aa is None:
                continue
            if per <= REG_PERIODS:
                # ESPN hockey clock counts UP in period (e.g. 7:31 elapsed) OR down? Verify empirically!
                reg_goals.append((per, csec, ah, aa))
            else:
                ot_goals.append((per, csec, ah, aa))

        max_p = int(g.get("max_period_raw") or 3)
        # Reconcile regulation end score
        if max_p <= REG_PERIODS:
            # All goals must be in reg; last scoring play (if any) must match final
            reg_h, reg_a = (reg_goals[-1][2], reg_goals[-1][3]) if reg_goals else (0, 0)
            if (reg_h, reg_a) != (final_h, final_a):
                skip("reg_final_mismatch")
                continue
            ended_in = "REG"
        else:
            # OT or SO: regulation must be tied, final must be +1 for winner
            reg_h, reg_a = (reg_goals[-1][2], reg_goals[-1][3]) if reg_goals else (0, 0)
            if reg_h != reg_a:
                skip("ot_reg_not_tied")
                continue
            if max(final_h, final_a) != reg_h + 1 or min(final_h, final_a) != reg_a:
                skip("ot_final_delta_not_1")
                continue
            ended_in = "SO" if max_p >= 5 else "OT"

        # Detect clock direction (ESPN NHL summary uses clock.value counting DOWN remaining in period!)
        games.append({
            "id": meta.get("id") or fp.stem.replace(".json", ""),
            "sb_day": meta.get("sb_day"),
            "start_utc": hdr_date or "",
            "last_wallclock": last_wc or "",
            "home_abbr": home_c.get("abbr"),
            "away_abbr": away_c.get("abbr"),
            "final_h": final_h,
            "final_a": final_a,
            "reg_h": reg_h,
            "reg_a": reg_a,
            "ended_in": ended_in,
            "max_period": max_p,
            "reg_goals": reg_goals,
        })

    games.sort(key=lambda x: (x["start_utc"], x["id"]))
    return games, {"raw_files": len(files), "usable": len(games), "skipped": skipped}


def detect_clock_direction(games: list[dict]) -> str:
    """Detect whether ESPN NHL scoringPlay clock counts UP (elapsed) or DOWN (remaining).
    In any period with >=2 goals, compare clock_sec of the first goal vs last goal.
    """
    up = down = 0
    for g in games:
        by_p: dict[int, list[float]] = {}
        for per, csec, _, _ in g["reg_goals"]:
            by_p.setdefault(per, []).append(csec)
        for vals in by_p.values():
            if len(vals) >= 2:
                if vals[-1] > vals[0]:
                    up += 1
                elif vals[-1] < vals[0]:
                    down += 1
    if up > down:
        return "UP"
    return "DOWN"


def build_reg_snapshots(game: dict, clock_dir: str) -> list[dict]:
    """One snapshot per game-minute of regulation: t_rem in {3600, 3540, ..., 60}."""
    # Convert each regulation goal to elapsed seconds in [0, 3600]
    events = []
    for per, csec, ah, aa in game["reg_goals"]:
        c_clamped = max(0.0, min(PERIOD_S, csec))
        elapsed_in_p = c_clamped if clock_dir == "UP" else (PERIOD_S - c_clamped)
        elapsed_tot = (per - 1) * PERIOD_S + elapsed_in_p
        events.append((elapsed_tot, ah, aa))
    events.sort(key=lambda x: (x[0], x[1] + x[2]))

    reg_h, reg_a = game["reg_h"], game["reg_a"]
    snaps = []
    for t_rem in range(3600, 0, -60):
        t_el = REG_TOTAL_S - t_rem
        sh = sa = 0
        for ev_el, eh, ea in events:
            if ev_el <= t_el:
                sh, sa = eh, ea
            else:
                break
        snaps.append({
            "t_rem": float(t_rem),
            "period": min(3, int(t_el // PERIOD_S) + 1),
            "clock_sec": float(PERIOD_S - (t_el % PERIOD_S)),
            "s_h": sh,
            "s_a": sa,
            "r_h": reg_h - sh,
            "r_a": reg_a - sa,
        })
    return snaps


def fit_params(games: list[dict], clock_dir: str) -> dict:
    sum_t = 0.0
    sum_t2 = 0.0
    sum_rh = 0.0
    sum_ra = 0.0
    sum_t_rh = 0.0
    sum_t_ra = 0.0
    n_snaps = 0
    ot_so_games = 0
    so_games = 0
    home_ot_so_wins = 0

    for g in games:
        if g["ended_in"] in ("OT", "SO"):
            ot_so_games += 1
            if g["ended_in"] == "SO":
                so_games += 1
            if g["final_h"] > g["final_a"]:
                home_ot_so_wins += 1
        for sn in build_reg_snapshots(g, clock_dir):
            t = sn["t_rem"]
            rh = sn["r_h"]
            ra = sn["r_a"]
            sum_t += t
            sum_t2 += t * t
            sum_rh += rh
            sum_ra += ra
            sum_t_rh += t * rh
            sum_t_ra += t * ra
            n_snaps += 1

    # Exact Poisson MLE (primary estimator per PREREG_NOTE.md)
    lam_h = sum_rh / sum_t
    lam_a = sum_ra / sum_t
    lam_pooled = 0.5 * (lam_h + lam_a)
    home_offset = 0.5 * (lam_h - lam_a)

    # Diagnostic OLS through origin
    ols_h = sum_t_rh / sum_t2
    ols_a = sum_t_ra / sum_t2

    p_home_ot_so = (home_ot_so_wins / ot_so_games) if ot_so_games > 0 else 0.5
    p_so_given_ot = (so_games / ot_so_games) if ot_so_games > 0 else 0.0
    ot_so_rate = ot_so_games / len(games)

    return {
        "rule_id": RULE_ID,
        "clock_direction_detected": clock_dir,
        "lambda_home": lam_h,
        "lambda_away": lam_a,
        "lambda_pooled": lam_pooled,
        "home_offset": home_offset,
        "p_home_ot_so": p_home_ot_so,
        "implied_reg_mean_home": lam_h * REG_TOTAL_S,
        "implied_reg_mean_away": lam_a * REG_TOTAL_S,
        "implied_reg_mean_total": (lam_h + lam_a) * REG_TOTAL_S,
        "diagnostics": {
            "n_games": len(games),
            "n_snapshots": n_snaps,
            "ot_so_games": ot_so_games,
            "so_games": so_games,
            "home_ot_so_wins": home_ot_so_wins,
            "ot_so_rate": ot_so_rate,
            "p_so_given_ot": p_so_given_ot,
            "ols_lambda_home": ols_h,
            "ols_lambda_away": ols_a,
            "ols_implied_reg_mean_home": ols_h * REG_TOTAL_S,
            "ols_implied_reg_mean_away": ols_a * REG_TOTAL_S,
        },
    }


def main() -> None:
    games, stats = load_games()
    clock_dir = detect_clock_direction(games)
    params = fit_params(games, clock_dir)
    now_iso = dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")
    params["cutoff_end_before_utc"] = CUTOFF_END_BEFORE_UTC
    params["frozen_at_utc"] = now_iso
    params["date_range"] = [games[0]["sb_day"], games[-1]["sb_day"]] if games else []
    params["filter_stats"] = stats
    params["source"] = "ESPN NHL 2026-27 public scoreboard + summary API (site.api.espn.com)"
    params["kalshi_ot_so_rule"] = "1 goal credited to winner for both OT and SO (CONTRACT_RULES_CHECK.md)"

    (HERE / "params.json").write_text(json.dumps(params, indent=2) + "\n")

    freeze = {
        "rule_id": RULE_ID,
        "frozen_at_utc": now_iso,
        "design_prereg": "research/live_game/PREREG_live_gauss_v1.md",
        "prereg_note": "research/codex_manager/builds/2026-12-23_live_pois_nhl_v1/PREREG_NOTE.md",
        "contract_rules_check": "research/codex_manager/builds/2026-12-23_live_pois_nhl_v1/CONTRACT_RULES_CHECK.md",
        "cutoff_end_before_utc": CUTOFF_END_BEFORE_UTC,
        "covers": ["NHL KXNHLGAME", "NHL KXNHLSPREAD", "NHL KXNHLTOTAL"],
        "artifacts": {
            fn: sha256_file(HERE / fn)
            for fn in ("model.py", "params.json", "build_fit.py", "PREREG_NOTE.md", "CONTRACT_RULES_CHECK.md")
        },
    }
    (HERE / "FREEZE.json").write_text(json.dumps(freeze, indent=2) + "\n")
    print(json.dumps({"stats": stats, "clock_dir": clock_dir, "date_range": params["date_range"],
                      "lambda_home": round(params["lambda_home"], 8),
                      "lambda_away": round(params["lambda_away"], 8),
                      "implied_reg_home": round(params["implied_reg_mean_home"], 4),
                      "implied_reg_away": round(params["implied_reg_mean_away"], 4),
                      "p_home_ot_so": round(params["p_home_ot_so"], 4),
                      "ot_so_games": params["diagnostics"]["ot_so_games"],
                      "so_games": params["diagnostics"]["so_games"],
                      "frozen_at_utc": now_iso}, indent=2))


if __name__ == "__main__":
    main()
