Repo: /workspace/master-betting (git). Local commits only — NEVER push. Never print secrets. No Kalshi orders. No Odds API. Do NOT promote any new model weights. Leave registry current=v1.

GOAL: Add history_n / rookie (and related) fields onto freezes / pick_log entry snapshots so market-shrink can be retested properly later. Prior shrink eval failed partly because pick_log lacked these fields (see research/model_shrink/RESULTS.md).

Context:
- picks.py already has a helper that reads leg history_n/sample_size/rookie but freezes don't populate them.
- research/model_shrink/{PREREG,RESULTS,V2_RECHECK}.md exist; evaluate.py notes missing metadata.
- models/iterate.py promotion gate already requires >=2 slate dates + clustered bootstrap — keep that.
- data/iteration/registry.json must stay on v1.

Tasks:
1. Define where history_n / rookie / sample_size come from for NBA (and NFL/NHL if cheap): same-season appearances before the event date from local boxscore/factor tables — NEVER invent. If unknown, leave null and set history_status='unknown' (do not treat unknown as rookie).
2. Persist onto: (a) prediction freeze JSON rows if that's the source of truth, (b) pick_log.entry_snapshot_json enrichment at freeze/log time for NEW rows only; do not rewrite historical pick_log probabilities.
3. Extend research/model_shrink/evaluate.py to USE these fields when present; keep unknown bucket separate. Re-run offline eval if enough NEW rows exist; if not, document that retest waits for more freezes. Do NOT promote even if it looks better on tiny n.
4. Tests: synthetic legs with history_n=3 → low, history_n=40 → established, missing → unknown; freeze writer includes fields.
5. Avoid colliding with A/B/D/E. Touches: picks.py helpers, prediction builders / models/* predict path, research/model_shrink/*, tests/test_model_shrink.py.
6. Commit (prereg note update + code + tests). Print hashes, sample of new freeze fields, eval verdict (must remain demoted). End with DONE summary.
