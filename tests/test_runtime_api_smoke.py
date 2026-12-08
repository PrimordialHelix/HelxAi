#!/usr/bin/env python3
import json
import sys
import urllib.request


def call(path, method="GET", body=None):
    request = urllib.request.Request(f"http://127.0.0.1:8080{path}", method=method)
    if body is not None:
        request.data = json.dumps(body).encode("utf-8")
        request.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.status, response.read().decode("utf-8", errors="replace")


def main():
    checks = [
        ("/api/status", "GET", None),
        ("/api/chat", "POST", {"message": "what is ai"}),
        ("/api/chat", "POST", {"message": "i feel stressed"}),
        ("/api/chat", "POST", {"message": "make a study plan"}),
        ("/api/chat", "POST", {"message": "solve 2 trains problem"}),
        ("/api/chat/stream", "POST", {"message": "hello stream"}),
    ]

    for path, method, body in checks:
        try:
            status, content = call(path, method, body)
            print(f"{path} -> {status}")
            print(content[:400])
            print("---")
        except Exception as error:
            print(f"{path} -> ERROR: {error}")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
