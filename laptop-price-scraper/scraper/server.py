"""Runs the same website on your own computer, scraping from your own connection."""
import asyncio, json, threading, webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from . import run

STATE = {"running": False, "log": []}
FILES = {"retailers.json", "library.json"}
LOCK = threading.Lock()


class Handler(SimpleHTTPRequestHandler):
    show_browser = False

    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def reply(self, code, value):
        b = json.dumps(value).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def trusted(self):  # only pages served by this program may change anything
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        origin = self.headers.get("Origin")
        return host in ("localhost", "127.0.0.1") and (not origin or origin == "http://" + self.headers["Host"]) \
            and "application/json" in (self.headers.get("Content-Type") or "")

    def do_GET(self):
        if self.path.split("?")[0] == "/api/status":
            return self.reply(200, {"local": True, "running": STATE["running"], "log": STATE["log"][-200:]})
        super().do_GET()

    def do_POST(self):
        if not self.trusted():
            return self.reply(403, {"error": "Refused"})
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or "{}")
        if self.path == "/api/save" and body.get("name") in FILES:
            with LOCK:
                run.save(body["name"], body["data"])
                if not STATE["running"]:
                    run.reapply()
            return self.reply(200, {"ok": True})
        if self.path == "/api/run":
            with LOCK:
                if STATE["running"]:
                    return self.reply(409, {"error": "A scrape is already running."})
                STATE.update(running=True, log=[])

            def work():
                try:
                    asyncio.run(run.scrape(body.get("links") or None, bool(body.get("quick")),
                                           lambda m: (print(m, flush=True), STATE["log"].append(m)), self.show_browser))
                except Exception as e:
                    STATE["log"].append(f"Stopped: {e}")
                finally:
                    STATE["running"] = False
            threading.Thread(target=work, daemon=True).start()
            return self.reply(200, {"ok": True})
        self.reply(404, {"error": "Unknown"})


def serve(port, show_browser=False):
    Handler.show_browser = show_browser
    s = ThreadingHTTPServer(("127.0.0.1", port), partial(Handler, directory=str(run.ROOT / "docs")))
    url = f"http://localhost:{port}"
    print(f"Open {url} in your browser. Press Ctrl+C here to stop.")
    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        s.serve_forever()
    except KeyboardInterrupt:
        pass
