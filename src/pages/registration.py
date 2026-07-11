import streamlit as st
from datetime import datetime
from src.utils import is_valid_email, is_strong_password


def render_registration_page(st_module, auth, audit_logger):
    st_module.title("Trainee Registration")

    if "registration_stage" not in st_module.session_state:
        st_module.session_state.registration_stage = "form"

    if st_module.session_state.registration_stage == "form":
        with st_module.form(key="register_form"):
            first_name = st_module.text_input("First Name")
            last_name = st_module.text_input("Last Name")
            username = st_module.text_input("Username")
            designation = st_module.text_input("Designation")
            organization = st_module.text_input("Organization")
            place = st_module.text_input("Place")
            email = st_module.text_input("Email")
            password = st_module.text_input("Password", type="password")
            confirm_password = st_module.text_input("Confirm Password", type="password")
            submit = st_module.form_submit_button("Register")

        if submit:
            error = auth.validate_registration(email, password, confirm_password)
            if error:
                st_module.error(error)
            else:
                otp = auth.generate_otp()
                st_module.session_state.pending_registration = {
                    "email": email.lower(),
                    "password": password,
                    "first_name": first_name.strip(),
                    "last_name": last_name.strip(),
                    "designation": designation.strip(),
                    "organization": organization.strip(),
                    "place": place.strip(),
                    "role": "Trainee",
                    "otp": otp,
                    "otp_expires": datetime.utcnow().timestamp() + 600,
                }
                auth.send_email_otp(email, otp)
                st_module.session_state.registration_stage = "verify"
                st_module.info("An OTP has been sent to your email. Enter it below to verify your account.")

    else:
        pending = st_module.session_state.get("pending_registration", {})
        with st_module.form(key="otp_form"):
            otp_code = st_module.text_input("Verification Code")
            verify = st_module.form_submit_button("Verify and Complete Registration")

        if verify:
            if not pending:
                st_module.error("Registration data expired. Please start again.")
                st_module.session_state.registration_stage = "form"
                return
            if datetime.utcnow().timestamp() > pending.get("otp_expires", 0):
                st_module.error("OTP expired. Please register again.")
                st_module.session_state.registration_stage = "form"
                return
            if otp_code != pending.get("otp"):
                st_module.error("Invalid OTP code.")
                return
            auth.register_user(
                pending["email"],
                pending["password"],
                pending["first_name"],
                pending["last_name"],
                pending["role"],
                pending.get("designation", ""),
                pending.get("organization", ""),
                pending.get("place", ""),
                pending.get("username", ""),
            )
            audit_logger.log(user_id=None, role="Guest", action="Register", details=f"Created account {pending['email']}")
            st_module.success("Registration complete. Please log in.")
            st_module.session_state.registration_stage = "form"
            st_module.session_state.pop("pending_registration", None)
