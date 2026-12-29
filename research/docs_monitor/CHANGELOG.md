# Grok docs & capability monitor — changelog

Baseline snapshot: `last_llms_txt.txt` (copy of the docs.grok.com `llms.txt` index captured Dec 23 2026, 7:56 PM PT; 674 lines).
Routine: `weekly-grok-docs-capability-monitor` — runs Mondays around 9:00 AM PT (first run Dec 28 2026). Each run re-fetches `https://docs.grok.com/llms.txt`, diffs it against `last_llms_txt.txt`, reviews any changed or new pages, logs the result here, and replaces the baseline. It stays quiet unless a meaningful change lands.

## 2026-12-23 — Baseline setup (Dec 23 2026, ~8:05 PM PT)

Blaine asked (7:5x PM PT) to monitor the Grok docs weekly and make the needed updates, then "do all of those" for the recommended upgrades. Baseline saved and the following upgrades kicked off:

1. **Weekly docs monitor routine** — `weekly-grok-docs-capability-monitor`, Mondays ~9:00 AM PT (±15 min), starting Dec 28 2026.
2. **Hosted Grok Build dashboard app with multi-repo access** — move the live tracker off static JSON toward a private hosted app that bots can push tickets, nightly attribution, and simulator accuracy into; link `master-betting`, `betting-streamlit`, and `mlbbm`.
3. **Betting Command Center Page** — upgraded the existing live tracker Page into a mobile-friendly Command Center with a routine-updated data slot, one-tap refresh / tracker / top-50 buttons, and a CoS-065 research status section.
4. **Self-hosted worker check** — evaluate connecting a high-RAM machine (or Blaine's Mac) for heavy local Python/NumPy/DuckDB work and 50,000-draw game simulations, which the 15 GiB shared box currently limits.
5. **Nightly Cloud Agent automation** — scheduled isolated retraining of the continuous-learning model, walk-forward gate checks, and data-scraper/parser repairs.

Guardrails: research only; zero live betting wiring; no reads of master.db, pm.db, snapshots.db, or :8787.

## 2026-12-26 — Four-platform docs audit (~3:15 AM PT)

Blaine asked at 3:08 AM PT to read the Claude docs and make sure we get as much use out of Claude, OpenCode, Freebuff and Grok as possible, and to monitor them every week. Full report: `2026-12-26_four_platform_docs_audit.md`.

- Claude runner: per-brief model/effort routing (audit/architecture/redesign → `fable` = Fable 5.2 at `xhigh`; synthesis → `claude-sonnet-5-6` at `high`) plus `--fallback-model opus,sonnet`.
- Queue: CLA-005 added — live-factor option-value Kalshi cash-out redesign (spec only; live auto-cash-out stays locked off). Runs after CLA-002.
- OpenCode: dropped two delisted subq-savant free models from the free-overflow rotation.
- Freebuff, Grok: no changes needed; Grok llms.txt unchanged since Dec 23 apart from backtick escaping.
- Baselines added: `claude_code_llms_txt.txt`, `claude_code_changelog.md`, `opencode_llms_txt.txt`, `opencode_models_catalog.txt`, `freebuff_llms_txt.txt`, `grok_release_notes.md`; `last_llms_txt.txt` refreshed.
