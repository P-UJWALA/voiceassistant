import os
import sqlite3
from typing import Any

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
USERS_DB_PATH = os.path.join(BASE_DIR, "users.db")
AGENT_ACTIONS_DB_PATH = os.path.join(BASE_DIR, "agent_actions.db")
LOG_PATH = os.path.join(BASE_DIR, "logs.txt")


def _safe_count(connection: sqlite3.Connection, query: str) -> int:
    cursor = connection.cursor()
    cursor.execute(query)
    row = cursor.fetchone()
    return int(row[0]) if row and row[0] is not None else 0


def _has_column(connection: sqlite3.Connection, table_name: str, column_name: str) -> bool:
    cursor = connection.cursor()
    cursor.execute(f"PRAGMA table_info({table_name})")
    columns = cursor.fetchall()
    return any(column[1] == column_name for column in columns)


def get_admin_summary() -> dict[str, Any]:
    total_users = 0
    total_logins = 0
    total_assistant_actions = 0
    active_assistant_users = 0
    successful_actions = 0
    recent_actions: list[dict[str, Any]] = []

    if os.path.exists(USERS_DB_PATH):
        with sqlite3.connect(USERS_DB_PATH) as connection:
            total_users = _safe_count(connection, "SELECT COUNT(*) FROM users")

    if os.path.exists(LOG_PATH):
        with open(LOG_PATH, "r", encoding="utf-8") as file:
            for line in file:
                if "EVENT=USER_LOGIN" in line:
                    total_logins += 1

    if os.path.exists(AGENT_ACTIONS_DB_PATH):
        with sqlite3.connect(AGENT_ACTIONS_DB_PATH) as connection:
            total_assistant_actions = _safe_count(connection, "SELECT COUNT(*) FROM agent_actions")
            successful_actions = _safe_count(
                connection,
                "SELECT COUNT(*) FROM agent_actions WHERE status = 'success'",
            )

            if _has_column(connection, "agent_actions", "user_email"):
                active_assistant_users = _safe_count(
                    connection,
                    "SELECT COUNT(DISTINCT user_email) FROM agent_actions WHERE user_email IS NOT NULL AND TRIM(user_email) != ''",
                )
                query = (
                    "SELECT created_at, COALESCE(user_email, ''), selected_tool, status, user_input "
                    "FROM agent_actions ORDER BY created_at DESC LIMIT 20"
                )
            else:
                query = (
                    "SELECT created_at, '', selected_tool, status, user_input "
                    "FROM agent_actions ORDER BY created_at DESC LIMIT 20"
                )

            cursor = connection.cursor()
            cursor.execute(query)
            for created_at, user_email, selected_tool, status, user_input in cursor.fetchall():
                recent_actions.append(
                    {
                        "created_at": created_at,
                        "user_email": user_email,
                        "selected_tool": selected_tool,
                        "status": status,
                        "user_input": user_input,
                    }
                )

    return {
        "metrics": {
            "total_users": total_users,
            "total_logins": total_logins,
            "active_assistant_users": active_assistant_users,
            "total_assistant_actions": total_assistant_actions,
            "successful_actions": successful_actions,
        },
        "recent_actions": recent_actions,
    }