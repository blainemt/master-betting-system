#!/usr/bin/env python3
"""GB-215: sequence (GRU) deep models per sport, strict walk-forward, shadow only.

For every game, each team's previous K games (strictly earlier dates) form a sequence of
team-perspective results (margin, points for/against, won, days rest, home flag). A shared GRU
encodes both teams' sequences; the encoding joins the pregame tabular features and a market-logit
skip connection to predict the main-line side (moneyline, spread, total).
NBA player props: each player-market's previous K prop games form the sequence.

Rules: train only on seasons < test season; every row has game_date < 2026-12-28 (holdout untouched);
outputs are shadow research only, nothing promoted live.
"""
import json, math, sys, time
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from scipy.special import expit, logit

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
K = 10
HOLDOUT = "2026-12-28"
SPORTS = ["nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"]
MARKETS = [("moneyline", "y_ml_home", "p_mkt_ml_home"), ("spread", "y_spread_home", "p_mkt_spread_home"),
           ("total", "y_total_over", "p_mkt_total_over")]
DROP_PREFIXES = ("y_", "actual_", "home_score", "away_score", "game_id", "game_date", "home_team", "away_team",
                 "home_qb_id", "away_qb_id", "referee")
torch.manual_seed(42); np.random.seed(42)


def clip_p(p):
    return np.clip(np.asarray(p, dtype=np.float64), 1e-4, 1 - 1e-4)


def log_loss(y, p):
    p = clip_p(p); y = np.asarray(y, dtype=np.float64)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def brier(y, p):
    return float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))


def feature_cols(df):
    cols = []
    for c in df.columns:
        if any(c.startswith(p) for p in DROP_PREFIXES) or c in ("season", "home_team_id", "away_team_id", "home_win"):
            continue
        if pd.api.types.is_numeric_dtype(df[c]) and df[c].notna().mean() >= 0.20:
            cols.append(c)
    return cols


def team_sequences(df):
    """Return arrays seq_h, seq_a [n, K, F] using only games on strictly earlier dates."""
    home = df["home_team"].astype(str).values
    away = df["away_team"].astype(str).values
    dates = pd.to_datetime(df["game_date"]).values
    hs = df["home_score"].astype(float).values
    as_ = df["away_score"].astype(float).values
    F = 6
    hist = {}
    n = len(df)
    seq_h = np.zeros((n, K, F), np.float32)
    seq_a = np.zeros((n, K, F), np.float32)
    last_date = {}

    def take(team, date):
        h = hist.get(team, [])
        out = np.zeros((K, F), np.float32)
        past = [x for x in h if x[0] < date][-K:]
        for j, x in enumerate(past):
            out[K - len(past) + j] = x[1]
        return out

    order = np.argsort(dates, kind="stable")
    i = 0
    while i < n:
        j = i
        d = dates[order[i]]
        while j < n and dates[order[j]] == d:
            j += 1
        idx = order[i:j]
        for r in idx:
            seq_h[r] = take(home[r], d)
            seq_a[r] = take(away[r], d)
        for r in idx:
            if not (np.isfinite(hs[r]) and np.isfinite(as_[r])):
                continue
            for team, pf, pa, is_home in ((home[r], hs[r], as_[r], 1.0), (away[r], as_[r], hs[r], 0.0)):
                ld = last_date.get(team)
                rest = min((pd.Timestamp(d) - pd.Timestamp(ld)).days, 14) / 14.0 if ld is not None else 0.5
                feat = np.array([(pf - pa) / 20.0, pf / 100.0, pa / 100.0, 1.0 if pf > pa else 0.0, rest, is_home], np.float32)
                hist.setdefault(team, []).append((d, feat))
                last_date[team] = d
        i = j
    return seq_h, seq_a


class SeqNet(nn.Module):
    def __init__(self, f_seq, d_tab, hidden=48):
        super().__init__()
        self.gru = nn.GRU(f_seq, hidden, batch_first=True)
        self.head = nn.Sequential(nn.Linear(hidden * 4 + d_tab, 96), nn.LayerNorm(96), nn.SiLU(), nn.Dropout(0.3),
                                  nn.Linear(96, 48), nn.SiLU(), nn.Dropout(0.2), nn.Linear(48, 1))
        nn.init.zeros_(self.head[-1].weight); nn.init.zeros_(self.head[-1].bias)

    def enc(self, s):
        out, _ = self.gru(s)
        return out[:, -1], out.mean(1)

    def forward(self, sh, sa, tab, base):
        h1, h2 = self.enc(sh)
        a1, a2 = self.enc(sa)
        z = self.head(torch.cat([h1, h2, h1 - a1, h2 - a2, tab], 1)).squeeze(1)
        return z + base


def train_fold(S_tr, T_tr, y_tr, b_tr, S_va, T_va, y_va, b_va, S_te, T_te, b_te, epochs=60):
    t = lambda x: torch.tensor(x, dtype=torch.float32, device=DEVICE)
    model = SeqNet(S_tr[0].shape[-1], T_tr.shape[1]).to(DEVICE)
    opt = torch.optim.AdamW(model.parameters(), lr=2e-3, weight_decay=1e-4)
    lossf = nn.BCEWithLogitsLoss()
    tr = [t(S_tr[0]), t(S_tr[1]), t(T_tr), t(y_tr), t(b_tr)]
    va = [t(S_va[0]), t(S_va[1]), t(T_va), t(y_va), t(b_va)]
    best, best_state, bad = 1e9, None, 0
    n = len(y_tr); bs = 512
    for ep in range(epochs):
        model.train()
        perm = torch.randperm(n, device=DEVICE)
        for k in range(0, n, bs):
            ix = perm[k:k + bs]
            opt.zero_grad()
            loss = lossf(model(tr[0][ix], tr[1][ix], tr[2][ix], tr[4][ix]), tr[3][ix])
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 2.0)
            opt.step()
        model.eval()
        with torch.no_grad():
            vl = float(lossf(model(va[0], va[1], va[2], va[4]), va[3]).item())
        if vl < best - 1e-5:
            best, bad = vl, 0
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
        else:
            bad += 1
            if bad >= 8:
                break
    if best_state:
        model.load_state_dict(best_state)
    model.eval()
    with torch.no_grad():
        p_te = torch.sigmoid(model(t(S_te[0]), t(S_te[1]), t(T_te), t(b_te))).cpu().numpy()
    return p_te, ep + 1


def summarize(y, p, pm, seasons):
    conf = np.maximum(p, 1 - p)
    side_hit = ((p >= 0.5).astype(int) == y).astype(int)
    out = {"n": int(len(y)), "logloss": round(log_loss(y, p), 5), "brier": round(brier(y, p), 5),
           "mkt_logloss": round(log_loss(y, pm), 5), "acc_all": round(float(side_hit.mean()), 4)}
    order = np.argsort(-conf)
    tiers = {}
    for cov in (1.0, 0.5, 0.35, 0.2, 0.1, 0.05):
        m = max(1, int(round(len(y) * cov)))
        sel = order[:m]
        tiers[f"{int(cov*100)}%"] = {"n": int(m), "acc": round(float(side_hit[sel].mean()), 4),
                                     "min_conf": round(float(conf[sel].min()), 4)}
    out["tiers"] = tiers
    band = (conf >= 0.85) & (conf <= 0.95)
    out["band_85_95"] = {"n": int(band.sum()),
                         "mean_pred": round(float(conf[band].mean()), 4) if band.any() else None,
                         "hit_rate": round(float(side_hit[band].mean()), 4) if band.any() else None}
    hi = conf >= 0.75
    out["conf_ge_75"] = {"n": int(hi.sum()), "hit_rate": round(float(side_hit[hi].mean()), 4) if hi.any() else None}
    # broadest tier at or above 75%
    broad = None
    for k, v in tiers.items():
        if v["acc"] >= 0.75:
            broad = (k, v["acc"], v["n"])
    out["broadest_tier_ge_75"] = broad
    return out


def run_games(data_dir, out_dir, results, ledger):
    for sport in SPORTS:
        df = pd.read_parquet(data_dir / f"{sport}_games_pit.parquet")
        df = df[pd.to_datetime(df["game_date"]) < pd.Timestamp(HOLDOUT)]
        df = df.sort_values(["game_date", "game_id"]).reset_index(drop=True)
        assert str(pd.to_datetime(df["game_date"]).max())[:10] < HOLDOUT
        seq_h, seq_a = team_sequences(df)
        fcols = feature_cols(df)
        X = df[fcols].astype(float)
        for market, yc, pc in MARKETS:
            if yc not in df.columns or df[yc].notna().sum() < 150:
                continue
            mask = df[yc].notna().values
            sub = df[mask].reset_index(drop=True)
            sh, sa, Xs = seq_h[mask], seq_a[mask], X[mask].reset_index(drop=True)
            seasons = sorted(sub["season"].dropna().unique().tolist())
            test_seasons = seasons[1:] if len(seasons) <= 5 else seasons[-4:]
            P, Y, PM, SS = [], [], [], []
            t0 = time.time()
            for ts in test_seasons:
                tr_idx = np.where((sub["season"] < ts).values)[0]
                te_idx = np.where((sub["season"] == ts).values)[0]
                if len(tr_idx) < 200 or len(te_idx) < 30:
                    continue
                cut = int(len(tr_idx) * 0.8)
                a_idx, v_idx = tr_idx[:cut], tr_idx[cut:]
                mu = Xs.iloc[a_idx].mean(); sd = Xs.iloc[a_idx].std().replace(0, 1).fillna(1)
                def tab(ix):
                    z = ((Xs.iloc[ix] - mu) / sd).fillna(0).clip(-8, 8)
                    return z.to_numpy(np.float32)
                def base(ix):
                    pm = sub[pc].to_numpy(float)[ix] if pc in sub.columns else np.full(len(ix), 0.5)
                    pm = np.where(np.isfinite(pm), pm, 0.5)
                    return pm, logit(clip_p(pm)).astype(np.float32)
                y = sub[yc].to_numpy(np.float32)
                _, b_tr = base(a_idx); _, b_va = base(v_idx); pm_te, b_te = base(te_idx)
                p_te, eps = train_fold((sh[a_idx], sa[a_idx]), tab(a_idx), y[a_idx], b_tr,
                                       (sh[v_idx], sa[v_idx]), tab(v_idx), y[v_idx], b_va,
                                       (sh[te_idx], sa[te_idx]), tab(te_idx), b_te)
                P.append(p_te); Y.append(y[te_idx]); PM.append(pm_te); SS.append(np.full(len(te_idx), ts))
            if not P:
                continue
            p = np.concatenate(P); y = np.concatenate(Y); pm = np.concatenate(PM); ss = np.concatenate(SS)
            s = summarize(y, p, pm, ss)
            s.update(sport=sport, market=market, model="gru_seq_res", test_seasons=[int(x) for x in sorted(set(ss.tolist()))],
                     secs=round(time.time() - t0, 1), n_features=len(fcols))
            results.append(s)
            pd.DataFrame({"sport": sport, "market": market, "season": ss, "y": y, "p_gru": p, "p_mkt": pm}).to_parquet(
                out_dir / f"shadow_{sport}_{market}.parquet", index=False)
            ledger.append({"ts_utc": datetime.now(timezone.utc).isoformat(), "task": "GB-215", "stage": "deep_sequence_shadow",
                           "sport": sport, "market": market, "model": "gru_seq_res", "n": s["n"], "logloss": s["logloss"],
                           "mkt_logloss": s["mkt_logloss"], "acc_all": s["acc_all"],
                           "acc_top10": s["tiers"]["10%"]["acc"], "band_85_95": s["band_85_95"],
                           "broadest_tier_ge_75": s["broadest_tier_ge_75"], "promoted_live": False})
            print(f"[{sport} {market}] n={s['n']} ll={s['logloss']} mkt_ll={s['mkt_logloss']} acc={s['acc_all']} "
                  f"top10={s['tiers']['10%']['acc']} band={s['band_85_95']} ({s['secs']}s)", flush=True)


def player_sequences(df, key_cols):
    F = 5
    n = len(df)
    seq = np.zeros((n, K, F), np.float32)
    hist = {}
    dates = pd.to_datetime(df["slate"]).values
    keys = list(zip(*[df[c].astype(str).values for c in key_cols]))
    line = df["line"].astype(float).values
    actual = df["actual"].astype(float).values
    mins = df["minutes"].astype(float).values if "minutes" in df.columns else np.zeros(n)
    pov = df["p_over"].astype(float).values
    order = np.argsort(dates, kind="stable")
    i = 0
    while i < n:
        j = i; d = dates[order[i]]
        while j < n and dates[order[j]] == d:
            j += 1
        idx = order[i:j]
        for r in idx:
            h = hist.get(keys[r], [])[-K:]
            for q, x in enumerate(h):
                seq[r, K - len(h) + q] = x
        for r in idx:
            if np.isfinite(actual[r]):
                ln = line[r] if np.isfinite(line[r]) else 0.0
                hist.setdefault(keys[r], []).append(np.array([(actual[r] - ln) / 10.0, actual[r] / 20.0, ln / 20.0,
                                                              (mins[r] if np.isfinite(mins[r]) else 0) / 40.0,
                                                              (pov[r] if np.isfinite(pov[r]) else 0.5) - 0.5], np.float32))
        i = j
    return seq


def run_nba_props(path, out_dir, results, ledger):
    df = pd.read_parquet(path)
    df = df[pd.to_datetime(df["slate"]) < pd.Timestamp(HOLDOUT)]
    if "did_not_play" in df.columns:
        df = df[~df["did_not_play"].fillna(False).astype(bool)]
    df = df[df["over_hit"].notna()].sort_values(["slate"]).reset_index(drop=True)
    seq = player_sequences(df, ["player", "market"])
    mk = pd.get_dummies(df["market"]).astype(float)
    drop = {"over_hit", "actual", "minutes", "fav_hit", "did_not_play", "season", "event_id", "game_id", "athlete_id"}
    fcols = [c for c in df.columns if c not in drop and pd.api.types.is_numeric_dtype(df[c])
             and not c.startswith(("actual", "y_")) and df[c].notna().mean() >= 0.2]
    X = pd.concat([df[fcols].astype(float), mk], axis=1)
    seasons = sorted(df["season"].unique().tolist())
    P, Y, PM, SS, MM = [], [], [], [], []
    for ts in seasons[1:]:
        tr_idx = np.where((df["season"] < ts).values)[0]
        te_idx = np.where((df["season"] == ts).values)[0]
        cut = int(len(tr_idx) * 0.8)
        a_idx, v_idx = tr_idx[:cut], tr_idx[cut:]
        mu = X.iloc[a_idx].mean(); sd = X.iloc[a_idx].std().replace(0, 1).fillna(1)
        tab = lambda ix: ((X.iloc[ix] - mu) / sd).fillna(0).clip(-8, 8).to_numpy(np.float32)
        pm_all = df["p_over"].astype(float).fillna(0.5).to_numpy()
        base = lambda ix: logit(clip_p(pm_all[ix])).astype(np.float32)
        y = df["over_hit"].astype(float).to_numpy(np.float32)
        zero = np.zeros_like(seq)
        p_te, _ = train_fold((seq[a_idx], zero[a_idx]), tab(a_idx), y[a_idx], base(a_idx),
                             (seq[v_idx], zero[v_idx]), tab(v_idx), y[v_idx], base(v_idx),
                             (seq[te_idx], zero[te_idx]), tab(te_idx), base(te_idx))
        P.append(p_te); Y.append(y[te_idx]); PM.append(pm_all[te_idx]); SS.append(np.full(len(te_idx), ts))
        MM.append(df["market"].values[te_idx])
    p = np.concatenate(P); y = np.concatenate(Y); pm = np.concatenate(PM); ss = np.concatenate(SS); mm = np.concatenate(MM)
    pd.DataFrame({"season": ss, "market": mm, "y": y, "p_gru": p, "p_mkt": pm}).to_parquet(out_dir / "shadow_nba_props.parquet", index=False)
    for m in ["ALL"] + sorted(set(mm.tolist())):
        sel = np.ones(len(y), bool) if m == "ALL" else (mm == m)
        # props: evaluate both sides; confidence = max(p_over, 1 - p_over)
        s = summarize(y[sel], p[sel], pm[sel], ss[sel])
        s.update(sport="nba", market=f"player_prop:{m}", model="gru_seq_res",
                 test_seasons=[int(x) for x in sorted(set(ss[sel].tolist()))])
        results.append(s)
        ledger.append({"ts_utc": datetime.now(timezone.utc).isoformat(), "task": "GB-215", "stage": "deep_sequence_shadow",
                       "sport": "nba", "market": f"player_prop:{m}", "model": "gru_seq_res", "n": s["n"],
                       "logloss": s["logloss"], "mkt_logloss": s["mkt_logloss"], "acc_all": s["acc_all"],
                       "acc_top10": s["tiers"]["10%"]["acc"], "band_85_95": s["band_85_95"],
                       "broadest_tier_ge_75": s["broadest_tier_ge_75"], "promoted_live": False})
        print(f"[nba prop {m}] n={s['n']} ll={s['logloss']} mkt_ll={s['mkt_logloss']} top10={s['tiers']['10%']['acc']} band={s['band_85_95']}", flush=True)


def main():
    data_dir = Path(sys.argv[1]); prop_path = Path(sys.argv[2]); out_dir = Path(sys.argv[3])
    out_dir.mkdir(parents=True, exist_ok=True)
    print("device", DEVICE, torch.cuda.get_device_name(0) if DEVICE == "cuda" else "", flush=True)
    results, ledger = [], []
    run_games(data_dir, out_dir, results, ledger)
    try:
        run_nba_props(prop_path, out_dir, results, ledger)
    except Exception as e:
        print("props failed:", repr(e), flush=True)
    (out_dir / "gb215_deep_results.json").write_text(json.dumps(results, indent=1))
    with open(out_dir / "gb215_ledger_rows.jsonl", "w") as f:
        for r in ledger:
            f.write(json.dumps(r) + "\n")
    (out_dir / "DONE").write_text("ok")
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
