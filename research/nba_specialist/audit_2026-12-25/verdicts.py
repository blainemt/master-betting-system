#!/usr/bin/env python3
"""Assign KEEP / DROP / SWAP verdicts to Dec 25 candidate legs (read-only inputs)."""
import json, os, collections
HERE = os.path.dirname(os.path.abspath(__file__))
A = json.load(open(HERE + '/audit_legs.json'))
LAD = [json.loads(x) for x in open(HERE + '/../forward_logger/logs/2026-12-25/ladder.jsonl')]

GM = {'PHILAL': 'PHI@LAL', 'OKCMIN': 'OKC@MIN', 'DENGSW': 'DEN@GS', 'MIABOS': 'MIA@BOS', 'SANYK': 'SA@NY', 'SANY': 'SA@NY'}
def game_norm(g):
    g = str(g)
    return GM.get(g[7:], g[7:]) if g.startswith('26DEC25') else g

LBL = {'player_points': 'PTS', 'player_rebounds': 'REB', 'player_assists': 'AST', 'player_threes': '3PT',
       'points': 'PTS', 'rebounds': 'REB', 'assists': 'AST', 'threes': '3PT', 'pra': 'PRA'}
def legname(r):
    mk = LBL.get(r['market'], r['market'])
    prot = ' (prot)' if 'PROT' in r['series'] else ''
    return f"{r['player']} {mk} {r['threshold']}+ {r['side'].upper()}{prot}"

def alt_rung(r):
    """Safer same player/market NO rung: ask .85-.95, raw within 10 pts of ask, hist miss <= 10%."""
    best = None
    for x in LAD:
        if x['player'] != r['player'] or x['market'] != r['market'] or x['side'] != 'no' or x['ask'] is None:
            continue
        if x['threshold'] <= (r['threshold'] or 0) or not (0.85 <= x['ask'] <= 0.95):
            continue
        if x['raw_model_p'] is None or abs(x['raw_model_p'] - x['ask']) > 0.10:
            continue
        if x['hist_miss_rate'] is None or x['hist_miss_rate'] > 0.10:
            continue
        if best is None or x['threshold'] < best['threshold']:
            best = x
    if not best:
        return None
    cal = f", cal {best['cal_p']:.2f}" if best['cal_p'] is not None else ''
    return f"{LBL.get(best['market'])} {best['threshold']}+ NO @ {best['ask']:.2f} (raw {best['raw_model_p']:.2f}{cal}, hist miss {best['hist_miss_rate']:.0%})"

out = []
for r in A:
    g = game_norm(r['game'])
    lad = 'now_ask' in r
    ask = r.get('now_ask') if lad else r.get('filled_side_ask_at_placement')
    raw = r.get('now_raw_model_p')
    cal_logger, cal_pool, cal_fill = r.get('now_cal_p'), r.get('pool_cal_1015'), r.get('filled_cal_at_placement')
    reasons, verdict, swap = [], 'KEEP', ''
    gap_raw = (raw - ask) if (raw is not None and ask is not None) else None
    gaps = {'raw': gap_raw,
            'cal_logger': (cal_logger - ask) if (cal_logger is not None and ask is not None) else None,
            'cal_pool': (cal_pool - ask) if (cal_pool is not None and ask is not None) else None,
            'cal_fill': (cal_fill - ask) if (cal_fill is not None and ask is not None and not lad) else None}
    big = [k for k, v in gaps.items() if v is not None and abs(v) > 0.10]
    soft = []
    if 'cal_pool' in big and gaps['cal_logger'] is not None and abs(gaps['cal_logger']) <= 0.05 and 'raw' not in big:
        big.remove('cal_pool'); soft.append('cal_pool')
    big_gap = bool(big)
    out_player = r['player'] == 'Rui Hachimura'
    if g in ('MIA@BOS', 'SA@NY'):
        verdict = 'N/A (tipped)'
        reasons.append('MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible')
    elif out_player:
        verdict = 'DROP'
        reasons.append('Rui Hachimura OUT (12:45 PM PT official report, ESPN 12:34 PM PT, 12:45 PM PT forecast zeroes him); still in the 11:55 AM PT pool'
                       + (f"; already on filled {r['filled_tickets']} (DNP props settle scalar on Kalshi)" if r['filled_tickets'] else ''))
    else:
        if big_gap:
            verdict = 'DROP'
            parts = []
            for k in big:
                parts.append(f"{k} {gaps[k]*100:+.0f}")
            reasons.append('>10-pt model-vs-market gap (' + ', '.join(parts) + ' pts)')
            if r['team'] == 'LAL':
                reasons.append('Luka Doncic OUT; LAL teammate projections identical to the 3:00 AM PT file when Luka was DTD (vacated usage not redistributed), market prices higher LAL usage')
            elif r['player'] == 'Trey Lyles':
                reasons.append('MIN without Edwards and Kuminga (both OUT); Lyles projections unchanged since 3:00 AM PT, market prices a bigger bench role')
            elif r['player'] == 'Julian Strawther':
                reasons.append('DEN without Rui Hachimura (OUT); Strawther quote wide')
            if r['side'] == 'no' and r['market'] in ('player_points', 'player_rebounds', 'player_assists', 'player_threes'):
                s = alt_rung(r)
                if s:
                    verdict = 'SWAP'; swap = s
        if soft:
            reasons.append(f"pool family-shrink cal {cal_pool:.2f} is {gaps['cal_pool']*100:+.0f} pts vs ask, but logger alt-ladder cal {cal_logger:.2f} agrees with the market ({gaps['cal_logger']*100:+.0f}); calibration-method difference, not a leg problem")
        if r.get('now_flag_drop_lowalt_yes_miss15'):
            verdict = 'DROP'; reasons.append(f"low-alt-YES drop flag (hist miss {r.get('now_hist_miss_rate'):.0%}, n={r.get('now_hist_n')})")
        wide = lad and r.get('now_bid') is not None and ask is not None and ask - r['now_bid'] >= 0.10
        if wide:
            verdict = 'DROP'; reasons.append(f"wide/illiquid quote (bid {r['now_bid']:.2f} / ask {ask:.2f})")
        cur_cal = cal_logger if cal_logger is not None else (cal_pool if cal_pool is not None else cal_fill)
        if cur_cal is not None and cur_cal < 0.80 and verdict == 'KEEP':
            verdict = 'DROP'; reasons.append(f'current calibrated p {cur_cal:.3f} is under the 80% leg floor')
        # context notes (do not change verdict by themselves)
        if r['team'] == 'LAL' and not big_gap:
            reasons.append('Luka OUT context: LAL usage up; OK only because this rung is far enough / market agrees')
        if r['team'] == 'DEN' and r['side'] == 'no' and not big_gap and r['player'] != 'Julian Strawther':
            reasons.append('DEN without Rui (OUT): mild upward minutes risk for DEN teammates')
        if r['team'] == 'DEN' and r['player'] == 'Julian Strawther' and not big_gap:
            reasons.append('DEN without Rui: Strawther bench role likely up')
        if r['team'] == 'MIN' and r['player'] != 'Trey Lyles':
            reasons.append('MIN without Edwards + Kuminga')
        if r['team'] == 'GS':
            reasons.append('Curry Q (official) / Draymond probable; GS teammate usage rises if Curry sits')
        if r['team'] == 'PHI':
            reasons.append('LeBron probable (official) though forecast has DTD; Embiid OUT')
        if r.get('now_flag_trap_miss_gt15'):
            reasons.append(f"trap flag hist miss {r.get('now_hist_miss_rate'):.0%} (n={r.get('now_hist_n')})")
        if r.get('now_model_below_ask'):
            reasons.append('model_below_ask')
    rec = dict(r)
    rec.update({'game_n': g, 'leg': legname(r), 'ask_used': ask, 'gaps': gaps, 'big_gap': big_gap, 'soft_gap': bool(soft), 'big_gap_sources': big,
                'verdict': verdict, 'swap_to': swap, 'reasons': '; '.join(reasons), 'on_ladder': lad})
    out.append(rec)
json.dump(out, open(HERE + '/audit_legs_verdicts.json', 'w'), indent=1)
print(collections.Counter(r['verdict'] for r in out))
print(collections.Counter((r['verdict'], r['game_n']) for r in out))
print('big gaps', sum(r['big_gap'] for r in out))
for r in out:
    if r['big_gap'] or r['verdict'].startswith(('DROP', 'SWAP')):
        print(r['verdict'], r['game_n'], r['leg'], 'ask', r['ask_used'], '| swap:', r['swap_to'], '|', r['reasons'][:200], '| F:', r['filled_tickets'])
