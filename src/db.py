import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List
from src.encryption import encrypt_text, decrypt_text
from src.config import Settings


def _table_has_column(cursor, table_name: str, column_name: str) -> bool:
    cursor.execute(f"PRAGMA table_info({table_name})")
    return any(row[1] == column_name for row in cursor.fetchall())


class Database:
    def __init__(self, settings: Settings):
        self.db_path = Path(settings.db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.db_path, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.settings = settings
        self._initialize_schema()

    def _execute(self, sql: str, parameters: tuple = (), commit: bool = False):
        cursor = self.connection.cursor()
        cursor.execute(sql, parameters)
        if commit:
            self.connection.commit()
        return cursor

    def _initialize_schema(self):
        self._execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL,
                first_name TEXT,
                last_name TEXT,
                designation TEXT,
                organization TEXT,
                place TEXT,
                active INTEGER NOT NULL DEFAULT 1,
                email_verified INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                last_login TEXT,
                profile_json TEXT
            )
            """,
            commit=True,
        )
        cursor = self.connection.cursor()
        if not _table_has_column(cursor, "users", "designation"):
            self._execute("ALTER TABLE users ADD COLUMN designation TEXT", commit=True)
        if not _table_has_column(cursor, "users", "organization"):
            self._execute("ALTER TABLE users ADD COLUMN organization TEXT", commit=True)
        if not _table_has_column(cursor, "users", "place"):
            self._execute("ALTER TABLE users ADD COLUMN place TEXT", commit=True)

        self._execute(
            """
            CREATE TABLE IF NOT EXISTS trainings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT,
                start_date TEXT,
                end_date TEXT,
                metadata TEXT,
                created_at TEXT NOT NULL
            )
            """,
            commit=True,
        )

        self._execute(
            """
            CREATE TABLE IF NOT EXISTS batches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                training_id INTEGER NOT NULL,
                batch_name TEXT NOT NULL,
                trainer_id INTEGER,
                start_date TEXT,
                end_date TEXT,
                active INTEGER NOT NULL DEFAULT 1,
                notes TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY(training_id) REFERENCES trainings(id),
                FOREIGN KEY(trainer_id) REFERENCES users(id)
            )
            """,
            commit=True,
        )

        self._execute(
            """
            CREATE TABLE IF NOT EXISTS enrollment (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                batch_id INTEGER NOT NULL,
                trainee_id INTEGER NOT NULL,
                enrolled_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Active',
                FOREIGN KEY(batch_id) REFERENCES batches(id),
                FOREIGN KEY(trainee_id) REFERENCES users(id)
            )
            """,
            commit=True,
        )

        self._execute(
            """
            CREATE TABLE IF NOT EXISTS materials (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_name TEXT NOT NULL,
                file_type TEXT NOT NULL,
                training_id INTEGER NOT NULL,
                batch_id INTEGER NOT NULL,
                module_name TEXT,
                topic TEXT,
                drive_file_id TEXT NOT NULL,
                file_hash TEXT NOT NULL,
                uploaded_by INTEGER NOT NULL,
                uploaded_at TEXT NOT NULL,
                encrypted_meta TEXT,
                FOREIGN KEY(training_id) REFERENCES trainings(id),
                FOREIGN KEY(batch_id) REFERENCES batches(id),
                FOREIGN KEY(uploaded_by) REFERENCES users(id)
            )
            """,
            commit=True,
        )

        self._execute(
            """
            CREATE TABLE IF NOT EXISTS timetable (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                batch_id INTEGER NOT NULL,
                session_date TEXT NOT NULL,
                session_time TEXT NOT NULL,
                faculty_name TEXT,
                topic TEXT,
                venue TEXT,
                remarks TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY(batch_id) REFERENCES batches(id)
            )
            """,
            commit=True,
        )

        self._execute(
            """
            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                batch_id INTEGER NOT NULL,
                trainee_id INTEGER NOT NULL,
                session_date TEXT NOT NULL,
                session_label TEXT NOT NULL,
                status TEXT NOT NULL,
                recorded_at TEXT NOT NULL,
                FOREIGN KEY(batch_id) REFERENCES batches(id),
                FOREIGN KEY(trainee_id) REFERENCES users(id)
            )
            """,
            commit=True,
        )

        self._execute(
            """
            CREATE TABLE IF NOT EXISTS feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                training_id INTEGER NOT NULL,
                batch_id INTEGER NOT NULL,
                trainee_id INTEGER NOT NULL,
                session_label TEXT,
                content_quality INTEGER NOT NULL,
                trainer_knowledge INTEGER NOT NULL,
                practical_sessions INTEGER NOT NULL,
                infrastructure INTEGER NOT NULL,
                learning_outcome INTEGER NOT NULL,
                suggestions TEXT,
                anonymous INTEGER NOT NULL DEFAULT 0,
                submitted_at TEXT NOT NULL,
                FOREIGN KEY(training_id) REFERENCES trainings(id),
                FOREIGN KEY(batch_id) REFERENCES batches(id),
                FOREIGN KEY(trainee_id) REFERENCES users(id)
            )
            """,
            commit=True,
        )
        cursor = self.connection.cursor()
        if not _table_has_column(cursor, "feedback", "session_label"):
            self._execute("ALTER TABLE feedback ADD COLUMN session_label TEXT", commit=True)

        self._execute(
            """
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                role TEXT,
                action TEXT NOT NULL,
                details TEXT,
                ip_address TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
            """,
            commit=True,
        )

        self._execute(
            """
            CREATE TABLE IF NOT EXISTS timetable_files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                batch_id INTEGER NOT NULL,
                file_name TEXT NOT NULL,
                file_type TEXT NOT NULL,
                drive_file_id TEXT,
                local_file_path TEXT,
                uploaded_by INTEGER NOT NULL,
                uploaded_at TEXT NOT NULL,
                FOREIGN KEY(batch_id) REFERENCES batches(id),
                FOREIGN KEY(uploaded_by) REFERENCES users(id)
            )
            """,
            commit=True,
        )

    def fetch_one(self, sql: str, parameters: tuple = ()) -> Dict[str, Any]:
        cursor = self._execute(sql, parameters)
        row = cursor.fetchone()
        return dict(row) if row else None

    def fetch_all(self, sql: str, parameters: tuple = ()) -> List[Dict[str, Any]]:
        cursor = self._execute(sql, parameters)
        return [dict(row) for row in cursor.fetchall()]

    def execute_commit(self, sql: str, parameters: tuple = ()) -> int:
        cursor = self._execute(sql, parameters, commit=True)
        return cursor.lastrowid

    def encrypt_value(self, plaintext: str) -> str:
        return encrypt_text(plaintext, self.settings.encryption_key)

    def decrypt_value(self, ciphertext: str) -> str:
        return decrypt_text(ciphertext, self.settings.encryption_key)
