"""Native desktop window launcher for HelxAI Studio."""

from __future__ import annotations

import argparse
import logging
import sys
import threading
import time
import traceback
import urllib.error
import urllib.request
import webbrowser
from datetime import datetime, timezone
from typing import Optional

from helxai.core.config import get_writable_data_dir, is_frozen
from helxai.providers.local_runtime import shutdown_local_runtime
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


def _log_frozen_error(message: str, exc: Optional[BaseException] = None) -> None:
    """Append startup diagnostics to desktop.log when running as a frozen executable."""
    if not is_frozen():
        return
    try:
        data_dir = get_writable_data_dir()
        data_dir.mkdir(parents=True, exist_ok=True)
        log_path = data_dir / "desktop.log"
        timestamp = datetime.now(timezone.utc).isoformat()
        with log_path.open("a", encoding="utf-8") as handle:
            handle.write(f"[{timestamp}] {message}\n")
            if exc is not None:
                tb_text = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
                handle.write(f"{tb_text}\n")
    except OSError:
        pass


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
    """Stop the background HTTP server, unload local runtime, and release its socket."""
    try:
        shutdown_local_runtime()
    finally:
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
    request_timeout: float = 2.5,
) -> bool:
    """Poll GET /api/health until HTTP 200 or timeout expires."""
    health_url = f"{base_url.rstrip('/')}/api/health"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with opener.open(health_url, timeout=request_timeout) as response:
                if getattr(response, "status", None) == 200:
                    return True
        except (urllib.error.URLError, OSError, TimeoutError):
            pass
        time.sleep(interval)
    return False


_ACTIVE_WINDOW = None


def pick_gguf_file() -> Optional[str]:
    """Open a native file dialog for selecting a local .gguf model file."""
    window = _ACTIVE_WINDOW
    webview = _import_webview()
    if window is not None and webview is not None and hasattr(window, "create_file_dialog"):
        try:
            dialog_type = getattr(webview, "OPEN_DIALOG", 10)
            selected = window.create_file_dialog(
                dialog_type,
                allow_multiple=False,
                file_types=("GGUF Models (*.gguf)",),
            )
            if isinstance(selected, (list, tuple)) and selected:
                return str(selected[0])
            if isinstance(selected, str) and selected.strip():
                return selected.strip()
            return None
        except Exception as error:
            logging.warning("pywebview file dialog failed, falling back to tkinter: %s", error)

    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        try:
            root.attributes("-topmost", True)
        except tk.TclError as error:
            logging.debug("Could not set topmost attribute on file dialog: %s", error)
        picked = filedialog.askopenfilename(
            title="Select Local GGUF Model",
            filetypes=[("GGUF Models", "*.gguf"), ("All Files", "*.*")],
        )
        root.destroy()
        return str(picked).strip() if picked else None
    except Exception as error:
        logging.warning("tkinter file dialog failed: %s", error)
        return None


def launch_desktop(
    host: str = DEFAULT_HOST,
    port: int = 0,
    browser_fallback: bool = False,
    ready_timeout: float = 15.0,
) -> int:
    """Start the local server and open HelxAI Studio in a native pywebview window."""
    global _ACTIVE_WINDOW
    webview = _import_webview()
    if webview is None and not browser_fallback:
        message = (
            "pywebview is not installed. Install desktop dependencies with:\n"
            "  uv sync --group desktop\n"
            "Or pass --browser to launch in your default web browser."
        )
        print(message)
        _log_frozen_error(message)
        return 1

    server, thread, assigned_port = start_background_server(host=host, port=port)
    url = f"{_HTTP_SCHEME}://{host}:{assigned_port}"

    if not wait_for_server_ready(url, timeout=ready_timeout):
        stop_background_server(server, thread)
        message = f"HelxAI server did not become ready at {url}/api/health within {ready_timeout:.1f}s."
        print(message)
        _log_frozen_error(message)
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
        # Keep the background HTTP server alive across F5 / Ctrl+R reloads;
        # stop_background_server runs only after the native window actually closes.
        window = webview.create_window(
            WINDOW_TITLE,
            url,
            width=WINDOW_WIDTH,
            height=WINDOW_HEIGHT,
            min_size=WINDOW_MIN_SIZE,
        )
        _ACTIVE_WINDOW = window
        if window is not None and hasattr(window, "events") and hasattr(window.events, "loaded"):
            window.events.loaded += lambda: logging.debug("HelxAI Studio view loaded: %s", url)
        webview.start()
    except Exception as exc:
        _log_frozen_error("Unhandled desktop window error", exc)
        raise
    finally:
        _ACTIVE_WINDOW = None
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
    try:
        args = build_parser().parse_args(argv)
        logging.basicConfig(level=logging.INFO)
        bind_host = resolve_bind_host(args.host)
        return launch_desktop(
            host=bind_host,
            port=args.port,
            browser_fallback=args.browser,
        )
    except Exception as exc:
        _log_frozen_error("Unhandled desktop startup error", exc)
        logging.exception("HelxAI desktop failed to start")
        return 1


if __name__ == "__main__":
    sys.exit(main())
