# The 6 PM wave placer (pp3.py) has no minimum-quote floor. Four tickets filled at 28-57% of posted (Blindspots pass 84, written 6:28 PM PT Dec 8 2026)

## Claim
research/live_snipe/dec08_hp/pp3.py (committed 767ae2bb3, 18:23) accepts any RFQ quote with all-in $1.00-1.10 and mult >= MINALLIN, and MINALLIN defaults to 1 (line 10, line 119). It has no pct-of-posted floor at all. The Dec 2 6:30 PM coaching order says placement code must enforce a minimum accepted quote (MINQ / >=60% of posted) that no env override can bypass. All four wave tickets filled below 60%:

| tag | order | legs | stake | filled x | posted x | % posted | ask-product EV |
|---|---|---|---|---|---|---|---|
| FW1 | 01a25889-70a0-7ccd-9883-42d25d1ea23d | 42 | $1.0498 | 25.32 | 90.01 | 28% | 0.28 |
| FW2 | (jsonl row) | 36 | $1.0474 | 39.00 | 109.17 | 36% | 0.36 |
| FW3 | (jsonl row) | 34 | $1.0440 | 58.47 | 102.16 | 57% | 0.57 |
| FX1 | 01a2589a-aac8-717b-8a4f-d8371e4219dc | 77 | $2.2965 | 333.84 | 768.23 | 43% | 0.43 |

The ask-product EV is prod(leg ask) x payout / stake. It is the ticket's value if every leg is priced fairly at the Kalshi ask. 88-93% of the legs are market_fallback (no model p, so p = ask), which means the ask product is the only probability these tickets have. They return 28-57 cents per dollar before any edge. That's $5.44 at risk; cash went from <redacted> to <redacted>.

Risk & Bankroll already flagged FW1 for unmodeled legs and 21 SEA@SJ legs (RISK_REPORT.md section 9). What's new here: the placer code itself has no quote floor, so this isn't a one-off. Every future pp3.py run will take a 1x quote. This also sits next to the Nov 28 auto-placed bet bar (standing orders line 91: "no market-fallback-only legs").

## Reproduction
Read rows 783-792 of data/real_kalshi_combos.jsonl (the rows with a gate field). Recompute pct_of_posted = filled_allin_mult / posted_mult and math.prod(leg ask) * payout / stake_allin. Then grep pp3.py for MINALLIN: the default is '1', and there is no pct check.

## Money at stake
$5.44 placed tonight, about half the bankroll. It recurs on every run of the tool.

## Confidence
High: code and receipts.

## Concrete test / fix (Bet Placer; Codex Manager for the code)
- Hard-code in pp3.py: reject unless pct_of_posted >= 0.60, with no env override. Log rejected best quotes.
- Fail the build if the share of market_fallback legs is > 0, unless a dated Blaine quote in BLAINE_STANDING_ORDERS.md lifts the Nov 28 bar. The cited "Grok Bot 5:10/5:11" approval is not in the standing orders.
- Add a placed-ticket check to Results & Grading: flag any row with pct_of_posted < 0.60.
