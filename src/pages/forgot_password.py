import streamlit as st
from datetime import datetime
from src.utils import is_valid_email


def render_forgot_password_page(st_module, auth, audit_logger):
    st_module.title("Forgot Password")

    if "password_reset_stage" not in st_module.session_state:
        st_module.session_state.password_reset_stage = "request"

    if st_module.session_state.password_reset_stage == "request":
        with st_module.form(key="forgot_form"):
            email = st_module.text_input("Registered Email")
            request_otp = st_module.form_submit_button("Send OTP")

        if request_otp:
            if not email or not is_valid_email(email):
                st_module.error("Enter a valid registered email.")
                return
            user = auth.db.fetch_one("SELECT id FROM users WHERE email = ?", (email.lower(),))
            if not user:
                st_module.error("No account found for this email.")
                return
            otp = auth.generate_otp()
            auth.send_email_otp(email, otp)
            st_module.session_state.reset_password_steps = {
                "email": email.lower(),
                "otp": otp,
                "expires": datetime.utcnow().timestamp() + 600,
            }
            st_module.session_state.password_reset_stage = "verify"
            st_module.info("OTP sent to your email.")
    else:
        data = st_module.session_state.get("reset_password_steps", {})
        with st_module.form(key="reset_form"):
            otp_code = st_module.text_input("OTP Code")
            password = st_module.text_input("New Password", type="password")
            confirm_password = st_module.text_input("Confirm Password", type="password")
            reset = st_module.form_submit_button("Reset Password")

        if reset:
            if not data or datetime.utcnow().timestamp() > data.get("expires", 0):
                st_module.error("OTP expired. Start again.")
                st_module.session_state.password_reset_stage = "request"
                return
            if otp_code != data.get("otp"):
                st_module.error("Invalid OTP.")
                return
            if password != confirm_password:
                st_module.error("Passwords do not match.")
                return
            if not auth.reset_password(data["email"], password):
                st_module.error("Password does not meet the security requirements.")
                return
            audit_logger.log(user_id=None, role="Guest", action="Password Reset", details=f"Password reset for {data['email']}")
            st_module.success("Password reset successfully. Please log in.")
            st_module.session_state.password_reset_stage = "request"
            st_module.session_state.pop("reset_password_steps", None)
