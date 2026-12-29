# Worker 4 — NOT-READY for confident live picks

Offline audit: `research/cal89/W4_CONFIDENCE_2026-10-28.md` and machine-readable `research/cal89/w4_confidence_2026-10-28.json`. Reproduce with `python3 scripts/cal89_report.py`. Database opened read-only in one consistent transaction. No API credits, orders, push, production weight changes, threshold changes or v2 promotion.

- Pregame pick-log Model ≥89: **36/50 = 72.0%**, Wilson 95% **58.3–82.5%**, mean Model 94.9%.
- Official-list Model ≥89: **91/100 = 91.0%**, Wilson **83.8–95.2%**, mean Model 95.9%. Sources overlap; never pool.
- Requested joint filter and full admission: **n=0** for both sources. All high-model props lack captured starter evidence; pregame 2–4 leg replay admits zero tickets. Missing evidence is not converted to a pass.
- Original live first-crossing ≥89 props: **n=75, hit 77.3%, Wilson 66.7–85.3%**. Game lines: **n=95, hit 82.1%, Wilson 73.2–88.5%**. v2 props ≥89 and ask ≤90: **7/10**, Wilson **39.7–89.2%**. Local model_v2 diagnostics are preserved with their rounded original rates; scan-count grades are not independent evidence.
- Full-rule original live scan replay, first admitted ticker-set per exact batch: two legs **112/135 (83.0%)** versus independent **88.8%**; three legs **101/161 (62.7%)** versus **83.0%**; four legs **25/85 (29.4%)** versus **77.9%**. Every outcome comes from local finals. Tickets overlap heavily; one night and a few final scores dominate. These are conditional graded-universe diagnostics, not a prospective betting simulation. Original v1 replay and retrospective v2 grades remain separate.
- history_n / shrink: **NOT-YET**. All freeze versions contain 932 history-bearing rows, 193 ≥89 rows, but zero usable pregame binary grades in the history diagnostic. The 100 official ≥89 rows have no history_n. No shrink counterfactual or improvement claim is supportable.

No independent forward split is asserted: frozen pregame capture guards timing, but it does not prove a model was untouched by prior analysis. Live heuristics and same-night v2 fitting remain risks. Strong correlation makes nominal Wilson intervals optimistic. Current local evidence cannot establish confident live picks.

Report files satisfy the evidence deliverable; UI was left unchanged to keep this diagnostic isolated. Tests: `python3 -m pytest -q tests/test_cal89_report.py tests/test_parlay_rules.py` — **36 passed**. Includes earliest-capture parser/outcome conflicts, exact bucket boundaries, fail-closed joint filters, full ticket gates, capture timing, independent-product calculation and local live-final grading with unknown games excluded.

Local commit blocked by environment: `git add` and `git commit` both failed with `Unable to create '/workspace/master-betting/.git/index.lock': Read-only file system`. The workspace permits report writes but mounts `.git` read-only; no commit was created. All five deliverable files remain on disk.
