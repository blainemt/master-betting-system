# Exp 211 IDEA-281 freeze note (Dec 8 slate)
- Spec + freeze script hash-locked 4:58:36 PM PT (exp211_IDEA281_SPEC_SHA256.txt).
- First freeze run 4:58:36 PM PT produced a list whose SETTLEMENT-STATUS block was wrong: the status matcher also matched on ticket tag, and tags BBa, CCa, HAa are reused by Dec 2-3 tickets that are settled/regraded. It reported BBa/CCa "REGRADED" and HAa "SETTLED". Matched on ticker/order_id only, none of the 10 Dec 8 tickets has a settlement, close or regrade row.
- That list was never committed. I fixed the matcher (ticker/order_id only) and re-froze at 4:58:45 PM PT. The legs, gap8 flags and summary are byte-identical between the two lists (checked); only the settlement block and lock timestamp changed. The first list is not kept in the repo.
- Lock time of the committed list: 4:58:45 PM PT Dec 8. No Dec 8 ticket had settled at lock time; games had started on 9 of 10 tickets (QBa: none tipped).
