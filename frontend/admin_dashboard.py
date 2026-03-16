import pandas as pd
import requests
import streamlit as st


def _safe_get_json(url: str):
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        return response.json(), None
    except requests.RequestException as exc:
        return None, str(exc)


def _inject_admin_styles() -> None:
    st.markdown(
        """
        <style>
        .admin-header {
            background: #0b3a5b;
            color: #ffffff;
            border-radius: 14px;
            padding: 1rem 1.2rem;
            margin-bottom: 0.8rem;
            border: 1px solid #082f49;
        }

        .admin-subtitle {
            color: #dbeafe;
            font-size: 0.95rem;
            margin-top: 0.25rem;
        }

        .admin-section-title {
            color: #0f172a;
            font-size: 1.05rem;
            font-weight: 700;
            margin: 0.25rem 0 0.5rem 0;
        }

        [data-testid="stMetric"] {
            background: #ffffff;
            border: 1px solid #cbd5e1;
            border-radius: 12px;
            padding: 0.7rem 0.9rem;
        }

        [data-testid="stMetricLabel"] {
            color: #334155 !important;
            font-weight: 600;
        }

        [data-testid="stMetricValue"] {
            color: #0b3a5b !important;
            font-weight: 700;
        }

        [data-testid="stDataFrame"] {
            background: #ffffff;
            border: 1px solid #cbd5e1;
            border-radius: 12px;
            padding: 0.35rem;
        }

        [data-testid="stDataFrame"] * {
            color: #0f172a !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def display_dashboard(api_url: str, user_role: str) -> None:
    _inject_admin_styles()
    st.markdown(
        """
        <div class="admin-header">
            <div style="font-size:1.4rem;font-weight:700;">Admin Dashboard</div>
            <div class="admin-subtitle">Track registrations and how actively users are using the assistant.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if user_role != "admin":
        st.error("Access denied")
        return

    payload, error = _safe_get_json(f"{api_url}/admin/summary")
    if error:
        st.error(f"Could not load admin metrics: {error}")
        return
    if payload is None:
        st.error("Admin summary endpoint returned an empty response")
        return

    metrics = payload.get("metrics", {})
    recent_actions = payload.get("recent_actions", [])

    total_actions = metrics.get("total_assistant_actions", 0)
    successful_actions = metrics.get("successful_actions", 0)
    success_rate = 0.0 if total_actions == 0 else (successful_actions / total_actions) * 100

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Registered Users", metrics.get("total_users", 0))
    col2.metric("Login Events", metrics.get("total_logins", 0))
    col3.metric("Active Assistant Users", metrics.get("active_assistant_users", 0))
    col4.metric("Assistant Success Rate", f"{success_rate:.0f}%")

    st.divider()

    insight_left, insight_right = st.columns(2)
    insight_left.metric("Total Assistant Actions", total_actions)
    insight_right.metric("Successful Actions", successful_actions)

    st.markdown('<div class="admin-section-title">Recent Assistant Activity</div>', unsafe_allow_html=True)
    if not recent_actions:
        st.info("No assistant activity recorded yet.")
        return

    frame = pd.DataFrame(recent_actions)
    frame = frame.rename(
        columns={
            "created_at": "Time",
            "user_email": "User",
            "selected_tool": "Action",
            "status": "Status",
            "user_input": "Prompt",
        }
    )
    st.dataframe(frame, use_container_width=True, hide_index=True)