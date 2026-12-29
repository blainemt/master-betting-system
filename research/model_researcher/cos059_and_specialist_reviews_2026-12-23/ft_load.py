import json
from pathlib import Path
import numpy as np, pandas as pd
FT = Path("/workspace/master-betting/research/forward_tracker")

def load_ft():
    res = {}; rv = rc = 0
    for line in open(FT / "results.jsonl", errors="replace"):
        s = line.strip()
        if not s: continue
        try: r = json.loads(s); rv += 1
        except Exception: rc += 1; continue
        if r.get("result") in ("yes", "no") and r.get("ticker"):
            res[r["ticker"]] = r["result"]
    latest = {}; lv = lc = 0; post_tip = 0
    for line in open(FT / "log.jsonl", errors="replace"):
        s = line.strip()
        if not s: continue
        try: r = json.loads(s); lv += 1
        except Exception: lc += 1; continue
        tk = r.get("ticker")
        if tk not in res: continue
        tip = str(r.get("tip") or ""); la = str(r.get("logged_at") or "")
        dt = tip[:10] if len(tip) >= 10 else la[:10]
        if dt < "2026-12-03" or dt > "2026-12-22": continue
        try:
            if pd.Timestamp(la) >= pd.Timestamp(tip): post_tip += 1; continue
        except Exception: pass
        side = str(r.get("side") or "").lower()
        key = (tk, side)
        prev = latest.get(key)
        if prev is None or la >= prev["logged_at"]:
            latest[key] = dict(logged_at=la, ticker=tk, sport=str(r.get("sport") or "").upper(), side=side.upper(),
                date=dt, tip=tip, game_id=str(r.get("game_id") or ""), player=str(r.get("player") or ""),
                team=str(r.get("team") or ""), market=str(r.get("market") or ""), line=r.get("threshold"),
                ask=r.get("ask"), bid=r.get("bid"), model_p=r.get("model_p"), cal_p=r.get("cal_p"),
                cal_n=r.get("cal_n"), model_generated=r.get("model_generated"),
                y=1.0 if res[tk] == side else 0.0)
    m = pd.DataFrame(list(latest.values()))
    for c in ["ask", "bid", "line", "model_p", "cal_p"]:
        m[c] = pd.to_numeric(m[c], errors="coerce")
    n0 = len(m)
    m = m[m["ask"].between(0.01, 0.995) & m["bid"].between(0.0, 0.995)].reset_index(drop=True)
    m["mid"] = np.clip(0.5 * (m["ask"] + m["bid"]), 0.005, 0.995)
    m["gid"] = m["sport"] + ":" + m["game_id"]
    audit = dict(log_valid=lv, log_corrupt_skipped=lc, results_valid=rv, results_corrupt_skipped=rc,
                 post_tip_rows_dropped=post_tip, dedup_rows=n0, kept_rows=len(m),
                 by_sport=m.groupby("sport").size().to_dict(),
                 by_sport_side=m.groupby(["sport", "side"]).size().to_dict().__repr__())
    return m, audit

if __name__ == "__main__":
    m, a = load_ft(); print(json.dumps(a, indent=1, default=str))
    print(m.groupby(["sport","market","side"]).agg(n=("y","size"), ask=("ask","mean"), hit=("y","mean"), mp=("model_p","mean"), cp=("cal_p","mean")).to_string())
