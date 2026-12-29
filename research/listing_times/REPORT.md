# When Kalshi lists new lines (and the best times to check)

**Date:** Wednesday, Nov 25, 2026, ~2:00 AM PT  
**Question:** When are the best times to check Kalshi for new lines, so we can bet early?  
**Answer up front:** Hourly 6 AM–11 PM PT is not enough. The two biggest listing waves fall outside that window.

## Recommended check times (PT)

| When | Why |
|---|---|
| **Hourly 4 AM–1 AM PT** (skip only 2–3 AM) | Covers every regular listing wave |
| **Every 15 minutes, 4–8 AM** | NHL player props usually appear 4–8 AM on game day (peak ~4–5 AM). They are **not** up the night before. |
| **Every 15 minutes, 8 PM–1 AM** | NBA props, NBA period markets, and many NBA spreads/totals list the night before, often **after 11 PM**. |

If we only add a few hours to the current 6 AM–11 PM hourly routine, add at least **4 AM, 5 AM, 12 AM, and 1 AM**.

A last run at 11:00 PM leaves everything listed from 11:01 PM to 5:59 AM sitting until 6 AM. Tonight that would have missed a lot of NBA assists/rebounds/PRA (many listed 12:05–1:06 AM PT) and would be late for NHL props that appear around 4–5 AM.

**NFL / NCAAF:** lines are usually already up 5–14 days early. Hourly during the day is enough; no late-night burst needed, except to catch weekend leftovers and midweek props that sometimes post in the evening.

**Combos:** Kalshi combos can be built once the legs exist. There is no separate “combo listing hour.” Check as soon as the legs are up. A few pre-built combo/SGP series exist, but they are rare.

---

## Typical listing time by sport (this season, official Kalshi `open_time`)

Times are America/Los_Angeles. “Hours early” is median hours before scheduled tip.

### NBA
- **Moneylines:** ~4 days early (median 98h). Often created around **4–5 PM PT**.
- **Spreads / totals / team totals:** about **the day before**, median ~26–27 hours early. Common hours: **3–7 PM**, and into the evening.
- **Player props (points, threes, assists, rebounds, PRA):** **night before**, median ~22 hours early. Peak hours: **8 PM–1 AM PT** (especially 9–11 PM, plus a large 12–1 AM wave). About 61% are “night before”; many of the rest hit 12–1 AM and count as early morning of game day.
- **Half / quarter lines:** also mostly **night before** (median ~22h), with some showing up the morning of.

Tonight’s examples (tip times PT): Miami–Philadelphia props listed Tue 7:06 PM; several 7–8 PM games had points/threes at 10–11 PM, but assists/rebounds/PRA at **12:46–1:06 AM**; Phoenix–Houston props listed **12:05–1:06 AM**.

### NHL
- **Moneylines:** typically **4–7 days** early (median ~7 days), often at **6 PM PT**.
- **Spreads / totals:** about **3 days** early (median ~73h), often at **6 PM PT**.
- **Team totals:** about **2 days** early (median ~49h), often at **6 PM PT**.
- **Player props (goals, points, saves):** **the morning of the game**, median **14.9 hours** early — almost a fixed slot. Peak hours: **4–8 AM PT**, with the mode at **4 AM**. They are not listed the night before.

As of 1:52 AM PT today, tonight’s NHL games already had moneylines / spreads / totals, and **zero player props** were up yet. Those should appear later this morning.

### NFL
- Almost everything is up **days ahead**, not the night before.
- **Moneylines:** ~12–14 days early (median ~304h), often **9 PM PT**.
- **Spreads / totals:** ~7 days early (median ~166h), often **3–6 PM PT**.
- **Player props:** ~4 days early (median ~105h), often **10 AM or 6 PM PT**.
- **Halves / quarters:** ~5 days early (median ~122h), often **10 AM or 2 PM PT**.

Example: GB@LAR tonight (Wed 5:00 PM PT / 8:00 PM ET) — moneyline listed Mon Nov 16 9:05 PM; spread/total Wed Nov 18 6:06 PM; props Sun Nov 22 6–7 PM; halves Mon Nov 23 9:35 PM. Those markets have been sitting for days. Thanksgiving (CHI–DET, PHI–DAL, KC–BUF) is the same pattern: already listed.

### NCAAB (men’s)
- **Moneylines:** ~4 days early (median ~98h), often **6 PM or noon PT**.
- **Spreads / totals:** **the day before**, median ~27 hours early. Common hours: **noon–6 PM PT** (especially 3 PM and 6 PM). Some late-night leftovers around midnight.
- Books are often **thin at first**. Live open markets: 0% met “spread ≤6¢ and size ≥10” in the first hour; only ~25% did after 6–12 hours. Wait for the book to tighten before sizing up.

### NCAAF
- Like the NFL, listed **well ahead** (median ~5–6 days; moneylines often ~2 weeks). Common hours: **noon, 3 PM, 6 PM, 9 AM PT**. No night-before rush.

### Alt rungs
Most rungs in the same event open together (11,213 events with one shared `open_time`). 7,317 events had at least one market with a later open — extra alts and some half/quarter lines get added after the first wave. Keep checking after the first listing, not just once.

---

## When the book becomes usable, and how much the price then moves

**Usable** here means a yes-bid/ask spread of 6¢ or less and an ask size of at least 10 contracts, measured on currently open Kalshi markets (public API, ~1:52 AM PT).

- **NBA props:** about half are usable in the **first hour** after they list (49%). That rises to ~75% by 1–3 hours and ~90% by 3–6 hours. So the first check should be immediate, then again 1–3 hours later if the first book was wide.
- **NFL markets already a day or more old:** usually already usable (85–96%).
- **NCAAB:** often wide and thin at open (see above).
- By the time our own recorder first sees a market, depth of 10+ is already there ~99% of the time. That is **not** the official open — it is after we started watching.

**Price movement (our ladder snapshots, Oct 21–Nov 25, last tradable mid before tip):**

These paths start when **we** first captured the market, which is later than official open for NFL and for NHL game lines (we often begin ~1 day out, sometimes less). They **are** close to official open for NBA spreads/totals and fairly close for NBA/NHL props.

| Market | Our first look (median hours before tip) | Median \|first mid − close mid\| | What’s left at T-6h | What’s left at T-2h |
|---|---|---|---|---|
| NBA player props | 14h | 2.5¢ (mean 5.5¢, p90 15¢) | 1.5¢ | 1¢ |
| NBA spreads | 21h | 2.0¢ (p90 9¢) | 0.5¢ | 0.5¢ |
| NBA totals | 21h | 2.5¢ (p90 14.5¢) | 1.0¢ | 0.5¢ |
| NHL props | 10h | 1.0¢ (p90 7.5¢) | 0.5¢ | 0.5¢ |
| NFL (from our first look) | 29h | 1.0¢ (p90 3.5¢) | 0.5¢ | 0.5¢ |

Plain English:

- On a typical market, the mid only moves a **couple of cents** after we first see it. The fat tail is what matters: 1 in 10 NBA props still moves 15¢, often on late news.
- Most of that typical move happens **early in the life of the line**, not in the last hour. From T-2h to tip the median remaining move is about 0.5–1¢.
- Betting early still matters because (1) you get the soft opening price, especially in the first 1–3 hours after a new NBA prop lists, and (2) NFL/NHL game lines have already been trading for days by the time a same-day look sees them — we cannot measure that early-week move in our recorder, and we should be on those markets when they first appear.
- The last 1–2 hours are for the **injury recheck and exit**, not for finding a new soft open.

---

## Is 6 AM–11 PM hourly enough?

**No**, not if the goal is to bet the open.

What it already covers well:

- Afternoon NCAAB spreads/totals (noon–6 PM)
- NBA moneylines (~4–5 PM, days early)
- NFL / NCAAF (already listed)
- The **start** of the NBA night-before wave (6–11 PM)

What it misses:

1. **NBA props after 11 PM through 1 AM** — a large, regular wave. Tonight: CHI–CHA assists/PRA at 1:06 AM; BKN–MIL and PHX–HOU props at 12:05–1:06 AM; SAC–GS at 11:45 PM (an 11:00 PM run would miss this too). Next check under the current schedule is 6 AM, 5–7 hours late, after a lot of the first-hour softness is gone.
2. **NHL props at 4–5 AM game day** — the main slot. A 6 AM first look is 1–2 hours late.
3. No 15-minute burst after a wave hits, which is when new books go from “listed but wide” to “usable.”

**Recommended cron (PT):**

```cron
# Hourly from 4 AM through 1 AM (skip 2–3 AM)
0 4-23,0-1 * * *

# Burst after the two listing waves
*/15 4-7,20-23,0-1 * * *
```

If two jobs are too heavy, keep hourly 4 AM–1 AM and add the 15-minute burst only 8 PM–1 AM and 4–8 AM.

---

## Data and caveats

**Used (read-only):**

- Kalshi public API (`https://api.elections.kalshi.com/trade-api/v2/events`) on Nov 25, 2026: official `created_time` / `open_time` / `occurrence_datetime`, plus live bid/ask/size for open markets. 18,523 game-tied events this season across NBA, NFL, NHL, NCAAF, NCAAB. Artifacts: `api_summary.json`, `current_slate.json`.
- `data/pm.db` Kalshi market metadata (snapshot Oct 21, 2026): earlier official open times, same patterns. Confirms NBA night-before clustering and NHL same-morning props. File: `pm_summary.json`.
- `data/snapshots.db` `kalshi_ladder_snapshot` (Oct 21–Nov 25): first time **we** saw a ticker, depth, and mid-price path to tip. 80,147 pregame paths. File: `price_paths.json`.
- `research/mass_search/data/k_legs.parquet` is a once-a-day (~11 AM) ask snapshot with time-to-start of about 1–9 hours. It cannot date listings.

**Not used as official list times:** recorder first-seen. The recorder’s scheduled slots are morning (after 8 AM), discovery, and T-6h / T-2h / T-60m / etc. First-seen is often when we started watching, not when Kalshi listed. NFL first-seen median was ~33 hours before tip; official open is 5–14 days earlier.

**College:** our recorder / `k_legs` / master events do not include NCAAF or NCAAB. Listing times for those sports come only from the public API.

**Do-not-touch honored:** no writes to the recorder, stall_watchdog, :8787 app, Codex forever2.sh / watchdog, mass_search daemon, or `*.box-store-snap-*` files. API calls were GET only (no orders).

