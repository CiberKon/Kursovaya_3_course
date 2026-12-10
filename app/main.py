# -*- coding: utf-8 -*-
"""Точка входа АРМ «Орнитолог».

Запуск:
    python app/main.py
    python app/main.py --db data/ornitolog.db
"""
from __future__ import annotations

import argparse
import ctypes
import logging
import sys
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import config  # noqa: E402
from app.db import AppError, build_database  # noqa: E402


def setup_logging() -> None:
    config.LOG_DIR.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(config.LOG_PATH, maxBytes=1_000_000, backupCount=3,
                                  encoding="utf-8")
    handler.setFormatter(logging.Formatter(
        "%(asctime)s %(levelname)-8s %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S"))
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)
    console = logging.StreamHandler()
    console.setLevel(logging.WARNING)
    console.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
    root.addHandler(console)


def enable_dpi_awareness() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


def main() -> int:
    parser = argparse.ArgumentParser(description=f"{config.APP_NAME} — настольное приложение")
    parser.add_argument("--db", default=str(config.DB_PATH), help="путь к файлу базы данных SQLite")
    parser.add_argument("--reset-db", action="store_true", help="пересоздать базу из schema.sql и seed.sql")
    parser.add_argument("--version", action="store_true", help="показать версию и выйти")
    args = parser.parse_args()

    if args.version:
        print(f"{config.APP_NAME} {config.APP_VERSION}")
        return 0

    setup_logging()
    log = logging.getLogger("main")
    log.info("Запуск %s %s", config.APP_NAME, config.APP_VERSION)
    enable_dpi_awareness()

    db_path = Path(args.db)
    try:
        if args.reset_db or not db_path.exists():
            build_database(db_path, force=True)
    except Exception:
        log.exception("Не удалось подготовить базу данных")
        _fatal("Не удалось создать базу данных",
               f"Файл: {db_path}\n\n{traceback.format_exc(limit=2)}")
        return 1

    try:
        from app.ui.app_window import OrnitologApp
        application = OrnitologApp(db_path)
        application.mainloop()
        return 0
    except AppError as exc:
        log.exception("Ошибка приложения")
        _fatal(exc.message, exc.hint)
        return 1
    except Exception:
        log.exception("Непредвиденная ошибка приложения")
        _fatal("Непредвиденная ошибка", traceback.format_exc(limit=4))
        return 1


def _fatal(title: str, message: str) -> None:
    try:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(title, message)
        root.destroy()
    except Exception:
        print(f"{title}: {message}", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
