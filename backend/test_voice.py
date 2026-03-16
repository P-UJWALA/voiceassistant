from voice_engine import listen, speak
from gmail_service import (
    get_latest_email,
    open_gmail,
    get_email_count,
    get_email_list,
    open_specific_email,
    send_email,
    delete_email,
)

from email_ai import summarize_email
from reply import generate_reply
from wake_word import wait_for_wake_word
from whatsapp_service import send_whatsapp_message
from telegram_service import send_telegram_message
from contact_service import find_contact, load_contacts

import webbrowser
import datetime
import difflib
import os

from security_voice_module import (
    confirm_action as secure_confirm_action,
    verify_pin as secure_verify_pin,
)


# ---------------- COMMAND LIST ---------------- #

commands = {
    "read_email": ["read email", "read my email", "check email", "my inbox"],
    "count_email": ["how many emails", "email count", "number of emails"],
    "send_email": ["send email", "send mail", "compose email", "compose mail"],
    "send_whatsapp": ["send whatsapp", "whatsapp message"],
    "send_telegram": ["send telegram", "telegram message", "send telegram message"],
    "broadcast_welcome": [
        "send welcome message",
        "welcome message",
        "send welcome to both",
        "send message to both"
    ],
    "add_contact": ["add contact", "new contact", "save contact"],
    "check_contact": ["check contact", "find contact", "search contact"],
    "list_contacts": ["list contacts", "show contacts", "all contacts"],
    "open_gmail": ["open gmail", "show gmail"],
    "open_google": ["open google"],
    "time": ["what time is it", "tell time", "current time"],
    "hello": ["hello", "hi", "hey assistant"],
    "exit": ["exit", "stop assistant", "quit"],
}


# ---------------- COMMAND MATCHING ---------------- #

def match_command(user_text):
    best_command = "unknown"
    best_score = 0.0

    for command, phrases in commands.items():
        for phrase in phrases:
            similarity = difflib.SequenceMatcher(None, user_text, phrase).ratio()
            if similarity > best_score:
                best_score = similarity
                best_command = command

    # Keep a floor so random noise does not trigger a command.
    if best_score >= 0.6:
        return best_command

    return "unknown"


# ---------------- READ EMAIL FUNCTION ---------------- #

def read_emails():
    emails = get_email_list(5)
    index = 0

    while index < len(emails):
        email = emails[index]

        open_specific_email(email["id"])

        speak(f"Email from {email['sender']}")
        speak(f"Subject is {email['subject']}")

        if email["body"]:
            speak("Do you want me to read the summary of this email?")
        else:
            speak("This email has no readable text")

        command = listen()

        if command == "none":
            continue

        if "yes" in command or "read" in command:
            summary = summarize_email(email["body"])

            speak("Here is the summary")
            speak(summary)

        # -------- NEXT ACTION LOOP -------- #

        while True:
            speak("What would you like to do next?")
            speak("You can say next email, reply, delete, or exit")

            command = listen()

            if command == "none":
                continue

            if "next" in command:
                index += 1
                break

            elif "reply" in command:
                if email["body"]:
                    speak("Generating reply")

                    reply = generate_reply(email["body"])

                    speak("Here is a suggested reply")
                    speak(reply)

                    speak("Do you want to send this reply?")

                    confirm = listen()

                    if "yes" in confirm:
                        speak("Reply sent")

                    else:
                        speak("Reply cancelled")

                else:
                    speak("No readable content to reply")

            elif "exit" in command or "stop" in command:
                speak("Stopping email reading")
                return

            elif "delete" in command:
                speak("Are you sure you want to delete this email?")

                confirm = listen()

                if "yes" in confirm:
                    delete_email(email["id"])
                    speak("Email deleted successfully")
                    index += 1
                    break

                speak("Delete cancelled")

            else:
                speak("I did not understand that command")


# ---------------- EMAIL ADDRESS CONVERTER ---------------- #

def spoken_to_email(text):
    """Convert spoken email like 'john at gmail dot com' -> 'john@gmail.com'"""
    text = text.strip().lower()
    text = text.replace(" at the rate ", "@")
    text = text.replace(" at ", "@")
    text = text.replace(" dot ", ".")
    text = text.replace(" underscore ", "_")
    text = text.replace(" hyphen ", "-")
    text = text.replace(" ", "")
    return text


# ---------------- SEND EMAIL FUNCTION ---------------- #

def compose_email():
    speak("Who should I send the email to? Say the email address clearly, for example: john at gmail dot com")

    receiver = listen()

    if receiver == "none":
        speak("I did not hear the recipient")
        return

    receiver = spoken_to_email(receiver)

    speak(f"I heard the email as {receiver}. Is that correct? Say yes or no.")

    confirm_email = listen()

    if "no" in confirm_email:
        speak("Let me try again. Please say the email address.")
        receiver = listen()
        if receiver == "none":
            speak("I could not hear the email address. Cancelling.")
            return
        receiver = spoken_to_email(receiver)
        speak(f"Got it. Using {receiver}")

    speak("What should be the subject?")

    subject = listen()

    if subject == "none":
        subject = "No Subject"

    speak("What message would you like to send?")

    body = listen()

    if body == "none":
        body = "Empty message"

    speak(f"You want to send email to {receiver}")
    speak(f"Subject: {subject}")
    speak(f"Message: {body}")

    # Security step 1: explicit voice confirmation.
    if not secure_confirm_action():
        speak("Email cancelled")
        return

    # Security step 2: verify 4-digit voice PIN from user profile (.env).
    user_profile = {
        "voice_pin": os.getenv("VOICE_PIN", ""),
    }

    if not secure_verify_pin(user_profile):
        speak("Invalid PIN - message not sent")
        return

    send_email(receiver, subject, body)
    speak("Email sent successfully")


def send_whatsapp_contact():
    speak("Which contact should I send the message to?")

    name = listen()

    contact = find_contact(name)

    if not contact:
        speak("Contact not found")
        return

    phone = contact["phone"]

    speak("What message should I send?")

    message = listen()

    send_whatsapp_message(phone, message)

    speak("WhatsApp message sent")


def send_telegram():

    speak("Which contact should I send the telegram message to?")

    name = listen()

    if name == "none":
        speak("I did not hear the contact name")
        return

    contact = find_contact(name)

    if not contact:
        speak(f"Contact {name} not found. Please add them first by saying add contact.")
        return

    chat_id = contact.get("telegram")

    if not chat_id:
        speak(f"{name} does not have a saved telegram chat ID. I will use your default telegram chat instead.")

    speak("What message should I send on telegram?")

    message = listen()

    if message == "none":
        speak("I did not hear the message")
        return

    success = send_telegram_message(message, chat_id=chat_id)

    if success:
        speak(f"Telegram message sent to {name} successfully")
    else:
        speak("Failed to send telegram message. Please check your bot token in the dot env file.")


def add_contact_voice():

    speak("What is the contact's name?")
    name = listen()
    if name == "none":
        speak("I did not hear the name")
        return

    speak("What is their WhatsApp phone number with country code? For example: plus 91 9876543210")
    phone_raw = listen()
    if phone_raw == "none":
        speak("I did not hear the phone number")
        return
    # convert spoken phone: "plus 91 9876543210" -> "+919876543210"
    phone = phone_raw.replace("plus ", "+").replace(" ", "")

    speak("What is their Telegram chat ID? Say skip if you do not know.")
    telegram_raw = listen()
    telegram = "" if "skip" in telegram_raw or telegram_raw == "none" else telegram_raw.replace(" ", "")

    from contact_service import add_contact
    add_contact(name, phone, telegram)

    speak(f"Contact {name} saved with phone {phone} and telegram {telegram if telegram else 'not set'}.")


def check_contact_voice():
    speak("Which contact should I check?")
    name = listen()

    if name == "none":
        speak("I did not hear the contact name")
        return

    contact = find_contact(name)
    if not contact:
        speak(f"Contact {name} does not exist")
        return

    phone = contact.get("phone", "not set")
    telegram = contact.get("telegram", "")
    telegram_state = telegram if telegram else "not set"
    speak(f"Contact {name} exists. Phone is {phone}. Telegram is {telegram_state}.")


def list_contacts_voice():
    contacts = load_contacts()

    if not contacts:
        speak("No contacts are saved yet")
        return

    speak(f"You have {len(contacts)} saved contacts")
    for contact in contacts:
        contact_name = contact.get("name", "unknown")
        speak(contact_name)


def send_welcome_to_both():
    speak("Which contact should receive the welcome message?")

    name = listen()
    if name == "none":
        speak("I did not hear the contact name")
        return

    contact = find_contact(name)
    if not contact:
        speak(f"Contact {name} not found")
        return

    welcome_message = (
        "Welcome to Voice Assistant. "
        "This is a confirmation note from the assistant."
    )

    # WhatsApp send
    phone = contact.get("phone")
    whatsapp_ok = False
    if phone:
        send_whatsapp_message(phone, welcome_message)
        whatsapp_ok = True

    # Telegram send (falls back to default chat id in telegram_service)
    chat_id = contact.get("telegram")
    telegram_ok = send_telegram_message(welcome_message, chat_id=chat_id)

    if whatsapp_ok and telegram_ok:
        speak(f"Welcome message sent to both WhatsApp and Telegram for {name}")
    elif whatsapp_ok and not telegram_ok:
        speak(f"WhatsApp sent for {name}, but Telegram failed")
    elif not whatsapp_ok and telegram_ok:
        speak(f"Telegram sent for {name}, but WhatsApp number is missing")
    else:
        speak("Failed to send on both platforms")


# ---------------- ASSISTANT START ---------------- #

speak("Hello, I am your voice email assistant.")
speak("Say hello assistant to activate me.")


while True:
    wait_for_wake_word()

    speak("I am listening. What can I do for you?")

    while True:
        user_input = listen()

        if user_input == "none":
            continue

        if "sleep" in user_input:
            speak("Going back to sleep mode")
            break

        command = match_command(user_input)

        # ---------- GREETING ---------- #

        if command == "hello":
            speak("Hello. How can I assist you today?")


        # ---------- EMAIL COUNT ---------- #

        elif command == "count_email":
            count = get_email_count()
            speak(f"You have {count} emails in your inbox")


        # ---------- READ EMAIL ---------- #

        elif command == "read_email":
            speak("Opening your inbox")
            read_emails()


        # ---------- SEND EMAIL ---------- #

        elif command == "send_email":
            speak("Opening email composer")
            compose_email()


        # ---------- SEND WHATSAPP ---------- #

        elif command == "send_whatsapp":
            send_whatsapp_contact()


        # ---------- SEND TELEGRAM ---------- #

        elif command == "send_telegram":
            speak("Opening telegram message sender")
            send_telegram()


        # ---------- ADD CONTACT ---------- #

        elif command == "add_contact":
            add_contact_voice()


        # ---------- CHECK CONTACT ---------- #

        elif command == "check_contact":
            check_contact_voice()


        # ---------- LIST CONTACTS ---------- #

        elif command == "list_contacts":
            list_contacts_voice()


        # ---------- WELCOME TO BOTH ---------- #

        elif command == "broadcast_welcome":
            send_welcome_to_both()


        # ---------- OPEN GOOGLE ---------- #

        elif command == "open_google":
            speak("Opening Google")
            webbrowser.open("https://google.com")


        # ---------- TIME ---------- #

        elif command == "time":
            now = datetime.datetime.now().strftime("%I:%M %p")
            speak(f"The time is {now}")


        # ---------- EXIT ---------- #

        elif command == "exit":
            speak("Shutting down assistant")
            exit()


        else:
            speak("I did not understand that command")