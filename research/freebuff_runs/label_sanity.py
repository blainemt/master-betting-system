"""CLA-004: reusable label-sanity gate for binary prediction studies."""
import numpy as np
import pandas as pd

MIN_N = 30
MIN_STD = 0.02


def _fmt(v):
    return "n/a" if v is None else "%.6f" % v


def _failure(code, message, base=None):
    out = dict(base or {})
    out.update(label_sanity="FAIL", label_sanity_code=code, promotion="PROMOTE_BLOCKED")
    out["diagnostic"] = "%s / PROMOTE_BLOCKED: %s; corr(p_mkt, y)=%s, brier(p_mkt, y)=%s, brier(1 - p_mkt, y)=%s" % (
        code, message, _fmt(out.get("corr")), _fmt(out.get("brier")), _fmt(out.get("brier_inverse")))
    return out


def check_label_sanity(p_mkt, y):
    """Check whether market probabilities are systematically inverted against binary outcomes."""
    try:
        p = np.asarray(p_mkt, dtype=float)
        yy = np.asarray(y, dtype=float)
    except (TypeError, ValueError) as e:
        return _failure("LABEL_INVALID", "cannot read probabilities or outcomes (%s)" % e)
    if p.ndim != 1 or yy.ndim != 1 or len(p) != len(yy):
        return _failure("LABEL_INVALID", "probabilities and outcomes must be aligned one-dimensional arrays")
    if not np.isfinite(p).all() or not np.isfinite(yy).all():
        return _failure("LABEL_INVALID", "probabilities and outcomes must be finite")
    if ((p < 0) | (p > 1)).any():
        return _failure("LABEL_INVALID", "market probabilities must be between 0 and 1")
    if not np.isin(yy, [0.0, 1.0]).all():
        return _failure("LABEL_INVALID", "outcomes must be binary 0/1")

    n = int(len(p))
    out = {"label_sanity": "OK", "label_sanity_code": None, "promotion": None,
           "n": n, "checked": False, "corr": None, "brier": None, "brier_inverse": None,
           "std_p_mkt": None, "diagnostic": ""}
    if n == 0:
        out.update(label_sanity="SKIPPED", diagnostic="label sanity not checked: no rows")
        return out

    std = float(np.std(p))
    b = float(np.mean((p - yy) ** 2))
    bi = float(np.mean((1.0 - p - yy) ** 2))
    corr = None
    if std > 0 and float(np.std(yy)) > 0:
        corr = float(np.corrcoef(p, yy)[0, 1])
    hi, lo = yy[p > 0.6], yy[p < 0.4]
    out.update(corr=corr, brier=b, brier_inverse=bi, std_p_mkt=std)

    if n < MIN_N or std <= MIN_STD:
        out.update(label_sanity="SKIPPED",
                   diagnostic="label sanity not checked: n=%d, std(p_mkt)=%.6f (requires n >= %d and std > %.2f)"
                   % (n, std, MIN_N, MIN_STD))
        return out

    out["checked"] = True
    negative_corr = corr is not None and corr < -0.05
    reversed_buckets = (len(hi) > 0 and len(lo) > 0 and float(hi.mean()) < float(lo.mean())
                        and (corr is None or corr <= 0))
    if bi < b and (negative_corr or reversed_buckets):
        return _failure("LABEL_INVERTED", "market probabilities are inverted against outcomes (n=%d)" % n, out)
    out["diagnostic"] = "label sanity OK: n=%d, corr(p_mkt, y)=%s, brier(p_mkt, y)=%s, brier(1 - p_mkt, y)=%s" % (
        n, _fmt(corr), _fmt(b), _fmt(bi))
    return out


def check_prediction_labels(df, colmap):
    """Check pooled predictions, each market/side, and independently graded NFL home covers."""
    try:
        return _check_prediction_labels(df, colmap)
    except Exception as e:
        return _failure("LABEL_CHECK_ERROR", "%s: %s" % (type(e).__name__, e))


def _column(df, name):
    for c in df.columns:
        if str(c).lower() == name:
            return c
    return None


def _check_prediction_labels(df, colmap):
    if "outcome" not in colmap:
        return _failure("LABEL_INVALID", "missing outcome column")
    y_raw = pd.to_numeric(df[colmap["outcome"]], errors="coerce")
    work = df.loc[y_raw.notna()].copy().reset_index(drop=True)
    y = y_raw.loc[y_raw.notna()].astype(float).reset_index(drop=True)

    if "p_market" not in colmap:
        out = {"label_sanity": "SKIPPED", "label_sanity_code": None, "promotion": None,
               "n": 0, "checked": False, "corr": None, "brier": None, "brier_inverse": None,
               "std_p_mkt": None, "diagnostic": "label sanity not checked: no market probability column"}
        p = pd.Series(np.nan, index=work.index, dtype=float)
        valid = pd.Series(False, index=work.index, dtype=bool)
    else:
        p = pd.to_numeric(work[colmap["p_market"]], errors="coerce").astype(float)
        # Match frozen_evaluator's conversion of prices expressed in cents.
        if len(p) and np.isfinite(p).any() and np.nanmax(p[np.isfinite(p)]) > 1.0 + 1e-9 \
                and np.nanmax(p[np.isfinite(p)]) <= 100.0 + 1e-9:
            p = p / 100.0
        valid = np.isfinite(p) & (p >= 0) & (p <= 1)
        out = check_label_sanity(p[valid].to_numpy(), y[valid].to_numpy())
        if len(work) and not valid.any():
            out = _failure("LABEL_INVALID", "no valid market probabilities", out)

    failures = [out] if out["label_sanity"] == "FAIL" else []
    groups = []
    market = _column(work, "market")
    side = _column(work, "side")
    groupings = []
    if market is not None:
        groupings.append([market])
    if side is not None:
        groupings.append([side])
    if market is not None and side is not None:
        groupings.append([market, side])
    for cols in groupings:
        keys = work[cols].fillna("(missing)").astype(str)
        for key, idx in keys.groupby(cols[0] if len(cols) == 1 else cols, sort=False).groups.items():
            ix = pd.Index(idx)
            ix = ix[valid.loc[ix].to_numpy()]
            if len(ix) < MIN_N:
                continue
            g = check_label_sanity(p.loc[ix].to_numpy(), y.loc[ix].to_numpy())
            vals = key if isinstance(key, tuple) else (key,)
            scope = ", ".join("%s=%s" % (c, v) for c, v in zip(cols, vals))
            groups.append({"scope": scope, "label_sanity": g["label_sanity"], "n": g["n"],
                           "corr": g["corr"], "brier": g["brier"], "brier_inverse": g["brier_inverse"]})
            if g["label_sanity"] == "FAIL":
                g = dict(g)
                g["diagnostic"] += " [%s]" % scope
                failures.append(g)

    # Main-line NFL spread prices cluster near 0.5, so correlation with price cannot
    # reveal the FBQ-702 sign error. Independently re-derive labels from raw scores.
    raw = ["nfl_home_score", "nfl_away_score", "nfl_spread_line"]
    present = [c for c in raw if c in work.columns]
    if present:
        if len(present) != len(raw) or market is None:
            failures.append(_failure("LABEL_INVALID", "incomplete NFL spread verification columns", out))
        else:
            ix = work.index[work[market].astype(str).str.lower() == "nfl_spread"]
            hs = pd.to_numeric(work.loc[ix, raw[0]], errors="coerce").to_numpy(float)
            aw = pd.to_numeric(work.loc[ix, raw[1]], errors="coerce").to_numpy(float)
            line = pd.to_numeric(work.loc[ix, raw[2]], errors="coerce").to_numpy(float)
            actual = y.loc[ix].to_numpy(float)
            finite = np.isfinite(hs) & np.isfinite(aw) & np.isfinite(line)
            margin = hs - aw
            expected = (margin > line).astype(float)
            bad = (~finite) | (margin == line) | (actual != expected)
            sub_valid = valid.loc[ix].to_numpy()
            base = check_label_sanity(p.loc[ix].to_numpy()[sub_valid], actual[sub_valid])
            out["nfl_spread_verified_n"] = int(len(ix))
            out["nfl_spread_mismatches"] = int(bad.sum())
            if bad.any():
                failures.append(_failure(
                    "LABEL_INVERTED",
                    "%d/%d nfl_spread labels disagree with home_score - away_score > spread_line "
                    "(positive spread_line = home favored)" % (int(bad.sum()), int(len(ix))), base))

    if failures:
        failed = dict(failures[0])
        failed["diagnostic"] = " | ".join(dict.fromkeys(f["diagnostic"] for f in failures))
        out = failed
    elif out.get("nfl_spread_verified_n", 0) > 0 and out["label_sanity"] == "SKIPPED":
        out["label_sanity"] = "OK"
        out["checked"] = True
        out["diagnostic"] = ("label sanity OK: %d nfl_spread labels independently verified from scores; "
                             "market-price correlation check skipped because of sample size or low price variance"
                             % out["nfl_spread_verified_n"])
    elif out["label_sanity"] == "SKIPPED" and any(g["label_sanity"] == "OK" for g in groups):
        out["label_sanity"] = "OK"
        out["checked"] = True
    out["groups"] = groups
    return out
