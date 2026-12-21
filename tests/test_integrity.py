from fim.integrity import get_or_create_secret, sign_database, verify_database


def test_sign_and_verify_ok(tmp_path):
    db_path = tmp_path / "baseline.db"
    db_path.write_bytes(b"fake database content")
    secret = get_or_create_secret(tmp_path / ".secret")

    sign_database(db_path, secret)
    assert verify_database(db_path, secret) is True


def test_verify_fails_if_db_tampered_after_signing(tmp_path):
    db_path = tmp_path / "baseline.db"
    db_path.write_bytes(b"original content")
    secret = get_or_create_secret(tmp_path / ".secret")
    sign_database(db_path, secret)

    db_path.write_bytes(b"tampered content, attacker edited baseline")
    assert verify_database(db_path, secret) is False


def test_verify_fails_without_signature_file(tmp_path):
    db_path = tmp_path / "baseline.db"
    db_path.write_bytes(b"content")
    secret = get_or_create_secret(tmp_path / ".secret")
    assert verify_database(db_path, secret) is False


def test_get_or_create_secret_is_stable(tmp_path):
    secret_path = tmp_path / ".secret"
    s1 = get_or_create_secret(secret_path)
    s2 = get_or_create_secret(secret_path)
    assert s1 == s2
