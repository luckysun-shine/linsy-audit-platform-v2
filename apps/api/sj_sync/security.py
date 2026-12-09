import re

from cryptography.fernet import Fernet


def load_cipher(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_bytes(Fernet.generate_key())
    return Fernet(path.read_bytes())


def public_error(exc, *secrets) -> str:
    text = str(exc).strip() or exc.__class__.__name__
    for secret in secrets:
        if secret:
            text = text.replace(str(secret), "***")
    text = re.sub(r"(?i)(password|pwd)\s*[=:]\s*\S+", r"\1=***", text)
    return text[:2000]
