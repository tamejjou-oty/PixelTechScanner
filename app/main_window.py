"""
Main Window for PixelTech Scanner Personal Edition.
Enterprise-grade collapsible sidebar (240px <-> 68px), top navigation bar,
and unified management of all 10 core workspace sections.
"""

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QFrame,
    QLabel, QPushButton, QStackedWidget, QStatusBar, QMessageBox,
    QApplication
)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QKeySequence, QShortcut

from app.styles.theme import (
    MAIN_STYLESHEET, COLOR_BG_DEEP, COLOR_BG_PANEL, COLOR_BORDER,
    COLOR_CYAN, COLOR_TEXT_MUTED, COLOR_TEXT_PRIMARY, COLOR_PRIMARY
)
from app.styles.icons import get_icon, render_svg_pixmap
from app.widgets.top_bar import TopBar

# Pages
from app.pages.dashboard_page import DashboardPage
from app.pages.import_page import ImportPage
from app.pages.update_page import UpdatePage
from app.pages.tracked_products_page import TrackedProductsPage
from app.pages.category_rules_page import CategoryRulesPage
from app.pages.review_queue_page import ReviewQueuePage
from app.pages.history_reports_page import HistoryReportsPage
from app.pages.supplier_page import SupplierPage
from app.pages.notifications_page import NotificationsPage
from app.pages.settings_page import SettingsPage


class MainWindow(QMainWindow):
    """Primary application window containing collapsible sidebar and 10 stacked pages."""

    PAGE_METADATA = [
        ("Dashboard", "Live Operational KPIs & Summary", "dashboard"),
        ("Import Products", "Discover & Import Supplier Products", "import"),
        ("Update Products", "Live Price & Stock Verification", "update"),
        ("Tracked Products", "Monitored Catalog & WooCommerce Mappings", "tracked"),
        ("Category & Pricing", "Automated Margin & Category Assignment", "rules"),
        ("Review Queue", "Product Approvals & Conflict Resolution", "review"),
        ("History & Reports", "Audit Logs & Dataset Exporting", "history"),
        ("Suppliers", "Supplier Connectivity & Latency", "suppliers"),
        ("Notifications", "Operational Feed & Activity Log", "notifications"),
        ("Settings", "WooCommerce, Scraping Limits & Backups", "settings"),
    ]

    def __init__(self):
        super().__init__()
        self.setWindowTitle("PixelTech Scanner — Personal Edition (YourBrand Store Manager)")
        self.resize(1380, 860)
        self.setMinimumSize(1080, 700)

        self.sidebar_expanded = True
        self.nav_buttons = []
        self.init_ui()
        self.setup_shortcuts()

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        root_layout = QHBoxLayout(central_widget)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # 1. Collapsible Sidebar Navigation Frame
        self.sidebar = QFrame()
        self.sidebar.setObjectName("sidebarFrame")
        self.sidebar.setFixedWidth(240)

        self.s_layout = QVBoxLayout(self.sidebar)
        self.s_layout.setContentsMargins(12, 16, 12, 16)
        self.s_layout.setSpacing(4)

        # Brand header
        self.brand_container = QWidget()
        brand_box = QVBoxLayout(self.brand_container)
        brand_box.setContentsMargins(4, 0, 4, 12)
        brand_box.setSpacing(2)

        self.brand_title = QLabel("PIXELTECH")
        self.brand_title.setObjectName("brandTitle")
        self.brand_sub = QLabel("PERSONAL EDITION")
        self.brand_sub.setObjectName("brandSubtitle")
        brand_box.addWidget(self.brand_title)
        brand_box.addWidget(self.brand_sub)
        self.s_layout.addWidget(self.brand_container)

        # Navigation items
        for index, (title, subtitle, icon_name) in enumerate(self.PAGE_METADATA):
            btn = QPushButton(f"  {title}")
            btn.setIcon(get_icon(icon_name, color=COLOR_TEXT_MUTED, size=18))
            btn.setIconSize(QSize(18, 18))
            btn.setProperty("class", "navBtn")
            btn.setCheckable(True)
            btn.setToolTip(f"{title}: {subtitle}")
            btn.clicked.connect(lambda checked, idx=index: self.switch_page(idx))
            self.nav_buttons.append(btn)
            self.s_layout.addWidget(btn)

        self.s_layout.addStretch()

        # Footer info in sidebar
        self.footer_widget = QWidget()
        fw_box = QVBoxLayout(self.footer_widget)
        fw_box.setContentsMargins(4, 0, 4, 0)
        fw_box.setSpacing(2)

        ver_lbl = QLabel("v2.0 Personal")
        ver_lbl.setStyleSheet(f"color: {COLOR_CYAN}; font-size: 11px; font-weight: 700;")
        sub_lbl = QLabel("YourBrand Integration")
        sub_lbl.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 10px;")
        fw_box.addWidget(ver_lbl)
        fw_box.addWidget(sub_lbl)
        self.s_layout.addWidget(self.footer_widget)

        root_layout.addWidget(self.sidebar)

        # 2. Main Content Area (TopBar + QStackedWidget)
        content_container = QWidget()
        c_layout = QVBoxLayout(content_container)
        c_layout.setContentsMargins(0, 0, 0, 0)
        c_layout.setSpacing(0)

        # Top Bar
        self.top_bar = TopBar()
        self.top_bar.toggle_sidebar_requested.connect(self.toggle_sidebar)
        self.top_bar.refresh_requested.connect(self.refresh_current_page)
        c_layout.addWidget(self.top_bar)

        # Pages Stack
        self.stack = QStackedWidget()
        self.dashboard_page = DashboardPage()
        self.import_page = ImportPage()
        self.update_page = UpdatePage()
        self.tracked_page = TrackedProductsPage()
        self.rules_page = CategoryRulesPage()
        self.review_page = ReviewQueuePage()
        self.reports_page = HistoryReportsPage()
        self.supplier_page = SupplierPage()
        self.notifications_page = NotificationsPage()
        self.settings_page = SettingsPage()

        self.stack.addWidget(self.dashboard_page)       # 0
        self.stack.addWidget(self.import_page)          # 1
        self.stack.addWidget(self.update_page)          # 2
        self.stack.addWidget(self.tracked_page)         # 3
        self.stack.addWidget(self.rules_page)           # 4
        self.stack.addWidget(self.review_page)          # 5
        self.stack.addWidget(self.reports_page)         # 6
        self.stack.addWidget(self.supplier_page)        # 7
        self.stack.addWidget(self.notifications_page)   # 8
        self.stack.addWidget(self.settings_page)        # 9

        c_layout.addWidget(self.stack, 1)
        root_layout.addWidget(content_container, 1)

        # 3. Status Bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("PixelTech Scanner Personal Edition ready.")

        # Default to Dashboard
        self.switch_page(0)

    def setup_shortcuts(self):
        """Register global keyboard shortcuts."""
        # Ctrl+B to toggle sidebar
        shortcut_toggle = QShortcut(QKeySequence("Ctrl+B"), self)
        shortcut_toggle.activated.connect(self.toggle_sidebar)

        # F5 to refresh active page
        shortcut_refresh = QShortcut(QKeySequence("F5"), self)
        shortcut_refresh.activated.connect(self.refresh_current_page)

    def toggle_sidebar(self):
        """Toggles between expanded (240px) and collapsed (68px) sidebar."""
        self.sidebar_expanded = not self.sidebar_expanded

        if self.sidebar_expanded:
            self.sidebar.setFixedWidth(240)
            self.brand_title.setText("PIXELTECH")
            self.brand_sub.setVisible(True)
            self.footer_widget.setVisible(True)

            for index, btn in enumerate(self.nav_buttons):
                title, _, icon_name = self.PAGE_METADATA[index]
                btn.setText(f"  {title}")
                btn.setProperty("class", "navBtn")
                btn.setStyle(QApplication.style())
        else:
            self.sidebar.setFixedWidth(68)
            self.brand_title.setText("PT")
            self.brand_sub.setVisible(False)
            self.footer_widget.setVisible(False)

            for btn in self.nav_buttons:
                btn.setText("")
                btn.setProperty("class", "navBtnCollapsed")
                btn.setStyle(QApplication.style())

    def switch_page(self, index: int):
        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self.nav_buttons):
            btn.setChecked(i == index)

        # Update TopBar Title & Subtitle
        if 0 <= index < len(self.PAGE_METADATA):
            title, subtitle, _ = self.PAGE_METADATA[index]
            self.top_bar.set_title(title, subtitle)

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
        elif index == 8:
            self.notifications_page.load_notifications()

    def refresh_current_page(self):
        """Triggers data reload on the active page."""
        idx = self.stack.currentIndex()
        self.switch_page(idx)
        self.status_bar.showMessage("View data refreshed.", 3000)
