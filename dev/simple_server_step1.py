#!/usr/bin/env python3
"""
Helx AI Server - Simple Flask server for STEP 1
"""

from flask import Flask

app = Flask(__name__)

@app.route("/api/status")
def status():
    return {"status": "ok"}

@app.route("/")
def index():
    return "HELX Server Running"

def run_server(port=8080):
    print(f"Starting Helx AI Server on port {port}")
    print(f"Server running at: http://localhost:{port}")
    print("Press Ctrl+C to stop the server")
    app.run(host="0.0.0.0", port=port, debug=False)

def main():
    port = 8080
    run_server(port)

if __name__ == "__main__":
    main()