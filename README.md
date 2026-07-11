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
   - `drive_shared_drive_id` or `drive_parent_folder_id`
   - `local_storage_path` (for local filesystem storage during development)
   - `smtp_server`, `smtp_port`, `smtp_user`, `smtp_password`
4. Run the app:
   - `streamlit run streamlit_app.py`

## Local Storage Support

For temporary local storage, set `local_storage_path` in `.streamlit/secrets.toml`:

```toml
local_storage_path = "./local_uploads"
```

This saves encrypted files under the local folder instead of Google Drive.

## Shared Drive Support

If the service account does not have its own storage quota, use a shared drive or a shared folder:

Option A — Shared Drive:
1. Create a Shared Drive in Google Drive.
2. Add the service account email as a member with Editor access.
3. Supply the shared drive ID to the app with `drive_shared_drive_id`.

Option B — Shared Folder:
1. Create a folder in a Google Drive account.
2. Share it with the service account email with Editor access.
3. Supply the folder ID to the app with `drive_parent_folder_id`.

In `.streamlit/secrets.toml` or environment variables, use one of:

```toml
drive_service_account_json = "./service_account.json"
drive_shared_drive_id = "<YOUR_SHARED_DRIVE_ID>"
```

or

```toml
drive_service_account_json = "./service_account.json"
drive_parent_folder_id = "<YOUR_SHARED_FOLDER_ID>"
```

If you do not have a shared drive, you can also use user OAuth delegation instead of a service account.

## Notes

- The app uses field-level encryption for sensitive metadata.
- Google Drive service account credentials are required for secure uploads.
- The code is organized for extensibility and production readiness.

## GitHub Push

This project is already initialized as a Git repository locally.

To push to GitHub:

1. Create a new repository under your GitHub account.
2. Add the remote URL:
   - `git remote add origin https://github.com/RanjitKolkar/<repo-name>.git`
3. Push the current branch:
   - `git push -u origin master`

If you wish, I can also help you choose a repository name and configure the remote automatically.
