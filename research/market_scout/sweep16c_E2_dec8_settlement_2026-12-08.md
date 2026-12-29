# Sweep 16c — Dec 8 OOS fills settled (Dec 8 2026, ~7:55 PM PT, Market Scout)

Descriptive settlement check for sweep 16/16b (no new test, no claim). Source: public Kalshi GET /trade-api/v2/markets/<ticker>, read ~7:53 PM PT.
Tickets: the 10 rows in data/real_kalshi_combos.jsonl with slate_date 2026-12-08, placed=true and a ticker (799-line file at read time).

- Result: **0 of 10 won**. All are status finalized, result no, settlement 0.00. All-in cost $11.45, lost in full.
- Expected wins if priced exactly at the paid all-in price (sum of stake_allin/payout_if_win): 0.074.
- Leg counts: KXMVECROSSCATEGORY-S20262NSBRYOVEYELXLZC-5XC556K66, KXMVECROSSCATEGORY-S2026W3ITVFYBXMIBS743-JQ7VDP3BF, KXMVECROSSCATEGORY-S2026WIIKUBQ4SNR5WNFQ-PNY5POPFZ, KXMVECROSSCATEGORY-S2026ZK5VPLVQY6C6KKBI-U6DJ2UL4P, KXMVECROSSCATEGORY-S20267MNILDD3BLNVZ6EZ-XL2AI72F4, KXMVECROSSCATEGORY-S20263P5VYFTSKKN5RUOG-KPFW55AKM, KXMVECROSSCATEGORY-S2026H3IC622HVNR7T53D-KULX364TK, KXMVECROSSCATEGORY-S2026IBOLMOFTOAXKPZXA-QNTS6VXAB, KXMVECROSSCATEGORY-S2026YYC2PD3O4Z64EDCD-7DP2MNJFI, KXMVECROSSCATEGORY-S20264KXXUYJXRA3XFR4U-WC3NB7R4V.
- The two sweep-16b rounds that were quoted above the leg ask product (CCa 0.92, DAa 0.86) are among these losses. With about 0.007 expected wins per ticket, losing them says nothing about whether those quotes were +EV.

Verdict: 0 hits on 0.07 expected at the price paid. That is consistent with any maker cut, so this adds **no evidence** either way. The prereg's E2 statements still stand: OOS confirmation not met, no net-edge claim. Ticket-level ROI belongs to H18 (scored on or after Dec 18).
