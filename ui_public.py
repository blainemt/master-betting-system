"""Public subscriber-facing pages (landing, pricing, sign-in, account, picks preview, billing stubs).

Separate shell from the private ops app: no private nav, no bankroll, no placed bets, no Kalshi plans.
Locked picks are rendered as placeholders server-side, so hidden values never reach the browser.
"""
import entitlements as ent
import ui_product
from ui_kit import E, empty, kpi, pct, pick_card, pt_time

BRAND = 'Master Betting'


def shell(title, body, active=''):
    nav = ''.join(f'<a class="{"on" if active == k else ""}" href="{h}">{t}</a>' for k, h, t in
                  (('picks', '/p/picks', 'Picks'), ('record', '/record', 'Record'), ('parlays', '/p/parlays', 'Parlays'), ('pricing', '/pricing', 'Pricing'), ('signin', '/signin', 'Sign in')))
    return f"""<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{E(title)} · {BRAND}</title><meta name=description content="Daily player-prop picks ranked by calibrated hit probability."><link rel=stylesheet href="/static/app.css"></head>
<body class=pub><header class=pubtop><a class=brand href=/landing><span class=logo>MB</span><b>{BRAND}</b></a><nav>{nav}</nav>
<a class="btn primary sm" href=/pricing>Join · {E(ent.PLAN['price_label'])}</a></header><main class=pubmain>{body}</main>
<footer class=pubfoot><p>21+ only. Picks are information, not guarantees; past results do not guarantee future results. Never bet more than you can afford to lose.
Problem gambling? Call 1-800-GAMBLER.</p><p><a href=/pricing>Pricing</a> · <a href=/signin>Sign in</a> · <a href=/terms>Terms</a> · <a href=/privacy>Privacy</a> · <a href=/refunds>Refunds</a> · <a href=/responsible>Responsible gambling</a></p></footer></body></html>"""


def paywall(hidden):
    return (f'<section class=paywall><div class=pw-lock>🔒</div><h2>{hidden} more picks today</h2>'
            f'<p>Members see every pick with Honest %, Model %, book odds and the gap — plus results tracked in the open.</p>'
            f'<form method=post action=/billing/checkout><button class="btn primary lg">Start with a $1 first week</button></form>'
            '<p class=fine>$1 first week, then $9.99/month founding membership (price fixed while subscribed) or $99/year. Cancel anytime. Checkout coming soon.</p></section>')


def record(a):
    from ui_subscriber import history, stats
    rows = history(a)
    w, l, expected = stats(rows)
    return w, w + l, expected * (w + l) if expected is not None else None


def landing(a):
    w, n, exp = record(a)
    from ui_subscriber import history
    from collections import defaultdict
    grouped = defaultdict(list)
    for r in history(a):
        p = ui_product.flt(r.get('honest_prob'))
        if r['pregame'] and r['result'] in ('win', 'loss') and p is not None:
            grouped[min(9, max(0, int(p * 10)))].append(r)
    buckets = [(f'{b*10}–{(b+1)*10}%', len(g), sum(r['result']=='win' for r in g), sum(float(r['honest_prob']) for r in g)) for b,g in sorted(grouped.items())]
    tot = sum(b[1] for b in buckets)
    body = ('<section class=hero2><div class=eyebrow>NBA · NHL · NFL · MLB player props</div><h1>Picks ranked by how often they actually hit.</h1>'
            '<p class=lead>Every day we price thousands of player props, calibrate our model against graded history, and publish the 20 strongest main-line picks — ranked by Honest %.</p>'
            f'<div class=cta><a class="btn primary lg" href=/pricing>Start with a $1 first week</a><a class="btn lg" href=/p/picks>See today\'s free picks</a></div></section>'
            '<section class=steps><div><b>1 · Price</b><p>Model probability for each prop, compared with no-vig odds from the sharpest books.</p></div>'
            '<div><b>2 · Calibrate</b><p>Honest % corrects the model with how similar picks actually graded.</p></div>'
            '<div><b>3 · Publish &amp; grade</b><p>Frozen publications and results are visible in the public record, including any late publications.</p></div></section>'
            '<section class=card><div class=sec><h2><a href=/record>Track record</a></h2><span class=muted>first frozen version only</span></div><div class=tiles>'
            + kpi('Best 20 graded', f'{w}-{n - w}' if n else '—', 'all graded picks' if n else 'pending')
            + kpi('Hit rate', pct(w / n, 1) if n else '—', f'expected {pct(exp / n if exp is not None else None, 1)}' if n else '')
            + kpi('Model picks graded', f'{tot:,}' if tot else '—', 'used for calibration')
            + '</div>' + (ui_product.calib_svg(buckets) if buckets else '') + '<p class=fine>Dots on the dashed line = predicted % matched actual hit rate.</p></section>'
            '<section class="card faq" id=faq><h2>FAQ</h2><details><summary>What do I get?</summary><p>All 20 daily picks with Honest %, Model %, book %, gap, start times and live grading status.</p></details>'
            '<details><summary>How much?</summary><p>$1 first week, then $9.99/month founding membership or $99/year. Founding price stays fixed while subscribed.</p></details>'
            '<details><summary>Do you place bets for me?</summary><p>No. Picks are information only; you choose what to play on your own app.</p></details>'
            '<details><summary>Can I lose?</summary><p>Yes. Any pick can lose. Set limits and size bets responsibly.</p></details></section>')
    return shell('Daily player-prop picks', body, 'home')


def pricing():
    cards = f'<article class=plan><h3>Free preview</h3><div class=price>$0</div><p>Top {ent.FREE_PREVIEW} picks/day and the public record.</p><a class=btn href=/p/picks>View free picks</a></article>'
    for p in (ent.PLAN, ent.ANNUAL):
        cards += (f'<article class="plan hot"><h3>{E(p["name"])}</h3><div class=price>{E(p["price_label"])}</div>'
                  '<p><b>$1 first week</b>, then converts to this plan. All daily picks and member parlays.</p>'
                  + ('<p>Price locked while subscribed.</p>' if p is ent.PLAN else '<p>Billed yearly.</p>')
                  + f'<form method=post action=/billing/checkout><input type=hidden name=plan value="{E(p["id"])}"><button class="btn primary">Start $1 first week</button></form><p class=fine>Coming soon. No payments collected.</p></article>')
    return shell('Pricing', '<section class=hero2><h1>Choose your plan.</h1><p>$1 introductory paid week, then your chosen plan. Cancel anytime.</p></section><section class=plans>' + cards + '</section>', 'pricing')


def signin(sent=False):
    if sent:
        body = '<section class="card narrow"><h1>Almost ready</h1><p>Accounts are not open yet — no email was sent and nothing was saved. We\'ll launch sign-in together with subscriptions.</p><a class=btn href=/p/picks>Back to free picks</a></section>'
    else:
        body = ('<section class="card narrow"><h1>Sign in</h1><p class=muted>We\'ll email you a one-time sign-in link. No password.</p>'
                '<form method=post action=/signin class=stack><label>Email<input type=email name=email required autocomplete=email placeholder="you@example.com"></label>'
                '<button class="btn primary lg">Email me a link</button></form><p class=fine>Coming soon — this form does not send email or create an account yet.</p></section>')
    return shell('Sign in', body, 'signin')


def account():
    member = ent.is_member()
    body = (f'<section class="card narrow"><h1>Account</h1><div class=tiles>{kpi("Plan", "Founding member (dev preview)" if member else "Free preview", ent.PLAN["price_label"] if member else "upgrade any time")}</div>'
            + ('<p class=muted>Founding $9.99/month, price locked while subscribed; annual $99/year. $1 first week converts to the chosen plan. Billing management coming soon. No active subscription exists in this preview.</p>' if member else f'<a class="btn primary lg" href=/pricing>Upgrade — {E(ent.PLAN["price_label"])}</a>')
            + '</section>')
    return shell('Account', body)


def picks(a):
    member = ent.is_member()
    day, rows, _ = ui_product.best20_rows(a)
    rows = [dict(r, status=r['status'] if r['status'] in ('win', 'loss', 'push') else 'pending') for r in rows]
    free = rows if member else rows[:ent.FREE_PREVIEW]
    hidden = 0 if member else max(0, len(rows) - ent.FREE_PREVIEW)
    head = (f'<section class=pagehead><div><div class=eyebrow>{E(day or "Today")} · Dabble main lines</div><h1>Today\'s picks</h1>'
            f'<div class=muted>Ranked by Honest % · {"member view" if member else f"free preview: top {ent.FREE_PREVIEW} of {len(rows)}"}</div></div></section>')
    if not rows:
        return shell("Today's picks", head + empty('Today\'s list publishes after the morning line capture. Check back soon.'), 'picks')
    teaser = range(len(free), min(len(rows), len(free) + 3))  # a few locked placeholders, then the paywall
    cards = ''.join(pick_card(r, r['rank']) for r in free) + ''.join(pick_card({}, rows[i]['rank'], locked=True) for i in teaser)
    body = head + '<div class=cards>' + cards + '</div>' + (paywall(hidden) if hidden else '')
    return shell("Today's picks", body, 'picks')


def checkout():
    body = ('<section class="card narrow"><h1>Checkout is coming soon</h1>'
            f'<p>Subscriptions ({E(ent.PLAN["price_label"])}) are not open yet, so nothing was charged and no payment details were collected.</p>'
            '<a class=btn href=/p/picks>Back to free picks</a></section>')
    return shell('Checkout', body)


WEBHOOK_TODO = ('Stripe webhook not configured (501). Expected events: checkout.session.completed, customer.subscription.created, '
                'customer.subscription.updated, customer.subscription.deleted, invoice.paid, invoice.payment_failed. '
                'Verify the Stripe-Signature header with STRIPE_WEBHOOK_SECRET before trusting any payload.')
