"""Subscriber entitlements (placeholder — no Stripe, no accounts yet).

Founding monthly and annual plans; $1 introductory week, unlocks all daily picks. Free visitors see a preview.

TODO(stripe): replace `is_member` with a lookup of the signed-in user's subscription row
(status in {'active','trialing'} and current_period_end > now), populated only by verified
Stripe webhooks. See docs/DESIGN.md → "Monetization (Stripe) plan".
"""
import os

PLAN = dict(id='founding_monthly', name='Founding member', price_usd=9.99, interval='month',
            price_label='$9.99/month', stripe_price_env='STRIPE_FOUNDING_PRICE_ID')
ANNUAL = dict(id='annual', name='Annual', price_usd=99, interval='year', price_label='$99/year', stripe_price_env='STRIPE_ANNUAL_PRICE_ID')
INTRO_WEEK = dict(id='intro_week', price_usd=1, days=7)
FREE_PREVIEW = 3
PUBLIC_ROUTES = ('/landing', '/pricing', '/signin', '/account', '/p/picks', '/p/parlays', '/record',
                 '/terms', '/privacy', '/refunds', '/responsible', '/billing/checkout', '/billing/webhook', '/static/app.css')


def is_member(handler=None):
    """True only for the local dev override until Stripe is wired. Never trusts query strings or cookies."""
    return os.environ.get('DEV_MEMBER') == '1'


def checkout_ready():
    """Real checkout requires all Stripe settings; none are set today."""
    return all(os.environ.get(k) for k in ('STRIPE_SECRET_KEY', 'STRIPE_WEBHOOK_SECRET', 'STRIPE_FOUNDING_PRICE_ID', 'STRIPE_ANNUAL_PRICE_ID', 'APP_BASE_URL'))
