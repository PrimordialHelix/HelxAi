#!/usr/bin/env python3
"""
Simple HELX Server - Minimal working version
"""

from flask import Flask, request, jsonify
import json
import os
import time

app = Flask(__name__)

# Simple conversation storage
conversations = {}
next_conversation_id = 1

def get_conversation(conversation_id):
    if conversation_id not in conversations:
        conversations[conversation_id] = {
            "id": conversation_id,
            "messages": [],
            "created_at": time.time()
        }
    return conversations[conversation_id]

def add_message(conversation_id, sender, content):
    conv = get_conversation(conversation_id)
    message = {
        "sender": sender,
        "content": content,
        "timestamp": time.time()
    }
    conv["messages"].append(message)
    return message

@app.route("/")
def index():
    return "HELX Server is running!"

@app.route("/api/status")
def status():
    """Simple status endpoint"""
    print("✅ Status endpoint called")
    return jsonify({
        "status": "ok",
        "message": "HELX server is ready",
        "timestamp": time.time()
    })

@app.route("/api/conversations")
def get_conversations():
    """Get list of conversations"""
    print("✅ Conversations endpoint called")
    conv_list = []
    for conv_id, conv in conversations.items():
        conv_list.append({
            "id": conv["id"],
            "message_count": len(conv["messages"]),
            "created_at": conv["created_at"]
        })
    return jsonify({"conversations": conv_list})

@app.route("/api/chat", methods=["POST"])
def chat():
    """Simple chat endpoint - NO STREAMING"""
    try:
        data = request.json
        print(f"✅ Chat endpoint called with data: {data}")
        
        message = data.get("message", "").strip()
        conversation_id = data.get("conversation_id")
        
        if not message:
            return jsonify({"error": "Message is required"}), 400
        
        # Create conversation if not exists
        if not conversation_id:
            global next_conversation_id
            conversation_id = next_conversation_id
            next_conversation_id += 1
        
        # Add user message
        add_message(conversation_id, "user", message)
        
        # Generate simple AI response
        ai_response = generate_response(message)
        
        # Add AI message
        add_message(conversation_id, "ai", ai_response)
        
        print(f"✅ Generated response: {ai_response}")
        
        return jsonify({
            "response": ai_response,
            "conversation_id": conversation_id,
            "status": "success"
        })
        
    except Exception as e:
        print(f"❌ Error in chat endpoint: {e}")
        return jsonify({"error": "Server error occurred"}), 500

def generate_response(user_message):
    """Simple response generator"""
    user_msg = user_message.lower()
    
    if any(word in user_msg for word in ["hello", "hi", "hey"]):
        return "Hello! I'm HELX AI. How can I help you today?"
    
    elif any(word in user_msg for word in ["help", "assist"]):
        return "I'm here to help! You can ask me questions, request explanations, or ask me to write code."
    
    elif any(word in user_msg for word in ["code", "program", "python"]):
        return "I can help with coding! What would you like me to write or explain?"
    
    elif any(word in user_msg for word in ["bye", "goodbye", "exit"]):
        return "Goodbye! Feel free to return when you need assistance."
    
    elif "?" in user_msg:
        return "That's an interesting question! Let me help you with that."
    
    else:
        return f"I understand you said: '{user_message}'. How can I assist you further?"

if __name__ == "__main__":
    print("Starting HELX simple server...")
    print("📍 Server will be available at: http://localhost:8080")
    print("📊 Status endpoint: http://localhost:8080/api/status")
    print("💬 Chat endpoint: http://localhost:8080/api/chat")
    print("Press Ctrl+C to stop")
    print("-" * 50)
    
    app.run(host="0.0.0.0", port=8080, debug=True)