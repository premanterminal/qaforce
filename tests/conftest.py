import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

PAGE = """<!doctype html><html><head><title>Demo Shop</title></head><body>
<h1>Demo Shop</h1>
<input id="name" placeholder="name"><button id="go" onclick="document.getElementById('out').textContent='Hello ' + document.getElementById('name').value">Greet</button>
<p id="out"></p></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, code, body, ctype="application/json"):
        raw = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/":
            self._send(200, PAGE, "text/html")
        elif self.path.startswith("/api/todos/1"):
            self._send(200, json.dumps({"id": 1, "title": "write tests", "completed": False}))
        elif self.path == "/api/whoami":
            self._send(200, json.dumps({"env": self.server.env_name}))
        elif self.path == "/api/me":
            if self.headers.get("Authorization") == "Bearer s3cret-token":
                self._send(200, json.dumps({"id": 7, "name": "ana"}))
            else:
                self._send(401, json.dumps({"error": "unauthorized"}))
        elif self.path.startswith("/api/users?"):
            self._send(200, json.dumps([{"id": 1, "name": "ana"}]))
        else:
            self._send(404, json.dumps({"error": "not found"}))

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length) or b"{}")
        if self.path == "/api/login":
            self._send(200, json.dumps({"data": {"token": "s3cret-token", "user": {"id": 7}}}),)
        elif self.path == "/api/posts":
            self._send(201, json.dumps({"id": 101, **body}))
        else:
            self._send(404, "{}")


def _start(handler, env_name="default"):
    httpd = HTTPServer(("127.0.0.1", 0), handler)
    httpd.env_name = env_name
    httpd.captured = []
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


class CaptureHandler(BaseHTTPRequestHandler):
    """Records every POST so notification tests can inspect what was sent."""

    def log_message(self, *args):
        pass

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length).decode()
        self.server.captured.append({"path": self.path, "headers": dict(self.headers), "body": body})
        if self.path.startswith("/reject"):
            raw, code = json.dumps({"description": "chat not found"}).encode(), 400
        else:
            raw, code = b'{"ok": true}', 200
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


@pytest.fixture(scope="session")
def server():
    httpd = _start(Handler, "default")
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


@pytest.fixture(scope="session")
def staging_server():
    httpd = _start(Handler, "staging")
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


@pytest.fixture
def capture():
    httpd = _start(CaptureHandler)
    httpd.base = f"http://127.0.0.1:{httpd.server_address[1]}"
    yield httpd
    httpd.shutdown()
