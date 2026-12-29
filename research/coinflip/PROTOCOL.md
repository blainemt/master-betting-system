# coinflip_round_1 — fixed before outcome extraction

Research only. Read source SQLite databases with mode=ro and query_only. Public
GET requests only. No orders, RFQs, credentials, account endpoints, service
restarts, deletions, or edits to frozen lists/data/real_bets. Own paths only.

Target: YES ask 0.35–0.65 inclusive, independent model probability >=0.85.
Last trades in this interval are a separate non-executable diagnostic.
First eligible observation per contract per trigger; never choose the cheapest
entry or best point on a winning path. Discovery: event dates before 2026-10-29;
retrospective chronological holdout: 2026-10-29 through 2026-11-04 PT. The
archive has already been examined by other research; this is not a pristine OOS
claim. Truly untouched outcomes begin with the append-only forward paper log.

Fixed trigger family: all coinflip asks; news injury out in preceding 60m;
confirmed lineup in preceding 60m; prior-forecast star (NBA points mean >=20)
out in preceding 60m; same-team teammate-out in preceding 60m; first 10m after
scheduled start (clock proxy, not actual early live state); stale quote >=10m
since exchange update; small displayed ask size <=5; first recorded pregame
quote per contract (capture-opening proxy, not exchange opening); team played
on previous PT date; NHL; CBB; CFB; exact-strike frozen model >=0.85; model
>=0.90. Do not silently omit empty cells. No reconstructed past model forecasts.
Missing clock/possession/fouls/pace cannot be manufactured from finals.

Primary descriptive rates: unique contracts, binary official settlements only
for native tickers. Game lines without a native ticker are separately graded
against stored finals, explicitly marked mapping/fill unverified. Scalar,
missing and unresolved results remain in denominators for coverage but not
binary win rates. Preserve selection counts before resolving outcomes.
Also report one deterministic lexicographically first contract per game for
each trigger (chosen before its outcome) and game-cluster bootstrap intervals.

Wilson 95% intervals; one-sided exact binomial H0 p<=0.85 and H0 p<=0.65.
Benjamini–Yekutieli FDR q=0.05 over ALL fixed holdout trigger tests, including
empty cells (p=1), for arbitrary dependence; include ordinary BH q-values too.
No certified trigger unless independent-game holdout n>=100, lower Wilson
bound >=0.85, BY q85<=0.05, positive fee/slippage-stressed return, and actual
timestamped quote/state/contract mapping. Existing capture diagnostics cannot
automatically certify an injury/live trigger.

Economic scenarios use observed asks plus 0c/2c/5c adverse slippage, round-up
0.07*C*p*(1-p) taker fee, default one contract. Not actual fills or earned ROI.
Fee coefficient configurable because series schedules can differ. No maker
fill assumption. Frequency = all eligible flags / all captured slate nights,
with distinct games/night also shown; recorder coverage is not full capacity.

Tickets: one leg per canonical game across series, YES only, 4–10 legs. Every
leg must be qualified, fresh, binary and have sufficient book depth and model
provenance. Joint product is explicitly conditional on cross-game independence;
also report Frechet lower bound and common-model-error stress. At least 250x
scenario multiplier by default; no padding or fake 2099 start dates. Product
of asks is a scenario, not an executable combination quote. Write chosen_*.json
with prod_ask/joint_model/legs and explicit paper-only/order_ready=false fields.
