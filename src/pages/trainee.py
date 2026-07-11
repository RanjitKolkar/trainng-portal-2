import streamlit as st
from datetime import datetime
from src.storage import create_storage
from src.encryption import generate_batch_key
from src.utils import export_dataframe_to_excel
import pandas as pd


def render_trainee_portal(st_module, db, auth, audit_logger, settings):
    user = auth.get_current_user(st_module.session_state)
    st_module.title("Trainee Dashboard")
    st_module.markdown("Access your batch materials, timetable, attendance, and feedback.")

    profile_info = {
        "Name": f"{user.get('first_name', '')} {user.get('last_name', '')}".strip(),
        "Designation": user.get("designation", "Trainee"),
        "Organization": user.get("organization", "N/A"),
        "Place": user.get("place", "N/A"),
        "Email": user.get("email", "")
    }
    with st_module.expander("Profile Summary", expanded=True):
        cols = st_module.columns([2, 3])
        for idx, (label, value) in enumerate(profile_info.items()):
            cols[idx % 2].markdown(f"**{label}:** {value}")

    enrollment = db.fetch_all(
        "SELECT e.batch_id, b.batch_name, t.id AS training_id, t.name AS training_name, b.start_date, b.end_date FROM enrollment e JOIN batches b ON e.batch_id = b.id JOIN trainings t ON b.training_id = t.id WHERE e.trainee_id = ? AND e.status = 'Active'",
        (user["id"],),
    )

    if not enrollment:
        st_module.info("You are not enrolled in any active batch yet.")
        return

    batch = enrollment[0]
    st_module.subheader(f"Assigned Training: {batch['training_name']} | {batch['batch_name']}")
    st_module.write(f"Batch period: {batch['start_date']} to {batch['end_date']}")

    tabs = st_module.tabs(["Profile", "Materials", "Timetable", "Attendance", "Feedback"])

    with tabs[0]:
        st_module.subheader("Trainee Profile")
        profile_info = {
            "Name": f"{user.get('first_name', '')} {user.get('last_name', '')}".strip(),
            "Designation": user.get("designation", "Trainee"),
            "Organization": user.get("organization", "N/A"),
            "Place": user.get("place", "N/A"),
            "Email": user.get("email", ""),
        }
        cols = st_module.columns(2)
        for idx, (label, value) in enumerate(profile_info.items()):
            cols[idx % 2].markdown(f"**{label}:** {value}")

    with tabs[1]:
        st_module.subheader("Available Study Materials")
        materials = db.fetch_all(
            "SELECT id, file_name, module_name, topic, uploaded_at, drive_file_id FROM materials WHERE training_id = ? AND batch_id = ? ORDER BY uploaded_at DESC",
            (batch["training_id"], batch["batch_id"]),
        )
        if materials:
            for material in materials:
                row = st_module.columns([4, 2, 2, 2, 2, 2])
                row[0].write(material["file_name"])
                row[1].write(material["module_name"])
                row[2].write(material["topic"])
                row[3].write(material["uploaded_at"])
                if row[4].button("Download", key=f"download_{material['id']}"):
                    try:
                        storage = create_storage(settings)
                        batch_key = generate_batch_key(batch["training_name"], batch["batch_name"], settings.encryption_key)
                        file_bytes = storage.download_encrypted_file(material["drive_file_id"], batch_key)
                        st_module.download_button(
                            label="Download Decrypted",
                            data=file_bytes,
                            file_name=material["file_name"],
                            mime_type="application/octet-stream",
                        )
                        audit_logger.log(user_id=user["id"], role="Trainee", action="Download Material", details=material["file_name"])
                    except Exception:
                        st_module.error("Unable to download or decrypt the file. Contact your administrator.")
        else:
            st_module.info("No materials available for this batch.")

    with tabs[2]:
        st_module.subheader("Timetable")
        timetable = db.fetch_all(
            "SELECT session_date, session_time, faculty_name, topic, venue, remarks FROM timetable WHERE batch_id = ? ORDER BY session_date ASC",
            (batch["batch_id"],),
        )
        if timetable:
            st_module.table(timetable)
        else:
            st_module.info("No timetable entries scheduled yet.")

    with tabs[3]:
        st_module.subheader("Attendance Summary")
        attendance_records = db.fetch_all(
            "SELECT session_date, session_label, status FROM attendance WHERE batch_id = ? AND trainee_id = ? ORDER BY session_date DESC",
            (batch["batch_id"], user["id"]),
        )
        if attendance_records:
            df = pd.DataFrame(attendance_records)
            present = df["status"].str.lower().eq("present").sum()
            percentage = round((present / len(df)) * 100, 2) if len(df) else 0.0
            st_module.metric("Attendance Percentage", f"{percentage}%")
            st_module.table(df)
            report = export_dataframe_to_excel(df)
            st_module.download_button("Download Attendance Report", report, file_name="attendance_report.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        else:
            st_module.info("Attendance records are not available yet.")

    with tabs[4]:
        st_module.subheader("Submit Feedback")
        with st_module.form(key="feedback_form"):
            content_quality = st_module.slider("Content Quality", 1, 5, 4)
            trainer_knowledge = st_module.slider("Trainer Knowledge", 1, 5, 4)
            practical_sessions = st_module.slider("Practical Sessions", 1, 5, 4)
            infrastructure = st_module.slider("Infrastructure", 1, 5, 4)
            learning_outcome = st_module.slider("Learning Outcome", 1, 5, 4)
            anonymous = st_module.checkbox("Submit anonymously")
            suggestions = st_module.text_area("Suggestions / Comments")
            send_feedback = st_module.form_submit_button("Submit Feedback")

        if send_feedback:
            db.execute_commit(
                "INSERT INTO feedback (training_id, batch_id, trainee_id, content_quality, trainer_knowledge, practical_sessions, infrastructure, learning_outcome, suggestions, anonymous, submitted_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    batch["training_id"],
                    batch["batch_id"],
                    user["id"],
                    content_quality,
                    trainer_knowledge,
                    practical_sessions,
                    infrastructure,
                    learning_outcome,
                    suggestions.strip(),
                    1 if anonymous else 0,
                    datetime.utcnow().isoformat(),
                ),
            )
            audit_logger.log(user_id=user["id"], role="Trainee", action="Submit Feedback", details=f"Batch {batch['batch_name']}")
            st_module.success("Feedback submitted. Thank you.")
