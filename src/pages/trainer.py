import os
import streamlit as st
from datetime import datetime
from src.storage import create_storage
from src.encryption import compute_sha256, generate_batch_key
from src.utils import safe_filename


def render_trainer_portal(st_module, db, auth, audit_logger, settings):
    user = auth.get_current_user(st_module.session_state)
    st_module.title("Trainer Dashboard")
    st_module.markdown("Upload training materials and review assigned batch performance.")

    profile_info = {
        "Name": f"{user.get('first_name', '')} {user.get('last_name', '')}".strip(),
        "Designation": user.get("designation", "Trainer"),
        "Organization": user.get("organization", "N/A"),
        "Place": user.get("place", "N/A"),
        "Email": user.get("email", "")
    }
    with st_module.expander("Profile Summary", expanded=True):
        cols = st_module.columns([2, 3])
        for idx, (label, value) in enumerate(profile_info.items()):
            cols[idx % 2].markdown(f"**{label}:** {value}")

    assignments = db.fetch_all(
        "SELECT b.id AS batch_id, b.batch_name, t.id AS training_id, t.name AS training_name, b.start_date, b.end_date FROM batches b JOIN trainings t ON b.training_id = t.id WHERE b.trainer_id = ? AND b.active = 1",
        (user["id"],),
    )

    if not assignments:
        st_module.info("You have no active batch assignments.")
        return

    tabs = st_module.tabs(["Profile", "Assignments", "Upload Materials", "Summary"])

    with tabs[0]:
        st_module.subheader("Trainer Profile")
        profile_info = {
            "Name": f"{user.get('first_name', '')} {user.get('last_name', '')}".strip(),
            "Designation": user.get("designation", "Trainer"),
            "Organization": user.get("organization", "N/A"),
            "Place": user.get("place", "N/A"),
            "Email": user.get("email", ""),
        }
        cols = st_module.columns(2)
        for idx, (label, value) in enumerate(profile_info.items()):
            cols[idx % 2].markdown(f"**{label}:** {value}")

    with tabs[1]:
        st_module.subheader("Batch Assignments")
        for assignment in assignments:
            st_module.markdown(f"**{assignment['training_name']}** — {assignment['batch_name']}")
            st_module.write(f"Batch start: {assignment['start_date']} | end: {assignment['end_date']}")
            st_module.markdown("---")

    with tabs[2]:
        st_module.subheader("Upload Study Materials")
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
                try:
                    drive = create_storage(settings)
                except Exception:
                    st_module.error("File storage is unavailable. Please check your configuration.")
                    return
                batch_key = generate_batch_key(batch_info["training_name"], batch_info["batch_name"], settings.encryption_key)
                upload_errors = []
                for uploaded_file in files:
                    filename = safe_filename(uploaded_file.name)
                    content = uploaded_file.read()
                    file_hash = compute_sha256(content)
                    try:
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
                    except Exception as exc:
                        upload_errors.append(f"{filename}: {exc}")

                if upload_errors:
                    st_module.error("Some files failed to upload:")
                    for message in upload_errors:
                        st_module.write(f"- {message}")
                    st_module.info(
                        "If you are using a service account, it must upload into a Shared Drive. "
                        "Provide a Shared Drive ID in .streamlit/secrets.toml under drive_shared_drive_id."
                    )
                else:
                    st_module.success("Files uploaded and encrypted successfully.")

    with tabs[3]:
        st_module.subheader("Batch Upload Summary")
        materials = db.fetch_all(
            "SELECT m.file_name, m.topic, m.module_name, m.uploaded_at FROM materials m WHERE m.uploaded_by = ? ORDER BY m.uploaded_at DESC LIMIT 50",
            (user["id"],),
        )
        st_module.write(f"Materials uploaded: {len(materials)}")
        st_module.table(materials)
