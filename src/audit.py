from datetime import datetime
from src.db import Database


class AuditLogger:
    def __init__(self, db: Database):
        self.db = db

    def log(self, user_id: int, role: str, action: str, details: str = None, ip_address: str = None) -> None:
        now = datetime.utcnow().isoformat()
        self.db.execute_commit(
            "INSERT INTO audit_logs (user_id, role, action, details, ip_address, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, role, action, details, ip_address, now),
        )

    def recent(self, limit: int = 50):
        return self.db.fetch_all(
            "SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT ?", (limit,)
        )
