"""Shadow Energy & Psychology feature API, daily candidate-leg scorer, and tracker.

Public API for other modules:
    from research.energy_psych import get_player_energy_psych_adjustment
    adj = get_player_energy_psych_adjustment(
        sport="NBA", player="Jayson Tatum", team="BOS", opponent="DEN",
        game_date="2026-12-31", stat="points", side="yes", base_prob=0.88, ask=0.86,
        context={"is_b2b": 1, "is_altitude_away": 1, "rotation_trust_delta": 2.4}
    )

CLI (daily shadow scorer + tracker + summary + telemetry):
    PYTHONPATH=. python3 -m research.energy_psych.shadow_scorer
"""
from __future__ import annotations

import datetime as dt
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from .features import _norm_name
from .geo_ref import COLLEGE_ALTITUDE_TEAMS, SPORT_VENUES, load_rivalries, travel_metrics

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "research" / "energy_psych"
PT = ZoneInfo("America/Los_Angeles")


def _clip_p(p: float) -> float:
    return min(max(float(p), 1e-4), 1.0 - 1e-4)


def _logit(p: float) -> float:
    pc = _clip_p(p)
    return math.log(pc / (1.0 - pc))


def _sigmoid(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-max(min(z, 20.0), -20.0)))


class EnergyPsychShadowModel:
    """Fast read-only shadow model loaded from pre-holdout validated artifacts."""

    def __init__(self, out_dir: Path = OUT_DIR):
        self.out_dir = Path(out_dir)
        self.params = self._load_json(self.out_dir / "model_params_v1.json", {})
        self.curves = self._load_json(self.out_dir / "player_load_curves.json", {})
        self.validation = self._load_json(self.out_dir / "validation_report.json", {})
        self._rivalries = {
            sp: load_rivalries(sp) for sp in ("NBA", "NHL", "NFL", "NCAAF")
        }

    @staticmethod
    def _load_json(p: Path, default: Any) -> Any:
        try:
            return json.loads(p.read_text())
        except Exception:
            return default

    def _select_weight_block(self, sport: str, stat: Optional[str], base_prob: Optional[float]) -> Dict:
        sp = (sport or "").upper()
        if base_prob is not None and base_prob >= 0.80 and sp in ("NBA", "NHL"):
            km = self.params.get("kalshi_85p_models", {}).get("kalshi_85p_nba_nhl")
            if km:
                return km
        fms = self.params.get("forecast_models", {})
        if stat:
            k_stat = f"{sp}_{stat}"
            if k_stat in fms:
                return fms[k_stat]
        k_all = f"{sp}_all_props"
        if k_all in fms:
            return fms[k_all]
        return self.params.get("box_models", {}).get(sp, {})

    def adjust(
        self,
        sport: str,
        player: str = "",
        team: str = "",
        opponent: str = "",
        game_date: Optional[str] = None,
        stat: Optional[str] = None,
        side: Optional[str] = None,
        line: Optional[float] = None,
        base_prob: Optional[float] = None,
        ask: Optional[float] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Compute shadow energy + psychology probability adjustment for one leg/player-game."""
        sp = (sport or "").upper()
        ctx = dict(context or {})
        p_norm = _norm_name(player)
        tm = (team or "").upper()
        opp = (opponent or "").upper()

        if "is_rivalry" not in ctx and tm and opp:
            ctx["is_rivalry"] = 1 if (min(tm, opp), max(tm, opp)) in self._rivalries.get(sp, set()) else 0
        if "is_altitude_away" not in ctx and tm and opp:
            is_home = int(ctx.get("is_home", 0))
            venue_tm = tm if is_home == 1 else opp
            vmap = SPORT_VENUES.get(sp, {})
            curr_alt = vmap.get(venue_tm, (0, 0, 0, 500))[3]
            home_alt = vmap.get(tm, (0, 0, 0, 500))[3]
            if sp in ("NCAAB", "NCAAF") and venue_tm in COLLEGE_ALTITUDE_TEAMS:
                curr_alt = 5000
            ctx["is_altitude_away"] = 1 if (is_home == 0 and curr_alt >= 4000 and home_alt < 3500) else 0

        player_beta = self.curves.get("player_betas", {}).get(sp, {}).get(p_norm, 0.0)
        if "wf_player_b2b_beta" not in ctx:
            ctx["wf_player_b2b_beta"] = player_beta if int(ctx.get("is_b2b", 0)) == 1 else 0.0

        block = self._select_weight_block(sp, stat, base_prob)
        weights = block.get("feature_weights", {})
        means = block.get("scaler_mean", {})
        scales = block.get("scaler_scale", {})

        energy_keys = {
            "is_b2b", "is_3in4", "acwr_7_28", "travel_miles", "eastward_travel",
            "is_altitude_away", "prev_game_ot", "is_short_week", "is_harsh_weather",
            "is_tournament_stretch", "is_day_after_night", "is_doubleheader",
            "sp_short_rest", "age_veteran_32p", "wf_player_b2b_beta",
        }
        psych_keys = {
            "is_revenge_game", "hot_hand_eb", "shooting_luck_z", "rotation_trust_delta",
            "prev_foul_trouble", "prev_game_blowout", "is_national_tv", "is_primetime",
            "is_rivalry", "is_tanking_proxy", "milestone_prox", "is_bowl_or_neutral",
        }

        delta_energy = 0.0
        delta_psych = 0.0
        active_factors: Dict[str, float] = {}
        features_used = 0

        for feat, w in weights.items():
            if feat not in ctx or ctx[feat] is None:
                continue
            try:
                val = float(ctx[feat])
            except (TypeError, ValueError):
                continue
            if math.isnan(val):
                continue
            mu = float(means.get(feat, 0.0))
            sc = float(scales.get(feat, 1.0)) or 1.0
            contrib = float(w) * ((val - mu) / sc)
            contrib = max(min(contrib, 0.25), -0.25)
            features_used += 1
            if feat in energy_keys:
                delta_energy += contrib
            elif feat in psych_keys:
                delta_psych += contrib
            if abs(contrib) >= 0.01:
                active_factors[feat] = round(contrib, 4)

        raw_delta_logit = max(min(delta_energy + delta_psych, 0.45), -0.45)
        sd = (side or "").lower()
        if sd == "no" and not (base_prob is not None and base_prob >= 0.80 and sp in ("NBA", "NHL")):
            eff_delta_logit = -raw_delta_logit
        else:
            eff_delta_logit = raw_delta_logit

        bp = _clip_p(base_prob) if base_prob is not None else 0.50
        adj_p = _sigmoid(_logit(bp) + eff_delta_logit)
        delta_p = adj_p - bp

        if active_factors:
            top = sorted(active_factors.items(), key=lambda kv: -abs(kv[1]))[:3]
            reason = ", ".join(f"{k}({v:+.3f})" for k, v in top)
        else:
            reason = "no_active_energy_psych_factors"

        return {
            "shadow_only": True,
            "model_version": self.params.get("version", "energy_psych_shadow_v1"),
            "sport": sp,
            "player": player,
            "team": tm,
            "opponent": opp,
            "game_date": game_date,
            "side": sd or None,
            "base_prob": round(bp, 5),
            "adj_prob": round(adj_p, 5),
            "delta_prob": round(delta_p, 5),
            "delta_logit": round(eff_delta_logit, 5),
            "energy_logit": round(delta_energy, 5),
            "psych_logit": round(delta_psych, 5),
            "player_load_beta": round(float(player_beta), 4),
            "features_used": features_used,
            "active_factors": active_factors,
            "reason": reason,
        }


_DEFAULT_MODEL: Optional[EnergyPsychShadowModel] = None


def get_player_energy_psych_adjustment(
    sport: str,
    player: str = "",
    team: str = "",
    opponent: str = "",
    game_date: Optional[str] = None,
    stat: Optional[str] = None,
    side: Optional[str] = None,
    line: Optional[float] = None,
    base_prob: Optional[float] = None,
    ask: Optional[float] = None,
    context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Module-level callable shadow API for other modules in master-betting."""
    global _DEFAULT_MODEL
    if _DEFAULT_MODEL is None:
        _DEFAULT_MODEL = EnergyPsychShadowModel()
    return _DEFAULT_MODEL.adjust(
        sport=sport,
        player=player,
        team=team,
        opponent=opponent,
        game_date=game_date,
        stat=stat,
        side=side,
        line=line,
        base_prob=base_prob,
        ask=ask,
        context=context,
    )


def _build_live_team_context() -> Dict[tuple, Dict[str, Any]]:
    """Build lightweight recent team rest/B2B/travel lookup from local lake parquets (2026-2027)."""
    ctx: Dict[tuple, Dict[str, Any]] = {}
    today = dt.datetime.now(PT).date()
    for sp, tbl in [("NBA", "sport=nba/table=schedule/season=2027/part.parquet"), ("NHL", "sport=nhl/table=schedule/season=2027/part.parquet")]:
        p = ROOT / "data" / "lake" / tbl
        if not p.exists():
            continue
        try:
            df = pd.read_parquet(p)
            dcol = "game_date" if "game_date" in df.columns else "date"
            hcol = "home_abbreviation" if "home_abbreviation" in df.columns else "home_team_abbr"
            acol = "away_abbreviation" if "away_abbreviation" in df.columns else "away_team_abbr"
            df["_d"] = pd.to_datetime(df[dcol]).dt.date
            df = df[(df["_d"] >= today - dt.timedelta(days=14)) & (df["_d"] <= today + dt.timedelta(days=3))].sort_values("_d")
            last_game: Dict[str, tuple] = {}
            recent_dates: Dict[str, List[dt.date]] = {}
            for row in df.itertuples(index=False):
                gd = getattr(row, "_d")
                ht = str(getattr(row, hcol, "")).upper()
                at = str(getattr(row, acol, "")).upper()
                for tm, opp, is_h in ((ht, at, 1), (at, ht, 0)):
                    if not tm:
                        continue
                    prev = last_game.get(tm)
                    rd = (gd - prev[0]).days if prev else 4
                    tmiles, tz_d, ew, alt_f = travel_metrics(sp, prev[1] if prev else ht, ht)
                    rdates = [d for d in recent_dates.get(tm, []) if 0 < (gd - d).days <= 4]
                    ctx[(sp, tm, gd.isoformat())] = {
                        "is_home": is_h,
                        "opponent": opp,
                        "rest_days": rd,
                        "is_b2b": 1 if rd == 1 else 0,
                        "is_3in4": 1 if (len(rdates) >= 2 and rd <= 2) else 0,
                        "travel_miles": tmiles,
                        "eastward_travel": ew,
                    }
                    last_game[tm] = (gd, ht)
                    recent_dates.setdefault(tm, []).append(gd)
        except Exception:
            continue
    return ctx


def _emit_telemetry(event: Dict[str, Any]) -> str:
    """Emit telemetry event to research/telemetry/ if present, else local telemetry_events.jsonl."""
    tel_dir = ROOT / "research" / "telemetry"
    if tel_dir.exists() and tel_dir.is_dir():
        target = tel_dir / "energy_psych_events.jsonl"
    else:
        target = OUT_DIR / "telemetry_events.jsonl"
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a") as f:
        f.write(json.dumps(event) + "\n")
    return str(target.relative_to(ROOT))


def run_daily_shadow_scorer(pool_path: Optional[Path] = None) -> Dict[str, Any]:
    """Score every candidate leg in the live pool, log shadow predictions, update tracker & summary."""
    now_pt = dt.datetime.now(PT)
    today_str = now_pt.strftime("%Y-%m-%d")
    model = EnergyPsychShadowModel()
    pool_file = pool_path or (ROOT / "data" / "prewarm_pool" / "placer_compat_pool.json")
    team_ctx = _build_live_team_context()

    legs_raw = []
    if pool_file.exists():
        raw = json.loads(pool_file.read_text())
        legs_raw = raw if isinstance(raw, list) else (raw.get("legs") or [])

    shadow_out_path = OUT_DIR / f"shadow_legs_{today_str}.jsonl"
    scored_rows = []
    legs_touched = 0
    total_features_computed = 0

    with shadow_out_path.open("w") as f:
        for lg in legs_raw:
            if not isinstance(lg, dict):
                continue
            sp = str(lg.get("sport") or "").upper()
            tm = str(lg.get("team") or "").upper()
            player = str(lg.get("player") or lg.get("title") or "")
            side = str(lg.get("side") or "").lower()
            bp = lg.get("best_p") or lg.get("model_p") or lg.get("market_implied_p")
            ask = lg.get("side_ask")
            gdate = str(lg.get("game_tip_utc") or lg.get("start_utc") or today_str)[:10]

            ctx = dict(team_ctx.get((sp, tm, gdate), {}))
            opp = ctx.pop("opponent", "")
            adj = model.adjust(
                sport=sp,
                player=player,
                team=tm,
                opponent=opp,
                game_date=gdate,
                stat=lg.get("kind"),
                side=side,
                line=lg.get("floor_strike"),
                base_prob=float(bp) if bp is not None else None,
                ask=float(ask) if ask is not None else None,
                context=ctx,
            )
            adj["ticker"] = lg.get("ticker") or lg.get("market_ticker")
            adj["scored_at_pt"] = now_pt.isoformat(timespec="seconds")
            f.write(json.dumps(adj) + "\n")
            scored_rows.append(adj)
            total_features_computed += int(adj["features_used"])
            if abs(adj["delta_prob"]) >= 0.0005:
                legs_touched += 1

    val = model.validation
    wf_box = val.get("walkforward_mainline_player_median", {})
    wf_fc = val.get("walkforward_mainline_forecasts", {})
    nba_box = wf_box.get("NBA", {})
    nfl_fc = wf_fc.get("NFL_all_props", {})

    tracker_row = {
        "date_pt": today_str,
        "logged_at_pt": now_pt.isoformat(timespec="seconds"),
        "mode": "shadow_only",
        "pool_source": str(pool_file.relative_to(ROOT)) if pool_file.exists() else "none",
        "candidate_legs_scored": len(scored_rows),
        "legs_touched": legs_touched,
        "features_computed": total_features_computed,
        "mean_abs_delta_prob": round(float(np.mean([abs(r["delta_prob"]) for r in scored_rows])), 5) if scored_rows else 0.0,
        "shadow_pred_vs_actual": {
            "status": "awaiting_forward_settlement",
            "pre_holdout_validated_nba_mainline_lift": nba_box.get("side_acc_lift"),
            "pre_holdout_validated_nba_mainline_ci": nba_box.get("side_acc_lift_ci"),
            "pre_holdout_validated_nfl_forecast_lift": nfl_fc.get("side_acc_lift"),
            "pre_holdout_validated_nfl_forecast_ci": nfl_fc.get("side_acc_lift_ci"),
        },
        "shadow_legs_file": str(shadow_out_path.relative_to(ROOT)),
    }

    tracker_path = OUT_DIR / "tracker.jsonl"
    with tracker_path.open("a") as f:
        f.write(json.dumps(tracker_row) + "\n")

    tel_path = _emit_telemetry({
        "event_type": "energy_psych_shadow_run",
        "ts_pt": now_pt.isoformat(timespec="seconds"),
        "module": "research.energy_psych.shadow_scorer",
        "payload": tracker_row,
    })

    mt = val.get("multiple_testing_summary", {})
    b2b = val.get("b2b_forensics", {})
    summary_json = {
        "generated_pt": now_pt.isoformat(timespec="seconds"),
        "status": "shadow_active",
        "holdout_untouched": "2026-12-28..2027-02-25",
        "today_shadow": tracker_row,
        "telemetry_path": tel_path,
        "multiple_testing": {
            "total_tests": mt.get("total_tests"),
            "bh_fdr_pass_005": mt.get("bh_fdr_pass_005"),
            "dead_or_null": mt.get("dead_or_null"),
        },
        "top_validated_features": mt.get("top_validated_features", [])[:10],
        "b2b_paradox_finding": {
            "kalshi_85p_b2b_yes_hit": b2b.get("by_side", {}).get("yes", {}).get("b2b", {}).get("hit_rate"),
            "kalshi_85p_nonb2b_yes_hit": b2b.get("by_side", {}).get("yes", {}).get("non_b2b", {}).get("hit_rate"),
            "nba_b2b_min_delta": b2b.get("nba_sports_mechanism", {}).get("nba_b2b_min_vs_l15"),
            "nba_b2b_pts_delta": b2b.get("nba_sports_mechanism", {}).get("nba_b2b_pts_vs_prior_mean"),
        },
        "walkforward_mainline_player_median": {
            sp: {
                "n_oos": v.get("n_oos"),
                "base_acc": v.get("base_side_acc"),
                "ep_acc": v.get("ep_side_acc"),
                "lift": v.get("side_acc_lift"),
                "ci": v.get("side_acc_lift_ci"),
                "delta_logloss": v.get("delta_logloss"),
            }
            for sp, v in wf_box.items() if isinstance(v, dict) and "side_acc_lift" in v
        },
        "walkforward_mainline_forecasts": {
            k: {
                "n_oos": v.get("n_oos"),
                "base_acc": v.get("base_side_acc"),
                "ep_acc": v.get("ep_side_acc"),
                "lift": v.get("side_acc_lift"),
                "ci": v.get("side_acc_lift_ci"),
                "delta_logloss": v.get("delta_logloss"),
            }
            for k, v in wf_fc.items() if isinstance(v, dict) and "side_acc_lift" in v
        },
    }
    (OUT_DIR / "summary.json").write_text(json.dumps(summary_json, indent=2))

    md_lines = [
        "# Player Energy & Psychology Shadow Model — Daily & Board Summary",
        f"Updated: {now_pt.strftime('%Y-%m-%d %I:%M %p PT')} | Mode: Shadow-Only | Holdout untouched (Dec 28 2026 - Feb 25 2027)",
        "",
        "## Key Findings",
        f"- **Walk-forward main-line lift across all 6 sports (pre-holdout)**: NBA +{nba_box.get('side_acc_lift', 0)*100:.2f}% (n={nba_box.get('n_oos', 0):,}), NFL +{wf_box.get('NFL', {}).get('side_acc_lift', 0)*100:.2f}% (n={wf_box.get('NFL', {}).get('n_oos', 0):,}), MLB +{wf_box.get('MLB', {}).get('side_acc_lift', 0)*100:.2f}%, NCAAF +{wf_box.get('NCAAF', {}).get('side_acc_lift', 0)*100:.2f}%, NCAAB +{wf_box.get('NCAAB', {}).get('side_acc_lift', 0)*100:.2f}%, NHL +{wf_box.get('NHL', {}).get('side_acc_lift', 0)*100:.2f}%.",
        f"- **B2B paradox solved (sports cause)**: NBA players who play on B2Bs average +{b2b.get('nba_sports_mechanism', {}).get('nba_b2b_min_vs_l15', 0):.2f} min and +{b2b.get('nba_sports_mechanism', {}).get('nba_b2b_pts_vs_prior_mean', 0):.2f} pts above baseline (survivorship + vacated minutes when stars rest; eFG% flat), making Kalshi 85%+ B2B YES legs hit {b2b.get('by_side', {}).get('yes', {}).get('b2b', {}).get('hit_rate', 0)*100:.1f}% vs {b2b.get('by_side', {}).get('yes', {}).get('non_b2b', {}).get('hit_rate', 0)*100:.1f}% non-B2B.",
        f"- **Multiple testing (BH-FDR alpha=0.05)**: {mt.get('bh_fdr_pass_005', 0)}/{mt.get('total_tests', 0)} feature tests passed; strongest signals are coach rotation trust delta, ACWR workload ratio, altitude, and sport-specific hot-hand vs regression-to-mean; revenge games, milestones, and raw travel miles are dead.",
        "",
        "## Daily Shadow Tracking",
        f"- Candidate legs scored today ({today_str}): **{len(scored_rows)}** | Legs touched: **{legs_touched}** | Features computed: **{total_features_computed}**",
        f"- Tracker: research/energy_psych/tracker.jsonl | Telemetry: {tel_path}",
    ]
    (OUT_DIR / "SUMMARY.md").write_text("\n".join(md_lines) + "\n")
    return tracker_row


if __name__ == "__main__":
    res = run_daily_shadow_scorer()
    print(json.dumps(res, indent=2))
