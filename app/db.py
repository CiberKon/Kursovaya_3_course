# -*- coding: utf-8 -*-
"""Работа с базой данных SQLite."""
from __future__ import annotations

import logging
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable, Iterator, Sequence

from . import config

log = logging.getLogger(__name__)


class AppError(Exception):
    """Ошибка, текст которой можно показать пользователю."""

    def __init__(self, message: str, hint: str = ""):
        super().__init__(message)
        self.message = message
        self.hint = hint


def humanize_db_error(exc: Exception) -> str:
    text = str(exc)
    mapping = {
        "UNIQUE constraint failed: site.code": "Участок с таким кодом уже существует.",
        "UNIQUE constraint failed: species.name_ru": "Вид с таким русским названием уже существует.",
        "UNIQUE constraint failed: species.name_latin": "Вид с таким латинским названием уже существует.",
        "UNIQUE constraint failed: habitat_type.name": "Тип местообитания с таким названием уже существует.",
        "UNIQUE constraint failed: measure_type.name": "Тип мероприятия с таким названием уже существует.",
        "UNIQUE constraint failed: sighting.survey_id, sighting.species_id, sighting.observed_at":
            "Встреча этого вида в указанное время уже зарегистрирована.",
        "FOREIGN KEY constraint failed":
            "Нельзя выполнить операцию: запись используется в связанных таблицах.",
        "CHECK constraint failed":
            "Нарушено ограничение целостности данных. Проверьте введённые значения.",
    }
    for key, value in mapping.items():
        if key in text:
            return value
    if "Недопустимый переход статуса" in text:
        return "Недопустимый переход статуса обследования."
    if "Нельзя удалить обработанное или закрытое обследование" in text:
        return "Обработанное или закрытое обследование удалить нельзя."
    return "Операция с базой данных не выполнена. Проверьте введённые данные."


class Database:
    """Небольшая обёртка над sqlite3 с параметризованными запросами."""

    def __init__(self, path: Path | str = config.DB_PATH):
        self.path = Path(path)
        self._conn: sqlite3.Connection | None = None

    # ------------------------------------------------------------------
    @property
    def connection(self) -> sqlite3.Connection:
        if self._conn is None:
            self.connect()
        assert self._conn is not None
        return self._conn

    def connect(self) -> sqlite3.Connection:
        if self._conn is not None:
            return self._conn
        if not self.path.exists():
            raise AppError(
                "Файл базы данных не найден.",
                f"Ожидался файл: {self.path}. Пересоздайте базу командой build_db.py.",
            )
        try:
            conn = sqlite3.connect(self.path, timeout=5.0)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("PRAGMA busy_timeout = 5000")
            conn.execute("PRAGMA journal_mode = WAL")
            # Unicode-регистронезависимый поиск для кириллицы
            conn.create_function("py_lower", 1, lambda value: value.lower() if isinstance(value, str) else value)
            self._conn = conn
            log.info("Подключение к БД: %s", self.path)
            return conn
        except sqlite3.Error as exc:
            log.exception("Не удалось подключиться к БД")
            raise AppError(
                "Не удалось подключиться к базе данных.",
                f"Файл: {self.path}. Проверьте права доступа и отсутствие блокировки.",
            ) from exc

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    # ------------------------------------------------------------------
    def query(self, sql: str, params: Sequence[Any] = ()) -> list[sqlite3.Row]:
        try:
            return list(self.connection.execute(sql, params).fetchall())
        except sqlite3.Error as exc:
            log.exception("Ошибка запроса: %s", sql)
            raise AppError(humanize_db_error(exc)) from exc

    def query_one(self, sql: str, params: Sequence[Any] = ()) -> sqlite3.Row | None:
        rows = self.query(sql, params)
        return rows[0] if rows else None

    def scalar(self, sql: str, params: Sequence[Any] = (), default: Any = None) -> Any:
        row = self.query_one(sql, params)
        return row[0] if row is not None else default

    def execute(self, sql: str, params: Sequence[Any] = ()) -> sqlite3.Cursor:
        try:
            return self.connection.execute(sql, params)
        except sqlite3.Error as exc:
            log.exception("Ошибка выполнения: %s", sql)
            raise AppError(humanize_db_error(exc)) from exc

    def executemany(self, sql: str, seq: Iterable[Sequence[Any]]) -> sqlite3.Cursor:
        try:
            return self.connection.executemany(sql, seq)
        except sqlite3.Error as exc:
            log.exception("Ошибка пакетного выполнения: %s", sql)
            raise AppError(humanize_db_error(exc)) from exc

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        conn = self.connection
        try:
            conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.commit()
        except AppError:
            conn.rollback()
            raise
        except sqlite3.Error as exc:
            conn.rollback()
            log.debug("Ошибка транзакции: %s", exc)
            raise AppError(humanize_db_error(exc)) from exc
        except Exception:
            conn.rollback()
            raise

    # ------------------------------------------------------------------
    def health_check(self) -> tuple[bool, str]:
        try:
            count = self.scalar("SELECT COUNT(*) FROM survey", default=0)
            return True, f"БД доступна, обследований: {count}"
        except Exception as exc:
            log.exception("Проверка БД не пройдена")
            return False, humanize_db_error(exc)


def build_database(path: Path | str = config.DB_PATH, force: bool = False) -> bool:
    """Создаёт БД из schema.sql и seed.sql. Возвращает True, если БД создана."""
    path = Path(path)
    if path.exists() and not force:
        log.info("База уже существует: %s", path)
        return False
    if not config.SCHEMA_PATH.exists():
        raise AppError("Не найден скрипт schema.sql.", str(config.SCHEMA_PATH))
    if not config.SEED_PATH.exists():
        raise AppError("Не найден скрипт seed.sql.", str(config.SEED_PATH))

    if path.exists():
        # Удаляем также служебные файлы WAL/SHM
        for suffix in ("", "-wal", "-shm"):
            p = Path(str(path) + suffix)
            if p.exists():
                p.unlink()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    try:
        conn.executescript(config.SCHEMA_PATH.read_text(encoding="utf-8"))
        conn.executescript(config.SEED_PATH.read_text(encoding="utf-8"))
        conn.execute("PRAGMA user_version = 1")
        conn.commit()
        log.info("База создана: %s", path)
        return True
    except Exception:
        conn.close()
        for suffix in ("", "-wal", "-shm"):
            p = Path(str(path) + suffix)
            if p.exists():
                p.unlink()
        log.exception("Не удалось создать базу данных")
        raise
    finally:
        try:
            conn.close()
        except Exception:
            pass
