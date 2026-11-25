"""
Comprehensive QA and Automated Tests for PixelTech Scanner Personal Edition.
Verifies multi-resolution layouts (1366x768, 1440x900, 1920x1080),
collapsible sidebar behavior, path resolution, supplier diagnostics, and notifications.
"""

import sys
import pytest
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QSize

from app.main_window import MainWindow
from app.widgets.top_bar import TopBar
from app.widgets.badge import StatusBadge
from app.pages.supplier_page import SupplierPage
from app.pages.notifications_page import NotificationsPage
from core.path_manager import paths


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_status_badge_states(qapp):
    badge = StatusBadge(state="in_stock")
    assert "In Stock" in badge.text_label.text()
    assert not badge.icon_label.pixmap().isNull()

    badge.set_state("out_of_stock")
    assert "Out of Stock" in badge.text_label.text()

    badge.set_state("change_detected", "Modified")
    assert badge.text_label.text() == "Modified"


def test_path_manager_resolution():
    assert paths.data_dir is not None
    assert paths.db_path.name == "scanner.db"
    assert paths.backups_dir.name == "backups"
    assert paths.exports_dir.name == "exports"
    assert paths.logs_dir.name == "logs"


def test_main_window_sidebar_toggle(qapp):
    win = MainWindow()
    assert win.sidebar.width() == 240
    assert win.sidebar_expanded is True

    # Collapse sidebar
    win.toggle_sidebar()
    assert win.sidebar.width() == 68
    assert win.sidebar_expanded is False
    assert win.brand_title.text() == "PT"

    # Expand sidebar back
    win.toggle_sidebar()
    assert win.sidebar.width() == 240
    assert win.sidebar_expanded is True
    assert win.brand_title.text() == "PIXELTECH"


def test_main_window_all_10_pages_instantiation(qapp):
    win = MainWindow()
    assert win.stack.count() == 10

    # Switch through every page and verify no crash or exception
    for i in range(10):
        win.switch_page(i)
        assert win.stack.currentIndex() == i
        title, subtitle, _ = win.PAGE_METADATA[i]
        assert win.top_bar.page_title.text() == title


def test_supplier_page_structure(qapp):
    page = SupplierPage()
    assert page.card_suppliera.name == "SupplierA"
    assert "suppliera.example" in page.card_suppliera.base_url
    assert page.card_supplierb.name == "SupplierB"
    assert "supplierb.example" in page.card_supplierb.base_url


def test_notifications_page_structure_and_filter(qapp):
    page = NotificationsPage()
    assert page.table.columnCount() == 7
    page.search_edit.setText("non_existent_query_xyz")
    page.apply_filter()
    assert page.table.rowCount() == 0

    page.search_edit.setText("")
    page.apply_filter()
    assert page.table.rowCount() == len(page.operations)


@pytest.mark.parametrize("width,height", [
    (1366, 768),   # Standard HD Laptop
    (1440, 900),   # 16:10 Laptop
    (1920, 1080),  # Full HD Monitor
])
def test_multi_resolution_layout_stability(qapp, width, height):
    win = MainWindow()
    win.resize(width, height)
    qapp.processEvents()

    assert win.width() == width
    assert win.height() == height
    assert win.centralWidget().width() > 0
    assert win.sidebar.width() in (240, 68)
    assert win.stack.width() > 500
