"""Tiny HTTP server for the site guide (stdlib only). POST /ask {q, lang} -> {answer, go, source}.
Safety: CORS allow-list, body <= 1 KB, per-IP rate limit, global request cap, no logging of questions, no secrets in replies."""
import json, re, time, threading
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ALLOWED_ORIGINS = {"https://tselmegsanchir-spec.github.io"}
MAX_BODY = 1024

LOCAL_ORIGIN = re.compile(r"http://(localhost|127\.0\.0\.1)(:\d+)?")

class Limits:
    """Per-IP and global sliding windows (the global one is per hour, so it never stays blocked forever)."""
    def __init__(self, per_ip=12, window=60, total=300, total_window=3600):
        self.per_ip, self.window, self.total, self.total_window = per_ip, window, total, total_window
        self.hits, self.all, self.lock = {}, deque(), threading.Lock()
    @property
    def n(self): return len(self.all)
    def allow(self, ip, now=None):
        now = time.time() if now is None else now
        with self.lock:
            while self.all and now - self.all[0] >= self.total_window:
                self.all.popleft()
            if len(self.all) >= self.total:
                return False
            h = [t for t in self.hits.get(ip, []) if now - t < self.window]
            if len(h) >= self.per_ip:
                self.hits[ip] = h
                return False
            h.append(now); self.hits[ip] = h; self.all.append(now)
            if len(self.hits) > 5000:                       # forget idle clients
                self.hits = {k: v for k, v in self.hits.items() if v and now - v[-1] < self.window}
            return True

def make_server(guide, host="127.0.0.1", port=8000, origins=None, limits=None):
    origins = set(origins if origins is not None else ALLOWED_ORIGINS)
    limits = limits or Limits()

    busy = threading.BoundedSemaphore(8)                   # at most 8 questions are answered at the same time

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        timeout = 10                                        # a client that stalls does not pin a thread forever
        def log_message(self, *a): pass
        def _cors(self):
            o = self.headers.get("Origin")
            if o in origins or (o and LOCAL_ORIGIN.fullmatch(o)):
                self.send_header("Access-Control-Allow-Origin", o)
                self.send_header("Vary", "Origin")
                self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type")
                self.send_header("Access-Control-Max-Age", "600")
        def _send(self, code, obj):
            b = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            if code >= 400:                                 # unread request bodies must not be parsed as the next request
                self.send_header("Connection", "close")
                self.close_connection = True
            self._cors()
            self.end_headers()
            self.wfile.write(b)
        def do_OPTIONS(self):
            self.send_response(204); self._cors(); self.send_header("Content-Length", "0"); self.end_headers()
        def do_GET(self):
            if self.path == "/health":
                return self._send(200, {"ok": True, "entries": len(guide.entries), "stats": guide.stats})
            self._send(404, {"error": "not found"})
        def do_POST(self):
            if self.path != "/ask":
                return self._send(404, {"error": "not found"})
            try:
                n = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return self._send(400, {"error": "bad length"})
            if n <= 0 or n > MAX_BODY:
                self.close_connection = True
                return self._send(413 if n > MAX_BODY else 400, {"error": "bad size"})
            body = self.rfile.read(n)
            ip = self.client_address[0]
            fwd = self.headers.get("CF-Connecting-IP")
            if fwd and ip in ("127.0.0.1", "::1"):          # only trust the tunnel's header when it comes from the tunnel itself
                ip = fwd[:64]
            if not limits.allow(ip):
                return self._send(429, {"error": "too many requests"})
            try:
                d = json.loads(body.decode("utf-8"))
                q = d.get("q")
                if not isinstance(q, str):
                    raise ValueError
                lang = d.get("lang") if d.get("lang") in ("en", "zh") else None
            except Exception:
                return self._send(400, {"error": "bad json"})
            if not busy.acquire(blocking=False):
                return self._send(503, {"error": "busy"})
            try:
                r = guide.answer(q, lang)
            except Exception:
                return self._send(500, {"error": "guide failed"})
            finally:
                busy.release()
            self._send(200, {"answer": r["answer"], "go": r["go"], "source": r["source"]})
    srv = ThreadingHTTPServer((host, port), H)
    srv.daemon_threads = True
    return srv
