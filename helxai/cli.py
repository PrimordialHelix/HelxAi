"""Command-line entry point for launching the HelxAi server."""

import argparse
import logging
import sys
import threading
import time

from helxai.server.app import open_browser, resolve_bind_host, run_server


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="helxai",
        description="Start the local HelxAi web server and UI.",
    )
    parser.add_argument(
        "port",
        nargs="?",
        type=int,
        default=8080,
        help="Port to bind the HTTP server on (default: 8080).",
    )
    parser.add_argument(
        "--host",
        default=None,
        help="Host address to bind on (default: HELX_HOST env var or 127.0.0.1).",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Start the server without opening a browser window.",
    )
    parser.add_argument(
        "--desktop",
        action="store_true",
        help="Launch HelxAI Studio in a native desktop window via pywebview.",
    )
    parser.add_argument(
        "--browser",
        action="store_true",
        help="With --desktop, fall back to the default web browser if pywebview is not installed.",
    )
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO)
    bind_host = resolve_bind_host(args.host)

    if args.desktop:
        from helxai.desktop import launch_desktop

        return launch_desktop(host=bind_host, port=0, browser_fallback=args.browser)

    server_thread = threading.Thread(
        target=run_server,
        args=(args.port, bind_host),
        daemon=True,
    )
    server_thread.start()

    if not args.no_browser:
        open_browser(args.port)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nGoodbye!")
        return 0


if __name__ == "__main__":
    sys.exit(main())
