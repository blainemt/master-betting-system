from pathlib import Path
p=Path('/workspace/master-betting/research/freebuff_runs/fbq345_hidden_lock_injury_usage_shocks.py')
s=p.read_text()
anchor='''def evaluate_group(df: pd.DataFrame, group_name: str, variant: str, sport_name: str):'''
wrapper='''class PerSportOutcomeModel:
    """GB-198: fit the LightGBM + Venn-Abers calibrator separately per sport.

    The previous code fitted one pooled model and one pooled calibrator on NBA+NFL+NHL rows,
    which breaks the standing rule that sports stay strictly separated. Sports with too few
    rows to fit fall back to no prediction (NaN), never to another sport's calibrator."""

    def __init__(self, fit_frac=0.80):
        self.fit_frac = fit_frac
        self.models = {}
        self.n_fit = 0
        self.n_cal = 0
        self.cut_date = {}

    def fit(self, df_train: pd.DataFrame):
        for sp, sub in df_train.groupby("sport"):
            if len(sub) < 300 or sub["y"].nunique() < 2:
                continue
            try:
                m = OutcomeModel(fit_frac=self.fit_frac).fit(sub)
            except Exception:
                continue
            self.models[str(sp)] = m
            self.n_fit += m.n_fit
            self.n_cal += m.n_cal
            self.cut_date[str(sp)] = m.cut_date
        return self

    def predict(self, df_test: pd.DataFrame):
        n = len(df_test)
        p = np.full(n, np.nan); lo = np.full(n, np.nan); hi = np.full(n, np.nan)
        if n == 0:
            return p, lo, hi
        sports = df_test["sport"].astype(str).to_numpy()
        for sp, m in self.models.items():
            idx = np.where(sports == sp)[0]
            if len(idx) == 0:
                continue
            pp, ll, hh = m.predict(df_test.iloc[idx])
            p[idx] = pp; lo[idx] = ll; hi[idx] = hh
        return p, lo, hi


'''
assert anchor in s and 'PerSportOutcomeModel' not in s
s=s.replace(anchor, wrapper+anchor,1)
c1=s.count('OutcomeModel(fit_frac=0.80).fit(')
s=s.replace('OutcomeModel(fit_frac=0.80).fit(', 'PerSportOutcomeModel(fit_frac=0.80).fit(')
p.write_text(s); print('replaced', c1)
