#!/usr/bin/env python3
"""Forward-only alt-line coefficient scorer, sample ids altcoef_fwd_dec9_A1..A4 (paper only).

Spec: PREREG_A1.md .. PREREG_A4.md in this folder.  Read-only on research/forward_tracker/{log,results}.jsonl, data/raw/*
(cached files, via engine/matchup_feed.py and the NHL schedule json), data/predictions/nba_*.json and the frozen term
params (data/iteration/matchup_terms_v1.json, sha pinned below).  No DB is opened, nothing is written outside this
folder and research/codex_manager/look_ledger/altcoef_fwd_dec9_<factor>*.

Modes (default --status):
  --status            counts only; never reads an outcome value
  --register A2       freeze the sample manifest (no outcome values read) -> look_ledger/altcoef_fwd_dec9_A2.jsonl
                      (+ .manifest.json); commit those files, then
  --score A2          refuses unless prereg committed+unmodified, look registered+committed, gate >= 150 settled legs.
"""
import argparse, datetime as dt, gzip, hashlib, json, math, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
LOG = os.path.join(ROOT, 'research/forward_tracker/log.jsonl')
RESULTS = os.path.join(ROOT, 'research/forward_tracker/results.jsonl')
LEDGER_DIR = os.path.join(ROOT, 'research/codex_manager/look_ledger')
PRED_DIR = os.path.join(ROOT, 'data/predictions')
NHL_SCHED_DIR = os.path.join(ROOT, 'data/raw/nhl_v2/schedule')
PT = dt.timezone(dt.timedelta(hours=-8))           # Dec 2026 is PST (no DST)
ET = dt.timezone(dt.timedelta(hours=-5))           # NHL schedule dates are US/Eastern (EST in Dec)
START = dt.datetime(2026, 12, 9, 0, 0, tzinfo=PT)  # games tipping on/after this
CUTOFF = dt.datetime(2026, 12, 10, 14, 0, tzinfo=PT)  # prospective = tip >= this (prereg commit precedes it)
MIN_LEGS = 150
MIN_GAMES = 30
MIN_DATES = 3
BOOT = 4000
SEED = 20261210
PARAMS_SHA = 'daa592970081974b4f43f196dcb1e91d76e4125afcf7eccb20d6e46aaa9a7710'  # canonical json sha of matchup_terms_v1.json
SPORTS = ('ncaab', 'nba', 'nhl')
# factor -> sport -> frozen term name. None/empty = no frozen candidate and no as-of source => not computable.
FACTORS = {
    'A1': {'name': 'coaching', 'terms': {}},
    'A2': {'name': 'back-to-back fatigue', 'terms': {'nba': 'nba_b2b', 'nhl': 'nhl_b2b_side'}},
    'A3': {'name': 'hot streak f_ewm3', 'terms': {'nba': 'nba_form_ewm3'}},
    'A4': {'name': 'matchup', 'terms': {}},
}
FAMILY = {('A2', 'nba'): 'nba|player_prop_alt|b2b_fatigue', ('A2', 'nhl'): 'nhl|player_points_alt|b2b_fatigue',
          ('A3', 'nba'): 'nba|player_prop_alt|hot_streak_ewm3'}
SIDES = ('yes', 'no')
STAT_MARKET = {'player_points': 'PROP:player_points', 'player_rebounds': 'PROP:player_rebounds',
               'player_assists': 'PROP:player_assists', 'player_threes': 'PROP:player_threes'}


# ---------------------------------------------------------------- generic helpers
def sha256_file(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()

def sample_id(f):
    return f'altcoef_fwd_dec9_{f}'

def ledger_path(f):
    return os.path.join(LEDGER_DIR, f'altcoef_fwd_dec9_{f}.jsonl')

def manifest_path(f):
    return os.path.join(LEDGER_DIR, f'altcoef_fwd_dec9_{f}.manifest.json')

def prereg_path(f):
    return os.path.join(HERE, f'PREREG_{f}.md')

def git(*a):
    return subprocess.run(['git', '-C', ROOT, *a], capture_output=True, text=True)

def git_committed_clean(path):
    """(ok, reason): tracked, last commit exists, and the working file equals HEAD."""
    rel = os.path.relpath(path, ROOT)
    if not os.path.exists(path): return False, 'missing'
    if git('ls-files', '--error-unmatch', rel).returncode != 0: return False, 'not tracked'
    if git('diff', '--quiet', 'HEAD', '--', rel).returncode != 0: return False, 'modified since last commit'
    if git('log', '-1', '--format=%H', '--', rel).stdout.strip() == '': return False, 'no commit'
    return True, 'ok'

def commit_time(path):
    rel = os.path.relpath(path, ROOT)
    s = git('log', '-1', '--format=%cI', '--', rel).stdout.strip()
    return dt.datetime.fromisoformat(s) if s else None

def pt_date(t):
    return t.astimezone(PT).strftime('%Y-%m-%d')

def parse(ts):
    return dt.datetime.fromisoformat(ts)

def segment(tip):
    if tip >= CUTOFF: return 'prospective'
    return 'dec9' if pt_date(tip) == '2026-12-09' else 'dec10_precutoff'


# ---------------------------------------------------------------- sample (log.jsonl; no outcomes)
def load_legs(log_path=LOG, start=START):
    """LAST pre-tip snapshot (logged_at < tip) per (ticker, side); real as-of ask; sports ncaab/nba/nhl; tip >= start."""
    last = {}
    with open(log_path) as fh:
        for line in fh:
            if '"tip"' not in line: continue
            try: r = json.loads(line)
            except ValueError: continue
            if r.get('sport') not in SPORTS: continue
            try:
                tip = parse(r['tip']); la = parse(r['logged_at'])
            except Exception: continue
            if tip < start or la >= tip: continue
            ask = r.get('ask')
            if ask is None or not (0.0 < float(ask) < 1.0): continue
            key = (r['ticker'], r['side'])
            prev = last.get(key)
            if prev is None or parse(prev['logged_at']) <= la: last[key] = r
    return last

def settled_set(results_path=RESULTS):
    """Tickers with a binary yes/no result. The result VALUE is deliberately not returned."""
    out = set()
    if not os.path.exists(results_path): return out
    for line in open(results_path):
        try: r = json.loads(line)
        except ValueError: continue
        if r.get('result') in ('yes', 'no'): out.add(r['ticker'])
    return out

def load_outcomes(tickers, results_path=RESULTS):
    """ONLY called after the gate + registration checks pass. Last binary row per ticker."""
    out = {}
    for line in open(results_path):
        try: r = json.loads(line)
        except ValueError: continue
        if r.get('ticker') in tickers and r.get('result') in ('yes', 'no'): out[r['ticker']] = r['result']
    return out

def leg_id(r):
    return f"{r['ticker']}:{r['side']}"


# ---------------------------------------------------------------- as-of features
class Features:
    """Lazy providers. Every value is computed from data dated strictly before the leg's game date."""
    def __init__(self, raw_root=None):
        self._nba = None; self._nhl = None; self._proj = None
        self.matchup_terms = None

    def terms(self):
        if self.matchup_terms is None:
            sys.path.insert(0, ROOT)
            from engine import matchup_terms
            P = matchup_terms._load()
            sha = hashlib.sha256(json.dumps(P, sort_keys=True).encode()).hexdigest() if P else None
            if sha != PARAMS_SHA: raise SystemExit(f'matchup_terms_v1.json changed (sha {sha}); frozen terms differ from prereg')
            self.matchup_terms = matchup_terms
        return self.matchup_terms

    # ---- NBA (engine/matchup_feed, read-only)
    def nba_logs(self):
        if self._nba is None:
            sys.path.insert(0, ROOT)
            from engine import matchup_feed
            self._mf = matchup_feed; self._nba = matchup_feed.get_logs()
        return self._nba

    def nba_features(self, r):
        lg = self.nba_logs(); eid = str(r['game_id'])
        ev = lg.events.get(eid)
        if not ev: return None, 'nba event not in schedule'
        team = r.get('team')
        if team not in (ev['home'], ev['away']): return None, 'team not in event'
        opp = ev['away'] if team == ev['home'] else ev['home']
        f = self._mf.features(r['player'], eid, STAT_MARKET.get(r['market'], r['market']), None, lg)
        return dict(b2b=lg.is_b2b(team, eid), opp_b2b=lg.is_b2b(opp, eid), f_ewm3=f.get('f_ewm3'), n_form=f.get('n_form'),
                    asof=ev['date']), None

    def nba_projection(self, r):
        """Model projected stat (PMF mean in the prediction file whose 'generated' equals the leg's model_generated)."""
        if self._proj is None:
            self._proj = {}
            for fn in sorted(os.listdir(PRED_DIR)):
                if not (fn.startswith('nba_2026-12-') and fn.endswith('.json')) or 'provenance' in fn: continue
                if fn[4:14] < '2026-12-08': continue
                try: d = json.load(open(os.path.join(PRED_DIR, fn)))
                except Exception: continue
                g = d.get('generated')
                if g and g not in self._proj:
                    self._proj[g] = {v['display']: v.get('markets', {}) for v in d.get('players', {}).values()}
        pl = self._proj.get(r.get('model_generated'))
        if not pl: return None
        m = pl.get(r['player'], {}).get(r['market'])
        return None if not m or m.get('mean') is None else float(m['mean'])

    # ---- NHL (schedule json; team played the previous ET calendar day)
    def nhl_games(self):
        if self._nhl is None:
            self._nhl = {}
            for fn in sorted(os.listdir(NHL_SCHED_DIR)):
                if not fn.endswith('.json'): continue
                try: d = json.load(open(os.path.join(NHL_SCHED_DIR, fn)))
                except Exception: continue
                for day in d.get('gameWeek', []):
                    for g in day.get('games', []):
                        if g.get('gameType') != 2 or g.get('gameScheduleState', 'OK') != 'OK': continue
                        for k in ('homeTeam', 'awayTeam'):
                            a = (g.get(k) or {}).get('abbrev')
                            if a: self._nhl.setdefault(day['date'], set()).add(a)
        return self._nhl

    def nhl_features(self, r, tip):
        sched = self.nhl_games(); gd = tip.astimezone(ET).strftime('%Y-%m-%d')
        prev = (dt.date.fromisoformat(gd) - dt.timedelta(days=1)).isoformat()
        if gd not in sched or prev not in sched: return None, 'nhl schedule missing for game date or previous day'
        team = r.get('team')
        if team not in sched[gd]: return None, 'team not on schedule that day'
        return dict(b2b=int(team in sched[prev]), asof=gd), None


def logit_clip(p, e=1e-4):
    p = min(1 - e, max(e, float(p))); return math.log(p / (1 - p))

def candidate(feat, factor, r, tip):
    """-> (dict(p_cand, p_iso), reason). p_iso = same frozen recalibration with the factor feature set to its neutral value."""
    sport = r['sport']; term = FACTORS[factor]['terms'].get(sport)
    if term is None: return None, 'no frozen candidate / as-of source for this sport'
    mp = r.get('model_p')
    if mp is None or not (0.0 < float(mp) < 1.0): return None, 'no model_p'
    mt = feat.terms(); side = 'over' if r['side'] == 'yes' else 'under'
    if sport == 'nba':
        f, why = feat.nba_features(r)
        if f is None: return None, why
        if factor == 'A2':
            if f['b2b'] is None or f['opp_b2b'] is None: return None, 'b2b unavailable'
            ctx = dict(b2b=f['b2b'], opp_b2b=f['opp_b2b']); neutral = dict(b2b=0, opp_b2b=0)
        else:
            ps = feat.nba_projection(r)
            if ps is None: return None, 'no projection file for model_generated'
            if f['f_ewm3'] is None: return None, 'needs >=3 prior box scores'
            ctx = dict(projected_stat=ps, f_ewm3=f['f_ewm3']); neutral = dict(projected_stat=ps, f_ewm3=ps)
    elif sport == 'nhl':
        f, why = feat.nhl_features(r, tip)
        if f is None: return None, why
        ctx = dict(b2b=f['b2b']); neutral = dict(b2b=0)
    else:
        return None, 'no frozen candidate'
    pc = mt.shadow(term, mp, side, ctx); pi = mt.shadow(term, mp, side, neutral)
    if pc is None or pi is None: return None, 'term returned None'
    return dict(p_cand=pc, p_iso=pi, term=term, asof=f['asof']), None


def build_sample(legs, settled, feat, factor):
    """Eligible rows for a factor (needs settled binary result *status* only). Returns (rows, reasons Counter-like dict)."""
    rows = []; why = {}
    for (tk, side), r in legs.items():
        tip = parse(r['tip'])
        if r['sport'] not in FACTORS[factor]['terms']:
            why['no frozen candidate for sport'] = why.get('no frozen candidate for sport', 0) + 1; continue
        if tk not in settled:
            why['not settled (yes/no)'] = why.get('not settled (yes/no)', 0) + 1; continue
        c, reason = candidate(feat, factor, r, tip)
        if c is None:
            why[reason] = why.get(reason, 0) + 1; continue
        rows.append(dict(id=leg_id(r), ticker=tk, side=side, sport=r['sport'], game=f"{r['sport']}:{r['game_id']}", tip=r['tip'],
                         seg=segment(tip), ask=float(r['ask']), fee=float(r.get('fee') or 0.0), model_p=float(r['model_p']),
                         p_cand=c['p_cand'], p_iso=c['p_iso'], term=c['term']))
    return rows, why


# ---------------------------------------------------------------- statistics
def ll(p, y, e=1e-4):
    p = min(1 - e, max(e, p)); return -(math.log(p) if y else math.log(1 - p))

def brier(p, y):
    return (p - (1.0 if y else 0.0)) ** 2

def clustered_ci(vals, games, B=BOOT, seed=SEED):
    """mean of vals, game-clustered percentile bootstrap 95% CI and two-sided p (leg-weighted mean per resample)."""
    import numpy as np
    vals = np.asarray(vals, float); games = np.asarray(games)
    u, inv = np.unique(games, return_inverse=True)
    s = np.bincount(inv, weights=vals); n = np.bincount(inv).astype(float)
    rng = np.random.default_rng(seed); G = len(u)
    idx = rng.integers(0, G, size=(B, G))
    m = s[idx].sum(1) / n[idx].sum(1)
    est = float(vals.mean())
    lo, hi = np.percentile(m, [2.5, 97.5])
    p = 2 * min((np.sum(m >= 0) + 1) / (B + 1), (np.sum(m <= 0) + 1) / (B + 1))
    return est, float(lo), float(hi), min(1.0, float(p))

def holm(pvals):
    """Holm step-down adjusted p-values for a list (None entries -> 1.0). Family size = len(pvals)."""
    p = [1.0 if x is None else x for x in pvals]; m = len(p)
    order = sorted(range(m), key=lambda i: p[i]); adj = [0.0] * m; run = 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (m - rank) * p[i])); adj[i] = run
    return adj

def test_stats(rows, y):
    """rows: eligible rows for ONE factor-side test; y: id->bool."""
    n = len(rows); games = [r['game'] for r in rows]
    yy = [y[r['id']] for r in rows]
    hit = sum(yy) / n; mask = sum(r['ask'] for r in rows) / n
    pnl = [(1 - r['ask'] - r['fee']) if v else (-r['ask'] - r['fee']) for r, v in zip(rows, yy)]
    stake = sum(r['ask'] + r['fee'] for r in rows)
    out = dict(n_legs=n, n_games=len(set(games)), hit=hit, mean_ask=mask, hit_minus_ask=hit - mask,
               roi_per_dollar=sum(pnl) / stake)
    hd = [(1.0 if v else 0.0) - r['ask'] for r, v in zip(rows, yy)]
    out['hit_minus_ask_ci'] = clustered_ci(hd, games)[:3]
    # ROI CI: ratio estimator via cluster bootstrap
    import numpy as np
    u, inv = np.unique(games, return_inverse=True)
    sp = np.bincount(inv, weights=pnl); ss = np.bincount(inv, weights=[r['ask'] + r['fee'] for r in rows])
    rng = np.random.default_rng(SEED); idx = rng.integers(0, len(u), size=(BOOT, len(u)))
    m = sp[idx].sum(1) / ss[idx].sum(1); out['roi_ci'] = (float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5)))
    for name, pk in (('vs_ask', None), ('vs_iso', 'p_iso')):
        for metric, fn in (('ll', ll), ('brier', brier)):
            d = [fn(r['p_cand'], v) - fn(r['ask'] if pk is None else r[pk], v) for r, v in zip(rows, yy)]
            est, lo, hi, p = clustered_ci(d, games)
            out[f'd_{metric}_{name}'] = dict(est=est, lo=lo, hi=hi, p=p)
    return out


# ---------------------------------------------------------------- orchestration
def counts(rows):
    out = {}
    for seg in ('dec9', 'dec10_precutoff', 'prospective'):
        for side in SIDES:
            rr = [r for r in rows if r['seg'] == seg and r['side'] == side]
            out[f'{seg}/{side}'] = dict(legs=len(rr), games=len({r['game'] for r in rr}))
    return out

def _dates(rr):
    return len({pt_date(parse(r['tip'])) for r in rr})

def side_gate(rr):
    return len(rr) >= MIN_LEGS and len({r['game'] for r in rr}) >= MIN_GAMES and _dates(rr) >= MIN_DATES

def gate_state(rows):
    """Gate is on the prospective segment only: >=150 legs, >=30 games, >=3 PT tip dates (factor total; each side tested only if it meets it alone)."""
    pr = [r for r in rows if r['seg'] == 'prospective']
    side_ok = {s: side_gate([r for r in pr if r['side'] == s]) for s in SIDES}
    return dict(prospective_legs=len(pr), prospective_games=len({r['game'] for r in pr}), prospective_dates=_dates(pr),
                side_ok=side_ok, factor_ok=side_gate(pr))

def manifest_hash(ids):
    return hashlib.sha256('\n'.join(sorted(ids)).encode()).hexdigest()

def need_msg(factor, rows, why, gs):
    c = counts(rows)
    return (f"NEEDS_FORWARD_DATA {sample_id(factor)} ({FACTORS[factor]['name']}): prospective settled eligible legs="
            f"{gs['prospective_legs']} games={gs['prospective_games']} (need >= {MIN_LEGS} legs, >= {MIN_GAMES} games, >= {MIN_DATES} PT tip dates; have {gs['prospective_dates']} dates); "
            f"dec9 retro legs={sum(c[f'dec9/{s}']['legs'] for s in SIDES)}; "
            f"per-side prospective legs yes={c['prospective/yes']['legs']} no={c['prospective/no']['legs']}; "
            f"ineligible reasons={why}")

def check_prereg(factor):
    ok, why = git_committed_clean(prereg_path(factor))
    return ok, why

def ledger_rows(factor):
    p = ledger_path(factor)
    return [json.loads(l) for l in open(p)] if os.path.exists(p) else []

def register(factor, feat, now=None, through=None, legs=None, settled=None):
    now = now or dt.datetime.now(PT)
    ok, why = check_prereg(factor)
    if not ok: print(f'REFUSE register {factor}: PREREG not committed/unmodified ({why})'); return 2
    if any(r.get('status') == 'REGISTERED' for r in ledger_rows(factor)):
        print(f'REFUSE register {factor}: already registered (one look per factor)'); return 2
    legs = legs if legs is not None else load_legs(); settled = settled if settled is not None else settled_set()
    rows, why = build_sample(legs, settled, feat, factor)
    through = through or (now.date() - dt.timedelta(days=1)).isoformat()
    rows = [r for r in rows if pt_date(parse(r['tip'])) <= through]
    gs = gate_state(rows)
    if not gs['factor_ok']: print(need_msg(factor, rows, why, gs)); return 3
    ids = [r['id'] for r in rows]
    entry = dict(status='REGISTERED', sample_id=sample_id(factor), factor=factor, families=sorted({FAMILY[(factor, s)] for s in FACTORS[factor]['terms']}),
                 registered_at=now.isoformat(), prereg_sha256=sha256_file(prereg_path(factor)), prereg_commit=git('log', '-1', '--format=%H', '--', os.path.relpath(prereg_path(factor), ROOT)).stdout.strip(),
                 through_tip_date_pt=through, n_legs=len(ids), n_games=len({r['game'] for r in rows}), manifest_sha256=manifest_hash(ids),
                 results_values_read=False, note='manifest frozen from settled STATUS only; outcome values not read at registration')
    json.dump(dict(manifest_sha256=entry['manifest_sha256'], ids=sorted(ids)), open(manifest_path(factor), 'w'))
    open(ledger_path(factor), 'a').write(json.dumps(entry) + '\n')
    print('REGISTERED', json.dumps(entry)); print('NEXT: git add + git commit --only the ledger and manifest files, then --score'); return 0

def score(factor, feat, legs=None, settled=None, results_path=RESULTS, require_git=True, now=None):
    ok, why = check_prereg(factor) if require_git else (True, 'skipped(test)')
    if not ok: print(f'REFUSE score {factor}: PREREG not committed/unmodified ({why})'); return 2
    L = ledger_rows(factor)
    reg = [r for r in L if r.get('status') == 'REGISTERED']
    if not reg: print(f'REFUSE score {factor}: look not registered in {os.path.relpath(ledger_path(factor), ROOT)}'); return 2
    if any(r.get('status') == 'SCORED' for r in L): print(f'REFUSE score {factor}: look already scored (one look per factor)'); return 2
    reg = reg[-1]
    if require_git:
        for p in (ledger_path(factor), manifest_path(factor)):
            g, w = git_committed_clean(p)
            if not g: print(f'REFUSE score {factor}: {os.path.basename(p)} not committed ({w}); register then commit BEFORE scoring'); return 2
        if reg['prereg_sha256'] != sha256_file(prereg_path(factor)): print('REFUSE: prereg changed since registration'); return 2
    man = json.load(open(manifest_path(factor)))
    if man['manifest_sha256'] != reg['manifest_sha256'] or manifest_hash(man['ids']) != reg['manifest_sha256']:
        print('REFUSE: manifest hash mismatch'); return 2
    if reg['n_legs'] < MIN_LEGS: print(f"NEEDS_FORWARD_DATA registered n_legs {reg['n_legs']} < {MIN_LEGS}"); return 3
    legs = legs if legs is not None else load_legs(); settled = settled if settled is not None else settled_set()
    rows, why = build_sample(legs, settled, feat, factor)
    ids = set(man['ids']); rows = [r for r in rows if r['id'] in ids]
    if len(rows) != len(ids): print(f'REFUSE: {len(ids) - len(rows)} manifest legs no longer eligible'); return 2
    y = {k: v == 'yes' for k, v in load_outcomes({r['ticker'] for r in rows}, results_path).items()}
    ymap = {r['id']: y[r['ticker']] == (r['side'] == 'yes') for r in rows}   # leg wins iff its side matches the market result
    tests = []
    for side in SIDES:
        for seg, name in (('prospective', 'prospective Dec10+ (clean test)'), ('retro', 'retro Dec9/Dec10-pre-cutoff (not preregistered in time)')):
            sel = [r for r in rows if r['side'] == side and (r['seg'] == 'prospective') == (seg == 'prospective')]
            if seg == 'retro' and not sel: continue
            if not sel: tests.append(dict(side=side, segment=seg, status='NO_LEGS')); continue
            t = test_stats(sel, ymap); t.update(side=side, segment=seg, label=name)
            if seg == 'prospective':
                t['status'] = 'SCORED' if side_gate(sel) else 'INSUFFICIENT_SIDE'
            else: t['status'] = 'DESCRIPTIVE'
            by_sport = {}
            for sp in sorted({r['sport'] for r in sel}):
                s2 = [r for r in sel if r['sport'] == sp]
                by_sport[sp] = dict(n_legs=len(s2), n_games=len({r['game'] for r in s2}))
            t['by_sport'] = by_sport; tests.append(t)
    pro = [t for t in tests if t['segment'] == 'prospective']
    ps = [t['d_ll_vs_ask']['p'] if t.get('status') == 'SCORED' else None for t in pro]
    adj = holm(ps + [None] * (8 - len(ps)))   # family size 8 across A1..A4 x {YES,NO}: this factor contributes <=2 tests, others untestable -> p=1
    for t, a in zip(pro, adj): t['holm_p_family8'] = a
    for t in tests:
        if t.get('status') != 'SCORED': continue
        d = t['d_ll_vs_ask']; di = t['d_ll_vs_iso']
        if t['holm_p_family8'] < 0.05 and d['hi'] < 0:
            t['verdict'] = 'PASS' if di['hi'] < 0 else 'MODEL_ONLY'   # MODEL_ONLY: frozen recalibration beats the ask but the factor adds nothing
        else:
            t['verdict'] = 'FAIL' if d['lo'] > 0 else 'INCONCLUSIVE'
    out = dict(status='SCORED', sample_id=sample_id(factor), factor=factor, scored_at=(now or dt.datetime.now(PT)).isoformat(),
               registered=reg, tests=tests)
    return out


def finish_score(factor, out):
    json.dump(out, open(os.path.join(HERE, f'RESULT_{factor}.json'), 'w'), indent=1, default=str)
    open(ledger_path(factor), 'a').write(json.dumps(dict(status='SCORED', sample_id=out['sample_id'], factor=factor, scored_at=out['scored_at'],
                                                         verdicts={f"{t['side']}": t.get('verdict', t.get('status')) for t in out['tests'] if t['segment'] == 'prospective'})) + '\n')
    print(json.dumps(out, indent=1, default=str))

def status(feat):
    legs = load_legs(); settled = settled_set()
    print(f'legs (last pre-tip, real ask, tip>=Dec9 PT): {len(legs)}; settled tickers: {len(settled)}')
    for f in FACTORS:
        rows, why = build_sample(legs, settled, feat, f)
        gs = gate_state(rows)
        print(need_msg(f, rows, why, gs) if not gs['factor_ok'] else f"GATE_MET {sample_id(f)} prospective legs={gs['prospective_legs']} games={gs['prospective_games']} side_ok={gs['side_ok']}")


def feature_check(feat):
    """Feature computability regardless of settlement (no outcome status or value is read)."""
    legs = load_legs(); allk = {k[0] for k in legs}
    for f in ('A2', 'A3'):
        rows, why = build_sample(legs, allk, feat, f)
        by = {}
        for r in rows: by[(r['sport'], r['seg'], r['side'])] = by.get((r['sport'], r['seg'], r['side']), 0) + 1
        print(f, 'computable legs:', dict(sorted(by.items())), '| ineligible:', why)

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('--status', action='store_true'); ap.add_argument('--features', action='store_true')
    ap.add_argument('--register'); ap.add_argument('--score'); ap.add_argument('--through')
    a = ap.parse_args(argv); feat = Features()
    if a.features: feature_check(feat); return 0
    if a.register: return register(a.register.upper(), feat, through=a.through)
    if a.score:
        f = a.score.upper(); out = score(f, feat)
        if isinstance(out, dict): finish_score(f, out); return 0
        return out
    status(feat); return 0

if __name__ == '__main__':
    sys.exit(main())
