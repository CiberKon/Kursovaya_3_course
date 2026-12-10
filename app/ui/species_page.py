# -*- coding: utf-8 -*-
"""Страница справочника видов птиц."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from ..db import AppError
from ..services import OrnitologyService, format_int
from . import entity_dialogs, theme, widgets
from .theme import COLORS


class SpeciesPage(tk.Frame):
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
        tk.Label(filter_card, text="КЛАСС ОПАСНОСТИ", bg=COLORS["card"], fg=COLORS["muted"],
                 font=(theme.FONT_FAMILY, 8, "bold")).grid(row=0, column=2, sticky="w", padx=(14, 0), pady=(10, 3))
        tk.Label(filter_card, text="ОХРАНА", bg=COLORS["card"], fg=COLORS["muted"],
                 font=(theme.FONT_FAMILY, 8, "bold")).grid(row=0, column=3, sticky="w", padx=(14, 0), pady=(10, 3))

        self.search_var = tk.StringVar()
        self.search = widgets.SearchEntry(filter_card, self.search_var, "Название на русском или латыни", width=36)
        self.search.grid(row=1, column=0, columnspan=2, sticky="ew", padx=(0, 14), pady=(0, 12))
        self.search.bind("<Return>", lambda _e: self.refresh())

        self.hazard_map = {
            "Все классы": None,
            "1 — особо опасный": 1,
            "2 — опасный": 2,
            "3 — умеренно опасный": 3,
            "4 — малоопасный": 4,
        }
        self.hazard_var = tk.StringVar(value="Все классы")
        ttk.Combobox(filter_card, textvariable=self.hazard_var, state="readonly", width=24,
                     values=list(self.hazard_map.keys())).grid(
            row=1, column=2, sticky="w", padx=(14, 0), pady=(0, 12))

        self.protected_map = {"Все виды": None, "Охраняемые": True, "Неохраняемые": False}
        self.protected_var = tk.StringVar(value="Все виды")
        ttk.Combobox(filter_card, textvariable=self.protected_var, state="readonly", width=16,
                     values=list(self.protected_map.keys())).grid(
            row=1, column=3, sticky="w", padx=(14, 0), pady=(0, 12))

        buttons = tk.Frame(filter_card, bg=COLORS["card"])
        buttons.grid(row=1, column=4, sticky="e", padx=(14, 0), pady=(0, 12))
        theme.make_button(buttons, "Найти", self.refresh, "primary").pack(side="left", padx=(0, 6))
        theme.make_button(buttons, "Сбросить", self.reset_filters, "ghost").pack(side="left")
        theme.make_button(buttons, "+ Вид", self.create_species, "secondary").pack(side="left", padx=(14, 0))

        paned = tk.PanedWindow(self, orient="horizontal", bg=COLORS["bg"], sashwidth=8,
                               sashrelief="flat", bd=0)
        paned.grid(row=1, column=0, sticky="nsew", padx=18, pady=(0, 14))
        self.after(120, lambda: paned.sash_place(0, 670, 0))

        left = theme.card(paned)
        left.grid_rowconfigure(1, weight=1)
        left.grid_columnconfigure(0, weight=1)
        paned.add(left, minsize=620, stretch="always")
        header = tk.Frame(left, bg=COLORS["card"], padx=16, pady=12)
        header.grid(row=0, column=0, sticky="ew")
        tk.Label(header, text="Виды птиц", bg=COLORS["card"], fg=COLORS["text"],
                 font=(theme.FONT_FAMILY, 13, "bold")).pack(side="left")
        self.count_label = tk.Label(header, text="", bg=COLORS["card"], fg=COLORS["muted"],
                                    font=(theme.FONT_FAMILY, 9))
        self.count_label.pack(side="left", padx=(10, 0))

        tree_frame = tk.Frame(left, bg=COLORS["card"])
        tree_frame.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)
        columns = [
            ("name", "Русское название", 200, "w"),
            ("latin", "Латинское название", 190, "w"),
            ("size", "Размер", 70, "center"),
            ("hazard", "Класс", 60, "center"),
            ("protected", "Охрана", 65, "center"),
            ("count", "Встреч", 60, "center"),
        ]
        self.tree = ttk.Treeview(tree_frame, columns=[c[0] for c in columns], show="headings",
                                 selectmode="browse")
        for key, text, width, anchor in columns:
            self.tree.heading(key, text=text, anchor=anchor)
            self.tree.column(key, width=width, minwidth=40, anchor=anchor, stretch=key in ("name", "latin"))
        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Double-1>", lambda _e: self.edit_species())
        self.tree.tag_configure("h1", foreground=COLORS["danger"])
        self.tree.tag_configure("h2", foreground=COLORS["warning"])
        self.empty_list = widgets.EmptyState(tree_frame, "Виды не найдены",
                                             "Измените фильтры или добавьте новый вид.", "⌕")

        self.detail_card = theme.card(paned)
        self.detail_card.grid_columnconfigure(0, weight=1)
        paned.add(self.detail_card, minsize=400, stretch="always")

        detail_header = tk.Frame(self.detail_card, bg=COLORS["card"], padx=18, pady=14)
        detail_header.grid(row=0, column=0, sticky="ew")
        detail_header.grid_columnconfigure(0, weight=1)
        self.title_label = tk.Label(detail_header, text="Выберите вид", bg=COLORS["card"],
                                    fg=COLORS["text"], font=(theme.FONT_FAMILY, 14, "bold"),
                                    anchor="w", wraplength=420, justify="left")
        self.title_label.grid(row=0, column=0, sticky="w")
        self.latin_label = tk.Label(detail_header, text="", bg=COLORS["card"], fg=COLORS["muted"],
                                    font=(theme.FONT_FAMILY, 9, "italic"), anchor="w")
        self.latin_label.grid(row=1, column=0, sticky="w", pady=(2, 0))
        self.hazard_pill = tk.Label(detail_header, text="", padx=10, pady=4, bd=0,
                                    font=(theme.FONT_FAMILY, 9, "bold"))
        self.hazard_pill.grid(row=2, column=0, sticky="w", pady=(6, 0))

        info = tk.Frame(self.detail_card, bg=COLORS["card"], padx=18)
        info.grid(row=1, column=0, sticky="ew")
        self.info_labels: dict[str, tk.Label] = {}
        fields = [
            ("size", "Размер", 0, 0), ("hazard", "Класс опасности", 0, 1),
            ("protected", "Охрана", 0, 2), ("count", "Встреч", 1, 0),
            ("birds", "Суммарная численность", 1, 1),
        ]
        for key, label, row, col in fields:
            info.grid_columnconfigure(col, weight=1)
            self.info_labels[key] = widgets.labeled_value(info, label, "—", row=row, column=col,
                                                         wraplength=140)

        desc_frame = tk.Frame(self.detail_card, bg=COLORS["card"], padx=18, pady=10)
        desc_frame.grid(row=2, column=0, sticky="ew")
        tk.Label(desc_frame, text="ПРИМЕЧАНИЯ", bg=COLORS["card"], fg=COLORS["muted"],
                 font=(theme.FONT_FAMILY, 8, "bold"), anchor="w").pack(fill="x")
        self.desc_label = tk.Label(desc_frame, text="—", bg=COLORS["card"], fg=COLORS["text"],
                                   font=(theme.FONT_FAMILY, 9), anchor="w", justify="left",
                                   wraplength=400)
        self.desc_label.pack(fill="x", pady=(4, 0))

        stats = tk.Frame(self.detail_card, bg=COLORS["card"], padx=18, pady=10)
        stats.grid(row=3, column=0, sticky="ew")
        for i in range(2):
            stats.grid_columnconfigure(i, weight=1)
        self.card_count = widgets.StatCard(stats, "ВСТРЕЧ", "—")
        self.card_birds = widgets.StatCard(stats, "ПТИЦ", "—", accent=COLORS["info"])
        self.card_count.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self.card_birds.grid(row=0, column=1, sticky="ew")

        actions = tk.Frame(self.detail_card, bg=COLORS["card"], padx=18, pady=14)
        actions.grid(row=4, column=0, sticky="ew")
        self.btn_edit = theme.make_button(actions, "Редактировать", self.edit_species, "secondary")
        self.btn_edit.pack(side="left")
        self.btn_delete = theme.make_button(actions, "Удалить", self.delete_species, "danger")
        self.btn_delete.pack(side="right")

        self.detail_empty = widgets.EmptyState(
            self.detail_card, "Вид не выбран", "Выберите строку в таблице слева.", "◫")
        self.detail_empty.place(relx=0.5, rely=0.5, anchor="center")

    # ------------------------------------------------------------------
    def refresh(self, select_id: int | None = None) -> None:
        protected = self.protected_map.get(self.protected_var.get())
        try:
            self.rows = self.service.list_species(
                search=self.search.value(),
                hazard_class=self.hazard_map.get(self.hazard_var.get()),
                protected=protected,
            )
        except AppError as exc:
            widgets.show_error(self, "Не удалось загрузить виды", exc.message, exc.hint)
            return
        self.tree.delete(*self.tree.get_children())
        for idx, row in enumerate(self.rows):
            tag = "h1" if row["hazard_class"] == 1 else "h2" if row["hazard_class"] == 2 else ""
            self.tree.insert("", "end", iid=str(idx), values=(
                row["name_ru"], row["name_latin"], row["size_category"],
                row["hazard_class"], "да" if row["is_protected"] else "—",
                row["sighting_count"],
            ), tags=(tag,) if tag else ())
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
        self.hazard_var.set("Все классы")
        self.protected_var.set("Все виды")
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
        self.title_label.configure(text="Выберите вид")
        self.latin_label.configure(text="")
        self.hazard_pill.configure(text="", bg=COLORS["card"])
        for label in self.info_labels.values():
            label.configure(text="—")
        self.desc_label.configure(text="—")
        for card in (self.card_count, self.card_birds):
            card.set("—")
        self.btn_edit.state(["disabled"])
        self.btn_delete.state(["disabled"])

    def _load_detail(self, row: dict) -> None:
        self.selected_id = row["id"]
        self.detail_empty.place_forget()
        self.title_label.configure(text=row["name_ru"])
        self.latin_label.configure(text=row["name_latin"])
        hazard = int(row["hazard_class"])
        self.hazard_pill.configure(
            text=f"класс {hazard}",
            bg=COLORS["danger_light"] if hazard == 1 else COLORS["warning_light"] if hazard == 2 else COLORS["info_light"],
            fg=COLORS["danger"] if hazard == 1 else COLORS["warning"] if hazard == 2 else COLORS["info"],
        )
        self.info_labels["size"].configure(text=row["size_category"])
        self.info_labels["hazard"].configure(text=f"{hazard} — {['', 'особо опасный', 'опасный', 'умеренно опасный', 'малоопасный'][hazard]}")
        self.info_labels["protected"].configure(text="охраняемый" if row["is_protected"] else "не охраняется")
        self.info_labels["count"].configure(text=str(row["sighting_count"]))
        self.info_labels["birds"].configure(text=format_int(row["total_birds"]))
        self.desc_label.configure(text=row["notes"] or "Примечания не заполнены.")
        self.card_count.set(str(row["sighting_count"]), "за всё время")
        self.card_birds.set(format_int(row["total_birds"]), "особей учтено")
        self.btn_edit.state(["!disabled"])
        self.btn_delete.state(["!disabled"])

    # ------------------------------------------------------------------
    def create_species(self) -> None:
        dialog = entity_dialogs.SpeciesDialog(self, self.service)
        dialog.show_modal()
        if dialog.saved and dialog.result_id:
            self.refresh(select_id=dialog.result_id)

    def edit_species(self) -> None:
        if not self.selected_id:
            return
        row = next((r for r in self.rows if r["id"] == self.selected_id), None)
        if not row:
            return
        dialog = entity_dialogs.SpeciesDialog(self, self.service, row)
        dialog.show_modal()
        if dialog.saved:
            self.refresh(select_id=dialog.result_id)

    def delete_species(self) -> None:
        if not self.selected_id:
            return
        if not widgets.ask_confirm(
            self, "Удалить вид?",
            "Вид будет удалён из справочника. Если он уже встречался в обследованиях, "
            "удаление будет запрещено для сохранения истории.",
            "Удалить", danger=True,
        ):
            return
        try:
            self.service.delete_species(self.selected_id)
        except AppError as exc:
            widgets.show_error(self, "Не удалось удалить вид", exc.message, exc.hint)
            return
        self.selected_id = None
        self.refresh()
