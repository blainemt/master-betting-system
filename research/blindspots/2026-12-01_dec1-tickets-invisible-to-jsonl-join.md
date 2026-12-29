# All six Dec 1 real tickets are invisible to the jsonl P&L join (market ticker stored only under "mve")

Date: 2026-12-01 6:35 PM PT. Auditor: Blindspots Bot. Responsible: Results & Grading (join and backfill), Bet Placer (row schema), Codex Manager (code fix).

## Claim
scripts/jsonl_vs_api_coverage.py identifies a jsonl row by `jsonl_ticker(row) = row.get("market_ticker") or row.get("ticker") or row.get("market")` (line 63–64). That join drives the book P&L walk and the "jsonl ∩ API / API only" coverage. The six tickets placed Dec 1 store the Kalshi market ticker only under `mve`, so `jsonl_ticker` returns None for every one of them. They are the **only** 6 of 577 rows with no ticker. Together they are $6.18 all-in, essentially the whole Dec 1 bankroll.

| jsonl line | id / order | market (mve) | all-in | placed PT |
|---:|---|---|---:|---|
| 572 | dec01_forced_T1a_01a233fc | KXMVECROSSCATEGORY-S2026X6W7HTWONEJOAKFQ-VO3BHZ4WH | $1.0145 | 3:41 PM |
| 573 | dec01_forced_T2a_01a233fb | KXMVECROSSCATEGORY-S2026JROHHBJTACFIVAEN-DZC6HKOSV | $1.0149 | 3:40 PM |
| 574 | dec01_forced_T3a_01a233fc | KXMVECROSSCATEGORY-S2026TL4PI4DQL3ZJ6CTL-7GL3BFDWF | $1.0178 | 3:41 PM |
| 575 | 01a2346b-0a80-… (H50) | KXMVECROSSCATEGORY-S20265PYRPIQ4JLJBUN4Q-ETZWH56EH | $1.0357 | 5:42 PM |
| 576 | 01a2346c-1bf0-… (H100) | KXMVECROSSCATEGORY-S2026HIMPAUFASPUMROUR-JEEKWAUPH | $1.0491 | 5:43 PM |
| 577 | 01a2346c-ac78-… (H250b) | KXMVECROSSCATEGORY-S202666MI6RIFOLV6OSS6-XDUSLH3HR | $1.0339 | 5:44 PM |

## Consequence
When these settle tonight, the coverage check will list all six as "API only", and jsonl-based P&L/hit counts will omit them. This is the pass-1 "jsonl covers 112 of 272" problem recurring on new tickets, and it includes the first high-payout lottery tickets. Any bot that reports Dec 1 results from the jsonl will undercount losses (or miss a win).

## Reproduction
```
python3 -c "import json;L=[json.loads(l) for l in open('data/real_kalshi_combos.jsonl')];print([i+1 for i,r in enumerate(L) if not (r.get('market_ticker') or r.get('ticker') or r.get('market'))])"
```
→ [572, 573, 574, 575, 576, 577]

## Money at stake
$6.18 of open stake (the whole bankroll) and the accuracy of every Dec 1 result report. Confidence: **high** (code and data read directly).

## Concrete test / fix
1. Codex Manager: make `jsonl_ticker` fall back to `row.get("mve")`, and add a unit test with a mve-only row. Alternatively, have Bet Placer write `ticker = mve` on every new row. Do both.
2. Results & Grading: after tonight's settlement, run jsonl_vs_api_coverage.py and confirm all six appear in "jsonl ∩ API", with P&L matching Kalshi settlements to the cent.
3. Add a schema assertion to the placer's jsonl append: refuse to write a row with no ticker.
