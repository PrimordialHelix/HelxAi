#!/usr/bin/env python3
"""
Self-test suite for HelxAI finalization.
Tests core functionality to ensure the system is working correctly.
"""

import json
import os
import sys
import time
import traceback
from pathlib import Path
from typing import Dict, List, Any

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

def test_imports():
    """Test that all core modules can be imported."""
    print("Testing imports...")
    try:
        from app.ai.model_router import ModelRouter
        from app.ai.reasoning_validator import ReasoningValidator
        from app.ai.self_critic import SelfCritic
        from app.tools.safe_calculator import SafeCalculator
        from speech.tts_engine import TTSEngine
        print("[PASS] All core modules imported successfully")
        return True
    except ImportError as e:
        print(f"[FAIL] Import error: {e}")
        return False

def test_safe_calculator():
    """Test the safe calculator functionality."""
    print("Testing safe calculator...")
    try:
        from app.tools.safe_calculator import calculate_expression
        
        # Test basic arithmetic
        result = calculate_expression("2 + 2")
        assert result == 4, f"Expected 4, got {result}"
        
        # Test more complex expression
        result = calculate_expression("(12 + 8) * 3")
        assert result == 60, f"Expected 60, got {result}"
        
        # Test error handling
        result = calculate_expression("invalid expression")
        assert "Error" in str(result), f"Expected error message, got {result}"
        
        print("[PASS] Safe calculator working correctly")
        return True
    except Exception as e:
        print(f"[FAIL] Calculator test failed: {e}")
        return False

def test_tts_engine():
    """Test TTS engine availability."""
    print("Testing TTS engine...")
    try:
        from speech.tts_engine import TTSEngine, is_tts_available
        
        # Test availability
        available = is_tts_available()
        print(f"  TTS available: {available}")
        
        if available:
            engine = TTSEngine()
            status = engine.get_status()
            print(f"  TTS status: {status['available']}")
            print("[PASS] TTS engine working")
        else:
            print("[PASS] TTS engine not available (expected in some environments)")
        
        return True
    except Exception as e:
        print(f"[FAIL] TTS test failed: {e}")
        return False

def test_reasoning_validator():
    """Test reasoning validator functionality."""
    print("Testing reasoning validator...")
    try:
        from app.ai.reasoning_validator import ReasoningValidator
        
        validator = ReasoningValidator()
        
        # Test valid response
        result = validator.validate_response("The sky is blue.")
        assert result["valid"], "Simple statement should be valid"
        
        # Test unverifiable statistic with research claim
        result = validator.validate_response("Studies show the population is 75%.")
        assert not result["valid"], "Unverifiable statistic should be invalid"
        assert any(issue["type"] == "unverifiable_statistic" for issue in result["issues"])
        
        print("[PASS] Reasoning validator working correctly")
        return True
    except Exception as e:
        print(f"[FAIL] Reasoning validator test failed: {e}")
        return False

def test_self_critic():
    """Test self-critic functionality."""
    print("Testing self-critic...")
    try:
        from app.ai.self_critic import SelfCritic
        
        critic = SelfCritic()
        
        # Test with valid response
        response, critique_info = critic.critique_response(
            "The sky is blue.", "What color is the sky?", {}
        )
        assert not critique_info["critiqued"], "Valid response should not be critiqued"
        
        # Test with problematic response
        response, critique_info = critic.critique_response(
            "Studies show the population is 75%.", "What is the population?", {}
        )
        assert critique_info["critiqued"], "Response with issues should be critiqued"
        
        print("[PASS] Self-critic working correctly")
        return True
    except Exception as e:
        print(f"[FAIL] Self-critic test failed: {e}")
        return False

def test_model_router():
    """Test model router functionality."""
    print("Testing model router...")
    try:
        from app.ai.model_router import ModelRouter
        
        router = ModelRouter()
        
        # Test status
        status = router.get_status()
        assert "available_providers" in status
        assert "usage" in status
        assert "quotas" in status
        
        print(f"  Available providers: {[p[0] for p in status['available_providers'] if p[1]]}")
        print("[PASS] Model router working correctly")
        return True
    except Exception as e:
        print(f"[FAIL] Model router test failed: {e}")
        return False

def test_file_structure():
    """Test that essential files exist."""
    print("Testing file structure...")
    essential_files = [
        "main.py",
        "setup_check.py",
        "launch_helxai.bat",
        "launch_helxai.sh",
        "requirements.txt",
        ".env.example",
        "app/ai/model_router.py",
        "app/ai/reasoning_validator.py",
        "app/ai/self_critic.py",
        "app/tools/safe_calculator.py",
        "speech/tts_engine.py",
        "ui/helx_integrated.html",
        "config/behavior.json",
        "config/personality.json",
        "data/conversations.json",
        "memory/preferences.json",
        "memory/restrictions.json",
        "LogCon/",
        "docs/",
    ]
    
    missing_files = []
    for file_path in essential_files:
        full_path = PROJECT_ROOT / file_path
        if not full_path.exists():
            missing_files.append(file_path)
    
    if missing_files:
        print(f"[FAIL] Missing essential files: {missing_files}")
        return False
    else:
        print("[PASS] All essential files present")
        return True

def test_web_ui():
    """Test web UI files."""
    print("Testing web UI...")
    try:
        ui_file = PROJECT_ROOT / "ui" / "helx_integrated.html"
        if not ui_file.exists():
            print("✗ Web UI file missing")
            return False
        
        content = ui_file.read_text(encoding="utf-8")
        
        # Check for key features
        checks = [
            ("Viewport meta tag", '<meta name="viewport"'),
            ("Auto-scroll CSS", "scroll-behavior: smooth"),
            ("Sticky composer", "position: sticky"),
            ("Safe calculator API call", "/api/calculate"),
            ("Conversation management", "renameConversation"),
            ("Delete conversation", "deleteConversation"),
        ]
        
        for check_name, check_text in checks:
            if check_text in content:
                print(f"  [PASS] {check_name}")
            else:
                print(f"  [FAIL] {check_name} missing")
                return False
        
        print("[PASS] Web UI features verified")
        return True
    except Exception as e:
        print(f"[FAIL] Web UI test failed: {e}")
        return False

def test_requirements():
    """Test requirements.txt."""
    print("Testing requirements.txt...")
    try:
        req_file = PROJECT_ROOT / "requirements.txt"
        if not req_file.exists():
            print("✗ requirements.txt missing")
            return False
        
        content = req_file.read_text(encoding="utf-8")
        
        # Check for essential packages
        essential_packages = [
            "requests",
            "python-dotenv",
            "pyttsx3",
            "asteval",
        ]
        
        missing_packages = []
        for package in essential_packages:
            if package not in content:
                missing_packages.append(package)
        
        if missing_packages:
            print(f"[FAIL] Missing packages in requirements: {missing_packages}")
            return False
        
        print("[PASS] Requirements.txt contains essential packages")
        return True
    except Exception as e:
        print(f"[FAIL] Requirements test failed: {e}")
        return False

def run_basic_chat_test():
    """Test basic chat functionality (minimal)."""
    print("Testing basic chat functionality...")
    try:
        # Import main components
        from app.memory.conversation_store import ConversationStore
        from app.memory.user_profile import UserProfileStore
        
        # Test conversation store
        store = ConversationStore()
        conversations = store.list_conversations()
        print(f"  [PASS] Conversation store working, found {len(conversations)} conversations")
        
        # Test user profile
        profile = UserProfileStore()
        preferences = profile.get_profile()
        print(f"  [PASS] User profile working, preferences: {len(preferences)} items")
        
        print("[PASS] Basic chat components working")
        return True
    except Exception as e:
        print(f"[FAIL] Chat test failed: {e}")
        return False

def generate_report(results: Dict[str, bool]) -> Dict[str, Any]:
    """Generate test report."""
    total_tests = len(results)
    passed_tests = sum(results.values())
    failed_tests = total_tests - passed_tests
    
    report = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "summary": {
            "total": total_tests,
            "passed": passed_tests,
            "failed": failed_tests,
            "success_rate": f"{(passed_tests/total_tests)*100:.1f}%" if total_tests > 0 else "0%"
        },
        "tests": results,
        "overall_status": "PASS" if failed_tests == 0 else "FAIL"
    }
    
    return report

def main():
    """Run all tests."""
    print("HelxAI Self-Test Suite")
    print("=" * 50)
    
    tests = [
        ("File Structure", test_file_structure),
        ("Requirements", test_requirements),
        ("Imports", test_imports),
        ("Safe Calculator", test_safe_calculator),
        ("TTS Engine", test_tts_engine),
        ("Reasoning Validator", test_reasoning_validator),
        ("Self-Critic", test_self_critic),
        ("Model Router", test_model_router),
        ("Web UI", test_web_ui),
        ("Basic Chat", run_basic_chat_test),
    ]
    
    results = {}
    
    for test_name, test_func in tests:
        print(f"\n{test_name}:")
        try:
            result = test_func()
            results[test_name] = result
        except Exception as e:
            print(f"[FAIL] {test_name} crashed: {e}")
            traceback.print_exc()
            results[test_name] = False
    
    # Generate report
    report = generate_report(results)
    
    # Save report
    logs_dir = PROJECT_ROOT / "logs"
    logs_dir.mkdir(exist_ok=True)
    report_file = logs_dir / "finalize_report.json"
    
    with open(report_file, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    
    # Print summary
    print("\n" + "=" * 50)
    print("TEST SUMMARY")
    print("=" * 50)
    
    for test_name, result in results.items():
        status = "PASS" if result else "FAIL"
        print(f"{test_name:20} [{status}]")
    
    print("-" * 50)
    print(f"Total: {report['summary']['total']}")
    print(f"Passed: {report['summary']['passed']}")
    print(f"Failed: {report['summary']['failed']}")
    print(f"Success Rate: {report['summary']['success_rate']}")
    print(f"Overall Status: [{report['overall_status']}]")
    
    print(f"\nDetailed report saved to: {report_file}")
    
    if report['overall_status'] == 'PASS':
        print("\n[SUCCESS] All tests passed! HelxAI is ready for production.")
    else:
        print("\n[WARNING] Some tests failed. Please review the issues above.")
    
    return 0 if report['overall_status'] == 'PASS' else 1

if __name__ == "__main__":
    sys.exit(main())