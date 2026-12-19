
from helxai.features.evaluator.core import EvaluationLoop


def main(max_iters: int = 50):
    """Run Helx continuous improvement loop."""
    loop = EvaluationLoop(max_iter=max_iters)
    loop.run()

if __name__ == "__main__":
    main()

