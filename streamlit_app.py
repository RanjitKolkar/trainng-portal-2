import os
import time
from pathlib import Path
import streamlit as st
from src.config import Settings, load_settings
from src.db import Database
from src.auth import AuthManager
from src.audit import AuditLogger
import traceback
from src.pages.admin import render_admin_portal
from src.pages.trainer import render_trainer_portal
from src.pages.trainee import render_trainee_portal
from src.pages.profile import render_profile_page
from src.pages.login import render_login_page
from src.pages.registration import render_registration_page
from src.pages.forgot_password import render_forgot_password_page

st.set_page_config(page_title="NFSU Goa Training Portal", layout="wide")

BASE_DIR = Path(__file__).resolve().parent
LOGO_PATH = BASE_DIR / "nfsu logo.jpg"

st.markdown(
    """
    <style>
    .stApp {
        background: linear-gradient(180deg, #102a43 0%, #19486b 45%, #1f6f8b 100%);
        color: #eef6ff;
    }
    .stButton>button, .css-1emrehy.edgvbvh3 {
        background: linear-gradient(90deg, #1f77b4, #2ca02c) !important;
        color: white !important;
        border: none !important;
    }
    .stSidebar {
        background-color: rgba(8, 30, 44, 0.9);
    }
    .css-1d391kg, .css-1lp7jge, .css-1v0mbdj {
        background: rgba(255,255,255,0.05) !important;
        border-radius: 14px;
    }
    .portal-logo {
        display: flex;
        align-items: center;
        gap: 16px;
        color: #f8fafc;
        font-family: 'Helvetica Neue', Arial, sans-serif;
        margin-bottom: 24px;
    }
    .portal-logo img {
        width: 96px;
        height: auto;
        border-radius: 16px;
        object-fit: contain;
        background: rgba(255,255,255,0.08);
        padding: 8px;
    }
    .portal-logo .title {
        font-size: 32px;
        font-weight: 700;
        letter-spacing: 0.5px;
        margin: 0;
    }
    .portal-logo .subtitle {
        color: #d8e2ef;
        font-size: 16px;
        margin: 0;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

if LOGO_PATH.exists():
    st.image(str(LOGO_PATH), width=120)

st.markdown(
    """
    <div class='portal-logo'>
      <div>
        <h1 class='title'>NFSU Goa Training Portal</h1>
        <p class='subtitle'>Secure learning management, attendance, materials and feedback in one place.</p>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

settings = load_settings()
db = Database(settings)
auth = AuthManager(db, settings)
auth.ensure_default_accounts()
audit_logger = AuditLogger(db)


def safe_rerun():
    if hasattr(st, "rerun"):
        st.rerun()
    elif hasattr(st, "experimental_rerun"):
        st.experimental_rerun()
    else:
        try:
            from streamlit.runtime.scriptrunner import RerunException
            raise RerunException()
        except Exception:
            pass


def logout_user():
    auth.logout(st.session_state)
    st.session_state.page = "Login"
    st.session_state.nav_page = "Login"
    safe_rerun()

if "initialized" not in st.session_state:
    st.session_state.initialized = True

if "last_activity" not in st.session_state:
    st.session_state.last_activity = time.time()

user = auth.get_current_user(st.session_state)
if auth.is_session_expired(st.session_state):
    auth.logout(st.session_state)
    user = None
    st.warning("Your session has been logged out due to inactivity.")

st.sidebar.title("NFSU Goa Training Portal")
if user:
    nav_options = ["Dashboard", "Profile", "Register", "Forgot Password", "Login"]
else:
    nav_options = ["Login", "Register", "Forgot Password"]

if "page" not in st.session_state or st.session_state.page not in nav_options:
    st.session_state.page = nav_options[0]

page = st.sidebar.selectbox(
    "Navigation",
    nav_options,
    index=nav_options.index(st.session_state.page),
    key="nav_page",
)
st.session_state.page = st.session_state.nav_page

def render_page_safe(renderer, *args, **kwargs):
    try:
        renderer(*args, **kwargs)
    except Exception as exc:
        st.error("A page rendering error occurred. Please check the details below.")
        st.exception(exc)
        st.text("Traceback (most recent call last):")
        st.text(traceback.format_exc())

try:
    if page == "Login":
        render_page_safe(render_login_page, st, auth, audit_logger)
    elif page == "Register":
        render_page_safe(render_registration_page, st, auth, audit_logger)
    elif page == "Forgot Password":
        render_page_safe(render_forgot_password_page, st, auth, audit_logger)
    elif page == "Profile":
        if not user:
            st.warning("Please log in to view your profile.")
            render_page_safe(render_login_page, st, auth, audit_logger)
        else:
            st.sidebar.markdown(f"**Logged in as:** {user['email']}  \n**Role:** {user['role']}" )
            st.sidebar.button("Logout", on_click=logout_user)
            st.session_state.last_activity = time.time()
            render_page_safe(render_profile_page, st, db, auth, audit_logger, settings)
    else:
        if not user:
            st.warning("Please log in to continue.")
            render_page_safe(render_login_page, st, auth, audit_logger)
        else:
            st.sidebar.markdown(f"**Logged in as:** {user['email']}  \n**Role:** {user['role']}" )
            st.sidebar.button("Logout", on_click=logout_user)
            st.session_state.last_activity = time.time()

            if user["role"] == "Administrator":
                render_page_safe(render_admin_portal, st, db, auth, audit_logger, settings)
            elif user["role"] == "Trainer":
                render_page_safe(render_trainer_portal, st, db, auth, audit_logger, settings)
            else:
                render_page_safe(render_trainee_portal, st, db, auth, audit_logger, settings)
except Exception as exc:
    st.error("A fatal application error occurred. Please reload the page.")
    st.exception(exc)
    st.text("Traceback (most recent call last):")
    st.text(traceback.format_exc())
