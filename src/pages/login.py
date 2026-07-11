import streamlit as st
from src.utils import is_valid_email


def render_login_page(st_module, auth, audit_logger):
    st_module.title("Secure Training Portal Login")
    with st_module.form(key="login_form"):
        email = st_module.text_input("Email")
        password = st_module.text_input("Password", type="password")
        submitted = st_module.form_submit_button("Login")

    if submitted:
        if not email or not password:
            st_module.error("Please enter both email and password.")
            return
        if not is_valid_email(email):
            st_module.error("Enter a valid email address.")
            return
        user = auth.login_user(email, password)
        if not user:
            st_module.error("Invalid email or password.")
            return
        auth.start_session(st_module.session_state, user)
        st_module.session_state.page = "Dashboard"
        audit_logger.log(user_id=user["id"], role=user["role"], action="Login", details="Successful login")
        st_module.success("Login successful. Redirecting to dashboard...")
        if hasattr(st_module, "experimental_rerun"):
            st_module.experimental_rerun()
        elif hasattr(st_module, "rerun"):
            st_module.rerun()
        else:
            try:
                from streamlit.runtime.scriptrunner import RerunException
                raise RerunException()
            except Exception:
                pass
