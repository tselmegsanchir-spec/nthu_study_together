"""Tiny HTTP server for the site guide (stdlib only). POST /ask {q, lang} -> {answer, go, source}.
Safety: CORS allow-list, body <= 1 KB, per-IP rate limit, global request cap, no logging of questions, no secrets in replies."""
import json, time, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ALLOWED_ORIGINS = {"https://tselmegsanchir-spec.github.io"}
MAX_BODY = 1024

class Limits:
    def __init__(self, per_ip=12, window=60, total=300):
        self.per_ip, self.window, self.total, self.n = per_ip, window, total, 0
        self.hits, self.lock = {}, threading.Lock()
    def allow(self, ip, now=None):
        now = time.time() if now is None else now
        with self.lock:
            if self.n >= self.total:
                return False
            h = [t for t in self.hits.get(ip, []) if now - t < self.window]
            if len(h) >= self.per_ip:
                self.hits[ip] = h
                return False
            h.append(now); self.hits[ip] = h; self.n += 1
            return True

def make_server(guide, host="127.0.0.1", port=8000, origins=None, limits=None):
    origins = set(origins if origins is not None else ALLOWED_ORIGINS)
    limits = limits or Limits()

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        def log_message(self, *a): pass
        def _cors(self):
            o = self.headers.get("Origin")
            if o in origins or (o and o.startswith("http://localhost")) :
                self.send_header("Access-Control-Allow-Origin", o)
                self.send_header("Vary", "Origin")
                self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type")
        def _send(self, code, obj):
            b = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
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
            if fwd: ip = fwd[:64]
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
            try:
                r = guide.answer(q, lang)
            except Exception:
                return self._send(500, {"error": "guide failed"})
            self._send(200, {"answer": r["answer"], "go": r["go"], "source": r["source"]})
    srv = ThreadingHTTPServer((host, port), H)
    srv.daemon_threads = True
    return srv
