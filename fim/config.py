from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class WatchPath:
    path: str
    recursive: bool = True
    backup_content: bool = False


@dataclass
class FIMConfig:
    watch_paths: list[WatchPath]
    exclude_patterns: list[str] = field(default_factory=list)
    scan_interval_seconds: int = 300
    hash_algorithm: str = "sha256"
    quick_check_first: bool = True
    notifications_enabled: bool = True
    db_path: str = "data/baseline.db"
    log_path: str = "data/fim.log"
    backup_dir: str = "data/backups"
    secret_path: str = "data/.fim_secret"


class ConfigError(Exception):
    pass


def load_config(path: str | Path) -> FIMConfig:
    path = Path(path)
    if not path.exists():
        raise ConfigError(f"Файл конфигурации не найден: {path}")

    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}

    if "watch_paths" not in raw or not raw["watch_paths"]:
        raise ConfigError("В конфиге должен быть указан хотя бы один путь в watch_paths")

    watch_paths = [
        WatchPath(
            path=wp["path"],
            recursive=wp.get("recursive", True),
            backup_content=wp.get("backup_content", False),
        )
        for wp in raw["watch_paths"]
    ]

    return FIMConfig(
        watch_paths=watch_paths,
        exclude_patterns=raw.get("exclude_patterns", []),
        scan_interval_seconds=raw.get("scan_interval_seconds", 300),
        hash_algorithm=raw.get("hash_algorithm", "sha256"),
        quick_check_first=raw.get("quick_check_first", True),
        notifications_enabled=raw.get("notifications_enabled", True),
        db_path=raw.get("db_path", "data/baseline.db"),
        log_path=raw.get("log_path", "data/fim.log"),
        backup_dir=raw.get("backup_dir", "data/backups"),
        secret_path=raw.get("secret_path", "data/.fim_secret"),
    )
