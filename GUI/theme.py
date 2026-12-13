"""Shared ttk styling. Plain ttk only, no extra dependencies."""

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

BG = "#F1F5F9"
SURFACE = "#FFFFFF"
STRIPE = "#F8FAFC"
BORDER = "#E2E8F0"
TEXT = "#0F172A"
MUTED = "#64748B"

PRIMARY = "#2563EB"
PRIMARY_DARK = "#1D4ED8"
PRIMARY_SOFT = "#DBEAFE"
DANGER = "#DC2626"
SUCCESS = "#15803D"

HEADER_BG = "#0F172A"
HEADER_TEXT = "#F8FAFC"
HEADER_MUTED = "#94A3B8"

_FONT_CANDIDATES = (
    "Segoe UI",
    "Tahoma",
    "Arial",
    "Noto Sans",
    "DejaVu Sans",
    "Liberation Sans",
)


def apply(root):
    """Style the whole app once, at startup."""
    family = _pick_font(root)
    _set_base_fonts(family)

    style = ttk.Style(root)
    if "clam" in style.theme_names():
        style.theme_use("clam")

    style.configure(".", background=BG, foreground=TEXT, font=(family, 10))
    style.configure("TFrame", background=BG)
    style.configure("TLabel", background=BG, foreground=TEXT)

    style.configure("Card.TFrame", background=SURFACE)
    style.configure("Card.TLabel", background=SURFACE, foreground=TEXT)
    style.configure("CardMuted.TLabel", background=SURFACE, foreground=MUTED)
    style.configure("Muted.TLabel", background=BG, foreground=MUTED)

    style.configure(
        "Brand.TLabel", background=SURFACE, foreground=TEXT, font=(family, 26, "bold")
    )
    style.configure(
        "CardTitle.TLabel", background=SURFACE, foreground=TEXT, font=(family, 16, "bold")
    )
    style.configure(
        "CardSubtitle.TLabel",
        background=SURFACE,
        foreground=MUTED,
        font=(family, 10),
    )
    style.configure(
        "DialogTitle.TLabel", background=SURFACE, foreground=TEXT, font=(family, 13, "bold")
    )
    style.configure("CardDanger.TLabel", background=SURFACE, foreground=DANGER)
    style.configure("CardSuccess.TLabel", background=SURFACE, foreground=SUCCESS)

    style.configure("Tile.TFrame", background=STRIPE)
    style.configure("TileLabel.TLabel", background=STRIPE, foreground=MUTED)
    style.configure(
        "TileValue.TLabel", background=STRIPE, foreground=TEXT, font=(family, 20, "bold")
    )

    style.configure("Header.TFrame", background=HEADER_BG)
    style.configure("Header.TLabel", background=HEADER_BG, foreground=HEADER_TEXT)
    style.configure("HeaderMuted.TLabel", background=HEADER_BG, foreground=HEADER_MUTED)
    style.configure(
        "HeaderTitle.TLabel",
        background=HEADER_BG,
        foreground=HEADER_TEXT,
        font=(family, 13, "bold"),
    )
    style.configure(
        "Header.TButton",
        padding=(10, 5),
        background=HEADER_BG,
        foreground=HEADER_TEXT,
        bordercolor="#334155",
        lightcolor=HEADER_BG,
        darkcolor=HEADER_BG,
        focuscolor=HEADER_TEXT,
    )
    style.map(
        "Header.TButton",
        background=[("active", "#1E293B"), ("pressed", "#1E293B")],
        bordercolor=[("active", "#475569")],
    )

    style.configure(
        "TButton",
        padding=(12, 6),
        background=SURFACE,
        foreground=TEXT,
        bordercolor=BORDER,
        lightcolor=SURFACE,
        darkcolor=SURFACE,
    )
    style.map(
        "TButton",
        background=[("active", BORDER), ("pressed", "#CBD5E1")],
        bordercolor=[("focus", PRIMARY)],
    )
    style.configure(
        "Primary.TButton",
        padding=(14, 7),
        background=PRIMARY,
        foreground="#FFFFFF",
        bordercolor=PRIMARY,
        lightcolor=PRIMARY,
        darkcolor=PRIMARY,
        focuscolor="#FFFFFF",
    )
    style.map(
        "Primary.TButton",
        background=[
            ("active", PRIMARY_DARK),
            ("pressed", PRIMARY_DARK),
            ("disabled", "#93C5FD"),
        ],
        bordercolor=[("active", PRIMARY_DARK), ("pressed", PRIMARY_DARK)],
        foreground=[("disabled", "#EFF6FF")],
    )
    style.configure(
        "Danger.TButton",
        padding=(12, 6),
        background=SURFACE,
        foreground=DANGER,
        bordercolor="#FECACA",
        lightcolor=SURFACE,
        darkcolor=SURFACE,
    )
    style.map(
        "Danger.TButton",
        background=[("active", "#FEF2F2"), ("pressed", "#FEE2E2")],
        bordercolor=[("active", "#FCA5A5")],
    )

    style.configure(
        "TEntry",
        padding=6,
        fieldbackground=SURFACE,
        foreground=TEXT,
        insertcolor=TEXT,
        bordercolor=BORDER,
        lightcolor=BORDER,
        darkcolor=BORDER,
    )
    style.map(
        "TEntry",
        bordercolor=[("focus", PRIMARY)],
        lightcolor=[("focus", PRIMARY)],
        darkcolor=[("focus", PRIMARY)],
    )
    style.configure(
        "TCombobox",
        padding=5,
        fieldbackground=SURFACE,
        background=SURFACE,
        foreground=TEXT,
        arrowcolor=MUTED,
        bordercolor=BORDER,
        lightcolor=BORDER,
        darkcolor=BORDER,
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", SURFACE)],
        bordercolor=[("focus", PRIMARY)],
        lightcolor=[("focus", PRIMARY)],
        darkcolor=[("focus", PRIMARY)],
    )

    style.configure(
        "Treeview",
        background=SURFACE,
        fieldbackground=SURFACE,
        foreground=TEXT,
        rowheight=30,
        borderwidth=0,
        relief="flat",
        font=(family, 10),
    )
    style.map(
        "Treeview",
        background=[("selected", PRIMARY_SOFT)],
        foreground=[("selected", TEXT)],
    )
    style.configure(
        "Treeview.Heading",
        background=STRIPE,
        foreground=MUTED,
        padding=(10, 8),
        relief="flat",
        font=(family, 9, "bold"),
        bordercolor=BORDER,
        lightcolor=STRIPE,
        darkcolor=STRIPE,
    )
    style.map("Treeview.Heading", background=[("active", BG)])

    style.configure(
        "TNotebook", background=BG, borderwidth=0, tabmargins=(0, 0, 0, 0)
    )
    style.configure(
        "TNotebook.Tab",
        padding=(16, 8),
        background=BG,
        foreground=MUTED,
        font=(family, 10),
        bordercolor=BG,
        lightcolor=BG,
        darkcolor=BG,
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", SURFACE)],
        foreground=[("selected", PRIMARY)],
        lightcolor=[("selected", SURFACE)],
        darkcolor=[("selected", SURFACE)],
    )

    style.configure(
        "TScrollbar",
        background=BORDER,
        troughcolor=BG,
        bordercolor=BG,
        arrowcolor=MUTED,
        relief="flat",
        width=12,
    )
    style.map("TScrollbar", background=[("active", "#CBD5E1")])
    style.configure("TSeparator", background=BORDER)


def _pick_font(root):
    available = set(tkfont.families(root))
    for family in _FONT_CANDIDATES:
        if family in available:
            return family
    return tkfont.nametofont("TkDefaultFont").actual("family")


def _set_base_fonts(family):
    for name, size in (
        ("TkDefaultFont", 10),
        ("TkTextFont", 10),
        ("TkMenuFont", 10),
        ("TkHeadingFont", 10),
        ("TkCaptionFont", 10),
        ("TkSmallCaptionFont", 9),
        ("TkTooltipFont", 9),
    ):
        try:
            tkfont.nametofont(name).configure(family=family, size=size)
        except tk.TclError:
            continue
