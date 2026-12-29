# Exp 154 / IDEA-209 — FROZEN SPEC (for Bet Placer / an RFQ-cleared agent): same-player packed vs one-per-player twin quotes
Frozen Dec 2 2026 ~11:15 PM PT by Strategy Lab. Strategy Lab does NOT send RFQs and sends NONE for this. This is a request spec only.
Paper only for Strategy Lab. Do not edit; a change is a new spec with a new SHA-256.

## Permission rule (strict)
Only when Blaine's standing orders already allow a quote for a ticket that is already being quoted for its own reasons. The twin is an EXTRA quote-only RFQ attached to that ticket's slate/time, never a new ticket.
Never accept, never place, never rest a bid on a twin. If standing orders do not allow the extra quote, log "twin not allowed" and skip. Quote budget: no more than 1 twin per real ticket, none on days with no real ticket.

## Construction
For a real ticket T with n legs where at least 2 legs are same-player, same-direction, different-family (the "packed" leg set), build the twin U:
- same leg count n, same sides;
- ask product within +-8% of T's ask product (compare at quote-time asks; swap the second leg of each same-player pair for a leg of a DIFFERENT player in the same ask band +-.03 and same family if possible);
- NO two legs of the same player in U; keep sport mix and the number of same-game legs within +-1 of T.
Both quotes at the same minute (+-60 s), same size, same maker pool. Log both RFQs with ts, n_quotes, best quote multiple, posted multiple, all leg asks/bids, a `twin_id`, and `pair_type` of each same-player pair (PTS+3PT / other).
Packed side to prefer for twins: NO .80-.90 (lift 1.024 per pair) and YES .55-.75 (lift 1.088 per pair, of which PTS+3PT carries most).

## Metric and break-even
r = (best quote on packed / posted packed) / (best quote on twin / posted twin) = packed/unpacked posted ratio (fill share of posted, packed over unpacked).
The pair lift gives the true joint probability a boost of L per pair; the maker is paying fairly for it if the packed ticket gets paid at least 1/L^k (k same-player pairs) of the twin's fill share. Break-even per pair (Exp 153, same-player lift):
- NO .80-.90: L = 1.024 -> break-even ratio 1/1.024 = 0.977 per pair (0.977^k for k pairs; for k = 9 pairs, 0.806).
- YES .55-.75: L = 1.088 -> break-even ratio 1/1.088 = 0.919 (~0.92) per pair (0.919^5 = 0.65 for 5 pairs).
Report the ratio divided by its k-pair break-even (call it R_net): R_net > 1 means the maker under-charges for same-player correlation (a real cost cut); R_net < 1 means it charges for it.
Exp 153 prior (barred-day RFQ, weak): an all-pairs ticket's fill share x .647 [.43, 1.42], i.e. R_net about .65 for a fully packed ticket.

## Pass / stop
Target: 20+ twins (>= 20 distinct tickets, >= 6 distinct days). Pass = geometric-mean R_net lower 95% bound (day-cluster bootstrap B 2000, seed 209) > 1.0 AND >= 60% of twins have R_net > 1. Fail early = after 12 twins, upper 95% bound < 1.0. n_days < 14 stays IDEA-56 TOO SHORT; label it.
No money rides on this; a pass only licenses a later separate spec for packing real tickets.
