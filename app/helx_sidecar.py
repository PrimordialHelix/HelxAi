#!/usr/bin/env python3
"""
HELX desktop sidecar entrypoint.

Runs the local Python backend without opening a browser.
"""

import argparse
import logging
import os
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
PROJECT_DIR = APP_DIR.parent

if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from helx_server import run_server


def parse_args():
    parser = argparse.ArgumentParser(description="Run HELX backend as a desktop sidecar.")
    parser.add_argument("--port", type=int, default=8080, help="Local backend port")
    parser.add_argument("--quiet", action="store_true", help="Reduce backend logging")
    return parser.parse_args()


def main():
    args = parse_args()
    runtime_root = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else PROJECT_DIR
    os.environ.setdefault("HELX_RUNTIME_ROOT", str(runtime_root))
    os.environ["HELX_DESKTOP_MODE"] = "1"
    logging.basicConfig(level=logging.ERROR if args.quiet else logging.INFO)
    run_server(port=args.port)


if __name__ == "__main__":
    main()
