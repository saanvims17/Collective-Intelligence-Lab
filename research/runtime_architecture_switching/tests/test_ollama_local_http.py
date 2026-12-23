"""Network-boundary tests for the local-only Ollama HTTP client."""

from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request

import pytest

from agent.ollama_client import open_local_url


class RedirectHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(302)
        self.send_header("Location", "http://127.0.0.1:1/redirect-target")
        self.end_headers()

    def log_message(self, format, *args):
        pass


def test_local_ollama_http_helper_refuses_redirects():
    server = HTTPServer(("127.0.0.1", 0), RedirectHandler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        request = Request(
            f"http://127.0.0.1:{server.server_port}/api/version",
            method="GET",
        )
        with pytest.raises(HTTPError) as error:
            open_local_url(request, timeout=2)
        assert error.value.code == 302
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
