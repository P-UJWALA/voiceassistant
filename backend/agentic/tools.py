from typing import Any

from contact_service import add_contact, find_contact, load_contacts
from gmail_service import (
    delete_email,
    delete_email_by_subject,
    get_email_count,
    get_email_list,
    get_latest_email,
    open_gmail,
    open_specific_email,
    reply_to_email_by_subject,
    send_email,
)


def list_contacts_tool(_: dict[str, Any]) -> dict[str, Any]:
    contacts = load_contacts()
    names = [item.get("name", "unknown") for item in contacts]
    return {
        "success": True,
        "count": len(names),
        "contacts": names,
    }


def check_contact_tool(payload: dict[str, Any]) -> dict[str, Any]:
    name = str(payload.get("name", "")).strip()
    if not name:
        return {
            "success": False,
            "error": "name is required",
        }

    contact = find_contact(name)
    if not contact:
        return {
            "success": True,
            "exists": False,
            "name": name,
        }

    return {
        "success": True,
        "exists": True,
        "contact": contact,
    }


def add_contact_tool(payload: dict[str, Any]) -> dict[str, Any]:
    name = str(payload.get("name", "")).strip()
    phone = str(payload.get("phone", "")).strip()
    telegram = str(payload.get("telegram", "")).strip()

    if not name or not phone:
        return {
            "success": False,
            "error": "name and phone are required",
        }

    add_contact(name=name, phone=phone, telegram=telegram)
    return {
        "success": True,
        "message": "contact added",
        "contact": {
            "name": name,
            "phone": phone,
            "telegram": telegram,
        },
    }


def count_emails_tool(_: dict[str, Any]) -> dict[str, Any]:
    count = get_email_count()
    return {
        "success": True,
        "count": count,
    }


def latest_email_tool(_: dict[str, Any]) -> dict[str, Any]:
    latest = get_latest_email()

    if isinstance(latest, str):
        return {
            "success": True,
            "message": latest,
        }

    sender, subject = latest
    return {
        "success": True,
        "email": {
            "sender": sender,
            "subject": subject,
        },
    }


def list_emails_tool(payload: dict[str, Any]) -> dict[str, Any]:
    max_results_raw = payload.get("max_results", 5)
    try:
        max_results = int(max_results_raw)
    except (TypeError, ValueError):
        max_results = 5

    emails = get_email_list(max_results=max_results)
    summaries = [
        {
            "id": email.get("id"),
            "sender": email.get("sender", ""),
            "subject": email.get("subject", ""),
        }
        for email in emails
    ]
    return {
        "success": True,
        "count": len(summaries),
        "emails": summaries,
    }


def open_gmail_tool(_: dict[str, Any]) -> dict[str, Any]:
    open_gmail()
    return {
        "success": True,
        "message": "gmail opened in browser",
    }


def open_email_tool(payload: dict[str, Any]) -> dict[str, Any]:
    email_id = str(payload.get("id", "")).strip()
    if not email_id:
        return {
            "success": False,
            "error": "email id is required",
        }

    open_specific_email(email_id)
    return {
        "success": True,
        "message": "email opened in browser",
        "id": email_id,
    }


def send_email_tool(payload: dict[str, Any]) -> dict[str, Any]:
    recipient = str(payload.get("to", "")).strip()
    subject = str(payload.get("subject", "")).strip()
    body = str(payload.get("body", "")).strip()

    if not recipient or not subject or not body:
        return {
            "success": False,
            "error": "to, subject, and body are required",
        }

    send_email(recipient, subject, body)
    return {
        "success": True,
        "message": "email sent",
        "email": {
            "to": recipient,
            "subject": subject,
        },
    }


def delete_email_tool(payload: dict[str, Any]) -> dict[str, Any]:
    email_id = str(payload.get("id", "")).strip()
    if not email_id:
        return {
            "success": False,
            "error": "email id is required",
        }

    delete_email(email_id)
    return {
        "success": True,
        "message": "email moved to trash",
        "id": email_id,
    }


def delete_email_by_subject_tool(payload: dict[str, Any]) -> dict[str, Any]:
    subject = str(payload.get("subject", "")).strip()
    if not subject:
        return {"success": False, "error": "subject is required"}
    try:
        delete_email_by_subject(subject)
        return {"success": True, "message": "email moved to trash", "subject": subject}
    except ValueError as exc:
        return {"success": False, "error": str(exc)}


def reply_email_tool(payload: dict[str, Any]) -> dict[str, Any]:
    subject = str(payload.get("subject", "")).strip()
    body = str(payload.get("body", "")).strip()
    if not subject or not body:
        return {"success": False, "error": "subject and body are required"}
    try:
        reply_to_email_by_subject(subject, body)
        return {"success": True, "message": "reply sent", "subject": subject}
    except ValueError as exc:
        return {"success": False, "error": str(exc)}
