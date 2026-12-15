"""A very small status server for processes that are not web services."""

import threading
import time
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Heartbeat:
    def __init__(self, longest_silence: float) -> None:
        self.longest = longest_silence
        self._last = time.monotonic()

    def beat(self) -> None:
        self._last = time.monotonic()

    @property
    def alive(self) -> bool:
        return time.monotonic() - self._last < self.longest


def serve(port: int, heart: Heartbeat, gauges: Callable[[], dict[str, dict[str, float]]]) -> None:
    """/livez, and /metrics for Prometheus: kavach_<name>{service="..."}."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path == "/livez":
                status, body = (200, "alive") if heart.alive else (503, "silent")
            elif self.path == "/metrics":
                status = 200
                body = "".join(
                    f'kavach_{name}{{service="{service}"}} {value}\n'
                    for service, values in gauges().items()
                    for name, value in values.items()
                )
            else:
                status, body = 404, "not found"
            self.send_response(status)
            self.send_header("Content-Type", "text/plain; version=0.0.4")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *args) -> None:
            pass

    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)  # noqa: S104 - runs in a container
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
