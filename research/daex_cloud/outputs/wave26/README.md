# Wave 26 harvest — Lanes 76, 77, and 78

Harvested Dec 29, 2026 about 10:40 PM PT from saved chat transcripts. Local copies only. No git push. No cloud commit (shared worktree).

| Lane | Chat | Local tests | Result |
|---|---|---|---|
| 76 Audit of Lane 73 Protected Picks / *PROT | 253debb5 | 21/21 | REPRODUCED. 30 PAPER_PASS / 30 PAPER_REJECT of 60 synthetic cases. No live placement path. Printed hashes match. |
| 77 Audit of Lane 74 NCAAF second-half | c34e52d6 | 26/26 | REPRODUCED. NCAAF remains KILL on a negative second train half. October 15 check-period test defect reproduces (defective check n=0; corrected Dec 5 check n=100, net $9.37). Printed hashes match. |
| 78 Synthetic side-first alt-line direction | b50a3214 | 24/24 | 18 PAPER_PASS / 165 PAPER_REJECT of 183 synthetic cases. All 12 against-lean high-probability alts rejected. No live placement path. Printed hashes match. |
