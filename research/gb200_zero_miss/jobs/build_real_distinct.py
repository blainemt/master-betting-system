#!/usr/bin/env python3
"""GB-200: build distinct real-Kalshi leg table (research extract). Holdout rows (placed >= 2026-12-28) are kept
but flagged; discovery must use is_holdout == 0 only."""
import json, re
import pandas as pd
src = "/workspace/master-betting/research/autopsy/work/legs_enriched.json"
d = pd.DataFrame(json.load(open(src)))
d = d[d.outcome.isin(["hit", "miss"])].copy()
d["hit"] = (d.outcome == "hit").astype(int)
MON={m:i+1 for i,m in enumerate(['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'])}
def norm(pd_, sl):
    pd_ = None if pd_ is None or pd_ != pd_ else str(pd_)
    if pd_ and re.match(r'^\d{4}-\d{2}-\d{2}', pd_):
        return pd_[:10]
    sl = str(sl)
    m = re.match(r'^(\d{2})([A-Z]{3})(\d{2})$', sl)
    if m:
        return f"20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}"
    return None
d["placed_date"] = [norm(a, b) for a, b in zip(d.placed_date, d.slate)]
d = d[d.placed_date.notna()]
d = d[d.price.notna()]
d["is_holdout"] = (d.placed_date >= "2026-12-28").astype(int)
d = d.sort_values("placed")
agg = d.groupby(["market_ticker", "side"]).agg(n_tickets=("ticket", "nunique")).reset_index()
first = d.drop_duplicates(["market_ticker", "side"], keep="first").merge(agg, on=["market_ticker", "side"])
keep = ["ticket", "tag", "market_ticker", "side", "series", "sport", "mtype", "mtype2", "prot", "period", "price", "model_p",
        "cal_p", "player", "game_key", "start", "live", "lead_h", "subject_team", "home_away", "rest_days", "b2b", "opp_b2b",
        "abs_spread", "base_l5_min", "base_l10_min", "base_season_min", "base_n", "base_start_rate_l10", "base_dnp_l5",
        "proj_min_logged", "injury_status", "placed", "placed_date", "hit", "is_holdout", "n_tickets",
        "act_min", "act_starter", "blowout20", "game_margin"]
first = first[[c for c in keep if c in first.columns]]
first.to_parquet("/workspace/master-betting/research/gb200_zero_miss/inputs/real_distinct_legs.parquet", index=False)
print(len(d), len(first))
print(first.groupby(["is_holdout", "sport"]).agg(n=("hit", "size"), hit=("hit", "mean")))
b = first[(first.price >= 0.80) & (first.price < 0.95)]
print(b.groupby(["is_holdout", "sport"]).agg(n=("hit", "size"), hit=("hit", "mean"), price=("price", "mean")))
