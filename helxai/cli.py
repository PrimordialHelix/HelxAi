"""Command-line entry point for launching the HelxAi server."""

import argparse
import logging
import sys
import threading
import time

from helxai.server.server import open_browser, run_server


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
        "--no-browser",
        action="store_true",
        help="Start the server without opening a browser window.",
    )
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO)

    server_thread = threading.Thread(target=run_server, args=(args.port,), daemon=True)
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
