"""Hands one text file to a phone or computer on the same network, at an address nobody can guess, for a short time."""
from __future__ import annotations

import html
import secrets
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional

PORT, MINUTES = 8790, 15
_PAGE = """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>%(name)s</title>
<style>body{font:15px/1.5 system-ui;margin:0;padding:20px;background:#0a120e;color:#eef7f1}a{display:inline-block;padding:12px 20px;border-radius:9px;background:#5be08f;color:#04200f;font-weight:700;text-decoration:none}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px;color:#a3b8ac}</style>
<h1>%(name)s</h1><p><a href="%(link)s" download="%(name)s">Save the file</a></p><pre>%(text)s</pre>"""


def address() -> str:
    """This Deck's address on its network, "" when it has none. Connecting a datagram socket sends nothing."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
        except OSError:
            return ""


class Share:
    def __init__(self) -> None:
        self._server: Optional[ThreadingHTTPServer] = None
        self._timer: Optional[threading.Timer] = None

    def open(self, name: str, text: str, host: Optional[str] = None) -> str:
        """The address to visit, "" without a network. An earlier one stops working."""
        self.close()
        host = address() if host is None else host
        if not host:
            return ""
        path = "/" + secrets.token_hex(4)
        page = (_PAGE % {"name": html.escape(name), "link": path + "/file", "text": html.escape(text)}).encode("utf-8", "replace")
        plain = text.encode("utf-8", "replace")

        class Handler(BaseHTTPRequestHandler):
            timeout = 20

            def do_GET(self) -> None:
                found = {path: page, path + "/file": plain}.get(self.path)
                self.send_response(200 if found else 404)
                if found:
                    self.send_header("Content-Type", "text/%s; charset=utf-8" % ("html" if found is page else "plain"))
                    if found is plain:
                        self.send_header("Content-Disposition", 'attachment; filename="%s"' % name)
                self.send_header("Content-Length", str(len(found or b"")))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(found or b"")

            def log_message(self, *args: object) -> None:
                pass

        for port in (PORT, 0):
            try:
                self._server = ThreadingHTTPServer((host, port), Handler)
                break
            except OSError:
                continue
        if self._server is None:
            return ""
        self._server.daemon_threads = True
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        self._timer = threading.Timer(MINUTES * 60, self.close)
        self._timer.daemon = True
        self._timer.start()
        return "http://%s:%d%s" % (host, self._server.server_address[1], path)

    def close(self) -> None:
        server, timer, self._server, self._timer = self._server, self._timer, None, None
        if timer:
            timer.cancel()
        if server:
            server.shutdown()
            server.server_close()
