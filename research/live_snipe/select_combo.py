"""Live combo selector (read-only): v2 probabilities + engine.parlay_rules enforcement. Never places orders.

python3 research/live_snipe/select_combo.py [--target 1000] [--stake 10] [--est v1|v2]
       [--replay data/live_snipe/scans_2026-10-21.jsonl --at 2026-10-21T20:22]
Live mode reads /tmp/scan3.json (props) and /tmp/glscan.json (game lines) written by the scan loop.
Every leg must pass parlay_rules.admit (p >= .89, ask <= .90, live mid >= .85, starters/lineup, fouls,
blowout, total anchor, 1 leg/player, 2 legs/game). The selector never relaxes rules to reach a payout;
it reports infeasible instead.
"""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, ROOT)
from engine import parlay_rules
from research.model_v2 import live_v2

def arg(k, d=None):
    return sys.argv[sys.argv.index(k)+1] if k in sys.argv else d

HOME = lambda r: r['ticker'].split('-')[1][-3:]  # Kalshi event code ends with HOME abbr

def to_leg(x, est_version='v2'):
    gl = x.get('kind') == 'game_line'
    mid = (x['ask']+x['bid'])/2 if x.get('bid') else None
    if est_version == 'v2':
        if gl:
            r = dict(x); r.setdefault('pre_total', x.get('pre_total') or 228); r.setdefault('pre_spread_home', x.get('pre_spread_home') or 0)
            p = live_v2.game_line_v2(r, HOME(x), mid)
        else: p = x['p_model'] if x.get('live_estimated') else live_v2.prop_v2(x['est'], mid)
    else: p = x['est']
    kind = 'prop' if not gl else {'KXNBATOTAL': 'total', 'KXNBASPREAD': 'spread', 'KXNBAGAME': 'ml'}[x['stat']]
    market_only = gl and x['stat'] == 'KXNBATOTAL' and est_version == 'v2' and live_v2.params().get('game_line', {}).get('total', {}).get('w', 1.0) == 0
    return dict(live=True, live_p=p, p=p, prob_source='market' if market_only else 'model', ask=x['ask'], mid=mid, kind=kind, player=x.get('player') or (x.get('who') if not gl else None), game=x['game'],
                starter=x.get('starter') if not gl else None, in_lineup=bool(x.get('starter')) if not gl else None,
                blowout_high=x.get('blowout_high') or x.get('garbage_time'),
                minutes_played=x.get('minutes_played'), risk_flags=x.get('risk_flags', []),
                fouls=x.get('fouls'), margin=x.get('margin'), period=x.get('period'), total_anchor=(kind == 'total' and est_version == 'v2'),
                ticker=x['ticker'], who=x.get('who'), est_v1=x['est'], league='nba')

def candidates_live():
    P = json.load(open('/tmp/scan3.json'))['cands'] if os.path.exists('/tmp/scan3.json') else []
    G = json.load(open('/tmp/glscan.json'))['cands'] if os.path.exists('/tmp/glscan.json') else []
    return P+G

def candidates_replay(path, at):
    rows = [json.loads(l) for l in open(path) if l.strip()]
    ts = sorted({r['scan_pt'] for r in rows if r['scan_pt'] <= at+':59'})
    if not ts: return []
    # newest scan per ticker within 3 minutes of the requested time (props and lines log separately)
    last = {}
    for r in rows:
        if ts[-1][:13] <= r['scan_pt'] <= at+':59': last[r['ticker']] = r
    return list(last.values())

def main():
    est = arg('--est', 'v2'); target = float(arg('--target')) if arg('--target') else None; stake = float(arg('--stake', 10))
    C = candidates_replay(arg('--replay'), arg('--at')) if arg('--replay') else candidates_live()
    legs = [to_leg(x, est) for x in C if x.get('ask') and 0 < x['ask'] < 0.995]
    cap = 1 if '--one-leg-per-game' in sys.argv else int(arg('--max-per-game', 2))
    res = parlay_rules.select(legs, target_payout=target, stake=stake, max_per_game=cap)
    adm = sum(parlay_rules.admit(l)[0] for l in legs)
    print(f'candidates {len(legs)} admitted {adm} chosen {res["n_legs"]}')
    for l in res['legs']: print(f"  {l['game']} {l.get('who')} p={l['p']:.3f} (v1 {l['est_v1']:.3f}) mid={l['mid']} ask={l['ask']}")
    if res['n_legs']:
        print(f"joint_p={res['joint_p']:.3f} price={res['joint_price']:.4f} payout={res['payout_multiple']:.2f}x (${stake*res['payout_multiple']:.2f} on ${stake:.0f}) EV/$={res['ev_per_dollar']:+.3f}")
    print(res['message'], '| legs needed for target:', res['legs_needed_for_target'])
    return res

if __name__ == '__main__':
    main()
