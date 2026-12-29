"""Pre-scoring step: sample definition + split date from dates only (no outcome-based quantity printed)."""
import json, numpy as np
from common import *
x, info = sample_frame()
dates = sorted(x.game_day.unique())
cut_idx = int(np.floor(0.7 * len(dates)))
cut_date = dates[cut_idx]   # first TEST date; train = game_day < cut_date
out = dict(info, n_sample=len(x), n_dates=len(dates), first_date=dates[0], last_date=dates[-1],
           train_last_date=dates[cut_idx-1], first_test_date=cut_date,
           n_train=int((x.game_day < cut_date).sum()), n_test=int((x.game_day >= cut_date).sum()),
           train_dates=cut_idx, test_dates=len(dates)-cut_idx)
print(json.dumps(out, indent=1))
json.dump(out, open('sample_split.json','w'), indent=1)
