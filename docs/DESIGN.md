# Master Betting — design system & product UI (v4, Oct 29 2026)

Presentation layer only. Every number comes from a frozen list, plan JSON, real-bet record, or SQLite column;
missing values render as "—". No CDN, no web fonts, no JS framework: server-rendered HTML + `static/app.css`
(v4 layer is appended at the end of the file and overrides earlier layers) + the existing `static/app.js`.

References: PrizePicks / Underdog (pick cards with a single big More/Less pill), DraftKings "My Bets"
(open vs settled list with status chips), Robinhood (KPI tiles, one accent, green/red for P/L).
The Mobbin connector requires a paid Mobbin plan, so no screens were pulled from it this round.

## Tokens (CSS custom properties in `:root`)
| Group | Tokens |
|---|---|
| Surfaces | `--bg #07090e` · `--surface #0f131c` · `--surface2 #161b27` · `--surface3 #1d2433` · `--line #222a3a` |
| Text | `--tx #eef1f7` · `--mu #8b94a7` |
| Accent | `--ac #5b8cff` (links, primary buttons, meters) · `--kal #a78bfa` (paper / Kalshi) |
| Semantic | `--ok #22c58b` hit / positive · `--bad #ff5a6a` miss / negative · `--warn #f5b942` live / check · `--less #38bdf8` Less pill · `--more #22c58b` More pill |
| Type scale | `--t-xs 11` · `--t-sm 12` · `--t-md 14` (body) · `--t-lg 16` · `--t-xl 20` · `--t-2xl 24` · `--t-3xl 32` px. System font stack; all numbers `tabular-nums`. |
| Spacing (4px grid) | `--s1 4` · `--s2 8` · `--s3 12` · `--s4 16` · `--s5 24` · `--s6 32` |
| Radius / depth | `--r-sm 8` · `--r 12` · `--r-lg 16` · `--shadow` (hairline top highlight + soft drop) |

## Layout
- **Mobile first (390px).** Sticky top bar, bottom tab bar: Home · Best 20 · Lists · Tracking · More (sheet).
- **Desktop ≥ 900px.** Fixed 220px left sidebar (same items, then research pages), content max 1280px.
- **Sport nav** (`ui_kit.sport_nav`): sticky chip row All / NBA / NHL / NFL / MLB with counts; hides sports with 0 rows.
- **Segmented control** (`ui_kit.segmented`): switch lists (Best 20 / Slip 2) or books (line moves).

## Components (`ui_kit.py`)
| Component | Helper | Notes |
|---|---|---|
| Pick card | `pick_card(row, rank, locked=False)` | rank badge, player, sport · game · start PT, status chip; stat + line + More/Less pill; 4 stat cells: primary % with meter (Honest), Model, Book (no-vig), Gap pts (green/red). `locked=True` renders placeholders only. |
| Status chip | `chip(status)` | Pending (blue) · Live (amber pulse) · Hit (green) · Miss/Lost (red) · Push/Void/Graded (grey) · Off board / Not graded (amber) |
| Side pill | `side_pill(sel)` | Less = cyan, More = green; YES/NO for Kalshi |
| Meter | `meter(p)` | ≥80% green, 65–80% blue, <65% amber |
| KPI tile | `kpi(label, value, sub, tone)` | `pos`/`neg` tone colors the value |
| Data table | `table(heads, rows, num)` | `.dtable`; horizontal scroll with sticky first column on phones; right-aligned numeric columns |
| Sparkline | `sparkline(values)` | inline SVG, green if up, red if down |
| Calibration chart | `ui_product.calib_svg(buckets)` | predicted vs actual, dot size ∝ √n, dashed diagonal = perfect |
| Paywall | `ui_public.paywall(hidden)` | gradient fade over locked cards + single CTA "Start with a $1 first week" |

## Pages
Private (owner ops — `page()` shell, sidebar/bottom nav):
| Route | Module | Content |
|---|---|---|
| `/` | `ui_home` + `ui_product.dashboard_block` | Today's best picks (top 6 Best 20 cards, swipeable on phone), open bets ($ in / $ to win), yesterday's list record, yesterday's bet P/L, quick links; then the existing slate/research sections |
| `/best20` | `ui_product.best20_view` | Frozen Dabble Best 20 (or `?list=slip2`), cards ranked by Honest %, sport filter, graded record vs expected |
| `/kalshi` | `ui_product.kalshi_view` | Today's plan soft legs: Model % (live book-blend) next to Pre-blend (`model_incumbent`), ask ¢, gap, status; combo plan cards; placed Kalshi combos |
| `/track` | `ui_product.track_view` | Placed bets (Dabble + Kalshi) in dollars with legs hit, P/L and status; graded lists hit rate vs expected; calibration chart + table |
| `/moves` | `ui_product.line_moves` | Today's prop line moves per book (open → now, ▲/▼, sparkline), 120 s cache |
| `/top50`, `/picks`, `/lab`, … | unchanged | restyled by the shared CSS |

Public (subscriber product — `ui_public.shell`, **no private nav, no slip, no settings, no placed bets**):
`/landing`, `/pricing`, `/signin`, `/account`, `/p/picks`, `POST /billing/checkout`, `/billing/webhook` (501).
Allowlist lives in `entitlements.PUBLIC_ROUTES`.

## Monetization (Stripe) plan — placeholders only
Free: top 3 picks/day plus the public record. Paid: Founding member $9.99/month
(price locked while subscribed) or Annual $99/year. Both start with a **$1 first week**,
then convert to the selected recurring plan. No checkout, Stripe calls, accounts or charging
are implemented. `is_member` remains the DEV_MEMBER=1 local development override only.

Owner setup, after legal review: create two recurring Stripe Prices: USD 9.99/month founding
and USD 99/year annual. Keep an existing subscriber on the founding Price id to preserve
the price while subscribed; any future increase must use a new Price id for new customers.
Intro implementation options: Checkout `subscription_data.trial_period_days=7` with a
one-time $1 line item (a paid introduction, not a free trial), or a $1 first-period coupon
with an explicitly configured seven-day introductory schedule. Validate invoice timing,
renewal disclosure and cancellation behavior before launch. A normal monthly coupon alone
does not create a seven-day period. Keep this work as documentation until billing is authorized.
Future verified webhooks, signed sessions, magic links, separate subscription storage and
customer portal are still required. Never trust browser-supplied membership flags.

## Subscriber extension (2026-10-29)
- `/pricing`: Free, Founding monthly, Annual; $1 introductory week. `/account`, landing
  and paywall describe the same placeholder offer.
- `/record`: every row from `list:best20`, frozen version 1, read-only master.db.
  `created_at` is publication time; `list_grades.idx` is zero-based. Missing grades are Pending.
  Start <= publication is marked “not pregame”; missing timing is marked unknown.
  Both are excluded from W-L, expected probability and calibration. Pushes are visible but
  excluded from hit rate. Expected = mean Honest probability for graded win/loss picks;
  a missing probability makes expected unavailable, rather than treating it as zero.
  Day/sport summaries and 10-point Honest buckets include all eligible wins and losses.
- `/p/parlays`: source is **only today's `research/plans/plan_<PT date>.json` combo_* entries**.
  No yesterday fallback and no real-bet files are merged. Generated plan entries are the
  published signal source for this presentation. Non-members receive no legs. Members see
  player, strike/description and our Model %. No exchange quotes, asks, prices, multipliers
  or payouts are serialized. The private `/kalshi` view is unchanged.
  Exact event slug patterns could not be verified against Kalshi pages; links intentionally
  use `https://kalshi.com/markets/<lowercase series ticker>` derived from the event/market
  ticker prefix. Users select the game/leg there. No trading or member credentials.
- Owner-only `/share/pick.png?rank=N`, `/share/top.png`, `/share/receipt.png?date=YYYY-MM-DD`:
  1200×675; current PT day's frozen v1 picks (no stale fallback), receipt includes W-L losses,
  pending and pushes; late publications excluded from W-L. Explicit `.svg` equivalents.
  Chrome rasterization has a 20-second timeout, Chrome’s automatic ephemeral headless profile and content-hash
  cache under `/tmp/master-betting-share`; unavailable/failed Chrome returns SVG content.
  These routes are **excluded from PUBLIC_ROUTES** and require owner authentication at the
  deployment boundary, just like `/best20`. No new owner auth is implemented here.
- `/terms`, `/privacy`, `/refunds`, `/responsible`: clearly marked drafts for lawyer review,
  not in effect. All public shells include 21+, information-only, past-performance and
  1-800-GAMBLER disclosures and the four legal links. No testimonials or earnings claims.

Public hosting must enforce PUBLIC_ROUTES and protect all private operations, including
share images. Owner work before launch: legal review, actual authentication, billing integration,
verification of Kalshi series navigation and publication process for plan signals.

## Rules for new UI
- Use the helpers above; don't hand-roll colors — use tokens.
- Never fabricate numbers; label paper/unproven values; escape all feed/user text (`ui_kit.E`).
- Every new route gets a test in `tests/test_ui_design.py` (status, key strings, escaping, gating).
