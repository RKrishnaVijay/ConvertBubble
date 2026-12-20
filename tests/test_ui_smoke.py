"""Build the widgets on an invisible screen and poke them. No window appears."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402

QtCore = pytest.importorskip("PySide6.QtCore")
from PySide6.QtCore import QPoint, QPointF, QRect, QSettings, Qt  # noqa: E402
from PySide6.QtGui import QKeyEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from convertbubble.menu import MenuItem  # noqa: E402

ITEMS = [MenuItem("txt", "TXT"), MenuItem("png", "Long image", "PNG", lossy=True),
         MenuItem("split", "Split PDF", "PDF")]


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def menu(app):
    from convertbubble.ui.radial_menu import RadialMenu
    m = RadialMenu(ITEMS, QPoint(30, 500), QRect(0, 0, 1920, 1080), "PDF")
    m.picked = []
    m.chosen.connect(m.picked.append)
    return m


def test_ring_moves_fully_on_screen(menu):
    assert menu.centre_global.x() > 150             # moved in from the edge to fit
    assert menu.target - menu.bubble == menu.centre_global - QPointF(30, 500)
    assert menu.width() < 1920                      # small window, not the whole screen


def test_menu_hover_by_angle(menu):
    centre = menu.target
    assert menu._index_at(centre + QPointF(0, -100)) == 0    # top
    assert menu._index_at(centre + QPointF(90, 60)) == 1     # lower right
    assert menu._index_at(centre + QPointF(-90, 60)) == 2    # lower left
    assert menu._index_at(centre) is None                    # centre disc


def test_open_animation_settles_and_dismiss_closes(app, menu):
    menu.clock.restart()
    while menu.timer.isActive() and menu.clock.elapsed() < 2000:
        app.processEvents()
        menu._tick()
    assert menu.t == pytest.approx(1.0)
    menu.dismiss()
    assert menu.closing


def test_menu_keyboard(menu):
    key = lambda k: menu.keyPressEvent(QKeyEvent(QKeyEvent.KeyPress, k, Qt.NoModifier))
    key(Qt.Key_Down)
    key(Qt.Key_Down)
    key(Qt.Key_Return)
    assert menu.picked == ["png"]


def test_menu_paints(menu):
    assert not menu.grab().isNull()


def test_bubble_builds_and_snaps(app, tmp_path):
    # Keep the test's saved position out of the real %APPDATA%.
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path))
    from convertbubble.ui.bubble import SIZE, Bubble
    b = Bubble()
    area = b.screen().availableGeometry()
    assert b.x() in (area.left() + 6, area.left() + area.width() - SIZE - 6)
    assert not b.grab().isNull()


def test_default_output_dir_is_documents_convertbubble(app, tmp_path):
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path))
    from convertbubble.ui.bubble import Bubble
    b = Bubble()
    b.settings.remove("output_dir")
    assert b.output_dir().name == "ConvertBubble"
    b.settings.setValue("output_dir", str(tmp_path / "Mine"))
    assert b.output_dir() == tmp_path / "Mine"


def test_greyed_item_cannot_be_chosen(app):
    from convertbubble.ui.radial_menu import RadialMenu
    m = RadialMenu([MenuItem("pdf", "PDF", enabled=False, note="Install LibreOffice to enable"),
                    MenuItem("odt", "ODT")], QPoint(30, 500), QRect(0, 0, 1920, 1080))
    picked = []
    m.chosen.connect(picked.append)
    m._pick(0)
    assert picked == [] and not m.closing
    m._pick(1)
    assert picked == ["odt"]


def test_category_opens_second_ring_and_back_returns(app):
    from convertbubble.ui.radial_menu import RadialMenu
    images = MenuItem("cat:Images", "Images", children=[MenuItem("jpg", "JPG"), MenuItem("webp", "WEBP")])
    m = RadialMenu([images, MenuItem("txt", "TXT")], QPoint(30, 500), QRect(0, 0, 1920, 1080), "PDF")
    m._pick(0)
    assert [i.id for i in m.items] == ["jpg", "webp"] and m.title == "Images"
    assert not m.grab().isNull()
    m.back()
    assert [i.id for i in m.items] == ["cat:Images", "txt"] and m.title == "PDF"
    m.back()
    assert m.closing                 # back from the top level closes
