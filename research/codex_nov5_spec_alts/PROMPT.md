You are working in /workspace/master-betting. Follow research/self_loop/BLAINE.md hard rules: commit locally only, never push, place NO bets/orders/RFQs yourself, never alter frozen lists or existing data/real_bets files, don't restart :8787 or the recorder. Other Codex runs are active; git add only your own new files under research/codex_nov5_spec_alts/ and research/live_snipe/nov5/spec_alts/.

CONTEXT (Blaine, Nov 5 ~3:00 PM PT): He explicitly authorized FOUR speculative Kalshi big alt-line parlays today to try: targets **100x, 250x, 500x, 1000x**, **$2 max each** ($8 total one-time exception). Messages: [t834u] "Could you just put in some for 100x 250x 500x and 1000x to try?" then [t835u] "Big lays with alt lines? I know just do as I say". These are SPECULATIVE — the megaparlay certified_buckets.json is empty today (empty_certified_pool / registry_expired). Do NOT edit certification files, do NOT fake certified buckets, do NOT claim calibrated/certified hit chances. Do NOT invent probabilities.

TASK: build four chosen tickets for the existing place_ab.py workflow:
 - research/live_snipe/nov5/spec_alts/chosen_X100.json   (posted >= ~140x so a ~70% maker quote can still clear 100x)
 - research/live_snipe/nov5/spec_alts/chosen_X250.json   (posted >= ~360x for 250x floor)
 - research/live_snipe/nov5/spec_alts/chosen_X500.json   (posted >= ~720x for 500x floor)
 - research/live_snipe/nov5/spec_alts/chosen_X1000.json  (posted >= ~1500x for 1000x floor)

Exact JSON shape as research/live_snipe/nov4/chosen_BIG1.json / research/codex_nov5_spec_alts/chosen_SCHEMA_EXAMPLE.json:
  { "prod_ask": <float>, "legs": [ {ticker,event,price,ask_now,player,team,leg,game,start_utc,sport,event_id,series,line,p,market,selection, ...} ] }
Each leg MUST have `p` = OUR model probability for the YES outcome (field place_ab uses as model_prob for leg_floor; Kalshi floor is 0.60). Never use market ask as `p`. If you cannot score a market with an existing repo model, drop it.

Reuse tooling where possible:
 - research/codex_nov4_kalshi/ (capture.py, score.py, refresh.py)
 - research/codex_nov4_safe/ (capture_safe.py, score_safe.py, build_safe.py) adapted for soft alts
 - data/lists/alt50_*_2026-11-05.md (copied into this folder) as candidate seeds — REVERIFY live Kalshi asks and start times; lists may be stale
 - models/, models/lab/kalshi_alt.py, engine/leg_floor.py
 - Auth for market GETs: exec(open('/tmp/kq.py').read().split('import sys')[0]); req('GET', ...)

Rules:
1. Pregame ONLY. Leave >=20 minutes before tip/puck/kickoff. Prefer tonight's NBA (ORL@PHX ~6 PM PT, MIA@GSW ~7 PM PT), TNF JAC@BAL ~5:15 PM PT, tonight's NHL (many ~4 PM PT — only if still >=20 min buffer when you select; otherwise skip NHL), plus later pregame NFL Sun Nov 8 / Mon for diversification.
2. Soft/easy YES alt lines Blaine likes (higher probability rungs, e.g. 2+ reb, 1+ threes, soft rush/rec yards, soft team totals / overs) — NOT longshot hard alts.
3. Prefer one leg per game (makers quote ~90% of posted); max 2 per game only if weakly correlated different markets/players. Diversify across tickets: overlapping OK, but X1000 should extend X500 which extends X250 which extends X100 where possible.
4. Every leg: status=active, fresh yes_ask in ~0.55–0.97, ask <= model p (or only slightly above with a flag; prefer ask<=p), injury not OUT/Doubtful/IR, starter/role confirmed when using player props.
5. Target posted multipliers at least the floors above. If a target is infeasible with honest model-scored soft alts, write chosen_X*.blocked.json with reason — do NOT quietly downgrade the multiplier target or invent p.
6. Write research/codex_nov5_spec_alts/REPORT.md with: teams/legs per ticket, posted multiplier, note that probabilities are model estimates NOT certified, and suggested MIN_MULT (= target 100/250/500/1000).
7. Also write research/live_snipe/nov5/spec_alts/cands.json (all scored candidates) for audit.
8. Speed matters — NHL may tip soon. Write valid chosen_*.json as soon as ready; REPORT last. Commit locally only your new files.

DO NOT place, RFQ, accept quotes, or touch data/real_bets. Placement is handled outside this run via research/live_snipe/nov2/k3/place_ab.py.
