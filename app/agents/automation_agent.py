#!/usr/bin/env python3
\"\"\"Secure automation agent for HELX - strict whitelist only.\"\"\"

import os
import subprocess
import platform
import re
from typing import Dict, Optional
from pathlib import Path

class AutomationAgent:
    """Secure agent for launching approved applications only."""
    
    # Strict whitelist - NO arbitrary execution
    APP_WHITELIST = {
        'chrome': {'win': 'chrome', 'mac': 'Google Chrome', 'linux': 'google-chrome'},
        'vscode': {'win': 'code', 'mac': 'code', 'linux': 'code'},
        'notepad': {'win': 'notepad', 'mac': None, 'linux': None},
        'calculator': {'win': 'calc', 'mac': 'Calculator', 'linux': 'gnome-calculator'}
    }
    
    def __init__(self):
        self.system = platform.system().lower()
    
    def execute(self, command: str) -> Dict[str, str]:
        """Parse and execute whitelisted command."""
        intent = self._parse_intent(command)
        if not intent:
            return {"success": False, "response": "Unknown command. Supported: open chrome, open vscode, open notepad."}
        
        app_name = intent['app']
        if app_name not in self.APP_WHITELIST:
            return {"success": False, "response": f"App '{app_name}' not whitelisted."}
        
        cmd = self.APP_WHITELIST[app_name].get(self.system)
        if not cmd:
            return {"success": False, "response": f"'{app_name}' not available on {self.system}."}
        
        try:
            # Safe Popen - no shell=True
            subprocess.Popen([cmd], shell=False)
            return {
                "success": True, 
                "response": f"✅ Launched {app_name} on {self.system}.",
                "action": f"open_{app_name}",
                "cmd": cmd
            }
        except FileNotFoundError:
            return {"success": False, "response": f"{app_name} not found/installed."}
        except Exception as e:
            return {"success": False, "response": f"Launch failed: {str(e)}"}
    
    def _parse_intent(self, text: str) -> Optional[Dict[str, str]]:
        patterns = [
            r'(?:open|launch|start)\s+(chrome|google chrome)',
            r'(?:open|launch|start)\s+(vscode|code|visual studio code)',
            r'(?:open|launch|start)\s+(notepad|notepad\+\+?)',
            r'(?:open|launch|start)\s+calculator'
        ]
        lowered = text.lower()
        for pattern in patterns:
            match = re.search(pattern, lowered)
            if match:
                app = match.group(1)
                return {"intent": "open_app", "app": app}
        return None

# Test
if __name__ == "__main__":
    agent = AutomationAgent()
    print(agent.execute("open chrome"))
    print(agent.execute("open vscode"))

