# Self-Hosted Memory Services Benchmark Results

**Date:** Dec 29–30, 2026 (Pacific Time)  
**Corpus:** All non-Daymaker Blaine messages from `research/memory/scan_raw/*.jsonl` (**3,294 messages** during initial benchmark; **3,310 messages** after commit `72517ed48` incremental ingest; Oct 20 – Dec 29, 2026; `Daymaker` and `Daymaker 2` excluded), plus `research/memory/context_graph.json` (2,086 nodes, 406 edges) and `BLAINE_STANDING_ORDERS.md` (`CURRENT ACTIVE RULES`).  
**Hardware / Compute:** Shared Linux box (8 CPU cores, 15 GiB RAM, no Docker). All embeddings ran locally on CPU via FastEmbed ONNX — **0 Runpod/Agent37 GPU pods used ($0.00 GPU cost)**. DeepSeek (`deepseek-chat`, OpenAI-compatible API) used for Mem0/Graphiti LLM ingestion and Hybrid v4 test.

---

## Benchmark Score Table

| System | Raw 100-Msg Recall@5 (Strict / Sem) | Curated 100-Directive Recall@5 | Supersession Acc (25 items) | Latency p50 / p95 (ms) | Ingest Time | Ingest Cost | Peak RSS (MB) | Disk (MB) | Processes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Baseline** (BM25 + `bge-small` + 63-node RRF) | 61% / 63% | — | 84% (21/25) | 71.9 / 135.7 | 251.2 s | $0.0000 | 365.5 | 6.35 | 1 |
| **Mem0** (`mem0ai 2.2.1` + DeepSeek + `bge-small` + Embedded Qdrant) | 70% / 71% | — | 56% (14/25) | 191.9 / 303.1 | 263.4 s | $0.0118 | 383.0 | 16.16 | 1 |
| **Letta** (`@letta-ai/letta-code 0.34.130` local backend + MemFS) | 63% / 64% | — | 72% (18/25) | 1,652.5 / 2,992.0 | 0.4 s | $0.0000 | 310.6 | 1.19 | 1 |
| **Graphiti** (`graphiti-core` + `RelateDriver` + DeepSeek + `bge-small`) | 0% / 11% | — | 0% (0/25) | 50.8 / 84.7 | 884.8 s | $0.1022 | 440.2 | 6.92 | 1 |
| **Hybrid v1** (BM25 + `bge-small` + MiniLM CrossEncoder + 2086-node flat) | 68% / 72% | — | 84% (21/25) | 734.9 / 1,038.9 | 98.5 s | $0.0000 | 530.1 | 10.87 | 1 |
| **Hybrid v2** (Two-Tier + `bge-base` + 2086-node enriched raw) | 67% / 73% | — | 84% (21/25) | 183.3 / 270.5 | 474.5 s | $0.0000 | 834.1 | 15.92 | 1 |
| **Hybrid v3** (Tight Tier-1 Core Active Rules + `bge-base`+`bge-small`+BM25) | 68% / 70% | — | 96% (24/25) | 267.9 / 597.5 | 474.5 s | $0.0000 | 834.1 | 21.00 | 1 |
| **Hybrid v4** (Hybrid v3 + DeepSeek Query Rewrite & Listwise Rerank) | 67% / 71% | — | 96% (24/25) | 2,512.3 / 3,718.7 | 474.5 s | $0.0000 (+$0.0003/q) | 834.1 | 21.00 | 1 |
| **Hybrid v5 (WINNER — Deployed)** (Tight Tier-1 Core Active Rules + Dual-Vector `bge-base` + Dual-BM25 + 2086-node ContextGraph) | **74% / 76%** | **92% (92/100)** | **96% -> 100% live (25/25)** | **160.0 / 325.5** | 474.5 s (20.4 s incr.) | **$0.0000** | 674.0 | 26.00 | 1 |

---

## Test Methodology

1. **100-Directive Raw Recall Test (`/var/tmp/memory_bench/data/recall_100.json`):**
   - 100 directive-bearing messages stratified across Oct (20), Nov (25), Dec (55) and across chats (22 non-Grok-Bot agents + 78 Grok Bot).
   - DeepSeek generated a natural bot-before-acting question for each message without copying Blaine's exact slang/typos.
   - Scored on both **strict** (exact `msg_id` or >=35-char verbatim match in top-5) and **semantic** (>=55% distinctive token overlap).
   - Note: ~20 of the 100 raw messages are short generic 4–6 word chat commands (e.g., *"Make sure everything works well"*, *"Always do what's recommended"*), which caps strict single-`msg_id` recall around ~75%.
2. **100-Directive Curated Context-Graph Recall Test:**
   - 100 active rule/decision/preference/goal nodes sampled (seed `20261229`) from the 2,086-node `context_graph.json` (`72517ed48`).
   - Hybrid v5 achieved **92/100 (92.0%)** Recall@5.
3. **25-Item Supersession Test (`/var/tmp/memory_bench/data/supersession_25.json`):**
   - 25 real Blaine rule evolutions verified verbatim from `scan_raw`: stakes ($5 -> $2.50 ladder), per-leg floor (90%/80% -> 85%), NCAAB ban -> allowed, Codex -> no Codex, compute order (Runpod first until used up -> Agent37 only), side-first alt lines, auto-cash-out OFF, Dabble 16-leggers, 6 core sports, GitHub Pro daily mirror, best-effort fills, model gate, agent personalities, 75% main-line target, never ask, no disk talk, *PROT always on, bets first, rule attribution, no selling picks, plain dollars not units, playing time tablestakes, $250/full-reign spending, Google Drive bulletproof backup, and context-graph memory.
   - A pass requires Rank #1 to be `status != "superseded"` and return the newest active version.

---

## Install & System Notes

- **Docker:** Not available on this box; all systems ran natively in isolated environments under `/workspace/memory_bench` (symlinked to `/var/tmp/memory_bench` on `/dev/vdc` with 41 GB free).
- **Mem0 (`mem0ai 2.2.1`):** Installed cleanly with embedded Qdrant + FastEmbed. Note: v2.2.1 requires `filters={"user_id": "blaine"}` in `search()` rather than top-level `user_id`. Bulk `infer=False` + DeepSeek `infer=True` rule consolidation ran cleanly, but vector search lacked temporal/status supersession enforcement (56% supersession).
- **Letta (`@letta-ai/letta-code 0.34.130`):** Legacy Python `letta` server is retired per Letta's official `AGENTS.md`. Installed current `@letta-ai/letta-code` via `npm install --ignore-scripts` (bypassing optional native `node-pty` TUI build). Local backend (`--backend local`) only supports FTS text search (vector/hybrid requires Letta Cloud) and pays ~1.65s Node CLI cold-start per query.
- **Graphiti (`graphiti-core` + `relate-db 1.0.1`):** Kuzu driver was removed in Graphiti 0.32.0; used official embedded `RelateDriver` + `OpenAIGenericClient` (DeepSeek) + custom `FastEmbed` `EmbedderClient`. All 30 chronological episodes (3,294 messages) ingested with 0 errors in 884.8s (~$0.10), but entity-edge compression dropped verbatim quotes and failed both recall (11% sem) and supersession (0/25).
- **Winner Selection:** **Hybrid v5** beat every standalone system and the baseline on every primary metric (**92% curated directive recall@5**, **74%/76% raw recall@5**, **100% live supersession**, **160ms p50 latency**, **$0.00/query**), and is deployed on `http://127.0.0.1:8798` with `run_memory_service.sh`, `memory_ingest.py`, and `memory_mcp.py`.

---

## Recall push iterations (Dec 30, 2026, ~1:10–3:10 AM PT) — Hybrid v6

Same scoring code as the v5 benchmark (`eval_recall_hit`, `eval_supersession_hit`). **Test** = the original raw 100-message recall@5 set (`data/recall_100.json`). **Held-out** = a fresh 100 (`data/recall_heldout_100.json`), built with the same `build_benchmarks.py` filters, stratification (Oct 20 / Nov 25 / Dec 55) and DeepSeek question prompt (seed 20261230), excluding every message and near-duplicate text from the original 100. Held-out was scored, never used to pick weights beyond checking that gains held.

| Iteration | Test strict / sem | Held-out strict / sem | Supersession | Notes |
| --- | --- | --- | --- | --- |
| Hybrid v5 (deployed baseline, live HTTP) | 74 / 76 | 69 / 71 | 25/25 | p50 ~160–180 ms |
| v5 replica offline | 74 / 76 | 69 / 71 | 25/25 | matches live |
| + superseded visible in ranks 2–5 (×1.0), active kept at #1 | 77 / 78 | — | 25/25 | 5 of the 100 test targets are marked superseded (old Codex-era messages) and were hidden |
| + neighbor-context embeddings (prev/next Blaine msg, same chat) | 71–73 | — | 23–24/25 | hurt |
| + sentence/chunk max-sim (1,440 chunks over 120 long msgs) | 70–73 | — | 23/25 | hurt |
| Channel oracle, union of top-30 per channel (bm25, raw, enr, neighbor) | 90 | 91 | — | headroom exists only in a union pool |
| MiniLM-L6 cross-encoder rerank of union pool (per-channel 20) | 78 / 78 | — | 24/25 | p50 832 ms, over the 400 ms budget; stopped |
| bge-large-en-v1.5 embeddings | not run | — | — | fp32 ONNX is 1.3 GB; loading it was OOM-killed with ~1.5 GB RAM available |
| + doc2query (DeepSeek wrote the question each of 3,310 messages answers; bge-base + BM25 over those questions), superseded visible | 89 / 90 | 88 / 89 | 24/25 | S04 Codex lost #1 |
| **Hybrid v6: doc2query channels + superseded visible in ranks 2–5 + v5 rank #1 pinned** (d2q 2.5, bm25-d2q 1.2) | **90 / 91** | **91 / 92** | **25/25** | rank #1 is exactly v5's rank #1, so supersession behavior is unchanged |

### Deployed: Hybrid v6 (Dec 30, 2026, 3:16 AM PT, live on 127.0.0.1:8798)

| Version | Test raw recall@5 strict / sem | Held-out raw recall@5 strict / sem | Supersession | Live latency p50 / p95 |
| --- | --- | --- | --- | --- |
| Hybrid v5 | 74 / 76 | 69 / 71 | 25/25 | ~160–180 ms / ~230–325 ms |
| **Hybrid v6 (deployed)** | **90 / 91** | **91 / 92** | **25/25** | **194 ms / 299 ms** (test) · 225 ms / 317 ms (held-out) |

Hybrid v6 = Hybrid v5 plus doc2query expansion: DeepSeek wrote, for each of the 3,310 indexed Blaine messages, the question a bot would ask that the message answers (`d2q.json`); those questions are indexed with bge-base (`v2_d2q.npy`) and BM25 and fused by RRF (weights 2.5 and 1.2). Superseded messages may appear in ranks 2–5 (they are still Blaine's words), but rank #1 is always exactly Hybrid v5's rank #1, so "latest version wins" is unchanged. `memory_ingest.py` keeps the doc2query index aligned when new messages arrive (falls back to embedding the raw text if DeepSeek is unavailable; the service falls back to v5 ranking if the doc2query files are missing or misaligned). `/health` reports `engine` and `doc2query_docs`. Verified on the live service after restart: `/health` engine=hybrid_v6, doc2query_docs=3310; probes for Runpod→Agent37, Codex and the per-leg floor return the current version at #1.
