import logging
import os
import re
import smtplib
from email.message import EmailMessage
from typing import Dict, Optional

import pyttsx3
import speech_recognition as sr

from activity_logger import log_activity


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_PATH = os.path.join(BASE_DIR, "security_activity.log")

logging.basicConfig(
    filename=LOG_PATH,
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

_DIGIT_WORDS = {
    "zero": "0",
    "oh": "0",
    "one": "1",
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
}


def speak(text: str) -> None:
    """Speak text out loud and print it to console.

    Runs pyttsx3 in a fresh daemon thread so that the Windows SAPI COM
    object is always created on the correct thread, which prevents
    'CoInitialize has not been called' errors that silently swallow TTS
    inside FastAPI worker threads.
    """
    print(f"Assistant: {text}")

    def _tts_worker(message: str) -> None:
        try:
            # Windows SAPI requires COM to be initialised on the calling thread.
            try:
                import pythoncom  # pywin32 – available when pyttsx3[win32] is installed
                pythoncom.CoInitialize()
            except ImportError:
                pass
            engine = pyttsx3.init()
            engine.setProperty("rate", 165)
            engine.say(message)
            engine.runAndWait()
            engine.stop()
        except Exception as exc:
            logging.error("TTS failed: %s", exc)
            print(f"[TTS fallback] {message}")
        finally:
            try:
                import pythoncom
                pythoncom.CoUninitialize()
            except (ImportError, Exception):
                pass

    import threading
    thread = threading.Thread(target=_tts_worker, args=(text,), daemon=True)
    thread.start()
    thread.join(timeout=20)  # block until speech finishes (or timeout)


def listen_voice(timeout: int = 5, phrase_time_limit: int = 6) -> Optional[str]:
    """Listen to microphone and return recognized lowercase text.

    Returns None when recognition fails or times out.
    """
    recognizer = sr.Recognizer()

    try:
        with sr.Microphone() as source:
            print("Listening...")
            recognizer.adjust_for_ambient_noise(source, duration=1)
            audio = recognizer.listen(
                source,
                timeout=timeout,
                phrase_time_limit=phrase_time_limit,
            )
    except sr.WaitTimeoutError:
        logging.warning("Speech timeout: no voice input detected")
        return None
    except Exception as exc:
        logging.error("Microphone/listen failed: %s", exc)
        return None

    try:
        recognize_google = getattr(recognizer, "recognize_google")
        text = recognize_google(audio).lower().strip()
        print(f"User: {text}")
        return text
    except sr.UnknownValueError:
        logging.warning("Speech recognition failed: could not understand audio")
        return None
    except sr.RequestError as exc:
        logging.error("Speech service request error: %s", exc)
        return None
    except Exception as exc:
        logging.error("Unexpected speech recognition error: %s", exc)
        return None


def _extract_pin_digits(raw_text: str) -> str:
    """Extract 4 digits from spoken/typed pin text.

    Supports:
    - "1234"
    - "one two three four"
    - "1 2 3 4"
    """
    if not raw_text:
        return ""

    lowered = raw_text.lower().strip()

    # If user directly says numbers like 1234 or 12 34.
    direct_digits = "".join(re.findall(r"\d", lowered))
    if direct_digits:
        return direct_digits

    # Convert digit words to digits.
    parts = re.split(r"\s+", lowered)
    converted = []
    for token in parts:
        if token in _DIGIT_WORDS:
            converted.append(_DIGIT_WORDS[token])

    return "".join(converted)


def confirm_action() -> bool:
    """Ask confirmation before sending and return True only for yes-like answers."""
    speak("Do you want to send this message?")

    for _ in range(3):
        response = listen_voice()
        if response is None:
            speak("I could not hear you. Please say yes or no.")
            continue

        if any(word in response for word in ["yes", "send", "confirm", "okay", "ok"]):
            return True

        if any(word in response for word in ["no", "cancel", "stop", "dont", "don't"]):
            return False

        speak("Please say yes or no.")

    return False


def verify_pin(user_profile: Dict[str, str]) -> bool:
    """Ask and verify a 4-digit voice PIN against user profile.

    user_profile must include: {"voice_pin": "1234", ...}
    """
    expected_pin = str(user_profile.get("voice_pin", "")).strip()
    if not expected_pin or not re.fullmatch(r"\d{4}", expected_pin):
        logging.error("PIN validation failed: missing/invalid stored voice_pin")
        log_activity("FAILED_PIN_ATTEMPT", "reason=pin_not_configured", "WARNING")
        speak("PIN is not configured for this user profile.")
        return False

    speak("Please say your 4 digit voice PIN.")

    for _ in range(3):
        entered_raw = listen_voice(timeout=8, phrase_time_limit=8)
        if entered_raw is None:
            speak("I could not hear the PIN. Please try again.")
            continue

        entered_pin = _extract_pin_digits(entered_raw)
        if not re.fullmatch(r"\d{4}", entered_pin):
            speak("PIN should be 4 digits. Please try again.")
            continue

        if entered_pin == expected_pin:
            log_activity("PIN_VERIFIED", "result=success")
            return True

        speak("Invalid PIN. Please try again.")
        log_activity("FAILED_PIN_ATTEMPT", "reason=invalid_pin", "WARNING")

    log_activity("FAILED_PIN_ATTEMPT", "reason=max_retries", "WARNING")
    return False


def _extract_recipient_from_command(command_text: str) -> Optional[str]:
    """Extract recipient name after 'to' in commands like 'send email to Rahul'."""
    if not command_text:
        return None

    match = re.search(r"\bto\s+(.+)$", command_text.lower().strip())
    if not match:
        return None

    recipient = match.group(1).strip()
    return recipient if recipient else None


def _resolve_email_address(command_text: str, user_profile: Dict) -> Optional[str]:
    """Resolve recipient email using command text + profile contacts."""
    recipient_name = _extract_recipient_from_command(command_text)
    contacts = user_profile.get("contacts", {})

    if recipient_name and isinstance(contacts, dict):
        return contacts.get(recipient_name.lower()) or contacts.get(recipient_name)

    # Optional direct fallback in profile.
    return user_profile.get("default_to_email")


def send_email_secure(
    command_text: str,
    user_profile: Dict,
    smtp_config: Dict[str, str],
    subject: str,
    body: str,
) -> bool:
    """Send email only after voice confirmation + PIN verification.

    Flow:
    1) Parse recipient from command, e.g. "send email to Rahul"
    2) Ask: "Do you want to send this message?"
    3) If yes, ask for 4-digit PIN and validate against user profile
    4) If valid, send email and log activity
    5) If invalid, cancel and announce failure
    """
    to_email = _resolve_email_address(command_text, user_profile)

    if not to_email:
        speak("I could not find recipient email in your profile contacts.")
        logging.warning("Send cancelled: recipient could not be resolved from command '%s'", command_text)
        log_activity("API_ERROR", f"service=secure_email recipient_resolve_failed command={command_text}", "ERROR")
        return False

    if not confirm_action():
        speak("Message cancelled.")
        logging.info("Send cancelled by user confirmation step for recipient %s", to_email)
        log_activity("SEND_CANCELLED", f"type=email_secure to={to_email} reason=user_confirmation")
        return False

    if not verify_pin(user_profile):
        speak("Invalid PIN - message not sent")
        logging.warning("Send cancelled: invalid PIN for recipient %s", to_email)
        return False

    sender_email = smtp_config.get("sender_email")
    sender_password = smtp_config.get("sender_password")
    smtp_host = smtp_config.get("smtp_host", "smtp.gmail.com")
    smtp_port = int(smtp_config.get("smtp_port", 587))

    if not sender_email or not sender_password:
        speak("SMTP credentials are missing.")
        logging.error("Send failed: missing SMTP credentials")
        log_activity("API_ERROR", "service=secure_email reason=missing_smtp_credentials", "ERROR")
        return False

    msg = EmailMessage()
    msg["From"] = sender_email
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=30) as server:
            server.starttls()
            server.login(sender_email, sender_password)
            server.send_message(msg)

        speak("Message sent successfully")
        logging.info("Message sent securely to %s", to_email)
        log_activity("EMAIL_SENT", f"to={to_email} mode=secure")
        return True

    except smtplib.SMTPException as exc:
        speak("Email sending failed due to SMTP error.")
        logging.error("SMTP send failed for %s: %s", to_email, exc)
        log_activity("API_ERROR", f"service=secure_email to={to_email} smtp_error={exc}", "ERROR")
        return False
    except Exception as exc:
        speak("Email sending failed due to an unexpected error.")
        logging.error("Unexpected send error for %s: %s", to_email, exc)
        log_activity("API_ERROR", f"service=secure_email to={to_email} error={exc}", "ERROR")
        return False
