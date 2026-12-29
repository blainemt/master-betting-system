#!/usr/bin/env python3
"""Exp 227 retro (IDEA-296, IDEA-297, V-296a, V-295c, V-295d, V-297a). Spec: exp227_SPEC_idea296_297.md (hash in exp227_SHA256.txt). PAPER, read-only, exploratory.
Imports exp225_drift_dose.py unchanged. Writes only exp227_* files (and exp227_data/nba_pdf/ cache from public GET).
  python3 exp227_idea296_297.py retro      -> exp227_results.json / exp227_results.md
Library use: exp227_idea296_addendum.py imports the tag/split functions."""
import os, sys, re, json, glob, datetime, collections, urllib.request, urllib.error, subprocess, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp225_drift_dose as X
L, M, F = X.L, X.M, X.F
ROOT = X.ROOT; PDF = os.path.join(H, 'exp227_data', 'nba_pdf'); M_START = 3621
ET = datetime.timedelta(hours=3)   # ET = PT + 3h in December
# ---------------- cell registry (m accounting) ----------------
class Reg:
    def __init__(s): s.n = 0; s.labels = []
    def count(s, label): s.n += 1; s.labels.append(label)
REG = Reg()
def C(label, items, reg=True):
    if reg: REG.count(label)
    c = X.cell(items) if items else dict(n=0); c['label'] = label; return c
def D(label, a, b, reg=True):
    if reg: REG.count(label)
    if not a or not b: return dict(label=label, n_a=len(a), n_b=len(b), diff=None)
    dd, dc = X.boot_diff([x['e'] for x in a], [x['game'] for x in a], [x['e'] for x in b], [x['game'] for x in b])
    return dict(label=label, n_a=len(a), n_b=len(b), games_a=len({x['game'] for x in a}), games_b=len({x['game'] for x in b}), diff_c=X.pp(dd), CI95_game_c=[X.pp(dc[0]), X.pp(dc[1])])
# ---------------- NBA official PDFs ----------------
STAT = ('Out', 'Doubtful', 'Questionable', 'Probable', 'Available')
def stamp_dt(date, st):
    m = re.match(r'(\d\d)_(\d\d)(AM|PM)', st); h = int(m.group(1)) % 12 + (12 if m.group(3) == 'PM' else 0)
    return datetime.datetime.strptime(date, '%Y-%m-%d') + datetime.timedelta(hours=h, minutes=int(m.group(2)))
def parse_pdf_text(txt):
    out = {}; date = tm = match = team = None
    for ln in txt.splitlines():
        if not ln.strip() or ln.strip().startswith(('Injury Report', 'Game Date', 'Page ')): continue
        s = ln
        m = re.match(r'\s*(\d\d/\d\d/\d{4})\s+', s)
        if m: date = m.group(1); s = s[m.end():]
        m = re.match(r'\s*(\d\d:\d\d \(ET\))\s+', s)
        if m: tm = m.group(1); s = s[m.end():]
        m = re.match(r'\s*([A-Z]{2,4}@[A-Z]{2,4})\s+', s)
        if m: match = m.group(1); s = s[m.end():]
        toks = [t for t in re.split(r'\s{2,}', s.strip()) if t]
        if not toks or match is None: continue
        key = (date, match)
        if 'NOT YET SUBMITTED' in toks:
            team = toks[0]; out.setdefault(key, {}).setdefault(team, None); continue
        pi = next((i for i, t in enumerate(toks) if ', ' in t and i + 1 < len(toks) and toks[i + 1] in STAT), None)
        if pi is None: continue
        if pi > 0: team = toks[0]
        if team is None: continue
        d = out.setdefault(key, {}); d[team] = d.get(team) or {}; d[team][toks[pi]] = toks[pi + 1]
    return out
_ED = None
def editions():
    global _ED
    if _ED is None:
        _ED = []; bad = 0
        for f in sorted(glob.glob(os.path.join(PDF, '*.pdf.txt'))):
            b = os.path.basename(f)[:-8]; date, st = b[:10], b[11:]
            txt = open(f, errors='ignore').read(); hm = re.search(r'Injury Report: (\d\d)/(\d\d)/(\d\d) (\d\d):(\d\d) (AM|PM)', txt)
            dt = stamp_dt(date, st)
            if hm:
                hh = int(hm.group(4)) % 12 + (12 if hm.group(6) == 'PM' else 0); h_dt = datetime.datetime(2000 + int(hm.group(3)), int(hm.group(1)), int(hm.group(2)), hh, int(hm.group(5)))
                if h_dt != dt: bad += 1; continue
            else: bad += 1; continue
            _ED.append((dt, parse_pdf_text(txt)))
        _ED.sort(key=lambda x: x[0]); editions.bad = bad
    return _ED
def refresh_editions(): 
    global _ED; _ED = None; return editions()
def fetch_day(date, retry_na=True):
    """plain public GET, 15-minute grid, ET stamps; retries earlier .na (403) stamps that are now in the past"""
    os.makedirs(PDF, exist_ok=True); nowet = datetime.datetime.utcnow() - datetime.timedelta(hours=5); n = 0
    for h in range(24):
        for mi in (0, 15, 30, 45):
            ap = 'AM' if h < 12 else 'PM'; st = f'{h % 12 or 12:02d}_{mi:02d}{ap}'; dt = stamp_dt(date, st)
            if dt > nowet: continue
            f = os.path.join(PDF, f'{date}_{st}.pdf')
            if os.path.exists(f + '.txt'): continue
            if os.path.exists(f + '.na') and not retry_na: continue
            try:
                b = urllib.request.urlopen(urllib.request.Request(f'https://ak-static.cms.nba.com/referee/injury/Injury-Report_{date}_{st}.pdf', headers={'User-Agent': 'Mozilla/5.0'}), timeout=20).read()
                open(f, 'wb').write(b); subprocess.run(['pdftotext', '-layout', f, f + '.txt'], check=True); n += 1
                if os.path.exists(f + '.na'): os.remove(f + '.na')
            except urllib.error.HTTPError as e: open(f + '.na', 'w').write(str(e.code))
            except Exception: pass
            time.sleep(0.05)
    return n
def et_of(iso): return datetime.datetime.fromisoformat(iso).astimezone(datetime.timezone.utc).replace(tzinfo=None) - datetime.timedelta(hours=5)
def state_at(game_date, matchup, t_et):
    """per team: latest posted edition <= t_et listing matchup with team submitted -> {player: status}"""
    st = {}
    for dt, rep in reversed(editions()):
        if dt > t_et: continue
        g = rep.get((game_date, matchup))
        if not g: continue
        for team, pl in g.items():
            if pl is not None and team not in st: st[team] = pl
    return st
def norm(s): return None if s in (None, 'Available') else s
def news_pdf(ticker, early_iso, late_iso):
    seg = M.gk(ticker); d = L.tkdate(ticker)
    if not d or len(seg) < 6: return 'UNC', {}
    gd = f'{d[5:7]}/{d[8:10]}/{d[:4]}'; away, home = seg[-6:-3], seg[-3:]
    s0 = state_at(gd, f'{away}@{home}', et_of(early_iso)); s1 = state_at(gd, f'{away}@{home}', et_of(late_iso))
    teams = [t for t in s0 if t in s1]
    if not teams: return 'UNC', dict(n_s0=len(s0), n_s1=len(s1))
    ch = []
    for t in teams:
        for p in set(s0[t]) | set(s1[t]):
            if norm(s0[t].get(p)) != norm(s1[t].get(p)): ch.append((t, p, s0[t].get(p), s1[t].get(p)))
    return ('NEWS' if ch else 'NO'), dict(changes=ch[:6], teams=teams)
# ---------------- tracker injury source ----------------
_TRK = None
def trk_index():
    global _TRK
    if _TRK is None:
        _TRK = collections.defaultdict(list)
        for l in open(os.path.join(ROOT, 'research', 'forward_tracker', 'log.jsonl')):
            if not l.strip(): continue
            try: r = json.loads(l)
            except Exception: continue
            if 'injury' not in r or not r.get('player') or not r.get('tip') or not r.get('logged_at'): continue
            lead = (X.ep(r['tip']) - X.ep(r['logged_at'])) / 3600.0
            if lead > 0: _TRK[(M.gk(r['ticker']), r['player'])].append((X.ep(r['logged_at']), lead, r['injury']))
    return _TRK
def game_players(): 
    g = collections.defaultdict(list)
    for (game, pl) in trk_index(): g[game].append(pl)
    return g
def clear(s): return None if s in (None, 'Not listed') else s
def news_trk(ticker, late_iso):
    game = M.gk(ticker); tl = X.ep(late_iso); n_cov = 0; ch = []
    for pl in game_players().get(game, []):
        rows = trk_index()[(game, pl)]; e = [r for r in rows if r[1] >= 8]; l = [r for r in rows if r[1] <= 3 and r[0] <= tl + 1e-6]
        if not e or not l: continue
        n_cov += 1; ie = min(e, key=lambda r: r[0])[2]; il = max(l, key=lambda r: r[0])[2]
        if clear(ie) != clear(il): ch.append((pl, ie, il))
    return ('UNC' if n_cov == 0 else ('NEWS' if ch else 'NO')), dict(n_players_covered=n_cov, changes=ch[:4])
def combine(sport, ticker, early_iso, late_iso):
    t = news_trk(ticker, late_iso)[0]; p = news_pdf(ticker, early_iso, late_iso)[0] if sport == 'nba' else 'N/A'
    srcs = [x for x in (p, t) if x in ('NEWS', 'NO')]
    comb = 'UNC' if not srcs else ('NEWS' if 'NEWS' in srcs else 'NO')
    return dict(pdf=p, trk=t, comb=comb)
# ---------------- items with split fields ----------------
def split_items(legs, ym):
    its = X.to_items(legs, ym); lk = {(g['ticker'], g['side']): g for g in legs}
    for x in its:
        g = lk[(x['ticker'], x['side'])]; e, l = g['early'], g['late']
        x['widened'] = round(100 * (l['ask'] - l['bid'])) - round(100 * (e['ask'] - e['bid'])) >= 2
        x['ask_moved'] = round(100 * e['ask']) - round(100 * l['ask']) >= 2
        x['ask_rose'] = round(100 * l['ask']) > round(100 * e['ask'])
        x['late_bid'] = l['bid']; x['early_iso'] = e['logged']; x['late_iso'] = l['logged']; x['sw_e'] = round(100 * (e['ask'] - e['bid'])); x['sw_l'] = round(100 * (l['ask'] - l['bid']))
    return its
def split_block(items, which, tag):
    """which = 'fade' or 'steam'; returns cells + diffs"""
    sel = (lambda x: x['drift'] <= -4) if which == 'fade' else (lambda x: x['drift'] >= 4); S = [x for x in items if sel(x) and 0.70 <= x['ask'] < 0.99]
    W = [x for x in S if x['widened']]; T = [x for x in S if not x['widened']]; A = [x for x in S if x['ask_moved']]; B = [x for x in S if not x['ask_moved']]
    out = {f'{which}_all': C(f'{tag} {which} all', S), f'{which}_WIDENED': C(f'{tag} {which} WIDENED', W), f'{which}_TIGHT': C(f'{tag} {which} TIGHT', T), f'{which}_ASKMOVED': C(f'{tag} {which} ASK-MOVED', A), f'{which}_BIDONLY': C(f'{tag} {which} BID-ONLY', B)}
    for a, b, an, bn in ((True, True, 'W+A', 'WIDENED&ASK-MOVED'),):
        pass
    for wn, wf in (('WIDENED', True), ('TIGHT', False)):
        for an, af in (('ASKMOVED', True), ('BIDONLY', False)): out[f'{which}_{wn}_{an}'] = C(f'{tag} {which} {wn}&{an}', [x for x in S if x['widened'] == wf and x['ask_moved'] == af])
    out[f'{which}_W_minus_T'] = D(f'{tag} {which} WIDENED-TIGHT', W, T); out[f'{which}_A_minus_B'] = D(f'{tag} {which} ASKMOVED-BIDONLY', A, B)
    out[f'{which}_spread_early_late_mean_c'] = [round(float(np.mean([x['sw_e'] for x in S])), 2), round(float(np.mean([x['sw_l'] for x in S])), 2)] if S else None
    out[f'{which}_n_ask_rose'] = sum(1 for x in S if x['ask_rose'])
    return out
def one_per_game(S, key):
    best = {}
    for x in sorted(S, key=key):
        best.setdefault(x['game'], x)
    return list(best.values())
def v295d(items):
    S = [x for x in items if x['drift'] >= 4 and 0.70 <= x['ask'] < 0.99]; N = []
    for x in S:
        a = 1 - x['late_bid']; y = 1 - x['y']; N.append(dict(x, y=y, ask=a, mid=1 - x['mid'], e=X.e_leg(y, a)))
    return C('V-295d NO on steamed at 1-late bid', N)
# ---------------- V-297a ----------------
def v297a(legs_by_tag):
    rows = [json.loads(l) for l in open(os.path.join(ROOT, 'data', 'real_kalshi_combos.jsonl')) if l.strip()]
    lg = [r for r in rows if r.get('row_type') == 'leg_grades' and str(r.get('ref_id', '')).startswith('dec08_')]
    res = dict(n_tickets=len(lg), tickets=sorted(r['tag'] for r in lg)); gtimes = {}
    for l in open(os.path.join(ROOT, 'research', 'forward_tracker', 'log.jsonl')):
        if not l.strip(): continue
        try: r = json.loads(l)
        except Exception: continue
        if r.get('sport') not in ('nba', 'nhl') or not r.get('tip') or not r.get('logged_at'): continue
        lead = (X.ep(r['tip']) - X.ep(r['logged_at'])) / 3600.0; g = M.gk(r['ticker'])
        if lead >= 8 and (g not in gtimes or lead > gtimes[g]['el']): gtimes.setdefault(g, {}).update(el=lead, e=r['logged_at'])
        if 0 < lead <= 3 and (g not in gtimes or 'll' not in gtimes[g] or lead < gtimes[g]['ll']): gtimes.setdefault(g, {}).update(ll=lead, l=r['logged_at'])
    cnt = collections.Counter(); misses = []; allnews = collections.Counter()
    for t in lg:
        for g in t['legs']:
            tk = g['market_ticker']; sp = 'nba' if tk.startswith('KXNBA') else ('nhl' if tk.startswith('KXNHL') else None)
            if sp is None: continue
            gt = gtimes.get(M.gk(tk), {})
            tag = combine(sp, tk, gt['e'], gt['l'])['comb'] if gt.get('e') and gt.get('l') else 'NOTIMES'
            allnews[(g['outcome'], tag)] += 1
            if g['outcome'] == 'miss': misses.append(dict(ticket=t['tag'], ticker=tk, side=g['side'], sport=sp, tag=tag, ask=g.get('side_ask'))); cnt[tag] += 1
    res['missed_nba_nhl_legs_by_tag'] = dict(cnt); res['missed_legs'] = misses
    res['all_nba_nhl_legs_outcome_x_tag'] = {f'{k[0]}|{k[1]}': v for k, v in allnews.items()}
    res['vassell'] = [m for m in misses if 'VASSELL' in m['ticker'].upper()]
    return res
# ---------------- retro ----------------
def retro():
    t0 = F.now_pt(); legs, st = X.all_legs(); win = [g for g in legs if X.RETRO[0] <= g['legdate'] <= X.RETRO[1]]; ym, nget = X.settle(legs)
    its = split_items(win, ym); out = dict(spec='exp227_spec', run_at=t0, window=X.RETRO, n_settled_primary=len([x for x in its if 0.70 <= x['ask'] < 0.99]))
    P = [x for x in its if 0.70 <= x['ask'] < 0.99]
    # IDEA-296
    out['IDEA296_fade'] = split_block(P, 'fade', 'IDEA-296 <=6c')
    out['IDEA296_emptiness'] = dict(n_primary=len(P), n_widened_all_primary=sum(1 for x in P if x['widened']), n_widened_faded=sum(1 for x in P if x['widened'] and x['drift'] <= -4), n_faded=sum(1 for x in P if x['drift'] <= -4),
                                    n_widened_steamed=sum(1 for x in P if x['widened'] and x['drift'] >= 4), n_steamed=sum(1 for x in P if x['drift'] >= 4), early_spread_cents_mean=round(float(np.mean([x['sw_e'] for x in P])), 2), late_spread_cents_mean=round(float(np.mean([x['sw_l'] for x in P])), 2))
    # sensitivity 10c
    X.WMAX = 0.10; legs10, _ = X.all_legs(); X.WMAX = 0.06; win10 = [g for g in legs10 if X.RETRO[0] <= g['legdate'] <= X.RETRO[1]]; ym10, _ = X.settle(legs10); its10 = split_items(win10, ym10); P10 = [x for x in its10 if 0.70 <= x['ask'] < 0.99]
    out['IDEA296_fade_sens10c'] = split_block(P10, 'fade', 'IDEA-296 SENS<=10c'); out['V296a_steam_sens10c'] = split_block(P10, 'steam', 'V-296a SENS<=10c')
    out['IDEA296_emptiness_10c'] = dict(n_primary=len(P10), n_widened_all=sum(1 for x in P10 if x['widened']), n_widened_faded=sum(1 for x in P10 if x['widened'] and x['drift'] <= -4), n_faded=sum(1 for x in P10 if x['drift'] <= -4), n_widened_steamed=sum(1 for x in P10 if x['widened'] and x['drift'] >= 4), n_steamed=sum(1 for x in P10 if x['drift'] >= 4))
    out['V296a_steam'] = split_block(P, 'steam', 'V-296a <=6c')
    # V-295c / V-295d
    F_ = [x for x in P if x['drift'] <= -4]; S_ = [x for x in P if x['drift'] >= 4]; Fl = [x for x in P if -2 < x['drift'] < 2]
    out['V295c'] = dict(faded_all=C('V-295c faded all legs (context)', F_), faded_one_per_game=C('V-295c faded one per game (most faded)', one_per_game(F_, lambda x: (x['drift'], x['ticker'], x['side']))),
                        steamed_one_per_game=C('V-295c steamed one per game (most steamed)', one_per_game(S_, lambda x: (-x['drift'], x['ticker'], x['side']))), flat_one_per_game=C('V-295c flat one per game (largest |d|)', one_per_game(Fl, lambda x: (-abs(x['drift']), x['ticker'], x['side']))))
    out['V295c']['top5_games_fade_legs'] = collections.Counter(x['game'] for x in F_).most_common(5)
    out['V295d'] = v295d(P)
    # IDEA-297
    NB = [x for x in P if x['sport'] in ('nba', 'nhl')]
    for x in NB: x.update(combine(x['sport'], x['ticker'], x['early_iso'], x['late_iso']))
    cov = {}
    for sp in ('nba', 'nhl', 'both'):
        S = [x for x in NB if sp == 'both' or x['sport'] == sp]
        for arm, f in (('faded', lambda x: x['drift'] <= -4), ('flat', lambda x: -2 < x['drift'] < 2), ('steamed_context', lambda x: x['drift'] >= 4)):
            A = [x for x in S if f(x)]; cov[f'{sp}_{arm}'] = dict(n=len(A), covered_comb=sum(1 for x in A if x['comb'] != 'UNC'), news=sum(1 for x in A if x['comb'] == 'NEWS'), no_news=sum(1 for x in A if x['comb'] == 'NO'),
                                                                   pdf_covered=sum(1 for x in A if x['pdf'] in ('NEWS', 'NO')), trk_covered=sum(1 for x in A if x['trk'] in ('NEWS', 'NO')), coverage_rate=round(sum(1 for x in A if x['comb'] != 'UNC') / max(1, len(A)), 3))
            if arm == 'steamed_context': continue
            for k in ('comb', 'pdf', 'trk'):
                if k != 'comb' and (sp == 'nhl'): continue
                nw = [x for x in A if x[k] == 'NEWS']; nn = [x for x in A if x[k] == 'NO']
                cov[f'{sp}_{arm}_{k}_NEWS'] = C(f'IDEA-297 {sp} {arm} {k} NEWS', nw, reg=(k == 'comb' or sp != 'both')); cov[f'{sp}_{arm}_{k}_NOnews'] = C(f'IDEA-297 {sp} {arm} {k} NO-NEWS', nn, reg=(k == 'comb' or sp != 'both'))
                if arm == 'faded' and k == 'comb': cov[f'{sp}_faded_NEWS_minus_NO'] = D(f'IDEA-297 {sp} faded NEWS-NO', nw, nn)
    out['IDEA297'] = cov
    eds = editions(); out['PDF_coverage'] = dict(editions_parsed=len(eds), editions_dropped_header_mismatch=getattr(editions, 'bad', 0), per_day={d: sum(1 for dt, _ in eds if dt.strftime('%Y-%m-%d') == d) for d in sorted({dt.strftime('%Y-%m-%d') for dt, _ in eds})},
                                                 nba_legs_primary=sum(1 for x in NB if x['sport'] == 'nba'), nba_legs_pdf_covered=sum(1 for x in NB if x['sport'] == 'nba' and x['pdf'] in ('NEWS', 'NO')), nba_games_unmatched_codes=sorted({M.gk(x['ticker']) for x in NB if x['sport'] == 'nba' and x['pdf'] == 'UNC'})[:20])
    out['V297a'] = v297a(None)
    out['m_accounting'] = dict(m_start=M_START, cells_added=REG.n, m_new=M_START + REG.n, labels=REG.labels)
    json.dump(out, open(os.path.join(H, 'exp227_results.json'), 'w'), indent=1, default=float); write_md(out); print(json.dumps({k: out[k] for k in ('IDEA296_emptiness', 'IDEA296_emptiness_10c', 'm_accounting')}, default=float)[:1500])
def cl(c):
    if not c or not c.get('n'): return 'n=0'
    return f"n {c['n']} games {c['n_games']} dates {c['date_min']}..{c['date_max']} n_days {c['n_days']} {'TOO SHORT' if c['n_days']<14 else ''} hit {c['hit']*100:.1f}% ask {c['late_ask']*100:.1f} e_ask {c['e_ask_c']:+.2f}c [{c['e_ask_CI95_game_c'][0]:+.2f}, {c['e_ask_CI95_game_c'][1]:+.2f}] e_vs_mid {c['e_vs_mid_pp']:+.2f}pp"
def dl(d): return f"{d['label']}: n_a {d.get('n_a')} n_b {d.get('n_b')} diff {d.get('diff_c')}c {d.get('CI95_game_c')}"
def write_md(o):
    t = [f"# Exp 227 results (run {o['run_at']}), Dec 3-8 retro, late ask >= 0.70, TOO SHORT (6 days), leads only", f"Spec exp227_SPEC_idea296_297.md (hash in exp227_SHA256.txt). m: {o['m_accounting']['m_start']} + {o['m_accounting']['cells_added']} = {o['m_accounting']['m_new']}", '']
    def walk(name, d):
        t.append(f'## {name}')
        for k, v in d.items():
            if isinstance(v, dict) and 'diff_c' in v or isinstance(v, dict) and 'diff' in v: t.append(f'- {k}: {dl(v)}')
            elif isinstance(v, dict) and 'n' in v and ('hit' in v or v['n'] == 0): t.append(f'- {k}: {cl(v)}')
            else: t.append(f'- {k}: {json.dumps(v, default=float)[:600]}')
    for k in ('IDEA296_emptiness', 'IDEA296_fade', 'IDEA296_emptiness_10c', 'IDEA296_fade_sens10c', 'V296a_steam', 'V296a_steam_sens10c', 'V295c', 'IDEA297', 'PDF_coverage'): walk(k, o[k])
    t += ['## V295d', cl(o['V295d']), '## V297a', json.dumps(o['V297a'], indent=1, default=float)]
    open(os.path.join(H, 'exp227_results.md'), 'w').write('\n'.join(t) + '\n')
if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'retro': retro()
    else: print(__doc__)
