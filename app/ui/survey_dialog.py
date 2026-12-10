# -*- coding: utf-8 -*-
"""Формы обследования и встречи."""
from __future__ import annotations

import tkinter as tk
from datetime import date
from tkinter import ttk

from ..db import AppError
from ..services import OrnitologyService, format_date
from . import theme, widgets
from .theme import COLORS


class SurveyDialog(widgets.FormDialog):
    def __init__(self, parent: tk.Misc, service: OrnitologyService,
                 survey: dict | None = None):
        title = "Редактирование обследования" if survey else "Новое обследование"
        subtitle = ("Изменение запланированного обследования" if survey
                    else "Планирование орнитологического обследования участка")
        super().__init__(parent, title, subtitle, width=600, height=790)
        self.service = service
        self.survey = survey

        sites = service.list_sites(status="")
        self.site_map = {f"{s['code']} — {s['name']}": s["id"] for s in sites}
        site_values = list(self.site_map.keys())
        current_site = ""
        if survey:
            for label, site_id in self.site_map.items():
                if site_id == survey["site_id"]:
                    current_site = label
                    break

        self.site_var = tk.StringVar(value=current_site or (site_values[0] if site_values else ""))
        self.date_var = tk.StringVar(value=format_date(survey["survey_date"]) if survey else format_date(date.today()))
        self.start_var = tk.StringVar(value=survey["start_time"] if survey else "09:00")
        self.end_var = tk.StringVar(value=survey["end_time"] if survey else "10:30")
        self.weather_var = tk.StringVar(value=survey["weather"] if survey else "ясно")
        self.temp_var = tk.StringVar(value=str(survey["temperature_c"]) if survey else "10")
        self.wind_var = tk.StringVar(value=str(survey["wind_speed_ms"]).replace(".", ",") if survey else "2,5")
        self.observer_var = tk.StringVar(value=survey["observer"] if survey else "Каневега К.А.")

        self.add_field("Участок обследования", ttk.Combobox(
            self.body, textvariable=self.site_var, values=site_values, state="readonly"))
        self.add_field("Дата обследования", ttk.Entry(self.body, textvariable=self.date_var),
                       "Формат: ДД.ММ.ГГГГ")
        times = tk.Frame(self.body, bg=COLORS["card"])
        times.grid_columnconfigure(0, weight=1)
        times.grid_columnconfigure(1, weight=1)
        for col, (label, var) in enumerate((("Начало", self.start_var), ("Окончание", self.end_var))):
            cell = tk.Frame(times, bg=COLORS["card"])
            cell.grid(row=0, column=col, sticky="ew", padx=(0, 8) if col == 0 else (8, 0))
            tk.Label(cell, text=label, bg=COLORS["card"], fg=COLORS["text"],
                     font=(theme.FONT_FAMILY, 9, "bold"), anchor="w").pack(fill="x", pady=(0, 3))
            ttk.Entry(cell, textvariable=var, width=10).pack(fill="x")
        self.add_label("Интервал обследования", "Формат: ЧЧ:ММ, окончание позже начала")
        self.add_widget(times)

        self.add_field("Погодные условия", ttk.Combobox(
            self.body, textvariable=self.weather_var,
            values=("ясно", "облачно", "пасмурно", "дождь", "снег", "туман", "сильный ветер"),
            state="readonly"))

        climate = tk.Frame(self.body, bg=COLORS["card"])
        climate.grid_columnconfigure(0, weight=1)
        climate.grid_columnconfigure(1, weight=1)
        for col, (label, var, frm, to, inc) in enumerate((
            ("Температура, °C", self.temp_var, -40, 45, 1),
            ("Ветер, м/с", self.wind_var, 0, 40, 0.5),
        )):
            cell = tk.Frame(climate, bg=COLORS["card"])
            cell.grid(row=0, column=col, sticky="ew", padx=(0, 8) if col == 0 else (8, 0))
            tk.Label(cell, text=label, bg=COLORS["card"], fg=COLORS["text"],
                     font=(theme.FONT_FAMILY, 9, "bold"), anchor="w").pack(fill="x", pady=(0, 3))
            ttk.Spinbox(cell, from_=frm, to=to, increment=inc, textvariable=var).pack(fill="x")
        self.add_label("Метеопараметры")
        self.add_widget(climate)

        self.add_field("Наблюдатель", ttk.Entry(self.body, textvariable=self.observer_var),
                       "ФИО или должность сотрудника орнитологической службы")
        self.add_label("Примечания")
        self.notes = widgets.make_text(self.body, height=4)
        self.add_widget(self.notes, (0, 0))
        if survey:
            widgets.text_set(self.notes, survey.get("notes", ""))

        if not survey:
            tk.Label(self.body, text="Новое обследование создаётся в статусе «Запланировано».",
                     bg=COLORS["card"], fg=COLORS["muted"],
                     font=(theme.FONT_FAMILY, 8), anchor="w").grid(
                row=self._row, column=0, sticky="w", pady=(10, 0))
        self.after(50, lambda: self.save_button.focus_set())

    def on_save(self) -> None:
        site_label = self.site_var.get().strip()
        if site_label not in self.site_map:
            raise AppError("Не выбран участок обследования.", "Выберите участок из списка.")
        data = {
            "site_id": self.site_map[site_label],
            "survey_date": self.date_var.get(),
            "start_time": self.start_var.get(),
            "end_time": self.end_var.get(),
            "weather": self.weather_var.get(),
            "temperature_c": self.temp_var.get(),
            "wind_speed_ms": self.wind_var.get(),
            "observer": self.observer_var.get(),
            "notes": widgets.text_get(self.notes),
        }
        if self.survey:
            self.service.update_survey(self.survey["survey_id"], data)
            self.result_id = self.survey["survey_id"]
        else:
            self.result_id = self.service.create_survey(data)


class SightingDialog(widgets.FormDialog):
    def __init__(self, parent: tk.Misc, service: OrnitologyService, survey: dict,
                 sighting: dict | None = None):
        title = "Редактирование встречи" if sighting else "Новая встреча"
        subtitle = f"Обследование №{survey['survey_id']} · {format_date(survey['survey_date'])} · {survey['site_name']}"
        super().__init__(parent, title, subtitle, width=580, height=770)
        self.service = service
        self.survey = survey
        self.sighting = sighting
        species = service.list_species(sort="hazard")
        self.species_map = {
            f"{sp['name_ru']} — класс {sp['hazard_class']}": sp["id"] for sp in species
        }
        current_species = ""
        if sighting:
            for label, sp_id in self.species_map.items():
                if sp_id == sighting["species_id"]:
                    current_species = label
                    break
        self.species_var = tk.StringVar(value=current_species or next(iter(self.species_map), ""))
        self.count_var = tk.StringVar(value=str(sighting["bird_count"]) if sighting else "1")
        self.activity_var = tk.StringVar(value=sighting["activity"] if sighting else "кормление")
        self.distance_var = tk.StringVar(value=str(sighting["distance_m"]) if sighting else "500")
        self.height_var = tk.StringVar(value=str(sighting["flight_height_m"]) if sighting else "0")
        self.time_var = tk.StringVar(value=sighting["observed_at"] if sighting else survey["start_time"])

        self.add_field("Вид птицы", ttk.Combobox(
            self.body, textvariable=self.species_var, values=list(self.species_map.keys()),
            state="readonly"))
        self.add_field("Численность, особей", ttk.Spinbox(
            self.body, from_=1, to=100000, textvariable=self.count_var))
        self.add_field("Активность", ttk.Combobox(
            self.body, textvariable=self.activity_var,
            values=("кормление", "отдых", "перелёт", "гнездование", "взлёт", "посадка", "перемещение"),
            state="readonly"))
        self.add_field("Время встречи", ttk.Entry(self.body, textvariable=self.time_var),
                       f"В пределах интервала обследования {survey['start_time']}–{survey['end_time']}")

        geo = tk.Frame(self.body, bg=COLORS["card"])
        geo.grid_columnconfigure(0, weight=1)
        geo.grid_columnconfigure(1, weight=1)
        for col, (label, var, frm, to) in enumerate((
            ("Расстояние до ВПП, м", self.distance_var, 0, 30000),
            ("Высота полёта, м", self.height_var, 0, 12000),
        )):
            cell = tk.Frame(geo, bg=COLORS["card"])
            cell.grid(row=0, column=col, sticky="ew", padx=(0, 8) if col == 0 else (8, 0))
            tk.Label(cell, text=label, bg=COLORS["card"], fg=COLORS["text"],
                     font=(theme.FONT_FAMILY, 9, "bold"), anchor="w").pack(fill="x", pady=(0, 3))
            ttk.Spinbox(cell, from_=frm, to=to, textvariable=var).pack(fill="x")
        self.add_label("Пространственные характеристики")
        self.add_widget(geo)

        self.add_label("Примечания")
        self.notes = widgets.make_text(self.body, height=4)
        self.add_widget(self.notes, (0, 0))
        if sighting:
            widgets.text_set(self.notes, sighting.get("notes", ""))
        self.after(50, lambda: self.save_button.focus_set())

    def on_save(self) -> None:
        label = self.species_var.get().strip()
        if label not in self.species_map:
            raise AppError("Не выбран вид птицы.", "Выберите вид из справочника.")
        data = {
            "species_id": self.species_map[label],
            "bird_count": self.count_var.get(),
            "activity": self.activity_var.get(),
            "distance_m": self.distance_var.get(),
            "flight_height_m": self.height_var.get(),
            "observed_at": self.time_var.get(),
            "notes": widgets.text_get(self.notes),
        }
        if self.sighting:
            self.service.update_sighting(self.sighting["id"], data)
            self.result_id = self.sighting["id"]
        else:
            self.result_id = self.service.add_sighting(self.survey["survey_id"], data)
