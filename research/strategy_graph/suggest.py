#!/usr/bin/env python3
"""Generate candidate signal x sport-market tests from graph.json.

Zero-token, deterministic (fixed seeds). Methods:
  * Adamic-Adar and common neighbours on the hypothesis-bridged projection
  * node2vec (pure NumPy/SciPy implementation: biased random walks + skip-gram
    with negative sampling) cosine similarity
  * spectral embedding (normalised Laplacian eigenvectors) cosine similarity
Candidates are signal/model nodes paired with sport:market cells that have no
tested or proposed edge. Already-tried pairs are removed by graph edges and by a
keyword co-mention check over queue titles, ideas, scout hypotheses, the edge-scout
idea bank, the ledgers, MASTER_FINDINGS, the experiment log and negative results.
Killed hypotheses' signal-cell pairs are removed.

Usage: python3 suggest.py   (reads graph.json, writes candidates.json and IDEAS.md)
"""
import json, math, os, re, glob, datetime
from collections import Counter, defaultdict
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import eigsh

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
CORE = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"]

import sys
sys.path.insert(0, HERE)
import build_graph as bg  # reuse taxonomy regexes

graph = json.load(open(os.path.join(HERE, "graph.json")))
NODES = {n["id"]: n for n in graph["nodes"]}
EDGES = graph["edges"]
META = graph["metadata"]

# ------------------------------------------------------------------ adjacency
EDGE_W = {"helped": 2.0, "helped_fix": 1.0, "inconclusive": 0.6, "inconclusive_positive": 0.8,
          "failed": 0.3, "tested_together": 0.5, "proposed_together": 0.25, "depends_on": 0.3,
          "child_of": 0.5, "correlation": 0.5, "applies_to": 0.2}
ids = sorted(NODES)
idx = {n: i for i, n in enumerate(ids)}
N = len(ids)
rows, cols, vals = [], [], []
for e in EDGES:
    w = EDGE_W.get(e["type"], 0.2) * (1.0 + math.log1p(e["count"]))
    if e["type"] == "correlation":
        w = max(0.05, abs(e["weight"]))
    a, b = idx[e["source"]], idx[e["target"]]
    rows += [a, b]; cols += [b, a]; vals += [w, w]
A = sp.csr_matrix((vals, (rows, cols)), shape=(N, N))
A.sum_duplicates()

# ------------------------------------------------------------------ node2vec
def node2vec_embeddings(A, dim=48, walks_per_node=6, walk_len=20, p=1.0, q=0.5, window=4,
                        epochs=2, neg=3, seed=7):
    rng = np.random.default_rng(seed)
    indptr, indices, data = A.indptr, A.indices, A.data
    nbrs = [indices[indptr[i]:indptr[i + 1]] for i in range(N)]
    wts = [data[indptr[i]:indptr[i + 1]] for i in range(N)]
    nbrset = [set(x.tolist()) for x in nbrs]
    walks = []
    for _ in range(walks_per_node):
        for s in rng.permutation(N):
            if len(nbrs[s]) == 0:
                continue
            walk = [int(s)]
            while len(walk) < walk_len:
                cur = walk[-1]
                nb = nbrs[cur]
                if len(nb) == 0:
                    break
                w = wts[cur].astype(float).copy()
                if len(walk) > 1:
                    prev = walk[-2]
                    for j, x in enumerate(nb):
                        if x == prev:
                            w[j] /= p
                        elif x not in nbrset[prev]:
                            w[j] /= q
                w /= w.sum()
                walk.append(int(rng.choice(nb, p=w)))
            walks.append(walk)
    deg = np.asarray(A.sum(axis=1)).ravel()
    noise = np.power(deg + 1e-9, 0.75); noise /= noise.sum()
    W_in = (rng.random((N, dim)) - 0.5) / dim
    W_out = np.zeros((N, dim))
    lr0 = 0.025
    total = epochs * len(walks)
    step = 0
    for ep in range(epochs):
        for wi in rng.permutation(len(walks)):
            walk = walks[wi]
            step += 1
            lr = max(lr0 * (1 - step / total), lr0 * 0.0001)
            for i, u in enumerate(walk):
                lo, hi = max(0, i - window), min(len(walk), i + window + 1)
                for j in range(lo, hi):
                    if j == i:
                        continue
                    v = walk[j]
                    negs = rng.choice(N, size=neg, p=noise)
                    vu = W_in[u].copy()
                    s_pos = 1 / (1 + np.exp(-np.clip(vu @ W_out[v], -10, 10)))
                    grad_u = (1 - s_pos) * W_out[v]
                    W_out[v] += lr * (1 - s_pos) * vu
                    for k in negs:
                        s_neg = 1 / (1 + np.exp(-np.clip(vu @ W_out[k], -10, 10)))
                        grad_u -= s_neg * W_out[k]
                        W_out[k] -= lr * s_neg * vu
                    W_in[u] += lr * grad_u
    E = W_in + W_out
    E /= (np.linalg.norm(E, axis=1, keepdims=True) + 1e-12)
    return E

def spectral_embeddings(A, dim=48):
    deg = np.asarray(A.sum(axis=1)).ravel()
    dinv = 1.0 / np.sqrt(np.maximum(deg, 1e-12))
    Dm = sp.diags(dinv)
    L = sp.eye(N) - Dm @ A @ Dm
    k = min(dim + 1, N - 2)
    vals, vecs = eigsh(L.tocsc(), k=k, which="SM", tol=1e-4, v0=np.ones(N))
    order = np.argsort(vals)
    E = vecs[:, order][:, 1:]
    E /= (np.linalg.norm(E, axis=1, keepdims=True) + 1e-12)
    return E

# ------------------------------------------------------------------ pair stats
LEFT_TYPES = ("signal", "model")
left = [n for n in ids if NODES[n]["type"] in LEFT_TYPES]
cells = [n for n in ids if NODES[n]["type"] == "sport_market" and NODES[n].get("sport") in CORE]

# hypothesis -> neighbours
hyp_left = defaultdict(set)    # hyp -> left nodes
hyp_cells = defaultdict(set)   # hyp -> cells
left_hyps = defaultdict(set)
cell_hyps = defaultdict(set)
for e in EDGES:
    a, b = e["source"], e["target"]
    for x, y in ((a, b), (b, a)):
        if NODES[x]["type"] == "hypothesis":
            if NODES[y]["type"] in LEFT_TYPES:
                hyp_left[x].add(y); left_hyps[y].add(x)
            elif NODES[y]["type"] == "sport_market":
                hyp_cells[x].add(y); cell_hyps[y].add(x)

pair_edges = defaultdict(Counter)  # (left, cell) -> edge type counts
for e in EDGES:
    a, b = e["source"], e["target"]
    for x, y in ((a, b), (b, a)):
        if NODES[x]["type"] in LEFT_TYPES and NODES[y]["type"] == "sport_market":
            pair_edges[(x, y)][e["type"]] += e["count"]

VERD = {n: NODES[n].get("verdict") for n in ids if NODES[n]["type"] == "hypothesis"}
POSV = {"helped": 1.0, "helped_proxy": 0.5, "fix": 0.4}

def verdict_score(h):
    v = VERD.get(h)
    if v in POSV:
        return POSV[v]
    if v in ("failed", "killed"):
        return -1.0
    if v == "inconclusive":
        n = NODES[h]
        lo = (n.get("ci") or [None])[0]
        return 0.25 if (lo is not None and lo > 0) else 0.0
    return None  # untested

def neighbourhood_prior(hs):
    vals = [verdict_score(h) for h in hs]
    vals = [v for v in vals if v is not None]
    if not vals:
        return 0.0, 0, 0, 0
    pos = sum(1 for v in vals if v > 0)
    neg = sum(1 for v in vals if v < 0)
    return float(np.mean(vals)), len(vals), pos, neg

# ------------------------------------------------------------------ keyword dedupe corpus
def load_corpus():
    docs = []  # (source, text)
    q = json.load(open(os.path.join(ROOT, "research/freebuff_runs/queue/queue.json")))["items"]
    for it in q:
        docs.append(("queue:" + it["id"], " ".join(str(it.get(k, "")) for k in ("title", "domain", "hypothesis"))))
    for p in ["research/ideas/ideas.jsonl", "research/scout/hypotheses.jsonl", "research/edge_scout/idea_bank.jsonl"]:
        fp = os.path.join(ROOT, p)
        if not os.path.exists(fp):
            continue
        for ln in open(fp, encoding="utf-8"):
            try:
                r = json.loads(ln)
            except Exception:
                continue
            docs.append((p, " ".join(str(r.get(k, "")) for k in ("id", "title", "hypothesis", "test", "sport", "market", "market_type", "factor", "stat", "claim"))))
    for p in sorted(glob.glob(os.path.join(ROOT, "research/creative/*.csv"))):
        docs.append((os.path.relpath(p, ROOT), open(p, encoding="utf-8", errors="replace").read()))
    for p in ["research/freebuff_runs/MASTER_FINDINGS.md", "research/strategy_lab/EXPERIMENT_LOG.md",
              "research/NEGATIVE_RESULTS.md", "research/playbook/PLAYBOOK.md", "research/ideas/IDEAS.md"]:
        fp = os.path.join(ROOT, p)
        if os.path.exists(fp):
            txt = open(fp, encoding="utf-8", errors="replace").read()
            # split markdown into sections/lines so co-mention is local
            parts = re.split(r"\n(?=#{2,3} )", txt)
            for part in parts:
                if p.endswith("NEGATIVE_RESULTS.md"):
                    for line in part.splitlines():
                        docs.append((p, line))
                else:
                    docs.append((p, part[:6000]))
    for p in sorted(glob.glob(os.path.join(ROOT, "research/creative/*.md"))):
        docs.append((os.path.relpath(p, ROOT), open(p, encoding="utf-8", errors="replace").read()))
    return docs

CORPUS = load_corpus()
DOC_TAGS = []
for src, txt in CORPUS:
    DOC_TAGS.append((src, set(bg.sports_in(txt)), set(bg.tags(txt, bg.MARKET_RE)),
                     set(bg.tags(txt, bg.SIGNAL_RE)) | set(bg.tags(txt, bg.MODEL_RE))))

MARKET_GROUP = {
    "props_generic": bg.PROP_MARKETS | {"props_generic"},
}

def keyword_hits(left_id, sport, market):
    key = left_id.split(":", 1)[1]
    mks = MARKET_GROUP.get(market, {market})
    hits = Counter()
    for src, sps, ms, ls in DOC_TAGS:
        if key in ls and sport in sps and (ms & mks or market in ("props_generic",)):
            hits[src.split(":")[0]] += 1
    return hits

# ------------------------------------------------------------------ cost model
LAKE = META.get("lake_tables", {})

def cost_for(sport, market):
    """Cost multiplier >= 1 and a note. Based on documented coverage gaps and lake tables."""
    notes = []
    cost = 1.0
    is_prop = market.startswith("prop")
    if sport == "MLB":
        cost *= 3.0; notes.append("MLB lacks historical prices (no odds_hist props, no Kalshi ladder in creative cache)")
    if sport == "NCAAB" and is_prop:
        cost *= 2.5; notes.append("NCAAB props only Dec 15-24 2026 (<15 dates)")
    if sport == "NFL" and is_prop:
        cost *= 2.0; notes.append("NFL Kalshi props under 15 dates")
    if sport == "NHL" and (is_prop or market in ("alt_ladder", "spread", "total", "team_total")):
        cost *= 1.6; notes.append("NHL alt ladders gap Jan 7-Dec 16 2026")
    if sport == "NCAAF" and is_prop:
        cost *= 3.0; notes.append("no NCAAF player props in lake/odds_hist")
    if market in ("combo_parlay", "rfq"):
        cost *= 1.3; notes.append("combo tests need recorded RFQ quotes; no naive pA*pB baselines")
    tabs = LAKE.get(sport, {})
    if not tabs:
        cost *= 1.5; notes.append("no lake tables")
    return cost, notes

FEATURE_TABLES = {
    "shot_profile": {"NBA": ["player_shot_locations", "team_shot_locations"]},
    "expected_goals": {"NHL": ["moneypuck_games", "moneypuck_team_season"]},
    "goalie": {"NHL": ["player_box"]},
    "weather_wind": {"NFL": ["games"]},
    "officials": {"NFL": ["games"]},
    "back_to_back_rest": {"NFL": ["games"]},
}

def feature_available(left_id, sport):
    key = left_id.split(":", 1)[1]
    need = FEATURE_TABLES.get(key)
    if not need:
        return True, ""
    tabs = need.get(sport)
    if tabs is None:
        return False, f"{key} data not in lake for {sport}"
    have = LAKE.get(sport, {})
    if all(t in have for t in tabs):
        return True, ""
    return False, f"{key} tables missing for {sport}"

SPORT_ONLY_SIGNALS = {
    "goalie": {"NHL"}, "expected_goals": {"NHL"},
    "weather_wind": {"NFL", "NCAAF", "MLB"}, "surface": {"NFL", "NCAAF", "MLB"},
    "officials": set(CORE),
}
PROP_ONLY = {"dnp_minutes_collapse", "leg_shape_yes_low_no_high", "minutes_rotation", "vacated_usage",
             "same_player_cross_stat", "foul_trouble", "bench_depth"}

def plausible(left_id, sport, market):
    key = left_id.split(":", 1)[1]
    if key in SPORT_ONLY_SIGNALS and sport not in SPORT_ONLY_SIGNALS[key]:
        return False
    if key in PROP_ONLY and not (market.startswith("prop") or market in ("alt_ladder", "combo_parlay")):
        return False
    if market.startswith("prop") and sport == "NCAAF":
        return False
    if key == "prop_strikeouts":
        return False
    return True

# ------------------------------------------------------------------ main
def main():
    n2v = node2vec_embeddings(A)
    spec = spectral_embeddings(A)
    # projection neighbours for AA / CN: left -> hypotheses -> cells
    left_cells_via = defaultdict(set)
    for l in left:
        for h in left_hyps[l]:
            left_cells_via[l] |= hyp_cells[h]
    deg_h = {h: len(hyp_left[h]) + len(hyp_cells[h]) for h in VERD}

    killed_pairs = set()
    for h, v in VERD.items():
        if v == "killed":
            for l in hyp_left[h]:
                for c in hyp_cells[h]:
                    killed_pairs.add((l, c))

    cands = []
    excluded = Counter()
    for l in left:
        lkey = l.split(":", 1)[1]
        l_prior, l_n, l_pos, l_neg = neighbourhood_prior(left_hyps[l])
        for c in cells:
            sport, market = NODES[c]["sport"], NODES[c]["market"]
            pe = pair_edges.get((l, c), Counter())
            if pe.get("tested_together") or pe.get("helped") or pe.get("failed") or pe.get("inconclusive") or pe.get("helped_fix"):
                excluded["tested_edge"] += 1; continue
            if pe.get("proposed_together"):
                excluded["proposed_edge"] += 1; continue
            if (l, c) in killed_pairs:
                excluded["killed"] += 1; continue
            if not plausible(l, sport, market):
                excluded["implausible"] += 1; continue
            ok, why = feature_available(l, sport)
            if not ok:
                excluded["feature_missing"] += 1; continue
            kh = keyword_hits(l, sport, market)
            if sum(kh.values()) > 0:
                excluded["keyword_comentions"] += 1; continue
            # common neighbours = hypotheses touching both
            common = left_hyps[l] & cell_hyps[c]
            cn = len(common)
            aa = sum(1.0 / math.log(deg_h[h]) for h in common if deg_h.get(h, 0) > 1)
            s_n2v = float(n2v[idx[l]] @ n2v[idx[c]])
            s_spec = float(spec[idx[l]] @ spec[idx[c]])
            c_prior, c_n, c_pos, c_neg = neighbourhood_prior(cell_hyps[c])
            # cross-sport transfer: same left node helped/fix on same market in another sport
            transfer = []
            for c2 in cells:
                if c2 == c or NODES[c2]["market"] != market:
                    continue
                pe2 = pair_edges.get((l, c2), Counter())
                hp = pe2.get("helped", 0) + 0.5 * pe2.get("helped_fix", 0)
                if hp > 0:
                    transfer.append((c2, hp, pe2.get("failed", 0)))
            t_bonus = sum(hp / (hp + fl + 1.0) for _, hp, fl in transfer)
            # positive inconclusive ledger cells
            inc_pos = pe.get("inconclusive_positive", 0)
            fail_share = l_neg / max(1, l_pos + l_neg)
            prior = 0.5 * l_prior + 0.3 * c_prior + 0.2 * math.tanh(t_bonus)
            ev = max(0.0, prior + 0.05) * (1.0 + 0.1 * inc_pos)
            ev *= (1.0 - 0.5 * max(0.0, fail_share - 0.8) / 0.2)  # penalise failure-dominated neighbourhoods
            cost, notes = cost_for(sport, market)
            cands.append({
                "left": l, "cell": c, "sport": sport, "market": market,
                "cn": cn, "aa": round(aa, 4), "n2v": round(s_n2v, 4), "spectral": round(s_spec, 4),
                "left_prior": round(l_prior, 4), "left_n": l_n, "left_pos": l_pos, "left_neg": l_neg,
                "cell_prior": round(c_prior, 4), "cell_n": c_n,
                "transfer": [(t[0], round(t[1], 2), t[2]) for t in sorted(transfer, key=lambda x: -x[1])[:4]],
                "transfer_bonus": round(t_bonus, 4), "fail_share": round(fail_share, 3),
                "ev": round(ev, 5), "cost": cost, "cost_notes": notes,
            })
    # normalise link-prediction scores to ranks in [0,1] and blend
    def rank01(key):
        vals = np.array([c[key] for c in cands], dtype=float)
        order = vals.argsort().argsort()
        return order / max(1, len(vals) - 1)
    if cands:
        r_aa, r_cn, r_n2v, r_spec = rank01("aa"), rank01("cn"), rank01("n2v"), rank01("spectral")
        for i, c in enumerate(cands):
            lp = 0.3 * r_aa[i] + 0.2 * r_cn[i] + 0.3 * r_n2v[i] + 0.2 * r_spec[i]
            c["link_score"] = round(float(lp), 4)
            c["score"] = round(float(c["ev"] * (0.5 + lp) / c["cost"]), 5)
    cands.sort(key=lambda c: (-c["score"], c["left"], c["cell"]))
    out = {
        "generated_at_pt": datetime.datetime.now().astimezone().strftime("%Y-%m-%d %I:%M %p PT"),
        "graph_built_at_pt": META.get("built_at_pt"),
        "n_candidates": len(cands), "excluded": dict(excluded),
        "methods": ["adamic_adar", "common_neighbours", "node2vec(numpy skip-gram, p=1,q=0.5)", "spectral(normalised Laplacian)"],
        "candidates": cands[:300],
    }
    with open(os.path.join(HERE, "candidates.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({k: out[k] for k in ("generated_at_pt", "n_candidates", "excluded")}))
    for c in cands[:40]:
        print(f"{c['score']:.4f} {c['left']} -> {c['cell']} | lp={c['link_score']} aa={c['aa']} n2v={c['n2v']} spec={c['spectral']} "
              f"lprior={c['left_prior']} cprior={c['cell_prior']} transfer={c['transfer']} cost={c['cost']}")

if __name__ == "__main__":
    main()
