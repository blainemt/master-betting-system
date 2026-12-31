#!/usr/bin/env python3
import pandas as pd, json, os
WORK='/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R1_refill2_work'
OUT='/workspace/master-betting/research/gb200_zero_miss/lane_reports/00_FBQ-GB200-023-R1_refill2.md'
assert not os.path.exists(OUT), 'target exists - refusing overwrite'
s=json.load(open(WORK+'/refill2_summary.json'))
cand=pd.read_csv(WORK+'/refill2_candidates.csv')
led=pd.read_csv(WORK+'/refill2_ledger.csv')

def f4(x):
    return 'NA' if pd.isna(x) else f'{x:.4f}'
def foldstr(r):
    return f"{int(r['disc_fold_same_sign'])}/{int(r['disc_fold_n_valid'])} folds same sign"

rows=[]
for _,r in cand.iterrows():
    rows.append(f"| NCAAB | {r['rule']} | {int(r['disc_n'])} | {f4(r['disc_hit'])} | {f4(r['disc_price'])} | {foldstr(r)} | {int(r['hold_n']) if pd.notna(r['hold_n']) else 'NA'} | {f4(r['hold_hit'])} | {f4(r['hold_price'])} | {r['verdict']} |")
table='\n'.join(rows)

# discovery-only exploratory positives (NOT frozen, holdout NOT scored for these)
kal=led[(led.universe=='kalshi')&(led.n>=100)].sort_values('edge',ascending=False).head(3)
expl='\n'.join([f"- `{r['rule']}` kalshi n={int(r['n'])} hit={r['hit']:.4f} price={r['price']:.4f} edge={100*r['edge']:+.2f}pp p_cons={r['p_cons']:.3f} BH-pass={bool(r['bh_pass_q10'])} fold-stable={bool(r['fold_stable'])} (discovery only; not frozen, holdout not scored)" for _,r in kal.iterrows()])

md = f"""# 00_FBQ-GB200-023-R1_refill2 — G_minutes_rest (NCAAB) refill2 report

**Lane:** GB200-023 / 00_FBQ-GB200-023-R1, refill pass 2 (new variants only; red-team extension of the original 126-rule grid and refill1's 59-rule grid in `00_FBQ-GB200-023-R1.md`, which is preserved untouched — this file is the versioned refill2 report per the no-overwrite guard; the refill1 file is untracked, not git-committed)
**Sport:** NCAAB only (`cbb` / `NCAAB`). No pooling.
**Date:** 2026-12-30 (America/Los_Angeles)
**Band:** per-leg price in [0.80, 0.95). **Holdout:** ET game dates >= 2026-12-28, scored once after freezing (code order in `refill2_variants.py`: discovery -> freeze -> holdout load).
**Variant count: {s['new_rule_count']} new distinct rules x 3 discovery universes = {s['total_variant_universe_evaluations']} variant-universe evaluations.** Collision check vs all {s['prior_unique_rule_names_checked']} prior unique rule names (original grid ledgers + refill1 ledger): 0 collisions (asserted in code).

## Summary (measured)

- New atoms in refill2 (none tested before): exact rest (`fav/dog rest_days == 3`, `>= 6`), `max_rest_days` extremes, `rest_diff_abs >= 2/3`, home/away asymmetry (`b2b_home/away`, `rest_days_home/away >= 5`, `three_in_four_home/away`), `dog four-in-six`, dog-side role (top3, depth, starter-share volatility, continuity), HHI minutes concentration (fav/dog, `>=0.13` / `<=0.115`, fav-vs-dog HHI gaps), top1 share home/away, interior bands (starter share, depth, expected blowout [6,12)/[12,18), expected total, spread/total line bands), and new interactions (home/away b2b asymmetry, fav/dog b2b x opponent rest, role x rest/blowout, price x dog-continuity/rest-asymmetry, neutral/conference x fatigue).
- All features pregame-knowable: prior-game schedule density/rest, prior-game minutes-role shares/concentration (l5), pregame expected-blowout/total proxies from prior margins/totals, ticker line and ask price known at placement. No post-game field (actual margin, blowout20, game_total) appears in any mask.
- Discovery baselines (hit vs mean price): real n=491 hit=0.8635 price=0.8903 edge=-2.67pp; kalshi n=15,393 edge=-1.86pp; fs n=2,806 edge=-1.57pp. Holdout (priced legs, ET 2026-12-28/29): n=813, 79 games, hit=0.8733 price=0.8799 edge=-0.66pp.
- BH q=0.10 within universe (on conservative cluster p): real 0/59, kalshi 35/59, fs 0/59. Bonferroni (p*m<=0.05): real 0/59, kalshi 8/59, fs 0/59. Fold-stable: real 20/59, kalshi 31/59, fs 32/59. Frozen candidates (BH-pass + fold-stable + n>=100/dates>=5/games>=30 + |edge|>=1pp): 25, all from the kalshi universe.
- **No positive edge was frozen or confirmed.** All 25 frozen candidates have negative discovery edge (hit below ask): they are overpricing-direction signals, not buy filters. Of these, 14 replicate direction on holdout (CONFIRMED in the direction-only sense below), 7 flip/fade (NOT CONFIRMED), 4 lack holdout coverage (INCONCLUSIVE). A candidate that is CONFIRMED here still loses vs ask; do not read any row as a +edge rule.
- **CoS-064 guardrails:** (1) no synthetic zero-vig ROI/EDGE claim — fs rows checked real-vig in this run (fair<ask fraction = {s['fs_fair_lt_ask_frac']:.3f} on band rows), fs is supporting only, and every edge quoted is hit minus real ask price; (2) ET `slate_date` used throughout (pre-joined ET dates in the derived caches / holdout `gd`; no raw-UTC `[:10]` slicing); (3) no maker-priced ROI/EDGE claim made, so the maker adverse-selection sim was not triggered.
- Compute: lightweight column-subset reuse of the small derived caches from `gb200_023_ncaab_minutes_rest_work` (no feature rebuild, no DB opened); writes only under `research/freebuff_runs/00_FBQ-GB200-023-R1_refill2_work/` plus this lane report.

## Candidate filters (frozen on discovery, scored once on holdout)

Verdict semantics (same as refill1): CONFIRMED = holdout edge same sign as discovery and |holdout edge| >= 0.5pp; NOT CONFIRMED = sign flip or |holdout edge| < 0.5pp; INCONCLUSIVE = holdout n < 30 or < 2 dates. All discovery rows below are kalshi-universe (the only universe with frozen candidates).

| Sport | Rule | Disc n | Disc hit | Disc price | Fold stability | Hold n | Hold hit | Hold price | Verdict |
|---|---:|---:|---:|---:|---|---:|---:|---|---|
{table}

## Multiple testing

- real: 59 variants, BH-pass 0, Bonferroni-pass 0, fold-stable 20, candidates 0
- kalshi: 59 variants, BH-pass 35, Bonferroni-pass 8, fold-stable 31, candidates 25
- fs: 59 variants, BH-pass 0, Bonferroni-pass 0, fold-stable 32, candidates 0
- Total: **{s['new_rule_count']} new rules; {s['total_variant_universe_evaluations']} variant-universe evaluations; 25 frozen candidates** (14 CONFIRMED-direction / 7 NOT CONFIRMED / 4 INCONCLUSIVE; 0 with positive discovery edge).
- Caveat carried from refill1: BH on `p_cons` flags subsets whose hit is significantly *below* ask as well as above. Whole-sample-like masks (e.g. `fav four_in_six == 0`, n=15,248 of 15,393) pass trivially because the 80-95% NCAAB sample itself is overpriced vs ask (baseline -1.86pp). BH-pass here therefore certifies a negative edge, not an opportunity.
- Holdout rest degeneracy (verified against `cache_games` Dec 28-29 rows): all 79 priced holdout games sit after the Christmas break — `max_rest_days >= 6` for all 813 band legs and `rest_days_home >= 6` wherever known (802 legs), while `dog_rest_days == 3` has zero coverage. The CONFIRMED/INCONCLUSIVE verdicts for `max team rest_days >= 6`, `home rest_days >= 5`, and `dog rest_days == 3` are therefore whole-sample/empty-mask artifacts on this 2-date holdout, not discriminating replications.

## Red-team notes (discovery-only, not frozen — holdout deliberately not scored)

Top positive-edge new atoms in the kalshi discovery universe (n>=100) all fail BH/cluster significance, so none was frozen:
{expl}

Sign-flip warning from the frozen set: `rest_diff_abs >= 2 days` and `>= 3 days` are negative on discovery (-1.70pp / -1.69pp) but positive on holdout (+1.70pp, n=270/24 games; +1.52pp, n=79/8 games) — hence NOT CONFIRMED. With 2 holdout dates and <=24 clustered games these flips are thin-cluster noise until a future refill re-tests them as *positive* hypotheses on fresh discovery data; they must not be tuned on this holdout.

## Artifacts

- `research/freebuff_runs/00_FBQ-GB200-023-R1_refill2_work/refill2_variants.py`
- `research/freebuff_runs/00_FBQ-GB200-023-R1_refill2_work/refill2_ledger.csv`
- `research/freebuff_runs/00_FBQ-GB200-023-R1_refill2_work/frozen_candidates.json`
- `research/freebuff_runs/00_FBQ-GB200-023-R1_refill2_work/refill2_holdout.csv`
- `research/freebuff_runs/00_FBQ-GB200-023-R1_refill2_work/refill2_candidates.csv`
- `research/freebuff_runs/00_FBQ-GB200-023-R1_refill2_work/refill2_summary.json`
- `research/freebuff_runs/00_FBQ-GB200-023-R1_refill2_work/make_report.py`

## Bottom line

Refill2 adds 59 genuinely new pregame minutes/rest/blowout variants (dog-side role, HHI concentration, home/away asymmetry, interior bands, exact-rest atoms) on top of the prior 185. Measured result: **no confirmed positive-edge filter for NCAAB 80-95% legs.** The 25 frozen candidates are all negative-edge (overpricing direction); 14 replicate that negative direction on the Dec 28-29 holdout, 7 do not, 4 are inconclusive. Minutes/role and rest effects remain, at best, relative mispricing signals vs a -1.86pp baseline — none crosses to hit >= price in a fold-stable, BH-passing, holdout-replicated way. The least-weak discovery leads for a *future* (fresh-data) test are the away-team three-in-four atoms above, currently insignificant under clustering.
"""
with open(OUT,'w') as f: f.write(md)
print('wrote', OUT, len(md))
