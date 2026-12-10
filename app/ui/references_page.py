# -*- coding: utf-8 -*-
"""Страница справочников."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

from ..db import AppError
from ..services import OrnitologyService
from . import entity_dialogs, theme, widgets
from .theme import COLORS


class ReferenceList(tk.Frame):
    def __init__(self, parent: tk.Misc, service: OrnitologyService,
                 title: str, columns: list[tuple[str, str, int, str]],
                 loader: Callable[[], list[dict]], dialog_factory,
                 delete_func: Callable[[int], None], values_builder,
                 add_text: str = "+ Добавить"):
        super().__init__(parent, bg=COLORS["bg"])
        self.service = service
        self.title = title
        self.columns = columns
        self.loader = loader
        self.dialog_factory = dialog_factory
        self.delete_func = delete_func
        self.values_builder = values_builder
        self.add_text = add_text
        self.rows: list[dict] = []
        self.selected_id: int | None = None
        self._build()
        self.refresh()

    def _build(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        card = theme.card(self)
        card.grid(row=0, column=0, sticky="nsew", padx=18, pady=(14, 14))
        card.grid_rowconfigure(1, weight=1)
        card.grid_columnconfigure(0, weight=1)
        header = tk.Frame(card, bg=COLORS["card"], padx=16, pady=12)
        header.grid(row=0, column=0, sticky="ew")
        tk.Label(header, text=self.title, bg=COLORS["card"], fg=COLORS["text"],
                 font=(theme.FONT_FAMILY, 13, "bold")).pack(side="left")
        self.count_label = tk.Label(header, text="", bg=COLORS["card"], fg=COLORS["muted"],
                                    font=(theme.FONT_FAMILY, 9))
        self.count_label.pack(side="left", padx=(10, 0))
        self.btn_add = theme.make_button(header, self.add_text, self.add_item, "primary")
        self.btn_add.pack(side="right")
        self.btn_edit = theme.make_button(header, "Редактировать", self.edit_item, "secondary")
        self.btn_edit.pack(side="right", padx=(0, 8))
        self.btn_delete = theme.make_button(header, "Удалить", self.delete_item, "danger")
        self.btn_delete.pack(side="right", padx=(0, 8))

        tree_frame = tk.Frame(card, bg=COLORS["card"])
        tree_frame.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)
        self.tree = ttk.Treeview(tree_frame, columns=[c[0] for c in self.columns],
                                 show="headings", selectmode="browse")
        for key, text, width, anchor in self.columns:
            self.tree.heading(key, text=text, anchor=anchor)
            self.tree.column(key, width=width, minwidth=50, anchor=anchor,
                             stretch=key in ("name", "description"))
        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Double-1>", lambda _e: self.edit_item())
        self.empty = widgets.EmptyState(tree_frame, "Справочник пуст",
                                        "Добавьте первую запись.", "⌕")

    def refresh(self, select_id: int | None = None) -> None:
        try:
            self.rows = self.loader()
        except AppError as exc:
            widgets.show_error(self, "Не удалось загрузить справочник", exc.message, exc.hint)
            return
        self.tree.delete(*self.tree.get_children())
        for idx, row in enumerate(self.rows):
            self.tree.insert("", "end", iid=str(idx), values=self.values_builder(row),
                             tags=("odd" if idx % 2 else "even",))
        self.count_label.configure(text=f"{len(self.rows)} записей")
        if self.rows:
            self.empty.place_forget()
            target = select_id or self.selected_id
            index = next((i for i, r in enumerate(self.rows) if r["id"] == target), 0)
            self.tree.selection_set(str(index))
            self.tree.see(str(index))
            self.selected_id = self.rows[index]["id"]
            self.btn_edit.state(["!disabled"])
            self.btn_delete.state(["!disabled"])
        else:
            self.empty.place(relx=0.5, rely=0.5, anchor="center")
            self.selected_id = None
            self.btn_edit.state(["disabled"])
            self.btn_delete.state(["disabled"])

    def _on_select(self, _event=None) -> None:
        selection = self.tree.selection()
        if not selection:
            return
        try:
            self.selected_id = self.rows[int(selection[0])]["id"]
        except (ValueError, IndexError):
            return

    def _selected(self) -> dict | None:
        if not self.selected_id:
            return None
        return next((r for r in self.rows if r["id"] == self.selected_id), None)

    def add_item(self) -> None:
        dialog = self.dialog_factory(self)
        dialog.show_modal()
        if dialog.saved and dialog.result_id:
            self.refresh(select_id=dialog.result_id)

    def edit_item(self) -> None:
        item = self._selected()
        if not item:
            return
        dialog = self.dialog_factory(self, item)
        dialog.show_modal()
        if dialog.saved:
            self.refresh(select_id=dialog.result_id)

    def delete_item(self) -> None:
        item = self._selected()
        if not item:
            return
        if not widgets.ask_confirm(
            self, "Удалить запись?",
            f"Запись «{item.get('name', '')}» будет удалена. "
            "Если она используется в других таблицах, база данных запретит удаление.",
            "Удалить", danger=True,
        ):
            return
        try:
            self.delete_func(item["id"])
        except AppError as exc:
            widgets.show_error(self, "Не удалось удалить запись", exc.message, exc.hint)
            return
        self.selected_id = None
        self.refresh()


class ReferencesPage(tk.Frame):
    def __init__(self, parent: tk.Misc, app, service: OrnitologyService):
        super().__init__(parent, bg=COLORS["bg"])
        self.app = app
        self.service = service
        self._build()

    def _build(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        notebook = ttk.Notebook(self)
        notebook.grid(row=0, column=0, sticky="nsew", padx=12, pady=(8, 12))

        habitats = ReferenceList(
            notebook, self.service, "Типы местообитаний",
            [("name", "Название", 260, "w"), ("level", "Привлекательность", 140, "center"),
             ("sites", "Участков", 90, "center"), ("description", "Описание", 380, "w")],
            self.service.list_habitat_types,
            lambda parent, item=None: entity_dialogs.HabitatTypeDialog(parent, self.service, item),
            self.service.delete_habitat_type,
            lambda r: (r["name"], f"{r['attraction_level']} — {['', 'очень низкая', 'низкая', 'средняя', 'высокая', 'очень высокая'][r['attraction_level']]}",
                       r["site_count"], r["description"]),
            "+ Тип местообитания",
        )
        notebook.add(habitats, text="  Типы местообитаний  ")

        measures = ReferenceList(
            notebook, self.service, "Типы мероприятий",
            [("name", "Название", 320, "w"), ("days", "Срок, дней", 100, "center"),
             ("count", "Мероприятий", 100, "center"), ("description", "Описание", 340, "w")],
            self.service.list_measure_types,
            lambda parent, item=None: entity_dialogs.MeasureTypeDialog(parent, self.service, item),
            self.service.delete_measure_type,
            lambda r: (r["name"], r["default_days"], r["measure_count"], r["description"]),
            "+ Тип мероприятия",
        )
        notebook.add(measures, text="  Типы мероприятий  ")

        info = tk.Frame(notebook, bg=COLORS["bg"])
        notebook.add(info, text="  Методика  ")
        card = theme.card(info)
        card.pack(fill="both", expand=True, padx=18, pady=18)
        text = tk.Text(card, wrap="word", font=(theme.FONT_FAMILY, 10), bg=COLORS["card"],
                       fg=COLORS["text"], relief="flat", padx=24, pady=20, spacing1=2, spacing3=6)
        text.pack(fill="both", expand=True)
        text.insert("1.0", """ОРНИТОЛОГИЧЕСКИЙ ИНДЕКС ОПАСНОСТИ

Индекс рассчитывается автоматически по каждой встрече и суммируется по обследованию:

    И = Σ (N × K),

где N — численность встречи (особей), K — весовой коэффициент класса опасности:
    1 класс (особо опасный) — 10;
    2 класс (опасный) — 5;
    3 класс (умеренно опасный) — 2;
    4 класс (малоопасный) — 1.

Интерпретация:
    до 200 — низкий уровень;
    200–799 — средний уровень;
    800 и выше — высокий уровень, требуется планирование мероприятий.

При обработке обследования с индексом 800 и выше система автоматически создаёт
мероприятие «Усиленный орнитологический мониторинг», а при индексе 500 и выше —
ещё и «Установка биоакустической установки». Решение можно скорректировать вручную.

КЛАССЫ ОПАСНОСТИ ВИДОВ

1 — особо опасный: крупные птицы, массовые скопления (чайки, гуси, кряква, аист,
    ястреб); столкновение наиболее вероятно и опасно.
2 — опасный: средние птицы, обычные в приаэродромной территории.
3 — умеренно опасный: мелкие и средние птицы с меньшей массой.
4 — малоопасный: мелкие воробьиные, редко выходящие на ВПП.

ПОРОГИ И ОГРАНИЧЕНИЯ

Методика является учебной и не заменяет действующие нормативные документы
Республики Беларусь и рекомендации ИКАО по орнитологическому обеспечению полётов.
""")
        text.configure(state="disabled")
