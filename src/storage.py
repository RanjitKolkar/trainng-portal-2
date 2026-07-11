import io
import os
from typing import Dict, Optional
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseUpload, MediaIoBaseDownload
from src.encryption import compute_sha256, get_fernet
from src.config import Settings

SCOPES = ["https://www.googleapis.com/auth/drive.file", "https://www.googleapis.com/auth/drive.metadata"]


class DriveStorage:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.service = self._create_service()
        self.root_folder_id = self._ensure_root_folder()

    def _create_service(self):
        credentials = service_account.Credentials.from_service_account_file(
            self.settings.drive_service_account_json,
            scopes=SCOPES,
        )
        return build("drive", "v3", credentials=credentials, cache_discovery=False)

    def _ensure_root_folder(self) -> str:
        query = f"name = '{self.settings.drive_root_folder}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
        response = self.service.files().list(q=query, fields="files(id,name)").execute()
        items = response.get("files", [])
        if items:
            return items[0]["id"]
        metadata = {"name": self.settings.drive_root_folder, "mimeType": "application/vnd.google-apps.folder"}
        folder = self.service.files().create(body=metadata, fields="id").execute()
        return folder["id"]

    def create_folder(self, name: str, parent_id: Optional[str] = None) -> str:
        parent_id = parent_id or self.root_folder_id
        metadata = {
            "name": name,
            "mimeType": "application/vnd.google-apps.folder",
            "parents": [parent_id],
        }
        response = self.service.files().create(body=metadata, fields="id").execute()
        return response["id"]

    def upload_encrypted_file(
        self,
        data_bytes: bytes,
        file_name: str,
        training_name: str,
        batch_name: str,
        module_name: str,
        topic: str,
        batch_key: bytes,
    ) -> Dict[str, str]:
        folder_id = self._ensure_training_batch_folder(training_name, batch_name)
        encrypted_data = get_fernet(batch_key).encrypt(data_bytes)
        media = MediaIoBaseUpload(io.BytesIO(encrypted_data), mimetype="application/octet-stream", resumable=False)
        metadata = {"name": file_name, "parents": [folder_id]}
        file = self.service.files().create(body=metadata, media_body=media, fields="id").execute()
        return {
            "drive_file_id": file["id"],
            "file_hash": compute_sha256(encrypted_data),
        }

    def download_encrypted_file(self, drive_file_id: str, batch_key: bytes) -> bytes:
        request = self.service.files().get_media(fileId=drive_file_id)
        buffer = io.BytesIO()
        downloader = MediaIoBaseDownload(buffer, request)
        done = False
        while not done:
            status, done = downloader.next_chunk()
        encrypted_bytes = buffer.getvalue()
        return get_fernet(batch_key).decrypt(encrypted_bytes)

    def _ensure_training_batch_folder(self, training_name: str, batch_name: str) -> str:
        training_folder_id = self._ensure_named_child(self.root_folder_id, training_name)
        batch_folder_id = self._ensure_named_child(training_folder_id, batch_name)
        materials_folder_id = self._ensure_named_child(batch_folder_id, "Materials")
        return materials_folder_id

    def _ensure_named_child(self, parent_id: str, name: str) -> str:
        query = f"name = '{name}' and '{parent_id}' in parents and trashed = false"
        response = self.service.files().list(q=query, fields="files(id,name)").execute()
        items = response.get("files", [])
        if items:
            return items[0]["id"]
        metadata = {"name": name, "mimeType": "application/vnd.google-apps.folder", "parents": [parent_id]}
        result = self.service.files().create(body=metadata, fields="id").execute()
        return result["id"]
