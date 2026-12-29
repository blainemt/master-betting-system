# Book-lead analysis v3 (ALL); PRIMARY section = v2 logic unchanged generated 2026-12-23T17:44:06 PT

events=129 skipped={'book_no_move': 1125, 'no_book_quotes': 114, 'dup_window_same_anchor': 1784, 'sparse_kalshi': 174, 'no_entry_exit': 51} unmapped_codes={}

- **IS team-linked (PRIMARY)** n=34 games=15 mean net/contract after fees -0.0503 (95% game-block bootstrap -0.0524..-0.0479); median lag Kalshi-after-book -47.0s (n=12); share Kalshi lag>60s 2/12
- **IS no-team window (exploratory)** n=14 games=10 mean net/contract after fees -0.0550 (95% game-block bootstrap -0.0643..-0.0492); median lag Kalshi-after-book -72s (n=5); share Kalshi lag>60s 1/5
- **OOS team-linked (PRIMARY)** n=47 games=18 mean net/contract after fees -0.0491 (95% game-block bootstrap -0.0524..-0.0447); median lag Kalshi-after-book -12s (n=21); share Kalshi lag>60s 4/21
- **OOS no-team window (exploratory)** n=34 games=12 mean net/contract after fees -0.0479 (95% game-block bootstrap -0.0513..-0.0437); median lag Kalshi-after-book -73.0s (n=10); share Kalshi lag>60s 2/10

| split | linked | night | game | book | book_move | lag_s | entry | exit | net |
|---|---|---|---|---|---|---|---|---|---|
| IS | True | 2026-12-08 | KXNHLGAME-26DEC08COLSTL | draftkings | 0.0152 | None | 0.52 | 0.51 | -0.050 |
| IS | False | 2026-12-10 | KXNBAGAME-26DEC10NOPBKN | fanduel | -0.0668 | None | 0.51 | 0.50 | -0.050 |
| IS | True | 2026-12-10 | KXNBAGAME-26DEC10NOPBKN | pinnacle | 0.0911 | None | 0.49 | 0.47 | -0.060 |
| IS | True | 2026-12-10 | KXNBAGAME-26DEC10CLEMIA | draftkings | -0.0242 | 107 | 0.53 | 0.54 | -0.030 |
| IS | False | 2026-12-10 | KXNBAGAME-26DEC10NOPBKN | fanduel | -0.0435 | None | 0.53 | 0.52 | -0.050 |
| IS | False | 2026-12-10 | KXNBAGAME-26DEC10CLEMIA | draftkings | -0.0297 | -134 | 0.55 | 0.49 | -0.100 |
| IS | False | 2026-12-10 | KXNBAGAME-26DEC10PORDAL | draftkings | 0.0207 | None | 0.55 | 0.53 | -0.060 |
| IS | True | 2026-12-10 | KXNBAGAME-26DEC10CLEMIA | draftkings | -0.0206 | -14 | 0.55 | 0.51 | -0.080 |
| IS | True | 2026-12-10 | KXNBAGAME-26DEC10CLEMIA | fanduel | -0.0341 | -560 | 0.57 | 0.55 | -0.060 |
| IS | True | 2026-12-10 | KXNBAGAME-26DEC10CLEMIA | fanduel | -0.0341 | -80 | 0.57 | 0.55 | -0.060 |
| IS | True | 2026-12-10 | KXNBAGAME-26DEC10NOPBKN | fanduel | -0.0985 | None | 0.53 | 0.52 | -0.050 |
| IS | True | 2026-12-10 | KXNBAGAME-26DEC10NOPBKN | pinnacle | -0.0493 | None | 0.53 | 0.52 | -0.050 |
| IS | True | 2026-12-10 | KXNBAGAME-26DEC10NOPBKN | fanduel | -0.0985 | None | 0.53 | 0.52 | -0.050 |
| IS | True | 2026-12-10 | KXNBAGAME-26DEC10NOPBKN | fanduel | -0.0985 | None | 0.53 | 0.52 | -0.050 |
| IS | True | 2026-12-10 | KXNHLGAME-26DEC10ANAMTL | draftkings | -0.0283 | 147 | 0.63 | 0.64 | -0.030 |
| IS | True | 2026-12-10 | KXNHLGAME-26DEC10NSHVAN | fanduel | -0.0183 | None | 0.31 | 0.30 | -0.050 |
| IS | False | 2026-12-10 | KXNBAGAME-26DEC10UTALAL | draftkings | 0.0229 | None | 0.69 | 0.68 | -0.050 |
| IS | True | 2026-12-11 | KXNHLGAME-26DEC11LASJ | fanduel | 0.1503 | None | 0.53 | 0.52 | -0.050 |
| IS | True | 2026-12-12 | KXNHLGAME-26DEC12WPGMIN | pinnacle | -0.0209 | None | 0.36 | 0.35 | -0.050 |
| IS | True | 2026-12-12 | KXNHLGAME-26DEC12WPGMIN | pinnacle | -0.0209 | None | 0.36 | 0.35 | -0.050 |
| IS | True | 2026-12-12 | KXNHLGAME-26DEC12WPGMIN | fanduel | -0.0201 | None | 0.37 | 0.36 | -0.050 |
| IS | False | 2026-12-12 | KXNHLGAME-26DEC12VGKTOR | fanduel | 0.1142 | None | 0.45 | 0.44 | -0.050 |
| IS | False | 2026-12-12 | KXNBAGAME-26DEC12CHAWAS | fanduel | 0.0154 | None | 0.53 | 0.52 | -0.050 |
| IS | True | 2026-12-12 | KXNBAGAME-26DEC12CHAWAS | fanduel | 0.0153 | None | 0.53 | 0.52 | -0.050 |
| IS | True | 2026-12-12 | KXNBAGAME-26DEC12ORLPHI | fanduel | 0.0217 | None | 0.46 | 0.45 | -0.050 |
| IS | True | 2026-12-12 | KXNBAGAME-26DEC12ORLPHI | fanduel | 0.0217 | None | 0.46 | 0.45 | -0.050 |
| IS | False | 2026-12-12 | KXNBAGAME-26DEC12ORLPHI | fanduel | 0.0217 | None | 0.46 | 0.45 | -0.050 |
| IS | True | 2026-12-12 | KXNHLGAME-26DEC12VGKTOR | fanduel | 0.1142 | None | 0.45 | 0.44 | -0.050 |
| IS | True | 2026-12-12 | KXNBAGAME-26DEC12MINPHX | draftkings | -0.0171 | -303 | 0.49 | 0.48 | -0.050 |
| IS | True | 2026-12-12 | KXNBAGAME-26DEC12MINPHX | draftkings | -0.0171 | -303 | 0.49 | 0.48 | -0.050 |
| IS | True | 2026-12-12 | KXNBAGAME-26DEC12MINPHX | draftkings | -0.0171 | -303 | 0.49 | 0.48 | -0.050 |
| IS | True | 2026-12-12 | KXNBAGAME-26DEC12MINPHX | draftkings | -0.0171 | None | 0.49 | 0.48 | -0.050 |
| IS | True | 2026-12-12 | KXNBAGAME-26DEC12MINPHX | draftkings | -0.0171 | None | 0.49 | 0.48 | -0.050 |
| IS | True | 2026-12-12 | KXNBAGAME-26DEC12MINPHX | draftkings | -0.0171 | None | 0.49 | 0.48 | -0.050 |
| IS | True | 2026-12-13 | KXNBAGAME-26DEC13BOSBKN | fanduel | 0.019 | None | 0.27 | 0.26 | -0.050 |
| IS | False | 2026-12-13 | KXNBAGAME-26DEC13BOSBKN | fanduel | 0.0195 | -72 | 0.31 | 0.29 | -0.060 |
| IS | False | 2026-12-13 | KXNBAGAME-26DEC13DETIND | draftkings | -0.025 | None | 0.54 | 0.53 | -0.050 |
| IS | False | 2026-12-13 | KXNBAGAME-26DEC13BOSBKN | fanduel | 0.0195 | -72 | 0.31 | 0.29 | -0.060 |
| IS | False | 2026-12-13 | KXNBAGAME-26DEC13DETIND | draftkings | -0.025 | None | 0.54 | 0.53 | -0.050 |
| IS | True | 2026-12-13 | KXNBAGAME-26DEC13TOROKC | fanduel | -0.0206 | -131 | 0.39 | 0.38 | -0.050 |
| IS | True | 2026-12-13 | KXNBAGAME-26DEC13BOSBKN | draftkings | -0.0191 | None | 0.72 | 0.71 | -0.050 |
| IS | True | 2026-12-13 | KXNBAGAME-26DEC13TOROKC | draftkings | -0.0169 | None | 0.41 | 0.40 | -0.050 |
| IS | True | 2026-12-13 | KXNBAGAME-26DEC13TOROKC | fanduel | -0.0161 | None | 0.40 | 0.40 | -0.040 |
| IS | True | 2026-12-13 | KXNBAGAME-26DEC13DETIND | fanduel | 0.0568 | -10 | 0.51 | 0.50 | -0.050 |
| IS | True | 2026-12-13 | KXNBAGAME-26DEC13DETIND | fanduel | 0.0517 | -13 | 0.51 | 0.50 | -0.050 |
| IS | False | 2026-12-13 | KXNBAGAME-26DEC13LACSAS | draftkings | 0.0159 | 304 | 0.31 | 0.30 | -0.050 |
| IS | False | 2026-12-13 | KXNBAGAME-26DEC13LACSAS | fanduel | -0.0629 | -124 | 0.77 | 0.77 | -0.040 |
| IS | True | 2026-12-13 | KXNBAGAME-26DEC13LACSAS | fanduel | -0.0542 | -4 | 0.80 | 0.79 | -0.050 |
| OOS | True | 2026-12-16 | KXNBAGAME-26DEC16GSWIND | fanduel | -0.0497 | -191 | 0.66 | 0.65 | -0.050 |
| OOS | True | 2026-12-16 | KXNBAGAME-26DEC16GSWIND | fanduel | -0.0497 | -13 | 0.66 | 0.64 | -0.060 |
| OOS | False | 2026-12-16 | KXNBAGAME-26DEC16GSWIND | fanduel | 0.0178 | None | 0.36 | 0.35 | -0.050 |
| OOS | False | 2026-12-16 | KXNBAGAME-26DEC16DALBKN | fanduel | -0.2213 | None | 0.63 | 0.62 | -0.050 |
| OOS | True | 2026-12-16 | KXNBAGAME-26DEC16DALBKN | fanduel | -0.1106 | None | 0.63 | 0.62 | -0.050 |
| OOS | False | 2026-12-16 | KXNBAGAME-26DEC16DALBKN | fanduel | -0.1106 | None | 0.63 | 0.62 | -0.050 |
| OOS | False | 2026-12-16 | KXNBAGAME-26DEC16DALBKN | fanduel | -0.1106 | None | 0.63 | 0.62 | -0.050 |
| OOS | False | 2026-12-16 | KXNBAGAME-26DEC16GSWIND | fanduel | -0.0486 | -73 | 0.68 | 0.67 | -0.050 |
| OOS | False | 2026-12-16 | KXNBAGAME-26DEC16DALBKN | fanduel | -0.1106 | None | 0.63 | 0.62 | -0.050 |
| OOS | False | 2026-12-16 | KXNBAGAME-26DEC16GSWIND | fanduel | -0.0486 | -73 | 0.68 | 0.69 | -0.030 |
| OOS | False | 2026-12-16 | KXNBAGAME-26DEC16DALBKN | fanduel | -0.1106 | None | 0.63 | 0.62 | -0.050 |
| OOS | False | 2026-12-16 | KXNBAGAME-26DEC16GSWIND | fanduel | -0.0486 | -73 | 0.68 | 0.69 | -0.030 |
| OOS | False | 2026-12-16 | KXNBAGAME-26DEC16DALBKN | fanduel | -0.1106 | None | 0.63 | 0.62 | -0.050 |
| OOS | False | 2026-12-16 | KXNBAGAME-26DEC16GSWIND | fanduel | -0.0486 | -73 | 0.68 | 0.69 | -0.030 |
| OOS | False | 2026-12-16 | KXNBAGAME-26DEC16DALBKN | fanduel | -0.1106 | None | 0.63 | 0.62 | -0.050 |
| OOS | True | 2026-12-16 | KXNBAGAME-26DEC16GSWIND | fanduel | -0.0486 | -12 | 0.70 | 0.69 | -0.050 |
| OOS | True | 2026-12-16 | KXNBAGAME-26DEC16LACCHA | pinnacle | 0.0223 | None | 0.60 | 0.59 | -0.050 |
| OOS | True | 2026-12-16 | KXNBAGAME-26DEC16SASTOR | fanduel | 0.063 | -60 | 0.50 | 0.49 | -0.050 |
| OOS | True | 2026-12-16 | KXNBAGAME-26DEC16SASTOR | fanduel | 0.063 | -60 | 0.50 | 0.49 | -0.050 |
| OOS | True | 2026-12-16 | KXNBAGAME-26DEC16DALBKN | draftkings | -0.2208 | None | 0.63 | 0.62 | -0.050 |
| OOS | True | 2026-12-16 | KXNBAGAME-26DEC16SASTOR | fanduel | 0.0287 | -12 | 0.53 | 0.51 | -0.060 |
| OOS | True | 2026-12-16 | KXNBAGAME-26DEC16DALBKN | pinnacle | -0.1152 | None | 0.63 | 0.62 | -0.050 |
| OOS | True | 2026-12-16 | KXNBAGAME-26DEC16SASTOR | fanduel | 0.0556 | 60 | 0.53 | 0.51 | -0.060 |
| OOS | True | 2026-12-16 | KXNBAGAME-26DEC16GSWIND | fanduel | -0.0235 | None | 0.69 | 0.68 | -0.050 |
| OOS | True | 2026-12-16 | KXNBAGAME-26DEC16GSWIND | fanduel | 0.019 | None | 0.32 | 0.31 | -0.050 |
| OOS | True | 2026-12-16 | KXNBAGAME-26DEC16DALBKN | fanduel | -0.1106 | None | 0.64 | 0.63 | -0.050 |
| OOS | True | 2026-12-16 | KXNBAGAME-26DEC16WASBOS | fanduel | -0.0288 | -73 | 0.20 | 0.19 | -0.050 |
| OOS | True | 2026-12-16 | KXNBAGAME-26DEC16SASTOR | draftkings | 0.0187 | None | 0.54 | 0.53 | -0.050 |
| OOS | True | 2026-12-16 | KXNBAGAME-26DEC16GSWIND | fanduel | 0.019 | None | 0.32 | 0.31 | -0.050 |
| OOS | True | 2026-12-16 | KXNBAGAME-26DEC16WASBOS | fanduel | -0.0245 | -13 | 0.20 | 0.19 | -0.050 |
| OOS | True | 2026-12-16 | KXNBAGAME-26DEC16GSWIND | fanduel | 0.019 | None | 0.32 | 0.31 | -0.050 |
| OOS | True | 2026-12-16 | KXNBAGAME-26DEC16WASBOS | draftkings | -0.016 | None | 0.20 | 0.19 | -0.050 |
| OOS | True | 2026-12-16 | KXNBAGAME-26DEC16DALBKN | fanduel | -0.1106 | None | 0.64 | 0.62 | -0.060 |
| OOS | False | 2026-12-16 | KXNBAGAME-26DEC16LALMIN | fanduel | 0.0176 | None | 0.47 | 0.46 | -0.050 |
| OOS | False | 2026-12-16 | KXNBAGAME-26DEC16DALBKN | fanduel | -0.1093 | None | 0.64 | 0.63 | -0.050 |
| OOS | True | 2026-12-16 | KXNBAGAME-26DEC16LALMIN | fanduel | 0.0338 | -66 | 0.51 | 0.50 | -0.050 |
| OOS | True | 2026-12-16 | KXNBAGAME-26DEC16MILHOU | fanduel | 0.0169 | None | 0.89 | 0.88 | -0.030 |
| OOS | True | 2026-12-16 | KXNBAGAME-26DEC16MILHOU | fanduel | 0.0169 | None | 0.89 | 0.88 | -0.030 |
| OOS | True | 2026-12-16 | KXNBAGAME-26DEC16LALMIN | fanduel | -0.0423 | None | 0.50 | 0.49 | -0.050 |
| OOS | False | 2026-12-16 | KXNBAGAME-26DEC16LALMIN | fanduel | 0.0154 | None | 0.52 | 0.51 | -0.050 |
| OOS | False | 2026-12-16 | KXNBAGAME-26DEC16LALMIN | fanduel | 0.0154 | None | 0.52 | 0.51 | -0.050 |
| OOS | False | 2026-12-17 | KXNBAGAME-26DEC17DALPHI | draftkings | 0.0153 | None | 0.28 | 0.26 | -0.060 |
| OOS | True | 2026-12-17 | KXNBAGAME-26DEC17DALPHI | draftkings | 0.0165 | None | 0.27 | 0.27 | -0.040 |
| OOS | True | 2026-12-18 | KXNBAGAME-26DEC18NYKWAS | fanduel | 0.0428 | -53 | 0.73 | 0.73 | -0.040 |
| OOS | False | 2026-12-18 | KXNBAGAME-26DEC18LACMIA | fanduel | 0.0157 | None | 0.22 | 0.21 | -0.050 |
| OOS | True | 2026-12-18 | KXNBAGAME-26DEC18LACMIA | fanduel | 0.0157 | None | 0.22 | 0.21 | -0.050 |
| OOS | False | 2026-12-18 | KXNBAGAME-26DEC18NYKWAS | draftkings | 0.0533 | 367 | 0.74 | 0.75 | -0.030 |
| OOS | False | 2026-12-18 | KXNBAGAME-26DEC18LACMIA | fanduel | 0.0157 | None | 0.22 | 0.21 | -0.050 |
| OOS | True | 2026-12-18 | KXNBAGAME-26DEC18NYKWAS | draftkings | 0.0533 | 399 | 0.74 | 0.75 | -0.030 |
| OOS | True | 2026-12-18 | KXNBAGAME-26DEC18NYKWAS | fanduel | 0.0428 | -12 | 0.74 | 0.75 | -0.030 |
| OOS | False | 2026-12-18 | KXNBAGAME-26DEC18LACMIA | fanduel | 0.0157 | None | 0.22 | 0.21 | -0.050 |
| OOS | True | 2026-12-18 | KXNBAGAME-26DEC18PHXMIL | fanduel | 0.0273 | None | 0.33 | 0.32 | -0.050 |
| OOS | False | 2026-12-18 | KXNBAGAME-26DEC18GSWTOR | draftkings | 0.0241 | -129 | 0.61 | 0.60 | -0.050 |
| OOS | False | 2026-12-18 | KXNBAGAME-26DEC18PHXMIL | fanduel | 0.0273 | None | 0.33 | 0.32 | -0.050 |
| OOS | True | 2026-12-18 | KXNBAGAME-26DEC18GSWTOR | draftkings | 0.0157 | None | 0.61 | 0.58 | -0.070 |
| OOS | True | 2026-12-18 | KXNHLGAME-26DEC18SEAPIT | draftkings | -0.0217 | -24 | 0.39 | 0.38 | -0.050 |
| OOS | True | 2026-12-18 | KXNBAGAME-26DEC18PHXMIL | fanduel | -0.0369 | -5 | 0.72 | 0.70 | -0.060 |
| OOS | False | 2026-12-18 | KXNBAGAME-26DEC18ORLBKN | draftkings | -0.0156 | None | 0.59 | 0.57 | -0.060 |
| OOS | False | 2026-12-18 | KXNBAGAME-26DEC18LALMIN | draftkings | 0.0416 | -67 | 0.50 | 0.48 | -0.060 |
| OOS | True | 2026-12-18 | KXNBAGAME-26DEC18PHXMIL | fanduel | -0.0369 | -5 | 0.72 | 0.70 | -0.060 |
| OOS | True | 2026-12-18 | KXNBAGAME-26DEC18LALMIN | fanduel | 0.0392 | -7 | 0.49 | 0.48 | -0.050 |
| OOS | False | 2026-12-18 | KXNBAGAME-26DEC18LACMIA | pinnacle | 0.0151 | -384 | 0.23 | 0.22 | -0.050 |
| OOS | True | 2026-12-21 | KXNBAGAME-26DEC21PORBKN | fanduel | -0.2 | None | 0.75 | 0.74 | -0.050 |
| OOS | True | 2026-12-21 | KXNBAGAME-26DEC21PORBKN | fanduel | -0.2 | None | 0.76 | 0.74 | -0.060 |
| OOS | False | 2026-12-21 | KXNBAGAME-26DEC21PORBKN | fanduel | 0.1 | None | 0.26 | 0.25 | -0.050 |
| OOS | False | 2026-12-21 | KXNBAGAME-26DEC21PORBKN | fanduel | -0.1 | None | 0.75 | 0.74 | -0.050 |
| OOS | False | 2026-12-21 | KXNBAGAME-26DEC21PORBKN | fanduel | -0.1 | None | 0.75 | 0.74 | -0.050 |
| OOS | True | 2026-12-21 | KXNBAGAME-26DEC21PORBKN | fanduel | 0.1 | 363 | 0.25 | 0.23 | -0.060 |
| OOS | True | 2026-12-21 | KXNBAGAME-26DEC21PORBKN | fanduel | -0.2225 | None | 0.77 | 0.76 | -0.050 |
| OOS | True | 2026-12-21 | KXNBAGAME-26DEC21NYKCLE | fanduel | 0.0171 | -91 | 0.54 | 0.54 | -0.040 |
| OOS | False | 2026-12-21 | KXNBAGAME-26DEC21NYKCLE | fanduel | 0.0171 | -91 | 0.54 | 0.54 | -0.040 |
| OOS | False | 2026-12-21 | KXNBAGAME-26DEC21PORBKN | fanduel | 0.1066 | None | 0.24 | 0.23 | -0.050 |
| OOS | False | 2026-12-21 | KXNBAGAME-26DEC21NYKCLE | draftkings | 0.0176 | 591 | 0.55 | 0.55 | -0.040 |
| OOS | False | 2026-12-21 | KXNBAGAME-26DEC21PORBKN | fanduel | 0.1066 | None | 0.24 | 0.23 | -0.050 |
| OOS | True | 2026-12-21 | KXNBAGAME-26DEC21NYKCLE | draftkings | 0.0176 | None | 0.55 | 0.55 | -0.040 |
| OOS | True | 2026-12-21 | KXNBAGAME-26DEC21NYKCLE | draftkings | 0.0176 | 410 | 0.55 | 0.55 | -0.040 |
| OOS | False | 2026-12-21 | KXNBAGAME-26DEC21PORBKN | fanduel | 0.1037 | None | 0.25 | 0.24 | -0.050 |
| OOS | True | 2026-12-21 | KXNBAGAME-26DEC21PORBKN | fanduel | 0.1095 | None | 0.25 | 0.24 | -0.050 |
| OOS | True | 2026-12-21 | KXNBAGAME-26DEC21PORBKN | fanduel | 0.0163 | None | 0.25 | 0.23 | -0.060 |
| OOS | True | 2026-12-21 | KXNBAGAME-26DEC21MEMNOP | fanduel | -0.0161 | 547 | 0.39 | 0.39 | -0.040 |
| OOS | True | 2026-12-21 | KXNBAGAME-26DEC21MILSAS | fanduel | -0.0164 | None | 0.83 | 0.82 | -0.040 |

## SECONDARY family (spread + total, scored separately; never pooled with PRIMARY)

events=85 skipped={'spread:no_open_quote': 367, 'total:no_open_quote': 369, 'spread:no_kalshi_strikes': 54, 'spread:book_no_move': 1049, 'total:book_no_move': 1021, 'spread:dup_window_same_anchor': 1784, 'total:dup_window_same_anchor': 1784, 'spread:book_points_mismatch': 38, 'total:book_points_mismatch': 86, 'total:no_entry_exit': 14, 'spread:no_book_quotes': 10, 'total:no_book_quotes': 10, 'total:no_kalshi_strikes': 51, 'spread:no_entry_exit': 20, 'spread:sparse_kalshi': 8, 'total:sparse_kalshi': 4}

- **IS team-linked SECONDARY (spread+total)** n=31 games=15 mean net/contract after fees -0.0481 (95% game-block bootstrap -0.0494..-0.0462); median lag Kalshi-after-book -17.0s (n=16); share Kalshi lag>60s 1/16
  - spread only (exploratory breakdown): n=18 games=11 mean net/contract after fees -0.0472 (95% game-block bootstrap -0.0495..-0.0445); median lag Kalshi-after-book -4s (n=9); share Kalshi lag>60s 1/9
  - total only (exploratory breakdown): n=13 games=9 mean net/contract after fees -0.0492 (95% game-block bootstrap -0.0500..-0.0477); median lag Kalshi-after-book -17s (n=7); share Kalshi lag>60s 0/7
- **IS no-team window SECONDARY (exploratory)** n=9 games=6 mean net/contract after fees -0.0478 (95% game-block bootstrap -0.0500..-0.0450); median lag Kalshi-after-book -505.0s (n=2); share Kalshi lag>60s 0/2
  - spread only (exploratory breakdown): n=4 games=3 mean net/contract after fees -0.0500 (95% game-block bootstrap -0.0500..-0.0500); median lag Kalshi-after-book -505.0s (n=2); share Kalshi lag>60s 0/2
  - total only (exploratory breakdown): n=5 games=3 mean net/contract after fees -0.0460 (95% game-block bootstrap -0.0500..-0.0433); median lag Kalshi-after-book Nones (n=0); share Kalshi lag>60s 0/0
- **OOS team-linked SECONDARY (spread+total)** n=34 games=17 mean net/contract after fees -0.0468 (95% game-block bootstrap -0.0504..-0.0437); median lag Kalshi-after-book -90.0s (n=22); share Kalshi lag>60s 4/22
  - spread only (exploratory breakdown): n=21 games=14 mean net/contract after fees -0.0481 (95% game-block bootstrap -0.0528..-0.0430); median lag Kalshi-after-book -364s (n=13); share Kalshi lag>60s 2/13
  - total only (exploratory breakdown): n=13 games=8 mean net/contract after fees -0.0446 (95% game-block bootstrap -0.0492..-0.0400); median lag Kalshi-after-book -6s (n=9); share Kalshi lag>60s 2/9
- **OOS no-team window SECONDARY (exploratory)** n=11 games=9 mean net/contract after fees -0.0509 (95% game-block bootstrap -0.0540..-0.0480); median lag Kalshi-after-book -69.0s (n=8); share Kalshi lag>60s 3/8
  - spread only (exploratory breakdown): n=4 games=4 mean net/contract after fees -0.0500 (95% game-block bootstrap -0.0500..-0.0500); median lag Kalshi-after-book -125s (n=3); share Kalshi lag>60s 0/3
  - total only (exploratory breakdown): n=7 games=7 mean net/contract after fees -0.0514 (95% game-block bootstrap -0.0557..-0.0471); median lag Kalshi-after-book 109s (n=5); share Kalshi lag>60s 3/5

| split | linked | night | fam | game | ticker | points | book | book_move | lag_s | entry | exit | net |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| IS | True | 2026-12-08 | spread | KXNBAGAME-26DEC08SASMEM | KXNBASPREAD-26DEC08SASMEM-SAS10 | 9.5 | fanduel | -0.0195 | None | 0.49 | 0.49 | -0.040 |
| IS | True | 2026-12-10 | spread | KXNBAGAME-26DEC10NOPBKN | KXNBASPREAD-26DEC10NOPBKN-NOP2 | 1.5 | pinnacle | 0.0193 | None | 0.51 | 0.50 | -0.050 |
| IS | False | 2026-12-10 | spread | KXNBAGAME-26DEC10INDWAS | KXNBASPREAD-26DEC10INDWAS-IND6 | 5.5 | draftkings | -0.0217 | None | 0.49 | 0.48 | -0.050 |
| IS | False | 2026-12-10 | spread | KXNBAGAME-26DEC10PORDAL | KXNBASPREAD-26DEC10PORDAL-DAL2 | 1.5 | fanduel | 0.0195 | None | 0.52 | 0.51 | -0.050 |
| IS | True | 2026-12-10 | spread | KXNBAGAME-26DEC10INDWAS | KXNBASPREAD-26DEC10INDWAS-IND6 | 5.5 | draftkings | -0.0217 | None | 0.49 | 0.48 | -0.050 |
| IS | True | 2026-12-10 | total | KXNBAGAME-26DEC10NOPBKN | KXNBATOTAL-26DEC10NOPBKN-229 | 228.5 | pinnacle | -0.0191 | -17 | 0.52 | 0.51 | -0.050 |
| IS | True | 2026-12-10 | total | KXNBAGAME-26DEC10CLEMIA | KXNBATOTAL-26DEC10CLEMIA-236 | 235.5 | fanduel | 0.0152 | -484 | 0.48 | 0.48 | -0.040 |
| IS | True | 2026-12-10 | total | KXNBAGAME-26DEC10NOPBKN | KXNBATOTAL-26DEC10NOPBKN-229 | 228.5 | pinnacle | -0.0191 | -17 | 0.52 | 0.51 | -0.050 |
| IS | True | 2026-12-10 | total | KXNBAGAME-26DEC10NOPBKN | KXNBATOTAL-26DEC10NOPBKN-229 | 228.5 | pinnacle | -0.0191 | -17 | 0.52 | 0.51 | -0.050 |
| IS | True | 2026-12-10 | spread | KXNHLGAME-26DEC10ANAMTL | KXNHLSPREAD-26DEC10ANAMTL-MTL2 | 1.5 | draftkings | 0.0166 | 39 | 0.43 | 0.43 | -0.040 |
| IS | True | 2026-12-10 | total | KXNBAGAME-26DEC10CLEMIA | KXNBATOTAL-26DEC10CLEMIA-236 | 235.5 | pinnacle | -0.017 | None | 0.53 | 0.52 | -0.050 |
| IS | True | 2026-12-10 | total | KXNBAGAME-26DEC10PORDAL | KXNBATOTAL-26DEC10PORDAL-227 | 226.5 | pinnacle | 0.0221 | None | 0.53 | 0.52 | -0.050 |
| IS | True | 2026-12-10 | spread | KXNHLGAME-26DEC10NSHVAN | KXNHLSPREAD-26DEC10NSHVAN-NSH2 | 1.5 | fanduel | -0.0217 | None | 0.52 | 0.52 | -0.040 |
| IS | True | 2026-12-11 | spread | KXNBAGAME-26DEC11SASBOS | KXNBASPREAD-26DEC11SASBOS-SAS3 | 2.5 | draftkings | 0.0217 | -124 | 0.52 | 0.51 | -0.050 |
| IS | True | 2026-12-11 | spread | KXNHLGAME-26DEC11LASJ | KXNHLSPREAD-26DEC11LASJ-LA2 | 1.5 | fanduel | 0.1482 | None | 0.33 | 0.32 | -0.050 |
| IS | True | 2026-12-11 | total | KXNHLGAME-26DEC11LASJ | KXNHLTOTAL-26DEC11LASJ-7 | 6.5 | fanduel | -0.0215 | None | 0.49 | 0.48 | -0.050 |
| IS | True | 2026-12-12 | spread | KXNHLGAME-26DEC12WPGMIN | KXNHLSPREAD-26DEC12WPGMIN-MIN2 | 1.5 | pinnacle | -0.0167 | None | 0.59 | 0.58 | -0.050 |
| IS | True | 2026-12-12 | total | KXNHLGAME-26DEC12WPGMIN | KXNHLTOTAL-26DEC12WPGMIN-7 | 6.5 | pinnacle | -0.0221 | -105 | 0.55 | 0.54 | -0.050 |
| IS | True | 2026-12-12 | spread | KXNHLGAME-26DEC12WPGMIN | KXNHLSPREAD-26DEC12WPGMIN-MIN2 | 1.5 | pinnacle | -0.0167 | None | 0.59 | 0.58 | -0.050 |
| IS | True | 2026-12-12 | total | KXNHLGAME-26DEC12WPGMIN | KXNHLTOTAL-26DEC12WPGMIN-7 | 6.5 | pinnacle | -0.0221 | -105 | 0.55 | 0.54 | -0.050 |
| IS | True | 2026-12-12 | spread | KXNHLGAME-26DEC12WPGMIN | KXNHLSPREAD-26DEC12WPGMIN-MIN2 | 1.5 | fanduel | -0.0157 | None | 0.59 | 0.58 | -0.050 |
| IS | True | 2026-12-12 | spread | KXNHLGAME-26DEC12WPGMIN | KXNHLSPREAD-26DEC12WPGMIN-MIN2 | 1.5 | fanduel | -0.0171 | None | 0.59 | 0.58 | -0.050 |
| IS | True | 2026-12-12 | total | KXNHLGAME-26DEC12PITTB | KXNHLTOTAL-26DEC12PITTB-7 | 6.5 | fanduel | -0.0251 | None | 0.55 | 0.54 | -0.050 |
| IS | False | 2026-12-12 | total | KXNHLGAME-26DEC12ANABUF | KXNHLTOTAL-26DEC12ANABUF-7 | 6.5 | draftkings | -0.0396 | None | 0.42 | 0.41 | -0.050 |
| IS | False | 2026-12-12 | total | KXNHLGAME-26DEC12VGKTOR | KXNHLTOTAL-26DEC12VGKTOR-7 | 6.5 | fanduel | 0.105 | None | 0.48 | 0.47 | -0.050 |
| IS | False | 2026-12-12 | total | KXNBAGAME-26DEC12ORLPHI | KXNBATOTAL-26DEC12ORLPHI-213 | 212.5 | draftkings | -0.0183 | None | 0.50 | 0.50 | -0.040 |
| IS | False | 2026-12-12 | total | KXNBAGAME-26DEC12ORLPHI | KXNBATOTAL-26DEC12ORLPHI-213 | 212.5 | draftkings | -0.0183 | None | 0.50 | 0.50 | -0.040 |
| IS | False | 2026-12-12 | total | KXNBAGAME-26DEC12ORLPHI | KXNBATOTAL-26DEC12ORLPHI-213 | 212.5 | draftkings | -0.0183 | None | 0.50 | 0.49 | -0.050 |
| IS | True | 2026-12-12 | total | KXNHLGAME-26DEC12VGKTOR | KXNHLTOTAL-26DEC12VGKTOR-7 | 6.5 | fanduel | 0.105 | None | 0.48 | 0.47 | -0.050 |
| IS | True | 2026-12-12 | spread | KXNBAGAME-26DEC12MINPHX | KXNBASPREAD-26DEC12MINPHX-MIN2 | 1.5 | pinnacle | -0.0197 | -4 | 0.52 | 0.51 | -0.050 |
| IS | True | 2026-12-12 | spread | KXNBAGAME-26DEC12MINPHX | KXNBASPREAD-26DEC12MINPHX-MIN2 | 1.5 | pinnacle | -0.0197 | -4 | 0.52 | 0.51 | -0.050 |
| IS | True | 2026-12-12 | spread | KXNBAGAME-26DEC12MINPHX | KXNBASPREAD-26DEC12MINPHX-MIN2 | 1.5 | pinnacle | -0.0197 | -4 | 0.52 | 0.51 | -0.050 |
| IS | True | 2026-12-13 | total | KXNBAGAME-26DEC13BOSBKN | KXNBATOTAL-26DEC13BOSBKN-213 | 212.5 | fanduel | -0.0195 | -6 | 0.51 | 0.50 | -0.050 |
| IS | False | 2026-12-13 | spread | KXNBAGAME-26DEC13BOSBKN | KXNBASPREAD-26DEC13BOSBKN-BOS9 | 8.5 | pinnacle | -0.037 | -505 | 0.56 | 0.55 | -0.050 |
| IS | False | 2026-12-13 | spread | KXNBAGAME-26DEC13BOSBKN | KXNBASPREAD-26DEC13BOSBKN-BOS9 | 8.5 | pinnacle | -0.037 | -505 | 0.56 | 0.55 | -0.050 |
| IS | True | 2026-12-13 | spread | KXNBAGAME-26DEC13BOSBKN | KXNBASPREAD-26DEC13BOSBKN-BOS8 | 7.5 | draftkings | 0.0205 | -649 | 0.52 | 0.51 | -0.050 |
| IS | True | 2026-12-13 | spread | KXNBAGAME-26DEC13TOROKC | KXNBASPREAD-26DEC13TOROKC-OKC5 | 4.5 | fanduel | -0.0217 | -129 | 0.52 | 0.51 | -0.050 |
| IS | True | 2026-12-13 | total | KXNBAGAME-26DEC13TOROKC | KXNBATOTAL-26DEC13TOROKC-221 | 220.5 | pinnacle | 0.0185 | None | 0.53 | 0.52 | -0.050 |
| IS | True | 2026-12-13 | spread | KXNBAGAME-26DEC13BOSBKN | KXNBASPREAD-26DEC13BOSBKN-BOS8 | 7.5 | draftkings | 0.0151 | 335 | 0.52 | 0.52 | -0.040 |
| IS | True | 2026-12-13 | spread | KXNBAGAME-26DEC13BOSBKN | KXNBASPREAD-26DEC13BOSBKN-BOS8 | 7.5 | draftkings | 0.0205 | -322 | 0.52 | 0.52 | -0.040 |
| OOS | True | 2026-12-16 | spread | KXNBAGAME-26DEC16LACCHA | KXNBASPREAD-26DEC16LACCHA-CHA4 | 3.5 | pinnacle | 0.0282 | None | 0.53 | 0.52 | -0.050 |
| OOS | True | 2026-12-16 | spread | KXNBAGAME-26DEC16SASTOR | KXNBASPREAD-26DEC16SASTOR-TOR3 | 2.5 | pinnacle | -0.0348 | -494 | 0.58 | 0.57 | -0.050 |
| OOS | True | 2026-12-16 | spread | KXNBAGAME-26DEC16SASTOR | KXNBASPREAD-26DEC16SASTOR-TOR3 | 2.5 | pinnacle | -0.0348 | -494 | 0.58 | 0.57 | -0.050 |
| OOS | True | 2026-12-16 | spread | KXNBAGAME-26DEC16CLEORL | KXNBASPREAD-26DEC16CLEORL-ORL3 | 2.5 | draftkings | -0.0173 | -66 | 0.52 | 0.51 | -0.050 |
| OOS | False | 2026-12-16 | total | KXNBAGAME-26DEC16MILHOU | KXNBATOTAL-26DEC16MILHOU-231 | 230.5 | draftkings | -0.0152 | None | 0.51 | 0.50 | -0.050 |
| OOS | True | 2026-12-16 | spread | KXNBAGAME-26DEC16LALMIN | KXNBASPREAD-26DEC16LALMIN-MIN3 | 2.5 | pinnacle | -0.0554 | -203 | 0.57 | 0.56 | -0.050 |
| OOS | True | 2026-12-16 | total | KXNBAGAME-26DEC16LALMIN | KXNBATOTAL-26DEC16LALMIN-224 | 223.5 | pinnacle | 0.0243 | -83 | 0.55 | 0.53 | -0.060 |
| OOS | True | 2026-12-16 | spread | KXNBAGAME-26DEC16MILHOU | KXNBASPREAD-26DEC16MILHOU-HOU16 | 15.5 | fanduel | 0.0195 | 233 | 0.50 | 0.52 | -0.020 |
| OOS | True | 2026-12-16 | total | KXNBAGAME-26DEC16MILHOU | KXNBATOTAL-26DEC16MILHOU-231 | 230.5 | draftkings | 0.0173 | None | 0.51 | 0.50 | -0.050 |
| OOS | True | 2026-12-16 | spread | KXNBAGAME-26DEC16MILHOU | KXNBASPREAD-26DEC16MILHOU-HOU16 | 15.5 | fanduel | 0.0195 | 113 | 0.52 | 0.52 | -0.040 |
| OOS | True | 2026-12-16 | total | KXNBAGAME-26DEC16MILHOU | KXNBATOTAL-26DEC16MILHOU-231 | 230.5 | draftkings | 0.0173 | None | 0.51 | 0.50 | -0.050 |
| OOS | True | 2026-12-16 | total | KXNBAGAME-26DEC16LALMIN | KXNBATOTAL-26DEC16LALMIN-224 | 223.5 | pinnacle | -0.0208 | -6 | 0.48 | 0.49 | -0.030 |
| OOS | True | 2026-12-16 | total | KXNBAGAME-26DEC16LALMIN | KXNBATOTAL-26DEC16LALMIN-224 | 223.5 | pinnacle | -0.0208 | -6 | 0.48 | 0.49 | -0.030 |
| OOS | True | 2026-12-16 | total | KXNBAGAME-26DEC16LALMIN | KXNBATOTAL-26DEC16LALMIN-224 | 223.5 | pinnacle | -0.0208 | -6 | 0.48 | 0.49 | -0.030 |
| OOS | False | 2026-12-16 | total | KXNBAGAME-26DEC16LALMIN | KXNBATOTAL-26DEC16LALMIN-224 | 223.5 | draftkings | -0.0217 | None | 0.52 | 0.50 | -0.060 |
| OOS | True | 2026-12-17 | total | KXNBAGAME-26DEC17DALPHI | KXNBATOTAL-26DEC17DALPHI-225 | 224.5 | fanduel | 0.0152 | -112 | 0.53 | 0.53 | -0.040 |
| OOS | True | 2026-12-18 | spread | KXNBAGAME-26DEC18NYKWAS | KXNBASPREAD-26DEC18NYKWAS-NYK8 | 7.5 | pinnacle | 0.061 | -526 | 0.54 | 0.53 | -0.050 |
| OOS | True | 2026-12-18 | total | KXNBAGAME-26DEC18ORLBKN | KXNBATOTAL-26DEC18ORLBKN-213 | 212.5 | pinnacle | -0.0186 | None | 0.48 | 0.47 | -0.050 |
| OOS | True | 2026-12-18 | total | KXNBAGAME-26DEC18UTABOS | KXNBATOTAL-26DEC18UTABOS-224 | 223.5 | draftkings | 0.0217 | 293 | 0.54 | 0.54 | -0.040 |
| OOS | True | 2026-12-18 | total | KXNBAGAME-26DEC18ORLBKN | KXNBATOTAL-26DEC18ORLBKN-213 | 212.5 | pinnacle | -0.0186 | None | 0.48 | 0.47 | -0.050 |
| OOS | True | 2026-12-18 | spread | KXNBAGAME-26DEC18NYKWAS | KXNBASPREAD-26DEC18NYKWAS-NYK8 | 7.5 | pinnacle | 0.061 | -364 | 0.54 | 0.56 | -0.020 |
| OOS | True | 2026-12-18 | spread | KXNBAGAME-26DEC18PHXMIL | KXNBASPREAD-26DEC18PHXMIL-PHX7 | 6.5 | fanduel | -0.0258 | None | 0.49 | 0.48 | -0.050 |
| OOS | False | 2026-12-18 | spread | KXNBAGAME-26DEC18GSWTOR | KXNBASPREAD-26DEC18GSWTOR-GSW4 | 3.5 | draftkings | 0.0238 | -125 | 0.52 | 0.51 | -0.050 |
| OOS | False | 2026-12-18 | total | KXNBAGAME-26DEC18GSWTOR | KXNBATOTAL-26DEC18GSWTOR-227 | 226.5 | fanduel | 0.0152 | -669 | 0.53 | 0.52 | -0.050 |
| OOS | False | 2026-12-18 | spread | KXNBAGAME-26DEC18PHXMIL | KXNBASPREAD-26DEC18PHXMIL-PHX7 | 6.5 | fanduel | -0.0258 | None | 0.49 | 0.48 | -0.050 |
| OOS | True | 2026-12-18 | spread | KXNBAGAME-26DEC18GSWTOR | KXNBASPREAD-26DEC18GSWTOR-GSW4 | 3.5 | draftkings | 0.0238 | -10 | 0.52 | 0.50 | -0.060 |
| OOS | True | 2026-12-18 | total | KXNBAGAME-26DEC18GSWTOR | KXNBATOTAL-26DEC18GSWTOR-227 | 226.5 | pinnacle | 0.0325 | -601 | 0.54 | 0.53 | -0.050 |
| OOS | True | 2026-12-18 | spread | KXNBAGAME-26DEC18UTABOS | KXNBASPREAD-26DEC18UTABOS-BOS12 | 11.5 | pinnacle | 0.0221 | -403 | 0.54 | 0.52 | -0.060 |
| OOS | True | 2026-12-18 | spread | KXNBAGAME-26DEC18UTABOS | KXNBASPREAD-26DEC18UTABOS-BOS12 | 11.5 | pinnacle | 0.0221 | -403 | 0.54 | 0.52 | -0.060 |
| OOS | True | 2026-12-18 | spread | KXNHLGAME-26DEC18SEAPIT | KXNHLSPREAD-26DEC18SEAPIT-PIT2 | 1.5 | draftkings | -0.0213 | -384 | 0.60 | 0.59 | -0.050 |
| OOS | False | 2026-12-18 | total | KXNBAGAME-26DEC18PHXMIL | KXNBATOTAL-26DEC18PHXMIL-225 | 224.5 | pinnacle | -0.0152 | -834 | 0.53 | 0.52 | -0.050 |
| OOS | False | 2026-12-18 | spread | KXNBAGAME-26DEC18LACMIA | KXNBASPREAD-26DEC18LACMIA-MIA11 | 10.5 | pinnacle | -0.0228 | -383 | 0.55 | 0.54 | -0.050 |
| OOS | True | 2026-12-18 | total | KXNBAGAME-26DEC18PHXMIL | KXNBATOTAL-26DEC18PHXMIL-225 | 224.5 | pinnacle | -0.0152 | 416 | 0.53 | 0.52 | -0.050 |
| OOS | True | 2026-12-21 | spread | KXNBAGAME-26DEC21PORBKN | KXNBASPREAD-26DEC21PORBKN-POR10 | 9.5 | fanduel | 0.0258 | None | 0.51 | 0.50 | -0.050 |
| OOS | False | 2026-12-21 | spread | KXNBAGAME-26DEC21NYKCLE | KXNBASPREAD-26DEC21NYKCLE-CLE2 | 1.5 | pinnacle | 0.0162 | -13 | 0.54 | 0.53 | -0.050 |
| OOS | True | 2026-12-21 | spread | KXNBAGAME-26DEC21NYKCLE | KXNBASPREAD-26DEC21NYKCLE-CLE2 | 1.5 | pinnacle | 0.0162 | None | 0.54 | 0.53 | -0.050 |
| OOS | True | 2026-12-21 | spread | KXNBAGAME-26DEC21NYKCLE | KXNBASPREAD-26DEC21NYKCLE-CLE2 | 1.5 | pinnacle | 0.0162 | -13 | 0.54 | 0.53 | -0.050 |
| OOS | True | 2026-12-21 | spread | KXNBAGAME-26DEC21PHXMIN | KXNBASPREAD-26DEC21PHXMIN-MIN9 | 8.5 | pinnacle | -0.0186 | None | 0.50 | 0.49 | -0.050 |
| OOS | False | 2026-12-21 | total | KXNBAGAME-26DEC21MEMNOP | KXNBATOTAL-26DEC21MEMNOP-229 | 228.5 | fanduel | 0.0195 | 172 | 0.51 | 0.51 | -0.040 |
| OOS | False | 2026-12-21 | total | KXNBAGAME-26DEC21SACORL | KXNBATOTAL-26DEC21SACORL-219 | 218.5 | pinnacle | -0.0171 | 109 | 0.49 | 0.47 | -0.060 |
| OOS | True | 2026-12-21 | spread | KXNBAGAME-26DEC21PORBKN | KXNBASPREAD-26DEC21PORBKN-POR10 | 9.5 | fanduel | -0.0152 | None | 0.50 | 0.49 | -0.050 |
| OOS | True | 2026-12-21 | spread | KXNBAGAME-26DEC21PORBKN | KXNBASPREAD-26DEC21PORBKN-POR10 | 9.5 | fanduel | -0.0152 | None | 0.50 | 0.49 | -0.050 |
| OOS | True | 2026-12-21 | total | KXNBAGAME-26DEC21MEMNOP | KXNBATOTAL-26DEC21MEMNOP-229 | 228.5 | pinnacle | 0.02 | -97 | 0.53 | 0.52 | -0.050 |
| OOS | True | 2026-12-21 | spread | KXNBAGAME-26DEC21MILSAS | KXNBASPREAD-26DEC21MILSAS-SAS12 | 11.5 | fanduel | 0.0173 | None | 0.52 | 0.51 | -0.050 |
| OOS | False | 2026-12-21 | total | KXNBAGAME-26DEC21DENLAC | KXNBATOTAL-26DEC21DENLAC-232 | 231.5 | pinnacle | -0.0239 | 398 | 0.54 | 0.53 | -0.050 |
