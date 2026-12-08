import ast
import importlib.util
import sys
from pathlib import Path
from typing import Dict, List


class ProjectDebugger:
    def __init__(self, project_dir: Path):
        self.project_dir = Path(project_dir)

    def _python_files(self) -> List[Path]:
        files = []
        for path in self.project_dir.rglob("*.py"):
            if "__pycache__" in path.parts:
                continue
            files.append(path)
        return sorted(files)

    def _collect_imports(self, path: Path) -> List[str]:
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except (OSError, SyntaxError, UnicodeDecodeError):
            return []

        imports = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.extend(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.append(node.module.split(".")[0])
        return sorted(set(imports))

    def _is_missing_dependency(self, module_name: str) -> bool:
        if module_name in sys.stdlib_module_names:
            return False
        if module_name in {"app", "brain", "memory", "personality", "ai_providers", "config", "usage_tracker"}:
            return False
        if (self.project_dir / f"{module_name}.py").exists():
            return False
        if any(path.name == f"{module_name}.py" for path in self.project_dir.rglob(f"{module_name}.py")):
            return False
        if any(path.name == module_name for path in self.project_dir.rglob(module_name)):
            return False
        return importlib.util.find_spec(module_name) is None

    def analyze_project(self) -> Dict:
        warnings: List[str] = []
        files = self._python_files()
        missing_dependencies = set()
        syntax_errors = []

        for path in files:
            try:
                ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            except SyntaxError as error:
                syntax_errors.append(f"{path.relative_to(self.project_dir)}:{error.lineno} {error.msg}")
                continue
            except UnicodeDecodeError:
                warnings.append(f"Skipped unreadable file: {path.relative_to(self.project_dir)}")
                continue

            for module_name in self._collect_imports(path):
                if self._is_missing_dependency(module_name):
                    missing_dependencies.add(module_name)

        return {
            "file_count": len(files),
            "syntax_errors": syntax_errors,
            "missing_dependencies": sorted(missing_dependencies),
            "warnings": warnings,
        }

    def format_report(self) -> str:
        report = self.analyze_project()
        lines = [
            "Project debug report:",
            f"- Python files scanned: {report['file_count']}",
            f"- Syntax errors: {len(report['syntax_errors'])}",
            f"- Missing dependencies: {len(report['missing_dependencies'])}",
            f"- Warnings: {len(report['warnings'])}",
        ]

        if report["syntax_errors"]:
            lines.append("Syntax issues:")
            lines.extend(f"- {item}" for item in report["syntax_errors"][:8])

        if report["missing_dependencies"]:
            lines.append("Missing dependencies:")
            lines.extend(f"- {item}" for item in report["missing_dependencies"][:8])

        if report["warnings"]:
            lines.append("Warnings:")
            lines.extend(f"- {item}" for item in report["warnings"][:8])

        if not report["syntax_errors"] and not report["missing_dependencies"]:
            lines.append("No obvious syntax or missing dependency issues were found.")

        return "\n".join(lines)

    def explain_project(self) -> str:
        interesting_dirs = ["app", "config", "memory", "tools", "ui", "data", "LogCon"]
        present = [name for name in interesting_dirs if (self.project_dir / name).exists()]
        return (
            "HelxAI project overview:\n"
            + "\n".join(f"- {name}/" for name in present)
            + "\n- app/ contains the assistant logic, providers, routing, and memory integration."
            + "\n- memory/ stores long-term user memory and restrictions."
            + "\n- LogCon/ stores separate conversation files."
            + "\n- config/ stores persistent personality configuration."
        )
