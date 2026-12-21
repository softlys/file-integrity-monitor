import shutil
from pathlib import Path


class BackupError(Exception):
    pass


def _backup_location(backup_dir: str | Path, original_path: str) -> Path:
    # Отражаем оригинальную структуру пути внутри backup_dir. Используем anchor
    # (корень пути — "C:\\" на Windows, "/" на Linux/macOS), а не .drive, чтобы
    # это корректно работало на любой ОС, а не только там, где есть буква диска.
    original = Path(original_path)
    relative = original.relative_to(original.anchor) if original.is_absolute() else original
    return Path(backup_dir) / relative


def backup_file(backup_dir: str | Path, path: str) -> Path:
    source = Path(path)
    if not source.exists():
        raise BackupError(f"Файл для резервного копирования не найден: {path}")

    destination = _backup_location(backup_dir, path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)
    return destination


def restore_file(backup_dir: str | Path, path: str) -> Path:
    backup_path = _backup_location(backup_dir, path)
    if not backup_path.exists():
        raise BackupError(f"Резервная копия не найдена для: {path}")

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(backup_path, target)
    return target


def has_backup(backup_dir: str | Path, path: str) -> bool:
    return _backup_location(backup_dir, path).exists()
