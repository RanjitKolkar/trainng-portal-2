import streamlit as st
from src.utils import is_valid_email


def render_profile_page(st_module, db, auth, audit_logger, settings):
    user = auth.get_current_user(st_module.session_state)
    if not user:
        st_module.warning("Please log in to manage your profile.")
        return

    st_module.title("My Profile")
    st_module.markdown("Update your personal details and contact information.")

    with st_module.form(key="profile_form"):
        first_name = st_module.text_input("First Name", value=user.get("first_name", ""))
        last_name = st_module.text_input("Last Name", value=user.get("last_name", ""))
        email = st_module.text_input("Email", value=user.get("email", ""))
        designation = st_module.text_input("Designation", value=user.get("designation", ""))
        organization = st_module.text_input("Organization", value=user.get("organization", ""))
        place = st_module.text_input("Place", value=user.get("place", ""))
        submit_profile = st_module.form_submit_button("Save Profile")

    if submit_profile:
        if not first_name or not last_name or not email:
            st_module.error("Please provide your first name, last name, and email.")
            return
        if not is_valid_email(email):
            st_module.error("Please enter a valid email address.")
            return

        success = auth.update_profile(
            user_id=user["id"],
            first_name=first_name,
            last_name=last_name,
            designation=designation,
            organization=organization,
            place=place,
            email=email,
        )
        if not success:
            st_module.error("Unable to update profile. The email may already be in use.")
            return

        updated_user = db.fetch_one("SELECT * FROM users WHERE id = ?", (user["id"],))
        st_module.session_state.user = {
            k: v
            for k, v in dict(updated_user).items()
            if k != "password_hash"
        }
        audit_logger.log(user_id=user["id"], role=user["role"], action="Update Profile", details="Updated profile details")
        st_module.success("Profile updated successfully.")
