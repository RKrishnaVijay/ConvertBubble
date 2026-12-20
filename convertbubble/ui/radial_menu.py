"""The radial menu: a ring of dark segments around a black centre disc.

Two levels: the first ring shows categories (Images, Documents, PDF tools);
picking one crossfades to a second ring with its formats. The centre disc
goes back a level. Greyed segments need an engine that isn't installed;
hovering one shows the hint in the centre. An amber dot marks a lossy
conversion.

Two windows, for smooth animation:
  - a small window just big enough for the ring, redrawn every frame;
  - a full-screen dimmed backdrop, drawn once, that catches clicks outside.
Redrawing a whole translucent screen 60 times a second is what makes
animations stutter, so only the small window is animated.

Animations are time-based (they look the same at any frame rate):
  - open:  the ring grows out of the bubble, spins into place and fades in
  - level: the old ring expands and fades while the new one spins in
  - hover: the segment under the mouse changes colour and pops outwards
  - close: the ring shrinks back into the bubble and fades out
"""
import math

from PySide6.QtCore import QEasingCurve, QElapsedTimer, QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from .geometry import RING_SPAN, fit_center, mid_angle, ring_start, segment_at, segments
from .style import DIM, PURPLE

R_CENTER = 52           # black centre disc
R_IN, R_OUT = 62, 150   # segments sit between these radii
POP = 14                # how far a hovered segment grows outwards
OPEN_MS, CLOSE_MS, FADE_MS = 320, 190, 200
HOVER_MS = 70           # hover colour/pop: time to get ~63% of the way there
FRAME_MS = 8            # ask for frames often; the screen's refresh paces them

SEGMENT = QColor(20, 20, 22, 245)
SEGMENT_OFF = QColor(48, 48, 52, 245)     # needs a missing engine
HOVER_OFF = QColor(88, 88, 94)
CENTRE = QColor(8, 8, 10)
INNER_RING = QColor(205, 205, 210)
SEPARATOR = QColor(255, 255, 255, 230)
SUBTITLE = QColor(165, 165, 170)
TEXT_OFF = QColor(140, 140, 146)
LOSSY_DOT = QColor(255, 179, 64)


class _Backdrop(QWidget):
    """Full-screen, lightly dimmed, painted once. A click on it closes the menu."""

    def __init__(self, screen_rect, on_click):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint |
                         Qt.WindowStaysOnTopHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setGeometry(screen_rect)
        self.on_click = on_click

    def paintEvent(self, event):
        QPainter(self).fillRect(self.rect(), DIM)

    def mouseReleaseEvent(self, event):
        self.on_click()


class RadialMenu(QWidget):
    chosen = Signal(str)  # emits the item id
    closed = Signal()     # the close animation has finished

    def __init__(self, items, origin, screen_rect, title="", subtitle=""):
        """items: [MenuItem]. origin: bubble centre, global coords."""
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint |
                         Qt.WindowStaysOnTopHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setMouseTracking(True)

        # Where the ring ends up: moved in from the bubble so it fits on screen.
        a = screen_rect
        reach = R_OUT + POP + 8
        cx, cy = fit_center(origin.x(), origin.y(), reach, (a.x(), a.y(), a.width(), a.height()))
        self.centre_global = QPointF(cx, cy)

        # The window only covers the path from the bubble to that spot.
        pad = reach + 12   # room for the small overshoot when opening
        box = QRect(int(min(origin.x(), cx) - pad), int(min(origin.y(), cy) - pad),
                    int(abs(origin.x() - cx) + 2 * pad), int(abs(origin.y() - cy) + 2 * pad))
        self.setGeometry(box)
        self.bubble = QPointF(origin - box.topLeft())          # local coords
        self.target = QPointF(cx - box.x(), cy - box.y())

        self.backdrop = _Backdrop(screen_rect, self.dismiss)
        self.backdrop.setWindowOpacity(0.0)
        self.backdrop.show()

        self.stack = []             # outer levels, for going back
        self.old = None             # the ring fading out after a level change
        self.first_open = True
        self.closing = False
        self.was_active = False
        self.clock = QElapsedTimer()       # time since this animation started
        self.frame_clock = QElapsedTimer()  # time since the last frame
        self.frame_clock.start()
        self.ease_open = QEasingCurve(QEasingCurve.OutBack)
        self.ease_open.setOvershoot(1.1)    # a gentle overshoot
        self.ease_close = QEasingCurve(QEasingCurve.InCubic)
        self.ease_fade = QEasingCurve(QEasingCurve.OutCubic)
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)   # Windows' default timer is jittery
        self.timer.timeout.connect(self._tick)
        self._show_level(items, title, subtitle, self.bubble)

    def _show_level(self, items, title, subtitle, grow_from):
        """Put a ring of items on screen and animate it in."""
        if not self.first_open:   # keep the outgoing ring for the crossfade
            self.old = (self.items, list(self.pop), self.start)
        self.items, self.n = items, len(items)
        self.title, self.subtitle = title, subtitle
        self.start = ring_start(self.n)
        self.hover = None
        self.pop = [0.0] * self.n   # 0..1 per segment, eased towards hover
        self.t = 0.0                # 0 = folded up, 1 = fully open
        self.grow_from = grow_from
        self.clock.restart()
        self._wake()

    # --- animation ---------------------------------------------------------
    def _tick(self):
        dt = self.frame_clock.restart()
        ms = self.clock.elapsed()
        k = min(ms / (CLOSE_MS if self.closing else OPEN_MS), 1.0)
        if self.closing:
            self.t = 1.0 - self.ease_close.valueForProgress(k)
        else:
            self.t = self.ease_open.valueForProgress(k)
            if k >= 1.0:
                self.first_open = False
        if self.first_open or self.closing:
            self.backdrop.setWindowOpacity(max(0.0, min(self.t, 1.0)))
        busy = k < 1.0
        if self.old and ms >= FADE_MS:
            self.old = None

        # Hover: move towards the goal by a fraction that depends on elapsed
        # time, so it is equally smooth at 60 Hz and 144 Hz.
        step = 1.0 - math.exp(-dt / HOVER_MS)
        for i in range(self.n):
            goal = 1.0 if i == self.hover else 0.0
            self.pop[i] += (goal - self.pop[i]) * step
            if abs(goal - self.pop[i]) < 0.005:
                self.pop[i] = goal
            else:
                busy = True

        self.update()
        if self.closing and k >= 1.0:
            self.timer.stop()
            self.close()
        elif not busy and not self.old:
            self.timer.stop()   # nothing moving: stop redrawing

    def _wake(self):
        if not self.timer.isActive():
            self.frame_clock.restart()
            self.timer.start(FRAME_MS)

    def dismiss(self):
        """Animate back into the bubble, then close."""
        if not self.closing:
            self.closing = True
            self.old = None
            self.grow_from = self.bubble
            self.clock.restart()
            self._wake()

    def back(self):
        """Go up one level, or close if already at the top."""
        if self.stack:
            self._show_level(*self.stack.pop(), self.target)
        else:
            self.dismiss()

    # --- input -------------------------------------------------------------
    def _index_at(self, pos) -> int | None:
        d = QPointF(pos) - self.target
        return segment_at(d.x(), d.y(), self.n, self.start, RING_SPAN, R_IN, R_OUT + POP)

    def _in_centre(self, pos) -> bool:
        d = QPointF(pos) - self.target
        return math.hypot(d.x(), d.y()) < R_IN

    def mouseMoveEvent(self, event):
        if not self.closing:
            self._set_hover(self._index_at(event.position()))

    def leaveEvent(self, event):
        self._set_hover(None)

    def mouseReleaseEvent(self, event):
        if self.closing or event.button() != Qt.LeftButton:
            return
        pos = event.position()
        i = self._index_at(pos)
        if i is not None:
            self._pick(i)
        elif self._in_centre(pos):
            self.back()
        else:
            self.dismiss()  # a click outside the ring closes

    def keyPressEvent(self, event):
        key = event.key()
        if self.closing:
            return
        if key in (Qt.Key_Escape, Qt.Key_Backspace):
            self.back()
        elif key in (Qt.Key_Down, Qt.Key_Right, Qt.Key_Tab):
            self._set_hover(0 if self.hover is None else (self.hover + 1) % self.n)
        elif key in (Qt.Key_Up, Qt.Key_Left):
            self._set_hover(self.n - 1 if self.hover is None else (self.hover - 1) % self.n)
        elif key in (Qt.Key_Return, Qt.Key_Enter) and self.hover is not None:
            self._pick(self.hover)

    def changeEvent(self, event):
        # Close if the user clicks into another app (e.g. on another monitor).
        if event.type() == event.Type.ActivationChange:
            if self.isActiveWindow():
                self.was_active = True
            elif self.was_active and not self.backdrop.isActiveWindow():
                self.dismiss()

    def closeEvent(self, event):
        self.backdrop.close()
        self.closed.emit()
        super().closeEvent(event)

    def _pick(self, i):
        item = self.items[i]
        if item.children:                      # a category: open its ring
            self.stack.append((self.items, self.title, self.subtitle))
            self._show_level(item.children, item.label, "‹ Back", self.target)
        elif item.enabled:                     # greyed items can't be chosen
            self.chosen.emit(item.id)
            self.dismiss()

    def _set_hover(self, i):
        if i != self.hover:
            self.hover = i
            self._wake()

    # --- drawing -----------------------------------------------------------
    def paintEvent(self, event):
        t = self.t
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.translate(self.grow_from + (self.target - self.grow_from) * min(t, 1.0))

        # The outgoing ring (after picking a category) expands and fades away.
        if self.old:
            f = self.ease_fade.valueForProgress(min(self.clock.elapsed() / FADE_MS, 1.0))
            p.save()
            p.setOpacity(1.0 - f)
            p.scale(1.0 + 0.15 * f, 1.0 + 0.15 * f)
            items, pop, start = self.old
            _draw_ring(p, items, pop, start)
            p.restore()

        # The current ring grows from 40% and spins 40 degrees into place.
        p.save()
        p.setOpacity(max(0.0, min(t, 1.0)))
        scale = 0.4 + 0.6 * t
        p.scale(scale, scale)
        _draw_ring(p, self.items, self.pop, self.start + (1.0 - t) * 40)
        p.restore()

        # Centre (drawn at full size so it stands in for the bubble).
        p.setOpacity(max(0.0, min(t, 1.0)) if (self.first_open or self.closing) else 1.0)
        centre_scale = 0.55 + 0.45 * min(t, 1.0)
        p.scale(centre_scale, centre_scale)
        hovered = self.items[self.hover] if self.hover is not None else None
        _draw_centre(p, hovered, self.title, self.subtitle)


def _draw_ring(p, items, pop, start):
    """Segments, separators, hovered segments, labels and lossy dots around (0, 0)."""
    n = len(items)
    pieces = segments(n, start, RING_SPAN)

    # 1. Resting segments.
    for i, (a0, sweep) in enumerate(pieces):
        if pop[i] == 0:
            p.fillPath(_ring_piece(R_IN, R_OUT, a0, sweep),
                       SEGMENT if items[i].enabled else SEGMENT_OFF)

    # 2. Thin white lines between segments.
    if n > 1:
        p.setPen(QPen(SEPARATOR, 2.5))
        for a0, _ in pieces:
            p.drawLine(_polar(R_IN, a0), _polar(R_OUT, a0))

    # 3. Hovered (or just un-hovered) segments on top, coloured and popped out.
    for i, (a0, sweep) in enumerate(pieces):
        if pop[i] > 0:
            on = items[i].enabled
            path = _ring_piece(R_IN, R_OUT + POP * pop[i], a0, sweep)
            p.fillPath(path, _mix(SEGMENT if on else SEGMENT_OFF,
                                  PURPLE if on else HOVER_OFF, pop[i]))
            p.strokePath(path, QPen(SEPARATOR, 2.5))

    # 4. Labels (kept upright) and lossy dots.
    for i, item in enumerate(items):
        angle = mid_angle(i, n, start, RING_SPAN)
        rad = math.radians(angle)
        r = (R_IN + R_OUT) / 2 + 4 + POP * pop[i] / 2
        chord = 2 * r * math.sin(math.pi / n) if n > 1 else 120
        width = max(48, min(96, chord - 10))
        _draw_label(p, QPointF(r * math.cos(rad), -r * math.sin(rad)), width,
                    item.label, item.subtitle,
                    colour=QColor("white") if item.enabled else TEXT_OFF)
        if item.lossy and item.enabled:
            p.setPen(Qt.NoPen)
            p.setBrush(LOSSY_DOT)
            p.drawEllipse(_polar(R_OUT - 10 + POP * pop[i], angle), 3.5, 3.5)


def _draw_centre(p, hovered, title, subtitle):
    """Light grey ring and black disc. Shows the hovered item's note, else the title."""
    p.setPen(QPen(INNER_RING, R_IN - R_CENTER))
    p.setBrush(Qt.NoBrush)
    p.drawEllipse(QPointF(0, 0), (R_IN + R_CENTER) / 2, (R_IN + R_CENTER) / 2)
    p.setPen(Qt.NoPen)
    p.setBrush(CENTRE)
    p.drawEllipse(QPointF(0, 0), R_CENTER, R_CENTER)
    if hovered and hovered.note:
        _draw_label(p, QPointF(0, 0), 2 * R_CENTER - 18, hovered.label, hovered.note, size=13)
    else:
        _draw_label(p, QPointF(0, 0), 2 * R_CENTER - 16, title, subtitle, size=17)


def _polar(r, deg) -> QPointF:
    rad = math.radians(deg)
    return QPointF(r * math.cos(rad), -r * math.sin(rad))  # screen y points down


def _ring_piece(r_in, r_out, a0, sweep) -> QPainterPath:
    """Outline of one ring segment around (0, 0): outer arc forward, inner arc back."""
    outer = QRectF(-r_out, -r_out, 2 * r_out, 2 * r_out)
    inner = QRectF(-r_in, -r_in, 2 * r_in, 2 * r_in)
    path = QPainterPath()
    path.arcMoveTo(outer, a0)
    path.arcTo(outer, a0, sweep)
    path.arcTo(inner, a0 + sweep, -sweep)
    path.closeSubpath()
    return path


def _mix(a: QColor, b: QColor, k: float) -> QColor:
    """Blend colour a towards b by k (0..1)."""
    return QColor(*(round(x + (y - x) * k) for x, y in
                    zip(a.getRgb(), b.getRgb())))


def _draw_label(p, centre, width, text, sub="", size=13, colour=None):
    """Bold text (wrapped), with optional small grey wrapped lines under it."""
    bold = QFont(p.font())
    bold.setPixelSize(size)
    bold.setBold(True)
    small = QFont(p.font())
    small.setPixelSize(10)
    flags = Qt.AlignHCenter | Qt.TextWordWrap
    main_h = QFontMetrics(bold).boundingRect(0, 0, int(width), 200, flags, text).height()
    sub_h = QFontMetrics(small).boundingRect(0, 0, int(width), 200, flags, sub).height() if sub else 0
    top = centre.y() - (main_h + sub_h) / 2
    left = centre.x() - width / 2

    p.setPen(colour or QColor("white"))
    p.setFont(bold)
    p.drawText(QRectF(left, top, width, main_h), flags, text)
    if sub:
        p.setPen(SUBTITLE)
        p.setFont(small)
        p.drawText(QRectF(left, top + main_h, width, sub_h), flags, sub)
