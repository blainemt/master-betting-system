"""MLB 2026 holdout backfill (ESPN public API) via historical_trends/espn_backfill.py, written to quirky_edges/data/espn_mlb.csv (does not touch the other lane's files)."""
import sys, os
sys.path.insert(0,'/workspace/master-betting/research/historical_trends')
import espn_backfill as eb
eb.HERE=os.path.dirname(os.path.abspath(__file__))
eb.main('mlb','2026-03-20','2026-11-10')
