#!/usr/bin/env python3
"""GB-219 shadow widening: shadow_model_p for graded legs that had no in-house model_p.

Shadow only. Writes research/leg_veto/shadow_widening/. Never touches the live pool or placer.
Sources (in-house only):
  NBA props  : data/predictions/nba_<date>*.json pmf, P(X >= N)  (fallback: rare sidecar for STL/BLK)
  NHL props  : data/predictions/nhl_<date>*.json pmf, P(X >= N)
  NFL props  : data/predictions/nfl_<date>*.json pmf, P(X >= N)
  Game lines : research/live_snipe/game_line_model.game_model_lookup (NBA/NHL/NCAAB totals & spreads)
Pre-holdout evaluation only (< 2026-12-28). Holdout untouched.
"""
import collections, glob, json, math, os, re, sys, unicodedata
from pathlib import Path
ROOT = Path("/workspace/master-betting")
sys.path.insert(0, str(ROOT))
OUT = ROOT / "research/leg_veto/shadow_widening"
OUT.mkdir(parents=True, exist_ok=True)
M = {'JAN':'01','FEB':'02','MAR':'03','APR':'04','MAY':'05','JUN':'06','JUL':'07','AUG':'08','SEP':'09','OCT':'10','NOV':'11','DEC':'12'}
D = re.compile(r'-(\d\d)([A-Z]{3})(\d\d)')

def norm(s):
    s = unicodedata.normalize('NFKD', str(s or '')).encode('ascii', 'ignore').decode()
    s = re.sub(r'[^a-z ]', ' ', s.lower()); s = re.sub(r'\b(jr|sr|ii|iii|iv)\b', ' ', s)
    return ' '.join(s.split())

NBA = {'PTS':'player_points','REB':'player_rebounds','AST':'player_assists','3PT':'player_threes','PRA':'player_points_rebounds_assists'}
NHL = {'PTS':'player_points','AST':'player_assists','SOG':'player_shots_on_goal','GOAL':'player_goals'}
NFL = {'REC':'player_receptions','RECYDS':'player_reception_yds','RSHYDS':'player_rush_yds','PASSYDS':'player_pass_yds'}

def sport_of(series):
    b = series[2:]
    for p, s in (('NCAAMB','ncaab'),('NCAAF','ncaaf'),('NBA','nba'),('NHL','nhl'),('NFL','nfl'),('MLB','mlb')):
        if b.startswith(p):
            return s, b[len(p):].replace('PROT','')
    return None, b

_pred = {}
def preds(sport, day):
    k = (sport, day)
    if k in _pred: return _pred[k]
    fs = [f for f in glob.glob(str(ROOT / f'data/predictions/{sport}_{day}*.json')) if 'provenance' not in f]
    idx = collections.defaultdict(list)
    for f in sorted(fs, key=os.path.getmtime):
        try: d = json.load(open(f))
        except Exception: continue
        for name, p in (d.get('players') or {}).items():
            parts = norm(p.get('display') or name).split()
            if len(parts) >= 2:
                idx[(parts[0][0], ''.join(parts[1:]))].append(p)
    _pred[k] = idx
    return idx

_rare = {}
def rare(day):
    if day not in _rare:
        f = ROOT / f'data/predictions/rare/nba_rare_{day}.json'
        try: _rare[day] = json.load(open(f))
        except Exception: _rare[day] = None
    return _rare[day]

def pmf_ge(pmf, n):
    return float(sum(pmf[n:])) if n < len(pmf) else 0.0

def shadow_prop(series, parts, side, day):
    sport, stat = sport_of(series)
    table = {'nba': NBA, 'nhl': NHL, 'nfl': NFL}.get(sport)
    if not table or len(parts) < 4: return None, 'not_prop'
    try: n = int(parts[-1])
    except Exception: return None, 'no_rung'
    tok = re.sub(r'\d+$', '', parts[2]).upper()
    mk = table.get(stat)
    yes = None
    if mk:
        idx = preds(sport, day)
        for tlen in (3, 2):
            c = idx.get((tok[tlen:tlen+1].lower(), tok[tlen+1:].lower()))
            if c:
                m = (c[-1].get('markets') or {}).get(mk)
                if m and m.get('pmf'):
                    yes = pmf_ge(m['pmf'], n)
                break
    if yes is None and sport == 'nba' and stat in ('STL', 'BLK'):
        rp = rare(day)
        players = (rp or {}).get('players') or rp or {}
        if isinstance(players, dict):
            for tlen in (3, 2):
                for name, p in players.items():
                    if not isinstance(p, dict): continue
                    ps = norm(p.get('display') or name).split()
                    if len(ps) >= 2 and ps[0][0] == tok[tlen:tlen+1].lower() and ''.join(ps[1:]) == tok[tlen+1:].lower():
                        m = (p.get('markets') or {}).get({'STL':'player_steals','BLK':'player_blocks'}[stat])
                        if m and m.get('pmf'):
                            yes = pmf_ge(m['pmf'], n)
                        break
                if yes is not None: break
    if yes is None:
        return None, 'no_model_row'
    return (yes if side == 'yes' else 1.0 - yes), sport + ':' + stat

_cache = {}
def samples_for(sport, day, code):
    key = {'nba': 'nba', 'nhl': 'nhl'}.get(sport)
    if not key: return None
    ck = (key, day)
    if ck not in _cache:
        f = ROOT / f'data/model_gate_cache/gamelines_{key}_{day}.json'
        try: _cache[ck] = json.load(open(f)).get('games') or {}
        except Exception: _cache[ck] = {}
    g = _cache[ck]
    if code in g: return g[code], 'awayhome'
    for k, v in g.items():
        if len(k) == len(code) and k[:len(k)//2] + k[len(k)//2:] == code[len(code)//2:] + code[:len(code)//2]:
            return v, 'homeaway'
    return None

_cbb = None
def cbb_forecasts():
    global _cbb
    if _cbb is None:
        _cbb = {}
        for l in open(ROOT / 'research/cbb_track_2026-11-30/shadow/forecasts.jsonl'):
            try: d = json.loads(l)
            except Exception: continue
            if d.get('record_type') != 'forecast': continue
            day = d.get('pacific_date')
            a, h = str(d.get('away_abbr') or '').upper(), str(d.get('home_abbr') or '').upper()
            prev = _cbb.get((day, a + h))
            if prev is None or str(d.get('observed_at')) > str(prev.get('observed_at')):
                _cbb[(day, a + h)] = d
    return _cbb

def shadow_game(series, parts, side, day):
    """Offline only: cached game-line samples (NBA/NHL) or cbb_track shadow forecasts (NCAAB)."""
    sport, stat = sport_of(series)
    if len(parts) < 3: return None, 'bad_ticker'
    code = parts[1][7:]
    sel = parts[-1]
    try: n = float(parts[-1]) if stat in ('TOTAL', 'TEAMTOTAL') else None
    except Exception: n = None
    if sport == 'ncaab':
        fc = cbb_forecasts().get((day, code))
        if not fc: return None, 'no_cbb_forecast'
        from statistics import NormalDist
        if series.endswith('TOTAL'):
            if n is None: return None, 'no_line'
            py = 1 - NormalDist(fc['mean_total'], fc['sd_total']).cdf(n - 0.5)
        elif series.endswith('SPREAD'):
            m = re.match(r'^([A-Z]+)(\d+)$', sel)
            if not m: return None, 'no_line'
            team, k = m.group(1), float(m.group(2))
            # margin from home perspective; 'TEAM wins by over k-0.5'
            mu = fc['mean_margin'] if team == str(fc.get('home_abbr')).upper() else -fc['mean_margin']
            if team not in (str(fc.get('home_abbr')).upper(), str(fc.get('away_abbr')).upper()): return None, 'team_unmatched'
            py = 1 - NormalDist(mu, fc['sd_margin']).cdf(k - 0.5)
        else:
            return None, 'unsupported_game_market'
        return (py if side == 'yes' else 1 - py), 'cbb_track_shadow'
    if sport in ('nba', 'nhl'):
        got = samples_for(sport, day, code)
        if not got: return None, 'no_cached_samples'
        g, _o = got
        smp = g.get('samples') or []
        if not smp: return None, 'no_cached_samples'
        # samples: assume [home, away] pairs or dicts; detect
        s0 = smp[0]
        if isinstance(s0, dict):
            hs = [x.get('home') for x in smp]; as_ = [x.get('away') for x in smp]
        elif isinstance(s0, (list, tuple)) and len(s0) >= 2:
            hs = [x[0] for x in smp]; as_ = [x[1] for x in smp]
        else:
            return None, 'sample_format'
        N = len(smp)
        if series.endswith('TEAMTOTAL'):
            m = re.match(r'^([A-Z]+)(\d+)$', sel)
            if not m: return None, 'no_line'
            team, k = m.group(1), float(m.group(2))
            home = str((g.get('home') or {}).get('abbr') or '').upper(); away = str((g.get('away') or {}).get('abbr') or '').upper()
            if team == home: arr = hs
            elif team == away: arr = as_
            else: return None, 'team_unmatched'
            py = sum(1 for v in arr if v > k - 0.5) / N
        elif series.endswith('TOTAL'):
            if n is None: return None, 'no_line'
            py = sum(1 for h_, a_ in zip(hs, as_) if h_ + a_ > n - 0.5) / N
        elif series.endswith('SPREAD'):
            m = re.match(r'^([A-Z]+)(\d+)$', sel)
            if not m: return None, 'no_line'
            team, k = m.group(1), float(m.group(2))
            home = str((g.get('home') or {}).get('abbr') or '').upper(); away = str((g.get('away') or {}).get('abbr') or '').upper()
            if team == home: arr = [h_ - a_ for h_, a_ in zip(hs, as_)]
            elif team == away: arr = [a_ - h_ for h_, a_ in zip(hs, as_)]
            else: return None, 'team_unmatched'
            py = sum(1 for v in arr if v > k - 0.5) / N
        else:
            return None, 'unsupported_game_market'
        return (py if side == 'yes' else 1 - py), 'cached_game_samples'
    return None, 'no_offline_game_model'

def main():
    dedup_model, dedup_nomodel = set(), {}
    for line in open(ROOT / 'data/real_kalshi_combos.jsonl'):
        if not line.strip(): continue
        c = json.loads(line)
        for lg in c.get('legs') or []:
            if not isinstance(lg, dict): continue
            tk = lg.get('market_ticker') or lg.get('ticker'); sd = (lg.get('side') or '').lower()
            out = lg.get('outcome') or lg.get('result'); mp = lg.get('model_p')
            ms = str(lg.get('model_source') or '').lower()
            if not tk or sd not in ('yes','no') or out not in ('hit','miss'): continue
            if mp is not None and 'market' not in ms:
                dedup_model.add((tk, sd)); continue
            dedup_nomodel.setdefault((tk, sd), lg)
    rows = []
    for (tk, sd), lg in dedup_nomodel.items():
        if (tk, sd) in dedup_model: continue
        parts = tk.split('-'); m = D.search(tk)
        if not m: continue
        day = f'20{m.group(1)}-{M[m.group(2)]}-{m.group(3)}'
        if day >= '2026-12-28': continue
        series = parts[0].upper()
        sport, stat = sport_of(series)
        ask = lg.get('side_ask')
        try: ask = float(ask) if ask is not None else None
        except Exception: ask = None
        if stat in ('TOTAL', 'SPREAD', 'TEAMTOTAL', 'GAME') or series.endswith(('TOTAL','SPREAD','GAME')):
            p, src = shadow_game(series, parts, sd, day)
        else:
            p, src = shadow_prop(series, parts, sd, day)
        rows.append({'ticker': tk, 'side': sd, 'date': day, 'sport': sport, 'stat': stat, 'side_ask': ask,
                     'shadow_model_p': None if p is None else round(p, 4), 'shadow_source': src,
                     'hit': 1 if (lg.get('outcome') or lg.get('result')) == 'hit' else 0})
    with open(OUT / 'pre_holdout_unmodeled_shadow.jsonl', 'w') as f:
        for r in rows: f.write(json.dumps(r) + '\n')
    # summary
    summ = collections.defaultdict(lambda: [0, 0, 0, 0])  # n_unmodeled, n_scored, n_shadow>=.85, hits among those
    for r in rows:
        hi = r['side_ask'] is not None and r['side_ask'] >= 0.85
        if not hi: continue
        k = f"{(r['sport'] or '?').upper()}:{r['stat']}"
        s = summ[k]; s[0] += 1
        if r['shadow_model_p'] is not None:
            s[1] += 1
            if r['shadow_model_p'] >= 0.85:
                s[2] += 1; s[3] += r['hit']
    print(f"{'market':<22}{'unmod ask>=.85':>15}{'shadow scored':>15}{'shadow>=.85':>13}{'hit%':>8}")
    tot = [0, 0, 0, 0]
    for k, s in sorted(summ.items(), key=lambda x: -x[1][0]):
        for i in range(4): tot[i] += s[i]
        if s[0] >= 15:
            print(f"{k:<22}{s[0]:>15}{s[1]:>15}{s[2]:>13}{(s[3]/s[2] if s[2] else float('nan')):>8.3f}")
    print(f"{'TOTAL':<22}{tot[0]:>15}{tot[1]:>15}{tot[2]:>13}{(tot[3]/tot[2] if tot[2] else float('nan')):>8.3f}")
    json.dump({'by_market': summ, 'total': tot}, open(OUT / 'summary_pre_holdout.json', 'w'), indent=1)

if __name__ == '__main__':
    main()
