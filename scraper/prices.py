"""Works out the everyday price and the promo price from every amount on a page."""
import re

INSTALMENT = re.compile(r"\bp\.?/?m\b|per month|/\s*m(?:on)?th|\bx\s*\d+\s*(?:months?|mths?|weeks?|payments?)|\bmonths?\b|\bweeks?\b|instal|credit|deposit|"
                        r"payflex|payjustnow|mobicred|happy ?pay|lay-?by|interest|repay|finance|budget facility|per week|fortnight", re.I)
OTHER = re.compile(r"deliver|shipping|courier|cash ?back|voucher|trade[- ]?in|ebucks|miles|points|excl(?:uding|\.)?\s*vat|ex\s+vat|orders? over|spend|warranty|insurance|"
                   r"accessor|package total|bundle total|coupon|gift card", re.I)
SAVING = re.compile(r"\b(?:you\s+)?sav(?:e|ing|ings)\b|\bdiscount\b|\boff\b|\bless\b", re.I)
WAS = re.compile(r"\bwas\b|normal(?:ly)?\b|regular|\brrp\b|\bmsrp\b|retail price|list price|old price|original|every ?day|\bbefore\b|\busual|recommended|\bpreviously\b|\bfrom price\b", re.I)
NOW = re.compile(r"\bnow\b|\bsale\b|\bspecial\b|promo|\bdeal\b|\boffer\b|our price|final", re.I)
WAS_CLASS = re.compile(r"(?:old|was|rrp|regular|list|strike\w*|compare\w*|before|original|msrp|normal|previous|retail|crossed)[-_ ]?(?:at[-_ ]?)?price|price[-_ ]*(?:old|was|rrp|regular|list|strike|compare|before|original|normal)|oldprice|wasprice", re.I)
NOW_CLASS = re.compile(r"special[-_ ]?price|sale[-_ ]?price|(?:final|current|now|promo|offer)[-_ ]?price|price[-_ ]*(?:final|current|now|sale|special|promo)|finalprice", re.I)
LOW, HIGH = 1500, 400000  # rand; nothing outside this range is a laptop price


def label(p):
    c = p["context"]
    if INSTALMENT.search(c) or OTHER.search(c):
        return "skip"
    if SAVING.search(c) and not NOW.search(c) and not WAS.search(c):
        return "save"
    if p["struck"] or WAS.search(c):
        return "was"
    if NOW.search(c) or NOW_CLASS.search(p["classes"]):
        return "now"
    if WAS_CLASS.search(p["classes"]):
        return "was"
    return "plain"


def choose(prices, stated=None, stated_was=None, top=0):
    """-> {'now': everyday or promo price to pay, 'was': higher everyday price if on promo}"""
    seen = [dict(p, kind=label(p)) for p in prices if p["value"]]
    saves = {p["value"] for p in seen if p["kind"] == "save" and not re.search(r"up to", p["context"], re.I)}
    c = [p for p in seen if p["kind"] in ("was", "now", "plain") and LOW <= p["value"] <= HIGH]
    vis = [p for p in c if p["visible"]] or c
    if vis and top is not None:  # stay beside the product title; far-away amounts belong to something else
        near = [p for p in vis if p["top"] is None or top - 700 <= p["top"] <= top + 1500]
        vis = near or vis
    pay = [p for p in vis if p["kind"] != "was"]
    was = [p["value"] for p in vis if p["kind"] == "was"]
    now = None
    # Two bare prices whose gap is the advertised saving (or, on a product card, simply two prices): higher is everyday.
    bare = sorted({p["value"] for p in pay if p["kind"] == "plain"})
    pair = next(((a, b) for a in bare for b in bare if b - a in saves and b > a), None)
    if not pair and top is None and not was and len(bare) == 2 and bare[1] <= bare[0] * 3 and not any(p["kind"] == "now" for p in pay):
        pair = (bare[0], bare[1])
    if pair:
        was.append(pair[1])
        pay = [p for p in pay if p["value"] != pair[1]]
    if stated and LOW <= stated <= HIGH:
        now = stated
        lower = [p["value"] for p in pay if p["kind"] == "now" and p["value"] < stated and p["value"] > stated * 0.3]
        if stated in was and pay:  # the shop publishes the old price in its data; the page shows the real one
            lower += [p["value"] for p in pay if stated * 0.3 < p["value"] < stated]
        if lower:
            now = min(lower)
            was.append(stated)
    elif pay:
        tagged = [p for p in pay if p["kind"] == "now"]
        big = max(p["size"] for p in (tagged or pay))
        now = next(p["value"] for p in (tagged or pay) if p["size"] >= big - 1)
        plain = [p["value"] for p in pay if p["kind"] == "plain" and p["value"] > now]
        was += [v for v in plain if v - now in saves]
    elif was:
        now = was[0]
    if not now:
        return {"now": None, "was": None}
    if stated_was:
        was.append(stated_was)
    higher = [v for v in was if now < v <= now * 4]
    for s in saves:  # "Save R 7000" confirms or supplies the everyday price
        if any(v == now + s for v in [p["value"] for p in vis] + higher):
            higher = [now + s]
            break
    else:
        if not higher and len(saves) == 1 and LOW / 10 <= min(saves) <= now * 3:
            higher = [now + min(saves)]
    return {"now": now, "was": max(set(higher), key=higher.count) if higher else None}
