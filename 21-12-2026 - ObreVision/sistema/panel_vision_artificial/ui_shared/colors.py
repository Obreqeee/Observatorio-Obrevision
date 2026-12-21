"""Paleta centralizada Colbún para el Sistema 1 (independiente del Sistema 3).

Los colores base coinciden con views/shared/colors.py del panel administrativo.
Los matices de texto se usan para garantizar legibilidad sobre superficies claras.
"""
COLBUN_BACKGROUND = "#FFFFFF"
COLBUN_SIDEBAR = "#FFFFFF"
COLBUN_SURFACE = "#F7F9FB"
COLBUN_CARD = "#FFFFFF"
COLBUN_SURFACE_ALT = "#F0F4F7"
COLBUN_TABLE_HEADER = "#F1F7FA"
COLBUN_PRIMARY = "#00B2E6"
COLBUN_SECONDARY = "#3662B2"
COLBUN_SUCCESS = "#8ABB2F"
COLBUN_WARNING = "#FF8031"
COLBUN_DANGER = "#B73E45"
COLBUN_TEXT = "#303840"
COLBUN_TEXT_SECONDARY = "#706F6F"
COLBUN_TEXT_ON_COLOR = "#FFFFFF"
COLBUN_BORDER = "#E2E7EB"
COLBUN_BUTTON_HOVER = "#284C8E"
COLBUN_NAV_HOVER = "#EDF6FB"
COLBUN_NAV_SELECTED = "#E4F6FC"
COLBUN_SUCCESS_BG = "#F2F8E5"
COLBUN_WARNING_BG = "#FFF0E6"
COLBUN_DANGER_BG = "#FFF0F1"
COLBUN_DISABLED = "#DEE5EB"

# Derivados de contraste y elementos específicos de reproducción multimedia.
COLBUN_SUCCESS_TEXT = "#5A751B"
COLBUN_WARNING_TEXT = "#A94D12"
COLBUN_VIDEO_BACKGROUND = "#000000"
COLBUN_VIDEO_TEXT = "#FFFFFF"
COLBUN_VIDEO_MUTED = "#D2D8DC"

# Puente de estilo para etiquetas de estado existentes en main.py.
# Se conserva el significado de cada clave para no alterar la lógica funcional.
COLORS = {
    "bg": COLBUN_BACKGROUND,
    "primary": COLBUN_CARD,
    "secondary": COLBUN_SECONDARY,
    "accent": COLBUN_WARNING_TEXT,
    "green": COLBUN_SUCCESS_TEXT,
    "panel": COLBUN_CARD,
    "panel_dark": COLBUN_CARD,
    "card": COLBUN_SURFACE,
    "text": COLBUN_TEXT,
    "muted": COLBUN_TEXT_SECONDARY,
    "danger": COLBUN_DANGER,
    "blue_ai": COLBUN_PRIMARY,
}
