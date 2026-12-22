"""Turns the evidence collected from a page into one clean table row.

Two layers work together:
  1. Pattern rules recognise a spec however it is written ("i7-1355U", "Core™ i7 1355U").
  2. The spec library (docs/data/library.json, edited on the website) decides the
     name that goes in the table. The library always wins over the rules.
"""
import re

COLUMNS = ["Retailer", "Brand", "Model", "CPU", "CPU Family", "RAM", "Storage", "Screen Size",
           "Screen Type", "Touch Screen", "Graphics", "NPU (Tops)", "OS", "Bundle", "RRP", "Promo"]
EMPTY = {"", "n/a", "na", "none", "no", "-", "tbc", "not applicable", "unknown", "0", "0gb", "not specified"}
RAM_SIZES = {2, 3, 4, 6, 8, 12, 16, 18, 20, 24, 32, 36, 40, 48, 64, 96, 128}


def tidy(s):
    s = str(s or "")
    for a, b in (("®", " "), ("™", " "), ("©", " "), ("\u2011", "-"), ("\u2010", "-"), ("–", "-"), ("—", "-"),
                 ("”", '"'), ("“", '"'), ("″", '"'), ("’", "'"), ("‘", "'"), ("''", '"'), ("\u00a0", " ")):
        s = s.replace(a, b)
    s = re.sub(r"\((?:R|TM|C)\)", " ", s, flags=re.I)
    return re.sub(r"\s+", " ", s).strip()


def key(s):
    """Loose form used to compare names: case, punctuation and trademark signs ignored."""
    return re.sub(r"[^a-z0-9.+]+", " ", tidy(s).lower()).strip()


class Library:
    def __init__(self, data):
        self.data = data
        self.fields = data["fields"]
        self.index = {}
        for field, entries in self.fields.items():
            rows = []
            for order, e in enumerate(entries):
                names = [e["name"]] + list(e.get("aliases", []))
                # A bare CPU code such as "350" exists in more than one family, so on its own it proves nothing.
                if field == "cpu":
                    names = [f'{e.get("family", "")} {e["name"]}'] + list(e.get("aliases", []))
                for n in names:
                    k = key(n)
                    if k:
                        rows.append((k, order, e))
            self.index[field] = rows
        self.labels = {f: [key(x) for x in v] for f, v in data["labels"].items()}

    def exact(self, field, value):
        k = key(value)
        for a, _, e in self.index.get(field, []):
            if a == k:
                return e
        return None

    def find(self, field, text, by_order=False):
        """Best library entry mentioned in text. Longest wording wins, or list order if by_order."""
        t = f" {key(text)} "
        best = None
        for a, order, e in self.index.get(field, []):
            pos = t.find(f" {a} ")
            if pos >= 0:
                rank = (order, -len(a)) if by_order else (-len(a), pos)
                if best is None or rank < best[0]:
                    best = (rank, e, a)
        return best and (best[1], best[2])


# ---------------------------------------------------------------- labelled specs
def pick_labels(specs, lib, field):
    """Values whose label means `field`, most specific label first."""
    out = []
    for i, want in enumerate(lib.labels.get(field, [])):
        for k, v in specs:
            if key(k) == want and key(v) not in EMPTY and v not in out:
                out.append(v)
    if not out:  # e.g. "Processor (CPU)" or "Memory - installed"
        for want in lib.labels.get(field, []):
            if len(want) < 3:
                continue
            for k, v in specs:
                kk = key(k)
                if f" {want} " in f" {kk} " and len(kk) - len(want) <= 14 and key(v) not in EMPTY and v not in out \
                        and not re.search(r"max|speed|type|slot|support|brand|core|thread|cache|expand|cable|weight|bright|refresh|resol", kk):
                    out.append(v)
    return out


# ---------------------------------------------------------------- CPU
UNIT = r"(?!\s*(?:GB|TB|MB|G\b|T\b|nits?|hz|mhz|ghz|w\b|wh|mah|mm|cm|inch|\"|core|-core|%|\.\d))"
NUM3 = r"\d{3}(?:HX|HK|[UHVPEKX])?(?:\s?Plus)?\b" + UNIT


def cpu_from(text, title=False):
    """-> (code, family) from free text; either may be None."""
    t = tidy(text)
    f = re.I
    apple = re.search(r"\b(apple|mac\s?book|imac|m[1-9]\s+(?:pro|max|ultra)?\s*\(?\d+[- ]?core)\b", t, f)
    if apple:
        m = re.search(r"\b(M[1-9]|A\d{2})(?:\s*(Pro|Max|Ultra))?\b(?!\s*key)", t, f)
        if m:
            return (m[1] + (m[2] or "")).upper(), "Apple Silicon"
    m = re.search(r"\bKom\w{3,6}o\s*-?(\d{3,4})\b", t, f) or re.search(r"\bMediaTek\s+(?!MT)(\d{3,4})\b", t, f)
    if m:
        return "KOMPANIO" + m[1], "MediaTek"
    m = re.search(r"\bMT\d{4}[A-Z]?\b", t, f)
    if m or re.search(r"\bmediatek\b", t, f):
        return (m[0].upper() if m else None), "MediaTek"
    m = re.search(r"\b(X[12][EP]?)[- ]?(\d{2})[- ]?(\d{3})\b", t, f)
    s = re.search(r"\bsnapdragon\b\s*(X2?)?\s*(elite extreme|elite|plus)?", t, f)
    if m or s:
        code = (m[1] + m[2] + m[3]).upper() if m else None
        gen = "X2" if (code or "").startswith("X2") or (s and (s[1] or "").upper() == "X2") else "X"
        tier = (s[2] or "").title() if s else ""
        if not tier and code:
            tier = {"P": "Plus", "E": "Elite"}.get(code[2], "")
        if not code and s and not s[1]:
            return None, "Qualcomm Snapdragon"
        return code, " ".join(x for x in ("Snapdragon", gen, tier) if x)
    m = re.search(r"\bN1X?\b", t)
    if m and re.search(r"nvidia|spark", t, f):
        return m[0].upper(), "NVIDIA Grace"
    # Intel Core Ultra: "Core Ultra 7 255H", "Core U9-386H", "Intel Ultra 5 235U", "Ultra X7 358H"
    m = re.search(rf"\b(?:Ultra\s*(X?)([579])|(?:Intel\s*)?Core\s*U([579])|U([579])(?=[- ]\d{{3}}[UHVP]))\b(?:\s*(?:processor|series\s*\d))?\s*(?:\(series \d\))?\s*[- ]?({NUM3})?", t, f)
    if m:
        fam = f"Core Ultra {(m[1] or '').upper()}{m[2] or m[3] or m[4]}"
        return ((m[5] or "").upper().replace(" ", "") or None), fam
    m = re.search(r"\bRyzen\s*AI\s*(MAX\s*\+?|[3579])\s*(PRO\s*)?(HX\s*)?[- ]?(\d{3})?\b" + UNIT, t, f) \
        or re.search(r"\bR([3579])\s*AI\s*()(HX\s*)?[- ]?(\d{3})?\b" + UNIT, t, f)
    if m:
        fam = "AMD Ryzen AI MAX" if m[1].upper().startswith("MAX") else f"Ryzen AI {m[1]}"
        return ((("HX" if m[3] else "") + m[4]) if m[4] else None), fam
    m = re.search(r"\bRyzen\s*-?\s*([3579])\s*(?:PRO\s*)?[- ]?(?:(\d{4}(?:HX3D|HX|HS|[UHCGE])?|10|30|40|1[1-7]0|15[05]|2[0-8]0)\b" + UNIT + ")?", t, f)
    if not m or not m[2]:
        r = re.search(r"\bR([3579])[- ]?(\d{4}(?:HX3D|HX|HS|[UHC]))\b", t, f)
        m = r or m
    if m:
        return (m[2].upper() if m[2] else None), f"Ryzen {m[1]}"
    m = re.search(r"\b(?:Core\s*)?i([3579])\b\s*[- ]?\s*(?:processor\s*)?[- ]?(\d{4,5}(?:HX|HK|G\d|[UHPYTK])?|N3\d\d)?\b" + UNIT, t, f)
    if m:
        code = m[2]
        if not code:
            g = re.search(r"\b1[0-4]\d{2,3}(?:HX|HK|G\d|[UHP])\b", t, f)
            code = g and g[0]
        return (code.upper() if code else None), f"Core i{m[1]}"
    m = re.search(rf"(?<!\d )(?<!\d-)\bCore\s*([3579])\b\s*(?:processor|series\s*\d)?\s*[- ]?(N3\d\d|{NUM3})?", t, f)
    if m and not re.match(r"\s*(gpu|cpu)", t[m.end():], f):
        return (m[2].upper().replace(" ", "") if m[2] else None), f"Core {m[1]}"
    m = re.search(r"\bCeleron\b\D{0,14}?\b([NJ]?\d{4}[UYC]?)?\b" + UNIT, t, f)
    if m:
        g = re.search(r"\b[NJ]\d{4}\b", t, f)
        return ((m[1] or (g and g[0]) or "").upper() or None), "Celeron"
    m = re.search(r"\bPentium\b\s*(Gold|Silver)?", t, f)
    if m:
        g = re.search(r"\b(?:N\d{4}|\d{4}[UY])\b", t, f)
        return (g[0].upper() if g else None), f"Pentium {m[1].title()}" if m[1] else "Intel Pentium"
    m = re.search(r"\bAthlon\b(?:\s*(?:Gold|Silver))?\s*(\d{3,4}[UGE]?)?\b" + UNIT, t, f)
    if m:
        return (m[1].upper() if m[1] else None), "Athlon"
    m = re.search(r"\b(N(?:50|95|97|100|150|200|250|305|355|350))\b", t, f)
    if m:
        c = m[1].upper()
        return c, ("Core 3" if c == "N355" else "Core i3" if c == "N305" else "Intel N")
    if title:
        m = re.search(r"\bR([3579])\b(?!\s\d{3}\b)", t)
        if m:
            return None, f"Ryzen {m[1]}"
    return None, None


def cpu(ev, title, spec_vals, lib):
    joined = " ".join(spec_vals)
    texts = [title, joined, ev["text"]]
    # The library's own wording comes first
    hit = next((h for h in (lib.find("cpu", x) for x in texts[:2]) if h), None)
    tc, tf = cpu_from(title, True)
    sc, sf = cpu_from(joined)
    if not sf and joined:  # label values like Processor Model Number = "120U" with no family beside them
        m = re.search(r"\b(?:1[0-4]\d{2,3}(?:HX|G\d|[UHP])|\d{3}(?:HX|[UHV])|\d{4}(?:HX|HS|U)|[MN]\d{1,4})\b", tidy(joined))
        sc = m and m[0].upper()
    if tf:
        code, fam = tc or (sc if sf in (tf, None) else None), tf
        if not tc and not code and sf and sf.split()[0] == tf.split()[0] and sc:
            code, fam = sc, sf
    else:
        code, fam = sc, sf
    note = None
    if tc and sc and sf and (tc, tf) != (sc, sf):
        note = f"Title says {tf} {tc}, spec table says {sf} {sc}. Used the title."
    if not fam:
        dc, df = cpu_from(ev["text"][:3000])
        code, fam = code or dc, df
    elif not code:
        dc, df = cpu_from(ev["text"][:3000])
        if df == fam:
            code = dc
    if hit:
        e = hit[0]
        return e["name"], e.get("family") or fam, note, None
    if not fam and not code:
        return None, None, note, (joined or None)
    e = lib.exact("cpu", f"{fam or ''} {code or ''}")
    if e:
        return e["name"], e.get("family") or fam, note, None
    if code:  # recognised by pattern, not yet in the library: use it, and offer it for review
        return code, fam, note, ("new", f"{fam or ''} {code}".strip())
    return None, fam, note, None


# ---------------------------------------------------------------- memory and storage
CAP = re.compile(r"(?:(\d)\s*[x×]\s*)?(?<![\d.])(\d{1,4}(?:\.\d)?)\s*(GB|TB|G(?=\s*(?:RAM|SSD|DDR))|T(?=\s*SSD))(?![a-z])", re.I)


def gb(n, unit):
    n = float(n) * (1000 if unit[0].upper() == "T" else 1)
    return {1024: 1000, 2048: 2000, 4096: 4000, 500: 512, 480: 512, 240: 256, 250: 256, 120: 128}.get(int(n), int(n))


def show(n):
    return f"{n // 1000}TB" if n >= 1000 and n % 1000 == 0 else f"{n}GB"


def capacities(text):
    """[(size, 'ram'|'storage'|None)] judged by the words next to each number."""
    t = re.sub(r"(?:up to|max(?:imum)?|expandable to|upgrad\w+ to|supports?)\s*(?:of\s*)?\d+\s*(?:GB|TB)(?:\s*(?:RAM|memory|SSD))?", " ", tidy(text), flags=re.I)
    out, last = [], 0
    ms = list(CAP.finditer(t))
    for i, m in enumerate(ms):
        size = gb(m[2], m[3]) * (int(m[1]) if m[1] and m[1] != "0" else 1)
        end = ms[i + 1].start() if i + 1 < len(ms) else len(t)
        after, before = t[m.end():min(end, m.end() + 34)].lower(), t[max(last, m.start() - 22):m.start()].lower()
        last = m.end()
        if re.match(r"[\s(,-]*(?:of\s+)?(?:gddr|vram|graphics|gpu|geforce|rtx|video|cloud|onedrive|usb|/s)", after) or re.search(r"(rtx|gtx|rx)\s*\d{4}\s*(ti|laptop gpu)?\W*$", before):
            continue
        kind = None
        if re.match(r"[\s(,-]*(?:(?:onboard|unified|of|system|lp|soldered|installed|\d{4}\s?m\w+)\s*)*(?:lp)?(?:ddr|ram\b|memory|unified|dimm|so-?dimm)", after):
            kind = "ram"
        elif re.match(r"[\s(,-]*(?:(?:of|fast|m\.?2|pcie\S*|gen\s?\d|\d\.0|internal|nvme|solid|hard|x\d)\s*)*(?:ssd|hdd|nvme|emmc|ufs|storage|state|drive|rom|flash|pcie|m\.?2|sata)", after):
            kind = "storage"
        elif re.search(r"(ram|memory)\W*$", before):
            kind = "ram"
        elif re.search(r"(ssd|hdd|storage|drive|emmc|ufs)\W*$", before):
            kind = "storage"
        out.append((size, kind))
    return out


def shorthand(title):
    """'... Ultra 7 355 16 512 Laptop' or '6C 8 256' : a RAM size followed directly by a drive size."""
    m = re.search(r"\b(4|8|12|16|18|24|32|36|48|64)\s*(?:GB)?\s*[/ +|,-]\s*(128|256|512|1|2)\s*(TB?|GB?)?\b(?!\s*core)", tidy(title), re.I)
    if not m or (m[2] in "12" and not (m[3] or "").upper().startswith("T")):
        return None, None
    return int(m[1]), gb(m[2], m[3] or "G")


def bare(value, default):
    m = re.fullmatch(r"\s*(\d{1,4})\s*", str(value))
    return gb(m[1], default) if m else None


def memory(ev, title, ram_vals, sto_vals):
    tcap = capacities(title)
    dcap = capacities(ev["text"][:2500])
    sram = [c for v in ram_vals for c in [s for s, k in capacities(v) if k != "storage"] or [bare(v, "G")] if c in RAM_SIZES]
    ssto = [c for v in sto_vals for c in [s for s, k in capacities(v) if k != "ram"] or [bare(v, "G")] if c]
    srt = shorthand(title)
    free = [s for s, k in tcap if k is None]
    first = lambda *lists: next((x for l in lists for x in l if x), None)

    ram = first([s for s, k in tcap if k == "ram" and s in RAM_SIZES], sram, [srt[0]],
                sorted(s for s in free if s in RAM_SIZES and s <= 64), [s for s, k in dcap if k == "ram" and s in RAM_SIZES])
    ok = lambda s: s and s >= 32 and s != ram and (not ram or s > ram)  # stops "16GB storage" mistakes
    big = sorted((s for s in free if ok(s) and (s >= 64)), reverse=True)
    drives = [s for s, k in tcap if k == "storage" and ok(s)] or [s for s in dict.fromkeys(ssto) if ok(s)] \
        or [s for s in [srt[1]] if ok(s)] or big[:1] or [s for s, k in dcap if k == "storage" and ok(s)][:1]
    drives = list(dict.fromkeys(drives))
    # Two drives only when the page clearly lists both an SSD and a hard drive
    both = len(drives) > 1 and re.search(r"\bHDD\b|hard (?:disk|drive)", title + " " + " ".join(sto_vals), re.I)
    sto = " + ".join(show(d) for d in drives[:2]) if both else show(max(drives)) if drives else None
    return (show(ram) if ram else None), sto


# ---------------------------------------------------------------- everything else
def screen_size(title, vals, text):
    def from_text(t, need_unit=True):
        t = tidy(t)
        for m in re.finditer(r"(?<![\d.])(1[0-9](?:\.\d{1,2})?)\s*-?\s*(?:\"|'|inch|in\b)", t, re.I):
            return float(m[1])
        m = re.search(r"(?<![\d.])(\d{2}\.\d)\d?\s*cm", t, re.I)
        if m and 25 < float(m[1]) < 48:
            return round(float(m[1]) / 2.54, 1)
        m = re.search(r"(?<![\d.,])(1[0-8]\.\d)(?![\d.]|\s*(?:GB|TB|kg|GHz|mm|cm|TOPS|hours?|hrs?))", t, re.I)
        return float(m[1]) if m else None
    v = next((x for x in map(from_text, vals) if x), None)
    if not v:
        v = next((float(m[1]) for m in (re.fullmatch(r"\s*(1[0-8](?:\.\d+)?)\s*", tidy(x)) for x in vals) if m), None)
    if not v:
        v = from_text(title) or from_text(display_text(text[:4000]))
    if not v:  # "MacBook Air 13 M5", "OmniBook 5 14 Intel ..."
        head = re.split(r"\b(?:intel|amd|ryzen|core|celeron|snapdragon|mediatek|M\d|A18|\d+\s*GB)\b", tidy(title), flags=re.I)[0]
        m = re.findall(r"(?<![\w.-])(1[1-8])(?![\w.])", head)
        v = float(m[-1]) if m else None
    if not v:
        v = from_text(text[:2500])
    return (f"{v:g}" + '"') if v and 10 <= v <= 18.6 else None


def display_text(text):
    return " | ".join(s for s in re.split(r"[|\n;•]|\s/\s|,\s|(?<=[a-z])\. ", text) if re.search(r"display|screen|panel|nits|\d\s*(?:-?inch|\")", s, re.I)
                      and not re.search(r"camera|webcam|external|monitor", s, re.I))


def graphics(title, vals, text, fam, lib):
    def discrete(t):
        t = tidy(t)
        m = re.search(r"\b(RTX|GTX|MX)\s*-?\s*(?:PRO\s*)?(A?\d{3,4})\s*(Ti|Super|Ada)?\b", t, re.I)
        if m:
            return f"{m[1].upper()} {m[2].upper()}" + (f" {m[3].title()}" if m[3] else "")
        m = re.search(r"\bRX\s*(\d{4})\s*(XT|[MS])?\b", t, re.I)
        return f"RX {m[1]}{(m[2] or '').upper()}" if m else None
    joined = " | ".join(vals)
    raw = discrete(title) or discrete(joined)
    if not raw and re.search(r"gaming|rog|tuf|legion|loq|omen|victus|nitro|predator|katana|raider|stealth|strix|alienware|rtx|nvidia", title + joined, re.I):
        m = re.search(r"(?<!\d)([2-5]0[5-9]0)\s*(Ti)?\b(?!\s*(?:GB|TB|mah|mhz))", tidy(title), re.I)
        raw = f"RTX {m[1]}" + (" Ti" if m[2] else "") if m else discrete(text)
    if raw:
        e = lib.exact("gpu", raw) or (lib.find("gpu", raw) or [None])[0]
        return (e["name"], None, None) if e else (raw, ("new", raw), None)
    for t in (joined, title):
        h = lib.find("gpu", t)
        if h:
            return h[0]["name"], None, None
    for words, name in lib.data.get("gpu_by_cpu", {}).items():
        if fam and key(words) in key(fam):
            return name, (joined or None), "Graphics not listed on the page; filled from the CPU family."
    return None, joined or None, None


def npu(vals, text):
    for v in vals:
        m = re.search(r"(\d{1,3})(?:\.\d+)?\s*\+?\s*(?:TOPS)?", v, re.I)
        if m and 5 <= int(m[1]) <= 200:
            return int(m[1])
    t = tidy(text)
    for rx in (r"NPU[^|.]{0,40}?(\d{2,3})(?:\.\d+)?\s*\+?\s*TOPS", r"(\d{2,3})(?:\.\d+)?\s*\+?\s*(?:NPU\s*TOPS|TOPS[^|.]{0,20}?NPU)", r"(\d{2,3})(?:\.\d+)?\s*\+?\s*TOPS"):
        m = re.search(rx, t, re.I)
        if m:
            return int(m[1])
    return None


def touch(title, vals, text, lib):
    for v in vals:
        if re.match(r"\s*(yes|true|touch|multi|10|y\b)", v, re.I):
            return "Yes"
        if re.match(r"\s*(no|false|non|n\b)", v, re.I):
            return "No"
    scope = title + " | " + display_text(text)
    if re.search(r"non[- ]?touch", scope, re.I):
        return "No"
    scope = re.sub(r"touch\s?(?:pad|bar|id|pro)", " ", scope, flags=re.I)
    if lib.find("touch", scope):
        return "Yes"
    return "No" if any(re.fullmatch(r"\s*(no|non[- ]?touch)\s*", v, re.I) for v in vals) else None


def bundle(title, vals, text, lib):
    found = []
    extra = " | ".join(s for s in re.split(r"[|;•]|\[\+\]|/", text) if re.search(r"\b(free|bonus|gift|bundled?)\b", s, re.I) and len(s) < 160
                       and not re.search(r"deliver|shipping|warranty", s, re.I))
    for t in (title, " | ".join(vals), extra):
        for a, _, e in lib.index.get("bundle", []):
            if f" {a} " in f" {key(t)} " and e["name"] not in found:
                found.append(e["name"])
    return " + ".join(found) or None


SPEC_START = re.compile(
    r"\b(?:intel|amd|apple m\d|ryzen|core\s*(?:ultra|i?[3579])\b|intelcore|ultra\s*x?[579]\s*[- ]?\d{3}|u[579][- ]\d{3}|i[3579][- ]?\d{3,5}|celeron|pentium|athlon|"
    r"snapdragon|qualcomm|mediatek|kom\w{3,5}o|r[3579]\b(?:[- ](?:\d{4}|ai)|\s*$|\s)|n\d{3,4}\b|m[1-9]\b|a18|nvidia|geforce|rtx|gtx|radeon|\d+\s*(?:gb|tb)\b|"
    r"(?:4|8|12|16|24|32)\s+(?:256|512)\b|windows|win\s?1[01]|w11|laptop|notebook|ddr\d|ssd|wuxga|fhd|full hd|oled|ips|copilot)", re.I)


def model(title, brand, lib):
    t = tidy(title)
    t = re.sub(r"\((?:open box|new|refurb\w*|demo)\)", " ", t, flags=re.I)
    apple = brand == "Apple"
    if apple:  # core counts and RAM separate MacBook versions, so keep them as your example does
        ms = list(CAP.finditer(t))
        cut = next((m.start() for m in ms if m[3][0].upper() == "T" or gb(m[2], m[3]) >= 128), None)
        t = t[:cut] if cut else t
    else:
        first_word = re.match(r"\S+\s*", t)
        for m in SPEC_START.finditer(t):
            if m.start() >= (first_word.end() if first_word else 0) and len(t[:m.start()].split()) >= 2:
                t = t[:m.start()]
                break
    t = re.sub(r"\s*\b(?:gaming|business|convertible|student|premium|thin and light)?\s*(?:laptops?|notebooks?|deal)\b", " ", t, flags=re.I) if len(t.split()) > 3 else t
    for e in lib.fields.get("model", []):
        for a in [e["name"]] + e.get("aliases", []):
            t = re.sub(rf"(?<!\w){re.escape(a)}(?!\w)", e["name"], t, flags=re.I)
    t = re.sub(r"(?<!TUF)\s+gaming\s*$", "", t.strip(), flags=re.I) if len(t.split()) > 2 else t
    t = re.sub(r"[\s,/|(\[+&:-]+$|\s+(?:with|and|in|-)\s*$", "", re.sub(r"\s+", " ", t)).strip(" -|,")
    return t or tidy(title)


def money(ev):
    """RRP is the everyday price. Promo is filled only when the page shows a lower price."""
    p = ev.get("price") or {}
    now, was = p.get("now"), p.get("was")
    if now and was and was > now:
        return was, now
    return (now or was), None


def build_row(ev, lib):
    title = tidy(ev["title"])
    specs = ev["specs"]
    g = lambda f: pick_labels(specs, lib, f)
    notes, review = [], []

    def see(field, raw, used=None):
        raw = tidy(raw)[:120]
        if raw and key(raw) not in EMPTY:
            review.append({"field": field, "raw": raw, "used": used})

    def simple(field, vals, *more, by_order=False):
        for t in list(vals) + list(more):
            h = lib.find(field, t, by_order)
            if h:
                return h[0]["name"]
        if vals:
            see(field, vals[0])
        return None

    b = lib.find("brand", title)
    brand = b[0]["name"] if b else None
    if not brand:
        declared = [x for x in [ev.get("brand")] + g("brand") if x]
        e = next((lib.find("brand", d) for d in declared if lib.find("brand", d)), None)
        brand = e[0]["name"] if e else (declared[0] if declared else None)
        if brand and not e:
            see("brand", brand, brand)

    code, fam, note, rv = cpu(ev, title, g("cpu"), lib)
    if note:
        notes.append(note)
    if isinstance(rv, tuple):
        see("cpu", rv[1], code)
    elif rv:
        see("cpu", rv)
    ram, sto = memory(ev, title, g("ram"), g("storage"))
    gpu, rv, note = graphics(title, g("gpu"), ev["text"], fam, lib)
    if note and re.search(r"gaming|rog|tuf|legion|loq|omen|victus|nitro|predator|katana|raider|alienware", title, re.I):
        notes.append(note)  # a gaming laptop should name its graphics card, so this one deserves a look
    if isinstance(rv, tuple):
        see("gpu", rv[1], gpu)
    elif rv:
        see("gpu", rv, gpu)
    os_ = simple("os", g("os"), title, ev["text"])
    if not os_ and brand == "Apple":
        os_ = "macOS"
    panel = simple("screen_type", g("screen_type"), title, display_text(ev["text"]), by_order=True)
    rrp, promo = money(ev)
    row = dict(zip(COLUMNS, [ev["retailer"], brand, model(title, brand, lib), code, fam, ram, sto,
                             screen_size(title, g("screen_size"), ev["text"]), panel,
                             touch(title, [v for k, v in specs if key(k) in lib.labels["touch"]], ev["text"] + " | display " + " | display ".join(g("screen_type") + g("screen_size")), lib), gpu, npu(g("npu"), title + " | " + ev["text"]), os_,
                             bundle(title, g("bundle"), ev["text"], lib), rrp, promo]))
    if not rrp:
        notes.append("No price found on the page.")
    for f, c in (("CPU", "CPU"), ("RAM", "RAM"), ("Storage", "Storage")):
        if not row[c] and not (c == "CPU" and fam):
            notes.append(f"{f} not found on the page.")
    row.update(url=ev["url"], title=ev["title"], notes=notes)
    return row, review


def is_laptop(ev, row, lib):
    t = f" {key(ev['title'])} "
    if any(f" {key(x)} " in t for x in lib.data.get("not_laptops", [])):
        return False
    return bool(row["CPU Family"] or (row["RAM"] and row["Storage"]))
