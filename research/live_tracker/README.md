# Live slip tracker

Refresh the numbers:  `cd /workspace/master-betting && python3 research/live_tracker/compute.py`
(~35 s; read-only: Kalshi GET endpoints, ESPN public JSON, local slip/log files.)

Outputs `latest.json` (full rows + `page_slot`) and a compact `history/<ts>.json`.
`page_slot` is the value for the Page's routine slot named `tracker`:
`{updated, date, kalshi_staked, kalshi_payout, kalshi_ev, rows:[{name, platform, stake, payout, payout_x, legs, won, lost, open, unknown, hit, pre, status, partial, danger:[{leg,state,p,detail}], danger_total, note}]}`
(-1 means unknown / not applicable; hit and pre are percents; status is live|won|lost).

Page: "Live slip tracker: Kalshi parlays and Dabble slips" (canvas_id 11286dff-903b-40c2-a31d-e03b623fbe2c).
It currently shows an embedded snapshot (const SNAPSHOT). To make it refreshable in place with SetPageData,
create a webhook-triggered routine, then convert the page to `definePage({routines:{tracker:{routine:"<routine id>", instruction:..., output:<snapshot>}}})`
and read it with `page.routines.tracker.useQuery({select:(raw)=>raw as Slot})` inside `<Await>`; after that the routine only runs
compute.py and calls SetPageData(canvas_id, slot_id="tracker", value=latest.json["page_slot"]).


## Dabble entries (added Dec 8 2026, 5:30 PM PT)
- `dabble_entries.json` is the registry of real Dabble entries (entry ID, time, stake, payout, multiple, slip file, group). compute.py reads it; add new entries there. Entries on the same legs share a `group` (Dabble 2 PM A and B were each entered twice, the 7000x slip twice).
- Hedge rule (16 picks): 0..6 misses pay 10000x / 250x / 20x / 8x / 3x / 1x / 0.5x of the stake; 7+ misses pay nothing. Source: https://help.dabblefantasy.com/en/articles/12124973-payout-calculations-for-voided-or-adjusted-picks (table also in data/dabble_payouts.json).
- Per entry, a Poisson-binomial over the legs' current chances (won=1, lost=0, open=logged blend probability) gives P(k misses). `full_pct` = P(0 misses), `partial_pct` = P(1..6 misses), `any_pct` = both, `ev` = stake x sum P(k) x table[k] x (entry multiple / 10000). Partial tiers for entries whose multiple is not 10000x are an ESTIMATE (scaled table).
- A Dabble row is `lost` only after more misses than the table pays (7th miss for 16 picks); `won` once every leg is settled with a paying tier.
- Slot row extras (Dabble rows): entry_id, entered, mode, group, group_n, full, part, any, ev, misses, max_miss, tiers[{k,x,usd,p}], legs_unknown, legs_known, verified. Slot extras: dabble_staked, dabble_payout, dabble_ev, dabble_entries, dabble_unpriced, dabble_staked_priced, hedge_url. -1 means unknown. Duplicate entries in a group carry empty danger/tiers (the first entry holds them).
- Entries with no known legs (the 7000x slip, the 12-pick All-In football entry) are listed with no chance or EV; legs are never invented.

## Partial wins and settlement (added Dec 8 2026, 6:15 PM PT)
- Each Dabble row also has: `locked` (dollars paid if no more legs miss = tier for the misses so far), `locked_x`, `back` (chance the payout is at least the stake), `settled`, `tier_est` (true when the tiers are the standard table scaled by the entry's multiple, i.e. an estimate). Slot top level: `dabble_pnl_today`, `dabble_pnl_total`, `dabble_settled_entries`, `dabble_partial_wins`, `dabble_paid_entries`.
- Tier scaling: Dabble's help center (https://help.dabblefantasy.com/en/articles/12124973-payout-calculations-for-voided-or-adjusted-picks) publishes only the standard 16-pick Hedge table (10000 / 250 / 20 / 8 / 3 / 1 / 0.5x) and says adjusted picks, pushes, voids and correlation can change the multiplier shown in the betslip. It does not publish partial tiers for adjusted entries. So 10000x entries (C, D) use the standard table exactly; 300x, 500x and 7000x entries use the scaled estimate, labeled on the card.
- Settlement: an entry is settled when every leg is decided, or when its misses already exceed the paying tiers (7+). compute.py appends one row per settled entry to `research/dabble_tracking/results_ledger.csv` (append-only, never rewritten, no duplicate entry_id). Columns: entry_id, date, stake, mult, picks, misses, tier_x, payout, profit, hedge_tier_model, mode, settled_at_pt, source. The header's Dabble P&L (today and running) is the sum of `profit` in that ledger. Partial wins (payout > 0 with misses > 0) count as wins.

## Honest status fields (added Dec 8 2026, 9:35 PM PT)
Why: the Page said "100% chance to pay anything" on Dabble slips with a 0% chance to get the stake back, counted 14 alive / 0 busted while 13 Kalshi tickets and Dabble D had settled lost, and showed a $64,900 "if every leg hits" total on slips that already had misses.
- `bucket` on every row: `alive` (can still return its stake: Kalshi has no lost leg; Dabble stake-back chance >= 0.05%), `busted` (open, but can no longer return its stake, or a Kalshi leg already lost), `lost` / `even` / `won` (Dabble settled; paid below stake = lost, equal = even), `unknown` (Dabble legs not on record; never counted alive).
- `max_reach` on every row: the most still reachable given misses so far (Dabble `locked`, Kalshi payout unless a leg lost). `back` = chance to get at least the stake back (Kalshi: same as `hit`).
- `kalshi_settled()` reads Kalshi GET /portfolio/settlements for the day (PT) = the account's own record. Cost + fees vs revenue gives Kalshi P&L (Dec 8: 13 tickets, all lost, -$18.54). Missed legs are cached in `settled_cache.json` (settled results never change). Combo tickets resolve on the first miss, so the missed-leg list is "legs known to have missed", not every leg.
- Slot extras: `settled_kalshi[]`, `kalshi_settled_*`, `kalshi_pnl_today`, `day_pnl` (Kalshi settled + Dabble ledger), `n_alive`, `n_busted`, `n_settled_lost`, `n_settled_even`, `n_settled_won`, `n_unknown`, `dabble_open_*`, `dabble_max_reach`, `dabble_unknown_*`, `best_full`, `best_back`, `dabble_pnl_estimated`.
- Dabble P&L is partly an ESTIMATE: partial tiers for adjusted/500x/300x entries are the standard Hedge table scaled by the entry multiple. The Dabble betslip is the real number.
- Pregame chance is `None` (-1 in the slot) when any leg has no logged pregame probability; the old value of 100% for tickets with no log was meaningless.
- `price_prob`: when the yes bid is empty and the ask is 20c or less, use the last trade only if it sits between 0 and the ask, else half the ask. A stale last trade above the ask used to inflate the chance of a leg (e.g. De'Aaron Fox 3+ NO priced 77% against an ask of 8c).
- Live Kalshi chances are the product of live bid/ask midpoints, so they swing a lot in-game (WPDKSP read 10.29% at 9:08 PM and 2.23% at 9:12 PM from the same method). Both numbers were from this script; there is one source. Read them as live-priced estimates, not stable odds.

## Closed tickets, payout multiple, test output (added Dec 10 2026, 5:25 PM PT)
- Kalshi rows come from open positions plus today's tickets from the ledger / `data/real_bets/<mon><day>_*_receipt.json` / `accept_fill_reconstructed` rows. A ticket with no open position is a closed row: `won`/`lost` (Kalshi settlement record, shown in the settled table), `sold` (sell fill on record) or `closed` (nothing on record yet). Closed rows are in `latest.json` `rows` (`closed: true`, `closed_detail`, `pnl`) and in the slot as `settled_kalshi[]` and `sold_kalshi[]`; they never carry a live chance. Slot extras: `kalshi_sold_n`, `kalshi_closed_n`, `kalshi_sold_pnl` (sold P&L is included in `day_pnl`).
- `payout_x` on a Kalshi row = payout / (cost + fees) from the live position; -1 only when unknown.
- `LT_OUT=<dir>` writes latest.json, history/ and the settled cache to another folder (testing). Runs hold a lock in the output folder; `latest.json` is replaced atomically; a failed positions call or an empty run after a day with rows exits non-zero and leaves the last good files. `last.json` is written by the Page routine right after each run (it matched latest.json at 5:25 PM PT), not by compute.py. See IMPROVEMENTS.md.

## Adding future Dabble entries (added Dec 10 2026, 6:20 PM PT)
- `dabble_entries.json` now holds entries for several days. Give every new entry its own `"date": "YYYY-MM-DD"` (entries without one fall back to the top-level `"date"`). `compute.py` shows only the entries for the day it tracks, so a new day starts with no Dabble rows until that day's entries are added. Dec 8 entries stay in the file.
- Steps for a new day:
  1. Get the entries from Blaine's Dabble Pending screenshots: entry ID, placed time, mode (Hedge / All-In), picks, multiplier, stake, potential payout.
  2. Get the full legs only from a verified source: the slip delivered to him in chat, or a saved slip whose legs match every visible leg, side and line. If the screenshot differs from the delivered slip (e.g. Dec 10 500x: screenshot shows Matthew Tkachuk LESS 0.5 Points, delivered slip said Less 1.5), the screenshot of what he entered wins.
  3. Save the legs as `research/dabble_tracking/slips/<date>_entered_<tag>.json` with a `legs` list (player, team, league, stat, stat_label, line, side, short, event_id, p_est). Use the saved slip's blend p when the same leg is there, else the Dabble board no-vig, else a model probability; record the basis in `basis`.
  4. Append one object per entry to `entries` with `date`, `id`, `name`, `entered`, `mode`, `picks`, `stake`, `mult`, `payout`, `slip`, `visible`, `group`. Entries on the same legs share a `group` (duplicates are counted separately).
  5. If the legs can't be verified, set `"slip": null`: the entry is listed with what is known, labeled LEGS UNKNOWN, and shows no chance.
  6. Run `python3 research/live_tracker/compute.py`; `tracker_loop.sh` publishes to https://blainemt.github.io/betting-streamlit/ within about a minute.
- Check an older day without touching latest.json: `LT_OUT=/tmp/lt_check python3 research/live_tracker/compute.py --date 2026-12-08`.
