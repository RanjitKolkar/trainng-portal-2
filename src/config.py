import os
import tomllib
from dataclasses import dataclass
from pathlib import Path
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "portal.db"
SECRETS_PATH = BASE_DIR / ".streamlit" / "secrets.toml"
DEFAULT_ENCRYPTION_KEY = b"training-portal-default-key-2026-32b!"

@dataclass
class Settings:
    db_path: str
    encryption_key: bytes
    drive_service_account_json: str
    drive_shared_drive_id: str
    drive_parent_folder_id: str
    local_storage_path: str
    drive_root_folder: str
    session_timeout: int
    smtp_server: str
    smtp_port: int
    smtp_user: str
    smtp_password: str


def _load_local_secrets():
    if not SECRETS_PATH.exists():
        return {}
    try:
        with SECRETS_PATH.open("rb") as secret_file:
            return tomllib.load(secret_file)
    except Exception:
        return {}


def _get_secret(name: str, default=None):
    value = os.getenv(name.upper())
    if value is not None:
        return value
    try:
        return st.secrets.get(name, default)
    except (StreamlitSecretNotFoundError, Exception):
        local_secrets = _load_local_secrets()
        return local_secrets.get(name, default)


def load_settings() -> Settings:
    encryption_key = _get_secret("encryption_key", None)
    if not encryption_key:
        print("WARNING: ENCRYPTION_KEY not found. Using fallback default key for local development.")
        encryption_key = DEFAULT_ENCRYPTION_KEY

    drive_service_account_json = _get_secret("drive_service_account_json", "./service_account.json")
    drive_shared_drive_id = _get_secret("drive_shared_drive_id", "")
    drive_parent_folder_id = _get_secret("drive_parent_folder_id", "")
    local_storage_path = _get_secret("local_storage_path", "")
    smtp_server = _get_secret("smtp_server", "")
    smtp_port = int(_get_secret("smtp_port", 587))
    smtp_user = _get_secret("smtp_user", "")
    smtp_password = _get_secret("smtp_password", "")

    return Settings(
        db_path=str(DB_PATH),
        encryption_key=encryption_key.encode("utf-8") if isinstance(encryption_key, str) else encryption_key,
        drive_service_account_json=str(drive_service_account_json),
        drive_shared_drive_id=str(drive_shared_drive_id),
        drive_parent_folder_id=str(drive_parent_folder_id),
        local_storage_path=str(local_storage_path),
        drive_root_folder=_get_secret("drive_root_folder", "Training Portal"),
        session_timeout=int(_get_secret("session_timeout", 1800)),
        smtp_server=smtp_server,
        smtp_port=smtp_port,
        smtp_user=smtp_user,
        smtp_password=smtp_password,
    )
