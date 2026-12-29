# CLA-575 scripts: cross-sport transfer of "Linked blogs / Substack / papers / datasets"

Research only. No database was opened (no SQLite of any kind), no production file was edited, no order or RFQ was sent, nothing was committed. Every input row is dated 2026-12-26 or earlier; NFL rows stop at 2026-12-23 or 2026-12-25 depending on the source (week-16 holdout trap avoided). `python3` needed approval in this runner on Dec 28, 2026, so every number came from inline `jq`. `cla575_xsport_claims_shadow.py` is an unexecuted port.

`P` = `/workspace/master-betting/research/claude_architect/reports`.

## Inputs (all sibling extracts, read-only)

| File | Used for |
|---|---|
| `P/CLA-294_scripts/b_ranked_bt.jsonl` | 8,493 tracked Kalshi legs Dec 8–26 (NBA, NCAAB, NHL): mid, model `c`, ask `a`, label, ranks, result |
| `P/CLA-057_scripts/dataset_a_dedup.jsonl` | Settled placed Kalshi contracts with ask (NBA, NFL, NHL, NCAAB `cbb`, NCAAF `cfb`; MLB rows have no ask) |
| `P/CLA-564_scripts/g_<sport>.jsonl` | Six-sport game rows `{sp,d,h,a,L,T}` (NHL `L` is null) |
| `P/CLA-564_scripts/props_xs.jsonl` | NHL tight-mid points legs, NFL placed legs, MLB K rungs vs Poisson baseline, with `h5` = hits at the same rung and side in the last 5 games |
| `P/CLA-550_scripts/a3_games_unified.jsonl` | NFL closing spread `S` (positive = home favoured) and home margin `M` |
| `P/CLA-558_scripts/oc_nba.jsonl` | NBA open/close spread and total (book convention, negative = home favoured), home margin |
| `P/CLA-044_scripts/analysis_2027.jsonl` | NCAAB DraftKings close spread, home margin, neutral flag |
| `P/CLA-062_scripts/gx.jsonl` | NCAAF close spread `s`, home margin `hm`, neutral flag `n` |
| `P/CLA-294_scripts/d_market_baseline.jsonl` | Closing-favourite win rate by threshold (MLB, NCAAB, NCAAF, NHL) |

## Outputs

| File | What |
|---|---|
| `t1_ask_bands_by_sport.jsonl` | Hit minus ask (pp) by sport × ask band, date-clustered SE |
| `t2_mid_bands_by_sport.jsonl` | Hit minus mid and Brier(model) − Brier(mid) by sport × mid band; non-AGREE label count |
| `t3_rank_rules_by_sport.json` | Per-sport slips (k = 8; NHL k = 4; one leg per game) ranked by mid, model, edge (model − ask) |
| `d1_team_streak_rows.jsonl` | 17,971 game rows with leak-free team residual streak features (state updated after each date) |
| `t4_team_dueness_by_sport.json` | Slope of residual on last-3 mean residual (date-clustered), cold/hot/mid cells, tail-leg hit rates at ±1.5σ |
| `t5_player_dueness_by_sport.json` | Player streak (h5) cells vs anchor by sport × side |
| `t6_nfl_home_fav.json`, `t6_nba_home_fav.json`, `t6_ncaab_home.json` | Home ATS residual and favourite win rate by spread band |
| `shadow_claim_cards_2026-12-26.jsonl` | 1,238 shadow claim cards (schema `cla575.xsport_claim_card.v1`) for the Dec 26 tracked slate |
| `claims_xsport_ledger.jsonl` | 8 claims × 6 sports verdict cells (schema `cla575.xsport_claim.v1`) |
| `multiple_testing_ledger.jsonl` | 141 looks, 0 promotions |
| `stage_claim_card.jq` | Shadow stage body (paste inline; `jq -f` is refused here) |
| `cla575_xsport_claims_shadow.py` | Unexecuted Python port of the streak builder, rank replay and claim card |

## Programs (one line each in the shell)

Shared helpers used in every pass:

```
def r4: .*10000|round/10000;
def cs(f): length as $n | (map(f)|add/$n) as $m | (group_by(.d)|map(((map(f)|add) - (length*$m)) as $u | $u*$u)|add|sqrt/$n) as $se | {n:$n, m:($m|r4), se:($se|r4)};
```

(`group_by(.date)` for `dataset_a_dedup.jsonl`, `group_by(.day)` for `analysis_2027.jsonl`.)

Rank replay pick (one leg per game, top k by a key):

```
def pick(f; $k): sort_by(0 - f) | reduce .[] as $x ({g:{}, o:[]}; if (.o|length) >= $k or (.g[$x.g] != null) then . else .g[$x.g] = 1 | .o += [$x] end) | .o;
```

Team streak builder: `cat g_nba g_ncaab g_nfl g_ncaaf g_mlb g_nhl | jq -s -c '…'` — per sport, `sort_by(.d) | group_by(.d) | reduce` over days; each game row reads state (team last-10 residual lists, running residual sums for σ with burn-in 100, running league mean of `T` for NHL with burn-in 200 games rounded to the half goal), and state is updated only after the whole date is emitted. Full body is in the report, Appendix A.

Clustered slope:

```
def slope: length as $n | (map(.m3)|add/$n) as $xb | (map(.r)|add/$n) as $yb | (map((.m3 - $xb)*(.m3 - $xb))|add) as $sxx | (map((.m3 - $xb)*(.r - $yb))|add/$sxx) as $b | (group_by(.d)|map((map((.m3 - $xb)*((.r - $yb) - $b*(.m3 - $xb)))|add) as $u | $u*$u)|add|sqrt/$sxx) as $se | {b:($b|r4), se:($se|r4), z:(($b/$se)|r4)};
```

## Golden values

- t2 NCAAB 90–95: n 1,840, hit − mid −0.29 ± 0.54 pp, Brier(model) − Brier(mid) +0.0049 ± 0.0007, 823 non-AGREE labels. NBA and NHL: 0 labels.
- t3 NCAAB: 13 slates, mid 103/104, model 99, edge 80; mid − edge 1.769 per slip, t 6.88.
- t4 NFL slope −0.0363 ± 0.0389; NCAAF +0.4828 ± 0.1234 (n 92); NHL +0.0853 ± 0.0363 (league-mean anchor).
- t5 MLB YES cold: n 185, anchor 0.840, hit 0.730.
- t6 NFL home ATS +0.03 ± 0.19 points (4,399 games).
- Shadow Dec 26: 1,238 cards, 16 EDGE_ONLY_PICK (16 of 16 hit), 2 MODEL_GAP_LABEL.

## Traps met

- `g_nhl.jsonl` has `L: null` on every row; NHL residuals here are against a running league mean, not a market line, so NHL streak cells measure team level, not edge.
- `oc_nba.jsonl` spreads are book convention (home −5 = home favoured): the home ATS residual is `hm + sc`, not `hm − sc` (mean −0.10 vs +2.67).
- `a3_games_unified.jsonl` NFL `S` is nflverse convention (positive = home favoured): residual is `M − S`.
- `dataset_a_dedup.jsonl` codes NCAAB as `cbb`, NCAAF as `cfb`, and MLB rows have `ask: null`.
- MLB `props_xs` anchor is a Poisson baseline, not a market price; its streak cells measure baseline misfit.
