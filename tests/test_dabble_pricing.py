"""Offline selection-price and payout-sanity regressions."""
import unittest
from unittest.mock import patch
import picks
import app_picks

class DabblePricingTests(unittest.TestCase):
    def test_decimal_recovery_and_devig(self):
        p=picks.dabble_pricing(-400,300)
        self.assertAlmostEqual(p['dabble_decimal'],1.25)
        self.assertAlmostEqual(p['dabble_implied'],.8/(.8+.25))
        self.assertFalse(p['dabble_standard'])
        self.assertAlmostEqual(picks.dabble_pricing(-400)['dabble_implied'],.8)
        self.assertFalse(picks.dabble_pricing(100)['dabble_standard'])
        self.assertTrue(picks.dabble_pricing(100,100)['dabble_standard'])
        self.assertFalse(picks.dabble_pricing(None)['dabble_standard'])
        self.assertFalse(picks.dabble_pricing(-119,121)['dabble_standard'])

    def test_unknown_payout_and_exclusion(self):
        legs=[dict(id=str(i),p=.8) for i in range(3)]
        j=dict(p_joint=.512,p_independent=.512,miss_count_dist=[.512,.384,.096,.008])
        r=picks.entry_ev(legs,'Dabble',1,joint=j)
        self.assertIsNone(r['ev'])
        self.assertFalse(r['recommended_eligible'])
        self.assertIn('non-standard Dabble multiplier — payout unknown',r['flags'])
        self.assertEqual(app_picks.optimize(legs,3,'Dabble'),([],None))

    def test_implausible_guard_boundary_and_red_ui(self):
        self.assertFalse(picks.implausible_pricing({'ev':1}))
        self.assertTrue(picks.implausible_pricing({'ev':1.00001}))
        legs=[dict(id=str(i),p=.95,dabble_standard=True) for i in range(3)]
        j=dict(p_joint=.9,p_independent=.9,miss_count_dist=[.9,.1,0,0])
        r=picks.entry_ev(legs,'Dabble',1,joint=j)
        self.assertGreater(r['ev'],1)
        self.assertFalse(r['recommended_eligible'])
        self.assertIn('implausible — check pricing',r['flags'])

    def test_saved_16_hedge_and_confirmation(self):
        import dabble_payouts as dp
        self.assertEqual(dp.tables()['hedge'][16], {0:10000,1:250,2:20,3:8,4:3,5:1,6:.5})
        note=dp.payout_notice(16)
        self.assertIn('saved Help Center table',note)
        self.assertIn('Blaine must confirm in the Dabble app',note)
        self.assertIn('partial-hit',note)
        self.assertIn('unverified',note)
        self.assertEqual(dp.payout_text(dp.tables()['hedge'][16],6,5),'$2.50')
        self.assertEqual(dp.payout_text(dp.tables()['hedge'][16],7,5),'$0.00')

    def test_missing_size_is_placeholder(self):
        import dabble_payouts as dp
        with patch.object(dp,'tables',return_value={'hedge':{},'all_in':{}}):
            self.assertIn('PLACEHOLDER',dp.payout_notice(16))
            self.assertIn('Payout unknown',dp.payout_notice(16))
        self.assertIn('PLACEHOLDER',dp.payout_text({},0,5))
        with patch.object(dp,'break_even',return_value=None):
            self.assertIn('PLACEHOLDER',dp.label(16,'hedge'))

    def test_picks_page_renders_confirmation_and_missing_table(self):
        import app
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as root, patch.object(app,'DB',os.path.join(root,'test.db')):
            app.init()
            with patch.object(app_picks,'candidates',return_value=[]):
                page=app_picks._view(app,{'book':['Dabble'],'mode':['hedge'],'size':['16']})
                self.assertIn('Blaine must confirm in the Dabble app',page)
                self.assertIn('saved Help Center table',page)
                with patch('dabble_payouts.tables',return_value={'all_in':{},'hedge':{}}), patch('dabble_payouts.break_even',return_value=None):
                    page=app_picks._view(app,{'book':['Dabble'],'mode':['hedge'],'size':['16']})
                self.assertIn('PLACEHOLDER',page)
                self.assertIn('official payout table unverified',page)

    def test_ticket_payout_summary_and_unknown(self):
        import app
        html=app_picks.ticket_payout_summary(app,16,'hedge',5)
        self.assertIn('Confirm partial-hit multipliers in Dabble app',html)
        self.assertIn('10000x',html)
        self.assertIn('$50,000.00',html)
        self.assertIn('$2.50',html)
        for size in (10,12):
            import dabble_payouts as dp
            multiplier=dp.tables()['hedge'][size][0]
            self.assertIn(f'{multiplier:g}x',app_picks.ticket_payout_summary(app,size,'hedge',5))
        with patch('dabble_payouts.tables',return_value={'hedge':{}}):
            html=app_picks.ticket_payout_summary(app,16,'hedge',5)
        self.assertIn('multiplier unknown',html)
        self.assertNotIn('10000x',html)

    def test_ticket_rules_exclude_missing_evidence(self):
        import app
        base=dict(player='Test Player',market='PROP:points',selection='over',line=10.5,
                  p_model=.91,ask=.85,league='nba',starter=True,in_lineup=True,
                  event_id='one',dabble_standard=True)
        missing=dict(base,player='Missing Evidence',ask=None)
        accepted,html=app_picks.ticket_rule_pool(app,[base,missing],True)
        self.assertEqual(accepted,[base])
        self.assertIn('ADMIT',html)
        self.assertIn('FAIL · excluded',html)
        self.assertIn('Kalshi yes ask',html)
        self.assertIn('91.0%',html)

    def test_ticket_page_banner_with_no_admitted_legs(self):
        import app
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as root, patch.object(app,'DB',os.path.join(root,'test.db')):
            app.init()
            with patch.object(app_picks,'candidates',return_value=[]):
                page=app_picks._view(app,{'tickets':['1'],'book':['Dabble'],'mode':['hedge'],'size':['16']})
        self.assertIn('Confirm partial-hit multipliers in Dabble app',page)
        self.assertIn('Ticket rule admission',page)
        self.assertIn('10000x',page)
