"""
Top Navigation Header Bar for PixelTech Scanner.
Provides page titles, sidebar collapse toggle, store connection indicator, and global refresh.
"""

from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QVBoxLayout, QLabel, QPushButton
)
from PySide6.QtCore import Qt, Signal
from app.styles.theme import (
    COLOR_BG_PANEL, COLOR_BORDER, COLOR_TEXT_PRIMARY,
    COLOR_TEXT_MUTED, COLOR_SUCCESS, COLOR_PRIMARY
)
from app.styles.icons import get_icon, render_svg_pixmap
from app.widgets.badge import StatusBadge


class TopBar(QFrame):
    """Top header bar displayed across all pages."""

    toggle_sidebar_requested = Signal()
    refresh_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("topBarFrame")
        self.setFixedHeight(56)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 8, 20, 8)
        layout.setSpacing(14)

        # 1. Sidebar Collapse/Expand Toggle
        self.toggle_btn = QPushButton()
        self.toggle_btn.setIcon(get_icon("menu", color=COLOR_TEXT_MUTED, size=20))
        self.toggle_btn.setFixedSize(36, 36)
        self.toggle_btn.setToolTip("Toggle Sidebar (Ctrl+B)")
        self.toggle_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                border: 1px solid {COLOR_BORDER};
                border-radius: 6px;
            }}
            QPushButton:hover {{
                background-color: #1E293B;
                border-color: {COLOR_PRIMARY};
            }}
        """)
        self.toggle_btn.clicked.connect(self.toggle_sidebar_requested.emit)
        layout.addWidget(self.toggle_btn)

        # 2. Title & Breadcrumb/Subtitle
        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        title_box.setContentsMargins(0, 2, 0, 2)

        self.page_title = QLabel("Dashboard")
        self.page_title.setStyleSheet(f"""
            color: {COLOR_TEXT_PRIMARY};
            font-size: 16px;
            font-weight: 700;
        """)
        title_box.addWidget(self.page_title)

        self.page_subtitle = QLabel("Overview & Live Operations")
        self.page_subtitle.setStyleSheet(f"""
            color: {COLOR_TEXT_MUTED};
            font-size: 11px;
        """)
        title_box.addWidget(self.page_subtitle)

        layout.addLayout(title_box)
        layout.addStretch()

        # 3. Store Status Indicator Badge
        self.store_badge = StatusBadge(text="yourstore.example: Connected", state="connected")
        layout.addWidget(self.store_badge)

        # 4. Refresh Button
        self.refresh_btn = QPushButton(" Refresh")
        self.refresh_btn.setIcon(get_icon("refresh", color=COLOR_TEXT_PRIMARY, size=14))
        self.refresh_btn.setProperty("class", "secondaryBtn")
        self.refresh_btn.setToolTip("Refresh current view data")
        self.refresh_btn.setFixedHeight(34)
        self.refresh_btn.clicked.connect(self.refresh_requested.emit)
        layout.addWidget(self.refresh_btn)

    def set_title(self, title: str, subtitle: str = ""):
        self.page_title.setText(title)
        self.page_subtitle.setText(subtitle)

    def set_store_status(self, connected: bool, message: str = ""):
        if connected:
            self.store_badge.set_state("connected", message or "yourstore.example: Connected")
        else:
            self.store_badge.set_state("disconnected", message or "yourstore.example: Offline")
