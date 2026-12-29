# Exp 183 V-176b ledger: hash addendum (written Fri Dec 4 2026 ~4:05 AM PT by Strategy Lab, Exp 188 Part 0). Housekeeping only. The old hash files (exp183_SHA256.txt, exp183_SHA256_scripts.txt, exp183_SHA256_spec.txt) are NOT edited.

Why the recorded hash no longer matches: exp183_v176b_ledger.py was patched by Exp 185 (committed 96902d912, 2026-12-04 02:10:24 AM PT) as described in exp183_ADDENDUM2_v176b_typed_rho.md.

Verification (diff of git 93d34308e:exp183_v176b_ledger.py [SHA 6e2f0d2b...] vs the working copy [SHA 9669b701...], run ~4:05 AM PT):
- The diff has 2 unified hunks (3 logical changes), 33 added lines and 1 removed line (the single replaced line = the res.append(...) call, which gains `typed_ask=..., typed_cal_cap=...` after the unchanged rho_ask / rho_cal_cap expressions):
  1. `import exp184_typed_rho as TR` (1 line).
  2. new nested function typed_mean() (same copula method as Exp 184 A1) and the two typed_* keys in the row dict.
  3. a backfill block that only adds typed_ask / typed_cal_cap to existing rows, aborts on any obs / ind_ask / rho_ask mismatch, and writes a pre-patch copy exp183_v176b_ledger.pre_typed_rho.jsonl.
- Unchanged: RHO, NEED_NIGHTS=15, NSAMP, the obs / mean_leg_hit / ind_ask / ind_cal_cap / rho_ask / rho_cal_cap computations, the look-gate code (not in the diff), the exp183_v176b_look.json write-once rule (file does not exist; no look taken).
- Data check: the 28 rows in exp183_v176b_ledger.pre_typed_rho.jsonl (SHA e6a9abee..., equal to the previously recorded ledger.jsonl hash) vs the current exp183_v176b_ledger.jsonl: 0 changed old field values, only keys typed_ask and typed_cal_cap added, same 28 rows.
- Dependency note: the ledger now imports exp184_typed_rho.py; its hash is recorded below. A change to it changes the ledger's typed columns (not the look rule or obs / ind / rho).

Current hashes (SHA-256):
9669b701f6bf7da4d9eaeec5873954266030503ad7ba0d193eb353c134f766be  exp183_v176b_ledger.py   (supersedes 6e2f0d2bc1eddca316b1b2b9c21c7380f25ed87cf77a9f6acd4e1573ad1552ed for the script)
0bcd71742e056decdeb1e0a2c638b390ab58fd3111c00aebdbc9b3239f49d368  exp183_v176b_ledger.jsonl (supersedes e6a9abee6c8cf72dbf1caa6b0fbf73f47e28fad8973a1c454914307fe5710e29; that old content is preserved as exp183_v176b_ledger.pre_typed_rho.jsonl)
e6a9abee6c8cf72dbf1caa6b0fbf73f47e28fad8973a1c454914307fe5710e29  exp183_v176b_ledger.pre_typed_rho.jsonl
22a63f98086c9c6906a026ddf41067409a12c63d1c943c5240fcc3be6d8312d1  exp183_ADDENDUM2_v176b_typed_rho.md
6a711786d50c8851168a27bc355e3164c81acc09e664ce4a4c36c2ba879df538  exp184_typed_rho.py
