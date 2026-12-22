import argparse, asyncio
from . import run

a = argparse.ArgumentParser(prog="python -m scraper")
s = a.add_subparsers(dest="cmd", required=True)
p = s.add_parser("scrape", help="scrape the enabled retailer links")
p.add_argument("--links", default="", help="comma-separated link ids; empty means all enabled")
p.add_argument("--quick", action="store_true", help="refresh prices from the list pages, open only new products")
p.add_argument("--show-browser", action="store_true")
s.add_parser("reapply", help="apply the spec library to what was already scraped")
p = s.add_parser("serve", help="run the website on this computer")
p.add_argument("--port", type=int, default=8765)
p.add_argument("--show-browser", action="store_true")
o = a.parse_args()
if o.cmd == "scrape":
    asyncio.run(run.scrape([x for x in o.links.split(",") if x], o.quick, lambda m: print(m, flush=True), o.show_browser))
elif o.cmd == "reapply":
    run.reapply()
else:
    from .server import serve
    serve(o.port, o.show_browser)
