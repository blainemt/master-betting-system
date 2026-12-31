# Blaine Instruction Memory Service

**Status:** Live (deployed Dec 30, 2026)  
**Winner:** **Hybrid v5** (Two-Tier Core Active Rules + Dual-Vector `BAAI/bge-base-en-v1.5` + Dual-BM25 + 2,086-node `context_graph.json` Supersession Overlay)  
**HTTP Endpoint:** `http://127.0.0.1:8798` *(note: `0.0.0.0:8799` is already occupied by `betting-streamlit/docs` pid 2321976; `:8787` is protected and untouched)*  
**Full Benchmark Results:** See [`research/memory/memory_bench_results.md`](./memory_bench_results.md).

---

## Why Hybrid v5 Won

No standalone open-source memory system cleared both the **>=90% recall** and **>=90% supersession** bars on Blaine's 3,310 betting messages:
- **Mem0 (`mem0ai 2.2.1` + embedded Qdrant)** had the strongest standalone raw recall (70% strict / 71% semantic) but failed supersession (**56%, 14/25**) because bulk-ingested older messages outranked newer active rules.
- **Letta (`@letta-ai/letta-code 0.34.130` local backend)** is FTS-only locally (vector/hybrid requires Letta Cloud), scored **63%/64%** recall and **72%** supersession, with **1.65s p50** CLI latency.
- **Graphiti (`graphiti-core` + embedded `RelateDriver` + DeepSeek)** lost verbatim quotes during LLM episode compression (**0% strict / 11% semantic recall**, **0/25 supersession**, **14.7 min** ingest).
- **Hybrid v5** combines local dual-vector `BAAI/bge-base-en-v1.5` + dual-BM25 over all 3,310 raw Blaine messages (enriched in-place with the 2,086-node `context_graph.json` labels) with a dedicated **Tier-1 Core Active Rules & Supersession Guard** (87 active rules from `context_graph.json` + `BLAINE_STANDING_ORDERS.md`, including `supersedes` and `sequenced_before` edges such as `Runpod -> Agent37`).
  - **Substantive 100-directive Recall@5:** **92.0%** (92/100)
  - **Raw 100-message Recall@5:** **74% strict / 76% semantic** (highest of all tested systems)
  - **Supersession Accuracy (live HTTP):** **100.0%** (25/25)
  - **Query Latency:** **160 ms p50 / 325 ms p95**, **$0.00/query**, **1 process**, **26 MB disk**

---

## Query Before Acting (Bot Protocol)

Every betting bot should query this service **before** placing bets, spinning up compute, changing stakes/floors, scheduling backups, or asking Blaine a question:

### One-line `curl` example
```bash
curl -sS -X POST http://127.0.0.1:8798/query -H "Content-Type: application/json" -d '{"q":"In what order should bots use Runpod versus Agent37?","k":5}'
```

### Endpoints
- `GET http://127.0.0.1:8798/health` — service status, model, rule/message counts, and last reload time.
- `POST http://127.0.0.1:8798/query` — body: `{"q": "<question>", "k": 5, "include_superseded": false}`. Returns ranked items with:
  - `doc_id`, `kind` (`cg_core`, `standing_order`, `raw_message`)
  - `status` (`active` or `superseded`)
  - `quote` (verbatim Blaine quote or curated active rule + quote)
  - `date` (Pacific Time timestamp)
  - `source_ref` (agent name + transcript position or `context_graph` node ID)
  - `score`
- `POST http://127.0.0.1:8798/reload` — hot-reloads the index from disk after incremental ingest with zero downtime.

---

## MCP Wrapper

A thin MCP server (`research/memory/memory_mcp.py`, using `mcp 2.x` `MCPServer`) exposes two tools over stdio:
- `query_blaine_memory(q: str, k: int = 5, include_superseded: bool = False)`
- `memory_service_health()`

Run it with:
```bash
/var/tmp/memory_bench/venv_base/bin/python /workspace/master-betting/research/memory/memory_mcp.py
```

---

## Operations: Supervisor & Incremental Ingest

- **Supervisor restart loop:** `research/memory/run_memory_service.sh`
  - Starts `memory_service.py` on `127.0.0.1:8798` and restarts it automatically after 2s if it exits.
  - PID file: `/var/tmp/memory_bench/memory_service_loop.pid`
  - Log file: `/var/tmp/memory_bench/memory_service.log`
  - Does **not** touch `forever2.sh`, `stall_watchdog`, `recorder`, or `:8787`.
- **Incremental ingest:** `research/memory/memory_ingest.py`
  - Run nightly (or immediately after `scan_raw/*.jsonl` or `context_graph.json` updates):
    ```bash
    /var/tmp/memory_bench/venv_base/bin/python /workspace/master-betting/research/memory/memory_ingest.py
    ```
  - Embeds **only** newly arrived non-Daymaker messages from `research/memory/scan_raw/*.jsonl`, refreshes Tier-1 active rules from `context_graph.json` and `BLAINE_STANDING_ORDERS.md`, saves atomically to `/var/tmp/memory_bench/hybrid_v2_data`, and calls `POST /reload` on the running service.
- **Storage layout:** Venvs, FastEmbed model cache (`BAAI/bge-base-en-v1.5`), and vector indices live under `/var/tmp/memory_bench` (symlinked at `/workspace/memory_bench`, on `/dev/vdc` with >40 GB free) and are excluded from git.

---

## Hybrid v6 (deployed Dec 30, 2026, 3:16 AM PT)

- Raw 100-message recall@5: **90% strict / 91% semantic** (v5: 74% / 76%). Fresh held-out 100: **91% / 92%** (v5: 69% / 71%).
- Supersession: **25/25**. Live p50 **194 ms**, p95 299 ms.
- Adds doc2query expansion (`hybrid_v2_data/d2q.json`, `hybrid_v2_data/v2_d2q.npy`): a DeepSeek-written question per message, indexed by bge-base and BM25. Superseded messages can appear in ranks 2–5; rank #1 stays Hybrid v5's rank #1.
- `memory_ingest.py` maintains the doc2query files for new messages.

## Health check

- `research/memory/memory_healthcheck.py`, run every 5 minutes by cron (`*/5 * * * *`). Calls `GET /health` (5 s timeout).
- On failure it makes sure `run_memory_service.sh` is alive (starts it if not), or kills only a hung `memory_service.py` so the loop restarts it, then waits up to 300 s for recovery (cold start measured ~166 s on Dec 30 under heavy load).
- Every failure and restart is appended to `research/memory/memory_service_incidents.jsonl`.
- If the restart fails, or there are more than 3 restarts in an hour, it appends to `research/memory/ISSUES_ALERT.flag`. **This is a flag file only:** the repo has no Issues-bot intake queue, and nothing forwards the flag to the Issues bot automatically. Whoever reviews `research/memory/` (or a routine that reads this file) has to pass it on.
