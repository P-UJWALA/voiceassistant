from typing import Any, Callable

from agentic.action_store import log_agent_action
from agentic.tools import (
    add_contact_tool,
    check_contact_tool,
    count_emails_tool,
    delete_email_by_subject_tool,
    delete_email_tool,
    latest_email_tool,
    list_contacts_tool,
    list_emails_tool,
    open_email_tool,
    open_gmail_tool,
    reply_email_tool,
    send_email_tool,
)

ToolFunc = Callable[[dict[str, Any]], dict[str, Any]]


class AgentMiddleware:
    def __init__(self) -> None:
        self.registry: dict[str, ToolFunc] = {
            "list_contacts": list_contacts_tool,
            "check_contact": check_contact_tool,
            "add_contact": add_contact_tool,
            "count_emails": count_emails_tool,
            "latest_email": latest_email_tool,
            "list_emails": list_emails_tool,
            "open_gmail": open_gmail_tool,
            "open_email": open_email_tool,
            "send_email": send_email_tool,
            "delete_email": delete_email_tool,
            "delete_email_by_subject": delete_email_by_subject_tool,
            "reply_email": reply_email_tool,
        }

    def _parse_key_value_payload(self, body: str) -> dict[str, Any]:
        payload: dict[str, Any] = {}
        for part in body.split(";"):
            if "=" not in part:
                continue
            key, value = part.split("=", 1)
            payload[key.strip().lower()] = value.strip()
        return payload

    def _parse_message(self, message: str) -> tuple[str, dict[str, Any]]:
        raw = message.strip()
        lower = raw.lower()

        if lower in {"list contacts", "show contacts", "all contacts"}:
            return "list_contacts", {}

        if lower.startswith("check contact"):
            name = raw[len("check contact"):].strip(" :")
            return "check_contact", {"name": name}

        if lower.startswith("add contact"):
            body = raw[len("add contact"):].strip(" :")
            return "add_contact", self._parse_key_value_payload(body)

        if lower in {"email count", "count emails", "how many emails"}:
            return "count_emails", {}

        if lower in {"latest email", "read latest email", "check latest email"}:
            return "latest_email", {}

        if lower.startswith("list emails"):
            body = raw[len("list emails"):].strip(" :")
            payload = self._parse_key_value_payload(body)
            return "list_emails", payload

        if lower in {"open gmail", "show gmail"}:
            return "open_gmail", {}

        if lower.startswith("open email"):
            body = raw[len("open email"):].strip(" :")
            payload = self._parse_key_value_payload(body)
            return "open_email", payload

        if lower.startswith("send email"):
            body = raw[len("send email"):].strip(" :")
            payload = self._parse_key_value_payload(body)
            return "send_email", payload

        if lower.startswith("delete email subject"):
            subject = raw[len("delete email subject"):].strip(" :=")
            return "delete_email_by_subject", {"subject": subject}

        if lower.startswith("delete email"):
            body = raw[len("delete email"):].strip(" :")
            payload = self._parse_key_value_payload(body)
            return "delete_email", payload

        if lower.startswith("reply email"):
            body = raw[len("reply email"):].strip(" :")
            payload = self._parse_key_value_payload(body)
            return "reply_email", payload

        return "unknown", {}

    def execute(self, user_input: str, user_email: str | None = None) -> dict[str, Any]:
        tool_name, payload = self._parse_message(user_input)

        if tool_name not in self.registry:
            result = {
                "success": False,
                "error": "No tool matched this request",
                "hints": [
                    "list contacts",
                    "check contact <name>",
                    "add contact name=<name>; phone=<phone>; telegram=<id>",
                    "count emails",
                    "latest email",
                    "list emails max_results=<number>",
                    "open gmail",
                    "open email id=<gmail_message_id>",
                    "send email to=<address>; subject=<subject>; body=<message>",
                    "delete email id=<gmail_message_id>",
                ],
            }
            log_agent_action(
                user_email=user_email,
                user_input=user_input,
                selected_tool="unknown",
                tool_payload=payload,
                tool_result=result,
                status="no_match",
            )
            return {
                "selected_tool": "unknown",
                "payload": payload,
                "result": result,
            }

        tool = self.registry[tool_name]
        result = tool(payload)
        status = "success" if result.get("success") else "failed"

        log_agent_action(
            user_email=user_email,
            user_input=user_input,
            selected_tool=tool_name,
            tool_payload=payload,
            tool_result=result,
            status=status,
        )

        return {
            "selected_tool": tool_name,
            "payload": payload,
            "result": result,
        }
