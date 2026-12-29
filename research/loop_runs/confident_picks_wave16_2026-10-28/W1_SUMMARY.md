# Wave16 W1 — model pct purity audit

DONE. Read Wave16 clarification and Wave15 W1–W4 summaries. Local changes only.

Canonical model extraction now uses p_model, model_prob, hit_prob, then p, skipping missing values. Explicit model fields cannot be overridden by live_p/blended_p, mid, implied or market probability. Placeable and HC use the same extractor; model_prob takes precedence over legacy hit_prob (daily_top50 may store blended probability in hit_prob). Missing model fields fail closed. Callers supplying p/hit_prob must supply their own model output.

Removed shared admission's legacy live midpoint floor and total-versus-mid comparison to honor the clarification that Kalshi supplies ask/price only. Pace-total anchoring, lineup/starter, NBA bench/back-to-back, blowout/foul, correlation, joint probability and EV gates remain enforced. Numeric thresholds remain Model ≥89%, ask >0 and ≤90¢, model minus ask ≤15pp. No sport-specific relaxation.

Placeable now normalizes captured yes_ask cents before counting or admission; a captured ask takes precedence over venue_price. Neither scanner accepts mid/implied as a substitute ask. Status, HC and placeable labels explicitly say Model %. Audited confident_picks_rebuild: already delegates to placeable and HC/shared rules; no additional implementation change required. Its existing staged Wave15 shadow hook was left outside this commit.

Verification: 152 passed across Wave16 purity, parlay rules, placeable, HC, rebuild, confident status, neartip and NHL confirmation suites; 72 passed across live UI/v2, shadow/dry-run/ledger, Wave14/15 placeable audits and status page suites. Final Wave16 suite rerun: 11 passed. Two existing HC UI tests now isolate saved-report lookup from real workspace artifacts. Updated legacy midpoint expectations to assert model/ask semantics.

New regression coverage proves model .91 / ask .88 admits, model .80 / mid .92 rejects, absent model rejects, explicit model wins over blends, ask cannot come from mid/implied, cents normalization, Model % UI copy and offline rebuild behavior. Two .91/.88 legs correctly fail the separate combo EV gate; admission alone does not promise a ticket.

Cached dry rebuild receipt: W1_dry_rebuild.json, generated 2026-10-28T20:57:20.991288+00:00. Scored 4,728 cached candidates; 142 pass model, 28 pass model/ask intersection, 25 pass numeric gates, zero admitted after remaining safety gates. Final report EMPTY: zero admitted legs, zero paper tickets. Dry run wrote no snapshots, canonical board or shadow ledger; only stdout was saved here as a receipt.

Neartip: PID 140391 running Wave15 hardened command, left untouched. Latest capture observation is in W1_receipt.json. Code and offline tests confirm confirmed_in>0 rebuilds each poll, including unchanged evidence, with write_placeable=True and HC ticket/history receipts. Projected skaters and scratches do not trigger. No live confirmed-skater rebuild or READY claim is made. Existing processes do not hot reload modules already imported.

No network calls, paid API usage, Treg spend, Kalshi orders or push. Unrelated staged and unstaged work excluded from this commit.
