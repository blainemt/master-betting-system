# Best Picks Site — Competitive Analysis & Product Roadmap

_Prepared Dec 23, 2026 (PT). Research only: zero live betting wiring. All stakes, prices and P&L in plain dollars. Prices are the monthly list prices shown by each vendor or an independent 2026 review (Oct–Dec 2026); they change often and should be re-checked before any public comparison._

## 1. Competitive landscape

| App / site | Monthly price | Best feature | Biggest weakness |
|---|---|---|---|
| Outlier | $19.99 Premium / $29.99 Premium+ / $79.99 Pro + React Live (yearly $16.67–$30/mo) | Polished prop research, trends, injuries, AI line breakdown; Pro adds +EV, arb, middles | Research tool, not curated picks; AI analysis metered by tokens; user does the work |
| OddsJam | $199.99/mo pre-match EV & arb; $499.99/mo live | Sharp-book +EV scanner; betslip handoff; in-app trade on Kalshi/Polymarket | Expensive; built for 20+ bets/day volume; feed noise; line-shopping edge, not game modeling |
| Action Network PRO | $24.99/mo web ($14.99/wk, $119.99/yr); app tiers up to $29.99 | Projections, money %, system picks, fast alerts | Sportsbook affiliate revenue conflict; short 30-day pick records; billing/refund and grading complaints |
| Pikkit | Free tracker; Pro $29.99/mo or $199.99/yr | BookSync auto bet tracking, social follow/copy, live tracking | Tracked records can be bulk-hidden by league/date/stake (documented), so social proof is gameable; not a model |
| Props.cash | ~<redacted>/mo | Color-coded hit-rate charts, deep prop filters | Backward-looking hit rates, no calibrated forward probabilities or causal post-mortems |
| BettingPros | PLUS $29.99/mo ($119.99/yr); ELITE $49.99/mo ($199.99/yr) | Full board picks on every prop, Bet Rating, projections | Scores/ratings instead of calibrated probabilities; heavy affiliate ecosystem |
| DubClub | Set per capper: e.g. $15/wk, $44.99/mo, $69/mo | Marketplace of cappers, tail picks, sweat games | Quality varies by capper; records often self-reported or short; hype pricing |
| Juice Reel | Seller subscriptions weekly (e.g. from ~$3.85–$38.46/wk); AI bot $24.99/wk | Sportsbook-verified seller profit/ROI with public history incl. losses | Marketplace of individuals; weekly billing adds up; no unified model or pick explanations |
| BettorEdge | Free (Premium tier exists) | P2P exchange with copy & fade, leaderboards | An exchange, not a picks product; liquidity depends on other users |
| Sharp App | Free Legacy; Core $69.99/mo ($399.99/yr) | +EV/arb tools, Discord community | Pricey tools; user still filters many alerts |
| Dimers | Pro $29.99/mo ($199.99/yr) | Model win probabilities and best bets | Model probabilities not backed by a fill-price verified ledger |
| Linemate | ~$14.99/mo ($59.99/yr) | Trends, hit rates, trending plays | Trend-based, not predictive; little accountability for results |
| CopySlip (copy hub) | Free (as listed) | One tap turns a slip screenshot/X post into Kalshi, Polymarket, DraftKings, FanDuel copy buttons | Pure plumbing; no picks, no verification |

**Cross-cutting complaints:** cherry-picked or deletable records; sportsbook affiliate bias; stale lines between alert and bet; hundreds of noisy alerts; ratings/hit rates instead of calibrated probabilities; no explanation of *why* a pick hit or missed; weak mobile-web/Safari experiences for tool-heavy sites.

## 2. Unfair advantages to beat every competitor

1. **Immutable, verified track record.** Every published pick is timestamped and locked before game time, with the real fill price, stake in dollars, result, and closing-line value (CLV). Nothing can be hidden or deleted; losses stay public. Beats Pikkit's hide-able sync, DubClub's self-reported records, and Action's short windows.
2. **Zero sportsbook affiliate conflict.** Subscription revenue only; no incentive to push volume or a partner book. Say so plainly on the pricing page.
3. **Full-board nightly hit/miss causal attribution.** Every line on the board is tracked nightly and graded with a structured reason (minutes, blowout, matchup, teammate out, line move), feeding the continuous-learning model. Competitors show hit-rate charts; we show why.
4. **Calibrated multi-family simulator probabilities.** Publish a model % per pick alongside the book's implied %, with a public calibration chart (picks we call 90% should hit ~90%).
5. **Curated daily "Top X Picks."** A short, high-conviction board (e.g. Top 5 / Top 10) instead of 500 alerts.
6. **One-tap betslip copying** to Kalshi, FanDuel, DraftKings, PrizePicks, etc., with a live line-freshness check: if the line moved past our threshold, the button warns or swaps to the best book.
7. **Safari-first PWA.** Fast, installable to the iPhone home screen, no app-store cut, designed for phone-first use.

## 3. Phased build roadmap

**Phase 1 — Personal Safari Command Center + Verified Ledger**
- Hosted HTTPS web app that opens cleanly in iPhone Safari; installable PWA (manifest, icons, offline shell).
- Verified ledger: every ticket/leg with posted price, fill price, stake ($), payout, result, CLV, timestamp hash; public-ready export.
- Live tickets + research queue views; nightly full-board grading job with causal hit/miss tags.

**Phase 2 — Daily "Top X Picks" Engine + One-Tap Multi-Book Deep Links**
- Daily Top X board: pick, model %, book implied %, edge, confidence grade, one-line reason, stake guidance in dollars.
- Deep-link buttons: Kalshi market/slip link, FanDuel/DraftKings add-to-betslip links (via book deep-link params or a deep-link provider), PrizePicks/others where supported; fallback to the event page.
- Freshness check at tap time: re-fetch current price, show "still +EV" / "line moved".
- Public results page: yesterday's Top X graded automatically.

**Phase 3 — Auth + Stripe Monthly Subscriptions + Tiered Access**
- Sign-in (email magic link / Apple sign-in), Stripe Checkout + Customer Portal, webhooks to grant/revoke entitlements.
- Tier gating, free delayed/past-results view, 21+ age gate, responsible-gambling footer, cancel-anytime.

**Phase 4 — Kalshi API Copy-Betting + Subscriber Personalization & Bankroll Sizing**
- Start with deep-link copy (no keys). Then optional: subscriber connects their own Kalshi API key (encrypted, trade-only scope) and confirms each order; subscriber sets a dollar stake per pick or % of bankroll, with daily dollar loss limits.
- Personalization: favorite sports/books/state, notification timing, risk profile.

**Phase 5 — Retention/Growth Moat**
- Live Sweat Mode (live scores, leg status, projected payout).
- Verified ROI receipts (shareable cards with fill prices and CLV).
- Referral loop (free month for both), weekly transparency report, calibration leaderboard vs competitors.

## 4. Pricing & monetization

| Tier | Price | Includes |
|---|---|---|
| Free | $0 | Yesterday's graded Top X results, full verified ledger, calibration chart (the trust hook) |
| Picks | $19.99/mo or $149/yr (~$12.42/mo) | Daily Top X picks, model %, reasons, one-tap deep links |
| Pro | $39.99/mo or $299/yr (~$24.92/mo) | Everything, plus full board, causal post-mortems, CLV, live sweat mode, alerts |
| Copy / Elite | $79.99/mo or $599/yr (~$49.92/mo) | Everything, plus Kalshi copy-betting with personal dollar sizing and bankroll limits |

Positioning: cheaper than OddsJam ($199.99+) and Sharp App ($69.99), in line with Outlier/BettingPros/Dimers ($20–$50), justified by a verified record instead of volume. Annual = ~2 months free. Founding-member discount for early subscribers.

## 5. Legal & compliance guardrails

- Sell **information** (educational picks/analysis), not bets. Deep links hand the user to the licensed operator, who takes the wager.
- **Never hold or move subscriber funds** — that risks money-transmitter licensing. Kalshi copy-betting must use the subscriber's own account/keys, with explicit confirmation per order (or clear opt-in), and their own dollar limits.
- Respect each sportsbook's and Kalshi's terms for API use and deep links; no scraping behind logins.
- Geo/age gating (21+ where required), state availability notices, responsible-gambling messaging (1-800-GAMBLER).
- Marketing claims must match the verified ledger: no "guaranteed" language; show losses.
- Get a legal review before launching paid subscriptions or any API copy-betting.

## Sources
Outlier review (Bet Hero, Dec 16 2026); OddsJam review (arbledger, Oct 2026); Action Network PRO review (handicapperwatchdog, Nov 2026); Pikkit review (OddsToolkit, Dec 16 2026); Props.cash comparisons (betsmart); BettingPros plans (support.bettingpros.com); DubClub capper pages; Juice Reel review/marketplace; Sharp App review (Bet Hero, Dec 16 2026); Dimers vs BettingPros (betsmart); Linemate pricing (LineGoat, PickFinder); BettorEdge features; CopySlip; SharpAPI / The Odds API deep-link docs; sportsbooks.ag fake-record analyses.
