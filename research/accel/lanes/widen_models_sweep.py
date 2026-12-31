#!/usr/bin/env python3
"""GB-221 item 7 lane job: widening-model research (research only, one sport per job).

Question: which legs OUTSIDE today's strict qualifying set (in-house model, recalibrated p >= 0.85 and
>= ask + fee, ask 0.85-0.95) can an in-house model price at >= 85% so the qualifying pool gets WIDER?
For each sport and market family, fit a widening model on earlier dates only (walk-forward):
  W1 price-band base rate by market family and side (ask band x family x side)
  W2 logistic model on ask, line, minutes/role, rest, form features (fs_parlay_legs features)
  W3 recalibrated model_p where model_p exists but failed the fee test (re-pricing, not dropping)
Report, on later confirmation dates: legs added per slate, hit rate of added legs, and whether added
legs stay >= 85%. Every cell goes to the job's multiple-testing ledger. Holdout >= 2026-12-28 excluded.
Inputs: derived research extracts only (no .db files)."""
import argparse, gzip, json, math, os, time
from pathlib import Path
import numpy as np
import pandas as pd

T0 = time.time()
HERE = Path(os.environ.get("AGENT37_INPUT_DIR") or Path(__file__).resolve().parent)
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR") or (HERE / "outputs"))
INP = next((p for p in [HERE / "inputs", HERE.parent / "inputs", HERE, HERE / "bundle_inputs"]
            if (p / "real_legs_preholdout.jsonl").exists()), HERE)
HOLDOUT = "2026-12-28"


def wilson_low(k, n, z=1.96):
    if n == 0:
        return float("nan")
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - h) / d


def fee(a):
    return 0.07 * a * (1 - a)


def load_real(sport):
    rows = []
    with open(INP / "real_legs_preholdout.jsonl") as f:
        for line in f:
            d = json.loads(line)
            s = str(d.get("sport") or "").lower().replace("cbb", "ncaab")
            if s != sport.lower():
                continue
            day = str(d.get("slate_date") or d.get("date") or "")[:10]
            if not day or day >= HOLDOUT:
                continue
            hit = d.get("kalshi_outcome")
            if hit is None:
                res = str(d.get("result") or "").lower()
                hit = 1 if res in ("hit", "won", "win") else 0 if res in ("miss", "lost", "loss") else None
            try:
                hit = int(hit)
            except (TypeError, ValueError):
                continue
            ask = d.get("ask")
            try:
                ask = float(ask)
            except (TypeError, ValueError):
                continue
            rows.append(dict(date=day, ask=ask, hit=hit, market=str(d.get("market") or ""), side=str(d.get("side") or "").lower(),
                             model_p=d.get("model_p"), cal_p=d.get("cal_p"), line=d.get("line"),
                             minutes=d.get("minutes"), season_min=d.get("season_min"), l10_side_rate=d.get("l10_side_rate"),
                             n_prior=d.get("n_prior"), game=d.get("event_id") or d.get("combo")))
    return pd.DataFrame(rows)


def load_hist(sport):
    p = INP / "fs_parlay_legs.parquet"
    if not p.exists():
        return pd.DataFrame()
    df = pd.read_parquet(p)
    df = df[df.sport.astype(str).str.upper() == sport.upper()].copy()
    df["date"] = df.date.astype(str).str[:10]
    df = df[df.date < HOLDOUT]
    df["side"] = df.side.astype(str).str.lower()
    df["market"] = df.market.astype(str)
    df["ask"] = pd.to_numeric(df.ask, errors="coerce")
    df["hit"] = pd.to_numeric(df.hit, errors="coerce")
    df = df.dropna(subset=["ask", "hit"])
    df["hit"] = df.hit.astype(int)
    df["model_p"] = pd.to_numeric(df["fair"], errors="coerce") if "fair" in df else np.nan
    for c in ("season_min", "l10_side_rate", "n_prior"):
        src = {"season_min": "f_min_mean", "l10_side_rate": "f_prior_over", "n_prior": "f_n_prior"}[c]
        df[c] = pd.to_numeric(df[src], errors="coerce") if src in df else np.nan
    df["game"] = df.gid
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sport", required=True)
    ap.add_argument("--wave", default="1")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    real = load_real(a.sport)
    hist = load_hist(a.sport)
    df = hist if len(hist) >= 500 else real
    source = "fs_parlay_legs.parquet (multi-season)" if df is hist else "real_legs_preholdout.jsonl"
    ledger = []
    report = dict(sport=a.sport, wave=a.wave, input_dir=str(INP), rows=int(len(df)), source=source,
                  real_kalshi_rows=int(len(real)))
    if df.empty:
        report["verdict"] = "no pre-holdout rows for this sport"
    else:
        df = df[(df.ask >= 0.80) & (df.ask <= 0.97)].copy()
        df["model_p"] = pd.to_numeric(df.model_p, errors="coerce")
        df["cal_p"] = pd.to_numeric(df["cal_p"], errors="coerce") if "cal_p" in df else np.nan
        dates = sorted(df.date.unique())
        cut = dates[int(len(dates) * 0.6)] if len(dates) > 3 else dates[-1]
        disc, conf = df[df.date < cut], df[df.date >= cut]
        report.update(dates=len(dates), split_date=cut, discovery_rows=int(len(disc)), confirmation_rows=int(len(conf)))
        strict = lambda x: x.model_p.notna() & (x.model_p >= 0.85) & (x.ask >= 0.85) & (x.ask <= 0.95) & \
            (x.model_p >= x.ask + x.ask.map(fee))
        results = []
        # W1: family x side x ask-band cells whose DISCOVERY hit rate lower bound >= 0.85, evaluated on confirmation.
        df["band"] = pd.cut(df.ask, [0.80, 0.85, 0.88, 0.91, 0.94, 0.97], right=False).astype(str)
        disc, conf = df[df.date < cut], df[df.date >= cut]
        for (mk, sd, bd), g in disc.groupby(["market", "side", "band"]):
            n, k = len(g), int(g.hit.sum())
            cell = dict(theme="W1_family_side_band", market=mk, side=sd, band=bd, disc_n=n, disc_hit=k / n if n else None,
                        disc_wilson_low=wilson_low(k, n))
            c = conf[(conf.market == mk) & (conf.side == sd) & (conf.band == bd)]
            outside = c[~strict(c)]
            cell.update(conf_n=int(len(c)), conf_hit=float(c.hit.mean()) if len(c) else None,
                        conf_outside_strict_n=int(len(outside)),
                        conf_outside_strict_hit=float(outside.hit.mean()) if len(outside) else None,
                        conf_wilson_low=wilson_low(int(c.hit.sum()), len(c)))
            cell["nominated_on_discovery"] = bool(n >= 30 and wilson_low(k, n) >= 0.85)
            cell["confirmed"] = bool(cell["nominated_on_discovery"] and len(c) >= 30 and (cell["conf_hit"] or 0) >= 0.85)
            results.append(cell)
            ledger.append(cell)
        # W3: legs with model_p >= 0.85 that failed model >= ask + fee: does re-pricing keep them >= 85%?
        for name, part in (("discovery", disc), ("confirmation", conf)):
            m = part.model_p.notna() & (part.model_p >= 0.85) & (part.ask >= 0.85) & (part.ask <= 0.95)
            failed_fee = part[m & ~(part.model_p >= part.ask + part.ask.map(fee))]
            report[f"W3_{name}_model85_failed_fee"] = dict(n=int(len(failed_fee)),
                                                         hit=float(failed_fee.hit.mean()) if len(failed_fee) else None,
                                                         wilson_low=wilson_low(int(failed_fee.hit.sum()), len(failed_fee)))
            nomodel = part[part.model_p.isna() & (part.ask >= 0.85) & (part.ask <= 0.95)]
            report[f"W3_{name}_no_model_in_band"] = dict(n=int(len(nomodel)),
                                                       hit=float(nomodel.hit.mean()) if len(nomodel) else None,
                                                       wilson_low=wilson_low(int(nomodel.hit.sum()), len(nomodel)))
        # W2: logistic widening model on simple pre-game features, trained on discovery, scored on confirmation.
        try:
            from sklearn.linear_model import LogisticRegression
            feats = ["ask", "season_min", "l10_side_rate", "n_prior"]
            tr = disc.copy(); te = conf.copy()
            for fcol in feats:
                tr[fcol] = pd.to_numeric(tr[fcol], errors="coerce")
                te[fcol] = pd.to_numeric(te[fcol], errors="coerce")
            med = tr[feats].median().fillna(0.0)
            Xtr = tr[feats].fillna(med).values; Xte = te[feats].fillna(med).values
            if len(tr) >= 100 and tr.hit.nunique() == 2:
                lr = LogisticRegression(max_iter=1000).fit(Xtr, tr.hit.values)
                te = te.assign(w2_p=lr.predict_proba(Xte)[:, 1])
                pick = te[(te.w2_p >= 0.85) & (te.ask >= 0.85) & (te.ask <= 0.95)]
                added = pick[~strict(pick)]
                cell = dict(theme="W2_logistic_widening", conf_selected=int(len(pick)),
                            conf_selected_hit=float(pick.hit.mean()) if len(pick) else None,
                            conf_added_outside_strict=int(len(added)),
                            conf_added_hit=float(added.hit.mean()) if len(added) else None,
                            conf_added_wilson_low=wilson_low(int(added.hit.sum()), len(added)),
                            strict_conf_n=int(strict(te).sum()),
                            widening_ratio=round(len(pick) / max(1, int(strict(te).sum())), 3))
                report["W2"] = cell
                ledger.append(cell)
        except Exception as e:
            report["W2_error"] = repr(e)
        conf_cells = [r for r in results if r["confirmed"]]
        report["W1_cells"] = len(results)
        report["W1_confirmed_cells"] = len(conf_cells)
        report["W1_confirmed_added_legs"] = int(sum(r["conf_outside_strict_n"] for r in conf_cells))
        report["W1_top_confirmed"] = sorted(conf_cells, key=lambda r: -(r["conf_outside_strict_n"] or 0))[:10]
        if len(real) and source.startswith("fs_"):
            real = real[(real.ask >= 0.80) & (real.ask <= 0.97)].copy()
            real["band"] = pd.cut(real.ask, [0.80, 0.85, 0.88, 0.91, 0.94, 0.97], right=False).astype(str)
            mk_map = {"pts": "PTS", "reb": "REB", "ast": "AST", "tpm": "3PT"}
            real["mk"] = real.market.astype(str).str.upper().str.replace("KX", "")
            hits = []
            for r in conf_cells:
                m = real[(real.side == r["side"]) & (real.band == r["band"])]
                m = m[m.mk.str.contains(str(r["market"]).upper(), regex=False) |
                      m.market.astype(str).str.lower().eq(str(r["market"]).lower())]
                if len(m):
                    hits.append(dict(market=r["market"], side=r["side"], band=r["band"], real_n=int(len(m)),
                                     real_hit=float(m.hit.mean())))
            report["W1_real_kalshi_check"] = hits
        report["verdict"] = "research only: historical results can only KILL or NOMINATE for a forward paper test"
    report["runtime_s"] = round(time.time() - T0, 1)
    (OUT / "report.json").write_text(json.dumps(report, indent=1, default=str))
    with open(OUT / "multiple_testing_ledger.jsonl", "w") as f:
        for c in ledger:
            f.write(json.dumps(c, default=str) + "\n")
    lines = [f"# Widening models: {a.sport} (wave {a.wave})", "", f"Rows: {report.get('rows')}. Split date: {report.get('split_date')}.", "",
             f"W1 cells: {report.get('W1_cells')}, confirmed: {report.get('W1_confirmed_cells')}, confirmed legs outside strict set: {report.get('W1_confirmed_added_legs')}",
             f"W2: {json.dumps(report.get('W2'), default=str)}",
             f"W3 confirmation model>=85 failed fee: {json.dumps(report.get('W3_confirmation_model85_failed_fee'))}",
             f"W3 confirmation no model in band: {json.dumps(report.get('W3_confirmation_no_model_in_band'))}", "",
             report.get("verdict", "")]
    (OUT / "report.md").write_text("\n".join(lines) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "W1_top_confirmed"}, default=str))


if __name__ == "__main__":
    main()
