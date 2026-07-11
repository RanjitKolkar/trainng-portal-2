import streamlit as st
from datetime import datetime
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

    cols = st_module.columns(5)
    for index, (label, value) in enumerate(counts.items()):
        cols[index].metric(label, value)

    with st_module.expander("Create Training Program"):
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

    with st_module.expander("Create Batch"):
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

    with st_module.expander("User Management"):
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

    with st_module.expander("Audit Logs"):
        logs = audit_logger.recent(100)
        if logs:
            st_module.table(logs)
            report = export_table_to_pdf("Audit Log Report", logs, ["created_at", "role", "action", "details"])
            st_module.download_button("Download Audit PDF", report, file_name="audit_logs.pdf", mime="application/pdf")
        else:
            st_module.info("No audit events logged yet.")
