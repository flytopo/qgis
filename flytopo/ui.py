# -*- coding: utf-8 -*-
"""Peças do painel: cores que seguem o tema do QGIS (claro ou escuro), a miniatura do
desenho, o cartão da seleção e a lista de missões."""

import math

from qgis.PyQt.QtCore import QEvent, QPointF, QRect, QRectF, QSize, Qt, pyqtSignal
from qgis.PyQt.QtGui import QColor, QFont, QPainter, QPalette, QPen, QPolygonF
from qgis.PyQt.QtWidgets import QApplication, QStyle, QStyledItemDelegate, QWidget

from .i18n import t

BLUE = "#1f6fe0"
AMBER = "#d98a00"
MISSION_ROLE = Qt.ItemDataRole.UserRole + 1


def _mix(a, b, k):
    return QColor(*(round(x * (1 - k) + y * k) for x, y in zip(a.getRgb()[:3], b.getRgb()[:3])))


def is_dark(palette):
    return palette.color(QPalette.ColorRole.Window).lightness() < 128


def colors(palette):
    """Cores derivadas do tema em uso: nada de fundo branco no tema escuro."""
    text, window = palette.color(QPalette.ColorRole.WindowText), palette.color(QPalette.ColorRole.Window)
    dark = is_dark(palette)
    return {
        "muted": _mix(text, window, 0.32).name(),
        "line": _mix(window, text, 0.18).name(),
        "border": _mix(window, text, 0.34).name(),
        "base": palette.color(QPalette.ColorRole.Base).name(),
        "text": palette.color(QPalette.ColorRole.Text).name(),
        "link": "#7db4ff" if dark else "#1558b8",
        "warn_bg": "#46380f" if dark else "#fff3d1",
        "warn_text": "#ffe9b0" if dark else "#3d2f05",
        "disabled": _mix(text, window, 0.55).name(),
    }


def stylesheet(palette):
    c = colors(palette)
    return f"""
    #ftHeader {{ background: {c['base']}; border-bottom: 1px solid {c['line']}; }}
    #ftHeader QLabel {{ color: {c['text']}; }}
    #ftAccount {{ font-weight: 600; }}
    #ftHeader #ftPlan, QLabel[ft="muted"] {{ color: {c['muted']}; }}
    QLabel[ft="label"] {{ font-weight: 600; }}
    QLabel[ft="title"] {{ font-weight: 600; font-size: 11pt; }}
    QLabel[ft="warn"] {{ background: {c['warn_bg']}; color: {c['warn_text']}; border-left: 3px solid {AMBER}; padding: 7px 9px; }}
    #ftCard {{ background: {c['base']}; border: 1px solid {c['line']}; border-radius: 5px; }}
    #ftCard QLabel {{ color: {c['text']}; }}
    #ftCard QLabel[ft="muted"] {{ color: {c['muted']}; }}
    #ftBig {{ font-size: 14pt; font-weight: 600; }}
    QTabBar::tab {{ background: transparent; border: none; border-bottom: 2px solid transparent; padding: 8px 14px; color: {c['muted']}; }}
    QTabBar::tab:selected {{ border-bottom-color: {BLUE}; color: {c['link']}; font-weight: 600; }}
    QTabBar::tab:hover, QTabBar::tab:focus {{ color: {c['link']}; }}
    QPushButton[ft="main"], QPushButton[ft="plain"] {{ border-radius: 5px; padding: 8px 10px; font-weight: 600; }}
    QPushButton[ft="main"] {{ background: {BLUE}; border: 1px solid {BLUE}; color: #ffffff; }}
    QPushButton[ft="main"]:hover, QPushButton[ft="main"]:focus {{ background: #1558b8; border-color: #0d3f88; }}
    QPushButton[ft="plain"] {{ background: {c['base']}; border: 1px solid {c['border']}; color: {c['text']}; }}
    QPushButton[ft="plain"]:hover, QPushButton[ft="plain"]:focus {{ border-color: {BLUE}; }}
    QPushButton[ft="main"]:disabled, QPushButton[ft="plain"]:disabled {{ background: transparent; border-color: {c['line']}; color: {c['disabled']}; }}
    QPushButton[ft="link"] {{ background: transparent; border: none; padding: 3px 2px; color: {c['link']}; font-weight: 600; text-align: left; }}
    QPushButton[ft="link"]:hover, QPushButton[ft="link"]:focus {{ text-decoration: underline; }}
    QPushButton[ft="link"]:disabled {{ color: {c['disabled']}; }}
    QListView {{ background: transparent; border: none; }}
    """


def draw_shape(painter, rect, shapes, dashed=None):
    """Desenha em rect as áreas e linhas [(pontos, fechada)], na proporção do terreno."""
    pts = [p for ring, _closed in shapes for p in ring]
    if not pts:
        return
    k = math.cos(math.radians(sum(p[1] for p in pts) / len(pts)))
    xs, ys = [p[0] * k for p in pts], [p[1] for p in pts]
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    scale = min(rect.width() / w if w else 1e12, rect.height() / h if h else 1e12)
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    mid = rect.center()
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    for ring, closed in shapes:
        poly = QPolygonF([QPointF(mid.x() + (p[0] * k - cx) * scale, mid.y() - (p[1] - cy) * scale) for p in ring])
        pen = QPen(QColor(dashed or (BLUE if closed else AMBER)), 1.6)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        if dashed:
            pen.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(pen)
        if closed:
            fill = QColor(BLUE)
            fill.setAlpha(0 if dashed else 45)
            painter.setBrush(fill)
            painter.drawPolygon(poly)
        else:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPolyline(poly)
    painter.restore()


class Thumb(QWidget):
    """Miniatura do que está selecionado; sem nada, um contorno tracejado."""

    EMPTY = [([(0.0, 0.0), (0.9, -0.1), (1.0, -0.75), (0.12, -0.85)], True)]

    def __init__(self, w=64, h=52):
        super().__init__()
        self.setFixedSize(w, h)
        self.shapes = []

    def set_shapes(self, shapes):
        self.shapes = shapes
        self.update()

    def paintEvent(self, _e):  # noqa: N802
        p = QPainter(self)
        r = QRectF(self.rect()).adjusted(4, 4, -4, -4)
        if self.shapes:
            draw_shape(p, r, self.shapes)
        else:
            draw_shape(p, r, self.EMPTY, dashed=colors(QApplication.palette())["muted"])
        p.end()


class MissionDelegate(QStyledItemDelegate):
    """Miniatura, nome, a linha com área e baterias, e o Abrir."""

    opened = pyqtSignal(object)

    def sizeHint(self, option, _index):  # noqa: N802
        return QSize(160, option.fontMetrics.height() * 2 + 18)

    def _open_rect(self, option):
        font = QFont(option.font)
        font.setBold(True)
        w = option.fontMetrics.horizontalAdvance(t("Abrir")) + 22
        return QRect(option.rect.right() - w, option.rect.top(), w, option.rect.height())

    def paint(self, painter, option, index):
        m = index.data(MISSION_ROLE)
        # A paleta do option vem alterada pela folha de estilo da lista: vale a do programa.
        theme = QApplication.palette()
        c = colors(theme)
        r = option.rect
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        painter.save()
        if selected:
            back = QColor(BLUE)
            back.setAlpha(38)
            painter.fillRect(r, back)
        painter.setPen(QColor(c["line"]))
        painter.drawLine(r.bottomLeft(), r.bottomRight())
        if option.state & QStyle.StateFlag.State_HasFocus:
            painter.setPen(QColor(BLUE))
            painter.drawRect(r.adjusted(0, 0, -1, -1))
        draw_shape(painter, QRectF(r.left() + 6, r.top() + 8, 40, r.height() - 16), m["shapes"])
        op = self._open_rect(option)
        text = QRect(r.left() + 56, r.top() + 7, op.left() - r.left() - 62, option.fontMetrics.height())
        bold = QFont(option.font)
        bold.setBold(True)
        painter.setFont(bold)
        painter.setPen(theme.color(QPalette.ColorRole.WindowText))
        painter.drawText(text, Qt.AlignmentFlag.AlignVCenter, painter.fontMetrics().elidedText(m["name"], Qt.TextElideMode.ElideRight, text.width()))
        painter.setPen(QColor(c["link"]))
        painter.drawText(op, Qt.AlignmentFlag.AlignCenter, t("Abrir"))
        painter.setFont(option.font)
        painter.setPen(QColor(c["muted"]))
        text.translate(0, option.fontMetrics.height() + 3)
        painter.drawText(text, Qt.AlignmentFlag.AlignVCenter, option.fontMetrics.elidedText(m["line"], Qt.TextElideMode.ElideRight, text.width()))
        painter.restore()

    def editorEvent(self, event, _model, option, index):  # noqa: N802
        if event.type() == QEvent.Type.MouseButtonRelease and event.button() == Qt.MouseButton.LeftButton and self._open_rect(option).contains(event.pos()):
            self.opened.emit(index.data(MISSION_ROLE))
            return True
        return False
