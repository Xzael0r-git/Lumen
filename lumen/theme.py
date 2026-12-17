"""Palette, polices et feuille de style globale (QSS) de Lumen."""
from PySide6.QtGui import QColor, QFont, QPalette


class P:
    bg = "#121216"
    sidebar = "#16161b"
    surface = "#1a1a20"
    surface2 = "#22222a"
    surface3 = "#2b2b35"
    border = "#2a2a33"
    border2 = "#3b3b49"
    text = "#ececf1"
    text2 = "#a3a3b3"
    muted = "#6f6f80"
    accent = "#a594ff"
    accent_hi = "#c0b4ff"
    accent_lo = "#7b67ee"
    dark = "#15131f"
    ok = "#6fd3a0"
    warn = "#f2c36b"
    err = "#ff7a8a"
    info = "#7fb4ff"


def qc(color, alpha=1.0) -> QColor:
    c = QColor(color)
    c.setAlphaF(alpha)
    return c


def mix(a, b, t: float) -> QColor:
    a, b = QColor(a), QColor(b)
    t = max(0.0, min(1.0, t))
    return QColor.fromRgbF(
        a.redF() + (b.redF() - a.redF()) * t,
        a.greenF() + (b.greenF() - a.greenF()) * t,
        a.blueF() + (b.blueF() - a.blueF()) * t,
        a.alphaF() + (b.alphaF() - a.alphaF()) * t,
    )


FAMILIES = ["Segoe UI Variable Text", "Segoe UI", "Inter", "SF Pro Text", "Helvetica Neue", "Noto Sans", "Arial"]


def base_font(px=13) -> QFont:
    f = QFont()
    f.setFamilies(FAMILIES)
    f.setPixelSize(px)
    f.setHintingPreference(QFont.PreferNoHinting)
    return f


def make_palette() -> QPalette:
    pal = QPalette()
    for role, col in [
        (QPalette.Window, P.bg), (QPalette.Base, P.surface), (QPalette.AlternateBase, P.surface2),
        (QPalette.Button, P.surface2), (QPalette.WindowText, P.text), (QPalette.Text, P.text),
        (QPalette.ButtonText, P.text), (QPalette.ToolTipBase, P.surface2), (QPalette.ToolTipText, P.text),
        (QPalette.Highlight, P.accent_lo), (QPalette.HighlightedText, "#ffffff"), (QPalette.PlaceholderText, P.muted),
    ]:
        pal.setColor(role, QColor(col))
    pal.setColor(QPalette.Disabled, QPalette.Text, QColor(P.muted))
    return pal


STYLE = f"""
QToolTip {{ background:{P.surface2}; color:{P.text}; border:1px solid {P.border2}; padding:5px 8px; border-radius:6px; }}
QScrollArea {{ background:transparent; border:none; }}
QScrollArea > QWidget > QWidget {{ background:transparent; }}
QScrollBar:vertical {{ background:transparent; width:12px; margin:2px 0; }}
QScrollBar::handle:vertical {{ background:{P.surface3}; border-radius:3px; min-height:40px; margin:0 3px; }}
QScrollBar::handle:vertical:hover {{ background:#464655; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background:none; }}
QScrollBar:horizontal {{ height:0; }}
QLineEdit {{ background:transparent; border:none; color:{P.text}; selection-background-color:{P.accent_lo}; padding:0; }}
QMenu {{ background:#1d1d24; border:1px solid {P.border2}; border-radius:10px; padding:6px; }}
QMenu::item {{ padding:8px 16px; border-radius:6px; margin:1px 0; color:{P.text2}; }}
QMenu::item:selected {{ background:{P.surface3}; color:{P.text}; }}
QMenu::item:checked {{ color:{P.accent}; font-weight:600; }}
QMenu::indicator {{ width:0; height:0; }}
"""
