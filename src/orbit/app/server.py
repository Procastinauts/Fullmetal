"""Local HTTP server for the desktop app.

Serves the Mark 3 UI files unchanged and implements the /api/* endpoints that app.js and
integration.js already call. Listens on 127.0.0.1 only, on a random port. Because any website open
in the user's browser could also try to reach a localhost port, every request must carry a
per-launch secret cookie, a known Host header, and (for POST) a known Origin.
"""
from __future__ import annotations

import hmac
import json
import logging
import mimetypes
import re
from datetime import date
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

log = logging.getLogger("orbit.server")
BRIDGE = Path(__file__).with_name("bridge.js")
BRIDGE_TAG = '<script src="/desktop/bridge.js" defer></script>'
MAX_BODY = 2_000_000
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".json": "application/json"}
STATUSES = {"todo", "progress", "done"}


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


def clean_task(rec) -> dict:
    """Validate what the UI sends; keep every field it sent (lifeContext, urgency, ...)."""
    try:
        if not (isinstance(rec, dict) and isinstance(rec["id"], str) and 0 < len(rec["id"]) <= 64):
            raise ValueError
        if not (isinstance(rec["description"], str) and 0 < len(rec["description"]) <= 500):
            raise ValueError
        if not (isinstance(rec["owner"], str) and rec["owner"] and rec["status"] in STATUSES):
            raise ValueError
        date.fromisoformat(rec["due"])
        if not (isinstance(rec["duration"], (int, float)) and 1 <= rec["duration"] <= 1440):
            raise ValueError
    except (KeyError, ValueError, TypeError):
        raise ApiError(400, "That task has missing or invalid fields.") from None
    return rec


def clean_sessions(items) -> list[dict]:
    ok = isinstance(items, list)
    for s in items if ok else []:
        ok = ok and isinstance(s, dict) and isinstance(s.get("id"), str) and isinstance(s.get("taskId"), str) \
            and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(s.get("date"))) \
            and re.fullmatch(r"\d{2}:\d{2}", str(s.get("start"))) \
            and isinstance(s.get("duration"), (int, float)) and s["duration"] > 0
    if not ok:
        raise ApiError(400, "Invalid sessions.")
    return items


class Handler(BaseHTTPRequestHandler):
    server_version = "Orbit"

    def log_message(self, *args):          # keep the console quiet
        pass

    # ---- security ------------------------------------------------------------
    def _cookie_ok(self) -> bool:
        jar = SimpleCookie()
        try:
            jar.load(self.headers.get("Cookie", ""))
        except Exception:
            return False
        m = jar.get("orbit")
        return bool(m) and hmac.compare_digest(m.value, self.server.token)

    def _guard(self, first_visit: bool = False) -> bool:
        if self.headers.get("Host", "") not in self.server.hosts:                 # blocks DNS rebinding
            return False
        origin = self.headers.get("Origin")
        if origin and origin not in self.server.origins:                          # blocks cross-site POSTs
            return False
        return first_visit or self._cookie_ok()

    # ---- responses -----------------------------------------------------------
    def _send(self, status: int, body: bytes, ctype: str, headers: dict | None = None):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, obj, headers: dict | None = None):
        self._send(status, json.dumps(obj, default=str).encode(), "application/json", headers)

    # ---- routes ----------------------------------------------------------------
    def do_GET(self):
        url = urlsplit(self.path)
        path = unquote(url.path)
        tok = parse_qs(url.query).get("t", [""])[0]
        first = path in ("/", "/index.html") and hmac.compare_digest(tok, self.server.token)
        if not self._guard(first_visit=first):
            return self._json(403, {"error": "Forbidden"})
        cookie = {"Set-Cookie": f"orbit={self.server.token}; Path=/; HttpOnly; SameSite=Strict"} if first else None
        if path.startswith("/api/"):
            return self._dispatch("GET", path, None)
        if path == "/desktop/bridge.js":
            return self._send(200, BRIDGE.read_bytes(), TYPES[".js"])
        root = self.server.ui_dir
        target = (root / (path.lstrip("/") or "index.html")).resolve()
        if not (target.is_relative_to(root) and target.is_file()):
            return self._json(404, {"error": "Not found"})
        data = target.read_bytes()
        if target == root / "index.html":                       # add the desktop bridge; the file on disk is untouched
            data = data.decode("utf-8").replace("</body>", BRIDGE_TAG + "</body>", 1).encode("utf-8")
        ctype = TYPES.get(target.suffix) or mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        self._send(200, data, ctype, cookie)

    def do_POST(self):
        if not self._guard():
            return self._json(403, {"error": "Forbidden"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 <= size <= MAX_BODY:
                raise ApiError(413, "Request too large.")
            body = json.loads(self.rfile.read(size) or b"null")
        except ApiError as e:
            return self._json(e.status, {"error": e.message})
        except (ValueError, TypeError):
            return self._json(400, {"error": "Invalid JSON."})
        self._dispatch("POST", urlsplit(self.path).path, body)

    def _dispatch(self, method: str, path: str, body):
        s = self.server
        try:
            if (method, path) == ("GET", "/api/tasks"):
                result = s.store.tasks()
            elif (method, path) == ("GET", "/api/sessions"):
                result = s.store.sessions()
            elif (method, path) == ("POST", "/api/tasks"):
                result = clean_task(body)
                s.store.upsert_task(result)
            elif (method, path) == ("POST", "/api/delete"):
                if not (isinstance(body, dict) and isinstance(body.get("id"), str)):
                    raise ApiError(400, "Missing task id.")
                s.store.delete_task(body["id"])
                result = {"ok": True}
            elif (method, path) == ("POST", "/api/sessions"):
                s.store.set_sessions(clean_sessions(body))
                result = {"ok": True}
            elif (method, path) == ("POST", "/api/plan"):
                result = s.plan_fn(body)
            else:
                raise ApiError(404, "Unknown endpoint.")
            self._json(200, result)
        except ApiError as e:
            self._json(e.status, {"error": e.message})
        except FileNotFoundError as e:                       # Mark 1 model not trained yet
            self._json(409, {"error": str(e)})
        except Exception as e:
            log.exception("API error on %s %s", method, path)
            self._json(500, {"error": f"Something went wrong: {e}"})


class OrbitServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port: int, *, token: str, ui_dir, store, plan_fn):
        super().__init__(("127.0.0.1", port), Handler)
        self.token, self.store, self.plan_fn = token, store, plan_fn
        self.ui_dir = Path(ui_dir).resolve()
        p = self.server_address[1]
        self.hosts = {f"127.0.0.1:{p}", f"localhost:{p}"}
        self.origins = {f"http://{h}" for h in self.hosts}
