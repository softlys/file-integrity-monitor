from fim.db import FIMDatabase


def test_upsert_and_get_baseline(tmp_path):
    db = FIMDatabase(tmp_path / "test.db")
    db.upsert_baseline("/some/file.txt", "abc123", 100, 123456.0)

    row = db.get_baseline("/some/file.txt")
    assert row["hash"] == "abc123"
    assert row["size"] == 100
    db.close()


def test_upsert_preserves_first_seen(tmp_path):
    db = FIMDatabase(tmp_path / "test.db")
    db.upsert_baseline("/f.txt", "hash1", 10, 1.0)
    first = db.get_baseline("/f.txt")["first_seen"]

    db.upsert_baseline("/f.txt", "hash2", 20, 2.0)
    second = db.get_baseline("/f.txt")

    assert second["first_seen"] == first
    assert second["hash"] == "hash2"
    db.close()


def test_delete_baseline(tmp_path):
    db = FIMDatabase(tmp_path / "test.db")
    db.upsert_baseline("/f.txt", "hash1", 10, 1.0)
    db.delete_baseline("/f.txt")
    assert db.get_baseline("/f.txt") is None
    db.close()


def test_get_all_baseline_paths(tmp_path):
    db = FIMDatabase(tmp_path / "test.db")
    db.upsert_baseline("/a.txt", "h1", 1, 1.0)
    db.upsert_baseline("/b.txt", "h2", 2, 2.0)
    assert db.get_all_baseline_paths() == {"/a.txt", "/b.txt"}
    db.close()


def test_events_recorded_and_retrieved(tmp_path):
    db = FIMDatabase(tmp_path / "test.db")
    db.add_event("/a.txt", "modified", "high", old_hash="h1", new_hash="h2")
    events = db.get_recent_events()
    assert len(events) == 1
    assert events[0]["event_type"] == "modified"
    db.close()
