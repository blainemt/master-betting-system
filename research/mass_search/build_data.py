#!/usr/bin/env python3
"""Build the two mass-search datasets (read-only on all sources). Writes data/k_legs.parquet, data/g_lines.parquet,
data/inputs_fingerprint.txt. Pregame-only features; see PREREG.md section 1."""
import json, gzip, glob, math, sqlite3, hashlib, re
from pathlib import Path
from datetime import datetime, timedelta, timezone
import numpy as np, pandas as pd
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from models.serve_cap import serve_p_or_nan

ROOT = Path('/workspace/master-betting'); HERE = Path(__file__).resolve().parent; OUT = HERE / 'data'
PT_DAYS = ROOT / 'data/paper_trial_2026-11-06_to_2026-12-05/days'
PT = timezone(timedelta(hours=-8))

def ro(db): return sqlite3.connect(f'file:{ROOT}/data/{db}?mode=ro', uri=True, timeout=30)

def fingerprint():
    h = hashlib.sha256()
    for f in sorted(glob.glob(str(PT_DAYS / '*/leg_grades_*.json.gz'))): h.update(f.encode())
    h.update(str((ROOT / 'data/game_lines.db').stat().st_size).encode())
    return h.hexdigest()[:16]

def team_schedule():
    c = ro('master.db'); sched = {}
    for lg, st, ha, aa in c.execute("select league,start_utc,home_abbr,away_abbr from events where start_utc is not null"):
        try: d = datetime.fromisoformat(st.replace('Z', '+00:00')).astimezone(PT).date()
        except Exception: continue
        for t in (ha, aa):
            if t: sched.setdefault((lg, t), set()).add(d)
    return {k: sorted(v) for k, v in sched.items()}

def rest_days(sched, lg, team, d):
    ds = sched.get((lg, team))
    if not ds: return np.nan
    prev = [x for x in ds if x < d]
    return float((d - prev[-1]).days - 1) if prev else np.nan

def player_side(r):
    """True if player's team is home, False if away, None if unknown (Kalshi codes from the event ticker)."""
    try:
        ev = r['kalshi_event'].split('-')[1]; suf = re.sub(r'^\d{2}[A-Z]{3}\d{2}', '', ev); seg = r['ticker'].split('-')[2]
    except Exception: return None
    hits = []
    for L in range(2, 5):
        a, h = suf[:L], suf[L:]
        if 2 <= len(h) <= 4:
            if seg.startswith(a) and not seg.startswith(h): hits.append(False)
            elif seg.startswith(h) and not seg.startswith(a): hits.append(True)
    return hits[0] if len(set(hits)) == 1 else None

def build_k(sched):
    rows = []
    for dd in sorted(glob.glob(str(PT_DAYS / '2026-*'))):
        gs = sorted(glob.glob(dd + '/leg_grades_*.json.gz')); cf = Path(dd) / 'candidates.json.gz'
        if not gs or not cf.exists(): continue
        day = Path(dd).name
        grades = {(g['ticker'], g['side']): g for g in json.load(gzip.open(gs[-1], 'rt'))}
        c = json.load(gzip.open(cf, 'rt')); frozen = datetime.fromisoformat(c['frozen_at_pt'])
        seen = set()
        for r in c['candidates_included']:
            k = (r['ticker'], r['side'])
            if k in seen or k not in grades: continue
            seen.add(k); g = grades[k]
            if g['grade'] not in ('win', 'loss'): continue
            try: start = datetime.fromisoformat(r['start_pt'])
            except Exception: continue
            fetched = r.get('source_fetched_at')
            if start <= frozen: continue                      # leakage guard
            if fetched and datetime.fromisoformat(fetched.replace('Z', '+00:00')) >= start: continue
            ask = float(r['ask']); mp = r.get('model_p')
            if not (0 < ask < 1): continue
            raw = r.get('model_p_raw')
            if raw is None: raw = mp
            try: served = serve_p_or_nan(raw)
            except (ValueError, TypeError): continue
            saturated = math.isnan(served)
            capped = bool(r.get('model_p_capped', False))
            home = player_side(r) if r.get('player') else None
            team = (r['home_abbr'] if home else r['away_abbr']) if home is not None else None
            opp = (r['away_abbr'] if home else r['home_abbr']) if home is not None else None
            gd = start.date()
            rows.append(dict(day=day, ticker=r['ticker'], side=r['side'], league=r['league'], family=r.get('market_family') or r['market'],
                mtype=r.get('market_type'), direction=r.get('direction'), ask=ask, model_p=served, model_p_raw=raw, model_p_capped=capped, model_p_saturated=saturated, threshold=r.get('threshold'),
                player=r.get('player_norm') or '', game=f"{day}:{r.get('event_id') or r.get('game')}", event_id=r.get('event_id'),
                is_home=(np.nan if home is None else float(home)), injury=r.get('injury_status'), quote_age_min=r.get('quote_age_min'),
                tts_h=(start - frozen).total_seconds() / 3600, proj_min=r.get('projected_minutes'), blowout_high=r.get('blowout_high'),
                rest=(rest_days(sched, r['league'], team, gd) if team else np.nan),
                opp_rest=(rest_days(sched, r['league'], opp, gd) if opp else np.nan),
                y=1 if g['grade'] == 'win' else 0))
    df = pd.DataFrame(rows)
    # rung rank from softest within (day, player, family, side): softest = highest ask (market's view, pregame)
    grp = df[df.player != ''].groupby(['day', 'player', 'family', 'side'])
    df['rung_rank'] = np.nan; df['n_rungs'] = np.nan
    df.loc[df.player != '', 'rung_rank'] = grp['ask'].rank(ascending=False, method='first') - 1
    df.loc[df.player != '', 'n_rungs'] = grp['ask'].transform('size')
    return df

def am_to_dec(a):
    a = np.asarray(a, float); return np.where(a > 0, 1 + a / 100, 1 + 100 / np.abs(a))

def build_g():
    c = ro('game_lines.db')
    gl = pd.read_sql("""select l.event_key,l.season,l.game_date,l.market,l.line,l.home_price,l.away_price,l.over_price,l.under_price,
        l.is_close,l.price_assumed,r.home_score,r.away_score,x.features_json from game_lines l join game_results r using(event_key)
        left join game_context x using(event_key) where l.sport='NFL' and l.book_or_source='nflverse'""", c)
    gl = gl[(gl.price_assumed.fillna(0) == 0)]
    sp = gl[(gl.market == 'spread') & (gl.is_close == 1)]; to = gl[(gl.market == 'total') & (gl.is_close == 1)]
    ml = gl[(gl.market == 'moneyline')]
    out = []
    def ctx(fj):
        try: f = json.loads(fj or '{}')
        except Exception: f = {}
        def num(v):
            try: return float(v)
            except Exception: return np.nan
        return dict(home_rest=num(f.get('home_rest')), away_rest=num(f.get('away_rest')), div_game=f.get('div_game'), roof=f.get('roof'),
                    surface=f.get('surface'), week=num(f.get('week')), game_type=f.get('game_type'))
    margin_corr = np.corrcoef(sp.line, sp.home_score - sp.away_score)[0, 1]
    sign = 1.0 if margin_corr < 0 else -1.0   # line stored as home handicap if negatively correlated with home margin
    for df, mk in ((sp, 'spread'), (to, 'total'), (ml, 'ml_untimed')):
        df = df.dropna(subset=['home_score', 'away_score'])
        for t in df.itertuples():
            cx = ctx(t.features_json); m = t.home_score - t.away_score; tot = t.home_score + t.away_score
            if mk == 'spread':
                h = sign * t.line  # home handicap
                adj = m + h
                if adj == 0 or pd.isna(t.home_price) or pd.isna(t.away_price): continue
                sides = [('home', t.home_price, adj > 0, h), ('away', t.away_price, adj < 0, -h)]
            elif mk == 'total':
                if tot == t.line or pd.isna(t.over_price) or pd.isna(t.under_price) or pd.isna(t.line): continue
                sides = [('over', t.over_price, tot > t.line, t.line), ('under', t.under_price, tot < t.line, t.line)]
            else:
                if m == 0 or pd.isna(t.home_price) or pd.isna(t.away_price): continue
                sides = [('home', t.home_price, m > 0, np.nan), ('away', t.away_price, m < 0, np.nan)]
            for s, pr, win, ln in sides:
                if pr == 0 or abs(pr) < 100: continue
                d = float(am_to_dec(pr)); out.append(dict(game=t.event_key, season=int(t.season), date=t.game_date, market=mk, bet_side=s,
                    price_am=pr, dec=d, imp=1 / d, line=ln, y=int(win), **cx))
    g = pd.DataFrame(out)
    g['side_home'] = g.bet_side.map({'home': 1.0, 'away': 0.0})
    g['rest_diff'] = np.where(g.bet_side == 'away', g.away_rest - g.home_rest, g.home_rest - g.away_rest)
    return g, sign

if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    k = build_k(team_schedule()); k.to_parquet(OUT / 'k_legs.parquet', index=False)
    g, sign = build_g(); g.to_parquet(OUT / 'g_lines.parquet', index=False)
    fp = fingerprint(); (OUT / 'inputs_fingerprint.txt').write_text(fp + '\n')
    print(json.dumps(dict(k_rows=len(k), k_days=k.day.nunique(), k_games=k.game.nunique(), k_by_league=k.league.value_counts().to_dict(),
        k_rest_known=float(k.rest.notna().mean()), k_home_known=float(k.is_home.notna().mean()),
        g_rows=len(g), g_games=g.game.nunique(), g_by_market=g.market.value_counts().to_dict(), g_seasons=[int(g.season.min()), int(g.season.max())],
        spread_sign=sign, fingerprint=fp), indent=1))
