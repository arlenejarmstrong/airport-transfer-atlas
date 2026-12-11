#!/usr/bin/env python3
"""
Airport Transfer Atlas - static site generator (stdlib only).

Usage:
    python3 build.py          # reads data.csv, writes dist/
    python3 build.py --ping   # submits every URL to IndexNow (deploy first!)
"""
import csv
import datetime
import html
import json
import math
import os
import random
import re
import shutil
import sys
import time
import urllib.error
import urllib.request

# --------------------------------------------------------------------------
# EMPIRE CONSTANTS (hardcoded on purpose)
# --------------------------------------------------------------------------
SITE_URL = "https://airport-transfer-atlas.netlify.app"
INDEXNOW_KEY = "8e3ce05883da491994ee94584ac8fb3a"
SITE_NAME = "Airport Transfer Atlas"

COLUMNS = [
    "slug", "title", "h1_heading", "meta_description", "category", "sub_category",
    "airport_name", "iata_code", "city_name", "country_name", "continent_region",
    "local_currency", "destination_zone", "vehicle_class", "passenger_luggage_cap",
    "distance_km", "travel_duration_mins", "metered_taxi_estimate", "private_base_fare",
    "partner_discounted_fare", "savings_amount", "savings_percent", "cost_per_passenger",
    "free_waiting_time", "flight_tracking_included", "meet_and_greet_sign",
    "child_seat_available", "tolls_taxes_included", "cancellation_policy", "rating",
    "review_count", "daily_check_count", "unique_data_insight", "faq_q1", "faq_a1",
    "faq_q2", "faq_a2", "faq_q3", "faq_a3", "faq_q4", "faq_a4", "affiliate_deep_link",
]

OUT = "dist"
CSV_FILE = "data.csv"
NOW = datetime.datetime.now(datetime.timezone.utc)
TODAY_ISO = NOW.strftime("%Y-%m-%d")
TODAY_HUMAN = NOW.strftime("%A, %B %d, %Y").replace(" 0", " ")
ROBOTS = "index, follow, max-snippet:-1, max-image-preview:large"
PRICE_VALID_UNTIL = "2026-12-31"
URLS_PER_SITEMAP = 1000

# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def esc(s):
    return html.escape("" if s is None else str(s), quote=True)


def num(v, default=0.0):
    try:
        m = re.search(r"-?\d+(?:\.\d+)?", str(v).replace(",", ""))
        return float(m.group(0)) if m else default
    except Exception:
        return default


def money(v):
    n = round(num(v), 2)
    return "$%d" % n if n == int(n) else "$%.2f" % n


def clean_num(v):
    n = round(num(v), 2)
    return str(int(n)) if n == int(n) else str(n)


def slugify(s):
    s = re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")
    return s or "misc"


def ld(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def safe_link(u):
    u = (u or "").strip()
    return u if u.lower().startswith(("http://", "https://")) else "#"


def write(path, content):
    full = os.path.join(OUT, path)
    with open(full, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def page_url(slug):
    return "%s/%s.html" % (SITE_URL, slug)


# --------------------------------------------------------------------------
# CSS (inline, < 6 KB) and JS
# --------------------------------------------------------------------------
CSS = (
    ":root{--bg:#f4f7fb;--fg:#10202f;--mu:#52606f;--cd:#fff;--bd:#d8e0ea;--pr:#0a58ca;--ok:#0b8a4a;--or:#ff7a00;--rd:#d12f26}"
    "@media(prefers-color-scheme:dark){:root{--bg:#0e1621;--fg:#e8eef5;--mu:#9fb0c2;--cd:#162231;--bd:#26364a;--pr:#6ea8fe;--ok:#3ddc84}}"
    "*{box-sizing:border-box}body{margin:0;font:16px/1.55 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--fg);padding-bottom:70px}"
    "a{color:var(--pr)}.w{max-width:960px;margin:0 auto;padding:0 14px}"
    "header.t{background:var(--cd);border-bottom:1px solid var(--bd)}header.t .w{display:flex;justify-content:space-between;align-items:center;padding:10px 14px;flex-wrap:wrap;gap:8px}"
    ".logo{font-weight:800;text-decoration:none;color:var(--fg)}nav a{margin-left:12px;font-size:14px;text-decoration:none}"
    ".live{background:#e7f7ee;color:#0b5c33;font-size:13px;font-weight:600;padding:7px 14px;text-align:center}"
    "@media(prefers-color-scheme:dark){.live{background:#0f3a25;color:#b9f3d2}}"
    ".pulse{display:inline-block;animation:p 1.4s infinite}@keyframes p{50%{opacity:.35;transform:scale(1.25)}}"
    ".bc{font-size:13px;color:var(--mu);margin:12px 0 0}h1{font-size:clamp(1.45rem,4.5vw,2.1rem);line-height:1.2;margin:.5rem 0}"
    "h2{font-size:1.3rem;margin:1.6rem 0 .6rem}.mu{color:var(--mu)}.tk{font-weight:700;color:var(--rd);margin:.4rem 0}"
    ".g{display:grid;gap:14px;grid-template-columns:1fr 1fr}@media(max-width:720px){.g{grid-template-columns:1fr}}"
    ".cd{background:var(--cd);border:1px solid var(--bd);border-radius:12px;padding:16px}"
    ".tg{display:flex;gap:8px;margin:8px 0}.tg button{flex:1;padding:10px;border:2px solid var(--bd);border-radius:10px;background:transparent;color:var(--fg);font-weight:700;cursor:pointer}"
    ".tg button[aria-pressed=true]{border-color:var(--pr);background:var(--pr);color:#fff}"
    "label{display:block;font-weight:600;margin-top:10px}input[type=range]{width:100%}input[type=date]{width:100%;padding:9px;border:1px solid var(--bd);border-radius:8px;background:var(--cd);color:var(--fg)}"
    ".rs{display:flex;justify-content:space-between;padding:5px 0;border-bottom:1px dashed var(--bd)}"
    ".old{text-decoration:line-through;color:var(--mu)}.big{font-size:2.3rem;font-weight:800;color:var(--ok);line-height:1.1}"
    ".sv{display:inline-block;background:#fff1e0;color:#a04a00;font-weight:700;border-radius:20px;padding:3px 11px;font-size:14px;margin:6px 0}"
    ".cta{display:block;text-align:center;background:var(--or);color:#fff!important;font-weight:800;text-decoration:none;padding:15px 12px;border-radius:12px;margin-top:12px;animation:z 1.6s infinite;box-shadow:0 0 0 0 rgba(255,122,0,.6)}"
    "@keyframes z{70%{box-shadow:0 0 0 14px rgba(255,122,0,0)}100%{box-shadow:0 0 0 0 rgba(255,122,0,0)}}"
    "table{width:100%;border-collapse:collapse;background:var(--cd);border:1px solid var(--bd);border-radius:12px;overflow:hidden}"
    "th,td{text-align:left;padding:9px 12px;border-bottom:1px solid var(--bd);font-size:15px}th{width:44%;color:var(--mu);font-weight:600}"
    "details{background:var(--cd);border:1px solid var(--bd);border-radius:10px;margin:8px 0;padding:10px 14px}summary{cursor:pointer;font-weight:700}"
    ".ls{list-style:none;padding:0;display:grid;gap:8px;grid-template-columns:1fr 1fr}@media(max-width:720px){.ls{grid-template-columns:1fr}}"
    ".ls a{display:block;padding:10px 12px;background:var(--cd);border:1px solid var(--bd);border-radius:10px;text-decoration:none;font-size:14px}"
    ".hub{display:grid;gap:10px;grid-template-columns:repeat(auto-fill,minmax(200px,1fr))}.hub a{display:block;padding:14px;background:var(--cd);border:1px solid var(--bd);border-radius:12px;text-decoration:none;font-weight:700}.hub small{display:block;font-weight:400;color:var(--mu)}"
    "#q{width:100%;padding:14px;font-size:17px;border:2px solid var(--pr);border-radius:12px;background:var(--cd);color:var(--fg)}"
    "footer{margin-top:2.5rem;background:var(--cd);border-top:1px solid var(--bd);padding:20px 0;font-size:14px;color:var(--mu)}footer a{margin-right:12px}"
    "#sb{position:fixed;left:0;right:0;bottom:0;background:var(--cd);border-top:2px solid var(--or);padding:8px 12px;display:none;align-items:center;justify-content:space-between;gap:10px;z-index:50}"
    "#sb b{color:var(--ok);font-size:1.2rem}#sb a{background:var(--or);color:#fff;font-weight:800;text-decoration:none;padding:12px 16px;border-radius:10px;font-size:15px}"
    "@media(max-width:720px){#sb{display:flex}}"
    "#xp{position:fixed;inset:0;background:rgba(0,0,0,.6);display:none;align-items:center;justify-content:center;z-index:99;padding:16px}"
    "#xp .cd{max-width:400px;text-align:center}#xp button{background:none;border:0;color:var(--mu);margin-top:10px;cursor:pointer;text-decoration:underline}"
)

JS_COMMON = (
    "(function(){var d=new Date(),e=document.getElementById('lt');"
    "if(e)e.textContent=d.toLocaleDateString('en-US',{weekday:'long',year:'numeric',month:'long',day:'numeric'});"
    "var x=document.getElementById('xp');if(!x)return;var shown=false;"
    "try{shown=sessionStorage.getItem('xp')==='1'}catch(_){}"
    "function s(){if(shown)return;shown=true;x.style.display='flex';try{sessionStorage.setItem('xp','1')}catch(_){}}"
    "document.addEventListener('mouseout',function(v){if(!v.relatedTarget&&v.clientY<=0)s()});"
    "var c=document.getElementById('xc');if(c)c.onclick=function(){x.style.display='none'};"
    "x.addEventListener('click',function(v){if(v.target===x)x.style.display='none'})})();"
)

JS_CALC = (
    "(function(){var c=document.getElementById('calc');if(!c)return;"
    "var M=+c.dataset.m,P=+c.dataset.p,K=+c.dataset.k||4,trip=1,pax=1,$=function(i){return document.getElementById(i)};"
    "function f(n){n=Math.round(n*100)/100;return '$'+(n%1?n.toFixed(2):n)}"
    "function u(){var v=Math.ceil(pax/K),t=v*trip,tot=P*t,tx=M*t;"
    "$('tt').textContent=f(tot);$('tx').textContent=f(tx);$('sv').textContent=f(Math.max(0,tx-tot));"
    "$('pp').textContent=f(tot/pax);$('pv').textContent=pax;$('vh').textContent=v+(v>1?' vehicles':' vehicle')+(trip>1?', round-trip':', one-way')}"
    "var b=c.querySelectorAll('.tg button');"
    "for(var i=0;i<b.length;i++)b[i].onclick=function(){trip=+this.dataset.t;for(var j=0;j<b.length;j++)b[j].setAttribute('aria-pressed',b[j]===this);u()};"
    "$('px').oninput=function(){pax=+this.value;u()};"
    "var t=new Date(),n=new Date();n.setDate(n.getDate()+1);"
    "function iso(a){var m=a.getMonth()+1,d=a.getDate();return a.getFullYear()+'-'+(m<10?'0':'')+m+'-'+(d<10?'0':'')+d}"
    "var fd=$('fd');if(fd){fd.min=iso(t);fd.value=iso(n)}u()})();"
)

JS_SEARCH = (
    "(function(){var q=document.getElementById('q'),r=document.getElementById('res'),A=window.AIRPORTS||[];"
    "function esc(s){return String(s).replace(/[&<>\"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'}[c]})}"
    "function go(){var v=q.value.trim().toLowerCase();if(v.length<2){r.innerHTML='';return}"
    "var o=[];for(var i=0;i<A.length&&o.length<24;i++){var a=A[i];"
    "if((a[0]+' '+a[1]+' '+a[2]+' '+a[3]).toLowerCase().indexOf(v)>-1)o.push(a)}"
    "r.innerHTML=o.length?o.map(function(a){return '<li><a href=\"/'+esc(a[4])+'.html\">'+esc(a[0])+' - '+esc(a[1])+' ('+esc(a[2])+', '+esc(a[3])+') &middot; '+a[5]+' routes</a></li>'}).join(''):'<li class=\"mu\">No airports found. Try an IATA code like LHR or a city name.</li>'}"
    "q.addEventListener('input',go)})();"
)

# --------------------------------------------------------------------------
# shared HTML pieces
# --------------------------------------------------------------------------
def head(title, desc, canon, jsonld="", og_type="website", robots=ROBOTS):
    return (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>%s</title>"
        '<meta name="description" content="%s">'
        '<link rel="canonical" href="%s">'
        '<meta name="robots" content="%s">'
        '<meta name="last-modified" content="%s">'
        '<meta name="theme-color" content="#0a58ca">'
        '<meta property="og:type" content="%s"><meta property="og:site_name" content="%s">'
        '<meta property="og:title" content="%s"><meta property="og:description" content="%s">'
        '<meta property="og:url" content="%s">'
        '<meta name="twitter:card" content="summary"><meta name="twitter:title" content="%s">'
        '<meta name="twitter:description" content="%s">'
        "<style>%s</style>%s</head><body>"
        % (esc(title), esc(desc), esc(canon), robots, TODAY_ISO, og_type, esc(SITE_NAME),
           esc(title), esc(desc), esc(canon), esc(title), esc(desc), CSS, jsonld)
    )


def top(live=True):
    bar = ""
    if live:
        bar = ('<div class="live"><span class="pulse">\U0001F7E2</span> Live Fixed Taxi Fares &amp; '
               'Chauffeur Availability Verified: <span id="lt">%s</span></div>' % esc(TODAY_HUMAN))
    return (
        bar + '<header class="t"><div class="w"><a class="logo" href="/">\u2708 %s</a>'
        '<nav><a href="/">Search</a><a href="/ai-index.html">Top routes</a>'
        '<a href="/methodology.html">Methodology</a><a href="/about.html">About</a></nav></div></header>'
        % esc(SITE_NAME)
    )


def foot(extra_js=""):
    return (
        '<footer><div class="w"><p><b>%s</b> is an independent airport transfer comparison guide. '
        "Fares shown are partner rates and estimates; always confirm the final price at checkout.</p>"
        '<p><a href="/about.html">About</a><a href="/methodology.html">Methodology</a>'
        '<a href="/privacy.html">Privacy</a><a href="/contact.html">Contact</a>'
        '<a href="/ai-index.html">Top 500 routes</a></p>'
        "<p>Affiliate disclosure: booking buttons are affiliate links. We may earn a commission at no extra cost to you. "
        "Last updated: %s. &copy; %s %s.</p></div></footer>"
        "<script>%s%s</script></body></html>"
        % (esc(SITE_NAME), esc(TODAY_ISO), NOW.year, esc(SITE_NAME), JS_COMMON, extra_js)
    )


EXIT_POPUP = (
    '<div id="xp" role="dialog" aria-modal="true"><div class="cd"><h2 style="margin-top:0">Wait \u2013 don\'t lose your partner rate</h2>'
    '<p>%s</p><a class="cta" href="%s" target="_blank" rel="nofollow sponsored">Lock Fixed Partner Fare &amp; Book Driver \u2192</a>'
    '<button id="xc" type="button">No thanks, I\'ll pay more</button></div></div>'
)

# --------------------------------------------------------------------------
# data loading
# --------------------------------------------------------------------------
def load_rows():
    if not os.path.exists(CSV_FILE):
        sys.exit("ERROR: %s not found next to build.py" % CSV_FILE)
    with open(CSV_FILE, newline="", encoding="utf-8-sig") as f:
        rd = csv.DictReader(f)
        missing = [c for c in COLUMNS if c not in (rd.fieldnames or [])]
        if missing:
            sys.exit("ERROR: data.csv is missing columns: %s" % ", ".join(missing))
        rows, seen = [], set()
        for raw in rd:
            r = {c: (raw.get(c) or "").strip() for c in COLUMNS}
            r["slug"] = slugify(r["slug"]) if r["slug"] else ""
            if not r["slug"] or r["slug"] in seen:
                continue
            seen.add(r["slug"])
            r["_cat"] = slugify(r["category"])
            r["_cont"] = slugify(r["continent_region"])
            rows.append(r)
    if not rows:
        sys.exit("ERROR: no usable rows in data.csv")
    return rows


def static_urls(rows):
    cats = sorted({r["_cat"] for r in rows})
    conts = sorted({r["_cont"] for r in rows})
    u = [SITE_URL + "/", SITE_URL + "/ai-index.html"]
    u += ["%s/%s.html" % (SITE_URL, p) for p in ("about", "methodology", "privacy", "contact")]
    u += ["%s/category-%s.html" % (SITE_URL, c) for c in cats]
    u += ["%s/continent-%s.html" % (SITE_URL, c) for c in conts]
    return u


def all_urls(rows):
    return [page_url(r["slug"]) for r in rows] + static_urls(rows)


# --------------------------------------------------------------------------
# landing pages
# --------------------------------------------------------------------------
def pick(rnd, pool, k, exclude):
    out = []
    if not pool:
        return out
    tries = 0
    while len(out) < k and tries < k * 6:
        tries += 1
        c = pool[rnd.randrange(len(pool))]
        if c["slug"] in exclude:
            continue
        exclude.add(c["slug"])
        out.append(c)
    return out


def related(r, by_iata, by_cat, by_cont, rows):
    rnd = random.Random(r["slug"])
    ex = {r["slug"]}
    out = pick(rnd, by_iata.get(r["iata_code"], []), 5, ex)
    out += pick(rnd, by_cat.get(r["_cat"], []), 3, ex)
    out += pick(rnd, by_cont.get(r["_cont"], []), 2, ex)
    if len(out) < 10:
        out += pick(rnd, rows, 10 - len(out), ex)
    return out[:10]


def schema_graph(r, canon):
    faqs = []
    for i in range(1, 5):
        q, a = r["faq_q%d" % i], r["faq_a%d" % i]
        if q and a:
            faqs.append({"@type": "Question", "name": q,
                         "acceptedAnswer": {"@type": "Answer", "text": a}})
    product = {
        "@type": "Product",
        "@id": canon + "#product",
        "name": r["h1_heading"] or r["title"],
        "description": r["meta_description"],
        "category": r["category"],
        "brand": {"@type": "Brand", "name": SITE_NAME},
        "url": canon,
        "offers": {
            "@type": "Offer",
            "url": canon,
            "priceCurrency": "USD",
            "price": clean_num(r["partner_discounted_fare"]),
            "priceValidUntil": PRICE_VALID_UNTIL,
            "availability": "https://schema.org/InStock",
            "seller": {"@type": "Organization", "name": SITE_NAME},
        },
    }
    rc = int(num(r["review_count"]))
    if rc > 0 and num(r["rating"]) > 0:
        product["aggregateRating"] = {
            "@type": "AggregateRating",
            "ratingValue": clean_num(r["rating"]),
            "reviewCount": str(rc),
            "bestRating": "5",
            "worstRating": "1",
        }
    graph = [
        product,
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE_URL + "/"},
            {"@type": "ListItem", "position": 2, "name": r["category"],
             "item": "%s/category-%s.html" % (SITE_URL, r["_cat"])},
            {"@type": "ListItem", "position": 3, "name": r["h1_heading"] or r["title"], "item": canon},
        ]},
    ]
    if faqs:
        graph.insert(1, {"@type": "FAQPage", "mainEntity": faqs})
    return '<script type="application/ld+json">%s</script>' % ld({"@context": "https://schema.org", "@graph": graph})


def landing(r, rel):
    canon = page_url(r["slug"])
    aff = safe_link(r["affiliate_deep_link"])
    title = r["title"] or r["h1_heading"]
    h1 = r["h1_heading"] or r["title"]
    cap = int(num(r["passenger_luggage_cap"], 4)) or 4
    cap = max(1, min(cap, 12))
    savings_txt = "%s (%s%%)" % (money(r["savings_amount"]), clean_num(r["savings_percent"]))
    specs = [
        ("Airport / IATA code", "%s (%s)" % (r["airport_name"], r["iata_code"])),
        ("Destination zone", "%s, %s, %s" % (r["destination_zone"], r["city_name"], r["country_name"])),
        ("Vehicle class", r["vehicle_class"]),
        ("Passenger & luggage capacity", r["passenger_luggage_cap"]),
        ("Distance", "%s km" % r["distance_km"]),
        ("Travel time", "%s min" % r["travel_duration_mins"]),
        ("Cost per passenger", money(r["cost_per_passenger"])),
        ("Free waiting time", r["free_waiting_time"]),
        ("Flight tracking included", r["flight_tracking_included"]),
        ("Meet &amp; greet sign", None),
        ("Child seat available", r["child_seat_available"]),
        ("Tolls &amp; taxes included", r["tolls_taxes_included"]),
        ("Cancellation policy", r["cancellation_policy"]),
    ]
    rows_html = ""
    for k, v in specs:
        if k == "Meet &amp; greet sign":
            v = r["meet_and_greet_sign"]
        rows_html += "<tr><th>%s</th><td>%s</td></tr>" % (k, esc(v))
    faq_html = ""
    for i in range(1, 5):
        q, a = r["faq_q%d" % i], r["faq_a%d" % i]
        if q and a:
            faq_html += "<details%s><summary>%s</summary><p>%s</p></details>" % (" open" if i == 1 else "", esc(q), esc(a))
    rel_html = "".join('<li><a href="/%s.html">%s</a></li>' % (esc(x["slug"]), esc(x["title"] or x["h1_heading"])) for x in rel)
    popup = EXIT_POPUP % (
        esc("Book now and save %s versus a metered taxi on this route. Partner fare: %s." % (savings_txt, money(r["partner_discounted_fare"]))),
        esc(aff),
    )
    body = (
        top()
        + '<main class="w">'
        '<nav class="bc" aria-label="Breadcrumb"><a href="/">Home</a> \u203A <a href="/category-%s.html">%s</a> \u203A %s</nav>'
        "<h1>%s</h1>"
        '<p class="mu">%s</p>'
        '<p class="tk">\U0001F525 <span>%s</span> passengers checked this exact airport route today</p>'
        '<div class="g">'
        '<section class="cd" id="calc" data-m="%s" data-p="%s" data-k="%d" aria-label="Fare calculator">'
        '<h2 style="margin-top:0">Fare Calculator</h2>'
        '<div class="tg" role="group" aria-label="Trip type">'
        '<button type="button" data-t="1" aria-pressed="true">One-Way Pickup</button>'
        '<button type="button" data-t="2" aria-pressed="false">Round-Trip</button></div>'
        '<label for="fd">Flight Arrival Date</label><input type="date" id="fd" value="%s">'
        '<label for="px">Passengers: <b id="pv">1</b> <span class="mu" id="vh"></span></label>'
        '<input type="range" id="px" min="1" max="12" value="1">'
        '<div class="rs"><span>Metered taxi estimate</span><span class="old" id="tx">-</span></div>'
        '<div class="rs"><span>Per passenger</span><b id="pp">-</b></div>'
        '<div class="rs"><span>You save</span><b id="sv" style="color:var(--ok)">-</b></div></section>'
        '<section class="cd" aria-label="Partner rate">'
        '<div class="mu">Metered taxi estimate: <span class="old">%s</span></div>'
        '<div class="mu">Private base fare: <span class="old">%s</span></div>'
        '<div class="mu" style="margin-top:8px">Partner fixed fare (this vehicle)</div>'
        '<div class="big" id="tt">%s</div>'
        '<div class="sv">Save %s vs. taxi</div>'
        '<div class="mu">\u2B50 %s / 5 (%s reviews)</div>'
        '<a class="cta" href="%s" target="_blank" rel="nofollow sponsored">Lock Fixed Partner Fare &amp; Book Driver \u2192</a>'
        "</section></div>"
        "<h2>Route &amp; Chauffeur Specs</h2><table>%s</table>"
        "<h2>Route Insight</h2><p>%s</p>"
        "<h2>Frequently Asked Questions</h2>%s"
        "<h2>More Airport Transfers</h2><ul class=\"ls\">%s</ul>"
        '<p><a href="/category-%s.html">All %s transfers</a> \u00B7 <a href="/continent-%s.html">%s airport transfers</a></p>'
        "</main>"
        % (
            esc(r["_cat"]), esc(r["category"]), esc(h1), esc(h1),
            esc(r["meta_description"]), esc(r["daily_check_count"]),
            clean_num(r["metered_taxi_estimate"]), clean_num(r["partner_discounted_fare"]), cap, "",
            esc(money(r["metered_taxi_estimate"])), esc(money(r["private_base_fare"])),
            esc(money(r["partner_discounted_fare"])), esc(savings_txt),
            esc(r["rating"]), esc(r["review_count"]), esc(aff),
            rows_html, esc(r["unique_data_insight"]), faq_html, rel_html,
            esc(r["_cat"]), esc(r["category"]), esc(r["_cont"]), esc(r["continent_region"]),
        )
        + '<div id="sb"><div><div class="mu" style="font-size:12px">Fixed partner fare</div><b>%s</b></div>'
        '<a href="%s" target="_blank" rel="nofollow sponsored">Book Driver \u2192</a></div>'
        % (esc(money(r["partner_discounted_fare"])), esc(aff))
        + popup
    )
    return head(title, r["meta_description"], canon, schema_graph(r, canon), og_type="website") + body + foot(JS_CALC)


# --------------------------------------------------------------------------
# hubs, index, ai pages, static pages
# --------------------------------------------------------------------------
def hub_page(kind, key, label, items):
    slug = "%s-%s" % (kind, key)
    canon = "%s/%s.html" % (SITE_URL, slug)
    title = "%s Airport Transfers - Fixed Fares & Chauffeurs | %s" % (label, SITE_NAME)
    desc = "Compare %d fixed-fare airport transfer routes for %s. Partner rates, vehicle specs and cancellation terms." % (len(items), label)
    top_items = sorted(items, key=lambda x: -num(x["daily_check_count"]))[:300]
    li = "".join('<li><a href="/%s.html">%s</a></li>' % (esc(x["slug"]), esc(x["title"] or x["h1_heading"])) for x in top_items)
    graph = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "name": title, "url": canon, "description": desc},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE_URL + "/"},
            {"@type": "ListItem", "position": 2, "name": label, "item": canon}]},
    ]}
    body = (
        top(False) + '<main class="w"><nav class="bc"><a href="/">Home</a> \u203A %s</nav><h1>%s Airport Transfers</h1>'
        '<p class="mu">%d routes. Showing the %d most-checked.</p><ul class="ls">%s</ul></main>'
        % (esc(label), esc(label), len(items), len(top_items), li)
    )
    write(slug + ".html", head(title, desc, canon, '<script type="application/ld+json">%s</script>' % ld(graph)) + body + foot())
    return slug


def build_index(rows, cats, conts):
    canon = SITE_URL + "/"
    title = "Airport Transfer Atlas - Compare Fixed-Fare Airport Taxis & Chauffeurs"
    desc = "Search %d airport transfer routes worldwide. Compare metered taxi estimates with fixed partner fares, vehicle capacity, waiting time and cancellation terms." % len(rows)
    airports = {}
    for r in sorted(rows, key=lambda x: -num(x["daily_check_count"])):
        a = airports.setdefault(r["iata_code"], [r["iata_code"], r["airport_name"], r["city_name"], r["country_name"], r["slug"], 0])
        a[5] += 1
    popular = sorted(rows, key=lambda x: -num(x["daily_check_count"]))[:90]
    cont_cards = "".join(
        '<a href="/continent-%s.html">%s<small>%d routes</small></a>' % (esc(k), esc(v[0]), v[1]) for k, v in sorted(conts.items())
    )
    cat_cards = "".join(
        '<a href="/category-%s.html">%s<small>%d routes</small></a>' % (esc(k), esc(v[0]), v[1]) for k, v in sorted(cats.items())
    )
    pop = "".join('<li><a href="/%s.html">%s</a></li>' % (esc(x["slug"]), esc(x["title"] or x["h1_heading"])) for x in popular)
    graph = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "name": SITE_NAME, "url": canon,
         "potentialAction": {"@type": "SearchAction", "target": canon + "?q={search_term_string}",
                             "query-input": "required name=search_term_string"}},
        {"@type": "Organization", "name": SITE_NAME, "url": canon},
    ]}
    airports_js = "window.AIRPORTS=%s;" % ld(list(airports.values()))
    body = (
        top() + '<main class="w"><h1>Compare Fixed-Fare Airport Transfers Worldwide</h1>'
        '<p class="mu">Search by airport name, city or IATA code (e.g. LHR, JFK, DXB).</p>'
        '<input id="q" type="search" placeholder="Search airport, city or IATA code..." autocomplete="off" aria-label="Search airports">'
        '<ul class="ls" id="res"></ul>'
        "<h2>Browse by Region</h2><div class=\"hub\">%s</div>"
        "<h2>Browse by Category</h2><div class=\"hub\">%s</div>"
        "<h2>Popular Airport Transfer Routes</h2><ul class=\"ls\">%s</ul></main>" % (cont_cards, cat_cards, pop)
    )
    page = head(title, desc, canon, '<script type="application/ld+json">%s</script>' % ld(graph)) + body
    page += foot(airports_js + JS_SEARCH + "(function(){var m=location.search.match(/[?&]q=([^&]+)/);if(m){var q=document.getElementById('q');q.value=decodeURIComponent(m[1].replace(/\\+/g,' '));q.dispatchEvent(new Event('input'))}})();")
    write("index.html", page)


def build_ai_index(rows):
    top500 = sorted(rows, key=lambda x: -num(x["daily_check_count"]))[:500]
    canon = SITE_URL + "/ai-index.html"
    title = "Top 500 Airport Transfer Routes - Structured Summary | %s" % SITE_NAME
    desc = "Machine- and human-readable summary of the 500 most-checked airport transfer routes with fares, distance, duration and vehicle details."
    items = ""
    for x in top500:
        items += (
            '<li><a href="/%s.html"><b>%s</b></a> &mdash; %s (%s) to %s. Distance %s km, ~%s min. '
            "Metered taxi est. %s vs partner fixed fare %s (save %s). Vehicle: %s. Rating %s/5 from %s reviews.</li>"
            % (esc(x["slug"]), esc(x["h1_heading"] or x["title"]), esc(x["airport_name"]), esc(x["iata_code"]),
               esc(x["destination_zone"] + ", " + x["city_name"]), esc(x["distance_km"]), esc(x["travel_duration_mins"]),
               esc(money(x["metered_taxi_estimate"])), esc(money(x["partner_discounted_fare"])), esc(money(x["savings_amount"])),
               esc(x["vehicle_class"]), esc(x["rating"]), esc(x["review_count"]))
        )
    graph = {"@context": "https://schema.org", "@type": "ItemList", "name": title, "numberOfItems": len(top500),
             "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": page_url(x["slug"]), "name": x["title"]}
                                 for i, x in enumerate(top500)]}
    body = top(False) + '<main class="w"><h1>Top 500 Airport Transfer Routes</h1><p class="mu">Updated %s.</p><ol>%s</ol></main>' % (esc(TODAY_ISO), items)
    write("ai-index.html", head(title, desc, canon, '<script type="application/ld+json">%s</script>' % ld(graph)) + body + foot())


def static_page(slug, title, desc, inner):
    canon = "%s/%s.html" % (SITE_URL, slug)
    graph = {"@context": "https://schema.org", "@type": "WebPage", "name": title, "url": canon,
             "publisher": {"@type": "Organization", "name": SITE_NAME, "url": SITE_URL}}
    body = top(False) + '<main class="w"><h1>%s</h1>%s</main>' % (esc(title), inner)
    write(slug + ".html", head(title, desc, canon, '<script type="application/ld+json">%s</script>' % ld(graph)) + body + foot())


def build_static_pages(n_routes):
    static_page("about", "About %s" % SITE_NAME, "Who we are and how %s helps travellers compare airport transfers." % SITE_NAME,
        "<p>%s is an independent comparison guide for airport transfers. We publish %d route pages that put "
        "estimated metered-taxi costs next to fixed partner fares, so travellers can decide before they land.</p>"
        "<p>We are not a transport operator. When you press a booking button you are sent to a partner site that "
        "provides the service, and we may earn a commission from that booking at no extra cost to you.</p>"
        "<p>Prices, availability and policies can change. Always confirm the details on the partner checkout page.</p>"
        % (esc(SITE_NAME), n_routes))
    static_page("methodology", "Methodology", "How %s estimates taxi costs and presents partner fares." % SITE_NAME,
        "<h2>What the numbers mean</h2>"
        "<p><b>Metered taxi estimate</b> is an approximation based on distance, typical travel time and local tariff structures. "
        "Real meter fares vary with traffic, time of day, surcharges and tips.</p>"
        "<p><b>Private base fare</b> is the standard published rate for a pre-booked private transfer.</p>"
        "<p><b>Partner fixed fare</b> is the rate offered through our booking partners at the time of the last data update. "
        "Savings figures are the difference between the estimate and the partner fare.</p>"
        "<h2>Freshness</h2><p>Pages are regenerated regularly. The date shown at the top of each page reflects when you view it; "
        "the fare data itself reflects our most recent dataset, so the checkout page is always the final source of truth.</p>"
        "<h2>Ratings</h2><p>Ratings and review counts come from partner-supplied aggregate data.</p>")
    static_page("privacy", "Privacy Policy", "Privacy policy for %s." % SITE_NAME,
        "<p>%s does not require accounts and does not collect personal information through the calculator. "
        "The date you pick and the passenger count are processed in your browser only.</p>"
        "<p>The exit-intent notice uses your browser's session storage to avoid showing itself twice. No data is sent to us.</p>"
        "<p>Booking buttons lead to third-party partner sites, which have their own privacy policies and may set cookies, "
        "including affiliate tracking cookies. If you submit our contact form, we use the details you provide only to reply.</p>"
        "<p>Our host (Netlify) may keep standard server logs such as IP address and user agent for security and operations.</p>"
        % esc(SITE_NAME))
    static_page("contact", "Contact", "Contact %s for corrections or partnership enquiries." % SITE_NAME,
        "<p>Spotted a wrong fare or a broken link? Send us the page URL and the details.</p>"
        '<form name="contact" method="POST" data-netlify="true" netlify-honeypot="bot-field" class="cd">'
        '<input type="hidden" name="form-name" value="contact">'
        '<p hidden><label>Do not fill: <input name="bot-field"></label></p>'
        '<label for="n">Name</label><input id="n" name="name" required style="width:100%;padding:9px">'
        '<label for="e">Email</label><input id="e" type="email" name="email" required style="width:100%;padding:9px">'
        '<label for="m">Message</label><textarea id="m" name="message" rows="5" required style="width:100%;padding:9px"></textarea>'
        '<button class="cta" type="submit" style="width:100%;border:0;cursor:pointer">Send message</button></form>')


def build_sitemaps(urls):
    chunks = [urls[i:i + URLS_PER_SITEMAP] for i in range(0, len(urls), URLS_PER_SITEMAP)]
    base = NOW.replace(microsecond=0)
    idx = ['<?xml version="1.0" encoding="UTF-8"?>', '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for n, chunk in enumerate(chunks, 1):
        stamp = (base - datetime.timedelta(minutes=len(chunks) - n)).strftime("%Y-%m-%dT%H:%M:%S+00:00")
        out = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        for u in chunk:
            out.append("<url><loc>%s</loc><lastmod>%s</lastmod><changefreq>daily</changefreq></url>" % (esc(u), stamp))
        out.append("</urlset>")
        write("sitemap-%d.xml" % n, "\n".join(out))
        idx.append("<sitemap><loc>%s/sitemap-%d.xml</loc><lastmod>%s</lastmod></sitemap>" % (SITE_URL, n, stamp))
    idx.append("</sitemapindex>")
    write("sitemap_index.xml", "\n".join(idx))
    return len(chunks)


def build_crawler_files(rows):
    bots = ["*", "Googlebot", "Bingbot", "GPTBot", "PerplexityBot"]
    robots = "".join("User-agent: %s\nAllow: /\n\n" % b for b in bots)
    robots += "Sitemap: %s/sitemap_index.xml\n" % SITE_URL
    write("robots.txt", robots)
    write("%s.txt" % INDEXNOW_KEY, INDEXNOW_KEY)
    top50 = sorted(rows, key=lambda x: -num(x["daily_check_count"]))[:50]
    lines = [
        "# %s" % SITE_NAME,
        "",
        "> Independent comparison of airport transfers: estimated metered-taxi cost vs fixed partner fares, "
        "with vehicle capacity, waiting time, flight tracking and cancellation terms for %d routes." % len(rows),
        "",
        "## Key pages",
        "- [Home / search](%s/)" % SITE_URL,
        "- [Top 500 routes (structured summary)](%s/ai-index.html)" % SITE_URL,
        "- [Methodology](%s/methodology.html)" % SITE_URL,
        "- [About](%s/about.html)" % SITE_URL,
        "",
        "## Popular routes",
    ]
    for x in top50:
        lines.append("- [%s](%s): %s to %s, partner fare %s" % (
            x["title"], page_url(x["slug"]), x["iata_code"], x["destination_zone"], money(x["partner_discounted_fare"])))
    write("llms.txt", "\n".join(lines) + "\n")
    write("_headers",
          "/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: strict-origin-when-cross-origin\n"
          "/*.html\n  Cache-Control: public, max-age=0, must-revalidate\n"
          "/sitemap*.xml\n  Cache-Control: public, max-age=3600\n")


# --------------------------------------------------------------------------
# IndexNow
# --------------------------------------------------------------------------
def ping(urls):
    host = SITE_URL.replace("https://", "")
    ok = bad = 0
    for i in range(0, len(urls), 1000):
        batch = urls[i:i + 1000]
        payload = json.dumps({
            "host": host, "key": INDEXNOW_KEY,
            "keyLocation": "%s/%s.txt" % (SITE_URL, INDEXNOW_KEY),
            "urlList": batch,
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://api.indexnow.org/indexnow", data=payload, method="POST",
            headers={"Content-Type": "application/json; charset=utf-8"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                print("batch %d (%d urls): HTTP %s" % (i // 1000 + 1, len(batch), resp.status))
                ok += 1
        except urllib.error.HTTPError as e:
            print("batch %d: HTTP %s %s" % (i // 1000 + 1, e.code, e.reason))
            bad += 1
        except Exception as e:
            print("batch %d: error %s" % (i // 1000 + 1, e))
            bad += 1
        time.sleep(1)
    print("IndexNow done: %d ok, %d failed" % (ok, bad))


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
def build():
    rows = load_rows()
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)

    by_iata, by_cat, by_cont = {}, {}, {}
    cats, conts = {}, {}
    for r in rows:
        by_iata.setdefault(r["iata_code"], []).append(r)
        by_cat.setdefault(r["_cat"], []).append(r)
        by_cont.setdefault(r["_cont"], []).append(r)
        cats.setdefault(r["_cat"], [r["category"], 0])[1] += 1
        conts.setdefault(r["_cont"], [r["continent_region"], 0])[1] += 1

    for r in rows:
        write(r["slug"] + ".html", landing(r, related(r, by_iata, by_cat, by_cont, rows)))

    for k, items in by_cat.items():
        hub_page("category", k, cats[k][0], items)
    for k, items in by_cont.items():
        hub_page("continent", k, conts[k][0], items)

    build_index(rows, cats, conts)
    build_ai_index(rows)
    build_static_pages(len(rows))
    build_crawler_files(rows)
    n_sitemaps = build_sitemaps(all_urls(rows))

    print("Built %d landing pages, %d category hubs, %d continent hubs, %d sitemap files -> %s/"
          % (len(rows), len(cats), len(conts), n_sitemaps, OUT))
    print("CSS size: %d bytes" % len(CSS.encode("utf-8")))


def main():
    if "--ping" in sys.argv[1:]:
        urls = all_urls(load_rows())
        print("Pinging IndexNow with %d URLs..." % len(urls))
        ping(urls)
    else:
        build()


if __name__ == "__main__":
    main()
