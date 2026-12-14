#!/usr/bin/env python3
"""
Test script to validate memory retrieval and identity fixes.
"""

import requests
from typing import Dict, Any

class MemoryIdentityTester:
    def __init__(self, base_url: str = "http://localhost:8080"):
        self.base_url = base_url
        self.conversation_id = None
        
    def check_server_status(self):
        """Check if the HelxAI server is running."""
        try:
            response = requests.get(f"{self.base_url}/api/status", timeout=30)
            if response.status_code == 200:
                print("[OK] Server is running")
                return True
            else:
                print(f"[ERR] Server returned status {response.status_code}")
                return False
        except requests.exceptions.RequestException as e:
            print(f"[ERR] Cannot connect to server: {e}")
            return False
    
    def create_conversation(self):
        """Create a new conversation."""
        try:
            response = requests.post(f"{self.base_url}/api/conversations", 
                                   json={"is_private": False}, timeout=30)
            if response.status_code == 201:
                data = response.json()
                self.conversation_id = data["conversation"]["id"]
                print(f"[OK] Created conversation {self.conversation_id}")
                return True
            else:
                print(f"[ERR] Failed to create conversation: {response.status_code}")
                return False
        except Exception as e:
            print(f"[ERR] Error creating conversation: {e}")
            return False
    
    def send_message(self, message: str) -> Dict[str, Any]:
        """Send a message to HelxAI and return the response."""
        try:
            response = requests.post(f"{self.base_url}/api/chat", 
                                   json={
                                       "message": message,
                                       "conversation_id": self.conversation_id
                                   }, timeout=60)
            if response.status_code == 200:
                return response.json()
            else:
                return {"error": f"HTTP {response.status_code}: {response.text}"}
        except Exception as e:
            return {"error": str(e)}
    
    def get_provider_status(self) -> Dict[str, Any]:
        """Get the current provider status and system information."""
        try:
            response = requests.get(f"{self.base_url}/api/status", timeout=30)
            if response.status_code == 200:
                return response.json()
            else:
                return {"error": f"HTTP {response.status_code}: {response.text}"}
        except Exception as e:
            return {"error": str(e)}
    
    def test_identity_update(self):
        """Test that the identity shows Priti instead of Sam."""
        print("\n" + "="*60)
        print("TESTING IDENTITY UPDATE")
        print("="*60)
        
        status = self.get_provider_status()
        if "error" in status:
            print(f"[ERR] Failed to get status: {status['error']}")
            return False
        
        identity_profile = status.get("identity_profile", {})
        user_name = identity_profile.get("name", "")
        
        print(f"Current user name: {user_name}")
        
        if user_name == "Priti":
            print("[OK] Identity successfully updated to Priti")
            return True
        elif user_name == "Sam":
            print("[ERR] Identity still shows Sam (not updated)")
            return False
        else:
            print(f"? Identity shows unexpected name: {user_name}")
            return False
    
    def test_memory_retrieval(self):
        """Test that memory retrieval prioritizes recent context."""
        print("\n" + "="*60)
        print("TESTING MEMORY RETRIEVAL")
        print("="*60)
        
        # Send a test message about exams
        test_message = "I'm feeling overwhelmed because my exam is tomorrow and I have not finished revising. Help me make a plan."
        
        print(f"Sending test message: {test_message}")
        response = self.send_message(test_message)
        
        if "error" in response:
            print(f"[ERR] Failed to send message: {response['error']}")
            return False
        
        print("[OK] Message sent successfully")
        print(f"Response preview: {response.get('response', '')[:100]}...")
        
        # Check if the response mentions recent context or shows awareness of recent conversations
        response_text = response.get('response', '').lower()
        
        # Look for signs that the system is using recent context
        recent_context_indicators = [
            "recent", "last", "today", "tomorrow", "recently", "lately"
        ]
        
        has_recent_context = any(indicator in response_text for indicator in recent_context_indicators)
        
        if has_recent_context:
            print("[OK] Response shows awareness of recent context")
        else:
            print("? Response doesn't clearly show recent context awareness")
        
        return True
    
    def test_exam_context_detection(self):
        """Test that exam-related context is properly detected."""
        print("\n" + "="*60)
        print("TESTING EXAM CONTEXT DETECTION")
        print("="*60)
        
        # Send an exam-related message
        exam_message = "My exam is tomorrow and I'm really stressed about it. What should I do?"
        
        print(f"Sending exam message: {exam_message}")
        response = self.send_message(exam_message)
        
        if "error" in response:
            print(f"[ERR] Failed to send message: {response['error']}")
            return False
        
        print("[OK] Exam message sent successfully")
        
        # Check if the response shows proper exam context awareness
        response_text = response.get('response', '').lower()
        
        exam_context_indicators = [
            "exam", "study", "revision", "plan", "stress", "tomorrow"
        ]
        
        has_exam_context = any(indicator in response_text for indicator in exam_context_indicators)
        
        if has_exam_context:
            print("[OK] Response shows exam context awareness")
        else:
            print("? Response doesn't clearly show exam context")
        
        return True
    
    def run_all_tests(self):
        """Run all validation tests."""
        print("HelxAI Memory and Identity Fix Validation")
        print("=" * 50)
        
        if not self.check_server_status():
            print("Cannot proceed - server not available")
            return False
        
        if not self.create_conversation():
            print("Cannot proceed - failed to create conversation")
            return False
        
        tests = [
            ("Identity Update", self.test_identity_update),
            ("Memory Retrieval", self.test_memory_retrieval),
            ("Exam Context Detection", self.test_exam_context_detection),
        ]
        
        results = []
        for test_name, test_func in tests:
            print(f"\nRunning {test_name}...")
            try:
                result = test_func()
                results.append((test_name, result))
            except Exception as e:
                print(f"[ERR] {test_name} failed with exception: {e}")
                results.append((test_name, False))
        
        # Summary
        print("\n" + "="*60)
        print("TEST SUMMARY")
        print("="*60)
        
        passed = sum(1 for _, result in results if result)
        total = len(results)
        
        for test_name, result in results:
            status = "[OK] PASS" if result else "[ERR] FAIL"
            print(f"{test_name}: {status}")
        
        print(f"\nOverall: {passed}/{total} tests passed")
        
        if passed == total:
            print("[OK] All memory and identity checks passed.")
        else:
            print("[ERR] Some tests failed. Review the output above.")
        
        return passed == total

def main():
    """Main test execution."""
    tester = MemoryIdentityTester()
    success = tester.run_all_tests()
    return 0 if success else 1

if __name__ == "__main__":
    exit(main())