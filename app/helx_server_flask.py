#!/usr/bin/env python3
"""
Helx AI Server using Flask - Much simpler and more reliable
"""

from flask import Flask, request, jsonify
import json
import sys
from pathlib import Path

app = Flask(__name__)

PROJECT_DIR = Path(__file__).resolve().parent.parent
UI_FILE = PROJECT_DIR / "ui" / "helx_integrated.html"

@app.route("/", methods=["GET"])
def serve_ui():
    """Serve the main UI"""
    with open(UI_FILE, "r") as f:
        return f.read(), 200, {"Content-Type": "text/html"}

@app.route("/api/status", methods=["GET"])
def api_status():
    """Return backend status"""
    return jsonify({"status": "ok"}), 200

@app.route("/api/chat", methods=["POST"])
def api_chat():
    """Handle chat POST requests"""
    try:
        data = request.get_json() or {}
        user_message = data.get("message", "").strip()
        conversation_id = data.get("conversation_id")
        
        if not user_message:
            return jsonify({"error": "Message is required"}), 400
        
        # Mock response
        response_text = f"HELX: I received your message '{user_message}'. This is a test response!"
        
        # Return mock chat response
        response = {
            "response": response_text,
            "model": "mock",
            "tokens_used": len(user_message) // 4,
            "status": "success",
            "conversation": {
                "id": conversation_id or 1,
                "title": "Conversation",
                "messages": [
                    {"id": 1, "sender": "user", "content": user_message},
                    {"id": 2, "sender": "ai", "content": response_text}
                ],
                "is_private": False
            },
            "messages": [
                {"id": 1, "sender": "user", "content": user_message},
                {"id": 2, "sender": "ai", "content": response_text}
            ]
        }
        return jsonify(response), 200
    except Exception as e:
        print(f"Chat error: {e}", file=sys.stderr)
        return jsonify({"error": "Chat processing failed"}), 500

@app.route("/api/chat/stream", methods=["POST"])
def api_chat_stream():
    """HTTP streaming chat response with SSE"""
    try:
        data = request.get_json() or {}
        user_message = data.get("message", "").strip()
        conversation_id = data.get("conversation_id")
        
        if not user_message:
            return jsonify({"error": "Message is required"}), 400
        
        response_text = f"HELX: I received your message '{user_message}'. This is a streaming response!"
        
        def stream_response():
            import time
            # Send thinking indicator
            yield 'event: chunk\n'
            yield 'data: "HELX is thinking..."\n\n'
            
            # Stream words
            words = response_text.split()
            current_text = ""
            for word in words:
                time.sleep(0.05)  # Simulate streaming
                current_text += word + " "
                yield 'event: chunk\n'
                yield f'data: "{current_text.strip()}"\n\n'
            
            # Send complete event
            complete_data = {
                "response": response_text,
                "model": "mock",
                "conversation": {
                    "id": conversation_id or 1,
                    "title": "Conversation",
                    "messages": [
                        {"id": 1, "sender": "user", "content": user_message},
                        {"id": 2, "sender": "ai", "content": response_text}
                    ]
                }
            }
            yield 'event: complete\n'
            yield f'data: {json.dumps(complete_data)}\n\n'
        
        return stream_response(), 200, {
            'Content-Type': 'text/event-stream',
            'Cache-Control': 'no-cache',
            'Connection': 'keep-alive'
        }
    except Exception as e:
        print(f"Stream error: {e}", file=sys.stderr)
        return jsonify({"error": "Streaming failed"}), 500

@app.route("/api/conversations", methods=["GET", "POST"])
def api_conversations():
    """Handle conversation endpoints"""
    try:
        if request.method == "POST":
            data = request.get_json() or {}
            title = data.get("title", "New Conversation")
            conversation = {
                "id": 1,
                "title": title,
                "messages": [],
                "is_private": bool(data.get("is_private", False)),
                "created_at": "2026-03-30T00:00:00Z"
            }
            return jsonify({"conversation": conversation}), 201
        else:
            # GET - return empty conversations list
            return jsonify({"conversations": []}), 200
    except Exception as e:
        print(f"Conversations error: {e}", file=sys.stderr)
        return jsonify({"error": "Conversations endpoint failed"}), 500

if __name__ == "__main__":
    print("Starting HELX Flask Server on http://0.0.0.0:8080")
    print(f"Serving UI from: {UI_FILE}")
    print("Press Ctrl+C to stop")
    
    # Run Flask with threading enabled for better stability
    app.run(host="0.0.0.0", port=8080, debug=False, use_reloader=False, threaded=True)
