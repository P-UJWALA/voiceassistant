import os

import requests
import streamlit as st

from admin_dashboard import display_dashboard

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")


def inject_styles() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=Space+Grotesk:wght@500;700&display=swap');

        html, body, [class*="css"]  {
            font-family: 'IBM Plex Sans', sans-serif;
        }

        .stApp {
            background: #f0f4f8;
        }

        .hero-card {
            background: linear-gradient(135deg, rgba(7, 89, 133, 0.95), rgba(15, 118, 110, 0.92));
            color: #ffffff;
            padding: 1.4rem 1.5rem;
            border-radius: 20px;
            box-shadow: 0 20px 45px rgba(7, 89, 133, 0.18);
            margin-bottom: 1rem;
        }

        .hero-title {
            font-family: 'Space Grotesk', sans-serif;
            font-size: 2rem;
            font-weight: 700;
            margin-bottom: 0.3rem;
        }

        .hero-subtitle {
            font-size: 0.98rem;
            opacity: 0.92;
        }

        .sidebar-card {
            background: #ffffff;
            border: 1px solid #c8d8e8;
            padding: 1rem;
            border-radius: 18px;
            margin-bottom: 0.9rem;
            backdrop-filter: blur(10px);
        }

        .sidebar-label {
            color: #5b6b79;
            font-size: 0.78rem;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            margin-bottom: 0.35rem;
        }

        .sidebar-value {
            font-family: 'Space Grotesk', sans-serif;
            color: #082f49;
            font-size: 1rem;
            font-weight: 600;
        }

        .hint-strip {
            background: #ffffff;
            border: 1px solid #c8d8e8;
            padding: 0.85rem 1rem;
            border-radius: 16px;
            margin-bottom: 1rem;
        }

        .status-bar {
            display: flex;
            gap: 0.75rem;
            margin-bottom: 1rem;
        }

        .status-chip {
            background: #ffffff;
            border: 1px solid #b0c8de;
            border-radius: 12px;
            padding: 0.5rem 1rem;
            flex: 1;
        }

        .status-chip-label {
            font-size: 0.72rem;
            text-transform: uppercase;
            letter-spacing: 0.07em;
            color: #4a5568;
            margin-bottom: 0.2rem;
        }

        .status-chip-value {
            font-family: 'Space Grotesk', sans-serif;
            font-size: 0.97rem;
            font-weight: 600;
            color: #1a2f3f;
        }

        .chat-section-header {
            font-family: 'Space Grotesk', sans-serif;
            font-size: 0.80rem;
            text-transform: uppercase;
            letter-spacing: 0.09em;
            color: #2d4a5a;
            font-weight: 600;
            margin: 0.6rem 0 0.4rem 0;
        }

        .cmd-chip {
            display: inline-block;
            background: #e8f1fb;
            border: 1px solid #93c5fd;
            border-radius: 20px;
            padding: 0.18rem 0.7rem;
            font-size: 0.80rem;
            color: #1e40af;
            font-weight: 500;
            margin: 0.15rem;
        }

        /* ── Chat message bubbles ─────────────────────────────────────── */
        [data-testid="stChatMessage"] {
            background: #ffffff !important;
            border: 1px solid #dce8f0 !important;
            border-radius: 14px !important;
            padding: 0.75rem 1rem !important;
            margin-bottom: 0.5rem !important;
            color: #111827 !important;
        }

        [data-testid="stChatMessage"] p,
        [data-testid="stChatMessage"] span,
        [data-testid="stChatMessage"] div {
            color: #111827 !important;
        }

        /* user messages slightly tinted */
        [data-testid="stChatMessage"][data-testid*="user"],
        .stChatMessage-user {
            background: #eff6ff !important;
            border-color: #bfdbfe !important;
        }

        /* container holding the chat list */
        [data-testid="stVerticalBlock"] > [data-testid="stVerticalBlock"] {
            background: #f8fafc;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def init_session_state() -> None:
    defaults = {
        "logged_in": False,
        "access_token": "",
        "user_email": "",
        "user_role": "user",
        "voice_pin_configured": False,
        "chat_messages": [
            {
                "role": "assistant",
                "text": "Hello. Say hello assistant in voice mode or type a command here. I will handle actions step by step.",
                "kind": "text",
            }
        ],
        "pending_flow": None,
        "current_action": "Standby",
        "last_tool": "none",
        "page": "Assistant",
        "assistant_opened": False,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def safe_post_json(url: str, payload: dict):
    try:
        response = requests.post(url, json=payload, timeout=60)
        response.raise_for_status()
        return response.json(), None
    except requests.RequestException as exc:
        return None, str(exc)


def append_messages(messages: list[dict]) -> None:
    for message in messages:
        st.session_state.chat_messages.append(message)


def apply_assistant_response(data: dict) -> None:
    append_messages(data.get("messages", []))
    st.session_state.pending_flow = data.get("pending_flow")
    st.session_state.current_action = data.get("current_action", "Standby")
    st.session_state.last_tool = data.get("selected_tool", st.session_state.last_tool)


def send_message_to_assistant(message: str) -> None:
    payload = {
        "message": message,
        "user_email": st.session_state.user_email,
        "pending_flow": st.session_state.pending_flow,
    }
    data, error = safe_post_json(f"{API_URL}/assistant/message", payload)
    if error:
        append_messages([
            {
                "role": "assistant",
                "text": f"Backend connection failed: {error}",
                "kind": "error",
            }
        ])
        st.session_state.current_action = "Backend unavailable"
        return
    if data is None:
        append_messages([
            {
                "role": "assistant",
                "text": "Backend returned an empty response.",
                "kind": "error",
            }
        ])
        return
    apply_assistant_response(data)


def run_voice_turn() -> None:
    data, error = safe_post_json(
        f"{API_URL}/assistant/voice-turn",
        {"user_email": st.session_state.user_email},
    )
    if error:
        append_messages([
            {
                "role": "assistant",
                "text": f"Voice capture failed: {error}",
                "kind": "error",
            }
        ])
        st.session_state.current_action = "Voice capture failed"
        return
    if data is None:
        append_messages([
            {
                "role": "assistant",
                "text": "Voice endpoint returned an empty response.",
                "kind": "error",
            }
        ])
        return
    apply_assistant_response(data)


def verify_voice_pin() -> None:
    data, error = safe_post_json(
        f"{API_URL}/assistant/voice-pin",
        {
            "user_email": st.session_state.user_email,
            "pending_flow": st.session_state.pending_flow,
        },
    )
    if error:
        append_messages([
            {
                "role": "assistant",
                "text": f"Voice PIN verification failed: {error}",
                "kind": "error",
            }
        ])
        st.session_state.current_action = "Voice PIN verification failed"
        return
    if data is None:
        append_messages([
            {
                "role": "assistant",
                "text": "Voice PIN endpoint returned an empty response.",
                "kind": "error",
            }
        ])
        return
    apply_assistant_response(data)


def update_voice_pin(pin: str) -> tuple[bool, str]:
    data, error = safe_post_json(
        f"{API_URL}/profile/voice-pin",
        {
            "user_email": st.session_state.user_email,
            "voice_pin": pin,
        },
    )
    if error:
        return False, error
    if data is None:
        return False, "Backend returned an empty response."
    st.session_state.voice_pin_configured = True
    return True, data.get("message", "Voice PIN updated")


def reset_session() -> None:
    st.session_state.logged_in = False
    st.session_state.access_token = ""
    st.session_state.user_email = ""
    st.session_state.user_role = "user"
    st.session_state.voice_pin_configured = False
    st.session_state.pending_flow = None
    st.session_state.current_action = "Standby"
    st.session_state.last_tool = "none"
    st.session_state.page = "Assistant"
    st.session_state.assistant_opened = False
    st.session_state.chat_messages = [
        {
            "role": "assistant",
            "text": "Hello. Say hello assistant in voice mode or type a command here. I will handle actions step by step.",
            "kind": "text",
        }
    ]


def render_auth_page() -> None:
    st.markdown(
        """
        <div class="hero-card">
            <div class="hero-title">Voice Assistant Console</div>
            <div class="hero-subtitle">Secure assistant workspace for email, contacts, and messaging operations.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    login_tab, register_tab = st.tabs(["Login", "Register"])

    with login_tab:
        with st.form("login_form"):
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            role = st.selectbox("Role", ["user", "admin"], index=0)
            submitted = st.form_submit_button("Enter Workspace")

        if submitted:
            data, error = safe_post_json(
                f"{API_URL}/login",
                {"email": email, "password": password},
            )
            if error:
                st.error(f"Login failed: {error}")
            elif isinstance(data, dict) and data.get("access_token"):
                st.session_state.logged_in = True
                st.session_state.access_token = data.get("access_token", "")
                st.session_state.user_email = data.get("email", email)
                st.session_state.user_role = role
                st.session_state.voice_pin_configured = bool(data.get("voice_pin_configured"))
                st.rerun()
            else:
                st.error("Invalid credentials")

    with register_tab:
        with st.form("register_form"):
            email = st.text_input("New Email")
            password = st.text_input("New Password", type="password")
            voice_pin = st.text_input("4 digit voice PIN", type="password", max_chars=4)
            submitted = st.form_submit_button("Create Account")

        if submitted:
            payload = {"email": email, "password": password}
            if voice_pin.strip():
                payload["voice_pin"] = voice_pin.strip()
            data, error = safe_post_json(f"{API_URL}/register", payload)
            if error:
                st.error(f"Registration failed: {error}")
            elif data is None:
                st.error("Backend returned an empty response")
            else:
                st.success(data.get("message", "User registered successfully"))


def render_sidebar() -> bool:
    with st.sidebar:
        st.markdown(
            f"""
            <div class="sidebar-card">
                <div class="sidebar-label">Signed In As</div>
                <div class="sidebar-value">{st.session_state.user_email}</div>
            </div>
            <div class="sidebar-card">
                <div class="sidebar-label">Current Action</div>
                <div class="sidebar-value">{st.session_state.current_action}</div>
            </div>
            <div class="sidebar-card">
                <div class="sidebar-label">Last Tool</div>
                <div class="sidebar-value">{st.session_state.last_tool}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        page_options = ["Assistant"]
        if st.session_state.user_role == "admin":
            page_options.append("Admin Dashboard")
        st.session_state.page = st.radio("Workspace", page_options, index=page_options.index(st.session_state.page) if st.session_state.page in page_options else 0)

        clear_chat = st.button("Clear Conversation", use_container_width=True)

        with st.expander("Voice Security", expanded=not st.session_state.voice_pin_configured):
            status = "Configured" if st.session_state.voice_pin_configured else "Not configured"
            st.write(f"PIN status: {status}")
            with st.form("voice_pin_form"):
                new_pin = st.text_input("Update 4 digit PIN", type="password", max_chars=4)
                update_pin = st.form_submit_button("Save Voice PIN")
            if update_pin:
                ok, message = update_voice_pin(new_pin.strip())
                if ok:
                    st.success(message)
                else:
                    st.error(message)

        if st.button("Logout", use_container_width=True):
            reset_session()
            st.rerun()

    return clear_chat


def render_assistant_page() -> tuple[bool, bool]:
    st.markdown(
        """
        <div class="hero-card">
            <div class="hero-title">Assistant Workspace</div>
            <div class="hero-subtitle">One conversation stream for voice wake-up, typed commands, and step-by-step action feedback.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ── Status bar ──────────────────────────────────────────────────────────
    current_action = st.session_state.current_action or "Standby"
    last_tool = st.session_state.last_tool or "none"
    pending_flow = st.session_state.pending_flow
    if pending_flow:
        flow_text = f"{pending_flow.get('type', 'unknown')} › step: {pending_flow.get('step', 'unknown')}"
    else:
        flow_text = "No active flow"

    st.markdown(
        f"""
        <div class="status-bar">
            <div class="status-chip">
                <div class="status-chip-label">Current Action</div>
                <div class="status-chip-value">{current_action}</div>
            </div>
            <div class="status-chip">
                <div class="status-chip-label">Last Tool Used</div>
                <div class="status-chip-value">{last_tool}</div>
            </div>
            <div class="status-chip">
                <div class="status-chip-label">Active Flow</div>
                <div class="status-chip-value">{flow_text}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ── Voice controls ───────────────────────────────────────────────────────
    ctrl_col1, ctrl_col2, ctrl_col3 = st.columns([2, 2, 3])
    with ctrl_col1:
        run_voice = st.button("🎙 Start Voice Input", use_container_width=True)
    with ctrl_col2:
        verify_pin_now = False
        pin_pending = (
            pending_flow
            and pending_flow.get("type") == "send_email"
            and pending_flow.get("step") == "pin"
        )
        if pin_pending:
            verify_pin_now = st.button("🔑 Verify Voice PIN", use_container_width=True)
    with ctrl_col3:
        st.markdown(
            "<div style='padding-top:0.4rem;font-size:0.82rem;color:#5b6b79;'>Speak or type a command below</div>",
            unsafe_allow_html=True,
        )

    # ── Available commands ───────────────────────────────────────────────────
    commands = [
        "count emails", "latest email", "list emails", "list contacts",
        "check contact", "add contact", "send email", "send whatsapp",
        "send telegram", "open gmail", "what time is it",
    ]
    chips_html = " ".join(f"<span class='cmd-chip'>{c}</span>" for c in commands)
    st.markdown(
        f"<div class='chat-section-header'>Available Commands</div><div>{chips_html}</div>",
        unsafe_allow_html=True,
    )

    st.markdown("<div class='chat-section-header' style='margin-top:1rem;'>Conversation</div>", unsafe_allow_html=True)

    # ── Chat history in a scrollable container ───────────────────────────────
    chat_container = st.container(border=True)
    with chat_container:
        if not st.session_state.chat_messages:
            st.info("No messages yet. Start typing or press Start Voice Input.")
        for message in st.session_state.chat_messages:
            role = "user" if message.get("role") == "user" else "assistant"
            with st.chat_message(role):
                kind = message.get("kind", "text")
                if kind == "transcript":
                    st.caption("Voice transcript")
                elif kind == "error":
                    st.caption("System error")
                st.write(message.get("text", ""))

    # ── Input box ────────────────────────────────────────────────────────────
    prompt = st.chat_input("Type a command or continue the current flow…")
    if prompt:
        st.session_state.chat_messages.append({"role": "user", "text": prompt, "kind": "text"})
        send_message_to_assistant(prompt)
        st.rerun()

    return run_voice, verify_pin_now


st.set_page_config(page_title="Voice Assistant Console", layout="wide")
inject_styles()
init_session_state()

if not st.session_state.logged_in:
    render_auth_page()
else:
    clear_chat = render_sidebar()

    if clear_chat:
        st.session_state.chat_messages = [
            {
                "role": "assistant",
                "text": "Conversation cleared. I am ready for the next command.",
                "kind": "text",
            }
        ]
        st.session_state.pending_flow = None
        st.session_state.current_action = "Standby"
        st.session_state.last_tool = "none"
        st.session_state.assistant_opened = False
        st.rerun()

    if st.session_state.page == "Admin Dashboard":
        st.session_state.assistant_opened = False
        display_dashboard(API_URL, st.session_state.user_role)
    else:
        if not st.session_state.assistant_opened:
            st.session_state.assistant_opened = True
            send_message_to_assistant("hello assistant")
            st.rerun()

        run_voice, verify_pin_now = render_assistant_page()

        if run_voice:
            with st.spinner("Listening for voice input..."):
                run_voice_turn()
            st.rerun()

        if verify_pin_now:
            with st.spinner("Listening for voice PIN..."):
                verify_voice_pin()
            st.rerun()