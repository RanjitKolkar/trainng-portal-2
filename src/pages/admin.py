import streamlit as st
from datetime import datetime
from src.storage import create_storage
from src.encryption import generate_batch_key
from src.utils import export_dataframe_to_excel, export_table_to_pdf
import pandas as pd


def render_admin_portal(st_module, db, auth, audit_logger, settings):
    st_module.title("Administrator Dashboard")
    st_module.markdown("Manage trainings, batches, users, reports, and audit logs.")

    counts = {
        "Total Trainings": db.fetch_one("SELECT COUNT(1) AS count FROM trainings")["count"],
        "Total Batches": db.fetch_one("SELECT COUNT(1) AS count FROM batches")["count"],
        "Total Trainers": db.fetch_one("SELECT COUNT(1) AS count FROM users WHERE role = 'Trainer'")["count"],
        "Total Trainees": db.fetch_one("SELECT COUNT(1) AS count FROM users WHERE role = 'Trainee'")["count"],
        "Materials Uploaded": db.fetch_one("SELECT COUNT(1) AS count FROM materials")["count"],
    }

    tabs = st_module.tabs([
        "Overview",
        "Training & Batch",
        "Enrollment",
        "Schedule",
        "Attendance",
        "Feedback",
        "Users",
        "Audit",
    ])

    with tabs[0]:
        st_module.subheader("Overview")
        cols = st_module.columns(5)
        for index, (label, value) in enumerate(counts.items()):
            cols[index].metric(label, value)

    with tabs[1]:
        st_module.subheader("Create Training Program")
        with st_module.form(key="create_training"):
            training_name = st_module.text_input("Training Name")
            description = st_module.text_area("Description")
            start_date = st_module.date_input("Start Date")
            end_date = st_module.date_input("End Date")
            submit_training = st_module.form_submit_button("Create Training")
        if submit_training:
            if not training_name:
                st_module.error("Training name is required.")
            else:
                db.execute_commit(
                    "INSERT INTO trainings (name, description, start_date, end_date, metadata, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (training_name.strip(), description.strip(), start_date.isoformat(), end_date.isoformat(), None, datetime.utcnow().isoformat()),
                )
                audit_logger.log(None, "Administrator", "Create Training", f"Training '{training_name}' created")
                st_module.success("Training program created successfully.")

        st_module.markdown("---")
        st_module.subheader("Create Batch")
        trainings = db.fetch_all("SELECT id, name FROM trainings ORDER BY name")
        trainer_list = db.fetch_all("SELECT id, first_name, last_name, email FROM users WHERE role = 'Trainer' AND active = 1 ORDER BY email")
        with st_module.form(key="create_batch"):
            training_id = st_module.selectbox("Training", [t["id"] for t in trainings], format_func=lambda x: next((t["name"] for t in trainings if t["id"] == x), ""))
            batch_name = st_module.text_input("Batch Name")
            trainer_id = st_module.selectbox("Assign Trainer", [0] + [t["id"] for t in trainer_list], format_func=lambda x: "Unassigned" if x == 0 else next((f"{t['first_name']} {t['last_name']} ({t['email']})" for t in trainer_list if t["id"] == x), ""))
            start_date = st_module.date_input("Start Date")
            end_date = st_module.date_input("End Date")
            submit_batch = st_module.form_submit_button("Create Batch")
        if submit_batch:
            if not batch_name:
                st_module.error("Batch name is required.")
            else:
                db.execute_commit(
                    "INSERT INTO batches (training_id, batch_name, trainer_id, start_date, end_date, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (training_id, batch_name.strip(), trainer_id if trainer_id != 0 else None, start_date.isoformat(), end_date.isoformat(), datetime.utcnow().isoformat()),
                )
                audit_logger.log(None, "Administrator", "Create Batch", f"Batch '{batch_name}' created")
                st_module.success("Batch created successfully.")

    with tabs[2]:
        st_module.subheader("Enroll Trainees")
        batches = db.fetch_all("SELECT b.id, b.batch_name, t.name AS training_name FROM batches b JOIN trainings t ON b.training_id = t.id WHERE b.active = 1 ORDER BY t.name, b.batch_name")
        trainees = db.fetch_all("SELECT id, first_name, last_name, email FROM users WHERE role = 'Trainee' AND active = 1 ORDER BY email")
        if not batches:
            st_module.info("Create a batch first before enrolling trainees.")
        elif not trainees:
            st_module.info("No active trainees are available for enrollment.")
        else:
            with st_module.form(key="enroll_trainees"):
                batch_id = st_module.selectbox("Batch", [b["id"] for b in batches], format_func=lambda x: next((f"{b['training_name']} / {b['batch_name']}" for b in batches if b["id"] == x), ""))
                selected_trainees = st_module.multiselect(
                    "Trainees to enroll",
                    [f"{t['first_name']} {t['last_name']} ({t['email']})" for t in trainees],
                    key="trainee_enroll_list",
                )
                submit_enroll = st_module.form_submit_button("Enroll Selected Trainees")
            if submit_enroll:
                if not selected_trainees:
                    st_module.error("Select at least one trainee to enroll.")
                else:
                    enrolled_count = 0
                    for trainee_label in selected_trainees:
                        email = trainee_label.split("(")[-1].rstrip(")")
                        trainee = next((t for t in trainees if t["email"] == email), None)
                        if not trainee:
                            continue
                        existing = db.fetch_one("SELECT id FROM enrollment WHERE batch_id = ? AND trainee_id = ?", (batch_id, trainee["id"]))
                        if existing:
                            continue
                        db.execute_commit(
                            "INSERT INTO enrollment (batch_id, trainee_id, enrolled_at, status) VALUES (?, ?, ?, ?)",
                            (batch_id, trainee["id"], datetime.utcnow().isoformat(), "Active"),
                        )
                        audit_logger.log(None, "Administrator", "Enroll Trainee", f"Enrolled {trainee['email']} into batch {batch_id}")
                        enrolled_count += 1
                    st_module.success(f"{enrolled_count} trainee(s) enrolled successfully.")

    with tabs[3]:
        st_module.subheader("Timetable & PDF Schedule")
        active_batches = db.fetch_all("SELECT b.id, b.batch_name, t.name AS training_name FROM batches b JOIN trainings t ON b.training_id = t.id WHERE b.active = 1 ORDER BY t.name, b.batch_name")
        if not active_batches:
            st_module.info("Create a batch first before uploading schedules.")
        else:
            with st_module.form(key="upload_schedule"):
                batch_id = st_module.selectbox("Batch", [b["id"] for b in active_batches], format_func=lambda x: next((f"{b['training_name']} / {b['batch_name']}" for b in active_batches if b["id"] == x), ""))
                schedule_title = st_module.text_input("Schedule Title")
                pdf_file = st_module.file_uploader("Upload Schedule PDF", type=["pdf"], key="schedule_pdf")
                submit_schedule = st_module.form_submit_button("Upload Schedule")
            if submit_schedule:
                if not pdf_file or not schedule_title:
                    st_module.error("Schedule title and PDF file are required.")
                else:
                    storage = None
                    try:
                        from src.storage import create_storage
                        storage = create_storage(settings)
                    except Exception:
                        storage = None
                    if storage is None:
                        st_module.error("Unable to store the schedule file. Check configuration.")
                    else:
                        batch_info = next((b for b in active_batches if b["id"] == batch_id), None)
                        result = storage.upload_encrypted_file(
                            data_bytes=pdf_file.read(),
                            file_name=pdf_file.name,
                            training_name=batch_info["training_name"],
                            batch_name=batch_info["batch_name"],
                            module_name="Schedule",
                            topic=schedule_title,
                            batch_key=generate_batch_key(batch_info["training_name"], batch_info["batch_name"], settings.encryption_key),
                        )
                        db.execute_commit(
                            "INSERT INTO timetable_files (batch_id, file_name, file_type, drive_file_id, local_file_path, uploaded_by, uploaded_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                            (
                                batch_id,
                                pdf_file.name,
                                pdf_file.type or "application/pdf",
                                result.get("drive_file_id"),
                                result.get("drive_file_id"),
                                auth.get_current_user(st_module.session_state)["id"],
                                datetime.utcnow().isoformat(),
                            ),
                        )
                        audit_logger.log(None, "Administrator", "Upload Schedule", f"Uploaded schedule {pdf_file.name} for batch {batch_id}")
                        st_module.success("Schedule uploaded successfully.")

        schedules = db.fetch_all("SELECT tf.id, b.batch_name, t.name AS training_name, tf.file_name, tf.uploaded_at FROM timetable_files tf JOIN batches b ON tf.batch_id = b.id JOIN trainings t ON b.training_id = t.id ORDER BY tf.uploaded_at DESC LIMIT 50")
        if schedules:
            st_module.table(schedules)
            for schedule in schedules:
                st_module.write(f"{schedule['training_name']} / {schedule['batch_name']} - {schedule['file_name']} ({schedule['uploaded_at']})")

    with tabs[4]:
        st_module.subheader("Attendance Management")
        batch_options = db.fetch_all("SELECT b.id, b.batch_name, t.name AS training_name FROM batches b JOIN trainings t ON b.training_id = t.id WHERE b.active = 1 ORDER BY t.name, b.batch_name")
        if not batch_options:
            st_module.info("Create a batch first before managing attendance.")
        else:
            selected_batch = st_module.selectbox("Select Batch", [b["id"] for b in batch_options], format_func=lambda x: next((f"{b['training_name']} / {b['batch_name']}" for b in batch_options if b["id"] == x), ""), key="attendance_batch")
            session_label = st_module.text_input("Session Label")
            session_date = st_module.date_input("Session Date")
            trainees_for_batch = db.fetch_all("SELECT u.id, u.first_name, u.last_name, u.email FROM users u JOIN enrollment e ON u.id = e.trainee_id WHERE e.batch_id = ? ORDER BY u.email", (selected_batch,))
            if trainees_for_batch:
                rows = []
                for trainee in trainees_for_batch:
                    status = st_module.selectbox(
                        f"{trainee['first_name']} {trainee['last_name']} ({trainee['email']})",
                        ["Present", "Absent"],
                        index=0,
                        key=f"attendance_{trainee['id']}",
                    )
                    rows.append((trainee, status))
                if st_module.button("Save Attendance"):
                    for trainee, status in rows:
                        db.execute_commit(
                            "INSERT INTO attendance (batch_id, trainee_id, session_date, session_label, status, recorded_at) VALUES (?, ?, ?, ?, ?, ?)",
                            (selected_batch, trainee["id"], session_date.isoformat(), session_label or f"Session {session_date}", status, datetime.utcnow().isoformat()),
                        )
                    audit_logger.log(None, "Administrator", "Update Attendance", f"Updated attendance for batch {selected_batch} session {session_label}")
                    st_module.success("Attendance recorded successfully.")
            else:
                st_module.info("No trainees are enrolled in this batch yet.")

    with tabs[5]:
        st_module.subheader("Session Feedback Reports")
        feedback_rows = db.fetch_all("SELECT f.session_label, t.name AS training_name, b.batch_name, u.first_name || ' ' || u.last_name AS trainee, f.content_quality, f.trainer_knowledge, f.practical_sessions, f.infrastructure, f.learning_outcome, f.suggestions, f.anonymous, f.submitted_at FROM feedback f JOIN trainings t ON f.training_id = t.id JOIN batches b ON f.batch_id = b.id JOIN users u ON f.trainee_id = u.id ORDER BY f.submitted_at DESC LIMIT 200")
        if feedback_rows:
            df_feedback = pd.DataFrame(feedback_rows)
            st_module.dataframe(df_feedback)
            report = export_dataframe_to_excel(df_feedback)
            st_module.download_button("Download Feedback Report", report, file_name="feedback_report.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        else:
            st_module.info("No feedback submitted yet.")

    with tabs[6]:
        st_module.subheader("User Management")
        users = db.fetch_all("SELECT id, email, role, active FROM users ORDER BY created_at DESC LIMIT 200")
        df = pd.DataFrame(users)
        if not df.empty:
            df["Status"] = df["active"].map({1: "Enabled", 0: "Disabled"})
            st_module.dataframe(df[["email", "role", "Status"]])
            user_id = st_module.number_input("User ID", min_value=1, step=1)
            action = st_module.selectbox("Action", ["Enable", "Disable"])
            if st_module.button("Apply"):
                if action == "Enable":
                    db.execute_commit("UPDATE users SET active = 1 WHERE id = ?", (user_id,))
                else:
                    db.execute_commit("UPDATE users SET active = 0 WHERE id = ?", (user_id,))
                audit_logger.log(None, "Administrator", f"{action} User", f"User id {user_id} {action.lower()}d")
                st_module.success(f"User {action.lower()}d successfully.")
        else:
            st_module.info("No users found yet.")

    with tabs[7]:
        st_module.subheader("Audit Logs")
        logs = audit_logger.recent(100)
        if logs:
            st_module.table(logs)
            report = export_table_to_pdf("Audit Log Report", logs, ["created_at", "role", "action", "details"])
            st_module.download_button("Download Audit PDF", report, file_name="audit_logs.pdf", mime="application/pdf")
        else:
            st_module.info("No audit events logged yet.")
