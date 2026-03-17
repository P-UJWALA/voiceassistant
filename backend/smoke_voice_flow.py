from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, cast

import assistant_service as svc_module
from assistant_service import AssistantService


@dataclass
class CaseResult:
    name: str
    passed: bool
    detail: str


class FakeMiddleware:
    def execute(self, message: str, user_email: str | None = None) -> dict[str, Any]:
        normalized = message.lower().strip()
        if normalized.startswith("list contacts"):
            return {
                "selected_tool": "list_contacts",
                "result": {"count": 2, "contacts": ["rahul", "sita"]},
            }
        return {
            "selected_tool": "unknown",
            "result": {"error": "No fake middleware route"},
        }


def run_voice_case(
    *,
    name: str,
    utterances: list[str | None],
    setup: Callable[[], None] | None = None,
    expected_action: str,
    expected_contains: str,
) -> CaseResult:
    spoken: list[str] = []
    queue = list(utterances)

    def fake_listen_voice(timeout: int = 5, phrase_time_limit: int = 6) -> str | None:
        if not queue:
            return None
        return queue.pop(0)

    def fake_voice_speak(text: str) -> None:
        spoken.append(text)

    original_listen = svc_module.listen_voice
    original_speak = svc_module.voice_speak
    original_find_contact = svc_module.find_contact
    original_send_telegram = svc_module.send_telegram_message
    original_send_whatsapp = svc_module.send_whatsapp_message
    original_send_email = svc_module.send_email
    original_load_pin = svc_module.load_user_voice_pin

    try:
        svc_module.listen_voice = fake_listen_voice
        svc_module.voice_speak = fake_voice_speak
        svc_module.find_contact = lambda _name: {"name": "rahul", "phone": "+911234567890", "telegram": "123456"}
        svc_module.send_telegram_message = lambda _message, chat_id=None: bool(chat_id or True)
        svc_module.send_whatsapp_message = lambda _phone, _message: True
        svc_module.send_email = lambda _to, _subject, _body: True
        svc_module.load_user_voice_pin = lambda _email: "1234"

        if setup:
            setup()

        service = AssistantService(cast(Any, FakeMiddleware()))
        response = service.process_voice_turn(user_email="student@example.com")

        action_ok = response.get("current_action") == expected_action
        message_blob = "\n".join(item.get("text", "") for item in response.get("messages", []))
        text_ok = expected_contains.lower() in message_blob.lower()

        if action_ok and text_ok:
            return CaseResult(name=name, passed=True, detail="ok")

        return CaseResult(
            name=name,
            passed=False,
            detail=(
                f"Expected action '{expected_action}' and text containing '{expected_contains}', "
                f"got action '{response.get('current_action')}'"
            ),
        )
    finally:
        svc_module.listen_voice = original_listen
        svc_module.voice_speak = original_speak
        svc_module.find_contact = original_find_contact
        svc_module.send_telegram_message = original_send_telegram
        svc_module.send_whatsapp_message = original_send_whatsapp
        svc_module.send_email = original_send_email
        svc_module.load_user_voice_pin = original_load_pin


def main() -> int:
    cases = [
        run_voice_case(
            name="direct time command",
            utterances=["what time is it"],
            expected_action="Reported time",
            expected_contains="The time is",
        ),
        run_voice_case(
            name="wake plus telegram flow",
            utterances=["hello assistant", "send telegram", "rahul", "hello from test", "yes", "one two three four"],
            expected_action="Telegram sent",
            expected_contains="Telegram message sent",
        ),
        run_voice_case(
            name="multilingual telegram flow",
            utterances=["hello assistant", "telegram bhejo", "rahul", "namaste test message", "haan", "one two three four"],
            expected_action="Telegram sent",
            expected_contains="Telegram message sent",
        ),
        run_voice_case(
            name="wake plus secure email flow",
            utterances=[
                "hello assistant",
                "send email",
                "alice at gmail dot com",
                "voice test subject",
                "hello this is voice test",
                "yes",
                "one two three four",
            ],
            expected_action="Secure email sent",
            expected_contains="Email sent securely",
        ),
    ]

    failures = [case for case in cases if not case.passed]

    for case in cases:
        status = "PASS" if case.passed else "FAIL"
        print(f"[{status}] {case.name}: {case.detail}")

    if failures:
        print(f"\n{len(failures)} case(s) failed")
        return 1

    print("\nAll voice smoke cases passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
