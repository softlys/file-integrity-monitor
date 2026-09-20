from fim.hashing import compute_hash, quick_signature


def test_compute_hash_deterministic(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("hello world")
    assert compute_hash(f) == compute_hash(f)


def test_compute_hash_changes_with_content(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("hello")
    h1 = compute_hash(f)
    f.write_text("hello world")
    h2 = compute_hash(f)
    assert h1 != h2


def test_quick_signature_reflects_size(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("short")
    size1, _ = quick_signature(f)
    f.write_text("a much longer piece of text than before")
    size2, _ = quick_signature(f)
    assert size2 > size1
