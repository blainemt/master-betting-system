#!/usr/bin/env python3
"""GB200-013 refill pass 3 — NEW NHL live-state variant grid.

All variants are new vs pass-0 (121), refill-1 (138), refill-2 (141).
New dimensions: peak-margin history, trailing-goal age/count, last-goal side,
300s margin trajectory, time since lead decrease, P3 history, score context,
two-snapshot forward/past confirmation, plus red-team filters on prior anchors.
"""

BASES = {
    'P3_m2_180': (3, '>=', 2, 0, 180),
    'P3_m2_300': (3, '>=', 2, 0, 300),
    'P3_m2_600': (3, '>=', 2, 0, 600),
    'P3_m2_1200': (3, '>=', 2, 0, 1200),
    'P3_eq2_300': (3, '==', 2, 0, 300),
    'P3_eq2_600': (3, '==', 2, 0, 600),
    'P3_m1_120': (3, '>=', 1, 0, 120),
    'P3_m1_180': (3, '>=', 1, 0, 180),
    'P3_m3_300': (3, '>=', 3, 0, 300),
    'P3_m3_1200': (3, '>=', 3, 0, 1200),
    'P3_eq3_1200': (3, '==', 3, 0, 1200),
    'P3_m4_1200': (3, '>=', 4, 0, 1200),
    'P2_m3_1200': (2, '>=', 3, 1200, 2400),
    'P1_m2_all': (1, '>=', 2, 2400, 3600),
}


def _base_name(p, mop, mval, tlo, thi):
    return f"P{p}|margin{mop}{mval}|t[{int(tlo)},{int(thi)}]"


def build_variants():
    variants = []

    def add(family, basekey, tag, **extra):
        p, mop, mval, tlo, thi = BASES[basekey]
        spec = {'pmin': p, 'pmax': p, 'mop': mop, 'mval': mval,
                'tlo': float(tlo), 'thi': float(thi), 'family': family,
                'name': _base_name(p, mop, mval, tlo, thi) + '|' + tag}
        spec.update(extra)
        spec['id'] = len(variants) + 1
        variants.append(spec)

    # ---------- Family A: peak-margin history ----------
    add('A_peak_history', 'P3_m2_300', 'peak_eq2', peak_eq=2)
    add('A_peak_history', 'P3_m2_600', 'peak_eq2', peak_eq=2)
    add('A_peak_history', 'P3_m2_1200', 'peak_eq2', peak_eq=2)
    add('A_peak_history', 'P3_m2_180', 'peak_eq2', peak_eq=2)
    add('A_peak_history', 'P3_eq2_300', 'peak_eq2', peak_eq=2)
    add('A_peak_history', 'P3_eq2_600', 'peak_eq2', peak_eq=2)
    add('A_peak_history', 'P3_m2_300', 'peak_ge3', peak_min=3)
    add('A_peak_history', 'P3_m2_600', 'peak_ge3', peak_min=3)
    add('A_peak_history', 'P3_m2_1200', 'peak_ge3', peak_min=3)
    add('A_peak_history', 'P3_eq2_300', 'peak_eq3', peak_eq=3)
    add('A_peak_history', 'P3_m2_1200', 'peak_ge4', peak_min=4)
    add('A_peak_history', 'P3_m3_300', 'peak_eq3', peak_eq=3)

    # ---------- Family B: trailing-goal age / recent goal counts / last-goal side ----------
    add('B_trail_goal', 'P3_m2_300', 'min_trail_age>=600', min_trail_goal_age=600)
    add('B_trail_goal', 'P3_m2_300', 'min_trail_age>=900', min_trail_goal_age=900)
    add('B_trail_goal', 'P3_m2_600', 'min_trail_age>=600', min_trail_goal_age=600)
    add('B_trail_goal', 'P3_m2_1200', 'min_trail_age>=600', min_trail_goal_age=600)
    add('B_trail_goal', 'P3_m1_180', 'min_trail_age>=600', min_trail_goal_age=600)
    add('B_trail_goal', 'P3_m1_180', 'min_trail_age>=900', min_trail_goal_age=900)
    add('B_trail_goal', 'P3_eq2_300', 'min_trail_age>=600', min_trail_goal_age=600)
    add('B_trail_goal', 'P3_m3_1200', 'min_trail_age>=600', min_trail_goal_age=600)
    add('B_trail_goal', 'P3_m2_300', 'max_trail_age<=120', max_trail_goal_age=120)
    add('B_trail_goal', 'P3_m2_300', 'last_goal_not_trailer', last_goal_by_trailer=False)
    add('B_trail_goal', 'P3_m2_600', 'last_goal_not_trailer', last_goal_by_trailer=False)
    add('B_trail_goal', 'P3_eq2_300', 'last_goal_not_trailer', last_goal_by_trailer=False)
    add('B_trail_goal', 'P3_m3_1200', 'last_goal_not_trailer', last_goal_by_trailer=False)
    add('B_trail_goal', 'P3_m1_180', 'last_goal_not_trailer', last_goal_by_trailer=False)
    add('B_trail_goal', 'P3_m2_300', 'last_goal_is_trailer', last_goal_by_trailer=True)
    add('B_trail_goal', 'P3_m2_300', 'trail_goals600=0', trail_goals_600_max=0)
    add('B_trail_goal', 'P3_m2_600', 'trail_goals600=0', trail_goals_600_max=0)
    add('B_trail_goal', 'P3_m2_1200', 'trail_goals600=0', trail_goals_600_max=0)
    add('B_trail_goal', 'P3_eq2_300', 'trail_goals600=0', trail_goals_600_max=0)
    add('B_trail_goal', 'P3_m3_1200', 'trail_goals600=0', trail_goals_600_max=0)
    add('B_trail_goal', 'P3_m1_180', 'trail_goals600=0', trail_goals_600_max=0)
    add('B_trail_goal', 'P3_m2_300', 'trail_goals1200=0', trail_goals_1200_max=0)
    add('B_trail_goal', 'P3_m2_600', 'trail_goals1200=0', trail_goals_1200_max=0)
    add('B_trail_goal', 'P3_m2_300', 'trail_goals600<=1', trail_goals_600_max=1)
    add('B_trail_goal', 'P3_m2_300', 'trail_goals600>=2', trail_goals_600_min=2)
    add('B_trail_goal', 'P3_m2_300', 'trail_goals300>=2', trail_goals_300_min=2)
    add('B_trail_goal', 'P3_m2_300', 'trail_goals300=0', trail_goals_300_max=0)

    # ---------- Family C: 300s margin trajectory / time since lead decrease ----------
    add('C_trajectory', 'P3_m2_300', 'margin_change300>=0', margin_change_300_min=0)
    add('C_trajectory', 'P3_m2_600', 'margin_change300>=0', margin_change_300_min=0)
    add('C_trajectory', 'P3_m2_180', 'margin_change300>=0', margin_change_300_min=0)
    add('C_trajectory', 'P3_eq2_300', 'margin_change300>=0', margin_change_300_min=0)
    add('C_trajectory', 'P3_m3_1200', 'margin_change300>=0', margin_change_300_min=0)
    add('C_trajectory', 'P3_m1_180', 'margin_change300>=0', margin_change_300_min=0)
    add('C_trajectory', 'P3_m2_300', 'margin_change300>=1', margin_change_300_min=1)
    add('C_trajectory', 'P3_m2_600', 'margin_change300>=1', margin_change_300_min=1)
    add('C_trajectory', 'P3_m2_300', 'margin_change300<=-1', margin_change_300_max=-1)
    add('C_trajectory', 'P3_m2_300', 'same_leader_300s', same_leader_300s=True)
    add('C_trajectory', 'P3_m2_600', 'same_leader_300s', same_leader_300s=True)
    add('C_trajectory', 'P3_eq2_300', 'same_leader_300s', same_leader_300s=True)
    add('C_trajectory', 'P3_m2_300', 'leader_changed_300s', same_leader_300s=False)
    add('C_trajectory', 'P3_m2_300', 'since_decrease>=300', min_since_lead_decrease=300)
    add('C_trajectory', 'P3_m2_600', 'since_decrease>=300', min_since_lead_decrease=300)
    add('C_trajectory', 'P3_m2_1200', 'since_decrease>=300', min_since_lead_decrease=300)
    add('C_trajectory', 'P3_eq2_300', 'since_decrease>=300', min_since_lead_decrease=300)
    add('C_trajectory', 'P3_m1_180', 'since_decrease>=180', min_since_lead_decrease=180)
    add('C_trajectory', 'P3_m3_1200', 'since_decrease>=300', min_since_lead_decrease=300)
    add('C_trajectory', 'P3_m2_300', 'since_decrease<=60', max_since_lead_decrease=60)

    # ---------- Family D: P3 history ----------
    add('D_p3_history', 'P3_m2_1200', 'tied_p3=False', tied_in_p3=False)
    add('D_p3_history', 'P3_m2_300', 'tied_p3=False', tied_in_p3=False)
    add('D_p3_history', 'P3_m2_600', 'tied_p3=False', tied_in_p3=False)
    add('D_p3_history', 'P3_eq2_300', 'tied_p3=False', tied_in_p3=False)
    add('D_p3_history', 'P3_m1_180', 'tied_p3=False', tied_in_p3=False)
    add('D_p3_history', 'P3_m3_1200', 'tied_p3=False', tied_in_p3=False)
    add('D_p3_history', 'P3_m2_300', 'tied_p3=True', tied_in_p3=True)
    add('D_p3_history', 'P3_m2_1200', 'min_abs_p3>=1', min_abs_margin_p3_min=1)
    add('D_p3_history', 'P3_m2_1200', 'min_abs_p3>=2', min_abs_margin_p3_min=2)
    add('D_p3_history', 'P3_m2_300', 'min_abs_p3>=2', min_abs_margin_p3_min=2)
    add('D_p3_history', 'P3_eq2_300', 'min_abs_p3>=2', min_abs_margin_p3_min=2)
    add('D_p3_history', 'P3_m3_1200', 'min_abs_p3>=3', min_abs_margin_p3_min=3)
    add('D_p3_history', 'P3_m3_1200', 'min_abs_p3>=2', min_abs_margin_p3_min=2)
    add('D_p3_history', 'P3_eq3_1200', 'min_abs_p3>=3', min_abs_margin_p3_min=3)
    add('D_p3_history', 'P3_m2_600', 'p3_start_same', p3_start_leader_same=True)
    add('D_p3_history', 'P3_m2_1200', 'p3_start_same', p3_start_leader_same=True)
    add('D_p3_history', 'P3_m3_1200', 'p3_start_same', p3_start_leader_same=True)
    add('D_p3_history', 'P3_m2_600', 'p3_entry_margin>=2', p3_entry_margin_min=2)
    add('D_p3_history', 'P3_m2_1200', 'p3_entry_margin>=2', p3_entry_margin_min=2)
    add('D_p3_history', 'P3_m3_1200', 'p3_entry_margin>=3', p3_entry_margin_min=3)
    add('D_p3_history', 'P3_m2_300', 'both_scored_p3=False', both_scored_p3=False)
    add('D_p3_history', 'P3_m2_600', 'both_scored_p3=False', both_scored_p3=False)
    add('D_p3_history', 'P3_m3_1200', 'both_scored_p3=False', both_scored_p3=False)
    add('D_p3_history', 'P3_m2_300', 'both_scored_p3=True', both_scored_p3=True)
    add('D_p3_history', 'P3_m1_180', 'both_scored_p3=False', both_scored_p3=False)

    # ---------- Family E: score context ----------
    add('E_score_context', 'P3_m2_300', 'leader_score>=4', leader_score_min=4)
    add('E_score_context', 'P3_m2_600', 'leader_score>=4', leader_score_min=4)
    add('E_score_context', 'P3_m2_1200', 'leader_score>=4', leader_score_min=4)
    add('E_score_context', 'P3_m3_1200', 'leader_score>=4', leader_score_min=4)
    add('E_score_context', 'P3_m1_180', 'leader_score>=4', leader_score_min=4)
    add('E_score_context', 'P3_m2_300', 'leader_score>=5', leader_score_min=5)
    add('E_score_context', 'P3_m2_300', 'leader_score<=3', leader_score_max=3)
    add('E_score_context', 'P3_m2_300', 'trailer_score<=2', trailer_score_max=2)
    add('E_score_context', 'P3_m2_600', 'trailer_score<=2', trailer_score_max=2)
    add('E_score_context', 'P3_m2_1200', 'trailer_score<=2', trailer_score_max=2)
    add('E_score_context', 'P3_m3_1200', 'trailer_score<=2', trailer_score_max=2)
    add('E_score_context', 'P3_m2_300', 'trailer_score<=1', trailer_score_max=1)
    add('E_score_context', 'P3_m2_300', 'total>=7', total_min=7)
    add('E_score_context', 'P3_m2_600', 'total>=7', total_min=7)
    add('E_score_context', 'P3_m2_1200', 'total>=7', total_min=7)
    add('E_score_context', 'P3_eq2_300', 'total>=7', total_min=7)
    add('E_score_context', 'P3_m3_1200', 'total>=7', total_min=7)
    add('E_score_context', 'P3_m1_180', 'total>=7', total_min=7)
    add('E_score_context', 'P3_m2_300', 'total<=5', total_max=5)

    # ---------- Family F: two-snapshot / prior-snapshot confirmation ----------
    add('F_confirm2', 'P3_m2_300', 'next2_confirm', next2_confirm=True)
    add('F_confirm2', 'P3_m2_600', 'next2_confirm', next2_confirm=True)
    add('F_confirm2', 'P3_eq2_300', 'next2_confirm', next2_confirm=True)
    add('F_confirm2', 'P3_m1_180', 'next2_confirm', next2_confirm=True)
    add('F_confirm2', 'P3_m3_1200', 'next2_confirm', next2_confirm=True)
    add('F_confirm2', 'P3_m2_180', 'next2_confirm', next2_confirm=True)
    add('F_confirm2', 'P3_m2_300', 'prev_confirm', prev_confirm=True)
    add('F_confirm2', 'P3_m2_600', 'prev_confirm', prev_confirm=True)
    add('F_confirm2', 'P3_eq2_300', 'prev_confirm', prev_confirm=True)
    add('F_confirm2', 'P3_m1_180', 'prev_confirm', prev_confirm=True)
    add('F_confirm2', 'P3_m3_1200', 'prev_confirm', prev_confirm=True)
    add('F_confirm2', 'P3_m2_1200', 'prev_confirm', prev_confirm=True)
    add('F_confirm2', 'P3_m2_300', 'next2_prev', next2_confirm=True, prev_confirm=True)
    add('F_confirm2', 'P3_eq2_300', 'next2_prev', next2_confirm=True, prev_confirm=True)
    add('F_confirm2', 'P3_m1_180', 'next2_prev', next2_confirm=True, prev_confirm=True)
    add('F_confirm2', 'P3_m3_1200', 'next2_prev', next2_confirm=True, prev_confirm=True)
    add('F_confirm2', 'P3_m2_600', 'next2_prev', next2_confirm=True, prev_confirm=True)

    # ---------- Family G: composites of new filters ----------
    add('G_composites', 'P3_m2_300', 'peak_eq2_trail_age600', peak_eq=2, min_trail_goal_age=600)
    add('G_composites', 'P3_m2_600', 'peak_eq2_trail_age600', peak_eq=2, min_trail_goal_age=600)
    add('G_composites', 'P3_eq2_300', 'peak_eq2_trail_age600', peak_eq=2, min_trail_goal_age=600)
    add('G_composites', 'P3_m2_300', 'margin0_trail_age600', margin_change_300_min=0,
        min_trail_goal_age=600)
    add('G_composites', 'P3_eq2_300', 'margin0_trail_age600', margin_change_300_min=0,
        min_trail_goal_age=600)
    add('G_composites', 'P3_m2_300', 'tiedfalse_peak_eq2', tied_in_p3=False, peak_eq=2)
    add('G_composites', 'P3_m2_300', 'minabs2_trail_age600', min_abs_margin_p3_min=2,
        min_trail_goal_age=600)
    add('G_composites', 'P3_m2_300', 'peak_eq2_next2', peak_eq=2, next2_confirm=True)
    add('G_composites', 'P3_m2_300', 'margin0_next2', margin_change_300_min=0,
        next2_confirm=True)
    add('G_composites', 'P3_m2_300', 'p3startsame_trail_age600', p3_start_leader_same=True,
        min_trail_goal_age=600)
    add('G_composites', 'P3_m2_300', 'leader4_minabs2', leader_score_min=4,
        min_abs_margin_p3_min=2)
    add('G_composites', 'P3_m2_300', 'noshrank_minabs2', lead_shrank=False,
        min_abs_margin_p3_min=2)
    add('G_composites', 'P3_m2_300', 'noshrank_tiedfalse', lead_shrank=False, tied_in_p3=False)
    add('G_composites', 'P3_m2_300', 'noshrank_lastgoal_not_trailer', lead_shrank=False,
        last_goal_by_trailer=False)
    add('G_composites', 'P3_m1_180', 'tiedfalse_trail_age600', tied_in_p3=False,
        min_trail_goal_age=600)
    add('G_composites', 'P3_m1_180', 'minabs1_trail_age600', min_abs_margin_p3_min=1,
        min_trail_goal_age=600)
    add('G_composites', 'P3_m1_180', 'next2_trail_age600', next2_confirm=True,
        min_trail_goal_age=600)
    add('G_composites', 'P3_m2_600', 'next2_margin0', next2_confirm=True,
        margin_change_300_min=0)
    add('G_composites', 'P3_eq2_300', 'next2_margin0', next2_confirm=True,
        margin_change_300_min=0)
    add('G_composites', 'P3_m2_600', 'trail_age600_next2', min_trail_goal_age=600,
        next2_confirm=True)

    # ---------- Family H: red-team anchors and prior failed rules ----------
    add('H_redteam_anchors', 'P3_m3_1200', 'min_trail_age>=900', min_trail_goal_age=900)
    add('H_redteam_anchors', 'P3_m3_1200', 'min_trail_age>=1200', min_trail_goal_age=1200)
    add('H_redteam_anchors', 'P3_m3_1200', 'leader_score>=5', leader_score_min=5)
    add('H_redteam_anchors', 'P3_m3_300', 'next2_confirm', next2_confirm=True)
    add('H_redteam_anchors', 'P3_eq3_1200', 'next2_confirm', next2_confirm=True)
    add('H_redteam_anchors', 'P3_eq3_1200', 'min_trail_age>=600', min_trail_goal_age=600)
    add('H_redteam_anchors', 'P3_m1_120', 'min_trail_age>=600', min_trail_goal_age=600)
    add('H_redteam_anchors', 'P3_m1_120', 'next2_confirm', next2_confirm=True)
    add('H_redteam_anchors', 'P3_m1_120', 'last_goal_not_trailer', last_goal_by_trailer=False)
    add('H_redteam_anchors', 'P3_m1_120', 'prev_confirm', prev_confirm=True)
    add('H_redteam_anchors', 'P3_m2_180', 'min_abs_p3>=2', min_abs_margin_p3_min=2)
    add('H_redteam_anchors', 'P3_m2_180', 'min_trail_age>=600', min_trail_goal_age=600)
    add('H_redteam_anchors', 'P3_m2_1200', 'minabs2_next2', min_abs_margin_p3_min=2,
        next2_confirm=True)
    add('H_redteam_anchors', 'P3_m2_600', 'p3start_next2', p3_start_leader_same=True,
        next2_confirm=True)
    add('H_redteam_anchors', 'P2_m3_1200', 'peak_eq2', peak_eq=2)
    add('H_redteam_anchors', 'P2_m3_1200', 'min_trail_age>=600', min_trail_goal_age=600)
    add('H_redteam_anchors', 'P2_m3_1200', 'next2_confirm', next2_confirm=True)
    add('H_redteam_anchors', 'P2_m3_1200', 'margin_change300>=0', margin_change_300_min=0)
    add('H_redteam_anchors', 'P1_m2_all', 'min_trail_age>=600', min_trail_goal_age=600)
    add('H_redteam_anchors', 'P1_m2_all', 'peak_eq2', peak_eq=2)
    add('H_redteam_anchors', 'P1_m2_all', 'next2_confirm', next2_confirm=True)

    # ---------- Family I: negative controls ----------
    add('I_neg_control', 'P1_m2_all', 'last_goal_is_trailer', last_goal_by_trailer=True)
    add('I_neg_control', 'P2_m3_1200', 'margin_change300<=-1', margin_change_300_max=-1)
    add('I_neg_control', 'P1_m2_all', 'trail_goals600>=2', trail_goals_600_min=2)

    # ---------- Family J: loss-analysis follow-up / red-team variants ----------
    add('J_followup', 'P3_m2_300', 'min_abs_p3>=3', min_abs_margin_p3_min=3)
    add('J_followup', 'P3_m2_600', 'min_abs_p3>=3', min_abs_margin_p3_min=3)
    add('J_followup', 'P3_m3_300', 'margin_change300>=1', margin_change_300_min=1)
    add('J_followup', 'P3_m2_180', 'margin_change300>=1', margin_change_300_min=1)
    add('J_followup', 'P3_m3_300', 'total>=7', total_min=7)
    add('J_followup', 'P2_m3_1200', 'total>=7', total_min=7)

    return variants


# fields carried from spec into ledger (core + prior + R3)
SPEC_FIELDS = [
    'id', 'name', 'family', 'pmin', 'pmax', 'mop', 'mval', 'tlo', 'thi',
    'total_min', 'total_max', 'side', 'min_lead_age', 'min_sustain',
    'trailing_recent', 'lead_shrank', 'was_behind',
    'min_sec_remaining', 'min_quiet', 'next_confirm', 'obs_ge2',
    'lead_changes_max', 'led_since_p2', 'min_game_states', 'min_clock_span',
    # R3
    'peak_min', 'peak_max', 'peak_eq', 'min_trail_goal_age', 'max_trail_goal_age',
    'min_lead_goal_age', 'max_lead_goal_age', 'last_goal_by_trailer',
    'trail_goals_300_min', 'trail_goals_300_max', 'trail_goals_600_min',
    'trail_goals_600_max', 'trail_goals_1200_min', 'trail_goals_1200_max',
    'lead_goals_300_min', 'lead_goals_300_max', 'lead_goals_600_min',
    'lead_goals_600_max', 'margin_change_300_min', 'margin_change_300_max',
    'same_leader_300s', 'min_since_lead_decrease', 'max_since_lead_decrease',
    'min_abs_margin_p3_min', 'tied_in_p3', 'p3_start_leader_same',
    'p3_entry_margin_min', 'both_scored_p3', 'leader_score_min', 'leader_score_max',
    'trailer_score_min', 'trailer_score_max', 'next2_confirm', 'prev_confirm',
]
