import json
import logging
from datetime import datetime, timezone
from pathlib import Path

SEVERITY_COLORS = {
    "low": "\033[36m",  # cyan
    "medium": "\033[33m",  # yellow
    "high": "\033[31m",  # red
}
RESET_COLOR = "\033[0m"


class JsonLinesHandler(logging.Handler):
    """Пишет каждое событие отдельной JSON-строкой — удобно парсить и грепать."""

    def __init__(self, log_path: str | Path):
        super().__init__()
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def emit(self, record: logging.LogRecord) -> None:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "message": record.getMessage(),
        }
        extra = getattr(record, "extra_fields", None)
        if extra:
            entry.update(extra)
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def setup_logger(log_path: str | Path) -> logging.Logger:
    logger = logging.getLogger("fim")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    logger.addHandler(JsonLinesHandler(log_path))
    return logger


def alert(logger: logging.Logger, path: str, event_type: str, severity: str, notifications_enabled: bool = True) -> None:
    message = f"[{event_type}] {path}"
    color = SEVERITY_COLORS.get(severity, "")
    print(f"{color}[{severity.upper()}]{RESET_COLOR} {message}")

    logger.info(message, extra={"extra_fields": {"path": path, "event_type": event_type, "severity": severity}})

    if notifications_enabled and severity in ("medium", "high"):
        _try_desktop_notification(event_type, path)


def _try_desktop_notification(event_type: str, path: str) -> None:
    try:
        from plyer import notification

        notification.notify(
            title="File Integrity Monitor",
            message=f"{event_type}: {path}",
            timeout=6,
        )
    except Exception:
        # Desktop-уведомления не критичны для работы монитора — если plyer
        # недоступен или платформа не поддерживается, просто продолжаем без них.
        pass
