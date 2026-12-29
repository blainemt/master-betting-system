"""Opportunity/rate Bayesian state and monthly, earlier-only distribution fits.

The model forecasts conditional on appearing; DNPs/pushes are separate outcomes.
Current-game participants, starter flags and final margins never enter features.
"""
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
import math

import numpy as np
from scipy.optimize import minimize, minimize_scalar
from scipy.special import ndtri
from scipy.stats import nbinom, poisson

from . import VERSION
from .data import STATS, season, stamp

FEATURES = ('b2b', 'bench', 'volatile', 'sparse', 'role_change', 'returning', 'team_change', 'blowout_starter')
GRID = (np.arange(15)+.5)/15


def weighted(values, half=5):
    a = np.asarray(values, float)
    w = 2.**(-np.arange(len(a)-1, -1, -1)/half)
    return float(w@a/w.sum())


def finite(x):
    return x is not None and math.isfinite(float(x))


@dataclass
class State:
    sport: str
    college: list = field(default_factory=list)
    drafts: dict = field(default_factory=dict)
    history: dict = field(default_factory=lambda: defaultdict(list))
    team_days: dict = field(default_factory=lambda: defaultdict(list))
    team_rows: dict = field(default_factory=lambda: defaultdict(list))
    pool: dict = field(default_factory=lambda: defaultdict(lambda: defaultdict(float)))
    translations: dict = field(default_factory=dict)
    profile_cache: dict = field(default_factory=dict)
    last_updated: str = '0000'
    margin_history: dict = field(default_factory=lambda: defaultdict(list))

    def update(self, rows):
        """Call after ALL predictions on the date; duplicate identity is rejected."""
        for r in rows:
            self.last_updated = max(self.last_updated, r['date'])
            h = self.history[r['pid']]
            if h and (r['date'], r['gid']) <= (h[-1]['date'], h[-1]['gid']):
                raise ValueError('updates must be chronological and unique')
            h.append(r)
            self.team_rows[r['team']].append(r)
            margin = self.margin_history[r['team']]
            if finite(r.get('team_margin')) and (not margin or margin[-1]['gid'] != r['gid']):
                margin.append(dict(gid=r['gid'],date=r['date'],value=r['team_margin']))
            if not self.team_days[r['team']] or self.team_days[r['team']][-1] != r['date']:
                self.team_days[r['team']].append(r['date'])
            tier = int(r.get('starter', 0)) if self.sport == 'nba' else 0
            for pos in (r.get('position', 'unknown'), 'all'):
                p = self.pool[(season(r['date']), pos, tier)]
                p['minutes'] += r['opportunity']; p['games'] += 1
                for s in (*STATS[self.sport], 'attempts'):
                    if finite(r.get(s)):
                        p[s] += r[s]; p[s+'_minutes'] += r['opportunity']

    def profile(self, pid, day):
        """College translation learned from older, completed NBA entrant seasons.

        At least eight ID-matched prior entrants required per stat. A missing
        translation stays missing; no imported college rate is called an NBA rate.
        Draft metadata selects an empirically estimated opportunity prior only.
        """
        if self.sport != 'nba': return {}
        yr = season(day)
        if (pid,yr) in self.profile_cache: return self.profile_cache[(pid,yr)]
        c = [p for p in self.college if p['pid'] == pid and p['asof'] < day and p['year'] < yr]
        c = max(c, key=lambda p: p['asof']) if c else None
        draft = self.drafts.get(pid, {})
        if not c and not draft:
            self.profile_cache[(pid,yr)] = {}
            return {}
        if yr not in self.translations:
            pairs = defaultdict(list); minutes = defaultdict(list)
            for other, h in self.history.items():
                first_year = season(h[0]['date'])
                dr = self.drafts.get(other, {})
                # Prior archive entrants with independent draft-year rookie evidence.
                if first_year >= yr or dr.get('year') != first_year: continue
                early = [r for r in h if season(r['date']) == first_year][:20]
                if len(early) < 5: continue
                m = sum(r['opportunity'] for r in early)
                tier = 'lottery' if dr.get('pick', 99) <= 14 else 'other'
                minutes[tier].append(m/len(early))
                cc = [p for p in self.college if p['pid'] == other and p['asof'] < early[0]['date'] and p['year'] < first_year]
                if not cc or m < 100: continue
                cc = max(cc, key=lambda p: p['asof'])
                for s in (*STATS['nba'], 'attempts'):
                    known = [r for r in early if finite(r.get(s))]
                    den = sum(r['opportunity'] for r in known)
                    if den and cc['rates'].get(s, 0) > .005:
                        pairs[s].append((sum(r[s] for r in known)/den)/cc['rates'][s])
            self.translations[yr] = dict(factors={s: float(np.median(v)) for s, v in pairs.items() if len(v) >= 8},
                sample_n={s: len(v) for s, v in pairs.items()},
                minutes={k: float(np.mean(v)) for k, v in minutes.items() if len(v) >= 8})
        tr = self.translations[yr]
        tier = 'lottery' if draft.get('pick', 99) <= 14 else 'other'
        profile = dict(position=c['position'] if c else None,
            rates={s: c['rates'][s]*v for s, v in tr['factors'].items()} if c else {},
            opportunity=tr['minutes'].get(tier) if draft.get('year') == yr else None,
            translation_n=tr['sample_n'], college_asof=c['asof'] if c else None,
            draft_pick=draft.get('pick'), verified_rookie=draft.get('year') == yr)
        self.profile_cache[(pid,yr)] = profile
        return profile

    def project(self, pid, team, day, opponent=None):
        if self.last_updated >= day:
            # Historical replay against an already advanced state must also
            # rewind pooled priors and team context, not merely own history.
            prior = State(self.sport, self.college, self.drafts)
            rows = [r for h in self.history.values() for r in h if r['date'] < day]
            prior.update(sorted(rows, key=lambda r:(r['date'],r['gid'],r['pid'])))
            return prior.project(pid,team,day,opponent)
        pid = str(pid); h = [r for r in self.history.get(pid, []) if r['date'] < day]
        yr = season(day); cur = [r for r in h if season(r['date']) == yr]
        prev = [r for r in h if season(r['date']) == yr-1]
        profile = self.profile(pid, day)
        pos = h[-1]['position'] if h else profile.get('position') or 'unknown'
        role = (cur or h)[-10:]
        starter = weighted([r.get('starter', 0) for r in role[-5:]]) if role else 0
        bench = self.sport == 'nba' and starter < .5
        pool = self.pool.get((yr-1, pos, int(not bench) if self.sport == 'nba' else 0), {})
        if pool.get('minutes', 0) < 100:
            # Earlier-date, same-role positional pool during the archive warm-up.
            pool = self.pool.get((yr, pos, int(not bench) if self.sport == 'nba' else 0), {})
        if pool.get('minutes', 0) < 100:
            pool = self.pool.get((yr-1, 'all', 0), {})
        defaults = {'points': .46 if self.sport == 'nba' else .035, 'rebounds': .18,
            'assists': .11, 'threes': .05, 'attempts': .14, 'pra': .75, 'sog': .12}
        prior_minutes = float(np.mean([r['opportunity'] for r in prev])) if prev else None
        anchor_o = prior_minutes or profile.get('opportunity') or (16. if self.sport == 'nba' else 15.)
        base_o = weighted([r['opportunity'] for r in role[-5:]], half=3) if role else anchor_o
        # New roles adapt through the recent window; season means cannot pin a promotion.
        n = len(cur)
        if cur and n < 5:
            base_o = (n*base_o+2*anchor_o)/(n+2)
        sd = float(np.std([r['opportunity'] for r in role])) if len(role) > 1 else 0.
        sd_floor = 5. if self.sport == 'nba' else 2.
        sd = math.sqrt((len(role)*sd*sd+5*sd_floor**2)/(len(role)+5))
        short = weighted([r['opportunity'] for r in role[-3:]], half=2) if role else base_o
        change = short-(float(np.mean([r['opportunity'] for r in role])) if role else short)
        rest = (date.fromisoformat(day)-date.fromisoformat(h[-1]['date'])).days if h else None
        days = [x for x in self.team_days.get(team, []) if x < day]
        team_rest = (date.fromisoformat(day)-date.fromisoformat(days[-1])).days if days else None
        returning = bool(rest and team_rest and rest > max(5, 2*team_rest) and rest < 90)
        flags = dict(b2b=int(team_rest == 1), bench=int(bench), volatile=int(sd/base_o > (.25 if self.sport == 'nba' else .15)),
            sparse=int(len(h) < 10), role_change=int(abs(change) > (3 if self.sport == 'nba' else 1.5)),
            returning=int(returning), team_change=int(bool(h and h[-1]['team'] != team)))
        def strength(t):
            recent = self.margin_history.get(t, [])[-15:]
            return sum(r['value'] for r in recent)/(len(recent)+5)
        # Prior-score strength difference is available throughout the archive.
        # It is a proxy, never mislabeled as a captured market spread.
        imbalance = abs(strength(team)-strength(opponent)) if opponent else 0.
        flags['blowout_starter'] = min(3., imbalance/(15 if self.sport=='nba' else 3))*(not bench)
        rates, prior_sources = {}, []
        for s in (*STATS[self.sport], 'attempts'):
            peer = pool.get(s, 0)/max(pool.get(s+'_minutes', 0), 1) if pool.get(s+'_minutes') else defaults[s]
            old = [r for r in (prev or [r for r in h if season(r['date']) < yr][-60:]) if finite(r.get(s))]
            old_m = sum(r['opportunity'] for r in old)
            anchor = (sum(r[s] for r in old)+100*peer)/(old_m+100) if old else peer
            if not old and s in profile.get('rates', {}):
                anchor = .5*profile['rates'][s]+.5*peer
                prior_sources.append('translated_college')
            current = [r for r in cur[-30:] if finite(r.get(s))]
            w = 2.**(-np.arange(len(current)-1, -1, -1)/12)
            total = sum(t*r['opportunity'] for t, r in zip(w, current))
            count = sum(t*r[s] for t, r in zip(w, current))
            strength = min(500., old_m*.3) if old else 180.
            strength = max(100., strength)
            rates[s] = max(.0001, (count+strength*anchor)/(total+strength))
        # Beta-smoothed accuracy, separate from count of attempts. Do not turn missing attempts into zero.
        shots = [r for r in (cur or prev)[-60:] if finite(r.get('attempts')) and finite(r.get('threes'))]
        made = sum(r['threes'] for r in shots); attempts = sum(r['attempts'] for r in shots)
        prior_pct = np.clip(rates.get('threes', .05)/rates.get('attempts', .14), .05, .65)
        a, b = made+50*prior_pct, attempts-made+50*(1-prior_pct)
        q = a/(a+b); qvar = a*b/((a+b)**2*(a+b+1))
        if self.sport == 'nba': rates['threes'] = rates['attempts']*q
        prior_mean = {s: float(np.mean([r[s] for r in role if finite(r.get(s))])) if any(finite(r.get(s)) for r in role) else base_o*rates[s] for s in STATS[self.sport]}
        return dict(version=VERSION, sport=self.sport, pid=pid, team=team, date=day,
            features_asof=max([r['date'] for r in h]+[x for x in days]+[profile.get('college_asof') or '0000']),
            base_o=base_o, sd_o=sd, rates=rates, prior_mean=prior_mean, flags=flags,
            current_n=n, prior_n=len(prev), total_n=len(h), position=pos,
            verified_rookie=profile.get('verified_rookie', False), new_to_archive=not any(season(r['date']) < yr for r in h),
            prior_source='prior_season' if prev else 'older_career' if h and not cur else '+'.join(sorted(set(prior_sources))) or 'role_pool',
            three_pct=q, three_pct_var=qvar, college_asof=profile.get('college_asof'),
            translation_n=profile.get('translation_n', {}), stale_history_days=rest)

    def injury_adjust(self, projections, absent_ids, *, captured_at, decision_at):
        """Optional news scenario using known absences, never target-box participants.

        Recompute from the SAME frozen base projections (do not double-apply).
        Only newly absent players who appeared in the previous team game release
        opportunity. Total minutes/count increments cannot exceed the removed pool.
        The scenario is ineligible until separately certified on captured news.
        """
        if stamp(captured_at) > stamp(decision_at): raise ValueError('future injury news')
        age = (stamp(decision_at)-stamp(captured_at)).total_seconds()/3600
        if age > 6: raise ValueError('stale injury news')
        absent_ids = set(map(str, absent_ids))
        out = {str(k): dict(v, flags=dict(v['flags']), rates=dict(v['rates'])) for k, v in projections.items()}
        teams = {p['team'] for p in out.values()}
        if len(teams) != 1: raise ValueError('one team per redistribution')
        last_day = max(self.team_days.get(next(iter(teams)), ['0000']))
        absent = [p for k, p in out.items() if k in absent_ids and self.history.get(k) and self.history[k][-1]['date'] == last_day]
        active = [p for k, p in out.items() if k not in absent_ids]
        if not active: return {}
        vacated_o = sum(p['base_o'] for p in absent)
        cap = 42 if self.sport == 'nba' else 29
        headroom = np.array([max(0, cap-p['base_o']) for p in active])
        weights = np.array([max(p['base_o'], 1) for p in active])*headroom
        alloc = np.zeros(len(active)); remaining = vacated_o
        for _ in range(len(active)+1):
            eligible = headroom-alloc > 1e-9
            ww = weights*eligible
            if ww.sum() == 0 or remaining < 1e-9: break
            delta = np.minimum(headroom-alloc, remaining*ww/ww.sum())
            alloc += delta; remaining -= delta.sum()
        for i, p in enumerate(active):
            p['_base_o'] = p['base_o']
            p['_base_rates'] = dict(p['rates'])
        original = {s: sum(p['_base_o']*p['_base_rates'][s] for p in active) for s in STATS[self.sport]}
        for i, p in enumerate(active):
            old_o = p['_base_o']; p['base_o'] += float(alloc[i]); p['sd_o'] *= 1.25
            p['news_scenario'] = True
            for s in STATS[self.sport]:
                # Redistribute the removed production pool by earlier production
                # share; the implied per-minute rate changes with the minutes.
                vacated = sum(a['base_o']*a['rates'][s] for a in absent)
                den = original[s]
                share = old_o*p['_base_rates'][s]/max(den, 1e-8)
                p['rates'][s] = (old_o*p['_base_rates'][s]+vacated*share)/p['base_o']
            if self.sport == 'nba':
                p['rates']['pra'] = sum(p['rates'][s] for s in ('points','rebounds','assists'))
                p['rates']['attempts'] = p['rates']['threes']/max(p['three_pct'], .01)
            p['flags']['role_change'] = 1
            p.pop('_base_o'); p.pop('_base_rates')
        return {k: p for k, p in out.items() if k not in absent_ids}


def design(frame):
    return np.column_stack([np.ones(len(frame)), *[frame[k].to_numpy(float) for k in FEATURES]])


def ridge(x, y, penalty=100.):
    return np.linalg.solve(x.T@x + np.diag([1.]+[penalty]*(x.shape[1]-1)), x.T@y)


def fit_mean(frame, stat, opp_beta):
    x = design(frame)
    opp = np.clip(frame.base_o.to_numpy()+x@opp_beta, .5, 44 if frame.iloc[0].sport == 'nba' else 32)
    base = np.maximum(opp*frame['rate_'+stat].to_numpy(), .01)
    y = frame['target_'+stat].to_numpy(float)
    def loss(b):
        mu = base*np.exp(np.clip(x@b, -2, 2))
        return float(np.sum(mu-y*np.log(mu))+.5*100*(b@b)), x.T@(mu-y)+100*b
    opt = minimize(loss, np.zeros(x.shape[1]), jac=True, method='L-BFGS-B', bounds=[(-1, 1)]*x.shape[1])
    if not opt.success: raise RuntimeError('mean fit failed: '+opt.message)
    return opt.x


def fit_month(frame, *, sport, cutoff, previous_oof=None):
    train = frame[frame.date < cutoff].copy()
    if len(train) < 100: raise ValueError('insufficient earlier training rows')
    x = design(train)
    opp_beta = ridge(x, train.target_o.to_numpy()-train.base_o.to_numpy())
    residual = (train.target_o.to_numpy()-(train.base_o.to_numpy()+x@opp_beta))/train.sd_o.to_numpy()
    # Empirical opportunity distribution includes asymmetry and low-minute appearances.
    nodes = {}
    for tier in (0, 1):
        z = residual[train.bench.to_numpy() == tier]
        nodes[str(tier)] = np.quantile(z if len(z) >= 100 else residual, GRID).tolist()
    oof = previous_oof if previous_oof is not None else []
    models = {}
    for stat in STATS[sport]:
        valid = train[np.isfinite(train['target_'+stat])]
        beta = fit_mean(valid, stat, opp_beta)
        # Fit total predictive dispersion on genuinely prior OOF means, subtracting
        # opportunity and posterior-accuracy variance already represented by the mixture.
        z = [r for r in oof if r['stat'] == stat and r['date'] < cutoff]
        alpha = .1 if sport == 'nba' else .15
        if len(z) >= 300:
            mu = np.array([r['mean'] for r in z]); y = np.array([r['actual'] for r in z])
            opportunity_cv2 = np.array([r['opportunity_cv2'] for r in z])
            accuracy_cv2 = np.array([r.get('accuracy_cv2', 0) for r in z])
            def objective(a):
                at = (1+a)*(1+opportunity_cv2)*(1+accuracy_cv2)-1
                return -float(nbinom.logpmf(y, 1/at, 1/(1+at*mu)).mean())
            alpha = float(minimize_scalar(objective, bounds=(.00001, 2.), method='bounded').x)
        models[stat] = dict(beta=beta.tolist(), alpha=alpha, dispersion_oof_n=len(z))
    return dict(version=VERSION, sport=sport, trained_before=cutoff,
        training_max_date=str(train.date.max()), training_n=len(train),
        opp_beta=opp_beta.tolist(), nodes=nodes, models=models)


def predict_frame(frame, artifact):
    if not frame.empty and str(frame.date.min()) < artifact['trained_before']:
        raise ValueError('artifact sees future training data')
    x = design(frame)
    mean_o = np.clip(frame.base_o.to_numpy()+x@np.array(artifact['opp_beta']), .5, 44 if artifact['sport'] == 'nba' else 32)
    q = np.array([artifact['nodes'][str(int(b))] for b in frame.bench])
    opportunity = np.clip(mean_o[:, None]+frame.sd_o.to_numpy()[:, None]*q, .1, 48 if artifact['sport'] == 'nba' else 40)
    # Center clipped empirical residuals to the learned conditional mean where possible.
    opportunity *= mean_o[:, None]/np.maximum(opportunity.mean(1)[:, None], .1)
    means, result = {}, dict(mean_o=mean_o, opportunity=opportunity)
    for stat, m in artifact['models'].items():
        correction = np.exp(np.clip(x@np.array(m['beta']), -2, 2))
        rate = frame['rate_'+stat].to_numpy()*correction
        means[stat] = opportunity*rate[:, None]
    result['means'] = means
    return result


def count_prob(mu_nodes, line, side='over', *, alpha=.1, accuracy_cv2=0.):
    """Strict Over/Under mass and push, preserving integer settlement semantics."""
    mu = np.maximum(np.asarray(mu_nodes, float), .00001)
    line = np.asarray(line, float)
    a = np.maximum((1+np.asarray(alpha))*(1+np.asarray(accuracy_cv2))-1, .000001)
    if a.ndim == 1: a = a[:, None]
    if line.ndim == 1: line = line[:, None]
    p = 1/(1+a*mu)
    over = nbinom.sf(np.floor(line), 1/a, p).mean(-1)
    under = nbinom.cdf(np.ceil(line)-1, 1/a, p).mean(-1)
    push = np.maximum(0., 1-over-under)
    win = over if side == 'over' else under if side == 'under' else None
    if win is None: raise ValueError('side must be over or under')
    return dict(win=win, loss=under if side == 'over' else over, push=push,
                conditional=win/np.maximum(1-push, 1e-12))


def poisson_resolved_over(mu, line):
    """Matched benchmark probability conditional on no integer-line push."""
    mu=np.asarray(mu,float);line=np.asarray(line,float)
    over=poisson.sf(np.floor(line),mu)
    under=poisson.cdf(np.ceil(line)-1,mu)
    return over/np.maximum(over+under,1e-12)


def build_features(panel, colleges=(), drafts=None):
    """Streaming date-batched features; first appearances are retained and flagged."""
    states = {s: State(s, list(colleges), drafts or {}) for s in STATS}
    out = []
    for day, batch in panel.groupby('date', sort=True):
        records = batch.to_dict('records')
        for r in records:
            p = states[r['sport']].project(r['pid'], r['team'], day, opponent=r.get('opponent'))
            assert p['features_asof'] < day
            f = {k: p[k] for k in ('sport', 'pid', 'team', 'date', 'features_asof', 'base_o', 'sd_o',
                'current_n', 'prior_n', 'total_n', 'position', 'verified_rookie', 'new_to_archive', 'prior_source',
                'three_pct', 'three_pct_var', 'college_asof', 'stale_history_days')}
            f.update(p['flags']); f.update(gid=r['gid'], name=r['name'], team_abbr=r['team_abbr'], target_o=r['opportunity'], final_margin=r.get('final_margin'))
            for stat in STATS[r['sport']]:
                f['target_'+stat] = r[stat]; f['rate_'+stat] = p['rates'][stat]
                f['line_'+stat] = math.floor(p['prior_mean'][stat])+.5
            out.append(f)
        for s, state in states.items(): state.update([r for r in records if r['sport'] == s])
    return out, states
