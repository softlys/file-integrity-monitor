import logging
import time
from pathlib import Path

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from fim.alerts import alert
from fim.backup import backup_file
from fim.config import FIMConfig
from fim.db import FIMDatabase
from fim.hashing import compute_hash


class FIMEventHandler(FileSystemEventHandler):
    def __init__(self, config: FIMConfig, db: FIMDatabase, logger: logging.Logger, backup_paths: set[str]):
        self.config = config
        self.db = db
        self.logger = logger
        self.backup_paths = backup_paths  # пути, для которых включён backup_content

    def _should_backup(self, path: str) -> bool:
        return any(path.startswith(bp) for bp in self.backup_paths)

    def on_created(self, event):
        if event.is_directory:
            return
        path = event.src_path
        file_hash = compute_hash(Path(path), self.config.hash_algorithm)
        stat = Path(path).stat()
        self.db.upsert_baseline(path, file_hash, stat.st_size, stat.st_mtime)
        self.db.add_event(path, "added", "medium", new_hash=file_hash)
        alert(self.logger, path, "added", "medium", self.config.notifications_enabled)
        if self._should_backup(path):
            backup_file(self.config.backup_dir, path)

    def on_modified(self, event):
        if event.is_directory:
            return
        path = event.src_path
        baseline_row = self.db.get_baseline(path)
        if not Path(path).exists():
            return
        file_hash = compute_hash(Path(path), self.config.hash_algorithm)

        if baseline_row is not None and file_hash == baseline_row["hash"]:
            return  # ложное срабатывание (например, touch без реального изменения содержимого)

        old_hash = baseline_row["hash"] if baseline_row else None
        stat = Path(path).stat()
        self.db.upsert_baseline(path, file_hash, stat.st_size, stat.st_mtime)
        self.db.add_event(path, "modified", "high", old_hash=old_hash, new_hash=file_hash)
        alert(self.logger, path, "modified", "high", self.config.notifications_enabled)

    def on_deleted(self, event):
        if event.is_directory:
            return
        path = event.src_path
        baseline_row = self.db.get_baseline(path)
        old_hash = baseline_row["hash"] if baseline_row else None
        self.db.delete_baseline(path)
        self.db.add_event(path, "deleted", "high", old_hash=old_hash)
        alert(self.logger, path, "deleted", "high", self.config.notifications_enabled)

    def on_moved(self, event):
        if event.is_directory:
            return
        self.on_deleted(_FakeEvent(event.src_path, is_directory=False))
        self.on_created(_FakeEvent(event.dest_path, is_directory=False))


class _FakeEvent:
    """Небольшая обёртка, чтобы переиспользовать on_created/on_deleted для событий переименования."""

    def __init__(self, src_path: str, is_directory: bool):
        self.src_path = src_path
        self.is_directory = is_directory


def watch(config: FIMConfig, db: FIMDatabase, logger: logging.Logger) -> None:
    backup_paths = {wp.path for wp in config.watch_paths if wp.backup_content}
    handler = FIMEventHandler(config, db, logger, backup_paths)
    observer = Observer()

    for watch_path in config.watch_paths:
        root = Path(watch_path.path)
        if not root.exists():
            logger.warning(f"Путь не найден, пропускаю: {watch_path.path}")
            continue
        observer.schedule(handler, str(root), recursive=watch_path.recursive)

    observer.start()
    print("FIM запущен в режиме реального времени. Ctrl+C для остановки.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()
