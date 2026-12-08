from typing import List, Dict
import json
import os
import time
import statistics

class SystemImprover:
    def __init__(self, helx_base_dir: str = "../app"):
        self.helx_dir = helx_base_dir
        self.log_file = "data/evaluator_improvements.json"
        self.improvements = self._load_improvs()

    def _load_improvs(self) -> List[Dict]:
        try:
            with open(self.log_file, 'r') as f:
                return json.load(f)
        except:
            return []

    def save_improvs(self):
        os.makedirs(os.path.dirname(self.log_file), exist_ok=True)
        with open(self.log_file, 'w') as f:
            json.dump(self.improvements, f, indent=2)

    def analyze_failures(self, failed_evals: List[Dict]) -> str:
        issues_by_score = {}
        low_stability = any(ev.get('scores', {}).get('stability', 5) < 3 for ev in failed_evals)
        low_time = any(ev.get('scores', {}).get('time', 5) < 3 for ev in failed_evals)
        
        # Type-based issues
        issues_by_type = {}
        for ev in failed_evals:
            q_type = ev.get('q_type', 'unknown')
            low_scores = {k: v for k, v in ev.get('scores', {}).items() if v < 3}
            issues = list(low_scores.keys())
            issues_by_type.setdefault(q_type, []).extend(issues)
        
        type_improvements = {}
        for q_type, issues in issues_by_type.items():
            top_issue = max(set(issues), key=issues.count) if issues else 'unknown'
            type_improvements[q_type] = self._generate_type_improvement(q_type, top_issue)
        
        # Code fixes
        fixes_applied = []
        if low_stability:
            from improver_fixes import fix_provider_health
            fix_provider_health()
            fixes_applied.append("provider_health.json boosted")
        if low_time:
            from improver_fixes import fix_helx_timeouts
            fix_helx_timeouts()
            fixes_applied.append("helx_server.py timeout increased")
        
        summary_issue = max(issues_by_type.items(), key=lambda x: len(x[1]))[0] if issues_by_type else 'unknown'
        
        entry = {
            "timestamp": time.strftime('%Y-%m-%d %H:%M:%S'),
            "failures": len(failed_evals),
            "type_issues": dict(type_improvements),
            "summary_issue": summary_issue,
            "code_fixes": fixes_applied,
            "low_stability": low_stability,
            "low_time": low_time
        }
        self.improvements.append(entry)
        self.save_improvs()
        
        fix_str = f"Code: {', '.join(fixes_applied)}" if fixes_applied else "Prompt only"
        return f"Key: {summary_issue} | Types: {type_improvements} | {fix_str}"

    def _generate_type_improvement(self, q_type: str, issue: str) -> str:
        improvements = {
            'math': {
                'exact number': "Math: Extract numbers from question → compute precisely → verify calculation twice → box final numerical answer.",
                'step-by-step': "Math: ALWAYS show every calculation step. No skipping arithmetic."
            },
            'logic': {
                'logical conclusion': "Logic: List ALL assumptions → eliminate impossibles → state ONLY final deduction clearly.",
                'reasoning chain': "Logic: Number each deduction step (1., 2., etc.)."
            },
            'factual': {
                'key facts': "Factual: Quote exact facts from question → verify no additions → concise answer.",
            },
            'conceptual': {
                'clear explanation': "Conceptual: 1. Define terms 2. Main principle 3. 1-2 examples 4. Summary.",
            },
            'unknown': {
                'practical reasoning': "General: Problem → Options → Best choice + WHY → Risks.",
                'unknown': "Chain-of-thought: Question → Key elements → Step1 → Step2 → Verify → Answer."
            }
        }
        return improvements.get(q_type, {}).get(issue, "Use step-by-step verification.")

    def get_recent_improvements(self, n: int = 3) -> str:
        """Get compressed recent improvements for prompt injection."""
        recent = self.improvements[-n:] if self.improvements else []
        compressed = []
        for imp in recent:
            key_issue = imp.get('summary_issue', 'unknown')
            if 'type_issues' in imp:
                types = ', '.join([f"{k}:{v[:50]}..." for k,v in imp['type_issues'].items()])
                compressed.append(f"{key_issue}: {types}")
            else:
                compressed.append(key_issue)
        return "IMPROVEMENTS: " + " | ".join(compressed[-3:]) + " Apply these in reasoning."

    def apply_to_helx(self, improvement: str):
        print(f"IMPROVEMENT APPLIED: {improvement}")
        # In production: update brain prompts/config

# Usage
if __name__ == "__main__":
    imp = SystemImprover()
    sample = [{"q_type": "math", "missing": "exact number", "confidence": 0.4}]
    print(imp.analyze_failures(sample))
    print(imp.get_recent_improvements())


