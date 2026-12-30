#!/usr/bin/env python3
"""
GB-210 Round 2: GPU Evolutionary Bettor Society + GBDT/CatBoost Species + Real OddsAPI 0.87-0.92 Verification
Runs on NVIDIA A40 CUDA:
  - 6 Enriched Spread/Total Societies (NBA, NCAAB, NFL x SPREAD, TOTAL) with vacated minutes,
    OddsAPI sharp-vs-soft divergence, opening-to-closing steam, referee crew_z, short-window usage.
  - 4 NBA Player Prop Societies (PTS, REB, AST, 3PM) with LightGBM + CatBoost species (Parties 9 & 10)
    competing inside the nested walk-forward election against 2,048 CUDA neural/linear agents!
  - Saves strictly nested OOS per-game/per-prop predictions for real OddsAPI 0.87-0.92 alt verification
    and LLM-Persona Advisory Senator evaluation.
"""
import json
import math
import os
import time
from pathlib import Path
import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
import lightgbm as lgb
from catboost import CatBoostClassifier

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
torch.manual_seed(42)
np.random.seed(42)

NEURAL_PARTIES = [
    "SIDE_FIRST_PURIST",
    "MINUTES_ROLE_HAWK",
    "MATCHUP_NERD",
    "SHARP_MARKET_FOLLOWER",
    "CONTRARIAN_FADER",
    "FORM_MOMENTUM_HUNTER",
    "CALIBRATION_QUANT",
    "TAIL_ALT_HUNTER",
]
TREE_PARTIES = ["GBDT_LIGHTGBM_GUILD", "CATBOOST_ORDER_GUILD"]
ALL_PARTIES = NEURAL_PARTIES + TREE_PARTIES
N_NEURAL_PARTIES = len(NEURAL_PARTIES)
POP_PER_PARTY = 256
NEURAL_POP = N_NEURAL_PARTIES * POP_PER_PARTY  # 2,048 CUDA agents
HIDDEN_DIM = 4
COVERAGE_TIERS = [1.00, 0.50, 0.35, 0.20, 0.10, 0.05]

FEATURE_FAMILY_KEYWORDS = {
    "minutes_role": ["min", "starter", "star", "vacated", "miss", "blowout", "first_back", "gp_prior", "games_played", "rot_", "qb_"],
    "matchup_physicality": ["off", "def", "pace", "tempo", "efg", "tov", "orb", "ftr", "ft_rate", "pip", "epa", "cpoe", "xg", "dvp", "ps_", "net", "adj_em", "adj_oe", "adj_de"],
    "market_sharp": ["spread", "total", "p_over", "p_mkt", "move", "steam", "sharp", "soft", "skew", "fd_minus_dk", "bol_minus", "vig", "nbooks", "n_books", "n_snaps", "oa_", "line"],
    "rest_travel_officials": ["rest", "b2b", "travel", "tz_shift", "crew_z", "ref_", "days_since", "wind", "cold", "dome", "div_game", "early_season"],
    "form_momentum": ["l4_", "l5_", "l8_", "l10_", "l15_", "l20_", "accel", "trend", "momentum", "stat10", "stat_vs_line", "stat_z", "r_pts", "r_reb", "r_ast", "r_thr", "usg", "ts10", "fga", "fg3", "fta", "fouls"],
}

def classify_feature(col: str) -> str:
    cl = col.lower()
    for fam, kws in FEATURE_FAMILY_KEYWORDS.items():
        if any(k in cl for k in kws):
            return fam
    return "other"

def build_party_priors(feat_names: list[str]) -> torch.Tensor:
    F_dim = len(feat_names)
    priors = np.full((N_NEURAL_PARTIES, F_dim), 0.35, dtype=np.float32)
    fams = [classify_feature(c) for c in feat_names]
    for j, fam in enumerate(fams):
        priors[0, j] = 0.55 if fam in ("matchup_physicality", "form_momentum", "market_sharp") else 0.30
        priors[1, j] = 0.90 if fam in ("minutes_role", "rest_travel_officials") else 0.20
        priors[2, j] = 0.90 if fam in ("matchup_physicality", "rest_travel_officials") else 0.20
        priors[3, j] = 0.90 if fam == "market_sharp" else 0.25
        priors[4, j] = 0.85 if fam in ("market_sharp", "form_momentum") else 0.25
        priors[5, j] = 0.90 if fam == "form_momentum" else 0.20
        priors[6, j] = 0.65
        priors[7, j] = 0.85 if fam in ("minutes_role", "matchup_physicality", "market_sharp") else 0.30
    return torch.tensor(priors, device=DEVICE)

def safe_logit(p: torch.Tensor) -> torch.Tensor:
    p = torch.clamp(p, 0.02, 0.98)
    return torch.log(p / (1.0 - p))

def eval_tiers(probs: np.ndarray, y: np.ndarray, alt_pos: np.ndarray, alt_neg: np.ndarray, market_p: np.ndarray):
    n = len(y)
    if n == 0:
        return {}
    conf = np.abs(probs - 0.5)
    pred = (probs >= 0.5).astype(np.float32)
    correct = (pred == y).astype(np.float32)
    alt_hit = np.where(pred >= 0.5, alt_pos, alt_neg)
    order = np.argsort(-conf)
    mkt_conf = np.abs(market_p - 0.5)
    has_mkt = bool(np.any(mkt_conf > 1e-4))
    mkt_pred_all = (market_p >= 0.5).astype(np.float32)
    mkt_correct_all = (mkt_pred_all == y).astype(np.float32)
    mkt_order = np.argsort(-mkt_conf)

    out = {
        "n_total": int(n),
        "brier": float(np.mean((probs - y) ** 2)),
        "logloss": float(-np.mean(y * np.log(np.clip(probs, 1e-5, 1 - 1e-5)) + (1 - y) * np.log(np.clip(1 - probs, 1e-5, 1 - 1e-5)))),
        "tiers": {},
    }
    for cov in COVERAGE_TIERS:
        k = min(n, max(10, int(round(n * cov))))
        idx = order[:k]
        acc = float(np.mean(correct[idx]))
        alt_r = float(np.mean(alt_hit[idx]))
        # Market favorite accuracy on the SAME subset AND on market's own top-k favorites!
        mkt_same_acc = float(np.mean(mkt_correct_all[idx])) if has_mkt else 0.50
        mkt_topk_acc = float(np.mean(mkt_correct_all[mkt_order[:k]])) if has_mkt else 0.50
        out["tiers"][f"{int(cov*100)}%"] = {
            "n": int(k),
            "acc": acc,
            "alt_89_hit": alt_r,
            "mkt_same_acc": mkt_same_acc,
            "mkt_topk_acc": mkt_topk_acc,
            "delta_vs_mkt_topk": acc - mkt_topk_acc,
        }
    return out

def train_baseline_gpu(X_tr, y_tr, mp_tr, X_te, mp_te):
    F_dim = X_tr.shape[1]
    w = torch.zeros(F_dim, device=DEVICE, requires_grad=True)
    b = torch.zeros(1, device=DEVICE, requires_grad=True)
    a = torch.tensor([0.5], device=DEVICE, requires_grad=True)
    opt = torch.optim.Adam([w, b, a], lr=0.05)
    ml_tr = safe_logit(mp_tr)
    for _ in range(160):
        opt.zero_grad()
        loss = F.binary_cross_entropy_with_logits(X_tr @ w + b + a * ml_tr, y_tr) + 0.02 * (w * w).mean()
        loss.backward()
        opt.step()
    with torch.no_grad():
        p_lin = torch.sigmoid(X_te @ w + b + a * safe_logit(mp_te))

    w1 = (torch.randn(F_dim, 32, device=DEVICE) * (1.0 / math.sqrt(F_dim))).requires_grad_(True)
    b1 = torch.zeros(32, device=DEVICE, requires_grad=True)
    w2 = (torch.randn(32, 1, device=DEVICE) * 0.1).requires_grad_(True)
    b2 = torch.zeros(1, device=DEVICE, requires_grad=True)
    a2 = torch.tensor([0.5], device=DEVICE, requires_grad=True)
    opt2 = torch.optim.Adam([w1, b1, w2, b2, a2], lr=0.01, weight_decay=1e-2)
    for _ in range(130):
        opt2.zero_grad()
        h = F.gelu(X_tr @ w1 + b1)
        loss = F.binary_cross_entropy_with_logits((h @ w2).squeeze(-1) + b2 + a2 * ml_tr, y_tr)
        loss.backward()
        opt2.step()
    with torch.no_grad():
        p_mlp = torch.sigmoid((F.gelu(X_te @ w1 + b1) @ w2).squeeze(-1) + b2 + a2 * safe_logit(mp_te))
    return (0.5 * p_lin + 0.5 * p_mlp).detach().cpu().numpy()

def train_tree_species(X_tr_np, y_tr_np, X_val_np, X_te_np, feat_names):
    """
    Train Party 9 (GBDT_LIGHTGBM_GUILD: 6 diverse LightGBM agents)
    and Party 10 (CATBOOST_ORDER_GUILD: 6 diverse CatBoost agents)
    strictly on train_eras, predicting on val_era (election) and test_era (governing)!
    """
    val_preds = []
    te_preds = []
    species_tags = []

    # Feature-family masks for specialist tree agents
    fams = [classify_feature(c) for c in feat_names]
    all_idx = list(range(len(feat_names)))
    mkt_min_idx = [i for i, f in enumerate(fams) if f in ("market_sharp", "minutes_role", "rest_travel_officials")]
    if len(mkt_min_idx) < 5: mkt_min_idx = all_idx
    match_form_idx = [i for i, f in enumerate(fams) if f in ("matchup_physicality", "form_momentum", "market_sharp")]
    if len(match_form_idx) < 5: match_form_idx = all_idx

    # Party 9: 6 diverse LightGBM agents
    lgb_cfgs = [
        {"max_depth": 3, "num_leaves": 7, "learning_rate": 0.03, "n_estimators": 140, "colsample_bytree": 0.6, "reg_lambda": 5.0, "cols": all_idx},
        {"max_depth": 4, "num_leaves": 15, "learning_rate": 0.03, "n_estimators": 160, "colsample_bytree": 0.5, "reg_lambda": 8.0, "cols": all_idx},
        {"max_depth": 5, "num_leaves": 23, "learning_rate": 0.025, "n_estimators": 180, "colsample_bytree": 0.4, "reg_lambda": 12.0, "cols": all_idx},
        {"max_depth": 3, "num_leaves": 7, "learning_rate": 0.04, "n_estimators": 120, "colsample_bytree": 0.8, "reg_lambda": 6.0, "cols": mkt_min_idx},
        {"max_depth": 4, "num_leaves": 12, "learning_rate": 0.03, "n_estimators": 140, "colsample_bytree": 0.7, "reg_lambda": 6.0, "cols": match_form_idx},
        {"max_depth": 2, "num_leaves": 4, "learning_rate": 0.05, "n_estimators": 160, "colsample_bytree": 0.5, "reg_lambda": 10.0, "cols": all_idx},
    ]
    for i, cfg in enumerate(lgb_cfgs):
        cols = cfg["cols"]
        clf = lgb.LGBMClassifier(
            max_depth=cfg["max_depth"], num_leaves=cfg["num_leaves"], learning_rate=cfg["learning_rate"],
            n_estimators=cfg["n_estimators"], colsample_bytree=cfg["colsample_bytree"],
            subsample=0.8, subsample_freq=1, reg_lambda=cfg["reg_lambda"], min_child_samples=40,
            random_state=100 + i, n_jobs=4, verbose=-1
        )
        clf.fit(X_tr_np[:, cols], y_tr_np)
        val_preds.append(clf.predict_proba(X_val_np[:, cols])[:, 1].astype(np.float32))
        te_preds.append(clf.predict_proba(X_te_np[:, cols])[:, 1].astype(np.float32))
        species_tags.append(("GBDT_LIGHTGBM_GUILD", f"LGB_{i}"))

    # Party 10: 6 diverse CatBoost agents (oblivious trees!)
    cb_cfgs = [
        {"depth": 4, "iterations": 220, "learning_rate": 0.035, "l2_leaf_reg": 6.0, "cols": all_idx},
        {"depth": 5, "iterations": 240, "learning_rate": 0.03, "l2_leaf_reg": 10.0, "cols": all_idx},
        {"depth": 6, "iterations": 220, "learning_rate": 0.025, "l2_leaf_reg": 15.0, "cols": all_idx},
        {"depth": 4, "iterations": 200, "learning_rate": 0.04, "l2_leaf_reg": 8.0, "cols": mkt_min_idx},
        {"depth": 4, "iterations": 200, "learning_rate": 0.04, "l2_leaf_reg": 8.0, "cols": match_form_idx},
        {"depth": 3, "iterations": 260, "learning_rate": 0.03, "l2_leaf_reg": 12.0, "cols": all_idx},
    ]
    for i, cfg in enumerate(cb_cfgs):
        cols = cfg["cols"]
        cb = CatBoostClassifier(
            depth=cfg["depth"], iterations=cfg["iterations"], learning_rate=cfg["learning_rate"],
            l2_leaf_reg=cfg["l2_leaf_reg"], random_seed=200 + i, thread_count=4, verbose=0
        )
        cb.fit(X_tr_np[:, cols], y_tr_np)
        val_preds.append(cb.predict_proba(X_val_np[:, cols])[:, 1].astype(np.float32))
        te_preds.append(cb.predict_proba(X_te_np[:, cols])[:, 1].astype(np.float32))
        species_tags.append(("CATBOOST_ORDER_GUILD", f"CB_{i}"))

    return np.stack(val_preds, axis=0), np.stack(te_preds, axis=0), species_tags

class NeuralBettorSocietyGPU:
    def __init__(self, feat_names: list[str], seed: int = 42):
        g = torch.Generator(device=DEVICE).manual_seed(seed)
        self.feat_names = feat_names
        self.F = len(feat_names)
        self.party_ids = torch.arange(N_NEURAL_PARTIES, device=DEVICE).repeat_interleave(POP_PER_PARTY)
        self.priors = build_party_priors(feat_names)
        self.mask = (torch.rand((NEURAL_POP, self.F), device=DEVICE, generator=g) < self.priors[self.party_ids]).float()
        empty = self.mask.sum(dim=1) < 3
        if empty.any():
            self.mask[empty, :min(5, self.F)] = 1.0
        self.W = torch.randn((NEURAL_POP, self.F), device=DEVICE, generator=g) * (0.15 / math.sqrt(self.F))
        self.U = torch.randn((NEURAL_POP, self.F, HIDDEN_DIM), device=DEVICE, generator=g) * (0.15 / math.sqrt(self.F))
        self.V = torch.randn((NEURAL_POP, HIDDEN_DIM), device=DEVICE, generator=g) * 0.10
        self.b = torch.zeros(NEURAL_POP, device=DEVICE)
        alpha_init = torch.zeros(NEURAL_POP, device=DEVICE)
        for p_idx, pname in enumerate(NEURAL_PARTIES):
            sl = slice(p_idx * POP_PER_PARTY, (p_idx + 1) * POP_PER_PARTY)
            if pname == "SHARP_MARKET_FOLLOWER":
                alpha_init[sl] = torch.empty(POP_PER_PARTY, device=DEVICE).uniform_(0.4, 1.3)
            elif pname == "CONTRARIAN_FADER":
                alpha_init[sl] = torch.empty(POP_PER_PARTY, device=DEVICE).uniform_(-0.9, -0.1)
            else:
                alpha_init[sl] = torch.empty(POP_PER_PARTY, device=DEVICE).uniform_(-0.2, 0.8)
        self.alpha = alpha_init
        self.log_temp = torch.empty(NEURAL_POP, device=DEVICE).uniform_(-0.3, 0.3)
        self.l2_reg = torch.empty(NEURAL_POP, device=DEVICE).uniform_(0.008, 0.18)
        self.l2_reg[6 * POP_PER_PARTY : 7 * POP_PER_PARTY] *= 2.5

    def forward_probs(self, X: torch.Tensor, mp: torch.Tensor) -> torch.Tensor:
        mp_logit = safe_logit(mp)
        Wm = self.W * self.mask
        lin = Wm @ X.T
        h = torch.tanh(torch.einsum("nf,pfh->pnh", X, self.U * self.mask.unsqueeze(-1)))
        nonlin = torch.einsum("pnh,ph->pn", h, self.V)
        temp = torch.exp(torch.clamp(self.log_temp, -0.8, 1.0)).unsqueeze(1)
        logits = torch.clamp((lin + 0.35 * nonlin + self.b.unsqueeze(1) + self.alpha.unsqueeze(1) * mp_logit.unsqueeze(0)) / temp, -12.0, 12.0)
        return torch.sigmoid(logits)

    def grow_up(self, X_tr, y_tr, mp_tr, ap_tr, an_tr, steps: int = 28):
        mp_logit = safe_logit(mp_tr)
        N = X_tr.shape[0]
        W = self.W.clone().detach().requires_grad_(True)
        U = self.U.clone().detach().requires_grad_(True)
        V = self.V.clone().detach().requires_grad_(True)
        b = self.b.clone().detach().requires_grad_(True)
        alpha = self.alpha.clone().detach().requires_grad_(True)
        log_temp = self.log_temp.clone().detach().requires_grad_(True)
        brier_w = torch.full((NEURAL_POP,), 0.25, device=DEVICE)
        brier_w[6 * POP_PER_PARTY : 7 * POP_PER_PARTY] = 0.80
        alt_w = torch.full((NEURAL_POP,), 0.05, device=DEVICE)
        alt_w[7 * POP_PER_PARTY : 8 * POP_PER_PARTY] = 0.45
        opt = torch.optim.Adam([W, U, V, b, alpha, log_temp], lr=0.04)
        for _ in range(steps):
            if N > 10000:
                idx = torch.randint(0, N, (8192,), device=DEVICE)
                Xb, yb, mpl, ap, an = X_tr[idx], y_tr[idx], mp_logit[idx], ap_tr[idx], an_tr[idx]
            else:
                Xb, yb, mpl, ap, an = X_tr, y_tr, mp_logit, ap_tr, an_tr
            opt.zero_grad()
            Wm = W * self.mask
            lin = Wm @ Xb.T
            h = torch.tanh(torch.einsum("nf,pfh->pnh", Xb, U * self.mask.unsqueeze(-1)))
            nonlin = torch.einsum("pnh,ph->pn", h, V)
            temp = torch.exp(torch.clamp(log_temp, -0.8, 1.0)).unsqueeze(1)
            logits = torch.clamp((lin + 0.35 * nonlin + b.unsqueeze(1) + alpha.unsqueeze(1) * mpl.unsqueeze(0)) / temp, -12.0, 12.0)
            probs = torch.sigmoid(logits)
            bce = F.binary_cross_entropy_with_logits(logits, yb.unsqueeze(0).expand(NEURAL_POP, -1), reduction="none").mean(dim=1)
            brier = ((probs - yb.unsqueeze(0)) ** 2).mean(dim=1)
            exp_alt = (probs * ap.unsqueeze(0) + (1.0 - probs) * an.unsqueeze(0)).mean(dim=1)
            reg = self.l2_reg * ((Wm * Wm).mean(dim=1) + 0.5 * (U * U).mean(dim=(1, 2)) + 0.5 * (V * V).mean(dim=1))
            (bce + brier_w * brier - alt_w * exp_alt + reg).sum().backward()
            opt.step()
        self.W, self.U, self.V, self.b = W.detach(), U.detach(), V.detach(), b.detach()
        self.alpha = torch.clamp(alpha.detach(), -1.5, 1.8)
        self.log_temp = torch.clamp(log_temp.detach(), -0.8, 1.0)

    @torch.no_grad()
    def reproduce(self, neural_votes: torch.Tensor):
        n_elite = max(8, int(0.20 * POP_PER_PARTY))
        n_breed = int(0.60 * POP_PER_PARTY)
        n_immig = POP_PER_PARTY - n_elite - n_breed
        new_W, new_U, new_V, new_b = self.W.clone(), self.U.clone(), self.V.clone(), self.b.clone()
        new_a, new_lt, new_m, new_l2 = self.alpha.clone(), self.log_temp.clone(), self.mask.clone(), self.l2_reg.clone()
        for p_idx in range(N_NEURAL_PARTIES):
            s, e = p_idx * POP_PER_PARTY, (p_idx + 1) * POP_PER_PARTY
            order = torch.argsort(neural_votes[s:e], descending=True) + s
            elites = order[:n_elite]
            pool = order[:max(16, int(0.40 * POP_PER_PARTY))]
            p1 = pool[torch.randint(0, len(pool), (n_breed,), device=DEVICE)]
            p2 = pool[torch.randint(0, len(pool), (n_breed,), device=DEVICE)]
            bl = torch.rand((n_breed, 1), device=DEVICE)
            de, db, di = slice(s, s + n_elite), slice(s + n_elite, s + n_elite + n_breed), slice(s + n_elite + n_breed, e)
            new_W[de], new_U[de], new_V[de], new_b[de] = self.W[elites], self.U[elites], self.V[elites], self.b[elites]
            new_a[de], new_lt[de], new_m[de], new_l2[de] = self.alpha[elites], self.log_temp[elites], self.mask[elites], self.l2_reg[elites]
            new_W[db] = bl * self.W[p1] + (1 - bl) * self.W[p2] + torch.randn((n_breed, self.F), device=DEVICE) * 0.03
            new_U[db] = bl.unsqueeze(-1) * self.U[p1] + (1 - bl.unsqueeze(-1)) * self.U[p2] + torch.randn((n_breed, self.F, HIDDEN_DIM), device=DEVICE) * 0.03
            new_V[db] = bl * self.V[p1] + (1 - bl) * self.V[p2] + torch.randn((n_breed, HIDDEN_DIM), device=DEVICE) * 0.02
            new_b[db] = 0.5 * (self.b[p1] + self.b[p2]) + torch.randn(n_breed, device=DEVICE) * 0.02
            new_a[db] = torch.clamp(0.5 * (self.alpha[p1] + self.alpha[p2]) + torch.randn(n_breed, device=DEVICE) * 0.08, -1.5, 1.8)
            new_lt[db] = torch.clamp(0.5 * (self.log_temp[p1] + self.log_temp[p2]) + torch.randn(n_breed, device=DEVICE) * 0.05, -0.8, 1.0)
            cm = torch.where(torch.rand((n_breed, self.F), device=DEVICE) < 0.5, self.mask[p1], self.mask[p2])
            new_m[db] = torch.where(torch.rand((n_breed, self.F), device=DEVICE) < 0.04, 1.0 - cm, cm)
            new_l2[db] = torch.clamp(0.5 * (self.l2_reg[p1] + self.l2_reg[p2]) * torch.exp(torch.randn(n_breed, device=DEVICE) * 0.15), 0.002, 0.5)
            new_W[di] = torch.randn((n_immig, self.F), device=DEVICE) * (0.15 / math.sqrt(self.F))
            new_U[di] = torch.randn((n_immig, self.F, HIDDEN_DIM), device=DEVICE) * (0.15 / math.sqrt(self.F))
            new_V[di] = torch.randn((n_immig, HIDDEN_DIM), device=DEVICE) * 0.10
            new_b[di] = 0.0
            new_m[di] = (torch.rand((n_immig, self.F), device=DEVICE) < self.priors[p_idx].unsqueeze(0)).float()
        self.W, self.U, self.V, self.b, self.alpha, self.log_temp, self.mask, self.l2_reg = new_W, new_U, new_V, new_b, new_a, new_lt, new_m, new_l2

def run_hybrid_society(name: str, df: pd.DataFrame, feat_names: list[str], sport: str, market: str, out_dir: Path):
    t0 = time.time()
    eras = sorted(df["era"].unique().tolist())
    if len(eras) < 4:
        return None
    society = NeuralBettorSocietyGPU(feat_names, seed=100 + abs(hash(name)) % 1000)
    start_k = max(2, len(eras) - 8)

    oos_records = []
    era_logs = []
    party_wins = {}
    tree_seat_share = []

    for k in range(start_k, len(eras)):
        tr_eras, val_era, te_era = eras[:k - 1], eras[k - 1], eras[k]
        df_tr = df[df["era"].isin(tr_eras)]
        df_val = df[df["era"] == val_era]
        df_te = df[df["era"] == te_era]
        if len(df_tr) < 150 or len(df_val) < 40 or len(df_te) < 40:
            continue

        X_tr_raw = df_tr[feat_names].to_numpy(dtype=np.float32)
        med = np.nanmedian(X_tr_raw, axis=0)
        med = np.where(np.isnan(med), 0.0, med)
        X_tr_imp = np.where(np.isnan(X_tr_raw), med, X_tr_raw)
        mu = X_tr_imp.mean(axis=0)
        sd = np.where(X_tr_imp.std(axis=0) < 1e-6, 1.0, X_tr_imp.std(axis=0))

        def prep(d):
            raw = d[feat_names].to_numpy(dtype=np.float32)
            imp = np.where(np.isnan(raw), med, raw)
            std = np.clip((imp - mu) / sd, -5.0, 5.0)
            return (
                imp, std,
                torch.tensor(std, dtype=torch.float32, device=DEVICE),
                torch.tensor(d["y"].to_numpy(dtype=np.float32), device=DEVICE),
                torch.tensor(d["market_p"].to_numpy(dtype=np.float32), device=DEVICE),
                torch.tensor(d["alt_hit_pos"].to_numpy(dtype=np.float32), device=DEVICE),
                torch.tensor(d["alt_hit_neg"].to_numpy(dtype=np.float32), device=DEVICE),
            )

        X_tr_imp, _, X_tr, y_tr, mp_tr, ap_tr, an_tr = prep(df_tr)
        X_val_imp, _, X_val, y_val, mp_val, ap_val, an_val = prep(df_val)
        X_te_imp, _, X_te, y_te, mp_te, ap_te, an_te = prep(df_te)

        # 1. Grow up 2,048 CUDA neural agents
        society.grow_up(X_tr, y_tr, mp_tr, ap_tr, an_tr, steps=28)
        with torch.no_grad():
            p_val_neural = society.forward_probs(X_val, mp_val)  # (2048, N_val)
            p_te_neural = society.forward_probs(X_te, mp_te)     # (2048, N_te)

        # 2. Grow up Party 9 (LightGBM) & Party 10 (CatBoost) on same train_eras!
        y_tr_np = df_tr["y"].to_numpy(dtype=np.int32)
        p_val_tree_np, p_te_tree_np, tree_tags = train_tree_species(X_tr_imp, y_tr_np, X_val_imp, X_te_imp, feat_names)
        p_val_tree = torch.tensor(p_val_tree_np, dtype=torch.float32, device=DEVICE)  # (12, N_val)
        p_te_tree = torch.tensor(p_te_tree_np, dtype=torch.float32, device=DEVICE)    # (12, N_te)

        # Combine ALL 2,060 agents for unified Primary Election on UNSEEN val_era!
        p_val_all = torch.cat([p_val_neural, p_val_tree], dim=0)
        p_te_all = torch.cat([p_te_neural, p_te_tree], dim=0)
        party_of_agent = [NEURAL_PARTIES[i // POP_PER_PARTY] for i in range(NEURAL_POP)] + [t[0] for t in tree_tags]

        with torch.no_grad():
            N_val = X_val.shape[0]
            preds = (p_val_all >= 0.5).float()
            correct = (preds == y_val.unsqueeze(0)).float()
            acc_all = correct.mean(dim=1)
            conf = torch.abs(p_val_all - 0.5)
            k35 = max(10, int(0.35 * N_val))
            top_idx = torch.topk(conf, k=k35, dim=1).indices
            acc_35 = torch.gather(correct, 1, top_idx).mean(dim=1)
            alt_hit = torch.where(preds >= 0.5, ap_val.unsqueeze(0), an_val.unsqueeze(0))
            alt_35 = torch.gather(alt_hit, 1, top_idx).mean(dim=1)
            brier = ((p_val_all - y_val.unsqueeze(0)) ** 2).mean(dim=1)
            mkt_brier = ((mp_val - y_val) ** 2).mean()
            brier_skill = (mkt_brier - brier) / torch.clamp(mkt_brier, min=0.05)
            pr = preds.mean(dim=1)
            collapse_pen = torch.where((pr < 0.05) | (pr > 0.95), 0.10, 0.0)
            fitness = 0.40 * acc_all + 0.35 * acc_35 + 0.20 * brier_skill + 0.15 * alt_35 - 0.25 * brier - collapse_pen

            # Elect President & 64-agent Hybrid Parliament (max 10 per party, tree guilds eligible!)
            sorted_idx = torch.argsort(fitness, descending=True).tolist()
            pres_idx = sorted_idx[0]
            pres_party = party_of_agent[pres_idx]
            party_wins[pres_party] = party_wins.get(pres_party, 0) + 1

            parl_idx = []
            p_counts = {}
            for idx in sorted_idx:
                pn = party_of_agent[idx]
                if p_counts.get(pn, 0) < 10:
                    parl_idx.append(idx)
                    p_counts[pn] = p_counts.get(pn, 0) + 1
                    if len(parl_idx) >= 64:
                        break
            parl_scores = fitness[parl_idx]
            parl_w = torch.softmax((parl_scores - parl_scores.max()) * 20.0, dim=0)
            tree_w_share = float(sum(float(parl_w[j].item()) for j, idx in enumerate(parl_idx) if idx >= NEURAL_POP))
            tree_seat_share.append(tree_w_share)

            # Governing predictions on strictly unseen test_era!
            p_parl = (p_te_all[parl_idx] * parl_w.unsqueeze(1)).sum(dim=0).cpu().numpy()
            p_pres = p_te_all[pres_idx].cpu().numpy()
            p_lgb_avg = p_te_tree[:6].mean(dim=0).cpu().numpy()
            p_cb_avg = p_te_tree[6:].mean(dim=0).cpu().numpy()

            # Reproduce neural society for next era
            society.reproduce(fitness[:NEURAL_POP])

        # Baseline trained on train + val
        p_base = train_baseline_gpu(torch.cat([X_tr, X_val], 0), torch.cat([y_tr, y_val], 0), torch.cat([mp_tr, mp_val], 0), X_te, mp_te)

        rec = pd.DataFrame({
            "era": int(te_era),
            "game_date": df_te["game_date"].values,
            "game_id": df_te["game_id"].astype(str).values if "game_id" in df_te.columns else "",
            "oa_event_id": df_te["oa_event_id"].astype(str).values if "oa_event_id" in df_te.columns else "",
            "home_team": df_te["home_team"].astype(str).values if "home_team" in df_te.columns else "",
            "away_team": df_te["away_team"].astype(str).values if "away_team" in df_te.columns else "",
            "player": df_te["player"].astype(str).values if "player" in df_te.columns else "",
            "y": df_te["y"].to_numpy(dtype=np.float32),
            "market_p": df_te["market_p"].to_numpy(dtype=np.float32),
            "alt_hit_pos": df_te["alt_hit_pos"].to_numpy(dtype=np.float32),
            "alt_hit_neg": df_te["alt_hit_neg"].to_numpy(dtype=np.float32),
            "p_parl": p_parl.astype(np.float32),
            "p_pres": p_pres.astype(np.float32),
            "p_base": p_base.astype(np.float32),
            "p_lgb": p_lgb_avg.astype(np.float32),
            "p_cb": p_cb_avg.astype(np.float32),
        })
        oos_records.append(rec)
        y_te_np = rec["y"].to_numpy()
        era_logs.append({
            "test_era": int(te_era), "n_test": int(len(y_te_np)),
            "president_party": pres_party, "tree_vote_share": tree_w_share,
            "parl_acc": float(np.mean((p_parl >= 0.5) == y_te_np)),
            "base_acc": float(np.mean((p_base >= 0.5) == y_te_np)),
            "lgb_acc": float(np.mean((p_lgb_avg >= 0.5) == y_te_np)),
            "cb_acc": float(np.mean((p_cb_avg >= 0.5) == y_te_np)),
        })

    if not oos_records:
        return None
    full_oos = pd.concat(oos_records, ignore_index=True)
    full_oos.to_parquet(out_dir / f"oos_{name}.parquet", index=False)

    y_all = full_oos["y"].to_numpy()
    mp_all = full_oos["market_p"].to_numpy()
    ap_all = full_oos["alt_hit_pos"].to_numpy()
    an_all = full_oos["alt_hit_neg"].to_numpy()

    res_parl = eval_tiers(full_oos["p_parl"].to_numpy(), y_all, ap_all, an_all, mp_all)
    res_base = eval_tiers(full_oos["p_base"].to_numpy(), y_all, ap_all, an_all, mp_all)
    res_lgb = eval_tiers(full_oos["p_lgb"].to_numpy(), y_all, ap_all, an_all, mp_all)
    res_cb = eval_tiers(full_oos["p_cb"].to_numpy(), y_all, ap_all, an_all, mp_all)

    n_tot = len(y_all)
    parl_100 = res_parl["tiers"]["100%"]["acc"]
    base_100 = res_base["tiers"]["100%"]["acc"]
    mkt_100 = res_parl["tiers"]["100%"]["mkt_topk_acc"]
    z_vs_base = (parl_100 - base_100) / math.sqrt(max(1e-6, 2 * 0.25 / n_tot))
    z_vs_mkt = (parl_100 - mkt_100) / math.sqrt(max(1e-6, parl_100 * (1 - parl_100) / n_tot))
    era_beat = float(np.mean([e["parl_acc"] >= e["base_acc"] - 1e-9 for e in era_logs]))
    dom_party = max(party_wins.items(), key=lambda x: x[1])[0]

    elapsed = time.time() - t0
    print(
        f"[R2_HYBRID] {name:16s} | N={n_tot:5d} | "
        f"Parl 100%={parl_100*100:5.2f}% 35%={res_parl['tiers']['35%']['acc']*100:5.2f}% 10%={res_parl['tiers']['10%']['acc']*100:5.2f}% | "
        f"Base 100%={base_100*100:5.2f}% 35%={res_base['tiers']['35%']['acc']*100:5.2f}% | "
        f"LGB={res_lgb['tiers']['100%']['acc']*100:5.2f}% CB={res_cb['tiers']['100%']['acc']*100:5.2f}% | "
        f"TreeShare={np.mean(tree_seat_share)*100:4.1f}% Pres={dom_party} ({elapsed:.1f}s)",
        flush=True
    )
    return {
        "name": name, "sport": sport, "market": market,
        "n_test_eras": len(era_logs), "n_oos_games": int(n_tot),
        "dominant_party": dom_party, "party_wins": party_wins,
        "mean_tree_vote_share": float(np.mean(tree_seat_share)),
        "era_beat_rate": era_beat, "z_vs_base_100": float(z_vs_base), "z_vs_mkt_100": float(z_vs_mkt),
        "parliament": res_parl, "baseline": res_base, "lgb_guild": res_lgb, "catboost_guild": res_cb,
        "era_logs": era_logs,
    }

def main():
    base = Path(os.environ.get("SOCIETY_DIR", "/workspace/bettor_society"))
    d_r2 = base / "data_r2"
    d_r1 = base / "data"
    out_r2 = base / "out_r2"
    out_r2.mkdir(parents=True, exist_ok=True)

    print(f"=== GB-210 ROUND 2 HYBRID GPU + GBDT/CATBOOST BETTOR SOCIETY ({DEVICE}) ===", flush=True)
    with open(d_r2 / "manifest_r2.json") as f:
        m_r2 = json.load(f)
    with open(d_r1 / "manifest.json") as f:
        m_r1 = json.load(f)

    results = {}
    t0 = time.time()

    # 1. Run 6 Enriched Spread/Total Societies
    for name, meta in m_r2.items():
        df = pd.read_parquet(d_r2 / f"{name}.parquet")
        r = run_hybrid_society(name, df, meta["features"], meta["sport"], meta["market"], out_r2)
        if r: results[name] = r

    # 2. Run 4 NBA Player Prop Societies WITH LightGBM + CatBoost species!
    for pname in ["NBA_PROP_PTS", "NBA_PROP_REB", "NBA_PROP_AST", "NBA_PROP_3PM"]:
        if pname not in m_r1:
            continue
        meta = m_r1[pname]
        df = pd.read_parquet(d_r1 / f"{pname}.parquet")
        r = run_hybrid_society(f"{pname}_HYBRID", df, meta["features"], "NBA_PROP", pname, out_r2)
        if r: results[f"{pname}_HYBRID"] = r

    with open(out_r2 / "summary_r2.json", "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nROUND 2 HYBRID COMPLETE ({len(results)} societies) in {time.time() - t0:.1f}s!", flush=True)

if __name__ == "__main__":
    main()
