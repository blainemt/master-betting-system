# FBQ-739: Podcast Alpha #8 — Stoppage-Only vs Mid-Play Live Paper Cash-Outs & Haircut Audit

**Verdict: NO EDGE** | EDGE=False | promotion_bar_pass=False | F3 coverage gate=True (quote_time_log ET dates=25, ticker-side legs=137404; results.jsonl=31540) | dense live 2-sided candle ET dates=13 | all 2-sided live quote ET dates (incl sparse joined_ladder)=15

## 1. Data, coverage & guardrails

- **F3 pregame coverage (CoS-064 G2):** quote_time_log snapshots: rows=3062766, tickers=68702, ticker-side legs=137404, ET dates=25 (game_start_utc -> America/New_York), pregame_rows=3062766.0, valid_ask_rows=3026960.0, range 2026-12-03T23:00:00+00:00..2026-12-28T02:00:00+00:00. Latest valid pregame quote baseline: n_legs=65128, dates=23, hit=0.5000, mean_mid=0.5000, mean_ask=0.5095, Brier_mid=0.1444, Brier_ask=0.1445, mean(y-mid)=-0.0000, mean(y-ask)=-0.0095.
- **Live in-game dense quote tape:** NBA candles 62 games / 8 ET dates (Dec 17-23, 25) + NCAAB candles 145 games / 5 ET dates (Dec 11-15); covered games=207 over 13 ET dates; candle files=4634, raw bars=1737731, in-game raw rows=1131498; unmatched ticker rows=209 (27 NCAAB event files outside forward grid; 0 NBA); liquid 2-sided quote panel rows=1227169 over 13 ET dates (dense). Sparse joined_ladder: {'raw_rows': 25735, 'liquid_rows': 15699, 'dates': ['2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13'], 'games': 64, 'settlement_sources': {'forward_rows': 16438, 'final_score': 9209, 'unsettled': 88}, 'unsettled_rows': 88}.
- **Stoppage clock source:** PBP wall-clock plays for NBA (all quote events matched; NCAAB summaries 145/145 in data/cbb/raw) with clock-freeze bracketing (period change or zero game-clock decrement = stoppage/dead ball; timeout / foul-FT / period_break / deadball_other subtypes); NHL fallback via capture scoreboard clock-freeze. PBP events=294, capture_fallback=41; ET slate_date verification={'checked_games': 207, 'mismatches': 1, 'mismatch_games': [{'gid': '401917570', 'ticker_date': '2026-12-12', 'et_start_date': '2026-12-13'}]}.
- **Guardrails:** translated_main_fair rows used=0; F1/F2 real-vig consensus_main only; exact Kalshi ceil taker fee ceil(7*p*(1-p))/100; spread<=0.05; mid liquid band [0.05,0.95]; void/scalar/DNP excluded; Nov 28-29 excluded; odds_hist.db opened read-only URI mode=ro (audit only: prop_lines=689912, pregame_share=0.9925, range 2023-09-08T00:10:41Z..2026-10-21T01:00:36Z; no live Kalshi quotes); no nth-root RFQ smearing; no SGP naive product baseline.
- **F1/F2 walk-forward note:** live stoppage quotes are **not estimable** for 2023-24/2024-25/2025-26 (no archived in-game Kalshi tape before Dec-2026; quote_time_log starts 2026-12-03; shadow_sim starts 2026-12-08; recorder pregame-first). fs_parlay_legs real-vig consensus_main audit: rows=147886; F1 test 2024-25 n=50512, Brier_fair=0.2448, chronological_clean=True, gid_overlap=0; F2 test 2025-26 n=47950, Brier_fair=0.2454, chronological_clean=True, gid_overlap=0. These are B1_market_close reference baselines only, not mechanism tests.

## 2. Core test: paired stoppage-only vs mid-play paper cash-out

- Paired panel: n=206571 ticket-side decisions, games=206, ET dates=13, median dt between mid-play decision and next stoppage=60.0s. Pair rule: each stoppage quote paired to its immediately preceding valid mid-play quote <=120s earlier (same ticker-side); no look-ahead.
- Mean sell-side bid haircut 1-bid/mid: mid-play=0.0307, stoppage=0.0261, tighten (h_mid - h_stop)=0.0046 (0.46pp); share pairs tighter at stoppage=0.5207; median tighten=0.0001.
- Realized post-fee exit per contract: net_mid=0.4755, net_stop=0.4771, settled y=0.5002; stop-vs-hold EV=-0.0231, mid-vs-hold EV=-0.0247, stop-vs-mid EV=0.0016.
- Valuation error vs synchronized later fair (subset n=186452): err_mid=0.1002, err_stop=0.0839; gain=0.0163 CI_gid=[0.013301039539109515, 0.0192955515147229] CI_date=[0.012580631248855027, 0.021521114567626523]; ratio-of-means reduction=0.1624, fraction pairs improved=0.5344.
- E[log W] (stake f=0.05, n=203913 with pregame entry ask): mean logW stop=0.0014, mid=0.0011, hold=0.0026; sensitivity f=0.02/0.10: {'0.02': {'dlogW_stop_mid': 0.00012727212705727545, 'dlogW_stop_hold': -0.001083868124215567}, '0.1': {'dlogW_stop_mid': 0.0005346683684389464, 'dlogW_stop_hold': 0.0016230402516575252}}.

| Test | n | games | dates | mean | CI_gid 95% | CI_date 95% | p_used | q_BH | q_Holm |
|---|---:|---:|---:|---:|---|---|---|---:|---:|---:|
| primary_tighten_ge_1.5pp | 206571 | 206 | 13 | 0.0046 | [0.0041,0.0052] | [0.0026,0.0063] | 1.0000 | 1.0000 | 1.0000 |
| primary_net_sell_stop_vs_hold | 206571 | 206 | 13 | -0.0231 | [-0.0233,-0.0229] | [-0.0237,-0.0223] | 0.0010 | 0.0013 | 0.0410 |
| primary_net_sell_midplay_vs_hold | 206571 | 206 | 13 | -0.0247 | [-0.0250,-0.0244] | [-0.0257,-0.0233] | 0.0010 | 0.0013 | 0.0410 |
| primary_net_sell_stop_vs_midplay | 206571 | 206 | 13 | 0.0016 | [0.0014,0.0018] | [0.0009,0.0021] | 0.0010 | 0.0013 | 0.0410 |
| primary_valuation_error_gain | 186452 | 206 | 13 | 0.0163 | [0.0133,0.0193] | [0.0126,0.0215] | 0.0010 | 0.0013 | 0.0410 |
| primary_logw_stop_vs_midplay | 203913 | 206 | 13 | 0.0003 | [0.0002,0.0004] | [0.0002,0.0004] | 0.0010 | 0.0013 | 0.0410 |
| primary_logw_stop_vs_hold | 203913 | 206 | 13 | -0.0012 | [-0.0032,0.0007] | [-0.0040,0.0008] | 0.3308 | 0.3391 | 0.8906 |
| primary_logw_midplay_vs_hold | 203913 | 206 | 13 | -0.0015 | [-0.0035,0.0004] | [-0.0042,0.0006] | 0.2099 | 0.2265 | 0.8396 |
| sport_NBA_tighten | 118021 | 62 | 8 | 0.0023 | [0.0018,0.0028] | [0.0017,0.0029] | 0.0010 | 0.0013 | 0.0410 |
| sport_NBA_stop_vs_hold | 118021 | 62 | 8 | -0.0224 | [-0.0225,-0.0222] | [-0.0226,-0.0221] | 0.0010 | 0.0013 | 0.0410 |
| sport_NBA_stop_vs_mid | 118021 | 62 | 8 | 0.0009 | [0.0007,0.0010] | [0.0007,0.0010] | 0.0010 | 0.0013 | 0.0410 |
| sport_NCAAB_tighten | 88550 | 144 | 5 | 0.0077 | [0.0069,0.0085] | [0.0060,0.0095] | 0.0010 | 0.0013 | 0.0410 |
| sport_NCAAB_stop_vs_hold | 88550 | 144 | 5 | -0.0240 | [-0.0243,-0.0238] | [-0.0245,-0.0227] | 0.0010 | 0.0013 | 0.0410 |
| sport_NCAAB_stop_vs_mid | 88550 | 144 | 5 | 0.0025 | [0.0023,0.0027] | [0.0019,0.0031] | 0.0010 | 0.0013 | 0.0410 |
| band_low_5_35_tighten | 74535 | 206 | 13 | 0.0088 | [0.0078,0.0100] | [0.0050,0.0121] | 0.0010 | 0.0013 | 0.0410 |
| band_low_5_35_stop_vs_hold | 74535 | 206 | 13 | -0.0289 | [-0.0460,-0.0128] | [-0.0439,-0.0100] | 0.0070 | 0.0084 | 0.0560 |
| band_mid_35_65_tighten | 57245 | 205 | 13 | 0.0029 | [0.0025,0.0034] | [0.0014,0.0042] | 0.0010 | 0.0013 | 0.0410 |
| band_mid_35_65_stop_vs_hold | 57245 | 205 | 13 | -0.0265 | [-0.0269,-0.0262] | [-0.0270,-0.0259] | 0.0010 | 0.0013 | 0.0410 |
| band_high_65_95_tighten | 74791 | 206 | 13 | 0.0017 | [0.0015,0.0020] | [0.0010,0.0024] | 0.0010 | 0.0013 | 0.0410 |
| band_high_65_95_stop_vs_hold | 74791 | 206 | 13 | -0.0146 | [-0.0310,0.0023] | [-0.0334,0.0000] | 0.0920 | 0.1019 | 0.4598 |
| subtype_deadball_other_tighten | 20411 | 187 | 13 | 0.0011 | [0.0000,0.0021] | [-0.0001,0.0022] | 0.0640 | 0.0729 | 0.3838 |
| subtype_deadball_other_stop_vs_hold | 20411 | 187 | 13 | -0.0244 | [-0.0248,-0.0241] | [-0.0251,-0.0232] | 0.0010 | 0.0013 | 0.0410 |
| subtype_foul_ft_tighten | 115074 | 206 | 13 | 0.0026 | [0.0021,0.0031] | [0.0015,0.0036] | 0.0010 | 0.0013 | 0.0410 |
| subtype_foul_ft_stop_vs_hold | 115074 | 206 | 13 | -0.0233 | [-0.0236,-0.0231] | [-0.0242,-0.0225] | 0.0010 | 0.0013 | 0.0410 |
| subtype_period_break_tighten | 14282 | 174 | 13 | 0.0041 | [0.0029,0.0053] | [0.0024,0.0056] | 0.0010 | 0.0013 | 0.0410 |
| subtype_period_break_stop_vs_hold | 14282 | 174 | 13 | -0.0222 | [-0.0224,-0.0219] | [-0.0224,-0.0218] | 0.0010 | 0.0013 | 0.0410 |
| subtype_timeout_tighten | 56804 | 204 | 13 | 0.0102 | [0.0090,0.0114] | [0.0055,0.0131] | 0.0010 | 0.0013 | 0.0410 |
| subtype_timeout_stop_vs_hold | 56804 | 204 | 13 | -0.0223 | [-0.0225,-0.0222] | [-0.0226,-0.0218] | 0.0010 | 0.0013 | 0.0410 |
| feedage_le5s_tighten | 70132 | 205 | 13 | 0.0073 | [0.0065,0.0081] | [0.0056,0.0087] | 0.0010 | 0.0013 | 0.0410 |
| feedage_le5s_stop_vs_hold | 70132 | 205 | 13 | -0.0229 | [-0.0231,-0.0227] | [-0.0236,-0.0222] | 0.0010 | 0.0013 | 0.0410 |
| feedage_5to15s_tighten | 77116 | 205 | 13 | 0.0037 | [0.0029,0.0046] | [0.0006,0.0063] | 0.0030 | 0.0038 | 0.0410 |
| feedage_5to15s_stop_vs_hold | 77116 | 205 | 13 | -0.0230 | [-0.0232,-0.0228] | [-0.0236,-0.0223] | 0.0010 | 0.0013 | 0.0410 |
| feedage_gt15s_tighten | 59323 | 205 | 13 | 0.0026 | [0.0019,0.0034] | [0.0004,0.0042] | 0.0060 | 0.0075 | 0.0540 |
| feedage_gt15s_stop_vs_hold | 59323 | 205 | 13 | -0.0234 | [-0.0236,-0.0231] | [-0.0239,-0.0225] | 0.0010 | 0.0013 | 0.0410 |
| CV1_feedage_gt15_minus_le15_tighten_diff | 206571 | 206 | 13 | -0.0028 | [-0.0036,-0.0020] | [-0.0036,-0.0019] | 0.0010 | 0.0013 | 0.0410 |
| CV2_timeout_minus_otherstop_tighten_diff | 206571 | 206 | 13 | 0.0076 | [0.0066,0.0088] | [0.0038,0.0098] | 0.0010 | 0.0013 | 0.0410 |
| CV3_late_close_tighten | 7013 | 85 | 13 | 0.0019 | [0.0000,0.0039] | [-0.0014,0.0036] | 0.2969 | 0.3121 | 0.8906 |
| CV3_late_close_stop_vs_hold | 7013 | 85 | 13 | -0.0241 | [-0.0246,-0.0235] | [-0.0246,-0.0231] | 0.0010 | 0.0013 | 0.0410 |
| CV3_not_late_close_tighten | 199558 | 206 | 13 | 0.0047 | [0.0042,0.0053] | [0.0026,0.0064] | 0.0010 | 0.0013 | 0.0410 |
| CV3_not_late_close_stop_vs_hold | 199558 | 206 | 13 | -0.0230 | [-0.0232,-0.0229] | [-0.0237,-0.0223] | 0.0010 | 0.0013 | 0.0410 |
| CV3_lateclose_minus_other_tighten_diff | 206571 | 206 | 13 | -0.0028 | [-0.0047,-0.0009] | [-0.0050,-0.0010] | 0.0100 | 0.0117 | 0.0700 |

## 3. Slices & creative variable expansion

- Slices: sport (NBA, NCAAB), price bands (5-35, 35-65, 65-95c), stoppage subtype (timeout, foul_ft, period_break, deadball_other), feed-age strata (<=5s, 5-15s, >15s at mid-play decision per triage), and late-close (Q4/OT <=5min, |margin|<=5) interaction.
- Creative variables (3): CV1 feed_age_s; CV2 stoppage_subtype (timeout vs other); CV3 late_close interaction. All walk-forward/zero-refit on F3 holdout (fixed rules, no fitted parameters); global BH/Holm across every tested arm/slice.
- Ask-only extension (no bid, cannot be a cash-out bid claim): {"coverage": {"rows": 270449, "et_dates": 15, "min_date": "2026-12-10", "max_date": "2026-12-25", "games": 115, "dates": ["2026-12-10", "2026-12-11", "2026-12-12", "2026-12-13", "2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18", "2026-12-19", "2026-12-20", "2026-12-21", "2026-12-22", "2026-12-23", "2026-12-25"]}, "state_live": {"n": 143175, "dates": 15, "mean_ask": 0.558859437751004, "mean_y": 0.5521424829753798, "mean_y_minus_ask": -0.006716954775624235, "brier_ask": 0.14396573005063734, "brier_model": 0.17371475596869432}, "state_stop": {"n": 127274, "dates": 15, "mean_ask": 0.5614138787183557, "mean_y": 0.5556987287269984, "mean_y_minus_ask": -0.005715149991357228, "brier_ask": 0.1442762535946069, "brier_model": 0.19088339610779548}}

## 4. Dual baselines, multiplicity & strongest counterargument

- **Kalshi mid/ask baseline (F3):** pregame latest valid quote Brier_mid=0.1444, Brier_ask=0.1445, mean(y-mid)=-0.0000, mean(y-ask)=-0.0095; live in-game unpaired state stats: {"state_live": {"n": 656383, "dates": 13, "games": 207, "mean_haircut": 0.031418438667569555, "median_haircut": 0.014925373134328401, "mean_spread": 0.01619307629844161, "mean_bid": 0.4921029642754307, "mean_net": 0.4760252474546111, "mean_y": 0.500204910852353}, "state_stop": {"n": 570786, "dates": 13, "games": 207, "mean_haircut": 0.026228578602998938, "median_haircut": 0.012345679012345734, "mean_spread": 0.01350527167800191, "mean_bid": 0.49338927373831876, "mean_net": 0.4772311163903809, "mean_y": 0.5001541733679523}}.
- **B1_market_close (F1/F2):** real-vig consensus_main closing baseline audit only (no live stoppage mechanism data exist in those seasons); folds chronological_clean=True/True, gid_overlap=0/0.
- **Multiplicity:** global tests=41, BH<=0.05=35, Holm<=0.05=32, min_q_BH=0.0013, min_q_Holm=0.0410.
- **Strongest counterargument tested head-on:** the bid haircut measured against same-snapshot mid is largely the half-spread component; a tighter bid at stoppage need not improve the cash-out seller's realized EV. Result: although stoppage bids are 0.46pp tighter (CI_gid > 0), selling at the bid realizes net_stop=0.4771 vs settled hold y=0.5002 (stop-vs-hold EV=-0.0231/contract; mid-play-vs-hold=-0.0247), so stop-only beats mid-play by only +0.16c/contract (+0.0003 E[logW], f=0.05) and loses to hold on point EV and E[logW] (stop-vs-hold dlogW=-0.0012, CI crosses 0; at f=0.10 sensitivity becomes +0.0016 but haircut gate fails). We also test (i) realized post-fee exit vs hold and mid-play, (ii) synchronized later-fair valuation error, (iii) game/date-clustered bootstrap CIs, (iv) feed-age/subtype confounds, (v) ask-only multi-date baseline, (vi) global BH/Holm correction. A stoppage-only rule that merely times a spread tightening without net EV/E[logW] gain vs BOTH hold and mid-play does not pass.

## 5. Verdict & gates

- Verdict **NO EDGE** (EDGE=False); promotion_bar_pass=False. haircut>=1.5pp_pass=False, ev_vs_hold_pass=False, ev_vs_midplay_pass=True, logw_vs_hold_pass=False, logw_vs_midplay_pass=True; F3 coverage gate=True; live_tape_ge_15_dates=True (dense=13, all 2-sided incl sparse=15).
- Fail-closed rule applied: claim requires haircut >=1.5pp tighter AND realized post-fee EV or E[logW] gain vs BOTH hold and mid-play exit, both game- and ET-date-clustered 95% CI > 0, global BH and Holm q<=0.05, and F3 coverage gate.

## 6. Maker adverse-selection diagnostic (CoS-064 G3)

- shadow_quotes.db is a 0-byte offloaded placeholder (size=0 bytes) -> used derived fbq404_work/shadow_sim.parquet; rows=9989, ET dates=10 (<15), games=435; claim_allowed=False (diagnostic only, no maker ROI/EDGE claim). fill-conditional cells (strict min ask <= L): [{"cell": "ALL", "n": 9584, "point": {"n": 9584, "n_fill": 1249, "fill_rate": 0.13032136894824708, "y_all": 0.508034223706177, "y_fill": 0.5292233787029623, "y_unfilled": 0.5048590281943611, "adverse_vs_all": 0.02118915499678531, "adverse_vs_unfilled": 0.024364350508601196, "mean_ask": 0.5168708263772955, "mean_p_cal": 0.5071054572167887, "n_p_cal": 9023, "p_cal_coverage": 0.9414649415692822, "realized_hit_rate": 0.508034223706177, "realized_minus_ask": -0.008836602671118533, "tail_bust_rate": 0.491965776293823, "roi_uncond_ceil": -0.003481368232975391, "roi_fill_ceil": -0.009351957316707646, "roi_fill_ceil_07": -0.02244964358602741, "roi_fill_exact": 0.003441356402627741, "roi_fill_fee0": 0.009545628102329135, "n_games": 434, "n_dates": 10, "close_price": 0.4998090567612688, "edge_cents_fill": 0.01941432194169352}, "ci_gid": {"n_clusters": 434, "fill_rate": [0.119116761602569, 0.14082672772434404], "y_fill": [0.49792009545753785, 0.5591714639057918], "y_all": [0.5064092756095113, 0.5096154909332153], "adverse_vs_all": [-0.010023988764064311, 0.0512508235166382], "adverse_vs_unfilled": [-0.01150556161079083, 0.059300181705846555], "realized_minus_ask": [-0.0096687094747355, -0.0080

## 7. Artifacts & verification

- Script: `research/freebuff_runs/fbq739_podcast_alpha_8_stoppage_only_vs_midplay_live_paper_cashouts.py`
- Metrics JSON: `fbq739_podcast_alpha_8_stoppage_only_vs_midplay_live_paper_cashouts.json`
- Report: `fbq739_podcast_alpha_8_stoppage_only_vs_midplay_live_paper_cashouts.md`
- OOS preds: deleted per disk hygiene (non-EDGE run; FBQ-667 retains only EDGE/DEPLOYABLE FIX)
- frozen_evaluator: {"ran": true, "rc": 0, "n": 206571, "brier_model": 0.17049156658001366, "brier_market": 0.17269727527097223, "brier_skill_vs_market": 0.012772110547185411, "log_loss": 0.5141187876739939, "hit_rate": 0.5001524899429252, "roi_post_fee": -0.025643641526460443, "blind_recompute": {"rc": 0, "result": "PROMOTE_OK"}, "interpretation": "frozen/blind harness compares p_model=stop mid (later quote) vs p_market=midplay mid (earlier quote); positive Brier skill/PROMOTE_OK is mechanical time progression, not a tradable cash-out edge. Study verdict uses the preregistered haircut >=1.5pp AND post-fee EV/logW vs hold+midplay gates."}
- frozen_evaluator interpretation: frozen/blind harness compares p_model=stop mid (later quote) vs p_market=midplay mid (earlier quote); positive Brier skill/PROMOTE_OK is mechanical time progression, not a tradable cash-out edge. Study verdict uses the preregistered haircut >=1.5pp AND post-fee EV/logW vs hold+midplay gates.
- Read-only inputs only; zero DB writes, zero live wiring/bets/APIs/secrets; no git commit/push; intermediate WORK dir deleted.
