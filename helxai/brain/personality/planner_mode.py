import json
from pathlib import Path

from helxai.core.config import DATA_DIR


class PlannerMode:
    def __init__(self, data_dir=None):
        base_dir = Path(data_dir) if data_dir else DATA_DIR
        base_dir.mkdir(parents=True, exist_ok=True)
        self.tasks_file = base_dir / "tasks.json"
        self.tasks = self.load_tasks()

    def load_tasks(self):
        try:
            with open(self.tasks_file, "r", encoding="utf-8") as file:
                data = json.load(file)
            return data if isinstance(data, list) else []
        except (FileNotFoundError, json.JSONDecodeError):
            return []

    def save_tasks(self):
        with open(self.tasks_file, "w", encoding="utf-8") as file:
            json.dump(self.tasks, file, indent=2)

    def respond(self, user_input):
        user_text = (user_input or "").strip().lower()
        if user_text.startswith("add task"):
            task = user_text.replace("add task", "", 1).strip()
            if task:
                self.tasks.append(task)
                self.save_tasks()
                return f"Task added: {task}"
            return "Please tell me the task."
        if "show tasks" in user_text:
            if not self.tasks:
                return "You have no tasks."
            return "Your tasks are: " + ", ".join(self.tasks)
        if user_text.startswith("remove task"):
            task = user_text.replace("remove task", "", 1).strip()
            if task in self.tasks:
                self.tasks.remove(task)
                self.save_tasks()
                return f"Task removed: {task}"
            return "Task not found."
        return "Planner Mode active. Say 'add task', 'show tasks', or 'remove task'."
