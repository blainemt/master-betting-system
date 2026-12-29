"""Loss Autopsy analysis: causes, signals, OOS filter tests, outputs. Reads legs_all.jsonl (build_legs.py),
the Dabble grade ledger, and the forward tracker (paper). Writes only under research/loss_autopsy/."""
import json, csv, collections, math, random, statistics as stt, datetime as dt, sys, os, re
sys.path.insert(0, '/workspace/master-betting/research/loss_autopsy')
import fetch, build_legs as BL
ROOT = fetch.ROOT; LA = ROOT + 'research/loss_autopsy/'
TRAIN_END = '2026-12-03'   # slate dates <= this are TRAIN (prereg 587865659)
TEST_END = '2026-12-07'    # original TEST = Dec 4-7 (as scored Dec 8). Slates after this are FRESH OOS (Dec 9 daily: the Dec 8 slate)

def load_legs():
    return [json.loads(l) for l in open(LA + 'legs_all.jsonl')]

def isprop(r): return r['market'] in BL.STATK
def y(r): return 1 if r['result'] == 'hit' else 0

def distinct(rows):
    D = {}
    for r in rows:
        if r['result'] == 'void': continue
        k = (r['date'], r['ticker'], r['side'])
        if k not in D: D[k] = dict(r, n_tickets=0, tags=[])
        D[k]['n_tickets'] += 1; D[k]['tags'].append(r['tag'])
    return list(D.values())

# ---------------- signals (leg-level) ----------------
def edge(r): return None if r.get('cal_use') is None or r.get('ask') is None else r['cal_use'] - r['ask']
SIGNALS = {
 'S1_cal_edge': dict(desc='drop leg if cal_use - side_ask < m', grid=[-0.02, -0.01, 0.0, 0.01, 0.02],
     f=lambda r, m: edge(r) is not None and edge(r) < m),
 'S2_nba_yes_prop': dict(desc='drop NBA player-prop YES legs with cal_use - ask < m (m=-9 means all)', grid=[-9, 0.0, 0.02, 0.05],
     f=lambda r, m: r['sport'] == 'nba' and isprop(r) and r['side'] == 'yes' and (m == -9 or (edge(r) is not None and edge(r) < m))),
 'S3_nba_yes_min': dict(desc='drop NBA prop YES where last-5 avg minutes < X', grid=[18, 22, 26, 30],
     f=lambda r, X: r['sport'] == 'nba' and isprop(r) and r['side'] == 'yes' and r.get('l5_min') is not None and r['l5_min'] < X),
 'S4_no_line_at_typical': dict(desc='drop player-prop NO legs where player reached the line in >= r of last 10 games', grid=[0.2, 0.3, 0.4, 0.5],
     f=lambda r, x: isprop(r) and r['side'] == 'no' and r.get('l10_reach') is not None and r.get('n_prior', 0) >= 5 and r['l10_reach'] >= x),
 'S5_l10_rate_gap': dict(desc='drop prop legs whose last-10 side rate < ask - d (>=5 prior games)', grid=[0.0, 0.1, 0.2, 0.3],
     f=lambda r, d: isprop(r) and r.get('l10_side_rate') is not None and r.get('n_prior', 0) >= 5 and r.get('ask') is not None and r['l10_side_rate'] < r['ask'] - d),
 'S6_model_gap': dict(desc='drop if model_p - ask >= g (raw model far above market)', grid=[0.05, 0.08, 0.12],
     f=lambda r, g: r.get('model_p') is not None and r.get('ask') is not None and r['model_p'] - r['ask'] >= g),
 'S7_nhl_pts_no_band': dict(desc='drop NHL points-NO with ask in band [lo,hi)', grid=[(0.6, 0.8), (0.7, 0.8), (0.74, 0.78), (0.8, 0.9)],
     f=lambda r, b: r['market'] == 'KXNHLPTS' and r['side'] == 'no' and r.get('ask') is not None and b[0] <= r['ask'] < b[1]),
 'S8_cbb_total_over': dict(desc='drop CBB total-over legs with cal_use - ask < m (m=-9 means all)', grid=[-9, 0.0, 0.02],
     f=lambda r, m: r['market'] == 'KXNCAAMBTOTAL' and r['side'] == 'yes' and (m == -9 or (edge(r) is not None and edge(r) < m))),
 'S9_stale_price': dict(desc='drop legs placed more than H hours before tip', grid=[12, 24, 48],
     f=lambda r, H: r.get('lead_h') is not None and r['lead_h'] > H),
 'S10_nhl_star_no': dict(desc='drop NHL points-NO where last-5 TOI >= T minutes', grid=[18, 20, 22],
     f=lambda r, T: r['market'] == 'KXNHLPTS' and r['side'] == 'no' and r.get('l5_min') is not None and r['l5_min'] >= T),
 'S11_calib_shrink': dict(desc='drop if model_p - cal_use >= s (calibrator already says model is overconfident)', grid=[0.04, 0.08, 0.12],
     f=lambda r, s: r.get('model_p') is not None and r.get('cal_use') is not None and r['model_p'] - r['cal_use'] >= s),
}

XSIGNALS = {
 'S16_no_model_p': dict(desc='drop any leg with no model probability (market_fallback / live_ingame: ask only)',
     f=lambda r: r.get('model_p') is None and r.get('cal_use') is None and r.get('p_source') in ('market_fallback', 'live_ingame')),
 'S17_live_ingame': dict(desc='drop any leg bought after its game started (live_ingame source or placed after event start)',
     f=lambda r: r.get('p_source') == 'live_ingame' or bool(r.get('placed_in_game'))),
}

def score_removed(rows):
    rem = [r for r in rows if r.get('ask') is not None]
    return sum(r['ask'] - y(r) for r in rem)

def pick_threshold(train, name):
    S = SIGNALS[name]; best = None
    for th in S['grid']:
        rem = [r for r in train if S['f'](r, th)]
        if len(rem) < 8: continue
        sc = score_removed(rem)
        key = (round(sc, 6), -len(rem))
        if best is None or key > best[0]: best = (key, th, len(rem), sc)
    return best

def boot_ci(rem, B=2000, seed=20261208):
    rem = [r for r in rem if r.get('ask') is not None]
    if len(rem) < 5: return None
    g = collections.defaultdict(list)
    for r in rem: g[r.get('event_id') or r['ticker'].split('-')[1]].append(y(r) - r['ask'])
    G = list(g.values()); rng = random.Random(seed); k = len(G); out = []
    for _ in range(B):
        s = []; 
        for _ in range(k): s += G[rng.randrange(k)]
        out.append(sum(s) / len(s))
    out.sort(); return (round(out[int(.025 * B)], 3), round(out[int(.975 * B)], 3), k)

def leg_metrics(rows, fn):
    rem = [r for r in rows if fn(r)]; kept = [r for r in rows if not fn(r)]
    def hr(v): return None if not v else round(sum(y(r) for r in v) / len(v), 3)
    def ma(v):
        v = [r for r in v if r.get('ask') is not None]; return None if not v else round(sum(r['ask'] for r in v) / len(v), 3)
    return dict(n=len(rows), removed=len(rem), missed_removed=sum(1 for r in rem if r['result'] == 'miss'),
                missed_total=sum(1 for r in rows if r['result'] == 'miss'), hit_removed=sum(1 for r in rem if r['result'] == 'hit'),
                hit_total=sum(1 for r in rows if r['result'] == 'hit'), removed_hit=hr(rem), removed_ask=ma(rem), kept_hit=hr(kept), kept_ask=ma(kept),
                base_hit=hr(rows), base_ask=ma(rows), removed_excess=None if not rem else round(-score_removed(rem) / max(1, len([r for r in rem if r.get('ask') is not None])), 3),
                ci=boot_ci(rem))

def ticket_metrics(legs_all, fn, dates):
    by = collections.defaultdict(list)
    for r in legs_all:
        if r['slate_date'] in dates: by[(r['tag'], r['combo'])].append(r)
    saved = 0; won_touched = 0; emptied = 0; n = 0; lost = 0
    for k, v in by.items():
        n += 1
        keep = [r for r in v if not fn(r)]
        if v[0]['ticket_won']:
            if len(keep) < len(v): won_touched += 1
            continue
        lost += 1
        if not keep: emptied += 1; continue
        if all(r['result'] != 'miss' for r in keep): saved += 1
    return dict(tickets=n, losing=lost, saved=saved, emptied=emptied, winning_touched=won_touched)

# ---------- ticket-structure rules ----------
def s12_fn_factory(legs_all):
    drop = set()
    by = collections.defaultdict(list)
    for r in legs_all: by[(r['tag'], r['combo'])].append(r)
    for k, v in by.items():
        seen = set()
        for i, r in enumerate(v):
            if r['market'] == 'KXNHLPTS' and r['side'] == 'no':
                tm = r.get('player_team') or r['ticker'].split('-')[2][:3]
                if tm in seen: drop.add((k, i))
                seen.add(tm)
    idx = {}
    for k, v in by.items():
        for i, r in enumerate(v): idx[id(r)] = (k, i)
    return lambda r: idx.get(id(r)) in drop

def s13_reuse(legs_all, k, dates):
    by = collections.defaultdict(list)
    for r in legs_all:
        if r['slate_date'] in dates: by[(r['tag'], r['combo'])].append(r)
    tk = sorted(by.items(), key=lambda kv: (kv[1][0]['placed'] or '', kv[0][0]))
    cnt = collections.Counter(); kept = []; dropped = []
    for key, v in tk:
        legs = [(r['slate_date'], r['ticker'], r['side']) for r in v]
        if any(cnt[l] >= k for l in legs): dropped.append(v); continue
        for l in legs: cnt[l] += 1
        kept.append(v)
    def lost(v): return not v[0]['ticket_won']
    return dict(k=k, tickets=len(tk), kept=len(kept), dropped=len(dropped), dropped_losers=sum(1 for v in dropped if lost(v)),
                dropped_winners=sum(1 for v in dropped if not lost(v)), stake_saved_usd=round(sum(abs(v[0].get('ticket_pnl') or 1.0) for v in dropped if lost(v)), 2))

# ---------------- causes ----------------
def corr_key(r):
    # legs that fail together on one game script: same game + same team + same side for props; same game for CBB/NFL lines
    if isprop(r):
        return (r['date'], r.get('event_id'), r.get('player_team'), r['side'], r['sport'])
    return (r['date'], r.get('event_id'), 'game')

def classify(r, corr_keys):
    tags = []
    sp = r['sport']; mk = r['market']
    ratio = None
    if r.get('minutes') is not None and r.get('l5_min'):
        ratio = r['minutes'] / r['l5_min']
    gm = r.get('game_margin_abs')
    blow_thr = 15 if sp == 'nba' else (3 if sp == 'nhl' else 20)
    if r.get('lead_h') is not None and r['lead_h'] > 24: tags.append('stale_price')
    if r.get('p_source') == 'live_ingame' or r.get('placed_in_game'):
        tags.append('live_ingame_entry(placed %s after start%s)' % ('%.1fh' % -r['lead_h'] if r.get('lead_h') is not None else '?',
                    ('; ' + str(r['live_state_reason'])[:60]) if r.get('live_state_reason') else ''))
    if r.get('p_source') in ('market_fallback', 'live_ingame') and r.get('model_p') is None:
        tags.append('no_model_p(%s: ask only, no model probability)' % r['p_source'])
    if isprop(r):
        if r.get('dnp') or r.get('minutes') in (None, 0):
            tags.append('injury_or_role(DNP/no minutes)')
        elif ratio is not None and ratio < 0.6 and (gm is None or gm < blow_thr):
            tags.append('injury_or_role(minutes %.0f vs L5 %.0f)' % (r['minutes'], r['l5_min']))
        elif ratio is not None and ratio < 0.8 and gm is not None and gm >= blow_thr:
            tags.append('blowout(minutes %.0f vs L5 %.0f, final margin %d)' % (r['minutes'], r['l5_min'], gm))
        elif ratio is not None and ratio < 0.8:
            tags.append('low_minutes(minutes %.0f vs L5 %.0f)' % (r['minutes'], r['l5_min']))
        if r['side'] == 'no' and r.get('l10_reach') is not None and r['l10_reach'] >= 0.4:
            tags.append('line_at_typical_output(reached in %d%% of L10)' % round(100 * r['l10_reach']))
        if r['side'] == 'yes' and r.get('l10_side_rate') is not None and r.get('ask') and r['l10_side_rate'] < r['ask'] - 0.1:
            tags.append('recent_form_below_price(L10 %d%% vs ask %d%%)' % (round(100 * r['l10_side_rate']), round(100 * r['ask'])))
    else:
        if mk in ('KXNCAAMBSPREAD', 'KXNFLSPREAD', 'KXNBASPREAD', 'KXNHLSPREAD') and r['side'] == 'no': tags.append('blowout(favorite covered: team margin %+d vs %.1f)' % (r.get('team_margin') or 0, r.get('thr') or 0))
        elif gm is not None and gm >= 20 and mk == 'KXNCAAMBTOTAL': tags.append('blowout_game(margin %d)' % gm)
    if corr_key(r) in corr_keys: tags.append('correlated_pair(%d same-team/same-script legs missed in this game)' % corr_keys[corr_key(r)])
    if sp == 'nba' and isprop(r) and r['side'] == 'yes': tags.append('yes_side_nba_prop')
    e = edge(r)
    if e is not None and e <= 0: tags.append('no_calibrated_edge(cal %.3f <= ask %.2f)' % (r['cal_use'], r['ask']))
    if r.get('model_p') is not None and r.get('ask') is not None and r['model_p'] - r['ask'] >= 0.08: tags.append('model_gap>=8pts(model %.2f vs ask %.2f)' % (r['model_p'], r['ask']))
    # primary cause by fixed priority
    order = [('live_ingame_entry', 'other: live in-game entry'), ('stale_price', 'stale price'), ('injury_or_role', 'injury or role change'), ('blowout(', 'blowout'), ('low_minutes', 'low minutes or TOI'),
             ('no_model_p', 'other: no model p (market_fallback)'),
             ('correlated_pair', 'correlated pair'), ('yes_side_nba_prop', 'YES-side NBA prop'), ('line_at_typical_output', 'model overconfidence in band'),
             ('no_calibrated_edge', 'model overconfidence in band'), ('model_gap', 'model overconfidence in band'), ('recent_form_below_price', 'model overconfidence in band'),
             ('blowout_game', 'blowout')]
    primary = 'other'
    for key, lab in order:
        if any(t.startswith(key) for t in tags): primary = lab; break
    if primary == 'other' and mk in ('KXNCAAMBGAME', 'KXNBAGAME', 'KXNFLGAME', 'KXNCAAMBML'): primary = 'other (upset)'
    if primary == 'other' and mk == 'KXNCAAMBTOTAL': primary = 'model overconfidence in band'
    return primary, tags

def describe_leg(r):
    mk = r['market']
    if isprop(r):
        stat = {'pts': 'pts', 'reb': 'reb', 'ast': 'ast', 'threes': '3PM', 'stl': 'stl', 'blk': 'blk', 'goals': 'goals'}.get(r['stat'], r['stat']) if r.get('stat') else mk
        if mk == 'KXNHLAST': stat = 'NHL ast'
        return f"{r.get('player')} {stat} {int(r['thr']) if r.get('thr') is not None else '?'}+ {r['side'].upper()}"
    return f"{r.get('player') or r['ticker']} [{r['side'].upper()}]"

def margin_text(r):
    if r.get('margin') is None: return 'n/a'
    m = r['margin']
    if isprop(r):
        need = ('needed %d+' % r['thr']) if r['side'] == 'yes' else ('needed <= %d' % (r['thr'] - 1))
        return f"actual {r['actual']:g} ({need}; missed by {abs(m):g})"
    if 'TOTAL' in r['market']:
        return f"total {r['actual']:g} vs {r['thr']:g} (missed by {abs(m):g})"
    return f"team margin {r['actual']:+g} vs {r['thr']:g} (missed by {abs(m):g})"

# ---------------- Dabble ----------------
DMK = {'points': 'pts', 'rebounds': 'reb', 'assists': 'ast', 'threes': 'threes', 'shots_on_goal': 'sog', 'points_rebounds_assists': 'pra',
       'steals': 'stl', 'blocks': 'blk', 'goals': 'goals'}
DABBLE_SLIPS = ['2026-12-04_dabble16_1058', '2026-12-07_dabbleA_1547', '2026-12-07_dabbleB_1547']
# ---- Dec 8+ Dabble slips: graded the way research/live_tracker/compute.py grades them (ESPN public box score, stat >= line+0.5),
# legs from research/dabble_tracking/slips/<slip>.json, real entries from live_tracker/dabble_entries.json + results_ledger.csv.
# Read-only; nothing outside research/loss_autopsy is written. (Logic mirrored from compute.py prop_state/stat_value, not imported,
# because compute.py imports a Kalshi client at module load.)
DABBLE_LIVE_ENTRIES = ROOT + 'research/live_tracker/dabble_entries.json'
DABBLE_RESULTS = ROOT + 'research/dabble_tracking/results_ledger.csv'
_ESPN_PATH = {'nba': 'basketball/nba', 'nhl': 'hockey/nhl'}
_TR_ALIAS = {'SJS': 'SJ', 'TBL': 'TB', 'LAK': 'LA', 'NJD': 'NJ', 'WSH': 'WAS', 'UTAH': 'UTA', 'NYK': 'NY', 'GSW': 'GS', 'SAS': 'SA', 'NOP': 'NO', 'PHX': 'PHO'}
_NBA_ST = {'points': ['PTS'], 'rebounds': ['REB'], 'assists': ['AST'], 'threes': ['3PT'], 'steals': ['STL'], 'blocks': ['BLK'],
           'points_rebounds_assists': ['PTS', 'REB', 'AST'], 'points_rebounds': ['PTS', 'REB'], 'points_assists': ['PTS', 'AST'],
           'rebounds_assists': ['REB', 'AST'], 'blocks_steals': ['BLK', 'STL']}
_NHL_ST = {'points': ['G', 'A'], 'goals': ['G'], 'assists': ['A'], 'shots_on_goal': ['S'], 'blocks': ['BS']}
def _tnorm(s):
    import unicodedata
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9 ]', '', s.replace('-', ' ')).strip()
def _tnum(v):
    try: return float(str(v).split('-')[0])
    except Exception: return None
def _board(sport, ymd):
    extra = ''
    d = fetch.get(f"https://site.api.espn.com/apis/site/v2/sports/{_ESPN_PATH[sport]}/scoreboard?dates={ymd}{extra}") or {}
    out = {}
    for e in d.get('events', []):
        c = e['competitions'][0]; tm = {t['homeAway']: t for t in c['competitors']}
        out[e['id']] = dict(id=e['id'], state=e['status']['type']['state'], home=_TR_ALIAS.get(tm['home']['team'].get('abbreviation', ''), tm['home']['team'].get('abbreviation', '')),
                            away=_TR_ALIAS.get(tm['away']['team'].get('abbreviation', ''), tm['away']['team'].get('abbreviation', '')),
                            hs=_tnum(tm['home'].get('score')), as_=_tnum(tm['away'].get('score')))
    return out
def _box(sport, eid):
    d = fetch.get(f"https://site.api.espn.com/apis/site/v2/sports/{_ESPN_PATH[sport]}/summary?event={eid}") or {}
    out = {}
    for t in ((d.get('boxscore') or {}).get('players') or []):
        for g in t.get('statistics', []):
            for a in g.get('athletes', []):
                row = dict(zip(g.get('labels', []), a.get('stats', [])))
                if row: out.setdefault(_tnorm(a['athlete']['displayName']), {}).update(row)
    return out
def dabble_live_ledger():
    """Pseudo ledger rows (same columns analyze uses) for every leg of every Dec 8+ slip with a real entry."""
    # the live registry is per-day (it gets replaced each slate), so keep a dated copy under research/loss_autopsy/dabble_entries/
    regs = {}
    os.makedirs(LA + 'dabble_entries', exist_ok=True)
    for fn in sorted(os.listdir(LA + 'dabble_entries')):
        if fn.endswith('.json'):
            x = json.load(open(LA + 'dabble_entries/' + fn)); regs[x.get('date')] = x
    if os.path.exists(DABBLE_LIVE_ENTRIES):
        live = json.load(open(DABBLE_LIVE_ENTRIES))
        if live.get('date') and live['date'] not in regs:
            json.dump(live, open(LA + f"dabble_entries/{live['date']}.json", 'w'), indent=1, ensure_ascii=False)
        if live.get('date'): regs[live['date']] = live
    reg = dict(entries=[e for d in sorted(regs) for e in regs[d].get('entries', [])])
    led = {}
    for r in csv.DictReader(open(DABBLE_RESULTS)):
        led[r['entry_id']] = r          # duplicate appended rows are identical; last wins
    slips = collections.OrderedDict()
    for en in reg['entries']:
        if en.get('slip'): slips.setdefault(en['slip'], []).append(dict(en, ledger=led.get(en['id'])))
    out = []; boards = {}
    for slip, ens in slips.items():
        js = json.load(open(ROOT + f'research/dabble_tracking/slips/{slip}.json'))
        date = js.get('date') or slip[:10]; ymd = date.replace('-', '')
        for i, l in enumerate(js['legs']):
            sp = l['league']
            if (sp, ymd) not in boards: boards[(sp, ymd)] = _board(sp, ymd)
            bd = boards[(sp, ymd)]; e = bd.get(str(l.get('event_id'))) if l.get('event_id') else None
            if e is None and l.get('short'):
                for x in bd.values():
                    if l['short'].replace(' ', '') == f"{x['away']}@{x['home']}": e = x; break
            line = float(l['line']); thr = line + 0.5 if line % 1 == 0.5 else line
            act = None; res = 'unknown'
            if e and e['state'] == 'post':
                row = _box(sp, e['id']).get(_tnorm(l['player']))
                spec = (_NBA_ST if sp == 'nba' else _NHL_ST).get(l['stat'])
                if row is not None and spec:
                    vs = [_tnum(row.get(k)) for k in spec]
                    if None not in vs:
                        act = sum(vs); won = (act >= thr) == (l['side'] == 'more'); res = 'win' if won else 'loss'
            out.append(dict(slip_id=slip, date=date, leg_number=i + 1, cohort='delivered', player=l['player'], team=l['team'], league=sp,
                            event_id=(e or {}).get('id') or l.get('event_id') or '', market=l['stat'], line=str(line), side=l['side'],
                            actual='' if act is None else act, result=res, model_p=l.get('model_p') if l.get('model_p') is not None else '',
                            game=l.get('game'), p_blend=l.get('blend_p'), tag=l.get('tag'), multiplier=l.get('multiplier'), flags=l.get('flags'),
                            entries=[dict(id=x['id'], stake=x.get('stake'), mult=x.get('mult'), misses=(x['ledger'] or {}).get('misses'),
                                          payout=(x['ledger'] or {}).get('payout'), profit=(x['ledger'] or {}).get('profit')) for x in ens],
                            final=None if not e else f"{e['away']} {e['as_']} @ {e['home']} {e['hs']}",
                            game_margin_abs=None if not e or e['as_'] is None or e['hs'] is None else abs(e['as_'] - e['hs'])))
    return out

def dabble_rows():
    path = ROOT + 'research/dabble_tracking/builders/2026-12-08_catchup/grade_2026-12-07/dabble_ledger.csv'
    R = [r for r in csv.DictReader(open(path)) if r['slip_id'] in DABBLE_SLIPS and r['cohort'] == 'delivered']
    R += dabble_live_ledger()
    pl = {}
    for l in open(ROOT + 'research/dabble_tracking/picks_log.jsonl'):
        x = json.loads(l); pl[(x['slip_id'], x['player'], x['market'])] = x
    out = []
    for r in R:
        line = float(r['line']); act = BL.fnum(r['actual']); side = r['side']
        m = None if act is None else ((act - line) if side == 'more' else (line - act))
        x = pl.get((r['slip_id'], r['player'], r['market'])) or {}
        d = dict(slip=r['slip_id'], date=r['date'], player=r['player'], team=r['team'], league=r['league'], market=r['market'], side=side, line=line,
                 actual=act, result=r['result'], margin=m, model_p=BL.fnum(r['model_p']), p_est=x.get('p_est'), market_novig_p=x.get('market_novig_p'),
                 event_id=r['event_id'], game=r['game'])
        for k in ('p_blend', 'tag', 'multiplier', 'flags', 'entries', 'final', 'game_margin_abs'):
            if k in r: d[k] = r[k]
        if d['p_est'] is None and r.get('p_blend') is not None: d['p_est'] = r['p_blend']
        # minutes + pregame history
        try:
            if r['league'] == 'nba':
                ps = BL.nba_players(r['event_id'])
                p = BL.match_player(ps, r['player'], '', BL.variants(r['team']))
                if p:
                    d['minutes'] = p['min']; d['dnp'] = p['dnp']
                    h = [z for z in BL.nba_hist(p['id'], (dt.date.fromisoformat(r['date']) + dt.timedelta(days=1)).isoformat()) if z['eid'] != r['event_id']]
                    st = DMK.get(r['market'])
                    if st == 'pra':
                        for z in h: z['pra'] = None if None in (z['pts'], z['reb'], z['ast']) else z['pts'] + z['reb'] + z['ast']
                    d.update(BL.feat_from_hist(h, st, math.floor(line) + 1, 'yes' if side == 'more' else 'no', idk='eid'))
            elif r['league'] == 'nhl':
                sc = fetch.nhl_score(r['date']) or {}
                gid = None; team_ab = None
                for g in sc.get('games', []):
                    ab = {g['awayTeam']['abbrev'], g['homeTeam']['abbrev']}
                    if BL.variants(r['team']) & set().union(*[BL.variants(a) for a in ab]):
                        gid = str(g['id']); d['game_margin_abs'] = abs((g['awayTeam'].get('score') or 0) - (g['homeTeam'].get('score') or 0)); break
                if gid:
                    ps = BL.nhl_players(gid)
                    p = BL.match_player(ps, r['player'], '', BL.variants(r['team']))
                    if p:
                        d['minutes'] = p['min']; d['pos'] = p['pos']
                        h = BL.nhl_hist(p['id'], r['date'])
                        st = DMK.get(r['market'])
                        d.update(BL.feat_from_hist(h, st, math.floor(line) + 1, 'yes' if side == 'more' else 'no', idk='gid'))
        except Exception as e:
            d['err'] = repr(e)[:150]
        out.append(d)
    return out

def dabble_cause(d):
    tags = []
    if d.get('minutes') is not None and d.get('l5_min'):
        ratio = d['minutes'] / d['l5_min']
        if ratio < 0.6: tags.append('injury_or_role(minutes %.0f vs L5 %.0f)' % (d['minutes'], d['l5_min']))
        elif ratio < 0.8: tags.append('low_minutes(minutes %.0f vs L5 %.0f)' % (d['minutes'], d['l5_min']))
    if d.get('l10_side_rate') is not None and d['l10_side_rate'] < 0.5:
        tags.append('recent_form_against(L10 side rate %d%%)' % round(100 * d['l10_side_rate']))
    if d['side'] == 'more' and d['market'] in ('threes',) and d['line'] <= 1.5: tags.append('low_line_threes_more(volume variance)')
    if d.get('margin') is not None and abs(d['margin']) <= 0.5: tags.append('near_miss(0.5)')
    primary = 'injury or role change' if any(t.startswith('injury') for t in tags) else 'low minutes or TOI' if any(t.startswith('low_min') for t in tags) \
        else 'model overconfidence in band' if any(t.startswith('recent_form') for t in tags) else 'other'
    return primary, tags

# ---------------- tracker (paper OOS) ----------------
def tracker_legs():
    res = {}
    for l in open(ROOT + 'research/forward_tracker/results.jsonl'):
        x = json.loads(l)
        if x.get('result') in ('yes', 'no'): res[x['ticker']] = x['result']
    last = {}
    for l in open(ROOT + 'research/forward_tracker/log.jsonl'):
        x = json.loads(l)
        if str(x.get('src', '')).startswith('import'): continue
        try:
            if x['logged_at'] >= x['tip']: continue
        except Exception: continue
        last[x['leg']] = x
    out = []
    for k, x in last.items():
        if x['ticker'] not in res: continue
        cal = x.get('cal_p'); ask = x.get('ask')
        if cal is None or ask is None or cal < 0.70 or not (0.50 <= ask <= 0.97): continue
        hit = (res[x['ticker']] == x['side'])
        mk = {'player_points': 'PTS', 'player_rebounds': 'REB', 'player_assists': 'AST', 'player_threes': '3PT'}.get(x['market'], x['market'])
        sp = {'ncaab': 'cbb'}.get(x['sport'], x['sport'])
        market = ('KXNBA' + mk if sp == 'nba' and mk in ('PTS', 'REB', 'AST', '3PT') else
                  'KXNHLPTS' if sp == 'nhl' and 'point' in x['market'] else
                  'KXNCAAMBTOTAL' if sp == 'cbb' and x['market'] == 'total' else x['market'])
        out.append(dict(date=x['tip'][:10], sport=sp, market=market, side=x['side'], ask=ask, cal_use=cal, model_p=x.get('model_p'),
                        l5_min=x.get('proj_min'), result='hit' if hit else 'miss', ticker=x['ticker'], event_id=x.get('game_id')))
    return out

TRACKER_SIGNALS = ['S1_cal_edge', 'S2_nba_yes_prop', 'S3_nba_yes_min', 'S6_model_gap', 'S7_nhl_pts_no_band', 'S8_cbb_total_over', 'S11_calib_shrink']

def needed_rates():
    out = []
    for n in (40, 50, 60):
        out.append(dict(n=n, p10=round(0.10 ** (1 / n), 4), p25=round(0.25 ** (1 / n), 4), p50=round(0.5 ** (1 / n), 4)))
    return out

# ======================= main report =======================
FINAL_THRESH_NOTE = 'Thresholds frozen on TRAIN per PREREG_filters_2026-12-08.md (commit 587865659).'

def run():
    L = load_legs()
    D = distinct(L)
    dates = sorted(set(r['slate_date'] for r in L))
    trd = [d for d in dates if d <= TRAIN_END]; ted = [d for d in dates if TRAIN_END < d <= TEST_END]; frd = [d for d in dates if d > TEST_END]
    trD = [r for r in D if r['slate_date'] <= TRAIN_END]; teD = [r for r in D if TRAIN_END < r['slate_date'] <= TEST_END]
    frD = [r for r in D if r['slate_date'] > TEST_END]
    frM = [r for r in frD if r.get('model_p') is not None]   # fresh legs that carried a model probability
    TL = tracker_legs()
    ttr = [r for r in TL if r['date'] <= '2026-12-05']; tte = [r for r in TL if r['date'] >= '2026-12-06']
    results = {}
    for nm, S in SIGNALS.items():
        rec = dict(name=nm, desc=S['desc'])
        b = pick_threshold(trD, nm)
        if b:
            th = b[1]; fn = (lambda r, th=th, S=S: S['f'](r, th))
            rec.update(threshold=th, train=leg_metrics(trD, fn), test=leg_metrics(teD, fn),
                       train_tickets=ticket_metrics(L, fn, trd), test_tickets=ticket_metrics(L, fn, ted), all_tickets=ticket_metrics(L, fn, dates))
            rec['train_S'] = round(b[3], 3)
            rec['oos_fresh'] = leg_metrics(frD, fn); rec['oos_fresh_tickets'] = ticket_metrics(L, fn, frd)
            rec['oos_fresh_model_legs'] = leg_metrics(frM, fn)
            rec['oos_fresh_S'] = round(score_removed([r for r in frD if fn(r)]), 3)
            fo = rec['oos_fresh']
            rec['pass_fresh_oos'] = bool(fo['removed'] >= 10 and fo['removed_hit'] is not None and fo['removed_ask'] is not None and fo['removed_hit'] < fo['removed_ask']
                                         and fo['kept_hit'] is not None and (fo['kept_hit'] - fo['kept_ask']) > (fo['base_hit'] - fo['base_ask']))
            te = rec['test']
            rec['pass_tickets_oos'] = bool(te['removed'] >= 10 and te['removed_hit'] is not None and te['removed_ask'] is not None and te['removed_hit'] < te['removed_ask']
                                            and te['kept_hit'] is not None and (te['kept_hit'] - te['kept_ask']) > (te['base_hit'] - te['base_ask']))
        else:
            rec['threshold'] = None
        if nm in TRACKER_SIGNALS:
            bt = pick_threshold(ttr, nm)
            if bt:
                th = bt[1]; fn = (lambda r, th=th, S=S: S['f'](r, th))
                rec['tracker'] = dict(threshold=th, train=leg_metrics(ttr, fn), test=leg_metrics(tte, fn), train_S=round(bt[3], 3))
                tfr = [r for r in TL if r['date'] > TEST_END]
                rec['tracker']['fresh'] = leg_metrics(tfr, fn); rec['tracker']['fresh_S'] = round(score_removed([r for r in tfr if fn(r)]), 3)
                rec['tracker']['test_dec6_7'] = leg_metrics([r for r in tte if r['date'] <= TEST_END], fn)
                te = rec['tracker']['test']
                rec['pass_tracker_oos'] = bool(te['removed'] >= 10 and te['removed_hit'] < te['removed_ask'] and (te['kept_hit'] - te['kept_ask']) > (te['base_hit'] - te['base_ask']))
        results[nm] = rec
    s13 = {k: dict(train=s13_reuse(L, k, trd), test=s13_reuse(L, k, ted), fresh=s13_reuse(L, k, frd)) for k in (2, 3)}
    f12 = s12_fn_factory(L)
    s12 = dict(train=ticket_metrics(L, f12, trd), test=ticket_metrics(L, f12, ted), fresh=ticket_metrics(L, f12, frd),
               fresh_legs=leg_metrics(frD, lambda r: False),
               legs_dropped=sum(1 for r in L if f12(r)), missed_dropped=sum(1 for r in L if f12(r) and r['result'] == 'miss'))

    # ---- missed legs: causes + fired signals ----
    corr = collections.Counter()
    for r in D:
        if r['result'] == 'miss' and r.get('event_id'): corr[corr_key(r)] += 1
    corr = {k: v for k, v in corr.items() if v >= 2}
    def fired(r):
        out = []
        for nm, rec in results.items():
            th = rec.get('threshold')
            if th is not None and SIGNALS[nm]['f'](r, th): out.append(f"{nm}({th})")
        return out
    misses = []
    for r in L:
        if r['result'] != 'miss': continue
        prim, tags = classify(r, corr)
        misses.append(dict(ticket=r['tag'], combo=r['combo'], date=r['date'], slate_date=r['slate_date'], sport=r['sport'], leg=describe_leg(r), player_or_team=r.get('player'),
                           market=r['market'], side=r['side'], line=r.get('thr'), ticker=r['ticker'], ask=r.get('ask'), model_p=r.get('model_p'), cal_use=r.get('cal_use'),
                           actual=r.get('actual'), margin=r.get('margin'), minutes=r.get('minutes'), l5_min=r.get('l5_min'), l10_reach=r.get('l10_reach'),
                           final=r.get('final'), game_margin_abs=r.get('game_margin_abs'), cause=prim, cause_tags=tags, pregame_signals_fired=fired(r),
                           n_tickets_with_leg_that_day=sum(1 for x in L if x['ticker'] == r['ticker'] and x['side'] == r['side'] and x['date'] == r['date']),
                           ticket_n_missed=r['ticket_n_missed'], ticket_n_legs=r['ticket_n_legs'], reconstructed=r.get('reconstructed'), ask_note=r.get('ask_note'),
                           p_source=r.get('p_source'), lead_h=r.get('lead_h'), placed_in_game=r.get('placed_in_game'), live_state_reason=r.get('live_state_reason'),
                           kalshi_value=r.get('kalshi_value')))
    with open(LA + 'leg_misses.jsonl', 'w') as fh:
        for m in misses: fh.write(json.dumps(m, default=str) + '\n')
    # distinct missed
    dm = {}
    for m in misses:
        k = (m['date'], m['ticker'], m['side'])
        if k not in dm: dm[k] = dict(m, tickets=[])
        dm[k]['tickets'].append(m['ticket'])
    dm = list(dm.values())

    # ---- Dabble ----
    dab = dabble_rows()
    for d in dab:
        if d['result'] == 'loss': d['cause'], d['cause_tags'] = dabble_cause(d)

    # ---- tickets: 1-/2-leg losses ----
    tk = {}
    for r in L: tk.setdefault((r['tag'], r['combo']), []).append(r)
    near = {1: [], 2: []}
    for (tag, combo), v in tk.items():
        if v[0]['ticket_won']: continue
        ms = [r for r in v if r['result'] == 'miss']
        if len(ms) in near: near[len(ms)].append((tag, v[0]['slate_date'], len(v), ms))

    # ---- calibration ----
    def band(a):
        for lo, hi in [(0, .6), (.6, .7), (.7, .75), (.75, .8), (.8, .85), (.85, .9), (.9, .95), (.95, 1.01)]:
            if lo <= a < hi: return f"{lo:.2f}–{min(hi,1):.2f}"
    cal = collections.defaultdict(list)
    for r in D:
        if r.get('ask') is not None: cal[band(r['ask'])].append(r)
    calrows = []
    for k in sorted(cal):
        v = cal[k]; cu = [r['cal_use'] for r in v if r.get('cal_use') is not None]
        calrows.append(dict(band=k, n=len(v), hit=round(sum(y(r) for r in v) / len(v), 3), ask=round(stt.mean(r['ask'] for r in v), 3),
                            cal_use=round(stt.mean(cu), 3) if cu else None, model_p=round(stt.mean(r['model_p'] for r in v if r.get('model_p') is not None), 3)))
    segs = collections.defaultdict(list)
    for r in D:
        if r.get('ask') is not None: segs[(r['sport'], r['market'], r['side'])].append(r)
    segrows = sorted([dict(seg=' '.join(k), n=len(v), hit=round(sum(y(r) for r in v) / len(v), 3), ask=round(stt.mean(r['ask'] for r in v), 3),
                           ticket_legs=sum(r['n_tickets'] for r in v), ticket_leg_hit=round(sum(y(r) * r['n_tickets'] for r in v) / sum(r['n_tickets'] for r in v), 3))
                      for k, v in segs.items() if len(v) >= 8], key=lambda s: s['hit'] - s['ask'])
    tcal = collections.defaultdict(list)
    for r in TL: tcal[band(r['ask'])].append(r)
    tcalrows = [dict(band=k, n=len(v), hit=round(sum(y(r) for r in v) / len(v), 3), ask=round(stt.mean(r['ask'] for r in v), 3)) for k, v in sorted(tcal.items())]
    overall = dict(distinct_legs=len(D), distinct_hit=round(sum(y(r) for r in D) / len(D), 4),
                   distinct_ask=round(stt.mean(r['ask'] for r in D if r.get('ask') is not None), 4),
                   ticket_legs=len([r for r in L if r['result'] != 'void']),
                   ticket_leg_hit=round(sum(y(r) for r in L if r['result'] != 'void') / len([r for r in L if r['result'] != 'void']), 4),
                   tracker_n=len(TL), tracker_hit=round(sum(y(r) for r in TL) / len(TL), 4), tracker_ask=round(stt.mean(r['ask'] for r in TL), 4))
    s14 = {k: dict(train=structure_eval(L, 'game', k, trd), test=structure_eval(L, 'game', k, ted), fresh=structure_eval(L, 'game', k, frd)) for k in (1, 2, 3)}
    s15 = dict(train=structure_eval(L, 'qty', None, trd), test=structure_eval(L, 'qty', None, ted), fresh=structure_eval(L, 'qty', None, frd))
    # post-hoc Dec 8 signals (NOT pre-registered for Dec 8; registered for Dec 9+ in PREREG_addendum_2026-12-09.md)
    xres = {}
    for nm, X in XSIGNALS.items():
        fn = X['f']
        xres[nm] = dict(name=nm, desc=X['desc'], status='post-hoc on Dec 8 (in-sample; coach lesson already named it); forward test Dec 9+',
                        fresh=leg_metrics(frD, fn), fresh_tickets=ticket_metrics(L, fn, frd), fresh_S=round(score_removed([r for r in frD if fn(r)]), 3),
                        earlier=leg_metrics([r for r in D if r['slate_date'] <= TEST_END], fn))
    def band2(a):
        for lo, hi in [(0, .6), (.6, .7), (.7, .75), (.75, .8), (.8, .85), (.85, .9), (.9, .95), (.95, 1.01)]:
            if lo <= a < hi: return f"{lo:.2f}–{min(hi,1):.2f}"
    fcal = collections.defaultdict(list)
    for r in frD:
        if r.get('ask') is not None: fcal[band2(r['ask'])].append(r)
    fresh_cal = [dict(band=k, n=len(v), hit=round(sum(y(r) for r in v) / len(v), 3), ask=round(stt.mean(r['ask'] for r in v), 3),
                      model_n=sum(1 for r in v if r.get('model_p') is not None)) for k, v in sorted(fcal.items())]
    fseg = collections.defaultdict(list)
    for r in frD:
        if r.get('ask') is not None: fseg[(r['sport'], r['market'], r['side'], 'model' if r.get('model_p') is not None else (r.get('p_source') or 'no_model'))].append(r)
    fresh_seg = sorted([dict(seg=' '.join(k), n=len(v), hit=round(sum(y(r) for r in v) / len(v), 3), ask=round(stt.mean(r['ask'] for r in v), 3),
                             misses=sum(1 for r in v if r['result'] == 'miss')) for k, v in fseg.items()], key=lambda s: -s['misses'])
    fresh_overall = dict(dates=frd, tickets=len({(r['tag'], r['combo']) for r in L if r['slate_date'] in frd}), distinct_legs=len(frD),
                         distinct_hit=round(sum(y(r) for r in frD) / len(frD), 4) if frD else None,
                         distinct_ask=round(stt.mean(r['ask'] for r in frD if r.get('ask') is not None), 4) if frD else None,
                         model_legs=len(frM), model_hit=round(sum(y(r) for r in frM) / len(frM), 4) if frM else None,
                         model_ask=round(stt.mean(r['ask'] for r in frM if r.get('ask') is not None), 4) if frM else None)
    json.dump(dict(splits=dict(train=trd, test=ted, fresh_oos=frd, note='TRAIN thresholds frozen (prereg 587865659); TEST = Dec 4-7 as scored Dec 8; FRESH = Dec 8 slate, never used to pick thresholds'),
                   fresh_overall=fresh_overall, fresh_calibration=fresh_cal, fresh_segments=fresh_seg, s14=s14, s15=s15, posthoc=xres,
                   results=results, s12=s12, s13=s13, overall=overall, calibration=calrows, tracker_calibration=tcalrows, segments=segrows,
                   needed=needed_rates()), open(LA + 'filters_oos.json', 'w'), indent=1, default=str)
    return dict(frd=frd, frD=frD, frM=frM, s14=s14, s15=s15, xres=xres, fresh_cal=fresh_cal, fresh_seg=fresh_seg, fresh_overall=fresh_overall,
                L=L, D=D, results=results, s12=s12, s13=s13, misses=misses, dm=dm, dab=dab, near=near, calrows=calrows, segrows=segrows,
                tcalrows=tcalrows, overall=overall, tickets=tk, trd=trd, ted=ted)

if __name__ == '__main__':
    out = run()
    print(json.dumps(out['overall']))

# ---------- S14 / S15 (prereg addendum 2314a817d) ----------
def quantity_key(r):
    if isprop(r): return (r.get('event_id') or r['ticker'].split('-')[1], r['ticker'].split('-')[2], r['market'])
    return (r.get('event_id') or r['ticker'].split('-')[1], r['market'] if r['market'] != 'KXNCAAMBSPREAD' else 'margin')

def structure_drop_factory(legs_all, mode, k=None):
    by = collections.defaultdict(list)
    for r in legs_all: by[(r['tag'], r['combo'])].append(r)
    drop = set()
    for key, v in by.items():
        grp = collections.defaultdict(list)
        for r in v:
            g = (r.get('event_id') or r['ticker'].split('-')[1]) if mode == 'game' else quantity_key(r)
            grp[g].append(r)
        lim = k if mode == 'game' else 1
        for g, rs in grp.items():
            rs = sorted(rs, key=lambda r: -(r.get('ask') or 0))
            for r in rs[lim:]: drop.add(id(r))
    return lambda r: id(r) in drop

def structure_eval(legs_all, mode, k, dates):
    fn = structure_drop_factory(legs_all, mode, k)
    sub = [r for r in legs_all if r['slate_date'] in dates and r['result'] != 'void']
    tm = ticket_metrics(legs_all, fn, dates)
    tm.update(legs_dropped=sum(1 for r in sub if fn(r)), missed_dropped=sum(1 for r in sub if fn(r) and r['result'] == 'miss'),
              hit_dropped=sum(1 for r in sub if fn(r) and r['result'] == 'hit'), legs=len(sub), missed=sum(1 for r in sub if r['result'] == 'miss'))
    # tickets with exactly one or two misses left after the rule
    by = collections.defaultdict(list)
    for r in sub: by[(r['tag'], r['combo'])].append(r)
    left = collections.Counter(sum(1 for r in v if r['result'] == 'miss' and not fn(r)) for v in by.values() if not v[0]['ticket_won'])
    tm['losers_by_misses_left'] = dict(sorted(left.items()))
    return tm
