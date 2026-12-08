#!/usr/bin/env python3
"""
Test script to ask 5 complex questions to HelxAI and identify/fix issues.
"""

import json
import time
import requests
from typing import List, Dict, Any

class HelxAITester:
    def __init__(self, base_url: str = "http://localhost:8080"):
        self.base_url = base_url
        self.conversation_id = None
        
    def check_server_status(self):
        """Check if the HelxAI server is running."""
        try:
            response = requests.get(f"{self.base_url}/api/status", timeout=30)
            if response.status_code == 200:
                print("V Server is running")
                return True
            else:
                print(f"X Server returned status {response.status_code}")
                return False
        except requests.exceptions.RequestException as e:
            print(f"X Cannot connect to server: {e}")
            return False
    
    def create_conversation(self):
        """Create a new conversation."""
        try:
            response = requests.post(f"{self.base_url}/api/conversations", 
                                   json={"is_private": False}, timeout=30)
            if response.status_code == 201:
                data = response.json()
                self.conversation_id = data["conversation"]["id"]
                print(f"V Created conversation {self.conversation_id}")
                return True
            else:
                print(f"X Failed to create conversation: {response.status_code}")
                return False
        except Exception as e:
            print(f"X Error creating conversation: {e}")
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
    
    def test_complex_questions(self) -> List[Dict[str, Any]]:
        """Test 5 complex questions and return results."""
        questions = [
            {
                "id": 1,
                "question": "Explain quantum computing in simple terms and how it differs from classical computing. Provide a real-world example where quantum computing could make a significant impact.",
                "category": "technical_explanation",
                "expected_length": "detailed"
            },
            {
                "id": 2, 
                "question": "I'm feeling overwhelmed with work, have trouble sleeping, and can't focus. I have an important presentation next week. Create a practical 7-day plan to help me manage stress, improve sleep, and prepare effectively for my presentation.",
                "category": "emotional_planning",
                "expected_length": "actionable"
            },
            {
                "id": 3,
                "question": "A company has 3 departments: Sales (40 employees), Marketing (25 employees), and Engineering (35 employees). If 15% of Sales, 20% of Marketing, and 10% of Engineering employees are promoted, what percentage of the total company gets promoted? Show your calculations step by step.",
                "category": "mathematical_reasoning",
                "expected_length": "step_by_step"
            },
            {
                "id": 4,
                "question": "Compare and contrast the philosophical concepts of free will vs determinism. Discuss how modern neuroscience findings might influence this debate. Present arguments for both sides and your analysis.",
                "category": "philosophical_analysis",
                "expected_length": "comprehensive"
            },
            {
                "id": 5,
                "question": "I want to start a sustainable business that helps reduce plastic waste. Outline a complete business plan including market analysis, target audience, revenue model, operational strategy, and potential challenges. Make it realistic and actionable.",
                "category": "business_strategy",
                "expected_length": "comprehensive"
            }
        ]
        
        results = []
        
        for question in questions:
            print(f"\n{'='*60}")
            print(f"QUESTION {question['id']}: {question['category'].upper()}")
            print(f"{'='*60}")
            print(f"Question: {question['question']}")
            print("-" * 60)
            
            # Send the question
            start_time = time.time()
            response = self.send_message(question['question'])
            end_time = time.time()
            
            # Analyze the response
            result = {
                "question_id": question['id'],
                "category": question['category'],
                "question": question['question'],
                "response_time": round(end_time - start_time, 2),
                "response": response,
                "issues": [],
                "score": 0
            }
            
            # Check for issues
            self.analyze_response(result)
            
            # Calculate score
            result['score'] = self.calculate_score(result)
            
            results.append(result)
            
            # Print results
            self.print_result(result)
            
            # Wait between questions to avoid overwhelming the system
            time.sleep(2)
        
        return results
    
    def analyze_response(self, result: Dict[str, Any]):
        """Analyze the response for common issues."""
        response = result['response']
        
        # Check for errors
        if 'error' in response:
            result['issues'].append(f"Server error: {response['error']}")
            return
        
        # Check for empty response
        if not response.get('response'):
            result['issues'].append("Empty response received")
            return
        
        response_text = response['response']
        
        # Check for generic responses
        generic_phrases = [
            "I don't know",
            "I'm sorry",
            "I cannot",
            "I'm not sure",
            "I don't have enough information",
            "I'm unable to",
            "I cannot provide",
            "I don't have the ability",
            "I don't have access",
            "I don't have the capability"
        ]
        
        for phrase in generic_phrases:
            if phrase.lower() in response_text.lower():
                result['issues'].append(f"Generic response detected: '{phrase}'")
                break
        
        # Check for response length
        word_count = len(response_text.split())
        if word_count < 50:
            result['issues'].append(f"Response too short ({word_count} words)")
        
        # Check for repetition
        lines = response_text.split('\n')
        if len(lines) > 5:
            # Check for repeated lines
            line_counts = {}
            for line in lines:
                line = line.strip()
                if len(line) > 10:  # Ignore very short lines
                    line_counts[line] = line_counts.get(line, 0) + 1
            
            repeated_lines = [line for line, count in line_counts.items() if count > 1]
            if repeated_lines:
                result['issues'].append(f"Repeated content detected: {len(repeated_lines)} repeated lines")
        
        # Check for proper formatting (for step-by-step questions)
        if result['category'] == 'mathematical_reasoning':
            if not any(char.isdigit() for char in response_text):
                result['issues'].append("No calculations or numbers found in mathematical response")
        
        # Check for relevant keywords based on category
        category_keywords = {
            'technical_explanation': ['quantum', 'classical', 'computing', 'qubit', 'superposition'],
            'emotional_planning': ['stress', 'sleep', 'presentation', 'plan', 'manage'],
            'mathematical_reasoning': ['percentage', 'calculate', 'employees', 'promoted', '='],
            'philosophical_analysis': ['free will', 'determinism', 'philosophy', 'neuroscience', 'debate'],
            'business_strategy': ['market', 'revenue', 'strategy', 'business', 'plan']
        }
        
        if result['category'] in category_keywords:
            keywords = category_keywords[result['category']]
            found_keywords = [kw for kw in keywords if kw.lower() in response_text.lower()]
            if len(found_keywords) < 2:
                result['issues'].append(f"Missing relevant keywords. Found: {found_keywords}")
    
    def calculate_score(self, result: Dict[str, Any]) -> int:
        """Calculate a score out of 100 for the response."""
        if 'error' in result['response']:
            return 0
        
        score = 100
        
        # Deduct points for issues
        for issue in result['issues']:
            if "Server error" in issue:
                score -= 50
            elif "Empty response" in issue:
                score -= 40
            elif "Generic response" in issue:
                score -= 20
            elif "Response too short" in issue:
                score -= 15
            elif "Repeated content" in issue:
                score -= 10
            elif "No calculations" in issue:
                score -= 15
            elif "Missing relevant keywords" in issue:
                score -= 10
        
        # Bonus for good response length
        response_text = result['response'].get('response', '')
        word_count = len(response_text.split())
        if word_count > 200:
            score += 5
        elif word_count > 100:
            score += 2
        
        return max(0, min(100, score))
    
    def print_result(self, result: Dict[str, Any]):
        """Print the test result."""
        print(f"Response time: {result['response_time']} seconds")
        print(f"Score: {result['score']}/100")
        
        if result['issues']:
            print("Issues found:")
            for issue in result['issues']:
                print(f"  - {issue}")
        else:
            print("V No issues detected")
        
        print("\nResponse preview:")
        response_text = result['response'].get('response', 'No response')
        preview = response_text[:300] + "..." if len(response_text) > 300 else response_text
        print(f"'{preview}'")
    
    def generate_report(self, results: List[Dict[str, Any]]):
        """Generate a comprehensive test report."""
        print(f"\n{'='*80}")
        print("COMPREHENSIVE TEST REPORT")
        print(f"{'='*80}")
        
        total_score = sum(result['score'] for result in results)
        average_score = total_score / len(results)
        
        print(f"Average Score: {average_score:.1f}/100")
        print(f"Total Issues Found: {sum(len(result['issues']) for result in results)}")
        
        print("\nDetailed Results:")
        for result in results:
            status = "V PASS" if result['score'] >= 70 else "X FAIL"
            print(f"Q{result['question_id']} ({result['category']}): {result['score']}/100 - {status}")
            if result['issues']:
                for issue in result['issues'][:2]:  # Show first 2 issues
                    print(f"    • {issue}")
        
        # Save results to file
        with open('test_results.json', 'w') as f:
            json.dump(results, f, indent=2, default=str)
        
        print(f"\nDetailed results saved to test_results.json")

def main():
    """Main test execution."""
    print("HelxAI Complex Questions Test")
    print("=" * 40)
    
    tester = HelxAITester()
    
    # Check server status
    if not tester.check_server_status():
        print("Please start the HelxAI server first using: python app/helx_server.py")
        return
    
    # Create conversation
    if not tester.create_conversation():
        print("Failed to create conversation. Exiting.")
        return
    
    # Run tests
    print("\nStarting complex questions test...")
    results = tester.test_complex_questions()
    
    # Generate report
    tester.generate_report(results)
    
    # Summary
    passed = sum(1 for result in results if result['score'] >= 70)
    total = len(results)
    print(f"\nSUMMARY: {passed}/{total} questions passed (score >= 70)")

if __name__ == "__main__":
    main()