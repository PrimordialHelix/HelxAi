#!/usr/bin/env python3
"""
Simple test to check server connectivity and basic functionality.
"""

import json
import requests
import time

def test_server():
    base_url = "http://localhost:8080"
    
    print("Testing HelxAI Server...")
    
    # Test 1: Check server status
    print("\n1. Testing server status...")
    try:
        response = requests.get(f"{base_url}/api/status", timeout=30)
        if response.status_code == 200:
            print("V Server status check passed")
            print(f"Response: {response.json()}")
        else:
            print(f"X Server status failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"X Server status error: {e}")
        return False
    
    # Test 2: Create conversation
    print("\n2. Testing conversation creation...")
    try:
        response = requests.post(f"{base_url}/api/conversations", 
                               json={"is_private": False}, timeout=30)
        if response.status_code == 201:
            print("V Conversation creation passed")
            data = response.json()
            print(f"Conversation ID: {data['conversation']['id']}")
            return True
        else:
            print(f"X Conversation creation failed: {response.status_code}")
            print(f"Response: {response.text}")
            return False
    except Exception as e:
        print(f"X Conversation creation error: {e}")
        return False

if __name__ == "__main__":
    test_server()