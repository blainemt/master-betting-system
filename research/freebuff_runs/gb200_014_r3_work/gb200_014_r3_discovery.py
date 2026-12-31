#!/usr/bin/env python3
"""GB200-014 refill pass 3 (r3) - discovery only: new NHL sub-market variants.

Discovery = real_distinct_legs NHL, price band .80-.95, is_holdout==0 (holdout rows
dropped before any variant statistic). One extra variant uses the Kalshi 85-95c
NHL pregame universe (ask .85-.95), a separate source, never pooled.

Novelty: every variant rule is checked against the prior 413-variant ledger,
the R1 8 variants, and the refill2 14 variants; duplicates are dropped.
Outputs: discovery_results.json, frozen_rules.json, multiple_testing_ledger_r3.jsonl.
"""
import json
import sys

sys.path.insert(0, "/workspace/master-betting/research/freebuff_runs/gb200_014_r3_work")
import gb200_014_r3_rules as m

df = m.load_disc()
k = m.load_kalshi()

ho = df[df.is_holdout == 1].copy()
disc = df[df.is_holdout == 0].copy()
cut_ok = bool((ho['placed_date'].astype(str) >= '2026-12-28').all()
               and (disc['placed_date'].astype(str) < '2026-12-28').all())

seen = m.collect_seen_rules()
dropped = []
results = []

for vid, rule, pred in m.VARIANTS:
    if rule in seen:
        dropped.append(rule)
        continue
    if vid.startswith('R'):
        sub = disc[pred(disc)]
        c = m.cell_stats(sub, 'hit', 'price', 'game_key')
        f = m.folds_of(sub, 'placed_date', m.FOLD_CUTS_REAL, 'hit', 'price', 'game_key')
        src = 'real_distinct'
    else:
        sub = k[pred(k)]
        c = m.cell_stats(sub, 'outcome_hit', 'ask', 'game')
        f = m.folds_of(sub, 'date', m.FOLD_CUTS_KALSHI, 'outcome_hit', 'ask', 'game')
        src = 'kalshi_universe'
    results.append({"id": vid, "source": src, "rule": rule,
                    "discovery": c, "folds": f, "in_prior": False})

# multiple testing: new family (this run) + global cumulative (prior p's + this run)
new_p = [r["discovery"]["p"] for r in results]
new_flags, m_new = m.bh_flags(new_p, 0.10)
prior_p = m.collect_prior_p()
all_p = list(prior_p) + [p for p in new_p if p is not None]
all_flags, m_global = m.bh_flags(all_p, 0.10)
for i, r in enumerate(results):
    r["bh_q10_new_family"] = bool(new_flags[i])
    r["bonferroni_new_family"] = bool(r["discovery"]["p"] is not None
                                       and m_new and r["discovery"]["p"] <= 0.05 / m_new)
    gi = len(prior_p) + i
    r["bh_q10_global"] = bool(all_flags[gi]) if gi < len(all_flags) else False
    r["bonferroni_global"] = bool(r["discovery"]["p"] is not None
                                   and r["discovery"]["p"] <= 0.05 / m_global)

out = {
    "lane": "GB200-014 refill pass 3 (r3)",
    "sport": "nhl",
    "universe": "real_distinct_legs NHL price .80-.95 (+ kalshi_universe_nhl)",
    "discovery_n": int(len(disc)),
    "discovery_games": int(disc['game_key'].nunique()),
    "discovery_dates": [str(disc['placed_date'].min()), str(disc['placed_date'].max())],
    "holdout_n": int(len(ho)),
    "holdout_cut_verified": cut_ok,
    "kalshi_universe": {"n": int(len(k)), "games": int(k['game'].nunique()),
                        "dates": [str(k['date'].min()), str(k['date'].max())]},
    "new_family_m": int(m_new),
    "global_m": int(m_global),
    "global_prior_count": int(len(prior_p)),
    "global_smallest_p": min([p for p in all_p if p is not None], default=None),
    "new_family_smallest_p": min([p for p in new_p if p is not None], default=None),
    "dropped_duplicate_rules": dropped,
    "variants": results,
}

with open(m.BASE / "discovery_results.json", "w") as fh:
    json.dump(out, fh, indent=1)

frozen = {"variants": [{"id": r["id"], "source": r["source"], "rule": r["rule"]} for r in results],
          "fold_cuts_real": m.FOLD_CUTS_REAL,
          "fold_cuts_kalshi": m.FOLD_CUTS_KALSHI,
          "verdict_rule": "CONFIRMED requires disc BH(new family) or Bonferroni(new family) + fold stable (>=2 valid folds, same sign) + holdout n>=10 and >=5 games + same edge sign + holdout p<=0.10; NOT CONFIRMED when holdout n>=10 and >=5 games but disc fails multiplicity/fold stability or the sign does not replicate; else INCONCLUSIVE"}
with open(m.BASE / "frozen_rules.json", "w") as fh:
    json.dump(frozen, fh, indent=1)

with open(m.BASE / "multiple_testing_ledger_r3.jsonl", "w") as fh:
    for r in results:
        fh.write(json.dumps({
            "id": r["id"], "source": r["source"], "rule": r["rule"],
            "n": r["discovery"]["n"], "hits": r["discovery"]["hits"],
            "hit": r["discovery"]["hit"], "price": r["discovery"]["price"],
            "edge": r["discovery"]["edge"], "z": r["discovery"]["z"],
            "p": r["discovery"]["p"], "games": r["discovery"]["games"],
            "bh_q10_new_family": r["bh_q10_new_family"],
            "bonferroni_new_family": r["bonferroni_new_family"],
            "bh_q10_global": r["bh_q10_global"],
            "bonferroni_global": r["bonferroni_global"],
        }) + "\n")

# compact stdout summary (small)
print(json.dumps({
    "disc_n": out["discovery_n"], "disc_games": out["discovery_games"],
    "ho_n": out["holdout_n"], "cut_ok": cut_ok,
    "kalshi": out["kalshi_universe"],
    "new_family_m": out["new_family_m"], "global_m": out["global_m"],
    "new_family_smallest_p": out["new_family_smallest_p"],
    "global_smallest_p": out["global_smallest_p"],
    "n_variants": len(results),
    "rows": [{"id": r["id"], "rule": r["rule"], "n": r["discovery"]["n"],
              "hit": r["discovery"]["hit"], "price": r["discovery"]["price"],
              "edge": r["discovery"]["edge"], "p": r["discovery"]["p"],
              "folds_valid": r["folds"]["valid"], "folds_stable": r["folds"]["stable"],
              "bh_new": r["bh_q10_new_family"], "bonf_new": r["bonferroni_new_family"],
              "bh_glob": r["bh_q10_global"], "bonf_glob": r["bonferroni_global"]}
             for r in results],
}, indent=1))
