#!/usr/bin/env python3
"""MuscleDeck server — serves the 3D muscle atlas and a little HEIM-derived usage API.

    python server.py                 # http://127.0.0.1:8012/   (loopback only, by policy)
    python server.py --port 8012 --heim I:\\GitHub\\HEIM\\data

Static files come from this folder. Big assets are served with an ETag so reloads are
304s, and a pre-compressed sibling (file.gz) is used when the browser accepts gzip.
Everything the page requests is relative, so the app also works mounted under a path
through Tailscale Serve (which strips the mount path before proxying).

/api/usage reads HEIM's training plan (workouts.json) and logged sessions
(sessions.json) and answers how often each exercise appears, so the "most common"
ordering can reflect your own training on top of the general commonness rating.
"""
import argparse
import hashlib
import json
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
HEIM_DEFAULT = os.path.normpath(os.path.join(HERE, "..", "HEIM", "data"))
MIME = {
    "html": "text/html; charset=utf-8", "js": "text/javascript; charset=utf-8", "mjs": "text/javascript; charset=utf-8",
    "css": "text/css; charset=utf-8", "json": "application/json; charset=utf-8", "md": "text/markdown; charset=utf-8",
    "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp", "svg": "image/svg+xml",
    "ico": "image/x-icon", "glb": "model/gltf-binary", "gltf": "model/gltf+json", "bin": "application/octet-stream",
    "wasm": "application/wasm", "woff2": "font/woff2", "woff": "font/woff", "txt": "text/plain; charset=utf-8",
}


def _etag(path):
    st = os.stat(path)
    return '"%s"' % hashlib.md5(("%d-%d" % (st.st_mtime_ns, st.st_size)).encode()).hexdigest()[:20]


def usage(heim_dir):
    """Exercise ids -> how often they appear in HEIM's plan and logged sessions."""
    out, plan, logged, sessions = {}, {}, {}, {}

    def load(name):
        try:
            with open(os.path.join(heim_dir, name), encoding="utf-8") as f:
                v = json.load(f)
            return v if isinstance(v, list) else []
        except Exception:
            return []

    for day in load("workouts.json"):
        for p in (day.get("plan") or []):
            ex = str(p.get("ex") or "")
            if ex:
                plan[ex] = plan.get(ex, 0) + int(p.get("sets") or 0)
    for s in load("sessions.json"):
        seen = set()
        for e in (s.get("entries") or []):
            ex = str(e.get("ex") or "")
            if not ex:
                continue
            logged[ex] = logged.get(ex, 0) + len(e.get("sets") or [])
            seen.add(ex)
        for ex in seen:
            sessions[ex] = sessions.get(ex, 0) + 1
    for ex in set(plan) | set(logged):
        out[ex] = {"plannedSets": plan.get(ex, 0), "loggedSets": logged.get(ex, 0), "sessions": sessions.get(ex, 0)}
    return {"source": heim_dir, "available": os.path.isdir(heim_dir), "exercises": out}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _send(self, body, ctype="text/plain; charset=utf-8", status=200, extra=None):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _static(self, path):
        if path in ("", "/"):
            path = "/index.html"
        safe = os.path.normpath(path.split("?", 1)[0]).lstrip("\\/")
        full = os.path.join(HERE, safe)
        if not os.path.isfile(full) or os.path.basename(full).startswith("."):
            return self._send("Not found", status=404)
        ext = full.rsplit(".", 1)[-1].lower()
        ctype = MIME.get(ext, "application/octet-stream")
        tag = _etag(full)
        if self.headers.get("If-None-Match") == tag:
            self.send_response(304)
            self.send_header("ETag", tag)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        encoding = None
        src = full
        if "gzip" in self.headers.get("Accept-Encoding", "") and os.path.isfile(full + ".gz"):
            src, encoding = full + ".gz", "gzip"
        size = os.path.getsize(src)
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(size))
        self.send_header("ETag", tag)
        self.send_header("Cache-Control", "no-cache")      # always revalidate; big files then 304
        if encoding:
            self.send_header("Content-Encoding", encoding)
            self.send_header("Vary", "Accept-Encoding")
        self.end_headers()
        if self.command == "HEAD":
            return
        with open(src, "rb") as f:
            while True:
                chunk = f.read(1 << 20)
                if not chunk:
                    break
                self.wfile.write(chunk)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/usage":
            return self._send(json.dumps(usage(self.server.heim_dir)), "application/json; charset=utf-8")
        if path == "/api/health":
            return self._send(json.dumps({"ok": True, "t": time.time()}), "application/json; charset=utf-8")
        return self._static(path)

    def do_HEAD(self):
        return self.do_GET()


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    # A browser on HTTP/2 behind Tailscale Serve opens dozens of backend connections at once
    # (modules, textures, 300 thumbnails); the stdlib default backlog of 5 turns that burst into
    # refused connections, which Serve reports as 502s.
    request_queue_size = 256


def main():
    ap = argparse.ArgumentParser(description="MuscleDeck — 3D muscle atlas (loopback only).")
    ap.add_argument("--port", type=int, default=8012)
    ap.add_argument("--heim", default=HEIM_DEFAULT, help="HEIM data folder (workouts.json, sessions.json)")
    args = ap.parse_args()
    srv = Server(("127.0.0.1", args.port), Handler)
    srv.heim_dir = args.heim
    print(f"MuscleDeck -> http://127.0.0.1:{args.port}/   (HEIM data: {args.heim})", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    sys.exit(main())
