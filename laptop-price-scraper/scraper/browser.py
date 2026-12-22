"""Opens pages in a normal Chromium browser and collects evidence with probe.js."""
import asyncio, pathlib, re, time
from urllib.parse import urljoin, urlsplit

PROBE = (pathlib.Path(__file__).parent / "probe.js").read_text(encoding="utf-8")
PROBE = PROBE[PROBE.index("() => {"):]
BLOCK_WORDS = re.compile(r"just a moment|access denied|verify (?:that )?you are (?:a )?human|are you a robot|unusual traffic|"
                         r"request (?:was )?blocked|attention required|enable javascript and cookies to continue|pardon our interruption|captcha", re.I)

SCROLL = """async () => {
  const wait = ms => new Promise(r => setTimeout(r, ms));
  let still = 0, last = 0;
  for (let i = 0; i < 60 && still < 3; i++) {
    window.scrollBy(0, Math.max(600, innerHeight * 0.9)); await wait(140);
    const h = document.documentElement.scrollHeight, end = scrollY + innerHeight >= h - 5;
    if (end) await wait(350);
    still = end && document.documentElement.scrollHeight === last ? still + 1 : 0; last = document.documentElement.scrollHeight;
  }
}"""

# Finds "Load more" or "Next page" however the shop has built it, and tags it for the scraper.
CONTROLS = """() => {
  const vis = e => { const r = e.getBoundingClientRect(), c = getComputedStyle(e); return r.width > 0 && r.height > 0 && c.visibility !== 'hidden'; };
  const label = e => ((e.innerText || e.value || '') + '').replace(/\\s+/g, ' ').trim();
  document.querySelectorAll('[data-lps]').forEach(e => e.removeAttribute('data-lps'));
  const off = e => e.disabled || e.getAttribute('aria-disabled') === 'true' || /(^|[\\s_-])disabled/i.test(e.className + ' ' + (e.parentElement?.className || ''));
  const carousel = e => e.closest('[class*=slick i],[class*=swiper i],[class*=carousel i],[class*=slider i],[class*=splide i],[class*=gallery i],[aria-roledescription=carousel]');
  const els = [...document.querySelectorAll('a,button,[role=button],input[type=button]')].filter(e => !off(e) && !carousel(e) && vis(e));
  const more = els.find(e => /^(load|show|view|see)\\s+more(\\s+(products|items|results|laptops))?\\s*(\\(?\\d*\\)?)?$/i.test(label(e)) && !e.closest('nav,header,footer,aside'));
  if (more) { more.setAttribute('data-lps', 'more'); return { more: true }; }
  const rel = document.querySelector('link[rel~=next]');
  let next = els.find(e => /(^|\\s)next(\\s|$)/i.test(e.getAttribute('rel') || ''))
    || els.find(e => /^(next( page)?|go to next page)( [›»>→])?$/i.test(label(e)) || /^(go to )?next( page)?$/i.test((e.getAttribute('aria-label') || e.title || '').trim()))
    || els.find(e => /(^|[\\s_-])next([\\s_-]|$)/i.test(e.className) && e.closest('[class*=pag i],[class*=toolbar i],nav'))
    || els.find(e => /^[›»>→]$/.test(label(e)) && e.closest('[class*=pag i],nav'));
  if (!next) { // numbered pages only: take current + 1
    const box = [...document.querySelectorAll('[class*=pagin i],[class*=pager i],nav[aria-label*=pag i]')].find(b => b.querySelectorAll('a,button').length > 1);
    if (box) {
      const cur = box.querySelector('[aria-current],.active,.current,.selected,[class*=active i],[class*=current i]');
      const n = parseInt((cur?.textContent || '').match(/\\d+/)?.[0] || new URL(location.href).searchParams.get('p') || new URL(location.href).searchParams.get('page') || '1', 10);
      next = [...box.querySelectorAll('a,button')].find(e => label(e).match(/^(?:page )?(\\d+)$/i)?.[1] === String(n + 1));
    }
  }
  if (next) {
    const href = next.tagName === 'A' && next.getAttribute('href') && !/^(#|javascript:)/i.test(next.getAttribute('href')) ? next.href : null;
    next.setAttribute('data-lps', 'next'); return { next: true, href };
  }
  return rel && rel.href ? { next: true, href: rel.href } : {};
}"""

OPEN_SPECS = """() => {
  let n = 0;
  for (const e of document.querySelectorAll('a,button,[role=tab],[role=button],summary,h2,h3,h4,li,div')) {
    const t = (e.innerText || '').replace(/\\s+/g, ' ').trim();
    if (t.length > 40 || !/^\\W*(tech(nical)?\\s+)?(product\\s+)?(spec(ification)?s?|more info(rmation)?|details|product (information|details|description)|description|view (all|full) spec\\w*)\\W*$/i.test(t)) continue;
    const h = e.tagName === 'A' ? e.getAttribute('href') || '' : '';
    if (h && !/^(#|javascript:)/i.test(h) && h.split('#')[0] !== location.pathname && h.split('#')[0] !== location.href.split('#')[0]) continue;
    if (e.getAttribute('aria-expanded') === 'true' || e.getAttribute('aria-selected') === 'true') continue;
    if (e.closest('header,footer,nav')) continue;
    try { e.click(); n++; } catch {}
    if (n > 8) break;
  }
  return n;
}"""


class Blocked(Exception):
    pass


class Robots:
    """robots.txt rules for generic crawlers, including * and $ wildcards."""
    def __init__(self, text):
        self.rules, agents, open_group = [], [], False
        for line in text.splitlines():
            line = line.split("#")[0].strip()
            if ":" not in line:
                continue
            k, v = (x.strip() for x in line.split(":", 1))
            k = k.lower()
            if k == "user-agent":
                agents = agents + [v] if open_group else [v]
                open_group = True
            elif k in ("allow", "disallow"):
                open_group = False
                if "*" in agents and v:
                    rx = re.escape(v).replace(r"\*", ".*")
                    self.rules.append((len(v), k == "allow", re.compile(rx[:-2] + "$" if rx.endswith(r"\$") else rx)))
            else:
                open_group = False

    def allowed(self, url):
        u = urlsplit(url)
        path = (u.path or "/") + (f"?{u.query}" if u.query else "")
        hits = [(n, ok) for n, ok, rx in self.rules if rx.match(path)]
        return max(hits)[1] if hits else True


class Shop:
    """One browser session shared by all pages of a retailer."""
    def __init__(self, context, log, respect_robots=True, delay=0.6):
        self.ctx, self.log, self.delay, self.respect = context, log, delay, respect_robots
        self.robots, self.last, self.lock = {}, 0, asyncio.Lock()

    async def check(self, url):
        u = urlsplit(url)
        if u.scheme not in ("http", "https") or not u.netloc:
            raise ValueError("That is not a valid web address.")
        if not self.respect:
            return
        root = f"{u.scheme}://{u.netloc}"
        if root not in self.robots:
            try:
                r = await self.ctx.request.get(root + "/robots.txt", timeout=15000)
                kind = r.headers.get("content-type", "")
                self.robots[root] = Robots(await r.text() if r.ok and "html" not in kind else "")
            except Exception:
                self.robots[root] = Robots("")
        if not self.robots[root].allowed(url):
            raise PermissionError("This site's robots.txt asks scrapers not to open this address.")

    async def open(self, page, url):
        await self.check(url)
        for attempt in (1, 2, 3):
            async with self.lock:  # polite gap between requests to the same shop
                gap = self.delay - (time.monotonic() - self.last)
                if gap > 0:
                    await asyncio.sleep(gap)
                self.last = time.monotonic()
            try:
                r = await page.goto(url, wait_until="domcontentloaded", timeout=45000)
            except Exception as e:
                if attempt < 3:
                    await asyncio.sleep(2 * attempt)
                    continue
                raise RuntimeError(f"Page did not load ({str(e).splitlines()[0][:120]})")
            status = r.status if r else 200
            if status in (429, 500, 502, 503, 504) and attempt < 3:
                await asyncio.sleep(min(30, 4 * attempt ** 2))
                continue
            break
        try:
            await page.wait_for_load_state("networkidle", timeout=6000)
        except Exception:
            pass
        if status in (401, 403, 429, 503):
            raise Blocked(f"The site refused the visit (code {status}).")
        if status in (404, 410):
            raise FileNotFoundError(f"Page not found (code {status}).")
        return page

    async def probe(self, page):
        for i in range(3):
            d = await page.evaluate(PROBE)
            if d["bodyLength"] < 3000 and BLOCK_WORDS.search(d["docTitle"] + " " + d["bodyStart"]):
                raise Blocked("The site showed a 'prove you are human' page.")
            if d["cards"] or d["prices"] or d["ld"] or i == 2:
                return d
            await asyncio.sleep(1.5)  # content still being drawn


async def collect_listing(shop, page, first, max_pages, log):
    """Follows paging, "load more" and endless scroll. Returns ({url: card}, expected count)."""
    cards, expected, here, n = {}, first["expected"], first, 1
    visited = {page.url.split("#")[0]}
    while True:
        await page.evaluate(SCROLL)
        c = await page.evaluate(CONTROLS)
        clicks = 0
        while c.get("more") and clicks < max_pages * 2:
            before = await page.evaluate("document.querySelectorAll('a[href]').length")
            try:
                await page.click("[data-lps=more]", timeout=5000)
                await page.wait_for_function(f"document.querySelectorAll('a[href]').length > {before}", timeout=9000)
            except Exception:
                break
            clicks += 1
            await page.evaluate(SCROLL)
            c = await page.evaluate(CONTROLS)
        here = await shop.probe(page)
        fresh = [k for k in here["cards"] if k["url"] not in cards]
        for k in fresh:
            cards[k["url"]] = k
        expected = here["expected"] if n == 1 and here["expected"] else expected
        log(f"  page {n}: {len(fresh)} new products, {len(cards)} so far" + (f" of {expected}" if expected else ""))
        if not c.get("next") or not fresh or n >= max_pages:
            break
        try:
            if c.get("href"):
                nxt = c["href"].split("#")[0]
                if nxt in visited:
                    break
                visited.add(nxt)
                await shop.open(page, urljoin(page.url, nxt))
            else:
                mark = here["cards"][0]["url"] if here["cards"] else ""
                await page.evaluate("document.querySelector('[data-lps=next]').click()")
                await page.wait_for_function("u => ![...document.querySelectorAll('a[href]')].slice(0, 4000).some(a => a.href.split('#')[0] === u)",
                                             arg=mark, timeout=12000)
                await asyncio.sleep(0.8)
        except (Blocked, PermissionError) as e:
            log(f"  stopped at page {n + 1}: {e}")
            break
        except Exception:
            break
        n += 1
    return cards, expected


async def read_product(shop, page, url):
    await shop.open(page, url)
    d = await shop.probe(page)
    if len(d["specs"]) < 5 and await page.evaluate(OPEN_SPECS):  # specs hidden behind a tab that loads on click
        await asyncio.sleep(1.2)
        d2 = await shop.probe(page)
        if len(d2["specs"]) >= len(d["specs"]):
            for k in ("ld", "metaPrice"):
                d2[k] = d2[k] or d[k]
            d2["prices"] = d2["prices"] if any(p["visible"] for p in d2["prices"]) else d["prices"]
            d = d2
    return d
