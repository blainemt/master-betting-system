"""Pregame soft-floor plan. Read-only databases; bounded public NHL GET fallback; places nothing.
The shared selected-policy registry determines delivery eligibility. Legacy floor
and blend forecasts remain diagnostic. Marginal asks do not establish a combo price.
"""
import argparse, json, math, os, sqlite3, sys
from itertools import combinations
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from models import nba, nhl, nfl
from models.harness import nb_sf, norm_name
from engine import cal_blend, floor_cal, injury_gate, book_floor, matchup_terms
from engine.combo_haircut import haircut, MIN_TICK
import scripts.fit_cal_blend as fc
PT = ZoneInfo('America/Los_Angeles')
STATS = {'PROP:player_points': 'points', 'PROP:player_rebounds': 'rebounds', 'PROP:player_assists': 'assists', 'PROP:player_threes': 'threes'}
MIN_EMIN = 28.0      # Reaves rule: soft floors only for players with stable 28+ expected minutes
MAX_SPREAD = 10.5    # blowout rule: skip games with |spread| > 10.5 (minutes cut in blowouts)

# Single source of truth: models/nfl_served_p.py (also used by scripts/nfl_pool.py).
from models.nfl_served_p import NFL_FLOOR_HAIRCUT_DEFAULT, nfl_floor_haircut, nfl_haircut_flag, apply_nfl_haircut  # noqa: F401


def blocking_flags(flags):
    """Flags that veto stack eligibility. The NFL haircut note is informational."""
    return [f for f in (flags or []) if not str(f).startswith('nfl haircut')]


def registry_review(rows, now=None):
    """Final selected-population review; retains rejected comparator forecasts."""
    from research.calibration_registry.adapters import review
    return review(rows, 'daily_plan', now)

def ro(p): c = sqlite3.connect(f'file:{p}?mode=ro', uri=True); c.row_factory = sqlite3.Row; return c

def slate_events(c, date):
    d0 = datetime.fromisoformat(date).replace(tzinfo=PT); d1 = d0 + timedelta(days=1)
    return [dict(r) for r in c.execute('SELECT * FROM events WHERE start_utc>=? AND start_utc<? ORDER BY start_utc',
                                       (d0.astimezone(timezone.utc).isoformat(), d1.astimezone(timezone.utc).isoformat()))]

def spreads(c, ev_ids):
    """Latest sportsbook (non-Kalshi) home spread per event; Kalshi spread rows are alt ladders, not the main line."""
    out = {}
    for e in ev_ids:
        r = c.execute("SELECT line FROM quotes WHERE event_id=? AND market='SPREAD' AND selection='home' AND line IS NOT NULL AND book!='Kalshi' ORDER BY fetched_at DESC LIMIT 1", (e,)).fetchone()
        out[e] = r['line'] if r else None
    return out

def nhl_favorites(c, ev_ids):
    """Largest latest sportsbook moneyline implied probability; .75 is heavy favorite."""
    out={}
    for eid in ev_ids:
        rows=c.execute("SELECT selection,price FROM quotes WHERE event_id=? AND market='ML' AND book!='Kalshi' ORDER BY fetched_at DESC",(eid,)).fetchall()
        seen={}
        for r in rows:
            if r['selection'] in seen or r['price'] is None: continue
            price=float(r['price'])
            seen[r['selection']]=(-price/(100-price) if price<0 else 100/(price+100))
        out[eid]=max(seen.values()) if seen else None
    return out

def injuries(s):
    out = {}
    for r in s.execute("SELECT league,player,status,fetched_at FROM injury_snapshot ORDER BY fetched_at"):
        out[(r['league'],norm_name(r['player']))] = r['status']
    return out

def floor_trust():
    try: F = json.load(open(os.path.join(ROOT, 'data', 'iteration', 'floor_calibration_v1.json')))
    except OSError: return {}
    t = {}
    for stat, v in F.items():
        for k, f in v['floors'].items():
            for b, n, mp, hit in f['cal_new']: t[(stat, int(k), b)] = (n, mp, hit)
    return t

def trust_note(T, stat, k, p):
    best = None
    for (s, kk, b), v in T.items():
        lo, hi = map(float, b.split('-'))
        if s == stat and lo <= p < hi and (best is None or abs(kk - k) < abs(best[0] - k)): best = (kk, b, v)
    if not best: return 'no backtest bucket'
    kk, b, (n, mp, hit) = best
    return f'backtest {stat}>={kk} bucket {b}: n={n}, model {mp:.0%} → hit {hit:.0%}'

def list_a(date, now):
    c = ro(os.path.join(ROOT, 'data', 'master.db')); s = ro(os.path.join(ROOT, 'data', 'snapshots.db'))
    evs = [e for e in slate_events(c, date) if e['league'] in ('nba','nhl','nfl')]; ev_by = {e['event_id']: e for e in evs}
    book_index = book_floor.QuoteIndex.from_connections(c, s, ev_by)
    sp = spreads(c, list(ev_by)); injury = injury_gate.load(now); rt = nba.Runtime(); nt = nhl.Runtime(); T = floor_trust()
    latest = {}
    for r in s.execute(f"SELECT * FROM kalshi_ladder_snapshot WHERE league IN ('nba','nhl','nfl') AND player!='' AND event_id IN ({','.join('?' * len(ev_by)) or "''"}) ORDER BY fetched_at", list(ev_by)):
        latest[r['ticker']] = dict(r)
    nhl_events=[e for e in evs if e['league']=='nhl']
    favorites=nhl_favorites(c,[e['event_id'] for e in nhl_events])
    if nhl_events and not any(r['league']=='nhl' and r['market'].startswith('PROP:') for r in latest.values()):
        from engine.nhl_prop_supply import fetch
        for r in fetch(date,nhl_events,s)['rows']: latest[r['ticker']]=r
    nfl_rows,_=nfl.load(list(range(2020,2027)))
    nfl_by=defaultdict(list)
    for nr in nfl_rows: nfl_by[norm_name(nr['name'])].append(nr)
    rows = []
    for t, r in latest.items():
        stat = STATS.get(r['market']) if r['league']=='nba' else ({'PROP:player_shots_on_goal':'shots_on_goal'} if r['league']=='nhl' else {'PROP:player_receptions':'receptions'}).get(r['market'])
        if not stat or r['yes_ask'] is None: continue
        e = ev_by[r['event_id']]
        injury_fields = injury.fields(dict(r, start_utc=e['start_utc']))
        if injury_fields.get('injury_blocked'): continue
        if datetime.fromisoformat(e['start_utc']) <= now: continue  # pregame only
        k = int(math.floor(r['floor_strike'] or r['line']) + 1)  # Kalshi 'k+' rung: floor_strike k-0.5
        if r['league'] == 'nba':
            h = [x for x in rt.by.get(norm_name(r['player']), []) if x['start'] < e['start_utc']]
            prior = [x for hh in rt.by.values() for x in hh if x['date'] < e['start_utc'][:10]]
            minutes = sum(x['minutes'] for x in prior)
            league = {st:sum(x[st] for x in prior)/minutes for st in ('points','rebounds','assists','threes')} if minutes else rt.league
            f = nba.feats(h, league) if h else None
            if not f: continue
            mu=max(f[stat],.05); base_r=rt.coef['r'][stat]
            cur=sum(1 for x in h if x['date'] >= '2026-10-01')
        elif r['league']=='nfl':
            from scripts.fit_nfl_floor_diagnostic import reception_mean
            h=[x for x in nfl_by.get(norm_name(r['player']),[]) if x['ko']<datetime.fromisoformat(e['start_utc'])]
            if not h or h[-1]['pos'] not in ('WR','TE','RB'): continue
            row=dict(ko=datetime.fromisoformat(e['start_utc']),team=h[-1]['team'])
            # Require the player's latest team to match this slate, avoiding traded-player projections.
            if row['team'] not in (e['away_abbr'],e['home_abbr']): continue
            mu=reception_mean(row,h)
            if mu is None: continue
            f=dict(emin=0); base_r=1000000; cur=sum(x['season']==2026 for x in h)
        else:
            pid=nt.byname.get(norm_name(r['player'])) if nt.ok else None
            if pid is None: continue
            nf=nhl.feats(nt.by.get(pid,[]), e['start_utc'][:10])
            if nf['n']<3: continue
            f=dict(emin=nf['toi']); mu=nf['lam0']; base_r=1000000; cur=nf['n']
        calibrated=floor_cal.probability(r['league'],stat,k,mu)
        p_floor=calibrated if calibrated is not None else nb_sf(k-.5,mu,base_r)
        model_raw=floor_cal.probability(r['league'],stat,k,mu,raw=True)
        if model_raw is None: model_raw=nb_sf(k-.5,mu,base_r)
        p_v1=nb_sf(k-.5,mu,base_r)
        status=injury_fields.get('injury_status')
        flags = list(injury_fields.get('injury_flags', []))
        if not floor_cal.stack_eligible(r['league'],stat,k): flags.append('floor not stack-eligible')
        age = (now - datetime.fromisoformat(r['fetched_at'])).total_seconds() / 60
        if age > 90 or age < -5: flags.append(f'stale/invalid quote age {age:.0f} min')
        if f['emin'] < (16 if r['league']=='nhl' else 0 if r['league']=='nfl' else MIN_EMIN): flags.append(f"exp min {f['emin']:.1f} < {16 if r['league']=='nhl' else MIN_EMIN:g}")
        if status and status.lower() not in ('available', 'probable', 'active'): flags.append(f'injury: {status}')
        if r['league']!='nhl' and sp.get(r['event_id']) is not None and abs(sp[r['event_id']]) > MAX_SPREAD: flags.append(f"spread {sp[r['event_id']]:+g} (blowout risk)")
        if r['league']=='nhl' and favorites.get(r['event_id']) is not None and favorites[r['event_id']]>=.75: flags.append('moneyline implied >=.75 (blowout proxy)')
        if cur < 2: flags.append(f'only {cur} games this season in box history')
        bf=book_index.fields(r['league'], r['event_id'], r['player'], stat, k, e['start_utc'], min(now, datetime.fromisoformat(r['fetched_at'])).isoformat())
        bnb_cut,role_cut=book_floor.role_points_cut(r['league'],stat,bf['book_nb'],bf.get('book_nb_anchor'))   # MR-37 role-points cut (kill switch NBA_ROLE_PTS_CUT=0)
        p_live,p_source=book_floor.blended(p_floor,bnb_cut,date)
        pre_fix_p=book_floor.blended(p_floor,bf['book_nb'],date)[0] if role_cut else p_live
        extra={}
        if r['league']=='nfl':
            extra['model_pre_nfl_haircut']=p_live
            p_live,h=apply_nfl_haircut(p_live)
            if h and p_live is not None:
                flags.append(nfl_haircut_flag(h))
        rows.append(dict(player=r['player'], game=f"{e['away_abbr']}@{e['home_abbr']}", event_id=r['event_id'], start_pt=datetime.fromisoformat(e['start_utc']).astimezone(PT).strftime('%-I:%M %p PT'),
                         **extra, **{k:v for k,v in injury_fields.items() if k != 'injury_status'}, league=r['league'], start_utc=e['start_utc'], spread=sp.get(r['event_id']), injury_status=status, warnings=(['moneyline unknown'] if favorites.get(r['event_id']) is None else []) if r['league']=='nhl' else (['spread unknown'] if sp.get(r['event_id']) is None else []), stat=stat, strike=f'{k}+ {stat.title()}', k=k, ticker=t, yes_ask=r['yes_ask'], yes_bid=r['yes_bid'], fetched_at=r['fetched_at'],
                         **bf, model=p_live, pre_fix_p=pre_fix_p, role_pts_cut=role_cut, model_incumbent=p_floor, model_source=p_source, model_raw=model_raw, moneyline_favorite_prob=favorites.get(r['event_id']), model_v1_shape=p_v1, mu=mu, emin=f['emin'], edge=p_live - r['yes_ask'], flags=flags, floor_eligible=floor_cal.stack_eligible(r['league'],stat,k), chosen_shape=floor_cal.load().get(f"{r['league']}:{stat}",{}).get('chosen_shape','v1'), trust='chosen-shape pooled OOS >=.90 eligibility'))
    return rows

def list_b(date, now):
    c = ro(os.path.join(ROOT, 'data', 'master.db'))
    evs = {e['event_id']: e for e in slate_events(c, date)}
    seen = {}
    if evs:
        for r in c.execute(f"""SELECT * FROM pick_log WHERE event_id IN ({','.join('?' * len(evs))}) AND model_prob IS NOT NULL AND player IS NOT NULL
                               AND selection IN ('over','under') AND ifnull(flags,'') NOT LIKE '%placed_in_game%' ORDER BY shown_at DESC""", list(evs)):
            if r['shown_at'] >= evs[r['event_id']]['start_utc'] or datetime.fromisoformat(evs[r['event_id']]['start_utc']) <= now: continue
            k = (r['event_id'], r['player'], r['market'], r['selection'], r['line'])
            if k in seen: continue
            m = r['market_nv'] if r['market_nv'] is not None else r['fair_prob']
            if m is None: continue
            seen[k] = dict(player=r['player'], league=r['league'], market=r['market'].removeprefix('PROP:player_'), side=r['selection'], line=r['line'], venue=r['venue'],
                           model=r['model_prob'], book_nv=m, gap=r['model_prob'] - m, cal=cal_blend.cal_prob(r['model_prob'], m, r['selection'], r['league'], ctx=matchup_terms.ctx_from_row(r)),
                           shown_at=r['shown_at'], start_utc=evs[r['event_id']]['start_utc'])
    hist = gap_history()
    out = []
    for v in seen.values():
        if v['gap'] < .08: continue
        band = '>=+15' if v['gap'] >= .15 else '+8..15'
        h = hist.get((v['side'], band))
        v['trust'] = f"history {v['side']} gap {band}: n={h['n']}, Model {h['model']:.0%} / books {h['market']:.0%} → hit {h['hit']:.0%}" if h else 'no history'
        out.append(v)
    return injury_gate.load(now).filter(sorted(out, key=lambda v: (-v['model'], -v['gap'])))

def gap_history():
    H = defaultdict(list)
    for r in fc.load():
        if r['m'] is None: continue
        g = r['p'] - r['m']
        if g >= .08: H[(r['side'], '>=+15' if g >= .15 else '+8..15')].append(r)
    return {k: dict(n=len(v), model=sum(r['p'] for r in v) / len(v), market=sum(r['m'] for r in v) / len(v), hit=sum(r['y'] for r in v) / len(v)) for k, v in H.items()}

def eligible(r, now=None):
    now = now or datetime.now(timezone.utc)
    if not book_floor.gate_passes(r): return False
    if r.get('floor_eligible') is False or blocking_flags(r.get('flags')) or not (.9 <= r['model'] and .8 <= r['yes_ask'] <= .97 and r['model'] >= r['yes_ask']): return False
    if r.get('league') == 'nhl' and r.get('stat') == 'points': return False
    if r.get('emin', 28) < (16 if r.get('league') == 'nhl' else 0 if r.get('league')=='nfl' else 28): return False
    if r.get('league')!='nhl' and r.get('spread') is not None and abs(r['spread']) > MAX_SPREAD: return False
    if r.get('league')=='nhl' and r.get('moneyline_favorite_prob') is not None and r['moneyline_favorite_prob']>=.75: return False
    if injury_gate.blocked(r.get('injury_status')) or injury_gate.tagged(r.get('injury_status')): return False
    if r.get('injury_soft_ok') is False: return False
    if r.get('start_utc') and datetime.fromisoformat(r['start_utc']) <= now: return False
    if r.get('fetched_at') and not -5 <= (now-datetime.fromisoformat(r['fetched_at'])).total_seconds()/60 <= 90: return False
    return bool(registry_review([r], now)[0])

def stack(legs, stake, allow_longshot=False):
    legs, _registry_rejected = registry_review(legs)
    from engine.leg_floor import check_slip
    if not legs or check_slip(legs, 'kalshi', allow_longshot=allow_longshot): return None
    # A marginal ask product is not an executable combo quote. This route has
    # no retained, certified joint/price evidence and cannot recommend a ticket.
    return None

def combo(a, stake, max_legs=None, per_game=3, min_model=.90, alternative=False, best_ev=False):
    # Within a band, maximize product(model/ask) for each cardinality.
    # One player belongs to one game: best edge rung per player then top per game is exact.
    pool=sorted([r for r in a if eligible(r) and r['model']>=min_model],key=lambda r: -math.log(r['model']/r['yes_ask']))
    legs=[]; players=set(); games=defaultdict(int)
    for r in pool:
        player=(r.get('league','nba'),norm_name(r['player']))
        if player in players or games[r['event_id']]>=per_game: continue
        legs.append(r); players.add(player); games[r['event_id']]+=1
    if max_legs is not None: legs=legs[:max(0,max_legs)]
    if alternative: return stack(legs,stake) if len(legs)>=2 else None
    candidates=[]
    for n in range(2,len(legs)+1):
        c=stack(legs[:n],stake)
        # Normally the ratio-sorted prefix is exact at each cardinality. If any
        # subset can reach the tick region, its price floor changes that objective:
        # compare all feasible subsets (including alternate rungs) for that n.
        # This rare path is combinatorial; today's pool never reaches it.
        lower_product=math.prod(sorted(r['yes_ask'] for r in pool)[:n])
        if c is None: continue
        if lower_product*haircut(lower_product,n)<2*MIN_TICK:
            for subset in combinations(pool,n):
                ids={(r.get('league','nba'),norm_name(r['player'])) for r in subset}
                counts=defaultdict(int)
                for r in subset: counts[r['event_id']]+=1
                if len(ids)!=n or max(counts.values())>per_game: continue
                other=stack(subset,stake)
                if other is not None and other['est_ev_pct']>c['est_ev_pct']: c=other
        candidates.append(c)
    if best_ev: return max(candidates,key=lambda c:c['est_ev_pct'],default=None)
    for c in reversed(candidates):
        if c['expected_fill']<=1 and c['est_ev_pct']>=0: return c
    return None

def combo_max_hit(a, stake, max_legs=None):
    """Exact constrained subset search; independent product objective, display only."""
    pool = [r for r in a if r['model'] >= .93 and r.get('floor_eligible') is True
            and eligible(dict(r, model=max(r['model'], r['yes_ask'])))]
    best = fallback = None
    def visit(i, legs, players, games):
        nonlocal best, fallback
        if len(legs) >= 2:
            c = stack(legs[:], stake)
            if c is not None and c['expected_fill'] <= 1:
                if fallback is None or (c['multiplier'], c['joint_model']) > (fallback['multiplier'], fallback['joint_model']):
                    fallback = c
                if c['multiplier'] >= 2:
                    if best is None or (c['joint_model'], c['multiplier']) > (best['joint_model'], best['multiplier']): best = c
                    return  # Additional probabilities <=1 cannot improve this feasible subset.
        if max_legs is not None and len(legs) >= max_legs: return
        if best and math.prod(r['model'] for r in legs) < best['joint_model']: return
        for j in range(i, len(pool)):
            r = pool[j]; player = (r.get('league','nba'), norm_name(r['player'])); game = r['event_id']
            if player in players or games.get(game,0) >= 3: continue
            visit(j+1, legs+[r], players|{player}, {**games, game: games.get(game,0)+1})
    visit(0, [], set(), {})
    note = ('Display only: maximize joint model at >=2x expected-fill multiplier; model>=ask waived. '
            'Calibrated model>=.93, eligible floor, all other rules retained; one/player, max three/game. '
            'Joint model assumes independence; EV can be negative. ')
    if best: return best, note
    if fallback: return fallback, note + 'No subset reaches 2x; showing highest available multiplier.'
    return None, note + 'Fewer than two qualifying legs.'

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--date', default=datetime.now(PT).date().isoformat()); ap.add_argument('--stake', type=float, default=2.0)
    ap.add_argument('--max-legs', type=int, default=None); ap.add_argument('--out', default=None); a = ap.parse_args()
    now = datetime.now(timezone.utc)
    A, registry_rejected = registry_review(list_a(a.date, now), now)
    A = sorted(A, key=lambda r: -r['model']); B = list_b(a.date, now); C = combo(A, a.stake, a.max_legs); alternative = combo(A, a.stake, a.max_legs, alternative=True)
    best = combo(A, a.stake, a.max_legs, best_ev=True)
    max_hit, max_hit_note = combo_max_hit(A, a.stake, a.max_legs)
    policy_note = 'Largest rule-passing stack of >=2 legs with nonnegative tick-aware EV.' if C else ('No rule-passing stack of >=2 legs has nonnegative expected-fill EV.' if best else 'Fewer than two legs pass all stack rules.')
    soft = [r for r in A if r['model'] >= .85 and .80 <= r['yes_ask'] <= .97 and r.get('injury_soft_ok') is True and book_floor.gate_passes(r)]
    res = dict(registry_rejected=registry_rejected, probability_status='Shared registry; zero certificates means abstention', date=a.date, generated_at=now.isoformat(), list_a_soft=soft, list_b_gaps=B, combo=C, combo_best_ev=best, combo_max_legs=alternative, combo_policy_note=policy_note, combo_max_hit=max_hit, combo_max_hit_note=max_hit_note, counts=dict(ladder_rows=len(A), soft=len(soft), soft_passing_rules=sum(eligible(r, now) for r in soft), gaps=len(B)))
    try:  # W35 paper-only; must never break the plan
        from engine import dabble_less_slips as w35_less
        res['dabble_less_slips'] = w35_less.recommend(a.date, now)
    except Exception as e:
        w35_less = None
        res['dabble_less_slips'] = dict(error=f'{type(e).__name__}: {e}')
    out = a.out or os.path.join(ROOT, 'research', 'plans', f'plan_{a.date}.json')
    os.makedirs(os.path.dirname(out), exist_ok=True); json.dump(res, open(out, 'w'), indent=1, default=str)
    md = [f"# Game plan {a.date} (PAPER; generated {datetime.now(PT):%b %-d %-I:%M %p} PT)", '',
          f"Soft Kalshi floors: {len(soft)} · gap rows: {len(B)} · ladder rows scanned: {len(A)}", '', '## A. Soft alt floors (Kalshi YES), ranked by Model %', '', ('Model % = 50/50 blend of pre-blend model and Book-NB (raw model when no book line).' if book_floor.blend_live(a.date) else 'Model % = incumbent model (Book-NB blend off for this slate).'), '',
          '| # | Player | Game | Leg | Model % | Pre-blend model % | Book-NB % | Ask | Edge | Exp min | Flags | Trust |', '|---|---|---|---|---:|---:|---:|---:|---:|---:|---|---|']
    for i, r in enumerate(soft[:40], 1):
        md.append(f"| {i} | {r['player']} | {r['game']} {r['start_pt']} | {r['strike']} | {r['model']*100:.1f} | {format(r.get('model_incumbent', r['model'])*100, '.1f')} | {('—' if r.get('book_nb') is None else format(r['book_nb']*100, '.1f'))} | {r['yes_ask']*100:.0f}¢ | {r['edge']*100:+.1f} | {r['emin']:.1f} | {'; '.join(r['flags']) or '—'} | {r['trust']} |")
    md += ['', '## B. Lines the books may have wrong (Model − no-vig ≥ 8 pts), ranked by Model %', '',
           '| # | Player | Leg | Venue | Model % | Calibrated % | Books no-vig | Gap | Trust |', '|---|---|---|---|---:|---:|---:|---:|---|']
    for i, v in enumerate(B[:40], 1):
        md.append(f"| {i} | {v['player']} | {v['side']} {v['line']} {v['market']} ({v['league']}) | {v['venue']} | {v['model']*100:.1f} | {v['cal']*100:.1f} | {v['book_nv']*100:.1f} | {v['gap']*100:+.1f}{' LARGE GAP' if v['gap'] >= .15 else ''} | {v['trust']} |")
    if not B: md.append('_No pregame prop captures with a books no-vig yet for this slate; rerun after the T-6h freezes._')
    md += ['', f'## Recommended Kalshi YES combo (${a.stake:.0f}, not placed)', '']
    if C:
        md.append('| Leg | Ticker | Model % | Pre-blend model % | Book-NB % | Ask |'); md.append('|---|---|---:|---:|---:|---:|')
        for r in C['legs']: md.append(f"| {r['player']} {r['strike']} ({r['game']}) | `{r['ticker']}` | {r['model']*100:.1f} | {format(r.get('model_incumbent', r['model'])*100, '.1f')} | {('—' if r.get('book_nb') is None else format(r['book_nb']*100, '.1f'))} | {r['yes_ask']*100:.0f}¢ |")
        md.append(f"\nLegs {C['n']} · combined ask {C['combined_ask']:.4f} (~{C['multiplier']:.1f}x) · max payout ${C['max_payout']:.2f} · joint Model {C['joint_model']*100:.1f}% · est EV {C['est_ev_pct']:+.0f}% at expected fill {C['expected_fill']:.6g} (EV at asks {C['est_ev_pct_at_asks']:+.1f}%). {C['note']}")
    else: md.append(policy_note)
    md += ['', policy_note, '## Best EV alternative', json.dumps(best, default=str) if best else 'No eligible stack.']
    md += ['', '## Max legs alternative', json.dumps(alternative, default=str) if alternative else 'No eligible legs.']
    md += ['', '## Max hit alternative (display only)', max_hit_note, json.dumps(max_hit, default=str)]
    try:
        md += w35_less.markdown(res['dabble_less_slips'])
    except Exception as e:
        md += ['', '## Dabble Less slips (PAPER only)', f'Unavailable: {type(e).__name__}: {e}']
    open(out[:-5] + '.md', 'w').write('\n'.join(md) + '\n')
    print(out[:-5] + '.md', json.dumps(res['counts']))
    print(json.dumps(dict(combo=C, combo_best_ev=best, combo_max_legs=alternative, combo_max_hit=max_hit, combo_max_hit_note=max_hit_note, combo_policy_note=policy_note),default=str))

if __name__ == '__main__':
    main()
