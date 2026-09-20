import pytest

from fim.backup import BackupError, backup_file, has_backup, restore_file


def test_backup_and_restore_roundtrip(tmp_path):
    source_dir = tmp_path / "source"
    source_dir.mkdir()
    original = source_dir / "config.txt"
    original.write_text("original content")

    backup_dir = tmp_path / "backups"
    backup_file(backup_dir, str(original))
    assert has_backup(backup_dir, str(original))

    original.write_text("MALICIOUSLY MODIFIED")
    restore_file(backup_dir, str(original))

    assert original.read_text() == "original content"


def test_restore_raises_if_no_backup(tmp_path):
    backup_dir = tmp_path / "backups"
    with pytest.raises(BackupError):
        restore_file(backup_dir, str(tmp_path / "never_backed_up.txt"))


def test_backup_raises_if_source_missing(tmp_path):
    backup_dir = tmp_path / "backups"
    with pytest.raises(BackupError):
        backup_file(backup_dir, str(tmp_path / "does_not_exist.txt"))
