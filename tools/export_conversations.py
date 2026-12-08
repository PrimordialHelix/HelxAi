#!/usr/bin/env python3
"""
Export conversations from JSON to a readable text file.
"""

import json
from datetime import datetime
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_FILE = PROJECT_DIR / "data" / "conversations.json"


def export_conversations():
    """Export conversations to a text file."""
    if not DATA_FILE.exists():
        print("No conversations.json file found.")
        return

    try:
        with open(DATA_FILE, "r", encoding="utf-8") as file:
            conversations = json.load(file)
    except Exception as error:
        print(f"Error reading conversations.json: {error}")
        return

    if not conversations:
        print("No conversations found.")
        return

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    export_file = PROJECT_DIR / f"conversations_export_{timestamp}.txt"

    try:
        with open(export_file, "w", encoding="utf-8") as file:
            file.write("HELX AI ASSISTANT - CONVERSATION HISTORY\n")
            file.write("=" * 50 + "\n\n")

            for index, convo in enumerate(conversations, 1):
                convo_timestamp = convo.get("timestamp", "Unknown time")
                user_msg = convo.get("user", "")
                assistant_msg = convo.get("assistant", "")
                provider = convo.get("provider", "Unknown")

                file.write(f"Conversation #{index}\n")
                file.write(f"Time: {convo_timestamp}\n")
                file.write(f"Provider: {provider}\n")
                file.write("-" * 30 + "\n")
                file.write(f"You: {user_msg}\n")
                file.write(f"AI: {assistant_msg}\n")
                file.write("\n" + "=" * 50 + "\n\n")

        print(f"Successfully exported {len(conversations)} conversations to:")
        print(f"   {export_file}")
    except Exception as error:
        print(f"Error writing export file: {error}")


if __name__ == "__main__":
    export_conversations()
