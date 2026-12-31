from pathlib import Path
e = Path('research/live_snipe/exposure_report.py')
es = e.read_text()
old = '''    if len(parts) >= 2:
        m = re.match(r"^\\d{2}[A-Z]{3}\\d{2}(.*)$", parts[1])
        return parts[1] if not m else parts[1]
    return t'''
assert es.count(old) == 1, 'exp'
es = es.replace(old, '''    if len(parts) >= 2:
        return parts[1]
    return t''')
e.write_text(es)

p = Path('research/live_snipe/fast_parlay_placer.py')
s = p.read_text()
def sub(old, new, n=1):
    global s
    c = s.count(old)
    assert c == n, (old[:80], c)
    s = s.replace(old, new)

# 1) helpers defined next to _bp95_note_accepted (inside the live wave scope)
sub('''        def accept_one(r):
            if str(r.get("decision") or "").startswith("refuse_duplicate_combo"):
                return r
''', '''        # ---------------- GB-228 final-check repair + exposure ----------------
        gb228_wave_tickets: list = []   # accepted in this wave: {ticket, dollars, legs}
        try:
            from research.live_snipe import exposure_report as _gb228_exp
            gb228_prior = _gb228_exp.prior_exposure(ledger_path, slate_date) if ledger_path else []
        except Exception as _exc:
            _gb228_exp, gb228_prior = None, []
            wave_report["gb228_exposure_error"] = "%s: %s" % (type(_exc).__name__, _exc)

        def _gb228_refresh_asks(r):
            """N-20261230-04: re-read live asks for the final legs (same source as the kq accept gate)."""
            legs = r.get("legs") or []
            if not legs or r.get("_accept_attempted") or r.get("placed"):
                return
            try:
                mk, _errs = fetch_markets(transport, [l.get("ticker") for l in legs], workers=min(16, len(legs)))
            except BudgetExceeded:
                raise
            except Exception as exc:
                r["gb228_ask_refresh_error"] = "%s: %s" % (type(exc).__name__, exc)
                return
            changed, new = [], []
            for l in legs:
                m = mk.get(l.get("ticker"))
                if not m:
                    new.append(l)
                    continue
                f = refresh_leg(l, m)
                if _f(f.get("side_ask")) != _f(l.get("side_ask")):
                    changed.append({"ticker": l.get("ticker"), "side": side_of(l),
                                    "ask_before": l.get("side_ask"), "ask_now": f.get("side_ask")})
                new.append(f)
            if changed:
                r["legs"] = new
                r["posted_mult"] = round(posted_multiplier(new), 2)
                r.setdefault("gb228_ask_refresh", []).extend(changed)

        def _gb228_final_gate(r, stage):
            from research.live_snipe.mandatory_model_gate import gate_legs
            return gate_legs(r.get("legs") or [], floor=getattr(args, "model_gate_floor", None) or 0.85,
                             ticket=str(r.get("label") or ""), path=PLACER_NAME + ":" + stage,
                             log=True, allow_trade_refresh=False, live_routing=True)

        def _gb228_repair(r, rejected, stage, max_rounds=2):
            """Replace only the legs that failed the final check, with a fresh audit and quote
            (via _ordered_repair_model), re-read live asks and re-gate. Returns (ok, gate_result)."""
            g = None
            for rnd in range(1, max_rounds + 1):
                rec = {"stage": stage, "round": rnd,
                       "rejected": [{"ticker": x.get("ticker"), "side": x.get("side"),
                                     "reasons": x.get("reasons")} for x in rejected or []]}
                r.setdefault("final_check_repairs", []).append(rec)
                if not ordered or not _ordered_repair_model(r, rejected):
                    rec["result"] = "no_qualifying_replacement"
                    return False, g
                _gb228_refresh_asks(r)
                g = _gb228_final_gate(r, stage + "_recheck")
                r["mandatory_model_gate"] = g["summary"]
                rec.update(result="repaired" if not g["rejected"] else "recheck_rejected",
                           legs=len(r.get("legs") or []), quote_multiple=r.get("quote_multiple"),
                           prebet_audit_verdict=(r.get("prebet_audit") or {}).get("verdict"))
                if not g["rejected"]:
                    return True, g
                rejected = g["rejected"]
            return False, g

        def _gb228_exposure(r):
            if _gb228_exp is None:
                return
            try:
                r["shared_exposure"] = _gb228_exp.ticket_exposure(
                    r.get("legs") or [], float(args.stake), list(gb228_prior) + list(gb228_wave_tickets))
                ex_ = r["shared_exposure"]
                if ex_["shared_games"] or ex_["shared_players"]:
                    print("GB-228 exposure %s: max $%.2f on one game, $%.2f on one player; shared games %s; "
                          "shared players %s" % (r.get("label"), ex_["max_game_dollars"], ex_["max_player_dollars"],
                                                 sorted(ex_["shared_games"]), sorted(ex_["shared_players"])),
                          file=sys.stderr)
            except Exception as exc:
                r["shared_exposure_error"] = "%s: %s" % (type(exc).__name__, exc)

        def accept_one(r):
            if str(r.get("decision") or "").startswith("refuse_duplicate_combo"):
                return r
''')

# 2) pre-accept gate: refresh asks first, repair through the shared helper
sub('''                # GB-198: re-run the mandatory model gate on the final legs (after swaps /
                # inversion rebuilds) immediately before accepting the quote.
                from research.live_snipe.mandatory_model_gate import gate_legs
                _g = gate_legs(r.get("legs") or [], floor=getattr(args, "model_gate_floor", None) or 0.85,
                               ticket=str(r.get("label") or ""), path=PLACER_NAME + ":pre_accept",
                               log=True, allow_trade_refresh=False, live_routing=True)
                r["mandatory_model_gate"] = _g["summary"]
                if ordered and _g["rejected"] and r.get("_quoted") and not r.get("_accept_attempted"):
                    if _ordered_repair_model(r, _g["rejected"]):
                        _g = gate_legs(r.get("legs") or [], floor=getattr(args, "model_gate_floor", None) or 0.85,
                                       ticket=str(r.get("label") or ""), path=PLACER_NAME + ":pre_accept",
                                       log=True, allow_trade_refresh=False, live_routing=True)
                        r["mandatory_model_gate"] = _g["summary"]
                if _g["rejected"] or not r.get("legs"):
                    r["decision"] = "refuse_mandatory_model_gate"
                    r["mandatory_model_gate_rejected"] = _g["rejected"]''', '''                # GB-198: re-run the mandatory model gate on the final legs (after swaps /
                # inversion rebuilds) immediately before accepting the quote.
                # GB-228 (N-20261230-04): on the live asks the kq accept gate will read; a failing
                # leg is replaced (fresh audit + quote) instead of discarding the ticket.
                _gb228_refresh_asks(r)
                _g = _gb228_final_gate(r, "pre_accept")
                r["mandatory_model_gate"] = _g["summary"]
                if ordered and _g["rejected"] and r.get("_quoted") and not r.get("_accept_attempted"):
                    _ok, _g2 = _gb228_repair(r, _g["rejected"], "pre_accept")
                    if _g2 is not None:
                        _g = _g2
                if _g["rejected"] or not r.get("legs"):
                    r["decision"] = "refuse_mandatory_model_gate"
                    r["refusal_reason"] = ("final model gate rejected %d leg(s); no qualifying replacement "
                                           "passed a fresh audit and quote" % len(_g["rejected"]))
                    r["mandatory_model_gate_rejected"] = _g["rejected"]''')

# 3) accept: audit defense-in-depth, exposure, and kq final-check repair
sub('''                accept_quoted_rung(transport, r, min_fill_ratio=args.min_fill_ratio)
                _bp95_note_accepted(r)''', '''                # GB-228 (N-20261230-05): a BLOCK/UNVERIFIED audit on the final legs (including
                # repaired/adopted candidates) may only pass with a recorded explicit override.
                _bad = audit_refusal_verdict(r.get("prebet_audit"))
                if _bad and not (isinstance(r.get("audit_override"), Mapping)
                                 and str(r["audit_override"].get("reason") or "").strip()):
                    r["decision"] = "refuse_audit_%s" % _bad.lower()
                    r["refusal_reason"] = ("final pre-accept audit verdict %s without an explicit override "
                                           "reason (blocks: %s)" % (_bad, (r.get("prebet_audit") or {}).get("block_checks")))
                    if r.get("rfq_id"):
                        try:
                            _rq().delete_rfq(transport, r["rfq_id"])
                        except Exception:
                            pass
                    return r
                if _bad:
                    r["audit_override"] = dict(r["audit_override"], final_verdict=_bad,
                                               final_block_checks=(r.get("prebet_audit") or {}).get("block_checks"))
                _gb228_exposure(r)
                from research.live_snipe.mandatory_model_gate import ModelGateRejected as _MGR
                _kq_tries = 0
                while True:
                    try:
                        accept_quoted_rung(transport, r, min_fill_ratio=args.min_fill_ratio)
                        break
                    except _MGR as exc:
                        # The kq accept gate refuses BEFORE the accept request is sent (no order).
                        if r.get("placed") or "accept_status" in r or _kq_tries >= 1:
                            raise
                        _kq_tries += 1
                        r["_accept_attempted"] = False
                        _ok, _g3 = _gb228_repair(r, exc.rejected, "kq_accept_gate")
                        if not _ok:
                            r["decision"] = "refuse_final_check_no_replacement"
                            r["refusal_reason"] = ("kq accept gate rejected %d leg(s); no qualifying replacement "
                                                   "passed a fresh audit and quote" % len(exc.rejected))
                            r["mandatory_model_gate_rejected"] = exc.rejected
                            if r.get("rfq_id"):
                                try:
                                    _rq().delete_rfq(transport, r["rfq_id"])
                                except Exception:
                                    pass
                            return r
                        _bad = audit_refusal_verdict(r.get("prebet_audit"))
                        if _bad and not (isinstance(r.get("audit_override"), Mapping)
                                         and str(r["audit_override"].get("reason") or "").strip()):
                            r["decision"] = "refuse_audit_%s" % _bad.lower()
                            r["refusal_reason"] = "repaired ticket audit verdict %s without override" % _bad
                            if r.get("rfq_id"):
                                try:
                                    _rq().delete_rfq(transport, r["rfq_id"])
                                except Exception:
                                    pass
                            return r
                        _gb228_exposure(r)
                _bp95_note_accepted(r)
                if r.get("placed") or r.get("_accept_attempted"):
                    gb228_wave_tickets.append({"ticket": r.get("label"), "dollars": float(args.stake),
                                               "legs": [dict(l) for l in r.get("legs") or []]})''')

# 4) persist new fields with the fill
sub('''"label_original", "label_adjusted", "relabeled", "near_duplicate", "bp95_diversify"):''',
    '''"label_original", "label_adjusted", "relabeled", "near_duplicate", "bp95_diversify",
              "shared_exposure", "final_check_repairs", "gb228_ask_refresh", "model_gate_rebuild"):''')
p.write_text(s)
print('patched')
