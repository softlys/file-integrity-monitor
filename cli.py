import argparse
import sys
from pathlib import Path

from fim.alerts import alert, setup_logger
from fim.backup import BackupError, backup_file, restore_file
from fim.config import ConfigError, load_config
from fim.db import FIMDatabase
from fim.integrity import get_or_create_secret, sign_database, verify_database
from fim.scanner import apply_changes_to_baseline, build_baseline, scan_and_diff


def cmd_init(args):
    config = load_config(args.config)
    db = FIMDatabase(config.db_path)
    print("Строю baseline (это может занять время в зависимости от объёма отслеживаемых файлов)...")
    count = build_baseline(config, db)

    for watch_path in config.watch_paths:
        if watch_path.backup_content:
            root = Path(watch_path.path)
            if root.is_file():
                backup_file(config.backup_dir, str(root))
            elif root.exists():
                for f in root.rglob("*") if watch_path.recursive else root.glob("*"):
                    if f.is_file():
                        backup_file(config.backup_dir, str(f))

    secret = get_or_create_secret(config.secret_path)
    sign_database(config.db_path, secret)
    db.close()
    print(f"Baseline построен: {count} файлов. База подписана.")


def cmd_scan(args):
    config = load_config(args.config)
    db = FIMDatabase(config.db_path)
    logger = setup_logger(config.log_path)

    changes = scan_and_diff(config, db)
    if not changes:
        print("Изменений не найдено — всё соответствует baseline.")
    else:
        for change in changes:
            alert(logger, change.path, change.event_type, change.severity, config.notifications_enabled)
            db.add_event(change.path, change.event_type, change.severity, change.old_hash, change.new_hash)

        if args.update:
            apply_changes_to_baseline(config, db, changes)
            secret = get_or_create_secret(config.secret_path)
            sign_database(config.db_path, secret)
            print(f"\nBaseline обновлён с учётом {len(changes)} изменений.")
        else:
            print(f"\nНайдено изменений: {len(changes)}. Baseline НЕ обновлён (запусти с --update, если изменения ожидаемые).")

    db.close()


def cmd_watch(args):
    from fim.watcher import watch  # локальный импорт: watchdog нужен только для этой команды

    config = load_config(args.config)
    db = FIMDatabase(config.db_path)
    logger = setup_logger(config.log_path)
    watch(config, db, logger)
    db.close()


def cmd_restore(args):
    config = load_config(args.config)
    try:
        destination = restore_file(config.backup_dir, args.path)
        print(f"Восстановлено из резервной копии: {destination}")
    except BackupError as e:
        print(f"Ошибка восстановления: {e}", file=sys.stderr)
        sys.exit(1)


def cmd_report(args):
    config = load_config(args.config)
    db = FIMDatabase(config.db_path)
    events = db.get_recent_events(limit=args.limit)
    if not events:
        print("События отсутствуют.")
    for e in events:
        print(f"[{e['timestamp']}] [{e['severity'].upper()}] {e['event_type']}: {e['path']}")
    db.close()


def cmd_verify_self(args):
    config = load_config(args.config)
    secret = get_or_create_secret(config.secret_path)
    if verify_database(config.db_path, secret):
        print("OK: подпись базы данных совпадает — база не была изменена в обход монитора.")
    else:
        print("ВНИМАНИЕ: подпись базы данных не совпадает или отсутствует — база могла быть подделана!")
        sys.exit(2)


def main():
    parser = argparse.ArgumentParser(description="File Integrity Monitor — отслеживание изменений критичных файлов.")
    parser.add_argument("--config", default="config/fim_config.yaml", help="Путь к конфигурационному файлу")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("init", help="Построить baseline с нуля").set_defaults(func=cmd_init)

    scan_parser = subparsers.add_parser("scan", help="Разовое сравнение текущего состояния с baseline")
    scan_parser.add_argument("--update", action="store_true", help="Обновить baseline найденными изменениями")
    scan_parser.set_defaults(func=cmd_scan)

    subparsers.add_parser("watch", help="Непрерывный мониторинг в реальном времени").set_defaults(func=cmd_watch)

    restore_parser = subparsers.add_parser("restore", help="Восстановить файл из резервной копии")
    restore_parser.add_argument("path", help="Путь к файлу, который нужно восстановить")
    restore_parser.set_defaults(func=cmd_restore)

    report_parser = subparsers.add_parser("report", help="Показать последние события")
    report_parser.add_argument("--limit", type=int, default=50)
    report_parser.set_defaults(func=cmd_report)

    subparsers.add_parser("verify-self", help="Проверить, что сама база baseline не была подделана").set_defaults(
        func=cmd_verify_self
    )

    args = parser.parse_args()

    try:
        args.func(args)
    except ConfigError as e:
        print(f"Ошибка конфигурации: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
