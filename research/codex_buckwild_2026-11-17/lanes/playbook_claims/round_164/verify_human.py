#!/usr/bin/env python3
"""Solve the weighted score equations independently and reconcile costs."""
import contextlib,io,json,runpy
from pathlib import Path
import numpy as np
from scipy.optimize import root
from scipy.special import expit,logit
here=Path(__file__).resolve().parent
with contextlib.redirect_stdout(io.StringIO()): namespace=runpy.run_path(str(here/'score_human.py'))
train=namespace['train']; test=namespace['test']; saved=json.loads((here/'human_results.json').read_text())
games={g:sum(r['game']==g for r in train) for g in {r['game'] for r in train}}
X=np.array([[r['sign'],r['sign']*r['rest'],r['sign']*r['form']] for r in train]); y=np.array([r['y'] for r in train]); w=np.array([1/games[r['game']] for r in train]); offset=logit(np.clip([r['p'] for r in train],.001,.999))
def grad(b):return X.T@(w*(expit(offset+X@b)-y))+.1*b
sol=root(grad,np.zeros(3),tol=1e-10); assert np.max(np.abs(grad(sol.x)))<1e-8; assert np.max(np.abs(sol.x-saved['coefficients']['joint']))<1e-7
Y=np.array([r['y'] for r in test]); P=expit(logit(np.clip([r['p'] for r in test],.001,.999))+np.array([r['sign']*(sol.x[0]+sol.x[1]*r['rest']+sol.x[2]*r['form']) for r in test])); loss=np.mean(-Y*np.log(P)-(1-Y)*np.log1p(-P)); assert abs(loss-saved['overall']['models']['joint']['logloss'])<1e-10
A=np.array([r['ask'] for r in test]); F=np.ceil(100*.07*A*(1-A)-1e-12)/100; assert abs(np.sum(A+F)-saved['overall']['paper']['cost'])<1e-10 and int(Y.sum())==saved['overall']['wins']
print('PASS: independent score-equation root, later log loss, wins and fee costs')
