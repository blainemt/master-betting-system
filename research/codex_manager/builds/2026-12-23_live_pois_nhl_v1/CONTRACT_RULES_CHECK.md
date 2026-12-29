# Kalshi NHL Contract Rules Verification (Primary Sources)

Verified on **2026-12-23** (UTC-8 / PT) **prior to fitting or freezing `live_pois_nhl_v1`**, satisfying the mandatory condition in `research/live_game/PREREG_live_gauss_v1.md` item 2.

## 1. Official regulatory contract-terms PDFs (linked by Kalshi public `/trade-api/v2/series/*`)

| Series | Official PDF URL | SHA-256 |
|---|---|---|
| `KXNHLGAME` | `https://assets.kalshi.com/contract_terms/NHLWINNINGINPERIOD.pdf` | `4165c117d4d6274ae3133266c09040f4c85213925f84e4438adfa75ab2798121` |
| `KXNHLSPREAD` | `https://assets.kalshi.com/contract_terms/NHLSPREADS.pdf` | `1f787684172972fb04acda3305831afaa39aad4ab948955fa573761e7842cc8c` |
| `KXNHLTOTAL` | `https://assets.kalshi.com/contract_terms/NHLTOTALS.pdf` | `ce1279af4edeb44a64eaeb679833aebd825e9c1c0bf148e0400105446d0e82a6` |

### Exact clauses (full-game default `<time period>`)

- **Full duration (all three PDFs):**
  > "Unless otherwise specified, the full duration of `<NHL game>` comprises regulation, any overtime period, and any shootout."
  > "Postregulation play includes the shootout, and a `<time period>` consisting of the third period or of regulation ends at the end of regulation unless it expressly includes overtime or the shootout."

- **`KXNHLGAME` (`NHLWINNINGINPERIOD.pdf`, Additional Clarifications — Counting):**
  > "Where `<time period>` includes the shootout, the club that wins the shootout is credited with one (1) goal, consistent with the NHL's official final score (e.g., a game tied 2–2 after overtime and won in a shootout is recorded as 3–2). No other shootout attempt or result counts, and the shootout does not change the result of the third period, of regulation, or of any other `<time period>` that excludes it."

- **`KXNHLSPREAD` (`NHLSPREADS.pdf`, Additional Clarifications — Counting):**
  > "Where `<time period>` includes the shootout, the club that wins the shootout is credited with one (1) goal, consistent with the NHL's official final score (e.g., a game tied 2–2 after overtime and won in a shootout is recorded as 3–2, a differential of +1 for the winner and −1 for the other club). No other shootout attempt or result counts."

- **`KXNHLTOTAL` (`NHLTOTALS.pdf`, Additional Clarifications — Counting):**
  > "Where `<time period>` includes the shootout, the club that wins the shootout is credited with one (1) goal, consistent with the NHL's official final score (e.g., a game tied 2–2 after overtime and won in a shootout is recorded as 3–2, for 5 total goals). No other shootout attempt or result counts."

- **Settlement sources (all three series metadata):** NHL (`https://www.nhl.com`) and ESPN (`https://espn.com`).

## 2. Live API market text confirmation (`api.elections.kalshi.com/trade-api/v2/markets`, read-only metadata; no prices read)

- `KXNHLTOTAL` (`KXNHLTOTAL-26DEC22CGYDAL-12`) `rules_secondary`:
  > "Goals scored during overtime count as normal. If the game is decided by a shootout, the shootout result will be recorded as one goal awarded to the winning team."
- `KXNHLGAME` (`KXNHLGAME-26DEC29TORANA-TOR`) and `KXNHLSPREAD` (`KXNHLSPREAD-26DEC22LAMIN-LA8`) `rules_primary` / `rules_secondary` resolve on the official final result (consistent with the regulatory PDFs above).

## 3. Consequence for `live_pois_nhl_v1`

For full-game regular-season NHL contracts (`KXNHLGAME`, `KXNHLSPREAD`, `KXNHLTOTAL`):
- Regulation goals count normally.
- Sudden-death overtime goals count normally (ends immediately with +1 goal to the winning team).
- Shootout awards **exactly +1 goal** to the winning team (no other shootout attempts count).
- Therefore, **any game tied after regulation ends with exactly +1 total goal** awarded to the winning team: final score is either `(s + 1, s)` (home win, prob `p_home_ot_so`) or `(s, s + 1)` (away win, prob `1 - p_home_ot_so`).
- Full-game scope only. Period-specific / regulation-only contracts are out of scope for `live_pois_nhl_v1`.
