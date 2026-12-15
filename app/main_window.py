"""
Main Window for PixelTech Scanner.
Implements the professional sidebar navigation and integrates all 8 main sections.
"""

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QFrame,
    QLabel, QPushButton, QStackedWidget, QStatusBar, QMessageBox
)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QIcon

from app.pages.dashboard_page import DashboardPage
from app.pages.import_page import ImportPage
from app.pages.update_page import UpdatePage
from app.pages.tracked_products_page import TrackedProductsPage
from app.pages.category_rules_page import CategoryRulesPage
from app.pages.review_queue_page import ReviewQueuePage
from app.pages.history_reports_page import HistoryReportsPage
from app.pages.settings_page import SettingsPage


class MainWindow(QMainWindow):
    """Primary application window containing sidebar navigation and 8 workspace pages."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("PixelTech Scanner — Supplier & Store Management")
        self.resize(1280, 820)
        self.setMinimumSize(1024, 680)

        self.nav_buttons = []
        self.init_ui()

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        root_layout = QHBoxLayout(central_widget)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # 1. Sidebar Navigation Frame
        sidebar = QFrame()
        sidebar.setObjectName("sidebarFrame")
        s_layout = QVBoxLayout(sidebar)
        s_layout.setContentsMargins(12, 16, 12, 16)
        s_layout.setSpacing(6)

        # Brand header
        brand_title = QLabel("PIXELTECH")
        brand_title.setObjectName("brandTitle")
        brand_sub = QLabel("SCANNER & STORE MANAGER")
        brand_sub.setObjectName("brandSubtitle")
        s_layout.addWidget(brand_title)
        s_layout.addWidget(brand_sub)

        # Navigation items
        nav_items = [
            ("📊 Dashboard", 0),
            ("📥 Import Products", 1),
            ("⚡ Update Products", 2),
            ("📦 Tracked Products", 3),
            ("🏷️ Category & Pricing", 4),
            ("⚠️ Review Queue", 5),
            ("📜 History & Reports", 6),
            ("⚙️ Settings", 7)
        ]

        for text, index in nav_items:
            btn = QPushButton(text)
            btn.setProperty("class", "navBtn")
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked, idx=index: self.switch_page(idx))
            self.nav_buttons.append(btn)
            s_layout.addWidget(btn)

        s_layout.addStretch()

        # Footer info in sidebar
        ver_lbl = QLabel("v1.0.0 Production\nYourBrand Integration")
        ver_lbl.setStyleSheet("color: #64748B; font-size: 11px;")
        s_layout.addWidget(ver_lbl)

        root_layout.addWidget(sidebar)

        # 2. Main Stacked Pages
        self.stack = QStackedWidget()
        self.dashboard_page = DashboardPage()
        self.import_page = ImportPage()
        self.update_page = UpdatePage()
        self.tracked_page = TrackedProductsPage()
        self.rules_page = CategoryRulesPage()
        self.review_page = ReviewQueuePage()
        self.reports_page = HistoryReportsPage()
        self.settings_page = SettingsPage()

        self.stack.addWidget(self.dashboard_page)
        self.stack.addWidget(self.import_page)
        self.stack.addWidget(self.update_page)
        self.stack.addWidget(self.tracked_page)
        self.stack.addWidget(self.rules_page)
        self.stack.addWidget(self.review_page)
        self.stack.addWidget(self.reports_page)
        self.stack.addWidget(self.settings_page)

        root_layout.addWidget(self.stack, 1)

        # 3. Status Bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready. All systems operational.")

        # Default to Dashboard
        self.switch_page(0)

    def switch_page(self, index: int):
        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self.nav_buttons):
            btn.setChecked(i == index)

        # Refresh page data when switching to it
        if index == 0:
            self.dashboard_page.refresh_data()
        elif index == 3:
            self.tracked_page.load_products()
        elif index == 4:
            self.rules_page.load_rules()
        elif index == 5:
            self.review_page.load_queue()
        elif index == 6:
            self.reports_page.load_history()
