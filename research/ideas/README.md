> **READ FIRST (all bots):** open [`BLAINE_STANDING_ORDERS.md`](../../BLAINE_STANDING_ORDERS.md) section "Never forget" (top of file), then [`research/memory/READ_FIRST.md`](../../research/memory/READ_FIRST.md). Blaine's standing orders override anything below.

# research/ideas/ — Ideas Bot

Ideas Bot generates bold but testable ideas for (a) bankroll growth and (b) model improvement, grounded in our real Kalshi results. It never places bets, never touches live daemons/DBs or Kalshi order endpoints, and writes only inside this folder.

## Files
- `IDEAS.md` — human-readable, ranked by priority. Each idea: hypothesis, test, data needed (and whether we have it), success metric, risk, strongest counterargument, confidence it is real (high/moderate/low/unknown + rough %), evidence from our files, dedupe note.
- `ideas.jsonl` — one JSON object per idea. Fields: `id` (IDEA-YYYY-MM-DD-NN), `title`, `bucket` (bankroll|model), `priority` (1-10), `confidence`, `hypothesis`, `test`, `data_needed`, `have_data`, `success_metric`, `risk`, `counterargument`, `evidence` (list), `dedupe`, `status`, `queued_for` (intended recipients), `sent_to` (recipients actually messaged, with time), `date`.
- `analysis_YYYY-MM-DD.py` -> `evidence_YYYY-MM-DD.json` — read-only evidence pass; every number in IDEAS.md comes from here or from a named repo file.
- `build_ideas.py` — regenerates IDEAS.md and ideas.jsonl from its idea list.
- `OUTBOX_YYYY-MM-DD.md` — exact short messages for Strategy Lab / Model Researcher / Grok Bot when Ideas Bot cannot send them itself.
- `STATE.md` — last run time and the input files' line counts/mtimes/hashes, so a 2-hourly cycle can skip cheaply when nothing changed.

## Status lifecycle
`proposed` -> `sent` (message delivered; record recipient + time in `sent_to`) -> `testing` (a lab has preregistered a test; add the prereg path) -> `won` | `lost` | `inconclusive` (add the result file path and one-line verdict).
Only the owner of the test moves an idea past `sent`. Never delete ideas; lost ideas are the negative-results registry.

## Rules
- Dedupe against `research/playbook/PLAYBOOK.md`, `research/model_continuous/IDEA_QUEUE.md`, `research/codex_buckwild_2026-11-17/BLAINE_IDEA_BACKLOG.md`, and prior ideas here. Extensions of existing items must name the parent ID.
- No invented stats. If a number is not in a file, say so.
- Model ideas are framed against the north-star metric: per sport x market, model-minus-ask Brier and log loss OOS.
- Commit with `git commit --only research/ideas/...`; never push; never stage other files.

## Compact research lookup (optional, zero tokens)
Before loading large research histories, use the read-only helper below. It does not replace reading the current standing orders or the full source record needed for a claim.
- `python3 research/ideas/context_lookup.py ideas <keywords> [--status lost] [--limit 10]`: find earlier ideas, including negative results; use `--id IDEA-423 --full` for one complete record.
- `python3 research/ideas/context_lookup.py findings <keywords> --source playbook`: choose master (default), playbook, state, or graph to get matching lines with line numbers.
- `python3 research/ideas/context_lookup.py briefs [files]`: advisory checks and repeated-text counts; required validation remains `python3 research/freebuff_runs/validate_queue_brief.py --strict`.
- `python3 research/ideas/context_lookup.py spool-cost`: recorded Spool input, cached and output tokens, and estimated cost per saved forecast.
- Optional starting point for new briefs: `research/freebuff_runs/BRIEF_TEMPLATE.md`.
