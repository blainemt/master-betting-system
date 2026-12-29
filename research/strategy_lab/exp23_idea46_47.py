#!/usr/bin/env python3
"""Strategy Lab Exp 23 (IDEA-2026-11-29-46 loss autopsy + IDEA-2026-11-29-47 per-leg maker cut). PAPER / RESEARCH ONLY.
NO network. Read-only on data/real_kalshi_combos.jsonl, data/real_bets/*, research/strategy_lab/real_legs_graded.json,
paper-trial leg_grades (days/*/leg_grades*.json.gz), research/bankroll_scaling/safe_leg_requote_log.jsonl (not appended),
research/strategy_lab/c1_rfq_quotes.json, research/live_snipe/nov15_oneoff/placed.json. Family tags reuse the FROZEN Exp 20 rule by
executing the definitions block of exp20_idea43_family.py (everything above its '# ---------------- fills' marker); not retuned.

A. LOSS AUTOPSY. Scope = every ref_id with a combos row event=='settlement' and won is False (cash-out 'close' rows excluded);
   last settlement row per ref_id. Per-leg grade sources, in priority order:
   G1 real_legs_graded.json (ticker, side) hit 0/1 (hit None = not graded there); G2 paper-trial leg_grades (ticker, side) win/loss/void;
   G3 legs-file 'result' when status=='finalized'; G4 settlement-note NAMED legs (Nov 29 notes; each name asserted to appear in the note).
   Note-only COUNTS ("N more legs hit and M more missed") give unnamed hits/misses; ticket totals = max(per-leg, note) per outcome.
   pending = n_legs - hit - miss - void. Pending is never counted as hit or miss; bounds: all-pending-hit vs all-pending-miss.
   Expected misses: E = sum(1-ask) over ALL legs; P0 = prod(ask); E|loss = E/(1-P0) (independence; exact conditional mean given >=1 miss).
   Ask priority: fill-time field on every leg (entry_ask > live_ask > ask > yes_ask > ask_drafted, as Exp 19b) else 'weaker' per-leg
   tag-ask (adds ask_now / market_ask) else real_legs_graded 'ask' (weakest). The label is recorded per ticket.
B. PER-LEG CUT = 1 - (allin/posted)^(1/n). Fills: placed combos rows with posted_mult and an all-in (max_payout/stake or filled_allin_mult).
   Quotes (separate): safe_leg_requote_log items with posted_mult and allin_mult (quote-time estimate) + combos other_rfqs (live session).
   live flag = Exp 20 in-game classification, row in_game/in_game_legs, any leg ingame_check, or legs stat_state not 'pregame'.
   OLS y = ln(allin/posted) ~ 1 + n_legs + live + n_games + family dummies (base = NO_props_ladders); classical and HC1 SEs."""
import json, os, re, math, gzip, glob, ast, collections, statistics, datetime as dt
import numpy as np
SL = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(SL))
src = open(os.path.join(SL, 'exp20_idea43_family.py')).read(); NS = {'__file__': os.path.join(SL, 'exp20_idea43_family.py')}
exec(compile(src.split('# ---------------- fills ----------------')[0], 'exp20_defs', 'exec'), NS)
features, PL, TAGASK, nz, tkr = NS['features'], NS['PL'], NS['TAGASK'], NS['nz'], NS['tkr']
E20 = {t['id']: t for t in json.load(open(os.path.join(SL, 'exp20_idea43_results.json')))['tickets'] if t.get('id')}
R = [json.loads(l) for l in open(os.path.join(ROOT, 'data/real_kalshi_combos.jsonl'))]
IDS = {r.get('id'): i for i, r in enumerate(R) if r.get('id')}
def legs_of(r):
    if r.get('legs_file'):
        L = json.load(open(os.path.join(ROOT, r['legs_file'])))
        if isinstance(L, dict): L = L.get('legs') or L.get('selected') or list(L.values())[0]
        return L, 'legs_file'
    v = r.get('legs')
    if isinstance(v, str): v = ast.literal_eval(v)
    return (v, 'row legs') if isinstance(v, list) and v else (None, None)
def side(l): s = l.get('side') if isinstance(l, dict) else None; return str(s).lower() if s else None
G1 = {}; G1ASK = {}
for x in json.load(open(os.path.join(SL, 'real_legs_graded.json'))):
    k = (x['ticker'], str(x['side']).lower())
    if x.get('hit') is not None: G1[k] = int(x['hit'])
    if x.get('ask') is not None: G1ASK[k] = x['ask']
G2 = {}
for f in sorted(glob.glob(os.path.join(ROOT, 'data/paper_trial_2026-11-06_to_2026-12-05/days/*/leg_grades*.json.gz'))):
    for x in json.load(gzip.open(f)): G2[(x['ticker'], x['side'])] = x['grade']
# ---- Nov 29 settlement-note named legs (strings are checked against the note text; tickers matched by code below) ----
MK = {'TD': 'KXNFLTD', 'touchdowns': 'KXNFLTD', 'rec yds': 'RECYDS', 'receiving yards': 'RECYDS', 'rush yds': 'RSHYDS', 'threes': '3PT', 'reb': 'REB', 'pts': 'PTS', 'ast': 'AST', 'rebounds': 'REB'}
NOTE = {
 'kalshi_nov29_NFL1000x_T1_43leg_YKWL4GDTH': dict(miss=['Malachi Fields|1|TD'], hit=[], later_hit=19, later_miss=8),
 'kalshi_nov29_NFL1000x_T2_29leg_IUBQ27NXM': dict(miss=['Adonai Mitchell|1|TD', 'Tank Dell|60|rec yds', 'Jonathan Taylor|100|rush yds', 'Dalton Schultz|1|TD', 'Anthony Richardson Sr.|1|TD'], hit=[], later_hit=13, later_miss=4),
 'kalshi_nov29_NFL1000x_T3_37leg_IWPDAUQ2R': dict(miss=['Adonai Mitchell|1|TD'], hit=[], later_hit=15, later_miss=6),
 'kalshi_nov29_NFL1000x_T4_34leg_O3EEEF5ED': dict(miss=['Myles Price|1|TD', 'Aaron Jones Sr.|1|TD', 'Jameis Winston|1|TD', 'Justice Hill|1|TD', 'Tyler Allgeier|1|TD'], hit=[], later_hit=17, later_miss=4),
 'blaine_nov27_nfl_anytimeTD_11leg_20261127': dict(miss=['Justin Jefferson|1|touchdowns', 'Derrick Henry|1|TD', "Ja'Marr Chase|1|TD", 'Cam Skattebo|1|TD', 'Breece Hall|1|TD'], hit=[], later_hit=2, later_miss=4),
 'blaine_nov27_nfl_recyds_11leg_20261127': dict(miss=['Justin Jefferson|90|receiving yards', "Ja'Marr Chase|90|rec yds", 'Brian Thomas Jr.|30|rec yds'], hit=[], later_hit=3, later_miss=2),
 'blaine_nov27_nfl_altspread_10leg_20261127': dict(miss=['@NYG7'], hit=[], at_settle_hit=3, later_hit=1, later_miss=0),
 'kalshi_nov29_GL_7leg_HAK3LIMOW_20261128': dict(miss=['@RICEARST-190'], hit=['@LONG', '@OKST41', '@STAN34', '@UTSA16'], later_hit=0, later_miss=0),
 'kalshi_nov29_NBA750x_T1_27leg_5AOAI5H44': dict(miss=['Jaylon Tyson|1|threes', 'Giannis Antetokounmpo|10|reb', 'Davion Mitchell|2|reb', 'Ty Jerome|2|threes', 'Quentin Grimes|2|reb'],
     hit=['Meleek Thomas|1|threes', 'Walker Kessler|8|reb', 'Bam Adebayo|15|pts', 'Donovan Mitchell|4|ast', 'Cedric Coward|6|reb'], later_hit=None, later_miss=4),
 'kalshi_nov29_NBA750x_T5_26leg_IL252Q3NP': dict(miss=['Jaylon Tyson|1|threes', 'Davion Mitchell|2|reb', 'Giannis Antetokounmpo|10|reb', 'Paul George|4|reb', 'Jayson Tatum|2|threes'],
     hit=['Meleek Thomas|1|threes', 'Dylan Harper|10|pts', 'Bam Adebayo|15|pts', 'Donovan Mitchell|4|ast'], later_hit=None, later_miss=4),
 'kalshi_nov29_NBA750x_T2_24leg_Q4EMWO2IV': dict(miss=['Ty Jerome|2|threes', 'Paul George|4|reb', 'Quentin Grimes|2|reb', 'Jayson Tatum|2|threes'],
     hit=['Dylan Harper|10|pts', 'Walker Kessler|8|reb', 'Matisse Thybulle|1|threes', 'Cedric Coward|6|reb', 'Ziaire Williams|5|pts'], later_hit=None, later_miss=3),
 'kalshi_nov29_live40plus_45leg_YNQOL6IAY': dict(miss=["De'Aaron Fox|2|rebounds"], hit=[], at_settle_hit=27, later_hit=2, later_miss=0),
}
def lname(l): return str(l.get('player') or l.get('leg') or str(l.get('title') or '').split(':')[0]).strip().lower()
def lline(l):
    s = str(l.get('line') if l.get('line') is not None else (re.search(r':\s*(\d+)\+', str(l.get('title') or '')) or [None, ''])[1])
    m = re.match(r'(\d+(?:\.\d+)?)', s); return float(m[1]) if m else None
def match(spec, L):
    if spec.startswith('@'): c = [i for i, l in enumerate(L) if spec[1:] in tkr(l)]
    else:
        nm, ln, mk = spec.split('|'); code = MK[mk]
        c = [i for i, l in enumerate(L) if lname(l) == nm.lower() and code in tkr(l).split('-')[0] and lline(l) is not None and math.isclose(math.ceil(lline(l)), int(ln))]
    return c[0] if len(c) == 1 else None
def note_counts(r):
    m = re.match(r'(\d+)/(\d+) resolved', str(r.get('leg_hits') or ''))
    return (int(m[1]), int(m[2]) - int(m[1])) if m else (None, None)
def pick_ask(L):
    if L and all(isinstance(l, dict) for l in L):
        av = [f for f in PL if all(l.get(f) is not None for l in L)]
        if av: return [nz(l[av[0]]) for l in L], f'fill-time:{av[0]}'
    A = []; srcs = set()
    for l in L:
        a = NS['tagask'](l); s = 'tag-ask'
        if a is None: a = G1ASK.get((tkr(l), side(l))); s = 'real_legs_graded ask'
        A.append(a); srcs.add(s if a is not None else 'missing')
    return A, 'weaker:' + '+'.join(sorted(srcs))
SET = {}
for i, r in enumerate(R):
    if r.get('event') == 'settlement' and r.get('won') is False: SET[r['ref_id']] = i
AUT = []
for ref, si in SET.items():
    sr = R[si]; pi = IDS.get(ref); pr = R[pi] if pi is not None else {}
    L, lsrc = legs_of(pr) if pr else (None, None)
    t = dict(id=ref, settle_row=si, settled_time=sr.get('settled_time'), night=(pr.get('placed_at') or sr.get('settled_time') or '')[:10], leg_hits_field=sr.get('leg_hits'), legs_src=lsrc)
    if not L:
        t.update(n_legs=pr.get('size'), status='no leg list on disk', family='unknown_no_legs'); AUT.append(t); continue
    n = len(L); g = [None] * n; gs = [None] * n
    for j, l in enumerate(L):
        k = (tkr(l), side(l))
        if k in G1: g[j], gs[j] = ('hit' if G1[k] else 'miss'), 'G1'
        elif k in G2: g[j], gs[j] = {'win': 'hit', 'loss': 'miss', 'void': 'void'}[G2[k]], 'G2'
        elif isinstance(l, dict) and l.get('status') == 'finalized' and l.get('result') in ('yes', 'no'): g[j], gs[j] = ('hit' if l['result'] == side(l) else 'miss'), 'G3'
    named_unmatched = []; first_miss = None
    nt = NOTE.get(ref); note = str(sr.get('note') or '')
    if nt:
        for kind in ('miss', 'hit'):
            for spec in nt[kind]:
                key = spec[1:] if spec.startswith('@') else spec.split('|')[0]
                if not spec.startswith('@'): assert key in note, (ref, key)
                j = match(spec, L)
                if j is None: named_unmatched.append(spec); continue
                if g[j] is None: g[j], gs[j] = kind, 'G4 note'
                elif g[j] != kind: named_unmatched.append(f'CONFLICT {spec} {g[j]}')
        j0 = match(nt['miss'][0], L)
        if j0 is not None: first_miss = j0
    else:
        mm = re.search(r'Miss: (.+?) \(bet', note)
        if mm: t['first_miss_note'] = mm[1]
    c = collections.Counter(g)
    hit_pl, miss_pl, void = c['hit'], c['miss'], c['void']
    hit_note = miss_note = None
    if nt:
        a, b = note_counts(sr)
        ash = nt.get('at_settle_hit', a); hit_note = (ash or 0) + (nt['later_hit'] or 0)
        miss_note = (b if b is not None else 1) + nt['later_miss']
        if nt['later_hit'] is None: hit_note = ash  # later hits not stated in note
    hit = max(hit_pl, hit_note or 0); miss = max(miss_pl, miss_note or 0); pend = n - hit - miss - void
    A, asrc = pick_ask(L); f = features(L)
    fm = None
    if first_miss is not None:
        l = L[first_miss]; fm = dict(ticker=tkr(l), side=side(l), ask=A[first_miss], ask_src=asrc, modeled=any(l.get(k) is not None for k in ('model_p', 'paper_model_p', 'p')),
                                      model_p=l.get('model_p'), paper_model_p=l.get('paper_model_p'))
    have = [a for a in A if a is not None]
    E = sum(1 - a for a in have) if len(have) == n else None; P0 = math.prod(have) if len(have) == n else None
    t.update(n_legs=n, hit=hit, miss=miss, pending=pend, void=void, hit_perleg=hit_pl, miss_perleg=miss_pl, hit_note=hit_note, miss_note=miss_note,
             grade_sources=dict(collections.Counter(s for s in gs if s)), named_unmatched=named_unmatched, first_official_miss=fm,
             later_misses=(miss - 1) if miss else 0, ask_src=asrc, n_ask=len(have), sum_1_minus_ask=round(E, 4) if E is not None else None,
             p_all_hit_indep=P0, exp_miss_given_loss=round(E / (1 - P0), 4) if E is not None and P0 < 1 else None,
             median_ask=round(statistics.median(have), 4) if have else None, family=f['family'], fam_reason=f['reason'], same_game_share=f['same_game_share'],
             n_games=f['n_games'], sports=f['sports'], legs_keys=[(tkr(l), side(l)) for l in L], grades=g, complete=(pend == 0))
    AUT.append(t)
GR = [t for t in AUT if 'miss' in t]
def dist(T, key): return dict(sorted(collections.Counter(t[key] for t in T).items()))
res = dict(exp='Exp 23', ideas=['IDEA-2026-11-29-46', 'IDEA-2026-11-29-47'], paper_only=True, rules=__doc__)
res['A_scope'] = dict(settled_losing_refs=len(SET), with_legs=len(GR), without_legs=[t['id'] for t in AUT if 'miss' not in t],
                      complete=sum(1 for t in GR if t['complete']), incomplete=sum(1 for t in GR if not t['complete']))
res['A_tickets'] = [{k: v for k, v in t.items() if k not in ('legs_keys', 'grades')} for t in AUT]
res['A_miss_dist_known'] = dist(GR, 'miss')
res['A_exactly1'] = dict(n=len(GR), observed_exactly1_if_pending_all_hit=sum(1 for t in GR if t['miss'] == 1),
                         exactly1_if_pending_all_miss=sum(1 for t in GR if t['miss'] + t['pending'] == 1),
                         complete_only_n=sum(1 for t in GR if t['complete']), complete_only_exactly1=sum(1 for t in GR if t['complete'] and t['miss'] == 1))
# by family: actual (bounds) vs expected
fam = {}
for F in sorted({t['family'] for t in GR}):
    X = [t for t in GR if t['family'] == F]; Y = [t for t in X if t['sum_1_minus_ask'] is not None]
    fam[F] = dict(n=len(X), n_with_all_asks=len(Y), ask_src=dict(collections.Counter(t['ask_src'] for t in Y)),
                  miss_low=sum(t['miss'] for t in Y), miss_high=sum(t['miss'] + t['pending'] for t in Y), expected=round(sum(t['sum_1_minus_ask'] for t in Y), 2),
                  expected_given_loss=round(sum(t['exp_miss_given_loss'] for t in Y), 2), complete_n=sum(1 for t in Y if t['complete']),
                  complete_miss=sum(t['miss'] for t in Y if t['complete']), complete_expected_given_loss=round(sum(t['exp_miss_given_loss'] for t in Y if t['complete']), 2),
                  exactly1_low=sum(1 for t in X if t['miss'] == 1), exactly1_high=sum(1 for t in X if t['miss'] + t['pending'] == 1))
res['A_by_family'] = fam
# night-cluster bootstrap of (actual - E|loss) per ticket on COMPLETE tickets with asks
C = [t for t in GR if t['complete'] and t['exp_miss_given_loss'] is not None]
def boot(T, B=4000, seed=46):
    ns = sorted({t['night'] for t in T}); by = {n: [t['miss'] - t['exp_miss_given_loss'] for t in T if t['night'] == n] for n in ns}
    if len(ns) < 3: return None
    rng = np.random.default_rng(seed); m = []
    for _ in range(B):
        s = [x for n in rng.choice(ns, len(ns)) for x in by[n]]; m.append(np.sum(s))
    m = np.sort(m); return [round(float(m[int(.025 * B)]), 2), round(float(m[int(.975 * B)]), 2)]
res['A_complete_actual_minus_expected'] = dict(n=len(C), nights=len({t['night'] for t in C}), sum_actual=sum(t['miss'] for t in C),
    sum_expected_given_loss=round(sum(t['exp_miss_given_loss'] for t in C), 2), diff=round(sum(t['miss'] - t['exp_miss_given_loss'] for t in C), 2), night_ci=boot(C),
    by_family={F: dict(n=len(Z), actual=sum(t['miss'] for t in Z), exp_given_loss=round(sum(t['exp_miss_given_loss'] for t in Z), 2), night_ci=boot(Z))
               for F in sorted({t['family'] for t in C}) for Z in [[t for t in C if t['family'] == F]]})
# shared legs NFL1000x T1-T4
NF = [t for t in GR if 'NFL1000x' in t['id']]
allk = collections.Counter(k for t in NF for k in set(map(tuple, t['legs_keys'])))
res['A_nfl1000x_shared'] = dict(ticket_legs=sum(t['n_legs'] for t in NF), unique_legs=len(allk), legs_in_2plus=sum(1 for v in allk.values() if v >= 2),
                                legs_in_all4=sum(1 for v in allk.values() if v == 4),
                                ticket_resolved=sum(t['hit'] + t['miss'] for t in NF), ticket_hits=sum(t['hit'] for t in NF), ticket_misses=sum(t['miss'] for t in NF),
                                unique_named_misses=sorted({k for t in NF for k, gg in zip(map(tuple, t['legs_keys']), t['grades']) if gg == 'miss'}),
                                sum_1_minus_live_ask={t['id'][-22:]: t['sum_1_minus_ask'] for t in NF}, median_live_ask={t['id'][-22:]: t['median_ask'] for t in NF})
# global unique-leg view across all graded tickets (per-leg grades only)
U = {}
for t in GR:
    for k, gg in zip(map(tuple, t['legs_keys']), t['grades']):
        if gg in ('hit', 'miss'): U[k] = gg
res['A_unique_leg_view'] = dict(unique_graded_legs=len(U), unique_misses=sum(1 for v in U.values() if v == 'miss'),
                                ticket_leg_graded_slots=sum(sum(1 for gg in t['grades'] if gg in ('hit', 'miss')) for t in GR))
# ---------------- B. per-leg cut ----------------
def cut(allin, posted, n): return 1 - (allin / posted) ** (1 / n)
def live_of(r, L):
    if r.get('id') in E20 and E20[r['id']].get('ingame'): return True, 'exp20 ingame'
    if r.get('in_game') or r.get('in_game_legs'): return True, 'row flag'
    if L and any(isinstance(l, dict) and l.get('ingame_check') for l in L): return True, 'leg ingame_check'
    if L and any(isinstance(l, dict) and l.get('stat_state') and not str(l['stat_state']).startswith('pregame') for l in L): return True, 'leg stat_state'
    return False, 'pregame (no live marker)'
FILL = []
for i, r in enumerate(R):
    posted = r.get('posted_mult')
    if not posted: continue
    if r.get('id') and r.get('placed_at') and (r.get('order_status') or r.get('status')) != 'resting':
        allin = r['max_payout'] / r['stake']; L, _ = legs_of(r)
    elif r.get('filled_allin_mult') and r.get('order_id'):
        allin = r['filled_allin_mult']; L = None
        for f in glob.glob(os.path.join(ROOT, 'data/real_bets/*' + r['ticker'].split('-')[-1] + '*.json')):
            d = json.load(open(f)); L = d.get('legs') if isinstance(d, dict) else d
    else: continue
    f = features(L) if L else dict(family='unknown_no_legs', n_games=len(r.get('games') or []) or None, n_legs=r.get('n_legs') or r.get('size'))
    n = f.get('n_legs') or r.get('size') or r.get('n_legs'); lv, lsrc = live_of(r, L)
    FILL.append(dict(row=i, id=r.get('id') or r.get('tag') + '|' + r['ticker'][-9:], n_legs=n, n_games=f.get('n_games') or len(r.get('games') or []), family=f['family'], live=lv, live_src=lsrc,
                     posted=posted, allin=round(allin, 4), allin_over_posted=round(allin / posted, 4), cut_per_leg=round(cut(allin, posted, n), 5),
                     flag=('allin>posted*1.2: posted not comparable' if allin / posted > 1.2 else None),
                     asks=dict(n=sum(1 for l in (L or []) if isinstance(l, dict) and l.get('live_ask') is not None),
                               min=min((l['live_ask'] for l in (L or []) if isinstance(l, dict) and l.get('live_ask') is not None), default=None),
                               max=max((l['live_ask'] for l in (L or []) if isinstance(l, dict) and l.get('live_ask') is not None), default=None),
                               median=statistics.median([l['live_ask'] for l in (L or []) if isinstance(l, dict) and l.get('live_ask') is not None]) if L and any(isinstance(l, dict) and l.get('live_ask') is not None for l in L) else None,
                               ge099=sum(1 for l in (L or []) if isinstance(l, dict) and (l.get('live_ask') or 0) >= 0.99))))
res['B_fills'] = FILL
FAMS = ['NO_props_ladders', 'YES_midask_props', 'game_lines', 'mixed_other', 'unknown_no_legs']
def ols(rows, cols):
    y = np.array([math.log(r['allin_over_posted']) for r in rows]); X = []
    for r in rows:
        x = [1.0]
        for c in cols:
            if c.startswith('fam:'): x.append(1.0 if r['family'] == c[4:] else 0.0)
            else: x.append(float(r[c]))
        X.append(x)
    X = np.array(X); n, k = X.shape
    keep = [j for j in range(k) if X[:, j].std() > 0 or j == 0]; X = X[:, keep]; names = (['const'] + cols); names = [names[j] for j in keep]; k = X.shape[1]
    if n <= k: return dict(n=n, k=k, note='n <= k, not estimable')
    XtX = np.linalg.pinv(X.T @ X); b = XtX @ X.T @ y; e = y - X @ b
    s2 = e @ e / (n - k); se = np.sqrt(np.diag(XtX) * s2)
    hc1 = np.sqrt(np.diag(XtX @ (X.T * (e ** 2)) @ X @ XtX) * n / (n - k))
    r2 = 1 - (e @ e) / ((y - y.mean()) @ (y - y.mean()))
    return dict(n=n, k=k, r2=round(float(r2), 3), coef={nm: dict(b=round(float(bb), 4), se=round(float(s), 4), se_hc1=round(float(h), 4),
               ci95=[round(float(bb - 1.96 * s), 4), round(float(bb + 1.96 * s), 4)]) for nm, bb, s, h in zip(names, b, se, hc1)})
COLS = ['n_legs', 'live', 'n_games'] + ['fam:' + f for f in FAMS[1:]]
FF = [r for r in FILL if not r['flag'] and r['n_legs'] and r['n_games']]
res['B_fit_fills_all'] = ols(FF, COLS)
res['B_fit_fills_excl_NBAPRA'] = ols([r for r in FF if 'NBAPRA' not in str(r['id'])], COLS)
res['B_fit_fills_nlegs_live_only'] = ols(FF, ['n_legs', 'live'])
res['B_fill_live_rows'] = [dict(id=r['id'], n_legs=r['n_legs'], allin_over_posted=r['allin_over_posted'], cut=r['cut_per_leg'], src=r['live_src']) for r in FILL if r['live']]
res['B_fill_flagged'] = [dict(id=r['id'], allin_over_posted=r['allin_over_posted'], flag=r['flag']) for r in FILL if r['flag']]
four = {}
for key, r in [('live13', 'live500x_13leg'), ('live45', 'live40plus_45leg'), ('pregame73', 'ME6K2CDXL'), ('pregame80', 'VP3U2JXDK')]:
    x = next(z for z in FILL if r in str(z['id']))
    four[key] = dict(id=x['id'], n=x['n_legs'], allin=x['allin'], posted=x['posted'], ratio=x['allin_over_posted'], cut_pct=round(100 * x['cut_per_leg'], 3), live=x['live'], asks=x['asks'],
                     filler_099_gain=round((1 - x['cut_per_leg']) / 0.99, 4), breakeven_filler_ask=round(1 - x['cut_per_leg'], 4))
res['B_four_cuts'] = four
# quotes
SLQ = [json.loads(l) for l in open(os.path.join(ROOT, 'research/bankroll_scaling/safe_leg_requote_log.jsonl'))]
Q = []
for j, x in enumerate(SLQ):
    if x.get('placed') is True or x.get('fill_yes_price') is not None: continue
    if not (x.get('posted_mult') and x.get('allin_mult')): continue
    L = x.get('legs'); L = list(L.values()) if isinstance(L, dict) else L
    L = [l if isinstance(l, dict) else {'ticker': l} for l in (L or [])]
    f = features(L) if L and all(tkr(l) for l in L) else dict(family='unknown_no_legs')
    n = f.get('n_legs') or x.get('n_legs'); lv, _ = live_of({}, L)
    Q.append(dict(line=j, src=x['source'], tag=x.get('tag'), n_legs=n, n_games=f.get('n_games') or len(x.get('games') or []), family=f['family'], live=lv,
                  posted=x['posted_mult'], allin=x['allin_mult'], allin_over_posted=x['allin_mult'] / x['posted_mult'], cut_per_leg=cut(x['allin_mult'], x['posted_mult'], n) if n else None))
for i, r in enumerate(R):
    o = r.get('other_rfqs')
    if isinstance(o, str): o = ast.literal_eval(o)
    if isinstance(o, dict):
        for tg, v in o.items():
            if v.get('posted_mult') and v.get('allin_mult'):
                Q.append(dict(line=f'combos row {i}', src=r.get('source'), tag=tg, n_legs=v['n_legs'], n_games=None, family='unknown_no_legs', live='live' in str(r.get('source')),
                              posted=v['posted_mult'], allin=v['allin_mult'], allin_over_posted=v['allin_mult'] / v['posted_mult'], cut_per_leg=cut(v['allin_mult'], v['posted_mult'], v['n_legs'])))
res['B_quotes_n'] = dict(total=len(Q), by_src=dict(collections.Counter(q['src'] for q in Q)), live=sum(1 for q in Q if q['live']))
QQ = [q for q in Q if q['n_legs'] and q['allin_over_posted'] <= 1.2]
res['B_fit_quotes_nlegs_live'] = ols(QQ, ['n_legs', 'live'])
res['B_fit_quotes_full_pregame_only'] = ols([q for q in QQ if q['n_games']], ['n_legs', 'n_games'] + ['fam:' + f for f in FAMS[1:]])
res['B_quotes_live'] = [dict(tag=q['tag'], n_legs=q['n_legs'], posted=q['posted'], allin=q['allin'], ratio=round(q['allin_over_posted'], 4), cut_pct=round(100 * q['cut_per_leg'], 3)) for q in Q if q['live']]
res['B_quote_cut_by_family'] = {F: dict(n=len(Z), median_cut_pct=round(100 * statistics.median(z['cut_per_leg'] for z in Z), 3)) for F in sorted({q['family'] for q in QQ}) for Z in [[q for q in QQ if q['family'] == F and q['cut_per_leg'] is not None]] if Z}
res['B_fill_cut_by_family'] = {F: dict(n=len(Z), median_cut_pct=round(100 * statistics.median(z['cut_per_leg'] for z in Z), 3), live=sum(1 for z in Z if z['live'])) for F in sorted({q['family'] for q in FF}) for Z in [[q for q in FF if q['family'] == F]]}
# ---------------- C. Exp 20 corrections ----------------
C1 = {x['rfq']: x for x in json.load(open(os.path.join(SL, 'c1_rfq_quotes.json')))}
c = {}
for k in ('18e1dbb4-2ff4-4dbe-9684-265b407b6b83', '471260c7-a567-49d1-afab-3e5fee7129b5'):
    x = C1[k]; c[k] = dict(tag=x['tag'], placed=x['placed'], n_quotes=x['n_quotes'], quotes=x['quotes'][:3], ratio=x['ratio'], ratio_filled=x['ratio_filled'], posted=x['posted'],
                           posted_x_ratio=round(x['posted'] * x['ratio'], 1), is_real_quote=bool(x['quotes']), files=x['files'])
res['C1_rfq_check'] = c
P = json.load(open(os.path.join(ROOT, 'research/live_snipe/nov15_oneoff/placed.json')))['TDY2']
PLC = [json.loads(l) for l in open(os.path.join(ROOT, 'research/live_snipe/nov15_oneoff/place.jsonl'))]
filled = next(x for x in PLC if x.get('tag') == 'TDY2' and x.get('stage') == 'filled')
tl = P['legs']; ftd = features(tl)
first_ko = min(dt.datetime.fromisoformat(l['tip_pt']) for l in tl); fill_t = dt.datetime.fromisoformat(filled['placed_at_pt'])
res['C2_TDY2'] = dict(in_combos=any(P['order_id'] in json.dumps(r) for r in R), order_id=P['order_id'], n_legs=len(tl), sides=dict(collections.Counter(l['side'] for l in tl)),
                      series=dict(collections.Counter(l['ticker'].split('-')[0] for l in tl)), ask_fields=sorted({k for l in tl for k in l if 'ask' in k}),
                      market_ask_min_med_max=[min(l['market_ask'] for l in tl), statistics.median(l['market_ask'] for l in tl), max(l['market_ask'] for l in tl)],
                      yes_price=P['yes_price'], quoted=filled['quotes_seen'][P['quote']]['mult'], allin=P['mult_all_in'], stake=P['stake'], payout=P['payout_if_win'],
                      allin_recomputed=round(P['payout_if_win'] / P['stake'], 2), posted=P['posted_mult'], fill_pt=filled['placed_at_pt'], first_kickoff_pt=first_ko.isoformat(),
                      minutes_before_first_kickoff=round((first_ko - fill_t).total_seconds() / 60, 1), family_exp20=ftd['family'], fam_reason=ftd['reason'],
                      fill_time_proven=False, reason='legs carry market_ask only (not an Exp 19b placement field)')
# lookup with/without TDY2 (YES_midask_props, placed fills, all-in)
TG = [200, 450, 500, 750, 1000, 1500]
lk = json.load(open(os.path.join(SL, 'exp20_idea43_results.json')))['lookup_fills_allin']
res['C2_lookup_YES_midask'] = {f'>={g}x': dict(exp20_n=(lk[f'>={g}x'].get('YES_midask_props') or {}).get('n', 0),
                                              with_TDY2=(lk[f'>={g}x'].get('YES_midask_props') or {}).get('n', 0) + (1 if P['mult_all_in'] >= g and ftd['family'] == 'YES_midask_props' else 0)) for g in TG}
res['C2_lookup_note'] = 'TDY2 is NOT in combos.jsonl; listed only as a not-fill-time extra. Other families unchanged.'
# C3 spearman both ways on 25 pregame fill-time rows (Exp 20 tickets)
def rank_avg(x):
    x = np.asarray(x, float); o = np.argsort(x); r = np.empty(len(x)); r[o] = np.arange(len(x)); 
    for v in np.unique(x):
        m = x == v; r[m] = r[m].mean()
    return r
P25 = [t for t in E20.values() if t.get('filltime') and t.get('yes_price') and not t.get('ingame')]
def sp(T, avg):
    a = [t['n_legs'] for t in T]; b = [t['r_yp'] for t in T]
    if avg: return round(float(np.corrcoef(rank_avg(a), rank_avg(b))[0, 1]), 3)
    rk = lambda x: np.argsort(np.argsort(x)); return round(float(np.corrcoef(rk(np.array(a, float)), rk(np.array(b, float)))[0, 1]), 3)
X = [t for t in P25 if 'NBA750x' not in t['id']]
res['C3_spearman'] = dict(n=len(P25), argsort=sp(P25, False), average_ties=sp(P25, True), excl_nba750x_n=len(X), excl_argsort=sp(X, False), excl_average_ties=sp(X, True))
json.dump(res, open(os.path.join(SL, 'exp23_idea46_47_results.json'), 'w'), indent=1, default=str)
for k, v in res.items():
    if k not in ('rules', 'A_tickets', 'B_fills'): print(k, json.dumps(v, default=str)[:1800])
for t in res['A_tickets']:
    print(t['id'][:44], t.get('n_legs'), 'H', t.get('hit'), 'M', t.get('miss'), 'P', t.get('pending'), 'V', t.get('void'), 'E', t.get('sum_1_minus_ask'), 'E|L', t.get('exp_miss_given_loss'), t.get('ask_src'), t.get('family'), 'unm', t.get('named_unmatched'), 'fm', (t.get('first_official_miss') or {}).get('ticker'), t.get('first_miss_note'))
