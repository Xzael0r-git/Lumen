"""Widgets personnalisés de Lumen : tout est peint à la main (aucun rendu Qt par défaut)."""
from __future__ import annotations

from PySide6.QtCore import (QEasingCurve, QObject, QPoint, QPointF, QPropertyAnimation, QRectF, QSize, Qt, QTimer,
                            QVariantAnimation, Signal)
from PySide6.QtGui import (QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPalette, QPen,
                           QPixmap, QPolygonF, QIcon)
from PySide6.QtWidgets import (QAbstractButton, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QLineEdit, QMenu,
                               QSizePolicy, QVBoxLayout, QWidget)

from .theme import FAMILIES, P, mix, qc

# --------------------------------------------------------------------------- icônes vectorielles (grille 24x24)


def _pl(p, *pts, close=False):
    poly = QPolygonF([QPointF(x, y) for x, y in pts])
    p.drawPolygon(poly) if close else p.drawPolyline(poly)


def _ln(p, x1, y1, x2, y2):
    p.drawLine(QPointF(x1, y1), QPointF(x2, y2))


def _rr(p, x, y, w, h, r):
    p.drawRoundedRect(QRectF(x, y, w, h), r, r)


def _ci(p, cx, cy, r):
    p.drawEllipse(QPointF(cx, cy), r, r)


def _dot(p, x, y, r=1.2):
    c = p.pen().color()
    p.save()
    p.setPen(Qt.NoPen)
    p.setBrush(c)
    _ci(p, x, y, r)
    p.restore()


def _i_download(p):
    _ln(p, 12, 4, 12, 15); _pl(p, (7, 10.5), (12, 15.5), (17, 10.5)); _ln(p, 5, 20, 19, 20)


def _i_history(p):
    _ci(p, 12, 12, 8.5); _pl(p, (12, 7.5), (12, 12), (15.5, 14))


def _i_settings(p):
    _ln(p, 4, 7, 13.5, 7); _ln(p, 18.5, 7, 20, 7); _ci(p, 16, 7, 2.5)
    _ln(p, 4, 17, 5.5, 17); _ln(p, 10.5, 17, 20, 17); _ci(p, 8, 17, 2.5)


def _i_folder(p):
    _pl(p, (3, 6.5), (9, 6.5), (11.2, 9), (21, 9), (21, 19), (3, 19), close=True)


def _i_play(p):
    _pl(p, (8, 5.5), (18.5, 12), (8, 18.5), close=True)


def _i_x(p):
    _ln(p, 6, 6, 18, 18); _ln(p, 18, 6, 6, 18)


def _i_retry(p):
    p.drawArc(QRectF(5, 5, 14, 14), 90 * 16, 270 * 16); _pl(p, (16.3, 14.8), (19, 12), (21.7, 14.8))


def _i_link(p):
    p.save(); p.translate(12, 12); p.rotate(-45)
    _rr(p, -9, -3.5, 10, 7, 3.5); _rr(p, -1, -3.5, 10, 7, 3.5)
    p.restore()


def _i_chev_d(p):
    _pl(p, (6, 9), (12, 15), (18, 9))


def _i_chev_r(p):
    _pl(p, (9, 6), (15, 12), (9, 18))


def _i_check(p):
    _pl(p, (5, 12.5), (10, 17.5), (19, 7))


def _i_music(p):
    _pl(p, (9, 17.5), (9, 6), (19, 4), (19, 15.5)); _ci(p, 6.8, 17.8, 2.4); _ci(p, 16.8, 15.8, 2.4)


def _i_video(p):
    _rr(p, 3, 6, 13, 12, 2.5); _pl(p, (16, 10.5), (21, 7.5), (21, 16.5), (16, 13.5), close=True)


def _i_trash(p):
    _ln(p, 4, 7, 20, 7); _pl(p, (6.5, 7), (7.5, 20), (16.5, 20), (17.5, 7)); _pl(p, (9, 7), (9, 4), (15, 4), (15, 7))


def _i_paste(p):
    _rr(p, 5.5, 5, 13, 16, 2.5); _rr(p, 9, 3, 6, 4, 1.5)


def _i_search(p):
    _ci(p, 11, 11, 6.5); _ln(p, 16, 16, 20, 20)


def _i_file(p):
    _pl(p, (6, 3), (14, 3), (19, 8), (19, 21), (6, 21), close=True); _pl(p, (14, 3), (14, 8), (19, 8))


def _i_alert(p):
    _ci(p, 12, 12, 9); _ln(p, 12, 7.5, 12, 13); _dot(p, 12, 16.4, 1.1)


def _i_info(p):
    _ci(p, 12, 12, 9); _ln(p, 12, 11, 12, 16.5); _dot(p, 12, 7.8, 1.1)


def _i_external(p):
    _pl(p, (14, 4), (20, 4), (20, 10)); _ln(p, 20, 4, 11, 13); _pl(p, (18, 14), (18, 19), (5, 19), (5, 6), (10, 6))


def _i_list(p):
    _ln(p, 8, 7, 20, 7); _ln(p, 8, 12, 20, 12); _ln(p, 8, 17, 20, 17); _dot(p, 4.5, 7); _dot(p, 4.5, 12); _dot(p, 4.5, 17)


ICONS = {k[3:]: v for k, v in dict(globals()).items() if k.startswith("_i_")}


def draw_icon(p: QPainter, name: str, rect: QRectF, color, w: float = 1.9):
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    s = min(rect.width(), rect.height()) / 24.0
    c = rect.center()
    p.translate(c.x() - 12 * s, c.y() - 12 * s)
    p.scale(s, s)
    pen = QPen(QColor(color), w)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    ICONS[name](p)
    p.restore()


def paint_logo(p: QPainter, rect: QRectF):
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    g = QLinearGradient(rect.topLeft(), rect.bottomRight())
    g.setColorAt(0, QColor(P.accent_hi))
    g.setColorAt(1, QColor(P.accent_lo))
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    r = rect.width() * 0.28
    p.drawRoundedRect(rect, r, r)
    draw_icon(p, "download", rect.adjusted(rect.width() * .22, rect.height() * .22, -rect.width() * .22, -rect.height() * .22),
              P.dark, 2.6)
    p.restore()


def app_icon() -> QIcon:
    ic = QIcon()
    for s in (16, 24, 32, 48, 64, 128, 256):
        pm = QPixmap(s, s)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        paint_logo(p, QRectF(0, 0, s, s))
        p.end()
        ic.addPixmap(pm)
    return ic


# --------------------------------------------------------------------------- utilitaires


class Tween(QObject):
    """Valeur flottante animée (survol, focus, bascule...)."""
    changed = Signal()

    def __init__(self, parent, duration=150, value=0.0):
        super().__init__(parent)
        self.value = float(value)
        self._a = QVariantAnimation(self)
        self._a.setDuration(duration)
        self._a.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._a.valueChanged.connect(self._set)

    def _set(self, v):
        self.value = float(v)
        self.changed.emit()

    def to(self, target, duration=None):
        self._a.stop()
        if duration:
            self._a.setDuration(duration)
        self._a.setStartValue(self.value)
        self._a.setEndValue(float(target))
        self._a.start()

    def jump(self, target):
        self._a.stop()
        self.value = float(target)
        self.changed.emit()


def fade_in(w: QWidget, ms=220):
    eff = QGraphicsOpacityEffect(w)
    eff.setOpacity(0.0)
    w.setGraphicsEffect(eff)
    a = QPropertyAnimation(eff, b"opacity", w)
    a.setDuration(ms)
    a.setStartValue(0.0)
    a.setEndValue(1.0)
    a.setEasingCurve(QEasingCurve.Type.OutCubic)
    a.finished.connect(lambda: w.setGraphicsEffect(None))
    a.start(QPropertyAnimation.DeleteWhenStopped)


def make_font(px=13, weight=QFont.Weight.Normal) -> QFont:
    f = QFont()
    f.setFamilies(FAMILIES)
    f.setPixelSize(px)
    f.setWeight(weight)
    return f


def label(text="", px=13, color=P.text, weight=QFont.Weight.Normal, wrap=False, align=None) -> QLabel:
    lb = QLabel(text)
    lb.setFont(make_font(px, weight))
    pal = lb.palette()
    pal.setColor(QPalette.WindowText, QColor(color))
    lb.setPalette(pal)
    lb.setWordWrap(wrap)
    if align:
        lb.setAlignment(align)
    return lb


def set_label_color(lb: QLabel, color):
    pal = lb.palette()
    pal.setColor(QPalette.WindowText, QColor(color))
    lb.setPalette(pal)


class ElideLabel(QLabel):
    """Texte sur 1..n lignes, tronqué avec « … » ; ne force jamais la largeur de son parent."""

    def __init__(self, text="", px=13, color=P.text, weight=QFont.Weight.Normal, lines=1):
        super().__init__()
        self._t, self._c, self._lines = text, QColor(color), lines
        self.setFont(make_font(px, weight))
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setFixedHeight(QFontMetrics(self.font()).lineSpacing() * lines + 2)

    def setText(self, t):
        if t != self._t:
            self._t = t
            self.update()

    def text(self):
        return self._t

    def setColor(self, color):
        self._c = QColor(color)
        self.update()

    def sizeHint(self):
        return QSize(QFontMetrics(self.font()).horizontalAdvance(self._t), self.height())

    def minimumSizeHint(self):
        return QSize(0, self.height())

    def paintEvent(self, e):
        p = QPainter(self)
        p.setPen(self._c)
        p.setFont(self.font())
        fm = p.fontMetrics()
        r = self.rect()
        if self._lines == 1:
            p.drawText(r, Qt.AlignLeft | Qt.AlignVCenter, fm.elidedText(self._t, Qt.ElideRight, r.width()))
            return
        flags = Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap
        max_h = fm.lineSpacing() * self._lines
        t = self._t
        if fm.boundingRect(0, 0, r.width(), 10000, flags, t).height() > max_h:
            lo, hi = 0, len(t)
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if fm.boundingRect(0, 0, r.width(), 10000, flags, t[:mid].rstrip() + "…").height() <= max_h:
                    lo = mid
                else:
                    hi = mid - 1
            t = t[:lo].rstrip() + "…"
        p.drawText(r, flags, t)


# --------------------------------------------------------------------------- boutons


class Button(QAbstractButton):
    """variant : primary | ghost | subtle | danger"""

    def __init__(self, text="", icon=None, variant="ghost", height=36, parent=None):
        super().__init__(parent)
        self._icon, self._variant = icon, variant
        self._h = Tween(self, 130)
        self._h.changed.connect(self.update)
        self.setText(text)
        self.setFont(make_font(13, QFont.Weight.DemiBold))
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.TabFocus)
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

    def setVariant(self, v):
        self._variant = v
        self.update()

    def setIconName(self, n):
        self._icon = n
        self.updateGeometry()
        self.update()

    def setText(self, t):
        super().setText(t)
        self.updateGeometry()

    def sizeHint(self):
        fm = QFontMetrics(self.font())
        w = fm.horizontalAdvance(self.text()) + 30
        if self._icon:
            w += 24 if self.text() else 0
            if not self.text():
                w = self.height()
        return QSize(w, self.height())

    def enterEvent(self, e):
        self._h.to(1)

    def leaveEvent(self, e):
        self._h.to(0)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t, v = self._h.value, self._variant
        r = QRectF(self.rect()).adjusted(.5, .5, -.5, -.5)
        border = None
        if v == "primary":
            top = mix(P.accent_hi, "#ffffff", .1 * t)
            bot = mix(P.accent, P.accent_hi, .55 * t)
            g = QLinearGradient(r.topLeft(), r.bottomLeft())
            g.setColorAt(0, top)
            g.setColorAt(1, bot)
            bg, fg = g, QColor(P.dark)
        elif v == "danger":
            bg, fg = mix(P.surface2, "#3b2229", t), QColor(P.err)
            border = mix(P.border, "#6b2e38", t)
        elif v == "subtle":
            bg, fg = qc(P.surface3, t), mix(P.text2, P.text, t)
        else:
            bg, fg = mix(P.surface2, P.surface3, t), QColor(P.text)
            border = mix(P.border, P.border2, t)
        if self.isDown():
            p.setOpacity(.85)
        if not self.isEnabled():
            p.setOpacity(.4)
        p.setPen(QPen(border, 1) if border else Qt.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(r, 9, 9)
        if self.hasFocus():
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(qc(P.accent, .8), 1.5))
            p.drawRoundedRect(r.adjusted(-1, -1, 1, 1), 10, 10)
        fm = QFontMetrics(self.font())
        tw = fm.horizontalAdvance(self.text())
        iw = 16 if self._icon else 0
        gap = 8 if (self._icon and self.text()) else 0
        x = (self.width() - (iw + gap + tw)) / 2
        cy = self.height() / 2
        if self._icon:
            draw_icon(p, self._icon, QRectF(x, cy - 8, 16, 16), fg, 2.0)
        if self.text():
            p.setPen(fg)
            p.setFont(self.font())
            p.drawText(QRectF(x + iw + gap, 0, tw + 2, self.height()), Qt.AlignVCenter | Qt.AlignLeft, self.text())


class IconButton(QAbstractButton):
    def __init__(self, icon, tip="", color=P.text2, hover=P.text, size=32, parent=None):
        super().__init__(parent)
        self._icon, self._c, self._hc = icon, color, hover
        self._h = Tween(self, 120)
        self._h.changed.connect(self.update)
        self.setToolTip(tip)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(size, size)
        self.setFocusPolicy(Qt.TabFocus)

    def setIconName(self, n):
        self._icon = n
        self.update()

    def enterEvent(self, e):
        self._h.to(1)

    def leaveEvent(self, e):
        self._h.to(0)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = self._h.value
        if not self.isEnabled():
            p.setOpacity(.35)
        p.setPen(Qt.NoPen)
        p.setBrush(qc(P.surface3, t * (.6 if self.isDown() else 1)))
        p.drawRoundedRect(QRectF(self.rect()), 8, 8)
        if self.hasFocus():
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(qc(P.accent, .8), 1.5))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 8, 8)
        s = self.width() * 0.5
        draw_icon(p, self._icon, QRectF((self.width() - s) / 2, (self.height() - s) / 2, s, s), mix(self._c, self._hc, t), 2.0)


class NavButton(QAbstractButton):
    def __init__(self, icon, text, parent=None):
        super().__init__(parent)
        self._icon, self._badge = icon, 0
        self._h = Tween(self, 130)
        self._k = Tween(self, 180)
        self._h.changed.connect(self.update)
        self._k.changed.connect(self.update)
        self.setText(text)
        self.setCheckable(True)
        self.setFont(make_font(13, QFont.Weight.DemiBold))
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(38)
        self.toggled.connect(lambda c: self._k.to(1 if c else 0))

    def setBadge(self, n):
        self._badge = n
        self.update()

    def enterEvent(self, e):
        self._h.to(1)

    def leaveEvent(self, e):
        self._h.to(0)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        k, h = self._k.value, self._h.value
        r = QRectF(self.rect())
        p.setPen(Qt.NoPen)
        p.setBrush(qc(P.surface3, max(k * .85, h * .45)))
        p.drawRoundedRect(r, 9, 9)
        if k > 0.01:
            p.setBrush(qc(P.accent, k))
            p.drawRoundedRect(QRectF(0, r.height() / 2 - 8 * k, 3, 16 * k), 1.5, 1.5)
        col = mix(P.text2, P.text, max(k, h * .8))
        draw_icon(p, self._icon, QRectF(14, r.height() / 2 - 9, 18, 18), mix(col, P.accent, k), 1.9)
        p.setFont(self.font())
        p.setPen(col)
        p.drawText(QRectF(42, 0, r.width() - (74 if self._badge else 52), r.height()), Qt.AlignVCenter | Qt.AlignLeft, self.text())
        if self._badge:
            bw = 22
            br = QRectF(r.width() - bw - 10, r.height() / 2 - 9, bw, 18)
            p.setBrush(qc(P.accent, .22))
            p.drawRoundedRect(br, 9, 9)
            p.setPen(QColor(P.accent_hi))
            f = make_font(11, QFont.Weight.Bold)
            p.setFont(f)
            p.drawText(br, Qt.AlignCenter, str(self._badge))


# --------------------------------------------------------------------------- contrôles de formulaire
# Interface commune : value() / setValue(v) / valueChanged(v)


class Toggle(QAbstractButton):
    valueChanged = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(40, 24)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.TabFocus)
        self._k = Tween(self, 170)
        self._k.changed.connect(self.update)
        self.toggled.connect(self._on)

    def _on(self, c):
        (self._k.to if self.isVisible() else self._k.jump)(1 if c else 0)
        self.valueChanged.emit(c)

    def value(self):
        return self.isChecked()

    def setValue(self, v):
        v = bool(v)
        if v != self.isChecked():
            self.setChecked(v)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        k = self._k.value
        r = QRectF(self.rect()).adjusted(1, 2, -1, -2)
        p.setPen(Qt.NoPen)
        p.setBrush(mix(P.surface3, P.accent_lo, k))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        if self.hasFocus():
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(qc(P.accent, .8), 1.5))
            p.drawRoundedRect(r.adjusted(-1, -1, 1, 1), r.height() / 2 + 1, r.height() / 2 + 1)
            p.setPen(Qt.NoPen)
        d = r.height() - 6
        x = r.left() + 3 + (r.width() - d - 6) * k
        p.setBrush(mix("#c7c7d4", "#ffffff", k))
        p.drawEllipse(QRectF(x, r.top() + 3, d, d))


class Segmented(QWidget):
    valueChanged = Signal(str)

    def __init__(self, options, parent=None, height=36):
        super().__init__(parent)
        self._opts = list(options)
        self._i = 0
        self._k = Tween(self, 200, 0)
        self._k.changed.connect(self.update)
        self.setFixedHeight(height)
        self.setFont(make_font(13, QFont.Weight.DemiBold))
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

    def _w(self):
        fm = QFontMetrics(self.font())
        return max(fm.horizontalAdvance(l) for _, l in self._opts) + 30

    def sizeHint(self):
        return QSize(self._w() * len(self._opts) + 8, self.height())

    def value(self):
        return self._opts[self._i][0]

    def setValue(self, v):
        keys = [k for k, _ in self._opts]
        v = str(v)
        if v in keys and keys.index(v) != self._i:
            self._i = keys.index(v)
            (self._k.to if self.isVisible() else self._k.jump)(self._i)
            self.valueChanged.emit(v)

    def mousePressEvent(self, e):
        w = (self.width() - 8) / len(self._opts)
        i = max(0, min(len(self._opts) - 1, int((e.position().x() - 4) // w)))
        self.setValue(self._opts[i][0])

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(.5, .5, -.5, -.5)
        p.setPen(QPen(QColor(P.border), 1))
        p.setBrush(QColor(P.surface))
        p.drawRoundedRect(r, 10, 10)
        n = len(self._opts)
        w = (self.width() - 8) / n
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(P.surface3))
        p.drawRoundedRect(QRectF(4 + w * self._k.value, 4, w, self.height() - 8), 7, 7)
        p.setFont(self.font())
        for i, (_, lab) in enumerate(self._opts):
            sel = max(0.0, 1 - abs(self._k.value - i))
            p.setPen(mix(P.text2, P.text, sel))
            p.drawText(QRectF(4 + w * i, 0, w, self.height()), Qt.AlignCenter, lab)


class Select(QAbstractButton):
    valueChanged = Signal(str)

    def __init__(self, items=(), parent=None, height=38):
        super().__init__(parent)
        self._items, self._v = list(items), (items[0][0] if items else "")
        self._h = Tween(self, 130)
        self._h.changed.connect(self.update)
        self.setFont(make_font(13))
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(height)
        self.setFocusPolicy(Qt.TabFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.clicked.connect(self._open)

    def setItems(self, items):
        self._items = list(items)
        if self._v not in [k for k, _ in self._items] and self._items:
            self._v = self._items[0][0]
        self.update()

    def value(self):
        return self._v

    def setValue(self, v):
        v = str(v)
        if v != self._v and v in [k for k, _ in self._items]:
            self._v = v
            self.update()
            self.valueChanged.emit(v)

    def _text(self):
        return next((l for k, l in self._items if k == self._v), "")

    def sizeHint(self):
        fm = QFontMetrics(self.font())
        return QSize(max((fm.horizontalAdvance(l) for _, l in self._items), default=60) + 52, self.height())

    def _open(self):
        m = QMenu(self)
        m.setWindowFlags(m.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        m.setAttribute(Qt.WA_TranslucentBackground)
        for k, l in self._items:
            a = m.addAction(l)
            a.setCheckable(True)
            a.setChecked(k == self._v)
            a.setData(k)
        m.setMinimumWidth(self.width())
        act = m.exec(self.mapToGlobal(QPoint(0, self.height() + 4)))
        if act:
            self.setValue(act.data())

    def enterEvent(self, e):
        self._h.to(1)

    def leaveEvent(self, e):
        self._h.to(0)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = self._h.value
        if not self.isEnabled():
            p.setOpacity(.4)
        r = QRectF(self.rect()).adjusted(.5, .5, -.5, -.5)
        p.setPen(QPen(mix(P.border, P.border2, t), 1))
        p.setBrush(mix(P.surface, P.surface2, t))
        p.drawRoundedRect(r, 9, 9)
        if self.hasFocus():
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(qc(P.accent, .8), 1.5))
            p.drawRoundedRect(r.adjusted(-1, -1, 1, 1), 10, 10)
        p.setFont(self.font())
        p.setPen(QColor(P.text))
        fm = p.fontMetrics()
        p.drawText(QRectF(14, 0, self.width() - 44, self.height()), Qt.AlignVCenter | Qt.AlignLeft,
                   fm.elidedText(self._text(), Qt.ElideRight, self.width() - 44))
        draw_icon(p, "chev_d", QRectF(self.width() - 30, self.height() / 2 - 8, 16, 16), P.text2, 2.0)


class Field(QWidget):
    valueChanged = Signal(str)  # émis à la fin d'édition

    def __init__(self, placeholder="", icon=None, height=40, readonly=False, parent=None):
        super().__init__(parent)
        self._icon = icon
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._f = Tween(self, 170)
        self._f.changed.connect(self.update)
        self._lay = QHBoxLayout(self)
        self._lay.setContentsMargins(16 + (28 if icon else 0), 3, 7, 3)
        self._lay.setSpacing(4)
        self.edit = QLineEdit()
        self.edit.setPlaceholderText(placeholder)
        self.edit.setReadOnly(readonly)
        self.edit.setFrame(False)
        f = self.edit.font()
        f.setFamilies(make_font().families())
        f.setPixelSize(14 if height >= 46 else 13)
        self.edit.setFont(f)
        self.edit.installEventFilter(self)
        self.edit.editingFinished.connect(lambda: self.valueChanged.emit(self.edit.text()))
        self.textChanged = self.edit.textChanged
        self._lay.addWidget(self.edit, 1)

    def addTrailing(self, w):
        self._lay.addWidget(w)

    def value(self):
        return self.edit.text()

    def setValue(self, v):
        v = "" if v is None else str(v)
        if v != self.edit.text():
            self.edit.blockSignals(True)
            self.edit.setText(v)
            self.edit.blockSignals(False)
            self.edit.textChanged.emit(v)

    def eventFilter(self, o, ev):
        if o is self.edit:
            if ev.type() == ev.Type.FocusIn:
                self._f.to(1)
            elif ev.type() == ev.Type.FocusOut:
                self._f.to(0)
        return False

    def mousePressEvent(self, e):
        self.edit.setFocus()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        k = self._f.value
        r = QRectF(self.rect()).adjusted(2.5, 2.5, -2.5, -2.5)
        if k > .01:
            p.setPen(QPen(qc(P.accent, .18 * k), 3))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r.adjusted(-1, -1, 1, 1), 11, 11)
        p.setPen(QPen(mix(P.border, P.accent, k), 1))
        p.setBrush(QColor(P.surface))
        p.drawRoundedRect(r, 10, 10)
        if self._icon:
            draw_icon(p, self._icon, QRectF(17, self.height() / 2 - 9, 18, 18), mix(P.muted, P.accent, k), 1.8)


class Card(QWidget):
    def __init__(self, radius=14, fill=P.surface, border=P.border, parent=None):
        super().__init__(parent)
        self._r, self._fill, self._border = radius, fill, border

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(self._border), 1))
        p.setBrush(QColor(self._fill))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), self._r, self._r)


class Chip(QWidget):
    def __init__(self, text="", color=P.text2, parent=None):
        super().__init__(parent)
        self._t, self._c = text, QColor(color)
        self.setFont(make_font(11, QFont.Weight.DemiBold))
        self.setFixedHeight(22)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self._fit()

    def set(self, text, color=None):
        self._t = text
        if color:
            self._c = QColor(color)
        self._fit()
        self.update()

    def _fit(self):
        self.setFixedWidth(QFontMetrics(self.font()).horizontalAdvance(self._t) + 24)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(qc(self._c, .14))
        p.drawRoundedRect(QRectF(self.rect()), 11, 11)
        p.setBrush(self._c)
        p.drawEllipse(QPointF(11, 11), 2.2, 2.2)
        p.setPen(self._c)
        p.setFont(self.font())
        p.drawText(QRectF(18, 0, self.width() - 18, 22), Qt.AlignVCenter | Qt.AlignLeft, self._t)


class ProgressBar(QWidget):
    def __init__(self, height=6, parent=None):
        super().__init__(parent)
        self.setFixedHeight(height)
        self._v = Tween(self, 260)
        self._v.changed.connect(self.update)
        self._color = QColor(P.accent)
        self._ind = False
        self._ph = QVariantAnimation(self)
        self._ph.setDuration(1300)
        self._ph.setStartValue(0.0)
        self._ph.setEndValue(1.0)
        self._ph.setLoopCount(-1)
        self._ph.valueChanged.connect(lambda _: self.update())

    def setValue(self, v, animate=True):
        (self._v.to if animate else self._v.jump)(max(0.0, min(1.0, v)))

    def setColor(self, c):
        self._color = QColor(c)
        self.update()

    def setIndeterminate(self, on):
        if on != self._ind:
            self._ind = on
            self._ph.start() if on else self._ph.stop()
            self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        path = QPainterPath()
        path.addRoundedRect(r, r.height() / 2, r.height() / 2)
        p.fillPath(path, QColor(P.surface3))
        p.setClipPath(path)
        if self._ind:
            w = r.width() * .32
            x = -w + (r.width() + w) * self._ph.currentValue()
            g = QLinearGradient(x, 0, x + w, 0)
            g.setColorAt(0, qc(self._color, 0))
            g.setColorAt(.5, self._color)
            g.setColorAt(1, qc(self._color, 0))
            p.fillRect(QRectF(x, 0, w, r.height()), g)
        elif self._v.value > 0.001:
            w = max(r.height(), r.width() * self._v.value)
            g = QLinearGradient(0, 0, w, 0)
            g.setColorAt(0, mix(self._color, P.accent_lo, .45 if self._color == QColor(P.accent) else 0))
            g.setColorAt(1, self._color)
            p.fillRect(QRectF(0, 0, w, r.height()), g)


class Thumb(QWidget):
    def __init__(self, w=128, h=72, radius=9, parent=None):
        super().__init__(parent)
        self.setFixedSize(w, h)
        self._r, self._pm, self._kind, self._badge, self._cache = radius, None, "video", "", None

    def setKind(self, kind):
        self._kind = kind
        self.update()

    def setBadge(self, t):
        self._badge = t
        self.update()

    def setImage(self, pm):
        self._pm = pm if (pm and not pm.isNull()) else None
        self._cache = None
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect())
        path = QPainterPath()
        path.addRoundedRect(r, self._r, self._r)
        p.setClipPath(path)
        if self._pm:
            dpr = self.devicePixelRatioF()
            if self._cache is None:
                s = self._pm.scaled(self.size() * dpr, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                x, y = (s.width() - self.width() * dpr) / 2, (s.height() - self.height() * dpr) / 2
                self._cache = s.copy(int(x), int(y), int(self.width() * dpr), int(self.height() * dpr))
                self._cache.setDevicePixelRatio(dpr)
            p.drawPixmap(0, 0, self._cache)
        else:
            g = QLinearGradient(r.topLeft(), r.bottomRight())
            g.setColorAt(0, QColor(P.surface2))
            g.setColorAt(1, QColor(P.surface3))
            p.fillRect(r, g)
            s = min(r.width(), r.height()) * .36
            draw_icon(p, "music" if self._kind == "audio" else "video", QRectF(r.center().x() - s / 2, r.center().y() - s / 2, s, s), P.muted, 1.6)
        p.setClipping(False)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(qc("#ffffff", .07), 1))
        p.drawRoundedRect(r.adjusted(.5, .5, -.5, -.5), self._r, self._r)
        if self._badge:
            f = make_font(11, QFont.Weight.DemiBold)
            p.setFont(f)
            tw = QFontMetrics(f).horizontalAdvance(self._badge) + 12
            br = QRectF(r.right() - tw - 6, r.bottom() - 22, tw, 17)
            p.setPen(Qt.NoPen)
            p.setBrush(qc("#000000", .72))
            p.drawRoundedRect(br, 5, 5)
            p.setPen(QColor("#ffffff"))
            p.drawText(br, Qt.AlignCenter, self._badge)


class HLine(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(1)

    def paintEvent(self, e):
        QPainter(self).fillRect(self.rect(), QColor(P.border))


class EmptyState(QWidget):
    def __init__(self, icon, title, sub, parent=None):
        super().__init__(parent)
        self._icon = icon
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignCenter)
        lay.setSpacing(6)
        lay.setContentsMargins(0, 78, 0, 0)
        lay.addWidget(label(title, 15, P.text, QFont.Weight.DemiBold, align=Qt.AlignCenter))
        lay.addWidget(label(sub, 13, P.muted, wrap=True, align=Qt.AlignCenter))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        cx = self.width() / 2
        r = QRectF(cx - 28, 0, 56, 56)
        p.setPen(QPen(QColor(P.border), 1))
        p.setBrush(QColor(P.surface))
        p.drawRoundedRect(r, 18, 18)
        draw_icon(p, self._icon, r.adjusted(15, 15, -15, -15), P.muted, 1.8)


# --------------------------------------------------------------------------- composés


class Collapsible(QWidget):
    def __init__(self, title, parent=None):
        super().__init__(parent)
        self._title = title
        self._k = Tween(self, 200)
        self._h = Tween(self, 130)
        self._k.changed.connect(self.update)
        self._h.changed.connect(self.update)
        self._open = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self._head = QWidget()
        self._head.setFixedHeight(34)
        self._head.setCursor(Qt.PointingHandCursor)
        self._head.paintEvent = self._paint_head
        self._head.mousePressEvent = lambda e: self.toggle()
        self._head.enterEvent = lambda e: self._h.to(1)
        self._head.leaveEvent = lambda e: self._h.to(0)
        self.body = QWidget()
        self.body.setMaximumHeight(0)
        self.body.hide()
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(0, 8, 0, 0)
        self.body_layout.setSpacing(12)
        lay.addWidget(self._head)
        lay.addWidget(self.body)
        self._anim = QPropertyAnimation(self.body, b"maximumHeight", self)
        self._anim.setDuration(220)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.finished.connect(self._done)

    def _paint_head(self, e):
        p = QPainter(self._head)
        p.setRenderHint(QPainter.Antialiasing)
        col = mix(P.text2, P.text, self._h.value)
        p.translate(11, 17)
        p.rotate(90 * self._k.value)
        draw_icon(p, "chev_r", QRectF(-7, -7, 14, 14), col, 2.2)
        p.resetTransform()
        p.setFont(make_font(13, QFont.Weight.DemiBold))
        p.setPen(col)
        p.drawText(QRectF(28, 0, 400, 34), Qt.AlignVCenter | Qt.AlignLeft, self._title)

    def paintEvent(self, e):
        self._head.update()

    def toggle(self):
        self._open = not self._open
        self._k.to(1 if self._open else 0)
        self._anim.stop()
        if self._open:
            self.body.show()
            self._anim.setStartValue(self.body.maximumHeight())
            self._anim.setEndValue(self.body_layout.sizeHint().height())
        else:
            self._anim.setStartValue(self.body.height())
            self._anim.setEndValue(0)
        self._anim.start()

    def _done(self):
        if self._open:
            self.body.setMaximumHeight(16777215)
        else:
            self.body.hide()


class _Toast(QWidget):
    def __init__(self, text, kind, parent):
        super().__init__(parent)
        self.kind = kind
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(46, 12, 18, 12)
        self.lb = label(text, 13, P.text, wrap=True)
        lay.addWidget(self.lb)
        self.setFixedWidth(min(400, max(240, parent.width() - 48)))
        self.adjustSize()
        self.setFixedHeight(self.layout().heightForWidth(self.width()) if self.layout().hasHeightForWidth() else self.sizeHint().height())

    def paintEvent(self, e):
        col = {"ok": P.ok, "err": P.err, "warn": P.warn}.get(self.kind, P.accent)
        icon = {"ok": "check", "err": "alert", "warn": "alert"}.get(self.kind, "info")
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(P.border2), 1))
        p.setBrush(QColor("#1e1e26"))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), 12, 12)
        draw_icon(p, icon, QRectF(16, self.height() / 2 - 9, 18, 18), col, 2.0)


class ToastHost(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._items: list[_Toast] = []

    def show_toast(self, text, kind="info", ms=3600):
        t = _Toast(text, kind, self)
        eff = QGraphicsOpacityEffect(t)
        t.setGraphicsEffect(eff)
        a = QPropertyAnimation(eff, b"opacity", t)
        a.setDuration(220)
        a.setStartValue(0.0)
        a.setEndValue(1.0)
        a.start(QPropertyAnimation.DeleteWhenStopped)
        self._items.append(t)
        if len(self._items) > 4:
            self._drop(self._items[0])
        t.show()
        self.relayout()
        QTimer.singleShot(ms, lambda: self._fade_out(t))

    def _fade_out(self, t):
        if t not in self._items:
            return
        eff = t.graphicsEffect()
        a = QPropertyAnimation(eff, b"opacity", t)
        a.setDuration(260)
        a.setStartValue(1.0)
        a.setEndValue(0.0)
        a.finished.connect(lambda: self._drop(t))
        a.start(QPropertyAnimation.DeleteWhenStopped)

    def _drop(self, t):
        if t in self._items:
            self._items.remove(t)
            t.deleteLater()
            self.relayout()

    def relayout(self):
        y = self.height() - 22
        for t in reversed(self._items):
            y -= t.height()
            t.move(self.width() - t.width() - 24, y)
            y -= 10

    def resizeEvent(self, e):
        self.relayout()
