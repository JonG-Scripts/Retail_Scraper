// Runs inside the page. Reads whatever the shop has rendered and returns plain
// evidence (titles, labelled specs, prices with their context, product cards).
// Nothing here is specific to one retailer: it looks for patterns every shop
// shares, not for a particular site's class names.
() => {
  const PRICE = /(?<![A-Za-z0-9])(?:R|ZAR)\s*(\d{1,3}(?:[ ,.\u00a0\u202f]\d{3})+|\d{3,7})(?:[.,]\d{2})?(?!\d)/;
  const PRICE_G = new RegExp(PRICE.source, 'g');
  const clean = s => (s || '').replace(/[\u00a0\u202f\s]+/g, ' ').trim();

  // Text with a space between separate pieces, so <b>R</b><i>12,999</i> stays readable.
  const text = (el, max = 4000) => {
    if (!el) return '';
    const out = []; let n = 0;
    const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, {
      acceptNode: t => /^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE|SVG)$/i.test(t.parentElement?.tagName || '')
        ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT });
    while (w.nextNode() && n < max) { out.push(w.currentNode.nodeValue); n += w.currentNode.nodeValue.length; }
    return clean(out.join(' '));
  };
  const priceValue = s => {
    const m = s.match(PRICE);
    return m ? parseInt(m[1].replace(/\D/g, ''), 10) : null;
  };
  const countPrices = s => (s.match(PRICE_G) || []).length;
  const visible = el => {
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) return false;
    const c = getComputedStyle(el);
    return c.visibility !== 'hidden' && c.display !== 'none' && +c.opacity !== 0;
  };
  const cls = el => (typeof el.className === 'string' ? el.className : '') + ' ' + (el.id || '');

  // ---- every price on the page, with enough context to tell what it is ----
  const all = [...document.body.querySelectorAll('*')];
  const priceEls = all.filter(el => {
    if (/^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE|OPTION|SELECT|TITLE)$/.test(el.tagName) || el.closest('svg')) return false;
    const len = el.textContent.length;
    if (len > 160 || len < 3) return false;
    const t = text(el);
    return t.length <= 90 && countPrices(t) === 1;
  });
  const set = new Set(priceEls);
  // keep only the innermost element that still holds the complete price
  const leaves = priceEls.filter(el => {
    const v = priceValue(text(el));
    return ![...el.children].some(c => set.has(c) && priceValue(text(c)) === v);
  });
  const describe = el => {
    let struck = false, classes = '';
    for (let p = el, i = 0; p && i < 4; p = p.parentElement, i++) {
      if (/^(DEL|S|STRIKE)$/.test(p.tagName) || /line-through/.test(getComputedStyle(p).textDecorationLine)) struck = true;
      if (i < 3 && countPrices(text(p)) <= 1) classes += ' ' + cls(p) + ' ' + (p.getAttribute('data-price-type') || '');
    }
    for (const c of el.querySelectorAll('*'))
      if (countPrices(text(c)) && (/^(DEL|S|STRIKE)$/.test(c.tagName) || /line-through/.test(getComputedStyle(c).textDecorationLine))) struck = true;
    // widest surrounding text that still talks about this one price only
    let context = text(el);
    for (let p = el.parentElement, i = 0; p && i < 3; p = p.parentElement, i++) {
      const t = text(p, 600);
      if (countPrices(t) !== 1 || t.length > 110) break;
      context = t;
    }
    const r = el.getBoundingClientRect(), v = visible(el);
    return { value: priceValue(text(el)), text: text(el), context, classes: clean(classes).slice(0, 200), struck, visible: v,
             size: Math.max(...[el, ...el.querySelectorAll('*')].filter(x => /\d{2}/.test(x.textContent)).map(x => parseFloat(getComputedStyle(x).fontSize) || 0)), top: v ? r.top + scrollY : null };
  };

  // ---- product cards: climb from each price to the block holding its link ----
  const here = location.href.split('#')[0];
  const norm = h => { try { const u = new URL(h, location.href); u.hash = ''; return /^https?:$/.test(u.protocol) ? u.href : null; } catch { return null; } };
  const site = location.hostname.split('.').slice(-3).join('.');
  const junk = /\/(cart|basket|checkout|wishlist|wish-list|compare|account|login|customer|review)s?(\/|$|\?)|[?&](add|remove)[-_a-z]*=|\/add(-to-\w+)?(\/|$)|#|^javascript:|^tel:|^mailto:/i;
  const links = root => {
    const a = [...root.querySelectorAll('a[href]')];
    if (root.tagName === 'A') a.push(root);
    return a.filter(x => {
      const raw = x.getAttribute('href') || '';
      if (!raw || junk.test(raw)) return false;
      const h = norm(raw);
      return h && new URL(h).hostname.endsWith(site.replace(/^www\./, ''));
    });
  };
  const urlsOf = root => [...new Set(links(root).map(a => norm(a.href)))];
  const sig = el => el ? el.tagName + '.' + cls(el).trim().split(/\s+/).filter(c => !/\d/.test(c)).slice(0, 2).join('.') : '';
  const makeCard = (el, url) => {
    const as = links(el).filter(a => norm(a.href) === url);
    const cands = [
      ...[...el.querySelectorAll('h1,h2,h3,h4,h5,h6')].map(h => text(h)),
      ...as.map(a => countPrices(text(a)) ? '' : text(a)), ...as.map(a => clean(a.title || a.getAttribute('aria-label'))),
      ...[...el.querySelectorAll('img[alt]')].map(i => clean(i.alt)),
      ...[...el.querySelectorAll('[class*=title i],[class*=name i]')].map(n => text(n)),
    ].filter(t => t && t.length > 5 && t.length < 400 && !countPrices(t));
    const title = cands.sort((a, b) => b.length - a.length)[0] || '';
    return { url, title, text: text(el, 1500).slice(0, 700), prices: leaves.filter(p => el.contains(p)).map(describe) };
  };
  const groups = new Map(), cardOf = new Map();
  for (const p of leaves) {
    let el = p, found = null;
    for (let i = 0; el && el !== document.body && i < 12; i++, el = el.parentElement) {
      if ((el.querySelector('h1') && !el.closest('li,article')) || text(el).length > 1500) break; // that is the page itself, not a card
      const u = urlsOf(el);
      if (u.length === 1) found = [el, u[0]];
      else if (u.length > 1) {
        // a single product may carry a second link (brand, "view"); accept a small repeated block
        if (!found && u.length <= 3 && text(el).length < 700) {
          const best = links(el).sort((a, b) => text(b).length - text(a).length)[0];
          found = [el, norm(best.href)];
        }
        break;
      }
    }
    if (!found || found[1] === here) continue;
    cardOf.set(p, found);
    const key = sig(found[0].parentElement) + '>' + sig(found[0]);
    if (!groups.has(key)) groups.set(key, new Map());
    if (!groups.get(key).has(found[1])) groups.get(key).set(found[1], found[0]);
  }
  const isLaptop = t => /laptop|notebook|macbook|chromebook|vivobook|zenbook|ideapad|thinkpad|ssd|ryzen|core\s*(ultra|i?\d)|\d+\s*gb/i.test(t);
  let best = null, bestScore = 0;
  for (const m of groups.values()) {
    const n = m.size, lap = [...m.values()].filter(e => isLaptop(text(e, 900))).length;
    const score = lap * 2 + n * 0.2;
    if (score > bestScore) { best = m; bestScore = score; }
  }
  const cards = [], seen = new Set();
  if (best) {
    // also pick up same-shaped blocks without a price (e.g. out of stock)
    const els = [...best.values()], proto = sig(els[0]), parents = new Set(els.map(e => e.parentElement));
    const blocks = [...best.entries()].map(([u, e]) => [e, u]);
    for (const p of parents) for (const c of p.children)
      if (sig(c) === proto && !els.includes(c)) { const u = urlsOf(c); if (u.length === 1) blocks.push([c, u[0]]); }
    blocks.sort((a, b) => a[0].compareDocumentPosition(b[0]) & 4 ? -1 : 1);
    for (const [e, u] of blocks) if (!seen.has(u) && u !== here) { seen.add(u); cards.push(makeCard(e, u)); }
  }

  // ---- structured data the shop publishes for search engines ----
  const products = []; let itemList = false;
  const visit = (o, inList) => {
    if (!o || typeof o !== 'object') return;
    if (Array.isArray(o)) { o.forEach(x => visit(x, inList)); return; }
    const t = [].concat(o['@type'] || []).map(String);
    if (t.some(x => /ItemList|CollectionPage|SearchResultsPage/.test(x))) { itemList = true; inList = true; }
    if (t.some(x => /(^|\/)Product(Group)?$/.test(x)) && !inList) products.push(o);
    for (const k in o) if (!/isRelatedTo|isSimilarTo|review/i.test(k)) visit(o[k], inList);
  };
  document.querySelectorAll('script[type*="ld+json"]').forEach(s => {
    try { visit(JSON.parse(s.textContent.trim().replace(/[\u0000-\u001f]+/g, ' ')), false); } catch {}
  });
  const meta = n => clean(document.querySelector(`meta[property="${n}"],meta[name="${n}"],meta[itemprop="${n}"]`)?.content);
  const itemprop = n => { const e = document.querySelector(`[itemtype*="schema.org/Product"] [itemprop="${n}"]`); return e ? clean(e.content || e.getAttribute('content') || text(e)) : ''; };
  const num = v => { const m = String(v ?? '').replace(/[^\d.,]/g, '').replace(/[.,]\d{1,2}$/, '').replace(/\D/g, ''); return m ? +m : null; };
  const h1s = [...document.querySelectorAll('h1')].filter(h => text(h).length > 3);
  const h1 = h1s.sort((a, b) => text(b).length - text(a).length)[0];
  const h1Text = text(h1);
  const words = s => new Set(clean(s).toLowerCase().split(/[^a-z0-9]+/).filter(x => x.length > 1));
  const overlap = (a, b) => { const A = words(a), B = words(b); let n = 0; A.forEach(x => B.has(x) && n++); return A.size ? n / A.size : 0; };
  const ld = products.find(p => h1Text && overlap(p.name || '', h1Text) > 0.5) || (products.length === 1 ? products[0] : null);
  let ldPrice = null, ldWas = null;
  if (ld) {
    const offers = [].concat(ld.offers || ld.hasVariant?.[0]?.offers || []);
    const o = offers[0] || {};
    ldPrice = num(o.price ?? o.lowPrice ?? [].concat(o.priceSpecification || [])[0]?.price);
    for (const s of [].concat(o.priceSpecification || []))
      if (/List|Strikethrough|SRP|MSRP|Regular/i.test(s.priceType || '')) ldWas = num(s.price);
      else if (s.price && /Sale/i.test(s.priceType || '')) ldPrice = num(s.price);
  }

  // ---- specifications: any repeated label/value pairing ----
  const pairs = [];
  const add = (k, v, inOther) => {
    k = clean(k).replace(/\s*[:：]\s*$/, ''); v = clean(v);
    if (!k || !v || k.length > 60 || v.length > 400 || k === v || countPrices(v) || /^\d+$/.test(k)) return;
    pairs.push([k, v]);
  };
  const cardEls = new Set([...cardOf.values()].map(x => x[0]));
  // page header/footer/menus, but not a <header> that belongs to the product itself
  const chrome = el => el.closest('footer,nav') || (el.closest('header') && !el.closest('main,article,[role=main]'));
  const inCard = el => { for (let p = el; p; p = p.parentElement) if (cardEls.has(p)) return true; return false; };
  const skip = el => chrome(el) || inCard(el);
  document.querySelectorAll('tr').forEach(tr => {
    const c = [...tr.children].filter(x => /^(TD|TH)$/.test(x.tagName));
    if (c.length >= 2 && !skip(tr)) for (let i = 0; i + 1 < c.length; i += 2) add(text(c[i]), text(c[i + 1]));
  });
  document.querySelectorAll('dt').forEach(dt => {
    let d = dt.nextElementSibling;
    if (d && d.tagName === 'DD' && !skip(dt)) add(text(dt), text(d));
  });
  const two = new Map();
  all.forEach(el => {
    if (el.children.length === 2 && /^(DIV|LI|P|SPAN|SECTION|UL)$/.test(el.tagName) && el.textContent.length < 460) {
      const [a, b] = el.children;
      if (/^(IMG|BUTTON|INPUT|SVG|A)$/i.test(a.tagName) || /^(IMG|BUTTON|INPUT|SVG)$/i.test(b.tagName)) return;
      const k = text(a), v = text(b);
      if (!k || !v || k.length > 60) return;
      const key = sig(el.parentElement) + '>' + sig(el) + '>' + sig(a);
      if (!two.has(key)) two.set(key, []);
      two.get(key).push([k, v, el]);
    }
  });
  for (const g of two.values()) if (g.length >= 3) g.forEach(([k, v, el]) => { if (!skip(el)) add(k, v); });
  document.querySelectorAll('li,p,div,span,td').forEach(el => {
    if (el.children.length > 4 || el.textContent.length > 300 || el.querySelector('li,p,div,table')) return;
    const m = text(el).match(/^([A-Za-z][A-Za-z0-9 ()\/&.-]{1,45}?)\s*[:：]\s+?(.{1,240})$/);
    if (m && !skip(el)) add(m[1], m[2]);
  });
  // "Processor: ...<br>Memory: ..." inside one block
  document.querySelectorAll('br').forEach(br => {
    const prev = br.previousSibling, t = clean(prev && (prev.nodeType === 3 ? prev.nodeValue : prev.textContent));
    const before = prev && prev.nodeType === 3 && prev.previousSibling && /^(B|STRONG)$/.test(prev.previousSibling.nodeName || '') ? prev.previousSibling.textContent : '';
    const m = clean(before + ' ' + t).match(/^([A-Za-z][A-Za-z0-9 ()\/&.-]{1,45}?)\s*[:：]\s*(.{1,240})$/);
    if (m && !skip(br)) add(m[1], m[2]);
  });
  const specs = [], dup = new Set();
  for (const [k, v] of pairs) { const id = (k + '|' + v).toLowerCase(); if (!dup.has(id)) { dup.add(id); specs.push([k, v]); } }

  // ---- free text: bullets and description ----
  const bullets = [];
  document.querySelectorAll('main li, main p, [class*=descr i], [id*=descr i], [itemprop=description], [class*=feature i] li').forEach(el => {
    if (skip(el) || el.querySelector('ul,table')) return;
    const t = text(el, 2500); if (t.length > 8 && !bullets.includes(t)) bullets.push(t.slice(0, 1500));
  });
  const desc = clean([typeof ld?.description === 'string' ? ld.description.replace(/<[^>]+>/g, ' ') : '', meta('description'), ...bullets].join(' | ')).slice(0, 6000);

  // ---- main product prices: ignore anything inside another product's card ----
  const h1Top = h1 && visible(h1) ? h1.getBoundingClientRect().top + scrollY : 0;
  const main = leaves.filter(p => !inCard(p) && !chrome(p)).map(describe);

  // ---- what kind of page is this? ----
  const buy = [...document.querySelectorAll('button,input[type=submit],a')].filter(b => /add to (cart|basket|trolley|bag)|buy now/i.test(text(b) || b.value || '') && !inCard(b)).length;
  const specish = t => /\d+\s*(gb|tb)\b/i.test(t) || /ryzen|core\s*(ultra|i?\d)|celeron|macbook|snapdragon/i.test(t);
  let product = 0, listing = 0;
  if (ld) product += 3;
  if (/product/i.test(meta('og:type'))) product += 2;
  if (specish(h1Text)) product += 2;
  if (specs.length >= 6) product += 1;
  if (buy && buy <= 3) product += 1;
  if (cards.length >= 3) listing += 2;
  if (cards.length >= 8) listing += 2;
  if (itemList) listing += 1;
  if (!specish(h1Text)) listing += 1;
  if (document.querySelector('link[rel=next],a[rel=next],[class*=pagination i],[class*=pager i]')) listing += 1;
  if (products.length > 2 && !ld) listing += 1;

  const body = clean(document.body.innerText).slice(0, 200000);
  const cnt = body.match(/(?:showing|items?|products?|results?|viewing|viewed)?\s*\d+(?:\s*(?:-|–|to)\s*\d+)?\s+of\s+(\d[\d ,]*\d|\d)\b/i);
  const cnt2 = body.match(/\b(\d{1,4})\s+(?:products|results|items|laptops)\b(?:\s+found)?/i);
  return {
    url: here, kind: product > listing ? 'product' : cards.length ? 'listing' : product >= 3 ? 'product' : 'unknown', score: { product, listing },
    h1: h1Text, h1Top, docTitle: clean(document.title), ogTitle: meta('og:title'),
    ld: ld ? { name: clean(ld.name), sku: String(ld.sku || ld.mpn || ''), brand: clean(typeof ld.brand === 'string' ? ld.brand : ld.brand?.name), price: ldPrice, was: ldWas,
      props: [].concat(ld.additionalProperty || []).map(p => [clean(p?.name), clean(String(p?.value ?? ''))]).filter(p => p[0] && p[1]) } : null,
    metaPrice: num(meta('product:price:amount') || meta('og:price:amount') || itemprop('price')),
    metaBrand: meta('product:brand') || meta('og:brand') || itemprop('brand'),
    prices: main, specs: specs.slice(0, 200), text: desc, cards,
    expected: cnt ? +cnt[1].replace(/\D/g, '') : cnt2 ? +cnt2[1] : null, bodyLength: body.length, bodyStart: body.slice(0, 600),
  };
}
