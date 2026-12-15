from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json, re, mimetypes
import engine
from studio import archive


class API(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, data, status=200, mime="application/json", name=None):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        for k, v in {
            "Content-Type": mime,
            "Content-Length": str(len(data)),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "X-Frame-Options": "SAMEORIGIN",
        }.items():
            self.send_header(k, v)
        if name:
            self.send_header(
                "Content-Disposition", 'attachment; filename="' + name + '"'
            )
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def route(self):
        host = self.headers.get("Host")
        if host not in (
            "localhost:" + str(self.server.server_port),
            "127.0.0.1:" + str(self.server.server_port),
        ):
            return self.reply({}, 403)
        if self.command != "GET" and self.headers.get("Origin") != "http://" + host:
            return self.reply({}, 403)
        if self.command == "POST" and self.path == "/api":
            if self.headers.get_content_type() != "application/json":
                return self.reply({}, 415)
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 9000:
                return self.reply({}, 400)
            body = json.loads(self.rfile.read(size))
            return self.reply(
                dict(key=engine.create(body["site"], body.get("goal", ""))), 202
            )
        if self.command == "GET":
            if self.path == "/":
                return self.reply(
                    Path("index.html").read_bytes(), 200, "text/html; charset=utf-8"
                )
            if self.path == "/api":
                return self.reply(engine.listing())
        m = re.fullmatch(r"/api/([0-9a-f]{24})(?:/([A-Za-z0-9._-]+))?", self.path)
        if m:
            key, file = m.groups()
            if self.command == "POST" and file in ("retry", "confirm", "make"):
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 <= size <= 48000:
                    return self.reply({}, 413)
                engine.action(
                    key, file, json.loads(self.rfile.read(size)) if size else {}
                )
                return self.reply({}, 202)
            if self.command == "DELETE" and not file:
                engine.discard(key)
                return self.reply({})
            if self.command == "GET":
                if not file:
                    return self.reply(engine.snapshot(key))
                with engine.lock:
                    files = engine.jobs[key]["assets"]
                if file == "kit.zip" and files:
                    return self.reply(
                        archive(files),
                        200,
                        "application/zip",
                        "campaign-" + key + ".zip",
                    )
                return self.reply(
                    files[file],
                    200,
                    mimetypes.guess_type(file)[0] or "application/octet-stream",
                )
        return self.reply({}, 404)

    def handle_request(self):
        try:
            self.route()
        except KeyError:
            self.reply({}, 404)
        except ValueError as exc:
            return self.reply(dict(error=str(exc)[:150]), 400)
        except (TypeError, AttributeError):
            self.reply(dict(error="请填写有效的公开网址和简报。"), 400)

    do_POST = do_DELETE = do_GET = handle_request


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 8766), API).serve_forever()
