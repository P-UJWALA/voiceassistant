import datetime
import os
import re
import sqlite3
import webbrowser
from typing import Any

from activity_logger import log_activity
from agentic.action_store import log_agent_action
from agentic.middleware import AgentMiddleware
from contact_service import find_contact
from gmail_service import send_email
from security_voice_module import _extract_pin_digits, listen_voice, speak as voice_speak
from telegram_service import send_telegram_message
from whatsapp_service import send_whatsapp_message

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
USERS_DB_PATH = os.path.join(BASE_DIR, "users.db")

WAKE_WORDS = (
    "hello assistant",
    "hey assistant",
)

PIN_PROTECTED_FLOWS = {
    "send_email",
    "send_whatsapp",
    "send_telegram",
    "send_telegram_default",
    "delete_email",
    "reply_email",
    "broadcast_welcome",
}

AFFIRMATIVE_WORDS = {
    "yes",
    "y",
    "confirm",
    "send",
    "okay",
    "ok",
    "haan",
    "han",
    "ha",
    "ji haan",
}

NEGATIVE_WORDS = {
    "no",
    "n",
    "cancel",
    "stop",
    "nahin",
    "nahi",
    "na",
    "mat",
}


def build_message(role: str, text: str, kind: str = "text") -> dict[str, Any]:
    return {
        "role": role,
        "text": text,
        "kind": kind,
    }


def spoken_to_email(text: str) -> str:
    cleaned = text.strip().lower()
    cleaned = cleaned.replace(" at the rate ", "@")
    cleaned = cleaned.replace(" at ", "@")
    cleaned = cleaned.replace(" dot ", ".")
    cleaned = cleaned.replace(" underscore ", "_")
    cleaned = cleaned.replace(" hyphen ", "-")
    cleaned = cleaned.replace(" ", "")
    return cleaned


def is_valid_email(value: str) -> bool:
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value))


def detect_command(message: str) -> str:
    lower = message.lower().strip()

    if (
        re.search(r"\bhello\b", lower)
        or re.search(r"\bhi\b", lower)
        or "hey assistant" in lower
        or "namaste" in lower
    ):
        return "hello"
    if any(phrase in lower for phrase in ("how many emails", "email count", "count emails", "number of emails", "kitne email", "email kitne")):
        return "count_email"
    if any(phrase in lower for phrase in ("latest email", "read latest email", "check latest email", "aakhri email", "last email")):
        return "latest_email"
    if any(phrase in lower for phrase in ("list emails", "recent emails", "show emails", "read email", "check email", "emails dikhao", "email dikhao")):
        return "list_emails"
    if any(phrase in lower for phrase in ("list contacts", "show contacts", "all contacts", "contacts dikhao", "contact list")):
        return "list_contacts"
    if lower.startswith("check contact") or "find contact" in lower or "search contact" in lower or "contact check" in lower:
        return "check_contact"
    if any(phrase in lower for phrase in ("add contact", "new contact", "save contact", "contact add")):
        return "add_contact"
    if any(phrase in lower for phrase in ("send email", "compose email", "compose mail", "email bhejo", "mail bhejo")):
        return "send_email"
    if any(phrase in lower for phrase in ("send whatsapp", "whatsapp message", "whatsapp bhejo", "whatsapp message bhejo")):
        return "send_whatsapp"
    if any(phrase in lower for phrase in ("send telegram", "telegram message", "send a message in telegram", "message in telegram", "telegram bhejo")):
        return "send_telegram"
    if any(phrase in lower for phrase in ("delete email", "trash email", "remove email", "email delete")):
        return "delete_email"
    if any(phrase in lower for phrase in ("reply email", "reply to email", "reply to", "email ka reply", "reply bhejo")):
        return "reply_email"
    if any(phrase in lower for phrase in ("welcome to both", "send welcome message", "send message to both", "send welcome to both")):
        return "broadcast_welcome"
    if any(phrase in lower for phrase in ("open gmail", "show gmail", "gmail kholo")):
        return "open_gmail"
    if "open google" in lower or "google kholo" in lower:
        return "open_google"
    if any(phrase in lower for phrase in ("what time", "tell time", "current time", "samay", "time batao")):
        return "time"
    if any(phrase in lower for phrase in ("sleep", "stop assistant", "quit", "exit")):
        return "sleep"

    return "unknown"


def is_affirmative(text: str) -> bool:
    lowered = text.lower().strip()
    return any(word in lowered for word in AFFIRMATIVE_WORDS)


def is_negative(text: str) -> bool:
    lowered = text.lower().strip()
    return any(word in lowered for word in NEGATIVE_WORDS)


def should_use_default_telegram_target(message: str) -> bool:
    lower = message.lower().strip()
    generic_phrases = (
        "send a message in telegram",
        "send message in telegram",
        "message in telegram",
        "send telegram message",
    )
    return any(phrase in lower for phrase in generic_phrases) and " to " not in lower


def extract_contact_name(message: str) -> str:
    lower = message.lower().strip()
    for prefix in ("check contact", "find contact", "search contact", "send whatsapp to", "send telegram to"):
        if lower.startswith(prefix):
            return message[len(prefix):].strip(" :")
    return ""


def summarize_tool_response(response: dict[str, Any]) -> str:
    selected_tool = response.get("selected_tool", "unknown")
    result = response.get("result", {})

    if selected_tool == "unknown":
        return result.get("error", "I did not understand that command.")

    if selected_tool == "list_contacts":
        contacts = result.get("contacts", [])
        if not contacts:
            return "No contacts are saved yet."
        return f"You have {result.get('count', 0)} saved contacts: {', '.join(contacts)}."

    if selected_tool == "check_contact":
        if not result.get("exists"):
            return f"Contact {result.get('name', 'that contact')} was not found."
        contact = result.get("contact", {})
        telegram = contact.get("telegram") or "not set"
        return (
            f"Contact {contact.get('name', 'unknown')} exists. "
            f"Phone: {contact.get('phone', 'not set')}. Telegram: {telegram}."
        )

    if selected_tool == "add_contact":
        contact = result.get("contact", {})
        telegram = contact.get("telegram") or "not set"
        return (
            f"Saved contact {contact.get('name', 'unknown')} with phone {contact.get('phone', '')} "
            f"and telegram {telegram}."
        )

    if selected_tool == "count_emails":
        return f"You have {result.get('count', 0)} emails in your inbox."

    if selected_tool == "latest_email":
        email = result.get("email")
        if email:
            return f"Your latest email is from {email.get('sender', 'unknown')} with subject {email.get('subject', 'no subject')}."
        return result.get("message", "No emails found.")

    if selected_tool == "list_emails":
        emails = result.get("emails", [])
        if not emails:
            return "No recent emails found."
        lines = [f"{index + 1}. {email.get('sender', 'unknown')} | {email.get('subject', 'no subject')}" for index, email in enumerate(emails)]
        return "Recent emails:\n" + "\n".join(lines)

    if selected_tool == "open_gmail":
        return "Opened Gmail in your browser."

    if selected_tool == "open_email":
        return f"Opened email {result.get('id', '')} in your browser."

    if selected_tool == "delete_email_by_subject":
        if result.get("success"):
            return f"Email with subject '{result.get('subject', '')}' moved to trash."
        return result.get("error", "Could not delete email.")

    if selected_tool == "reply_email":
        if result.get("success"):
            return f"Reply sent to email with subject '{result.get('subject', '')}'."
        return result.get("error", "Could not send reply.")

    if selected_tool == "delete_email":
        return f"Moved email {result.get('id', '')} to trash."

    if selected_tool == "send_email":
        email = result.get("email", {})
        return f"Email sent to {email.get('to', 'the recipient')} with subject {email.get('subject', 'no subject')}."

    return result.get("message", "Action completed.")


def unknown_command_prompt() -> str:
    return (
        "I did not understand that command. Please try again. "
        "You can say: count emails, latest email, list contacts, send email, "
        "send whatsapp, send telegram, delete email, or reply email. "
        "What do you want to do next?"
    )


def load_user_voice_pin(user_email: str) -> str:
    default_pin = os.getenv("VOICE_PIN", "").strip()
    if not os.path.exists(USERS_DB_PATH):
        return default_pin

    with sqlite3.connect(USERS_DB_PATH) as connection:
        cursor = connection.cursor()
        try:
            cursor.execute("SELECT voice_pin FROM users WHERE email = ?", (user_email,))
            row = cursor.fetchone()
        except sqlite3.OperationalError:
            row = None

    if row and row[0]:
        return str(row[0]).strip()
    return default_pin


class AssistantService:
    def __init__(self, middleware: AgentMiddleware | None = None) -> None:
        self.middleware = middleware or AgentMiddleware()

    def _listen_with_reprompt(
        self,
        *,
        attempts: int,
        timeout: int,
        phrase_time_limit: int,
        retry_prompt: str,
        final_prompt: str,
        transcript: list[dict[str, Any]] | None = None,
    ) -> str | None:
        for attempt in range(attempts):
            heard = listen_voice(timeout=timeout, phrase_time_limit=phrase_time_limit)
            if heard is not None:
                if transcript is not None:
                    transcript.append(build_message("user", heard, kind="transcript"))
                return heard

            if attempt < attempts - 1:
                voice_speak(retry_prompt)
                if transcript is not None:
                    transcript.append(build_message("assistant", retry_prompt))

        voice_speak(final_prompt)
        if transcript is not None:
            transcript.append(build_message("assistant", final_prompt))
        return None

    def process_message(
        self,
        *,
        message: str,
        user_email: str,
        pending_flow: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        cleaned_message = message.strip()
        if not cleaned_message:
            return {
                "messages": [build_message("assistant", "I could not catch that. Please say or type a command. What do you want to do next?")],
                "pending_flow": pending_flow,
                "current_action": "Waiting for command",
            }

        if pending_flow:
            return self._continue_flow(cleaned_message, user_email, pending_flow)

        command = detect_command(cleaned_message)

        if command == "hello":
            return {
                "messages": [build_message("assistant", "Hello. I am ready. You can ask about emails, contacts, WhatsApp, Telegram, or secure email sending.")],
                "pending_flow": None,
                "current_action": "Assistant ready",
            }

        if command == "time":
            now = datetime.datetime.now().strftime("%I:%M %p")
            return {
                "messages": [build_message("assistant", f"The time is {now}.")],
                "pending_flow": None,
                "current_action": "Reported time",
            }

        if command == "sleep":
            return {
                "messages": [build_message("assistant", "Going back to standby mode. Say hello assistant when you need me again.")],
                "pending_flow": None,
                "current_action": "Standby",
            }

        if command == "open_google":
            webbrowser.open("https://google.com")
            log_activity("ASSISTANT_ACTION", f"user={user_email} action=open_google")
            return {
                "messages": [build_message("assistant", "Opened Google in your browser.")],
                "pending_flow": None,
                "current_action": "Opened Google",
            }

        if command in {"count_email", "latest_email", "list_emails", "list_contacts", "open_gmail"}:
            action_input = {
                "count_email": "count emails",
                "latest_email": "latest email",
                "list_emails": "list emails max_results=5",
                "list_contacts": "list contacts",
                "open_gmail": "open gmail",
            }[command]
            response = self.middleware.execute(action_input, user_email=user_email)
            return {
                "messages": [build_message("assistant", summarize_tool_response(response))],
                "pending_flow": None,
                "current_action": response.get("selected_tool", command),
                "selected_tool": response.get("selected_tool"),
            }

        if command == "check_contact":
            name = extract_contact_name(cleaned_message)
            if name:
                response = self.middleware.execute(f"check contact {name}", user_email=user_email)
                return {
                    "messages": [build_message("assistant", summarize_tool_response(response))],
                    "pending_flow": None,
                    "current_action": response.get("selected_tool", command),
                    "selected_tool": response.get("selected_tool"),
                }

            return {
                "messages": [build_message("assistant", "Which contact should I check?")],
                "pending_flow": {"type": "check_contact", "step": "name"},
                "current_action": "Waiting for contact name",
            }

        if command == "add_contact":
            return {
                "messages": [build_message("assistant", "What is the contact name?")],
                "pending_flow": {"type": "add_contact", "step": "name", "data": {}},
                "current_action": "Adding contact",
            }

        if command == "send_email":
            return {
                "messages": [build_message("assistant", "Who should I send the email to? Type the email address.")],
                "pending_flow": {"type": "send_email", "step": "recipient", "data": {}},
                "current_action": "Preparing secure email",
            }

        if command == "send_whatsapp":
            return {
                "messages": [build_message("assistant", "Which contact should receive the WhatsApp message?")],
                "pending_flow": {"type": "send_whatsapp", "step": "contact", "data": {}},
                "current_action": "Preparing WhatsApp message",
            }

        if command == "send_telegram":
            if should_use_default_telegram_target(cleaned_message):
                return {
                    "messages": [build_message("assistant", "What message should I send on Telegram?")],
                    "pending_flow": {"type": "send_telegram_default", "step": "message", "data": {}},
                    "current_action": "Preparing Telegram message",
                }
            return {
                "messages": [build_message("assistant", "Which contact should receive the Telegram message?")],
                "pending_flow": {"type": "send_telegram", "step": "contact", "data": {}},
                "current_action": "Preparing Telegram message",
            }

        if command == "delete_email":
            return {
                "messages": [build_message("assistant", "What is the subject of the email you want to delete?")],
                "pending_flow": {"type": "delete_email", "step": "subject", "data": {}},
                "current_action": "Deleting email",
            }

        if command == "reply_email":
            return {
                "messages": [build_message("assistant", "What is the subject of the email you want to reply to?")],
                "pending_flow": {"type": "reply_email", "step": "subject", "data": {}},
                "current_action": "Replying to email",
            }

        if command == "broadcast_welcome":
            return {
                "messages": [build_message("assistant", "Which contact should receive the welcome message on both platforms?")],
                "pending_flow": {"type": "broadcast_welcome", "step": "contact", "data": {}},
                "current_action": "Preparing welcome broadcast",
            }

        if command == "unknown":
            return {
                "messages": [build_message("assistant", unknown_command_prompt())],
                "pending_flow": None,
                "current_action": "Waiting for command",
                "selected_tool": "unknown",
            }

        response = self.middleware.execute(cleaned_message, user_email=user_email)
        return {
            "messages": [build_message("assistant", summarize_tool_response(response))],
            "pending_flow": None,
            "current_action": response.get("selected_tool", "unknown"),
            "selected_tool": response.get("selected_tool"),
        }

    def process_voice_turn(self, *, user_email: str) -> dict[str, Any]:
        transcript: list[dict[str, Any]] = []

        first_utterance = self._listen_with_reprompt(
            attempts=3,
            timeout=8,
            phrase_time_limit=6,
            retry_prompt="I could not hear you clearly. Please say your command again.",
            final_prompt="I still could not understand. Please try again. What do you want to do next?",
            transcript=transcript,
        )
        if first_utterance is None:
            return {
                "messages": transcript,
                "pending_flow": None,
                "current_action": "Waiting for command",
            }

        wake_detected = any(phrase in first_utterance for phrase in WAKE_WORDS)
        if wake_detected:
            voice_speak("I am listening. What can I do for you?")
            transcript.append(build_message("assistant", "I am listening. What can I do for you?"))

            command = self._listen_with_reprompt(
                attempts=3,
                timeout=8,
                phrase_time_limit=8,
                retry_prompt="I could not hear your command clearly. Please say it again.",
                final_prompt="I still could not catch your command. Please try again. What do you want to do next?",
                transcript=transcript,
            )
            if command is None:
                return {
                    "messages": transcript,
                    "pending_flow": None,
                    "current_action": "Waiting for command",
                }
        else:
            command = first_utterance
            transcript.append(
                build_message(
                    "assistant",
                    "Wake phrase was not detected, so I used your first speech as the command.",
                )
            )

        if detect_command(command) == "send_email":
            return self._run_voice_email_flow(user_email=user_email, transcript=transcript)

        response = self.process_message(message=command, user_email=user_email, pending_flow=None)
        response = self._continue_voice_pending_flow(
            user_email=user_email,
            initial_response=response,
            transcript=transcript,
        )
        return response

    def _continue_voice_pending_flow(
        self,
        *,
        user_email: str,
        initial_response: dict[str, Any],
        transcript: list[dict[str, Any]],
    ) -> dict[str, Any]:
        response = initial_response
        turns = 0

        while True:
            for item in response.get("messages", []):
                transcript.append(item)
                if item.get("role") == "assistant":
                    voice_speak(item.get("text", ""))

            pending_flow = response.get("pending_flow")
            if not pending_flow:
                break

            if pending_flow.get("step") == "pin" and pending_flow.get("type") in PIN_PROTECTED_FLOWS:
                response = self.verify_email_pin_by_voice(
                    user_email=user_email,
                    pending_flow=pending_flow,
                )
                continue

            turns += 1
            if turns > 8:
                response = {
                    "messages": [build_message("assistant", "Voice flow timed out. Please start again.")],
                    "pending_flow": None,
                    "current_action": "Flow timeout",
                }
                continue

            next_message = self._listen_with_reprompt(
                attempts=3,
                timeout=8,
                phrase_time_limit=10,
                retry_prompt="I could not hear that clearly. Please say it again.",
                final_prompt="I still could not catch that. Cancelling this voice flow.",
                transcript=transcript,
            )
            if next_message is None:
                return {
                    "messages": transcript,
                    "pending_flow": None,
                    "current_action": "Flow cancelled",
                }

            response = self.process_message(
                message=next_message,
                user_email=user_email,
                pending_flow=pending_flow,
            )

        response["messages"] = transcript
        return response

    def verify_email_pin_by_voice(self, *, user_email: str, pending_flow: dict[str, Any] | None) -> dict[str, Any]:
        if (
            not pending_flow
            or pending_flow.get("step") != "pin"
            or pending_flow.get("type") not in PIN_PROTECTED_FLOWS
        ):
            return {
                "messages": [build_message("assistant", "There is no sensitive action waiting for voice verification.")],
                "pending_flow": pending_flow,
                "current_action": "No secure action pending",
            }

        expected_pin = load_user_voice_pin(user_email)
        if not re.fullmatch(r"\d{4}", expected_pin):
            return {
                "messages": [build_message("assistant", "Voice PIN is not configured. Set a 4 digit PIN in your profile first.")],
                "pending_flow": pending_flow,
                "current_action": "Voice PIN missing",
            }

        messages = [build_message("assistant", "Please say your 4 digit voice PIN now.")]
        voice_speak("Please say your 4 digit voice PIN now.")

        for _ in range(3):
            entered_raw = listen_voice(timeout=8, phrase_time_limit=8)
            if entered_raw is None:
                messages.append(build_message("assistant", "I could not hear the PIN. Please try again."))
                voice_speak("I could not hear the PIN. Please try again.")
                continue

            messages.append(build_message("user", entered_raw, kind="transcript"))
            entered_pin = _extract_pin_digits(entered_raw)
            if not re.fullmatch(r"\d{4}", entered_pin):
                messages.append(build_message("assistant", "PIN should be 4 digits. Please try again."))
                voice_speak("PIN should be 4 digits. Please try again.")
                continue

            if entered_pin != expected_pin:
                messages.append(build_message("assistant", "Invalid PIN. Please try again."))
                voice_speak("Invalid PIN. Please try again.")
                log_activity("FAILED_PIN_ATTEMPT", f"email={user_email} reason=invalid_pin", "WARNING")
                continue

            action_response = self._execute_pin_protected_action(
                flow_type=pending_flow.get("type", ""),
                data=pending_flow.get("data", {}),
                user_email=user_email,
            )
            messages.append(build_message("assistant", action_response["message"]))
            voice_speak(action_response["message"])
            return {
                "messages": messages,
                "pending_flow": None,
                "current_action": action_response["current_action"],
                "selected_tool": action_response.get("selected_tool"),
            }

        log_activity("FAILED_PIN_ATTEMPT", f"email={user_email} reason=max_retries", "WARNING")
        messages.append(build_message("assistant", "Voice verification failed. The email was not sent."))
        voice_speak("Voice verification failed. The email was not sent.")
        return {
            "messages": messages,
            "pending_flow": None,
            "current_action": "Secure email cancelled",
        }

    def _execute_pin_protected_action(self, *, flow_type: str, data: dict[str, Any], user_email: str) -> dict[str, Any]:
        if flow_type == "send_email":
            send_email(data["to"], data["subject"], data["body"])
            result = {
                "success": True,
                "message": "email sent securely",
                "email": {
                    "to": data["to"],
                    "subject": data["subject"],
                },
            }
            log_agent_action(
                user_email=user_email,
                user_input=f"secure send email to={data['to']}; subject={data['subject']}",
                selected_tool="send_email_secure",
                tool_payload=data,
                tool_result=result,
                status="success",
            )
            log_activity("EMAIL_SENT", f"email={user_email} to={data['to']} mode=voice_pin")
            return {
                "message": f"Email sent securely to {data['to']} with subject {data['subject']}",
                "current_action": "Secure email sent",
                "selected_tool": "send_email_secure",
            }

        if flow_type == "send_whatsapp":
            success = send_whatsapp_message(data["phone"], data["message"])
            if not success:
                return {
                    "message": "WhatsApp send failed. Please check browser login and phone format.",
                    "current_action": "WhatsApp send failed",
                    "selected_tool": "send_whatsapp",
                }
            result = {
                "success": True,
                "message": "whatsapp message sent",
                "contact": data["contact_name"],
            }
            log_agent_action(
                user_email=user_email,
                user_input=f"send whatsapp to {data['contact_name']}",
                selected_tool="send_whatsapp",
                tool_payload={"contact": data["contact_name"], "message": data["message"]},
                tool_result=result,
                status="success",
            )
            return {
                "message": f"WhatsApp message sent to {data['contact_name']}.",
                "current_action": "WhatsApp sent",
                "selected_tool": "send_whatsapp",
            }

        if flow_type == "send_telegram":
            success = send_telegram_message(data["message"], chat_id=data["chat_id"])
            if not success:
                return {
                    "message": "Telegram send failed. Check the bot token and chat ID configuration.",
                    "current_action": "Telegram send failed",
                    "selected_tool": "send_telegram",
                }
            result = {
                "success": True,
                "message": "telegram message sent",
                "contact": data["contact_name"],
                "chat_id": data["chat_id"],
            }
            log_agent_action(
                user_email=user_email,
                user_input=f"send telegram to {data['contact_name']}",
                selected_tool="send_telegram",
                tool_payload={
                    "contact": data["contact_name"],
                    "message": data["message"],
                    "chat_id": data["chat_id"],
                },
                tool_result=result,
                status="success",
            )
            return {
                "message": f"Telegram message sent to {data['contact_name']} using chat ID {data['chat_id']}.",
                "current_action": "Telegram sent",
                "selected_tool": "send_telegram",
            }

        if flow_type == "send_telegram_default":
            success = send_telegram_message(data["message"], chat_id=None)
            if not success:
                return {
                    "message": "Telegram send failed. Check TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in your environment.",
                    "current_action": "Telegram send failed",
                    "selected_tool": "send_telegram_default",
                }
            result = {
                "success": True,
                "message": "telegram message sent to default chat",
            }
            log_agent_action(
                user_email=user_email,
                user_input="send a message in telegram",
                selected_tool="send_telegram_default",
                tool_payload={"message": data["message"]},
                tool_result=result,
                status="success",
            )
            return {
                "message": "Telegram message sent to the saved bot chat.",
                "current_action": "Telegram sent",
                "selected_tool": "send_telegram_default",
            }

        if flow_type == "delete_email":
            response = self.middleware.execute(f"delete email subject: {data['subject']}", user_email=user_email)
            return {
                "message": summarize_tool_response(response),
                "current_action": "Email deleted",
                "selected_tool": "delete_email_by_subject",
            }

        if flow_type == "reply_email":
            response = self.middleware.execute(
                f"reply email subject={data['subject']}; body={data['body']}",
                user_email=user_email,
            )
            return {
                "message": summarize_tool_response(response),
                "current_action": "Reply sent",
                "selected_tool": "reply_email",
            }

        if flow_type == "broadcast_welcome":
            contact = find_contact(data["contact_name"])
            if not contact:
                return {
                    "message": f"Contact {data['contact_name']} was not found.",
                    "current_action": "Broadcast failed",
                    "selected_tool": "broadcast_welcome",
                }

            welcome_message = "Welcome to Voice Assistant. This is a confirmation note from the assistant."
            whatsapp_ok = bool(contact.get("phone"))
            if whatsapp_ok:
                whatsapp_ok = send_whatsapp_message(contact["phone"], welcome_message)
            telegram_ok = send_telegram_message(welcome_message, chat_id=contact.get("telegram", ""))
            result = {
                "success": whatsapp_ok or telegram_ok,
                "whatsapp": whatsapp_ok,
                "telegram": telegram_ok,
                "contact": data["contact_name"],
            }
            log_agent_action(
                user_email=user_email,
                user_input=f"send welcome to both {data['contact_name']}",
                selected_tool="broadcast_welcome",
                tool_payload={"contact": data["contact_name"]},
                tool_result=result,
                status="success" if result["success"] else "failed",
            )

            if whatsapp_ok and telegram_ok:
                text = f"Welcome message sent to WhatsApp and Telegram for {data['contact_name']}."
            elif whatsapp_ok:
                text = f"WhatsApp sent for {data['contact_name']}, but Telegram failed."
            elif telegram_ok:
                text = f"Telegram sent for {data['contact_name']}, but the WhatsApp number is missing."
            else:
                text = "Failed to send the welcome message on both platforms."

            return {
                "message": text,
                "current_action": "Broadcast complete",
                "selected_tool": "broadcast_welcome",
            }

        return {
            "message": "Unsupported secure action.",
            "current_action": "Secure action failed",
            "selected_tool": "unknown",
        }

    def _continue_flow(self, message: str, user_email: str, pending_flow: dict[str, Any]) -> dict[str, Any]:
        flow_type = pending_flow.get("type")
        step = pending_flow.get("step")
        data = dict(pending_flow.get("data", {}))

        if flow_type == "check_contact" and step == "name":
            response = self.middleware.execute(f"check contact {message}", user_email=user_email)
            return {
                "messages": [build_message("assistant", summarize_tool_response(response))],
                "pending_flow": None,
                "current_action": response.get("selected_tool", "check_contact"),
                "selected_tool": response.get("selected_tool"),
            }

        if flow_type == "add_contact":
            if step == "name":
                data["name"] = message.strip()
                return {
                    "messages": [build_message("assistant", "What is the WhatsApp phone number with country code?")],
                    "pending_flow": {"type": flow_type, "step": "phone", "data": data},
                    "current_action": "Adding contact",
                }
            if step == "phone":
                data["phone"] = message.strip()
                return {
                    "messages": [build_message("assistant", "What is the Telegram chat ID? Type skip if not available.")],
                    "pending_flow": {"type": flow_type, "step": "telegram", "data": data},
                    "current_action": "Adding contact",
                }
            if step == "telegram":
                telegram_value = "" if message.lower().strip() in {"skip", "none", "not now"} else message.strip()
                command = (
                    f"add contact name={data['name']}; phone={data['phone']}; telegram={telegram_value}"
                )
                response = self.middleware.execute(command, user_email=user_email)
                return {
                    "messages": [build_message("assistant", summarize_tool_response(response))],
                    "pending_flow": None,
                    "current_action": response.get("selected_tool", "add_contact"),
                    "selected_tool": response.get("selected_tool"),
                }

        if flow_type == "send_email":
            if step == "recipient":
                recipient = spoken_to_email(message)
                if not is_valid_email(recipient):
                    return {
                        "messages": [build_message("assistant", "That does not look like a valid email address. Please enter it again.")],
                        "pending_flow": pending_flow,
                        "current_action": "Preparing secure email",
                    }
                data["to"] = recipient
                return {
                    "messages": [build_message("assistant", "What should be the subject?")],
                    "pending_flow": {"type": flow_type, "step": "subject", "data": data},
                    "current_action": "Preparing secure email",
                }
            if step == "subject":
                data["subject"] = message.strip() or "No Subject"
                return {
                    "messages": [build_message("assistant", "What message would you like to send?")],
                    "pending_flow": {"type": flow_type, "step": "body", "data": data},
                    "current_action": "Preparing secure email",
                }
            if step == "body":
                data["body"] = message.strip() or "Empty message"
                summary = (
                    f"You want to send an email to {data['to']} with subject {data['subject']}. "
                    "Type yes to continue."
                )
                return {
                    "messages": [build_message("assistant", summary)],
                    "pending_flow": {"type": flow_type, "step": "confirm", "data": data},
                    "current_action": "Awaiting send confirmation",
                }
            if step == "confirm":
                if is_negative(message) or not is_affirmative(message):
                    return {
                        "messages": [build_message("assistant", "Email cancelled.")],
                        "pending_flow": None,
                        "current_action": "Secure email cancelled",
                    }
                return {
                    "messages": [build_message("assistant", "Click Verify by Voice in the sidebar and say your 4 digit PIN to send the email securely.")],
                    "pending_flow": {"type": flow_type, "step": "pin", "data": data},
                    "current_action": "Awaiting voice PIN verification",
                }

        if flow_type == "send_whatsapp":
            if step == "contact":
                data["contact_name"] = message.strip()
                return {
                    "messages": [build_message("assistant", "What message should I send on WhatsApp?")],
                    "pending_flow": {"type": flow_type, "step": "message", "data": data},
                    "current_action": "Preparing WhatsApp message",
                }
            if step == "message":
                contact = find_contact(data["contact_name"])
                if not contact or not contact.get("phone"):
                    return {
                        "messages": [build_message("assistant", f"I could not find a WhatsApp number for {data['contact_name']}.")],
                        "pending_flow": None,
                        "current_action": "WhatsApp send failed",
                    }
                return {
                    "messages": [build_message("assistant", "Click Verify by Voice in the sidebar and say your 4 digit PIN to send this WhatsApp message.")],
                    "pending_flow": {
                        "type": flow_type,
                        "step": "pin",
                        "data": {
                            "contact_name": data["contact_name"],
                            "phone": contact["phone"],
                            "message": message.strip(),
                        },
                    },
                    "current_action": "Awaiting voice PIN verification",
                }

        if flow_type == "send_telegram":
            if step == "contact":
                data["contact_name"] = message.strip()
                return {
                    "messages": [build_message("assistant", "What message should I send on Telegram?")],
                    "pending_flow": {"type": flow_type, "step": "message", "data": data},
                    "current_action": "Preparing Telegram message",
                }
            if step == "message":
                data["message"] = message.strip()
                contact = find_contact(data["contact_name"])
                if not contact:
                    return {
                        "messages": [build_message("assistant", f"Contact {data['contact_name']} was not found.")],
                        "pending_flow": None,
                        "current_action": "Telegram send failed",
                    }

                saved_chat_id = str(contact.get("telegram", "") or "").strip()
                normalized = saved_chat_id.lower().replace("_", "").replace(" ", "")

                if not saved_chat_id or "botfather" in normalized:
                    return {
                        "messages": [build_message("assistant", "Saved Telegram ID looks invalid (or points to BotFather). Please type the correct Telegram chat ID now.")],
                        "pending_flow": {"type": flow_type, "step": "chat_id", "data": data},
                        "current_action": "Awaiting Telegram chat ID",
                    }

                return {
                    "messages": [
                        build_message(
                            "assistant",
                            f"I found saved Telegram ID '{saved_chat_id}'. Type yes to use it, or type another chat ID.",
                        )
                    ],
                    "pending_flow": {"type": flow_type, "step": "chat_id", "data": {**data, "chat_id": saved_chat_id}},
                    "current_action": "Confirm Telegram chat ID",
                }

            if step == "chat_id":
                decision = message.strip()
                configured_chat_id = str(data.get("chat_id", "")).strip()

                if is_affirmative(decision) or decision.lower() in {"use saved", "use it"}:
                    final_chat_id = configured_chat_id
                else:
                    final_chat_id = decision

                if not final_chat_id:
                    return {
                        "messages": [build_message("assistant", "Telegram chat ID cannot be empty. Please type a valid chat ID.")],
                        "pending_flow": pending_flow,
                        "current_action": "Awaiting Telegram chat ID",
                    }

                normalized = final_chat_id.lower().replace("_", "").replace(" ", "")
                if "botfather" in normalized:
                    return {
                        "messages": [build_message("assistant", "That looks like BotFather. Please enter the receiver's chat ID instead.")],
                        "pending_flow": pending_flow,
                        "current_action": "Awaiting valid Telegram chat ID",
                    }

                return {
                    "messages": [build_message("assistant", "Click Verify by Voice in the sidebar and say your 4 digit PIN to send this Telegram message.")],
                    "pending_flow": {
                        "type": flow_type,
                        "step": "pin",
                        "data": {
                            "contact_name": data["contact_name"],
                            "message": data.get("message", ""),
                            "chat_id": final_chat_id,
                        },
                    },
                    "current_action": "Awaiting voice PIN verification",
                }

        if flow_type == "send_telegram_default" and step == "message":
            telegram_message = message.strip()
            if not telegram_message:
                return {
                    "messages": [build_message("assistant", "Please provide the Telegram message text.")],
                    "pending_flow": pending_flow,
                    "current_action": "Preparing Telegram message",
                }

            return {
                "messages": [build_message("assistant", "Click Verify by Voice in the sidebar and say your 4 digit PIN to send this Telegram message.")],
                "pending_flow": {
                    "type": flow_type,
                    "step": "pin",
                    "data": {"message": telegram_message},
                },
                "current_action": "Awaiting voice PIN verification",
            }

        if flow_type == "delete_email" and step == "subject":
            return {
                "messages": [build_message("assistant", "Click Verify by Voice in the sidebar and say your 4 digit PIN to delete this email.")],
                "pending_flow": {
                    "type": flow_type,
                    "step": "pin",
                    "data": {"subject": message.strip()},
                },
                "current_action": "Awaiting voice PIN verification",
            }

        if flow_type == "reply_email":
            if step == "subject":
                data["subject"] = message.strip()
                return {
                    "messages": [build_message("assistant", f"What would you like to reply to '{data['subject']}'?")],
                    "pending_flow": {"type": flow_type, "step": "body", "data": data},
                    "current_action": "Writing reply",
                }
            if step == "body":
                return {
                    "messages": [build_message("assistant", "Click Verify by Voice in the sidebar and say your 4 digit PIN to send this reply.")],
                    "pending_flow": {
                        "type": flow_type,
                        "step": "pin",
                        "data": {
                            "subject": data.get("subject", ""),
                            "body": message,
                        },
                    },
                    "current_action": "Awaiting voice PIN verification",
                }

        if flow_type == "broadcast_welcome" and step == "contact":
            contact_name = message.strip()
            contact = find_contact(contact_name)
            if not contact:
                return {
                    "messages": [build_message("assistant", f"Contact {contact_name} was not found.")],
                    "pending_flow": None,
                    "current_action": "Broadcast failed",
                }
            return {
                "messages": [build_message("assistant", "Click Verify by Voice in the sidebar and say your 4 digit PIN to send this welcome broadcast.")],
                "pending_flow": {
                    "type": flow_type,
                    "step": "pin",
                    "data": {"contact_name": contact_name},
                },
                "current_action": "Awaiting voice PIN verification",
            }

        return {
            "messages": [build_message("assistant", "That flow could not be completed. Please start again.")],
            "pending_flow": None,
            "current_action": "Flow reset",
        }

    def _run_voice_email_flow(self, *, user_email: str, transcript: list[dict[str, Any]]) -> dict[str, Any]:
        def say(text: str) -> None:
            voice_speak(text)
            transcript.append(build_message("assistant", text))

        def hear(
            prompt_timeout: int = 8,
            prompt_limit: int = 8,
            retries: int = 1,
            retry_prompt: str | None = None,
        ) -> str | None:
            for attempt in range(retries):
                heard = listen_voice(timeout=prompt_timeout, phrase_time_limit=prompt_limit)
                if heard is not None:
                    transcript.append(build_message("user", heard, kind="transcript"))
                    return heard
                if attempt < retries - 1 and retry_prompt:
                    say(retry_prompt)
            return None

        say("Who should I send the email to? Say the email address clearly.")
        recipient_raw = hear(
            retries=3,
            retry_prompt="I could not hear the recipient. Please say the email address again.",
        )
        if recipient_raw is None:
            say("I did not hear the recipient. Cancelling secure email.")
            return {
                "messages": transcript,
                "pending_flow": None,
                "current_action": "Secure email cancelled",
            }

        recipient = spoken_to_email(recipient_raw)
        if not is_valid_email(recipient):
            say("That email address is not valid. Cancelling secure email.")
            return {
                "messages": transcript,
                "pending_flow": None,
                "current_action": "Secure email cancelled",
            }

        say("What should be the subject?")
        subject = hear() or "No Subject"

        say("What message would you like to send?")
        body = hear(prompt_timeout=10, prompt_limit=12) or "Empty message"

        say(f"You want to send an email to {recipient} with subject {subject}. Say yes to continue or no to cancel.")
        confirm = hear(
            prompt_timeout=6,
            prompt_limit=4,
            retries=2,
            retry_prompt="I could not catch that. Please say yes to continue or no to cancel.",
        )
        if confirm is None or is_negative(confirm) or not is_affirmative(confirm):
            say("Email cancelled.")
            return {
                "messages": transcript,
                "pending_flow": None,
                "current_action": "Secure email cancelled",
            }

        expected_pin = load_user_voice_pin(user_email)
        if not re.fullmatch(r"\d{4}", expected_pin):
            say("Voice PIN is not configured. Please update your profile first.")
            return {
                "messages": transcript,
                "pending_flow": None,
                "current_action": "Voice PIN missing",
            }

        say("Please say your 4 digit voice PIN.")
        verified = False
        for _ in range(3):
            pin_raw = hear()
            if pin_raw is None:
                say("I could not hear the PIN. Please try again.")
                continue
            pin_value = _extract_pin_digits(pin_raw)
            if not re.fullmatch(r"\d{4}", pin_value):
                say("PIN should be 4 digits. Please try again.")
                continue
            if pin_value != expected_pin:
                say("Invalid PIN. Please try again.")
                log_activity("FAILED_PIN_ATTEMPT", f"email={user_email} reason=invalid_pin", "WARNING")
                continue
            verified = True
            break

        if not verified:
            say("Voice verification failed. The email was not sent.")
            log_activity("FAILED_PIN_ATTEMPT", f"email={user_email} reason=max_retries", "WARNING")
            return {
                "messages": transcript,
                "pending_flow": None,
                "current_action": "Secure email cancelled",
            }

        send_email(recipient, subject, body)
        result = {
            "success": True,
            "message": "email sent securely",
            "email": {
                "to": recipient,
                "subject": subject,
            },
        }
        log_agent_action(
            user_email=user_email,
            user_input=f"voice secure send email to={recipient}; subject={subject}",
            selected_tool="send_email_secure",
            tool_payload={"to": recipient, "subject": subject, "body": body},
            tool_result=result,
            status="success",
        )
        log_activity("EMAIL_SENT", f"email={user_email} to={recipient} mode=voice_secure")
        say(f"Email sent securely to {recipient}.")
        return {
            "messages": transcript,
            "pending_flow": None,
            "current_action": "Secure email sent",
            "selected_tool": "send_email_secure",
        }