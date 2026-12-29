# Task: real design upgrade of the master-betting web app (presentation layer) + subscriber/paywall scaffolding

Repo: /workspace/master-betting (local git only — commit locally, NEVER push). The live app runs on :8787 (pid ~428808) with a scheduler and a recorder (pid 103032). DO NOT kill/restart them. For previews run a second copy: `PORT=8788 SCHEDULER=0 RECORDER=0 python3 app.py` (check app.py for the exact env names that disable background work; make sure the preview copy starts no scheduler/recorder/network refresh threads), and stop it when you are done.

Read first: docs/ui/REDESIGN_SPEC.md (earlier spec + literal strings that tests assert — keep them), docs/PRODUCT_BRIEF.md, app.py page()/routing, ui_home.py, ui_top50.py, ui_unders.py, static/app.css, static/app.js, scripts/best20.py and data/lists/ (best20_*.json, props50_*, all100_*, alt50_*), the daily Kalshi plan/combo outputs, and how placed bets + grades are stored (find them; data/master.db tables like pick_log, list_snapshots, list_grades, bets/ledger).

## Hard rules
- Presentation only. Do NOT change model math, ranking, freezing, grading, or betting logic. Do NOT modify frozen lists (data/lists/*, list_snapshots rows) or real bet records/files. Read-only access to data.
- Never fabricate numbers: every number shown comes from an existing field/file/DB column; missing => "—".
- Stdlib only, no new pip deps, no CDN / web fonts, must work offline. Escape all feed/user text.
- Full test suite must pass: `python3 -m pytest -q` (and/or `python3 -m unittest discover -s tests -q`). Add tests for every new route (status 200, key strings, escaping, gating).
- Pages must render fast (<1.5 s on real DB); use cheap SQL/JSON + small in-process caches, no per-quote work on the home page.
- Commit locally in logical commits with clear messages.

## What the UI must surface (owner priorities)
1. Dabble Best 20 — main More/Less lines only, ranked by Honest %, from the frozen best20 list for the day (data/lists/best20_<date>.json / list:best20 snapshot). Show rank, player, team/game, stat, line, More/Less, Honest %, Model %, book %, gap, status chip (Pending/Hit/Miss/Push/Off board).
2. Kalshi soft legs / combo plans — Model % (now the live book-blend) with the pre-blend (model_incumbent) column next to it, ask price in ¢, gap, legs per combo, stake and payout in plain dollars.
3. Per-sport lists: Props 50 / All 100 / Alt 50 for NBA, NHL, NFL, MLB (tabs/segmented control).
4. Tracking: placed bets (open + settled, in plain dollars, P/L), graded results — hit rate vs expected (sum of Model %), calibration buckets (predicted vs actual, n), yesterday's record.
5. Line movement — where data exists (quote history in master.db), show open → current line/price with a small up/down indicator or sparkline (inline SVG, no libs).

## Design system (write docs/DESIGN.md documenting all of it)
- Mobile-first (390px baseline), he uses his phone a lot. Clean dark theme in the style of PrizePicks / Underdog / DraftKings / Robinhood: near-black bg, layered surfaces, one accent, green = hit/positive, red = miss/negative, amber = warning/check, purple = paper/unproven.
- CSS custom properties for colors, type scale (e.g. 12/14/16/20/24/32), spacing scale (4px grid), radii, shadows; tabular-nums on all numbers; system font stack.
- Components: pick card (player + team/opp + start time, stat + line, big More/Less pill, Model % with thin bar, book %, gap, status chip), KPI tiles, segmented control, filter chips, compact responsive tables (cards on mobile, table on desktop; or horizontally scrollable with sticky first col), status chips, empty states, skeleton-free fast HTML, bottom tab bar on mobile, left sidebar on desktop (≥900px), sticky sport nav (All / NBA / NHL / NFL / MLB) under the header.
- Home dashboard "/": today's best picks (top of Best 20 as cards), open bets (dollars at risk, potential payout), yesterday's record (W-L, hit rate vs expected, P/L $), tonight's slate summary, quick links to lists. Keep the old games grid at /games.
- Keep all existing pages and routes working (restyle them via the shared shell/CSS); keep existing JS ids/behaviors (slip, settings dialog, etc.).

## Subscriber product scaffolding (NO real Stripe, NO payments, NO secrets)
Owner plans to charge for picks via Stripe (incl. Link). One plan only: **$10/month** member subscription unlocks the picks. Free = preview.
- Public area, separate from private ops: `/landing` (or `/p/`) public landing page (hero, how it works, transparency: tracked record/calibration summary from real graded data, FAQ, responsible-gambling note 21+/1-800-GAMBLER), `/pricing` with the single $10/mo card (Free preview vs Member comparison), `/signin` page (email magic-link style form placeholder; it must not actually send email or create accounts — POST returns a "coming soon" state), `/account` placeholder.
- Public picks view `/p/picks`: free tier shows the top ~3 Best 20 picks fully and the rest blurred/locked behind a reusable paywall component (CTA "Unlock all picks — $10/mo"). Blurred rows must NOT contain the real hidden values in the HTML (render placeholders server-side, not CSS-only blur over real data).
- Entitlement hook: a single function (e.g. `ui_public.is_member(request)` / `entitlements.py`) that currently returns False unless a dev override (env `DEV_MEMBER=1` or a local-only cookie) — clearly marked TODO for Stripe. Checkout button posts to `/billing/checkout` which returns a placeholder page (no network). Stub `/billing/webhook` that returns 501 and documents the expected events.
- Private ops pages (bet tracking, Kalshi plans, ledger, lab, research, settings) must never be linked from or reachable by the public shell; put a clear boundary in code (e.g. PUBLIC_ROUTES allowlist + separate public layout) and note that before going public, private routes need auth. Do not expose Kalshi plans, bankroll, or placed bets on public pages.
- In docs/DESIGN.md add a "Monetization (Stripe) plan" section: Stripe Checkout (subscription mode, one Price $10/mo, Link enabled via automatic payment methods), Customer Portal for cancel/update, webhook events (checkout.session.completed, customer.subscription.created/updated/deleted, invoice.paid, invoice.payment_failed) with signature verification, a users/subscriptions table schema, auth (magic link/session cookies), entitlement checks, env vars needed (STRIPE_SECRET_KEY, STRIPE_WEBHOOK_SECRET, STRIPE_PRICE_ID, APP_BASE_URL), hosting requirements (public HTTPS host separate from the private ops box), legal/compliance to-dos (terms, gambling-advice disclaimers, state rules, refunds). Mark what needs the owner.

## Done when
- New shell + design system live across pages; home, Best 20/picks, Kalshi plans, sport lists, tracking, line movement, public landing/pricing/signin/p/picks pages render on :8788 with real data.
- docs/DESIGN.md written. Tests added and full suite green. Local commits made.
- Write research/loop_runs/design_2026-10-29/SUMMARY.md: what changed, routes, commit hashes, test result, anything that needs the owner.
