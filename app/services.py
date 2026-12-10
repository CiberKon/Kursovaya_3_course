# -*- coding: utf-8 -*-
"""Бизнес-логика АРМ: запросы, правила предметной области, отчёты."""
from __future__ import annotations

import csv
import logging
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Sequence

from . import config
from .db import AppError, Database

log = logging.getLogger(__name__)


# ----------------------------------------------------------------------
# Вспомогательные функции
# ----------------------------------------------------------------------
def today() -> date:
    return date.today()


def parse_date(value: str, field_name: str = "дата") -> date:
    value = (value or "").strip()
    for fmt in (config.DATE_FMT, config.SQL_DATE_FMT):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise AppError(
        f"Некорректная {field_name}: «{value}».",
        "Введите дату в формате ДД.ММ.ГГГГ, например 08.12.2026.",
    )


def format_date(value: str | date | None) -> str:
    if not value:
        return "—"
    if isinstance(value, date):
        return value.strftime(config.DATE_FMT)
    try:
        return datetime.strptime(value[:10], config.SQL_DATE_FMT).strftime(config.DATE_FMT)
    except ValueError:
        return str(value)


def format_datetime(value: str | None) -> str:
    if not value:
        return "—"
    try:
        return datetime.strptime(value[:19], "%Y-%m-%d %H:%M:%S").strftime("%d.%m.%Y %H:%M")
    except ValueError:
        return str(value)


def format_int(value: Any) -> str:
    try:
        return f"{int(value):,}".replace(",", " ")
    except (TypeError, ValueError):
        return str(value)


def format_float(value: Any, digits: int = 1) -> str:
    try:
        text = f"{float(value):.{digits}f}"
        return text.replace(".", ",")
    except (TypeError, ValueError):
        return str(value)


def format_money(value: Any) -> str:
    return format_float(value, 2)


def check_time(value: str, field_name: str = "время") -> str:
    value = (value or "").strip()
    if not re.fullmatch(r"[0-2][0-9]:[0-5][0-9]", value):
        raise AppError(
            f"Некорректное {field_name}: «{value}».",
            "Введите время в формате ЧЧ:ММ, например 09:30.",
        )
    return value


def check_date_range(date_from: str | None, date_to: str | None) -> tuple[str, str]:
    d1 = parse_date(date_from, "начальная дата") if date_from else date(2000, 1, 1)
    d2 = parse_date(date_to, "конечная дата") if date_to else date(2100, 12, 31)
    if d1 > d2:
        raise AppError("Начальная дата больше конечной.", "Измените период отчёта.")
    return d1.isoformat(), d2.isoformat()


def validate_survey(data: dict) -> dict:
    cleaned = dict(data)
    cleaned["survey_date"] = parse_date(str(data.get("survey_date", "")), "дата обследования").isoformat()
    cleaned["start_time"] = check_time(str(data.get("start_time", "")), "время начала")
    cleaned["end_time"] = check_time(str(data.get("end_time", "")), "время окончания")
    if cleaned["end_time"] <= cleaned["start_time"]:
        raise AppError("Время окончания должно быть позже времени начала.", "Проверьте интервал обследования.")
    try:
        temp = int(data.get("temperature_c", 0))
    except (TypeError, ValueError):
        raise AppError("Температура должна быть целым числом.", "Допустимый диапазон: от −40 до +45 °C.")
    if not -40 <= temp <= 45:
        raise AppError("Температура вне допустимого диапазона.", "Допустимый диапазон: от −40 до +45 °C.")
    try:
        wind = float(str(data.get("wind_speed_ms", 0)).replace(",", "."))
    except (TypeError, ValueError):
        raise AppError("Скорость ветра должна быть числом.", "Например: 2,5 м/с.")
    if not 0 <= wind <= 40:
        raise AppError("Скорость ветра вне допустимого диапазона.", "Допустимый диапазон: от 0 до 40 м/с.")
    observer = str(data.get("observer", "")).strip()
    if len(observer) < 3:
        raise AppError("Укажите наблюдателя.", "ФИО или должность — не менее 3 символов.")
    if not data.get("site_id"):
        raise AppError("Не выбран участок обследования.", "Выберите участок из справочника.")
    cleaned["temperature_c"] = temp
    cleaned["wind_speed_ms"] = round(wind, 1)
    cleaned["observer"] = observer
    cleaned["weather"] = str(data.get("weather", "ясно"))
    cleaned["notes"] = str(data.get("notes", "")).strip()
    return cleaned


# ----------------------------------------------------------------------
# Отчёты
# ----------------------------------------------------------------------
@dataclass
class ReportColumn:
    key: str
    label: str
    width: int = 110
    kind: str = "text"  # text | int | float | date | bool | status
    anchor: str = "w"


@dataclass
class ReportResult:
    title: str
    columns: list[ReportColumn]
    rows: list[dict]
    summary: list[tuple[str, str]] = field(default_factory=list)

    def display(self, row: dict, column: ReportColumn) -> str:
        value = row.get(column.key, "")
        if column.kind == "int":
            return format_int(value)
        if column.kind == "float":
            return format_float(value, 2 if column.key.endswith("risk") else 1)
        if column.kind == "date":
            return format_date(value)
        if column.kind == "bool":
            return "Да" if value else "Нет"
        return "" if value is None else str(value)

    def csv_value(self, row: dict, column: ReportColumn) -> str:
        value = row.get(column.key, "")
        if column.kind == "float":
            return format_float(value, 2 if column.key.endswith("risk") else 1)
        if column.kind == "date":
            return format_date(value)
        if column.kind == "bool":
            return "Да" if value else "Нет"
        if value is None:
            return ""
        return str(value)

    def export_csv(self, path: Path | str) -> None:
        path = Path(path)
        with path.open("w", encoding="utf-8-sig", newline="") as fh:
            writer = csv.writer(fh, delimiter=";", lineterminator="\r\n")
            writer.writerow([c.label for c in self.columns])
            for row in self.rows:
                writer.writerow([self.csv_value(row, c) for c in self.columns])
        log.info("Отчёт «%s» экспортирован в %s", self.title, path)


# ----------------------------------------------------------------------
# Сервис
# ----------------------------------------------------------------------
class OrnitologyService:
    def __init__(self, db: Database):
        self.db = db

    # -------------------------- Обследования --------------------------
    def list_surveys(
        self,
        search: str = "",
        status: str = "",
        date_from: str = "",
        date_to: str = "",
        habitat_type_id: int | None = None,
        sort: str = "date_desc",
    ) -> list[dict]:
        where = ["1 = 1"]
        params: list[Any] = []
        if search.strip():
            pattern = f"%{search.strip()}%"
            where.append(
                "(py_lower(site_name) LIKE py_lower(?) OR py_lower(site_code) LIKE py_lower(?) "
                "OR py_lower(observer) LIKE py_lower(?))"
            )
            params += [pattern, pattern, pattern]
        if status:
            where.append("status = ?")
            params.append(status)
        if date_from:
            where.append("survey_date >= ?")
            params.append(parse_date(date_from, "начальная дата").isoformat())
        if date_to:
            where.append("survey_date <= ?")
            params.append(parse_date(date_to, "конечная дата").isoformat())
        if habitat_type_id:
            where.append("habitat_type_id = ?")
            params.append(habitat_type_id)
        order = {
            "date_desc": "survey_date DESC, survey_id DESC",
            "date_asc": "survey_date ASC, survey_id ASC",
            "risk_desc": "risk_index DESC, survey_date DESC",
            "birds_desc": "total_birds DESC, survey_date DESC",
            "site_asc": "site_name ASC, survey_date DESC",
            "status": "status, survey_date DESC",
        }.get(sort, "survey_date DESC, survey_id DESC")
        sql = f"SELECT * FROM v_survey_summary WHERE {' AND '.join(where)} ORDER BY {order}"
        return [dict(r) for r in self.db.query(sql, params)]

    def get_survey(self, survey_id: int) -> dict:
        row = self.db.query_one("SELECT * FROM v_survey_summary WHERE survey_id = ?", (survey_id,))
        if not row:
            raise AppError("Обследование не найдено.", "Возможно, запись была удалена. Обновите список.")
        return dict(row)

    def create_survey(self, data: dict) -> int:
        cleaned = validate_survey(data)
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO survey (site_id, survey_date, start_time, end_time, weather,
                                    temperature_c, wind_speed_ms, observer, status, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'запланировано', ?)
                """,
                (
                    cleaned["site_id"], cleaned["survey_date"], cleaned["start_time"],
                    cleaned["end_time"], cleaned["weather"], cleaned["temperature_c"],
                    cleaned["wind_speed_ms"], cleaned["observer"], cleaned["notes"],
                ),
            )
            survey_id = int(cur.lastrowid)
        log.info("Создано обследование #%s", survey_id)
        return survey_id

    def update_survey(self, survey_id: int, data: dict) -> None:
        current = self.get_survey(survey_id)
        if current["status"] != "запланировано":
            raise AppError(
                "Редактировать можно только запланированное обследование.",
                "Обследование уже проведено или обработано; измените его статус через карточку.",
            )
        cleaned = validate_survey(data)
        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE survey
                   SET site_id = ?, survey_date = ?, start_time = ?, end_time = ?,
                       weather = ?, temperature_c = ?, wind_speed_ms = ?, observer = ?,
                       notes = ?, updated_at = datetime('now', 'localtime')
                 WHERE id = ?
                """,
                (
                    cleaned["site_id"], cleaned["survey_date"], cleaned["start_time"],
                    cleaned["end_time"], cleaned["weather"], cleaned["temperature_c"],
                    cleaned["wind_speed_ms"], cleaned["observer"], cleaned["notes"],
                    survey_id,
                ),
            )
        log.info("Изменено обследование #%s", survey_id)

    def delete_survey(self, survey_id: int) -> None:
        current = self.get_survey(survey_id)
        if current["status"] not in ("запланировано", "отменено"):
            raise AppError(
                "Удалить можно только запланированное или отменённое обследование.",
                "Закрытые обследования хранятся как история и не удаляются.",
            )
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM survey WHERE id = ?", (survey_id,))
        log.info("Удалено обследование #%s", survey_id)

    def transition_survey(self, survey_id: int, new_status: str) -> dict:
        current = self.get_survey(survey_id)
        old_status = current["status"]
        allowed = config.SURVEY_TRANSITIONS.get(old_status, ())
        if new_status not in allowed:
            raise AppError(
                f"Нельзя перевести обследование из статуса «{old_status}» в «{new_status}».",
                "Допустимые переходы: запланировано → проведено → обработано → закрыто; "
                "из запланировано можно отменить.",
            )
        if new_status == "проведено" and current["survey_date"] > today().isoformat():
            raise AppError(
                "Нельзя провести обследование будущей датой.",
                "Измените дату обследования или дождитесь её наступления.",
            )
        if new_status == "обработано":
            return self._process_survey(survey_id)
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE survey SET status = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
                (new_status, survey_id),
            )
        log.info("Обследование #%s: %s → %s", survey_id, old_status, new_status)
        return {"old": old_status, "new": new_status, "measures": 0, "risk": current["risk_index"]}

    def _process_survey(self, survey_id: int) -> dict:
        survey = self.get_survey(survey_id)
        if survey["status"] != "проведено":
            raise AppError("Обработать можно только проведённое обследование.")
        risk = float(survey["risk_index"] or 0)
        created: list[str] = []
        with self.db.transaction() as conn:
            # 1. Меняем состояние обследования
            conn.execute(
                "UPDATE survey SET status = 'обработано', updated_at = datetime('now', 'localtime') WHERE id = ?",
                (survey_id,),
            )
            # 2. При высоком индексе автоматически создаём мероприятия
            if risk >= config.RISK_THRESHOLD:
                planned = (date.fromisoformat(survey["survey_date"]) + timedelta(days=7)).isoformat()
                conn.execute(
                    """
                    INSERT INTO measure (site_id, measure_type_id, survey_id, planned_date,
                                         status, responsible, description)
                    VALUES (?, 9, ?, ?, 'запланировано', ?, ?)
                    """,
                    (
                        survey["site_id"], survey_id, planned, survey["observer"],
                        f"Автоматически: усиленный мониторинг после обследования №{survey_id} "
                        f"с индексом {int(risk)}.",
                    ),
                )
                created.append("Усиленный орнитологический мониторинг")
            if risk >= 500:
                planned = (date.fromisoformat(survey["survey_date"]) + timedelta(days=14)).isoformat()
                conn.execute(
                    """
                    INSERT INTO measure (site_id, measure_type_id, survey_id, planned_date,
                                         status, responsible, description)
                    VALUES (?, 4, ?, ?, 'запланировано', ?, ?)
                    """,
                    (
                        survey["site_id"], survey_id, planned, survey["observer"],
                        f"Автоматически: биоакустическое отпугивание после обследования №{survey_id}.",
                    ),
                )
                created.append("Установка биоакустической установки")
        log.info("Обследование #%s обработано, индекс %s, мероприятий: %s", survey_id, risk, len(created))
        return {"old": "проведено", "new": "обработано", "measures": len(created),
                "measure_names": created, "risk": risk}

    # ----------------------------- Встречи -----------------------------
    def list_sightings(self, survey_id: int) -> list[dict]:
        rows = self.db.query(
            """
            SELECT sg.*, sp.name_ru, sp.name_latin, sp.hazard_class, sp.size_category,
                   sp.hazard_class * 10 AS marker
              FROM sighting sg
              JOIN species sp ON sp.id = sg.species_id
             WHERE sg.survey_id = ?
             ORDER BY sg.observed_at, sp.name_ru
            """,
            (survey_id,),
        )
        return [dict(r) for r in rows]

    def _validate_sighting(self, data: dict, survey_id: int) -> dict:
        survey = self.get_survey(survey_id)
        if survey["status"] != "проведено":
            raise AppError(
                "Встречи можно добавлять только в проведённое обследование.",
                "Сначала переведите обследование в статус «Проведено».",
            )
        cleaned = dict(data)
        if not cleaned.get("species_id"):
            raise AppError("Не выбран вид птицы.")
        try:
            count = int(cleaned.get("bird_count", 0))
        except (TypeError, ValueError):
            raise AppError("Численность должна быть целым числом.")
        if count <= 0:
            raise AppError("Численность должна быть больше нуля.", "Укажите количество птиц в встрече.")
        cleaned["bird_count"] = count
        try:
            distance = int(cleaned.get("distance_m", 0))
        except (TypeError, ValueError):
            raise AppError("Расстояние до ВПП должно быть целым числом.")
        if not 0 <= distance <= 30000:
            raise AppError("Расстояние вне допустимого диапазона.", "Допустимо: от 0 до 30 000 м.")
        try:
            height = int(cleaned.get("flight_height_m", 0))
        except (TypeError, ValueError):
            raise AppError("Высота полёта должна быть целым числом.")
        if not 0 <= height <= 12000:
            raise AppError("Высота полёта вне допустимого диапазона.", "Допустимо: от 0 до 12 000 м.")
        observed = check_time(str(cleaned.get("observed_at", "")), "время встречи")
        if not (survey["start_time"] <= observed <= survey["end_time"]):
            raise AppError(
                f"Время встречи {observed} вне интервала обследования "
                f"{survey['start_time']}–{survey['end_time']}.",
                "Укажите время в пределах интервала обследования.",
            )
        cleaned["observed_at"] = observed
        cleaned["distance_m"] = distance
        cleaned["flight_height_m"] = height
        cleaned["activity"] = str(cleaned.get("activity", "кормление"))
        cleaned["notes"] = str(cleaned.get("notes", "")).strip()
        return cleaned

    def add_sighting(self, survey_id: int, data: dict) -> int:
        cleaned = self._validate_sighting(data, survey_id)
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO sighting (survey_id, species_id, bird_count, activity,
                                      distance_m, flight_height_m, observed_at, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    survey_id, cleaned["species_id"], cleaned["bird_count"], cleaned["activity"],
                    cleaned["distance_m"], cleaned["flight_height_m"], cleaned["observed_at"],
                    cleaned["notes"],
                ),
            )
            sighting_id = int(cur.lastrowid)
        log.info("Добавлена встреча #%s в обследование #%s", sighting_id, survey_id)
        return sighting_id

    def update_sighting(self, sighting_id: int, data: dict) -> None:
        row = self.db.query_one("SELECT survey_id FROM sighting WHERE id = ?", (sighting_id,))
        if not row:
            raise AppError("Встреча не найдена.")
        survey_id = int(row["survey_id"])
        cleaned = self._validate_sighting(data, survey_id)
        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE sighting
                   SET species_id = ?, bird_count = ?, activity = ?, distance_m = ?,
                       flight_height_m = ?, observed_at = ?, notes = ?
                 WHERE id = ?
                """,
                (
                    cleaned["species_id"], cleaned["bird_count"], cleaned["activity"],
                    cleaned["distance_m"], cleaned["flight_height_m"], cleaned["observed_at"],
                    cleaned["notes"], sighting_id,
                ),
            )
        log.info("Изменена встреча #%s", sighting_id)

    def delete_sighting(self, sighting_id: int) -> None:
        row = self.db.query_one(
            "SELECT sg.survey_id, s.status FROM sighting sg JOIN survey s ON s.id = sg.survey_id WHERE sg.id = ?",
            (sighting_id,),
        )
        if not row:
            raise AppError("Встреча не найдена.")
        if row["status"] != "проведено":
            raise AppError(
                "Удалять встречи можно только в проведённом обследовании.",
                "Обработанное или закрытое обследование является историей.",
            )
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM sighting WHERE id = ?", (sighting_id,))
        log.info("Удалена встреча #%s", sighting_id)

    def get_survey_history(self, survey_id: int) -> list[dict]:
        rows = self.db.query(
            "SELECT * FROM survey_status_history WHERE survey_id = ? ORDER BY changed_at, id",
            (survey_id,),
        )
        return [dict(r) for r in rows]

    # ---------------------------- Участки -----------------------------
    def list_sites(self, search: str = "", habitat_type_id: int | None = None,
                   status: str = "", sort: str = "code") -> list[dict]:
        where = ["1 = 1"]
        params: list[Any] = []
        if search.strip():
            pattern = f"%{search.strip()}%"
            where.append("(py_lower(code) LIKE py_lower(?) OR py_lower(name) LIKE py_lower(?))")
            params += [pattern, pattern]
        if habitat_type_id:
            where.append("habitat_type_id = ?")
            params.append(habitat_type_id)
        if status:
            where.append("status = ?")
            params.append(status)
        order = {
            "code": "code",
            "name": "name",
            "distance": "distance_to_runway_m",
            "area": "area_ha DESC",
            "surveys": "survey_count DESC",
        }.get(sort, "code")
        sql = f"SELECT * FROM v_site_card WHERE {' AND '.join(where)} ORDER BY {order}"
        return [dict(r) for r in self.db.query(sql, params)]

    def get_site(self, site_id: int) -> dict:
        row = self.db.query_one("SELECT * FROM v_site_card WHERE id = ?", (site_id,))
        if not row:
            raise AppError("Участок не найден.")
        return dict(row)

    def next_site_code(self) -> str:
        rows = self.db.query("SELECT code FROM site")
        nums = []
        for row in rows:
            match = re.search(r"(\d+)$", row["code"] or "")
            if match:
                nums.append(int(match.group(1)))
        return f"УЧ-{(max(nums) + 1) if nums else 1:02d}"

    def _validate_site(self, data: dict) -> dict:
        cleaned = dict(data)
        code = str(cleaned.get("code", "")).strip().upper()
        if not re.fullmatch(r"УЧ-\d{2}", code):
            raise AppError("Код участка должен иметь вид УЧ-01.", "Используйте две цифры после дефиса.")
        name = str(cleaned.get("name", "")).strip()
        if len(name) < 3:
            raise AppError("Укажите название участка.", "Не менее 3 символов.")
        if not cleaned.get("habitat_type_id"):
            raise AppError("Не выбран тип местообитания.")
        try:
            area = float(str(cleaned.get("area_ha", 0)).replace(",", "."))
        except (TypeError, ValueError):
            raise AppError("Площадь должна быть числом.", "Например: 3,2 га.")
        if area <= 0:
            raise AppError("Площадь должна быть больше нуля.")
        try:
            distance = int(cleaned.get("distance_to_runway_m", 0))
        except (TypeError, ValueError):
            raise AppError("Удалённость от ВПП должна быть целым числом, м.")
        if not 0 <= distance <= 30000:
            raise AppError("Удалённость от ВПП вне диапазона.", "Допустимо: от 0 до 30 000 м.")
        status = str(cleaned.get("status", "активен"))
        if status not in ("активен", "наблюдение", "исключён"):
            raise AppError("Недопустимый статус участка.")
        cleaned.update({
            "code": code, "name": name, "area_ha": round(area, 2),
            "distance_to_runway_m": distance, "status": status,
            "coordinates": str(cleaned.get("coordinates", "")).strip(),
            "description": str(cleaned.get("description", "")).strip(),
        })
        return cleaned

    def create_site(self, data: dict) -> int:
        cleaned = self._validate_site(data)
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO site (code, name, habitat_type_id, area_ha, distance_to_runway_m,
                                  coordinates, status, description)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cleaned["code"], cleaned["name"], cleaned["habitat_type_id"],
                    cleaned["area_ha"], cleaned["distance_to_runway_m"], cleaned["coordinates"],
                    cleaned["status"], cleaned["description"],
                ),
            )
            return int(cur.lastrowid)

    def update_site(self, site_id: int, data: dict) -> None:
        cleaned = self._validate_site(data)
        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE site SET code = ?, name = ?, habitat_type_id = ?, area_ha = ?,
                                distance_to_runway_m = ?, coordinates = ?, status = ?, description = ?
                 WHERE id = ?
                """,
                (
                    cleaned["code"], cleaned["name"], cleaned["habitat_type_id"],
                    cleaned["area_ha"], cleaned["distance_to_runway_m"], cleaned["coordinates"],
                    cleaned["status"], cleaned["description"], site_id,
                ),
            )

    def delete_site(self, site_id: int) -> None:
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM site WHERE id = ?", (site_id,))

    # ------------------------------ Виды ------------------------------
    def list_species(self, search: str = "", hazard_class: int | None = None,
                     protected: bool | None = None, sort: str = "name") -> list[dict]:
        where = ["1 = 1"]
        params: list[Any] = []
        if search.strip():
            pattern = f"%{search.strip()}%"
            where.append("(py_lower(name_ru) LIKE py_lower(?) OR py_lower(name_latin) LIKE py_lower(?))")
            params += [pattern, pattern]
        if hazard_class:
            where.append("hazard_class = ?")
            params.append(hazard_class)
        if protected is not None:
            where.append("is_protected = ?")
            params.append(1 if protected else 0)
        order = {"name": "name_ru", "hazard": "hazard_class, name_ru", "count": "sighting_count DESC"}.get(sort, "name_ru")
        sql = f"""
            SELECT sp.*,
                   (SELECT COUNT(*) FROM sighting sg WHERE sg.species_id = sp.id) AS sighting_count,
                   (SELECT COALESCE(SUM(sg.bird_count), 0) FROM sighting sg WHERE sg.species_id = sp.id) AS total_birds
              FROM species sp
             WHERE {' AND '.join(where)}
             ORDER BY {order}
        """
        return [dict(r) for r in self.db.query(sql, params)]

    def get_species(self, species_id: int) -> dict:
        row = self.db.query_one(
            """
            SELECT sp.*,
                   (SELECT COUNT(*) FROM sighting sg WHERE sg.species_id = sp.id) AS sighting_count,
                   (SELECT COALESCE(SUM(sg.bird_count), 0) FROM sighting sg WHERE sg.species_id = sp.id) AS total_birds
              FROM species sp WHERE sp.id = ?
            """,
            (species_id,),
        )
        if not row:
            raise AppError("Вид не найден.")
        return dict(row)

    def _validate_species(self, data: dict) -> dict:
        cleaned = dict(data)
        name_ru = str(cleaned.get("name_ru", "")).strip()
        name_latin = str(cleaned.get("name_latin", "")).strip()
        if len(name_ru) < 3:
            raise AppError("Укажите русское название вида.")
        if len(name_latin) < 3:
            raise AppError("Укажите латинское название вида.")
        size = str(cleaned.get("size_category", "средняя"))
        if size not in ("малая", "средняя", "крупная"):
            raise AppError("Недопустимая категория размера.")
        try:
            hazard = int(cleaned.get("hazard_class", 0))
        except (TypeError, ValueError):
            raise AppError("Класс опасности должен быть целым числом от 1 до 4.")
        if hazard not in (1, 2, 3, 4):
            raise AppError("Класс опасности должен быть от 1 до 4.")
        cleaned.update({
            "name_ru": name_ru, "name_latin": name_latin, "size_category": size,
            "hazard_class": hazard,
            "is_protected": 1 if cleaned.get("is_protected") else 0,
            "notes": str(cleaned.get("notes", "")).strip(),
        })
        return cleaned

    def create_species(self, data: dict) -> int:
        cleaned = self._validate_species(data)
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO species (name_ru, name_latin, size_category, hazard_class, is_protected, notes)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (cleaned["name_ru"], cleaned["name_latin"], cleaned["size_category"],
                 cleaned["hazard_class"], cleaned["is_protected"], cleaned["notes"]),
            )
            return int(cur.lastrowid)

    def update_species(self, species_id: int, data: dict) -> None:
        cleaned = self._validate_species(data)
        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE species SET name_ru = ?, name_latin = ?, size_category = ?,
                                   hazard_class = ?, is_protected = ?, notes = ?
                 WHERE id = ?
                """,
                (cleaned["name_ru"], cleaned["name_latin"], cleaned["size_category"],
                 cleaned["hazard_class"], cleaned["is_protected"], cleaned["notes"], species_id),
            )

    def delete_species(self, species_id: int) -> None:
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM species WHERE id = ?", (species_id,))

    # --------------------------- Мероприятия ---------------------------
    def list_measures(self, search: str = "", status: str = "", overdue_only: bool = False,
                      site_id: int | None = None, sort: str = "planned_asc") -> list[dict]:
        where = ["1 = 1"]
        params: list[Any] = []
        if search.strip():
            pattern = f"%{search.strip()}%"
            where.append(
                "(py_lower(site_name) LIKE py_lower(?) OR py_lower(measure_type) LIKE py_lower(?) "
                "OR py_lower(responsible) LIKE py_lower(?) OR py_lower(description) LIKE py_lower(?))"
            )
            params += [pattern, pattern, pattern, pattern]
        if status:
            where.append("status = ?")
            params.append(status)
        if overdue_only:
            where.append("is_overdue = 1")
        if site_id:
            where.append("site_id = ?")
            params.append(site_id)
        order = {
            "planned_asc": "planned_date, id",
            "planned_desc": "planned_date DESC, id DESC",
            "status": "status, planned_date",
            "site": "site_name, planned_date",
        }.get(sort, "planned_date, id")
        sql = f"SELECT * FROM v_measure_card WHERE {' AND '.join(where)} ORDER BY {order}"
        return [dict(r) for r in self.db.query(sql, params)]

    def get_measure(self, measure_id: int) -> dict:
        row = self.db.query_one("SELECT * FROM v_measure_card WHERE id = ?", (measure_id,))
        if not row:
            raise AppError("Мероприятие не найдено.")
        return dict(row)

    def _validate_measure(self, data: dict) -> dict:
        cleaned = dict(data)
        if not cleaned.get("site_id"):
            raise AppError("Не выбран участок.")
        if not cleaned.get("measure_type_id"):
            raise AppError("Не выбран тип мероприятия.")
        planned = parse_date(str(cleaned.get("planned_date", "")), "плановая дата").isoformat()
        responsible = str(cleaned.get("responsible", "")).strip()
        if len(responsible) < 3:
            raise AppError("Укажите ответственного.")
        survey_id = cleaned.get("survey_id") or None
        if survey_id:
            row = self.db.query_one("SELECT site_id FROM survey WHERE id = ?", (survey_id,))
            if not row or int(row["site_id"]) != int(cleaned["site_id"]):
                raise AppError("Обследование-источник относится к другому участку.")
        cleaned.update({
            "planned_date": planned,
            "responsible": responsible,
            "survey_id": int(survey_id) if survey_id else None,
            "description": str(cleaned.get("description", "")).strip(),
        })
        return cleaned

    def create_measure(self, data: dict) -> int:
        cleaned = self._validate_measure(data)
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO measure (site_id, measure_type_id, survey_id, planned_date,
                                     status, responsible, description)
                VALUES (?, ?, ?, ?, 'запланировано', ?, ?)
                """,
                (cleaned["site_id"], cleaned["measure_type_id"], cleaned["survey_id"],
                 cleaned["planned_date"], cleaned["responsible"], cleaned["description"]),
            )
            return int(cur.lastrowid)

    def update_measure(self, measure_id: int, data: dict) -> None:
        current = self.get_measure(measure_id)
        if current["status"] != "запланировано":
            raise AppError("Редактировать можно только запланированное мероприятие.")
        cleaned = self._validate_measure(data)
        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE measure SET site_id = ?, measure_type_id = ?, survey_id = ?,
                                   planned_date = ?, responsible = ?, description = ?
                 WHERE id = ?
                """,
                (cleaned["site_id"], cleaned["measure_type_id"], cleaned["survey_id"],
                 cleaned["planned_date"], cleaned["responsible"], cleaned["description"], measure_id),
            )

    def complete_measure(self, measure_id: int, actual_date: str, result: str) -> None:
        current = self.get_measure(measure_id)
        if current["status"] != "запланировано":
            raise AppError("Выполнить можно только запланированное мероприятие.")
        actual = parse_date(actual_date, "фактическая дата").isoformat()
        if actual < current["planned_date"]:
            raise AppError(
                "Фактическая дата раньше плановой.",
                "Проверьте дату выполнения мероприятия.",
            )
        result = (result or "").strip()
        if len(result) < 3:
            raise AppError("Укажите результат выполнения мероприятия.")
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE measure SET status = 'выполнено', actual_date = ?, result = ? WHERE id = ?",
                (actual, result, measure_id),
            )
        log.info("Мероприятие #%s выполнено", measure_id)

    def cancel_measure(self, measure_id: int) -> None:
        current = self.get_measure(measure_id)
        if current["status"] != "запланировано":
            raise AppError("Отменить можно только запланированное мероприятие.")
        with self.db.transaction() as conn:
            conn.execute("UPDATE measure SET status = 'отменено' WHERE id = ?", (measure_id,))
        log.info("Мероприятие #%s отменено", measure_id)

    def delete_measure(self, measure_id: int) -> None:
        current = self.get_measure(measure_id)
        if current["status"] != "отменено":
            raise AppError(
                "Удалить можно только отменённое мероприятие.",
                "Плановые мероприятия сначала отмените; выполненные хранятся как история.",
            )
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM measure WHERE id = ?", (measure_id,))

    # --------------------------- Справочники --------------------------
    def list_habitat_types(self) -> list[dict]:
        rows = self.db.query(
            """
            SELECT ht.*,
                   (SELECT COUNT(*) FROM site st WHERE st.habitat_type_id = ht.id) AS site_count
              FROM habitat_type ht ORDER BY ht.name
            """
        )
        return [dict(r) for r in rows]

    def create_habitat_type(self, data: dict) -> int:
        name = str(data.get("name", "")).strip()
        if len(name) < 3:
            raise AppError("Укажите название типа местообитания.")
        try:
            level = int(data.get("attraction_level", 3))
        except (TypeError, ValueError):
            raise AppError("Уровень привлекательности должен быть от 1 до 5.")
        if level not in range(1, 6):
            raise AppError("Уровень привлекательности должен быть от 1 до 5.")
        with self.db.transaction() as conn:
            cur = conn.execute(
                "INSERT INTO habitat_type (name, description, attraction_level) VALUES (?, ?, ?)",
                (name, str(data.get("description", "")).strip(), level),
            )
            return int(cur.lastrowid)

    def update_habitat_type(self, type_id: int, data: dict) -> None:
        name = str(data.get("name", "")).strip()
        if len(name) < 3:
            raise AppError("Укажите название типа местообитания.")
        try:
            level = int(data.get("attraction_level", 3))
        except (TypeError, ValueError):
            raise AppError("Уровень привлекательности должен быть от 1 до 5.")
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE habitat_type SET name = ?, description = ?, attraction_level = ? WHERE id = ?",
                (name, str(data.get("description", "")).strip(), level, type_id),
            )

    def delete_habitat_type(self, type_id: int) -> None:
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM habitat_type WHERE id = ?", (type_id,))

    def list_measure_types(self) -> list[dict]:
        rows = self.db.query(
            """
            SELECT mt.*,
                   (SELECT COUNT(*) FROM measure m WHERE m.measure_type_id = mt.id) AS measure_count
              FROM measure_type mt ORDER BY mt.name
            """
        )
        return [dict(r) for r in rows]

    def create_measure_type(self, data: dict) -> int:
        name = str(data.get("name", "")).strip()
        if len(name) < 3:
            raise AppError("Укажите название типа мероприятия.")
        try:
            days = int(data.get("default_days", 14))
        except (TypeError, ValueError):
            raise AppError("Нормативный срок должен быть целым числом дней.")
        if not 1 <= days <= 365:
            raise AppError("Нормативный срок должен быть от 1 до 365 дней.")
        with self.db.transaction() as conn:
            cur = conn.execute(
                "INSERT INTO measure_type (name, description, default_days) VALUES (?, ?, ?)",
                (name, str(data.get("description", "")).strip(), days),
            )
            return int(cur.lastrowid)

    def update_measure_type(self, type_id: int, data: dict) -> None:
        name = str(data.get("name", "")).strip()
        if len(name) < 3:
            raise AppError("Укажите название типа мероприятия.")
        try:
            days = int(data.get("default_days", 14))
        except (TypeError, ValueError):
            raise AppError("Нормативный срок должен быть целым числом дней.")
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE measure_type SET name = ?, description = ?, default_days = ? WHERE id = ?",
                (name, str(data.get("description", "")).strip(), days, type_id),
            )

    def delete_measure_type(self, type_id: int) -> None:
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM measure_type WHERE id = ?", (type_id,))

    # ----------------------------- Отчёты -----------------------------
    def operational_report(self, status: str = "", date_from: str = "", date_to: str = "",
                           observer: str = "") -> ReportResult:
        d1, d2 = check_date_range(date_from or "01.01.2026", date_to or "31.12.2026")
        where = ["status IN ('запланировано', 'проведено')", "survey_date BETWEEN ? AND ?"]
        params: list[Any] = [d1, d2]
        if status:
            where.append("status = ?")
            params.append(status)
        if observer.strip():
            where.append("py_lower(observer) LIKE py_lower(?)")
            params.append(f"%{observer.strip()}%")
        sql = f"""
            SELECT survey_id, survey_date, site_code, site_name, habitat_type, observer,
                   status, total_birds, species_count, risk_index,
                   CASE WHEN status = 'запланировано' AND survey_date < date('now', 'localtime')
                        THEN 1 ELSE 0 END AS is_overdue
              FROM v_survey_summary
             WHERE {' AND '.join(where)}
             ORDER BY survey_date, survey_id
        """
        rows = [dict(r) for r in self.db.query(sql, params)]
        columns = [
            ReportColumn("survey_id", "№", 45, "int"),
            ReportColumn("survey_date", "Дата", 85, "date"),
            ReportColumn("site_name", "Участок", 210),
            ReportColumn("habitat_type", "Тип местообитания", 170),
            ReportColumn("observer", "Наблюдатель", 130),
            ReportColumn("status", "Статус", 100, "status"),
            ReportColumn("total_birds", "Птиц", 60, "int"),
            ReportColumn("species_count", "Видов", 55, "int"),
            ReportColumn("risk_index", "Индекс", 75, "int"),
            ReportColumn("is_overdue", "Просрочено", 95, "bool"),
        ]
        total_birds = sum(int(r["total_birds"] or 0) for r in rows)
        overdue = sum(1 for r in rows if r["is_overdue"])
        summary = [
            ("Обследований", format_int(len(rows))),
            ("Всего птиц", format_int(total_birds)),
            ("Просроченных", format_int(overdue)),
        ]
        return ReportResult("Оперативный отчёт по незавершённым обследованиям", columns, rows, summary)

    def summary_report(self, date_from: str, date_to: str, group_by: str = "habitat") -> ReportResult:
        d1, d2 = check_date_range(date_from, date_to)
        group_expr = "habitat_type" if group_by == "habitat" else "site_name"
        group_label = "Тип местообитания" if group_by == "habitat" else "Участок"
        sql = f"""
            WITH filtered AS (
                SELECT * FROM v_survey_summary
                 WHERE survey_date BETWEEN ? AND ?
                   AND status IN ('обработано', 'закрыто')
            )
            SELECT
                {group_expr} AS group_name,
                COUNT(*) AS survey_count,
                SUM(total_birds) AS total_birds,
                ROUND(AVG(total_birds), 1) AS avg_birds,
                ROUND(AVG(species_count), 1) AS avg_species,
                MAX(risk_index) AS max_risk,
                ROUND(AVG(risk_index), 1) AS avg_risk,
                SUM(CASE WHEN max_hazard_class BETWEEN 1 AND 2 THEN 1 ELSE 0 END) AS hazardous_surveys
              FROM filtered
             GROUP BY {group_expr}
             ORDER BY total_birds DESC, group_name
        """
        rows = [dict(r) for r in self.db.query(sql, (d1, d2))]
        columns = [
            ReportColumn("group_name", group_label, 350),
            ReportColumn("survey_count", "Обследований", 100, "int"),
            ReportColumn("total_birds", "Всего птиц", 100, "int"),
            ReportColumn("avg_birds", "Среднее/обсл.", 130, "float"),
            ReportColumn("avg_species", "Ср. видов", 100, "float"),
            ReportColumn("max_risk", "Макс.", 90, "int"),
            ReportColumn("avg_risk", "Ср. индекс", 110, "float"),
            ReportColumn("hazardous_surveys", "Опасные", 100, "int"),
        ]
        total_birds = sum(int(r["total_birds"] or 0) for r in rows)
        total_surveys = sum(int(r["survey_count"] or 0) for r in rows)
        summary = [
            ("Групп", format_int(len(rows))),
            ("Обследований", format_int(total_surveys)),
            ("Всего птиц", format_int(total_birds)),
        ]
        return ReportResult("Сводный отчёт за период", columns, rows, summary)

    def problem_report(self, check_date: str, risk_threshold: int = config.RISK_THRESHOLD,
                       habitat_type_id: int | None = None) -> ReportResult:
        check = parse_date(check_date, "контрольная дата").isoformat()
        try:
            threshold = int(risk_threshold)
        except (TypeError, ValueError):
            raise AppError("Порог индекса должен быть целым числом.")
        habitat_where = ""
        params: list[Any] = [check, check, check, threshold, threshold]
        if habitat_type_id:
            habitat_where = " AND st.habitat_type_id = ?"
        sql = f"""
            WITH last_survey AS (
                SELECT site_id, MAX(survey_date) AS last_date
                  FROM survey
                 WHERE status IN ('обработано', 'закрыто')
                   AND survey_date <= ?
                 GROUP BY site_id
            ),
            risk AS (
                SELECT v.site_id, v.survey_date, v.risk_index, v.max_hazard_class, v.total_birds
                  FROM v_survey_summary v
                  JOIN last_survey ls ON ls.site_id = v.site_id AND ls.last_date = v.survey_date
            ),
            overdue AS (
                SELECT site_id, COUNT(*) AS overdue_count
                  FROM measure
                 WHERE status = 'запланировано' AND planned_date < ?
                 GROUP BY site_id
            ),
            hazardous AS (
                SELECT s.site_id, COUNT(*) AS hazardous_sightings
                  FROM sighting sg
                  JOIN survey s ON s.id = sg.survey_id
                  JOIN species sp ON sp.id = sg.species_id
                 WHERE sp.hazard_class <= 2
                   AND s.status IN ('обработано', 'закрыто')
                   AND s.survey_date >= date(?, '-90 day')
                 GROUP BY s.site_id
            )
            SELECT
                st.id AS site_id,
                st.code AS site_code,
                st.name AS site_name,
                ht.name AS habitat_type,
                r.survey_date AS last_survey_date,
                COALESCE(r.risk_index, 0) AS risk_index,
                COALESCE(r.max_hazard_class, 0) AS max_hazard_class,
                COALESCE(o.overdue_count, 0) AS overdue_count,
                COALESCE(h.hazardous_sightings, 0) AS hazardous_sightings,
                TRIM(
                    CASE WHEN COALESCE(r.risk_index, 0) >= ? THEN 'высокий индекс; ' ELSE '' END ||
                    CASE WHEN COALESCE(o.overdue_count, 0) > 0 THEN 'просроченные мероприятия; ' ELSE '' END ||
                    CASE WHEN COALESCE(h.hazardous_sightings, 0) > 0 THEN 'опасные виды; ' ELSE '' END
                ) AS problem_reason
              FROM site st
              JOIN habitat_type ht ON ht.id = st.habitat_type_id
              LEFT JOIN risk r ON r.site_id = st.id
              LEFT JOIN overdue o ON o.site_id = st.id
              LEFT JOIN hazardous h ON h.site_id = st.id
             WHERE (COALESCE(r.risk_index, 0) >= ?
                    OR COALESCE(o.overdue_count, 0) > 0
                    OR COALESCE(h.hazardous_sightings, 0) > 0)
                   {habitat_where}
             ORDER BY risk_index DESC, overdue_count DESC, st.code
        """
        if habitat_type_id:
            params.append(habitat_type_id)
        rows = [dict(r) for r in self.db.query(sql, params)]
        columns = [
            ReportColumn("site_code", "Код", 50),
            ReportColumn("site_name", "Участок", 200),
            ReportColumn("habitat_type", "Тип местообитания", 160),
            ReportColumn("last_survey_date", "Последнее", 90, "date"),
            ReportColumn("risk_index", "Индекс", 70, "int"),
            ReportColumn("max_hazard_class", "Класс", 55, "int"),
            ReportColumn("overdue_count", "Просроч.", 75, "int"),
            ReportColumn("hazardous_sightings", "Опас. встреч", 95, "int"),
            ReportColumn("problem_reason", "Причина", 270),
        ]
        summary = [
            ("Проблемных участков", format_int(len(rows))),
            ("Просроченных мероприятий", format_int(sum(int(r["overdue_count"] or 0) for r in rows))),
            ("Опасных встреч", format_int(sum(int(r["hazardous_sightings"] or 0) for r in rows))),
        ]
        return ReportResult("Проблемный отчёт по местообитаниям", columns, rows, summary)

    # -------------------------- Дашборд -------------------------------
    def dashboard(self) -> dict:
        return {
            "surveys": self.db.scalar("SELECT COUNT(*) FROM survey", default=0),
            "planned": self.db.scalar("SELECT COUNT(*) FROM survey WHERE status = 'запланировано'", default=0),
            "conducted": self.db.scalar("SELECT COUNT(*) FROM survey WHERE status = 'проведено'", default=0),
            "sites": self.db.scalar("SELECT COUNT(*) FROM site", default=0),
            "species": self.db.scalar("SELECT COUNT(*) FROM species", default=0),
            "sightings": self.db.scalar("SELECT COUNT(*) FROM sighting", default=0),
            "measures_planned": self.db.scalar("SELECT COUNT(*) FROM measure WHERE status = 'запланировано'", default=0),
            "measures_overdue": self.db.scalar(
                "SELECT COUNT(*) FROM measure WHERE status = 'запланировано' AND planned_date < date('now', 'localtime')",
                default=0,
            ),
            "total_birds": self.db.scalar(
                "SELECT COALESCE(SUM(bird_count), 0) FROM sighting", default=0
            ),
        }
