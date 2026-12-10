# -*- coding: utf-8 -*-
"""Главное окно АРМ «Орнитолог»."""
from __future__ import annotations

import logging
import tkinter as tk
from datetime import date
from pathlib import Path
from tkinter import messagebox, ttk

from .. import config
from ..db import AppError, Database
from ..services import OrnitologyService, format_date
from . import (measures_page, references_page, reports_page, sites_page,
               species_page, surveys_page, theme, widgets)
from .theme import COLORS

log = logging.getLogger(__name__)

PAGE_META = {
    "surveys": ("Журнал обследований",
                "Планирование, проведение и обработка орнитологических обследований"),
    "sites": ("Местообитания",
              "Участки приаэродромной территории и их привлекательность для птиц"),
    "species": ("Виды птиц",
                "Справочник видов и классов орнитологической опасности"),
    "measures": ("Мероприятия",
                 "Планирование и контроль работ по снижению орнитологической опасности"),
    "reports": ("Отчёты",
                "Оперативный, сводный и проблемный отчёты по данным базы"),
    "references": ("Справочники",
                   "Типы местообитаний, типы мероприятий и методика расчёта"),
}

NAV = [
    ("surveys", "◉", "Обследования"),
    ("sites", "⌂", "Местообитания"),
    ("species", "◈", "Виды птиц"),
    ("measures", "✓", "Мероприятия"),
    ("reports", "▤", "Отчёты"),
    ("references", "≡", "Справочники"),
]


class OrnitologApp(tk.Tk):
    def __init__(self, db_path: Path | str = config.DB_PATH):
        super().__init__()
        self.app_db_path = Path(db_path)
        self.title(f"{config.APP_NAME} — {config.APP_SUBTITLE}")
        # На экранах с повышенным DPI Tk по умолчанию сильно увеличивает шрифты.
        # Для плотного интерфейса АРМ фиксируем комфортный масштаб.
        try:
            self.tk.call("tk", "scaling", 1.25)
        except tk.TclError:
            pass
        self.geometry("1440x920")
        self.minsize(1180, 740)
        self.configure(bg=COLORS["bg"])
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.report_callback_exception = self._handle_exception

        theme.setup_theme(self)
        self.family = theme.FONT_FAMILY

        self.db = Database(self.app_db_path)
        self.service = OrnitologyService(self.db)
        try:
            self.db.connect()
        except AppError as exc:
            messagebox.showerror("АРМ «Орнитолог»",
                                 f"{exc.message}\n{exc.hint}\n\n"
                                 "Пересоздайте базу командой: python db/build_db.py --force")
            raise SystemExit(1)

        self.pages: dict[str, tk.Frame] = {}
        self.nav_buttons: dict[str, tk.Button] = {}
        self.current_page = ""
        self._status_timer = None

        self._build_statusbar()
        self._build_sidebar()
        self._build_main()
        self.show_page("surveys")
        self.after(100, self.refresh_status)

    # ------------------------------------------------------------------
    def _build_sidebar(self) -> None:
        sidebar = tk.Frame(self, bg=COLORS["sidebar"], width=228)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        logo = tk.Frame(sidebar, bg=COLORS["sidebar"], padx=20, pady=22)
        logo.pack(fill="x")
        mark = tk.Frame(logo, bg=COLORS["accent"], width=38, height=38)
        mark.pack(side="left")
        mark.pack_propagate(False)
        tk.Label(mark, text="О", bg=COLORS["accent"], fg="#FFFFFF",
                 font=(self.family, 17, "bold")).pack(expand=True)
        text = tk.Frame(logo, bg=COLORS["sidebar"])
        text.pack(side="left", padx=(12, 0))
        tk.Label(text, text="ОРНИТОЛОГ", bg=COLORS["sidebar"], fg="#FFFFFF",
                 font=(self.family, 12, "bold"), anchor="w").pack(fill="x")
        tk.Label(text, text="АРМ специалиста", bg=COLORS["sidebar"],
                 fg=COLORS["sidebar_muted"], font=(self.family, 8), anchor="w").pack(fill="x")

        tk.Frame(sidebar, bg="#2B4B3B", height=1).pack(fill="x", padx=18, pady=(0, 10))
        tk.Label(sidebar, text="РАЗДЕЛЫ", bg=COLORS["sidebar"], fg=COLORS["sidebar_muted"],
                 font=(self.family, 8, "bold"), anchor="w").pack(fill="x", padx=22, pady=(4, 6))

        for key, icon, label in NAV:
            btn = tk.Button(
                sidebar, text=f"  {icon}   {label}", command=lambda k=key: self.show_page(k),
                bg=COLORS["sidebar"], fg=COLORS["sidebar_text"], activebackground=COLORS["sidebar_hover"],
                activeforeground="#FFFFFF", bd=0, relief="flat", anchor="w",
                padx=18, pady=11, font=(self.family, 10), cursor="hand2",
            )
            btn.pack(fill="x", padx=10, pady=1)
            btn.bind("<Enter>", lambda e, b=btn, k=key: self._nav_hover(b, k, True))
            btn.bind("<Leave>", lambda e, b=btn, k=key: self._nav_hover(b, k, False))
            self.nav_buttons[key] = btn

        spacer = tk.Frame(sidebar, bg=COLORS["sidebar"])
        spacer.pack(fill="both", expand=True)

        db_box = tk.Frame(sidebar, bg="#183024", padx=14, pady=12)
        db_box.pack(fill="x", padx=12, pady=8)
        tk.Label(db_box, text="БАЗА ДАННЫХ", bg="#183024", fg=COLORS["sidebar_muted"],
                 font=(self.family, 7, "bold"), anchor="w").pack(fill="x")
        status_row = tk.Frame(db_box, bg="#183024")
        status_row.pack(fill="x", pady=(5, 0))
        tk.Label(status_row, text="●", bg="#183024", fg="#6FBF8F",
                 font=(self.family, 9)).pack(side="left")
        tk.Label(status_row, text="SQLite · подключена", bg="#183024", fg="#DCE8DF",
                 font=(self.family, 8), anchor="w").pack(side="left", padx=(5, 0))
        tk.Label(db_box, text="data/ornitolog.db", bg="#183024", fg=COLORS["sidebar_muted"],
                 font=(self.family, 7), anchor="w").pack(fill="x", pady=(3, 0))

        about = tk.Button(sidebar, text="О программе", command=self.show_about,
                          bg=COLORS["sidebar"], fg=COLORS["sidebar_muted"],
                          activebackground=COLORS["sidebar_hover"], activeforeground="#FFFFFF",
                          bd=0, relief="flat", font=(self.family, 9), cursor="hand2")
        about.pack(fill="x", padx=18, pady=(0, 14))

    def _nav_hover(self, btn: tk.Button, key: str, entering: bool) -> None:
        if key == self.current_page:
            return
        btn.configure(bg=COLORS["sidebar_hover"] if entering else COLORS["sidebar"])

    def _build_main(self) -> None:
        main = tk.Frame(self, bg=COLORS["bg"])
        main.pack(side="left", fill="both", expand=True)
        main.grid_rowconfigure(2, weight=1)
        main.grid_columnconfigure(0, weight=1)

        header = tk.Frame(main, bg=COLORS["bg"], padx=22, pady=8)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(0, weight=1)
        self.page_title = tk.Label(header, text="", bg=COLORS["bg"], fg=COLORS["text"],
                                   font=(self.family, 20, "bold"), anchor="w")
        self.page_title.grid(row=0, column=0, sticky="w")
        self.page_subtitle = tk.Label(header, text="", bg=COLORS["bg"], fg=COLORS["muted"],
                                      font=(self.family, 9), anchor="w")
        self.page_subtitle.grid(row=1, column=0, sticky="w", pady=(2, 0))
        right = tk.Frame(header, bg=COLORS["bg"])
        right.grid(row=0, column=1, rowspan=2, sticky="e")
        tk.Label(right, text=date.today().strftime("%d.%m.%Y"), bg=COLORS["bg"],
                 fg=COLORS["text"], font=(self.family, 10, "bold")).pack(anchor="e")
        tk.Label(right, text="рабочая дата", bg=COLORS["bg"], fg=COLORS["muted"],
                 font=(self.family, 8)).pack(anchor="e")

        self.page_host = tk.Frame(main, bg=COLORS["bg"])
        self.page_host.grid(row=2, column=0, sticky="nsew")
        self.page_host.grid_rowconfigure(0, weight=1)
        self.page_host.grid_columnconfigure(0, weight=1)

    def _build_statusbar(self) -> None:
        bar = tk.Frame(self, bg="#E8EEE6", height=28)
        bar.pack(side="bottom", fill="x")
        self.status_left = tk.Label(bar, text="Готово", bg="#E8EEE6", fg=COLORS["muted"],
                                    font=(self.family, 8), anchor="w", padx=18)
        self.status_left.pack(side="left", fill="y")
        self.status_right = tk.Label(bar, text="", bg="#E8EEE6", fg=COLORS["muted"],
                                     font=(self.family, 8), anchor="e", padx=18)
        self.status_right.pack(side="right", fill="y")

    # ------------------------------------------------------------------
    def show_page(self, key: str) -> None:
        if key == self.current_page and key in self.pages:
            return
        if self.current_page and self.current_page in self.pages:
            self.pages[self.current_page].pack_forget()
        page = self.pages.get(key)
        if page is None:
            page = self._create_page(key)
            self.pages[key] = page
        page.pack(fill="both", expand=True)
        self.current_page = key
        title, subtitle = PAGE_META[key]
        self.page_title.configure(text=title)
        self.page_subtitle.configure(text=subtitle)
        for name, btn in self.nav_buttons.items():
            active = name == key
            btn.configure(bg=COLORS["sidebar_active"] if active else COLORS["sidebar"],
                          fg="#FFFFFF" if active else COLORS["sidebar_text"],
                          font=(self.family, 10, "bold" if active else "normal"))
        if hasattr(page, "refresh"):
            try:
                page.refresh()
            except Exception:
                log.exception("Ошибка обновления страницы %s", key)
        self.refresh_status()

    def _create_page(self, key: str) -> tk.Frame:
        if key == "surveys":
            return surveys_page.SurveysPage(self.page_host, self, self.service)
        if key == "sites":
            return sites_page.SitesPage(self.page_host, self, self.service)
        if key == "species":
            return species_page.SpeciesPage(self.page_host, self, self.service)
        if key == "measures":
            return measures_page.MeasuresPage(self.page_host, self, self.service)
        if key == "reports":
            return reports_page.ReportsPage(self.page_host, self, self.service)
        if key == "references":
            return references_page.ReferencesPage(self.page_host, self, self.service)
        raise ValueError(key)

    # ------------------------------------------------------------------
    def refresh_status(self) -> None:
        try:
            data = self.service.dashboard()
        except Exception:
            log.exception("Не удалось обновить строку состояния")
            return
        self.status_right.configure(
            text=(f"Обследований: {data['surveys']}  ·  участков: {data['sites']}  ·  "
                  f"видов: {data['species']}  ·  встреч: {data['sightings']}  ·  "
                  f"мероприятий к выполнению: {data['measures_planned']}"),
        )

    def set_status(self, text: str, timeout: int = 5000) -> None:
        self.status_left.configure(text=text)
        if self._status_timer:
            self.after_cancel(self._status_timer)
        self._status_timer = self.after(timeout, lambda: self.status_left.configure(text="Готово"))

    def show_about(self) -> None:
        widgets.show_info(
            self, "О программе",
            f"{config.APP_NAME} версия {config.APP_VERSION}\n\n"
            f"{config.APP_SUBTITLE}.\n\n"
            "Настольное приложение для ведения журнала орнитологических обследований, "
            "учёта встреч птиц, контроля мероприятий и формирования отчётов.\n\n"
            f"База данных: {self.app_db_path}\n"
            f"СУБД: SQLite 3 · интерфейс: Python 3 / Tkinter\n\n"
            "Курсовой проект по дисциплине «Проектирование баз данных».\n"
            "Выполнил: Каневега К. А., группа ИИ-28.",
            "Все данные в демонстрационной базе вымышленные и предназначены для учебных целей.",
        )

    # ------------------------------------------------------------------
    def _handle_exception(self, exc_type, exc_value, exc_tb) -> None:
        log.error("Необработанная ошибка интерфейса", exc_info=(exc_type, exc_value, exc_tb))
        try:
            widgets.show_error(self, "Непредвиденная ошибка",
                               "Операция не выполнена. Подробности записаны в журнал.",
                               f"{exc_type.__name__}: {exc_value}")
        except Exception:
            messagebox.showerror("Ошибка", str(exc_value))

    def _on_close(self) -> None:
        try:
            self.db.close()
        finally:
            self.destroy()
