"""The floating bubble: drag it, drop files on it, watch it work."""
import os
import subprocess
from pathlib import Path

from PySide6.QtCore import (QEasingCurve, QElapsedTimer, QPoint, QPointF, QPropertyAnimation, QRectF, QSettings,
                            QStandardPaths, Qt, QTimer)
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QFileDialog, QMenu, QWidget

from .. import engines
from ..menu import build_menu
from .geometry import snap
from .radial_menu import RadialMenu
from .style import DARK, GREEN, PURPLE, RED
from .toast import Toast
from .worker import ConvertJob

SIZE = 56          # bubble diameter in px
MARGIN = 6         # gap between bubble and screen edge
IDLE_OPACITY = 0.6


class Bubble(QWidget):
    def __init__(self):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint |
                         Qt.WindowStaysOnTopHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(SIZE, SIZE)
        self.setAcceptDrops(True)
        self.setWindowOpacity(IDLE_OPACITY)

        # Saved position lives in %APPDATA%\ConvertBubble\ConvertBubble.ini
        self.settings = QSettings(QSettings.IniFormat, QSettings.UserScope,
                                  "ConvertBubble", "ConvertBubble")
        self.state = "idle"          # idle | busy | ok | error
        self.drop_hover = False      # a file is being dragged over us
        self.press_offset = None     # where inside the bubble the mouse went down
        self.dragged = False
        self.job = None
        self.menu = None
        self.last_output = None
        self.toast = Toast()
        self.available = set()
        self.refresh_engines()

        self.spin_angle = 0
        self.spin_clock = QElapsedTimer()       # angle comes from time, not frame count
        self.spin_timer = QTimer(self)
        self.spin_timer.setTimerType(Qt.PreciseTimer)
        self.spin_timer.timeout.connect(self._spin)
        self.reset_timer = QTimer(self)   # back to idle after showing ok/error
        self.reset_timer.setSingleShot(True)
        self.reset_timer.timeout.connect(lambda: self._set_state("idle"))

        self.slide = QPropertyAnimation(self, b"pos", self)
        self.slide.setDuration(260)
        self.slide.setEasingCurve(QEasingCurve.OutCubic)
        self._restore_position()

    # --- position ----------------------------------------------------------
    def _snapped(self, top_left: QPoint) -> QPoint:
        screen = (QGuiApplication.screenAt(top_left + QPoint(SIZE // 2, SIZE // 2))
                  or QGuiApplication.primaryScreen())
        a = screen.availableGeometry()
        x, y = snap(top_left.x(), top_left.y(), SIZE,
                    (a.x(), a.y(), a.width(), a.height()), MARGIN, SIZE)
        return QPoint(x, y)

    def _restore_position(self):
        saved = self.settings.value("pos")
        if not isinstance(saved, QPoint) or not QGuiApplication.screenAt(saved):
            a = QGuiApplication.primaryScreen().availableGeometry()
            saved = QPoint(a.right(), a.center().y())   # default: right edge, middle
        self.move(self._snapped(saved))

    def _snap_and_save(self):
        target = self._snapped(self.pos())
        self.slide.stop()
        self.slide.setStartValue(self.pos())
        self.slide.setEndValue(target)
        self.slide.start()
        self.settings.setValue("pos", target)

    # --- output folder -----------------------------------------------------
    def output_dir(self) -> Path:
        """Where converted files go. Default: the ConvertBubble folder in Documents."""
        saved = self.settings.value("output_dir")
        if saved:
            return Path(saved)
        docs = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)
        return Path(docs) / "ConvertBubble"

    def _open_output_dir(self):
        folder = self.output_dir()
        try:
            folder.mkdir(parents=True, exist_ok=True)
            os.startfile(folder)   # opens it in Explorer
        except OSError:
            self._toast("The output folder can't be opened. Try choosing another one.")

    def _choose_output_dir(self):
        chosen = QFileDialog.getExistingDirectory(None, "Save converted files in",
                                                  str(self.output_dir()))
        if chosen:
            self.settings.setValue("output_dir", chosen)
            self._toast(f"Converted files will go to “{Path(chosen).name}”.")

    def _on_left(self) -> bool:
        screen = self.screen().availableGeometry()
        return self.geometry().center().x() < screen.center().x()

    # --- mouse: drag, click, right-click -----------------------------------
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.press_offset = e.globalPosition().toPoint() - self.pos()
            self.dragged = False
            self.slide.stop()

    def mouseMoveEvent(self, e):
        if self.press_offset is None:
            return
        new_pos = e.globalPosition().toPoint() - self.press_offset
        if self.dragged or (new_pos - self.pos()).manhattanLength() > 4:
            self.dragged = True   # small wobbles still count as a click
            self.move(new_pos)
            self.toast.hide()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton or self.press_offset is None:
            return
        self.press_offset = None
        if self.dragged:
            self._snap_and_save()
        else:
            self._on_click()

    def _on_click(self):
        if self.last_output and self.last_output.exists():
            # Open Explorer with the result selected. Local only, no network.
            subprocess.Popen(f'explorer /select,"{self.last_output}"')
        else:
            self._toast("Drop a file on me to convert it.")

    # --- engines -----------------------------------------------------------
    def refresh_engines(self):
        """Look for installed engines and record yes/no (never paths) in settings."""
        overrides = {k: self.settings.value(f"engine_paths/{k}") for k in engines.LABELS}
        engines.detect(overrides={k: v for k, v in overrides.items() if v})
        self.available = engines.available()
        for engine_id, found in engines.summary().items():
            self.settings.setValue(f"engines/{engine_id}", found)

    def _engines_menu(self, parent):
        sub = parent.addMenu("Engines")
        for engine_id, label in engines.LABELS.items():
            ok = engine_id in self.available
            action = sub.addAction(f"✓  {label}" if ok else f"✗  {label}: {engines.hint(engine_id).lower()}")
            action.setEnabled(False)   # information only
        sub.addSeparator()
        sub.addAction("Check again", self._recheck_engines)

    def _recheck_engines(self):
        self.refresh_engines()
        found = [engines.LABELS[k] for k in engines.LABELS if k in self.available]
        self._toast("Engines found: " + ", ".join(found))

    def contextMenuEvent(self, e):
        menu = QMenu(self)
        menu.addAction("Open converted files", self._open_output_dir)
        menu.addAction("Change output folder…", self._choose_output_dir)
        if self.last_output and self.last_output.exists():
            menu.addAction("Show last result", self._on_click)
        self._engines_menu(menu)
        menu.addSeparator()
        menu.addAction("Quit ConvertBubble", QGuiApplication.quit)
        menu.exec(e.globalPos())

    def enterEvent(self, e):
        self.setWindowOpacity(1.0)

    def leaveEvent(self, e):
        self._update_opacity()

    def _update_opacity(self):
        busy = self.state != "idle" or self.drop_hover
        self.setWindowOpacity(1.0 if busy or self.underMouse() else IDLE_OPACITY)

    # --- drag and drop -----------------------------------------------------
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and all(u.isLocalFile() for u in e.mimeData().urls()):
            e.acceptProposedAction()
            self.drop_hover = True
            self._update_opacity()
            self.update()

    def dragLeaveEvent(self, e):
        self.drop_hover = False
        self._update_opacity()
        self.update()

    def dropEvent(self, e):
        self.drop_hover = False
        paths = [Path(u.toLocalFile()) for u in e.mimeData().urls()]
        e.acceptProposedAction()
        self.update()
        # Open the menu once Windows has finished the drop.
        QTimer.singleShot(0, lambda: self._open_menu(paths))

    def _open_menu(self, paths):
        files = [p for p in paths if p.is_file()]
        if self.state == "busy":
            return self._toast("Still working on the last one. One moment!")
        if not files:
            return self._toast("Please drop files, not folders.")
        items = build_menu(files, self.available)
        if not items:
            if len(files) == 1:
                kind = files[0].suffix.lstrip(".").upper() or "These"
                return self._toast(f"Sorry, {kind} files can't be converted yet.")
            return self._toast("These files have no conversion in common.")

        # Centre of the ring shows what was dropped, e.g. "PDF" or "PDF / 3 files".
        kinds = {p.suffix.lstrip(".").upper() for p in files}
        title = kinds.pop() if len(kinds) == 1 else "FILES"
        count = f"{len(files)} files" if len(files) > 1 else ""

        self.toast.hide()
        self.menu = RadialMenu(items, self.geometry().center(), self.screen().geometry(),
                               title, count)
        self.menu.chosen.connect(lambda choice: self._start(files, choice))
        self.menu.closed.connect(self._update_opacity)   # bubble comes back
        self.setWindowOpacity(0)   # the ring's centre disc stands in for the bubble
        self.menu.show()
        self.menu.raise_()
        self.menu.activateWindow()   # so Escape works straight away

    # --- background conversion ---------------------------------------------
    def _start(self, files, choice):
        self.job = ConvertJob(files, choice, self.output_dir(), self.available)
        self.job.progress.connect(self._on_progress)
        self.job.done.connect(self._on_done)
        self.job.finished.connect(self.job.deleteLater)
        self._set_state("busy")
        self.job.start()

    def _on_progress(self, done, total):
        text = "Converting…" if total == 1 else f"Converting {done + 1} of {total}…"
        self._toast(text, ms=0)

    def _on_done(self, ok, message, output):
        self.job = None
        if output is not None:
            self.last_output = output
            if ok:
                message += f" in “{self.output_dir().name}”.\nClick the bubble to show it."
        self._set_state("ok" if ok else "error")
        self._toast(message, ms=4000 if ok else 7000)
        self.reset_timer.start(2500)

    def wait_for_job(self):
        """Called on quit: let a running conversion finish cleanly."""
        if self.job is not None:
            self.job.wait()

    # --- state and drawing -------------------------------------------------
    def _set_state(self, state):
        self.state = state
        if state == "busy":
            self.spin_clock.start()
            self.spin_timer.start(8)
        else:
            self.spin_timer.stop()
        self._update_opacity()
        self.update()

    def _spin(self):
        self.spin_angle = (-self.spin_clock.elapsed() * 0.4) % 360   # one turn in 0.9 s
        self.update()

    def _toast(self, text, ms=3000):
        self.toast.show_message(text, self.geometry(), self._on_left(), ms)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c, r = QPointF(SIZE / 2, SIZE / 2), SIZE / 2 - 1

        # Body plus three soft white rings, like the iOS AssistiveTouch icon.
        p.setPen(Qt.NoPen)
        p.setBrush(DARK)
        p.drawEllipse(c, r, r)
        for frac, alpha in ((0.62, 50), (0.48, 100), (0.34, 235)):
            p.setBrush(QColor(255, 255, 255, alpha))
            p.drawEllipse(c, r * frac, r * frac)

        # Status ring around the edge.
        edge = QRectF(3, 3, SIZE - 6, SIZE - 6)
        p.setBrush(Qt.NoBrush)
        if self.state == "busy":
            pen = QPen(PURPLE, 3)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.drawArc(edge, int(self.spin_angle * 16), 110 * 16)   # Qt uses 1/16 degrees
        elif self.state in ("ok", "error") or self.drop_hover:
            colour = {"ok": GREEN, "error": RED}.get(self.state, PURPLE)
            p.setPen(QPen(colour, 3))
            p.drawEllipse(edge)
