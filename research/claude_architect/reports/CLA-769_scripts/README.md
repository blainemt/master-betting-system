# CLA-769 scripts (follow-through pass 2 on CLA-735)

Report: `../cla-769_live_and_sharp_market_integration_follow_through_on_report_c.md`. Research only: no database, no network, no order or RFQ, no production edit, no git. Every graded outcome is from a game dated Dec 3–26, 2026; the Dec 27+ holdout stays sealed.

All numbers come from inline, one-line `jq` programs. `cla769_steam_model_gate.py` is a **NOT EXECUTED** Python port.

| File | What |
|---|---|
| `p1_dir_news_placed.json` | Placed legs (`CLA-735_scripts/pl735b.jsonl`, valid book), unique **first** copy per leg (`group_by(.leg) | map(min_by(.ts))`): steam direction (`sc` = round(100 × (submit mid − screen mid 90 min earlier))), halves, legal subset, `*PROT`, news-changed, magnitude buckets |
| `p2_universe_steam_inj.json` | Tracker universe (`CLA-667_scripts/legs667.jsonl`, NBA+NHL props, screen mid ≥ 0.80): honest steam `c_h`, post-screen steam `s_L` judged against the screen mid `mD` and the last pre-tip mid `mP`, injury label transitions |
| `p3_against_decomp.json` | Steam-against legs by family, sport, `r2`, lead, first copy vs re-copy |
| `p4_ticket_cf.json` | Ticket counterfactuals (222 tickets with mid and ask on every leg): remove pregame steam-against copies, `*PROT` < 96c, both |
| `p5_pregame_against.json`, `p5b_wf_offset.json` | Pregame steam-against with date t; walk-forward shrunk offset (prior n0 = 20, strictly earlier dates, scored after Dec 8) |
| `p6_dabble_cells.json` | Dabble band (screen mid ≥ 0.90) by series × band and by half: tests S735-3 |
| `nba_close769.jsonl` | 344 NBA 2026-27 games from `data/raw/nba_v2/summary/4019*.json`: ESPN abbreviations, UTC date, `pickcenter[0].overUnder`, final score |
| `p7_nba_total_join.jsonl`, `p7_h735a_nba.json` | Placed NBA `KXNBATOTAL` legs joined to the ESPN close (53 of 95 unique legs; 53/53 rung parses reproduce the outcome); distance in SD units (σ = 17.41, the residual SD over 344 games) |
| `p8_against_legal_money.json` | Steam-against by legal family on the "first steam-against copy" definition |
| `p9_model_join.jsonl` | Placed pregame unique legs joined to the production `model_p`/`cal_p` at entry from `research/loss_autopsy/legs_all.jsonl` (2,661 of 4,413 legs) |
| `p9_model_gap.json`, `p9c_cell_robust.json`, `p9d_threshold_grid.json` | Steam direction × (model_p − submit mid); halves, sport, family, threshold grid |
| `cla769_steam_model_gate.py` | Shadow gate prototype, schema `cla769.steam_model_gate.v1`. **NOT EXECUTED** |
| `multiple_testing_ledger.jsonl` | 174 cells in 9 families; Bonferroni |z| 3.63; 0 survivors, 0 promotions |

## Key program bodies (as run)

P9 join (abbreviated paths; run with absolute paths):

```
cat research/loss_autopsy/legs_all.jsonl reports/CLA-735_scripts/pl735b.jsonl | jq -c -n 'reduce inputs as $r ({M:{},L:[]}; if ($r|has("combo")) then (if ($r.model_p != null and $r.ticker != null) then .M[$r.ticker + ":" + ($r.side // "yes")] //= {mp:$r.model_p, cp:$r.cal_p} else . end) elif ($r.v and $r.y != null and $r.p != null and $r.r2 != "IN_PLAY") then .L += [$r] else . end) | .M as $M | .L | group_by(.leg) | map(min_by(.ts)) | .[] | . as $x | ($M[$x.leg] // null) as $m | {leg, g, d, sp, fam, g7, p, ask, y, sc, mp:($m.mp // null), cp:($m.cp // null)}' > p9_model_join.jsonl
```

S769-1 headline cell (from P9c): `map(select(.mp != null and .sc != null and .sc <= -2 and (.mp - .p) >= 0.05))`, then game-clustered z = Σ(y − p) / sqrt(Σ_game (Σ(y − p))²) and date t = one-sample t over per-date Σ(y − p).

NBA close join key: local date = (UTC kickoff − 8 h) day, key `26DEC<dd><away><home>` with ESPN→Kalshi abbreviations GS→GSW, NO→NOP, NY→NYK, SA→SAS, UTAH→UTA, WSH→WAS.

Conventions: unique leg = earliest placed copy; valid book = bid ≥ 0.30, width ≤ 8c; h1 = Dec 3–14, h2 = Dec 15–26.
