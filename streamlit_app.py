import os
import time
import streamlit as st
from src.config import Settings, load_settings
from src.db import Database
from src.auth import AuthManager
from src.audit import AuditLogger
from src.pages.admin import render_admin_portal
from src.pages.trainer import render_trainer_portal
from src.pages.trainee import render_trainee_portal
from src.pages.login import render_login_page
from src.pages.registration import render_registration_page
from src.pages.forgot_password import render_forgot_password_page

st.set_page_config(page_title="Secure Training Management Portal", layout="wide")

st.markdown(
    """
    <style>
    .stApp {
        background: linear-gradient(135deg, #0b2027, #2c5364);
        color: #f0f4f8;
    }
    .stButton>button {
        background: linear-gradient(90deg, #1f77b4, #2ca02c);
        color: white;
        border: none;
    }
    .css-1d391kg { background: rgba(255,255,255,0.04); }
    .css-1lp7jge { background-color: rgba(255,255,255,0.04); }
    </style>
    """,
    unsafe_allow_html=True,
)

settings = load_settings()
db = Database(settings)
auth = AuthManager(db, settings)
auth.ensure_default_accounts()
audit_logger = AuditLogger(db)

def reset_session():
    st.session_state.clear()
    st.session_state["initialized"] = True

if "initialized" not in st.session_state:
    reset_session()

if "last_activity" not in st.session_state:
    st.session_state.last_activity = time.time()

if auth.is_session_expired(st.session_state):
    auth.logout(st.session_state)
    st.warning("Your session has been logged out due to inactivity.")

st.sidebar.title("Training Portal")
if "page" not in st.session_state:
    st.session_state.page = "Dashboard" if auth.get_current_user(st.session_state) else "Login"
if "next_page" in st.session_state:
    st.session_state.page = st.session_state.next_page
    st.session_state.nav_page = st.session_state.next_page
    del st.session_state.next_page
page = st.sidebar.selectbox(
    "Navigation",
    ["Login", "Register", "Forgot Password", "Dashboard"],
    index=["Login", "Register", "Forgot Password", "Dashboard"].index(st.session_state.page),
    key="nav_page",
)
st.session_state.page = page

if page == "Login":
    render_login_page(st, auth, audit_logger)
elif page == "Register":
    render_registration_page(st, auth, audit_logger)
elif page == "Forgot Password":
    render_forgot_password_page(st, auth, audit_logger)
else:
    user = auth.get_current_user(st.session_state)
    if not user:
        st.warning("Please log in to continue.")
        render_login_page(st, auth, audit_logger)
    else:
        st.sidebar.markdown(f"**Logged in as:** {user['email']}  \n**Role:** {user['role']}" )
        st.sidebar.button("Logout", on_click=auth.logout, args=(st.session_state,))
        st.session_state.last_activity = time.time()

        if user["role"] == "Administrator":
            render_admin_portal(st, db, auth, audit_logger, settings)
        elif user["role"] == "Trainer":
            render_trainer_portal(st, db, auth, audit_logger, settings)
        else:
            render_trainee_portal(st, db, auth, audit_logger, settings)
