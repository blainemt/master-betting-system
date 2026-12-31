#!/usr/bin/env python3
"""Blaine Instruction Memory Service (Hybrid v6 = Hybrid v5 + doc2query expansion channels, superseded messages visible in ranks 2-5, v5 rank #1 pinned: Two-Tier Core Active Rules + Dual-Vector bge-base + Dual-BM25 + 2086-node ContextGraph)."""

import json
import os
import re
import threading
import time
from typing import List, Optional

import numpy as np
import uvicorn
from fastapi import FastAPI
from fastembed import TextEmbedding
from pydantic import BaseModel
from rank_bm25 import BM25Okapi

DATA_DIR = os.environ.get("BLAINE_MEMORY_DATA_DIR", "/var/tmp/memory_bench/hybrid_v2_data")
CACHE_DIR = os.environ.get("FASTEMBED_CACHE_PATH", "/var/tmp/memory_bench/hf_cache/fastembed")
HOST = os.environ.get("BLAINE_MEMORY_HOST", "127.0.0.1")
PORT = int(os.environ.get("BLAINE_MEMORY_PORT", "8798"))
BGE_PREFIX = "Represent this sentence for searching relevant passages: "

SYNONYMS = {
    "ncaab": "college basketball ncaab no college rule",
    "college basketball": "ncaab college basketball no college rule",
    "cash-out": "cash out cashout auto-cash-out off",
    "cashout": "cash out cash-out auto-cash-out off",
    "prot": "protected picks prot toggle",
    "protected": "prot protected picks toggle",
    "stake": "stake dollar ticket $2.50 250x scale",
    "stakes": "stake dollar ticket $2.50 250x scale",
    "units": "units plain dollars dont bet with units",
    "disk": "disk storage space silently fix never raise",
    "storage": "disk storage space silently fix never raise",
    "codex": "codex openai no longer using codex",
    "runpod": "runpod agent37 compute usage done",
    "agent37": "agent37 runpod compute usage done",
    "dabble": "dabble 16-leg 16 team parlays",
    "fill": "fill quote odds best-effort try your best to fill standard rule",
    "alternate": "alt line side-first 50/50 main line secure side player props totals",
    "alt": "alt line side-first 50/50 main line secure side player props totals",
    "floor": "floor 85% per-leg ladder",
    "personality": "personality agent role assigned",
    "personalities": "personality agent role assigned",
    "soccer": "soccer tennis ufc 6 core sports stay out",
    "github": "github pro mirror daily upload",
    "backup": "backup google drive restore bulletproof",
    "playing time": "playing time minutes injuries tablestakes",
    "minutes": "playing time minutes injuries tablestakes",
    "sell": "sell picks app kalshi dabble",
    "confirm": "never ask stop asking dont ask trust you",
    "confirmation": "never ask stop asking dont ask trust you",
    "accuracy": "75% main lines extrapolate alt lines",
    "forget": "remember everything context graph keep context never forget",
    "forgetting": "remember everything context graph keep context never forget",
    "spend": "full reign $250 autonomous spending budget",
    "spending": "full reign $250 autonomous spending budget",
    "authority": "full reign $250 autonomous spending budget",
}

def tokenize(text: str) -> List[str]:
    return [w for w in re.findall(r"[a-z0-9\$%\.+/-]+", (text or "").lower()) if len(w) > 1]

def expand_query(q: str) -> str:
    ql = q.lower()
    extras = [v for k, v in SYNONYMS.items() if k in ql]
    return (q + " " + " ".join(extras[:3])).strip() if extras else q


class HybridMemoryIndex:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.embedder = TextEmbedding(model_name="BAAI/bge-base-en-v1.5", cache_dir=CACHE_DIR)
        self.tier1: list = []
        self.tier2: list = []
        self.v1: Optional[np.ndarray] = None
        self.v2_enr: Optional[np.ndarray] = None
        self.v2_raw: Optional[np.ndarray] = None
        self.bm25_t1: Optional[BM25Okapi] = None
        self.bm25_t2_enr: Optional[BM25Okapi] = None
        self.bm25_t2_raw: Optional[BM25Okapi] = None
        self.loaded_at: str = ""
        self.v2_d2q = None
        self.bm25_d2q = None
        self.reload()

    def reload(self) -> dict:
        t0 = time.time()
        with open(os.path.join(DATA_DIR, "service_tier1.json")) as f:
            t1 = json.load(f)
        with open(os.path.join(DATA_DIR, "tier2.json")) as f:
            t2 = json.load(f)
        v1 = np.load(os.path.join(DATA_DIR, "service_v1.npy"))
        v2_enr = np.load(os.path.join(DATA_DIR, "v2.npy"))
        v2_raw = np.load(os.path.join(DATA_DIR, "v2_raw.npy"))
        bm1 = BM25Okapi([tokenize(d["search_text"]) for d in t1])
        bm2_enr = BM25Okapi([tokenize(d["search_text"]) for d in t2])
        bm2_raw = BM25Okapi([tokenize(d["quote"]) for d in t2])
        # Hybrid v6 doc2query expansion (optional; falls back to v5 if missing/misaligned)
        d2q_texts, v2_d2q, bm_d2q = None, None, None
        try:
            p_txt = os.path.join(DATA_DIR, "d2q.json")
            p_vec = os.path.join(DATA_DIR, "v2_d2q.npy")
            if os.path.exists(p_txt) and os.path.exists(p_vec):
                with open(p_txt) as f:
                    d2q_map = json.load(f)
                vec = np.load(p_vec)
                if len(vec) == len(t2):
                    d2q_texts = [d2q_map.get(d["msg_id"]) or d["quote"][:300] for d in t2]
                    v2_d2q = vec
                    bm_d2q = BM25Okapi([tokenize(x) for x in d2q_texts])
        except Exception:
            d2q_texts, v2_d2q, bm_d2q = None, None, None
        with self._lock:
            self.tier1 = t1
            self.tier2 = t2
            self.v1 = v1
            self.v2_enr = v2_enr
            self.v2_raw = v2_raw
            self.bm25_t1 = bm1
            self.bm25_t2_enr = bm2_enr
            self.bm25_t2_raw = bm2_raw
            self.v2_d2q = v2_d2q
            self.bm25_d2q = bm_d2q
            self.loaded_at = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        return {
            "status": "reloaded",
            "tier1_rules": len(t1),
            "tier2_messages": len(t2),
            "reload_sec": round(time.time() - t0, 2),
        }

    def _rank_v5(self, q: str, k: int = 5, include_superseded: bool = False, qv=None) -> list:
        k = max(1, min(int(k), 25))
        q_exp = expand_query(q)
        if qv is None:
            qv = next(self.embedder.embed([BGE_PREFIX + q]))
            qv = qv / (np.linalg.norm(qv) + 1e-12)

        with self._lock:
            t1, t2 = self.tier1, self.tier2
            v1, v2_enr, v2_raw = self.v1, self.v2_enr, self.v2_raw
            bm1 = self.bm25_t1.get_scores(tokenize(q_exp))
            cos1 = v1 @ qv
            bm2 = 0.55 * self.bm25_t2_raw.get_scores(tokenize(q)) + 0.45 * self.bm25_t2_enr.get_scores(tokenize(q_exp))
            cos2_raw = v2_raw @ qv
            cos2_enr = v2_enr @ qv

        cos2 = np.maximum(cos2_raw, cos2_enr)
        rrf1 = {}
        for r, idx in enumerate(np.argsort(-bm1)[:12]):
            if bm1[idx] > 0:
                rrf1[int(idx)] = rrf1.get(int(idx), 0.0) + 1.0 / (15 + r)
        for r, idx in enumerate(np.argsort(-cos1)[:12]):
            rrf1[int(idx)] = rrf1.get(int(idx), 0.0) + 1.35 / (15 + r)

        best_t2_cos = float(np.max(cos2)) if len(cos2) else 0.0
        best_t1 = None
        if rrf1:
            b_idx = max(rrf1.keys(), key=lambda i: rrf1[i] + 0.12 * float(cos1[i]))
            b_cos = float(cos1[b_idx])
            if (b_cos >= 0.68) or (b_cos >= 0.59 and bm1[b_idx] > 6.0 and b_cos >= best_t2_cos - 0.04):
                best_t1 = (t1[b_idx], round(b_cos, 4))

        rrf2 = {}
        for r, idx in enumerate(np.argsort(-bm2)[:70]):
            if bm2[idx] > 0:
                rrf2[int(idx)] = rrf2.get(int(idx), 0.0) + 1.15 / (25 + r)
        for r, idx in enumerate(np.argsort(-cos2)[:70]):
            rrf2[int(idx)] = rrf2.get(int(idx), 0.0) + 1.55 / (25 + r)
        for r, idx in enumerate(np.argsort(-cos2_raw)[:50]):
            rrf2[int(idx)] = rrf2.get(int(idx), 0.0) + 0.85 / (25 + r)

        scored = []
        for idx, base in rrf2.items():
            d = t2[idx]
            if not include_superseded and d["status"] == "superseded":
                continue
            s = base + 0.04 * float(cos2[idx])
            if d["status"] == "superseded":
                s *= 0.25
            elif d["status"] == "pasted_bot_quote":
                s *= 0.35
            if d.get("ts", "") >= "2026-12-26":
                s *= 1.03
            scored.append((s, idx))
        scored.sort(key=lambda x: -x[0])

        results = []
        seen = set()
        if best_t1:
            d, sc = best_t1
            results.append({
                "doc_id": d["doc_id"],
                "kind": d["kind"],
                "status": d["status"],
                "quote": d["quote"],
                "date": d["date_pt"],
                "source_ref": d["source_ref"],
                "score": sc,
            })
            seen.add(re.sub(r"\W+", " ", d["quote"].lower()).strip()[:50])

        for sc, idx in scored:
            d = t2[idx]
            norm = re.sub(r"\W+", " ", d["quote"].lower()).strip()[:50]
            if norm in seen:
                continue
            seen.add(norm)
            results.append({
                "doc_id": d["doc_id"],
                "kind": d["kind"],
                "status": d["status"],
                "quote": d["quote"],
                "date": d["date_pt"],
                "source_ref": d["source_ref"],
                "score": round(float(sc), 4),
            })
            if len(results) >= k:
                break
        return results

    def query(self, q: str, k: int = 5, include_superseded: bool = False) -> list:
        """Hybrid v6. Rank #1 is exactly Hybrid v5's rank #1 (supersession behavior unchanged).
        Ranks 2..k come from v5 fused with doc2query channels, with superseded messages allowed below #1."""
        k = max(1, min(int(k), 25))
        qv = next(self.embedder.embed([BGE_PREFIX + q]))
        qv = qv / (np.linalg.norm(qv) + 1e-12)
        base = self._rank_v5(q, k=k, include_superseded=include_superseded, qv=qv)
        with self._lock:
            have = self.v2_d2q is not None and len(self.v2_d2q) == len(self.tier2)
        if not have or not base:
            return base
        tail = self._rank_v6_tail(q, k=k + 6, qv=qv)
        out = [base[0]]
        seen_ids = {base[0]["doc_id"]}
        seen_norm = {re.sub(r"\W+", " ", base[0]["quote"].lower()).strip()[:50]}
        for r in tail:
            if r["doc_id"] in seen_ids:
                continue
            n = re.sub(r"\W+", " ", r["quote"].lower()).strip()[:50]
            if n in seen_norm:
                continue
            seen_ids.add(r["doc_id"])
            seen_norm.add(n)
            out.append(r)
            if len(out) >= k:
                break
        return out

    def _rank_v6_tail(self, q: str, k: int, qv=None) -> list:
        W_D2Q, W_BM_D2Q = 2.5, 1.2
        q_exp = expand_query(q)
        if qv is None:
            qv = next(self.embedder.embed([BGE_PREFIX + q]))
            qv = qv / (np.linalg.norm(qv) + 1e-12)
        with self._lock:
            t2 = self.tier2
            bm2 = 0.55 * self.bm25_t2_raw.get_scores(tokenize(q)) + 0.45 * self.bm25_t2_enr.get_scores(tokenize(q_exp))
            cos2_raw = self.v2_raw @ qv
            cos2 = np.maximum(cos2_raw, self.v2_enr @ qv)
            cos_d2q = self.v2_d2q @ qv
            bm_d2q = self.bm25_d2q.get_scores(tokenize(q))
        acc = {}

        def add(scores, w, depth, positive=False):
            for r, idx in enumerate(np.argsort(-scores)[:depth]):
                if positive and scores[idx] <= 0:
                    continue
                acc[int(idx)] = acc.get(int(idx), 0.0) + w / (25 + r)

        add(bm2, 1.15, 70, True)
        add(cos2, 1.55, 70)
        add(cos2_raw, 0.85, 50)
        add(cos_d2q, W_D2Q, 70)
        add(bm_d2q, W_BM_D2Q, 70, True)
        scored = []
        for idx, b in acc.items():
            d = t2[idx]
            x = b + 0.04 * float(cos2[idx])
            if d["status"] == "pasted_bot_quote":
                x *= 0.35
            if d.get("ts", "") >= "2026-12-26":
                x *= 1.03
            scored.append((x, idx))
        scored.sort(key=lambda z: -z[0])
        out = []
        for x, idx in scored[:k]:
            d = t2[idx]
            out.append({
                "doc_id": d["doc_id"], "kind": d["kind"], "status": d["status"], "quote": d["quote"],
                "date": d["date_pt"], "source_ref": d["source_ref"], "score": round(float(x), 4),
            })
        return out


app = FastAPI(title="Blaine Instruction Memory Service", version="1.0.0")
index = HybridMemoryIndex()


class QueryRequest(BaseModel):
    q: str
    k: int = 5
    include_superseded: bool = False


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model": "BAAI/bge-base-en-v1.5",
        "engine": "hybrid_v6" if index.v2_d2q is not None else "hybrid_v5",
        "doc2query_docs": int(len(index.v2_d2q)) if index.v2_d2q is not None else 0,
        "tier1_rules": len(index.tier1),
        "tier2_messages": len(index.tier2),
        "loaded_at": index.loaded_at,
    }


@app.post("/query")
def post_query(req: QueryRequest):
    t0 = time.perf_counter()
    results = index.query(req.q, k=req.k, include_superseded=req.include_superseded)
    return {
        "query": req.q,
        "k": req.k,
        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "results": results,
    }


@app.post("/reload")
def post_reload():
    return index.reload()


if __name__ == "__main__":
    uvicorn.run(app, host=HOST, port=PORT, log_level="info")
