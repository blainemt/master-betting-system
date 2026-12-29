# PREREG: do sportsbooks lead Kalshi after scratches / lineup news? (written 2026-12-08 3:50 PM PT, before any analysis of this dataset)

Data: `shadow_quotes.db` (this folder). Kalshi quotes every ~60 s from T-3h to tip; book quotes (FanDuel, DraftKings, Pinnacle guest with `src_age`) every minute inside +-15 min release windows (`windows` table) plus a 20-min look-back buffer; releases in `news_events` (publish time only where `publish_quality` says so: NBA official PDF filename ET slot, ESPN injury item date; NHL scratches and snapshots.db news are detect-time only).

**Split (frozen now).** Nights are PT dates of tip.
- IN-SAMPLE / exploration: Dec 8 - Dec 14 (nights 1-7). Thresholds may be inspected here but not tuned after seeing OOS.
- **OUT-OF-SAMPLE holdout: Dec 15 - Dec 21 (nights 8-14).** Evaluated once, after Dec 21, with the parameters below. Every table is labelled IS or OOS.

**Event.** A release window with a linkable game moneyline (Kalshi game ticker matched to the book game by team name). Anchor = publish time if known and within 60 min of detection, else detection time.
**Move.** Devigged (two-way proportional) home win prob from FanDuel/DraftKings (Pinnacle only if `src_age`<=120 s). Book move time = first poll in [anchor-15m, anchor+15m] where it differs from the pre-anchor median by >= 1.5 probability points. Kalshi move time = same rule on Kalshi YES mid (>= 1.5 points). Lag = Kalshi_move - Book_move; "books lead" if lag > 0 and the book moved first. Resolution floor = actual median gap between polls (reported).
**Trade rule (primary).** At Book_move + 60 s, buy the Kalshi side the book moved toward at the ask; exit at the Kalshi bid at anchor + 15 min (or hold-to-tip bid if earlier). One contract. Kalshi fee per trade = ceil(0.07*P*(1-P)*100)/100 dollars with P = fill price in dollars, charged on entry and on exit. Net edge = (exit - entry) - fees. Contracts with ask-bid > 6 cents at entry are skipped (and counted).
**Primary test.** Mean net edge per contract in OOS > 0 with 95% block-bootstrap CI (blocks = games) excluding 0, and n_events_OOS >= 30. Secondary: median lag and share of events with Kalshi lagging by > 60 s. Subgroups (sport, NBA PDF vs ESPN vs NHL scratch source, star vs non-star) are exploratory and labelled as such; no multiplicity claims.
**Not allowed.** Changing thresholds after seeing OOS; dropping events without logging why; mixing IS and OOS in one headline number.
