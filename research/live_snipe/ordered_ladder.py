"""Ordered v2 ladder: maximum top tier first, then distinct tiers sharing qualifying legs."""
import json
import math
from pathlib import Path

from research.live_snipe import leg_policy_v2 as v

# Recent post-rule fills, used only before live RFQ quotes are available.
DEFAULT_FILL_CURVE = [
    [3.0, 0.92], [7.5, 0.88], [15.0, 0.88], [35.0, 0.73], [75.0, 0.80],
    [175.0, 0.75], [375.0, 0.56], [750.0, 0.49], [2000.0, 0.40], [5000.0, 0.25],
]


def key(legs):
    return tuple(sorted((str(l.get("ticker") or l.get("market_ticker")), str(l.get("side") or "yes").lower())
                        for l in (legs or [])))


def posted(legs):
    return math.prod(1.0 / float(l["side_ask"]) for l in legs) if legs else 0.0


def estimate(legs, cfg):
    p = posted(legs)
    if not legs:
        return 0.0
    curve = cfg.get("_ladder_fill_curve") or DEFAULT_FILL_CURVE
    return p * v.fill_ratio(p, {"fill_curve": curve})


def recent_fill_curve(bets_dir, max_files=600):
    """Median observed fill/posted ratios from recent receipts; read-only."""
    import statistics
    try:
        files = sorted(Path(bets_dir).glob("20*.json"), key=lambda p: p.name, reverse=True)[:max_files]
    except OSError:
        return [list(x) for x in DEFAULT_FILL_CURVE]
    buckets = [(0, 5, 3), (5, 10, 7.5), (10, 20, 15), (20, 50, 35), (50, 100, 75),
               (100, 250, 175), (250, 500, 375), (500, 1000, 750), (1000, 3000, 2000),
               (3000, float("inf"), 5000)]
    vals = [[] for _ in buckets]
    dates = set()
    for p in files:
        dates.add(p.name[:10])
        if len(dates) > 3:
            break
        try:
            d = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        if not isinstance(d, dict) or not d.get("placed"):
            continue
        pm = v._f(d.get("posted_mult"))
        payout = v._f(d.get("payout"))
        cost = v._f(d.get("all_in"))
        fm = payout / cost if payout and cost else v._f(d.get("fill_multiple"))
        if not pm or not fm or pm <= 0 or fm <= 0:
            continue
        for i, (a, b, _) in enumerate(buckets):
            if a <= pm < b:
                vals[i].append(fm / pm)
                break
    out = []
    for i, (_, _, x) in enumerate(buckets):
        ratio = statistics.median(vals[i]) if len(vals[i]) >= 3 else DEFAULT_FILL_CURVE[i][1]
        out.append([float(x), round(max(0.05, min(1.2, ratio)), 4)])
    return out


def probability(l):
    mg = l.get("model_gate")
    if isinstance(mg, dict):
        rp = v._f(mg.get("recal_p"))
        if rp is not None:
            return rp
        mp = v._f(mg.get("model_p"))
        if mp is not None:
            return mp
    return v._f(l.get("model_p"))


def problem(l, cfg, floor=None):
    """Return why a leg cannot enter the ordered ladder."""
    from research.live_snipe import forward_recal, side_first_gate as sfg
    from research.live_snipe import mandatory_model_gate as gate
    from research.live_snipe.ncaaf_admission import ncaaf_problem

    fl = max(0.85, float(floor or cfg.get("floor") or 0.85), float(cfg.get("_model_gate_floor") or 0.85))
    p, ask = probability(l), v._f(l.get("side_ask"))
    if p is None or p > 1 or p < fl - 1e-9:
        return "forward-recalibrated probability below floor"
    if ask is None or not (max(.85, float(cfg.get("min_ask", .85))) - 1e-9
                           <= ask <= min(.95, float(cfg.get("max_ask", .95))) + 1e-9):
        return "ask outside 0.85-0.95"
    if p + 1e-9 < ask + forward_recal.fee_per_contract(ask) and (
            isinstance(l.get("model_gate"), dict) or cfg.get("_ordered_strict")):
        return "forward-recalibrated probability below ask plus fee"
    mg = l.get("model_gate")
    if mg is None:
        if cfg.get("_ordered_strict"):
            return "mandatory model gate missing"
    else:
        if not isinstance(mg, dict) or mg.get("ok") is not True:
            return "mandatory model gate rejected"
        mp = v._f(mg.get("model_p"))
        if mp is None or mp < fl - 1e-9 or mp + 1e-9 < ask:
            return "in-house model probability failed"
    if str(l.get("side") or "").lower() not in ("yes", "no"):
        return "invalid side"
    if not str(l.get("cal_source") or "").startswith("v2:"):
        return "missing v2 model calibration"
    ticker = str(l.get("ticker") or l.get("market_ticker") or "")
    if (gate.is_prop(l) or v.is_prop(l)) and "PROT" not in ticker.split("-")[0].upper():
        return "player prop is not protected"
    sf = l.get("side_first")
    if cfg.get("side_first_gate", True) and not cfg.get("_ordered_side_first_off"):
        if isinstance(sf, dict):
            if sf.get("status") == "rejected":
                return "side-first rejected"
            if sf.get("status") == "aligned":
                line, main = v._f(sf.get("line")), v._f(sf.get("main_line"))
                if line is not None and main is not None:
                    why = sfg.decision(l.get("side"), line, main, sf.get("lean"))
                    if why:
                        return "side-first rejected"
                elif sf.get("lean") not in ("over", "under"):
                    return "side-first rejected"
        if cfg.get("_ordered_strict") and sfg.parse(l):
            if not isinstance(sf, dict) or sf.get("status") != "aligned":
                return "side-first unverified"
    if v.veto_ncaab_total_yes_enabled(cfg) and v.veto_ncaab_total_yes_enabled(cfg) and v._is_ncaab_game_total(l) and l.get("side") == "yes":
        return "NCAAB total YES vetoed"
    if v.veto_nhl_ast_no_enabled(cfg) and v._is_nhl_ast_no(l) and l.get("side") == "no":
        return "NHL assists NO vetoed"
    sharp = None
    for f in ("sharp_no_vig_p", "sharp_p"):
        x = v._f(l.get(f))
        if x is not None and 0 < x < 1:
            sharp = x
            break
    if sharp is not None:
        cals = [v._f(l.get("cal_p")), v._f(l.get("model_p"))]
        cal = next((x for x in cals if x is not None), p)
        if abs(cal - sharp) > .07 + 1e-12:
            return "sharp disagreement above 7pp"
    return ncaaf_problem(l)


def eligible(cands, cfg, floor=None):
    out, seen = [], set()
    for l in cands or []:
        k = key([l])
        if k in seen or problem(l, cfg, floor):
            continue
        seen.add(k)
        out.append(l)
    return out


def combo_ok(legs, cfg):
    if not legs:
        return False
    mx = cfg.get("_kalshi_size_max")
    if mx and len(legs) > int(mx):
        return False
    return all(v._true_max_compatible(legs[:i], l, cfg) for i, l in enumerate(legs))


def hit_first(cfg):
    """cfg hit_rate_ranking: rank by likelihood to hit instead of by model-minus-price edge."""
    return bool(cfg.get("hit_rate_ranking", False))


def hit_score(l):
    """Average of our probability and Kalshi's price. High only when both like the leg."""
    return ((probability(l) or 0.0) + float(l["side_ask"])) / 2.0


def rank(l, cfg):
    p = probability(l) or 0.0
    ask = float(l["side_ask"])
    if hit_first(cfg):
        return (0, -round(hit_score(l), 8), str(l["ticker"]))
    preferred = .85 - 1e-9 <= ask <= .92 + 1e-9
    # Prefer the 0.85-0.92 band and legs with the largest model edge.
    score = (p - ask) + .35 * (-math.log(ask))
    if preferred:
        return (0, -round(score, 8), str(l["ticker"]))
    return (1, -round(score, 8), str(l["ticker"]))


def maximum(cands, cfg, floor=None):
    pool = eligible(cands, cfg, floor)
    if not pool:
        return []

    def low(l):
        if hit_first(cfg):
            return (-hit_score(l), str(l["ticker"]))
        return (float(l["side_ask"]), str(l["ticker"]))

    def quality(x):
        # Leg count always comes first; this only breaks ties between equally long tickets.
        if hit_first(cfg):
            return math.prod(hit_score(l) for l in x)
        return posted(x)

    by_game = {}
    for i, l in enumerate(pool):
        by_game.setdefault(v.game(l), []).append(i)
    degrees = {}
    for ids in by_game.values():
        for i in ids:
            degrees[id(pool[i])] = sum(
                1 for j in ids if i != j and not v._true_max_compatible([pool[j]], pool[i], cfg))
    orders = [
        sorted(pool, key=low),
        sorted(pool, key=lambda l: (degrees[id(l)], low(l))),
        sorted(pool, key=lambda l: (degrees[id(l)], rank(l, cfg))),
        sorted(pool, key=lambda l: rank(l, cfg)),
        sorted(pool, key=lambda l: (0 if v._kind_norm(l) == "game_total" else 1, low(l))),
        sorted(pool, key=lambda l: (0 if v.is_prop(l) else 1, low(l))),
        sorted(pool, key=lambda l: (0 if v._kind_norm(l) in ("moneyline", "spread") else 1, low(l))),
    ]
    mx = int(cfg.get("_kalshi_size_max") or 0)

    def fill(order):
        sel = []
        for l in order:
            if mx and len(sel) >= mx:
                break
            if v._true_max_compatible(sel, l, cfg):
                sel.append(l)
        return sel

    trials = [fill(o) for o in orders]
    best = max(trials, key=lambda x: (len(x), quality(x)))
    # Replace one selected leg with two others when doing so increases the count.
    chosen = {key([l]) for l in best}
    remaining = [l for l in pool if key([l]) not in chosen]
    if remaining and (not mx or len(best) < mx):
        improved = True
        while improved and (not mx or len(best) < mx):
            improved = False
            for i in range(len(best)):
                rest = best[:i] + best[i + 1:]
                trial = list(rest)
                added = []
                for l in sorted(remaining, key=low):
                    if mx and len(trial) >= mx:
                        break
                    if v._true_max_compatible(trial, l, cfg):
                        # Only consider legs unlocked by removing this one, plus unrelated leftovers.
                        trial.append(l)
                        added.append(l)
                if len(trial) > len(best):
                    best = trial
                    chosen = {key([l]) for l in best}
                    remaining = [l for l in pool if key([l]) not in chosen]
                    improved = True
                    break
    return [dict(l) for l in best]


def alternatives(current, cands, cfg, *, top=False, min_legs=2):
    """Yield distinct nearby combinations, preserving the top tier's leg count whenever possible."""
    pool = eligible(cands, cfg)
    current = [dict(l) for l in current or []]
    seen = {key(current)}

    def fresh(x):
        k = key(x)
        if len(x) < max(2, min_legs) or k in seen:
            return False
        seen.add(k)
        return True

    # Adding an unused compatible leg is always good for the maximum ticket.
    mx = int(cfg.get("_kalshi_size_max") or 0)
    additions = []
    for l in sorted(pool, key=lambda z: (float(z["side_ask"]), str(z["ticker"]))):
        if mx and len(current) >= mx:
            break
        if v._true_max_compatible(current, l, cfg):
            x = current + [dict(l)]
            if fresh(x):
                additions.append(x)
    if top:
        yield from additions

    if top:
        # Other maximum-size combinations: different selections across the whole ticket.
        pass

    replacements = []
    for i, cur in enumerate(current):
        rest = current[:i] + current[i + 1:]
        for l in pool:
            if key([l]) == key([cur]):
                continue
            if not v._true_max_compatible(rest, l, cfg):
                continue
            x = rest[:i] + [dict(l)] + rest[i:]
            if fresh(x):
                same = v.unit(l) == v.unit(cur)
                replacements.append(((0 if same else 1),
                                     abs(math.log(float(l["side_ask"]) / float(cur["side_ask"]))),
                                     float(l["side_ask"]) if top else 0.0, i, str(l["ticker"]), x))
    replacements.sort(key=lambda r: r[:5])
    for r in replacements:
        yield r[5]

    # Two-leg replacements handle repeated retries after single replacements are exhausted.
    swaps = replacements[:80]
    count = 0
    for a in range(len(swaps)):
        for b in range(a + 1, len(swaps)):
            ia, ib = swaps[a][4] if False else swaps[a][3], swaps[b][3]
            if ia == ib:
                continue
            x = [dict(l) for l in current]
            x[ia] = dict(swaps[a][5][ia])
            x[ib] = dict(swaps[b][5][ib])
            if key(x) in seen:
                continue
            if combo_ok(x, cfg) and fresh(x):
                yield x
                count += 1
                if count >= 200:
                    break
        if count >= 200:
            break

    if not top:
        # Nearby subsets: remove the leg contributing the least payout first.
        drops = []
        for i in range(len(current)):
            x = current[:i] + current[i + 1:]
            if fresh(x):
                drops.append(x)
        yield from sorted(drops, key=lambda x: -posted(x))
        yield from additions
        # Other subsets of the same size, useful when every current subset collides.
        subset = current
        for i in reversed(range(len(subset))):
            base = subset[:i] + subset[i + 1:]
            for j in reversed(range(len(base))):
                x = base[:j] + base[j + 1:]
                if fresh(x):
                    yield x
    else:
        # No same-size alternative exists. Preserve as many legs as possible.
        drops = []
        for i in range(len(current)):
            x = current[:i] + current[i + 1:]
            if fresh(x):
                drops.append(x)
        yield from sorted(drops, key=lambda x: -posted(x))


def first_alternative(current, cands, cfg, forbidden, **kw):
    gen = alternatives(current, cands, cfg, **kw)
    for x in gen:
        if not forbidden(x):
            return [dict(l) for l in x]
    return None


def build(cands, ladder, cfg, floor=None):
    fl = max(0.85, float(floor or cfg.get("floor") or 0.85))
    extra = list(cfg.get("_tiebreak_extra") or []) + list(cfg.get("_top_exposure_extra") or [])
    lower_cands = list(cands) + list(cfg.get("_tiebreak_extra") or [])
    all_cands = lower_cands + list(cfg.get("_top_exposure_extra") or [])
    tiers = sorted(set(float(t) for t in ladder))
    top = maximum(all_cands, cfg, fl)
    rungs, info = {}, {}
    has_top = any(t == 1000.0 for t in tiers)

    # Lower tiers cannot use players reserved for the top tier by the daily exposure rule.
    exposure = {key([l]) for l in cfg.get("_top_exposure_extra") or []}
    base_pool = [l for l in top if key([l]) not in exposure]

    # Put better-value legs first, while interleaving so every prefix is a useful ticket.
    ordered = sorted(base_pool, key=lambda l: rank(l, cfg))
    n = len(ordered)
    lower = [t for t in tiers if t != 1000.0]

    def first_reaching(target):
        for k in range(2, n + 1):
            if estimate(ordered[:k], cfg) + 1e-9 >= target:
                return k
        return None

    sizes = {}
    if lower and n:
        reserve = 1 if has_top or exposure else 0
        if not has_top:
            upper_bound = n
        else:
            upper_bound = n - reserve
        upper_bound = max(min(2, n), upper_bound)

        natural = [first_reaching(t) for t in lower]
        # Target each lower tier's estimated fill when the pool can support the whole ladder.
        capacity_limit = upper_bound
        if all(k is not None and k <= capacity_limit for k in natural):
            prev = 1
            for j, t in enumerate(lower):
                remaining = len(lower) - j - 1
                k = max(natural[j], prev + 1, min(2, n))
                k = min(k, max(min(2, n), capacity_limit - remaining))
                sizes[t] = k
                prev = k
        elif len(lower) == 1 and not has_top:
            sizes[lower[0]] = natural[0] or n
        else:
            # Thin pool: spread tiers across the available payout range.
            m = len(lower)
            # Lowest tier still uses a substantial share of a small pool.
            start = max(min(2, n), min(capacity_limit, int(math.floor(capacity_limit * .55))))
            if len(lower) == 1:
                start = capacity_limit
            end = capacity_limit
            prev = 1
            for j, t in enumerate(lower):
                if m == 1:
                    k = end
                else:
                    k = int(round(start + (end - start) * j / (m - 1)))
                nat = natural[j]
                if nat is not None and nat < k:
                    # Don't force a lower tier far above its own target.
                    k = nat
                k = max(k, prev + 1)
                remaining = m - j - 1
                k = min(k, max(min(2, n), capacity_limit - remaining))
                k = max(min(2, n), k)
                sizes[t] = k
                prev = k
        for t in lower:
            rungs[t] = [dict(l) for l in ordered[:min(n, sizes[t])]]
        if not has_top:
            pass
    else:
        for t in lower:
            rungs[t] = []

    if has_top:
        rungs[1000.0] = [dict(l) for l in top]

    # Late-slate caps remain available for lower tiers only; 1000x ignores them.
    caps = cfg.get("_ordered_lower_caps") or {}
    for t in lower:
        c = caps.get(t)
        if c and len(rungs.get(t, [])) > c:
            rungs[t] = rungs[t][:int(c)]

    # Ensure distinct combinations even on a very small slate.
    used = set()
    priority = ([1000.0] if has_top else []) + lower
    final = {}
    if has_top:
        used.add(key(rungs[1000.0]))
        final[1000.0] = rungs[1000.0]
    for t in lower:
        x = rungs.get(t) or []
        if len(x) >= 2 and key(x) in used:
            alt = first_alternative(x, lower_cands, cfg, lambda z: key(z) in used,
                                    top=False)
            if alt is not None:
                x = alt
        final[t] = x
        if x:
            used.add(key(x))

    out = {}
    for t in tiers:
        x = final.get(t, [])
        out[t] = x
        pm = posted(x)
        info[t] = {
            "prob_floor_used": fl,
            "prob_floor_note": "v2 forward-recalibrated floor %.2f" % fl,
            "posted_target": round(float(t), 1),
            "target_met": estimate(x, cfg) >= t,
            "est_win_p": round(math.prod(probability(l) for l in x), 6) if x else None,
            "est_fill_mult": round(estimate(x, cfg), 2) if x else None,
            "ordered_ladder": True,
        }
        if t == 1000.0:
            info[t]["max_qualifying_legs"] = {
                "before": len(eligible(all_cands, cfg, fl)), "after": len(x),
                "note": "top tier built first from every qualifying leg; only Kalshi limits and conflicts apply",
            }
    return out, info


def quote_value(r):
    if not r.get("_quoted"):
        return None
    summary = r.get("chosen_quote_summary") or {}
    x = v._f(summary.get("fill_mult"))
    if x is None or x <= 0:
        x = v._f(r.get("quote_multiple"))
    return x if x is not None and x > 0 else None


def assign_quotes(rungs):
    """Assign actual quoted tickets to tiers in ascending payout order.

    The 1000x tier retains its maximum-leg ticket. If every maximum-leg ticket
    ... this is resolved by quoting: live code first quotes extensions.
    Returns a mapping id(target rung) -> source rung.
    """
    quoted = [r for r in rungs if quote_value(r) is not None]
    quoted_tiers = sorted(quoted, key=lambda r: float(r["target_multiple"]))
    sources = sorted(
        quoted,
        key=lambda r: (
            quote_value(r),
            len(r.get("legs") or []),
            -float(r["target_multiple"]),
        ),
    )
    return {id(dst): src for dst, src in zip(quoted_tiers, sources)}
