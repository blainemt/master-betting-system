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
def node2vec_embeddings(A, dim=32, window=2, seed=7):
    """node2vec via its matrix-factorisation form (Levy & Goldberg 2014):
    PPMI of the walk co-occurrence matrix M = A~ + A~^2/2 + ... + A~^w/w, where
    A~ is the row-normalised weighted adjacency (the expected visit distribution
    of second-order walks with p=q=1). Embedding = U * sqrt(S) from truncated SVD.
    Deterministic and fast on CPU; explicit random-walk skip-gram was too slow in
    pure Python on this 6.7k-node graph."""
    from scipy.sparse.linalg import svds
    deg = np.asarray(A.sum(axis=1)).ravel()
    dinv = 1.0 / np.maximum(deg, 1e-12)
    P = sp.diags(dinv) @ A
    M = None
    Pk = P.copy()
    for k in range(1, window + 1):
        term = Pk / k
        M = term if M is None else M + term
        if k < window:
            Pk = Pk @ P
    M = M.tocoo()
    # PPMI with context smoothing^0.75
    tot = M.data.sum()
    row_sum = np.asarray(M.sum(axis=1)).ravel()
    col_sum = np.asarray(M.sum(axis=0)).ravel()
    col_s = np.power(col_sum, 0.75)
    col_s_tot = col_s.sum()
    with np.errstate(divide="ignore"):
        pmi = np.log((M.data * col_s_tot) / (row_sum[M.row] * col_s[M.col] + 1e-30) + 1e-30)
    ppmi = np.maximum(pmi, 0.0)
    keep = ppmi > 0
    S = sp.csr_matrix((ppmi[keep], (M.row[keep], M.col[keep])), shape=(N, N))
    U, sv, _ = svds(S, k=dim, random_state=seed) if hasattr(svds, "__call__") else (None, None, None)
    E = U * np.sqrt(sv)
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
    """Shrunk mean verdict score in [-1, 1]; shrink toward 0 with pseudo-count 5."""
    vals = [verdict_score(h) for h in hs]
    vals = [v for v in vals if v is not None]
    if not vals:
        return 0.0, 0, 0, 0
    pos = sum(1 for v in vals if v > 0)
    neg = sum(1 for v in vals if v < 0)
    return float(sum(vals) / (len(vals) + 5.0)), len(vals), pos, neg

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
GAME = {"spread", "total", "moneyline", "team_total", "period_1h_1q", "alt_ladder", "combo_parlay"}
VALID_MARKETS = {
    "NBA": GAME | {"prop_points", "prop_rebounds", "prop_assists", "prop_threes", "prop_pra", "props_generic"},
    "NCAAB": GAME | {"prop_points", "prop_rebounds", "prop_assists", "prop_threes", "prop_pra", "props_generic"},
    "NFL": GAME | {"prop_pass_yds", "prop_rush_yds", "prop_rec_yds", "prop_receptions", "prop_td", "props_generic"},
    "NCAAF": GAME | {"prop_pass_yds", "prop_rush_yds", "prop_rec_yds", "prop_receptions", "prop_td", "props_generic"},
    "NHL": GAME | {"prop_points", "prop_goals", "prop_assists", "prop_shots", "props_generic"},
    "MLB": GAME | {"prop_strikeouts", "props_generic"},
}

PROP_ONLY = {"dnp_minutes_collapse", "leg_shape_yes_low_no_high", "minutes_rotation", "vacated_usage",
             "same_player_cross_stat", "foul_trouble", "bench_depth"}

def plausible(left_id, sport, market):
    key = left_id.split(":", 1)[1]
    if key in SPORT_ONLY_SIGNALS and sport not in SPORT_ONLY_SIGNALS[key]:
        return False
    if key in PROP_ONLY and not (market.startswith("prop") or market in ("alt_ladder", "combo_parlay")):
        return False
    if market not in VALID_MARKETS.get(sport, set()):
        return False
    return True

# ------------------------------------------------------------------ main
def main():
    n2v = node2vec_embeddings(A)
    spec = spectral_embeddings(A)
    # bipartite projection for length-3 path CN / AA: left <-> cell via tested/proposed edges
    left_cells_all = defaultdict(set)
    cell_lefts = defaultdict(set)
    for (l, c), pe in pair_edges.items():
        if l in left and c in cells:
            left_cells_all[l].add(c)
            cell_lefts[c].add(l)
    deg_h = {h: len(hyp_left[h]) + len(hyp_cells[h]) for h in VERD}

    # length-3 path matrices on the bipartite left<->cell graph
    li = {l: i for i, l in enumerate(left)}
    ci = {c: i for i, c in enumerate(cells)}
    rr, cc = [], []
    for (l, c) in pair_edges:
        if l in li and c in ci:
            rr.append(li[l]); cc.append(ci[c])
    B = sp.csr_matrix((np.ones(len(rr)), (rr, cc)), shape=(len(left), len(cells)))
    dl = np.asarray(B.sum(axis=1)).ravel(); dc = np.asarray(B.sum(axis=0)).ravel()
    CN3 = (B @ B.T @ B).toarray()
    Wl = sp.diags(1.0 / np.log(np.maximum(dl, 2)))
    Wc = sp.diags(1.0 / np.log(np.maximum(dc, 2)))
    AA3 = (B @ Wc @ B.T @ Wl @ B).toarray()
    # drop paths that revisit the endpoints' direct edge contribution is irrelevant for unlinked pairs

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
            # Bipartite graph (left nodes <-> cells), so common neighbours are empty.
            # Length-3 paths l - c' - l' - c computed once as sparse products (see below).
            cn, aa = float(CN3[li[l], ci[c]]), float(AA3[li[l], ci[c]])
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
            # transfer evidence: helped/fix results of this signal on the same market in other sports,
            # discounted by failures there
            t_ev = 0.0
            for _, hp, fl in transfer:
                t_ev += hp / (hp + fl + 2.0)
            t_ev = min(1.0, t_ev)
            base = 0.10  # small base rate so link-prediction structure can rank low-prior pairs
            ev = base + 0.6 * max(0.0, l_prior) + 0.3 * max(0.0, c_prior) + 0.8 * t_ev + 0.05 * inc_pos
            ev -= 0.3 * max(0.0, -l_prior) + 0.2 * max(0.0, -c_prior)
            if fail_share > 0.85 and l_pos + l_neg >= 10:
                ev *= 0.6  # neighbourhood dominated by failures
            ev = max(0.0, ev)
            cost, notes = cost_for(sport, market)
            cands.append({
                "left": l, "cell": c, "sport": sport, "market": market,
                "cn3": cn, "aa3": round(aa, 4), "n2v": round(s_n2v, 4), "spectral": round(s_spec, 4),
                "left_prior": round(l_prior, 4), "left_n": l_n, "left_pos": l_pos, "left_neg": l_neg,
                "cell_prior": round(c_prior, 4), "cell_n": c_n,
                "transfer": [(t[0], round(t[1], 2), t[2]) for t in sorted(transfer, key=lambda x: -x[1])[:4]],
                "transfer_bonus": round(t_bonus, 4), "transfer_ev": round(t_ev, 4), "fail_share": round(fail_share, 3),
                "ev": round(ev, 5), "cost": cost, "cost_notes": notes,
            })
    # normalise link-prediction scores to ranks in [0,1] and blend
    def rank01(key):
        vals = np.array([c[key] for c in cands], dtype=float)
        order = vals.argsort().argsort()
        return order / max(1, len(vals) - 1)
    if cands:
        r_aa, r_cn, r_n2v, r_spec = rank01("aa3"), rank01("cn3"), rank01("n2v"), rank01("spectral")
        for i, c in enumerate(cands):
            lp = 0.3 * r_aa[i] + 0.2 * r_cn[i] + 0.3 * r_n2v[i] + 0.2 * r_spec[i]
            c["link_score"] = round(float(lp), 4)
            c["score"] = round(float(c["ev"] * (0.5 + lp) / c["cost"]), 5)
    cands.sort(key=lambda c: (-c["score"], c["left"], c["cell"]))
    out = {
        "generated_at_pt": datetime.datetime.now().astimezone().strftime("%Y-%m-%d %I:%M %p PT"),
        "graph_built_at_pt": META.get("built_at_pt"),
        "n_candidates": len(cands), "excluded": dict(excluded),
        "methods": ["adamic_adar", "common_neighbours", "node2vec_ppmi_svd (Levy-Goldberg factorisation of skip-gram, window=2)", "spectral(normalised Laplacian)"],
        "candidates": cands[:300],
    }
    with open(os.path.join(HERE, "candidates.json"), "w") as f:
        json.dump(out, f, indent=1)
    write_ideas(cands, out)
    print(json.dumps({k: out[k] for k in ("generated_at_pt", "n_candidates", "excluded")}))
    for c in cands[:40]:
        print(f"{c['score']:.4f} {c['left']} -> {c['cell']} | lp={c['link_score']} aa3={c['aa3']} n2v={c['n2v']} spec={c['spectral']} "
              f"lprior={c['left_prior']} cprior={c['cell_prior']} transfer={c['transfer']} cost={c['cost']}")


# ------------------------------------------------------------------ IDEAS.md
COMMON_SPLIT = (
    "Walk-forward on non-holdout data only: F1 train 2023-24 -> test 2024-25, F2 -> test 2025-26, "
    "F3 2026-27 YTD only if it has 15+ ET slate dates. Nov 28-29 2026 excluded. "
    "Dec 2026 real Kalshi asks (pre-Dec 28) are a zero-refit secondary check. Nothing on or after Dec 28 2026 is used."
)
COMMON_METRIC = (
    "Beat both B1_market_close and the Kalshi mid out of sample on the same rows (Brier and log loss for probability tests; "
    "fee-adjusted ROI at the real ask with taker fee ceil(7*p*(1-p)*100)/100 for selection tests). "
    "Date-clustered 95% CI must exclude 0 in the favourable direction, and BH q<=0.05 across this family of 10 tests."
)
GUARDS = (
    "CoS-064: no translated_main_fair synthetic rows, no maker-ROI claims (shadow_quotes.db is empty), "
    "no naive pA*pB or nth-root RFQ baselines."
)

PREREG = [
 dict(id="SG-01", title="NO-high vs YES-low on NCAAB full-game spreads",
  left="signal:leg_shape_yes_low_no_high", cell="cell:NCAAB:spread",
  hyp="On real Kalshi NCAAB spread ladders, NO contracts priced 0.85-0.95 (NO on a high margin) have a higher hit-minus-ask gap than YES contracts priced 0.85-0.95 (YES on a low margin), and a NO-high-only leg rule beats both baselines after fees.",
  why="Shape family has CI-positive but not BH-significant rows elsewhere: NBA points 85-95 +0.091 [+0.009,+0.173] q=0.429; NFL totals 85-95 +0.249 [+0.020,+0.477] q=0.429; NFL pass yards 80-85 +0.358 [+0.164,+0.552] q=0.089. NCAAB totals shape was null (+0.011 [-0.009,+0.032]). The ledger has no NCAAB spread shape comparison. NBA/NFL/NHL spread ladders barely list YES-low rungs (NBA 11, NFL 0, NHL 0 in rungs_graded_raw), which is why spreads were never compared; NCAAB spreads do list them.",
  data="research/freebuff_runs/gh029_work/kalshi_settled_with_quotes.parquet, series KXNCAAMBSPREAD, 2026-12-03 to 2026-12-23 (19 ET dates). One snapshot per ticker, the one nearest 30 minutes before tip inside 5-120 minutes. At that rule: NO 0.85-0.95 n=1329, YES 0.85-0.95 n=228, 17 ET dates.",
  split="Only 2026-27 real asks exist, so F1/F2 cannot be run. Primary = the 17 pre-holdout ET dates (meets the 15-date gate). No closing-line reconstruction is used as a price (CoS-064).",
  cost="Low: one local script, data already on disk.",
  risk="Counterargument first: a descriptive, unclustered look I ran while checking sample size went the other way at 0.85-0.95 (NO-high gap -0.0137, n=1329; YES-low gap +0.0154, n=228). At 0.80-0.85 it leaned the hypothesised way (NO -0.0098 vs YES -0.0246). Treat that peek as a warning, not a result; the preregistered test is the clustered one. Also YES-low n is small, and the graph's own 'tested' edges on this pair are co-mention noise (FBQ-946 Kelly staking, Exp 332 PROT).",
  conf="low", novelty="Untried as a NO-high vs YES-low comparison. Placed-side NO vs YES on NCAAB spreads exists (I-85-95-cbb-spread -0.028 [-0.134,+0.079]) but that is side, not ladder shape."),
 dict(id="SG-02", title="Conformal abstention on NCAAF alt ladders",
  left="signal:conformal_abstain", cell="cell:NCAAF:alt_ladder",
  hyp="The FBQ-296 split-conformal abstain rule, applied to NCAAF spread/total alt ladders, selects legs whose fee-adjusted ROI beats B1_market_close and the Kalshi mid.",
  why="Raw graph rank 3. Transfer edges from NBA alt ladder (helped weight 4, failed 7) and NCAAB alt ladder (helped 2, failed 1). Left-node prior is negative (-0.46).",
  data="No historical NCAAF Kalshi alt ladder found. NCAAF closing_lines_espn covers main lines for 2023 (16125 rows) and 2024 (3140 rows) only. Forward shadow snapshots (research/creative/work/shadow_markets/KXNCAAFSPREAD.json, KXNCAAFTOTAL.json) exist from Dec 29 2026.",
  split="Cannot meet the walk-forward split now. Run only as a forward shadow once 15+ settled ET dates after listing exist; do not score it on closing-line reconstructions.",
  cost="Medium-high: needs forward collection.",
  risk="FBQ-296 NFL <1h conformal abstain is a recorded EDGE (F1 n=811 ROI +10.79% CI [+2.25%,+19.39%]), but FBQ-312 ported it to NBA <45m and NHL <30m and got NO EDGE. Transfer has already failed once.",
  conf="low", novelty="No prior NCAAF conformal test found by keyword search. It is a port of a known rule, not a new mechanism."),
 dict(id="SG-03", title="Early-listing mispricing on NCAAB spreads and totals",
  left="signal:early_listing_timing", cell="cell:NCAAB:spread",
  hyp="NCAAB spread and total asks quoted 12+ hours before tip are less accurate than the same ticker near tip, and fading the early price (or waiting) beats both baselines after fees.",
  why="The graph shows failed x25 edges on this pair, but they come from co-mention inside unrelated NCAAB sections (e.g. FBQ-004 residual ensemble, MASTER_FINDINGS.md:177), not an early-listing test. gh029 NCAAB snapshots reach back well before tip (median minutes_to_tip about 860; 3875 tickers have a snapshot 24h+ before tip).",
  data="gh029 kalshi_settled_with_quotes.parquet, KXNCAAMBSPREAD and KXNCAAMBTOTAL, Dec 3-23 2026. Compare first snapshot >=12h before tip with the snapshot nearest 30 minutes before tip.",
  split="2026-27 YTD only, 19 ET dates pre-holdout. F1/F2 not available.",
  cost="Low.",
  risk="FBQ-902 tested first-snapshot vs close for NBA/NHL/NFL and returned NO EDGE. FBQ-563 is still only launched. Same mechanism, new sport.",
  conf="low", novelty="Untried for NCAAB specifically; the mechanism failed in three other sports."),
 dict(id="SG-04", title="Alt-ladder distance on NCAAF team totals",
  left="signal:alt_ladder_distance", cell="cell:NCAAF:team_total",
  hyp="On NCAAF team-total ladders, the calibration gap depends on distance from the main line, and a distance-conditioned rule beats both baselines.",
  why="Raw rank 57, score 0.0643. alt_ladder_distance is one of the few left nodes with a non-negative prior (+0.025).",
  data="NCAAF closing lines are main lines only; no NCAAF team-total ladder history found. Needs forward Kalshi snapshots.",
  split="Forward only until 15+ settled ET dates exist.",
  cost="Medium.",
  risk="Distance effects (ledger family 'distance') have not produced a BH-significant edge in NBA/NFL/NHL.",
  conf="low", novelty="Untried cell, known signal."),
 dict(id="SG-05", title="Overtime fatigue on NCAAB rebound props",
  left="signal:overtime_fatigue", cell="cell:NCAAB:prop_rebounds",
  hyp="After a previous game went to overtime, NCAAB rebound props are mispriced relative to the close, and a fatigue adjustment beats both baselines.",
  why="Raw rank 41, link score 0.92, but left prior -0.66. Its 'helped_fix' neighbours (FBQ-028 survival models, FBQ-399 structural leg filter) are not overtime tests; the positive evidence is co-mention noise.",
  data="NCAAB props exist only Dec 15-24 2026 (<15 dates). NCAAB schedule/box in the lake can flag overtime.",
  split="Fails the 15 ET date gate. Park until more prop dates are recorded.",
  cost="High (cost multiplier 2.5).",
  risk="No real positive evidence; small sample.",
  conf="very low", novelty="No keyword hits for overtime x NCAAB props."),
 dict(id="SG-06", title="Shrinkage pooling on NCAAF moneylines",
  left="signal:shrinkage_pooling", cell="cell:NCAAF:moneyline",
  hyp="Shrinking team ratings toward a pooled prior improves NCAAF moneyline probabilities over B1_market_close and the Kalshi mid.",
  why="Raw rank 9, score 0.4974. Transfer from NBA and NFL moneyline helped edges, left prior -0.63.",
  data="NCAAF schedule 2001-2026 and closing_lines_espn 2023-2024.",
  split="Closing lines exist for 2023-2024 only, so F2 (2025-26) has no closing price. Compare against closing line on 2024 only; cannot claim a Kalshi-mid win without Kalshi prices.",
  cost="Low compute, weak price coverage.",
  risk="Generic modelling change; shrinkage has mostly failed elsewhere (prior negative).",
  conf="very low", novelty="Repackaged generic method."),
 dict(id="SG-07", title="Pace on NCAAB PRA props",
  left="signal:pace", cell="cell:NCAAB:prop_pra",
  hyp="Expected pace shifts NCAAB points+rebounds+assists distributions enough to beat both baselines on alt rungs.",
  why="Raw rank 38, score 0.1424, left prior -0.64.",
  data="NCAAB props only Dec 15-24 2026.",
  split="Fails the 15-date gate.",
  cost="High (2.5).",
  risk="NCAAB totals tempo features were null (adj tempo/eff side accuracy 0.5012, n=23563).",
  conf="very low", novelty="Known feature family."),
 dict(id="SG-08", title="Spread width / liquidity on MLB moneylines",
  left="signal:spread_width_liquidity", cell="cell:MLB:moneyline",
  hyp="Wide Kalshi bid-ask spreads on MLB moneylines mark mispriced quotes that a width filter can exploit.",
  why="Raw rank 36, score 0.1525, left prior -0.65.",
  data="MLB lacks historical prices (picklog cache has 5 MLB spread and 7 MLB total rows, 1 date).",
  split="Not runnable until 2027 MLB Kalshi ladders exist.",
  cost="High (3.0).",
  risk="No price history; liquidity filters have not produced edges elsewhere.",
  conf="very low", novelty="Untried because untestable now."),
 dict(id="SG-09", title="Weather and wind on NCAAF totals",
  left="signal:weather_wind", cell="cell:NCAAF:total",
  hyp="High wind lowers NCAAF totals more than the closing total reflects.",
  why="Graph edge is proposed_together only (4). Weather helped edges elsewhere are co-mention noise.",
  data="No NCAAF weather table in the lake manifest. Closing lines 2023-2024.",
  split="Needs a weather source joined point-in-time; otherwise blocked.",
  cost="Medium-high.",
  risk="Outdoor weather edges in NFL have not survived fees in prior tests.",
  conf="very low", novelty="Proposed before, not tested."),
 dict(id="SG-10", title="Neural net on NCAAB moneylines",
  left="model:neural_net", cell="cell:NCAAB:moneyline",
  hyp="A neural net on NCAAB pregame features beats B1_market_close and the Kalshi mid.",
  why="Raw rank 1, score 0.8156, driven by link prediction and transfer edges from NBA/NFL/NHL moneyline; left prior -0.50.",
  data="NCAAB schedule, team box, closing_lines_espn.",
  split=COMMON_SPLIT,
  cost="Low.",
  risk="Included to show what the raw ranking prefers. Model-family swaps have not beaten the close in this repo's record.",
  conf="very low", novelty="Repackaged generic model family."),
]

def _pair_evidence(left, cell):
    out = []
    for e in EDGES:
        if {e["source"], e["target"]} == {left, cell}:
            src = e["evidence"][0] if e.get("evidence") else {}
            out.append(f"{e['type']} x{e['count']} ({src.get('file','?')}:{src.get('line','?')})")
    return out

def write_ideas(cands, out_meta):
    rank = {(c["left"], c["cell"]): (i + 1, c) for i, c in enumerate(cands)}
    now = datetime.datetime.now().astimezone().strftime("%Y-%m-%d %I:%M %p PT")
    L = []
    L.append("# Strategy graph ideas")
    L.append("")
    L.append(f"Generated {now} by research/strategy_graph/suggest.py from graph.json built {META.get('built_at_pt')}. Zero-token refresh.")
    L.append("")
    L.append("## Bottom line")
    L.append("")
    L.append("The graph did not find a new, well-supported edge. Its raw ranking is dominated by generic model families "
             "(neural net, GBDT, bandit/Kelly, calibration, conformal) paired with under-studied NCAAF and MLB cells. "
             "That is repackaging, and those left nodes have negative neighbourhood priors because failures dominate the record.")
    L.append("One comparison looks genuinely untried: NO-high vs YES-low on NCAAB full-game spreads (SG-01). "
             "It is a transfer of a known, not-yet-significant shape pattern, and a descriptive peek while checking sample size leaned against it at 0.85-0.95. Confidence: low.")
    L.append("Co-mention tagging links a signal to every sport and market named in the same document, so some 'tested' and 'helped' edges are noise. "
             "SG-01 is missing from candidates.json for that reason.")
    L.append("")
    L.append("## Shared preregistration rules")
    L.append("")
    L.append("- Split: " + COMMON_SPLIT)
    L.append("- Success: " + COMMON_METRIC)
    L.append("- " + GUARDS)
    L.append("- Score = graph candidate score (expected value x link-prediction blend / cost). 'not ranked' means the pair was excluded as tested, proposed, or keyword co-mentioned, or is not plausible under the filters.")
    L.append("")
    L.append("## Top 10 preregistered tests")
    L.append("")
    for p in PREREG:
        r = rank.get((p["left"], p["cell"]))
        ev = _pair_evidence(p["left"], p["cell"])
        L.append(f"### {p['id']}: {p['title']}")
        L.append("")
        L.append(f"- Pair: {p['left']} -> {p['cell']}")
        if r:
            c = r[1]
            L.append(f"- Graph score: {c['score']:.4f} (raw rank {r[0]} of {len(cands)} evaluated candidates; link score {c['link_score']}, "
                     f"aa3 {c['aa3']}, node2vec {c['n2v']}, spectral {c['spectral']}, left prior {c['left_prior']}, cell prior {c['cell_prior']}, cost {c['cost']})")
        else:
            L.append("- Graph score: not ranked (pair excluded from candidates.json)")
        L.append("- Direct graph edges: " + ("; ".join(ev) if ev else "none"))
        L.append(f"- Hypothesis: {p['hyp']}")
        L.append(f"- Graph evidence: {p['why']}")
        L.append(f"- Data: {p['data']}")
        L.append(f"- Split: {p['split']}")
        L.append(f"- Success metric: {COMMON_METRIC}")
        L.append(f"- Cost: {p['cost']}")
        L.append(f"- Risk: {p['risk']}")
        L.append(f"- Novelty: {p['novelty']}")
        L.append(f"- Confidence: {p['conf']}")
        L.append("")
    L.append("## Raw automatic ranking (top 15, for audit)")
    L.append("")
    for i, c in enumerate(cands[:15]):
        L.append(f"{i+1}. {c['score']:.4f} {c['left']} -> {c['cell']} (link {c['link_score']}, cost {c['cost']})")
    L.append("")
    L.append("## Novel but low-confidence ideas")
    L.append("")
    L.append("- NCAAB 1H spread NO-high vs YES-low: lean_groups_ncaab has only 1 YES-low rung at 0.80-0.95 (50 NO-high), so it cannot be compared yet.")
    L.append("- Quote-age / stale-quote filter on NCAAB spreads: gh029 has quote_age_min and quote_unchanged_prev. Not checked for prior tests; treat as unchecked.")
    L.append("- NHL goals model-lean alignment: the positive NHL lean result is on points with lean_model (+0.136 [+0.053,+0.219], q=0.12, 5 clusters). Goals only has lean_base rows, which are null. Needs the model lean attached to goals.")
    L.append("- Side-first lean on NCAAF spreads/totals: graph shows proposed_together only. Closing lines exist for 2023-2024; no Kalshi history found.")
    L.append("- Entry timing inside the last hour for NCAAB totals, comparing 60-minute and 10-minute snapshots. Related early-listing tests failed elsewhere (FBQ-902).")
    L.append("")
    L.append("## Limits")
    L.append("")
    L.append("- Link prediction uses length-3 paths for Adamic-Adar / common neighbours, node2vec as PPMI-SVD (window 2, dim 32) and spectral embeddings (deterministic, CPU).")
    L.append("- Verdict labels were tightened so negated EDGE text and DEPLOYABLE_FIX=False are not counted as helped; helped edges from later-killed studies (FBQ-587, FBQ-625) are relabelled failed.")
    L.append("- No dedicated killed-list file exists; killed status comes from KILLED/RETRACTED verdict text and retired queue status.")
    L.append("")
    with open(os.path.join(HERE, "IDEAS.md"), "w") as f:
        f.write("\n".join(L))



if __name__ == "__main__":
    main()
