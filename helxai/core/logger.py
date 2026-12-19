"""
Unified debug logger for Helx AI.
Single entry point for debug, info, and error logging.
"""

import time

from helxai.core.config import DEBUG, LOG_LEVEL


class DebugLogger:
    LEVELS = {
        "DEBUG": 0,
        "INFO": 1,
        "ERROR": 2,
        "NONE": 3,
    }

    def __init__(self):
        self.level = self.LEVELS.get(LOG_LEVEL.upper(), 1)
        self.enabled = DEBUG

    def _should_log(self, level: str) -> bool:
        if not self.enabled and level == "DEBUG":
            return False
        return self.LEVELS.get(level, 0) >= self.level

    def _emit(self, prefix: str, *args, **kwargs):
        message = " ".join(str(arg) for arg in args)
        safe_message = message.encode("ascii", errors="backslashreplace").decode("ascii")
        print(prefix, safe_message, **kwargs)

    def debug(self, *args, **kwargs):
        if self._should_log("DEBUG"):
            self._emit(f"[DEBUG] [{time.strftime('%H:%M:%S')}]", *args, **kwargs)

    def info(self, *args, **kwargs):
        if self._should_log("INFO"):
            self._emit(f"[INFO]  [{time.strftime('%H:%M:%S')}]", *args, **kwargs)

    def error(self, *args, **kwargs):
        if self._should_log("ERROR"):
            self._emit(f"[ERROR] [{time.strftime('%H:%M:%S')}]", *args, **kwargs)

    def success(self, *args, **kwargs):
        if self._should_log("INFO"):
            self._emit(f"[OK]    [{time.strftime('%H:%M:%S')}]", *args, **kwargs)


log = DebugLogger()
