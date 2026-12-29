# Free odds integration plan

Scope: read-only, keyless sources identified in research/FREE_ODDS_SOURCES.md.
This is an integration plan based on the saved audit, not a new availability test.
No paid API, login source, account action or Odds API call is part of this plan.

1. Begin with ESPN dated scoreboards and event odds for NBA/NHL/NFL game context,
   and Kalshi's documented public market/orderbook reads. ESPN is an undocumented
   secondary source, not a prop feed or independent book vote. Kalshi contracts
   retain Yes/No bid/ask, fees, depth and explicit >= versus > settlement semantics.
2. Prototype fixture-only adapters for the audited DraftKings sportscontent JSON,
   Bovada coupon JSON, Pinnacle guest matchup + straight-market joins, Dabble US
   competition/fixture/details, and Underdog's over_under_lines board. These answered
   in the audit; sustained availability and permission for recurring collection are
   unestablished. Verify applicable data terms before enabling scheduled adapters.
   FanDuel's public frontend key route is excluded from the initial keyless rollout.
3. Cache raw immutable responses by source, captured UTC and content SHA-256 under
   data/raw/free_odds/. Normalize source IDs, event/player/team IDs, period,
   threshold/operator, side, decimal price, jurisdiction, provider update time,
   capture/first-seen time, settlement/void/OT rules and parser version. Unknown
   publication time stays null. Keep unpriced/suspended rows in coverage reports.
4. Join players through audited source-ID mappings; quarantine ambiguous names,
   mismatched dates, periods, ladders and combos. Pair same-book complementary
   outcomes only at identical contracts; omit destination from reference consensus.
   Deduplicate ESPN's book observations against the direct book's observations.
   DFS thresholds need their payout version; indicative prices are not sportsbook odds.
5. Replay saved odds_samples fixtures offline. Test schema drift, suspension,
   missing sides, integer pushes, >= thresholds, cursor pagination, duplicate books,
   clock skew, corrections, empty boards, stale timestamps and ID collisions.
   Compare paired thresholds and prices with the executable destination before use.
6. Start sequentially, at three snapshots per event lifecycle, honoring cache TTL,
   Retry-After and exponential backoff. This is a proposed request budget, not a
   published anonymous quota. Stop on blocks; no proxy or login bypass. Preserve
   response timestamps, quote age, nonempty market coverage and failures.
7. Paper-forward evaluation must pass the point-in-time ledger and matched-contract
   score/CLV gates before claims of market superiority. Missing sides or settlement
   rules remain unavailable. No promotion from retrospective pseudo-line scores.

Exclude Action Network automation (terms/robots restriction), PrizePicks (403),
Caesars/theScore (no verified free feed), and stale SBR rows. HTML pages without
verified current priced contracts are not fallback production feeds. Review source
permission, storage and redistribution terms before any recurring integration.
