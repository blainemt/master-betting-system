# Dabble pricing audit — October 21, 2026

Inspected `data/master.db` read-only, `direct_feed_cache` saved NBA/NHL
sport-fixtures bodies, and `research/odds_samples/dabble_{nba,nhl}_joined.json`.
No network requests were made. Production DB was not modified.

## Encoding and evidence

Fixture `selections[].id` joins `prices[].selectionId`; `prices[].marketId`
identifies the market. `prices[].price` is a decimal odds quote, **not** a
1.0x DFS pick multiplier. Price records have id, fixtureId, selectionId,
marketId, price, created, updated. No explicit boost/shield or pick multiplier
is exposed in those saved price records. `market.isDfsAllowed` indicates
eligibility, not standard pricing. `isAllIn` likewise does not certify 1.0x.

Saved joined examples:

- Jalen Johnson assists 6.5: Over 1.84, Under 2.21; no-vig Over 54.57%.
- Michael Bunting shots 1.5: Over 2.42, Under 1.71; no-vig Under 58.60%.
- Later NHL cache prices for Bunting: Over 2.37, Under 1.74.
  Saved snapshots differ; use latest stored quotes, not mixed snapshots.

`feeds/parsers.py` converts decimal odds to rounded American odds before
storing `quotes.price`; e.g. 1.84 → -119, 2.21 → +121. Recovering decimal
odds from the DB introduces small rounding error. Standard picks cannot be
positively identified from an explicit multiplier flag in this feed.

## Probability and conservative entry policy

For decimal quotes d and opposite o, venue implied probability is
`(1/d) / (1/d + 1/o)`. If the opposite side is absent, use `1/d` and disallow
table pricing. Edge points = 100 × (final probability − venue implied);
relative edge = final / venue implied − 1. Entry break-even is a separate
quantity and must never replace the venue implied probability.

User-provided evidence from the [20,000x FAQ](https://help.dabblefantasy.com/en/articles/17182592-20-000x-payouts-faq)
states standard picks are 1.0x and shielded picks below 1.0x reduce payouts.
Previously saved research (`research/STRATEGY_CONCLUSIONS.md`) cites
[Boosts and Shields](https://help.dabblefantasy.com/en/articles/12007118-adjusted-picks-boosts-and-shields):
a 3-pick 6x example changes to 8.7x boosted or 2.7x shielded.
These establish adjustments, but do not establish a conversion from the
feed's decimal odds to pick multipliers or every Hedge miss-tier payout.
We therefore do **not** multiply the table by decimal odds, price/2, or an
invented adjustment formula.

Only a conservative **standard proxy** is admitted: both sides must exist,
both recovered decimals must be within 0.05 of 2.00 (rounding tolerance
0.000001), and no-vig probability within 0.02 of 0.50. This approximates
1.0x, near-even selections; it is not proof of the displayed pick multiplier.
All resulting table EVs remain conditional on actual standard 1.0x status.
Selections outside this filter (including unknown/manual pricing) get
`non-standard Dabble multiplier — payout unknown` and cannot enter the
builder's table-priced tickets. Direct `entry_ev` also returns unknown EV
for selections without standard eligibility. Lopsided goals Under 0.5
therefore no longer receive standard-table payouts.

## Sanity guard and reproduction

Net EV/$1 above +1.00 (+100%) adds `implausible — check pricing`, renders
in red in the builder, and is excluded from recommendations. Exactly
+100% is the boundary, not a trigger. Unknown pricing is also ineligible.

Reproduce offline:

```sh
cp data/master.db /tmp/mb_dab.db
MB_DB=/tmp/mb_dab.db SCHEDULER=0 python3 scripts/tonight_report.py
SCHEDULER=0 python3 -m unittest discover -s tests
```

The report uses a $500 assumed bankroll, $50 daily ceiling/default,
quarter-Kelly stake capped at $50, and stored NBA/NHL data. No refresh is
needed. Models, correlation assumptions, near-even proxy and snapshot age
limit these conditional research estimates.

## Partial hits and 16-pick Hedge (October 28 audit)

`data/dabble_payouts.json` is the saved Help Center table, not current in-app
verification. **Blaine must confirm payouts in the Dabble app before entry,
especially partial hits**, adjusted picks, and void reductions. The 16-pick
Hedge saved return multipliers (including stake) are:

| Hits | Misses | Saved return |
|---|---|---|
| 16 | 0 | 10,000x |
| 15 | 1 | 250x |
| 14 | 2 | 20x |
| 13 | 3 | 8x |
| 12 | 4 | 3x |
| 11 | 5 | 1x |
| 10 | 6 | 0.5x |

Lower hit counts return zero under this saved table. Current official table
remains unverified. The UI labels missing sizes **PLACEHOLDER — payout unknown**;
it must not show a missing entire table as a $0 payout. An omitted miss tier
within a known table is zero. Ticket estimates read the JSON through the shared
payout loader; the $50,000 entry cap can reduce the displayed return multiplier.

## Daily ticket builder

`/picks?tickets=1&book=Dabble&mode=hedge&size=16` (also 10, 12,
and smaller supported sizes) shows the saved table's multipliers and gross
returns for the selected stake, capped at $50,000. Missing tables display
unknown payout and EV. Blaine must confirm partial-hit multipliers in the
Dabble app before entry; saved tables do not establish current app pricing.

Ticket mode applies `parlay_rules.admit` and player/game correlation caps.
The admission table shows each candidate's Model %, admit/fail status, and
exclusion reasons. These conservative rules require Kalshi ask evidence and
confirmed prop lineup evidence even for Dabble candidates. Missing evidence
can leave no fillable ticket; the builder does not fabricate ask evidence or
pad tickets with rejected legs. Joint hit chance and EV remain unknown when
no complete ticket is available. Singles candidate generation is unchanged.


### Blaine confirmation blocker

Blaine must confirm the full **16-pick Hedge partial-hit table** in the Dabble app,
including 0–6 misses, lower-hit zero-return tiers, adjusted picks, same-game
reductions and void handling. The existing JSON numbers are saved source data,
not Blaine-confirmed current app prices. UI notices mark this verification status
PLACEHOLDER. Unsupported sizes remain PLACEHOLDER / payout unknown / EV unknown;
no legacy demonstration multipliers are substituted. No new multipliers were
added during this audit. Omitted misses in a known saved table remain zero under
that saved table only; verify in app before treating them as current payouts.
