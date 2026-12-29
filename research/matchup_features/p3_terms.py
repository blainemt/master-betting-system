"""Phase 3: the four candidate terms, defined once (used by freeze, gate, and the forward/shadow scorer).
All are logistic layers on top of logit(model_prob):  p = sigmoid(b0 + b1*logit(model_prob) + sum(beta_k * x_k)).
B1 = the same without x terms (recalibration only)."""
import numpy as np, pandas as pd
from p2_core import prep
D = '/workspace/master-betting/research/matchup_features'

def nba_form_x(x):
    """x needs projected_stat and f_ewm3 (EWM hl3 of the market stat over prior games). sgn: over +1 / under -1."""
    g = np.log((x.f_ewm3 + .5) / (x.projected_stat.clip(lower=0) + .5)).fillna(0).clip(-1.5, 1.5)
    return pd.DataFrame({'x_ewm': x.sgn * g})

def nba_b2b_x(x):
    return pd.DataFrame({'x_b2b': x.sgn * x.b2b.fillna(0), 'x_opp_b2b': x.sgn * x.opp_b2b.fillna(0)})

def nhl_b2b_x(x):
    """Per-side (not sign-tied): separate terms for team-B2B overs and team-B2B unders."""
    b = x.b2b.fillna(0)
    return pd.DataFrame({'x_b2b_over': b * (x.selection == 'over'), 'x_b2b_under': b * (x.selection == 'under')})

def nhl_pts_under_x(x):
    """Market x side calibration: own intercept and own slope for NHL player_points unders."""
    pu = ((x.market == 'PROP:player_points') & (x.selection == 'under')).astype(float)
    return pd.DataFrame({'x_pu': pu, 'x_pu_lp': pu * x.lp})

TERMS = {'nba_form_ewm3': nba_form_x, 'nba_b2b': nba_b2b_x, 'nhl_b2b_side': nhl_b2b_x, 'nhl_points_under_cal': nhl_pts_under_x}

def apply(params, x, term):
    X = TERMS[term](x)
    z = params['icpt'] + params['logit_model'] * x.lp.values
    for k in X.columns: z = z + params[k] * X[k].values.astype(float)
    return 1 / (1 + np.exp(-z))
