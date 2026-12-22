"""Four mock shops built in unrelated ways, plus one that refuses scrapers. All data is invented."""
import json, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs

BLURB = "<p>Some general words about this shop and its many departments. </p>" * 6
# ---- Shop A: server-rendered, unlabelled div specs, "Normal Price", ?p=2 paging, many decoy amounts
A = [
 ("asus-vivobook-120u", "ASUS Vivobook X1504 Intel® Core™ 5 120U 16GB RAM 512GB SSD Storage Laptop", 19999, 12999,
  [("Display Technology", "FHD"), ("Resolution", "Full HD (1920 x 1080)"), ("Screen Size", "15.6-inch"), ("HDD Capacity", "N/A"), ("SSD Capacity", "512GB"), ("Processor Cores", "10 Cores"), ("Processor", "Intel Core 5"), ("Processor Model Number", "120U"), ("RAM Capacity", "16GB"), ("RAM Type", "DDR4"), ("Operating System", "Windows 11 Home")]),
 ("dell-pro-15", "Dell Pro 15 Essential Intel® Core™ i7 1355U 16GB RAM 512GB SSD Laptop", 21999, None,
  [("Display Technology", "IPS"), ("Screen Size", "15-inch"), ("SSD Capacity", "16GB"), ("Processor", "Intel Core i7"), ("Processor Model Number", "1355U"), ("RAM Capacity", "16GB"), ("Graphics Card", "Intel® UHD Graphics"), ("Operating System", "Windows 11 Home")]),
 ("macbook-air", "Apple MacBook Air 13 M5 10 Core CPU 8 Core GPU 16GB 512GB SSD Midnight", 24999, 23999,
  [("Display Technology", "Liquid Retina Display"), ("Screen Size", "13-inch"), ("SSD Capacity", "512GB"), ("Processor", "Apple M5"), ("Processor Model Number", "M5"), ("RAM Capacity", "16GB"), ("Operating System", "macOS")]),
 ("omnibook-flip", "HP Omnibook X Flip 16 AMD Ryzen™ AI 7 350 16GB RAM 1TB SSD OLED Laptop", 32999, None,
  [("Display Technology", "OLED"), ("Touch Screen", "Yes"), ("Screen Size", "16-inch"), ("SSD Capacity", "1TB"), ("Processor", "AMD Ryzen AI 7"), ("Processor Model Number", "350"), ("RAM Capacity", "16GB"), ("NPU", "50 TOPS"), ("Operating System", "Windows 11 Home")]),
 ("volkano-bag", "Volkano 15.6\" Element Backpack Black", 1999, None, []),
]
def money(n): return f"R {n:,}"
def a_price(n, w):
    if not w: return f'<div class="price-box"><span class="price">{money(n)}</span></div>'
    return f'<div class="price-box"><div><span class="price">{money(n)}</span><div>Normal Price</div></div><div>OR</div><div><span class="price" style="font-size:24px">{money(w)}</span> <span>more</span><div>Sale ends Sunday, 27 December 2026</div></div></div>'
def a_card(p):
    slug, t, n, w, _ = p
    pr = f'<span class="price">{money(n)}</span>' + (f'<span class="price">{money(w)}</span><span>more</span>' if w else "")
    save = f"<div>Save R {n - w}</div>" if w else ""
    return f'<li class="item product"><a href="/a/{slug}"><img alt="{t}"></a>{save}<button>Add To Cart</button><a href="/a/{slug}">{t}</a><div class="prices">{pr}</div><div>(12)</div></li>'
def shop_a(path, q):
    head = '<header><a href="/a/">Home</a><a href="/a/laptops">Laptops</a></header>'
    if path == "/a/laptops":
        p = int(q.get("p", ["1"])[0]); items = A[(p - 1) * 3:p * 3]
        pag = "".join(f'<li class="{"current" if i == p else ""}"><a href="/a/laptops?p={i}">{i}</a></li>' for i in (1, 2))
        return f'{head}<main><h1>Laptops</h1><p>Showing {min(p*3,5)} of 5</p><ol>{"".join(map(a_card, items))}</ol><ul class="pagination">{pag}</ul>{BLURB}</main>'
    p = next((x for x in A if path == "/a/" + x[0]), None)
    if not p: return None
    slug, t, n, w, sp = p
    specs = "<h3>Specifications</h3>" + "".join(f"<div class='row'><div>{k}</div><div>{v}</div></div>" for k, v in sp)
    others = "".join(a_card(x) for x in A if x is not p) + "".join(a_card((f"other-{i}", f"HP Omnibook 5 14 Intel Core 5 320 8GB RAM 512GB SSD Laptop {i}", 17999, 16999, [])) for i in range(4))
    return f'''{head}<main>{"<div>Save R %d</div>" % (n - w) if w else ""}<div>Product Code: 0000{n}</div><h1>{t}</h1><ul><li>Windows 11 Home</li><li>Great display</li></ul>
      {a_price(n, w)}<div><span>129 990</span> miles</div><div>R 821 pm x 24 months</div><div><div>Interest Rate: 18%</div><div>Credit Price: R 19,704</div></div>
      <button>Add to Cart</button><div><b>R 3,250</b> <span>for 6 weeks</span></div><a href="#additional">SPECIFICATIONS</a><div style="display:none">{specs}</div>
      <h2>Alternative Products</h2><ul>{others}</ul></main>'''

# ---- Shop B: JavaScript app, scrambled class names, "Load more", specs only drawn after a click
B = [{"id": i, **p} for i, p in enumerate([
 {"t": "MSI Katana 15 i7-13620H 16GB DDR5 1TB NVMe RTX 4060 8GB 15.6\" FHD 144Hz W11H", "p": 24999, "w": 29999, "s": {"CPU": "Intel® Core™ i7-13620H (up to 4.9GHz)", "Memory": "16GB (2x 8GB) DDR5-5200, max 64GB", "Storage": "1TB M.2 NVMe SSD", "Graphics": "NVIDIA® GeForce RTX™ 4060 Laptop GPU 8GB GDDR6", "Display": "15.6\" FHD (1920x1080) IPS-Level 144Hz", "OS": "Windows 11 Home"}},
 {"t": "Lenovo Yoga Slim 7x Copilot+ PC", "p": 27999, "w": None, "s": {"CPU": "Qualcomm Snapdragon® X Elite X1E-78-100", "Memory": "32GB LPDDR5x", "Storage": "1024GB SSD", "Graphics": "Integrated Qualcomm® Adreno™ GPU", "Display": "14.5\" 3K OLED touch", "NPU": "45 TOPS", "OS": "Win 11 Home"}},
 {"t": "Acer Nitro V 15 Gaming Notebook", "p": 18999, "w": 21999, "s": {"CPU": "AMD Ryzen™ 7 9777HX", "Memory": "16 GB", "Storage": "512 GB", "Graphics": "GeForce RTX5050", "Display": "39.6 cm (15.6\") IPS", "OS": "Windows 11 Home"}},
 {"t": "Lenovo V15 G4 Notebook", "p": 9999, "w": None, "s": {"CPU": "Intel Celeron N4500", "Memory": "8GB DDR4", "Storage": "256GB SSD", "Graphics": "Intel UHD Graphics", "Display": "15.6 inch FHD TN", "OS": "FreeDOS"}},
])]
B_APP = """<div id=root></div><script>
const css='<style>.x1a{display:flex;gap:9px}.q9{text-decoration:line-through;font-size:12px}.k2{font-size:22px}</style>';
const R=n=>'R'+String(n).replace(/\\B(?=(\\d{3})+$)/g,'\\u00a0');
fetch('/b/api').then(r=>r.json()).then(all=>setTimeout(()=>{const id=new URLSearchParams(location.search).get('id'),root=document.getElementById('root');
 if(id===null){let n=2;const draw=()=>{root.innerHTML=css+'<h1>Notebooks</h1><section class=z8>'+all.slice(0,n).map(x=>`<div class=x1a><a class=u7 href="/b/item?id=${x.id}"><span class=t5>${x.t}</span><span class=k2>${R(x.p)}</span>${x.w?`<span class=q9>${R(x.w)}</span>`:''}</a></div>`).join('')+'</section>'+(n<all.length?'<button id=m>Show more products</button>':'')+'<p>'+'About our store and delivery. '.repeat(40)+'</p>';
   const m=document.getElementById('m');if(m)m.onclick=()=>setTimeout(()=>{n+=2;draw()},300)};draw()}
 else{const x=all[id];root.innerHTML=css+`<h1>${x.t}</h1><div><span class=k2>${R(x.p)}</span>${x.w?`<span class=q9>${R(x.w)}</span>`:''}</div><div>Pay R 999 per month</div><button>Add to basket</button><div><button role=tab id=d>Description</button><button role=tab id=s aria-selected=false>Specifications</button></div><div id=pane>${'A capable machine for work and play. '.repeat(20)}</div>`;
   document.getElementById('s').onclick=()=>setTimeout(()=>{document.getElementById('pane').innerHTML='<table>'+Object.entries(x.s).map(([k,v])=>`<tr><td>${k}</td><td>${v}</td></tr>`).join('')+'</table>'},200)}
},400));</script>"""

# ---- Shop C: WooCommerce style: structured data, <del>/<ins>, rel=next pages, dt/dd specs
C = [("lenovo-loq", "Lenovo LOQ 15IRX9 Gaming Laptop + Free Wireless Mouse", 22999, 26999, {"Processor": "Intel Core i5-13450HX", "Installed RAM": "24GB DDR5", "Hard Drive": "512GB PCIe SSD", "Graphics Card": "RTX 5050 8GB", "Screen Size": "15.6", "Panel Type": "IPS", "Touchscreen": "No", "Operating System": "Windows 11 Home"}),
     ("surface-pro", "Microsoft Surface Pro 11 for Business", 34999, None, {"Processor": "Intel® Core™ Ultra 7 processor 268V", "Installed RAM": "32GB LPDDR5x", "Hard Drive": "1TB SSD", "Graphics Card": "Intel® Arc™ Graphics", "Screen Size": "13 inch", "Panel Type": "PixelSense Flow Display", "Touchscreen": "Yes", "Operating System": "Windows 11 Pro"}),
     ("huawei-d16", "Huawei MateBook D16 2024", 13999, None, {"Processor": "12th Gen Intel® Core™ i5-12450H Processor", "Installed RAM": "16GB", "Hard Drive": "512GB", "Graphics Card": "Intel® UHD Graphics", "Screen Size": "16\"", "Panel Type": "IPS", "Operating System": "Windows 11 Home"})]
def c_price(n, w): f = lambda x: f'<span class="amount"><bdi><span>R</span>{x:,}.00</bdi></span>'; return f'<p class="price"><del>{f(w)}</del> <ins>{f(n)}</ins></p>' if w else f'<p class="price">{f(n)}</p>'
def shop_c(path, q):
    pages = {"/c/shop/": C[:2], "/c/shop/page/2/": C[2:]}
    if path in pages:
        items = "".join(f'<li class="product type-product post-{n}"><a href="/c/product/{s}/"><h2 class="title">{t}</h2>{c_price(n, w)}</a><a href="?add-to-cart={n}">Add to cart</a></li>' for s, t, n, w, _ in pages[path])
        nav = '<nav class="woocommerce-pagination"><a class="next page-numbers" href="/c/shop/page/2/">→</a></nav>' if path == "/c/shop/" else ""
        return f"<main><h1>Laptops</h1><p>Showing 1–2 of 3 results</p><ul>{items}</ul>{nav}{BLURB}</main>"
    p = next((x for x in C if path == f"/c/product/{x[0]}/"), None)
    if not p: return None
    s, t, n, w, sp = p
    ld = json.dumps({"@context": "https://schema.org", "@graph": [{"@type": "Product", "name": t, "sku": s, "offers": [{"@type": "Offer", "price": f"{n}.00", "priceCurrency": "ZAR"}]}]})
    return f'<script type="application/ld+json">{ld}</script><main><h1>{t}</h1>{c_price(n, w)}<button>Add to cart</button><dl>{"".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in sp.items())}</dl><section><h2>Related</h2><ul><li><a href="/c/product/x/"><h3>Cooling pad for laptops</h3>{c_price(1599, 1999)}</a></li></ul></section></main>'

# ---- Shop D: no spec table at all, everything in one sentence, next page is a script button
D = [("HP 15 Ryzen 5 Laptop Deal [7DR74EA/12GB]", "HP Notebook 15-db1009ni AMD Ryzen 5 3500U up to 3.7GHz Processor with AMD max boost clock Technology, 6MB Cache, 4x Cores / 12GB DDR4 RAM / 2TB Hard Drive Storage / 15.6\" FHD 1920x1080 Anti-glare IPS-Level Display / Integrated Radeon Vega 8 Graphics / Windows 11 Home / 720p HD camera / [+] GET FREE Premium Gaming Backpack", 11499, 1500),
     ("ASUS TUF Gaming A16 R7 5060", "AMD Ryzen 7 260 Processor / 16GB DDR5 RAM / 1TB NVMe SSD / 16.0\" WUXGA 165Hz IPS-Level Display / NVIDIA GeForce RTX 5060 8GB Graphics / Windows 11 Home / AMD Ryzen AI up to 16 NPU TOPS", 25999, 0),
     ("Dell Latitude 7450 Core Ultra 7", "Intel Core Ultra 7 165H / 32GB LPDDR5x Memory / 512GB SSD / 14\" FHD+ Non-Touch IPS / Intel Graphics / Windows 11 Pro", 38999, 0)]
def d_item(i, big=False):
    t, d, n, s = D[i]; pr = f"{n:,}".replace(",", " ")
    return t, d, f'<div class="cost"><small>R</small><strong style="font-size:{30 if big else 16}px">{pr}</strong><sup>00</sup></div>' + (f"<em>You save R{s}</em>" if s else "")
def shop_d(path, q):
    if path == "/d/specials":
        cards = [f'<div class="cell"><a href="/d/view/{i}">{d_item(i)[0]}</a>{d_item(i)[2]}</div>' for i in range(3)]
        return f'''<div class=wrap><h2>Notebooks on special</h2><div id=g>{"".join(cards[:2])}</div><div class=pager><button class="btn-prev">Prev</button><button class="btn-next" aria-label="Next page">&gt;</button></div></div>{BLURB}
        <script>const c={json.dumps(cards)};document.querySelector('.btn-next').onclick=e=>{{setTimeout(()=>{{g.innerHTML=c[2];e.target.disabled=true}},300)}}</script>'''
    if path.startswith("/d/view/"):
        t, d, pr = d_item(int(path[-1]), True)
        return f'<div class=wrap><h1>{t}</h1>{pr}<button>Buy now</button><div class="descr"><p>{d}</p></div>{BLURB}</div>'

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        u = urlsplit(self.path); q = parse_qs(u.query); kind = "text/html; charset=utf-8"; code = 200
        if u.path == "/robots.txt": body, kind = "User-agent: *\nAllow: /*?p=*\nDisallow: /private/\n", "text/plain"
        elif u.path.startswith("/a/"): body = shop_a(u.path, q)
        elif u.path == "/b/api": body, kind = json.dumps(B), "application/json"
        elif u.path.startswith("/b/"): body = B_APP
        elif u.path.startswith("/c/"): body = shop_c(u.path, q)
        elif u.path.startswith("/d/"): body = shop_d(u.path, q)
        elif u.path.startswith("/blocked/"): code, body = 403, "<title>Access denied</title><p>Verify you are human</p>"
        else: body = None
        if body is None: code, body = 404, "<h1>Not found</h1>"
        if kind.startswith("text/html"): body = f"<!doctype html><meta charset=utf-8><title>Shop</title><body>{body}</body>"
        b = body.encode(); self.send_response(code); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

def start(port=0):
    s = ThreadingHTTPServer(("127.0.0.1", port), H); threading.Thread(target=s.serve_forever, daemon=True).start(); return s
if __name__ == "__main__":
    s = ThreadingHTTPServer(("127.0.0.1", 8999), H); s.serve_forever()
