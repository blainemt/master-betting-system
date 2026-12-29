"""Versioned research artifacts; deliberately not wired into the app."""
import json
from .data import ROOT

def fitted_correlations(league):
    return json.loads((ROOT/'data/parlay_corr_v1.json').read_text())['leagues'].get(league,{})

def calibrator(league,market):
    return json.loads((ROOT/'data/parlay_calib_v1.json').read_text())['markets'].get(league+':'+market)
