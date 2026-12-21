"""Tipografía centralizada del Sistema 1: Montserrat con alternativa local."""
from functools import lru_cache
import customtkinter as ctk
from tkinter import font as tkinter_font

SIZES = {
    "page_title": (20, "bold"),
    "section_title": (18, "bold"),
    "card_title": (15, "bold"),
    "body": (13, "normal"),
    "body_bold": (13, "bold"),
    "caption": (11, "normal"),
    "caption_bold": (11, "bold"),
    "button": (12, "bold"),
    "timer": (15, "bold"),
    "placeholder": (18, "normal"),
}

@lru_cache(maxsize=1)
def family():
    try:
        available = {name.lower(): name for name in tkinter_font.families()}
        for candidate in ("Montserrat", "Segoe UI", "Ubuntu", "DejaVu Sans", "Liberation Sans", "Arial"):  # [obrevision-linux]
            if candidate.lower() in available:
                return available[candidate.lower()]
    except Exception:
        pass
    return "Arial"


def ui_font(style="body", size=None, weight=None):
    default_size, default_weight = SIZES.get(style, SIZES["body"])
    return ctk.CTkFont(
        family=family(),
        size=size if size is not None else default_size,
        weight=weight or default_weight,
    )
