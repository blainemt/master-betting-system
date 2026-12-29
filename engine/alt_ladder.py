"""Alt-ladder leg finder + alt-parlay builder (Nov 23, 2026; study research/grok_work/alt_ladder_2026-11-23).

Replaces long-shot stacking. A leg qualifies only if its CALIBRATED probability (Benter blend of model and Kalshi ask,
per sport/family, fitted out-of-sample) is >= 0.75 and beats the ask by fee + 1c. Per (game, market, side) only the
softest rung (largest cal_p - ask) is kept. Parlays: 4-7 legs, <=2 legs per game, games not reused across tickets,
correlation-aware joint probability, and a ticket is built only if cal joint * executable multiplier > 1.
If nothing qualifies the builder returns no tickets (place nothing, say so).
Params: data/engine/alt_ladder_v1.json (blend coefficients, rho, promoted cells)."""
import json, math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARAMS = ROOT / 'data/engine/alt_ladder_v1.json'
MIN_P, MARGIN, MIN_LEGS, MAX_LEGS, PER_GAME = 0.75, 0.01, 4, 7, 2
FILL = 0.90
_E = 1e-6


def lg(p):
    p = min(1 - _E, max(_E, float(p))); return math.log(p / (1 - p))


def sg(z):
    return 1 / (1 + math.exp(-max(-35., min(35., z))))


def fee(ask):
    return 0.07 * ask * (1 - ask)


def family(market):
    return 'prop' if str(market).startswith('PROP') else 'game'


def load_params(path=PARAMS):
    try: return json.loads(Path(path).read_text())
    except (OSError, ValueError): return None


MODEL_CAP = 0.95  # raw model p at/above this is degenerate (paper trial NBA >=.95: model .992, ask .604, hit .603) -> treated as missing


def _missing(m):
    return m is None or (isinstance(m, float) and math.isnan(m))


def cal_prob(model_p, ask, sport, market, P):
    """Leg probability. Promoted 2026-11-28 (research/calib_replication_2026-11-28): for cells listed in P['leg_prob'] it is the
    ask-anchored linear blend w*model + (1-w)*ask, with a model p >= MODEL_CAP (or missing) treated as missing -> p = ask.
    Cells not listed keep the legacy Benter blend sigmoid(a + b*logit(model) + c*logit(ask)) / market-only Platt. None if no params."""
    fam = family(market); k = f'{sport}|{fam}'
    lp = P.get('leg_prob', {})
    if k in lp:
        if ask is None: return None
        w = float(lp[k]['w']); cap = float(lp[k].get('model_cap', MODEL_CAP))
        if _missing(model_p) or float(model_p) >= cap or float(model_p) <= 1 - cap + 1e-12 or w <= 0: return float(ask)
        return w * float(model_p) + (1 - w) * float(ask)
    if model_p is not None and not (isinstance(model_p, float) and math.isnan(model_p)) and k in P.get('blend', {}):
        a, b, c = P['blend'][k]; return sg(a + b * lg(model_p) + c * lg(ask))
    if k in P.get('market_only', {}):
        a, c = P['market_only'][k]; return sg(a + c * lg(ask))
    return None


def qualify(rows, P, min_p=MIN_P, margin=MARGIN):
    """rows: dicts with sport, game (event id), market, selection, line, ask, model_p, player(optional).
    Returns softest qualifying rung per (game, market, selection[, player]) with cal_p and edge."""
    best = {}
    for r in rows:
        ask = r.get('ask')
        if ask is None or not 0.03 < ask < 0.97: continue  # 0.97+/0.03- asks are empty-book placeholders
        cp = cal_prob(r.get('model_p'), ask, r['sport'], r['market'], P)
        if cp is None or cp < min_p: continue
        edge = cp - ask - fee(ask)
        if edge < margin: continue
        k = (r['game'], r['market'], r['selection'], r.get('player') or '')
        cand = dict(r, cal_p=cp, edge=edge, family=family(r['market']))
        if k not in best or edge > best[k]['edge']: best[k] = cand
    # one rung per player
    out, seen = [], set()
    for c in sorted(best.values(), key=lambda c: -c['edge']):
        pk = (c['game'], c.get('player')) if c.get('player') else None
        if pk and pk in seen: continue
        if pk: seen.add(pk)
        out.append(c)
    return out


def pair_joint(a, b, rho):
    pa, pb = a['cal_p'], b['cal_p']
    j = pa * pb + rho * math.sqrt(pa * (1 - pa) * pb * (1 - pb))
    return min(max(j, max(0., pa + pb - 1)), min(pa, pb))


def joint(legs, P):
    """Product across games; within a game (<=2 legs) pairwise correlation from fitted rho by family pair."""
    rho = (P or {}).get('rho', {})
    byg = defaultdict(list)
    for l in legs: byg[l['game']].append(l)
    j = 1.0
    for g, ls in byg.items():
        if len(ls) == 1: j *= ls[0]['cal_p']
        elif len(ls) == 2:
            fams = '-'.join(sorted([ls[0]['family'], ls[1]['family']]))
            j *= pair_joint(ls[0], ls[1], max(0.0, rho.get(fams, 0.0)))  # never credit negative correlation
        else: raise ValueError('per-game cap exceeded')
    return j


def haircut_ratio(posted, P):
    """Expected maker quote / posted payout. Fitted ln(ratio) = a + b*ln(posted) (RFQ records, research/calib_replication_2026-11-28);
    falls back to the flat FILL when P has no 'haircut' block. Capped at hc['cap'] (never credits a better-than-posted fill)."""
    hc = (P or {}).get('haircut')
    if not hc or posted is None or posted <= 1: return FILL
    return min(float(hc.get('cap', 1.0)), math.exp(float(hc['a']) + float(hc['b']) * math.log(posted)))


def build(legs, P, max_tickets=2, fill=None, min_legs=MIN_LEGS, max_legs=MAX_LEGS, per_game=PER_GAME, used_games=()):
    """Greedy by edge. Returns tickets [{legs, price, mult, joint, ev}] with EV>0; [] means place nothing."""
    pool = sorted(legs, key=lambda l: -l['edge']); used = set(used_games); tickets = []
    for _ in range(max_tickets):
        cnt = defaultdict(int); pick = []
        for l in pool:
            if l['game'] in used or cnt[l['game']] >= per_game: continue
            if any(l is x for t in tickets for x in t['legs']): continue
            pick.append(l); cnt[l['game']] += 1
            if len(pick) >= max_legs: break
        if len(pick) < min_legs: break
        price = math.prod(l['ask'] for l in pick)
        posted = 1 / price
        mult = posted * (haircut_ratio(posted, P) if fill is None else fill)
        jp = joint(pick, P)
        if jp * mult <= 1: break
        tickets.append(dict(legs=pick, price=price, mult=mult, joint=jp, ev=jp * mult - 1, games=sorted({l['game'] for l in pick})))
        used |= {l['game'] for l in pick}
    return tickets


def live_cells(P):
    """Sport|family cells promoted for real placement. Others are shadow-only."""
    return set((P or {}).get('promoted', []))
