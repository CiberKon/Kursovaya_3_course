# -*- coding: utf-8 -*-
"""Формы для участков, видов, мероприятий и справочников."""
from __future__ import annotations

import tkinter as tk
from datetime import date, timedelta
from tkinter import ttk

from ..services import OrnitologyService, format_date
from . import theme, widgets
from .theme import COLORS


class SiteDialog(widgets.FormDialog):
    def __init__(self, parent: tk.Misc, service: OrnitologyService, site: dict | None = None):
        title = "Редактирование участка" if site else "Новый участок"
        subtitle = "Местообитание в приаэродромной территории"
        super().__init__(parent, title, subtitle, width=600, height=790)
        self.service = service
        self.site = site
        habitats = service.list_habitat_types()
        self.habitat_map = {h["name"]: h["id"] for h in habitats}
        current_habitat = site["habitat_type"] if site else next(iter(self.habitat_map), "")

        self.code_var = tk.StringVar(value=site["code"] if site else service.next_site_code())
        self.name_var = tk.StringVar(value=site["name"] if site else "")
        self.habitat_var = tk.StringVar(value=current_habitat)
        self.area_var = tk.StringVar(value=str(site["area_ha"]).replace(".", ",") if site else "1,0")
        self.distance_var = tk.StringVar(value=str(site["distance_to_runway_m"]) if site else "1000")
        self.coords_var = tk.StringVar(value=site["coordinates"] if site else "")
        self.status_var = tk.StringVar(value=site["status"] if site else "активен")

        self.add_field("Код участка", ttk.Entry(self.body, textvariable=self.code_var),
                       "Формат: УЧ-01, УЧ-02 и т. д.")
        self.add_field("Название", ttk.Entry(self.body, textvariable=self.name_var))
        self.add_field("Тип местообитания", ttk.Combobox(
            self.body, textvariable=self.habitat_var, values=list(self.habitat_map.keys()),
            state="readonly"))
        geo = tk.Frame(self.body, bg=COLORS["card"])
        geo.grid_columnconfigure(0, weight=1)
        geo.grid_columnconfigure(1, weight=1)
        for col, (label, var) in enumerate((
            ("Площадь, га", self.area_var),
            ("Удалённость от ВПП, м", self.distance_var),
        )):
            cell = tk.Frame(geo, bg=COLORS["card"])
            cell.grid(row=0, column=col, sticky="ew", padx=(0, 8) if col == 0 else (8, 0))
            tk.Label(cell, text=label, bg=COLORS["card"], fg=COLORS["text"],
                     font=(theme.FONT_FAMILY, 9, "bold"), anchor="w").pack(fill="x", pady=(0, 3))
            ttk.Entry(cell, textvariable=var).pack(fill="x")
        self.add_label("Характеристики участка")
        self.add_widget(geo)
        self.add_field("Координаты", ttk.Entry(self.body, textvariable=self.coords_var),
                       "Например: 52.1087 N, 23.8962 E")
        self.add_field("Статус", ttk.Combobox(
            self.body, textvariable=self.status_var,
            values=("активен", "наблюдение", "исключён"), state="readonly"))
        self.add_label("Описание")
        self.notes = widgets.make_text(self.body, height=4)
        self.add_widget(self.notes, (0, 0))
        if site:
            widgets.text_set(self.notes, site.get("description", ""))

    def on_save(self) -> None:
        from ..db import AppError
        if self.habitat_var.get() not in self.habitat_map:
            raise AppError("Не выбран тип местообитания.")
        data = {
            "code": self.code_var.get(),
            "name": self.name_var.get(),
            "habitat_type_id": self.habitat_map[self.habitat_var.get()],
            "area_ha": self.area_var.get(),
            "distance_to_runway_m": self.distance_var.get(),
            "coordinates": self.coords_var.get(),
            "status": self.status_var.get(),
            "description": widgets.text_get(self.notes),
        }
        if self.site:
            self.service.update_site(self.site["id"], data)
            self.result_id = self.site["id"]
        else:
            self.result_id = self.service.create_site(data)


class SpeciesDialog(widgets.FormDialog):
    def __init__(self, parent: tk.Misc, service: OrnitologyService, species: dict | None = None):
        title = "Редактирование вида" if species else "Новый вид птицы"
        subtitle = "Справочник видов и их орнитологической опасности"
        super().__init__(parent, title, subtitle, width=600, height=720)
        self.service = service
        self.species = species
        self.name_var = tk.StringVar(value=species["name_ru"] if species else "")
        self.latin_var = tk.StringVar(value=species["name_latin"] if species else "")
        self.size_var = tk.StringVar(value=species["size_category"] if species else "средняя")
        hazard = species["hazard_class"] if species else 2
        self.hazard_var = tk.StringVar(value=f"{hazard} — {self._hazard_label(hazard)}")
        self.protected_var = tk.BooleanVar(value=bool(species["is_protected"]) if species else False)

        self.add_field("Русское название", ttk.Entry(self.body, textvariable=self.name_var))
        self.add_field("Латинское название", ttk.Entry(self.body, textvariable=self.latin_var))
        self.add_field("Размерная категория", ttk.Combobox(
            self.body, textvariable=self.size_var, values=("малая", "средняя", "крупная"),
            state="readonly"))
        self.add_field("Класс опасности", ttk.Combobox(
            self.body, textvariable=self.hazard_var, state="readonly",
            values=[f"{i} — {self._hazard_label(i)}" for i in range(1, 5)]),
            "1 — особо опасный, 4 — малоопасный")
        ttk.Checkbutton(self.body, text="Охраняемый вид", variable=self.protected_var).grid(
            row=self._row, column=0, sticky="w", pady=(6, 8))
        self._row += 1
        self.add_label("Примечания")
        self.notes = widgets.make_text(self.body, height=5)
        self.add_widget(self.notes, (0, 0))
        if species:
            widgets.text_set(self.notes, species.get("notes", ""))
        self.error_label.configure(wraplength=520)

    @staticmethod
    def _hazard_label(level: int) -> str:
        return {1: "особо опасный", 2: "опасный", 3: "умеренно опасный", 4: "малоопасный"}[level]

    def on_save(self) -> None:
        hazard = int(self.hazard_var.get().split(" ")[0])
        data = {
            "name_ru": self.name_var.get(),
            "name_latin": self.latin_var.get(),
            "size_category": self.size_var.get(),
            "hazard_class": hazard,
            "is_protected": self.protected_var.get(),
            "notes": widgets.text_get(self.notes),
        }
        if self.species:
            self.service.update_species(self.species["id"], data)
            self.result_id = self.species["id"]
        else:
            self.result_id = self.service.create_species(data)


class MeasureDialog(widgets.FormDialog):
    def __init__(self, parent: tk.Misc, service: OrnitologyService, measure: dict | None = None,
                 site_id: int | None = None):
        title = "Редактирование мероприятия" if measure else "Новое мероприятие"
        subtitle = "Планирование работ по снижению привлекательности местообитания"
        super().__init__(parent, title, subtitle, width=600, height=760)
        self.service = service
        self.measure = measure
        sites = service.list_sites()
        self.site_map = {f"{s['code']} — {s['name']}": s["id"] for s in sites}
        types = service.list_measure_types()
        self.type_map = {t["name"]: t["id"] for t in types}
        current_site = ""
        if measure:
            for label, sid in self.site_map.items():
                if sid == measure["site_id"]:
                    current_site = label
                    break
        elif site_id:
            for label, sid in self.site_map.items():
                if sid == site_id:
                    current_site = label
                    break
        self.site_var = tk.StringVar(value=current_site or next(iter(self.site_map), ""))
        self.type_var = tk.StringVar(value=measure["measure_type"] if measure else next(iter(self.type_map), ""))
        self.planned_var = tk.StringVar(
            value=format_date(measure["planned_date"]) if measure else format_date(date.today() + timedelta(days=14)))
        self.responsible_var = tk.StringVar(value=measure["responsible"] if measure else "Каневега К.А.")

        self.add_field("Участок", ttk.Combobox(
            self.body, textvariable=self.site_var, values=list(self.site_map.keys()),
            state="readonly"))
        self.add_field("Тип мероприятия", ttk.Combobox(
            self.body, textvariable=self.type_var, values=list(self.type_map.keys()),
            state="readonly"))
        self.add_field("Плановая дата", ttk.Entry(self.body, textvariable=self.planned_var),
                       "Формат: ДД.ММ.ГГГГ")
        self.add_field("Ответственный", ttk.Entry(self.body, textvariable=self.responsible_var))
        self.add_label("Описание работ")
        self.notes = widgets.make_text(self.body, height=6)
        self.add_widget(self.notes, (0, 0))
        if measure:
            widgets.text_set(self.notes, measure.get("description", ""))

    def on_save(self) -> None:
        from ..db import AppError
        if self.site_var.get() not in self.site_map:
            raise AppError("Не выбран участок.")
        if self.type_var.get() not in self.type_map:
            raise AppError("Не выбран тип мероприятия.")
        data = {
            "site_id": self.site_map[self.site_var.get()],
            "measure_type_id": self.type_map[self.type_var.get()],
            "planned_date": self.planned_var.get(),
            "responsible": self.responsible_var.get(),
            "description": widgets.text_get(self.notes),
            "survey_id": self.measure.get("survey_id") if self.measure else None,
        }
        if self.measure:
            self.service.update_measure(self.measure["id"], data)
            self.result_id = self.measure["id"]
        else:
            self.result_id = self.service.create_measure(data)


class CompleteMeasureDialog(widgets.FormDialog):
    def __init__(self, parent: tk.Misc, service: OrnitologyService, measure: dict):
        super().__init__(parent, "Выполнение мероприятия",
                         f"{measure['measure_type']} · {measure['site_code']} {measure['site_name']}",
                         width=560, height=560)
        self.service = service
        self.measure = measure
        self.actual_var = tk.StringVar(value=format_date(date.today()))
        self.add_field("Фактическая дата", ttk.Entry(self.body, textvariable=self.actual_var),
                       "Формат: ДД.ММ.ГГГГ, не раньше плановой даты")
        self.add_label("Результат выполнения")
        self.result_text = widgets.make_text(self.body, height=6)
        self.add_widget(self.result_text, (0, 0))
        widgets.text_set(self.result_text, "Работы выполнены в полном объёме, замечаний нет.")

    def on_save(self) -> None:
        self.service.complete_measure(self.measure["id"], self.actual_var.get(),
                                      widgets.text_get(self.result_text))
        self.result_id = self.measure["id"]


class HabitatTypeDialog(widgets.FormDialog):
    def __init__(self, parent: tk.Misc, service: OrnitologyService, item: dict | None = None):
        title = "Редактирование типа местообитания" if item else "Новый тип местообитания"
        super().__init__(parent, title, "Справочник типов местообитаний", width=560, height=560)
        self.service = service
        self.item = item
        self.name_var = tk.StringVar(value=item["name"] if item else "")
        self.level_var = tk.StringVar(value=str(item["attraction_level"]) if item else "3")
        self.add_field("Название", ttk.Entry(self.body, textvariable=self.name_var))
        self.add_field("Привлекательность для птиц (1–5)", ttk.Spinbox(
            self.body, from_=1, to=5, textvariable=self.level_var),
            "5 — очень высокая привлекательность")
        self.add_label("Описание")
        self.notes = widgets.make_text(self.body, height=5)
        self.add_widget(self.notes, (0, 0))
        if item:
            widgets.text_set(self.notes, item.get("description", ""))

    def on_save(self) -> None:
        data = {"name": self.name_var.get(), "attraction_level": self.level_var.get(),
                "description": widgets.text_get(self.notes)}
        if self.item:
            self.service.update_habitat_type(self.item["id"], data)
            self.result_id = self.item["id"]
        else:
            self.result_id = self.service.create_habitat_type(data)


class MeasureTypeDialog(widgets.FormDialog):
    def __init__(self, parent: tk.Misc, service: OrnitologyService, item: dict | None = None):
        title = "Редактирование типа мероприятия" if item else "Новый тип мероприятия"
        super().__init__(parent, title, "Справочник мероприятий", width=560, height=560)
        self.service = service
        self.item = item
        self.name_var = tk.StringVar(value=item["name"] if item else "")
        self.days_var = tk.StringVar(value=str(item["default_days"]) if item else "14")
        self.add_field("Название", ttk.Entry(self.body, textvariable=self.name_var))
        self.add_field("Нормативный срок, дней", ttk.Spinbox(
            self.body, from_=1, to=365, textvariable=self.days_var))
        self.add_label("Описание")
        self.notes = widgets.make_text(self.body, height=5)
        self.add_widget(self.notes, (0, 0))
        if item:
            widgets.text_set(self.notes, item.get("description", ""))

    def on_save(self) -> None:
        data = {"name": self.name_var.get(), "default_days": self.days_var.get(),
                "description": widgets.text_get(self.notes)}
        if self.item:
            self.service.update_measure_type(self.item["id"], data)
            self.result_id = self.item["id"]
        else:
            self.result_id = self.service.create_measure_type(data)
