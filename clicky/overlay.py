"""PyQt6 click-through overlay with animated ring pointer and caption bar."""
from __future__ import annotations
import time
import logging

log = logging.getLogger(__name__)

try:
    from PyQt6.QtWidgets import QWidget, QApplication
    from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QRect, QPoint
    from PyQt6.QtGui import QPainter, QColor, QPen, QFont, QFontMetrics, QCursor
    _QT_OK = True
except ImportError:
    _QT_OK = False
    QWidget = object


if _QT_OK:
    class Overlay(QWidget):
        point_requested = pyqtSignal(float, float, str, str)
        caption_requested = pyqtSignal(str)
        clear_requested = pyqtSignal()

        def __init__(self, overlay_seconds: float = 6.0):
            super().__init__()
            self._overlay_seconds = overlay_seconds
            self._ring_x = self._ring_y = 0.5
            self._target_x = self._target_y = 0.5
            self._label = self._caption = ""
            self._show_ring = False
            self._hide_at = 0.0
            self._pulse = 0.0

            flags = (Qt.WindowType.FramelessWindowHint |
                     Qt.WindowType.WindowStaysOnTopHint |
                     Qt.WindowType.Tool |
                     Qt.WindowType.WindowTransparentForInput)
            self.setWindowFlags(flags)
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

            screen = QApplication.primaryScreen()
            if screen:
                self.setGeometry(screen.geometry())

            self._timer = QTimer(self)
            self._timer.setInterval(16)
            self._timer.timeout.connect(self._tick)
            self._timer.start()

            self.point_requested.connect(self._on_point)
            self.caption_requested.connect(self._on_caption)
            self.clear_requested.connect(self._on_clear)
            self.show()

        def _on_point(self, fx, fy, label, caption):
            cur = QCursor.pos()
            g = self.geometry()
            self._ring_x = (cur.x() - g.x()) / max(g.width(), 1)
            self._ring_y = (cur.y() - g.y()) / max(g.height(), 1)
            self._target_x, self._target_y = fx, fy
            self._label, self._caption = label, caption
            self._show_ring = True
            self._hide_at = time.monotonic() + self._overlay_seconds
            self.update()

        def _on_caption(self, text):
            self._caption = text
            self._show_ring = False
            self._hide_at = time.monotonic() + self._overlay_seconds
            self.update()

        def _on_clear(self):
            self._show_ring = False
            self._caption = ""
            self.update()

        def _tick(self):
            if time.monotonic() > self._hide_at > 0:
                self._on_clear()
                return
            if self._show_ring:
                a = 0.16
                self._ring_x += (self._target_x - self._ring_x) * a
                self._ring_y += (self._target_y - self._ring_y) * a
                self._pulse = (self._pulse + 0.08) % 6.2832
                self.update()

        def paintEvent(self, _):
            if not self._show_ring and not self._caption:
                return
            import math
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            w, h = self.width(), self.height()

            if self._show_ring:
                cx, cy = int(self._ring_x * w), int(self._ring_y * h)
                r = int(22 + 4 * math.sin(self._pulse))
                p.setPen(QPen(QColor(255, 255, 255, 120), 6))
                p.drawEllipse(QPoint(cx, cy), r + 4, r + 4)
                p.setPen(QPen(QColor(220, 30, 30, 230), 3))
                p.drawEllipse(QPoint(cx, cy), r, r)
                if self._label:
                    font = QFont("Segoe UI", 11, QFont.Weight.Bold)
                    p.setFont(font)
                    fm = QFontMetrics(font)
                    tw, th, pad = fm.horizontalAdvance(self._label), fm.height(), 8
                    pill = QRect(cx + r + 6, cy - th // 2 - pad, tw + pad * 2, th + pad * 2)
                    p.setBrush(QColor(30, 30, 30, 200))
                    p.setPen(Qt.PenStyle.NoPen)
                    p.drawRoundedRect(pill, 10, 10)
                    p.setPen(QColor(255, 255, 255))
                    p.drawText(pill, Qt.AlignmentFlag.AlignCenter, self._label)

            if self._caption:
                font = QFont("Segoe UI", 13)
                p.setFont(font)
                fm = QFontMetrics(font)
                pad, bar_h = 16, fm.height() + 32
                bar = QRect(0, h - bar_h, w, bar_h)
                p.setBrush(QColor(10, 10, 10, 210))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawRect(bar)
                p.setPen(QColor(240, 240, 240))
                p.drawText(bar, Qt.AlignmentFlag.AlignCenter, self._caption)
            p.end()
else:
    class Overlay:  # type: ignore
        point_requested = caption_requested = clear_requested = None
        def __init__(self, *a, **kw): pass
