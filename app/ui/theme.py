# -*- coding: utf-8 -*-
"""Единая визуальная тема приложения."""
from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

COLORS = {
    "bg": "#F3F6F1",
    "card": "#FFFFFF",
    "sidebar": "#1E3A2C",
    "sidebar_active": "#2F5A43",
    "sidebar_hover": "#284B38",
    "sidebar_text": "#DCE8DF",
    "sidebar_muted": "#9DB5A5",
    "accent": "#2E7D5B",
    "accent_hover": "#25684B",
    "accent_light": "#E4F1E9",
    "gold": "#C9A227",
    "text": "#1E2A24",
    "muted": "#6B7A70",
    "border": "#DCE5DB",
    "border_strong": "#C4D2C6",
    "danger": "#B24A3F",
    "danger_light": "#F8E7E4",
    "warning": "#B7791F",
    "warning_light": "#FBF1DC",
    "info": "#3B6FA0",
    "info_light": "#E4EEF8",
    "success": "#2E7D5B",
    "success_light": "#E3F2E9",
    "row_alt": "#F7FAF6",
    "selection": "#D6E9DD",
}

FONT_FAMILY = "Segoe UI"


def _pick_font(root: tk.Misc) -> str:
    families = set(tkfont.families(root))
    for candidate in ("Segoe UI", "Arial", "Tahoma"):
        if candidate in families:
            return candidate
    return "TkDefaultFont"


def setup_theme(root: tk.Tk) -> str:
    family = _pick_font(root)
    root.option_add("*Font", (family, 10))
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(".", font=(family, 10), background=COLORS["bg"], foreground=COLORS["text"])
    style.configure("TFrame", background=COLORS["bg"])
    style.configure("Card.TFrame", background=COLORS["card"])
    style.configure("TLabel", background=COLORS["bg"], foreground=COLORS["text"])
    style.configure("Card.TLabel", background=COLORS["card"], foreground=COLORS["text"])
    style.configure("Muted.TLabel", background=COLORS["bg"], foreground=COLORS["muted"])
    style.configure("CardMuted.TLabel", background=COLORS["card"], foreground=COLORS["muted"])
    style.configure("H1.TLabel", background=COLORS["bg"], foreground=COLORS["text"],
                    font=(family, 20, "bold"))
    style.configure("H2.TLabel", background=COLORS["card"], foreground=COLORS["text"],
                    font=(family, 14, "bold"))
    style.configure("H3.TLabel", background=COLORS["card"], foreground=COLORS["text"],
                    font=(family, 11, "bold"))

    # Кнопки
    style.configure("Primary.TButton", font=(family, 10, "bold"), padding=(14, 8),
                    background=COLORS["accent"], foreground="#FFFFFF", borderwidth=0,
                    focuscolor=COLORS["accent"])
    style.map("Primary.TButton",
              background=[("active", COLORS["accent_hover"]), ("disabled", "#A9BFB1")],
              foreground=[("disabled", "#F2F2F2")])
    style.configure("Secondary.TButton", font=(family, 10), padding=(12, 7),
                    background=COLORS["card"], foreground=COLORS["text"],
                    bordercolor=COLORS["border_strong"], borderwidth=1)
    style.map("Secondary.TButton",
              background=[("active", "#EDF3EE")],
              bordercolor=[("active", COLORS["accent"])])
    style.configure("Danger.TButton", font=(family, 10), padding=(12, 7),
                    background=COLORS["danger_light"], foreground=COLORS["danger"],
                    bordercolor="#E7C4BE", borderwidth=1)
    style.map("Danger.TButton", background=[("active", "#F2D5D0")])
    style.configure("Ghost.TButton", font=(family, 10), padding=(10, 6),
                    background=COLORS["bg"], foreground=COLORS["accent"], borderwidth=0)
    style.map("Ghost.TButton", background=[("active", COLORS["accent_light"])])
    style.configure("Link.TButton", font=(family, 10), padding=(2, 2),
                    background=COLORS["card"], foreground=COLORS["accent"], borderwidth=0)
    style.map("Link.TButton", background=[("active", COLORS["card"])])

    # Поля ввода
    style.configure("TEntry", padding=(8, 6), fieldbackground="#FFFFFF",
                    bordercolor=COLORS["border_strong"], lightcolor=COLORS["border_strong"],
                    darkcolor=COLORS["border_strong"])
    style.map("TEntry", bordercolor=[("focus", COLORS["accent"])])
    style.configure("TCombobox", padding=(8, 6), fieldbackground="#FFFFFF",
                    bordercolor=COLORS["border_strong"], arrowsize=14)
    style.map("TCombobox", bordercolor=[("focus", COLORS["accent"])])
    style.configure("TSpinbox", padding=(6, 5), fieldbackground="#FFFFFF",
                    bordercolor=COLORS["border_strong"])
    style.configure("TCheckbutton", background=COLORS["card"], foreground=COLORS["text"])
    style.map("TCheckbutton", background=[("active", COLORS["card"])])
    style.configure("TRadiobutton", background=COLORS["card"], foreground=COLORS["text"])

    # Таблицы
    style.configure("Treeview", font=(family, 9), rowheight=30,
                    background=COLORS["card"], fieldbackground=COLORS["card"],
                    foreground=COLORS["text"], borderwidth=0)
    style.configure("Treeview.Heading", font=(family, 9, "bold"),
                    background="#EDF3EE", foreground=COLORS["text"],
                    relief="flat", padding=(8, 8))
    style.map("Treeview.Heading", background=[("active", "#E3EDE5")])
    style.map("Treeview",
              background=[("selected", COLORS["selection"])],
              foreground=[("selected", COLORS["text"])])
    style.configure("Treeview", bordercolor=COLORS["border"], lightcolor=COLORS["border"],
                    darkcolor=COLORS["border"])

    # Вкладки
    style.configure("TNotebook", background=COLORS["bg"], borderwidth=0, tabmargins=(0, 0, 0, 0))
    style.configure("TNotebook.Tab", font=(family, 10), padding=(16, 8),
                    background="#E7EEE6", foreground=COLORS["muted"], borderwidth=0)
    style.map("TNotebook.Tab",
              background=[("selected", COLORS["card"]), ("active", "#EEF4EC")],
              foreground=[("selected", COLORS["accent"]), ("active", COLORS["text"])])

    style.configure("TSeparator", background=COLORS["border"])
    style.configure("TScrollbar", background="#D9E3D9", troughcolor=COLORS["bg"],
                    bordercolor=COLORS["bg"], arrowcolor=COLORS["muted"])
    style.configure("TLabelframe", background=COLORS["card"], bordercolor=COLORS["border"])
    style.configure("TLabelframe.Label", background=COLORS["card"], foreground=COLORS["muted"],
                    font=(family, 9, "bold"))
    return family


def font(size: int = 10, bold: bool = False, italic: bool = False) -> tuple:
    style = "bold" if bold and not italic else "italic" if italic and not bold else "bold italic" if bold and italic else "normal"
    return (FONT_FAMILY, size, style)


def make_button(parent: tk.Misc, text: str, command, kind: str = "primary",
                width: int | None = None, **kwargs) -> ttk.Button:
    style = {
        "primary": "Primary.TButton",
        "secondary": "Secondary.TButton",
        "danger": "Danger.TButton",
        "ghost": "Ghost.TButton",
        "link": "Link.TButton",
    }.get(kind, "Secondary.TButton")
    btn = ttk.Button(parent, text=text, command=command, style=style, cursor="hand2", **kwargs)
    if width:
        btn.configure(width=width)
    return btn


def card(parent: tk.Misc, **kwargs) -> tk.Frame:
    frame = tk.Frame(parent, bg=COLORS["card"], highlightbackground=COLORS["border"],
                     highlightthickness=1, bd=0, **kwargs)
    return frame


def separator(parent: tk.Misc, bg: str | None = None) -> tk.Frame:
    return tk.Frame(parent, bg=bg or COLORS["border"], height=1)
