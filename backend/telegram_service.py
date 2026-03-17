import os

import requests
from dotenv import load_dotenv
from activity_logger import log_activity

load_dotenv()

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
DEFAULT_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")


def send_telegram_message(message, chat_id=None):
    """Send a Telegram message.
    If chat_id is provided (from a contact), use it.
    Otherwise fall back to DEFAULT_CHAT_ID from .env
    """
    target_chat_id = chat_id if chat_id else DEFAULT_CHAT_ID

    if not BOT_TOKEN:
        print("ERROR: TELEGRAM_BOT_TOKEN not set in .env file")
        log_activity("API_ERROR", "service=telegram_send reason=missing_bot_token", "ERROR")
        return False

    if not target_chat_id:
        print("ERROR: No TELEGRAM_CHAT_ID set and no contact chat_id provided")
        log_activity("API_ERROR", "service=telegram_send reason=missing_chat_id", "ERROR")
        return False

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    payload = {
        "chat_id": target_chat_id,
        "text": message,
    }

    try:
        response = requests.post(url, data=payload, timeout=20)
    except requests.RequestException as exc:
        print(f"Telegram request failed: {exc}")
        log_activity("API_ERROR", f"service=telegram_send reason=request_error error={exc}", "ERROR")
        return False

    if not response.ok:
        print(f"Telegram error: {response.text}")
        log_activity("API_ERROR", f"service=telegram_send status={response.status_code} body={response.text}", "ERROR")
        return False

    log_activity("MESSAGE_SENT", f"channel=telegram chat_id={target_chat_id}")
    return True
