# -*- coding: utf-8 -*-
"""Страница отчётов."""
from __future__ import annotations

import tkinter as tk
from datetime import date
from pathlib import Path
from tkinter import filedialog, ttk

from ..db import AppError
from ..services import (OrnitologyService, ReportResult, format_date)
from . import theme, widgets
from .theme import COLORS


class ReportTab(tk.Frame):
    def __init__(self, parent: tk.Misc, app, service: OrnitologyService,
                 title: str, subtitle: str, run_report, filename_prefix: str):
        super().__init__(parent, bg=COLORS["bg"])
        self.app = app
        self.service = service
        self.title = title
        self.subtitle = subtitle
        self.run_report = run_report
        self.filename_prefix = filename_prefix
        self.result: ReportResult | None = None
        self._build()

    def _build(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        top = theme.card(self)
        top.grid(row=0, column=0, sticky="ew", padx=18, pady=(14, 10))
        top.grid_columnconfigure(0, weight=1)
        head = tk.Frame(top, bg=COLORS["card"], padx=16, pady=12)
        head.grid(row=0, column=0, sticky="ew")
        tk.Label(head, text=self.title, bg=COLORS["card"], fg=COLORS["text"],
                 font=(theme.FONT_FAMILY, 13, "bold")).pack(side="left")
        tk.Label(head, text=self.subtitle, bg=COLORS["card"], fg=COLORS["muted"],
                 font=(theme.FONT_FAMILY, 9)).pack(side="left", padx=(12, 0))
        self.params = tk.Frame(top, bg=COLORS["card"], padx=16, pady=0)
        self.params.grid(row=1, column=0, sticky="ew", pady=(0, 12))

        result_card = theme.card(self)
        result_card.grid(row=1, column=0, sticky="nsew", padx=18, pady=(0, 14))
        result_card.grid_rowconfigure(1, weight=1)
        result_card.grid_columnconfigure(0, weight=1)

        toolbar = tk.Frame(result_card, bg=COLORS["card"], padx=14, pady=10)
        toolbar.grid(row=0, column=0, sticky="ew")
        self.summary_frame = tk.Frame(toolbar, bg=COLORS["card"])
        self.summary_frame.pack(side="left")
        theme.make_button(toolbar, "Сформировать", self.build, "primary").pack(side="right", padx=(8, 0))
        theme.make_button(toolbar, "Экспорт в CSV", self.export_csv, "secondary").pack(side="right")

        tree_frame = tk.Frame(result_card, bg=COLORS["card"])
        tree_frame.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 14))
        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)
        self.tree = ttk.Treeview(tree_frame, columns=(), show="headings", selectmode="browse")
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        self.empty = widgets.EmptyState(tree_frame, "Отчёт не сформирован",
                                        "Задайте параметры и нажмите «Сформировать».", "▤")
        self.empty.place(relx=0.5, rely=0.5, anchor="center")

    # ------------------------------------------------------------------
    def add_param(self, label: str, factory, width: int = 140) -> tk.Frame:
        cell = tk.Frame(self.params, bg=COLORS["card"], width=width, height=50)
        cell.pack(side="left", padx=(0, 14))
        cell.pack_propagate(False)
        tk.Label(cell, text=label, bg=COLORS["card"], fg=COLORS["muted"],
                 font=(theme.FONT_FAMILY, 8, "bold"), anchor="w").pack(fill="x", pady=(0, 3))
        widget = factory(cell)
        widget.pack(fill="x")
        return cell

    def build(self) -> None:
        try:
            self.result = self.run_report()
        except AppError as exc:
            widgets.show_error(self, "Не удалось сформировать отчёт", exc.message, exc.hint)
            return
        for child in self.summary_frame.winfo_children():
            child.destroy()
        for label, value in self.result.summary:
            tk.Label(self.summary_frame, text=f"{label}:", bg=COLORS["card"], fg=COLORS["muted"],
                     font=(theme.FONT_FAMILY, 8)).pack(side="left", padx=(0, 3))
            tk.Label(self.summary_frame, text=value, bg=COLORS["card"], fg=COLORS["text"],
                     font=(theme.FONT_FAMILY, 9, "bold")).pack(side="left", padx=(0, 14))
        self._configure_tree()
        self.tree.delete(*self.tree.get_children())
        for idx, row in enumerate(self.result.rows):
            values = [self.result.display(row, column) for column in self.result.columns]
            self.tree.insert("", "end", iid=str(idx), values=values,
                             tags=("odd" if idx % 2 else "even",))
        if not self.result.rows:
            self.empty.configure_text("Данных за выбранный период нет",
                                      "Измените период или параметры отбора.")
            self.empty.show()
        else:
            self.empty.hide()

    def _configure_tree(self) -> None:
        assert self.result is not None
        columns = [c.key for c in self.result.columns]
        self.tree.configure(columns=columns)
        for column in self.result.columns:
            anchor = "e" if column.kind in ("int", "float") else "center" if column.kind in ("date", "bool") else "w"
            self.tree.heading(column.key, text=column.label, anchor=anchor)
            self.tree.column(column.key, width=column.width, minwidth=50, anchor=anchor,
                             stretch=False)
        self.tree.tag_configure("odd", background=COLORS["row_alt"])
        self.tree.tag_configure("even", background=COLORS["card"])

    def export_csv(self) -> None:
        if not self.result or not self.result.rows:
            widgets.show_info(self, "Нет данных для экспорта",
                              "Сначала сформируйте отчёт с непустым результатом.")
            return
        default = f"{self.filename_prefix}_{date.today().strftime('%Y-%m-%d')}.csv"
        path = filedialog.asksaveasfilename(
            parent=self, title="Сохранить отчёт", defaultextension=".csv",
            initialfile=default, filetypes=[("CSV", "*.csv"), ("Все файлы", "*.*")],
        )
        if not path:
            return
        try:
            self.result.export_csv(Path(path))
        except OSError as exc:
            widgets.show_error(self, "Не удалось сохранить файл",
                               "Проверьте, что файл не открыт в другой программе и доступен для записи.",
                               str(exc))
            return
        widgets.show_info(self, "Отчёт сохранён",
                          f"Файл: {path}",
                          "Кодировка UTF-8 с BOM, разделитель «;» — файл корректно открывается в Excel.")


class ReportsPage(tk.Frame):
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

        # --- Оперативный ---
        op = ReportTab(notebook, self.app, self.service,
                       "Оперативный отчёт",
                       "Незавершённые обследования и просроченные задачи",
                       self._run_operational, "operational_report")
        notebook.add(op, text="  Оперативный  ")
        self.op_status = tk.StringVar(value="Все незавершённые")
        self.op_from = tk.StringVar(value="01.01.2026")
        self.op_to = tk.StringVar(value="31.12.2026")
        self.op_observer = tk.StringVar()
        op.add_param("СТАТУС", lambda p: ttk.Combobox(
            p, textvariable=self.op_status, state="readonly",
            values=("Все незавершённые", "запланировано", "проведено")), 170)
        op.add_param("С ДАТЫ", lambda p: ttk.Entry(p, textvariable=self.op_from), 100)
        op.add_param("ПО ДАТУ", lambda p: ttk.Entry(p, textvariable=self.op_to), 100)
        op.add_param("НАБЛЮДАТЕЛЬ", lambda p: ttk.Entry(p, textvariable=self.op_observer), 160)
        self.op_tab = op

        # --- Сводный ---
        sm = ReportTab(notebook, self.app, self.service,
                       "Сводный отчёт",
                       "Итоги обработанных обследований за период",
                       self._run_summary, "summary_report")
        notebook.add(sm, text="  Сводный  ")
        self.sm_from = tk.StringVar(value="01.01.2026")
        self.sm_to = tk.StringVar(value="31.12.2026")
        self.sm_group = tk.StringVar(value="По типу местообитания")
        sm.add_param("С ДАТЫ", lambda p: ttk.Entry(p, textvariable=self.sm_from), 100)
        sm.add_param("ПО ДАТУ", lambda p: ttk.Entry(p, textvariable=self.sm_to), 100)
        sm.add_param("ГРУППИРОВКА", lambda p: ttk.Combobox(
            p, textvariable=self.sm_group, state="readonly",
            values=("По типу местообитания", "По участку")), 200)
        self.sm_tab = sm

        # --- Проблемный ---
        pr = ReportTab(notebook, self.app, self.service,
                       "Проблемный отчёт",
                       "Участки, требующие первоочередных мероприятий",
                       self._run_problem, "problem_report")
        notebook.add(pr, text="  Проблемный  ")
        self.pr_date = tk.StringVar(value=format_date(date.today()))
        self.pr_threshold = tk.StringVar(value="800")
        habitats = self.service.list_habitat_types()
        self.pr_habitat_map = {"Все типы": None}
        self.pr_habitat_map.update({h["name"]: h["id"] for h in habitats})
        self.pr_habitat = tk.StringVar(value="Все типы")
        pr.add_param("КОНТРОЛЬНАЯ ДАТА", lambda p: ttk.Entry(p, textvariable=self.pr_date), 110)
        pr.add_param("ПОРОГ ИНДЕКСА", lambda p: ttk.Entry(p, textvariable=self.pr_threshold), 100)
        pr.add_param("ТИП МЕСТООБИТАНИЯ", lambda p: ttk.Combobox(
            p, textvariable=self.pr_habitat, state="readonly",
            values=list(self.pr_habitat_map.keys())), 220)
        self.pr_tab = pr

        notebook.bind("<<NotebookTabChanged>>", lambda _e: self._on_tab_changed(notebook))
        self.notebook = notebook
        self.after(200, self._initial_build)

    def _initial_build(self) -> None:
        self.op_tab.build()
        self.sm_tab.build()
        self.pr_tab.build()

    def _on_tab_changed(self, notebook: ttk.Notebook) -> None:
        # отчёты уже сформированы при открытии; повторно не пересчитываем
        pass

    # ------------------------------------------------------------------
    def _run_operational(self) -> ReportResult:
        status = "" if self.op_status.get() == "Все незавершённые" else self.op_status.get()
        return self.service.operational_report(
            status=status, date_from=self.op_from.get(), date_to=self.op_to.get(),
            observer=self.op_observer.get(),
        )

    def _run_summary(self) -> ReportResult:
        group = "habitat" if self.sm_group.get() == "По типу местообитания" else "site"
        return self.service.summary_report(self.sm_from.get(), self.sm_to.get(), group)

    def _run_problem(self) -> ReportResult:
        return self.service.problem_report(
            self.pr_date.get(), self.pr_threshold.get(),
            self.pr_habitat_map.get(self.pr_habitat.get()),
        )
