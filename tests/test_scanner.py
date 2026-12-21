from fim.config import FIMConfig, WatchPath
from fim.db import FIMDatabase
from fim.scanner import apply_changes_to_baseline, build_baseline, scan_and_diff


def _make_config(tmp_path, target_dir):
    return FIMConfig(
        watch_paths=[WatchPath(path=str(target_dir), recursive=True, backup_content=False)],
        db_path=str(tmp_path / "baseline.db"),
        log_path=str(tmp_path / "fim.log"),
        backup_dir=str(tmp_path / "backups"),
        secret_path=str(tmp_path / ".secret"),
    )


def test_build_baseline_counts_files(tmp_path):
    target = tmp_path / "target"
    target.mkdir()
    (target / "a.txt").write_text("hello")
    (target / "b.txt").write_text("world")

    config = _make_config(tmp_path, target)
    db = FIMDatabase(config.db_path)
    count = build_baseline(config, db)

    assert count == 2
    assert db.get_all_baseline_paths() == {str(target / "a.txt"), str(target / "b.txt")}
    db.close()


def test_scan_detects_modified_file(tmp_path):
    target = tmp_path / "target"
    target.mkdir()
    f = target / "a.txt"
    f.write_text("original")

    config = _make_config(tmp_path, target)
    db = FIMDatabase(config.db_path)
    build_baseline(config, db)

    f.write_text("tampered content")
    changes = scan_and_diff(config, db)

    assert len(changes) == 1
    assert changes[0].event_type == "modified"
    assert changes[0].path == str(f)
    db.close()


def test_scan_detects_added_file(tmp_path):
    target = tmp_path / "target"
    target.mkdir()
    (target / "a.txt").write_text("hello")

    config = _make_config(tmp_path, target)
    db = FIMDatabase(config.db_path)
    build_baseline(config, db)

    (target / "new_file.txt").write_text("i am new")
    changes = scan_and_diff(config, db)

    assert len(changes) == 1
    assert changes[0].event_type == "added"
    db.close()


def test_scan_detects_deleted_file(tmp_path):
    target = tmp_path / "target"
    target.mkdir()
    f = target / "a.txt"
    f.write_text("hello")

    config = _make_config(tmp_path, target)
    db = FIMDatabase(config.db_path)
    build_baseline(config, db)

    f.unlink()
    changes = scan_and_diff(config, db)

    assert len(changes) == 1
    assert changes[0].event_type == "deleted"
    db.close()


def test_scan_no_changes_when_nothing_modified(tmp_path):
    target = tmp_path / "target"
    target.mkdir()
    (target / "a.txt").write_text("stable content")

    config = _make_config(tmp_path, target)
    db = FIMDatabase(config.db_path)
    build_baseline(config, db)

    changes = scan_and_diff(config, db)
    assert changes == []
    db.close()


def test_apply_changes_updates_baseline_so_rescans_are_clean(tmp_path):
    target = tmp_path / "target"
    target.mkdir()
    f = target / "a.txt"
    f.write_text("original")

    config = _make_config(tmp_path, target)
    db = FIMDatabase(config.db_path)
    build_baseline(config, db)

    f.write_text("changed")
    changes = scan_and_diff(config, db)
    apply_changes_to_baseline(config, db, changes)

    second_scan = scan_and_diff(config, db)
    assert second_scan == []
    db.close()
