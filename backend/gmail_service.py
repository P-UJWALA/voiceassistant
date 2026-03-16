import os
import pickle
import base64
import webbrowser
import re
from email.mime.text import MIMEText
from googleapiclient.discovery import build
from google_auth_oauthlib.flow import InstalledAppFlow
from gmail_auth import authenticate_gmail
from activity_logger import log_activity

SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TOKEN_PATH = os.path.join(BASE_DIR, 'token.pickle')
CREDENTIALS_PATH = os.path.join(BASE_DIR, 'credentials.json')


def get_gmail_service():

    creds = None

    if os.path.exists(TOKEN_PATH):
        with open(TOKEN_PATH, 'rb') as token:
            creds = pickle.load(token)

    if not creds:

        flow = InstalledAppFlow.from_client_secrets_file(
            CREDENTIALS_PATH, SCOPES)

        creds = flow.run_local_server(port=0)

        with open(TOKEN_PATH, 'wb') as token:
            pickle.dump(creds, token)

    service = build('gmail', 'v1', credentials=creds)

    return service


def open_gmail():

    webbrowser.open("https://mail.google.com")


def get_latest_email():

    service = get_gmail_service()

    results = service.users().messages().list(
        userId='me',
        labelIds=['INBOX'],
        maxResults=1
    ).execute()

    messages = results.get('messages', [])

    if not messages:
        return "No emails found"

    msg = service.users().messages().get(
        userId='me',
        id=messages[0]['id']
    ).execute()

    headers = msg['payload']['headers']

    subject = ""
    sender = ""

    for header in headers:

        if header['name'] == 'Subject':
            subject = header['value']

        if header['name'] == 'From':
            sender = header['value']

    return sender, subject
def get_email_count():

    service = get_gmail_service()

    results = service.users().messages().list(
        userId='me',
        labelIds=['INBOX'],
        maxResults=50
    ).execute()

    messages = results.get('messages', [])

    return len(messages)
def clean_text(text):
    text = re.sub(r'http\S+', '', text)  # remove urls
    text = re.sub(r'<.*?>', '', text)    # remove html
    return text


def get_email_list(max_results=5):

    service = get_gmail_service()

    results = service.users().messages().list(
        userId='me',
        labelIds=['INBOX'],
        maxResults=max_results
    ).execute()

    messages = results.get('messages', [])

    email_data = []

    for msg in messages:

        message = service.users().messages().get(
            userId='me',
            id=msg['id'],
            format='full'
        ).execute()

        headers = message['payload']['headers']

        subject = ""
        sender = ""

        for header in headers:

            if header['name'] == "Subject":
                subject = header['value']

            if header['name'] == "From":
                sender = header['value']

        body = ""

        if 'parts' in message['payload']:
            parts = message['payload']['parts']

            for part in parts:

                if part['mimeType'] == 'text/plain':

                    data = part['body']['data']

                    body = base64.urlsafe_b64decode(data).decode()

                    body = clean_text(body)

                    break

        email_data.append({
            "id": msg['id'],
            "sender": sender,
            "subject": subject,
            "body": body
        })

    return email_data


def open_specific_email(email_id):

    url = f"https://mail.google.com/mail/u/0/#inbox/{email_id}"

    webbrowser.open(url)
def send_email(to, subject, message):
    try:
        service = build("gmail", "v1", credentials=authenticate_gmail())

        msg = MIMEText(message)

        msg["to"] = to
        msg["subject"] = subject

        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()

        message = {"raw": raw}

        sent = service.users().messages().send(
            userId="me",
            body=message
        ).execute()

        log_activity("EMAIL_SENT", f"to={to} subject={subject}")
        return sent
    except Exception as exc:
        log_activity("API_ERROR", f"service=gmail_send to={to} error={exc}", "ERROR")
        raise

def delete_email(message_id):

    service = build("gmail", "v1", credentials=authenticate_gmail())

    service.users().messages().trash(
        userId="me",
        id=message_id
    ).execute()

    return True


def find_message_id_by_subject(subject: str):
    """Return the first inbox message ID matching subject, or None."""
    service = build("gmail", "v1", credentials=authenticate_gmail())
    results = service.users().messages().list(
        userId="me",
        q=f'subject:"{subject}"',
        maxResults=1,
    ).execute()
    messages = results.get("messages", [])
    if not messages:
        return None
    return messages[0]["id"]


def delete_email_by_subject(subject: str) -> bool:
    """Find email by subject and move to trash. Raises ValueError if not found."""
    message_id = find_message_id_by_subject(subject)
    if not message_id:
        raise ValueError(f"No email found with subject: {subject}")
    return delete_email(message_id)


def reply_to_email_by_subject(subject: str, reply_body: str) -> dict:
    """Find email by subject and send a reply in the same thread."""
    service = build("gmail", "v1", credentials=authenticate_gmail())

    results = service.users().messages().list(
        userId="me",
        q=f'subject:"{subject}"',
        maxResults=1,
    ).execute()
    messages = results.get("messages", [])
    if not messages:
        raise ValueError(f"No email found with subject: {subject}")

    msg_id = messages[0]["id"]
    message = service.users().messages().get(
        userId="me", id=msg_id, format="full"
    ).execute()

    thread_id = message.get("threadId", "")
    headers = message["payload"]["headers"]

    from_address = ""
    msg_subject = ""
    message_id_header = ""

    for header in headers:
        if header["name"] == "From":
            from_address = header["value"]
        elif header["name"] == "Subject":
            msg_subject = header["value"]
        elif header["name"] == "Message-ID":
            message_id_header = header["value"]

    reply_subject = msg_subject if msg_subject.lower().startswith("re:") else f"Re: {msg_subject}"

    mime_msg = MIMEText(reply_body)
    mime_msg["to"] = from_address
    mime_msg["subject"] = reply_subject
    if message_id_header:
        mime_msg["In-Reply-To"] = message_id_header
        mime_msg["References"] = message_id_header

    raw = base64.urlsafe_b64encode(mime_msg.as_bytes()).decode()
    body = {"raw": raw, "threadId": thread_id}
    sent = service.users().messages().send(userId="me", body=body).execute()

    log_activity("EMAIL_REPLY_SENT", f"to={from_address} original_subject={subject}")
    return sent