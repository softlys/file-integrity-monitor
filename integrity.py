import hashlib
import hmac
import secrets
from pathlib import Path


def get_or_create_secret(secret_path: str | Path) -> bytes:
    """
    Локальный секрет для подписи базы. Он лежит на том же диске, что и
    сама база, поэтому не защищает от злоумышленника с полным доступом
    к машине — но защищает от менее целенаправленной подмены (например,
    случайного редактирования базы или простого удаления записи вручную).
    Для серьёзной защиты секрет и/или сами подписи стоит хранить отдельно
    от контролируемой машины (см. "Ограничения" в README).
    """
    secret_path = Path(secret_path)
    if secret_path.exists():
        return secret_path.read_bytes()

    secret_path.parent.mkdir(parents=True, exist_ok=True)
    secret = secrets.token_bytes(32)
    secret_path.write_bytes(secret)
    try:
        secret_path.chmod(0o600)
    except (NotImplementedError, OSError):
        pass  # chmod ограниченно работает на Windows — не критично для демонстрации
    return secret


def sign_database(db_path: str | Path, secret: bytes) -> str:
    db_path = Path(db_path)
    digest = hmac.new(secret, db_path.read_bytes(), hashlib.sha256).hexdigest()
    sig_path = db_path.with_suffix(db_path.suffix + ".sig")
    sig_path.write_text(digest, encoding="utf-8")
    return digest


def verify_database(db_path: str | Path, secret: bytes) -> bool:
    db_path = Path(db_path)
    sig_path = db_path.with_suffix(db_path.suffix + ".sig")
    if not sig_path.exists():
        return False

    expected = sig_path.read_text(encoding="utf-8").strip()
    actual = hmac.new(secret, db_path.read_bytes(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, actual)
