#!/usr/bin/env python3
"""Grade frozen clock_emp_v1 on all 6 settled Dec 30 PT NBA games
(401910220..401910225) priced from public Kalshi 1-min candlesticks on the
fixed 5-min wall-clock grid from tip.

Exact same model/grid/scoring as dec23_2026-12-23/candle_grid_grade_dec23.py:
- Imports unchanged evaluate_forward_ladder_multi_v1 and clock_model.
- NO refit, NO model change, NO promotion.
- Combines prior 182 forward games (prior_74 + dec16_13 + dec17_22_42 + dec23_15 + dec25_5 + dec26_8 + dec27_12 + dec28_4 + dec29_9) with new 6 -> 188 games.
- Verifies prior 182 reproduction against dec29_metrics.json (expect 0.0000 deltas).
- Paper only.
"""
import collections
import gzip
import json
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
D29 = HERE.parent / "dec29_2026-12-29"
D28 = HERE.parent / "dec28_2026-12-28"
D27 = HERE.parent / "dec27_2026-12-27"
D26 = HERE.parent / "dec26_2026-12-26"
D25 = HERE.parent / "dec25_2026-12-25"
D23 = HERE.parent / "dec23_2026-12-23"
D22 = HERE.parent / "dec17_22_2026-12-22"
D16 = HERE.parent / "dec16_2026-12-16"
L15 = HERE.parent / "ladder_2026-12-15"
sys.path.insert(0, str(L15))
import evaluate_forward_ladder_multi_v1 as ev  # noqa: E402

cm = ev.cm
H = HERE / "kalshi_hist"
CD = H / "candles"
MK = H / "markets"
SUM = HERE / "espn_summary"
RAW_SUM = HERE.parents[3] / "data" / "raw" / "nba_v2" / "summary"
STEP = 300


def load_mk(mf_gz):
    return json.loads(gzip.open(mf_gz, "rt").read())


def load_sum(eid):
    p = RAW_SUM / f"{eid}.json"
    if p.exists():
        return json.loads(p.read_text())
    return json.loads(gzip.open(SUM / f"{eid}.json.gz", "rt").read())


def fl(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def with_ml(ss, rows):
    nd = [r for r in rows if ev.LO_DEG < r["ask"] < ev.HI_DEG]
    ss["ML_excl_degenerate"] = ev.summarize([r for r in nd if r["market"] == "ML"])
    return ss


def pct(vals, q):
    if not vals:
        return None
    s = sorted(vals)
    i = min(len(s) - 1, max(0, int(round((len(s) - 1) * q))))
    return s[i]


def main():
    manifest = json.loads((HERE / "manifest.json").read_text())["games"]
    gm, G, batches, cover, ml_checks = {}, {}, {}, {}, {}
    ot_games = []

    for eid, info in sorted(manifest.items()):
        s = load_sum(eid)
        comp = s["header"]["competitions"][0]
        assert comp["status"]["type"]["completed"], eid
        teams = {x["homeAway"]: x["team"]["abbreviation"] for x in comp["competitors"]}
        g = ev.Game(eid, s)
        G[eid] = g
        max_period = max((p.get("period", 0) for p in g.plays), default=0)
        if max_period > 4:
            ot_games.append({"event_id": eid, "pt_date": info["pt_date"], "short": f"{teams['away']} @ {teams['home']}", "max_period": max_period})
        start = cm.parse_iso(comp["date"]).timestamp()
        last = g.t[-1]
        gm[eid] = dict(
            event_id=eid,
            short=f"{teams['away']} @ {teams['home']}",
            home_abbr=teams["home"],
            away_abbr=teams["away"],
            start_utc=comp["date"],
            pt_date=info["pt_date"],
            et_date=info["et_date"],
            max_period=max_period,
            final_home_away=g.scores,
            plays=len(g.plays),
            last_play=iso(last),
            price_source="public Kalshi 1-min candles, 5-min grid (batch)",
        )
        cov = collections.Counter()
        grid = [start + k * STEP for k in range(0, 100) if start + k * STEP <= last]
        for mk in ("SPREAD", "TOTAL"):
            ser = f"KXNBA{mk}"
            ke = info["kalshi_events"].get(ser)
            if not ke:
                cov[f"{mk}_no_event"] += 1
                continue
            mf_gz = MK / f"{ke}.json.gz"
            if not mf_gz.exists():
                cov[f"{mk}_no_market_file"] += 1
                continue
            d = load_mk(mf_gz)
            ms = d.get("markets") or d["event"].get("markets")
            cs_by = {}
            for m in ms:
                p = CD / f"{m['ticker']}.json"
                cs_by[m["ticker"]] = (m, json.loads(p.read_text()) if p.exists() else [])
                if not p.exists():
                    cov[f"{mk}_missing_candle_file"] += 1
            for T in grid:
                rungs = []
                for tk, (m, cs) in cs_by.items():
                    prev = [c for c in cs if c["end_period_ts"] <= T]
                    if not prev:
                        cov["rung_no_prior_candle"] += 1
                        continue
                    c = max(prev, key=lambda c: c["end_period_ts"])
                    ya = fl(c.get("yes_ask", {}).get("close_dollars"))
                    yb = fl(c.get("yes_bid", {}).get("close_dollars"))
                    if ya is None or yb is None:
                        cov["candle_missing_quote"] += 1
                        continue
                    fs = float(m["floor_strike"])
                    rungs.append({
                        "ticker": tk,
                        "floor_strike": fs,
                        "line": fs if mk == "TOTAL" else -fs,
                        "yes_ask": ya,
                        "yes_bid": yb,
                        "no_ask": round(1 - yb, 4),
                        "no_bid": round(1 - ya, 4),
                        "last": None,
                        "candle_age_s": T - c["end_period_ts"],
                    })
                if rungs:
                    bid = f"{ke}|{iso(T)}"
                    batches[bid] = dict(batch_id=bid, league="nba", event_id=eid, market=mk, kalshi_event=ke, batch_ts=iso(T), rungs=rungs)
                    cov[f"{mk}_grid_points_with_prices"] += 1
        cov["grid_points"] = len(grid)
        cover[eid] = dict(cov)

    views, skips = ev.build_rows(gm, G, batches, [])
    rows_st = views["A_batch_aligned"]
    for r in rows_st:
        r["pt_date"] = gm[r["event_id"]]["pt_date"]

    ml_rows = []
    ml_skips = collections.Counter()
    ml_mismatches = []
    for eid, info in sorted(manifest.items()):
        ke = info["kalshi_events"].get("KXNBAGAME")
        if not ke:
            ml_skips["no_event"] += 1
            continue
        mf_gz = MK / f"{ke}.json.gz"
        if not mf_gz.exists():
            ml_skips["no_market_file"] += 1
            continue
        d = load_mk(mf_gz)
        ms = d.get("markets") or d["event"].get("markets")
        hk, ak = ev.kcode(gm[eid]["home_abbr"]), ev.kcode(gm[eid]["away_abbr"])
        start = cm.parse_iso(gm[eid]["start_utc"]).timestamp()
        last = G[eid].t[-1]
        grid = [start + k * STEP for k in range(0, 100) if start + k * STEP <= last]
        hs, as_ = G[eid].scores
        chk = {}
        for m in ms:
            team = m["ticker"].rsplit("-", 1)[1]
            sel = "home" if team == hk else "away" if team == ak else None
            if sel is None:
                ml_skips["team_not_in_game"] += 1
                continue
            won = (hs > as_) if sel == "home" else (as_ > hs)
            kr = m.get("result")
            agree = (kr == "yes") == won if kr in ("yes", "no") else None
            chk[team] = dict(sel=sel, kalshi_result=kr, espn_won=won, agree=agree)
            if agree is False:
                ml_mismatches.append({"event_id": eid, "ticker": m["ticker"], "kalshi_result": kr, "espn_won": won})
            p = CD / f"{m['ticker']}.json"
            cs = json.loads(p.read_text()) if p.exists() else []
            for T in grid:
                prev = [c for c in cs if c["end_period_ts"] <= T]
                if not prev:
                    continue
                c = max(prev, key=lambda c: c["end_period_ts"])
                ya = fl(c.get("yes_ask", {}).get("close_dollars"))
                yb = fl(c.get("yes_bid", {}).get("close_dollars"))
                if ya is None or yb is None:
                    ml_skips["candle_missing_quote"] += 1
                    continue
                st = G[eid].state(iso(T))
                if st is None:
                    ml_skips["no_aligned_play"] += 1
                    continue
                mp = cm.predict(ev.TRAIN, st["sec_rem"], st["in_ot"], st["margin"], st["total"], "ML", sel, None)
                y = cm.grade_quote(sel, "ML", None, hs, as_)
                if mp is None or y is None:
                    ml_skips["ungradable_or_unmodeled"] += 1
                    continue
                na = round(1 - yb, 4)
                base = dict(
                    event_id=eid,
                    market="ML",
                    selection=sel,
                    line=None,
                    ticker=m["ticker"],
                    ts=iso(T),
                    age_s=0.0,
                    batch_id=f"{ke}|{iso(T)}",
                    period=st["period"],
                    sec_rem=st["sec_rem"],
                    tbin=cm.time_bin(st["sec_rem"], st["in_ot"]),
                    play_wallclock=st["wallclock"],
                    candle_age_s=T - c["end_period_ts"],
                    pt_date=gm[eid]["pt_date"],
                )
                if 0 < ya <= 1:
                    ml_rows.append(dict(base, side="YES", model=mp, ask=ya, y=y))
                if 0 < na <= 1:
                    ml_rows.append(dict(base, side="NO", model=1 - mp, ask=na, y=1 - y))
        ml_checks[eid] = chk

    ages = [r["candle_age_s"] for b in batches.values() for r in b["rungs"]]
    ml_ages = [r["candle_age_s"] for r in ml_rows]

    # Reconstruct prior 144-game forward sample identically to dec23_metrics.json
    prior_meta = json.loads((L15 / "combined_forward_2026-12-16.json").read_text())
    mast = [json.loads(l) for l in gzip.open(HERE.parent / "2026-12-09/v1_forward_rows.jsonl.gz", "rt")]
    mast = [
        dict(
            event_id=r["event_id"], market=r["market"], selection=r["selection"], line=r["line"],
            ts=r["timestamp"], model=r["model"], ask=r["ask"], y=r["result"],
            tbin=cm.time_bin(r["sec_rem"], r["in_ot"]), side="master", src="master",
        )
        for r in mast
    ]
    stored = [dict(json.loads(l), src="stored_ladder") for l in gzip.open(L15 / "cum_through_2026-12-13/ladder_rows_A_batch_aligned.jsonl.gz", "rt")]
    cand = [dict(json.loads(l), src="candle_grid") for l in gzip.open(L15 / "candle_grid_rows.jsonl.gz", "rt")]
    co = set(prior_meta["games"]["candle_only"])
    prior_74 = mast + stored + [r for r in cand if r["event_id"] in co]

    dec16_st = [dict(json.loads(l), src="candle_grid_dec16") for l in gzip.open(D16 / "dec16_rows_spread_total.jsonl.gz", "rt")]
    dec16_ml = [dict(json.loads(l), src="candle_grid_dec16_ml") for l in gzip.open(D16 / "dec16_rows_ml.jsonl.gz", "rt")]
    dec22_st = [dict(json.loads(l), src="candle_grid_dec17_22") for l in gzip.open(D22 / "dec17_22_rows_spread_total.jsonl.gz", "rt")]
    dec22_ml = [dict(json.loads(l), src="candle_grid_dec17_22_ml") for l in gzip.open(D22 / "dec17_22_rows_ml.jsonl.gz", "rt")]
    dec23_st = [dict(json.loads(l), src="candle_grid_dec23") for l in gzip.open(D23 / "dec23_rows_spread_total.jsonl.gz", "rt")]
    dec23_ml = [dict(json.loads(l), src="candle_grid_dec23_ml") for l in gzip.open(D23 / "dec23_rows_ml.jsonl.gz", "rt")]
    dec25_st = [dict(json.loads(l), src="candle_grid_dec25") for l in gzip.open(D25 / "dec25_rows_spread_total.jsonl.gz", "rt")]
    dec25_ml = [dict(json.loads(l), src="candle_grid_dec25_ml") for l in gzip.open(D25 / "dec25_rows_ml.jsonl.gz", "rt")]
    dec26_st = [dict(json.loads(l), src="candle_grid_dec26") for l in gzip.open(D26 / "dec26_rows_spread_total.jsonl.gz", "rt")]
    dec26_ml = [dict(json.loads(l), src="candle_grid_dec26_ml") for l in gzip.open(D26 / "dec26_rows_ml.jsonl.gz", "rt")]
    dec27_st = [dict(json.loads(l), src="candle_grid_dec27") for l in gzip.open(D27 / "dec27_rows_spread_total.jsonl.gz", "rt")]
    dec27_ml = [dict(json.loads(l), src="candle_grid_dec27_ml") for l in gzip.open(D27 / "dec27_rows_ml.jsonl.gz", "rt")]
    dec28_st = [dict(json.loads(l), src="candle_grid_dec28") for l in gzip.open(D28 / "dec28_rows_spread_total.jsonl.gz", "rt")]
    dec28_ml = [dict(json.loads(l), src="candle_grid_dec28_ml") for l in gzip.open(D28 / "dec28_rows_ml.jsonl.gz", "rt")]
    dec29_st = [dict(json.loads(l), src="candle_grid_dec29") for l in gzip.open(D29 / "dec29_rows_spread_total.jsonl.gz", "rt")]
    dec29_ml = [dict(json.loads(l), src="candle_grid_dec29_ml") for l in gzip.open(D29 / "dec29_rows_ml.jsonl.gz", "rt")]

    prior_182_st = prior_74 + dec16_st + dec22_st + dec23_st + dec25_st + dec26_st + dec27_st + dec28_st + dec29_st
    prior_182_all = prior_74 + dec16_st + dec16_ml + dec22_st + dec22_ml + dec23_st + dec23_ml + dec25_st + dec25_ml + dec26_st + dec26_ml + dec27_st + dec27_ml + dec28_st + dec28_ml + dec29_st + dec29_ml
    prior_182_games = {r["event_id"] for r in prior_182_all}

    new_st = rows_st
    new_all = rows_st + ml_rows
    new_games = {r["event_id"] for r in new_all}
    assert not (prior_182_games & new_games), f"Overlap: {prior_182_games & new_games}"

    comb_st = prior_182_st + new_st
    comb_all = prior_182_all + new_all
    comb_games = {r["event_id"] for r in comb_all}

    res = {}
    res["prior_182_spread_total_plus_prior_ml"] = with_ml(ev.sliceset(prior_182_st), prior_182_st)
    res["prior_182_incl_dec16_28_ml"] = with_ml(ev.sliceset(prior_182_all), prior_182_all)
    res["new_dec30_spread_total"] = with_ml(ev.sliceset(new_st), new_st)
    res["new_dec30_incl_ml"] = with_ml(ev.sliceset(new_all), new_all)
    res["combined_spread_total_plus_prior_ml"] = with_ml(ev.sliceset(comb_st), comb_st)
    res["combined_incl_dec16_30_ml"] = with_ml(ev.sliceset(comb_all), comb_all)
    res["ml_dec30_candle_only"] = with_ml(ev.sliceset(ml_rows), ml_rows)
    ml_all_rows = [r for r in prior_74 if r["market"] == "ML"] + dec16_ml + dec22_ml + dec23_ml + dec25_ml + dec26_ml + dec27_ml + dec28_ml + dec29_ml + ml_rows
    res["ml_combined_all"] = with_ml(ev.sliceset(ml_all_rows), ml_all_rows)
    res["new_dec30_S1_yes_only_spread_total"] = ev.sliceset([r for r in new_st if r["side"] == "YES"])

    # Per-game breakdown for the 12 new games
    per_game = {}
    for eid in sorted(new_games):
        gr = [r for r in new_all if r["event_id"] == eid]
        per_game[eid] = with_ml(ev.sliceset(gr), gr)

    # Reproduction check vs dec26_metrics.json
    d29_m = json.loads((D29 / "dec29_metrics.json").read_text())
    ref_st = d29_m["results"]["combined_spread_total_plus_prior_ml"]["headline_excl_degenerate"]
    rec_st = res["prior_182_spread_total_plus_prior_ml"]["headline_excl_degenerate"]
    ref_all = d29_m["results"]["combined_incl_dec16_29_ml"]["headline_excl_degenerate"]
    rec_all = res["prior_182_incl_dec16_28_ml"]["headline_excl_degenerate"]
    repro = {
        "st_ref_rows": ref_st["rows"], "st_rec_rows": rec_st["rows"],
        "st_ref_games": ref_st["games"], "st_rec_games": rec_st["games"],
        "st_dB_delta": round(rec_st["brier_model_minus_ask"] - ref_st["brier_model_minus_ask"], 8),
        "st_dLL_delta": round(rec_st["logloss_model_minus_ask"] - ref_st["logloss_model_minus_ask"], 8),
        "all_ref_rows": ref_all["rows"], "all_rec_rows": rec_all["rows"],
        "all_ref_games": ref_all["games"], "all_rec_games": rec_all["games"],
        "all_dB_delta": round(rec_all["brier_model_minus_ask"] - ref_all["brier_model_minus_ask"], 8),
        "all_dLL_delta": round(rec_all["logloss_model_minus_ask"] - ref_all["logloss_model_minus_ask"], 8),
    }

    ml_total_checked = sum(len(v) for v in ml_checks.values())
    ml_agree = sum(1 for v in ml_checks.values() for c in v.values() if c["agree"] is True)
    ml_unsettled = sum(1 for v in ml_checks.values() for c in v.values() if c["agree"] is None)

    out = {
        "note": "Dec 30 2026 PT NBA full 6-game slate (401910220..401910225): priced from public Kalshi 1-min candles via verified batch endpoint on the 5-min grid. "
                "Frozen clock_emp_v1, unchanged evaluate_forward_ladder_multi_v1 + clock_model, S2 both sides, headline excl. degenerate asks (<=0.01 or >=0.99). "
                "90% game-clustered bootstrap. Paper only.",
        "grid_step_s": STEP,
        "new_games_n": len(new_games),
        "prior_games_n": len(prior_182_games),
        "combined_games_n": len(comb_games),
        "overlap_prior_and_new": sorted(prior_182_games & new_games),
        "ot_games": ot_games,
        "ml_settlement_summary": {
            "tickers_checked": ml_total_checked,
            "agree": ml_agree,
            "mismatches": ml_mismatches,
            "unsettled": ml_unsettled,
        },
        "candle_age_s_spread_total": {
            "n": len(ages),
            "share_zero": sum(1 for a in ages if a == 0) / max(1, len(ages)),
            "median": statistics.median(ages) if ages else None,
            "p95": pct(ages, 0.95),
            "max": max(ages) if ages else None,
        },
        "candle_age_s_ml": {
            "n": len(ml_ages),
            "share_zero": sum(1 for a in ml_ages if a == 0) / max(1, len(ml_ages)),
            "median": statistics.median(ml_ages) if ml_ages else None,
            "p95": pct(ml_ages, 0.95),
            "max": max(ml_ages) if ml_ages else None,
        },
        "skips": dict(skips),
        "ml_skips": dict(ml_skips),
        "prior_182_reproduction": repro,
        "coverage": cover,
        "ml_settlement_check": ml_checks,
        "games": gm,
        "per_game": per_game,
        "results": res,
    }

    (HERE / "dec30_metrics.json").write_text(json.dumps(out, indent=1, default=str))
    with gzip.open(HERE / "dec30_rows_spread_total.jsonl.gz", "wt") as f:
        for r in rows_st:
            f.write(json.dumps(r) + "\n")
    with gzip.open(HERE / "dec30_rows_ml.jsonl.gz", "wt") as f:
        for r in ml_rows:
            f.write(json.dumps(r) + "\n")

    def fmt(s):
        if not s.get("rows"):
            return "0 rows"
        pr = s["paper_rule"]
        ci = lambda k: f"[{s[k][0]:+.4f},{s[k][1]:+.4f}]" if k in s else "na"
        plc = f"[{pr['pl_ci90'][0]:+.4f},{pr['pl_ci90'][1]:+.4f}]" if "pl_ci90" in pr else "na"
        pl = pr.get("pl_per_1_contract_before_fees")
        return (
            f"n={s['rows']:,} g={s['games']} hit={s['hit_rate_all']:.3f} mp={s['mean_model']:.3f} ask={s['mean_ask']:.3f} "
            f"dB={s['brier_model_minus_ask']:+.4f} {ci('brier_diff_ci90')} dLL={s['logloss_model_minus_ask']:+.4f} {ci('logloss_diff_ci90')} "
            f"| rule picks={pr['picks']:,} PL={pl if pl is None else f'{pl:+.4f}'} {plc}"
        )

    print("prior_182_reproduction:", repro)
    print(f"games: prior={len(prior_182_games)} new={len(new_games)} combined={len(comb_games)} OT={len(ot_games)}")
    print("OT games:", ot_games)
    print("ml_settlement_summary:", out["ml_settlement_summary"])
    print("candle_age_s_spread_total:", out["candle_age_s_spread_total"])
    print("candle_age_s_ml:", out["candle_age_s_ml"])
    print("skips:", dict(skips), "ml_skips:", dict(ml_skips))
    for name in (
        "prior_182_incl_dec16_28_ml",
        "new_dec30_spread_total",
        "new_dec30_incl_ml",
        "combined_spread_total_plus_prior_ml",
        "combined_incl_dec16_30_ml",
        "ml_dec30_candle_only",
        "ml_combined_all",
    ):
        print(f"===== {name} =====")
        for k, s in res[name].items():
            if "excl_degenerate" in k or k == "headline_excl_degenerate":
                print(f"  {k}: {fmt(s)}")


if __name__ == "__main__":
    main()
