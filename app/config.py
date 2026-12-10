# -*- coding: utf-8 -*-
"""Общие настройки приложения."""
from __future__ import annotations

from pathlib import Path

APP_NAME = "АРМ «Орнитолог»"
APP_SHORT = "Орнитолог"
APP_VERSION = "1.0.0"
APP_SUBTITLE = "Анализ местообитаний птиц в приаэродромной территории"

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "ornitolog.db"
SCHEMA_PATH = BASE_DIR / "db" / "schema.sql"
SEED_PATH = BASE_DIR / "db" / "seed.sql"
LOG_DIR = BASE_DIR / "logs"
LOG_PATH = LOG_DIR / "app.log"

DATE_FMT = "%d.%m.%Y"
SQL_DATE_FMT = "%Y-%m-%d"

# Порог орнитологического индекса, при котором система предлагает мероприятия
RISK_THRESHOLD = 800

STATUS_COLORS = {
    "запланировано": "#3B6FA0",
    "проведено": "#B7791F",
    "обработано": "#2E7D5B",
    "закрыто": "#6B7280",
    "отменено": "#B24A3F",
}

STATUS_BG = {
    "запланировано": "#E4EEF8",
    "проведено": "#FBF1DC",
    "обработано": "#E3F2E9",
    "закрыто": "#EEF0F2",
    "отменено": "#F8E7E4",
}

MEASURE_STATUS_COLORS = {
    "запланировано": "#3B6FA0",
    "выполнено": "#2E7D5B",
    "отменено": "#B24A3F",
}

SURVEY_TRANSITIONS = {
    "запланировано": ("проведено", "отменено"),
    "проведено": ("обработано",),
    "обработано": ("закрыто",),
    "закрыто": (),
    "отменено": (),
}

HABITAT_LEVELS = {
    1: "очень низкая",
    2: "низкая",
    3: "средняя",
    4: "высокая",
    5: "очень высокая",
}

HAZARD_LEVELS = {
    1: "особо опасный",
    2: "опасный",
    3: "умеренно опасный",
    4: "малоопасный",
}


def risk_category(value: float | int | None) -> str:
    value = value or 0
    if value >= 800:
        return "высокий"
    if value >= 200:
        return "средний"
    return "низкий"


def risk_color(value: float | int | None) -> str:
    category = risk_category(value)
    return {"высокий": "#B24A3F", "средний": "#B7791F", "низкий": "#2E7D5B"}[category]
