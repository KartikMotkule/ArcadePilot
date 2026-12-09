from __future__ import annotations

import cv2
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QImage, QPixmap
from PySide6.QtWidgets import QFrame, QLabel, QSizePolicy, QVBoxLayout, QWidget


def card(title: str | None = None) -> tuple[QFrame, QVBoxLayout]:
    f = QFrame()
    f.setObjectName("card")
    lay = QVBoxLayout(f)
    lay.setContentsMargins(14, 12, 14, 12)
    if title:
        t = QLabel(title)
        t.setObjectName("muted")
        lay.addWidget(t)
    return f, lay


def label(text: str = "", name: str | None = None, wrap: bool = True) -> QLabel:
    lb = QLabel(text)
    if name:
        lb.setObjectName(name)
    lb.setWordWrap(wrap)
    lb.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return lb


def to_pixmap(img: np.ndarray) -> QPixmap:
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    h, w, ch = rgb.shape
    qi = QImage(rgb.data, w, h, ch * w, QImage.Format_RGB888).copy()
    return QPixmap.fromImage(qi)


class PreviewLabel(QLabel):
    def __init__(self, min_h: int = 220):
        super().__init__("No capture yet")
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumHeight(min_h)
        # Ignored policy stops the pixmap from driving the label's size (endless growth loop)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.setStyleSheet("border:1px dashed #556; border-radius:6px;")
        self._pm: QPixmap | None = None

    def set_image(self, img: np.ndarray) -> None:
        self._pm = to_pixmap(img)
        self._rescale()

    def _rescale(self) -> None:
        if self._pm:
            self.setPixmap(self._pm.scaled(self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._rescale()


def copy_text(text: str) -> None:
    QGuiApplication.clipboard().setText(text)


class Page(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("page")

    def refresh(self) -> None:  # called when page is shown / data changes
        pass
