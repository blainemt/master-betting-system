#!/usr/bin/env python3
"""
GB-210: GPU Evolutionary Bettor Society ("Bettor Republic")
Runs 2,048 simulated bettor agents across 8 ideological parties per sport×market
on NVIDIA A40 CUDA, growing up walk-forward season by season with strictly nested
out-of-sample elections, Parliament/Cabinet government ensembles, baseline comparisons,
side-first alt-line survival tracking, trait distillation, and multiple-testing ledger.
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

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
torch.manual_seed(42)
np.random.seed(42)

PARTIES = [
    "SIDE_FIRST_PURIST",
    "MINUTES_ROLE_HAWK",
    "MATCHUP_NERD",
    "SHARP_MARKET_FOLLOWER",
    "CONTRARIAN_FADER",
    "FORM_MOMENTUM_HUNTER",
    "CALIBRATION_QUANT",
    "TAIL_ALT_HUNTER",
]
N_PARTIES = len(PARTIES)
POP_PER_PARTY = 256
POP_SIZE = N_PARTIES * POP_PER_PARTY  # 2,048 agents per sport×market!
HIDDEN_DIM = 4  # interaction neurons per agent
COVERAGE_TIERS = [1.00, 0.50, 0.35, 0.20, 0.10, 0.05]

FEATURE_FAMILY_KEYWORDS = {
    "minutes_role": ["min", "starter", "star", "vacated", "miss", "blowout", "first_back", "gp_prior", "games_played"],
    "matchup_physicality": ["off_rtg", "def_rtg", "pace", "tempo", "efg", "tov", "orb", "ft_rate", "pip", "epa", "cpoe", "xg", "corsi", "fenwick", "hd_shots", "dvp", "ps_", "off_vs_def", "net_rtg"],
    "market_sharp": ["closing_spread", "closing_total", "p_over", "p_move", "line_move", "sharp", "soft", "fd_minus_dk", "bol_minus", "vig", "nbooks", "n_snaps", "p_over_std", "p_over_range", "p_over_skew", "line"],
    "rest_travel_officials": ["rest", "b2b", "travel", "tz_shift", "crew_z", "days_since", "neutral_site", "conference", "week"],
    "form_momentum": ["l4_", "l5_", "l8_", "l10_", "l15_", "l20_", "l30_", "accel", "trend", "stat10", "stat_vs_line", "stat_z", "r_pts", "r_reb", "r_ast", "r_thr", "usg", "ts10", "fga", "fg3", "fta", "fouls"],
}

def classify_feature(col: str) -> str:
    cl = col.lower()
    for fam, kws in FEATURE_FAMILY_KEYWORDS.items():
        if any(k in cl for k in kws):
            return fam
    return "other"

def build_party_feature_priors(feat_names: list[str]) -> torch.Tensor:
    """Returns (N_PARTIES, F) probability of feature mask activation per party."""
    F_dim = len(feat_names)
    priors = np.full((N_PARTIES, F_dim), 0.35, dtype=np.float32)
    fams = [classify_feature(c) for c in feat_names]
    for j, fam in enumerate(fams):
        # 0: SIDE_FIRST_PURIST (balanced high-signal)
        priors[0, j] = 0.55 if fam in ("matchup_physicality", "form_momentum", "market_sharp") else 0.30
        # 1: MINUTES_ROLE_HAWK
        priors[1, j] = 0.90 if fam in ("minutes_role", "rest_travel_officials") else 0.20
        # 2: MATCHUP_NERD
        priors[2, j] = 0.90 if fam in ("matchup_physicality", "rest_travel_officials") else 0.20
        # 3: SHARP_MARKET_FOLLOWER
        priors[3, j] = 0.90 if fam == "market_sharp" else 0.25
        # 4: CONTRARIAN_FADER
        priors[4, j] = 0.85 if fam in ("market_sharp", "form_momentum") else 0.25
        # 5: FORM_MOMENTUM_HUNTER
        priors[5, j] = 0.90 if fam == "form_momentum" else 0.20
        # 6: CALIBRATION_QUANT
        priors[6, j] = 0.65
        # 7: TAIL_ALT_HUNTER
        priors[7, j] = 0.85 if fam in ("minutes_role", "matchup_physicality", "market_sharp") else 0.30
    return torch.tensor(priors, device=DEVICE)

def safe_logit(p: torch.Tensor) -> torch.Tensor:
    p = torch.clamp(p, 0.02, 0.98)
    return torch.log(p / (1.0 - p))

def eval_tiers(probs: np.ndarray, y: np.ndarray, alt_pos: np.ndarray, alt_neg: np.ndarray, market_p: np.ndarray):
    """Evaluate accuracy, Brier, log-loss, and side-first alt-line hit rate at every coverage tier."""
    n = len(y)
    if n == 0:
        return {}
    conf = np.abs(probs - 0.5)
    pred = (probs >= 0.5).astype(np.float32)
    correct = (pred == y).astype(np.float32)
    # Side-first alt-line: lean over/home -> alt_pos, lean under/away -> alt_neg
    alt_hit = np.where(pred >= 0.5, alt_pos, alt_neg)
    order = np.argsort(-conf)  # strongest lean first!

    out = {
        "n_total": int(n),
        "brier": float(np.mean((probs - y) ** 2)),
        "logloss": float(-np.mean(y * np.log(np.clip(probs, 1e-5, 1 - 1e-5)) + (1 - y) * np.log(np.clip(1 - probs, 1e-5, 1 - 1e-5)))),
        "tiers": {},
    }
    for cov in COVERAGE_TIERS:
        k = max(10, int(round(n * cov)))
        k = min(k, n)
        idx = order[:k]
        acc = float(np.mean(correct[idx]))
        alt_r = float(np.mean(alt_hit[idx]))
        # Market accuracy on the exact same subset
        mkt_pred = (market_p[idx] >= 0.5).astype(np.float32)
        mkt_acc = float(np.mean(mkt_pred == y[idx])) if np.any(np.abs(market_p[idx] - 0.5) > 1e-4) else 0.50
        out["tiers"][f"{int(cov*100)}%"] = {
            "n": int(k),
            "acc": acc,
            "alt_89_hit": alt_r,
            "mkt_acc": mkt_acc,
            "mean_conf": float(np.mean(conf[idx]) + 0.5),
        }
    return out

def train_baseline_gpu(X_tr: torch.Tensor, y_tr: torch.Tensor, mp_tr: torch.Tensor, X_te: torch.Tensor, mp_te: torch.Tensor):
    """Current-model baseline: L2-regularized Logistic + 2-layer MLP ensemble trained strictly on past eras."""
    F_dim = X_tr.shape[1]
    # 1. Logistic baseline with market logit
    w = torch.zeros(F_dim, device=DEVICE, requires_grad=True)
    b = torch.zeros(1, device=DEVICE, requires_grad=True)
    a = torch.tensor([0.5], device=DEVICE, requires_grad=True)
    opt = torch.optim.Adam([w, b, a], lr=0.05)
    ml_tr = safe_logit(mp_tr)
    for _ in range(180):
        opt.zero_grad()
        logits = X_tr @ w + b + a * ml_tr
        loss = F.binary_cross_entropy_with_logits(logits, y_tr) + 0.02 * (w * w).mean()
        loss.backward()
        opt.step()
    with torch.no_grad():
        p_lin = torch.sigmoid(X_te @ w + b + a * safe_logit(mp_te))

    # 2. Compact regularized MLP baseline
    w1 = (torch.randn(F_dim, 32, device=DEVICE) * (1.0 / math.sqrt(F_dim))).requires_grad_(True)
    b1 = torch.zeros(32, device=DEVICE, requires_grad=True)
    w2 = (torch.randn(32, 1, device=DEVICE) * 0.1).requires_grad_(True)
    b2 = torch.zeros(1, device=DEVICE, requires_grad=True)
    a2 = torch.tensor([0.5], device=DEVICE, requires_grad=True)
    opt2 = torch.optim.Adam([w1, b1, w2, b2, a2], lr=0.01, weight_decay=1e-2)
    for _ in range(140):
        opt2.zero_grad()
        h = F.gelu(X_tr @ w1 + b1)
        logits = (h @ w2).squeeze(-1) + b2 + a2 * ml_tr
        loss = F.binary_cross_entropy_with_logits(logits, y_tr)
        loss.backward()
        opt2.step()
    with torch.no_grad():
        p_mlp = torch.sigmoid((F.gelu(X_te @ w1 + b1) @ w2).squeeze(-1) + b2 + a2 * safe_logit(mp_te))
    return (0.5 * p_lin + 0.5 * p_mlp).detach().cpu().numpy()

class BettorSocietyGPU:
    """2,048 parallel simulated bettor agents on CUDA."""
    def __init__(self, feat_names: list[str], seed: int = 42):
        g = torch.Generator(device=DEVICE).manual_seed(seed)
        self.feat_names = feat_names
        self.F = len(feat_names)
        self.party_ids = torch.arange(N_PARTIES, device=DEVICE).repeat_interleave(POP_PER_PARTY)  # (P,)
        self.priors = build_party_feature_priors(feat_names)  # (N_PARTIES, F)

        # Feature specialization masks (P, F)
        p_probs = self.priors[self.party_ids]
        self.mask = (torch.rand((POP_SIZE, self.F), device=DEVICE, generator=g) < p_probs).float()
        # Ensure at least 3 features active per agent
        empty = self.mask.sum(dim=1) < 3
        if empty.any():
            self.mask[empty, :min(5, self.F)] = 1.0

        # Genome tensors
        self.W = torch.randn((POP_SIZE, self.F), device=DEVICE, generator=g) * (0.15 / math.sqrt(self.F))
        self.U = torch.randn((POP_SIZE, self.F, HIDDEN_DIM), device=DEVICE, generator=g) * (0.15 / math.sqrt(self.F))
        self.V = torch.randn((POP_SIZE, HIDDEN_DIM), device=DEVICE, generator=g) * 0.10
        self.b = torch.zeros(POP_SIZE, device=DEVICE)

        # Party-initialized market blend alpha: market followers positive, contrarians negative!
        alpha_init = torch.zeros(POP_SIZE, device=DEVICE)
        for p_idx, pname in enumerate(PARTIES):
            sl = slice(p_idx * POP_PER_PARTY, (p_idx + 1) * POP_PER_PARTY)
            if pname == "SHARP_MARKET_FOLLOWER":
                alpha_init[sl] = torch.empty(POP_PER_PARTY, device=DEVICE).uniform_(0.4, 1.3)
            elif pname == "CONTRARIAN_FADER":
                alpha_init[sl] = torch.empty(POP_PER_PARTY, device=DEVICE).uniform_(-0.9, -0.1)
            elif pname == "CALIBRATION_QUANT":
                alpha_init[sl] = torch.empty(POP_PER_PARTY, device=DEVICE).uniform_(0.2, 0.9)
            else:
                alpha_init[sl] = torch.empty(POP_PER_PARTY, device=DEVICE).uniform_(-0.2, 0.8)
        self.alpha = alpha_init
        self.log_temp = torch.empty(POP_SIZE, device=DEVICE).uniform_(-0.3, 0.3)
        self.l2_reg = torch.empty(POP_SIZE, device=DEVICE).uniform_(0.005, 0.15)
        # Calibration quant gets stronger regularization
        self.l2_reg[6 * POP_PER_PARTY : 7 * POP_PER_PARTY] *= 2.5
        self.lr = torch.empty(POP_SIZE, device=DEVICE).uniform_(0.015, 0.08)
        self.age = torch.zeros(POP_SIZE, dtype=torch.int32, device=DEVICE)
        self.lineage_id = torch.arange(POP_SIZE, dtype=torch.int32, device=DEVICE)
        self.next_lineage = POP_SIZE

    def forward_logits(self, X: torch.Tensor, mp_logit: torch.Tensor) -> torch.Tensor:
        """
        X: (N, F), mp_logit: (N,)
        Returns logits: (P, N)
        """
        Wm = self.W * self.mask  # (P, F)
        lin = Wm @ X.T  # (P, N)
        # Batched interaction pathway: X @ U -> (P, N, H)
        # Efficiently: einsum('nf,pfh->pnh', X, U)
        h = torch.tanh(torch.einsum("nf,pfh->pnh", X, self.U * self.mask.unsqueeze(-1)))
        nonlin = torch.einsum("pnh,ph->pn", h, self.V)
        temp = torch.exp(torch.clamp(self.log_temp, -0.8, 1.0)).unsqueeze(1)
        logits = (lin + 0.35 * nonlin + self.b.unsqueeze(1) + self.alpha.unsqueeze(1) * mp_logit.unsqueeze(0)) / temp
        return torch.clamp(logits, -12.0, 12.0)

    def grow_up(self, X_tr: torch.Tensor, y_tr: torch.Tensor, mp_tr: torch.Tensor,
                alt_pos_tr: torch.Tensor, alt_neg_tr: torch.Tensor, steps: int = 28):
        """Vectorized GPU 'growing up': all 2,048 agents learn simultaneously on past seasons."""
        mp_logit = safe_logit(mp_tr)
        # Subsample if huge (>25k rows) for blazing speed while keeping full distribution
        N = X_tr.shape[0]
        W = self.W.clone().detach().requires_grad_(True)
        U = self.U.clone().detach().requires_grad_(True)
        V = self.V.clone().detach().requires_grad_(True)
        b = self.b.clone().detach().requires_grad_(True)
        alpha = self.alpha.clone().detach().requires_grad_(True)
        log_temp = self.log_temp.clone().detach().requires_grad_(True)

        # Party-specific loss weights
        brier_w = torch.full((POP_SIZE,), 0.25, device=DEVICE)
        brier_w[6 * POP_PER_PARTY : 7 * POP_PER_PARTY] = 0.80  # Calibration quant
        alt_w = torch.full((POP_SIZE,), 0.05, device=DEVICE)
        alt_w[7 * POP_PER_PARTY : 8 * POP_PER_PARTY] = 0.45  # Tail alt hunter
        alt_w[0 * POP_PER_PARTY : 1 * POP_PER_PARTY] = 0.25  # Side-first purist

        opt = torch.optim.Adam([W, U, V, b, alpha, log_temp], lr=0.04)
        for step in range(steps):
            if N > 12000:
                idx = torch.randint(0, N, (8192,), device=DEVICE)
                Xb, yb, mpl, ap, an = X_tr[idx], y_tr[idx], mp_logit[idx], alt_pos_tr[idx], alt_neg_tr[idx]
            else:
                Xb, yb, mpl, ap, an = X_tr, y_tr, mp_logit, alt_pos_tr, alt_neg_tr

            opt.zero_grad()
            Wm = W * self.mask
            lin = Wm @ Xb.T
            h = torch.tanh(torch.einsum("nf,pfh->pnh", Xb, U * self.mask.unsqueeze(-1)))
            nonlin = torch.einsum("pnh,ph->pn", h, V)
            temp = torch.exp(torch.clamp(log_temp, -0.8, 1.0)).unsqueeze(1)
            logits = torch.clamp((lin + 0.35 * nonlin + b.unsqueeze(1) + alpha.unsqueeze(1) * mpl.unsqueeze(0)) / temp, -12.0, 12.0)
            probs = torch.sigmoid(logits)

            # Per-agent BCE + Brier + Alt-line survival loss + L2 reg
            bce = F.binary_cross_entropy_with_logits(logits, yb.unsqueeze(0).expand(POP_SIZE, -1), reduction="none").mean(dim=1)
            brier = ((probs - yb.unsqueeze(0)) ** 2).mean(dim=1)
            # Soft alt survival: expected alt hit under soft side-first pick
            exp_alt = (probs * ap.unsqueeze(0) + (1.0 - probs) * an.unsqueeze(0)).mean(dim=1)
            reg = self.l2_reg * ((Wm * Wm).mean(dim=1) + 0.5 * (U * U).mean(dim=(1, 2)) + 0.5 * (V * V).mean(dim=1))

            per_agent_loss = bce + brier_w * brier - alt_w * exp_alt + reg
            loss = per_agent_loss.sum()
            loss.backward()
            opt.step()

        self.W = W.detach()
        self.U = U.detach()
        self.V = V.detach()
        self.b = b.detach()
        self.alpha = torch.clamp(alpha.detach(), -1.5, 1.8)
        self.log_temp = torch.clamp(log_temp.detach(), -0.8, 1.0)
        self.age += 1

    @torch.no_grad()
    def hold_election(self, X_val: torch.Tensor, y_val: torch.Tensor, mp_val: torch.Tensor,
                      alt_pos_val: torch.Tensor, alt_neg_val: torch.Tensor):
        """
        Primary Election on UNSEEN validation era:
        Score every agent on OOS accuracy (overall & top-35%), Brier, log-loss gain, and alt-line survival.
        Then run democratic weighted voting to elect President, Cabinet (8 ministers), and Parliament (64).
        """
        mp_logit = safe_logit(mp_val)
        logits = self.forward_logits(X_val, mp_logit)  # (P, N_val)
        probs = torch.sigmoid(logits)
        N_val = X_val.shape[0]

        preds = (probs >= 0.5).float()
        correct = (preds == y_val.unsqueeze(0)).float()
        acc_all = correct.mean(dim=1)

        # Top-35% strongest-lean accuracy (feeds GB-209 & side-first conviction!)
        conf = torch.abs(probs - 0.5)
        k35 = max(10, int(0.35 * N_val))
        top_idx = torch.topk(conf, k=k35, dim=1).indices
        acc_35 = torch.gather(correct, 1, top_idx).mean(dim=1)

        # Side-first alt-line survival on top-35%
        alt_hit = torch.where(preds >= 0.5, alt_pos_val.unsqueeze(0), alt_neg_val.unsqueeze(0))
        alt_35 = torch.gather(alt_hit, 1, top_idx).mean(dim=1)

        # Calibration (Brier & log-loss)
        brier = ((probs - y_val.unsqueeze(0)) ** 2).mean(dim=1)
        mkt_brier = ((mp_val - y_val) ** 2).mean()
        brier_skill = (mkt_brier - brier) / torch.clamp(mkt_brier, min=0.05)

        # Penalty if agent collapses to predicting all 0s or all 1s
        pred_rate = preds.mean(dim=1)
        collapse_pen = torch.where((pred_rate < 0.05) | (pred_rate > 0.95), 0.10, 0.0)

        # Composite Electoral Fitness
        fitness = 0.40 * acc_all + 0.35 * acc_35 + 0.20 * brier_skill + 0.15 * alt_35 - 0.25 * brier - collapse_pen

        # Democratic voting: agents with above-median fitness cast votes weighted by their own skill
        voter_power = F.relu(fitness - fitness.median())
        voter_power = voter_power / (voter_power.sum() + 1e-8)
        # Each voter's endorsement of candidate c combines candidate fitness + agreement bonus on val errors
        # Vectorized: agreement matrix would be P×P; use exact fitness + diversity-adjusted endorsement
        # Endorsement = fitness + 0.02 * (voter-weighted prediction correlation with consensus of top voters)
        top_v = torch.topk(voter_power, k=64).indices
        voter_consensus = (probs[top_v] * voter_power[top_v].unsqueeze(1)).sum(dim=0) / (voter_power[top_v].sum() + 1e-8)
        align_bonus = -((probs - voter_consensus.unsqueeze(0)) ** 2).mean(dim=1)
        votes = fitness + 0.03 * align_bonus

        # 1. President: #1 elected agent overall
        pres_idx = int(torch.argmax(votes).item())

        # 2. Cabinet of Specialists: #1 from each of the 8 ideological parties
        cabinet_idx = []
        cabinet_scores = []
        for p_idx in range(N_PARTIES):
            s = p_idx * POP_PER_PARTY
            e = (p_idx + 1) * POP_PER_PARTY
            local_best = int(torch.argmax(votes[s:e]).item()) + s
            cabinet_idx.append(local_best)
            cabinet_scores.append(float(votes[local_best].item()))
        cab_w = torch.softmax(torch.tensor(cabinet_scores, device=DEVICE) * 15.0, dim=0)

        # 3. Parliament: Top 64 agents across niches (max 10 per party for diversity!)
        parl_idx = []
        party_counts = [0] * N_PARTIES
        sorted_all = torch.argsort(votes, descending=True).tolist()
        for idx in sorted_all:
            pid = idx // POP_PER_PARTY
            if party_counts[pid] < 10:
                parl_idx.append(idx)
                party_counts[pid] += 1
                if len(parl_idx) >= 64:
                    break
        parl_scores = votes[parl_idx]
        parl_w = torch.softmax((parl_scores - parl_scores.max()) * 20.0, dim=0)

        return {
            "fitness": fitness,
            "votes": votes,
            "acc_all": acc_all,
            "acc_35": acc_35,
            "alt_35": alt_35,
            "brier": brier,
            "pres_idx": pres_idx,
            "cabinet_idx": cabinet_idx,
            "cabinet_w": cab_w,
            "parl_idx": parl_idx,
            "parl_w": parl_w,
        }

    @torch.no_grad()
    def govern(self, X_te: torch.Tensor, mp_te: torch.Tensor, election: dict):
        """Generate strictly nested OOS predictions on unseen test era from President, Cabinet, Parliament."""
        mp_logit = safe_logit(mp_te)
        logits = self.forward_logits(X_te, mp_logit)  # (P, N_te)
        probs = torch.sigmoid(logits)

        p_pres = probs[election["pres_idx"]].cpu().numpy()
        p_cab = (probs[election["cabinet_idx"]] * election["cabinet_w"].unsqueeze(1)).sum(dim=0).cpu().numpy()
        p_parl = (probs[election["parl_idx"]] * election["parl_w"].unsqueeze(1)).sum(dim=0).cpu().numpy()
        return p_pres, p_cab, p_parl

    @torch.no_grad()
    def reproduce(self, votes: torch.Tensor):
        """Niching evolutionary step within each of the 8 parties: elitism + crossover + mutation + immigration."""
        new_W = self.W.clone()
        new_U = self.U.clone()
        new_V = self.V.clone()
        new_b = self.b.clone()
        new_alpha = self.alpha.clone()
        new_log_temp = self.log_temp.clone()
        new_mask = self.mask.clone()
        new_l2 = self.l2_reg.clone()
        new_age = self.age.clone()
        new_lin = self.lineage_id.clone()

        n_elite = max(8, int(0.20 * POP_PER_PARTY))
        n_breed = int(0.60 * POP_PER_PARTY)
        n_immig = POP_PER_PARTY - n_elite - n_breed

        for p_idx in range(N_PARTIES):
            s = p_idx * POP_PER_PARTY
            e = (p_idx + 1) * POP_PER_PARTY
            pv = votes[s:e]
            order = torch.argsort(pv, descending=True) + s

            # Elites survive unchanged
            elites = order[:n_elite]
            # Breeding pool = top 40% of party
            pool = order[:max(16, int(0.40 * POP_PER_PARTY))]
            p1 = pool[torch.randint(0, len(pool), (n_breed,), device=DEVICE)]
            p2 = pool[torch.randint(0, len(pool), (n_breed,), device=DEVICE)]
            blend = torch.rand((n_breed, 1), device=DEVICE)

            dst_b = slice(s + n_elite, s + n_elite + n_breed)
            # Copy elites into first n_elite slots
            dst_e = slice(s, s + n_elite)
            new_W[dst_e] = self.W[elites]
            new_U[dst_e] = self.U[elites]
            new_V[dst_e] = self.V[elites]
            new_b[dst_e] = self.b[elites]
            new_alpha[dst_e] = self.alpha[elites]
            new_log_temp[dst_e] = self.log_temp[elites]
            new_mask[dst_e] = self.mask[elites]
            new_l2[dst_e] = self.l2_reg[elites]
            new_age[dst_e] = self.age[elites]
            new_lin[dst_e] = self.lineage_id[elites]

            # Crossover + Gaussian mutation
            new_W[dst_b] = blend * self.W[p1] + (1 - blend) * self.W[p2] + torch.randn((n_breed, self.F), device=DEVICE) * 0.03
            new_U[dst_b] = blend.unsqueeze(-1) * self.U[p1] + (1 - blend.unsqueeze(-1)) * self.U[p2] + torch.randn((n_breed, self.F, HIDDEN_DIM), device=DEVICE) * 0.03
            new_V[dst_b] = blend * self.V[p1] + (1 - blend) * self.V[p2] + torch.randn((n_breed, HIDDEN_DIM), device=DEVICE) * 0.02
            new_b[dst_b] = 0.5 * (self.b[p1] + self.b[p2]) + torch.randn(n_breed, device=DEVICE) * 0.02
            new_alpha[dst_b] = torch.clamp(0.5 * (self.alpha[p1] + self.alpha[p2]) + torch.randn(n_breed, device=DEVICE) * 0.08, -1.5, 1.8)
            new_log_temp[dst_b] = torch.clamp(0.5 * (self.log_temp[p1] + self.log_temp[p2]) + torch.randn(n_breed, device=DEVICE) * 0.05, -0.8, 1.0)
            # Uniform mask crossover + 4% bit-flip mutation
            m_pick = (torch.rand((n_breed, self.F), device=DEVICE) < 0.5)
            child_m = torch.where(m_pick, self.mask[p1], self.mask[p2])
            flips = (torch.rand((n_breed, self.F), device=DEVICE) < 0.04)
            new_mask[dst_b] = torch.where(flips, 1.0 - child_m, child_m)
            new_l2[dst_b] = torch.clamp(0.5 * (self.l2_reg[p1] + self.l2_reg[p2]) * torch.exp(torch.randn(n_breed, device=DEVICE) * 0.15), 0.002, 0.5)
            new_age[dst_b] = 0
            new_lin[dst_b] = self.lineage_id[p1]

            # Fresh immigrants to prevent premature convergence
            dst_i = slice(s + n_elite + n_breed, e)
            new_W[dst_i] = torch.randn((n_immig, self.F), device=DEVICE) * (0.15 / math.sqrt(self.F))
            new_U[dst_i] = torch.randn((n_immig, self.F, HIDDEN_DIM), device=DEVICE) * (0.15 / math.sqrt(self.F))
            new_V[dst_i] = torch.randn((n_immig, HIDDEN_DIM), device=DEVICE) * 0.10
            new_b[dst_i] = 0.0
            new_mask[dst_i] = (torch.rand((n_immig, self.F), device=DEVICE) < self.priors[p_idx].unsqueeze(0)).float()
            new_age[dst_i] = 0
            new_lin[dst_i] = torch.arange(self.next_lineage, self.next_lineage + n_immig, dtype=torch.int32, device=DEVICE)
            self.next_lineage += n_immig

        self.W, self.U, self.V, self.b = new_W, new_U, new_V, new_b
        self.alpha, self.log_temp, self.mask, self.l2_reg = new_alpha, new_log_temp, new_mask, new_l2
        self.age, self.lineage_id = new_age, new_lin

def run_society(name: str, df: pd.DataFrame, meta: dict):
    t0 = time.time()
    feat_names = meta["features"]
    eras = sorted(df["era"].unique().tolist())
    if len(eras) < 4:
        return None

    society = BettorSocietyGPU(feat_names, seed=42 + abs(hash(name)) % 1000)
    era_logs = []

    oos_y, oos_mp, oos_ap, oos_an = [], [], [], []
    oos_pres, oos_cab, oos_parl, oos_base = [], [], [], []
    pres_weights_by_era = []
    parl_weights_by_era = []

    # Nested walk-forward:
    # For test era index k in [2 .. len(eras)-1]:
    #   train_eras = eras[:k-1]
    #   val_era    = eras[k-1]  (Primary Election)
    #   test_era   = eras[k]    (Governing — strictly unseen!)
    # Cap max test eras to last 10 eras for very long 23-season histories while using full earlier history for training!
    start_k = max(2, len(eras) - 10)

    for k in range(start_k, len(eras)):
        tr_eras = eras[:k - 1]
        val_era = eras[k - 1]
        te_era = eras[k]

        df_tr = df[df["era"].isin(tr_eras)]
        df_val = df[df["era"] == val_era]
        df_te = df[df["era"] == te_era]
        if len(df_tr) < 150 or len(df_val) < 40 or len(df_te) < 40:
            continue

        # Strictly point-in-time imputation + standardization from df_tr ONLY
        X_tr_np = df_tr[feat_names].to_numpy(dtype=np.float32)
        med = np.nanmedian(X_tr_np, axis=0)
        med = np.where(np.isnan(med), 0.0, med)
        X_tr_np = np.where(np.isnan(X_tr_np), med, X_tr_np)
        mu = X_tr_np.mean(axis=0)
        sd = X_tr_np.std(axis=0)
        sd = np.where(sd < 1e-6, 1.0, sd)

        def prep(d):
            arr = d[feat_names].to_numpy(dtype=np.float32)
            arr = np.where(np.isnan(arr), med, arr)
            arr = np.clip((arr - mu) / sd, -5.0, 5.0)
            X = torch.tensor(arr, dtype=torch.float32, device=DEVICE)
            y = torch.tensor(d["y"].to_numpy(dtype=np.float32), device=DEVICE)
            mp = torch.tensor(d["market_p"].to_numpy(dtype=np.float32), device=DEVICE)
            ap = torch.tensor(d["alt_hit_pos"].to_numpy(dtype=np.float32), device=DEVICE)
            an = torch.tensor(d["alt_hit_neg"].to_numpy(dtype=np.float32), device=DEVICE)
            return X, y, mp, ap, an

        X_tr, y_tr, mp_tr, ap_tr, an_tr = prep(df_tr)
        X_val, y_val, mp_val, ap_val, an_val = prep(df_val)
        X_te, y_te, mp_te, ap_te, an_te = prep(df_te)

        # 1. Growing up on train_eras
        society.grow_up(X_tr, y_tr, mp_tr, ap_tr, an_tr, steps=30)

        # 2. Primary Election on unseen val_era
        elec = society.hold_election(X_val, y_val, mp_val, ap_val, an_val)

        # 3. Governing on strictly unseen test_era
        p_pres, p_cab, p_parl = society.govern(X_te, mp_te, elec)

        # 4. Current-model baseline (trained on eras[:k], i.e. tr + val, generous to baseline!)
        X_tv = torch.cat([X_tr, X_val], dim=0)
        y_tv = torch.cat([y_tr, y_val], dim=0)
        mp_tv = torch.cat([mp_tr, mp_val], dim=0)
        p_base = train_baseline_gpu(X_tv, y_tv, mp_tv, X_te, mp_te)

        # Record era results
        y_te_np = df_te["y"].to_numpy(dtype=np.float32)
        mp_te_np = df_te["market_p"].to_numpy(dtype=np.float32)
        ap_te_np = df_te["alt_hit_pos"].to_numpy(dtype=np.float32)
        an_te_np = df_te["alt_hit_neg"].to_numpy(dtype=np.float32)

        oos_y.append(y_te_np)
        oos_mp.append(mp_te_np)
        oos_ap.append(ap_te_np)
        oos_an.append(an_te_np)
        oos_pres.append(p_pres)
        oos_cab.append(p_cab)
        oos_parl.append(p_parl)
        oos_base.append(p_base)

        pi = elec["pres_idx"]
        pres_party = PARTIES[pi // POP_PER_PARTY]
        pres_w = (society.W[pi] * society.mask[pi]).detach().cpu().numpy()
        pres_weights_by_era.append(pres_w)
        parl_w_mat = (society.W[elec["parl_idx"]] * society.mask[elec["parl_idx"]]).detach().cpu().numpy()
        parl_wts = elec["parl_w"].detach().cpu().numpy()[:, None]
        parl_weights_by_era.append((parl_w_mat * parl_wts).sum(axis=0))

        era_parl_acc = float(np.mean((p_parl >= 0.5) == y_te_np))
        era_base_acc = float(np.mean((p_base >= 0.5) == y_te_np))
        era_pres_acc = float(np.mean((p_pres >= 0.5) == y_te_np))

        era_logs.append({
            "test_era": int(te_era),
            "val_era": int(val_era),
            "n_test": int(len(y_te_np)),
            "president_party": pres_party,
            "president_lineage": int(society.lineage_id[pi].item()),
            "president_age": int(society.age[pi].item()),
            "president_alpha": float(society.alpha[pi].item()),
            "president_val_acc": float(elec["acc_all"][pi].item()),
            "president_val_acc35": float(elec["acc_35"][pi].item()),
            "president_test_acc": era_pres_acc,
            "parliament_test_acc": era_parl_acc,
            "baseline_test_acc": era_base_acc,
        })

        # 5. Evolutionary reproduction for next generation!
        society.reproduce(elec["votes"])

    if not oos_y:
        return None

    y_all = np.concatenate(oos_y)
    mp_all = np.concatenate(oos_mp)
    ap_all = np.concatenate(oos_ap)
    an_all = np.concatenate(oos_an)
    p_pres_all = np.concatenate(oos_pres)
    p_cab_all = np.concatenate(oos_cab)
    p_parl_all = np.concatenate(oos_parl)
    p_base_all = np.concatenate(oos_base)

    res_pres = eval_tiers(p_pres_all, y_all, ap_all, an_all, mp_all)
    res_cab = eval_tiers(p_cab_all, y_all, ap_all, an_all, mp_all)
    res_parl = eval_tiers(p_parl_all, y_all, ap_all, an_all, mp_all)
    res_base = eval_tiers(p_base_all, y_all, ap_all, an_all, mp_all)

    # Distill cross-season stable traits from Parliament weights!
    W_mat = np.stack(parl_weights_by_era, axis=0)  # (n_eras, F)
    mean_w = W_mat.mean(axis=0)
    sign_stab = np.abs(np.sign(W_mat).mean(axis=0))  # 1.0 = identical sign in every era!
    imp = np.abs(mean_w) * sign_stab
    top_f_idx = np.argsort(-imp)[:12]
    top_traits = []
    for j in top_f_idx:
        if imp[j] > 1e-4:
            top_traits.append({
                "feature": feat_names[j],
                "family": classify_feature(feat_names[j]),
                "mean_weight": float(mean_w[j]),
                "sign_stability": float(sign_stab[j]),
                "importance": float(imp[j]),
                "promote_candidate": bool(sign_stab[j] >= 0.70 and abs(mean_w[j]) >= 0.02),
            })

    # Family importance aggregation
    fam_imp = {}
    for j, fn in enumerate(feat_names):
        fam = classify_feature(fn)
        fam_imp[fam] = fam_imp.get(fam, 0.0) + float(imp[j])

    # Party win counts across eras
    party_wins = {}
    for el in era_logs:
        pp = el["president_party"]
        party_wins[pp] = party_wins.get(pp, 0) + 1
    dominant_party = max(party_wins.items(), key=lambda x: x[1])[0]
    mean_pres_alpha = float(np.mean([el["president_alpha"] for el in era_logs]))

    # Statistical significance vs baseline (100% and 35% tiers)
    n_tot = len(y_all)
    parl_100 = res_parl["tiers"]["100%"]["acc"]
    base_100 = res_base["tiers"]["100%"]["acc"]
    mkt_100 = res_parl["tiers"]["100%"]["mkt_acc"]
    se_100 = math.sqrt(max(1e-6, parl_100 * (1 - parl_100) / n_tot))
    z_vs_mkt = (parl_100 - mkt_100) / se_100
    z_vs_base = (parl_100 - base_100) / math.sqrt(max(1e-6, 2 * 0.25 / n_tot))
    # Cross-season stability: fraction of test eras where Parliament >= Baseline
    era_beat_rate = float(np.mean([el["parliament_test_acc"] >= el["baseline_test_acc"] - 1e-9 for el in era_logs]))

    elapsed = time.time() - t0
    print(
        f"[SOCIETY] {name:14s} | eras={len(era_logs):2d} N={n_tot:5d} | "
        f"Parl 100%={parl_100*100:5.2f}% 35%={res_parl['tiers']['35%']['acc']*100:5.2f}% 10%={res_parl['tiers']['10%']['acc']*100:5.2f}% | "
        f"Base 100%={base_100*100:5.2f}% 35%={res_base['tiers']['35%']['acc']*100:5.2f}% | "
        f"Alt89@20%={res_parl['tiers']['20%']['alt_89_hit']*100:5.2f}% | Pres={dominant_party} ({elapsed:.1f}s)"
    )

    return {
        "name": name,
        "sport": meta["sport"],
        "market": meta["market"],
        "n_test_eras": len(era_logs),
        "n_oos_games": int(n_tot),
        "dominant_party": dominant_party,
        "party_wins": party_wins,
        "mean_pres_alpha": mean_pres_alpha,
        "era_beat_rate": era_beat_rate,
        "z_vs_mkt_100": float(z_vs_mkt),
        "z_vs_base_100": float(z_vs_base),
        "president": res_pres,
        "cabinet": res_cab,
        "parliament": res_parl,
        "baseline": res_base,
        "top_traits": top_traits,
        "family_importance": fam_imp,
        "era_logs": era_logs,
        "elapsed_sec": float(elapsed),
    }

def main():
    base_dir = Path(os.environ.get("SOCIETY_DIR", "/workspace/bettor_society"))
    data_dir = base_dir / "data"
    out_dir = base_dir / "out"
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"=== GPU EVOLUTIONARY BETTOR SOCIETY (Device: {DEVICE}, Pop={POP_SIZE}/market) ===")
    if torch.cuda.is_available():
        print(f"GPU: {torch.cuda.get_device_name(0)} | VRAM: {torch.cuda.get_device_properties(0).total_memory / 1e9:.1f} GB")

    with open(data_dir / "manifest.json") as f:
        manifest = json.load(f)

    all_results = {}
    t_start = time.time()
    for name, meta in manifest.items():
        p = data_dir / f"{name}.parquet"
        if not p.exists():
            continue
        df = pd.read_parquet(p)
        res = run_society(name, df, meta)
        if res is not None:
            all_results[name] = res

    # Write JSON outputs
    with open(out_dir / "summary.json", "w") as f:
        json.dump(all_results, f, indent=2)

    # Write Multiple-Testing Ledger (Benjamini-Hochberg across all tested societies)
    ledger_rows = []
    pvals = []
    for name, r in all_results.items():
        # Two-sided normal approx p-value for z_vs_mkt_100 and z_vs_base_100
        z_m = r["z_vs_mkt_100"]
        p_m = math.erfc(abs(z_m) / math.sqrt(2.0))
        z_b = r["z_vs_base_100"]
        p_b = math.erfc(abs(z_b) / math.sqrt(2.0))
        pvals.append((name, p_b))
        ledger_rows.append({
            "experiment": "GB-210_bettor_society_gpu",
            "society": name,
            "n_agents": POP_SIZE,
            "n_test_eras": r["n_test_eras"],
            "n_oos": r["n_oos_games"],
            "parl_acc_100": r["parliament"]["tiers"]["100%"]["acc"],
            "base_acc_100": r["baseline"]["tiers"]["100%"]["acc"],
            "mkt_acc_100": r["parliament"]["tiers"]["100%"]["mkt_acc"],
            "parl_acc_35": r["parliament"]["tiers"]["35%"]["acc"],
            "parl_acc_10": r["parliament"]["tiers"]["10%"]["acc"],
            "parl_alt89_20": r["parliament"]["tiers"]["20%"]["alt_89_hit"],
            "era_beat_rate": r["era_beat_rate"],
            "z_vs_mkt": z_m,
            "p_vs_mkt": p_m,
            "z_vs_base": z_b,
            "p_vs_base": p_b,
            "holdout_touched": False,
        })
    # BH FDR adjustment on p_vs_base
    m = len(ledger_rows)
    order = sorted(range(m), key=lambda i: ledger_rows[i]["p_vs_base"])
    for rank, idx in enumerate(order, 1):
        bh = min(1.0, ledger_rows[idx]["p_vs_base"] * m / rank)
        ledger_rows[idx]["bh_fdr_vs_base"] = bh
        ledger_rows[idx]["promote_gate_pass"] = bool(
            ledger_rows[idx]["parl_acc_100"] > ledger_rows[idx]["base_acc_100"]
            and ledger_rows[idx]["era_beat_rate"] >= 0.60
            and bh < 0.10
        )

    with open(out_dir / "multiple_testing_ledger.jsonl", "w") as f:
        for row in ledger_rows:
            f.write(json.dumps(row) + "\n")

    print(f"\nALL {len(all_results)} SOCIETIES COMPLETE in {time.time() - t_start:.1f}s!")

if __name__ == "__main__":
    main()
