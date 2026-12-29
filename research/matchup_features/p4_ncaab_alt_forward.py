"""Pre-registered forward scorer for the NCAAB altitude-host total OVER watch (see PREREG_PHASE4_NCAAB_ALT.md / phase4_ncaab_alt_frozen.json).
Scores ONLY games with PT date >= forward_start (2026-12-10). Read-only on data/cbb parquets (nice). Idempotent: recomputes from source each run and
overwrites phase4_ncaab_alt_forward.json with the same content if the data did not change; verifies the frozen file's hash. No refit."""
import json, hashlib, numpy as np, pandas as pd
D = '/workspace/master-betting/research/matchup_features'
CBB = '/workspace/master-betting/data/cbb'
F = json.load(open(f'{D}/phase4_ncaab_alt_frozen.json'))
h = F.pop('sha256_of_content_without_hash')
if hashlib.sha256(json.dumps(F, indent=1, sort_keys=True).encode()).hexdigest() != h: raise SystemExit('frozen file hash mismatch: prereg was modified')
START = F['forward_start_date_pt']; TEAMS = set(F['altitude_host_teams']); RULE = F['evaluation_rule']
B1 = F['frozen_models']['B1']; ADJ = F['frozen_models']['adjusted']
sig = lambda z: 1 / (1 + np.exp(-z))

def amer(o):
    o = np.asarray(o, float); return np.where(o < 0, -o / (-o + 100), 100 / (o + 100))

def boot_ci(v, draws=4000, seed=11):
    v = np.asarray(v, float)
    if len(v) < 2: return None
    rng = np.random.default_rng(seed); m = [rng.choice(v, len(v)).mean() for _ in range(draws)]
    return [round(float(x), 4) for x in np.percentile(m, [2.5, 97.5])]

g = pd.read_parquet(f'{CBB}/games.parquet')
g['pt_date'] = pd.to_datetime(g.start_utc, utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
g = g[g.pt_date >= START].copy()
g['alt_host'] = g.home_display.isin(TEAMS) & (~g.neutral.astype(bool))
alt = g[g.alt_host].copy()
c = pd.read_parquet(f'{CBB}/closing_lines.parquet').sort_values(['game_id', 'priority']).drop_duplicates('game_id')
alt = alt.merge(c[['game_id', 'book', 'total', 'over_odds', 'under_odds']], on='game_id', how='left')

sched = alt[['game_id', 'pt_date', 'home_display', 'away_display', 'final']].sort_values(['pt_date', 'game_id'])
has_close = alt.total.notna() & alt.over_odds.notna() & alt.under_odds.notna()
settled = alt[(alt.final == True) & has_close].copy()
if len(settled):
    po, pu = amer(settled.over_odds), amer(settled.under_odds); settled['p_close'] = po / (po + pu)
    tp = settled.home_score + settled.away_score
    settled['y'] = np.where(tp > settled.total, 1, np.where(tp < settled.total, 0, -1))
    pushes = int((settled.y < 0).sum()); settled = settled[settled.y >= 0].copy()
    lp = np.log(settled.p_close.clip(.01, .99) / (1 - settled.p_close.clip(.01, .99)))
    settled['p_b1'] = sig(B1['b0'] + B1['b_lp'] * lp)
    settled['p_adj'] = sig(ADJ['b0'] + ADJ['b_lp'] * lp + ADJ['b_alt'])
else:
    pushes = 0
n = len(settled); nights = int(settled.pt_date.nunique()) if n else 0
res = dict(n_settled_altitude_games=n, n_nights=nights, pushes_excluded=pushes)
if n:
    s1 = (settled.y - settled.p_close).values
    s2 = ((settled.p_adj - settled.y) ** 2 - (settled.p_b1 - settled.y) ** 2).values
    res.update(S1_over_minus_close=round(float(s1.mean()), 4), S1_ci95=boot_ci(s1), over_rate=round(float(settled.y.mean()), 4), mean_close=round(float(settled.p_close.mean()), 4),
               S2_brier_adj_minus_b1=round(float(s2.mean()), 5), S2_ci95=boot_ci(s2),
               brier_b1=round(float(((settled.p_b1 - settled.y) ** 2).mean()), 5), brier_adj=round(float(((settled.p_adj - settled.y) ** 2).mean()), 5),
               per_night={d: dict(n=int(len(v)), S1=round(float((v.y - v.p_close).mean()), 4)) for d, v in settled.groupby('pt_date')},
               per_team={d: dict(n=int(len(v)), S1=round(float((v.y - v.p_close).mean()), 4)) for d, v in settled.groupby('home_display')})
min_ok = n >= 150 and nights >= 25
if not min_ok: verdict = 'PENDING (below minimum: >= 150 settled altitude-host games and >= 25 distinct PT game dates)'
else:
    a_ok = res['S1_ci95'][0] > 0; b_ok = res['S2_ci95'][1] < 0
    fail = res['S1_ci95'][1] <= 0 or res['S2_ci95'][0] >= 0
    verdict = 'FORWARD PASS (candidate only; not bettable until it also beats our Kalshi prices)' if (a_ok and b_ok) else ('FORWARD FAIL' if fail else 'INCONCLUSIVE')
out = dict(generated_at_note='see run_time', run_time=pd.Timestamp.now(tz='America/Los_Angeles').strftime('%Y-%m-%d %H:%M %Z'), prereg_sha256=h, forward_start_date_pt=START,
           scheduled_or_unsettled_altitude_games=[dict(game_id=int(r.game_id), pt_date=r.pt_date, home=r.home_display, away=r.away_display, final=bool(r.final)) for r in sched[sched.final != True].itertuples()],
           settled_altitude_games_missing_close=int(((alt.final == True) & ~has_close).sum()),
           results=res, minimum_met=bool(min_ok), verdict=verdict, bettable=False,
           bettable_note=RULE['bettable'])
out.pop('generated_at_note')
json.dump(out, open(f'{D}/phase4_ncaab_alt_forward.json', 'w'), indent=1)
print(json.dumps({k: out[k] for k in ('run_time', 'forward_start_date_pt', 'settled_altitude_games_missing_close', 'results', 'minimum_met', 'verdict')}, indent=1))
print('scheduled/unsettled altitude-host games from', START, ':', len(out['scheduled_or_unsettled_altitude_games']))
for r in out['scheduled_or_unsettled_altitude_games'][:20]: print('  ', r)
