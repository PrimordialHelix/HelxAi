#!/usr/bin/env python3
"""CLI and local server entrypoint for HelxAI."""

import argparse
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
APP_DIR = PROJECT_DIR / "app"

if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="helxai",
        description="Start the local HelxAI web server and browser interface.",
    )
    parser.add_argument(
        "port",
        nargs="?",
        type=int,
        default=8080,
        help="TCP port to bind the local HTTP server (default: 8080).",
    )
    args = parser.parse_args(argv)

    from helx_server import main as run_helx_server

    original_argv = sys.argv
    try:
        sys.argv = [original_argv[0], str(args.port)]
        run_helx_server()
    finally:
        sys.argv = original_argv


if __name__ == "__main__":
    main()
