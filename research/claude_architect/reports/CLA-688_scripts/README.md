# CLA-688 scripts — walk-forward follow-through on CLA-654 (pass 2)

All numbers come from inline single-line `jq` programs (`python3` is refused in the parallel runner).
Inputs are read only: `../CLA-645_scripts/e645.jsonl`, `../CLA-654_scripts/j654_nba_news.jsonl`, `../CLA-114_scripts/ev.jsonl`.
No SQLite, no Dec 27+ outcomes, core six sports only.

## Panel build (`p688.jsonl`, 32,356 rows)

`cat e645.jsonl j654_nba_news.jsonl | jq -n -c 'reduce inputs as $r ({}; if ($r|has("nb")) then .[$r.l].nw = {...} else .[$r.l].e = $r end) | ...'`

Fields: `l s mk side g d tip t0 t1 lead1(h) a0 b0 a1 b1 m0 m1 w0 w1 c1 mp0 mp1 mg1 y st(cents, m1-m0) dis0(mp0-m0) news stale`.
`news` ∈ none/before_first/between/after_last (NBA only; null elsewhere). `stale` = model snapshot older than the latest pre-quote teammate-Out stamp.
Check: news after_last 539, between 1,426, before_first 2,942, stale 621 — identical to CLA-654.
Clock: e645 t0/t1/tip and j654 stamps share the PT-as-UTC base (CLA-654 §2); no ESPN raw stamp is compared here.

## Outputs

| File | Program summary |
|---|---|
| `w1_policy_floor_replay.json` | Per floor {0.85,0.90,0.96} × class: screen_ask (a0≥F, a0<0.98, w0≤0.08; p=a0), place_ask (a1≥F, a1<0.98, w1≤0.08; p=a1), gate654 (w1≤0.05, m1∈[F,0.98], a1<0.98; p=m1). Stats: n, games, hit, claim, gap pp, leg z, game-clustered z_c, Brier, H1/H2 gap (split Dec 15). Cells with n<20 report n only. |
| `w1b_screen_pass_vs_drop.json` | Screen-admitted legs split by gate654 at the last quote; gaps vs screen ask and vs last mid; drop reasons. |
| `w2_flags_on_gate_pass.json` | gate654-passed legs at floor 0.85; flags G3_after_last, G3_between, G4_stale, S654-1 (dis0≤−0.05 and st≥2), steam_dn4/up4, dis_above5/below5, lead_gt6h, first_wide; gap vs m1, z_c, halves. |
| `w3_dissent_blocks.json` | Y688-1 (NBA YES, dis0≥0.05, gate-pass m1≥0.85) and S654-1 by blocks B1 Dec 3–8, B2 9–14, B3 15–20, B4 21–26; by market and sport; mirrors. |
| `w3b_y688_sensitivity.json` | Y688-1 by mid band, dissent size, steam direction; NHL NO mirror. |
| `w4_wf_yes_dissent_blend.json` | Expanding-window walk-forward (≥5 prior dates) on NBA YES tight m1∈[0.85,0.98]: A1 p=m1+β·max(0,dis0), A2 p=m1+β·(mp1−m1); β∈{0..0.6}; per-date ΔBrier summed, SE = sqrt(Σ_date ΔB_date²)/N. |
| `w5_dabble16_rank_rules.json` | Per slate: NBA+NHL props both sides, tight, m1∈[0.80,0.98), a1<0.98; greedy top-16 with 1 per player (ticker segment 3) and ≤3 per game; rules R1 mid, R2 0.5·model+0.5·ask, R2b 0.5·cal_p+0.5·ask, R2c R2 with stale→ask, R3 ask, R5 mid+0.1·max(0,dis0) YES, R6 model. Slates with ≥40 eligible legs (18). |
| (inline, not saved) R2d | Production-faithful rank_p = 0.5·(0.5·model+0.5·mid)+0.5·ask: 15.11 vs R1 15.06 hits, Δ +0.06 ± 0.15, 2 slates better / 2 worse. |
| `w6_requote_value_by_trigger.json` | Legs tight at both quotes, m in [0.05,0.98]; triggers news_between, news_after_last, steam_dn4, steam_up4, steam_2to4, quiet; Brier(m1)−Brier(m0) with game-clustered SE. |
| `cla688_gate_patch.py` | Patch over the CLA-654 prototype (D1–D5, Y688-1, S688-2, rank-weight alert). Desk-checked, not executed. |

## Coverage checks

- `grep -c -E "KXNHLTOTAL|KXNHLSPREAD|KXNHLGAME" research/forward_tracker/log.jsonl` → 0 (F654-B NHL goalie hold still untestable).
- ESPN `ev.jsonl` team codes vs Kalshi tickers: GS/GSW, NO/NOP, NY/NYK, SA/SAS, UTAH/UTA, WSH/WAS differ.
- ESPN `to` values: Out/OUT 674, Out/GTD 255, Day-To-Day/GTD 576, NL 350, Day-To-Day/- 8, Out/- 6, Day-To-Day/OUT 6, Out/OFS 2, Suspension/OUT 1.
