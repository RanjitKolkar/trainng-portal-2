import re
import pandas as pd
from io import BytesIO
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PASSWORD_REGEX = re.compile(
    r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[!@#$%^&*()_+\-=[\]{};':\",.<>/?]).{8,}$"
)


def is_valid_email(email: str) -> bool:
    return bool(EMAIL_REGEX.match(email))


def is_strong_password(password: str) -> bool:
    return bool(PASSWORD_REGEX.match(password))


def safe_filename(filename: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]", "_", filename)


def export_dataframe_to_excel(df: pd.DataFrame) -> BytesIO:
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False)
    buffer.seek(0)
    return buffer


def export_table_to_pdf(title: str, rows: list, columns: list) -> BytesIO:
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    styles = getSampleStyleSheet()
    story = [Paragraph(title, styles["Title"]), Spacer(1, 12)]
    bullet_style = styles["BodyText"]
    for row in rows:
        line = "<br/>".join(f"<b>{col}:</b> {row.get(col, '')}" for col in columns)
        story.append(Paragraph(line, bullet_style))
        story.append(Spacer(1, 8))
    doc.build(story)
    buffer.seek(0)
    return buffer


def serialize_session(user: dict) -> dict:
    return {k: str(v) for k, v in user.items() if k != "password_hash"}
