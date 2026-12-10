# -*- coding: utf-8 -*-
"""Автоматизированные тесты АРМ «Орнитолог».

Запуск из корня проекта:
    python -m unittest discover -s tests -v
"""
from __future__ import annotations

import sqlite3
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import config  # noqa: E402
from app.db import AppError, Database, build_database  # noqa: E402
from app.services import OrnitologyService  # noqa: E402


class BaseCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="ornitolog_test_")
        self.db_path = Path(self.tmp.name) / "test.db"
        build_database(self.db_path, force=True)
        self.db = Database(self.db_path)
        self.db.connect()
        self.svc = OrnitologyService(self.db)

    def tearDown(self) -> None:
        self.db.close()
        self.tmp.cleanup()

    def new_survey(self, day: date | None = None, site_id: int = 1) -> int:
        day = day or date.today()
        return self.svc.create_survey({
            "site_id": site_id,
            "survey_date": day.strftime("%d.%m.%Y"),
            "start_time": "09:00",
            "end_time": "10:30",
            "weather": "ясно",
            "temperature_c": 5,
            "wind_speed_ms": "2,0",
            "observer": "Тестовый наблюдатель",
            "notes": "Тестовое обследование",
        })

    def conduct(self, survey_id: int) -> None:
        self.svc.transition_survey(survey_id, "проведено")

    def add_sighting(self, survey_id: int, count: int = 10, species_id: int = 1,
                     observed_at: str = "09:30") -> int:
        return self.svc.add_sighting(survey_id, {
            "species_id": species_id,
            "bird_count": count,
            "activity": "кормление",
            "distance_m": 500,
            "flight_height_m": 10,
            "observed_at": observed_at,
            "notes": "Тестовая встреча",
        })


class SchemaTests(BaseCase):
    def test_01_schema_objects(self) -> None:
        tables = {r[0] for r in self.db.query(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
        self.assertTrue({"habitat_type", "site", "species", "survey", "sighting",
                         "measure_type", "measure", "survey_status_history"} <= tables)
        views = {r[0] for r in self.db.query(
            "SELECT name FROM sqlite_master WHERE type='view'")}
        self.assertEqual({"v_survey_summary", "v_site_card", "v_measure_card"}, views)
        indexes = {r[0] for r in self.db.query(
            "SELECT name FROM sqlite_master WHERE type='index'")}
        self.assertIn("idx_survey_date_status", indexes)
        triggers = {r[0] for r in self.db.query(
            "SELECT name FROM sqlite_master WHERE type='trigger'")}
        self.assertGreaterEqual(len(triggers), 4)

    def test_02_foreign_key_enforced(self) -> None:
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.connection.execute(
                "INSERT INTO survey (site_id, survey_date, start_time, end_time, weather, "
                "temperature_c, wind_speed_ms, observer) "
                "VALUES (999, '2026-12-08', '09:00', '10:00', 'ясно', 0, 1, 'Тест')")

    def test_03_check_bird_count(self) -> None:
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.connection.execute(
                "INSERT INTO sighting (survey_id, species_id, bird_count, activity, "
                "distance_m, flight_height_m, observed_at) "
                "VALUES (53, 1, 0, 'кормление', 100, 0, '10:00')")

    def test_04_unique_site_code(self) -> None:
        with self.assertRaises(AppError):
            self.svc.create_site({
                "code": "УЧ-01", "name": "Дубликат", "habitat_type_id": 1,
                "area_ha": 1, "distance_to_runway_m": 100, "coordinates": "",
                "status": "активен", "description": "",
            })

    def test_05_unique_sighting(self) -> None:
        survey_id = self.new_survey()
        self.conduct(survey_id)
        self.add_sighting(survey_id, 5, 1, "09:30")
        with self.assertRaises(AppError):
            self.add_sighting(survey_id, 7, 1, "09:30")

    def test_06_foreign_key_check_empty(self) -> None:
        self.assertEqual(list(self.db.connection.execute("PRAGMA foreign_key_check")), [])

    def test_07_index_plan(self) -> None:
        plan = list(self.db.connection.execute(
            "EXPLAIN QUERY PLAN "
            "SELECT id FROM survey INDEXED BY idx_survey_date_status "
            "WHERE survey_date BETWEEN '2026-01-01' AND '2026-12-31' "
            "AND status = 'проведено' ORDER BY survey_date"))
        text = " ".join(str(row[-1]) for row in plan)
        self.assertIn("idx_survey_date_status", text)


class StateMachineTests(BaseCase):
    def test_10_valid_transitions(self) -> None:
        survey_id = self.new_survey()
        self.assertEqual(self.svc.get_survey(survey_id)["status"], "запланировано")
        self.conduct(survey_id)
        self.assertEqual(self.svc.get_survey(survey_id)["status"], "проведено")
        self.add_sighting(survey_id, 3)
        result = self.svc.transition_survey(survey_id, "обработано")
        self.assertEqual(result["new"], "обработано")
        self.assertEqual(self.svc.get_survey(survey_id)["status"], "обработано")
        self.svc.transition_survey(survey_id, "закрыто")
        self.assertEqual(self.svc.get_survey(survey_id)["status"], "закрыто")
        statuses = [h["new_status"] for h in self.svc.get_survey_history(survey_id)]
        self.assertEqual(statuses, ["запланировано", "проведено", "обработано", "закрыто"])

    def test_11_invalid_transition(self) -> None:
        survey_id = self.new_survey()
        with self.assertRaises(AppError):
            self.svc.transition_survey(survey_id, "закрыто")
        self.assertEqual(self.svc.get_survey(survey_id)["status"], "запланировано")

    def test_12_future_survey_cannot_be_conducted(self) -> None:
        survey_id = self.new_survey(date.today() + timedelta(days=3))
        with self.assertRaises(AppError):
            self.svc.transition_survey(survey_id, "проведено")

    def test_13_sighting_only_in_conducted(self) -> None:
        survey_id = self.new_survey()
        with self.assertRaises(AppError):
            self.add_sighting(survey_id, 5)

    def test_14_sighting_time_within_survey(self) -> None:
        survey_id = self.new_survey()
        self.conduct(survey_id)
        with self.assertRaises(AppError):
            self.add_sighting(survey_id, 5, 1, "11:00")

    def test_15_closed_survey_cannot_be_deleted(self) -> None:
        survey_id = self.new_survey()
        self.conduct(survey_id)
        self.add_sighting(survey_id, 5)
        self.svc.transition_survey(survey_id, "обработано")
        self.svc.transition_survey(survey_id, "закрыто")
        with self.assertRaises(AppError):
            self.svc.delete_survey(survey_id)

    def test_16_planned_survey_can_be_deleted(self) -> None:
        survey_id = self.new_survey()
        self.svc.delete_survey(survey_id)
        with self.assertRaises(AppError):
            self.svc.get_survey(survey_id)


class CalculationTests(BaseCase):
    def test_20_risk_recalculation(self) -> None:
        survey_id = self.new_survey()
        self.conduct(survey_id)
        s1 = self.add_sighting(survey_id, 10, 1, "09:10")   # 10 * 10 = 100
        row = self.svc.get_survey(survey_id)
        self.assertEqual(row["total_birds"], 10)
        self.assertEqual(row["risk_index"], 100)
        self.assertEqual(row["max_hazard_class"], 1)

        s2 = self.add_sighting(survey_id, 5, 2, "09:20")    # 5 * 5 = 25
        row = self.svc.get_survey(survey_id)
        self.assertEqual(row["risk_index"], 125)
        self.assertEqual(row["species_count"], 2)

        self.svc.update_sighting(s1, {
            "species_id": 1, "bird_count": 20, "activity": "кормление",
            "distance_m": 400, "flight_height_m": 0, "observed_at": "09:10", "notes": "",
        })
        self.assertEqual(self.svc.get_survey(survey_id)["risk_index"], 225)

        self.svc.delete_sighting(s2)
        self.assertEqual(self.svc.get_survey(survey_id)["risk_index"], 200)
        self.assertEqual(self.svc.get_survey(survey_id)["total_birds"], 20)

    def test_21_view_matches_raw_sum(self) -> None:
        survey_id = self.new_survey()
        self.conduct(survey_id)
        self.add_sighting(survey_id, 12, 1, "09:15")
        self.add_sighting(survey_id, 7, 4, "09:45")
        view = self.svc.get_survey(survey_id)
        raw_birds = self.db.scalar(
            "SELECT COALESCE(SUM(bird_count),0) FROM sighting WHERE survey_id=?", (survey_id,))
        self.assertEqual(view["total_birds"], raw_birds)
        self.assertEqual(view["sighting_rows"], 2)

    def test_22_process_high_risk_transaction(self) -> None:
        survey_id = self.new_survey()
        self.conduct(survey_id)
        self.add_sighting(survey_id, 100, 1, "09:20")  # индекс 1000
        before = self.db.scalar(
            "SELECT COUNT(*) FROM measure WHERE site_id = 1 AND survey_id = ?", (survey_id,))
        result = self.svc.transition_survey(survey_id, "обработано")
        after = self.db.scalar(
            "SELECT COUNT(*) FROM measure WHERE site_id = 1 AND survey_id = ?", (survey_id,))
        self.assertEqual(result["measures"], 2)
        self.assertEqual(after - before, 2)
        self.assertEqual(self.svc.get_survey(survey_id)["status"], "обработано")
        measure_types = {r[0] for r in self.db.query(
            "SELECT measure_type_id FROM measure WHERE survey_id = ?", (survey_id,))}
        self.assertEqual(measure_types, {4, 9})

    def test_23_transaction_rollback(self) -> None:
        survey_id = self.new_survey()
        with self.assertRaises(AppError):
            with self.db.transaction() as conn:
                conn.execute("UPDATE survey SET status='проведено' WHERE id=?", (survey_id,))
                conn.execute(
                    "INSERT INTO measure (site_id, measure_type_id, planned_date, status, responsible) "
                    "VALUES (999, 1, '2026-12-20', 'запланировано', 'Тест')")
        self.assertEqual(self.svc.get_survey(survey_id)["status"], "запланировано")

    def test_24_measure_workflow(self) -> None:
        planned = (date.today() + timedelta(days=5)).isoformat()
        measure_id = self.svc.create_measure({
            "site_id": 1, "measure_type_id": 1, "planned_date": planned,
            "responsible": "Тестовый исполнитель", "description": "Тест", "survey_id": None,
        })
        actual = (date.today() + timedelta(days=6)).isoformat()
        self.svc.complete_measure(measure_id, actual, "Выполнено в срок")
        row = self.svc.get_measure(measure_id)
        self.assertEqual(row["status"], "выполнено")
        with self.assertRaises(AppError):
            self.svc.delete_measure(measure_id)
        measure2 = self.svc.create_measure({
            "site_id": 1, "measure_type_id": 2, "planned_date": planned,
            "responsible": "Тестовый исполнитель", "description": "Тест", "survey_id": None,
        })
        self.svc.cancel_measure(measure2)
        self.svc.delete_measure(measure2)
        with self.assertRaises(AppError):
            self.svc.get_measure(measure2)


class ReportTests(BaseCase):
    def test_30_operational_report(self) -> None:
        result = self.svc.operational_report()
        self.assertTrue(result.rows)
        self.assertTrue(all(r["status"] in ("запланировано", "проведено") for r in result.rows))
        overdue = sum(1 for r in result.rows if r["is_overdue"])
        db_overdue = self.db.scalar(
            "SELECT COUNT(*) FROM survey WHERE status='запланировано' AND survey_date < date('now','localtime')")
        self.assertEqual(overdue, db_overdue)

    def test_31_summary_report_totals(self) -> None:
        result = self.svc.summary_report("01.01.2026", "31.12.2026", "habitat")
        self.assertTrue(result.rows)
        total = sum(int(r["total_birds"]) for r in result.rows)
        surveys = sum(int(r["survey_count"]) for r in result.rows)
        db_total = self.db.scalar(
            "SELECT COALESCE(SUM(total_birds),0) FROM v_survey_summary "
            "WHERE survey_date BETWEEN '2026-01-01' AND '2026-12-31' "
            "AND status IN ('обработано','закрыто')")
        db_surveys = self.db.scalar(
            "SELECT COUNT(*) FROM survey WHERE survey_date BETWEEN '2026-01-01' AND '2026-12-31' "
            "AND status IN ('обработано','закрыто')")
        self.assertEqual(total, db_total)
        self.assertEqual(surveys, db_surveys)

    def test_32_problem_report(self) -> None:
        result = self.svc.problem_report("08.12.2026", 800)
        self.assertTrue(result.rows)
        overdue = sum(int(r["overdue_count"]) for r in result.rows)
        db_overdue = self.db.scalar(
            "SELECT COUNT(*) FROM measure WHERE status='запланировано' AND planned_date < '2026-12-08'")
        self.assertEqual(overdue, db_overdue)
        self.assertTrue(all(
            int(r["risk_index"]) >= 800 or int(r["overdue_count"]) > 0 or int(r["hazardous_sightings"]) > 0
            for r in result.rows))

    def test_33_csv_export(self) -> None:
        result = self.svc.operational_report()
        path = Path(self.tmp.name) / "report.csv"
        result.export_csv(path)
        raw = path.read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        text = raw.decode("utf-8-sig")
        lines = text.strip().splitlines()
        self.assertEqual(len(lines), len(result.rows) + 1)
        self.assertIn(";", lines[0])
        self.assertIn("Дата", lines[0])

    def test_34_unicode_search(self) -> None:
        found = self.svc.list_surveys(search="пруд")
        self.assertTrue(found)
        self.assertTrue(all("пруд" in (r["site_name"] + r["site_code"] + r["observer"]).lower()
                            for r in found))
        sites = self.svc.list_sites(search="пруд")
        self.assertTrue(sites)

    def test_35_combined_filters(self) -> None:
        rows = self.svc.list_surveys(status="закрыто", date_from="01.01.2026",
                                     date_to="30.06.2026", habitat_type_id=1)
        self.assertTrue(rows)
        for row in rows:
            self.assertEqual(row["status"], "закрыто")
            self.assertEqual(row["habitat_type_id"], 1)
            self.assertLessEqual(row["survey_date"], "2026-06-30")
        self.assertEqual(len(self.svc.list_surveys()), 64)

    def test_36_empty_result(self) -> None:
        rows = self.svc.list_surveys(search="несуществующий-участок-xyz")
        self.assertEqual(rows, [])


class IntegrityTests(BaseCase):
    def test_40_delete_site_restricted(self) -> None:
        with self.assertRaises(AppError):
            self.svc.delete_site(1)

    def test_41_delete_species_restricted(self) -> None:
        with self.assertRaises(AppError):
            self.svc.delete_species(1)

    def test_42_site_crud(self) -> None:
        site_id = self.svc.create_site({
            "code": "УЧ-99", "name": "Тестовый участок", "habitat_type_id": 1,
            "area_ha": "2,5", "distance_to_runway_m": 1200,
            "coordinates": "52.0 N, 23.0 E", "status": "активен", "description": "Тест",
        })
        self.assertEqual(self.svc.get_site(site_id)["name"], "Тестовый участок")
        self.svc.update_site(site_id, {
            "code": "УЧ-99", "name": "Тестовый участок 2", "habitat_type_id": 2,
            "area_ha": 3.0, "distance_to_runway_m": 1300,
            "coordinates": "", "status": "наблюдение", "description": "",
        })
        self.assertEqual(self.svc.get_site(site_id)["name"], "Тестовый участок 2")
        self.svc.delete_site(site_id)
        with self.assertRaises(AppError):
            self.svc.get_site(site_id)

    def test_43_schema_rebuild(self) -> None:
        path2 = Path(self.tmp.name) / "rebuild.db"
        build_database(path2, force=True)
        conn = sqlite3.connect(path2)
        try:
            self.assertGreaterEqual(conn.execute("SELECT COUNT(*) FROM survey").fetchone()[0], 50)
            self.assertGreaterEqual(conn.execute("SELECT COUNT(*) FROM sighting").fetchone()[0], 100)
            self.assertGreater(conn.execute("SELECT COUNT(*) FROM survey_status_history").fetchone()[0], 50)
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
