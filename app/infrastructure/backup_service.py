from __future__ import annotations

import os
import sqlite3
from datetime import datetime
from pathlib import Path

from app.infrastructure.database.connection import connect
from app.infrastructure.database.migrations.runner import apply_migrations


class BackupError(ValueError):
    """Invalid or failed database backup operation."""


def create_backup(database_path: str | Path, backup_directory: str | Path) -> Path:
    source_path = Path(database_path)
    backup_dir = Path(backup_directory)
    if not source_path.is_file():
        raise BackupError("فایل دیتابیس فعلی پیدا نشد.")
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    destination = backup_dir / f"verag_backup_{stamp}.sqlite3"
    source = sqlite3.connect(source_path)
    target = sqlite3.connect(destination)
    try:
        source.execute("PRAGMA wal_checkpoint(FULL)")
        source.backup(target)
        check = target.execute("PRAGMA integrity_check").fetchone()[0]
        if check != "ok":
            raise BackupError("اعتبارسنجی فایل پشتیبان ناموفق بود.")
        target.commit()
    except (sqlite3.Error, OSError) as exc:
        destination.unlink(missing_ok=True)
        raise BackupError(str(exc)) from exc
    finally:
        target.close()
        source.close()
    return destination


def list_backups(backup_directory: str | Path) -> list[dict[str, int | str]]:
    directory = Path(backup_directory)
    if not directory.exists():
        return []
    items = []
    for path in sorted(directory.glob("verag_backup_*.sqlite3"), key=lambda p: p.stat().st_mtime, reverse=True):
        stat = path.stat()
        items.append({"path": str(path), "name": path.name, "size_bytes": stat.st_size,
                      "modified_at": datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds")})
    return items


def restore_backup(database_path: str | Path, backup_path: str | Path) -> None:
    current_path = Path(database_path)
    source_path = Path(backup_path)
    if source_path.suffix.lower() not in {".sqlite3", ".sqlite", ".db"} or not source_path.is_file():
        raise BackupError("فایل پشتیبان معتبر انتخاب نشده است.")
    if source_path.resolve() == current_path.resolve():
        raise BackupError("فایل دیتابیس فعال را نمی‌توان به‌عنوان پشتیبان بازیابی کرد.")
    current_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = current_path.with_name(current_path.stem + ".restore.tmp.sqlite3")
    temp_path.unlink(missing_ok=True)
    source = sqlite3.connect(source_path.resolve().as_uri() + "?mode=ro", uri=True)
    target = connect(temp_path)
    success = False
    try:
        integrity = source.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise BackupError("فایل پشتیبان خراب یا ناقص است.")
        tables = {row[0] for row in source.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()}
        if not {"schema_migrations", "products", "parties", "sales_documents"} <= tables:
            raise BackupError("این فایل، پشتیبان معتبر وراگ نیست.")
        source.backup(target)
        apply_migrations(target)
        integrity = target.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise BackupError("اعتبارسنجی دیتابیس بازیابی‌شده ناموفق بود.")
        foreign_key_error = target.execute("PRAGMA foreign_key_check").fetchone()
        if foreign_key_error:
            raise BackupError("فایل پشتیبان دارای ارجاع‌های ناسازگار است.")
        target.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        target.commit()
        success = True
    except BackupError:
        raise
    except (sqlite3.Error, OSError, RuntimeError) as exc:
        raise BackupError(str(exc)) from exc
    finally:
        target.close()
        source.close()
        if not success:
            for suffix in ("", "-wal", "-shm"):
                Path(str(temp_path) + suffix).unlink(missing_ok=True)

    for suffix in ("-wal", "-shm"):
        Path(str(temp_path) + suffix).unlink(missing_ok=True)
    current = sqlite3.connect(current_path)
    try:
        current.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    finally:
        current.close()
    for suffix in ("-wal", "-shm"):
        Path(str(current_path) + suffix).unlink(missing_ok=True)
    os.replace(temp_path, current_path)
