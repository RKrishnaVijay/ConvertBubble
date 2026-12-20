"""A small dark message box that appears beside the bubble, then fades away."""
from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QWidget

from .style import DARK

MAX_WIDTH, PAD = 260, 12


class Toast(QWidget):
    def __init__(self):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
                         Qt.WindowTransparentForInput | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        f = QFont(self.font())
        f.setPixelSize(13)
        self.setFont(f)
        self.text = ""
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.hide)

    def show_message(self, text, anchor, on_left, ms=4000):
        """Show text beside the anchor rect (the bubble). ms=0 keeps it up."""
        self.text = text
        inner = MAX_WIDTH - 2 * PAD
        box = self.fontMetrics().boundingRect(0, 0, inner, 1000, Qt.TextWordWrap, text)
        self.resize(box.width() + 2 * PAD, box.height() + 2 * PAD)
        x = anchor.right() + 10 if on_left else anchor.left() - 10 - self.width()
        self.move(x, anchor.center().y() - self.height() // 2)
        self.show()
        self.raise_()
        self.update()
        if ms:
            self.timer.start(ms)
        else:
            self.timer.stop()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(DARK)
        p.drawRoundedRect(QRectF(self.rect()), 10, 10)
        p.setPen(QColor("white"))
        p.drawText(self.rect().adjusted(PAD, PAD, -PAD, -PAD), Qt.TextWordWrap, self.text)
