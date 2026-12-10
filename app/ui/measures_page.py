# -*- coding: utf-8 -*-
"""Страница мероприятий."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from ..db import AppError
from ..services import OrnitologyService, format_date, format_int
from . import entity_dialogs, theme, widgets
from .theme import COLORS


class MeasuresPage(tk.Frame):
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
        tk.Label(filter_card, text="СТАТУС", bg=COLORS["card"], fg=COLORS["muted"],
                 font=(theme.FONT_FAMILY, 8, "bold")).grid(row=0, column=2, sticky="w", padx=(14, 0), pady=(10, 3))
        tk.Label(filter_card, text="УЧАСТОК", bg=COLORS["card"], fg=COLORS["muted"],
                 font=(theme.FONT_FAMILY, 8, "bold")).grid(row=0, column=3, sticky="w", padx=(14, 0), pady=(10, 3))

        self.search_var = tk.StringVar()
        self.search = widgets.SearchEntry(filter_card, self.search_var,
                                          "Участок, мероприятие, ответственный", width=34)
        self.search.grid(row=1, column=0, columnspan=2, sticky="ew", padx=(0, 14), pady=(0, 12))
        self.search.bind("<Return>", lambda _e: self.refresh())

        self.status_var = tk.StringVar(value="Все статусы")
        ttk.Combobox(filter_card, textvariable=self.status_var, state="readonly", width=15,
                     values=("Все статусы", "запланировано", "выполнено", "отменено")).grid(
            row=1, column=2, sticky="w", padx=(14, 0), pady=(0, 12))

        sites = self.service.list_sites()
        self.site_map = {"Все участки": None}
        self.site_map.update({f"{s['code']} — {s['name']}": s["id"] for s in sites})
        self.site_var = tk.StringVar(value="Все участки")
        ttk.Combobox(filter_card, textvariable=self.site_var, state="readonly", width=28,
                     values=list(self.site_map.keys())).grid(
            row=1, column=3, sticky="w", padx=(14, 0), pady=(0, 12))

        self.overdue_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(filter_card, text="Только просроченные", variable=self.overdue_var).grid(
            row=1, column=4, sticky="w", padx=(14, 0), pady=(0, 12))

        buttons = tk.Frame(filter_card, bg=COLORS["card"])
        buttons.grid(row=1, column=5, sticky="e", padx=(14, 0), pady=(0, 12))
        theme.make_button(buttons, "Найти", self.refresh, "primary").pack(side="left", padx=(0, 6))
        theme.make_button(buttons, "Сбросить", self.reset_filters, "ghost").pack(side="left")
        theme.make_button(buttons, "+ Мероприятие", self.create_measure, "secondary").pack(
            side="left", padx=(14, 0))

        paned = tk.PanedWindow(self, orient="horizontal", bg=COLORS["bg"], sashwidth=8,
                               sashrelief="flat", bd=0)
        paned.grid(row=1, column=0, sticky="nsew", padx=18, pady=(0, 14))
        self.after(120, lambda: paned.sash_place(0, 680, 0))

        left = theme.card(paned)
        left.grid_rowconfigure(1, weight=1)
        left.grid_columnconfigure(0, weight=1)
        paned.add(left, minsize=620, stretch="always")
        header = tk.Frame(left, bg=COLORS["card"], padx=16, pady=12)
        header.grid(row=0, column=0, sticky="ew")
        tk.Label(header, text="Мероприятия", bg=COLORS["card"], fg=COLORS["text"],
                 font=(theme.FONT_FAMILY, 13, "bold")).pack(side="left")
        self.count_label = tk.Label(header, text="", bg=COLORS["card"], fg=COLORS["muted"],
                                    font=(theme.FONT_FAMILY, 9))
        self.count_label.pack(side="left", padx=(10, 0))

        tree_frame = tk.Frame(left, bg=COLORS["card"])
        tree_frame.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)
        columns = [
            ("id", "№", 40, "center"),
            ("site", "Участок", 170, "w"),
            ("type", "Мероприятие", 190, "w"),
            ("planned", "План", 78, "center"),
            ("actual", "Факт", 78, "center"),
            ("status", "Статус", 95, "w"),
            ("responsible", "Ответственный", 110, "w"),
        ]
        self.tree = ttk.Treeview(tree_frame, columns=[c[0] for c in columns], show="headings",
                                 selectmode="browse")
        for key, text, width, anchor in columns:
            self.tree.heading(key, text=text, anchor=anchor)
            self.tree.column(key, width=width, minwidth=40, anchor=anchor,
                             stretch=key in ("site", "type"))
        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Double-1>", lambda _e: self.edit_measure())
        self.tree.tag_configure("overdue", background=COLORS["danger_light"], foreground=COLORS["danger"])
        self.tree.tag_configure("done", foreground=COLORS["success"])
        self.empty_list = widgets.EmptyState(tree_frame, "Мероприятия не найдены",
                                             "Измените фильтры или добавьте мероприятие.", "⌕")

        self.detail_card = theme.card(paned)
        self.detail_card.grid_columnconfigure(0, weight=1)
        paned.add(self.detail_card, minsize=400, stretch="always")

        detail_header = tk.Frame(self.detail_card, bg=COLORS["card"], padx=18, pady=14)
        detail_header.grid(row=0, column=0, sticky="ew")
        detail_header.grid_columnconfigure(0, weight=1)
        self.title_label = tk.Label(detail_header, text="Выберите мероприятие", bg=COLORS["card"],
                                    fg=COLORS["text"], font=(theme.FONT_FAMILY, 14, "bold"),
                                    anchor="w", wraplength=400, justify="left")
        self.title_label.grid(row=0, column=0, sticky="w")
        self.site_label = tk.Label(detail_header, text="", bg=COLORS["card"], fg=COLORS["muted"],
                                   font=(theme.FONT_FAMILY, 9), anchor="w")
        self.site_label.grid(row=1, column=0, sticky="w", pady=(2, 0))
        self.status_pill = widgets.MeasureStatusPill(detail_header, "")
        self.status_pill.grid(row=2, column=0, sticky="w", pady=(6, 0))

        info = tk.Frame(self.detail_card, bg=COLORS["card"], padx=18)
        info.grid(row=1, column=0, sticky="ew")
        self.info_labels: dict[str, tk.Label] = {}
        fields = [
            ("planned", "Плановая дата", 0, 0), ("actual", "Фактическая дата", 0, 1),
            ("responsible", "Ответственный", 0, 2), ("survey", "Обследование-источник", 1, 0),
            ("status", "Состояние", 1, 1), ("overdue", "Просрочка", 1, 2),
        ]
        for key, label, row, col in fields:
            info.grid_columnconfigure(col, weight=1)
            self.info_labels[key] = widgets.labeled_value(info, label, "—", row=row, column=col,
                                                         wraplength=145)

        desc_frame = tk.Frame(self.detail_card, bg=COLORS["card"], padx=18, pady=8)
        desc_frame.grid(row=2, column=0, sticky="ew")
        tk.Label(desc_frame, text="ОПИСАНИЕ РАБОТ", bg=COLORS["card"], fg=COLORS["muted"],
                 font=(theme.FONT_FAMILY, 8, "bold"), anchor="w").pack(fill="x")
        self.desc_label = tk.Label(desc_frame, text="—", bg=COLORS["card"], fg=COLORS["text"],
                                   font=(theme.FONT_FAMILY, 9), anchor="w", justify="left",
                                   wraplength=420)
        self.desc_label.pack(fill="x", pady=(4, 0))

        result_frame = tk.Frame(self.detail_card, bg=COLORS["card"], padx=18, pady=8)
        result_frame.grid(row=3, column=0, sticky="ew")
        tk.Label(result_frame, text="РЕЗУЛЬТАТ", bg=COLORS["card"], fg=COLORS["muted"],
                 font=(theme.FONT_FAMILY, 8, "bold"), anchor="w").pack(fill="x")
        self.result_label = tk.Label(result_frame, text="—", bg=COLORS["card"], fg=COLORS["text"],
                                     font=(theme.FONT_FAMILY, 9), anchor="w", justify="left",
                                     wraplength=420)
        self.result_label.pack(fill="x", pady=(4, 0))

        actions = tk.Frame(self.detail_card, bg=COLORS["card"], padx=18, pady=14)
        actions.grid(row=4, column=0, sticky="ew")
        self.btn_complete = theme.make_button(actions, "Выполнить", self.complete_measure, "primary")
        self.btn_complete.pack(side="left", padx=(0, 6))
        self.btn_edit = theme.make_button(actions, "Редактировать", self.edit_measure, "secondary")
        self.btn_edit.pack(side="left", padx=(0, 6))
        self.btn_cancel = theme.make_button(actions, "Отменить", self.cancel_measure, "ghost")
        self.btn_cancel.pack(side="left")
        self.btn_delete = theme.make_button(actions, "Удалить", self.delete_measure, "danger")
        self.btn_delete.pack(side="right")

        self.detail_empty = widgets.EmptyState(
            self.detail_card, "Мероприятие не выбрано", "Выберите строку в таблице слева.", "◫")
        self.detail_empty.place(relx=0.5, rely=0.5, anchor="center")

    # ------------------------------------------------------------------
    def refresh(self, select_id: int | None = None) -> None:
        status = "" if self.status_var.get() == "Все статусы" else self.status_var.get()
        try:
            self.rows = self.service.list_measures(
                search=self.search.value(),
                status=status,
                overdue_only=self.overdue_var.get(),
                site_id=self.site_map.get(self.site_var.get()),
            )
        except AppError as exc:
            widgets.show_error(self, "Не удалось загрузить мероприятия", exc.message, exc.hint)
            return
        self.tree.delete(*self.tree.get_children())
        for idx, row in enumerate(self.rows):
            status_text = "просрочено" if row["is_overdue"] else row["status"]
            tag = "overdue" if row["is_overdue"] else "done" if row["status"] == "выполнено" else ""
            self.tree.insert("", "end", iid=str(idx), values=(
                row["id"], f"{row['site_code']}  {row['site_name']}",
                row["measure_type"], format_date(row["planned_date"]),
                format_date(row["actual_date"]) if row["actual_date"] else "—",
                status_text, row["responsible"],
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
        self.status_var.set("Все статусы")
        self.site_var.set("Все участки")
        self.overdue_var.set(False)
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
        self.title_label.configure(text="Выберите мероприятие")
        self.site_label.configure(text="")
        self.status_pill.set("")
        for label in self.info_labels.values():
            label.configure(text="—")
        self.desc_label.configure(text="—")
        self.result_label.configure(text="—")
        for btn in (self.btn_complete, self.btn_edit, self.btn_cancel, self.btn_delete):
            btn.state(["disabled"])

    def _load_detail(self, row: dict) -> None:
        self.selected_id = row["id"]
        self.detail_empty.place_forget()
        self.title_label.configure(text=row["measure_type"])
        self.site_label.configure(text=f"{row['site_code']} · {row['site_name']}")
        self.status_pill.set("просрочено" if row["is_overdue"] else row["status"])
        if row["is_overdue"]:
            self.status_pill.configure(bg=COLORS["danger_light"], fg=COLORS["danger"])
        self.info_labels["planned"].configure(text=format_date(row["planned_date"]))
        self.info_labels["actual"].configure(text=format_date(row["actual_date"]) if row["actual_date"] else "—")
        self.info_labels["responsible"].configure(text=row["responsible"])
        self.info_labels["survey"].configure(text=f"№{row['survey_id']}" if row["survey_id"] else "не привязано")
        self.info_labels["status"].configure(text=row["status"])
        self.info_labels["overdue"].configure(
            text="да" if row["is_overdue"] else "нет",
            fg=COLORS["danger"] if row["is_overdue"] else COLORS["text"])
        self.desc_label.configure(text=row["description"] or "Описание не заполнено.")
        self.result_label.configure(text=row["result"] or "Результат ещё не зафиксирован.")
        status = row["status"]
        for btn, enabled in (
            (self.btn_complete, status == "запланировано"),
            (self.btn_edit, status == "запланировано"),
            (self.btn_cancel, status == "запланировано"),
            (self.btn_delete, status == "отменено"),
        ):
            btn.state(["!disabled"] if enabled else ["disabled"])

    # ------------------------------------------------------------------
    def create_measure(self) -> None:
        dialog = entity_dialogs.MeasureDialog(self, self.service)
        dialog.show_modal()
        if dialog.saved and dialog.result_id:
            self.refresh(select_id=dialog.result_id)

    def edit_measure(self) -> None:
        if not self.selected_id:
            return
        row = next((r for r in self.rows if r["id"] == self.selected_id), None)
        if not row:
            return
        if row["status"] != "запланировано":
            widgets.show_info(self, "Редактирование недоступно",
                              "Изменять можно только запланированное мероприятие.")
            return
        dialog = entity_dialogs.MeasureDialog(self, self.service, row)
        dialog.show_modal()
        if dialog.saved:
            self.refresh(select_id=dialog.result_id)

    def complete_measure(self) -> None:
        if not self.selected_id:
            return
        row = next((r for r in self.rows if r["id"] == self.selected_id), None)
        if not row:
            return
        dialog = entity_dialogs.CompleteMeasureDialog(self, self.service, row)
        dialog.show_modal()
        if dialog.saved:
            widgets.show_info(self, "Мероприятие выполнено",
                              "Фактическая дата и результат сохранены. "
                              "Мероприятие больше не отображается как просроченное.")
            self.refresh(select_id=self.selected_id)

    def cancel_measure(self) -> None:
        if not self.selected_id:
            return
        if not widgets.ask_confirm(
            self, "Отменить мероприятие?",
            "Мероприятие будет переведено в статус «Отменено». "
            "После этого его можно удалить.",
            "Отменить", danger=True,
        ):
            return
        try:
            self.service.cancel_measure(self.selected_id)
        except AppError as exc:
            widgets.show_error(self, "Не удалось отменить мероприятие", exc.message, exc.hint)
            return
        self.refresh(select_id=self.selected_id)

    def delete_measure(self) -> None:
        if not self.selected_id:
            return
        if not widgets.ask_confirm(
            self, "Удалить мероприятие?",
            "Отменённое мероприятие будет удалено без возможности восстановления.",
            "Удалить", danger=True,
        ):
            return
        try:
            self.service.delete_measure(self.selected_id)
        except AppError as exc:
            widgets.show_error(self, "Не удалось удалить мероприятие", exc.message, exc.hint)
            return
        self.selected_id = None
        self.refresh()
