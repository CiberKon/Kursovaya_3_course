# -*- coding: utf-8 -*-
"""Пользовательские элементы интерфейса и модальные окна."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

from .. import config
from ..db import AppError
from . import theme
from .theme import COLORS


def _center(win: tk.Toplevel, parent: tk.Misc, width: int, height: int) -> None:
    win.update_idletasks()
    try:
        px = parent.winfo_rootx()
        py = parent.winfo_rooty()
        pw = parent.winfo_width()
        ph = parent.winfo_height()
    except tk.TclError:
        px, py, pw, ph = 0, 0, 1280, 800
    x = max(0, px + (pw - width) // 2)
    y = max(0, py + (ph - height) // 2)
    win.geometry(f"{width}x{height}+{x}+{y}")


class BaseDialog(tk.Toplevel):
    def __init__(self, parent: tk.Misc, title: str, width: int = 480, height: int = 300):
        super().__init__(parent)
        self.parent = parent
        self.result: object | None = None
        self.title(title)
        self.configure(bg=COLORS["card"])
        self.resizable(False, False)
        self.transient(parent)
        _center(self, parent, width, height)
        self.protocol("WM_DELETE_WINDOW", self.cancel)
        self.bind("<Escape>", lambda _e: self.cancel())
        self.wait_visibility()
        try:
            self.grab_set()
        except tk.TclError:
            pass

    def cancel(self) -> None:
        self.result = None
        self.destroy()

    def show_modal(self):
        self.wait_window(self)
        return self.result


class ErrorDialog(BaseDialog):
    def __init__(self, parent: tk.Misc, title: str, message: str, hint: str = ""):
        super().__init__(parent, title, 560, 300 if hint else 260)
        wrap = 480
        top = tk.Frame(self, bg=COLORS["card"], padx=24, pady=22)
        top.pack(fill="both", expand=True)

        icon = tk.Label(top, text="!", bg=COLORS["danger_light"], fg=COLORS["danger"],
                        font=(theme.FONT_FAMILY, 20, "bold"), width=3, height=1)
        icon.grid(row=0, column=0, sticky="n", padx=(0, 16))

        tk.Label(top, text=title, bg=COLORS["card"], fg=COLORS["text"],
                 font=(theme.FONT_FAMILY, 12, "bold"), anchor="w", justify="left").grid(
            row=0, column=1, sticky="w")
        tk.Label(top, text=message, bg=COLORS["card"], fg=COLORS["text"],
                 font=(theme.FONT_FAMILY, 10), wraplength=wrap, justify="left", anchor="w").grid(
            row=1, column=1, sticky="w", pady=(8, 0))
        row = 2
        if hint:
            tk.Label(top, text=hint, bg=COLORS["card"], fg=COLORS["muted"],
                     font=(theme.FONT_FAMILY, 9), wraplength=wrap, justify="left", anchor="w").grid(
                row=2, column=1, sticky="w", pady=(8, 0))
            row = 3
        top.grid_columnconfigure(1, weight=1)

        footer = tk.Frame(self, bg=COLORS["card"], padx=24, pady=14)
        footer.pack(fill="x", side="bottom")
        theme.make_button(footer, "Понятно", self.destroy, "primary").pack(side="right")


class InfoDialog(BaseDialog):
    def __init__(self, parent: tk.Misc, title: str, message: str, hint: str = ""):
        super().__init__(parent, title, 560, 290 if hint else 240)
        wrap = 480
        top = tk.Frame(self, bg=COLORS["card"], padx=24, pady=22)
        top.pack(fill="both", expand=True)
        icon = tk.Label(top, text="i", bg=COLORS["accent_light"], fg=COLORS["accent"],
                        font=(theme.FONT_FAMILY, 20, "bold"), width=3, height=1)
        icon.grid(row=0, column=0, sticky="n", padx=(0, 16))
        tk.Label(top, text=title, bg=COLORS["card"], fg=COLORS["text"],
                 font=(theme.FONT_FAMILY, 12, "bold"), anchor="w", justify="left").grid(
            row=0, column=1, sticky="w")
        tk.Label(top, text=message, bg=COLORS["card"], fg=COLORS["text"],
                 font=(theme.FONT_FAMILY, 10), wraplength=wrap, justify="left", anchor="w").grid(
            row=1, column=1, sticky="w", pady=(8, 0))
        if hint:
            tk.Label(top, text=hint, bg=COLORS["card"], fg=COLORS["muted"],
                     font=(theme.FONT_FAMILY, 9), wraplength=wrap, justify="left", anchor="w").grid(
                row=2, column=1, sticky="w", pady=(8, 0))
        top.grid_columnconfigure(1, weight=1)
        footer = tk.Frame(self, bg=COLORS["card"], padx=24, pady=14)
        footer.pack(fill="x", side="bottom")
        theme.make_button(footer, "Закрыть", self.destroy, "primary").pack(side="right")


class ConfirmDialog(BaseDialog):
    def __init__(self, parent: tk.Misc, title: str, message: str,
                 confirm_text: str = "Подтвердить", danger: bool = False):
        super().__init__(parent, title, 520, 250)
        top = tk.Frame(self, bg=COLORS["card"], padx=24, pady=24)
        top.pack(fill="both", expand=True)
        tk.Label(top, text=title, bg=COLORS["card"], fg=COLORS["text"],
                 font=(theme.FONT_FAMILY, 12, "bold"), anchor="w").pack(fill="x")
        tk.Label(top, text=message, bg=COLORS["card"], fg=COLORS["text"],
                 font=(theme.FONT_FAMILY, 10), wraplength=460, justify="left", anchor="w").pack(
            fill="x", pady=(10, 0))
        footer = tk.Frame(self, bg=COLORS["card"], padx=24, pady=14)
        footer.pack(fill="x", side="bottom")
        theme.make_button(footer, "Отмена", self.cancel, "secondary").pack(side="right")
        theme.make_button(footer, confirm_text, self._ok, "danger" if danger else "primary").pack(
            side="right", padx=(0, 10))
        self.bind("<Return>", lambda _e: self._ok())

    def _ok(self) -> None:
        self.result = True
        self.destroy()


def show_error(parent: tk.Misc, title: str, message: str, hint: str = "") -> None:
    ErrorDialog(parent, title, message, hint).show_modal()


def show_info(parent: tk.Misc, title: str, message: str, hint: str = "") -> None:
    InfoDialog(parent, title, message, hint).show_modal()


def ask_confirm(parent: tk.Misc, title: str, message: str,
                confirm_text: str = "Подтвердить", danger: bool = False) -> bool:
    return bool(ConfirmDialog(parent, title, message, confirm_text, danger).show_modal())


class StatusPill(tk.Label):
    def __init__(self, parent: tk.Misc, status: str = "", font_size: int = 9):
        super().__init__(parent, text="", padx=10, pady=4, bd=0,
                         font=(theme.FONT_FAMILY, font_size, "bold"))
        self.set(status)

    def set(self, status: str) -> None:
        self.configure(text=status, bg=config.STATUS_BG.get(status, COLORS["info_light"]),
                       fg=config.STATUS_COLORS.get(status, COLORS["info"]))


class MeasureStatusPill(tk.Label):
    def __init__(self, parent: tk.Misc, status: str = ""):
        super().__init__(parent, text="", padx=10, pady=4, bd=0,
                         font=(theme.FONT_FAMILY, 9, "bold"))
        self.set(status)

    def set(self, status: str) -> None:
        self.configure(text=status,
                       bg={"запланировано": COLORS["info_light"],
                           "выполнено": COLORS["success_light"],
                           "отменено": COLORS["danger_light"]}.get(status, COLORS["info_light"]),
                       fg=config.MEASURE_STATUS_COLORS.get(status, COLORS["info"]))


class StatCard(tk.Frame):
    def __init__(self, parent: tk.Misc, label: str, value: str = "—",
                 hint: str = "", accent: str | None = None):
        super().__init__(parent, bg=COLORS["card"], highlightbackground=COLORS["border"],
                         highlightthickness=1)
        self.accent = accent or COLORS["accent"]
        self.bar = tk.Frame(self, bg=self.accent, width=4)
        self.bar.pack(side="left", fill="y")
        inner = tk.Frame(self, bg=COLORS["card"], padx=12, pady=9)
        inner.pack(side="left", fill="both", expand=True)
        self.label = tk.Label(inner, text=label, bg=COLORS["card"], fg=COLORS["muted"],
                              font=(theme.FONT_FAMILY, 8, "bold"), anchor="w")
        self.label.pack(fill="x")
        self.value = tk.Label(inner, text=value, bg=COLORS["card"], fg=self.accent,
                              font=(theme.FONT_FAMILY, 17, "bold"), anchor="w")
        self.value.pack(fill="x", pady=(1, 0))
        self.hint = tk.Label(inner, text=hint, bg=COLORS["card"], fg=COLORS["muted"],
                             font=(theme.FONT_FAMILY, 8), anchor="w")
        if hint:
            self.hint.pack(fill="x")

    def set(self, value: str, hint: str | None = None, accent: str | None = None) -> None:
        self.value.configure(text=value)
        if accent:
            self.accent = accent
            self.value.configure(fg=accent)
            self.bar.configure(bg=accent)
        if hint is not None:
            self.hint.configure(text=hint)
            if hint and not self.hint.winfo_manager():
                self.hint.pack(fill="x")


class EmptyState(tk.Frame):
    def __init__(self, parent: tk.Misc, title: str = "Нет данных",
                 text: str = "Измените параметры поиска или добавьте запись.",
                 symbol: str = "○", bg: str | None = None):
        super().__init__(parent, bg=bg or COLORS["card"])
        tk.Label(self, text=symbol, bg=bg or COLORS["card"], fg="#B9C8BC",
                 font=(theme.FONT_FAMILY, 42)).pack(pady=(0, 6))
        tk.Label(self, text=title, bg=bg or COLORS["card"], fg=COLORS["text"],
                 font=(theme.FONT_FAMILY, 12, "bold")).pack()
        tk.Label(self, text=text, bg=bg or COLORS["card"], fg=COLORS["muted"],
                 font=(theme.FONT_FAMILY, 9), wraplength=340, justify="center").pack(pady=(6, 0))

    def show(self) -> None:
        self.place(relx=0.5, rely=0.5, anchor="center")

    def hide(self) -> None:
        self.place_forget()

    def configure_text(self, title: str, text: str) -> None:
        children = self.winfo_children()
        if len(children) >= 3:
            children[1].configure(text=title)
            children[2].configure(text=text)


class SearchEntry(ttk.Entry):
    def __init__(self, parent: tk.Misc, textvariable: tk.StringVar,
                 placeholder: str = "Поиск…", width: int = 28):
        super().__init__(parent, textvariable=textvariable, width=width)
        self.placeholder = placeholder
        self._var = textvariable
        self._showing = False
        if not textvariable.get():
            self._show_placeholder()
        self.bind("<FocusIn>", self._on_focus_in, add="+")
        self.bind("<FocusOut>", self._on_focus_out, add="+")

    def _show_placeholder(self) -> None:
        self._showing = True
        self.configure(foreground=COLORS["muted"])
        self._var.set(self.placeholder)

    def _on_focus_in(self, _event=None) -> None:
        if self._showing:
            self._showing = False
            self._var.set("")
            self.configure(foreground=COLORS["text"])

    def _on_focus_out(self, _event=None) -> None:
        if not self._var.get().strip():
            self._show_placeholder()

    def value(self) -> str:
        return "" if self._showing else self._var.get().strip()

    def clear(self) -> None:
        self._showing = True
        self._var.set("")
        if self.focus_get() is not self:
            self._show_placeholder()


class FormDialog(BaseDialog):
    """Базовое модальное окно формы."""

    def __init__(self, parent: tk.Misc, title: str, subtitle: str = "",
                 width: int = 560, height: int = 640):
        super().__init__(parent, title, width, height)
        self.saved = False
        self.result_id: int | None = None

        header = tk.Frame(self, bg=COLORS["sidebar"], padx=24, pady=16)
        header.pack(fill="x")
        tk.Label(header, text=title, bg=COLORS["sidebar"], fg="#FFFFFF",
                 font=(theme.FONT_FAMILY, 14, "bold"), anchor="w").pack(fill="x")
        if subtitle:
            tk.Label(header, text=subtitle, bg=COLORS["sidebar"], fg=COLORS["sidebar_muted"],
                     font=(theme.FONT_FAMILY, 9), anchor="w").pack(fill="x", pady=(3, 0))

        self.body = tk.Frame(self, bg=COLORS["card"], padx=24, pady=12)
        self.body.grid_columnconfigure(0, weight=1)

        footer = tk.Frame(self, bg=COLORS["card"], padx=24, pady=12)
        footer.pack(fill="x", side="bottom")
        self.body.pack(fill="both", expand=True)
        tk.Frame(footer, bg=COLORS["border"], height=1).pack(fill="x", pady=(0, 12))
        self.error_label = tk.Label(footer, text="", bg=COLORS["card"], fg=COLORS["danger"],
                                    font=(theme.FONT_FAMILY, 9), anchor="w", justify="left",
                                    wraplength=500)
        self.error_label.pack(fill="x", pady=(0, 8))
        buttons = tk.Frame(footer, bg=COLORS["card"])
        buttons.pack(fill="x")
        theme.make_button(buttons, "Отмена", self.cancel, "secondary").pack(side="right")
        self.save_button = theme.make_button(buttons, "Сохранить", self._save, "primary")
        self.save_button.pack(side="right", padx=(0, 10))
        self.bind("<Return>", self._on_return)
        self._row = 0

    def _on_return(self, event=None) -> None:
        widget = self.focus_get()
        if isinstance(widget, (tk.Text, ttk.Combobox)):
            return
        self._save()

    def add_label(self, text: str, hint: str = "") -> None:
        tk.Label(self.body, text=text, bg=COLORS["card"], fg=COLORS["text"],
                 font=(theme.FONT_FAMILY, 9, "bold"), anchor="w").grid(
            row=self._row, column=0, sticky="w", pady=(8, 3))
        self._row += 1
        if hint:
            tk.Label(self.body, text=hint, bg=COLORS["card"], fg=COLORS["muted"],
                     font=(theme.FONT_FAMILY, 8), anchor="w").grid(
                row=self._row, column=0, sticky="w", pady=(0, 3))
            self._row += 1

    def add_widget(self, widget: tk.Widget, pady: tuple[int, int] = (0, 6)) -> None:
        widget.grid(row=self._row, column=0, sticky="ew", pady=pady)
        self._row += 1

    def add_field(self, label: str, widget: tk.Widget, hint: str = "") -> None:
        self.add_label(label, hint)
        self.add_widget(widget)

    def show_error(self, message: str, hint: str = "") -> None:
        text = message
        if hint:
            text += " " + hint
        self.error_label.configure(text=text)
        self.bell()

    def clear_error(self) -> None:
        self.error_label.configure(text="")

    def _save(self) -> None:
        self.clear_error()
        try:
            self.on_save()
            self.saved = True
            self.destroy()
        except AppError as exc:
            self.show_error(exc.message, exc.hint)
        except Exception as exc:  # noqa: BLE001
            self.show_error("Не удалось сохранить данные.", str(exc))

    def on_save(self) -> None:  # pragma: no cover - переопределяется
        raise NotImplementedError


def make_text(parent: tk.Misc, height: int = 4) -> tk.Text:
    text = tk.Text(parent, height=height, wrap="word", font=(theme.FONT_FAMILY, 10),
                   bg="#FFFFFF", fg=COLORS["text"], relief="solid", bd=1,
                   highlightthickness=0, padx=8, pady=6)
    return text


def text_get(widget: tk.Text) -> str:
    return widget.get("1.0", "end-1c").strip()


def text_set(widget: tk.Text, value: str) -> None:
    widget.delete("1.0", "end")
    if value:
        widget.insert("1.0", value)


def labeled_value(parent: tk.Misc, label: str, value: str = "—",
                  value_color: str | None = None, row: int = 0, column: int = 0,
                  wraplength: int = 260) -> tk.Label:
    cell = tk.Frame(parent, bg=COLORS["card"])
    cell.grid(row=row, column=column, sticky="nw", padx=(0, 18), pady=(0, 10))
    tk.Label(cell, text=label, bg=COLORS["card"], fg=COLORS["muted"],
             font=(theme.FONT_FAMILY, 8, "bold"), anchor="w").pack(fill="x")
    value_label = tk.Label(cell, text=value, bg=COLORS["card"],
                           fg=value_color or COLORS["text"],
                           font=(theme.FONT_FAMILY, 10), anchor="w", justify="left",
                           wraplength=wraplength)
    value_label.pack(fill="x", pady=(2, 0))
    return value_label


def make_tree(parent: tk.Misc, columns: list[tuple[str, str, int, str]],
              height: int = 12, show: str = "headings") -> tuple[ttk.Frame, ttk.Treeview]:
    frame = tk.Frame(parent, bg=COLORS["card"])
    tree = ttk.Treeview(frame, columns=[c[0] for c in columns], show=show, height=height,
                        selectmode="browse")
    for key, label, width, anchor in columns:
        tree.heading(key, text=label, anchor=anchor)
        tree.column(key, width=width, minwidth=max(40, width // 2), anchor=anchor,
                    stretch=key in ("name", "site_name", "group_name", "measure_type"))
    vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    hsb = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
    tree.grid(row=0, column=0, sticky="nsew")
    vsb.grid(row=0, column=1, sticky="ns")
    hsb.grid(row=1, column=0, sticky="ew")
    frame.grid_rowconfigure(0, weight=1)
    frame.grid_columnconfigure(0, weight=1)
    tree.tag_configure("odd", background=COLORS["row_alt"])
    tree.tag_configure("even", background=COLORS["card"])
    return frame, tree


def fill_tree(tree: ttk.Treeview, rows: list[list[str]],
              tags: list[str] | None = None) -> None:
    tree.delete(*tree.get_children())
    for idx, row in enumerate(rows):
        tag = tags[idx] if tags and idx < len(tags) else ("odd" if idx % 2 else "even")
        tree.insert("", "end", iid=str(idx), values=row, tags=(tag,))


def tree_selected_index(tree: ttk.Treeview) -> int | None:
    selection = tree.selection()
    if not selection:
        return None
    try:
        return int(selection[0])
    except ValueError:
        return None
