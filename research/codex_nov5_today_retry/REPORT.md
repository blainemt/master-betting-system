# Nov 5 TODAY-only speculative retry

Selected **2026-11-05 05:22:33 PM PST** for Blaine [t862u]. Three nested manual research selections; **$1.50 all-in maximum each, $4.50 total**. All selected starts fall on **2026-11-05 America/Los_Angeles**. These snapshots expire at **5:40 PM PT**, preserving a 20-minute buffer before ORL–PHX. Refresh prices and pregame state before any later manual decision.

| Ticket | Posted multiplier | Legs: props / game lines | Suggested MIN_MULT at fill |
|---|---:|---:|---:|
| [T100](../live_snipe/nov5/today_retry/chosen_T100.json) | 166.43x | 24: 24 / 0 | 100 |
| [T250](../live_snipe/nov5/today_retry/chosen_T250.json) | 416.28x | 30: 30 / 0 | 250 |
| [T500](../live_snipe/nov5/today_retry/chosen_T500.json) | 752.26x | 34: 34 / 0 | 500 |

**Fill requirement:** gross payout / (contract cost + all fees) must be at least 100 / 250 / 500 respectively, and cost + fees must be at most $1.50 per ticket. At a full $1.50 all-in stake this requires at least $150 / $375 / $750 gross payout. Posted multipliers are the reciprocal product of current leg asks, not executable combo quotes. No RFQ or fill was requested; actual fill multipliers are unknown. Same-game stacks can be repriced substantially.

**Relaxed research heuristics:** ask may exceed model p; the 60% model floor is waived; multiple props per player/game and large same-game stacks are allowed without a weak-dependence screen. No sport quotas or one-leg-per-game cap were used. All selected legs have ask > model p. Each ticket includes three estimates below 60%: Anthony Black 10+ points (59.40%), Desmond Bane 15+ points (55.47%), Brandin Podziemski 4+ rebounds (58.42%). Those scores were retained honestly.

**Probability provenance:** every selected numeric `p` is recomputed from the existing daily production exact YES distribution and existing model-only Platt transform. `model_p == p`; quoted mid/ask values live separately in `p_speculative_market`. No selected market uses a market proxy for `p`, no probability was raised to clear a gate, and no calibrated joint hit chance or certification is claimed. Some published depth roles remain unconfirmed; current injury status was checked and model minutes of at least 25 were preferred for NBA props.

**Shared pool:** 266 active model-scored candidates, including player props and NBA/NHL/CBB game lines, supplied 68 distinct preferred soft-rung groups. Ranking uses payout contribution and displayed ask depth/spread, with no sport quota. Soft asks were preferred in the 72–94c range, retaining one rung per player/stat or team-total/game family and respecting venue event limits. Game lines were evaluated; none ranked into these final tickets. BCU–TTU (6:00 PM) and CP–ARIZ (7:30 PM) were independently verified pregame and their real college game markets scored; neither supplied a selected leg. JAX–BAL, PENN–ILL, and future dates were excluded. The GS/GSW alias was normalized so Golden State props participated in the final ranking.

**Overlap:** T100 is contained exactly in T250, which is contained exactly in T500. All three tickets share the same three physical games; they do not diversify game-level risk.

| Game | Nov 5 tip PT | T100 legs | T250 legs | T500 legs |
|---|---|---:|---:|---:|
| ORL @ PHX | 2026-11-05 06:00 PM UTC-08:00 | 15 | 17 | 21 |
| NSH @ COL | 2026-11-05 06:30 PM UTC-08:00 | 1 | 1 | 1 |
| MIA @ GSW | 2026-11-05 07:00 PM UTC-08:00 | 8 | 12 | 12 |

The table below lists all T500 legs. “First ticket” identifies where a leg enters the nested set; T250 includes T100, and T500 includes both.

| First ticket | Game | Tip PT date/time | Player / team | YES leg | Ask | Model p |
|---|---|---|---|---|---:|---:|
| T100 | ORL @ PHX | 2026-11-05 06:00 PM | Anthony Black / ORL | 1+ threes | 0.81 | 0.64179 |
| T100 | ORL @ PHX | 2026-11-05 06:00 PM | Franz Wagner / ORL | 1+ threes | 0.73 | 0.61336 |
| T250 | ORL @ PHX | 2026-11-05 06:00 PM | Collin Gillespie / PHX | 1+ threes | 0.85 | 0.69903 |
| T100 | ORL @ PHX | 2026-11-05 06:00 PM | Devin Booker / PHX | 1+ threes | 0.82 | 0.68799 |
| T100 | ORL @ PHX | 2026-11-05 06:00 PM | Dillon Brooks / PHX | 1+ threes | 0.85 | 0.68711 |
| T500 | ORL @ PHX | 2026-11-05 06:00 PM | Miles Bridges / PHX | 1+ threes | 0.86 | 0.64410 |
| T100 | ORL @ PHX | 2026-11-05 06:00 PM | Desmond Bane / ORL | 2+ assists | 0.82 | 0.66294 |
| T500 | ORL @ PHX | 2026-11-05 06:00 PM | Collin Gillespie / PHX | 2+ assists | 0.87 | 0.69809 |
| T100 | ORL @ PHX | 2026-11-05 06:00 PM | Devin Booker / PHX | 4+ assists | 0.77 | 0.64103 |
| T100 | ORL @ PHX | 2026-11-05 06:00 PM | Jalen Green / PHX | 2+ assists | 0.81 | 0.66926 |
| T100 | ORL @ PHX | 2026-11-05 06:00 PM | Miles Bridges / PHX | 2+ assists | 0.75 | 0.60335 |
| T100 | ORL @ PHX | 2026-11-05 06:00 PM | Anthony Black / ORL | 10+ points | 0.82 | 0.59403 |
| T100 | ORL @ PHX | 2026-11-05 06:00 PM | Desmond Bane / ORL | 15+ points | 0.80 | 0.55471 |
| T500 | ORL @ PHX | 2026-11-05 06:00 PM | Dillon Brooks / PHX | 10+ points | 0.86 | 0.69880 |
| T100 | ORL @ PHX | 2026-11-05 06:00 PM | Franz Wagner / ORL | 4+ rebounds | 0.84 | 0.62817 |
| T100 | ORL @ PHX | 2026-11-05 06:00 PM | Wendell Carter Jr. / ORL | 6+ rebounds | 0.84 | 0.60744 |
| T100 | ORL @ PHX | 2026-11-05 06:00 PM | Collin Gillespie / PHX | 2+ rebounds | 0.81 | 0.62540 |
| T100 | ORL @ PHX | 2026-11-05 06:00 PM | Devin Booker / PHX | 2+ rebounds | 0.85 | 0.69832 |
| T250 | ORL @ PHX | 2026-11-05 06:00 PM | Dillon Brooks / PHX | 2+ rebounds | 0.87 | 0.71533 |
| T500 | ORL @ PHX | 2026-11-05 06:00 PM | Jalen Green / PHX | 2+ rebounds | 0.86 | 0.69644 |
| T100 | ORL @ PHX | 2026-11-05 06:00 PM | Miles Bridges / PHX | 4+ rebounds | 0.83 | 0.66104 |
| T100 | NSH @ COL | 2026-11-05 06:30 PM | Nathan MacKinnon / COL | 1+ points | 0.79 | 0.68456 |
| T250 | MIA @ GSW | 2026-11-05 07:00 PM | Yaxel Lendeborg / GSW | 1+ threes | 0.85 | 0.70302 |
| T100 | MIA @ GSW | 2026-11-05 07:00 PM | Andrew Wiggins / MIA | 1+ threes | 0.78 | 0.67262 |
| T100 | MIA @ GSW | 2026-11-05 07:00 PM | Davion Mitchell / MIA | 1+ threes | 0.77 | 0.66592 |
| T100 | MIA @ GSW | 2026-11-05 07:00 PM | Draymond Green / GSW | 4+ assists | 0.85 | 0.61905 |
| T100 | MIA @ GSW | 2026-11-05 07:00 PM | Bam Adebayo / MIA | 2+ assists | 0.82 | 0.67191 |
| T100 | MIA @ GSW | 2026-11-05 07:00 PM | Giannis Antetokounmpo / MIA | 4+ assists | 0.82 | 0.64425 |
| T250 | MIA @ GSW | 2026-11-05 07:00 PM | Stephen Curry / GSW | 20+ points | 0.86 | 0.66007 |
| T250 | MIA @ GSW | 2026-11-05 07:00 PM | Giannis Antetokounmpo / MIA | 20+ points | 0.86 | 0.66866 |
| T100 | MIA @ GSW | 2026-11-05 07:00 PM | Brandin Podziemski / GSW | 4+ rebounds | 0.76 | 0.58416 |
| T250 | MIA @ GSW | 2026-11-05 07:00 PM | Stephen Curry / GSW | 2+ rebounds | 0.86 | 0.70859 |
| T100 | MIA @ GSW | 2026-11-05 07:00 PM | Andrew Wiggins / MIA | 2+ rebounds | 0.83 | 0.66202 |
| T100 | MIA @ GSW | 2026-11-05 07:00 PM | Pelle Larsson / MIA | 2+ rebounds | 0.84 | 0.66872 |

**Execution compatibility:** the chosen files retain the requested `prod_ask` + `legs` shape and numeric `p`. The existing `place_ab.py` still applies its own 60% floor; these research selections do not alter or bypass that shared code. Any manual speculative execution path must separately preserve the real p fields and enforce the all-in stake and actual-fill multiplier limits.

**Validation and boundaries:** `verify_retry.py` independently recomputes every selected model probability, checks nesting, exact strikes, event caps, same-day starts and 20-minute buffers, then repeats live market and schedule GETs. Compact receipts and source hashes are retained here. No portfolio endpoints, orders, RFQs, bets, frozen lists, existing real_bets, certificates, server/recorder restarts, deletions, or pushes were used. Only the two authorized research directories are staged; the unrelated pre-existing `build_relaxed.py` and live log are excluded.
