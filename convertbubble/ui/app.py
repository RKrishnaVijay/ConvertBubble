"""Start the app: python -m convertbubble"""
import sys

from PySide6.QtWidgets import QApplication

from .bubble import Bubble


def main():
    if "--self-test" in sys.argv:   # check a built exe without opening any window
        from ..selftest import run
        i = sys.argv.index("--self-test")
        sys.exit(run(sys.argv[i + 1] if i + 1 < len(sys.argv) else "selftest.json"))

    app = QApplication(sys.argv)
    app.setApplicationName("ConvertBubble")
    app.setQuitOnLastWindowClosed(False)   # only "Quit" in the right-click menu exits
    bubble = Bubble()
    app.aboutToQuit.connect(bubble.wait_for_job)
    bubble.show()
    sys.exit(app.exec())
