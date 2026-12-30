#!/usr/bin/env python3
"""Build research/strategy_graph/graph.json from the betting research record.

Deterministic, zero-token. Reads only research text/JSON/CSV sources, parquet
metadata of the data lake, and data/odds_hist.db opened read-only (mode=ro).
Never opens master.db, pm.db, snapshots.db or any -wal/-shm file.

Usage: python3 build_graph.py   (writes graph.json and stats.json next to itself)
"""
import csv, glob, json, os, re, sqlite3, sys, datetime
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
csv.field_size_limit(10**9)

CORE = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"]

# ---------------------------------------------------------------- taxonomy
SPORT_PAT = {
    "NBA": r"\bnba\b|\bkxnba",
    "NFL": r"\bnfl\b|\bkxnfl",
    "NHL": r"\bnhl\b|\bkxnhl",
    "NCAAB": r"\bncaab\b|\bcbb\b|college basketball|\bkxncaamb|march madness",
    "NCAAF": r"\bncaaf\b|\bcfb\b|college football|\bkxncaaf",
    "MLB": r"\bmlb\b|baseball|\bkxmlb",
}
EXCLUDED_SPORT_PAT = r"\bsoccer\b|\btennis\b|\bufc\b|\bmma\b|\bepl\b|\bmls\b"

MARKET_PAT = {
    "spread": r"\bspreads?\b|\bats\b|wins by (over|more)|margin|puck line|run line",
    "total": r"\btotals?\b|over/under|game total|\bo/u\b",
    "moneyline": r"money ?lines?|\bml\b|\bwinner\b|to win",
    "team_total": r"team[- ]totals?|teamtotal",
    "period_1h_1q": r"\b1h\b|\b1q\b|first half|first quarter|\b2h\b|\b2q\b|halftime|period market",
    "prop_points": r"\bpoints?\b(?! spread)|\bpts\b|prop_pts",
    "prop_rebounds": r"rebounds?|\breb\b|prop_reb",
    "prop_assists": r"assists?|\bast\b|prop_ast",
    "prop_threes": r"threes|3-?pt|3pm|three-point|prop_3pt",
    "prop_pra": r"\bpra\b|pts\+reb|points \+ rebounds",
    "prop_goals": r"\bgoals?\b(?! against)|goal scorer|prop_goal",
    "prop_shots": r"shots on goal|\bsog\b",
    "prop_pass_yds": r"pass(ing)?[- ]y(ar)?ds|passyds",
    "prop_rush_yds": r"rush(ing)?[- ]y(ar)?ds|rshyds",
    "prop_rec_yds": r"receiv(ing)?[- ]y(ar)?ds|recyds",
    "prop_receptions": r"receptions",
    "prop_td": r"anytime[- ]?(td|touchdown)|\batd\b|touchdowns?",
    "prop_strikeouts": r"strikeouts?|\bk ladder|pitcher k",
    "props_generic": r"\bprops?\b|player props?",
    "alt_ladder": r"\balts?\b|alt[- ]lines?|alt[- ](spread|total)|ladder|rungs?|alternate",
    "combo_parlay": r"parlays?|combos?|\brfq|tickets?|multi-?leg|\bkx?mve|stacks?",
}
PROP_MARKETS = {m for m in MARKET_PAT if m.startswith("prop_")}

SIGNAL_PAT = {
    # schedule / fatigue / physicality
    "back_to_back_rest": r"back[- ]to[- ]backs?|\bb2b\b|rest days|days of rest|short rest|\brest\b|short week|mini-?bye|\bbye\b",
    "travel_timezone": r"travel|time[- ]?zones?|body clock|jet ?lag|itinerary",
    "altitude": r"altitude|denver",
    "overtime_fatigue": r"overtime|\bot\b|post-ot",
    "schedule_density": r"schedule density|three[- ]in[- ](four|3)|3-in-4|4-in-6|congested",
    "weather_wind": r"weather|\bwind\b|temperature|cold|dome|roof",
    "surface": r"surface|turf|grass",
    # availability / rotation
    "injury_availability": r"injur|scratch|ruled out|questionable|\bdnp\b|availability|lineup news|inactive",
    "minutes_rotation": r"minutes|rotation|blowout rest|starter minutes|playing time",
    "vacated_usage": r"vacated|usage|target share|snap share|absence|missing (star|player)|without",
    "foul_trouble": r"foul trouble|fouls?\b",
    "blowout_garbage_time": r"blowout|garbage[- ]time|score effects?|empty[- ]net",
    "bench_depth": r"bench|reserves?\b",
    # coaching / scheme
    "coaching_tendency": r"coach|timeout|challenge",
    "pace": r"\bpace\b|possessions",
    "shot_profile": r"shot (location|profile|diet|quality)|corner 3|rim|mid-?range|three-point rate|3pa",
    "expected_goals": r"expected goals|\bxg\b|xgoals|corsi|fenwick",
    "goalie": r"goalie|goaltender|backup goalie|goalkeeper",
    "matchup_defense": r"matchups?|opponent defen|defensive rating|opp defen",
    "officials": r"referee|umpire|officials?\b",
    # form / luck
    "recent_form_streaks": r"\bform\b|streaks?|last[- ]?(5|10)|recent|hot hand|momentum|ewma",
    "luck_regression": r"\bluck|regress|pdo|babip|shooting percentage luck|hidden luck",
    "home_away": r"home[- ](court|ice|field)|home/away|road team|\baway\b|neutral site",
    "motivation_season_phase": r"motivation|season[- ]phase|late[- ]season|locked seed|playoff race|tanking|early[- ]season|season boundary",
    "experience": r"experience|freshm|senior|rookie",
    # market microstructure
    "line_movement_clv": r"line movement|\bclv\b|closing line value|open(ing)?[- ]to[- ]close|steam|reverse line",
    "early_listing_timing": r"early[- ]listing|early lines?|listing time|time[- ]of[- ]day|entry time|timing of entr|hours before|pre-?tip",
    "book_dispersion_consensus": r"dispersion|consensus|cross[- ]book|leave-one-book|sharp book|pinnacle|book disagreement",
    "model_market_disagreement": r"disagree|model[- ]market gap|model edge|residual[- ]over[- ]market|residual vs market|edge bucket",
    "spread_width_liquidity": r"spread width|bid[- ]ask|width|liquid|thin[- ](book|market)|depth|orderbook|order book",
    "maker_taker_execution": r"\bmaker|\btaker|resting|queue position|adverse selection|fill",
    "fees": r"\bfees?\b|fee[- ]cliff",
    "price_band_calibration": r"calibrat|price band|ask band|\b\d{2}\s*[-–]\s*\d{2}\s*(c|¢)|longshot|favou?rite[- ]longshot",
    "leg_shape_yes_low_no_high": r"no[- ]high|yes[- ]low|protected|\bprot\b|leg shape|floor leg",
    "side_first_lean": r"side[- ]first|\blean",
    "key_numbers": r"key[- ]numbers?|dead[- ]zone",
    "same_game_correlation": r"same[- ]game|\bsgp\b|correlat|copula|joint",
    "same_player_cross_stat": r"same[- ]player|cross[- ]stat",
    "cross_game_diversification": r"cross[- ]game|disjoint|diversif|orthogonal|shared[- ]leg|overlap",
    "rfq_quote_markup": r"\brfq|markup|haircut|requote|quote",
    "cashout_exit": r"cash[- ]?out|exit|sell",
    "conformal_abstain": r"conformal|abstain|abstention",
    "shrinkage_pooling": r"shrink|empirical bayes|partial pooling|hierarchical",
    "regime_environment": r"regime|environment",
    "dnp_minutes_collapse": r"minutes collapse|low minutes|dnp|did not play",
}

MODEL_PAT = {
    "gbdt": r"gbdt|lightgbm|lgbm|xgboost|xgb|catboost|gradient boost",
    "neural_net": r"\bmlp\b|resnet|neural|tabnet|transformer",
    "bayesian": r"bayes|posterior",
    "distributional": r"negbin|negative binomial|poisson|zinb|hurdle|quantile|distributional|skellam",
    "survival_hazard": r"survival|hazard",
    "conformal": r"conformal",
    "copula": r"copula",
    "bandit_kelly": r"bandit|kelly",
    "monte_carlo_sim": r"monte[- ]carlo|simulation|\bsim\b",
    "linear_ridge_logistic": r"ridge|logistic|linear model|elastic",
    "calibration_layer": r"isotonic|platt|temperature scaling|calibrator",
    "ensemble_stacking": r"ensemble|stacking|blend",
    "meta_labeling": r"meta[- ]label",
    "ranking_model": r"lambdarank|learning to rank|pairwise rank|ndcg",
}

DATA_PAT = {
    "odds_hist_db": r"odds_hist",
    "lake": r"data/lake|lakehouse|parquet lake",
    "kalshi_quotes": r"kalshi (ask|quote|ladder|snapshot)|ladder_snapshots|quote_time_log|real[- ]ask",
    "box_scores": r"box[- ]?scores?|player_box",
    "pbp": r"play[- ]by[- ]play|\bpbp\b",
    "moneypuck": r"moneypuck",
    "nflverse": r"nflverse",
    "retrosheet": r"retrosheet",
    "espn": r"\bespn\b",
    "closing_lines": r"closing lines?|closing_lines",
    "real_kalshi_combos": r"real_kalshi_combos",
    "shot_locations": r"shot[- ]locations?|shot chart",
    "injury_reports": r"injury report",
}

def _compile(d):
    return {k: re.compile(v, re.I) for k, v in d.items()}

SPORT_RE = _compile(SPORT_PAT)
MARKET_RE = _compile(MARKET_PAT)
SIGNAL_RE = _compile(SIGNAL_PAT)
MODEL_RE = _compile(MODEL_PAT)
DATA_RE = _compile(DATA_PAT)
EXCL_RE = re.compile(EXCLUDED_SPORT_PAT, re.I)

def tags(text, regs):
    return sorted(k for k, r in regs.items() if r.search(text))

def sports_in(text):
    return tags(text, SPORT_RE)

# ---------------------------------------------------------------- verdicts
LABELS = [
    ("killed", r"\bKILLED\b(?![- ]PREMISE)"),
    ("failed", r"\bNO\b[^.;:()]{0,40}?\bEDGE\b|\bNO EDGE\b|REFUTED|\bDEAD\b|NO-GO|\bFAIL|NOT SHIPPED|\bWORSE\b|REJECT"),
    ("helped", r"\bEDGE\b"),
    ("fix", r"DEPLOYABLE FIX|CALIBRATION FIX"),
    ("helped_prose", r"(?i:\bedge\b)"),
    ("inconclusive", r"INCONCLUSIVE|TOO SHORT|MIXED|\bOPEN\b|SHADOW LEAD"),
]

def norm_verdict(v, status=None):
    """Return one of helped, helped_proxy, fix, failed, inconclusive, killed, untested.

    The verdict label is the first label token in the text. Flag fields such as
    EDGE=False / DEPLOYABLE_FIX=False are removed first so they cannot be read as labels.
    helped = betting EDGE claim (proxy/historical EDGE -> helped_proxy);
    fix = DEPLOYABLE FIX without a standalone edge.
    """
    s = (v or "").strip()
    st = (status or "").lower()
    if st == "retired":
        return "killed"
    if not s:
        if st == "lost":
            return "failed"
        if st in ("won", "inconclusive", "tested_narrow", "closed_guardrail_null", "done", "scored"):
            return "inconclusive"
        return "untested"
    u = s.upper()
    cased = s  # original case, to tell an uppercase EDGE label from prose 'edge'
    u = re.sub(r"(EDGE|DEPLOYABLE_FIX|DEPLOYABLE FIX|CONFIRMED)\s*=\s*(TRUE|FALSE)", " ", u)
    u = u.replace("_", " ")
    u = re.sub(r"\b(NOT|NO)\s+(AN?\s+)?(CERTIFIED\s+|STANDALONE\s+|VERIFIED\s+|EXECUTABLE\s+)?(EDGE|DEPLOYABLE FIX)", " NO EDGE ", u)
    best = None
    for lab, pat in LABELS:
        m = re.search(pat, u)
        if m and (best is None or m.start() < best[0]):
            best = (m.start(), lab)
    if best is None:
        if re.search(r"NOT CONFIRMED|NOT SUPPORTED|\bNULL\b|NOT PASS|NO WINNER|DOESN'T FIND EDGE|DOES NOT", u):
            return "failed"
        return "inconclusive"
    lab = best[1]
    if lab == "helped" and not re.search(r"\bEDGE\b", cased):
        lab = "helped_prose"
    if lab == "helped_prose":
        # lowercase 'edge' inside prose is not a verdict label
        if re.search(r"NOT CONFIRMED|NOT SUPPORTED|\bNULL\b|NOT PASS|NO WINNER|NOT A (BETTING |USABLE |TRADING )?EDGE|DOESN'T FIND EDGE|DESCRIPTIVE|UNSCOREABLE", u):
            return "failed"
        if re.search(r"CALIBRATION|FILTER|VETO", u):
            return "fix"
        return "inconclusive"
    if re.search(r"EDGE\s*=\s*NO-?EDGE|NOT_RUN|NOT RUN|PENDING", (v or "").upper()):
        return "failed" if "NO-EDGE" in (v or "").upper() else "inconclusive"
    if lab == "helped":
        if re.search(r"PROXY|HISTORICAL|INHERITED|TRANSLATED", u):
            return "helped_proxy"
        return "helped"
    if lab == "killed":
        return "killed"
    return lab

# ---------------------------------------------------------------- graph store
class Graph:
    def __init__(self):
        self.nodes = {}
        self.edges = {}

    def node(self, nid, ntype, label, source=None, line=None, **attrs):
        n = self.nodes.get(nid)
        if n is None:
            n = {"id": nid, "type": ntype, "label": label, "sources": []}
            self.nodes[nid] = n
        if source:
            ref = {"file": source, "line": line}
            if ref not in n["sources"] and len(n["sources"]) < 12:
                n["sources"].append(ref)
        for k, v in attrs.items():
            if v is not None and (k not in n or n[k] in (None, "", "untested")):
                n[k] = v
        return n

    def edge(self, a, b, etype, weight=1.0, source=None, line=None, directed=False):
        if a == b or a not in self.nodes or b not in self.nodes:
            return
        if not directed and b < a:
            a, b = b, a
        key = (a, b, etype)
        e = self.edges.get(key)
        if e is None:
            e = {"source": a, "target": b, "type": etype, "weight": 0.0, "count": 0, "directed": directed, "evidence": []}
            self.edges[key] = e
        e["weight"] += weight
        e["count"] += 1
        if source and len(e["evidence"]) < 6:
            ref = {"file": source, "line": line}
            if ref not in e["evidence"]:
                e["evidence"].append(ref)

G = Graph()
SRC_STATS = {}
MISSING = []

def rel(p):
    return os.path.relpath(p, ROOT)

def exists(p):
    full = os.path.join(ROOT, p)
    if not os.path.exists(full):
        MISSING.append(p)
        return False
    return True

def line_index_for_ids(path, ids):
    """Map id -> first line number where the id string appears (provenance)."""
    out = {}
    want = set(ids)
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for i, ln in enumerate(f, 1):
                for m in re.findall(r'"id"\s*:\s*"([^"]+)"', ln):
                    if m in want and m not in out:
                        out[m] = i
    except OSError:
        pass
    return out

# taxonomy nodes
for s in CORE:
    G.node(f"sport:{s}", "sport", s)
for m in MARKET_PAT:
    G.node(f"market:{m}", "market", m.replace("_", " "))
for s in SIGNAL_PAT:
    G.node(f"signal:{s}", "signal", s.replace("_", " "))
for m in MODEL_PAT:
    G.node(f"model:{m}", "model", m.replace("_", " "))

def re_type_pre(verdict):
    return verdict in ("helped", "helped_proxy", "fix", "failed", "killed", "inconclusive")

RESULT_EDGE = {"helped": "helped", "helped_proxy": "helped", "fix": "helped_fix", "failed": "failed",
               "killed": "failed", "inconclusive": "inconclusive"}

def add_hypothesis(hid, kind, title, text, verdict_raw, status, source, line, parents=None, extra=None):
    """Create a hypothesis node and link it to taxonomy nodes."""
    full = f"{title or ''} {text or ''}"
    sp = sports_in(full)
    if not sp and EXCL_RE.search(full):
        return None  # soccer/tennis/UFC only
    verdict = norm_verdict(verdict_raw, status)
    nid = f"hyp:{kind}:{hid}"
    n = G.node(nid, "hypothesis", (title or hid)[:200], source, line,
               hyp_kind=kind, verdict=verdict, verdict_raw=(verdict_raw or "")[:200],
               status=status, sports=sp)
    # keep the strongest verdict if the same id is seen twice
    order = {"helped": 6, "helped_proxy": 5, "fix": 4, "killed": 3, "failed": 2, "inconclusive": 1, "untested": 0}
    if order.get(verdict, 0) > order.get(n.get("verdict"), 0):
        n["verdict"] = verdict
        n["verdict_raw"] = (verdict_raw or "")[:200]
    verdict = n["verdict"]
    mk = tags(full, MARKET_RE)
    sg = tags(full, SIGNAL_RE)
    md = tags(full, MODEL_RE)
    ds = tags(full, DATA_RE)
    n["markets"], n["signals"], n["models"] = mk, sg, md
    if extra:
        n.update(extra)
    for s in sp:
        G.edge(nid, f"sport:{s}", "tested_together", 1.0, source, line)
    for m in mk:
        G.edge(nid, f"market:{m}", "tested_together", 1.0, source, line)
    for s in sg:
        G.edge(nid, f"signal:{s}", "tested_together", 1.0, source, line)
    for m in md:
        G.edge(nid, f"model:{m}", "tested_together", 1.0, source, line)
    for d in ds:
        did = f"data:{d}"
        G.node(did, "data_source", d.replace("_", " "))
        G.edge(nid, did, "depends_on", 1.0, source, line, directed=True)
    # result edges: hypothesis -> its signals/models, and signal -> sport:market cells
    re_type = RESULT_EDGE.get(verdict)
    cells = []
    for s in (sp or ["ALL"]):
        for m in mk:
            cells.append((s, m))
    n["cells"] = [f"{s}|{m}" for s, m in cells]
    for s, m in cells:
        cid = f"cell:{s}:{m}"
        G.node(cid, "sport_market", f"{s} {m.replace('_', ' ')}", sport=s, market=m)
        G.edge(nid, cid, "tested_together" if re_type_pre(verdict) else "proposed_together", 1.0, source, line)
    if re_type:
        w = {"helped": 1.0, "helped_proxy": 0.5, "fix": 0.5}.get(verdict, 1.0)
        for x in sg + md:
            pre = "signal:" if x in SIGNAL_PAT else "model:"
            G.edge(nid, pre + x, re_type, w, source, line)
        for x in sg + md:
            pre = "signal:" if x in SIGNAL_PAT else "model:"
            for s, m in cells:
                cid = f"cell:{s}:{m}"
                G.node(cid, "sport_market", f"{s} {m.replace('_', ' ')}", sport=s, market=m)
                G.edge(pre + x, cid, re_type, w, source, line)
                G.edge(pre + x, cid, "tested_together", 1.0, source, line)
    else:
        for x in sg + md:
            pre = "signal:" if x in SIGNAL_PAT else "model:"
            for s, m in cells:
                cid = f"cell:{s}:{m}"
                G.node(cid, "sport_market", f"{s} {m.replace('_', ' ')}", sport=s, market=m)
                G.edge(pre + x, cid, "proposed_together", 1.0, source, line)
    for p in parents or []:
        n.setdefault("parents", [])
        if p not in n["parents"]:
            n["parents"].append(p)
    return nid

# ---------------------------------------------------------------- sources
def load_queue():
    p = "research/freebuff_runs/queue/queue.json"
    if not exists(p):
        return []
    full = os.path.join(ROOT, p)
    items = json.load(open(full))["items"]
    lines = line_index_for_ids(full, [i["id"] for i in items])
    out = []
    for it in items:
        text = " ".join(str(it.get(k, "")) for k in ("domain", "pillar", "hypothesis", "mechanism", "sport", "oos_summary", "verified_summary"))
        v = it.get("verified_verdict") or it.get("verdict")
        nid = add_hypothesis(it["id"], "queue", it.get("title", ""), text, v, it.get("status"),
                             p, lines.get(it["id"]), parents=it.get("parent_studies"),
                             extra={"queue_status": it.get("status"), "pillar": it.get("pillar")})
        if nid and it.get("retired_reason"):
            G.nodes[nid]["retired_reason"] = str(it["retired_reason"])[:200]
            if G.nodes[nid]["verdict"] == "untested":
                G.nodes[nid]["verdict"] = "killed"
        out.append(it)
    SRC_STATS[p] = {"records": len(items), "with_verdict": sum(1 for i in items if i.get("verdict") or i.get("verified_verdict"))}
    return items

HEAD_RE = re.compile(r"^#{2,3}\s+(.*)$")
ID_RE = re.compile(r"\b((?:FBQ|SLQ|XRES|DISC|GH|MR|IDEA|SCOUT|ESS|PPA)[- ]?[A-Z]*-?\d+[A-Za-z0-9\-]*)\b")
VERDICT_LINE = re.compile(r"verdict\s*[:\-—]+\s*(.{0,220})", re.I)
KILL_RE = re.compile(r"RETRACTED|\bKILLED\b", re.I)

def load_master_findings():
    paths = ["research/freebuff_runs/MASTER_FINDINGS.md"] + sorted(
        rel(x) for x in glob.glob(os.path.join(ROOT, "research/freebuff_runs/MASTER_FINDINGS_*.md")))
    total = 0
    for p in paths:
        if not exists(p):
            continue
        lines = open(os.path.join(ROOT, p), encoding="utf-8", errors="replace").read().splitlines()
        sections = []
        cur = None
        for i, ln in enumerate(lines, 1):
            m = HEAD_RE.match(ln)
            if m:
                if cur:
                    sections.append(cur)
                cur = {"head": m.group(1), "line": i, "body": []}
            elif cur:
                cur["body"].append(ln)
        if cur:
            sections.append(cur)
        cnt = 0
        for s in sections:
            ids = ID_RE.findall(s["head"])
            if not ids:
                continue
            body = "\n".join(s["body"])
            vm = None
            for ln in s["body"]:
                mm = VERDICT_LINE.search(ln)
                if mm:
                    vm = mm.group(1)
            hid = ids[0].replace(" ", "-")
            base = re.match(r"((?:FBQ|SLQ|XRES|DISC|GH)-\d+)", hid)
            hid = base.group(1) if base else hid
            if KILL_RE.search(s["head"]):
                vm = "KILLED " + (vm or "")
            add_hypothesis(hid, "queue", s["head"], body[:4000], vm, "completed", p, s["line"])
            nid = f"hyp:queue:{hid}"
            if nid in G.nodes and KILL_RE.search(s["head"]):
                G.nodes[nid]["verdict"] = "killed"
                G.nodes[nid]["verdict_raw"] = s["head"][:200]
            cnt += 1
        SRC_STATS[p] = {"sections_with_id": cnt}
        total += cnt
    return total

def load_ideas():
    p = "research/ideas/ideas.jsonl"
    if not exists(p):
        return []
    rows = []
    with open(os.path.join(ROOT, p), encoding="utf-8") as f:
        for i, ln in enumerate(f, 1):
            if not ln.strip():
                continue
            try:
                r = json.loads(ln)
            except json.JSONDecodeError:
                continue
            text = " ".join(str(r.get(k, "")) for k in ("hypothesis", "test", "data_needed", "bucket", "category", "result"))
            res = r.get("result")
            vraw = None
            if isinstance(res, str) and res:
                mm = VERDICT_LINE.search(res)
                vraw = mm.group(1) if mm else None
            add_hypothesis(r["id"], "idea", r.get("title", ""), text, vraw, r.get("status"), p, i,
                           extra={"idea_status": r.get("status")})
            rows.append(r)
    SRC_STATS[p] = {"records": len(rows)}
    return rows

def load_claims():
    p = "research/playbook/claims.json"
    if not exists(p):
        return
    full = os.path.join(ROOT, p)
    claims = json.load(open(full))["claims"]
    lines = line_index_for_ids(full, [c["id"] for c in claims])
    for c in claims:
        text = " ".join(str(c.get(k, "")) for k in ("claim", "feature", "falsifier"))
        st = c.get("status", "")
        # A CONFIRMED playbook claim is a true statement, often that no edge exists.
        # Only confirmed feature claims count as a (weak) fix; confirmed rules/priors are context.
        if st.startswith("CONFIRMED"):
            v = "DEPLOYABLE FIX" if c.get("kind") == "feature" else "INCONCLUSIVE"
        elif st.startswith("REFUTED"):
            v = "REFUTED"
        else:
            v = "OPEN"
        nid = add_hypothesis(c["id"], "claim", c.get("claim", "")[:160], text, v, None, p, lines.get(c["id"]),
                             extra={"claim_kind": c.get("kind"), "pipeline_state": c.get("pipeline_state")})
        if c.get("kind") in ("rule", "exclusion") and nid:
            rid = f"rule:claim:{c['id']}"
            G.node(rid, "rule", c.get("claim", "")[:160], p, lines.get(c["id"]), status=st)
            G.edge(rid, nid, "tested_together", 1.0, p, lines.get(c["id"]))
    SRC_STATS[p] = {"records": len(claims)}

def load_context_graph():
    p = "research/memory/context_graph.json"
    if not exists(p):
        return
    g = json.load(open(os.path.join(ROOT, p)))
    idmap = {}
    for n in g["nodes"]:
        t = n["type"]
        if t == "rule":
            nid = f"rule:{n['id']}"
            G.node(nid, "rule", n["label"][:200], p, None, status=n.get("status"), repeat_count=n.get("repeat_count"))
        elif t == "sport/market":
            nid = f"context:{n['id']}"
            G.node(nid, "market" if n["id"].startswith("market") else "sport", n["label"][:200], p, None)
        elif t == "goal":
            nid = f"goal:{n['id']}"
            G.node(nid, "goal", n["label"][:200], p, None)
        else:
            continue
        idmap[n["id"]] = nid
    for s in CORE:
        if "sport_all_6" in idmap:
            G.edge(idmap["sport_all_6"], f"sport:{s}", "depends_on", 1.0, p, None, directed=True)
    if "sport_ncaab" in idmap:
        G.edge(idmap["sport_ncaab"], "sport:NCAAB", "tested_together", 1.0, p, None)
    for e in g["edges"]:
        a, b = idmap.get(e["from"]), idmap.get(e["to"])
        if a and b:
            et = {"depends_on": "depends_on", "supersedes": "supersedes", "refines": "refines",
                  "conflicts_with": "conflicts_with", "applies_to": "applies_to"}.get(e["type"], e["type"])
            G.edge(a, b, et, 1.0, p, None, directed=True)
        elif a and e["to"] in ("sport_all_6",):
            pass
    # rules -> sports/markets/signals mentioned in the rule label
    for n in g["nodes"]:
        if n["type"] != "rule":
            continue
        rid = idmap[n["id"]]
        lab = n["label"] + " " + (n.get("canonical_quote") or "")
        for s in sports_in(lab):
            G.edge(rid, f"sport:{s}", "applies_to", 1.0, p, None, directed=True)
        for m in tags(lab, MARKET_RE):
            G.edge(rid, f"market:{m}", "applies_to", 1.0, p, None, directed=True)
        for s in tags(lab, SIGNAL_RE):
            G.edge(rid, f"signal:{s}", "applies_to", 1.0, p, None, directed=True)
    SRC_STATS[p] = {"nodes": len(g["nodes"]), "edges": len(g["edges"])}

SPORT_NORM = {"nba": "NBA", "nfl": "NFL", "nhl": "NHL", "ncaab": "NCAAB", "cbb": "NCAAB", "ncaaf": "NCAAF", "cfb": "NCAAF", "mlb": "MLB"}

def norm_market_field(m):
    m = (m or "").lower()
    table = [("prop_3pt", "prop_threes"), ("prop_ast", "prop_assists"), ("prop_reb", "prop_rebounds"),
             ("prop_pts", "prop_points"), ("prop_pra", "prop_pra"), ("prop_goal", "prop_goals"),
             ("prop_recyds", "prop_rec_yds"), ("prop_rshyds", "prop_rush_yds"), ("prop_passyds", "prop_pass_yds"),
             ("prop_rec", "prop_receptions"), ("1h", "period_1h_1q"), ("spread", "spread"), ("total", "total"),
             ("team_total", "team_total"), ("game", "moneyline"), ("ml", "moneyline"), ("prop", "props_generic")]
    for k, v in table:
        if k in m:
            return v
    return None

def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None

def load_ledger():
    paths = ["research/creative/multiple_testing_ledger_gb202.csv"]
    for p in paths:
        if not exists(p):
            continue
        n = 0
        with open(os.path.join(ROOT, p), encoding="utf-8") as f:
            for i, r in enumerate(csv.DictReader(f), 2):
                sp = SPORT_NORM.get((r.get("sport") or "").lower())
                mk = norm_market_field(r.get("market"))
                q = fnum(r.get("bh_q"))
                lo = fnum(r.get("cmp_lo"))
                hi = fnum(r.get("cmp_hi"))
                diff = fnum(r.get("cmp_diff"))
                if lo is None:
                    lo, hi, diff = fnum(r.get("stat_lo")), fnum(r.get("stat_hi")), fnum(r.get("stat_gap"))
                if q is not None and q <= 0.05 and lo is not None and (lo > 0 or hi < 0):
                    verdict = "helped" if lo > 0 else "failed"
                elif lo is not None and lo > 0:
                    verdict = "inconclusive"  # positive but not BH-significant
                elif hi is not None and hi < 0 and q is not None and q <= 0.10:
                    verdict = "failed"
                else:
                    verdict = "inconclusive"
                fam = r.get("family", "")
                text = f"{fam} {r.get('hypothesis','')} {r.get('note','')} {r.get('market','')}"
                hid = f"ledger:{r['id']}"
                nid = add_hypothesis(hid, "ledger", f"{r['id']}: {r.get('hypothesis','')}"[:200], text,
                                     None, None, p, i, extra={"family": fam, "bh_q": q, "effect": diff,
                                                              "ci": [lo, hi], "ledger_verdict": verdict})
                if not nid:
                    continue
                G.nodes[nid]["verdict"] = verdict
                # family as signal
                famsig = {"lean_accuracy": "side_first_lean", "direction": "side_first_lean", "direction_market": "side_first_lean",
                          "direction_strength": "side_first_lean", "ncaab_direction": "side_first_lean", "ncaab_direction_strength": "side_first_lean",
                          "shape": "leg_shape_yes_low_no_high", "shape_calib": "leg_shape_yes_low_no_high", "shape_role": "leg_shape_yes_low_no_high",
                          "ncaab_shape": "leg_shape_yes_low_no_high", "book_shape": "leg_shape_yes_low_no_high",
                          "placed_prot": "leg_shape_yes_low_no_high", "selective_mainline": "price_band_calibration",
                          "selective_mainline_holdout": "price_band_calibration", "model_edge": "model_market_disagreement",
                          "fragility_selection": "dnp_minutes_collapse", "distance": "alt_ladder_distance",
                          "ladder_up": "alt_ladder_distance", "placed_side": "side_first_lean", "placed_direction": "side_first_lean"}.get(fam)
                if famsig == "alt_ladder_distance":
                    G.node("signal:alt_ladder_distance", "signal", "alt ladder distance")
                sigs = set(G.nodes[nid].get("signals", []))
                if famsig:
                    sigs.add(famsig)
                cells = []
                if sp and mk:
                    cells.append((sp, mk))
                elif sp:
                    cells.append((sp, "props_generic" if "prop" in (r.get("market") or "").lower() else "gameline_generic"))
                for s, m in cells:
                    if m == "gameline_generic":
                        G.node("market:gameline_generic", "market", "game lines generic")
                rt = RESULT_EDGE[verdict]
                w = 0.5 if verdict == "inconclusive" and not (lo is not None and lo > 0) else 1.0
                for s, m in cells:
                    cid = f"cell:{s}:{m}"
                    G.node(cid, "sport_market", f"{s} {m.replace('_', ' ')}", sport=s, market=m)
                    G.edge(nid, cid, "tested_together", 1.0, p, i)
                for sg in sorted(sigs):
                    G.edge(nid, f"signal:{sg}", rt, w, p, i)
                    for s, m in cells:
                        cid = f"cell:{s}:{m}"
                        G.node(cid, "sport_market", f"{s} {m.replace('_', ' ')}", sport=s, market=m)
                        G.edge(f"signal:{sg}", cid, rt, w, p, i)
                        G.edge(f"signal:{sg}", cid, "tested_together", 1.0, p, i)
                        if verdict == "inconclusive" and lo is not None and lo > 0:
                            G.edge(f"signal:{sg}", cid, "inconclusive_positive", 1.0, p, i)
                if sp:
                    G.edge(nid, f"sport:{sp}", "tested_together", 1.0, p, i)
                n += 1
        SRC_STATS[p] = {"records": n}

def load_experiment_log():
    p = "research/strategy_lab/EXPERIMENT_LOG.md"
    if not exists(p):
        return
    lines = open(os.path.join(ROOT, p), encoding="utf-8", errors="replace").read().splitlines()
    sections, cur = [], None
    for i, ln in enumerate(lines, 1):
        if re.match(r"^#{2,3}\s", ln):
            if cur:
                sections.append(cur)
            cur = {"head": ln.lstrip("# "), "line": i, "body": []}
        elif cur:
            cur["body"].append(ln)
    if cur:
        sections.append(cur)
    cnt = 0
    seen = Counter()
    for s in sections:
        m = re.search(r"\bExp\s+(\d+[a-z]?)\b", s["head"])
        if not m:
            continue
        body = "\n".join(s["body"])
        vm = None
        for ln in s["body"]:
            mm = VERDICT_LINE.search(ln)
            if mm:
                vm = mm.group(1)
        if vm is None:
            if re.search(r"NO (EXECUTABLE )?EDGE|KILL", body):
                vm = "NO EDGE"
            elif re.search(r"INCONCLUSIVE", body):
                vm = "INCONCLUSIVE"
        seen[m.group(1)] += 1
        hid = f"Exp{m.group(1)}" + (f"#{seen[m.group(1)]}" if seen[m.group(1)] > 1 else "")
        add_hypothesis(hid, "exp", s["head"][:200], body[:5000], vm, "completed", p, s["line"])
        cnt += 1
    SRC_STATS[p] = {"experiment_sections": cnt}

def load_negative_results():
    p = "research/NEGATIVE_RESULTS.md"
    if not exists(p):
        return
    n = 0
    with open(os.path.join(ROOT, p), encoding="utf-8", errors="replace") as f:
        for i, ln in enumerate(f, 1):
            if not re.match(r"^\|\s*20\d\d-", ln):
                continue
            cols = [c.strip() for c in ln.strip().strip("|").split("|")]
            if len(cols) < 5:
                continue
            market, idea, result, verdict = cols[1], cols[2], cols[3], cols[4]
            v = verdict.upper()
            if re.search(r"DEAD|NO-GO|WORSE|FAIL|REJECT", v):
                vr = "NO EDGE"
            elif re.search(r"INCONCLUSIVE|NOT CONCLUSIVE|TESTING|UNPROVEN|NOT EVALUABLE", v):
                vr = "INCONCLUSIVE"
            elif re.search(r"KEPT|SHIPPED|HELPED|GO\b", v):
                vr = "INCONCLUSIVE"
            else:
                vr = "NO EDGE"
            add_hypothesis(f"neg{i}", "negative", f"{market}: {idea}"[:200], f"{market} {idea} {result}", vr, "completed", p, i,
                           extra={"negative_verdict_raw": verdict[:120]})
            n += 1
    SRC_STATS[p] = {"table_rows": n}

def load_scout():
    for p, kind in (("research/scout/hypotheses.jsonl", "scout"), ("research/edge_scout/idea_bank.jsonl", "edgebank")):
        if not exists(p):
            continue
        n = 0
        with open(os.path.join(ROOT, p), encoding="utf-8") as f:
            for i, ln in enumerate(f, 1):
                if not ln.strip():
                    continue
                try:
                    r = json.loads(ln)
                except json.JSONDecodeError:
                    continue
                title = r.get("title") or r.get("hypothesis") or r.get("claim") or r.get("id")
                text = " ".join(str(r.get(k, "")) for k in ("sport", "market", "market_type", "hypothesis", "claim", "factor", "stat", "rule", "test"))
                st = r.get("screen_status")
                status = "proposed"
                nid = add_hypothesis(r.get("id", f"row{i}"), kind, str(title)[:200], text, None, status, p, i,
                                     extra={"screen_status": st})
                n += 1
        SRC_STATS[p] = {"records": n}

def load_creative_reports():
    paths = sorted(rel(x) for x in glob.glob(os.path.join(ROOT, "research/creative/*.md")))
    for p in paths:
        lines = open(os.path.join(ROOT, p), encoding="utf-8", errors="replace").read().splitlines()
        sections, cur = [], {"head": os.path.basename(p), "line": 1, "body": []}
        for i, ln in enumerate(lines, 1):
            if re.match(r"^#{2,3}\s", ln):
                sections.append(cur)
                cur = {"head": ln.lstrip("# "), "line": i, "body": []}
            else:
                cur["body"].append(ln)
        sections.append(cur)
        cnt = 0
        for k, s in enumerate(sections):
            body = "\n".join(s["body"])
            if len(body) < 80:
                continue
            vm = None
            for ln in s["body"]:
                mm = VERDICT_LINE.search(ln)
                if mm:
                    vm = mm.group(1)
            add_hypothesis(f"{os.path.basename(p)}#{k}", "creative", s["head"][:200], body[:5000], vm, "completed" if vm else "proposed", p, s["line"])
            cnt += 1
        SRC_STATS[p] = {"sections": cnt}

def load_discovery():
    paths = sorted(rel(x) for x in glob.glob(os.path.join(ROOT, "research/discovery/*_experiments.json")))
    n = 0
    for p in paths:
        try:
            d = json.load(open(os.path.join(ROOT, p)))
        except Exception:
            continue
        items = d if isinstance(d, list) else d.get("experiments", [])
        for k, r in enumerate(items):
            if not isinstance(r, dict):
                continue
            title = r.get("title") or r.get("slug") or f"disc{k}"
            text = " ".join(str(r.get(kk, "")) for kk in ("hypothesis", "test_plan", "slug"))
            add_hypothesis(f"{os.path.basename(p)}#{r.get('slug', k)}", "disc", str(title)[:200], text, r.get("verdict"), "proposed", p, None)
            n += 1
    SRC_STATS["research/discovery/*_experiments.json"] = {"files": len(paths), "records": n}

def load_variant_ledger():
    p = "research/freebuff_runs/experiment_log.jsonl"
    if not exists(p):
        return
    agg = defaultdict(Counter)
    n = 0
    with open(os.path.join(ROOT, p), encoding="utf-8") as f:
        for ln in f:
            try:
                r = json.loads(ln)
            except json.JSONDecodeError:
                continue
            sid = r.get("study_id")
            if not sid:
                continue
            agg[sid][r.get("status", "?")] += 1
            n += 1
    linked = 0
    for sid, c in agg.items():
        base = re.match(r"((?:FBQ|SLQ|XRES|DISC|GH)-\d+)", sid)
        key = base.group(1) if base else sid
        nid = f"hyp:queue:{key}"
        if nid in G.nodes:
            G.nodes[nid]["variant_status_counts"] = dict(c)
            linked += 1
    SRC_STATS[p] = {"variant_rows": n, "studies": len(agg), "linked_to_queue_nodes": linked}

def load_families():
    p = "research/freebuff_runs/hypothesis_families.jsonl"
    if not exists(p):
        return
    n = 0
    with open(os.path.join(ROOT, p), encoding="utf-8") as f:
        for i, ln in enumerate(f, 1):
            try:
                r = json.loads(ln)
            except json.JSONDecodeError:
                continue
            fid = f"family:{r.get('family')}"
            G.node(fid, "family", str(r.get("family")), p, i, versions_tested=r.get("versions_tested"),
                   dead_end=r.get("dead_end"), family_verdict=r.get("verdict"))
            n += 1
    SRC_STATS[p] = {"records": n}

# ---------------------------------------------------------------- data lake
LAKE_TABLES = {}

def load_lake():
    man = "data/lake/manifest.json"
    if exists(man):
        m = json.load(open(os.path.join(ROOT, man)))
        SRC_STATS[man] = {"tables": len(m.get("tables", {})), "built_at_pt": m.get("built_at_pt")}
    try:
        import pyarrow.parquet as pq
    except ImportError:
        pq = None
    for sport_dir in sorted(glob.glob(os.path.join(ROOT, "data/lake/sport=*"))):
        sport = SPORT_NORM.get(os.path.basename(sport_dir).split("=")[1].lower())
        if not sport:
            continue
        for tdir in sorted(glob.glob(os.path.join(sport_dir, "table=*"))):
            t = os.path.basename(tdir).split("=")[1]
            files = sorted(glob.glob(os.path.join(tdir, "season=*", "*.parquet")))
            seasons = sorted(f.split("season=")[1].split("/")[0] for f in files)
            cols = []
            rows = 0
            if pq and files:
                try:
                    cols = pq.read_schema(files[-1]).names
                    rows = sum(pq.read_metadata(f).num_rows for f in files)
                except Exception:
                    pass
            did = f"data:lake:{sport}:{t}"
            G.node(did, "data_source", f"lake {sport} {t}", rel(tdir), None, seasons=[seasons[0], seasons[-1]] if seasons else [],
                   n_season_files=len(files), rows=rows, columns=cols[:80])
            G.edge(f"sport:{sport}", did, "depends_on", 1.0, rel(tdir), None, directed=True)
            LAKE_TABLES.setdefault(sport, {})[t] = {"seasons": [seasons[0], seasons[-1]] if seasons else [], "rows": rows, "columns": cols}
    SRC_STATS["data/lake (parquet metadata)"] = {s: sorted(v) for s, v in LAKE_TABLES.items()}

ODDS_HIST = {}

def load_odds_hist():
    p = "data/odds_hist.db"
    full = os.path.join(ROOT, p)
    if not os.path.exists(full):
        MISSING.append(p)
        return
    c = sqlite3.connect(f"file:{full}?mode=ro", uri=True)
    c.execute("PRAGMA query_only=ON")
    tabs = [r[0] for r in c.execute("select name from sqlite_master where type='table' order by name")]
    if "prop_lines" in tabs:
        for sport, n, lo, hi, nd in c.execute("select sport, count(*), min(commence_time), max(commence_time), count(distinct substr(commence_time,1,10)) from prop_lines group by sport"):
            s = {"americanfootball_nfl": "NFL", "basketball_nba": "NBA", "icehockey_nhl": "NHL"}.get(sport)
            mkts = dict(c.execute("select market, count(*) from prop_lines where sport=? group by market", (sport,)).fetchall())
            ODDS_HIST[s or sport] = {"rows": n, "first": lo, "last": hi, "distinct_dates": nd, "markets": mkts}
            if s:
                did = f"data:odds_hist:prop_lines:{s}"
                G.node(did, "data_source", f"odds_hist prop_lines {s}", p, None, rows=n, first=lo, last=hi, distinct_dates=nd, markets=mkts)
                G.edge(f"sport:{s}", did, "depends_on", 1.0, p, None, directed=True)
    c.close()
    SRC_STATS[p + " (sqlite mode=ro)"] = {"tables": tabs, "prop_lines": ODDS_HIST}

KALSHI_LADDER = {}

def load_kalshi_ladder_coverage():
    p = "research/creative/work/ladder_latest.parquet"
    if not exists(p):
        return
    try:
        import duckdb
    except ImportError:
        return
    c = duckdb.connect()
    for lg, mt, n, nd, lo, hi in c.execute(f"select league, mtype, count(*), count(distinct slate), min(slate), max(slate) from '{os.path.join(ROOT, p)}' group by 1,2 order by 1,2").fetchall():
        s = SPORT_NORM.get(str(lg).lower(), str(lg).upper())
        KALSHI_LADDER.setdefault(s, {})[mt] = {"rows": n, "dates": nd, "first": str(lo), "last": str(hi)}
    SRC_STATS[p] = KALSHI_LADDER

# ---------------------------------------------------------------- correlations
def add_correlations():
    """Correlation edges = phi coefficient of co-mention across hypothesis texts,
    for signal-signal and signal-market pairs with >= 8 co-mentions."""
    hyps = [n for n in G.nodes.values() if n["type"] == "hypothesis"]
    N = len(hyps)
    memb = defaultdict(set)
    for h in hyps:
        for s in h.get("signals", []):
            memb[f"signal:{s}"].add(h["id"])
        for m in h.get("models", []):
            memb[f"model:{m}"].add(h["id"])
        for m in h.get("markets", []):
            memb[f"market:{m}"].add(h["id"])
        for s in h.get("sports", []):
            memb[f"sport:{s}"].add(h["id"])
    keys = sorted(memb)
    import math
    cnt = 0
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            if a.split(":")[0] == "sport" and b.split(":")[0] == "sport":
                continue
            n11 = len(memb[a] & memb[b])
            if n11 < 8:
                continue
            n10 = len(memb[a]) - n11
            n01 = len(memb[b]) - n11
            n00 = N - n11 - n10 - n01
            den = math.sqrt((n11 + n10) * (n01 + n00) * (n11 + n01) * (n10 + n00))
            if den == 0:
                continue
            phi = (n11 * n00 - n10 * n01) / den
            if abs(phi) < 0.05:
                continue
            G.edge(a, b, "correlation", round(phi, 4), "derived: co-mention phi across hypothesis texts", None)
            cnt += 1
    SRC_STATS["derived_correlations"] = {"pairs": cnt, "hypotheses": N}

def link_parents(queue_items):
    """Parent-study links between hypotheses (tested together / lineage)."""
    cnt = 0
    for n in list(G.nodes.values()):
        for p in n.get("parents", []) or []:
            m = ID_RE.search(str(p)) or re.search(r"(fbq\d+|slq\d+)", str(p), re.I)
            if not m:
                continue
            pid = m.group(1).upper().replace(" ", "-")
            pid = re.sub(r"^(FBQ|SLQ)(\d+)$", r"\1-\2", pid)
            tgt = f"hyp:queue:{pid}"
            if tgt in G.nodes:
                G.edge(n["id"], tgt, "child_of", 1.0, None, None, directed=True)
                cnt += 1
    SRC_STATS["parent_links"] = {"edges": cnt}

def build():
    q = load_queue()
    load_master_findings()
    load_ideas()
    load_claims()
    load_context_graph()
    load_ledger()
    load_experiment_log()
    load_negative_results()
    load_scout()
    load_creative_reports()
    load_discovery()
    load_variant_ledger()
    load_families()
    load_lake()
    load_odds_hist()
    load_kalshi_ladder_coverage()
    link_parents(q)
    add_correlations()

    # A study retracted/killed after its first verdict must not keep helped edges.
    fixed = 0
    for key, e in list(G.edges.items()):
        if e["type"] in ("helped", "helped_fix"):
            for x in (e["source"], e["target"]):
                n = G.nodes.get(x)
                if n and n["type"] == "hypothesis" and n.get("verdict") in ("killed", "failed"):
                    e["type"] = "failed"
                    fixed += 1
                    break
    if fixed:
        merged = {}
        for e in G.edges.values():
            k = (e["source"], e["target"], e["type"])
            if k in merged:
                merged[k]["weight"] += e["weight"]; merged[k]["count"] += e["count"]
                for ev in e["evidence"]:
                    if ev not in merged[k]["evidence"] and len(merged[k]["evidence"]) < 6:
                        merged[k]["evidence"].append(ev)
            else:
                merged[k] = e
        G.edges = merged
    SRC_STATS["killed_edge_relabel"] = {"edges_relabelled_failed": fixed}

    nodes = sorted(G.nodes.values(), key=lambda n: n["id"])
    edges = sorted(G.edges.values(), key=lambda e: (e["type"], e["source"], e["target"]))
    for e in edges:
        e["weight"] = round(e["weight"], 4)
    now = datetime.datetime.now().astimezone()
    meta = {
        "built_at": now.isoformat(timespec="seconds"),
        "built_at_pt": now.strftime("%Y-%m-%d %I:%M %p PT"),
        "builder": "research/strategy_graph/build_graph.py",
        "node_counts": dict(sorted(Counter(n["type"] for n in nodes).items())),
        "edge_counts": dict(sorted(Counter(e["type"] for e in edges).items())),
        "hypothesis_verdicts": dict(sorted(Counter(n.get("verdict") for n in nodes if n["type"] == "hypothesis").items())),
        "hypothesis_kinds": dict(sorted(Counter(n.get("hyp_kind") for n in nodes if n["type"] == "hypothesis").items())),
        "sources": SRC_STATS,
        "missing_sources": MISSING,
        "lake_tables": LAKE_TABLES,
        "odds_hist_prop_lines": ODDS_HIST,
        "kalshi_ladder_latest_coverage": KALSHI_LADDER,
        "notes": [
            "Verdict mapping: EDGE/DEPLOYABLE FIX/CONFIRMED -> helped (proxy/historical/inherited EDGE -> helped_proxy); NO EDGE/REFUTED/dead -> failed; KILLED/retired -> killed; INCONCLUSIVE/OPEN/proposed -> inconclusive or untested.",
            "Ledger rows: helped only if BH q<=0.05 and CI lower bound > 0; positive but not BH-significant -> inconclusive (tagged inconclusive_positive).",
            "Correlation edges are co-mention phi coefficients across hypothesis texts, not outcome correlations.",
            "Taxonomy tagging is keyword/regex based; tags are approximate.",
        ],
    }
    out = {"metadata": meta, "nodes": nodes, "edges": edges}
    with open(os.path.join(HERE, "graph.json"), "w") as f:
        json.dump(out, f, separators=(",", ":"), sort_keys=False, default=str)
    with open(os.path.join(HERE, "stats.json"), "w") as f:
        json.dump(meta, f, indent=1, default=str)
    print(json.dumps({k: meta[k] for k in ("built_at_pt", "node_counts", "edge_counts", "hypothesis_verdicts", "hypothesis_kinds", "missing_sources")}, indent=1, default=str))

if __name__ == "__main__":
    build()
