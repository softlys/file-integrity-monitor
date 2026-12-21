import fnmatch
from dataclasses import dataclass
from pathlib import Path

from fim.config import FIMConfig, WatchPath
from fim.db import FIMDatabase
from fim.hashing import compute_hash


@dataclass
class Change:
    path: str
    event_type: str  # added | modified | deleted
    severity: str
    old_hash: str | None = None
    new_hash: str | None = None


def _is_excluded(path: Path, exclude_patterns: list[str]) -> bool:
    return any(fnmatch.fnmatch(path.name, pattern) or fnmatch.fnmatch(str(path), pattern) for pattern in exclude_patterns)


def iter_files(watch_path: WatchPath, exclude_patterns: list[str]):
    root = Path(watch_path.path)
    if not root.exists():
        return
    if root.is_file():
        if not _is_excluded(root, exclude_patterns):
            yield root
        return

    pattern = "**/*" if watch_path.recursive else "*"
    for candidate in root.glob(pattern):
        if candidate.is_file() and not _is_excluded(candidate, exclude_patterns):
            yield candidate


def build_baseline(config: FIMConfig, db: FIMDatabase) -> int:
    """Строит baseline с нуля для всех отслеживаемых путей. Возвращает число файлов."""
    count = 0
    for watch_path in config.watch_paths:
        for file_path in iter_files(watch_path, config.exclude_patterns):
            file_hash = compute_hash(file_path, config.hash_algorithm)
            stat = file_path.stat()
            db.upsert_baseline(str(file_path), file_hash, stat.st_size, stat.st_mtime)
            count += 1
    return count


def scan_and_diff(config: FIMConfig, db: FIMDatabase) -> list[Change]:
    """
    Полное сравнение текущего состояния файлов с baseline.
    Находит добавленные, изменённые и удалённые файлы.
    """
    changes: list[Change] = []
    current_paths: set[str] = set()

    for watch_path in config.watch_paths:
        for file_path in iter_files(watch_path, config.exclude_patterns):
            path_str = str(file_path)
            current_paths.add(path_str)
            baseline_row = db.get_baseline(path_str)

            if baseline_row is None:
                file_hash = compute_hash(file_path, config.hash_algorithm)
                changes.append(Change(path=path_str, event_type="added", severity="medium", new_hash=file_hash))
                continue

            stat = file_path.stat()
            if config.quick_check_first and stat.st_size == baseline_row["size"] and stat.st_mtime == baseline_row["mtime"]:
                continue  # почти наверняка не изменился — пропускаем дорогое хэширование

            file_hash = compute_hash(file_path, config.hash_algorithm)
            if file_hash != baseline_row["hash"]:
                changes.append(
                    Change(
                        path=path_str,
                        event_type="modified",
                        severity="high",
                        old_hash=baseline_row["hash"],
                        new_hash=file_hash,
                    )
                )

    known_paths = db.get_all_baseline_paths()
    for missing_path in known_paths - current_paths:
        baseline_row = db.get_baseline(missing_path)
        changes.append(
            Change(path=missing_path, event_type="deleted", severity="high", old_hash=baseline_row["hash"] if baseline_row else None)
        )

    return changes


def apply_changes_to_baseline(config: FIMConfig, db: FIMDatabase, changes: list[Change]) -> None:
    """После обработки изменений (алертов) обновляет baseline, чтобы не поднимать те же алерты повторно."""
    for change in changes:
        if change.event_type == "deleted":
            db.delete_baseline(change.path)
        else:
            path = Path(change.path)
            if path.exists():
                stat = path.stat()
                db.upsert_baseline(change.path, change.new_hash, stat.st_size, stat.st_mtime)
