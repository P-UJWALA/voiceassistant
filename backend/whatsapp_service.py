import pywhatkit
from activity_logger import log_activity
# from pywhatkit import sendwhatmsg_instantly


def send_whatsapp_message(phone, message):
    try:
        send_func = getattr(pywhatkit, "sendwhatmsg_instantly")
        send_func(
            phone,
            message,
            wait_time=10,
            tab_close=True,
        )
        log_activity("MESSAGE_SENT", f"channel=whatsapp phone={phone}")
        return True
    except Exception as exc:
        log_activity("API_ERROR", f"service=whatsapp_send phone={phone} error={exc}", "ERROR")
        return False
