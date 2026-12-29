You are working in /workspace/master-betting. Follow research/self_loop/BLAINE.md: commit locally only, never push, place NO bets/orders/RFQs, never alter frozen lists or existing data/real_bets, don't restart :8787/recorder, never delete. Other Codex runs active; git add ONLY your new files under research/codex_nov5_best_mix/ and research/live_snipe/nov5/best_mix/. DISK TIGHT: do not write multi-MB dumps; keep cands under ~2MB (eligible+near-miss summary only), no full market dumps, no gzipped bulk captures beyond small receipts.

CONTEXT (Blaine, Nov 5 4:11 PM PT [t842u]): "The best bets PERIOD I feel like I keep telling you the same things can you remember ok so make new ones mix n match for 1.5 each 100x 250x 500x+". He is UPSET the earlier Nov5 tickets used NHL props + NBA/NFL game totals only without a fair comparison. Parent authorized THREE NEW tickets: MAX $1.50 each ($4.50 extra today). Prior four already filled — do NOT rebuild those. Speculative; certified megaparlay pool empty — do NOT edit/fake cert files. Do NOT invent probabilities or claim calibrated joint hit chance.

TASK: build three chosen tickets for place_ab.py:
 - research/live_snipe/nov5/best_mix/chosen_B100.json   (posted >=~140x so ~70% quote can clear 100x)
 - research/live_snipe/nov5/best_mix/chosen_B250.json   (posted >=~360x for 250x)
 - research/live_snipe/nov5/best_mix/chosen_B500.json   (posted >=~720x for 500x+)
Same JSON shape as research/live_snipe/nov4/chosen_BIG1.json / research/live_snipe/nov5/spec_alts/chosen_X100.json.
Each leg `p` = OUR model prob for YES (never market ask as p). Drop markets you cannot score with an existing repo model.

CRITICAL SELECTION RULE (Blaine's repeated instruction):
1. Build ONE candidate pool from ALL remaining pregame sports.
2. Include BOTH player props AND game lines (ML/spread/total/team total) and soft alt rungs in that same pool.
3. Rank by best available evidence: model_p vs live executable yes_ask (gap/edge), injury/role confirmed, pregame.
4. NO forced sport quotas, NO "NHL props + NBA/NFL totals only" split, NO silent fallback to the prior limited pool.
5. You MUST evaluate NBA player props (PTS/REB/AST/3PT) and NFL player props (pass/rush/rec yards, receptions, soft rungs) alongside game lines. In REPORT.md write a COMPARISON section: how many NBA/NFL props scored vs game lines, top props considered, and explicit exclusion reasons if props lose or are unusable (injury, role, ask>p, no model, started, etc.). If you cannot fairly compare, write chosen_B*.blocked.json — do NOT claim "best".

Eligible slate NOW (~4:12 PM PT Nov 5; EXCLUDE anything already live / <25 min to start):
 - NBA tonight: ORL@PHX ~6PM PT, MIA@GSW ~7PM PT — LOTS of soft prop markets open
 - NFL TNF: JAX@BAL ~5:15 PM PT
 - NFL Sun Nov 8 (+ Mon if any): full prop + game-line board
 - NHL remaining pregame only: ANA@EDM ~5PM, NSH@COL ~6:30PM; VAN@WPG only if still >=25 min buffer at select time. ALL 4PM NHL tips are LIVE — EXCLUDE.
Reuse/adapt (do not rewrite wholesale unless needed): research/codex_nov5_spec_alts/{capture_spec,score_spec,build_spec}.py, research/codex_nov4_kalshi/, research/codex_nov4_safe/, data/lists/alt50_* and props50_* for 2026-11-05 as seeds (reverify live). Auth GETs: exec(open('/tmp/kq.py').read().split('import sys')[0]).

Other rules:
- Prefer 1 leg/game (makers quote better); max 2/game only if weak correlation.
- Overlapping tickets OK: B500 extends B250 extends B100 where merit allows.
- Soft/easy YES alts Blaine likes when they WIN the ranking — but only if they beat alternatives on evidence, not by default.
- Ask in ~0.55–0.97, prefer ask<=p, status=active, fresh asks, starters/role OK, not OUT/Doubtful/IR.
- If a target infeasible with honest model-scored legs, write chosen_B*.blocked.json — never quiet multiplier downgrade or invent p.
- Write research/codex_nov5_best_mix/REPORT.md (comparison + legs/teams + posted mult + suggested MIN_MULT 100/250/500) and a SMALL research/live_snipe/nov5/best_mix/cands_eligible.json (eligible only) + exclusion_summary.json (counts by reason, not every rejected row).
- Speed: tip clocks matter (TNF ~5:15). Write chosen files ASAP; REPORT last. Commit locally only your new files.
DO NOT place/RFQ/accept/touch data/real_bets.
