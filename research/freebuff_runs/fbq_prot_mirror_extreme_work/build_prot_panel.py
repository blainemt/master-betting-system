#!/usr/bin/env python3
"""Extract true *PROT YES floor legs (85-95c) with outcomes from real_kalshi_combos leg_grades rows.
Read-only. This is outcome context for the joint-correlation check only (never an ROI panel alone).
"""
import json, re, os
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
COMBOS = f"{ROOT}/data/real_kalshi_combos.jsonl"
OUT_DIR = f"{ROOT}/research/freebuff_runs/fbq_prot_mirror_extreme_work"
MAX_DATE = "2026-12-26"

def main():
    grades = {}
    placed = {}
    with open(COMBOS, encoding="utf-8") as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                continue
            isg = str(r.get("row_type")) == "leg_grades"
            for lg in r.get("legs") or []:
                if not isinstance(lg, dict):
                    continue
                ser = str(lg.get("series", ""))
                if not ser.endswith("PROT"):
                    continue
                if isg:
                    mt = str(lg.get("market_ticker") or lg.get("ticker") or "")
                    if mt and mt not in grades:
                        grades[mt] = lg
                else:
                    tk = str(lg.get("ticker") or "")
                    if tk and tk not in placed:
                        placed[tk] = dict(lg, _placed_at=r.get("placed_at"))
    rows = []
    for tk, g in grades.items():
        if str(g.get("side", "")).lower() != "yes":
            continue
        outcome = str(g.get("outcome") or "").lower()
        if outcome not in ("hit", "miss", "void"):
            continue
        p = placed.get(tk, {})
        ask = p.get("ask")
        if ask is None or not isinstance(ask, (int, float)) or not np.isfinite(float(ask)):
            ask = g.get("side_ask")
        if ask is None or not np.isfinite(float(ask)):
            continue
        ask = float(ask)
        m = re.search(r"-26([A-Z]{3})(\d\d)([A-Z0-9]+)-", tk)
        if not m or m.group(1) != "DEC":
            continue
        date = f"2026-12-{m.group(2)}"
        if date > MAX_DATE:
            continue
        gamecode = m.group(3)
        sport = str(g.get("sport") or p.get("sport") or "").upper()
        if sport not in ("NBA", "NFL", "NHL"):
            if tk.startswith("KXNBA") or "NBAP" in tk:
                sport = "NBA"
            elif tk.startswith("KXNFL"):
                sport = "NFL"
            elif tk.startswith("KXNHL"):
                sport = "NHL"
        y = 1.0 if outcome == "hit" else 0.0 if outcome == "miss" else np.nan
        gk = f"{sport}|26DEC{m.group(2)}{gamecode}" if sport else None
        rows.append(dict(
            ticker=tk, series=str(g.get("series")),
            sport=sport, side="yes", outcome=outcome, y=y, hit=y, ask=ask,
            date=date, gamecode=gamecode, game_key=gk,
            placed_ask=p.get("ask"), grade_ask=g.get("side_ask"),
            placed_at=p.get("_placed_at"),
        ))
    df = pd.DataFrame(rows)
    df = df[df["outcome"].isin(["hit", "miss"])].copy()
    df["hit"] = (df["outcome"] == "hit").astype(int)
    out = f"{OUT_DIR}/prot_yes_legs.parquet"
    df.to_parquet(out, index=False)
    print("WROTE", out, df.shape)
    print("sport/date counts:", df.groupby(["sport", "date"]).size().tail(20).to_dict())
    print("ask quantiles:", df.ask.describe().to_dict())
    band = df[df.ask.between(0.85, 0.95)]
    print("PROT YES 85-95 bands n:", len(band), "dates:", band.date.nunique(), sorted(band.date.unique()), "games:", band.game_key.nunique())
    print("NBA Dec21-26 band games:", band[(band.sport == "NBA") & (band.date >= "2026-12-21")].game_key.nunique())

if __name__ == "__main__":
    main()
