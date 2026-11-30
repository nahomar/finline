"""Local relay for the demo recording only (never part of FINline).
   http://127.0.0.1:8040/...  -> forwards to the private demo server on :8031,
   except: /app gets the recording helper <script src="/tour.js"> added; /tour.js is served from here;
   /tour/* is a tiny command queue the recorder uses to drive the page in the iPhone Simulator."""
import http.client, json, threading, time, sys
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
HERE = Path(__file__).parent
UP = ("127.0.0.1", 8031)
QUEUE, RESULTS, LOCK = [], {}, threading.Lock()
EXTRA_CSS = ""          # set by the recorder: CSS injected into /app for the recording

class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def _send(self, code, body, ctype="application/json", extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items(): self.send_header(k, v)
        self.end_headers(); self.wfile.write(body)
    def _tour(self, method):
        global EXTRA_CSS
        n = int(self.headers.get("Content-Length") or 0); data = json.loads(self.rfile.read(n) or b"{}") if n else {}
        if self.path.startswith("/tour/next"):
            with LOCK: cmd = QUEUE.pop(0) if QUEUE else None
            return self._send(200, json.dumps(cmd).encode())
        if self.path.startswith("/tour/push"):
            with LOCK: QUEUE.append(data)
            return self._send(200, b"{}")
        if self.path.startswith("/tour/done"):
            with LOCK: RESULTS[data.get("id")] = data
            return self._send(200, b"{}")
        if self.path.startswith("/tour/result/"):
            with LOCK: r = RESULTS.get(self.path.rsplit("/", 1)[1])
            return self._send(200, json.dumps(r).encode())
        if self.path.startswith("/tour/css"):
            EXTRA_CSS = data.get("css", ""); return self._send(200, b"{}")
        return self._send(404, b"{}")
    def _proxy(self, method):
        if self.path.startswith("/tour/"): return self._tour(method)
        if self.path == "/tour.js": return self._send(200, (HERE / "tour.js").read_bytes(), "text/javascript")
        if self.path == "/basic.html": return self._send(200, (HERE / "basic.html").read_bytes(), "text/html; charset=utf-8")
        n = int(self.headers.get("Content-Length") or 0); body = self.rfile.read(n) if n else None
        hdrs = {k: v for k, v in self.headers.items() if k.lower() not in ("host", "accept-encoding", "connection", "content-length")}
        c = http.client.HTTPConnection(*UP, timeout=60); c.request(method, self.path, body=body, headers=hdrs); r = c.getresponse(); data = r.read()
        ctype = r.getheader("Content-Type", "")
        if self.path.split("?")[0].split("#")[0] == "/app" and "text/html" in ctype:
            data = data.replace(b"</body>", (f"<style id='tourcss'>{EXTRA_CSS}</style><script src=\"/tour.js\"></script></body>").encode(), 1)
        self.send_response(r.status)
        for k, v in r.getheaders():
            if k.lower() not in ("content-length", "transfer-encoding", "connection", "content-encoding", "date", "server"): self.send_header(k, v)
        self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data); c.close()
    def do_GET(self): self._proxy("GET")
    def do_POST(self): self._proxy("POST")
    def do_DELETE(self): self._proxy("DELETE")
    def do_PUT(self): self._proxy("PUT")

ThreadingHTTPServer(("127.0.0.1", 8040), H).serve_forever()
