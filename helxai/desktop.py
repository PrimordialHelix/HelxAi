"""Native desktop window launcher for HelxAI Studio."""

from __future__ import annotations

import argparse
import logging
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from typing import Optional

from helxai.server.app import DEFAULT_HOST, HelxHTTPServer, resolve_bind_host

WINDOW_TITLE = "HelxAI Studio"
WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 820
WINDOW_MIN_SIZE = (960, 640)
_HTTP_SCHEME = "http"


def _import_webview():
    try:
        import webview  # type: ignore[import-not-found]
    except ImportError:
        return None
    return webview


def start_background_server(
    host: str = DEFAULT_HOST,
    port: int = 0,
) -> tuple[HelxHTTPServer, threading.Thread, int]:
    """Bind HelxHTTPServer on host:port (0 for an ephemeral free port) in a daemon thread."""
    server = HelxHTTPServer((host, port))
    assigned_port = int(server.server_address[1])
    thread = threading.Thread(
        target=server.serve_forever,
        name="helxai-desktop-server",
        daemon=True,
    )
    thread.start()
    return server, thread, assigned_port


def stop_background_server(
    server: HelxHTTPServer,
    thread: Optional[threading.Thread] = None,
    timeout: float = 5.0,
) -> None:
    """Stop the background HTTP server and release its socket."""
    try:
        server.shutdown()
    finally:
        server.server_close()
    if thread is not None and thread.is_alive():
        thread.join(timeout=timeout)


def wait_for_server_ready(
    base_url: str,
    timeout: float = 15.0,
    interval: float = 0.05,
) -> bool:
    """Poll GET /api/status until HTTP 200 or timeout expires."""
    status_url = f"{base_url.rstrip('/')}/api/status"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with opener.open(status_url, timeout=1.0) as response:
                if getattr(response, "status", None) == 200:
                    return True
        except (urllib.error.URLError, OSError, TimeoutError):
            pass
        time.sleep(interval)
    return False


def launch_desktop(
    host: str = DEFAULT_HOST,
    port: int = 0,
    browser_fallback: bool = False,
    ready_timeout: float = 15.0,
) -> int:
    """Start the local server and open HelxAI Studio in a native pywebview window."""
    webview = _import_webview()
    if webview is None and not browser_fallback:
        print(
            "pywebview is not installed. Install desktop dependencies with:\n"
            "  python -m pip install -r requirements-desktop.txt\n"
            "Or pass --browser to launch in your default web browser."
        )
        return 1

    server, thread, assigned_port = start_background_server(host=host, port=port)
    url = f"{_HTTP_SCHEME}://{host}:{assigned_port}"

    if not wait_for_server_ready(url, timeout=ready_timeout):
        stop_background_server(server, thread)
        print(f"HelxAI server did not become ready at {url}/api/status within {ready_timeout:.1f}s.")
        return 1

    if webview is None:
        print(f"pywebview is not installed; opening HelxAI Studio in browser at {url}")
        webbrowser.open(url)
        try:
            while thread.is_alive():
                time.sleep(0.5)
        except KeyboardInterrupt:
            print("\nStopping HelxAI server...")
        finally:
            stop_background_server(server, thread)
        return 0

    try:
        webview.create_window(
            WINDOW_TITLE,
            url,
            width=WINDOW_WIDTH,
            height=WINDOW_HEIGHT,
            min_size=WINDOW_MIN_SIZE,
        )
        webview.start()
    finally:
        stop_background_server(server, thread)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="helxai-desktop",
        description="Launch HelxAI Studio in a native desktop window.",
    )
    parser.add_argument(
        "--host",
        default=None,
        help="Host address to bind on (default: HELX_HOST env var or 127.0.0.1).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=0,
        help="Port to bind the local HTTP server on (default: 0 for an ephemeral free port).",
    )
    parser.add_argument(
        "--browser",
        action="store_true",
        help="Fall back to opening the default web browser if pywebview is not installed.",
    )
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO)
    bind_host = resolve_bind_host(args.host)
    return launch_desktop(
        host=bind_host,
        port=args.port,
        browser_fallback=args.browser,
    )


if __name__ == "__main__":
    sys.exit(main())
