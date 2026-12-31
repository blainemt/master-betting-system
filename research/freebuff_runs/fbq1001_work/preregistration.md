# FBQ-1001 preregistration (written before scoring outcomes)

Study: Quote freshness and liquidity behind losing Kalshi-versus-book divergences.

## Data / read-only
- Parent reports read: FBQ-988, FBQ-972, FBQ-AC1230-2, GB200-025-R3.
- Kalshi real quotes: research/model_continuous/quote_time_log/log/*.parquet (pregame, ask_valid, real ask/bid, side yes/no, game markets moneyline/spread/total).
- Book consensus: FBQ-988 derived real-vig multi-book tables from research/freebuff_runs/fbq920_work/upload_input/data/book_game_snapshots_dec.parquet:
  book_game_main_h2h/spread/total.parquet (real vig overround, n_books retained). No translated_main_fair rows; no synthetic fair==ask rows.
- Ticker-to-book event map: research/freebuff_runs/fbq988_work/kalshi_book_event_map_strict.parquet (plus documented team-code aliases for the 5 remaining code spellings).
- Outcomes: NBA/NHL/NFL from batch19 score tables research/runpod_gpu/batch19_build/data/{nba,nhl,nfl}_games.parquet (ET date + team match); NCAAB from research/forward_tracker/results.jsonl finalized yes/no tickers (void/scalar excluded).
- Close baseline B1_market_close: last pregame Kalshi side mid with timestamp < game start.
- Fixed split (data availability): Kalshi-vs-book game quote coverage exists only for 2026-27 Dec 2026 (Dec 3-26). Prior-season Kalshi real-quote folds 2023-24..2025-26 are unavailable for mapped game markets, so the multi-season Kalshi fold is INCONCLUSIVE; the 2026-27 real-quote fold is evaluated as the primary OOS season with preregistered rules. For any fitted model / feature discovery on this panel: train = ET dates 2026-12-03..2026-12-10, test = ET dates 2026-12-11..2026-12-26 (15 ET dates), strictly chronological, zero game overlap, no fitting on Nov 28-29.
- Multi-season book-side walk-forward (fs_parlay_legs real-vig rows only: NBA consensus_main; NFL/NHL book_contract; ask != fair verified) for H3/feature discovery: train 2023-24 -> test 2024-25; train 2023-24..2025-26 -> test 2025-26.

## Entry alignment and filters
- Entry time E = game start (UTC converted to America/New_York ET slate date) minus 60 minutes. Use latest Kalshi quote with snapshot timestamp <= E and latest book consensus snapshot <= E only. No post-entry information.
- k_age_min = (E - Kalshi snapshot ts)/60; b_age_min = (E - book snapshot ts)/60; max_age_min = max(k_age_min,b_age_min); age_asym_min = b_age_min - k_age_min.
- Book fair at Kalshi threshold: h2h = book team fair; spread = normal sigma_team*(line + book_point); total = normal sigma_total*(line - book_main_point); sigmas calibrated on pre-2026-07 hist_games (FBQ-988 rule). fair_sel = p_yes if side yes else 1-p_yes. div = fair_sel - real_ask.
- Filters: pregame; ask in (0,1); quote spread ask-bid <= 0.05; |offset_std| <= 2.0 (Kalshi threshold within 2 calibrated sigmas of book main line, matching parent real-leg range); settled hit/miss only (void/push/DNP excluded); real Kalshi ask only.
- Primary ask band for ROI cells: 0.50-0.99. Other ask bands and |offset_std| sensitivity are secondary cells (also in BH/Holm).
- Freshness definitions: SYNCHRONIZED = max_age_min <= 60 AND n_books >= 5 (multi-book); STALE = max_age_min > 120; INTERMEDIATE = 60 < max_age <= 120. Subcategories: book-stale (b_age>120, k_age<=60), Kalshi-stale (k_age>120, b_age<=60).
- Goal-direction movement to close: close_side_mid - entry_side_mid (positive = Kalshi mid moves toward the book-fair side when div>0). Also book close movement for reference.

## Preregistered primary H1 and H2 cells (all enter BH/Holm)
- H1 primary: div > 0, ask 0.50-0.99, all sports pooled:
  - P1_SYNC_DIVPOS: SYNCHRONIZED
  - P2_STALE_DIVPOS: STALE
  - P1_minus_P2 ROI and movement-to-close contrasts.
- H1 secondary buckets: age_asym <= -30, (-30,30], > 30 min; n_books <=10, 11-19, >=20; stale subcategories; div<=0 comparison; per sport NBA/NFL/NHL/NCAAB.
- H2: within SYNCHRONIZED, div>0, ask 0.50-0.99, spread<=0.05, separately for NBA, NFL, NHL: THIN = n_books <=10 vs LIQUID = n_books >=20 (plus pooled and stale-thin/stale-liquid).
- Calibration/gate: p_model logistic calibration (features: logit book fair, logit entry Kalshi mid, div, log1p n_books, log1p k_age, log1p b_age, quote spread, market/sport) fit on train Dec 3-10, tested Dec 11-26; compare Brier/log-loss against B1_market_close and entry Kalshi mid; book fair comparison cells too.
- Placebo: shuffle fair_sel within ET-date x sport x market blocks (600 perms) for primary cells; report permutation p.

## H3 NFL receiving yards repeated one-sided pre-tip moves
- Source prop_lines NFL player_reception_yds; require triple-snapshot events; audit season coverage first. If multi-snapshot events exist in fewer than two seasons or later-season matched sample <50, report INCONCLUSIVE (no persistence claim). Shadow maker data check: research/freebuff_runs/fbq404_work/shadow_sim.parquet unavailable; derived shadow_sim.parquet sports are NBA/NHL/NCAAB only (no NFL) -> NFL receiving-yard fill-conditional maker simulation NOT permitted; no maker-ROI claim (G3).

## Mandatory autonomous feature discovery (all candidates logged and in BH/Holm)
- Dec Kalshi panel candidates (walk-forward train Dec 3-10 -> test Dec 11-26): n_books, book_overround, log1p(kalshi open_interest), log1p(kalshi volume), rest_days_diff from games tables, NFL PBP prior-5 pass-opportunity diff from research/feature_mart/pbp/nfl_opportunity.parquet (NFL subset), NFL PBP targets diff (NFL subset).
- Multi-season fs_parlay_legs PBP-derived candidates per sport: NBA {f_rest_days, f_b2b, f_travel, f_pace, f_dvp, f_p_pf36, f_blowout_rate}; NFL {f_target_share, f_route, f_snap, f_line_vs_modal}; NHL {f_b2b, f_toi, f_pp_share}. Walk-forward folds above; OOS logistic incremental Brier/log-loss vs baseline and real-vig ask ROI cell.

## Gate
EDGE only if fee-adjusted OOS ROI at real Kalshi prices >0, game- and ET-date-clustered 95% bootstrap CI lower bounds >0, BH q<=0.05 and Holm<=0.05, n>=50 bets over >=15 ET dates, consistent direction across full-season folds, and model beats both B1_market_close and Kalshi mid on Brier and log-loss, vs price-matched placebo. DEPLOYABLE FIX for replicated calibration/process improvement without ROI proof. NO EDGE if adequately evaluated and gate fails. INCONCLUSIVE when required data/sample missing. Exact taker fee ceil(0.07*p*(1-p)*100)/100 per contract; plain dollars.
