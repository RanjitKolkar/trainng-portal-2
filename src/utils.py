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


def generate_bulk_upload_template() -> BytesIO:
    users = pd.DataFrame([
        {
            "role": "Trainer",
            "email": "trainer1@nfsu-goa.edu",
            "password": "Trainer123!",
            "first_name": "Trainer",
            "last_name": "One",
            "designation": "Faculty",
            "organization": "NFSU Goa",
            "place": "Goa",
            "active": 1,
        },
        {
            "role": "Trainee",
            "email": "trainee1@nfsu-goa.edu",
            "password": "Trainee123!",
            "first_name": "Trainee",
            "last_name": "One",
            "designation": "Student",
            "organization": "NFSU Goa",
            "place": "Goa",
            "active": 1,
        },
    ])
    trainings = pd.DataFrame([
        {
            "name": "Web Development Bootcamp",
            "description": "Full stack web development training.",
            "start_date": "2026-08-01",
            "end_date": "2026-08-30",
            "metadata": "{}",
        },
        {
            "name": "Data Science Essentials",
            "description": "Hands-on analytics and machine learning.",
            "start_date": "2026-09-01",
            "end_date": "2026-09-30",
            "metadata": "{}",
        },
    ])
    batches = pd.DataFrame([
        {
            "training_name": "Web Development Bootcamp",
            "batch_name": "Batch A",
            "trainer_email": "trainer1@nfsu-goa.edu",
            "start_date": "2026-08-01",
            "end_date": "2026-08-30",
            "active": 1,
        },
        {
            "training_name": "Data Science Essentials",
            "batch_name": "Batch Alpha",
            "trainer_email": "trainer1@nfsu-goa.edu",
            "start_date": "2026-09-01",
            "end_date": "2026-09-30",
            "active": 1,
        },
    ])

    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        users.to_excel(writer, sheet_name="users", index=False)
        trainings.to_excel(writer, sheet_name="trainings", index=False)
        batches.to_excel(writer, sheet_name="batches", index=False)
    buffer.seek(0)
    return buffer


def serialize_session(user: dict) -> dict:
    return {k: str(v) for k, v in user.items() if k != "password_hash"}
