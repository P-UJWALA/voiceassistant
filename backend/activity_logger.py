import os
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_FILE = os.path.join(BASE_DIR, "logs.txt")


def log_activity(event: str, message: str, level: str = "INFO") -> None:
    """Append one structured log line to logs.txt."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"{timestamp} | {level.upper()} | EVENT={event} | {message}\n"

    try:
        with open(LOG_FILE, "a", encoding="utf-8") as file:
            file.write(line)
    except Exception:
        # Logging must never break runtime flows.
        pass
