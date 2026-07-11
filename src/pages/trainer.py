import os
import streamlit as st
from datetime import datetime
from src.storage import DriveStorage
from src.encryption import compute_sha256, generate_batch_key
from src.utils import safe_filename


def render_trainer_portal(st_module, db, auth, audit_logger, settings):
    user = auth.get_current_user(st_module.session_state)
    st_module.title("Trainer Dashboard")
    st_module.markdown("Upload training materials and review assigned batch performance.")

    assignments = db.fetch_all(
        "SELECT b.id AS batch_id, b.batch_name, t.id AS training_id, t.name AS training_name, b.start_date, b.end_date FROM batches b JOIN trainings t ON b.training_id = t.id WHERE b.trainer_id = ? AND b.active = 1",
        (user["id"],),
    )

    if not assignments:
        st_module.info("You have no active batch assignments.")
        return

    for assignment in assignments:
        st_module.subheader(f"{assignment['training_name']} - {assignment['batch_name']}")
        st_module.write(f"Batch start: {assignment['start_date']} | end: {assignment['end_date']}")

    with st_module.expander("Upload Study Materials"):
        training_id = st_module.selectbox("Training", [a["training_id"] for a in assignments], format_func=lambda x: next((a["training_name"] for a in assignments if a["training_id"] == x), ""))
        batch_id = st_module.selectbox("Batch", [a["batch_id"] for a in assignments], format_func=lambda x: next((a["batch_name"] for a in assignments if a["batch_id"] == x), ""))
        module_name = st_module.text_input("Module Name")
        topic = st_module.text_input("Topic")
        files = st_module.file_uploader("Select files", accept_multiple_files=True, type=["pdf","docx","ppt","pptx","xls","xlsx","csv","png","jpg","jpeg","zip","mp4","mov"], key="material_upload")
        upload_button = st_module.button("Upload Files")

        if upload_button and files:
            batch_info = next((a for a in assignments if a["batch_id"] == batch_id), None)
            if not batch_info:
                st_module.error("Invalid batch selection.")
            else:
                drive = None
                try:
                    drive = DriveStorage(settings)
                except Exception as exc:
                    st_module.error("Google Drive configuration is missing or invalid. File upload is unavailable.")
                    return
                batch_key = generate_batch_key(batch_info["training_name"], batch_info["batch_name"], settings.encryption_key)
                for uploaded_file in files:
                    filename = safe_filename(uploaded_file.name)
                    content = uploaded_file.read()
                    file_hash = compute_sha256(content)
                    result = drive.upload_encrypted_file(
                        data_bytes=content,
                        file_name=filename,
                        training_name=batch_info["training_name"],
                        batch_name=batch_info["batch_name"],
                        module_name=module_name,
                        topic=topic,
                        batch_key=batch_key,
                    )
                    now = datetime.utcnow().isoformat()
                    db.execute_commit(
                        "INSERT INTO materials (file_name, file_type, training_id, batch_id, module_name, topic, drive_file_id, file_hash, uploaded_by, uploaded_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            filename,
                            uploaded_file.type or "application/octet-stream",
                            training_id,
                            batch_id,
                            module_name.strip(),
                            topic.strip(),
                            result["drive_file_id"],
                            file_hash,
                            user["id"],
                            now,
                        ),
                    )
                    audit_logger.log(user_id=user["id"], role="Trainer", action="Upload Material", details=f"Uploaded {filename} to batch {batch_info['batch_name']}")
                st_module.success("Files uploaded and encrypted successfully.")

    with st_module.expander("Batch Summary"):
        materials = db.fetch_all(
            "SELECT m.file_name, m.topic, m.module_name, m.uploaded_at FROM materials m WHERE m.uploaded_by = ? ORDER BY m.uploaded_at DESC LIMIT 50",
            (user["id"],),
        )
        st_module.write(f"Materials uploaded: {len(materials)}")
        st_module.table(materials)
