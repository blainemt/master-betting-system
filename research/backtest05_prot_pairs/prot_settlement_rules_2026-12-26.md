# Kalshi NBA Protected (*PROT) Settlement Rules — Snapshot (2026-12-26 PT)

- **Date read:** 2026-12-26 20:55 PT (`2026-12-27T04:55Z` UTC)
- **Source 1 (Live public API):** `https://api.elections.kalshi.com/trade-api/v2/markets` & `/series/{ticker}`
- **Source 2 (Official Contract Terms PDFs, archived locally in `rules/`):**
  - Protected (`*PROT`): `https://assets.kalshi.com/contract_terms/NBAPLAYERSTATCOVERED.pdf` (Product cert: `https://assets.kalshi.com/regulatory/product-certifications/NBAPLAYERSTATCOVERED.pdf`)
  - Regular (STD): `https://assets.kalshi.com/contract_terms/NBAPLAYERSTAT.pdf` (Product cert: `https://assets.kalshi.com/regulatory/product-certifications/NBAPLAYERSTAT.pdf`)
- **Settlement sources (both):** ESPN (`https://www.espn.com`), NBA (`https://www.nba.com`), NBA official box score / play-by-play hierarchical
- **Settlement timer:** `90s` on `*PROT` vs `60s` on regular `KXNBAPTS`

## 1. Active NBA `*PROT` Series Verified Open (Dec 26, 2026)

| Protected Series | Regular Twin | Stat | Sample Ticker Checked |
|---|---|---|---|
| `KXNBAPTSPROT` | `KXNBAPTS` | Points | `KXNBAPTSPROT-26DEC26MEMLAC-LACYNIEDERHAUSER14-15` |
| `KXNBAREBPROT` | `KXNBAREB` | Rebounds | `KXNBAREBPROT-26DEC26MEMLAC-LACYNIEDERHAUSER14-8` |
| `KXNBAASTPROT` | `KXNBAAST` | Assists | `KXNBAASTPROT-26DEC26MEMLAC-MEMZEDEY14-6` |
| `KXNBA3PTPROT` | `KXNBA3PT` | Made 3-pointers | `KXNBA3PTPROT-26DEC26MEMLAC-LACYNIEDERHAUSER14-4` |
| `KXNBAPRAPROT` | `KXNBAPRA` | Combined PTS+REB+AST | `KXNBAPRAPROT-26DEC26MEMLAC-MEMZEDEY14-25` |
| `KXNBABLKPROT` | (no regular twin in `recorder/kalshi_alt.py`) | Blocks | `KXNBABLKPROT-26DEC26MEMLAC-MEMZEDEY14-3` |
| `KXNBASTLPROT` | (no regular twin in `recorder/kalshi_alt.py`) | Steals | `KXNBASTLPROT-26DEC26MEMLAC-LACKSANDERS4-3` |

*(Checked empty / not open on Dec 26: `KXNBAPAPROT`, `KXNBAPRPROT`, `KXNBATOTPROT`, `KXNBADDPROT`, `KXNBADBLPROT`, `KXNBAPROTPTS`.)*

## 2. Verbatim `rules_secondary` — Protected (`*PROT`) vs Regular (`KXNBAPTS`)

### Protected (`*PROT`, live API verbatim from `KXNBAPTSPROT-26DEC26MEMLAC-LACYNIEDERHAUSER14-15`)
> Important Information: This Contract is designated as protected. If the individual player enters the game during the first half of the game but does not enter the game after the conclusion of the first half, including any overtime period, this Contract resolves to the fair price prior to the opening tip of the game unless the player records the required number of points, in which case this Contract settles based on actual statistics. If the player enters the game after the conclusion of the first half, this Contract settles based on actual statistics, regardless of first-half participation. Injury, an injury designation, or being ruled out is not required for protection.
>
> If the game is postponed but begins within 48 hours of its originally scheduled start time, the market will remain open and resolve based on the official final result. If the game is cancelled before tip-off or does not begin within that 48-hour window, all markets will resolve to a fair price.

*(All 7 live `*PROT` series share identical text, substituting only the stat word: `points`, `rebounds`, `assists`, `threes`, `combined points, rebounds and assists`, `blocks`, `steals`.)*

### Regular (STD, live API verbatim from `KXNBAPTS-26DEC26MEMLAC-LACBLOPEZ11-25`)
> Note: If a player is inactive, or active but never takes the court, the market settles to a fair price. Once a player enters the game the market settles based on the player's points recorded.
>
> Statistics are considered final as of Expiration. If the official stats are corrected after the game ends but before Expiration, the contract will settle on the corrected figures.
>
> If the game is postponed but begins within 48 hours of its originally scheduled start time, the market will remain open and resolve based on the official final result. If the game is cancelled before tip-off or does not begin within that 48-hour window, all markets will resolve to a fair price.

## 3. Verbatim Covered Settlement Clause (`NBAPLAYERSTATCOVERED.pdf`)

> Covered settlement: If <player> enters <NBA game> during the first half of <NBA game> but does not enter <NBA game> at any time after the conclusion of the first half of <NBA game> (including any overtime period), the Contract will resolve to the last fair price, as determined by the Exchange in its sole discretion, unless <stat> recorded by <player> in <NBA game> satisfies the Payout Criterion, in which case the Contract will settle based on actual statistics. For purposes of this provision, the last fair price is measured as of the time immediately prior to the opening tip-off of <NBA game>. If <player> enters <NBA game> at any time after the conclusion of the first half of <NBA game>, the Contract will settle based on actual statistics, regardless of whether <player> entered <NBA game> during the first half of <NBA game>. For purposes of this provision, <player> enters <NBA game> during a half or overtime period if <player> is on the court when play begins in that half or overtime period, or is admitted to <NBA game> as a substitute during that half or overtime period, in each case as described in the entry provisions above. The covered settlement provision applies only where play occurs after the conclusion of the first half of <NBA game>; otherwise, the Game Status and Cancellation provisions below govern. The Class consists only of Contracts in which <time period> spans the full duration of <NBA game> (including or excluding overtime) and <above/below/exactly/at least/at most/between> is “above” or “at least”.

## 4. Key Backtest 05 / Grading Implications

1. **Exact payoff asymmetry:** `*PROT` differs from STD in one exact event — player enters 1H, does NOT enter 2H/OT, and misses the threshold. In that event (and only if play occurs after 1H), `*PROT` resolves `scalar` at pre-tip fair price `p0` (YES recovers `p0`; NO *loses* `p0`). If the player hits the threshold in 1H, it settles YES (1.00) normally.
2. **Do NOT drop `scalar` as neutral void:** Any `result == "scalar"` triggered by the Covered Settlement clause is *conditional on missing* the threshold. Dropping it inflates `*PROT` YES hit rates. Backtest 05 must separate (a) true DNP / cancellation voids (refunds at pre-tip fair) from (b) Covered Settlement `scalar` outcomes (valued at exact `settlement_value`).
3. **No injury designation required:** Rotation/blowout benchings where a player plays 1H only and misses the line also trigger Covered Settlement.
4. **Fair price discretion:** "last fair price, as determined by the Exchange in its sole discretion ... measured as of the time immediately prior to the opening tip-off." Actual tip-off averages ~13 min after scheduled start (range 11.6–20.5 min on Dec 21–25).
