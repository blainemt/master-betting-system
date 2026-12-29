"""Sweep 15 / Edge Scout E1 OOS Final Scorer (Dec 8-21, 2026 PT).
Preregistration: research/market_scout/prereg_2026-12-08_sweep15_E1_wide_spread.md (commit 6581d7d3f).
Read-only: research/forward_tracker/log.jsonl + research/forward_tracker/results.jsonl.
Zero API fetches needed (0/9,128 OOS tickers missing from results.jsonl). Paper only.
"""
import datetime as dt
import json
import math
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
OUT = ROOT + "/research/edge_scout/e1/e1_final_2026-12-23_rerun_results.json"  # Edge Scout copy: output redirected
IS = ("2026-12-03", "2026-12-07")
OOS = ("2026-12-08", "2026-12-21")


def fee(p: float) -> float:
    return math.ceil(round((p + 0.07 * p * (1.0 - p)) * 10000, 6)) / 10000 - p


def main() -> None:
    rows = []
    with open(ROOT + "/research/forward_tracker/log.jsonl") as f:
        for line in f:
            r = json.loads(line)
            if r.get("sport") == "nba":
                rows.append(r)

    d = pd.DataFrame(rows)
    d["logged"] = pd.to_datetime(d.logged_at, utc=True)
    d["tip_t"] = pd.to_datetime(d.tip, utc=True)
    d = d[d.logged < d.tip_t].sort_values("logged").groupby("leg").last().reset_index()
    d["tip_date"] = d.tip_t.dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")
    d["mins_to_tip"] = (d.tip_t - d.logged).dt.total_seconds() / 60.0

    res_raw = {}
    with open(ROOT + "/research/forward_tracker/results.jsonl") as f:
        for line in f:
            r = json.loads(line)
            res_raw[r["ticker"]] = r.get("result")

    d["raw_result"] = d.ticker.map(res_raw)

    window_drops = {}
    for name, (a, b) in (("in_sample", IS), ("oos", OOS)):
        sub = d[(d.tip_date >= a) & (d.tip_date <= b)]
        vc = sub["raw_result"].value_counts(dropna=False).to_dict()
        window_drops[name] = {
            "total_pretip_legs": int(len(sub)),
            "unique_games_all": int(sub.event.str.split("-").str[1].nunique()),
            "dates_present": sorted(sub.tip_date.unique().tolist()),
            "result_counts": {("missing" if pd.isna(k) else str(k)): int(v) for k, v in vc.items()},
            "dropped_scalar": int((sub["raw_result"] == "scalar").sum()),
            "dropped_other_or_missing": int((~sub["raw_result"].isin(["yes", "no", "scalar"])).sum()),
        }

    d = d[d["raw_result"].isin(["yes", "no"])].copy()
    d["result"] = d["raw_result"]
    d["y"] = (d.result == d.side).astype(int)
    d["fee_c"] = d.ask.apply(fee)
    d["sp"] = ((d.ask - d.bid) * 100).round().astype(int)
    d["game"] = d.event.str.split("-").str[1]
    d["sp_b"] = pd.cut(d.sp, [0, 1, 2, 3, 9, 100], labels=["1c", "2c", "3c", "4-9c", ">=10c"])
    d["mp_b"] = pd.cut(d.model_p, [0, 0.70, 0.80, 1.0], right=False, labels=["<.70", ".70-.80", ">=.80"])

    def summ(x: pd.DataFrame, B: int = 5000, seed: int = 20261208) -> dict:
        if len(x) == 0:
            return {"n": 0}
        pnl = x.y - x.ask - x.fee_c
        cost = x.ask + x.fee_c
        g = pd.DataFrame({"p": pnl, "c": cost, "game": x.game}).groupby("game").sum()
        out = dict(
            n=int(len(x)),
            games=int(len(g)),
            games_with_miss=int(x[x.y == 0].game.nunique()),
            hit=round(float(x.y.mean()), 4),
            mean_model_p=round(float(x.model_p.mean()), 4),
            mean_cal_p=round(float(x.cal_p.mean()), 4),
            mean_ask=round(float(x.ask.mean()), 4),
            mean_fee=round(float(x.fee_c.mean()), 4),
            hit_minus_model=round(float(x.y.mean() - x.model_p.mean()), 4),
            hit_minus_cal=round(float(x.y.mean() - x.cal_p.mean()), 4),
            hit_minus_ask=round(float(x.y.mean() - x.ask.mean()), 4),
            total_pnl=round(float(pnl.sum()), 4),
            total_cost=round(float(cost.sum()), 4),
            roi=round(float(pnl.sum() / cost.sum()), 4),
            med_mins_to_tip=round(float(x.mins_to_tip.median()), 1),
            dates=[x.tip_date.min(), x.tip_date.max()],
        )
        if len(g) >= 5:
            rng = np.random.default_rng(seed)
            P = g.p.values
            C = g.c.values
            k = len(g)
            idx = rng.integers(0, k, (B, k))
            r = P[idx].sum(1) / C[idx].sum(1)
            out["roi_ci95"] = [
                round(float(np.percentile(r, 2.5)), 4),
                round(float(np.percentile(r, 97.5)), 4),
            ]
        else:
            out["roi_ci95"] = "n/a (<5 games)"
        return out

    def verdict(s: dict) -> str:
        if s.get("n", 0) == 0 or not isinstance(s.get("roi_ci95"), list):
            return "not shown (no/too few data)"
        if s["games"] < 30 or s["games_with_miss"] < 5:
            return "not shown (below size bar)"
        lo, hi = s["roi_ci95"]
        if lo > 0:
            return "+EV shown"
        if hi < 0:
            return "-EV shown"
        return "not shown (CI spans 0)"

    out = dict(
        prereg="research/market_scout/prereg_2026-12-08_sweep15_E1_wide_spread.md",
        prereg_commit="6581d7d3f",
        run_pt=dt.datetime.now().strftime("%Y-%m-%d %H:%M PT"),
        window_drops=window_drops,
    )

    for name, (a, b) in (("in_sample", IS), ("oos", OOS)):
        x = d[(d.tip_date >= a) & (d.tip_date <= b)]
        S = x[(x.sp >= 4) & (x.model_p < 0.80)]
        # Also descriptive breakdown by market type (PTS/REB/AST/3PT/etc.) inside S*
        S_mkt = {}
        if len(S) > 0:
            prefixes = S.ticker.str.split("-").str[0]
            for k, v in S.groupby(prefixes):
                S_mkt[str(k)] = summ(v)
        blk = dict(
            window=[a, b],
            all=summ(x),
            primary_S=summ(S),
            primary_verdict=verdict(summ(S)),
            S_4to9c=summ(S[S.sp <= 9]),
            S_ge10c=summ(S[S.sp >= 10]),
            S_yes=summ(S[S.side == "yes"]),
            S_no=summ(S[S.side == "no"]),
            S_by_series=S_mkt,
            by_spread={str(k): summ(v) for k, v in x.groupby("sp_b", observed=True)},
            by_spread_modelp={
                f"{k[0]}|{k[1]}": summ(v)
                for k, v in x.groupby(["sp_b", "mp_b"], observed=True)
            },
        )
        out[name] = blk

    with open(OUT, "w") as f:
        json.dump(out, f, indent=1, default=str)

    print("=== WINDOW DROPS ===")
    print(json.dumps(window_drops, indent=2))
    for name in ("in_sample", "oos"):
        o = out[name]
        print(f"\n=== {name.upper()} | PRIMARY VERDICT: {o['primary_verdict']} ===")
        print("  S* (sp>=4, mp<.80):", o["primary_S"])
        print("  all:", o["all"])
        for k in ("S_4to9c", "S_ge10c", "S_yes", "S_no"):
            print(f"  {k}:", o[k])
        print("  by_spread:")
        for k, v in o["by_spread"].items():
            print(f"    {k}: n={v['n']} g={v['games']} hit={v['hit']} mp={v['mean_model_p']} cal={v['mean_cal_p']} ask={v['mean_ask']} h-m={v['hit_minus_model']} h-a={v['hit_minus_ask']} roi={v['roi']} ci={v['roi_ci95']}")
        print("  by_spread_modelp:")
        for k, v in o["by_spread_modelp"].items():
            print(f"    {k}: n={v['n']} g={v['games']} hit={v['hit']} mp={v['mean_model_p']} ask={v['mean_ask']} h-m={v['hit_minus_model']} h-a={v['hit_minus_ask']} roi={v['roi']} ci={v['roi_ci95']}")
        if o["S_by_series"]:
            print("  S_by_series:")
            for k, v in o["S_by_series"].items():
                print(f"    {k}: n={v['n']} g={v['games']} hit={v['hit']} mp={v['mean_model_p']} ask={v['mean_ask']} roi={v['roi']} ci={v['roi_ci95']}")


if __name__ == "__main__":
    main()
