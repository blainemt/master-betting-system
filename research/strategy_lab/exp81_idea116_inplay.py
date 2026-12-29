#!/usr/bin/env python3
"""Exp 81 = IDEA-116: in-play vs pregame game-line legs (from Exp 77). DESCRIPTIVE, no prereg. PAPER / READ-ONLY, no network.
Declared before computing:
 - Legs: exp77_idea111_legs.json (priced, binary, with ESPN kickoff S). In-play = fill time >= S (lead_h < 0). Pregame = fill before S.
   CLV is not used in-play (the last pregame candle precedes the fill). Metric: r = (y - a_fill - 0.07a(1-a))*100 at the fill-time ask.
 - Primary sample = 5-50x GAME-LINE, barred nights 2026-11-28/29 shown separately (the Exp 77 39 in-play legs). Also pooled bands and <5x.
   PLAYER-PROP is a control only, not in the win rule.
 - Game-clustered bootstrap B 2000 seed 116 on r for each group, and on the difference (in-play mean r - pregame mean r) by independently
   resampling the games of each group (seed 1160). Win = difference CI upper < 0 (in-play r below pregame). CI width is reported; 39 legs
   is expected to be low-power.
 - Tickets with a started leg: Exp 77 scored tickets (the only tickets for which S is known: settled <5x and 5-50x). A ticket is 'started-leg'
   if any scored leg (any type) has lead_h < 0. 50-300x / 300x+ / unlabeled historical tickets are out of this count (no kickoff join here).
 - Deliberate live tickets are identified from fields, not from S, and kept separate:
     * jsonl in_game is True, OR
     * typed_tickets.ticket_name contains 'live' (case-insensitive), OR
     * jsonl note matches in-game language (placed in-game, Live experiment, Live snipe, LIVE (in-game), 'LIVE soft'), OR
     * jsonl source is soft_alt_stack_live.
   'live Kalshi API' backfill notes and 'Model >= live ask' are NOT live tickets.
 - Signal (hit - ask, pp) reported separately from r. IDEA-56 window on every cell.
"""
import os, json, re, collections
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
BAR = ('2026-11-28', '2026-11-29')
L = json.load(open(os.path.join(H, 'exp77_idea111_legs.json')))
rows = [json.loads(l) for l in open(os.path.join(R, 'data/real_kalshi_combos.jsonl')) if l.strip()]
rows = [r for r in rows if r.get('row_type') != 'leg_grades']  # Bugs Dec 9: leg_grades rows (no 'event') are not orders
O = [c for c in rows if 'event' not in c]
tt = {x['ticker']: x for x in json.load(open(os.path.join(R, 'research/risk/typed_tickets.json')))}
LIVE_NOTE = re.compile(r'in-game|placed in-game|live experiment|live snipe|live \(in-game\)|LIVE soft|LIVE \(in-game\)', re.I)
def deliberate(ticker):
    reasons = []
    xs = [c for c in O if (c.get('ticker') or c.get('market_ticker') or c.get('market')) == ticker]
    if any(c.get('in_game') is True for c in xs): reasons.append('in_game=True')
    if any(c.get('source') == 'soft_alt_stack_live' for c in xs): reasons.append('source=soft_alt_stack_live')
    if any(LIVE_NOTE.search(c.get('note') or '') for c in xs): reasons.append('note:in-game/live-experiment')
    name = (tt.get(ticker) or {}).get('ticket_name') or ''
    if 'live' in name.lower(): reasons.append('ticket_name contains live')
    return reasons
# whole-book labeled live (field-based, not S-based)
book = {}
for c in O:
    t = c.get('ticker') or c.get('market_ticker') or c.get('market')
    if t and deliberate(t): book[t] = dict(ticker=t, reasons=deliberate(t), placed_at=c.get('placed_at'),
                                           source=c.get('source'), ticket_name=(tt.get(t) or {}).get('ticket_name'),
                                           type=(tt.get(t) or {}).get('type'), night=(c.get('placed_at') or '')[:10])
def cell(x, seed=116):
    if not x: return dict(n=0)
    g = collections.defaultdict(list)
    for r in x: g[r['game']].append(r['r'])
    G = list(g.values()); rng = np.random.default_rng(seed)
    if not G: return dict(n=0)
    s = np.array([sum(v) for v in G]); n = np.array([len(v) for v in G]); k = rng.integers(0, len(G), (2000, len(G)))
    v = s[k].sum(1) / n[k].sum(1); lo, hi = np.percentile(v, [2.5, 97.5]); days = sorted({r['night'] for r in x})
    return dict(n=len(x), n_games=len(G), n_tickets=len({r['ticket'] for r in x}), n_days=len(days), date_min=days[0], date_max=days[-1],
                TOO_SHORT_IDEA56=len(days) < 14, hit=round(float(np.mean([r['y'] for r in x])), 4),
                mean_ask=round(float(np.mean([r['a'] for r in x])), 4),
                signal_hit_minus_ask_pp=round(float(np.mean([r['y'] - r['a'] for r in x]) * 100), 2),
                r_after_fee=round(float(np.mean([r['r'] for r in x])), 2),
                r_ci=[round(float(lo), 2), round(float(hi), 2)], r_ci_width=round(float(hi - lo), 2),
                median_lead_h=round(float(np.median([r['lead_h'] for r in x])), 2))
def gap(ip, pg, seed=1160):
    if not ip or not pg: return dict(diff=None)
    gi = collections.defaultdict(list); gp = collections.defaultdict(list)
    for r in ip: gi[r['game']].append(r['r'])
    for r in pg: gp[r['game']].append(r['r'])
    Ii, Pp = list(gi.values()), list(gp.values()); rng = np.random.default_rng(seed); d = []
    for _ in range(2000):
        si = [Pp_ for i in rng.integers(0, len(Ii), len(Ii)) for Pp_ in Ii[i]]  # noqa
        sp = [x for i in rng.integers(0, len(Pp), len(Pp)) for x in Pp[i]]
        d.append(np.mean(si) - np.mean(sp))
    lo, hi = np.percentile(d, [2.5, 97.5]); diff = float(np.mean([r['r'] for r in ip]) - np.mean([r['r'] for r in pg]))
    return dict(diff=round(diff, 2), ci=[round(float(lo), 2), round(float(hi), 2)], ci_width=round(float(hi - lo), 2),
                WIN_inplay_r_below_pregame=bool(hi < 0))
def block(x):
    ip = [r for r in x if r['leadb'] == 'in-play']; pg = [r for r in x if r['leadb'] != 'in-play']
    return dict(in_play=cell(ip), pregame=cell(pg), gap_inplay_minus_pregame=gap(ip, pg), n_inplay_tickets=len({r['ticket'] for r in ip}))
NB = [r for r in L if not r['barred']]
OUT = dict(game_line_5_50x=block([r for r in NB if r['type'] == 'GAME-LINE' and r['band'] == '5-50x']),
           game_line_pooled=block([r for r in NB if r['type'] == 'GAME-LINE']),
           game_line_under5x=block([r for r in NB if r['type'] == 'GAME-LINE' and r['band'] == '<5x']),
           prop_control_5_50x=block([r for r in NB if r['type'] == 'PLAYER-PROP' and r['band'] == '5-50x']),
           barred_shown_only=block([r for r in L if r['barred'] and r['type'] == 'GAME-LINE']))
# ticket census (Exp 77 scored tickets)
by_t = collections.defaultdict(list)
for r in L: by_t[r['ticket']].append(r)
census = []
for t, legs in by_t.items():
    started = [r for r in legs if r['leadb'] == 'in-play']; reasons = deliberate(t)
    nights = sorted({r['night'] for r in legs})
    census.append(dict(ticker=t, n_scored_legs=len(legs), n_started_legs=len(started), n_started_gameline=sum(r['type']=='GAME-LINE' for r in started),
                       n_started_prop=sum(r['type']=='PLAYER-PROP' for r in started), barred=all(r['barred'] for r in legs) or (any(r['barred'] for r in started) and all(r['barred'] for r in started)),
                       any_barred=any(r['barred'] for r in legs), band=legs[0]['band'], night=nights[0],
                       type=(tt.get(t) or {}).get('type'), ticket_name=(tt.get(t) or {}).get('ticket_name'),
                       deliberate_live=bool(reasons), reasons=reasons))
st = [c for c in census if c['n_started_legs'] > 0]
st_nb = [c for c in st if not c['any_barred']]
OUT['ticket_census_exp77'] = dict(
    tickets_scored=len(census), tickets_with_a_started_leg=len(st), tickets_with_started_leg_excl_barred=len(st_nb),
    of_which_deliberate_live=sum(c['deliberate_live'] for c in st_nb),
    of_which_not_labeled_live=sum(not c['deliberate_live'] for c in st_nb),
    started_leg_tickets_barred_shown_only=sum(c['any_barred'] for c in st),
    deliberate_live_in_exp77_sample=[c for c in census if c['deliberate_live']],
    incidental_started_leg_tickets_excl_barred=[c for c in st_nb if not c['deliberate_live']])
OUT['whole_book_field_labeled_live'] = dict(n=len(book), tickers=list(book.values()),
    note='Identified from fields only. Kickoff/S is known only for Exp 77 tickets (<5x and 5-50x settled); other live-labeled tickets are listed here but not scored for r.')
json.dump(OUT, open(os.path.join(H, 'exp81_idea116_results.json'), 'w'), indent=1, default=str)
def show(lab, b):
    print('==', lab)
    for k in ('in_play','pregame','gap_inplay_minus_pregame'): print(' ', k, b[k])
for k in ('game_line_5_50x','game_line_pooled','game_line_under5x','prop_control_5_50x','barred_shown_only'): show(k, OUT[k])
c=OUT['ticket_census_exp77']
print('census', {k: (len(v) if isinstance(v,list) and k!='incidental_started_leg_tickets_excl_barred' else v if not isinstance(v,list) else [(x['ticker'][-12:],x['n_started_legs'],x['n_started_gameline'],x['band'],x['night']) for x in v]) for k,v in c.items()})
print('labeled live whole book', OUT['whole_book_field_labeled_live']['n'], [(v['ticker'][-12:], v['reasons'], v['ticket_name'], v['placed_at']) for v in OUT['whole_book_field_labeled_live']['tickers']])
