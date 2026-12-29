# Subscriber presentation extension — 2026-10-29

Implemented in local commit **67c7023** (`Extend subscriber pricing, public record, signal parlays and share cards`). This summary is saved in a separate local documentation commit. Nothing pushed.

## Changes and routes

- `/pricing`: free top 3/day; Founding member $9.99/month with price fixed while subscribed; Annual $99/year. Both paid plans have a $1 first week converting to the selected plan. Updated entitlements, landing CTA, paywall and account copy. Billing and sign-in remain placeholders; no charging, Stripe calls, credentials or accounts added.
- `/record`: read-only v1 `list:best20` snapshot rows with PT publication/start timestamps, sport, player, selection/stat, line, Honest %, and zero-based grade lookup. Every published row remains visible. Pending for ungraded; Hit/Miss/Push otherwise. Late publications explicitly flagged and excluded from W-L, hit rate, expected probability, day/sport summaries and calibration; unknown start/publication timing also excluded. Pushes are excluded from rate denominators. Missing expected inputs render —. Landing statistics now use the same public record scope.
- `/p/parlays`: members via DEV_MEMBER=1 only; nonmembers receive no leg names. Uses only today's PT `research/plans/plan_<date>.json` combo_* entries. Leg names, Model %, Kalshi series links and self-placement notice only. No exchange prices, asks, multipliers or payouts serialized. Private `/kalshi` unchanged.
- `/share/pick.png?rank=N`, `/share/top.png`, `/share/receipt.png?date=YYYY-MM-DD` and `.svg` equivalents: owner-only deployment routes, excluded from PUBLIC_ROUTES. 1200×675 PNG via headless Chrome, timeout and SVG fallback; content-hash cache under `/tmp/master-betting-share`. PT publication timestamps and required responsible-gambling text. Receipt W-L includes losses. Share links added to private `/best20`.
- `/terms`, `/privacy`, `/refunds`, `/responsible`: explicit “DRAFT — for lawyer review, not in effect”. All public page shells include compliance footer and legal links. Public nav/landing link to record. No referral codes, testimonials or earnings claims added.
- Updated `docs/DESIGN.md` with sources, exclusions, private share boundary, and two recurring Stripe Prices plus $1 introductory-week implementation options. No dependencies added.

## Verification

Final full suite: `SCHEDULER=0 RECORDER=0 python3 -m pytest -q -p no:cacheprovider` — **1527 passed, 1 skipped, 58 subtests passed in 77.48s**. Log: `/tmp/subscriber_tests_verified.log`.

Added tests for legal/footer routes, pending grades, zero-based grading, late-publication exclusion, losses/pushes, escaping, member gating, exchange-value omission and SVG/PNG behavior. `git diff --check` clean.

Rendered all public routes against real read-only data on isolated :8788; member preview used DEV_MEMBER=1 on :8789. All three PNG endpoints returned HTTP 200, `image/png`, 1200×675. Real record currently has no eligible graded results and correctly shows pending/empty statistics. Fixture tests exercise wins, losses, pushes and late publication.

Screenshots saved and visually checked:

- `/workspace/design_shots/record_mobile.png` — 780×1688 (390 CSS px, scale factor 2)
- `/workspace/design_shots/parlays_member_mobile.png` — 780×1688 (390 CSS px, scale factor 2), real plan, DEV_MEMBER=1
- `/workspace/design_shots/xcard_pick.png` — 1200×675, response body from share route
- `/workspace/design_shots/pricing_desktop.png` — 1440×1000

Chrome required automatic ephemeral headless profile and a capture timeout; explicitly assigned fresh profile directories hung in this environment. Renderer retains a 20-second subprocess bound and SVG fallback.

Both isolated previews stopped. Live app pid 428808 and recorder pid 103032 were not stopped or restarted and remained running. Existing unrelated workspace/data changes were left unstaged. No frozen lists, snapshots, grades or real-bet files modified by this work.

## Owner items before launch

- Lawyer review of legal drafts, disclosures and subscription terms; drafts are not in effect.
- Actual authentication and enforcement of PUBLIC_ROUTES at the deployment boundary. Share routes use the existing private-ops boundary; this task does not add owner authentication.
- Stripe integration, signed webhook handling, cancellation/customer portal, explicit $1 week conversion and retention of founding Price ids. Current pages do not charge.
- Confirm Kalshi series links and signal publication process. Exact event slug pattern could not be verified, so links use the requested lowercase series URL fallback and explain game/leg selection on Kalshi.
