#!/usr/bin/env python3
"""
Simple test to check server connectivity and basic functionality.
"""

import requests
import pytest

def test_server():
    base_url = "http://localhost:8080"
    try:
        status_response = requests.get(f"{base_url}/api/status", timeout=2)
    except requests.ConnectionError as error:
        pytest.skip(f"HelxAI server is not running on localhost:8080: {error}")

    assert status_response.status_code == 200
    response = requests.post(
        f"{base_url}/api/conversations",
        json={"is_private": False},
        timeout=2,
    )
    assert response.status_code == 201
    assert response.json()["conversation"]["id"]

if __name__ == "__main__":
    test_server()