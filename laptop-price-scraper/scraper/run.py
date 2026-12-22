"""Scrapes every enabled link and writes the table used by the website."""
import asyncio, datetime, json, os, pathlib, re
from .specs import Library, build_row, is_laptop, tidy, key
from .prices import choose

ROOT = pathlib.Path(__file__).parents[1]
DATA = pathlib.Path(os.environ.get("LPS_DATA") or ROOT / "docs" / "data")
now = lambda: datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load(name, default):
    p = DATA / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def save(name, value, lines=False):
    DATA.mkdir(parents=True, exist_ok=True)
    if lines:  # one record per line keeps the file small and its history readable
        s = "[\n" + ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in value) + "\n]\n"
    else:
        s = json.dumps(value, ensure_ascii=False, indent=1) + "\n"
    tmp = DATA / (name + ".tmp")
    tmp.write_text(s, encoding="utf-8")
    tmp.replace(DATA / name)


def evidence(link, d, card=None):
    """Page data -> the compact record kept so names can be re-applied without scraping again."""
    ld = d.get("ld") or {}
    titles = [t for t in (d.get("h1"), ld.get("name"), card and card["title"], d.get("ogTitle"), d.get("docTitle")) if t]
    # the most detailed of the product's own names, but never the page <title> with its slogans unless nothing else exists
    title = max(titles[:3] or titles, key=lambda t: (min(len(t), 160)), default="")
    price = choose(d.get("prices", []), ld.get("price") or d.get("metaPrice"), ld.get("was"), d.get("h1Top") or 0)
    if card:
        cp = choose(card["prices"], None, None, None)
        if not price["now"]:
            price = cp
        elif not price["was"] and cp["was"] and cp["now"] == price["now"]:
            price["was"] = cp["was"]
    specs = (ld.get("props") or []) + d.get("specs", [])
    return {"link": link["id"], "retailer": link["name"], "url": d["url"], "title": tidy(title)[:300], "brand": ld.get("brand") or d.get("metaBrand") or "",
            "specs": [[k[:60], v[:240]] for k, v in specs][:90], "text": tidy(d.get("text", ""))[:3000], "price": price, "seen": now()}


def rebuild(records, lib, links, status, updated):
    rows, review, seen = [], {}, set()
    order = {l["id"]: i for i, l in enumerate(links)}
    names = {l["id"]: l["name"] for l in links}
    skipped = {}
    for ev in sorted((e for e in records if e["link"] in order), key=lambda e: order[e["link"]]):
        ev["retailer"] = names[ev["link"]]
        uid = (ev["retailer"].lower(), ev["url"].split("?")[0] if not re.search(r"[?&](id|pid|sku|product)", ev["url"]) else ev["url"])
        if uid in seen:
            continue
        seen.add(uid)
        row, notes = build_row(ev, lib)
        if not is_laptop(ev, row, lib):
            skipped[ev["link"]] = skipped.get(ev["link"], 0) + 1
            continue
        row["link"], row["seen"] = ev["link"], ev["seen"]
        rows.append(row)
        for r in notes:
            k = (r["field"], key(r["raw"]))
            review.setdefault(k, {**r, "count": 0, "url": ev["url"]})["count"] += 1
    rows.sort(key=lambda r: (r["Retailer"].lower(), (r["Brand"] or "~").lower(), (r["Model"] or "").lower(), r["RRP"] or 0))
    for i, s in status.items():
        s["skipped"] = skipped.get(i, 0)
        s["rows"] = sum(r["link"] == i for r in rows)
    save("results.json", {"updated": updated, "status": status, "rows": rows,
                          "review": sorted(review.values(), key=lambda r: (r["field"], -r["count"]))})
    return rows


def reapply():
    old = load("results.json", {})
    rows = rebuild(load("evidence.json", []), Library(load("library.json", None)), load("retailers.json", {})["links"],
                   old.get("status", {}), old.get("updated"))
    print(f"Spec library applied to {len(rows)} laptops.")


async def scrape_link(browser, link, known, quick, settings, log):
    from .browser import Shop, Blocked, collect_listing, read_product
    st = {"at": now(), "state": "ok", "found": 0, "expected": None, "failed": 0, "message": ""}
    out = []
    ctx = await browser.new_context(locale="en-ZA", timezone_id="Africa/Johannesburg", viewport={"width": 1366, "height": 900})
    ctx.set_default_timeout(30000)
    await ctx.route("**/*", lambda r: r.abort() if r.request.resource_type in ("image", "media", "font") else r.continue_())
    shop = Shop(ctx, log, settings.get("respect_robots", True), settings.get("delay_seconds", 0.6))
    page = await ctx.new_page()
    try:
        log(f"{link['name']}: opening {link['url']}")
        await shop.open(page, link["url"])
        first = await shop.probe(page)
        if first["kind"] == "product":
            log("  detected: single product page")
            d = await read_product(shop, page, link["url"])
            out.append(evidence(link, d))
            st["found"] = st["expected"] = 1
        elif first["cards"]:
            log("  detected: product list")
            cards, expected = await collect_listing(shop, page, first, settings.get("max_pages", 40), log)
            st["expected"] = expected if expected and expected >= len(cards) else None
            jobs, done = asyncio.Queue(), [0]
            for c in cards.values():
                old = known.get(c["url"])
                cp = choose(c["prices"], None, None, None)
                if quick and old and cp["now"]:
                    out.append({**old, "link": link["id"], "price": cp, "seen": now()})
                else:
                    jobs.put_nowait(c)
            total = jobs.qsize()
            if quick:
                log(f"  {len(out)} prices refreshed from the list, {total} new products to open")
            blocked = [0]

            async def worker():
                pg = await ctx.new_page()
                while not jobs.empty():
                    c = jobs.get_nowait()
                    try:
                        if blocked[0] >= 4:
                            raise Blocked("The site stopped answering part-way through.")
                        ev = evidence(link, {**await read_product(shop, pg, c["url"]), "url": c["url"]}, c)
                    except Exception as e:  # keep what the list itself shows rather than losing the laptop
                        blocked[0] = blocked[0] + 1 if isinstance(e, Blocked) else blocked[0]
                        st["failed"] += 1
                        if not st["message"]:
                            st["message"] = str(e).splitlines()[0][:200]
                        ev = evidence(link, {"url": c["url"], "text": c["text"]}, c)
                    else:
                        blocked[0] = 0
                    out.append(ev)
                    done[0] += 1
                    if done[0] % 10 == 0 or done[0] == total:
                        log(f"  {link['name']}: {done[0]} of {total} product pages read")
                await pg.close()
            await asyncio.gather(*(worker() for _ in range(min(settings.get("tabs", 3), max(total, 1)))))
            st["found"] = len(cards)
            if st["failed"]:
                st["state"] = "partial"
            elif st["expected"] and st["found"] < st["expected"]:
                st["state"], st["message"] = "partial", f"The site says it has {st['expected']} products; {st['found']} were reachable."
        else:
            st["state"], st["message"] = "empty", "The page opened, but no products with prices were found on it."
    except Blocked as e:
        st["state"], st["message"] = "blocked", str(e)
    except Exception as e:
        st["state"], st["message"] = "error", (str(e).splitlines() or [type(e).__name__])[0][:200]
    finally:
        await ctx.close()
    log(f"  {link['name']}: {st['state']}, {len(out)} products. {st['message']}")
    return link["id"], st, out


async def scrape(only=None, quick=False, log=print, show_browser=False):
    from playwright.async_api import async_playwright
    config = load("retailers.json", {"links": []})
    settings = config.get("settings", {})
    links = [l for l in config["links"] if (l["id"] in only if only else l.get("enabled", True))]
    if not links:
        log("No retailer links are switched on.")
        return
    records = load("evidence.json", [])
    known = {e["url"]: e for e in records if e.get("specs")}
    old = load("results.json", {})
    status = old.get("status", {})
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=not show_browser)
        gate = asyncio.Semaphore(2)

        async def one(l):
            async with gate:
                return await scrape_link(browser, l, known, quick, settings, log)
        for r in asyncio.as_completed([one(l) for l in links]):
            i, st, out = await r
            if out:  # a blocked or failed run never wipes the previous prices
                records = [e for e in records if e["link"] != i] + out
            elif any(e["link"] == i for e in records):
                st["message"] += " Showing the previous prices."
            status[i] = st
            save("evidence.json", records, lines=True)
        await browser.close()
    config = load("retailers.json", config)
    ids = {l["id"] for l in config["links"]}
    status = {k: v for k, v in status.items() if k in ids}
    save("evidence.json", [e for e in records if e["link"] in ids], lines=True)
    rows = rebuild(records, Library(load("library.json", None)), config["links"], status, now())
    log(f"Finished. {len(rows)} laptops in the table.")
