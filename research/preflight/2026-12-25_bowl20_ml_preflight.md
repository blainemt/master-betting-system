# Pre-Flight — BOWL20_ML (20-leg NCAAF bowl all-moneyline parlay)

- Written: 2026-12-25T22:45:02-08:00 (PT, -08:00), BEFORE placement
- Blaine order ref: t2970u (Dec 25 2026 10:41 PM PT): "Then put $1 on the all ml parlay"
- Ticket: BOWL20_ML; stake $1.00 all-in; protected_picks: false; placer: bet-placer
- Card type: owner-specified 20-leg all-ML bowl card. Legs are Blaine's exact picks, not model-selected. Most legs are priced 0.52-0.77, below the usual 80% leg floor; placed because Blaine explicitly ordered this exact card.
- :8787 health: GET / -> 200, GET /status -> 200 (live tracker webapp, server.py). /health -> 404 (no such route).
- Cash balance before: <redacted>
- Pre-existing open RFQs (NOT ours, will not be touched): 3 RFQs on NBA 2-leg combo KXMVECROSSCATEGORY-S20267QTESKJDKDNHBDIZ-7PK2V2QYI created 10:08 PM PT. Concurrent worker BP-74 (BOWL20_SPREAD80) is placing separately.
- Fair multiple (product of live YES asks): 6421.35x; joint ask prob 0.00015573
- Fair multiple (product of mids): 7645.14x
- Quote acceptance: best valid quote accepted if net payout on $1 >= 300x (abort only if no quotes or < 300x), per --best-effort-fill owner order. Realistic expectation shown to Blaine ~$1,500-$2,500.

| # | Event | Leg | Ticker | Side | Status | YES bid | YES ask | Mid |
|---|---|---|---|---|---|---|---|---|
| 1 | 26DEC26ILLUNC | North Carolina wins | `KXNCAAFGAME-26DEC26ILLUNC-UNC` | yes | active | 0.72 | 0.73 | 0.725 |
| 2 | 26DEC26JMUPITT | James Madison wins | `KXNCAAFGAME-26DEC26JMUPITT-JMU` | yes | active | 0.71 | 0.72 | 0.715 |
| 3 | 26DEC26MINNUCF | UCF wins | `KXNCAAFGAME-26DEC26MINNUCF-UCF` | yes | active | 0.62 | 0.63 | 0.625 |
| 4 | 26DEC26MRSHCMU | Marshall wins | `KXNCAAFGAME-26DEC26MRSHCMU-MRSH` | yes | active | 0.62 | 0.63 | 0.625 |
| 5 | 26DEC26UVANW | Northwestern wins | `KXNCAAFGAME-26DEC26UVANW-NW` | yes | active | 0.57 | 0.58 | 0.575 |
| 6 | 26DEC28ARMYVT | Virginia Tech wins | `KXNCAAFGAME-26DEC28ARMYVT-VT` | yes | active | 0.53 | 0.54 | 0.535 |
| 7 | 26DEC28DUKEARIZ | Arizona wins | `KXNCAAFGAME-26DEC28DUKEARIZ-ARIZ` | yes | active | 0.66 | 0.67 | 0.665 |
| 8 | 26DEC29ECUSCAR | South Carolina wins | `KXNCAAFGAME-26DEC29ECUSCAR-SCAR` | yes | active | 0.84 | 0.85 | 0.845 |
| 9 | 26DEC29HOUORE | Oregon wins | `KXNCAAFGAME-26DEC29HOUORE-ORE` | yes | active | 0.59 | 0.60 | 0.595 |
| 10 | 26DEC29OKSTCLEM | Clemson wins | `KXNCAAFGAME-26DEC29OKSTCLEM-CLEM` | yes | active | 0.54 | 0.56 | 0.550 |
| 11 | 26DEC30LOUAUB | Auburn wins | `KXNCAAFGAME-26DEC30LOUAUB-AUB` | yes | active | 0.73 | 0.74 | 0.735 |
| 12 | 26DEC30MIAUTAH | Miami (FL) wins | `KXNCAAFGAME-26DEC30MIAUTAH-MIA` | yes | active | 0.51 | 0.52 | 0.515 |
| 13 | 26DEC30PSUUK | Kentucky wins | `KXNCAAFGAME-26DEC30PSUUK-UK` | yes | active | 0.61 | 0.62 | 0.615 |
| 14 | 26DEC31BAYMIZZ | Missouri wins | `KXNCAAFGAME-26DEC31BAYMIZZ-MIZZ` | yes | active | 0.59 | 0.60 | 0.595 |
| 15 | 26DEC31FLANEB | Florida wins | `KXNCAAFGAME-26DEC31FLANEB-FLA` | yes | active | 0.58 | 0.59 | 0.585 |
| 16 | 26DEC31SMUUCLA | UCLA wins | `KXNCAAFGAME-26DEC31SMUUCLA-UCLA` | yes | active | 0.66 | 0.67 | 0.665 |
| 17 | 26DEC31USCMISS | USC wins | `KXNCAAFGAME-26DEC31USCMISS-USC` | yes | active | 0.52 | 0.53 | 0.525 |
| 18 | 27JAN01BYUUGA | Georgia wins | `KXNCAAFGAME-27JAN01BYUUGA-UGA` | yes | active | 0.86 | 0.87 | 0.865 |
| 19 | 27JAN01IOWAND | Notre Dame wins | `KXNCAAFGAME-27JAN01IOWAND-ND` | yes | active | 0.76 | 0.77 | 0.765 |
| 20 | 27JAN01TEXWAKE | Texas wins | `KXNCAAFGAME-27JAN01TEXWAKE-TEX` | yes | active | 0.60 | 0.62 | 0.610 |
