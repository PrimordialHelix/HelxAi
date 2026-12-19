import json
import os
import statistics
import subprocess
import sys
import time

import requests

from helxai.core.config import PROJECT_DIR
from helxai.features.evaluator.improver import SystemImprover
from helxai.features.evaluator.judge import StrictJudge
from helxai.features.evaluator.question_generator import QuestionGenerator


class EvaluationLoop:
    def __init__(self, helx_url: str = "http://localhost:8080/api/chat", max_iter: int = 50):
        self.helx_url = helx_url
        self.generator = QuestionGenerator()
        self.judge = StrictJudge()
        self.improver = SystemImprover()
        self.iteration = 0
        self.max_iter = max_iter
        self.consec_success = 0
        self.iter_log = []
        self.server_process = None
        self._ensure_server_running()

    def _ensure_server_running(self):
        try:
            requests.get(self.helx_url.replace('/api/chat', '/api/status'), timeout=5)
            print("[OK] Helx server already running")
        except requests.RequestException:
            print("[INFO] Starting Helx server...")
            cmd = [sys.executable, "-m", "helxai.cli", "--no-browser"]
            self.server_process = subprocess.Popen(
                cmd,
                shell=False,
                cwd=str(PROJECT_DIR),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            time.sleep(3)
            print("[OK] Server started")

    def run(self):
        print("[INFO] HELX Evaluation Loop")
        print(f"Stop condition: 15 consecutive avg>=4.0, no WRONG | Max {self.max_iter} iters")

        while self.iteration < self.max_iter and self.consec_success < 15:
            self.iteration += 1
            print(f"\n{'='*70}")
            print(f"Iter {self.iteration} | Consec success: {self.consec_success}/15")
            print(f"{'='*70}")

            # 1. Generate diverse 5 questions
            questions = self.generator.generate_questions(5)
            print("\n[INFO] Generated questions:")
            for i, q in enumerate(questions):
                cat = q['category']
                print(f"  {i+1}. [{cat}] {q['prompt'][:80]}...")

            # 2. Get recent improvements prefix
            improvs_prefix = self.improver.get_recent_improvements(5)
            print(f"\n[INFO] Prompt prefix: {improvs_prefix[:100]}...")

            # 3. Query Helx + time + response
            answers = []
            for q in questions:
                enhanced = f"{improvs_prefix}\n\nUSER: {q['prompt']}"
                start_time = time.time()
                response = self._query_helx(enhanced)
                time_taken = time.time() - start_time
                answers.append({
                    "question": q,
                    "response": response,
                    "time_taken": time_taken
                })

            # 4. Judge with time
            print("\n[INFO] Responses and scores:")
            evals = []
            failed = []
            avg_scores = []
            for a in answers:
                eval_result = self.judge.evaluate_response(a["question"], a["response"], a["time_taken"])
                evals.append(eval_result)
                avg = eval_result['avg_score']
                avg_scores.append(avg)
                status = eval_result['status']
                print(f"  Q{a['question']['id']} [{eval_result['q_type']}] {status} avg:{avg} "
                      f"time:{a['time_taken']:.1f}s | {eval_result['reason']}")
                print(f"    Resp: {a['response'][:100]}...")
                if status == "WRONG":
                    failed.append(eval_result)

            iter_avg = round(statistics.mean(avg_scores), 2)
            success_rate = (5 - len(failed)) / 5 * 100

            # Unified log entry
            log_entry = {
                "iteration": self.iteration,
                "avg_score": iter_avg,
                "success_rate": success_rate,
                "failed_count": len(failed),
                "questions": [q['prompt'] for q in questions],
                "evals": evals,
                "improvs_prefix": improvs_prefix
            }
            self.iter_log.append(log_entry)
            self._save_unified_log()

            print(f"\n[INFO] Iteration stats: avg {iter_avg} | success {success_rate}% | failed {len(failed)}/5")

            if len(failed) == 0 and iter_avg >= 4.0:
                self.consec_success += 1
                print(f"[OK] Full pass. Consecutive: {self.consec_success}/15")
                if self.consec_success >= 15:
                    print("\n[OK] 15 consecutive high scores.")
                    self._print_final_report()
                    return
            else:
                self.consec_success = 0
                print("\n[WARN] Evaluation failed; analyzing results.")
                if failed:
                    improvement = self.improver.analyze_failures(failed)
                    print(f"    {improvement}")

            print("\n[INFO] Next iteration...")
            time.sleep(1)

        print(f"\n[INFO] Maximum iterations reached. Consecutive: {self.consec_success}")
        self._print_final_report()

    def _print_final_report(self):
        print("\n[INFO] Final report")
        if self.iter_log:
            all_avgs = [e['avg_score'] for e in self.iter_log]
            print(f"Avg over all iters: {statistics.mean(all_avgs):.2f}")
            print(f"Success rate overall: {sum(1 for e in self.iter_log if e['avg_score'] >= 4.0) / len(self.iter_log) * 100:.1f}%")
        print("Log saved to data/helx_test_log.json")

    def _save_unified_log(self):
        os.makedirs("data", exist_ok=True)
        log_path = "data/helx_test_log.json"
        with open(log_path, "w") as f:
            json.dump(self.iter_log, f, indent=2)
        print(f"[INFO] Unified log: {log_path}")

    def _query_helx(self, message: str) -> str:
        try:
            payload = {
                "message": message,
                "stream": False,
                "personality": "PrimordialHelx"
            }
            resp = requests.post(self.helx_url, json=payload, timeout=60)
            resp.raise_for_status()
            data = resp.json()
            content = data.get('response', data.get('message', 'No response'))
            if isinstance(content, list):
                return ' '.join([c.get('content', '') for c in content if c.get('content')])
            elif isinstance(content, dict):
                return content.get('content', str(content))
            return str(content)
        except requests.exceptions.RequestException as e:
            print(f"[ERR] API error: {e}")
            return "HELX API UNAVAILABLE - Provider issue detected"
        except Exception as e:
            return f"ERROR: {str(e)}"

if __name__ == "__main__":
    loop = EvaluationLoop(max_iter=50)
    loop.run()

