import json
import os

# Always resolve relative to this file's location so it works
# regardless of which directory Python is invoked from.
CONTACT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "contacts.json")


def load_contacts():
    if not os.path.exists(CONTACT_FILE):
        return []

    with open(CONTACT_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_contacts(data):
    with open(CONTACT_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)


def add_contact(name, phone, telegram):
    contacts = load_contacts()

    contacts.append({
        "name": name,
        "phone": phone,
        "telegram": telegram,
    })

    save_contacts(contacts)


def find_contact(name):
    contacts = load_contacts()

    for c in contacts:
        if c["name"].lower() == name.lower():
            return c

    return None


def delete_contact(name):
    contacts = load_contacts()

    contacts = [c for c in contacts if c["name"].lower() != name.lower()]

    save_contacts(contacts)
