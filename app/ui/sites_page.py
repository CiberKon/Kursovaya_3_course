# -*- coding: utf-8 -*-
"""Страница местообитаний (участков)."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from ..db import AppError
from ..services import OrnitologyService, format_date, format_float, format_int
from . import entity_dialogs, theme, widgets
from .theme import COLORS

SITE_STATUS_COLORS = {
    "активен": ("#E3F2E9", "#2E7D5B"),
    "наблюдение": ("#FBF1DC", "#B7791F"),
    "исключён": ("#EEF0F2", "#6B7280"),
}


class SitesPage(tk.Frame):
    def __init__(self, parent: tk.Misc, app, service: OrnitologyService):
        super().__init__(parent, bg=COLORS["bg"])
        self.app = app
        self.service = service
        self.rows: list[dict] = []
        self.selected_id: int | None = None
        self._build()
        self.refresh()

    def _build(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        filter_card = theme.card(self)
        filter_card.grid(row=0, column=0, sticky="ew", padx=18, pady=(14, 10))
        filter_card.grid_columnconfigure(1, weight=1)

        tk.Label(filter_card, text="ПОИСК", bg=COLORS["card"], fg=COLORS["muted"],
                 font=(theme.FONT_FAMILY, 8, "bold")).grid(row=0, column=0, sticky="w", pady=(10, 3))
        tk.Label(filter_card, text="ТИП МЕСТООБИТАНИЯ", bg=COLORS["card"], fg=COLORS["muted"],
                 font=(theme.FONT_FAMILY, 8, "bold")).grid(row=0, column=2, sticky="w", padx=(14, 0), pady=(10, 3))
        tk.Label(filter_card, text="СТАТУС", bg=COLORS["card"], fg=COLORS["muted"],
                 font=(theme.FONT_FAMILY, 8, "bold")).grid(row=0, column=3, sticky="w", padx=(14, 0), pady=(10, 3))

        self.search_var = tk.StringVar()
        self.search = widgets.SearchEntry(filter_card, self.search_var, "Код или название участка", width=34)
        self.search.grid(row=1, column=0, columnspan=2, sticky="ew", padx=(0, 14), pady=(0, 12))
        self.search.bind("<Return>", lambda _e: self.refresh())

        habitats = self.service.list_habitat_types()
        self.habitat_map = {"Все типы": None}
        self.habitat_map.update({h["name"]: h["id"] for h in habitats})
        self.habitat_var = tk.StringVar(value="Все типы")
        ttk.Combobox(filter_card, textvariable=self.habitat_var, state="readonly", width=28,
                     values=list(self.habitat_map.keys())).grid(
            row=1, column=2, sticky="w", padx=(14, 0), pady=(0, 12))

        self.status_var = tk.StringVar(value="Все статусы")
        ttk.Combobox(filter_card, textvariable=self.status_var, state="readonly", width=14,
                     values=("Все статусы", "активен", "наблюдение", "исключён")).grid(
            row=1, column=3, sticky="w", padx=(14, 0), pady=(0, 12))

        buttons = tk.Frame(filter_card, bg=COLORS["card"])
        buttons.grid(row=1, column=4, sticky="e", padx=(14, 0), pady=(0, 12))
        theme.make_button(buttons, "Найти", self.refresh, "primary").pack(side="left", padx=(0, 6))
        theme.make_button(buttons, "Сбросить", self.reset_filters, "ghost").pack(side="left")
        theme.make_button(buttons, "+ Участок", self.create_site, "secondary").pack(side="left", padx=(14, 0))

        paned = tk.PanedWindow(self, orient="horizontal", bg=COLORS["bg"], sashwidth=8,
                               sashrelief="flat", bd=0)
        paned.grid(row=1, column=0, sticky="nsew", padx=18, pady=(0, 14))
        self.after(120, lambda: paned.sash_place(0, 670, 0))

        left = theme.card(paned)
        left.grid_rowconfigure(1, weight=1)
        left.grid_columnconfigure(0, weight=1)
        paned.add(left, minsize=600, stretch="always")
        header = tk.Frame(left, bg=COLORS["card"], padx=16, pady=12)
        header.grid(row=0, column=0, sticky="ew")
        tk.Label(header, text="Местообитания", bg=COLORS["card"], fg=COLORS["text"],
                 font=(theme.FONT_FAMILY, 13, "bold")).pack(side="left")
        self.count_label = tk.Label(header, text="", bg=COLORS["card"], fg=COLORS["muted"],
                                    font=(theme.FONT_FAMILY, 9))
        self.count_label.pack(side="left", padx=(10, 0))

        tree_frame = tk.Frame(left, bg=COLORS["card"])
        tree_frame.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)
        columns = [
            ("code", "Код", 55, "center"),
            ("name", "Название", 240, "w"),
            ("type", "Тип", 190, "w"),
            ("area", "Га", 55, "center"),
            ("distance", "До ВПП, м", 80, "center"),
            ("surveys", "Обсл.", 55, "center"),
            ("overdue", "Просроч.", 65, "center"),
        ]
        self.tree = ttk.Treeview(tree_frame, columns=[c[0] for c in columns], show="headings",
                                 selectmode="browse")
        for key, text, width, anchor in columns:
            self.tree.heading(key, text=text, anchor=anchor)
            self.tree.column(key, width=width, minwidth=40, anchor=anchor, stretch=key == "name")
        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Double-1>", lambda _e: self.edit_site())
        self.empty_list = widgets.EmptyState(tree_frame, "Участки не найдены",
                                             "Измените фильтры или добавьте новый участок.", "⌕")

        self.detail_card = theme.card(paned)
        self.detail_card.grid_columnconfigure(0, weight=1)
        paned.add(self.detail_card, minsize=430, stretch="always")

        detail_header = tk.Frame(self.detail_card, bg=COLORS["card"], padx=18, pady=14)
        detail_header.grid(row=0, column=0, sticky="ew")
        detail_header.grid_columnconfigure(0, weight=1)
        self.title_label = tk.Label(detail_header, text="Выберите участок", bg=COLORS["card"],
                                    fg=COLORS["text"], font=(theme.FONT_FAMILY, 14, "bold"),
                                    anchor="w", wraplength=420, justify="left")
        self.title_label.grid(row=0, column=0, sticky="w")
        self.code_label = tk.Label(detail_header, text="", bg=COLORS["card"], fg=COLORS["muted"],
                                   font=(theme.FONT_FAMILY, 9), anchor="w")
        self.code_label.grid(row=1, column=0, sticky="w", pady=(2, 0))
        self.status_label = tk.Label(detail_header, text="", padx=10, pady=4, bd=0,
                                     font=(theme.FONT_FAMILY, 9, "bold"))
        self.status_label.grid(row=2, column=0, sticky="w", pady=(6, 0))

        info = tk.Frame(self.detail_card, bg=COLORS["card"], padx=18)
        info.grid(row=1, column=0, sticky="ew")
        self.info_labels: dict[str, tk.Label] = {}
        fields = [
            ("type", "Тип местообитания", 0, 0), ("area", "Площадь", 0, 1),
            ("distance", "До ВПП", 0, 2), ("coords", "Координаты", 1, 0),
            ("surveys", "Обследований", 1, 1), ("last", "Последнее", 1, 2),
        ]
        for key, label, row, col in fields:
            info.grid_columnconfigure(col, weight=1)
            self.info_labels[key] = widgets.labeled_value(info, label, "—", row=row, column=col,
                                                         wraplength=150)

        desc_frame = tk.Frame(self.detail_card, bg=COLORS["card"], padx=18, pady=8)
        desc_frame.grid(row=2, column=0, sticky="ew")
        tk.Label(desc_frame, text="ОПИСАНИЕ", bg=COLORS["card"], fg=COLORS["muted"],
                 font=(theme.FONT_FAMILY, 8, "bold"), anchor="w").pack(fill="x")
        self.desc_label = tk.Label(desc_frame, text="—", bg=COLORS["card"], fg=COLORS["text"],
                                   font=(theme.FONT_FAMILY, 9), anchor="w", justify="left",
                                   wraplength=430)
        self.desc_label.pack(fill="x", pady=(4, 0))

        stats = tk.Frame(self.detail_card, bg=COLORS["card"], padx=18, pady=10)
        stats.grid(row=3, column=0, sticky="ew")
        for i in range(3):
            stats.grid_columnconfigure(i, weight=1)
        self.card_area = widgets.StatCard(stats, "ПЛОЩАДЬ, ГА", "—")
        self.card_surveys = widgets.StatCard(stats, "ОБСЛЕДОВАНИЙ", "—", accent=COLORS["info"])
        self.card_overdue = widgets.StatCard(stats, "ПРОСРОЧЕНО МЕР", "—", accent=COLORS["danger"])
        for i, card in enumerate((self.card_area, self.card_surveys, self.card_overdue)):
            card.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 6, 0))

        actions = tk.Frame(self.detail_card, bg=COLORS["card"], padx=18, pady=14)
        actions.grid(row=4, column=0, sticky="ew")
        self.btn_edit = theme.make_button(actions, "Редактировать", self.edit_site, "secondary")
        self.btn_edit.pack(side="left")
        self.btn_delete = theme.make_button(actions, "Удалить", self.delete_site, "danger")
        self.btn_delete.pack(side="right")

        self.detail_empty = widgets.EmptyState(
            self.detail_card, "Участок не выбран",
            "Выберите строку в таблице слева.", "◫")
        self.detail_empty.place(relx=0.5, rely=0.5, anchor="center")

    # ------------------------------------------------------------------
    def refresh(self, select_id: int | None = None) -> None:
        status = "" if self.status_var.get() == "Все статусы" else self.status_var.get()
        try:
            self.rows = self.service.list_sites(
                search=self.search.value(),
                habitat_type_id=self.habitat_map.get(self.habitat_var.get()),
                status=status,
            )
        except AppError as exc:
            widgets.show_error(self, "Не удалось загрузить участки", exc.message, exc.hint)
            return
        self.tree.delete(*self.tree.get_children())
        for idx, row in enumerate(self.rows):
            self.tree.insert("", "end", iid=str(idx), values=(
                row["code"], row["name"], row["habitat_type"],
                format_float(row["area_ha"]), format_int(row["distance_to_runway_m"]),
                row["survey_count"], row["overdue_measures"],
            ))
        self.count_label.configure(text=f"{len(self.rows)} записей")
        if self.rows:
            self.empty_list.hide()
            target = select_id or self.selected_id
            index = next((i for i, r in enumerate(self.rows) if r["id"] == target), 0)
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
        self.habitat_var.set("Все типы")
        self.status_var.set("Все статусы")
        self.selected_id = None
        self.refresh()

    def _on_select(self, _event=None) -> None:
        selection = self.tree.selection()
        if not selection:
            return
        try:
            self._load_detail(self.rows[int(selection[0])])
        except (ValueError, IndexError):
            return

    def _clear_detail(self) -> None:
        self.title_label.configure(text="Выберите участок")
        self.code_label.configure(text="")
        self.status_label.configure(text="", bg=COLORS["card"])
        for label in self.info_labels.values():
            label.configure(text="—")
        self.desc_label.configure(text="—")
        for card in (self.card_area, self.card_surveys, self.card_overdue):
            card.set("—")
        self.btn_edit.state(["disabled"])
        self.btn_delete.state(["disabled"])

    def _load_detail(self, row: dict) -> None:
        self.selected_id = row["id"]
        self.detail_empty.place_forget()
        self.title_label.configure(text=row["name"])
        self.code_label.configure(text=f"{row['code']} · {row['status']}")
        bg, fg = SITE_STATUS_COLORS.get(row["status"], (COLORS["info_light"], COLORS["info"]))
        self.status_label.configure(text=row["status"], bg=bg, fg=fg)
        self.info_labels["type"].configure(text=row["habitat_type"])
        self.info_labels["area"].configure(text=f"{format_float(row['area_ha'])} га")
        self.info_labels["distance"].configure(text=f"{format_int(row['distance_to_runway_m'])} м")
        self.info_labels["coords"].configure(text=row["coordinates"] or "—")
        self.info_labels["surveys"].configure(text=str(row["survey_count"]))
        self.info_labels["last"].configure(text=format_date(row["last_survey_date"]))
        self.desc_label.configure(text=row["description"] or "Описание не заполнено.")
        self.card_area.set(format_float(row["area_ha"]), "гектаров")
        self.card_surveys.set(str(row["survey_count"]), "за всё время")
        self.card_overdue.set(str(row["overdue_measures"]),
                              "требуют внимания" if row["overdue_measures"] else "нет",
                              COLORS["danger"] if row["overdue_measures"] else COLORS["accent"])
        self.btn_edit.state(["!disabled"])
        self.btn_delete.state(["!disabled"])

    # ------------------------------------------------------------------
    def create_site(self) -> None:
        dialog = entity_dialogs.SiteDialog(self, self.service)
        dialog.show_modal()
        if dialog.saved and dialog.result_id:
            self.refresh(select_id=dialog.result_id)

    def edit_site(self) -> None:
        if not self.selected_id:
            return
        row = next((r for r in self.rows if r["id"] == self.selected_id), None)
        if not row:
            return
        dialog = entity_dialogs.SiteDialog(self, self.service, row)
        dialog.show_modal()
        if dialog.saved:
            self.refresh(select_id=dialog.result_id)

    def delete_site(self) -> None:
        if not self.selected_id:
            return
        if not widgets.ask_confirm(
            self, "Удалить участок?",
            "Участок будет удалён. Если по нему уже есть обследования или мероприятия, "
            "база данных запретит удаление — это защита истории.",
            "Удалить", danger=True,
        ):
            return
        try:
            self.service.delete_site(self.selected_id)
        except AppError as exc:
            widgets.show_error(self, "Не удалось удалить участок", exc.message, exc.hint)
            return
        self.selected_id = None
        self.refresh()
