import bcrypt
import json
import random
import re
import smtplib
import time
from datetime import datetime
from email.message import EmailMessage
from typing import Optional, Dict
from src.config import Settings
from src.db import Database
from src.utils import is_valid_email, is_strong_password, serialize_session


class AuthManager:
    def __init__(self, db: Database, settings: Settings):
        self.db = db
        self.settings = settings

    def hash_password(self, password: str) -> bytes:
        return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())

    def verify_password(self, password: str, password_hash: bytes) -> bool:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash)

    def generate_otp(self, length: int = 6) -> str:
        return "".join(str(random.randint(0, 9)) for _ in range(length))

    def send_email_otp(self, to_email: str, otp: str) -> None:
        if not self.settings.smtp_server or not self.settings.smtp_user or not self.settings.smtp_password:
            print(f"SMTP not configured; OTP for {to_email} is {otp}")
            return
        try:
            message = EmailMessage()
            message["Subject"] = "Training Portal OTP"
            message["From"] = self.settings.smtp_user
            message["To"] = to_email
            message.set_content(
                f"Your one-time code for the Training Portal is: {otp}\n\nThis code expires in 10 minutes."
            )
            with smtplib.SMTP(self.settings.smtp_server, self.settings.smtp_port) as smtp:
                smtp.starttls()
                smtp.login(self.settings.smtp_user, self.settings.smtp_password)
                smtp.send_message(message)
        except Exception as exc:
            print(f"Failed to send OTP email: {exc}")
            print(f"Fallback OTP for {to_email}: {otp}")
            return

    def validate_registration(self, email: str, password: str, confirm_password: str) -> Optional[str]:
        if not is_valid_email(email):
            return "Enter a valid email address."
        if password != confirm_password:
            return "Passwords do not match."
        if not is_strong_password(password):
            return "Password must contain uppercase, lowercase, number, symbol and 8+ characters."
        if self.db.fetch_one("SELECT id FROM users WHERE email = ?", (email.lower(),)):
            return "Email is already registered."
        return None

    def register_user(
        self,
        email: str,
        password: str,
        first_name: str,
        last_name: str,
        role: str = "Trainee",
        designation: str = "",
        organization: str = "",
        place: str = "",
        username: str = "",
    ) -> int:
        now = datetime.utcnow().isoformat()
        password_hash = self.hash_password(password)
        profile_data = {
            "username": username,
            "designation": designation,
            "organization": organization,
            "place": place,
        }
        return self.db.execute_commit(
            "INSERT INTO users (email, password_hash, role, first_name, last_name, designation, organization, place, profile_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (email.lower(), password_hash, role, first_name, last_name, designation, organization, place, json.dumps(profile_data), now),
        )

    def login_user(self, email: str, password: str) -> Optional[Dict]:
        user = self.db.fetch_one("SELECT * FROM users WHERE email = ? AND active = 1", (email.lower(),))
        if not user:
            return None
        if self.verify_password(password, user["password_hash"]):
            self.db.execute_commit("UPDATE users SET last_login = ? WHERE id = ?", (datetime.utcnow().isoformat(), user["id"]))
            return dict(user)
        return None

    def update_profile(
        self,
        user_id: int,
        first_name: str,
        last_name: str,
        designation: str,
        organization: str,
        place: str,
        email: str,
    ) -> bool:
        if not is_valid_email(email):
            return False
        existing_user = self.db.fetch_one("SELECT id FROM users WHERE email = ? AND id != ?", (email.lower(), user_id))
        if existing_user:
            return False
        self.db.execute_commit(
            "UPDATE users SET first_name = ?, last_name = ?, designation = ?, organization = ?, place = ?, email = ? WHERE id = ?",
            (first_name.strip(), last_name.strip(), designation.strip(), organization.strip(), place.strip(), email.lower(), user_id),
        )
        return True

    def get_current_user(self, session_state: dict) -> Optional[Dict]:
        user_id = session_state.get("user_id")
        if not user_id:
            return None
        row = self.db.fetch_one("SELECT * FROM users WHERE id = ? AND active = 1", (user_id,))
        return serialize_session(row) if row else None

    def logout(self, session_state: dict) -> None:
        session_state.pop("user_id", None)
        session_state.pop("csrf_token", None)
        session_state.pop("otp_code", None)
        session_state.pop("last_activity", None)

    def start_session(self, session_state: dict, user: Dict) -> None:
        session_state["user_id"] = user["id"]
        session_state["csrf_token"] = self.generate_otp(16)
        session_state["last_activity"] = time.time()

    def is_session_expired(self, session_state: dict) -> bool:
        last = session_state.get("last_activity")
        if not last:
            return False
        return time.time() - float(last) > self.settings.session_timeout

    def reset_password(self, email: str, new_password: str) -> bool:
        if not is_strong_password(new_password):
            return False
        password_hash = self.hash_password(new_password)
        user = self.db.fetch_one("SELECT id FROM users WHERE email = ?", (email.lower(),))
        if not user:
            return False
        self.db.execute_commit("UPDATE users SET password_hash = ? WHERE id = ?", (password_hash, user["id"]))
        return True

    def ensure_default_accounts(self) -> None:
        defaults = [
            {
                "email": "admin@example.com",
                "password": "Admin123!",
                "role": "Administrator",
                "first_name": "Admin",
                "last_name": "User",
            },
            {
                "email": "trainer@example.com",
                "password": "Trainer123!",
                "role": "Trainer",
                "first_name": "Trainer",
                "last_name": "User",
            },
            {
                "email": "trainee@example.com",
                "password": "Trainee123!",
                "role": "Trainee",
                "first_name": "Trainee",
                "last_name": "User",
            },
        ]
        for account in defaults:
            if not self.db.fetch_one("SELECT id FROM users WHERE email = ?", (account["email"],)):
                self.register_user(
                    account["email"],
                    account["password"],
                    account["first_name"],
                    account["last_name"],
                    account["role"],
                )

    def require_role(self, session_state: dict, allowed_roles: list) -> bool:
        user = self.get_current_user(session_state)
        return bool(user and user.get("role") in allowed_roles)
