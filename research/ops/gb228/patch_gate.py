from pathlib import Path
p = Path('research/live_snipe/mandatory_model_gate.py')
s = p.read_text()
def sub(old, new, n=1):
    global s
    c = s.count(old)
    assert c == n, (old[:60], c)
    s = s.replace(old, new)

sub('''def recorded_model(leg: Mapping[str, Any]) -> tuple:
    cal = str(leg.get("cal_source") or "")
''', '''def recorded_model(leg: Mapping[str, Any]) -> tuple:
    # GB-228: a leg already stamped by this gate carries its in-house pre-recalibration value.
    # Re-gating uses that value (never the recalibrated model_p again: no double recalibration).
    if leg.get("canonical_version") == CANONICAL_VERSION and _f(leg.get("canonical_model_p")) is not None:
        return (_f(leg.get("canonical_model_p")), leg.get("canonical_model_generated"),
                leg.get("canonical_model_source"), "canonical_inhouse_model")
    cal = str(leg.get("cal_source") or "")
''')

sub('''DEFAULT_FLOOR = 0.85
''', '''DEFAULT_FLOOR = 0.85
# GB-228 (N-20261230-02): one canonical in-house probability per leg. After a leg passes, the gate
# stamps model_p = forward-recalibrated in-house probability (recal_p; the in-house model_p when
# recalibration is inactive), so build, acceptance and grading all read the same number.
CANONICAL_VERSION = "canonical_inhouse_recal_v1"
CANONICAL_FLAG_ENV = "MB_CANONICAL_P"


class ModelGateRejected(RuntimeError):
    """require_all_legs refusal. .rejected lists the failing legs; raised before any order is sent."""

    def __init__(self, msg: str, rejected=None):
        super().__init__(msg)
        self.rejected = list(rejected or [])


def canonical_enabled() -> bool:
    return str(os.environ.get(CANONICAL_FLAG_ENV, "1")).strip().lower() not in ("0", "off", "false", "no")


def stamp_canonical(leg: dict, v: Mapping[str, Any]) -> dict:
    """Write the canonical probability onto a leg that passed the gate. Originals are preserved."""
    mp = _f(v.get("model_p"))
    if mp is None:
        return leg
    rp = _f(v.get("recal_p"))
    cp = rp if rp is not None else mp
    if leg.get("canonical_version") != CANONICAL_VERSION:
        leg["pre_canonical"] = {k: leg.get(k) for k in ("model_p", "prob_source", "model_source",
                                                         "model_generated", "cal_p", "p_cal", "cal_source")
                                if k in leg}
    leg.update(
        canonical_version=CANONICAL_VERSION,
        canonical_p=round(cp, 6),
        canonical_model_p=round(mp, 6),
        canonical_model_source=v.get("model_source"),
        canonical_model_generated=v.get("model_generated"),
        canonical_recal_curve=v.get("recal_curve"),
        canonical_p_source="%s|%s" % (v.get("model_source"),
                                      ("forward_recal:%s" % v.get("recal_curve")) if rp is not None
                                      else "forward_recal:%s" % (v.get("forward_recal") or "inactive")),
        model_p=round(cp, 6),
        prob_source="model",
    )
    if "cal_p" in leg or "p_cal" in leg:
        # v2 market-anchored value: ranking cross-check and prebet sharp audit input only.
        leg["cal_p_role"] = "v2_market_anchored_cross_check_not_canonical"
    return leg
''')

sub('''            reasons.extend(_rr)
        except Exception as exc:  # noqa: BLE001
            info["forward_recal"] = "error: %s: %s" % (type(exc).__name__, exc)
''', '''            reasons.extend(_rr)
        except Exception as exc:  # noqa: BLE001
            info["forward_recal"] = "error: %s: %s" % (type(exc).__name__, exc)
        # GB-228 (N-20261230-01): pregame projection sanity vs the market main line, all sports.
        if live_override is None:
            try:
                from research.live_snipe import projection_sanity as _ps
                _pr, _pi = _ps.check(leg)
                info.update(_pi)
                reasons.extend(_pr)
            except Exception as exc:  # noqa: BLE001
                info["projection_sanity"] = "error: %s: %s" % (type(exc).__name__, exc)
''')

sub('''            if v.get("model_note") == "live_state_model":
                l["model_gate"].update(source=v.get("model_source"), game_state="in")
            kept.append(l)''', '''            if v.get("model_note") == "live_state_model":
                l["model_gate"].update(source=v.get("model_source"), game_state="in")
            if canonical_enabled():
                l["model_gate"]["canonical_version"] = CANONICAL_VERSION
                stamp_canonical(l, v)
            kept.append(l)''')

sub('''        raise RuntimeError("mandatory model gate rejected %d/%d legs: %s" % (
            len(res["rejected"]), len(res["kept"]) + len(res["rejected"]),
            json.dumps([{k: r.get(k) for k in ("ticker", "side", "reasons")} for r in res["rejected"]])[:1500]))''',
'''        raise ModelGateRejected("mandatory model gate rejected %d/%d legs: %s" % (
            len(res["rejected"]), len(res["kept"]) + len(res["rejected"]),
            json.dumps([{k: r.get(k) for k in ("ticker", "side", "reasons")} for r in res["rejected"]])[:1500]),
            rejected=[{k: r.get(k) for k in ("ticker", "side", "reasons")} for r in res["rejected"]])''')
p.write_text(s)
print('patched')
