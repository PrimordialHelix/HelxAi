#!/usr/bin/env python3
"""
Root launcher for HelxAI.
"""

import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
APP_DIR = PROJECT_DIR / "app"

if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from helx_server import main


if __name__ == "__main__":
    main()
