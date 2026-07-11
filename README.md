# Secure Training Management Portal

This project is a production-grade training management portal built with Streamlit, Python, SQLite (encrypted metadata), and Google Drive API with encrypted file storage.

## Architecture

- `streamlit_app.py` — main Streamlit entrypoint and role-based application router
- `src/config.py` — secure runtime settings and secrets loader
- `src/db.py` — SQLite database access, schema creation, encrypted metadata layer
- `src/encryption.py` — AES-256 / Fernet encryption helpers for files and database values
- `src/auth.py` — authentication, password hashing, OTP, session management, RBAC
- `src/storage.py` — Google Drive integration and encrypted file upload/download workflows
- `src/audit.py` — audit logging for security events and actions
- `src/utils.py` — validation, export helpers, UI utilities
- `src/pages/` — role-specific Streamlit page modules

## Features

- Role-based access: Administrator, Trainer, Trainee
- Secure login / registration with password hashing and OTP
- Encrypted metadata storage in SQLite
- AES-256 encrypted file uploads to Google Drive
- Audit logging for login, uploads, downloads, attendance, feedback
- Reporting exports: CSV, Excel, PDF
- Dashboard analytics and secure session timeout

## Setup

1. Create a Python virtual environment.
2. Install dependencies: `pip install -r requirements.txt`
3. Add secrets in Streamlit `secrets.toml` or environment variables:
   - `encryption_key`
   - `drive_service_account_json`
   - `smtp_server`, `smtp_port`, `smtp_user`, `smtp_password`
4. Run the app:
   - `streamlit run streamlit_app.py`

## Notes

- The app uses field-level encryption for sensitive metadata.
- Google Drive service account credentials are required for secure uploads.
- The code is organized for extensibility and production readiness.
