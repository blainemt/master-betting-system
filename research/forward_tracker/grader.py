"""Forward tracker grader: join logged pre-tip legs to Kalshi settlement results and write a segment report.

Results source: Kalshi public market `result` (same read-only source as scripts/alt_parlay_build.py --grade), fetched per event
and cached append-only in results.jsonl (settled yes/no only). One graded row per leg = its LAST pre-tip snapshot
(closest to tip, i.e. the price we could actually have taken latest); the first snapshot's ask is kept for drift.
Per-contract P&L at the logged ask after the exact Kalshi taker fee: win -> 1-ask-fee, loss -> -ask-fee.
CIs: game-clustered bootstrap (resample games with replacement, 2000 draws, seed 20261203); no CI under 5 games; small-sample flag n<30 or games<10.
Bootstrap CIs are DEGENERATE when a segment has 0 misses or <5 games containing a miss (every resample is a win), so they are replaced by
"n/a (too few misses)" (and "n/a (too few hits)" for the mirror case). The 'edge' judgement uses a conservative game-level bound instead:
Jeffreys Beta(0.5,0.5) 95% interval on the game-level hit share (k = hit*games, N = games), minus the mean ask (and mean fee for EV).
'real' = conservative bound excludes zero AND not SMALL. Dec 2 seed rows (src import*) are a selected post-slate import, tagged SEED.

Usage: python3 research/forward_tracker/grader.py [--logs log.jsonl,seed_2026-12-02.jsonl] [--no-fetch] [--tag YYYY-MM-DD]"""
import argparse, collections, csv, gc, json, random, sys
from datetime import datetime, timezone
from pathlib import Path
import ft_common as C
from ft_common import PT

RES = C.HERE / 'results.jsonl'
MIN_MISS_GAMES = 5  # bootstrap CI shown only with >=5 games containing a miss (and a win); Blindspots 2026-12-03: 3-4 missed games still gave a CI excluding zero where the exact bound did not
SEGS = ['all', 'sport', 'market', 'side', 'price_band', 'model_band', 'floor', 'model_floor', 'qualified', 'gap8', 'sport_market_side', 'src_kind']


def band(x, cuts=(0.5, 0.6, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95)):
    if x is None: return 'na'
    lo = 0.0
    for c in cuts:
        if x < c: return f'{lo:.2f}-{c:.2f}'
        lo = c
    return f'{lo:.2f}+'


def fetch_results(events, cache, want):
    new = []
    for e in sorted(events):
        try: ms = C.kalshi_markets(event=e, status=None)
        except Exception as ex: print(f'[warn] {e}: {ex}'); continue
        for m in ms:
            if m['ticker'] in cache or m['ticker'] not in want: continue
            if m.get('status') not in ('finalized', 'settled', 'determined'): continue
            if m.get('result') in ('yes', 'no'):
                r = dict(ticker=m['ticker'], result=m['result'], status=m['status'], settled=m.get('settlement_ts') or m.get('close_time'),
                         fetched_at=datetime.now(PT).isoformat(timespec='seconds'))
            elif m.get('result') == 'scalar':
                # BUG-018: Kalshi scalar = void (Results & Grading rule, same as leg_grades). Stored once as final so it is
                # never pending again and never re-fetched; kalshi_status keeps Kalshi's own status.
                # BUG-019: scalar is NOT a refund. Kalshi settles DNP props at a fair price (settlement_value_dollars, 0..1 for YES);
                # keep it so P&L can value the leg (status stays 'void' = excluded from hit-rate denominators, for reader back-compat).
                r = dict(ticker=m['ticker'], result='scalar', status='void', kalshi_status=m['status'], settled=m.get('settlement_ts') or m.get('close_time'),
                         settle_kind='scalar_fair_price', settlement_value=C.f2(m.get('settlement_value_dollars')),
                         expiration_value=m.get('expiration_value'), fetched_at=datetime.now(PT).isoformat(timespec='seconds'))
            else:
                continue
            cache[m['ticker']] = r; new.append(r)
    # BUG-048: the Dec 15 restore left results.jsonl ending on a complete row but without its newline (size 2,859,008 = 698 x 4096).
    # Appending straight away would glue the first new row onto that last row, and both would be lost to readers.
    # CoS-054: locked, newline-terminated, rollback-on-failed-write append (the leading-newline guard is kept inside).
    if C.append_jsonl_locked(RES, new, always_open=True):
        print(f'fetch_results: {RES} ended without a newline; started a new line before appending', file=sys.stderr)
    return len(new)


def jeffreys(k, n, alpha=0.05):
    """Beta(0.5,0.5) posterior two-sided (1-alpha) interval for k successes in n trials (k may be fractional)."""
    try:
        from scipy.stats import beta
        return float(beta.ppf(alpha / 2, k + 0.5, n - k + 0.5)), float(beta.ppf(1 - alpha / 2, k + 0.5, n - k + 0.5))
    except ImportError:
        import math
        def inc(x, a, b):  # regularized incomplete beta, Lentz continued fraction
            if x <= 0: return 0.0
            if x >= 1: return 1.0
            if x > (a + 1) / (a + b + 2): return 1 - inc(1 - x, b, a)
            lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
            front = math.exp(lbeta + a * math.log(x) + b * math.log(1 - x)) / a
            f, c, d = 1.0, 1.0, 0.0
            for i in range(200):
                m = i // 2
                num = 1.0 if i == 0 else (m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)) if i % 2 == 0 else -((a + m) * (a + b + m) * x) / ((a + 2 * m) * (a + 2 * m + 1)))
                d = 1 + num * d; d = 1 / (d if abs(d) > 1e-30 else 1e-30)
                c = 1 + num / c; c = c if abs(c) > 1e-30 else 1e-30
                f *= c * d
                if abs(1 - c * d) < 1e-12: break
            return front * (f - 1)
        def ppf(q, a, b):
            lo, hi = 0.0, 1.0
            for _ in range(60):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if inc(mid, a, b) < q else (lo, mid)
            return (lo + hi) / 2
        return ppf(alpha / 2, k + 0.5, n - k + 0.5), ppf(1 - alpha / 2, k + 0.5, n - k + 0.5)


def is_void(res):
    """A cached results.jsonl row that is a final void (Kalshi scalar)."""
    return bool(res) and (res.get('status') == 'void' or res.get('result') == 'scalar')


SV = C.HERE / 'results_scalar_sv.jsonl'  # BUG-019 sidecar: settlement_value for scalar rows cached before BUG-019 (results.jsonl stays one row per ticker)


def backfill_scalar_sv(cache, fetch=True):
    """Merge sidecar settlement values into cached scalar rows; fetch (GET /markets/<ticker>) any still missing. Returns n fetched."""
    side = {r['ticker']: r for r in C.read_jsonl(SV)} if SV.exists() else {}
    new = []
    for t, r in cache.items():
        if not is_void(r) or r.get('settlement_value') is not None: continue
        if t not in side and fetch:
            try: m = C.J(f'{C.KALSHI}/markets/{t}').get('market') or {}
            except Exception as ex: print(f'[warn] sv {t}: {ex}'); continue
            if m.get('result') != 'scalar' or C.f2(m.get('settlement_value_dollars')) is None: continue
            side[t] = dict(ticker=t, settlement_value=C.f2(m.get('settlement_value_dollars')), expiration_value=m.get('expiration_value'),
                           fetched_at=datetime.now(PT).isoformat(timespec='seconds')); new.append(side[t])
        if t in side:
            cache[t] = dict(r, settle_kind='scalar_fair_price', settlement_value=side[t]['settlement_value'], expiration_value=side[t].get('expiration_value'))
    if new:
        C.append_jsonl_locked(SV, new)  # CoS-054: locked newline-safe append
    return len(new)


def void_pnl(r, res):
    """P&L per contract of a scalar (DNP fair-price) leg: side value - ask - fee; None if the settlement value is unknown."""
    sv = res.get('settlement_value')
    if sv is None: return None
    val = sv if r['side'] == 'yes' else 1 - sv
    return val - r['ask'] - (r.get('fee') or C.fee(r['ask']))


def stats(rows, B=2000, seed=20261203):
    n = len(rows); games = sorted({r['gkey'] for r in rows})
    s = dict(n=n, games=len(games), hit=sum(r['y'] for r in rows) / n, model_p=sum(r['model_p'] for r in rows) / n,
             cal_p=(sum(r['cal_p'] for r in rows if r['cal_p'] is not None) / max(1, sum(r['cal_p'] is not None for r in rows))),
             ask=sum(r['ask'] for r in rows) / n, pnl=sum(r['pnl'] for r in rows) / n,
             roi=sum(r['pnl'] for r in rows) / sum(r['ask'] + r['fee'] for r in rows))
    s['hit_minus_ask'] = s['hit'] - s['ask']; s['hit_minus_model'] = s['hit'] - s['model_p']
    s['small'] = n < 30 or len(games) < 10
    s['seed_frac'] = sum(r['src_kind'] == 'seed_import' for r in rows) / n
    s['seed'] = 'SEED' if s['seed_frac'] == 1 else ('SEED-MIX' if s['seed_frac'] > 0 else '')
    by = collections.defaultdict(list)
    for r in rows: by[r['gkey']].append(r)
    s['miss_games'] = sum(any(r['y'] == 0 for r in g) for g in by.values())
    s['hit_games'] = sum(any(r['y'] == 1 for r in g) for g in by.values())
    s['misses'] = sum(1 - r['y'] for r in rows)
    # conservative game-level Jeffreys bound (effective sample = number of games)
    lo, hi = jeffreys(s['hit'] * len(games), len(games))
    mfee = sum(r['fee'] for r in rows) / n
    s['cons_hit_lo'] = lo; s['cons_hit_hi'] = hi
    s['cons_lo_hit_minus_ask'] = lo - s['ask']; s['cons_hi_hit_minus_ask'] = hi - s['ask']
    s['cons_lo_pnl'] = lo - s['ask'] - mfee; s['cons_hi_pnl'] = hi - s['ask'] - mfee
    s['edge'] = 'pos' if s['cons_lo_hit_minus_ask'] > 0 else ('neg' if s['cons_hi_hit_minus_ask'] < 0 else 'none')
    s['real'] = s['edge'] != 'none' and not s['small']
    if len(games) < 5: s['ci_note'] = '<5 games'
    elif s['misses'] == 0 or s['miss_games'] < MIN_MISS_GAMES: s['ci_note'] = 'too few misses'
    elif s['hit_games'] < MIN_MISS_GAMES: s['ci_note'] = 'too few hits'
    else:
        rng = random.Random(seed); hm, pn, hmm = [], [], []
        for _ in range(B):
            smp = [r for g in (rng.choice(games) for _ in games) for r in by[g]]
            k = len(smp)
            h = sum(r['y'] for r in smp) / k
            hm.append(h - sum(r['ask'] for r in smp) / k); hmm.append(h - sum(r['model_p'] for r in smp) / k); pn.append(sum(r['pnl'] for r in smp) / k)
        q = lambda v: (sorted(v)[int(0.025 * B)], sorted(v)[int(0.975 * B) - 1])
        s['pnl_ci'] = q(pn); s['hit_minus_ask_ci'] = q(hm); s['hit_minus_model_ci'] = q(hmm)
    return s


KEEP = ('logged_at','tip','leg','ticker','event','side','ask','fee','sport','game_id',
        'model_p','cal_p','floor','model_floor','edge','market','src','gap8')

class Counted(list):
    def __init__(self, n):
        super().__init__()
        self.n = n
    def __len__(self):
        return self.n

def compact(r):
    return {k: (sys.intern(r[k]) if isinstance(r[k], str) else r[k]) for k in KEEP if k in r}

# Stream logs and retain only each leg's first and last pre-tip snapshot to limit memory.
def load_legs(names):
    legs = {}
    total = pre_count = seq = 0
    for f in names.split(','):
        p = Path(f) if Path(f).is_absolute() else C.HERE / f
        if not p.exists():
            continue
        with open(p) as fh:
            for ln in fh:
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    r = json.loads(ln)
                except ValueError:
                    continue
                total += 1
                if not datetime.fromisoformat(r['logged_at']) < datetime.fromisoformat(r['tip']):
                    continue
                pre_count += 1
                seq += 1
                key = sys.intern(r['leg']) if isinstance(r['leg'], str) else r['leg']
                t = r['logged_at']
                L = legs.get(key)
                if L is None:
                    c = compact(r)
                    legs[key] = {'first': c, 'last': c, 'n_snap': 1, '_f': seq}
                else:
                    L['n_snap'] += 1
                    if t < L['first']['logged_at']:
                        L['first'] = compact(r)
                        L['_f'] = seq
                    if t >= L['last']['logged_at']:
                        L['last'] = compact(r)
    ordered = sorted(legs.items(), key=lambda kv: (kv[1]['first']['logged_at'], kv[1]['_f']))
    del legs
    result = {}
    for key, L in ordered:
        del L['_f']
        result[key] = L
    del ordered
    gc.collect()
    return Counted(total), Counted(pre_count), result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--logs', default='log.jsonl,seed_2026-12-02.jsonl'); ap.add_argument('--no-fetch', action='store_true'); ap.add_argument('--tag')
    ap.add_argument('--out-dir', default=str(C.HERE))
    a = ap.parse_args()
    now = datetime.now(timezone.utc); tag = a.tag or now.astimezone(PT).strftime('%Y-%m-%d')
    logs, pre, legs = load_legs(a.logs)
    cache = {r['ticker']: r for r in C.read_jsonl(RES)}
    due = {L['last']['event'] for L in legs.values() if L['last']['ticker'] not in cache and datetime.fromisoformat(L['last']['tip']) < now}
    want = {L['last']['ticker'] for L in legs.values()}
    n_new = 0 if a.no_fetch else fetch_results(due, cache, want)
    n_sv = backfill_scalar_sv(cache, fetch=not a.no_fetch)
    G, pending, voids = [], 0, []
    for leg, L in legs.items():
        r = dict(L['last']); res = cache.get(r['ticker'])
        if not res: pending += 1; continue
        if is_void(res):  # BUG-018: void legs are final, excluded from every hit-rate / calibration denominator
            r['void_pnl'] = void_pnl(r, res); voids.append(r); continue
        y = int(res['result'] == r['side']); fe = r.get('fee') or C.fee(r['ask'])
        r.update(y=y, fee=fe, pnl=(1 - r['ask'] - fe) if y else (-r['ask'] - fe), first_ask=L['first']['ask'], n_snap=L['n_snap'],
                 gkey=f"{r['sport']}:{r['game_id']}", price_band=band(r['ask']), model_band=band(r['model_p']),
                 qualified='qualified' if (r.get('floor') in ('75', '80') and (r.get('edge') or -1) >= 0.01) else 'not_qualified',
                 sport_market_side=f"{r['sport']}|{r['market']}|{r['side']}", src_kind='seed_import' if str(r.get('src', '')).startswith('import') else r.get('src'),
                 gap8='gap8' if r.get('gap8') else 'no_gap8', all='all')
        G.append(r)
    seg_rows = []
    for seg in SEGS:
        grp = collections.defaultdict(list)
        for r in G: grp[str(r.get(seg))].append(r)
        for k, rs in sorted(grp.items()):
            s = stats(rs); s.update(segment=seg, value=k); seg_rows.append(s)
    od = Path(a.out_dir)
    for s in seg_rows:  # never leave a degenerate / missing interval: say why
        for c in ('hit_minus_ask_ci', 'hit_minus_model_ci', 'pnl_ci'):
            if c not in s: s[c] = f"n/a ({s['ci_note']})"
    seed_legs = [r for r in G if r['src_kind'] == 'seed_import']
    seed_note = (f"{len(seed_legs)} legs / {len({r['gkey'] for r in seed_legs})} games of the graded rows are the Dec 2 seed import (Bet Placer's pre-tip pools, YES only, pre-filtered) "
                 "- a SELECTED post-slate seed, NOT a prospective test. Segments tagged SEED (all seed) / SEED-MIX (partly seed); only non-seed rows are prospective.")
    fields = ['segment', 'value', 'n', 'games', 'small', 'hit', 'model_p', 'cal_p', 'ask', 'hit_minus_ask', 'hit_minus_ask_ci', 'hit_minus_model', 'hit_minus_model_ci', 'pnl', 'pnl_ci', 'roi',
              'misses', 'miss_games', 'ci_note', 'cons_lo_hit_minus_ask', 'cons_hi_hit_minus_ask', 'cons_lo_pnl', 'edge', 'real', 'seed', 'seed_frac']
    fmt = lambda v: round(v, 4) if isinstance(v, float) else (f'[{v[0]:.4f},{v[1]:.4f}]' if isinstance(v, (tuple, list)) else v)
    with open(od / f'report_{tag}.csv', 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction='ignore'); w.writeheader()
        for s in seg_rows: w.writerow({k: fmt(v) for k, v in s.items()})
    void_by_sport = dict(sorted(collections.Counter(str(v.get('sport')) for v in voids).items()))
    vp = [v['void_pnl'] for v in voids if v['void_pnl'] is not None]
    pnl_graded = sum(r['pnl'] for r in G)
    void_pnl_summary = dict(void_with_sv=len(vp), void_missing_sv=len(voids) - len(vp), void_pnl_total=round(sum(vp), 4),
                            void_pnl_per_leg=round(sum(vp) / len(vp), 4) if vp else None, pnl_total_graded=round(pnl_graded, 4),
                            pnl_total_incl_void=round(pnl_graded + sum(vp), 4), sv_fetched_now=n_sv)
    summary = dict(generated_at=now.astimezone(PT).isoformat(timespec='seconds'), logs=a.logs, rows_logged=len(logs), rows_pretip=len(pre), legs=len(legs),
                   graded=len(G), pending=pending, void=len(voids), void_by_sport=void_by_sport, results_fetched_now=n_new, seed_note=seed_note, seed_legs=len(seed_legs),
                   seed_games=len({r['gkey'] for r in seed_legs}), **void_pnl_summary, real_segments=[f"{s['segment']}={s['value']}" for s in seg_rows if s['real']], segments=seg_rows)
    (od / f'report_{tag}.json').write_text(json.dumps(summary, separators=(',', ':'), default=list))
    f = lambda x: '' if x is None else f'{x:+.3f}' if isinstance(x, float) else str(x)
    ci = lambda s, k: f"[{s[k][0]:+.3f}, {s[k][1]:+.3f}]" if not isinstance(s[k], str) else s[k]
    md = [f'# Forward tracker report {tag}', '',
          f"> **SEED WARNING:** {seed_note}", '',
          f"Generated {summary['generated_at']} (PT). Logs: {a.logs}. Rows logged {len(logs)} (pre-tip {len(pre)}), unique legs {len(legs)}, graded {len(G)}, pending {pending}, void {len(voids)}{(' (' + ', '.join(f'{k} {v}' for k, v in void_by_sport.items()) + ')') if voids else ''}. "
          "Void = Kalshi result 'scalar' (final): a DNP fair-price settle, NOT a refund. Voids are excluded from hit-rate and calibration denominators, "
          f"but they carry P&L at (side settlement value - ask - fee): {len(vp)} valued legs, total {sum(vp):+.2f} per contract ({len(voids) - len(vp)} missing value). "
          f"P&L total per contract: graded {pnl_graded:+.2f}, incl. scalar legs {pnl_graded + sum(vp):+.2f}.",
          'Each leg graded once at its last pre-tip snapshot. P&L per $1-payout contract at the logged ask after the Kalshi taker fee. '
          'Bootstrap CIs: game-clustered, 95%; shown as "n/a (too few misses)" when a segment has 0 misses or <5 games with a miss (degenerate), "n/a (<5 games)" under 5 games. '
          '**Cons. lo/hi** = conservative game-level Jeffreys Beta(0.5,0.5) 95% bound on hit share (effective n = games) minus mean ask; **edge** = pos/neg only if that bound excludes zero; '
          '**REAL** = edge pos/neg AND not SMALL. **SMALL** = n<30 or games<10. Overlapping rungs on one player/game are correlated; trust the game count, not n.', '',
          '| segment | value | n | games | misses (games) | hit | mean model p | mean cal p | mean ask | hit-ask [bootstrap CI] | cons. hit-ask [lo, hi] | edge | hit-model [CI] | EV/contract after fee [CI] | cons. EV lo | ROI | flag |', '|' + '---|' * 17]
    for s in seg_rows:
        flag = ' '.join(x for x in ('REAL' if s['real'] else '', 'SMALL' if s['small'] else '', s['seed']) if x)
        md.append(f"| {s['segment']} | {s['value']} | {s['n']} | {s['games']} | {s['misses']} ({s['miss_games']}) | {s['hit']:.3f} | {s['model_p']:.3f} | {s['cal_p']:.3f} | {s['ask']:.3f} | {f(s['hit_minus_ask'])} {ci(s,'hit_minus_ask_ci')} | [{s['cons_lo_hit_minus_ask']:+.3f}, {s['cons_hi_hit_minus_ask']:+.3f}] | {s['edge']} | {f(s['hit_minus_model'])} {ci(s,'hit_minus_model_ci')} | {f(s['pnl'])} {ci(s,'pnl_ci')} | {f(s['cons_lo_pnl'])} | {s['roi']:+.1%} | {flag} |")
    if not G: md.append('\nNothing gradable yet (no settled legs).')
    (od / f'report_{tag}.md').write_text('\n'.join(md) + '\n')
    print(json.dumps({k: v for k, v in summary.items() if k not in ('segments', 'seed_note')}))
    for s in seg_rows:
        if s['segment'] in ('all', 'sport', 'floor', 'qualified', 'side'):
            print(f"{s['segment']:>10} {s['value']:<14} n={s['n']:<4} g={s['games']:<3} hit={s['hit']:.3f} model={s['model_p']:.3f} ask={s['ask']:.3f} ev={s['pnl']:+.3f} ci={s['pnl_ci']} cons_lo={s['cons_lo_hit_minus_ask']:+.3f} edge={s['edge']} {'REAL' if s['real'] else ''} {'SMALL' if s['small'] else ''} {s['seed']}")


if __name__ == '__main__':
    main()
