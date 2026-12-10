# -*- coding: utf-8 -*-
"""Страница журнала обследований."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from .. import config
from ..db import AppError
from ..services import (OrnitologyService, format_date, format_datetime,
                        format_int, format_float)
from . import survey_dialog, theme, widgets
from .theme import COLORS


class SurveysPage(tk.Frame):
    def __init__(self, parent: tk.Misc, app, service: OrnitologyService):
        super().__init__(parent, bg=COLORS["bg"])
        self.app = app
        self.service = service
        self.rows: list[dict] = []
        self.sightings: list[dict] = []
        self.selected_id: int | None = None
        self.sort_key = "date_desc"
        self._build()
        self.refresh()

    # ------------------------------------------------------------------
    def _build(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Панель фильтров
        filter_card = theme.card(self)
        filter_card.grid(row=0, column=0, sticky="ew", padx=18, pady=(14, 10))
        filter_card.grid_columnconfigure(0, weight=1)

        def label(parent, text, row, col, **kw):
            tk.Label(parent, text=text, bg=COLORS["card"], fg=COLORS["muted"],
                     font=(theme.FONT_FAMILY, 8, "bold"), anchor="w").grid(
                row=row, column=col, sticky="w", padx=kw.get("padx", (0, 10)), pady=(8, 3))

        label(filter_card, "ПОИСК", 0, 0)
        label(filter_card, "СТАТУС", 0, 1)
        label(filter_card, "ТИП МЕСТООБИТАНИЯ", 0, 2)
        label(filter_card, "ПЕРИОД С", 0, 3)
        label(filter_card, "ПО", 0, 4)

        self.search_var = tk.StringVar()
        self.search = widgets.SearchEntry(filter_card, self.search_var,
                                          "Участок, код или наблюдатель", width=24)
        self.search.grid(row=1, column=0, sticky="ew", padx=(0, 12), pady=(0, 12))
        self.search.bind("<Return>", lambda _e: self.refresh())

        self.status_var = tk.StringVar(value="Все статусы")
        self.status_combo = ttk.Combobox(
            filter_card, textvariable=self.status_var, state="readonly", width=13,
            values=("Все статусы", "запланировано", "проведено", "обработано", "закрыто", "отменено"))
        self.status_combo.grid(row=1, column=1, sticky="w", padx=(0, 12), pady=(0, 12))

        habitats = self.service.list_habitat_types()
        self.habitat_map = {"Все типы": None}
        self.habitat_map.update({h["name"]: h["id"] for h in habitats})
        self.habitat_var = tk.StringVar(value="Все типы")
        self.habitat_combo = ttk.Combobox(
            filter_card, textvariable=self.habitat_var, state="readonly", width=21,
            values=list(self.habitat_map.keys()))
        self.habitat_combo.grid(row=1, column=2, sticky="w", padx=(0, 12), pady=(0, 12))

        self.date_from_var = tk.StringVar()
        self.date_to_var = tk.StringVar()
        date_from = ttk.Entry(filter_card, textvariable=self.date_from_var, width=10)
        date_from.grid(row=1, column=3, sticky="w", padx=(0, 8), pady=(0, 12))
        date_to = ttk.Entry(filter_card, textvariable=self.date_to_var, width=10)
        date_to.grid(row=1, column=4, sticky="w", padx=(0, 12), pady=(0, 12))
        for entry in (date_from, date_to):
            entry.bind("<Return>", lambda _e: self.refresh())

        buttons = tk.Frame(filter_card, bg=COLORS["card"])
        buttons.grid(row=1, column=5, sticky="e", pady=(0, 12))
        theme.make_button(buttons, "Найти", self.refresh, "primary").pack(side="left", padx=(0, 6))
        theme.make_button(buttons, "Сбросить", self.reset_filters, "ghost").pack(side="left")

        # Основная область
        paned = tk.PanedWindow(self, orient="horizontal", bg=COLORS["bg"],
                               sashwidth=8, sashrelief="flat", bd=0)
        paned.grid(row=1, column=0, sticky="nsew", padx=18, pady=(0, 14))
        self.paned = paned
        self.after(120, lambda: paned.sash_place(0, 660, 0))

        left = tk.Frame(paned, bg=COLORS["bg"])
        left.grid_rowconfigure(1, weight=1)
        left.grid_columnconfigure(0, weight=1)
        paned.add(left, minsize=560, stretch="always")

        list_card = theme.card(left)
        list_card.grid(row=0, column=0, rowspan=2, sticky="nsew")
        list_card.grid_rowconfigure(1, weight=1)
        list_card.grid_columnconfigure(0, weight=1)

        list_header = tk.Frame(list_card, bg=COLORS["card"], padx=16, pady=12)
        list_header.grid(row=0, column=0, sticky="ew")
        tk.Label(list_header, text="Журнал обследований", bg=COLORS["card"],
                 fg=COLORS["text"], font=(theme.FONT_FAMILY, 13, "bold")).pack(side="left")
        self.count_label = tk.Label(list_header, text="", bg=COLORS["card"],
                                    fg=COLORS["muted"], font=(theme.FONT_FAMILY, 9))
        self.count_label.pack(side="left", padx=(10, 0))
        theme.make_button(list_header, "+ Новое обследование", self.create_survey,
                          "primary").pack(side="right")

        tree_frame = tk.Frame(list_card, bg=COLORS["card"])
        tree_frame.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 8))
        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)
        columns = [
            ("id", "№", 38, "center"),
            ("date", "Дата", 88, "center"),
            ("site", "Участок", 195, "w"),
            ("status", "Статус", 95, "w"),
            ("birds", "Птиц", 55, "center"),
            ("risk", "Индекс", 65, "center"),
        ]
        self.tree = ttk.Treeview(tree_frame, columns=[c[0] for c in columns],
                                 show="headings", selectmode="browse")
        for key, text, width, anchor in columns:
            self.tree.heading(key, text=text, anchor=anchor,
                              command=lambda k=key: self._sort_by(k))
            self.tree.column(key, width=width, minwidth=40, anchor=anchor,
                             stretch=key == "site")
        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Double-1>", lambda _e: self.edit_survey())

        for status, bg in config.STATUS_BG.items():
            self.tree.tag_configure(f"st_{status}", background=bg,
                                    foreground=config.STATUS_COLORS[status])

        self.empty_list = widgets.EmptyState(
            tree_frame, "Обследования не найдены",
            "Измените условия поиска или сбросьте фильтры.", "⌕")
        list_hint = tk.Label(list_card, text="Двойной щелчок открывает карточку обследования",
                             bg=COLORS["card"], fg=COLORS["muted"],
                             font=(theme.FONT_FAMILY, 8), anchor="w")
        list_hint.grid(row=2, column=0, sticky="w", padx=16, pady=(0, 10))

        # Правая карточка
        self.detail_card = theme.card(paned)
        paned.add(self.detail_card, minsize=500, stretch="always")
        self.detail_card.grid_columnconfigure(0, weight=1)
        self.detail_card.grid_rowconfigure(3, weight=1)

        self.detail_header = tk.Frame(self.detail_card, bg=COLORS["card"], padx=18, pady=14)
        self.detail_header.grid(row=0, column=0, sticky="ew")
        self.detail_header.grid_columnconfigure(0, weight=1)
        self.site_title = tk.Label(self.detail_header, text="Выберите обследование",
                                   bg=COLORS["card"], fg=COLORS["text"],
                                   font=(theme.FONT_FAMILY, 14, "bold"), anchor="w",
                                   justify="left", wraplength=330)
        self.site_title.grid(row=0, column=0, sticky="w")
        self.site_code = tk.Label(self.detail_header, text="", bg=COLORS["card"],
                                  fg=COLORS["muted"], font=(theme.FONT_FAMILY, 9), anchor="w")
        self.site_code.grid(row=1, column=0, sticky="w", pady=(2, 0))
        self.status_pill = widgets.StatusPill(self.detail_header, "")
        self.status_pill.grid(row=0, column=1, sticky="ne", padx=(8, 0))

        self.info_frame = tk.Frame(self.detail_card, bg=COLORS["card"], padx=18)
        self.info_frame.grid(row=1, column=0, sticky="ew")
        self.info_labels: dict[str, tk.Label] = {}
        info_fields = [
            ("date", "Дата", 0, 0), ("time", "Время", 0, 1), ("habitat", "Тип местообитания", 0, 2),
            ("observer", "Наблюдатель", 1, 0), ("weather", "Погода", 1, 1), ("geo", "Площадь / ВПП", 1, 2),
        ]
        for key, label, row, col in info_fields:
            self.info_frame.grid_columnconfigure(col, weight=1)
            self.info_labels[key] = widgets.labeled_value(
                self.info_frame, label, "—", row=row, column=col, wraplength=165)

        metrics = tk.Frame(self.detail_card, bg=COLORS["card"], padx=18, pady=2)
        metrics.grid(row=2, column=0, sticky="ew")
        for i in range(4):
            metrics.grid_columnconfigure(i, weight=1)
        self.card_birds = widgets.StatCard(metrics, "ПТИЦ", "—")
        self.card_species = widgets.StatCard(metrics, "ВИДОВ", "—", accent=COLORS["info"])
        self.card_risk = widgets.StatCard(metrics, "ИНДЕКС", "—", accent=COLORS["accent"])
        self.card_hazard = widgets.StatCard(metrics, "КЛАСС", "—", accent=COLORS["warning"])
        for i, card in enumerate((self.card_birds, self.card_species,
                                  self.card_risk, self.card_hazard)):
            card.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 5, 0))

        notebook = ttk.Notebook(self.detail_card)
        notebook.grid(row=3, column=0, sticky="nsew", padx=16, pady=(0, 8))

        sightings_tab = tk.Frame(notebook, bg=COLORS["card"], padx=8, pady=8)
        sightings_tab.grid_rowconfigure(1, weight=1)
        sightings_tab.grid_columnconfigure(0, weight=1)
        notebook.add(sightings_tab, text="  Встречи  ")
        sighting_toolbar = tk.Frame(sightings_tab, bg=COLORS["card"])
        sighting_toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        self.btn_add_sighting = theme.make_button(
            sighting_toolbar, "+ Добавить", self.add_sighting, "secondary")
        self.btn_add_sighting.pack(side="left", padx=(0, 5))
        self.btn_edit_sighting = theme.make_button(
            sighting_toolbar, "Изменить", self.edit_sighting, "ghost")
        self.btn_edit_sighting.pack(side="left")
        self.btn_del_sighting = theme.make_button(
            sighting_toolbar, "Удалить", self.delete_sighting, "ghost")
        self.btn_del_sighting.pack(side="left")

        sight_frame = tk.Frame(sightings_tab, bg=COLORS["card"])
        sight_frame.grid(row=1, column=0, sticky="nsew")
        sight_frame.grid_rowconfigure(0, weight=1)
        sight_frame.grid_columnconfigure(0, weight=1)
        sight_columns = [
            ("species", "Вид", 145, "w"),
            ("count", "Числ.", 44, "center"),
            ("activity", "Активность", 78, "w"),
            ("distance", "Расст.", 54, "center"),
            ("height", "Выс.", 46, "center"),
            ("time", "Время", 48, "center"),
        ]
        self.sight_tree = ttk.Treeview(sight_frame, columns=[c[0] for c in sight_columns],
                                       show="headings", selectmode="browse", height=6)
        for key, text, width, anchor in sight_columns:
            self.sight_tree.heading(key, text=text, anchor=anchor)
            self.sight_tree.column(key, width=width, minwidth=36, anchor=anchor,
                                   stretch=key == "species")
        self.sight_tree.grid(row=0, column=0, sticky="nsew")
        sight_scroll = ttk.Scrollbar(sight_frame, orient="vertical", command=self.sight_tree.yview)
        sight_scroll.grid(row=0, column=1, sticky="ns")
        self.sight_tree.configure(yscrollcommand=sight_scroll.set)
        self.sight_tree.tag_configure("hazard1", foreground=COLORS["danger"])
        self.sight_tree.tag_configure("hazard2", foreground=COLORS["warning"])
        self.sight_tree.bind("<Double-1>", lambda _e: self.edit_sighting())

        history_tab = tk.Frame(notebook, bg=COLORS["card"], padx=8, pady=8)
        history_tab.grid_rowconfigure(0, weight=1)
        history_tab.grid_columnconfigure(0, weight=1)
        notebook.add(history_tab, text="  История  ")
        hist_frame = tk.Frame(history_tab, bg=COLORS["card"])
        hist_frame.grid(row=0, column=0, sticky="nsew")
        hist_frame.grid_rowconfigure(0, weight=1)
        hist_frame.grid_columnconfigure(0, weight=1)
        hist_columns = [
            ("date", "Изменено", 105, "w"),
            ("old", "Было", 92, "w"),
            ("new", "Стало", 92, "w"),
            ("who", "Кто", 100, "w"),
            ("comment", "Комментарий", 150, "w"),
        ]
        self.hist_tree = ttk.Treeview(hist_frame, columns=[c[0] for c in hist_columns],
                                      show="headings", selectmode="none", height=6)
        for key, text, width, anchor in hist_columns:
            self.hist_tree.heading(key, text=text, anchor=anchor)
            self.hist_tree.column(key, width=width, minwidth=50, anchor=anchor,
                                  stretch=key == "comment")
        self.hist_tree.grid(row=0, column=0, sticky="nsew")
        hist_scroll = ttk.Scrollbar(hist_frame, orient="vertical", command=self.hist_tree.yview)
        hist_scroll.grid(row=0, column=1, sticky="ns")
        self.hist_tree.configure(yscrollcommand=hist_scroll.set)

        actions = tk.Frame(self.detail_card, bg=COLORS["card"], padx=16, pady=8)
        actions.grid(row=4, column=0, sticky="ew")
        self.btn_edit = theme.make_button(actions, "Изменить", self.edit_survey, "secondary")
        self.btn_edit.pack(side="left", padx=(0, 5))
        self.btn_primary = theme.make_button(actions, "Провести", self._primary_action, "primary")
        self.btn_primary.pack(side="left", padx=(0, 5))
        self.btn_cancel = theme.make_button(actions, "Отменить", self.cancel_survey, "ghost")
        self.btn_cancel.pack(side="left")
        self.btn_delete = theme.make_button(actions, "Удалить", self.delete_survey, "danger")
        self.btn_delete.pack(side="right")

        self.detail_empty = widgets.EmptyState(
            self.detail_card, "Обследование не выбрано",
            "Выберите запись в журнале слева, чтобы увидеть карточку.", "◫")
        self.detail_empty.place(relx=0.5, rely=0.5, anchor="center")

    # ------------------------------------------------------------------
    def _filters(self) -> dict:
        status = "" if self.status_var.get() == "Все статусы" else self.status_var.get()
        return {
            "search": self.search.value(),
            "status": status,
            "date_from": self.date_from_var.get().strip(),
            "date_to": self.date_to_var.get().strip(),
            "habitat_type_id": self.habitat_map.get(self.habitat_var.get()),
            "sort": self.sort_key,
        }

    def refresh(self, select_id: int | None = None) -> None:
        try:
            self.rows = self.service.list_surveys(**self._filters())
        except AppError as exc:
            widgets.show_error(self, "Не удалось загрузить обследования", exc.message, exc.hint)
            return
        self.tree.delete(*self.tree.get_children())
        for idx, row in enumerate(self.rows):
            self.tree.insert(
                "", "end", iid=str(idx),
                values=(
                    row["survey_id"],
                    format_date(row["survey_date"]),
                    f"{row['site_code']}  {row['site_name']}",
                    row["status"],
                    format_int(row["total_birds"]),
                    format_int(row["risk_index"]),
                ),
                tags=(f"st_{row['status']}",),
            )
        self.count_label.configure(text=f"{len(self.rows)} записей")
        if self.rows:
            self.empty_list.hide()
            target = select_id or self.selected_id
            index = None
            if target:
                for i, row in enumerate(self.rows):
                    if row["survey_id"] == target:
                        index = i
                        break
            if index is None:
                index = 0
            self.tree.selection_set(str(index))
            self.tree.see(str(index))
            self._load_detail(self.rows[index])
        else:
            self.empty_list.show()
            self.selected_id = None
            self._clear_detail()
            self.detail_empty.place(relx=0.5, rely=0.5, anchor="center")
        self.app.refresh_status()

    def reset_filters(self) -> None:
        self.search.clear()
        self.search_var.set("")
        self.status_var.set("Все статусы")
        self.habitat_var.set("Все типы")
        self.date_from_var.set("")
        self.date_to_var.set("")
        self.sort_key = "date_desc"
        self.selected_id = None
        self.refresh()

    def _sort_by(self, key: str) -> None:
        mapping = {
            "date": ("date_desc", "date_asc"),
            "risk": ("risk_desc", "date_desc"),
            "birds": ("birds_desc", "date_desc"),
            "site": ("site_asc", "date_desc"),
        }
        if key in mapping:
            self.sort_key = mapping[key][1] if self.sort_key == mapping[key][0] else mapping[key][0]
        self.refresh()

    def _on_select(self, _event=None) -> None:
        selection = self.tree.selection()
        if not selection:
            return
        try:
            index = int(selection[0])
            row = self.rows[index]
        except (ValueError, IndexError):
            return
        self._load_detail(row)

    # ------------------------------------------------------------------
    def _clear_detail(self) -> None:
        self.site_title.configure(text="Выберите обследование")
        self.site_code.configure(text="")
        self.status_pill.set("")
        for label in self.info_labels.values():
            label.configure(text="—")
        for card in (self.card_birds, self.card_species, self.card_risk, self.card_hazard):
            card.set("—")
        self.sight_tree.delete(*self.sight_tree.get_children())
        self.hist_tree.delete(*self.hist_tree.get_children())
        for btn in (self.btn_edit, self.btn_primary, self.btn_cancel, self.btn_delete,
                    self.btn_add_sighting, self.btn_edit_sighting, self.btn_del_sighting):
            btn.state(["disabled"])

    def _load_detail(self, row: dict) -> None:
        self.selected_id = row["survey_id"]
        self.detail_empty.place_forget()
        self.site_title.configure(text=row["site_name"])
        self.site_code.configure(text=f"{row['site_code']} · обследование №{row['survey_id']}")
        self.status_pill.set(row["status"])
        self.info_labels["date"].configure(text=format_date(row["survey_date"]))
        self.info_labels["time"].configure(text=f"{row['start_time']}–{row['end_time']}")
        self.info_labels["habitat"].configure(text=row["habitat_type"])
        self.info_labels["observer"].configure(text=row["observer"])
        self.info_labels["weather"].configure(
            text=f"{row['weather']}, {row['temperature_c']} °C, {format_float(row['wind_speed_ms'])} м/с")
        self.info_labels["geo"].configure(
            text=f"{format_float(row['area_ha'])} га · {format_int(row['distance_to_runway_m'])} м до ВПП")
        self.card_birds.set(format_int(row["total_birds"]), f"{format_float(row['birds_per_ha'], 2)} на га")
        self.card_species.set(format_int(row["species_count"]), f"{format_int(row['sighting_rows'])} встреч")
        self.card_risk.set(format_int(row["risk_index"]), config.risk_category(row["risk_index"]),
                           config.risk_color(row["risk_index"]))
        hazard = int(row["max_hazard_class"] or 0)
        self.card_hazard.set(str(hazard) if hazard else "—",
                             config.HAZARD_LEVELS.get(hazard, "нет данных"),
                             COLORS["danger"] if hazard == 1 else COLORS["warning"] if hazard == 2 else COLORS["info"])

        # Встречи
        self.sightings = self.service.list_sightings(row["survey_id"])
        self.sight_tree.delete(*self.sight_tree.get_children())
        for idx, sg in enumerate(self.sightings):
            tag = "hazard1" if sg["hazard_class"] == 1 else "hazard2" if sg["hazard_class"] == 2 else ""
            self.sight_tree.insert(
                "", "end", iid=str(idx),
                values=(sg["name_ru"], sg["bird_count"], sg["activity"],
                        sg["distance_m"], sg["flight_height_m"], sg["observed_at"]),
                tags=(tag,) if tag else (),
            )

        # История
        history = self.service.get_survey_history(row["survey_id"])
        self.hist_tree.delete(*self.hist_tree.get_children())
        for h in history:
            self.hist_tree.insert(
                "", "end",
                values=(format_datetime(h["changed_at"]), h["old_status"], h["new_status"],
                        h["changed_by"], h["comment"]),
            )

        status = row["status"]
        # Доступность действий
        self._enable(self.btn_edit, status == "запланировано")
        self._enable(self.btn_cancel, status == "запланировано")
        self._enable(self.btn_delete, status in ("запланировано", "отменено"))
        primary = {"запланировано": "Провести", "проведено": "Обработать",
                   "обработано": "Закрыть"}.get(status)
        if primary:
            self.btn_primary.configure(text=primary)
            self.btn_primary.state(["!disabled"])
        else:
            self.btn_primary.configure(text="—")
            self.btn_primary.state(["disabled"])
        can_sight = status == "проведено"
        for btn in (self.btn_add_sighting, self.btn_edit_sighting, self.btn_del_sighting):
            self._enable(btn, can_sight)

    @staticmethod
    def _enable(button: ttk.Button, enabled: bool) -> None:
        button.state(["!disabled"] if enabled else ["disabled"])

    # ------------------------------------------------------------------
    def create_survey(self) -> None:
        dialog = survey_dialog.SurveyDialog(self, self.service)
        dialog.show_modal()
        if dialog.saved and dialog.result_id:
            self.refresh(select_id=dialog.result_id)

    def edit_survey(self) -> None:
        if not self.selected_id:
            return
        row = next((r for r in self.rows if r["survey_id"] == self.selected_id), None)
        if not row:
            return
        if row["status"] != "запланировано":
            widgets.show_info(self, "Редактирование недоступно",
                              "Изменять можно только запланированное обследование.",
                              "Проведённые и обработанные обследования хранятся как история.")
            return
        dialog = survey_dialog.SurveyDialog(self, self.service, row)
        dialog.show_modal()
        if dialog.saved:
            self.refresh(select_id=dialog.result_id)

    def _primary_action(self) -> None:
        if not self.selected_id:
            return
        row = next((r for r in self.rows if r["survey_id"] == self.selected_id), None)
        if not row:
            return
        status = row["status"]
        if status == "запланировано":
            if not widgets.ask_confirm(
                self, "Провести обследование?",
                "Обследование будет переведено в статус «Проведено». "
                "После этого можно добавлять встречи птиц.",
                "Провести", danger=False,
            ):
                return
            try:
                self.service.transition_survey(self.selected_id, "проведено")
            except AppError as exc:
                widgets.show_error(self, "Не удалось изменить статус", exc.message, exc.hint)
                return
            widgets.show_info(self, "Обследование проведено",
                              "Теперь добавьте встречи птиц на вкладке «Встречи».")
            self.refresh(select_id=self.selected_id)
        elif status == "проведено":
            try:
                result = self.service.transition_survey(self.selected_id, "обработано")
            except AppError as exc:
                widgets.show_error(self, "Не удалось обработать обследование", exc.message, exc.hint)
                return
            message = (f"Обследование обработано. Орнитологический индекс: "
                       f"{format_int(result.get('risk', 0))}.")
            if result.get("measures"):
                message += (f"\nАвтоматически создано мероприятий: {result['measures']} — "
                            + ", ".join(result.get("measure_names", [])) + ".")
            widgets.show_info(self, "Обследование обработано", message,
                              "Созданные мероприятия доступны в разделе «Мероприятия».")
            self.refresh(select_id=self.selected_id)
        elif status == "обработано":
            if not widgets.ask_confirm(
                self, "Закрыть обследование?",
                "После закрытия обследование станет доступно только для просмотра. "
                "Изменить данные или удалить его будет нельзя.",
                "Закрыть", danger=False,
            ):
                return
            try:
                self.service.transition_survey(self.selected_id, "закрыто")
            except AppError as exc:
                widgets.show_error(self, "Не удалось закрыть обследование", exc.message, exc.hint)
                return
            self.refresh(select_id=self.selected_id)

    def cancel_survey(self) -> None:
        if not self.selected_id:
            return
        if not widgets.ask_confirm(
            self, "Отменить обследование?",
            "Обследование будет переведено в статус «Отменено». "
            "Его можно будет удалить, но нельзя вернуть в работу.",
            "Отменить обследование", danger=True,
        ):
            return
        try:
            self.service.transition_survey(self.selected_id, "отменено")
        except AppError as exc:
            widgets.show_error(self, "Не удалось отменить обследование", exc.message, exc.hint)
            return
        self.refresh(select_id=self.selected_id)

    def delete_survey(self) -> None:
        if not self.selected_id:
            return
        if not widgets.ask_confirm(
            self, "Удалить обследование?",
            "Запись будет удалена вместе со встречами и историей статусов. "
            "Действие нельзя отменить.",
            "Удалить", danger=True,
        ):
            return
        try:
            self.service.delete_survey(self.selected_id)
        except AppError as exc:
            widgets.show_error(self, "Не удалось удалить обследование", exc.message, exc.hint)
            return
        self.selected_id = None
        self.refresh()

    # ------------------------------------------------------------------
    def add_sighting(self) -> None:
        if not self.selected_id:
            return
        row = next((r for r in self.rows if r["survey_id"] == self.selected_id), None)
        if not row:
            return
        if row["status"] != "проведено":
            widgets.show_info(self, "Добавление встречи недоступно",
                              "Встречи добавляются только в проведённое обследование.",
                              "Переведите обследование в статус «Проведено».")
            return
        dialog = survey_dialog.SightingDialog(self, self.service, row)
        dialog.show_modal()
        if dialog.saved:
            self.refresh(select_id=self.selected_id)

    def edit_sighting(self) -> None:
        index = widgets.tree_selected_index(self.sight_tree)
        if index is None or index >= len(self.sightings):
            return
        row = next((r for r in self.rows if r["survey_id"] == self.selected_id), None)
        if not row:
            return
        dialog = survey_dialog.SightingDialog(self, self.service, row, self.sightings[index])
        dialog.show_modal()
        if dialog.saved:
            self.refresh(select_id=self.selected_id)

    def delete_sighting(self) -> None:
        index = widgets.tree_selected_index(self.sight_tree)
        if index is None or index >= len(self.sightings):
            return
        sighting = self.sightings[index]
        if not widgets.ask_confirm(
            self, "Удалить встречу?",
            f"Встреча «{sighting['name_ru']}» ({sighting['bird_count']} особей) будет удалена. "
            "Показатели обследования пересчитаются автоматически.",
            "Удалить", danger=True,
        ):
            return
        try:
            self.service.delete_sighting(sighting["id"])
        except AppError as exc:
            widgets.show_error(self, "Не удалось удалить встречу", exc.message, exc.hint)
            return
        self.refresh(select_id=self.selected_id)
