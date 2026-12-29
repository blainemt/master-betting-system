"""Alt-parlay builder for the Kalshi auto-bet routine (replaces long-shot lottery stacks). NEVER places orders.

Input: a day pipeline's scored.json (rows with ticker, sport, event_id, market, line, price=yes ask, raw_p=model YES prob,
rej reasons) and the matching markets_raw.json (for NO asks). Both YES and NO sides of every rung are considered.
Leg finder + builder: engine/alt_ladder.py with data/engine/alt_ladder_v1.json (OOS-fitted Benter blend, rho, promoted cells).

Output (stdout + --out JSON):
  LIVE tickets  - only legs from PROMOTED sport|family cells; the placer may place these (pregame, injury recheck, caps).
  SHADOW tickets - everything else; logged for forward testing, never placed.
  If there are no LIVE tickets: "PLACE NOTHING" with the reason.
Grade shadow/live files later with --grade FILE (public Kalshi market results, read-only).

Usage: python3 scripts/alt_parlay_build.py --scored DIR/scored.json --markets DIR/markets_raw.json --out research/bankroll_scaling/alt_builds/2026-11-24.json"""
import argparse, json, math, sys, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from engine import alt_ladder as AL
from models.serve_cap import serve_p_or_none

HARD_REJ = {'injury', 'inactive', 'size', 'minutes', 'excluded_game', 'unknown_team', 'push', 'named_avoid', 'team_mismatch',
            'game_mismatch', 'stale_game_line', 'stale_team_total'}


def rows_from(scored, markets):
    mk = {m['ticker']: m for m in markets}
    out = []
    for r in scored:
        if HARD_REJ & set(r.get('rej') or []): continue
        if r.get('raw_p') is None: continue
        m = mk.get(r['ticker'], {})
        fam_market = r['market'] if r.get('kind') == 'GAME' else 'PROP:' + str(r['market'])
        base = dict(sport=r['sport'], game=str(r['event_id']), market=fam_market, line=r.get('line'), player=r.get('player') if r.get('kind') != 'GAME' else None,
                    ticker=r['ticker'], leg=r.get('leg'), tip_pt=r.get('tip_pt'))
        yes = float(m.get('yes_ask_dollars') or r.get('price') or 0)
        no = float(m.get('no_ask_dollars') or 0)
        try: raw = float(r['raw_p']); served = serve_p_or_none(raw)
        except (ValueError, TypeError): continue
        if served is None: continue
        if yes: out.append(dict(base, selection=r['ticker'] + ':yes', side='yes', ask=yes, model_p=served, model_p_raw=raw, model_p_saturated=False))
        if no: out.append(dict(base, selection=r['ticker'] + ':no', side='no', ask=no, model_p=1-served, model_p_raw=1-raw, model_p_saturated=False))
    # one side per ticker family key handled by qualify(); one rung per (game, market, side) is enforced there via selection prefix
    for o in out: o['selection'] = o['market'] + '|' + o['side'] + '|' + (o.get('player') or o['ticker'].rsplit('-', 1)[-1].rstrip('0123456789.'))
    return out


def run(scored, markets, P):
    rows = rows_from(scored, markets)
    legs = AL.qualify(rows, P)
    live_cells = AL.live_cells(P)
    live = [l for l in legs if f"{l['sport']}|{l['family']}" in live_cells]
    shadow = [l for l in legs if f"{l['sport']}|{l['family']}" not in live_cells]
    lt = AL.build(live, P)
    st = AL.build(shadow + live, P, used_games={g for t in lt for g in t['games']})
    return rows, legs, lt, st


def fmt(t):
    return dict(n_legs=len(t['legs']), ask_product=round(t['price'], 4), posted_mult=round(1 / t['price'], 2), est_haircut_ratio=round(t['mult'] * t['price'], 3),
                est_mult_after_fill=round(t['mult'], 2), cal_joint=round(t['joint'], 4), ev=round(t['ev'], 3),
                legs=[dict(ticker=l['ticker'], side=l['side'], leg=l.get('leg'), ask=l['ask'], cal_p=round(l['cal_p'], 4), edge=round(l['edge'], 4),
                           sport=l['sport'], family=l['family'], game=l['game']) for l in t['legs']])


def grade(path):
    d = json.loads(Path(path).read_text()); B = 'https://api.elections.kalshi.com/trade-api/v2/markets/'
    for kind in ('live_tickets', 'shadow_tickets'):
        for t in d.get(kind, []):
            hits = []
            for l in t['legs']:
                m = json.load(urllib.request.urlopen(urllib.request.Request(B + l['ticker'], headers={'Accept': 'application/json'}), timeout=30))['market']
                res = m.get('result'); hits.append(None if res not in ('yes', 'no') else int(res == l['side']))
            t['leg_results'] = hits
            t['result'] = 'pending' if None in hits else ('won' if all(hits) else 'lost')
    Path(path).write_text(json.dumps(d, indent=1)); print(json.dumps([(k, t['result'], t['leg_results']) for k in ('live_tickets', 'shadow_tickets') for t in d.get(k, [])]))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--scored'); ap.add_argument('--markets'); ap.add_argument('--out'); ap.add_argument('--grade')
    a = ap.parse_args()
    if a.grade: grade(a.grade); sys.exit()
    P = AL.load_params()
    if not P: sys.exit('no params: data/engine/alt_ladder_v1.json missing -> PLACE NOTHING')
    scored = json.load(open(a.scored)); markets = json.load(open(a.markets)) if a.markets else []
    rows, legs, lt, st = run(scored, markets, P)
    rep = dict(source=a.scored, promoted_cells=sorted(AL.live_cells(P)), rungs_considered=len(rows), qualifying_legs=len(legs),
               live_tickets=[fmt(t) for t in lt], shadow_tickets=[fmt(t) for t in st],
               decision=('PLACE: ' + str(len(lt)) + ' live ticket(s)') if lt else
               ('PLACE NOTHING: no promoted cell has 4+ qualifying legs (cal_p>=0.75 and > ask+fee+1c) with positive EV' if AL.live_cells(P) else
                'PLACE NOTHING: no sport/family cell has passed the out-of-sample promotion test yet; shadow tickets logged for forward testing'),
               rule='lottery tickets = highest-Model% alt legs only (never long-shot stacks); see research/bankroll_scaling/LEDGER.md')
    if a.out: Path(a.out).parent.mkdir(parents=True, exist_ok=True); Path(a.out).write_text(json.dumps(rep, indent=1))
    print(json.dumps(dict(rep, shadow_tickets=[dict(n=t['n_legs'], mult=t['est_mult_after_fill'], joint=t['cal_joint']) for t in rep['shadow_tickets']]), indent=1))
    for l in sorted(legs, key=lambda l: -l['edge'])[:15]: print(f"  leg {l['sport']}/{l['family']} {l.get('leg')} [{l['side']}] ask {l['ask']:.2f} cal {l['cal_p']:.3f} edge {l['edge']:+.3f}")
