# -*- coding: utf-8 -*-
"""Пересоздание демонстрационной базы данных.

Использование:
    python db/build_db.py            # создать, если файла нет
    python db/build_db.py --force    # пересоздать с нуля
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import config  # noqa: E402
from app.db import build_database  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Создание базы данных АРМ «Орнитолог»")
    parser.add_argument("--force", action="store_true", help="пересоздать существующую базу")
    parser.add_argument("--db", default=str(config.DB_PATH), help="путь к файлу базы данных")
    args = parser.parse_args()
    created = build_database(Path(args.db), force=args.force)
    if created:
        print(f"База данных создана: {args.db}")
    else:
        print(f"База данных уже существует: {args.db} (используйте --force для пересоздания)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
