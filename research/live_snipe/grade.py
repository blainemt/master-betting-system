"""Grade live-snipe scan logs against final ESPN box scores.

Usage: python3 research/live_snipe/grade.py [data/live_snipe/scans_2026-10-21.jsonl]
Reports hit rate and calibration (by bins) of our live estimate vs Kalshi's ask/mid.
Also grades logged combos (data/live_snipe/combos_*.jsonl) leg by leg.
"""
import json, sys, glob, os, math, urllib.request
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EVENTS = {'PHX@POR': '401909841', 'GSW@LAL': '401909092', 'SAC@LAC': '401909842', 'DAL@HOU': '401909840'}
STAT_KEY = {'pts': 'points', 'reb': 'rebounds', 'ast': 'assists', 'tpm': 'threePointFieldGoalsMade-threePointFieldGoalsAttempted'}

def final_box(eid):
    j = json.load(urllib.request.urlopen(f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={eid}', timeout=20))
    st = j['header']['competitions'][0]['status']['type']
    out = {'_score': {({'GS': 'GSW', 'SA': 'SAS', 'NY': 'NYK', 'NO': 'NOP', 'UTAH': 'UTA', 'WSH': 'WAS'}.get(c['team']['abbreviation'], c['team']['abbreviation'])): int(c.get('score') or 0)
                      for c in j['header']['competitions'][0]['competitors']}}
    for t in j.get('boxscore', {}).get('players', []):
        s = t['statistics'][0]; keys = s['keys']
        for a in s['athletes']:
            d = dict(zip(keys, a.get('stats') or []))
            v = {}
            for k, ek in STAT_KEY.items():
                x = d.get(ek, '0') or '0'
                v[k] = int(str(x).split('-')[0]) if str(x).split('-')[0].isdigit() else 0
            out[a['athlete']['id']] = v; out[a['athlete']['displayName']] = v
    return st.get('completed', False), out

def bins(rows, key, edges=(0, .5, .7, .8, .85, .9, .95, .98, 1.001)):
    print(f'  {key:>6} bin      n   mean_p  hit_rate')
    for lo, hi in zip(edges, edges[1:]):
        b = [r for r in rows if lo <= r[key] < hi]
        if b:
            print(f'  [{lo:.2f},{hi:.2f})  {len(b):5d}  {sum(r[key] for r in b)/len(b):.3f}   {sum(r["hit"] for r in b)/len(b):.3f}')

def leg_game(lg):
    """Game key like 'PHX@POR' from the leg, or from its Kalshi ticker (KXNBAPTS-26OCT21PHXPOR-...)."""
    if lg.get('game'): return lg['game']
    parts = str(lg.get('ticker', '')).split('-')
    code = parts[1][7:] if len(parts) > 1 and len(parts[1]) >= 13 else ''
    return f'{code[:3]}@{code[3:]}' if len(code) == 6 else None

def brier(rows, key): return sum((r[key]-r['hit'])**2 for r in rows)/len(rows)
def logloss(rows, key):
    e = 1e-4; return -sum(math.log(min(max(r[key] if r['hit'] else 1-r[key], e), 1)) for r in rows)/len(rows)

def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'data/live_snipe/scans_2026-10-21.jsonl')
    rows = list({(r['scan_ts'], r['ticker']): r for r in (json.loads(l) for l in open(path) if l.strip())}.values())
    boxes = {}
    for g in {r['game'] for r in rows}:
        if g in EVENTS:
            done, b = final_box(EVENTS[g])
            if done: boxes[g] = b
            else: print(f'{g}: not final yet, skipped')
    graded = []
    for r in rows:
        b = boxes.get(r['game'])
        if not b: continue
        if r.get('kind') == 'game_line':
            sc = b['_score']; side = r['ticker'].split('-')[-1]; tm = ''.join(ch for ch in side if ch.isalpha())
            if r['stat'] == 'KXNBATOTAL': r['final'] = sum(sc.values()); r['hit'] = int(r['final'] > r['strike'])
            else:
                if tm not in sc: continue
                opp = [v for k, v in sc.items() if k != tm][0]; r['final'] = sc[tm] - opp
                r['hit'] = int(r['final'] > (r['strike'] or 0))
        else:
            v = b.get(r.get('aid')) or b.get(r['player'])
            if v is None: continue
            r['final'] = v[r['stat']]; r['hit'] = int(r['final'] >= r['strike'])
        r['mid'] = (r['ask'] + r['bid'])/2 if r.get('bid') else r['ask']
        graded.append(r)
    if not graded: print('nothing graded yet'); return
    print(f'graded rows {len(graded)} (unique markets {len({r["ticker"] for r in graded})})')
    for name, sub in [('props', [r for r in graded if r.get('kind') != 'game_line']), ('game_lines', [r for r in graded if r.get('kind') == 'game_line']), ('all', graded), ('est>=0.85', [r for r in graded if r['est'] >= .85]), ('chosen', [r for r in graded if r.get('chosen_in_candidate_combo')])]:
        if not sub: continue
        print(f'\n== {name}: n={len(sub)} hit_rate={sum(r["hit"] for r in sub)/len(sub):.3f} mean_est={sum(r["est"] for r in sub)/len(sub):.3f} mean_ask={sum(r["ask"] for r in sub)/len(sub):.3f}')
        print(f'  brier est {brier(sub,"est"):.4f}  ask {brier(sub,"ask"):.4f}  mid {brier(sub,"mid"):.4f} | logloss est {logloss(sub,"est"):.4f} mid {logloss(sub,"mid"):.4f}')
        bins(sub, 'est'); bins(sub, 'ask')
        edge = [r for r in sub if r['est'] - r['ask'] >= .05]
        if edge: print(f'  legs with est-ask>=5c: n={len(edge)} hit={sum(r["hit"] for r in edge)/len(edge):.3f} mean_ask={sum(r["ask"] for r in edge)/len(edge):.3f} mean_est={sum(r["est"] for r in edge)/len(edge):.3f}')
    for cp in glob.glob(os.path.join(os.path.dirname(path), 'combos_*.jsonl')):
        print(f'\n== combos {os.path.basename(cp)}')
        for l in open(cp):
            c = json.loads(l); res = []
            # The log mixes schemas (scan candidates, rfq/quote/accept stages, fills); only
            # entries carrying legs can be graded, and older legs may lack 'game'.
            if not c.get('legs'): continue
            if c.get('stage') not in (None, 'fill', 'filled') and not c.get('placed'): continue
            for lg in c['legs']:
                b = boxes.get(leg_game(lg))
                hit = None
                if b and (lg.get('kind') == 'game_line' or str(lg.get('stat', '')).startswith('KXNBA')):
                    sc = b['_score']; tm = ''.join(ch for ch in lg['ticker'].split('-')[-1] if ch.isalpha())
                    if lg['stat'] == 'KXNBATOTAL': hit = int(sum(sc.values()) > lg['strike'])
                    elif tm in sc:
                        opp = [v for k, v in sc.items() if k != tm]; hit = int(sc[tm] - opp[0] > (lg['strike'] or 0))
                elif b:
                    v = b.get(lg.get('aid')) or b.get(lg.get('player') or lg.get('who'))
                    hit = None if not v else int(v[lg['stat']] >= lg['strike'])
                if hit is not None and lg.get('side') == 'no': hit = 1 - hit
                res.append(hit)
            print(f"  {c.get('tag') or ''} {c.get('stage') or ''} {c.get('quoted_pt') or c.get('ts') or ''} legs={len(c['legs'])} price={c.get('yes_price')} joint_est={c.get('joint_est')} placed={c.get('placed')} legs_hit={res} all_hit={all(x==1 for x in res) if None not in res else 'pending'}")

if __name__ == '__main__':
    main()
