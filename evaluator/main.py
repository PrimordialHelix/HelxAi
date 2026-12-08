import json
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from evaluator.core import EvaluationLoop

def main(max_iters: int = 50):
    """Run Helx continuous improvement loop."""
    loop = EvaluationLoop(max_iter=max_iters)
    loop.run()

if __name__ == "__main__":
    main()

