"""Build bet tables from PPA engine OOS predictions and grade through frozen_evaluator.py (taker + 0%-fee maker).
Historical folds: consensus sportsbook main lines, bought at consensus vig'd implied price (po/pu).
Dec 1-16 2026: Kalshi real asks (fs_parlay_forward_legs). Rule (pre-registered, not tuned): bet side if p_model - price >= 0.03.
"""
import json, os, subprocess, sys
import numpy as np, pandas as pd
OUT = os.path.dirname(os.path.abspath(__file__)); PD = f"{OUT}/preds"; os.makedirs(PD, exist_ok=True)
FR = "/workspace/master-betting/research/freebuff_runs"
THR = 0.03


def hist_bets(ev, M):
    o = ev[ev[f"p_{M}"] - ev.po >= THR]; u = ev[(1 - ev[f"p_{M}"]) - ev.pu >= THR]
    a = pd.DataFrame(dict(outcome=o.y.astype(int), date=o.date.dt.strftime("%Y-%m-%d"), gid=o.gid, p_market=o.po, p_model=o[f"p_{M}"], fold=o.fold, side="over", stat=o.stat))
    b = pd.DataFrame(dict(outcome=(1 - u.y).astype(int), date=u.date.dt.strftime("%Y-%m-%d"), gid=u.gid, p_market=u.pu, p_model=1 - u[f"p_{M}"], fold=u.fold, side="under", stat=u.stat))
    return pd.concat([a, b]).sort_values("date")


def fwd_bets(fw, M):
    f = fw[fw[f"p_{M}"].notna() & (fw[f"p_{M}"] - fw.ask >= THR)]
    return pd.DataFrame(dict(outcome=f.y.astype(int), date=f.date, gid=f.gid, p_market=f.ask, p_model=f[f"p_{M}"], fold="dec2026", side=f.side, stat=f.stat)).sort_values("date")


def grade(df, var, liq):
    if len(df) < 1:
        return dict(n=0)
    fp = f"{PD}/{var}.csv"; df.to_csv(fp, index=False)
    out = f"{PD}/{var}_{liq}_metrics.json"
    r = subprocess.run([sys.executable, f"{FR}/frozen_evaluator.py", "eval", "--preds", fp, "--study-id", "PPA-ENGINE",
                        "--variant-id", f"{var}_{liq}", "--family", "ppa_player_engine", "--liquidity", liq,
                        "--status", "discard", "--out", out], capture_output=True, text=True)
    if r.returncode != 0:
        return dict(n=len(df), error=r.stderr[-400:])
    return json.load(open(out))


def main():
    ev = pd.read_pickle("/tmp/ppa_ev.pkl"); fw = pd.read_pickle("/tmp/ppa_fw.pkl")
    rows = []
    for M in ["B", "C", "D", "D0", "Dni"]:
        hb = hist_bets(ev, M)
        sets = {f"{M}_2024-25": hb[hb.fold == "2024-25"], f"{M}_2025-26": hb[hb.fold == "2025-26"], f"{M}_fullseason_pooled": hb,
                **({f"{M}_dec2026_kalshi": fwd_bets(fw, M)} if f"p_{M}" in fw.columns else {})}
        for var, df in sets.items():
            for liq in ("taker", "maker"):
                res = grade(df.drop(columns=["fold", "side", "stat"]), var, liq)
                rows.append(dict(variant=var, liquidity=liq, raw=res))
    json.dump(rows, open(f"{OUT}/_grade_raw.json", "w"), indent=1, default=str)
    print("graded", len(rows))


if __name__ == "__main__":
    main()
