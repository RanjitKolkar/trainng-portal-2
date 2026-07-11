import hashlib
import base64
from cryptography.fernet import Fernet, InvalidToken


def derive_key(master_key: bytes) -> bytes:
    salt = b"training-portal-salt-2026"
    digest = hashlib.pbkdf2_hmac("sha256", master_key, salt, 390000, dklen=32)
    return base64.urlsafe_b64encode(digest)


def get_fernet(master_key: bytes) -> Fernet:
    if isinstance(master_key, str):
        master_key = master_key.encode("utf-8")
    if len(master_key) == 44:
        return Fernet(master_key)
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(master_key).digest()))


def encrypt_text(plaintext: str, master_key: bytes) -> str:
    f = get_fernet(master_key)
    token = f.encrypt(plaintext.encode("utf-8"))
    return token.decode("utf-8")


def decrypt_text(ciphertext: str, master_key: bytes) -> str:
    f = get_fernet(master_key)
    try:
        return f.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        raise ValueError("Unable to decrypt content: invalid key or corrupted data")


def compute_sha256(content: bytes) -> str:
    sha = hashlib.sha256()
    sha.update(content)
    return sha.hexdigest()


def generate_batch_key(training_name: str, batch_number: str, master_key: bytes) -> bytes:
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        f"{training_name}:{batch_number}".encode("utf-8"),
        hashlib.sha256(master_key).digest(),
        250000,
        dklen=32,
    )
    return base64.urlsafe_b64encode(digest)
